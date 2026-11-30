"""Independent numerical references for connected gravity reductions."""

import numpy as np
import pytest

from terraworkbench_core.survey_job_gravity import (
    check_gravity_units, dem_source, execute_gravity,
)
from terraworkbench_core.terrain_gravity import terrain_correction_at_stations


def step(operation, channels, **parameters):
    return execute_gravity("gravity_" + operation, channels, parameters, None)


def test_repeated_base_with_absolute_anchor_and_supplied_tide():
    # Relative meter with 0.5 mGal/h drift, externally supplied tides and a
    # known absolute base. The first and final survey rows lack base coverage.
    time = np.arange(6) * 3600.
    tide = np.array([0.3, 0.5, 0.8, 0.2, -0.5, 0.1])
    raw = np.array([8., 10., 16., 18., 10., 8.]) + time * 0.5 / 3600 + tide
    out, units, details = step("record", dict(
        value=raw, tide=tide, time=time, base_repeat=[0, 1, 0, 0, 1, 0],
    ), drift_mode="repeat", base_gravity=980000)
    np.testing.assert_allclose(out["value"], [np.nan, 980000, 980006, 980008, 980000, np.nan],
                               rtol=0, atol=2e-10)
    np.testing.assert_allclose(out["tide"], tide)
    assert set(units.values()) == {"mGal"}
    assert details["missing_rows"] == 2 and details["base_repeats"] == 2


@pytest.mark.parametrize("sign", [-1, 1])
def test_eotvos_constant_true_north_speed_and_linear_drift(sign):
    # At the UTM central meridian grid north is true north. East velocity
    # is zero, so the independent centrifugal term is v²/R only.
    time = np.array([0, 1, 2, 50, 51, 52, 52])
    speed = 50
    out, _, _ = step("record", {
        "time": time, "x": np.full(7, 500000.), "y": 100000 + speed * time,
        "line": ["first"] * 3 + ["second"] * 4, "value": np.full(7, 980000.),
    }, crs="EPSG:32631", drift_mode="rate", drift_rate=3.6, eotvos_sign=sign)
    expected = speed**2 / 6371008.8 * 1e5
    np.testing.assert_allclose(out["eotvos"][:-1], expected, rtol=0, atol=1e-9)
    np.testing.assert_allclose(out["value"][:-1], 980000 - time[:-1] / 1000 + sign * expected,
                               rtol=0, atol=2e-10)
    assert np.isnan(out["value"][-1])


def test_eotvos_eastward_coriolis_on_equator():
    out, _, _ = step("record", {
        "time": [0, 1, 2], "x": [500000, 500040, 500080], "y": [0, 0, 0],
        "line": ["A"] * 3, "value": [980000.] * 3,
    }, crs="EPSG:32631", eotvos_sign=1)
    expected = (2 * 7.292115e-5 * 40 + 40**2 / 6371008.8) * 1e5
    np.testing.assert_allclose(out["eotvos"], expected, rtol=0, atol=1e-9)


def test_eotvos_convergence_matches_geodetic_azimuth_off_central_meridian():
    from pyproj import Geod, Proj

    project = Proj("EPSG:32631")
    east, north = project(6, 45)
    x = np.full(3, east)
    y = north + np.arange(3) * 25
    out, _, _ = step("record", dict(
        value=[980000.] * 3, x=x, y=y, time=[0, 1, 2], line=["A"] * 3,
    ), crs="EPSG:32631", eotvos_sign=1)
    lon, lat = project(x, y, inverse=True)
    azimuth, _, _ = Geod(ellps="WGS84").inv(lon[0], lat[0], lon[2], lat[2])
    east_speed = 25 * np.sin(np.deg2rad(azimuth))
    expected = (2 * 7.292115e-5 * east_speed * np.cos(np.deg2rad(lat[1]))
                + 25**2 / 6371008.8) * 1e5
    assert out["eotvos"][1] == pytest.approx(expected, abs=3e-4)


