"""Analytic and end-to-end controls for airborne gamma-ray survey jobs."""

import math
from pathlib import Path

import numpy as np
import pytest

from radiometry_example import import_example, steps
from terraworkbench_core import survey_text_import
from terraworkbench_core.radiometry import (
    correct_survey_record, height_attenuation_correction, profile_hann, sensitivity_calibration,
    strip_airborne_windows, stp_clearance, terrestrial_dose_rate,
)
from terraworkbench_core.survey_job_radiometry import check_radiometry_units, execute_radiometry
from terraworkbench_core.survey_jobs import create_survey_job, read_channels, run_survey_job
from terraworkbench_core.survey_store import SurveyStore

SOURCE = Path(__file__).resolve().parents[1] / "sample_data/synthetic/radiometry_workflow.csv"


def test_iaea_table_5_1_and_equation_5_11():
    # IAEA Table 5.1 gives these increments at 100 m: .049, .065 and .069.
    # Eq. 5.11 closed form includes reverse U into Th; b and g are negligible.
    obs_k, obs_u, obs_th = 120, 30, 35
    for height, alpha, beta, gamma in ((0, .22, .38, .70), (100, .269, .445, .769)):
        reverse = .05
        th = (obs_th - reverse * obs_u) / (1 - reverse * alpha)
        u = (obs_u - alpha * obs_th) / (1 - reverse * alpha)
        k = obs_k - beta * th - gamma * u
        got = strip_airborne_windows(obs_k, obs_u, obs_th, alpha=.22, beta=.38,
                                     gamma=.70, a=reverse, height_m=height)
        np.testing.assert_allclose(got, [k, u, th], rtol=0, atol=5e-13)


def test_iaea_stp_attenuation_and_sensitivity():
    # Eq. 5.13 at STP and at half the standard pressure, both at 0 C.
    height = stp_clearance([100, 200, 250], [0, 0, 20], [101.325, 50.6625, 95])
    np.testing.assert_allclose(height, [100, 100, 218.40285330744072], rtol=0, atol=1e-9)
    reference, coefficient = 100, 0.00505  # IAEA pp. 26–27, thorium in air.
    rate = height_attenuation_correction([25, 25, 25], height, reference, coefficient)
    np.testing.assert_allclose(rate, [25, 25, 25 * math.exp(.00505 * (height[2] - 100))],
                               rtol=0, atol=1e-12)
    # Eq. 5.14 with a 5 cps/ppm calibration.
    np.testing.assert_allclose(sensitivity_calibration(rate, 5), rate / 5, rtol=0, atol=1e-12)


def test_iaea_published_unit_concentrations_table_2_6():
    np.testing.assert_allclose(
        terrestrial_dose_rate(*np.eye(3)), [13.078, 5.675, 2.494], rtol=0, atol=1e-12,
    )


def test_hann_does_not_bridge_line_breaks_or_missing_samples():
    result = profile_hann([0, 4, 0, np.nan, 10, 10, 100, 100], [1, 1, 1, 1, 1, 1, 2, 2], 5)
    np.testing.assert_allclose(result, [1, 2, 1, np.nan, 10, 10, 100, 100])
    with pytest.raises(ValueError, match="odd integer"):
        profile_hann([1], [1], 4)


def test_live_time_qc_and_zero_total_dead_time_regression():
    a = dict(k=[3, 3, 3], u=[2, 2, 2], th=[1, 1, 1], total=[6, 6, 6], live=[900, 0, 1100])
    out, units, details = execute_radiometry("rad_qc", a, {})
    assert units["live"] == "ms" and details["rejected_rows"] == 2
    np.testing.assert_array_equal(out.pop("flags"), [0, 2, 2])
    corrected, _, _ = execute_radiometry("rad_live", out, {})
    np.testing.assert_allclose(corrected["k"], [10. / 3, np.nan, np.nan])
    values, valid = correct_survey_record([0, 0, 0], 0, 1e-5, [0, 0, 0], np.eye(3),
                                          None, 0, [0, 0, 0], [1, 1, 1])
    assert valid and values == [0] * 7
    with pytest.raises(ValueError, match="requires kpa"):
        check_radiometry_units("rad_height", {"pressure": "Pa"})


def test_calibrated_upward_detector_recovers_radon_and_masks_gaps():
    ground_u = np.array([18, 20, 25, 30, 14])
    ground_th = np.array([13, 14, 15, 16, 17])
    radon = np.array([2, 3, 5, 6, 7])
    a1, a2, au, ath, bu, bth = (.02, .01, .2, .08, .4, .3)
    u, th = ground_u + radon, ground_th + ath * radon
    up = a1 * ground_u + a2 * (ground_th - bth) + au * radon + bu
    up[2] = np.nan
    out, _, _ = execute_radiometry(
        "rad_radon", {"k": [40] * 5, "u": u, "th": th, "upward": up, "line": ["L"] * 5},
        dict(mode="upward", a1=a1, a2=a2, au=au, ath=ath, bu=bu, bth=bth, response_th=ath),
    )
    np.testing.assert_allclose(out["radon"], [2, 3, np.nan, 6, 7], rtol=0, atol=1e-13)
    np.testing.assert_allclose(out["u"], [18, 20, np.nan, 30, 14], rtol=0, atol=1e-13)


def test_ratios_thresholds_and_discontinuous_profiles():
    a = {"k": [1, 1, 0.1, 1, 1], "u": [3, 3, 3, 3, 3], "th": [4, 4, 4, 4, 4],
         "line": ["L", "L", "L", "L", "T"], "time": [0, 1, 2, 3, 4]}
    out, units, _ = execute_radiometry("rad_ratios", a, {"mode": "accumulated"})
    np.testing.assert_allclose(out["u_th"], [.75, .75, np.nan, np.nan, np.nan])
    np.testing.assert_array_equal(out["sample_count"], [2, 2, 0, 0, 0])
    assert units["th_k"] == "ppm/%"
    point, _, _ = execute_radiometry("rad_ratios", a, {"minimum_th": 4})
    assert np.isnan(point["u_th"]).all() and np.isnan(point["u_k"][2])


def test_connected_synthetic_round_trip_and_history(tmp_path):
    store = SurveyStore(tmp_path / "survey", create=True)
    database = import_example(store, SOURCE, survey_text_import)
    plan = create_survey_job(store, database, steps())
    record, _ = run_survey_job(store, plan)
    assert record["state"] == "complete"
    by_step = {step["id"]: step for step in record["steps"]}
    products = by_step["concentration"]["channels"]
    truth = {key: "true_" + key for key in ("k", "u", "th", "total")}
    data = read_channels(store, database, [*products.values(), *truth.values()])
    for key, source in truth.items():
        np.testing.assert_allclose(data[products[key]], data[source], rtol=0, atol=2e-11)
    expected_dose = 13.078 * data["true_k"] + 5.675 * data["true_u"] + 2.494 * data["true_th"]
    np.testing.assert_allclose(data[products["dose"]], expected_dose, rtol=0, atol=2e-10)
    assert by_step["level"]["details"]["crossovers"] == 12
    assert by_step["grid"]["details"]["unit"] == "%"
    assert "raw_k" in [row["name"] for row in store.channels(database)]
