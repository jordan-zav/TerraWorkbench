"""Spikes, production-line compensation and a declared lag on known signals."""

import numpy as np
import pandas as pd
import pytest

from terraworkbench_core.magnetic_compensation import tolles_lawson_design
from terraworkbench_core.production_compensation import fit_compensation_from_lines
from terraworkbench_core.sensor_despike import despike_sensor
from terraworkbench_core.survey_calibration import save_calibration
from terraworkbench_core.survey_jobs import create_survey_job, read_channels, run_survey_job
from terraworkbench_core.survey_store import SurveyStore
from terraworkbench_core.survey_text_import import ColumnSpec, TextImportOptions

VECTOR = ["bx", "by", "bz"]


def profile(size=600):
    """Two sensors over a sharp anomaly that a moving median would also alter."""
    time = np.arange(size) * .2
    geology = 57000 + 900 / (1 + ((time - 60) / 1.2) ** 2) + 40 * np.sin(time / 9)
    return time, geology, geology + 12 + .4 * np.sin(time / 11)


def test_companion_isolates_the_spike_and_keeps_sharp_geology():
    time, port, starboard = profile()
    raw = port.copy()
    raw[120] += 60
    raw[400:409] -= 450
    cleaned, removed, flags, report = despike_sensor(
        raw, time, np.ones(600), companion=starboard)
    assert np.abs(cleaned - port).max() < .5
    np.testing.assert_allclose(raw - cleaned, removed)
    assert report["repaired_events"] == 2 and report["review_rows"] == 0
    assert flags[404] == 1 and not flags[280:320].any()
    other, _, _, report = despike_sensor(starboard, time, np.ones(600), companion=raw)
    np.testing.assert_array_equal(other, starboard)
    assert report["companion_events"] == 2


def test_single_sensor_long_events_and_line_ends_need_review():
    time, port, _ = profile()
    smooth = 57000 + 40 * np.sin(time / 9)
    raw = smooth.copy()
    raw[200] += 80
    raw[300:340] += 200
    raw[1] += 80
    cleaned, _, flags, report = despike_sensor(raw, time, np.ones(600))
    assert abs(cleaned[200] - smooth[200]) < .5
    assert flags[300] == 2 and flags[1] == 2
    np.testing.assert_array_equal(cleaned[[1, 300, 339]], raw[[1, 300, 339]])
    assert report["review_events"] >= 2 and not report["companion_used"]


def test_despike_never_joins_lines_or_invents_missing_rows():
    time, port, starboard = profile()
    line = np.repeat([1, 2], 300)
    raw = port.copy()
    raw[300:] += 300
    raw[50] = np.nan
    cleaned, _, flags, report = despike_sensor(raw, time, line, companion=starboard)
    assert not flags.any() and report["repaired_events"] == 0
    assert np.isnan(cleaned[50])
    with pytest.raises(ValueError, match="positive"):
        despike_sensor(raw, time, line, minimum_nt=0)


def survey(seed=3, lines=12, size=900):
    """Opposing lines with geology below the band and 18-term interference."""
    rng = np.random.default_rng(seed)
    time, parts = np.arange(size) * .2, []
    for number in range(lines):
        heading = np.deg2rad(55 + 180 * (number % 2))
        swing = [sum(rng.uniform(.004, .02) * np.sin(2 * np.pi * f * time + rng.uniform(0, 6))
                     for f in rng.uniform(.25, 1.2, 4)) for _ in range(3)]
        yaw = heading + swing[0]
        unit = np.column_stack((np.cos(yaw) * .25 + swing[1], np.sin(yaw) * .25 + swing[2],
                                np.full(size, .97)))
        unit /= np.linalg.norm(unit, axis=1)[:, None]
        frame = pd.DataFrame(unit * 57000, columns=VECTOR)
        frame["line"], frame["time"] = number + 1, time + number * 1000
        frame["geology"] = 57000 + 60 * np.sin(2 * np.pi * time / 45 + number) + rng.normal(0, .02, size)
        parts.append(frame)
    frame = pd.concat(parts, ignore_index=True)
    design = np.vstack([tolles_lawson_design(p, vector_columns=VECTOR, time_column="time")
                        for _, p in frame.groupby("line")])
    truth = rng.normal(0, 1, 18) * np.r_[[60] * 3, [60] * 6, [6] * 9]
    frame["interference"] = (design - design.mean(axis=0)) @ truth
    frame["value"] = frame.geology + frame.interference
    return frame


def fit_lines(frame, **extra):
    return fit_compensation_from_lines(frame, magnetic_column="value", vector_columns=VECTOR,
                                       time_column="time", line_column="line", **extra)


