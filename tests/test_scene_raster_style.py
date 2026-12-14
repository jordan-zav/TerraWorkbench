import numpy as np
import pytest

from terraworkbench_core.scene_raster_style import (
    hillshade, mask_drape_faces, raster_cells_on_terrain, raster_product, relief_nodes, sample_terrain, stretch,
)


def test_native_texture_mask_clips_only_missing_cells_and_keeps_terrain_height():
    triangles = np.array([[[0, 0, 10], [3, 0, 13], [0, 3, 13]], [[3, 0, 13], [3, 3, 16], [0, 3, 13]]], float)
    valid = np.ones((3, 3), dtype=bool)
    valid[:, 1] = False
    mesh = np.asarray(list(mask_drape_faces(triangles, valid, [0, 0, 3, 3])))
    assert not ((mesh[..., 0].min(1) < 2.) & (mesh[..., 0].max(1) > 1.)).any()
    np.testing.assert_allclose(mesh[..., 2], 10 + mesh[..., 0] + mesh[..., 1])
    area = .5 * np.abs(np.linalg.det((mesh[:, 1:] - mesh[:, :1])[..., :2])).sum()
    assert area == pytest.approx(6.)


@pytest.mark.parametrize(("name", "unit", "expected"), [
    ("Encuesta_TMI", "m", "tmi"), ("regional RTP", "", "rtp"), ("Residual Bouguer", "mGal", "bouguer"),
    ("anomaly", "µGal", "bouguer"), ("tilt", "rad", "tilt_rad"), ("tilt", "grados", "tilt_deg"),
    ("anomaly", "degrees", "scalar"),
    ("unknown", "SI", "scalar"), ("SRTM_30", "", "dem"), ("MDE_Lima", "", "dem"), ("unknown", "m", "dem"),
])
def test_raster_product(name, unit, expected):
    assert raster_product(name, unit) == expected


def test_raster_drape_keeps_pixel_colours_over_a_coarser_terrain_mesh():
    x, y = np.meshgrid(np.arange(9.), np.arange(8., -1., -1.))
    nodes = np.stack((x, y, np.zeros_like(x)), axis=-1)
    triangles = np.array([[[0, 0, 50], [8, 0, 58], [0, 8, 58]], [[8, 0, 58], [8, 8, 66], [0, 8, 58]]])
    values = np.arange(64.).reshape(8, 8)
    values[2, 3] = np.nan
    records = raster_cells_on_terrain(nodes, values, triangles, offset=2.)
    assert len(records) == 63
    assert {value for _, value, _ in records} == set(values[np.isfinite(values)])
    for points, _, _ in records:
        np.testing.assert_allclose(points[:, 2], points[:, 0] + points[:, 1] + 52.)


def test_stretch_preserves_nodata_and_exposes_physical_transfer():
    values = np.r_[np.arange(100.), 1000., np.nan]
    linear, levels, _ = stretch(values, "linear")
    assert tuple(levels) == (0, 1000)
    assert linear[99] == .099
    percentile, levels, _ = stretch(values, "percentile")
    np.testing.assert_allclose(levels, [2., 98.])
    assert percentile[1] == 0 and percentile[99] == 1
    equalized, levels, ranks = stretch([0, 1, 1, 50, np.nan], "equalized")
    np.testing.assert_array_equal(levels, [0, 1, 50])
    np.testing.assert_array_equal(ranks, [0, .5, 1])
    np.testing.assert_array_equal(equalized, [0, .5, .5, 1, np.nan])
    assert all(np.isnan(result[-1]) for result in (linear, percentile, equalized))
    np.testing.assert_array_equal(stretch([3, 3], "equalized")[0], [.5, .5])


def test_hillshade_uses_compass_direction_and_masks_nodata():
    east_rising = np.tile(np.arange(5., dtype=float), (5, 1))
    east_rising[2, 1] = np.nan
    west_lit = hillshade(east_rising, 1, 1, 270, 45, 1)
    east_lit = hillshade(east_rising, 1, 1, 90, 45, 1)
    assert west_lit[2, 1] == east_lit[2, 1] == 1
    assert west_lit[2, 2] > 1 > east_lit[2, 2]
    np.testing.assert_array_equal(hillshade(east_rising, 1, 1, intensity=0), np.ones((5, 5)))
    np.testing.assert_array_equal(hillshade(np.ones((3, 3)), 1, 1), np.ones((3, 3)))
    north_rising = np.tile(np.arange(5., dtype=float)[::-1, None], (1, 5))
    assert hillshade(north_rising, 1, 1, 180)[2, 2] > hillshade(north_rising, 1, 1, 0)[2, 2]


def test_relief_uses_shared_corners_and_terrain_sampling_keeps_north_on_top():
    corners = relief_nodes([[100, 110], [102, 112]], 30, 2)
    assert corners[1, 1] == 30
    assert corners[0, 0] == 18
    triangles = np.array([[[0, 0, 0], [2, 0, 0], [0, 2, 2]], [[2, 0, 0], [2, 2, 2], [0, 2, 2]]])
    np.testing.assert_allclose(sample_terrain(np.array([.5, 1.5]), np.array([.5, 1.5]), triangles),
                               [[1.5, 1.5], [.5, .5]])
