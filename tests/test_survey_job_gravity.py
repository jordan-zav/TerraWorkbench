"""Independent numerical references for connected gravity reductions."""

import numpy as np
import pytest

from terraworkbench_core.survey_job_gravity import (
    check_gravity_units, dem_source, execute_gravity, _gravity_channel_defaults,
    _gravity_height_reference,
)
from terraworkbench_core.terrain_gravity import terrain_correction_at_stations


def step(operation, channels, **parameters):
    return execute_gravity("gravity_" + operation, channels, parameters, None)


def test_gravity_channel_suggestions_keep_reduction_stage_and_vertical_reference():
    rows = [
        {"name": key, "unit": unit} for key, unit in (
            ("GPSZNAD83", "m"), ("MSLZ", "m"), ("GRVFRAL100", "mGal"),
            ("GRVBGL100", "mGal"), ("reading", "nT"), ("meter_at_mark_mgal", "mGal"),
            ("SECOND", "s"), ("station_id", ""), ("circuit_id", ""), ("bathymetry", "m"),
        )
    ]
    record = _gravity_channel_defaults(rows, "gravity_record", {})
    assert record["value"] == "meter_at_mark_mgal"
    assert record["time"] == "SECOND"
    assert record["station"] == "station_id" and record["circuit"] == "circuit_id"
    assert record["height"] == "MSLZ" and record["flight_height"] == "GPSZNAD83"
    assert _gravity_height_reference("GPSZNAD83") == "ellipsoid"
    assert _gravity_height_reference("MSLZ") == "MSL"
    assert _gravity_height_reference("elevation") is None
    complete = _gravity_channel_defaults(rows, "gravity_complete", {"value": "@faa.value"})
    assert complete["value"] == "@faa.value"
    assert complete["water_depth"] == "bathymetry"
    assert _gravity_channel_defaults(rows, "gravity_complete", {})["value"] == "GRVFRAL100"
    assert _gravity_channel_defaults(rows, "grid", {})["value"] == "GRVBGL100"


def test_connected_network_publishes_nonredundant_station_diagnostics():
    out, units, details = step("record", dict(
        value=[10., 11., 12.3, 13., 16.], time=[0., 1., 2., 3., 4.],
        station=["A", "A", "A", "A", "S"], circuit=["one"] * 5,
        reading_std=[.1, .2, .1, .3, .1],
    ), drift_mode="network", tide_mode="none", anchors_mgal={"A": 980000.})
    qc = details["network"]
    assert qc["circuits"] == qc["anchored_bases"] == 1
    assert qc["degrees_of_freedom"] == 2
    assert qc["single_reading_stations"] == ["S"]
    assert qc["rows_without_residual_redundancy"] == 1
    assert out["leverage"][-1] == pytest.approx(1.)
    assert out["station_readings"].tolist() == [4, 4, 4, 4, 1]
    assert units["leverage"] == units["station_readings"] == "1"
    assert np.isnan(out["outlier"][-1])
    weight = np.reciprocal(np.square([.1, .2, .1, .3, .1]))
    assert qc["residual_rms_weighted_mgal"] == pytest.approx(
        np.sqrt(np.average(out["residual"] ** 2, weights=weight))
    )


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


def test_land_relative_prisms_flat_and_legacy_above_old_cell_limit(tmp_path):
    pytest.importorskip("harmonica")
    rasterio = pytest.importorskip("rasterio")
    from rasterio.transform import from_origin

    path = tmp_path / "fine_dem.tif"
    with rasterio.open(path, "w", driver="GTiff", width=101, height=102, count=1,
                       dtype="float32", crs="EPSG:32631",
                       transform=from_origin(500000, 101020, 10, 10)) as dem:
        dem.write(np.full((102, 101), 150, np.float32), 1)
    params = dict(crs="EPSG:32631", dem=str(path))
    dem_source(params, pin=True)
    points = dict(x=[500007, 500500, 501002], y=[100006, 100500, 101011],
                  value=[20., 20., 20.], height=[150., 152., 200.],
                  terrain_height=[150., 150., 150.])
    out, _, metadata = step("complete", points, **params, terrain_mode="station_relative")
    np.testing.assert_array_equal(out["terrain"], 0.)
    np.testing.assert_array_equal(out["value"], 20 - out["slab"] - out["curvature"])
    assert metadata["terrain_model"]["interactions"] == 3 * 102 * 101
    assert metadata["terrain_model"]["terrain_mode"] == "station_relative"
    legacy, _, _ = step("complete", points, **params)
    assert np.all(legacy["terrain"] > 0)
    with pytest.raises(InterruptedError, match="canceled"):
        execute_gravity("gravity_complete", points, dict(params, terrain_mode="station_relative"), lambda: True)


