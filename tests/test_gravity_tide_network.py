"""Numerical reference and connected gravity correction regression checks."""

from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pytest

from terraworkbench_core.gravity_tide import TideClockError, longman_earth_tide
from terraworkbench_core.survey_job_gravity import execute_gravity

SYNTHETIC = Path(__file__).resolve().parents[1] / "sample_data" / "synthetic"


@pytest.mark.parametrize(("lat", "lon", "height", "epoch", "reference"), [
    (40.7914, -77.8583, 365, "2017-04-03T02:00:00Z", -0.01454321409181168),
    (-12.05, -77.04, 154, "2026-12-01T06:19:30Z", 0.02967518827025115),
    (-33.87, 151.21, 58, "2025-03-20T22:35:16+11:00", 0.04517191102897078),
    (-70.667, -8.267, 40, "2003-06-01T12:00:00Z", 0.08056006589497368),
    (0, 0, 4200, "1959-01-01T00:00:00Z", 0.00154608253327702),
    (60.39, 5.32, 850, "2024-02-29T23:59:59Z", 0.05454200751516990),
])
def test_longman_against_leeman(lat, lon, height, epoch, reference):
    # jrleeman/LongmanTide at d56221d5d90f6020327e765e320eca94479dc5ea.
    # Convert its positive-upward values and replace its 1.1575 factor with 1.16.
    assert longman_earth_tide(lat, lon, height, epoch) == pytest.approx(reference, abs=1e-8)


def test_tide_clock_rollover_and_amplitude():
    epoch = "2024-02-29T23:59:00Z"
    another_zone = "2024-02-29T18:59:00-05:00"
    values = longman_earth_tide(60, 5, 800, epoch, elapsed_seconds=[0, 120, np.nan])
    np.testing.assert_allclose(
        values,
        longman_earth_tide(60, 5, 800, another_zone, elapsed_seconds=[0, 120, np.nan]),
        atol=1e-12,
    )
    assert values[1] == pytest.approx(
        longman_earth_tide(
            60, 5, 800, datetime(2024, 3, 1, 0, 1, tzinfo=timezone.utc), amplitude_factor=1,
        ) * 1.16,
        abs=1e-12,
    )
    for invalid in ("2024-02-29T23:59:00", datetime(2024, 2, 29), "", None):
        with pytest.raises(TideClockError, match="explicit UTC offset"):
            longman_earth_tide(60, 5, 800, invalid)


def _columns(filename, **bindings):
    data = np.genfromtxt(SYNTHETIC / filename, delimiter=",", names=True, dtype=None, encoding="utf-8")
    return {role: data[column] for role, column in bindings.items()}


def test_connected_tide_subtraction_precedes_base_drift():
    channels = _columns(
        "gravity_tide.csv", value="gravity_mgal", time="time", base_repeat="base_repeat",
        x="x", y="y", height="observation_height",
    )
    config = {
        "drift_mode": "repeat", "base_gravity": 978020, "crs": "EPSG:32631",
        "tide_mode": "longman", "tide_epoch": "2026-01-01T12:00:00Z",
    }
    result, units, details = execute_gravity("gravity_record", channels, config, None)
    np.testing.assert_allclose(result["value"], 978020 + np.r_[0, np.arange(1, 9) * 0.05, 0],
                               atol=2e-9, rtol=0)
    np.testing.assert_allclose(result["drift"], channels["time"] * 0.12 / 3600, atol=2e-9, rtol=0)
    assert units["tide"] == "mGal"
    assert details["tide_factor"] == 1.16
    # The same tide contribution through the legacy field path has the same sign.
    measured, _, _ = execute_gravity(
        "gravity_record", dict(channels, tide=result["tide"]), dict(config, tide_mode="field"), None,
    )
    np.testing.assert_array_equal(result["value"], measured["value"])