def test_production_lines_recover_manoeuvre_and_heading_interference():
    frame = survey()
    result, corrected = fit_lines(frame)
    before = frame.interference.to_numpy()
    after = corrected - frame.geology.to_numpy()
    after -= np.nanmedian(after)
    assert np.nanstd(after) < .35 * before.std()
    forward = (frame.line % 2 == 1).to_numpy()
    # Without a calibration flight part of the heading offset remains for leveling.
    assert abs(after[forward].mean() - after[~forward].mean()) < .5 * abs(
        before[forward].mean() - before[~forward].mean())
    report = result["diagnostics"]
    assert report["heldout_rms_after"] < .3 * report["heldout_rms_before"]
    assert report["validated"] is False and result["model"]["estimation"] == "production_lines"


def test_production_lines_reject_steady_flight_short_lines_and_bad_band():
    frame = survey()
    steady = frame.copy()
    steady[VECTOR] = [1000., 2000., 56000.]
    with pytest.raises(ValueError, match="excitation"):
        fit_lines(steady)
    with pytest.raises(ValueError, match="short"):
        fit_lines(frame[frame.time % 1000 < 30])
    with pytest.raises(ValueError, match="band"):
        fit_lines(frame, band=(2.4, 3.))
    with pytest.raises(InterruptedError):
        fit_lines(frame, canceled=lambda: True)


def test_connected_job_despikes_compensates_and_applies_a_declared_lag(tmp_path):
    frame = survey(lines=8)
    frame["clean"] = frame["value"]
    frame["companion"] = frame["value"] + 5
    frame.loc[1000, "value"] += 90
    frame["sensor"], frame["date"] = "A", "2020-07-30"
    # Store by line in reverse order, so the compensation must restore the clock.
    frame = frame.sort_values(["line", "time"], ascending=[False, True], ignore_index=True)
    source = tmp_path / "raw.csv"
    frame.to_csv(source, index=False)
    text = {"sensor", "date"}
    options = TextImportOptions(columns=[
        ColumnSpec(n, "text" if n in text else "float", n if n in text else "",
                   "s" if n == "time" else "" if n in text or n == "line" else "nT") for n in frame])
    store = SurveyStore(tmp_path / "workspace", create=True)
    database = store.import_file(source, text_options=options)
    result, _ = fit_lines(frame.assign(value=frame.clean))
    path = save_calibration(store.root, result, sensor="A", date="2020-07-30",
                            row_ids=result["used_positions"], inputs={"value": "v1"},
                            reference="production lines", accepted=True)
    nav = {"time": "time", "line": "line"}
    steps = [
        {"id": "spikes", "operation": "despike", "parameters": {"minimum_nt": 10, "ratio": 15},
         "channels": {**nav, "value": "value", "companion": "companion"}},
        {"id": "comp", "operation": "compensation",
         "channels": {"value": "@spikes.value", **{v: v for v in VECTOR}, "time": "time",
                      "sensor": "sensor", "date": "date"},
         "parameters": {"max_gap_seconds": 1, "calibrations": [path.relative_to(store.root).as_posix()]}},
        {"id": "lag", "operation": "magnetic", "channels": {**nav, "value": "@comp.value"},
         "parameters": {"corrections": {"max_gap_seconds": 1}, "clock": "GPS_SECONDS_1980",
                        "known_lag": {"seconds": 1., "evidence": "Lag test"}}},
    ]
    record, _ = run_survey_job(store, create_survey_job(store, database, steps))
    spikes, comp, lag = record["steps"]
    assert spikes["channels"]["value"] == "value_desp" and spikes["details"]["repaired_events"] == 1
    names = [comp["channels"]["value"], lag["channels"]["corrected"], "geology", "line"]
    data = read_channels(store, database, names)
    error = data[names[0]] - data["geology"]
    assert np.std(error - np.median(error)) < .35 * frame.interference.std()
    same = data["line"][5:] == data["line"][:-5]
    np.testing.assert_allclose(data[names[1]][:-5][same], data[names[0]][5:][same], atol=1e-6)
    assert lag["details"]["known_lag"]["evidence"] == "Lag test"
    steps[2]["parameters"]["known_lag"]["evidence"] = " "
    with pytest.raises(ValueError, match="known lag"):
        run_survey_job(store, create_survey_job(store, database, steps))
    fitted = save_calibration(store.root, {"kind": "lag", "lag_seconds": .5, "samples": 6}, sensor="A",
                              date="2020-07-30", row_ids=range(6), inputs={"value": "v1"},
                              reference="repeat pass", accepted=True)
    steps[2]["channels"].update(sensor="sensor", date="date")
    steps[2]["parameters"].update(known_lag={"seconds": 1., "evidence": "Lag test"},
                                  calibrations=[fitted.relative_to(store.root).as_posix()])
    with pytest.raises(ValueError, match="either a known lag"):
        run_survey_job(store, create_survey_job(store, database, steps))