def test_land_relative_prisms_hill_and_valley_match_newton_integral():
    pytest.importorskip("harmonica")
    from scipy.integrate import tplquad

    heights = [[100, 110], [90, 100]]
    options = dict(density_crust=2670, density_water=1040, clearance_m=.1,
                   stations=([0.], [0.], [100.1], [100.]))
    result = terrain_correction_at_stations([0, 10], [0, 10], heights,
                                            **options, terrain_mode="station_relative")
    # The hill is above the observer for most of its thickness. The valley
    # removes downward attraction. Integrate both signed contributions.
    def integrate(x0, y0, low, high):
        return tplquad(
            lambda z, y, x: (100.1 - z) / (x*x + y*y + (100.1-z)**2)**1.5,
            x0-5, x0+5, y0-5, y0+5, low, high, epsabs=1e-10,
        )[0]

    expected = 6.67430e-6 * 2670 * (integrate(0, 10, 90, 100) - integrate(10, 0, 100, 110))
    assert expected > 0
    assert result["terrain_mgal"][0] == pytest.approx(expected, abs=1e-10)


@pytest.mark.parametrize("ellipsoid", ["WGS84", "GRS80"])
def test_harlan_flight_radius_and_signed_velocities(ellipsoid):
    from terraworkbench_core.survey_corrections import eotvos_correction

    inverse_f = 298.257223563 if ellipsoid == "WGS84" else 298.257222101
    a, b = 6378137., 6378137. * (1 - 1 / inverse_f)
    prime, meridian = a, b**2 / a
    east, north, h = np.array([-120., 120.]), 60., 5000.
    expected = 1e5 * (2 * 7.292115e-5 * east + east**2 / (prime + h) + north**2 / (meridian + h))
    options = dict(model="harlan_airborne", height_m=h, ellipsoid=ellipsoid)
    np.testing.assert_allclose(eotvos_correction(0, east, north, **options), expected, rtol=0, atol=1e-12)
    np.testing.assert_allclose(eotvos_correction(0, east * prime / (prime + h),
                                                north * meridian / (meridian + h),
                                                velocity_at_height=False, **options),
                               expected, rtol=0, atol=1e-12)
    with pytest.raises(ValueError, match="positive radii"):
        eotvos_correction(0, 0, 0, model="harlan_airborne", height_m=-a)


def test_connected_harlan_projected_scale_geoid_and_geographic_agree():
    from pyproj import Proj

    t = np.arange(8, dtype=float)
    lon = 6.1 + .001 * t
    lat = 46 + .0002 * t
    x, y = Proj("EPSG:32631")(lon, lat)
    channels = dict(time=t, line=["A"] * 5 + ["B"] * 3, value=np.full(t.size, 9.),
                    flight_height=np.where(t == 5, np.nan, 2000.))
    params = dict(eotvos_sign=1, eotvos_model="harlan_airborne")
    geo, _, _ = step("record", dict(channels, x=lon, y=lat), crs="EPSG:4326", **params)
    projected, _, meta = step(
        "record", dict(channels, x=x, y=y, flight_height=channels["flight_height"]-35,
                       geoid_height=np.full(t.size, 35.)),
        crs="EPSG:32631", eotvos_velocity_source="projected", flight_height_reference="MSL", **params,
    )
    # Point scale and convergence are second-order accurate for centered
    # differences. One-sided segment ends have a finite chord error.
    np.testing.assert_allclose(geo["eotvos"][1:4], projected["eotvos"][1:4], rtol=0, atol=2e-6)
    np.testing.assert_allclose(geo["eotvos"], projected["eotvos"], rtol=0, atol=3e-4)
    assert meta["geoid_height_applied"] and not meta["approximate_ellipsoidal_height"]
    assert np.isnan(projected["value"][5])
    with pytest.raises(ValueError, match="flight_height"):
        step("record", dict(x=x, y=y, time=t, line=channels["line"], value=t), crs="EPSG:32631", **params)


def test_coastal_signed_infinite_slab():
    from terraworkbench_core.gravity_corrections import marine_bouguer_plate_correction

    pytest.importorskip("harmonica")
    depths = np.array([0., 30., 90., np.nan])
    expected = -2 * np.pi * 6.67430e-6 * (2670 - 1030) * depths
    np.testing.assert_allclose(marine_bouguer_plate_correction(depths), expected, atol=1e-12, rtol=0)
    out, _, details = step("bouguer", dict(value=[8, 8, 8, 8], terrain_height=[20, np.nan, 0, 0],
                                           water_depth=depths), bouguer_mode="coastal")
    expected[0] = 2 * np.pi * 6.67430e-6 * 2670 * 20
    np.testing.assert_allclose(out["value"], 8 - expected, atol=1e-12, rtol=0)
    assert details["water_density_kg_m3"] == 1030
    changed, _, _ = step("bouguer", dict(value=[8], water_depth=[90]),
                         bouguer_mode="coastal", water_density=1000)
    assert changed["value"][0] == pytest.approx(8 + 2 * np.pi * 6.67430e-6 * 1670 * 90, abs=1e-12)