def test_grs80_faa_sba_and_density():
    pytest.importorskip("harmonica")
    normal, _, _ = step("normal", dict(x=[0, 30], y=[0, 90]), crs="EPSG:4326")
    # GRS80 defining equatorial and polar values in m/s² converted to mGal.
    np.testing.assert_allclose(normal["value"], [978032.67715, 983218.63685],
                               rtol=0, atol=5e-5)
    height = np.arange(50., 300., 50.)
    rho = 2450.
    slab = 2 * np.pi * 6.67430e-11 * 1e5 * rho * height
    normal = np.full(height.size, 980000.)
    observed = normal + 8 + slab - 0.3086 * height
    faa, _, _ = step("free_air", dict(value=observed, normal=normal, height=height))
    np.testing.assert_allclose(faa["value"], 8 + slab, rtol=0, atol=1e-9)
    np.testing.assert_allclose(faa["free_air"], 0.3086 * height, rtol=0, atol=1e-12)
    sba, _, _ = step("bouguer", dict(value=faa["value"], terrain_height=height), density=rho)
    np.testing.assert_allclose(sba["value"], 8, rtol=0, atol=1e-9)
    fit, _, details = step("density", dict(value=faa["value"], terrain_height=height))
    assert details["density_kg_m3"] == pytest.approx(rho, abs=1e-7)
    np.testing.assert_allclose(fit["residual"], 0, rtol=0, atol=1e-9)


def test_prism_reference_and_complete_bouguer(tmp_path):
    pytest.importorskip("harmonica")
    rasterio = pytest.importorskip("rasterio")
    from rasterio.transform import from_origin
    from scipy.integrate import tplquad

    density = 2670.
    x, y = 500000., 100000.
    path = tmp_path / "dem.tif"
    with rasterio.open(path, "w", driver="GTiff", width=2, height=2, count=1,
                       dtype="float64", crs="EPSG:32631",
                       transform=from_origin(x - 5, y + 15, 10, 10)) as dem:
        dem.write(np.array([[0., 0.], [20., 0.]]), 1)
    # Independent Newton integral for a single 10 × 10 × 20 m prism.
    integral, _ = tplquad(lambda z, yn, xe: (30 - z) / (xe**2 + yn**2 + (30 - z)**2)**1.5,
                          -5, 5, -5, 5, 0, 20, epsabs=1e-10)
    attraction = density * 6.67430e-11 * 1e5 * integral
    slab = 2 * np.pi * density * 6.67430e-11 * 1e5 * 20
    curvature = 1.4633e-3 * 20 - 3.533e-7 * 20**2 + 4.5e-14 * 20**3
    params = dict(dem=str(path), crs="EPSG:32631")
    dem_source(params, pin=True)
    out, _, details = step("complete", dict(value=[15.], height=[30.], terrain_height=[20.],
                                            x=[x], y=[y]), **params)
    assert out["terrain"][0] == pytest.approx(slab - attraction, abs=1e-9)
    assert out["curvature"][0] == pytest.approx(curvature, abs=1e-12)
    # Independent published USGS OF 76-290 polynomial, with its own rounding.
    usgs_curvature = 20 * (1.4639108e-3 + 20 * (4.449648e-14 * 20 - 3.532715e-7))
    assert out["curvature"][0] == pytest.approx(usgs_curvature, abs=2e-5)
    assert out["value"][0] == pytest.approx(15 - attraction - curvature, abs=1e-9)
    assert details["terrain_model"]["dem_sha256"] == params["dem_sha256"]
    with path.open("ab") as handle:
        handle.write(b"changed")
    with pytest.raises(ValueError, match="DEM changed"):
        dem_source(params)


def test_free_air_requires_absolute_observations():
    with pytest.raises(ValueError, match="absolute terrestrial gravity"):
        step("free_air", dict(value=[15.], normal=[980000.], height=[100.]))


def test_explicit_incompatible_units_are_rejected():
    with pytest.raises(ValueError, match="requires mgal"):
        check_gravity_units({"value": "nT"})


def test_station_terrain_budget_checked_before_numerics():
    with pytest.raises(ValueError, match="interaction budget"):
        terrain_correction_at_stations(
            [0, 1], [0, 1], [[0., 0.], [0., 0.]],
            stations=([0.], [0.], [10.], [0.]), density_crust=2670,
            density_water=1040, clearance_m=0.1, max_interactions=3,
        )