def test_connected_multibase_weighted_outlier_and_station_error():
    channels = _columns(
        "gravity_multibase.csv", value="gravity_mgal", time="time", station="station_id",
        circuit="circuit_id", reading_std="reading_std_mgal",
    )
    anchors = {"A": 978020, "B": 978022}
    config = {"drift_mode": "network", "anchors_mgal": anchors, "tide_mode": "none"}
    result, units, details = execute_gravity("gravity_record", channels, config, None)
    truth = {**anchors, "R1": 978021.25, "R2": 978019.75}
    np.testing.assert_allclose(result["value"], [truth[s] for s in channels["station"]], atol=2e-9, rtol=0)
    np.testing.assert_allclose(channels["value"] - result["drift"] - result["residual"],
                               result["value"], atol=2e-9, rtol=0)
    assert details["network"]["drift_mgal_per_hour"] == pytest.approx({"C1": 0.36, "C2": -0.18}, abs=1e-9)
    assert details["network"]["degrees_of_freedom"] == 11
    np.testing.assert_array_equal(np.flatnonzero(result["outlier"] == 1), [10])
    assert result["residual"][10] == pytest.approx(0.16, abs=1e-9)
    assert result["residual"][9] == pytest.approx(-0.01, abs=1e-9)
    fixed = np.isin(channels["station"], list(anchors))
    assert np.all(result["station_std"][fixed] == 0)
    assert np.all((result["station_std"][~fixed] > 0) & (result["station_std"][~fixed] < 0.01))
    assert units["residual_sigma"] == units["outlier"] == "1"
    with pytest.raises(ValueError, match="Rank-deficient gravity network"):
        disconnected = dict(channels, station=np.where(channels["circuit"] == "C2", "C2", channels["station"]))
        execute_gravity("gravity_record", disconnected, config, None)


@pytest.mark.parametrize("degree", [0, 1, 2])
@pytest.mark.parametrize("soft", [False, True])
def test_sparse_gls_agrees_with_dense_svd(degree, soft):
    from terraworkbench_core.gravity_network import adjust_gravity_network

    rng = np.random.default_rng(493)
    stations = np.tile(np.arange(9), 9)
    circuits = np.repeat(np.arange(3), 27)
    times = np.arange(len(stations), dtype=float)
    values = 3200. + stations / 4 + circuits * .07 + rng.normal(0, .005, times.size)
    errors = rng.uniform(.008, .02, times.size)
    params = dict(anchors_mgal={0: 100., 1: 100.25}, drift_degree=degree,
                  anchor_std_mgal={0: .01, 1: .02} if soft else None)
    dense = adjust_gravity_network(stations, circuits, times, values, errors, **params)
    sparse = adjust_gravity_network(stations, circuits, times, values, errors, max_elements=700, **params)
    assert dense["solver"] == "dense_svd" and sparse["solver"] == "sparse_normal"
    for key in ("gravity_mgal", "formal_std_mgal", "covariance", "leverage", "residual_mgal",
                "standardized_residual", "anchor_residual_mgal", "drift_coefficients_mgal"):
        np.testing.assert_allclose(dense[key], sparse[key], atol=1e-11, rtol=0)
    assert dense["degrees_of_freedom"] == sparse["degrees_of_freedom"]
    with pytest.raises(ValueError, match="covariance and design budget"):
        adjust_gravity_network(stations, circuits, times, values, errors, max_elements=1, **params)


def test_sparse_gls_scales_past_old_budget_and_detects_untied_circuit():
    from terraworkbench_core.gravity_network import adjust_gravity_network

    stations = np.concatenate([np.roll(np.arange(1000), 121 * i) for i in range(5)])
    circuits = np.repeat(np.arange(5), 1000)
    times = np.arange(len(stations), dtype=float)
    values = 3000. + stations * .005 + .01 * circuits
    std = np.full_like(times, .02)
    fit = adjust_gravity_network(stations, circuits, times, values, std, anchors_mgal={0: 100.})
    assert fit["solver"] == "sparse_normal"
    np.testing.assert_allclose(fit["gravity_mgal"], 100 + np.arange(1000) * .005, atol=1e-10, rtol=0)
    assert fit["leverage"].sum() == pytest.approx(1009, abs=1e-9)
    stations[-1000:] += 1000
    with pytest.raises(ValueError, match="Rank-deficient"):
        adjust_gravity_network(stations, circuits, times, values, std, anchors_mgal={0: 100.})
