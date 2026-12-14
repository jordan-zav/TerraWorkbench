"""Containing-cell sections checked against independent box/analytic references."""

import json
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from terraworkbench_core.inversion_viewer import InversionModel, load_inversion_result  # noqa: E402


def tensor():
    """A 4x3x2 cell grid with a uniquely identifiable analytic property."""
    centers = np.array([[x+.5, y+.5, z+.5] for z in range(2) for y in range(3) for x in range(4)])
    values = np.floor(centers[:, 0]) + 10*np.floor(centers[:, 1]) + 100*np.floor(centers[:, 2])
    active = np.ones(len(centers), bool)
    active[5] = False
    return InversionModel(centers, np.ones_like(centers), active,
                          {"density": values}, {"density": "g/cm3"}, "EPSG:32718")


def oracle(model, points):
    """Brute-force full boxes, independent of the viewer spatial index."""
    values = []
    for point in points:
        match = np.all((point >= model.centers-model.widths/2) & (point < model.centers+model.widths/2), axis=1) & model.active
        values.append(model.properties["density"][np.flatnonzero(match)[0]] if match.any() else np.nan)
    return np.asarray(values)


def test_exact_values_and_boundaries():
    model = tensor()
    points = np.array([[0, 0, 0], [1, 0, 0], [1, 1, 0], [4, 1, 1], [-.1, 0, 0], [3.5, 2.5, 1.5]])
    np.testing.assert_array_equal(model.sample(points, "density"), [0, 1, np.nan, np.nan, np.nan, 123])
    rng = np.random.default_rng(161)
    points = rng.uniform([-.1, -.1, -.1], [4.1, 3.1, 2.1], (500, 3))
    np.testing.assert_array_equal(model.sample(points, "density"), oracle(model, points))


@pytest.mark.parametrize("plane,coordinate,expected", [
    ("xy", .5, [[20, 21, 22, 23], [10, np.nan, 12, 13], [0, 1, 2, 3]]),
    ("xz", .5, [[100, 101, 102, 103], [0, 1, 2, 3]]),
    ("yz", .5, [[100, 110, 120], [0, 10, 20]]),
])
def test_orthogonal_sections(plane, coordinate, expected):
    model = tensor()
    section = model.section("density", plane, coordinate)
    np.testing.assert_array_equal(section.values, expected)
    assert section.units == "g/cm3"
    assert section.crs == ("EPSG:32718" if plane == "xy" else "")
    if plane == "xy":
        np.testing.assert_array_equal(section.values, model.section("density", depth=1.5).values)


def test_bent_line_follows_distance_not_chord():
    model = tensor()
    section = model.section("density", "line", polyline=[[.5, .5], [3.5, .5], [3.5, 2.5]], resolution=1)
    np.testing.assert_array_equal(section.values, [[101, 102, 103, 113, 123], [1, 2, 3, 13, 23]])
    assert section.transform == (0., 1., 0., 2., 0., -1.)


def test_adaptive_boxes_anisotropy_and_inactive():
    centers = [[1, 1, 1], [2.5, .5, .5], [3.5, .5, .5]]
    widths = [[2, 2, 2], [1, 1, 1], [1, 1, 1]]
    model = InversionModel(centers, widths, [1, 1, 0], {"density": [7, 9, 11]}, {"density": "g/cm3"})
    points = np.array([[1.9, .1, .1], [2, .1, .1], [2.99, .9, .9], [3, .5, .5], [2.5, 1.5, .5]])
    np.testing.assert_array_equal(model.sample(points, "density"), [7, 9, 9, np.nan, np.nan])
    np.testing.assert_array_equal(model.sample(points, "density"), oracle(model, points))


def test_manifest_mvi_layout_and_angles(tmp_path):
    model = tensor()
    count = int(model.active.sum())
    vector = np.tile([1., 1., -np.sqrt(2)], (count, 1))
    path = tmp_path / "inversion_model.npz"
    np.savez(path, cell_centers=model.centers, cell_widths=model.widths, active=model.active,
             model=vector.ravel(order="F"))
    manifest = tmp_path / "viewer_manifest.json"
    manifest.write_text(json.dumps({"kind": "mvi", "crs": "EPSG:32718"}))
    loaded = load_inversion_result(path)
    np.testing.assert_array_equal(loaded.properties["x"][loaded.active], vector[:, 0])
    np.testing.assert_allclose(loaded.properties["amplitude"][loaded.active], 2.)
    np.testing.assert_allclose(loaded.properties["inclination"][loaded.active], 45.)
    np.testing.assert_allclose(loaded.properties["declination"][loaded.active], 45.)
    assert np.isnan(loaded.properties["amplitude"][~loaded.active]).all()


def test_joint_and_zero_direction(tmp_path):
    base = dict(cell_centers=[[.5, .5, .5], [1.5, .5, .5]], cell_widths=np.ones((2, 3)), active=[True, False])
    np.savez(tmp_path / "model.npz", **base, density_active=[.25], susceptibility_active=[.04])
    result = load_inversion_result(tmp_path)
    np.testing.assert_array_equal(result.properties["density"], [.25, np.nan])
    np.testing.assert_array_equal(result.properties["susceptibility"], [.04, np.nan])
    np.savez(tmp_path / "model.npz", **base, effective_susceptibility_x_si=[0, 0], effective_susceptibility_y_si=[0, 0], effective_susceptibility_z_si=[0, 0])
    result = load_inversion_result(tmp_path)
    assert np.isnan(result.properties["inclination"]).all()
    assert np.isnan(result.properties["declination"]).all()


