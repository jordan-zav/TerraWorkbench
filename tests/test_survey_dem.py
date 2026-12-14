"""Synthetic survey DEM recovery, datum diagnostics and flight clearance."""

import os

import numpy as np
import pytest

from terraworkbench_core.survey_dem import (
    GEOID_GRID, GeoidUnavailable, blend_terrain, clearance_statistics, egm2008_height, grid_terrain,
    isolated_spikes, line_mask_distance, orthometric_height,
    residual_statistics, terrain_observations,
)


def test_local_proj_grid(tmp_path, monkeypatch):
    pyproj = pytest.importorskip("pyproj")
    rasterio = pytest.importorskip("rasterio")
    from rasterio.transform import from_origin

    # Geographic raster nodes at -78…-75 longitude and -13…-10 latitude.
    # N increases by 2 m per degree east and 3 m per degree north.
    nodes = 15 + 2 * np.arange(4)[None, :] + 3 * np.arange(3, -1, -1)[:, None]
    with rasterio.open(tmp_path / GEOID_GRID, "w", driver="GTiff", width=4, height=4, count=1,
                       dtype="float32", crs="EPSG:4326", transform=from_origin(-78.5, -9.5, 1., 1.)) as grid:
        grid.update_tags(AREA_OR_POINT="Point", TYPE="VERTICAL_OFFSET_GEOGRAPHIC_TO_VERTICAL")
        grid.set_band_description(1, "geoid_undulation")
        grid.write(nodes.astype("float32"), 1)
    data = pyproj.datadir.get_data_dir()
    network = pyproj.network.is_network_enabled()
    monkeypatch.setenv("PROJ_NETWORK", "OFF")
    try:
        pyproj.network.set_network_enabled(False)
        pyproj.datadir.set_data_dir(os.pathsep.join((data, str(tmp_path))))
        xy = np.array([[-77.5, -12.5], [-76.5, -11.5], [-77., -12.]])
        h = [100., 100., np.nan]
        actual, provenance = egm2008_height(xy, h, "EPSG:4326", "ellipsoidal")
        np.testing.assert_allclose(actual, [82.5, 77.5, np.nan], atol=1.e-8)
        transform = pyproj.Transformer.from_crs("EPSG:4326", "EPSG:32718", always_xy=True)
        utm = np.column_stack(transform.transform(*xy.T))
        np.testing.assert_allclose(egm2008_height(utm, h, "EPSG:32718", "ellipsoidal")[0], actual, atol=1.e-8)
        assert GEOID_GRID in provenance and "3855" in provenance
        with pytest.raises((pyproj.exceptions.ProjError, ValueError)):
            egm2008_height([[0., 0.]], [100.], "EPSG:4326", "ellipsoidal")
        pyproj.datadir.set_data_dir(data)
        from terraworkbench_core import survey_dem

        monkeypatch.setattr(survey_dem, "egm2008_operation", lambda: None)
        with pytest.raises(GeoidUnavailable):
            egm2008_height(xy, h, "EPSG:4326", "ellipsoidal")
    finally:
        pyproj.datadir.set_data_dir(data)
        pyproj.network.set_network_enabled(network)


@pytest.mark.skipif(not os.environ.get("TW_TEST_EGM2008"), reason="requires the local NGA/PROJ grid")
def test_real_egm2008_lima():
    # GeographicLib GeoidEval, EGM2008, -12.0464 -77.0428: N = 23.7270 m.
    result, _ = egm2008_height([[-77.0428, -12.0464]], [100.], "EPSG:4326", "ellipsoidal")
    assert 100. - result[0] == pytest.approx(23.7270, abs=.015)


def test_radar_recovers_known_ground_without_erasing_canopy():
    x = np.arange(0., 300., 10.)
    xy = np.column_stack((np.tile(x, 5), np.repeat(np.arange(5)*30., len(x))))
    terrain = 100 + .02 * xy[:, 0] + .03 * xy[:, 1]
    groups = np.split(np.arange(len(xy)), 5)
    noise = np.random.default_rng(42).normal(0, .3, len(xy))
    radar = 60. + noise
    radar[65:71] -= 8.  # Returns from a continuous patch of canopy.
    radar[17] -= 38.
    observed = orthometric_height(terrain_observations(terrain + 60. + 32., radar), 32.)
    mask = isolated_spikes(xy, observed, groups, 12.)
    assert list(np.flatnonzero(mask)) == [17]
    assert (observed[65:71] - terrain[65:71]).mean() > 7
    observed[mask] = np.nan
    gx, gy, grid, distance = grid_terrain(xy, observed, groups, 10., 12.)
    residuals = grid - (100 + .02 * gx[None, :] + .03 * gy[:, None])
    assert np.isnan(grid[~np.isfinite(distance)]).all()
    assert np.nanmedian(np.abs(residuals)) < 1.
    assert np.nanmax(residuals) < 10.


def test_mask_uses_line_segment_distance_and_fusion_feathers():
    xy = np.array([[0., 0.], [100., 0.]])
    distance = line_mask_distance(np.array([[50., 3.], [50., 9.], [50., 11.]]), xy, [[0, 1]], 10.)
    np.testing.assert_allclose(distance, [3., 9., np.inf])
    fused = blend_terrain(np.array([110., 110., np.nan]), np.full(3, 100.), np.array([0., 5., np.inf]), 10.)
    np.testing.assert_allclose(fused, [110., 105., 100.])


def test_constant_datum_shift_and_clearance_runs():
    surface = np.linspace(150, 180, 20)
    ellipsoid = surface + 55. + 28.
    terrain = terrain_observations(ellipsoid, np.full(20, 55.))
    raw = residual_statistics(terrain - surface)
    assert raw["possible_datum_offset"] and raw["mean"] == 28.
    corrected = residual_statistics(orthometric_height(terrain, 28.) - surface)
    assert not corrected["possible_datum_offset"] and abs(corrected["p95"]) < 1e-10
    sensor = orthometric_height(ellipsoid, 28.)
    sensor[[2, 3, 6, 10]] -= 15
    sensor[4] = np.nan
    values, lines = clearance_statistics(sensor, surface, {"L1": list(range(10)), "L2": list(range(10, 20))}, 50.)
    assert np.isnan(values[4])
    assert lines[0]["segments"] == [(3, 4), (7, 7)]
    assert lines[1]["segments"] == [(1, 1)]
    assert np.isclose(lines[0]["minimum"], 40.)
    np.testing.assert_allclose(terrain_observations([200., 200., 200.], [50., -1., np.nan]),
                               [150., np.nan, np.nan])
