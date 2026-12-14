"""Pure detection, mapping and interchange readers for scene drops."""

from pathlib import Path
import shutil

import numpy as np
import pytest

from terraworkbench_core.scene_drop_detect import detect_files
from terraworkbench_core.inversion_scene import SceneCancelled
from terraworkbench_core.scene_drop_read import (
    attribute_for, canonical_xyz, mesh_lod, read_surface, read_ubc, read_voxet, table_values,
)


DATA = Path(__file__).parent / "data" / "scene_drop"


@pytest.mark.parametrize(("filename", "kind"), [
    ("points.csv", "points"), ("blocks.csv", "blocks"), ("terrain.obj", "obj"),
    ("terrain.ts", "tsurf"), ("model.msh", "ubc"), ("model.sus", "ubc"),
])
def test_detection(filename, kind):
    item, = detect_files([DATA / filename])
    assert item.kind == kind and item.confidence == "high"


def test_pairs_and_mapping():
    ubc, = detect_files([DATA / "model.msh", DATA / "model.sus"])
    assert [p.name for p in ubc.paths] == ["model.sus", "model.msh"] and ubc.cells == 8
    drills, = detect_files([DATA / "camp_assay.csv", DATA / "camp_survey.csv"])
    assert [table.role for table in drills.tables] == ["collar", "survey", "intervals"]
    assert [table.mapping["hole"] for table in drills.tables] == ["HOLEID", "BHID", "HOLEID"]
    points, = detect_files([DATA / "points.csv"])
    assert points.tables[0].mapping == {"x": "x", "y": "y", "z": "z", "value": "grade"}


def test_ambiguous_pair_never_guesses(tmp_path):
    shutil.copy(DATA / "model.msh", tmp_path / "mesh.msh")
    for name in ("one.den", "two.sus"):
        shutil.copy(DATA / "model.sus", tmp_path / name)
    result, = detect_files([tmp_path / "mesh.msh"])
    assert result.issue == "ambiguous_pair"


def test_table_mapping_and_units(tmp_path):
    path = tmp_path / "mapped.txt"
    path.write_text("a;b;c;d\n10;20;3;0.5\n", encoding="utf-8")
    item, = detect_files([path])
    assert item.kind == "mapping"
    numeric = table_values(path, item.tables[0], ("b", "a", "c", "d"))
    np.testing.assert_equal(numeric, [[20, 10, 3, .5]])
    assert attribute_for("susceptibility", "cgs").factor == pytest.approx(4 * np.pi)
    attr = attribute_for("density", "kg/m³", "absolute")
    assert (attr.name, attr.units, attr.factor) == ("absolute_density", "g/cm³", .001)
    with pytest.raises(ValueError, match="Choose density"):
        attribute_for("density", "kg/m³")
    np.testing.assert_equal(canonical_xyz(numeric[:, :3], {"vertical": "collar_depth"}), [[20, 10, -3]])


def test_voxet_binary_and_missing_companion(tmp_path):
    path = tmp_path / "model.vo"
    shutil.copy(DATA / path.name, path)
    missing, = detect_files([path])
    assert missing.issue == "missing_binary"
    binary = path.parent / "model.bin"
    np.arange(8, dtype=">f4").tofile(binary)
    item, = detect_files([binary, path])
    assert item.cells == 8 and not item.issue
    centers, widths, values = read_voxet(item)
    np.testing.assert_equal(centers[[0, -1]], [[479820, 4499850, -100], [479880, 4499910, -20]])
    np.testing.assert_equal(widths[0], [60, 60, 80])
    np.testing.assert_equal(values, [0, 4, 2, 6, 1, 5, 3, 7])


def test_ubc_geometry_and_surface_meshes():
    pytest.importorskip("discretize")
    centers, widths, values = read_ubc(DATA / "model.sus", DATA / "model.msh")
    assert len(centers) == 8 and centers[:, 2].min() == 0 and widths[:, 2].max() == 40
    assert values.max() == .05
    points, faces = read_surface(DATA / "terrain.obj", "obj")
    assert len(points) == 4 and len(faces) == 2
    points, faces = read_surface(DATA / "terrain.ts", "tsurf")
    assert len(faces) == 1
    np.testing.assert_equal(points[2], points[3])


def test_mesh_lod_degenerate_and_cancel():
    xx, yy = np.meshgrid(np.arange(32), np.arange(32))
    points = np.column_stack((xx.ravel(), yy.ravel(), np.zeros(xx.size)))
    start = np.arange(xx.size).reshape(xx.shape)[:-1, :-1].ravel()
    faces = np.vstack((np.column_stack((start, start+1, start+32)),
                       np.column_stack((start+1, start+33, start+32))))
    reduced, faces_small = mesh_lod(points, faces, budget=128)
    assert 0 < len(faces_small) <= 128 and faces_small.max() < len(reduced)
    assert (np.diff(np.sort(faces_small, axis=1), axis=1) > 0).all()
    with pytest.raises(SceneCancelled):
        mesh_lod(points, faces, budget=128, cancel=lambda: True)
