"""Threshold classes, exposed faces and depth to threshold, without QGIS."""

import numpy as np
import pytest

from terraworkbench_core.inversion_scene import block_faces, build_scene
from terraworkbench_core.inversion_viewer import InversionModel
from terraworkbench_core.scene_depth import build_holes, threshold_entries
from terraworkbench_core.scene_levels import default_levels, exposed_faces, level_index, normalize_levels


def nested_model():
    axis = np.arange(5) * 10.
    centers = np.stack(np.meshgrid(axis, axis, -axis, indexing="ij"), axis=-1).reshape(-1, 3)
    distance = np.abs(centers - [20., 20., -20.]).max(axis=1)
    values = np.select([distance < 5, distance < 15], [3., 2.], 1.)
    return InversionModel(centers, np.full(centers.shape, 10.), np.ones(len(centers), bool),
                          {"density": values}, {"density": "g/cm3"}, "EPSG:32718")


def test_levels_are_sorted_and_validated():
    rows = normalize_levels([{"threshold": 2, "color": "#ff0000", "opacity": .5}, 1])
    assert [row["threshold"] for row in rows] == [1, 2]
    assert rows[0] == {"threshold": 1., "color": "", "opacity": 1.}
    assert [row["opacity"] for row in default_levels([3, 1, 2, 2])] == [.25, .62, 1.]
    for wrong in ([], [1, 1], [np.nan], range(9), [{"threshold": 1, "opacity": 1.1}]):
        with pytest.raises(ValueError):
            normalize_levels(wrong)


def test_level_index_uses_the_threshold_as_the_lower_limit():
    assert level_index([.5, 1, 1.5, 2, np.nan], [1, 2]).tolist() == [-1, 0, 0, 1, -1]
    assert level_index([1.0000001, 1.99], [1, 2], exact=True).tolist() == [0, 1]


def test_only_outer_faces_remain_for_translucent_classes():
    model = nested_model()
    cells = block_faces(model, "density", 2., limit=1000)
    faces = np.concatenate([item[0] for item in cells])
    values = np.repeat([item[1] for item in cells], 12)
    classes = level_index(values, [2., 3.])
    shown = exposed_faces(faces, classes, [False, False])
    assert np.count_nonzero(shown & (classes == 0)) == 6 * 9 * 2
    assert np.count_nonzero(shown & (classes == 1)) == 6 * 2
    solid = exposed_faces(faces, classes, [True, True])
    assert np.count_nonzero(solid & (classes == 1)) == 6 * 2
    # Only the six faces that touch the higher class disappear.
    assert np.count_nonzero(solid & (classes == 0)) == 26 * 12 - 6 * 2


def test_blocks_include_every_threshold_in_any_order():
    scene = build_scene(nested_model(), "density", "blocks", [3., 2.])
    assert sorted({value for _, value, _ in scene["blocks"]}) == [2., 3.]
    with pytest.raises(ValueError, match="limit"):
        build_scene(nested_model(), "density", "blocks", [1.], limit=10)


def cells(model):
    return model.lower, model.upper, model.properties["density"]


def test_depth_is_exact_and_ignores_the_drawing_order():
    model = nested_model()
    vertical = [("A", [[20, 20, -20], [20, 20, -40]], None), ("A", [[20, 20, 15], [20, 20, -20]], None)]
    outside = [("B", [[2, 2, 15], [2, 2, -40]], None)]
    result = dict((hole.name, entry) for hole, entry in
                  threshold_entries(build_holes(vertical + outside), *cells(model), 3.))
    assert result["B"] is None
    assert result["A"].depth == pytest.approx(30.) and result["A"].cell_height == 10.
    assert np.allclose(result["A"].point, [20, 20, -15]) and result["A"].value == 3.
    reversed_hole = build_holes([("A", [[20, 20, -40], [20, 20, 15]], None)])
    assert threshold_entries(reversed_hole, *cells(model), 3.)[0][1].depth == pytest.approx(30.)


def test_depth_follows_recorded_intervals_and_inclined_holes():
    model = nested_model()
    direction = np.array([1., 0., -1.]) / np.sqrt(2)
    collar = np.array([0., 20., 0.])
    parts = [("A", [collar + direction * a, collar + direction * b], a + 5.) for a, b in ((20, 40), (0, 10))]
    entry = threshold_entries(build_holes(parts), *cells(model), 3.)[0][1]
    # The path enters the central cell at x = 15 m, and the first interval starts at 5 m.
    assert entry.depth == pytest.approx(5 + 15 * np.sqrt(2))
    assert entry.vertical_depth == pytest.approx(15.)
    # The contact is found inside a gap between intervals as well.
    gap = [("A", [collar + direction * a, collar + direction * b], None) for a, b in ((0, 5), (39, 40))]
    assert threshold_entries(build_holes(gap), *cells(model), 3.)[0][1].depth == pytest.approx(15 * np.sqrt(2))


def test_collar_inside_a_cell_and_edges():
    model = nested_model()
    inside = build_holes([("A", [[20, 20, -20], [20, 20, -40]], None)])
    assert threshold_entries(inside, *cells(model), 3.)[0][1].depth == 0.
    corner = build_holes([("A", [[10, 20, -20], [15, 15, -20], [20, 10, -20]], 0.)])
    assert threshold_entries(corner, *cells(model), 3.)[0][1] is None
