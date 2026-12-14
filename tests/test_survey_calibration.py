"""Acquisition sign, acceptance and temporal-coverage contracts."""

import json

import numpy as np
import pytest

from terraworkbench_core.survey_calibration import (
    fit_heading,
    fit_lag,
    save_calibration,
    load_calibration,
    validate_base_clock,
)


def test_heading_recovers_additive_terms_without_applying_dc():
    azimuth = np.linspace(0, 360, 80, endpoint=False)
    reference = np.full(80, 100.0)
    observed = (
        reference
        - 2 * np.cos(np.deg2rad(azimuth))
        + 3 * np.sin(np.deg2rad(azimuth))
        - 7
    )
    result = fit_heading(observed, reference, azimuth)
    assert result["heading_cosine"] == pytest.approx(2)
    assert result["heading_sine"] == pytest.approx(-3)
    assert result["nuisance_offset"] == pytest.approx(7)
    assert result["rms_after"] == pytest.approx(7)
    with pytest.raises(ValueError, match="directions"):
        fit_heading(observed, reference, np.zeros(80))


@pytest.mark.parametrize("delay", [-0.3, 0.4])
def test_lag_positive_delay_samples_later_and_improves_reference(delay):
    t = np.arange(0, 20, 0.05)

    def signal(t):
        return np.sin(t * 0.8) + 0.4 * np.sin(t * 2.7)

    result = fit_lag(
        t,
        signal(t - delay),
        signal(t),
        maximum_lag=1,
        lag_step=0.05,
        maximum_gap_seconds=0.1,
    )
    assert result["lag_seconds"] == pytest.approx(delay)
    assert result["rms_after"] < result["rms_before"] * 0.01
    bad = t.copy()
    bad[50:] += 2
    with pytest.raises(ValueError, match="contiguous"):
        fit_lag(
            bad,
            signal(t),
            signal(t),
            maximum_lag=1,
            lag_step=0.05,
            maximum_gap_seconds=0.1,
        )


def test_saved_scenario_never_masquerades_as_sensor_date_calibration(tmp_path):
    result = fit_heading(np.arange(24.0), np.arange(24.0), np.arange(24) * 15)
    args = dict(
        sensor="sensor_A",
        date="2020-07-30",
        row_ids=np.arange(24),
        inputs={"raw": "exact_version"},
        reference="reviewed stable reference",
    )
    scenario = save_calibration(tmp_path, result, **args)
    with pytest.raises(ValueError, match="accepted calibration"):
        load_calibration(scenario, sensor="sensor_A", date="2020-07-30")
    accepted = save_calibration(tmp_path, result, accepted=True, **args)
    record = load_calibration(accepted, sensor="sensor_A", date="2020-07-30")
    assert (
        accepted.parent.name == "calibrations" and scenario.parent.name == "scenarios"
    )
    assert record["input_versions"]["raw"] == "exact_version"
    assert record["row_ids"] == list(range(24))
    for sensor, day in [("sensor_B", "2020-07-30"), ("sensor_A", "2020-07-31")]:
        with pytest.raises(ValueError, match="same sensor"):
            load_calibration(accepted, sensor=sensor, date=day)
    assert json.loads(scenario.read_text())["status"] == "scenario"


def test_base_rejects_clock_endpoint_and_interior_gap():
    clock = dict(survey_clock="GPS_SECONDS_1980", base_clock="GPS_SECONDS_1980")
    validate_base_clock([1, 2], [0, 1, 2, 3], **clock, maximum_gap_seconds=1)
    with pytest.raises(ValueError, match="same normalized"):
        validate_base_clock(
            [1, 2], [0, 1, 2, 3], survey_clock="POSIX", base_clock="GPS_SECONDS_1980"
        )
    with pytest.raises(ValueError, match="coverage"):
        validate_base_clock([0, 4], [1, 2, 3], **clock)
    with pytest.raises(ValueError, match="interior"):
        validate_base_clock([1, 2, 3], [0, 1, 4], **clock, maximum_gap_seconds=1)
