"""Analytic transect, masked variant and recorded support contracts."""

import hashlib
import json

import numpy as np
import pytest

from terraworkbench_core.inversion_viewer import (
    InversionModel, compare_transect, fit_diagnostics, load_fit_diagnostics,
    recorded_support, save_transect_support, transect_fit,
)
from terraworkbench_core.matrix_free_resolution import stochastic_linear_resolution


def model(values=(2., 4.), *, crs="EPSG:32718", active=(1, 1), datum="orthometric"):
    return InversionModel([[.5, .5, .5], [1.5, .5, .5]], np.ones((2, 3)), active,
                          {"density": values}, {"density": "g/cm3"}, crs,
                          metadata={"vertical_datum": datum})


def test_transect_keeps_source_ids_and_does_not_bridge_distant_line():
    fit = fit_diagnostics([[1.5, .1, 0], [.5, .1, 0], [.5, 5, 0], [.5, .3, 0]],
                          [3, 2, 100, 5], [2, 1, 0, 2], [1, .5, 1, 1])
    fit.update(crs="EPSG:32718", observation_id=np.array(["b", "a", "far", "other"]),
               line=np.array(["L1", "L1", "L1", "L2"]))
    result = transect_fit(model(), fit, [[0, 0], [2, 0]], .2, line="L1")
    assert result["observation_id"].tolist() == ["a", "b"]
    np.testing.assert_array_equal(result["row"], [1, 0])
    np.testing.assert_allclose(result["distance"], [.5, 1.5])
    np.testing.assert_allclose(result["normalized"], [2, 1])
    assert result["tolerance"] == .2
    assert transect_fit(model(), fit, [[0, 0], [2, 0]], .05)["row"].size == 0


def test_transect_rejects_unknown_crs_or_duplicate_ids():
    fit = fit_diagnostics([[.5, 0, 0]], [1], [0])
    fit["crs"] = "EPSG:4326"
    with pytest.raises(ValueError, match="projected metre CRS"):
        transect_fit(model(), fit, [[0, 0], [2, 0]], 1)
    fit["crs"] = "EPSG:32718"
    fit["observation_id"] = ["same"]
    assert transect_fit(model(), fit, [[0, 0], [2, 0]], 1)["observation_id"].tolist() == ["same"]


def test_legacy_csv_needs_its_own_declared_crs(tmp_path):
    path = tmp_path / "fit.csv"
    path.write_text("x,y,z,observed,predicted\n0.5,0,0,2,1\n", encoding="utf-8")
    fit = load_fit_diagnostics(tmp_path, model_crs="EPSG:32718")
    with pytest.raises(ValueError, match="coordinate CRS/frame required"):
        transect_fit(model(), fit, [[0, 0], [2, 0]], 1)
    path.write_text("x,y,z,observed,predicted,crs,observation_id\n"
                    "0.5,0,0,2,1,EPSG:32718,station-A\n", encoding="utf-8")
    fit = load_fit_diagnostics(tmp_path, model_crs="EPSG:32718")
    assert transect_fit(model(), fit, [[0, 0], [2, 0]], 1)["observation_id"].tolist() == ["station-A"]


def write_joint_fit(folder, survey, *, x=.5, predicted=1):
    path = folder / f"{survey}_observed_predicted_residual.csv"
    path.write_text("x,y,z,observed,standard_deviation,predicted,residual\n"
                    f"{x},0,0,3,0.5,{predicted},{3-predicted}\n", encoding="utf-8")
    return path


def test_joint_csv_declares_its_crs_in_the_columns_sidecar(tmp_path):
    for survey, predicted in (("gravity", 1), ("magnetics", 2)):
        csv = write_joint_fit(tmp_path, survey, predicted=predicted)
        csv.with_suffix(".columns.json").write_text(json.dumps({"crs": model().crs}), encoding="utf-8")
        fit = load_fit_diagnostics(tmp_path, survey=survey)
        assert fit["crs_declared"] and not fit.get("crs_inferred")
        assert transect_fit(model(), fit, [[0, 0], [2, 0]], 1)["normalized"].tolist() == [2*(3-predicted)]


@pytest.mark.parametrize("survey,stored", [("gravity", 0.5047376), ("magnetics", 2.1234567)])
def test_legacy_joint_csv_infers_frame_from_its_processing_run(tmp_path, survey, stored):
    current = model()
    (tmp_path / "viewer_manifest.json").write_text(json.dumps({
        "schema": "terraworkbench-inversion-viewer-1", "kind": "joint", "crs": current.crs,
        "coordinates": "projected metres; positive-up z",
    }), encoding="utf-8")
    np.savez(tmp_path / "joint_inversion_model.npz", gravity_predicted=np.array([0.5047376], np.float32),
             magnetic_predicted=np.array([2.1234567], np.float32),
             cell_centers=current.centers, cell_widths=current.widths)
    path = write_joint_fit(tmp_path, survey, predicted=stored)
    before = path.read_bytes()
    fit = load_fit_diagnostics(tmp_path, survey=survey)
    assert fit["crs_inferred"] and not fit["crs_declared"]
    assert transect_fit(current, fit, [[0, 0], [2, 0]], 1)["normalized"].tolist() == [2*(3-stored)]
    assert path.read_bytes() == before


