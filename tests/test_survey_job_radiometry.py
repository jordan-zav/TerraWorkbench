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


@pytest.mark.parametrize("method", ["hann", "moving_average", "savitzky_golay"])
def test_pre_grid_smoothing_separates_line_clock_spacing_and_nulls(method):
    from terraworkbench_core.survey_job_radiometry import pre_grid_smooth

    a = dict(value=np.array([1, 1, 20, 20, 300, 300, 400, 400, 500, 500, np.nan, 800, 800]),
             x=np.array([0, 1, 2, 3, 4, 5, 240, 241, 242, 243, 244, 245, 246]),
             y=np.zeros(13), line=np.array([1, 1] + [2] * 11),
             time=np.array([0, 1, 2, 3, 10, 11, 12, 13, 1, 2, 3, 4, 5]))
    valid = np.isfinite(a["value"])
    got, details = pre_grid_smooth(a, {"pre_grid_smooth": method}, valid)
    np.testing.assert_allclose(got, a["value"])
    assert details["samples"] == 5 and details["method"] == method
    with pytest.raises(ValueError, match="odd integer"):
        pre_grid_smooth(a, {"pre_grid_smooth": method, "smooth_samples": 4}, valid)


def test_ratios_explicit_sample_thresholds_and_legacy_mode():
    a = dict(k=[1, 1, .5, 1, 1], u=[2, 0.5, 2, 2, 2], th=[4, 4, 4, 1, 4],
             line=[1] * 5, time=np.arange(5))
    thresholds = dict(min_k_pct=1, min_eu_ppm=.5, min_eth_ppm=1)
    got, _, _ = execute_radiometry("rad_ratios", a, dict(method="point", **thresholds))
    np.testing.assert_allclose(got["u_th"], [.5, np.nan, .5, np.nan, .5])
    np.testing.assert_allclose(got["u_k"], [2, np.nan, np.nan, 2, 2])
    np.testing.assert_allclose(got["th_k"], [4, 4, np.nan, np.nan, 4])
    options = dict(sum_k=1, sum_u=1, sum_th=1, **thresholds)
    acc, _, _ = execute_radiometry("rad_ratios", a, dict(method="accumulated", **options))
    legacy, _, _ = execute_radiometry("rad_ratios", a, dict(mode="accumulated", **options))
    np.testing.assert_allclose(acc["u_th"], [.5, np.nan, np.nan, np.nan, .5])
    np.testing.assert_array_equal(legacy["sample_count"], [1, 0, 0, 0, 1])
    sentinel, _, details = execute_radiometry("rad_ratios", a, dict(invalid_value=-999, **thresholds))
    np.testing.assert_allclose(sentinel["u_th"], [.5, -999, .5, -999, .5])
    assert details["invalid_value"] == -999


def test_isa_and_measured_pressure_match_identical_stp_height():
    from terraworkbench_core.radiometry import isa_pressure_kpa

    base = dict(k=[10, 10, 10], u=[20, 20, 20], th=[30, 30, 30], clearance=[80, 160, 100])
    altitude = [0, 1000, np.nan]
    temperature = [0, 15, 20]
    pressure = isa_pressure_kpa(altitude)
    np.testing.assert_allclose(pressure, [101.325, 89.87456, np.nan], atol=0.0001)
    effective = stp_clearance(base["clearance"], temperature, pressure)
    recipes = [
        ("effective", dict(base, clearance=effective)),
        ("precomputed_stp", dict(base, clearance=effective)),
        ("stp", dict(base, temperature=temperature, pressure=pressure)),
        ("stp", dict(base, temperature=temperature, pressure_hpa=pressure * 10)),
        ("barometric", dict(base, temperature=temperature, barometric_altitude=altitude)),
    ]
    for mode, arrays in recipes:
        result, units, _ = execute_radiometry("rad_height", arrays, dict(mode=mode, mu_k=0.01, reference_m=80))
        np.testing.assert_allclose(result["clearance"], effective)
        np.testing.assert_allclose(result["k"], 10 * np.exp(0.01 * (effective - 80)))
        assert units["clearance"] == "m" and units["k"] == "cps"
    check_radiometry_units("rad_height", {"pressure_hpa": "hPa"})
    with pytest.raises(ValueError, match="exactly one"):
        execute_radiometry("rad_height", dict(base, temperature=temperature), {"mode": "stp"})


@pytest.mark.parametrize("curvature", [False, True])
def test_connected_rgba_embeds_pinned_recipe_and_all_branches(tmp_path, curvature):
    import shutil

    rasterio = pytest.importorskip("rasterio")
    from terraworkbench_core import provenance
    from terraworkbench_core.survey_job_radiometry import ternary_recipe_from_history

    store = SurveyStore(tmp_path / "survey", create=True)
    database = import_example(store, SOURCE, survey_text_import)
    chain = steps()
    chain.append(dict(
        id="ternary", operation="grid",
        channels=dict(value="@level.value", u="@concentration.u", th="@concentration.th", x="x", y="y"),
        parameters=dict(chain[-1]["parameters"], ternary_stretch="physical", ternary_limits=[[0, 5], [0, 20], [0, 8]]),
    ))
    if curvature:
        chain[-1]["channels"].update(line="line", time="time_s")
        chain[-1]["parameters"].update(
            method="minimum_curvature", pre_grid_smooth="hann", blanking_distance=100,
            tension=0.25, max_iterations=25, convex_hull=True,
        )
    plan = create_survey_job(store, database, chain)
    record, _ = run_survey_job(store, plan)
    product = record["steps"][-1]["details"]
    if curvature:
        assert product["convex_hull"]
        assert product["pre_grid_smooth"]["method"] == "hann"
        assert set(product["ternary_solvers"]) == {"value", "th", "u"}
        for solver in product["ternary_solvers"].values():
            assert solver["tension"] == 0.25
            assert solver["max_iterations"] == 25
    detached = tmp_path / "detached.tif"
    shutil.copyfile(store.root / product["ternary_raster"], detached)
    with rasterio.open(detached) as rgb:
        assert rgb.crs.to_epsg() == 32631
        assert [band.name for band in rgb.colorinterp] == ["red", "green", "blue", "alpha"]
        assert rgb.nodatavals == (None,) * 4
        assert product["ternary_valid_cells"] == np.count_nonzero(rgb.read(4))
        pixels = rgb.read()
        tags = rgb.tags(ns=provenance.DOMAIN)
        history = provenance.decode(tags["TW_PROVENANCE"], tags["TW_PROVENANCE_ENCODING"])
    assert {"import", "rad concentration", "level", "Radioelement ternary RGB"} <= {
        item["title"] for item in history["steps"]
    }
    replay = ternary_recipe_from_history(history)
    assert replay["steps"][-1] == plan["steps"][-1]
    assert "ratios" not in {step["id"] for step in replay["steps"]}
    repeated, _ = run_survey_job(store, replay)
    repeated_product = repeated["steps"][-1]["details"]
    assert repeated_product["ternary_valid_cells"] == product["ternary_valid_cells"]
    with rasterio.open(store.root / repeated_product["ternary_raster"]) as rgb:
        np.testing.assert_array_equal(rgb.read(), pixels)
