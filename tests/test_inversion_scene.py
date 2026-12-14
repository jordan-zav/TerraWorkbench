"""Known geometry, inactive support, coordinate conventions and work budgets."""

import numpy as np
import pytest

from terraworkbench_core.inversion_viewer import InversionModel
from terraworkbench_core.inversion_scene import (
    SceneCancelled, build_scene, isosurfaces, mesh_box, terrain_surface, vector_glyphs, voxels,
)


def sphere():
    axes = [np.arange(-12., 13.)]*3
    local = np.column_stack([v.ravel() for v in np.meshgrid(*axes, indexing="ij")])
    offset = np.array([500000., 8500000., 100.])
    distance = np.linalg.norm(local, axis=1)
    model = InversionModel(local+offset, np.ones_like(local), np.ones(len(local), bool),
                           {"density": 10-distance}, {"density": "g/cm3"}, "EPSG:32718")
    return model, offset


def test_sphere_position_volume_multiple_levels():
    model, offset = sphere()
    surfaces = isosurfaces(model, "density", [0., 3.])
    for surface, radius in zip(surfaces, (10., 7.)):
        vertices = surface.vertices-offset
        assert np.max(np.abs(vertices.min(axis=0)+radius)) < .01
        assert np.max(np.abs(vertices.max(axis=0)-radius)) < .01
        triangles = vertices[surface.faces]
        volume = abs(np.einsum("ij,ij->i", triangles[:, 0], np.cross(triangles[:, 1], triangles[:, 2])).sum()/6)
        assert volume == pytest.approx(4*np.pi*radius**3/3, rel=.025)


def test_inactive_hole_never_generates_triangles():
    model, _ = sphere()
    model.active[model.centers[:, 0] >= 500000] = False
    model.properties["density"][~model.active] = np.nan
    surface = isosurfaces(model, "density", [0.])[0]
    assert surface.vertices[surface.faces][:, :, 0].max() <= 499999


def test_voxels_subsampling_threshold_and_limits():
    model, _ = sphere()
    cloud = voxels(model, "density", 0., stride=3, limit=17)
    assert len(cloud["points"]) == 17
    assert cloud["sampling"]["eligible"] > 17
    assert np.all(cloud["values"] >= 0)
    assert model.active[cloud["indices"]].all()
    np.testing.assert_array_equal(cloud["indices"], voxels(model, "density", 0., stride=3, limit=17)["indices"])


def test_coarse_surfaces_do_not_bridge_small_inactive_cells():
    model, offset = sphere()
    index = np.flatnonzero(np.all(model.centers == offset+[9., 4., 0.], axis=1))[0]
    model.active[index] = False
    model.properties["density"][index] = np.nan
    surface = isosurfaces(model, "density", [0.], resolution=4.)[0]
    triangles = surface.vertices[surface.faces]
    overlaps = np.all((triangles.min(axis=1) < model.upper[index]) &
                      (triangles.max(axis=1) > model.lower[index]), axis=1)
    assert not overlaps.any()


def test_mvi_segments_grid_xyz_positive_up():
    model, _ = sphere()
    for key, value in (("x", 3.), ("y", 0.), ("z", -4.), ("amplitude", 5.)):
        model.properties[key] = np.full(len(model.centers), value)
    result = vector_glyphs(model, 1., scale=2, stride=7, limit=11)
    np.testing.assert_allclose(result["segments"][:, 1]-result["segments"][:, 0], np.tile([6., 0., -8.], (11, 1)))
    np.testing.assert_array_equal(result["values"], 5.)


def test_budgets_and_cancellation():
    model, _ = sphere()
    with pytest.raises(ValueError, match="sample limit"):
        isosurfaces(model, "density", [0.], resolution=.001)
    with pytest.raises(ValueError, match="triangle limit"):
        isosurfaces(model, "density", [0.], max_faces=10)
    with pytest.raises(SceneCancelled):
        build_scene(model, "density", "voxels", [0.], cancel=lambda: True)
    with pytest.raises(ValueError):
        voxels(model, "density", 0., stride=0)


def test_box_and_recorded_terrain():
    model, _ = sphere()
    assert mesh_box(model).shape == (12, 2, 3)
    points = np.array([[0., 0., 3.], [10., 0., 4.], [10., 10., 5.], [0., 10., 4.]])
    surface = terrain_surface(points)
    assert len(surface.faces) == 2
    np.testing.assert_array_equal(surface.vertices, points)


def test_recorded_terrain_round_trip_and_validation(tmp_path):
    from terraworkbench_core.inversion_viewer import load_inversion_result

    model, _ = sphere()
    terrain = np.array([[0., 0., 3.], [10., 0., 4.], [10., 10., 5.]])
    path = tmp_path/"model.npz"
    arrays = dict(cell_centers=model.centers, cell_widths=model.widths, active=model.active,
                  density=model.properties["density"], topography=terrain)
    np.savez(path, **arrays)
    loaded = load_inversion_result(path)
    np.testing.assert_array_equal(loaded.terrain, terrain)
    arrays["topography"][0, 0] = np.nan
    np.savez(path, **arrays)
    with pytest.raises(ValueError, match="topography"):
        load_inversion_result(path)