@pytest.mark.parametrize("missing", ["run", "prediction", "footprint"])
def test_legacy_joint_csv_rejects_ambiguous_coordinates(tmp_path, missing):
    current = model()
    if missing != "run":
        (tmp_path / "viewer_manifest.json").write_text(json.dumps({
            "schema": "terraworkbench-inversion-viewer-1", "kind": "joint", "crs": current.crs,
            "coordinates": "projected metres; positive-up z",
        }), encoding="utf-8")
    np.savez(tmp_path / "joint_inversion_model.npz", gravity_predicted=[2 if missing == "prediction" else 1],
             cell_centers=current.centers, cell_widths=current.widths)
    write_joint_fit(tmp_path, "gravity", x=50000 if missing == "footprint" else .5)
    fit = load_fit_diagnostics(tmp_path, model_crs=current.crs, survey="gravity")
    assert not fit["crs_declared"] and not fit["crs_inferred"]
    with pytest.raises(ValueError, match="gravity_observed_predicted_residual.csv:.*Specify the survey CRS"):
        transect_fit(current, fit, [[0, 0], [2, 0]], 1)


@pytest.mark.parametrize("matching", [True, False])
def test_legacy_processing_npz_only_uses_uncertainty_from_matching_csv(tmp_path, matching):
    np.savez(tmp_path / "inversion_model.npz", xyz=[[.5, 0, 0]], observed=[2], predicted=[1],
             cell_centers=model().centers, cell_widths=model().widths, active=model().active)
    observed = 2 if matching else 3
    (tmp_path / "observed_predicted_residual.csv").write_text(
        f"x,y,z,observed,standard_deviation,predicted,residual\n0.5,0,0,{observed},0.25,1,1\n",
        encoding="utf-8",
    )
    fit = load_fit_diagnostics(tmp_path, model_crs="EPSG:32718")
    if matching:
        np.testing.assert_array_equal(fit["normalized"], [4])
    else:
        assert fit["sigma"] is None and fit["normalized"] is None


def test_vertical_variant_common_footprint_and_datum():
    a = model()
    b = model((6., 8.))
    result = compare_transect(a, b, "density", [[0, .5], [2, .5]], resolution=.5)
    np.testing.assert_allclose(result["difference"].values, np.full((2, 4), 4.))
    assert result["resolution"] == (.5, .5)
    b.active[1] = False
    masked = compare_transect(a, b, "density", [[0, .5], [2, .5]], resolution=.5)
    assert np.isnan(masked["a"].values[0, 2:]).all()
    assert np.isnan(masked["b"].values[0, 2:]).all()
    assert np.isnan(masked["difference"].values[0, 2:]).all()
    with pytest.raises(ValueError, match="vertical datum"):
        compare_transect(a, model(datum="ellipsoidal"), "density", [[0, .5], [2, .5]])
    with pytest.raises(ValueError, match="projected metre CRS"):
        compare_transect(a, model(crs="EPSG:32618"), "density", [[0, .5], [2, .5]])


def test_recorded_matrix_free_support_is_hash_bound(tmp_path):
    source = tmp_path / "model.npz"
    np.savez(source, cell_centers=model().centers)
    assert recorded_support(model(), tmp_path) is None
    estimate = stochastic_linear_resolution(np.eye(2), [1., 1.], np.eye(2),
                                            beta=1., method="basis", probe_count=2)
    record = dict(schema_version=1, model_file=source.name,
                  model_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                  producer="matrix_free_resolution.stochastic_linear_resolution",
                  parameterization="density", fixed_unconstrained_linear=True, irls=False,
                  cg_rtol=1e-8, cg_history=estimate["cg_history"],
                  resolution_diagonal_estimate=estimate["resolution_diagonal_estimate"].tolist(),
                  probing_standard_error_resolution=estimate["probing_standard_error_resolution"].tolist())
    path = tmp_path / "transect_support.json"
    path.write_text(json.dumps(record), encoding="utf-8")
    support = recorded_support(model(), tmp_path)
    np.testing.assert_allclose(support["values"], [.5, .5])
    record["model_sha256"] = "0"*64
    path.write_text(json.dumps(record), encoding="utf-8")
    with pytest.raises(ValueError, match="unbound"):
        recorded_support(model(), tmp_path)


def test_save_matrix_free_support_from_actual_result(tmp_path):
    source = tmp_path / "model.npz"
    current = model()
    np.savez(source, cell_centers=current.centers, cell_widths=current.widths,
             active=current.active, density=current.properties["density"])
    (tmp_path / "viewer_manifest.json").write_text(
        json.dumps({"kind": "gravity", "crs": current.crs}), encoding="utf-8")
    estimate = stochastic_linear_resolution(np.eye(2), [1., 1.], np.eye(2),
                                            beta=1., method="basis", probe_count=2)
    destination = save_transect_support(source, "density", estimate, cg_rtol=1e-8,
                                        fixed_unconstrained_linear=True)
    assert destination.name == "transect_support.json"
    np.testing.assert_allclose(recorded_support(current, tmp_path)["values"], [.5, .5])
    with pytest.raises(FileExistsError):
        save_transect_support(source, "density", estimate, cg_rtol=1e-8,
                              fixed_unconstrained_linear=True)