def test_reject_bad_inputs_and_huge_sections(tmp_path):
    model = tensor()
    with pytest.raises(ValueError, match="pixel limit"):
        model.section("density", resolution=.00001)
    with pytest.raises(ValueError, match="positive length"):
        model.section("density", "line", polyline=[[0, 0], [0, 0]])
    with pytest.raises(ValueError):
        model.section("density", depth=-1)
    with pytest.raises(ValueError):
        model.section("density", resolution=float("nan"))
    np.savez(tmp_path / "old.npz", model=[1, 2], active=[1, 1])
    with pytest.raises(ValueError, match="lacks cell geometry"):
        load_inversion_result(tmp_path / "old.npz")


def test_core_import_has_no_qgis_or_qt():
    import ast
    path = Path(__file__).parents[1] / "terraworkbench_core/inversion_viewer.py"
    imports = [n for n in ast.walk(ast.parse(path.read_text())) if isinstance(n, (ast.Import, ast.ImportFrom))]
    assert all("qgis" not in ast.unparse(node).lower() and "qt" not in ast.unparse(node).lower() for node in imports)


def test_shared_color_limits_and_missing_review_evidence(tmp_path):
    from terraworkbench_core.inversion_viewer import inversion_review, property_color_limits

    assert property_color_limits("density", np.array([1., np.nan]), np.array([-2., 4.])) == (-2., 4.)
    assert property_color_limits("x", np.array([-6., 2.]), np.array([0., 5.])) == (-6., 6.)
    assert property_color_limits("z", limits=(-1., 2.)) == (-2., 2.)
    with pytest.raises(ValueError):
        property_color_limits("x", limits=(2., -1.))
    review = inversion_review(tensor(), tmp_path)
    assert review["target_met"] is None and review["iteration_limit"] is None
    assert review["fits"] == []
    assert review["mesh_depth"] == 2
    assert review["active_cells"] + 1 == review["mesh_cells"] == 24


def test_review_recovers_historical_options_fit_sigma_and_mesh_geometry(tmp_path):
    from terraworkbench_core.inversion_viewer import inversion_review

    model = tensor()
    before = model.centers.copy(), model.widths.copy(), model.active.copy()
    summary = {"options": {"depth": 1000, "iterations": 16},
               "solver_diagnostics": {"iterations": 3, "target_chi": 1}}
    (tmp_path / "inversion_summary.json").write_text(json.dumps(summary))
    np.savez(tmp_path / "fit.npz", xyz=np.zeros((3, 3)), observed=[1, 2, 3],
             predicted=[0, 2, 5], sigma=[1, 2, 4])
    review = inversion_review(model, tmp_path)
    assert review["requested_depth"] == 1000  # Requested depth differs from padded mesh span.
    assert review["mesh_depth"] == 2
    assert review["iterations_requested"] == 16 and review["iterations"] == 3
    assert review["mesh"] == "Rectangular cell grid (from geometry)"
    assert review["uncertainties"] == {"": [1, 2, 4]}
    assert review["fits"][0][1] == pytest.approx(np.sqrt(1.25 / 3))
    assert review["terrain"] is None  # Absence of a terrain record does not establish flat ground.
    for actual, expected in zip((model.centers, model.widths, model.active), before):
        np.testing.assert_equal(actual, expected)


def test_review_explicit_metadata_takes_precedence_and_unknowns_stay_unknown(tmp_path):
    from terraworkbench_core.inversion_viewer import inversion_review

    model = tensor()
    model.metadata.update(mesh_type="TreeMesh", model_depth=None, terrain="mesh",
                          uncertainties={"": [8, 8, 8]}, iterations_requested=9,
                          options={"depth": 1000, "iterations": 16, "topography": None})
    review = inversion_review(model, tmp_path)
    assert review["mesh"] == "TreeMesh" and review["terrain"] == "mesh"
    assert review["requested_depth"] is None and review["mesh_depth"] == 2
    assert review["uncertainties"] == {"": [8, 8, 8]}
    assert review["iterations_requested"] == 9
    assert review["target_met"] is None and review["fits"] == []


@pytest.mark.parametrize("options,expected", [({"topography": None}, "flat"),
                                            ({"topography": "terrain.xyz"}, "survey"),
                                            ({"mesh": "mesh.json", "topography": None}, "mesh")])
def test_review_terrain_requires_explicit_evidence(tmp_path, options, expected):
    from terraworkbench_core.inversion_viewer import inversion_review
    model = tensor()
    model.metadata["options"] = options
    assert inversion_review(model, tmp_path)["terrain"] == expected


def test_review_recorded_terrain_and_nonrectangular_geometry(tmp_path):
    from terraworkbench_core.inversion_viewer import inversion_review
    original = tensor()
    keep = np.arange(len(original.centers) - 1)
    model = InversionModel(original.centers[keep], original.widths[keep], np.ones(len(keep), bool),
                           {"density": np.ones(len(keep))}, {"density": "g/cm3"})
    model.terrain = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0]])
    review = inversion_review(model, tmp_path)
    assert review["mesh"] == "Axis-aligned cells (from geometry)"
    assert review["terrain"] == "recorded"
    assert review["uncertainties"] == {}