def test_signed_prism_uses_water_in_place_of_reference_rock():
    pytest.importorskip("harmonica")
    for floor, rock, water in [(20., 2670., 1030.), (-20., 2670., 1030.), (-20., 2670., 1000.)]:
        # For a centered 10 m square sheet, the primitive of its integral
        # of 1/r simplifies by symmetry. Evaluate both prism faces.
        def sheet(h):
            radial = np.sqrt(50 + h*h)
            return 4*(10*np.log((5 + radial)/np.sqrt(25 + h*h)) - h*np.arctan(25/(h*radial)))

        low, high = sorted((0., floor))
        mass = rock if floor > 0 else water - rock
        expected = 6.67430e-6 * mass * (sheet(30 - high) - sheet(30 - low))
        result = terrain_correction_at_stations(
            [0, 10], [0, 10], [[floor, 0.], [0., 0.]],
            stations=([0.], [0.], [30.], [floor]), density_crust=rock,
            density_water=water, clearance_m=0.1,
        )
        assert result["prism_effect_mgal"][0] == pytest.approx(expected, abs=1e-11)


def test_coastal_basin_and_reversed_ship_tracks():
    from pathlib import Path

    pytest.importorskip("harmonica")
    pytest.importorskip("rasterio")
    folder = Path(__file__).resolve().parents[1] / "sample_data" / "synthetic"
    data = np.genfromtxt(folder / "gravity_coastal.csv", delimiter=",", names=True, dtype=None, encoding="utf-8")
    points = {key: data[key] for key in ("time", "line", "x", "y")}
    params = dict(dem=str(folder / "gravity_coastal_dem.tif"), crs="EPSG:32631", bouguer_mode="coastal")
    dem_source(params, pin=True)
    motion, _, _ = step("record", dict(points, value=data["gravity_mgal"]),
                        crs=params["crs"], eotvos_sign=1)
    np.testing.assert_allclose(motion["eotvos"], data["expected_eotvos"], atol=2e-8, rtol=0)
    assert np.all(motion["eotvos"][:4] > 0) and np.all(motion["eotvos"][4:8] < 0)
    normal, _, _ = step("normal", points, crs=params["crs"])
    faa, _, _ = step("free_air", dict(value=motion["value"], normal=normal["value"],
                                     height=data["observation_height"]))
    np.testing.assert_allclose(faa["value"], data["free_air_anomaly"], atol=2e-8, rtol=0)
    complete, _, details = step("complete", dict(
        points, value=faa["value"], height=data["observation_height"],
        terrain_height=data["ground_height"], water_depth=data["water_depth"],
    ), **params)
    np.testing.assert_allclose(complete["value"], 7.25, atol=2e-8, rtol=0)
    assert np.all(complete["curvature"][:8] < 0) and np.all(complete["curvature"][8:] > 0)
    assert details["terrain_model"]["interactions"] == 480
    # The same coastal land station receives the contribution of the water deficit offshore.
    same_station, _, _ = step("complete", dict(
        value=[data["free_air_anomaly"][-1]], x=[data["x"][-1]], y=[data["y"][-1]],
        height=[24.], terrain_height=[22.],
    ), **dict(params, bouguer_mode="land", water_density=1030))
    np.testing.assert_allclose(same_station["value"], [7.25], atol=2e-8, rtol=0)


@pytest.mark.parametrize(("changes", "message"), [
    ({"water_depth": [-30.]}, "inverted bathymetry"),
    ({"height": [-1.]}, "Marine sensor heights"),
    ({"water_depth": [50.]}, "disagrees with the combined DEM"),
    ({"x": [499950.]}, "negative bed elevations"),
    ({"x": [501000.]}, "including the submerged bed"),
    ({"water_depth": [0.], "terrain_height": [0.]}, "nonnegative elevations at dry stations"),
])
def test_coastal_input_diagnostics(changes, message):
    from pathlib import Path

    pytest.importorskip("rasterio")
    folder = Path(__file__).resolve().parents[1] / "sample_data" / "synthetic"
    params = dict(dem=str(folder / "gravity_coastal_dem.tif"), crs="EPSG:32631", bouguer_mode="coastal")
    dem_source(params, pin=True)
    inputs = dict(value=[4.8], height=[4.], terrain_height=[np.nan], water_depth=[30.], x=[500050.], y=[100000.])
    inputs.update(changes)
    if changes.get("water_depth") == [-30.]:
        pytest.importorskip("harmonica")
    with pytest.raises(ValueError, match=message):
        step("complete", inputs, **params)


def test_coastal_units_and_datum():
    with pytest.raises(ValueError, match="Supply the dry ground height"):
        step("bouguer", dict(value=[8], water_depth=[0]), bouguer_mode="coastal")
    with pytest.raises(ValueError, match="water_depth requires m"):
        check_gravity_units({"water_depth": "ft"})
    with pytest.raises(ValueError, match="mean sea level"):
        step("bouguer", dict(value=[8], terrain_height=[0], water_depth=[20]),
             bouguer_mode="coastal", height_reference="ellipsoid")
