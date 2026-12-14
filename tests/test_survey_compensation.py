"""Known interference, identity guards, independent sensors and exact geometry."""

import json

import numpy as np
import pandas as pd
import pytest

from terraworkbench_core.survey_compensation import (
    fit_compensation, normalize_sensor_layout, sensor_gradient,
)
from terraworkbench_core.survey_calibration import save_calibration, load_calibration
from terraworkbench_core.magnetic_compensation import tolles_lawson_design
from terraworkbench_core.survey_store import SurveyStore
from terraworkbench_core.survey_jobs import create_survey_job, run_survey_job, read_channels
from terraworkbench_core.survey_text_import import TextImportOptions, ColumnSpec


def vector_fixture(seed=13):
    rng = np.random.default_rng(seed)
    direction = rng.normal(size=(900, 3))
    direction /= np.linalg.norm(direction, axis=1)[:, None]
    truth = direction * 50000
    matrix = np.array([[1.03, 0, 0], [0.02, 0.97, 0], [-0.01, 0.015, 1.02]])
    offset = np.array([120., -80., 45.])
    observed = np.linalg.solve(matrix, truth.T).T + offset
    frame = pd.DataFrame(observed, columns=["bx", "by", "bz"])
    frame["time"] = np.arange(len(frame)) * .1
    frame["value"] = np.linalg.norm(observed, axis=1)
    return frame, matrix, offset


def fit(frame, method="vector_norm", **extra):
    return fit_compensation(frame, method=method, magnetic_column="value",
                            vector_columns=["bx", "by", "bz"], time_column="time",
                            reference_field_nt=50000., low_gradient_confirmed=True,
                            max_gap_seconds=.3, **extra)


def test_vector_true_coefficients_and_heldout():
    frame, matrix, offset = vector_fixture()
    result, corrected = fit(frame)
    np.testing.assert_allclose(result["model"]["offset_nt"], offset, atol=1e-4)
    # The solver uses the lower triangular norm metric convention.
    np.testing.assert_allclose(result["model"]["matrix"], matrix, atol=1e-7)
    np.testing.assert_allclose(corrected, 50000., atol=1e-4)
    assert result["diagnostics"]["validated"] is False
    assert result["diagnostics"]["orientation_identified"] is False
    from terraworkbench_core.magnetic_compensation import apply_vector_calibration
    unseen, _, _ = vector_fixture(99)
    output, _ = apply_vector_calibration(unseen, result["model"], magnetic_column="value", vector_columns=["bx", "by", "bz"])
    np.testing.assert_allclose(output["value"], 50000, atol=1e-4)


def test_tl_identifiable_true_coefficients():
    time = np.arange(2500) * .05
    b = np.column_stack((np.sin(time*.7)+.3*np.cos(time*1.3),
                         np.cos(time*.9)+.4*np.sin(time*1.7),
                         .7*np.sin(time*1.1)+.5*np.cos(time*.3)))
    b /= np.linalg.norm(b, axis=1)[:, None]
    b *= (50000+1000*np.sin(time*.37))[:, None]
    frame = pd.DataFrame(b, columns=["bx", "by", "bz"])
    frame["time"] = time
    design = tolles_lawson_design(frame, vector_columns=["bx", "by", "bz"], time_column="time", max_gap_seconds=.3)
    centered = design-design.mean(axis=0)
    scale = centered.std(axis=0)
    _, s, vt = np.linalg.svd(centered/scale, full_matrices=False)
    identifiable = s > s[0] * 1e-5
    truth = (vt[identifiable].T @ np.linspace(-4, 6, identifiable.sum())) / scale
    frame["value"] = 50000 + centered @ truth
    result, after = fit(frame, "tolles_lawson", ridge=1e-10)
    estimated = np.asarray(result["model"]["coefficients"])
    np.testing.assert_allclose(vt[identifiable] @ (estimated*scale), vt[identifiable] @ (truth*scale), atol=.006)
    np.testing.assert_allclose(after, 50000, atol=.02)
    assert result["diagnostics"]["rank"] >= 8
    assert len(result["diagnostics"]["term_std"]) == 18


@pytest.mark.parametrize("method", ["vector_norm", "tolles_lawson"])
def test_bad_excitation_rejected(method):
    frame, _, _ = vector_fixture()
    frame[["bx", "by", "bz"]] = [0, 0, 50000]
    with pytest.raises(ValueError, match="coverage|excitation"):
        fit(frame, method)


def test_clock_order_and_cancellation():
    frame, _, _ = vector_fixture()
    frame.loc[10, "time"] = frame.loc[9, "time"]
    with pytest.raises(ValueError, match="clock"):
        fit(frame)
    frame, _, _ = vector_fixture()
    with pytest.raises(InterruptedError):
        fit(frame, canceled=lambda: True)


def test_nearly_planar_ill_conditioned_maneuver_is_rejected():
    frame, _, _ = vector_fixture()
    frame["bz"] *= .0001
    with pytest.raises(ValueError, match="coverage"):
        fit(frame)


def test_gap_diagnostics_and_vector_used_rows_are_exact():
    frame, _, _ = vector_fixture()
    frame.loc[450:, "time"] += 10
    frame.loc[10, "value"] = np.nan
    result, after = fit(frame)
    assert result["samples"] == result["model"]["calibration_rows"] == 899
    assert 10 not in result["used_positions"]
    assert result["diagnostics"]["gaps"] == 1
    assert np.isnan(after[10])


def save(tmp_path, result, sensor="A", accepted=True):
    return save_calibration(tmp_path, result, sensor=sensor, date="2020-07-30",
                            row_ids=result["used_positions"], inputs={"bx": "v1"},
                            reference="independent known 50000 nT", accepted=accepted)


def test_registry_identity_date_scenario_and_row_tampering(tmp_path):
    result, _ = fit(vector_fixture()[0])
    path = save(tmp_path, result)
    assert load_calibration(path, sensor="A", date="2020-07-30")["result"]["kind"] == "compensation"
    for kwargs in ({"sensor": "B", "date": "2020-07-30"}, {"sensor": "A", "date": "2020-07-31"}):
        with pytest.raises(ValueError, match="same sensor"):
            load_calibration(path, **kwargs)
    scenario = save(tmp_path, result, accepted=False)
    with pytest.raises(ValueError, match="scenarios"):
        load_calibration(scenario, sensor="A", date="2020-07-30")
    record = json.loads(path.read_text())
    record["row_ids"][0] = 9999
    path.write_text(json.dumps(record))
    with pytest.raises(ValueError, match="provenance"):
        load_calibration(path, sensor="A", date="2020-07-30")


def test_wide_mapping_preserves_source_and_sensor_ids():
    wide = pd.DataFrame({"t": [1, 2], "raw1": [10, 11], "raw2": [20, 21]})
    out = normalize_sensor_layout(wide, {"001": {"value": "raw1"}, "002": {"value": "raw2"}})
    assert out["sensor_id"].tolist() == ["001", "001", "002", "002"]
    assert out["source_row"].tolist() == [0, 1, 0, 1]
    assert out["value"].tolist() == [10, 11, 20, 21]
    assert list(wide) == ["t", "raw1", "raw2"]
    with pytest.raises(ValueError, match="overwrite"):
        normalize_sensor_layout(wide, {"A": {"raw1": "raw2"}})


def test_job_independent_models_replay_and_missing_sensor(tmp_path):
    frame, _, _ = vector_fixture()
    result, _ = fit(frame)
    store = SurveyStore(tmp_path / "workspace", create=True)
    path_a = save(store.root, result)
    second, _, _ = vector_fixture(91)
    second[["bx", "by", "bz"]] += [100, 30, -20]
    second["value"] = np.linalg.norm(second[["bx", "by", "bz"]], axis=1)
    result_b, _ = fit(second)
    path_b = save(store.root, result_b, "B")
    frame["sensor"], second["sensor"] = "A", "B"
    source = tmp_path / "long.csv"
    pd.concat([frame, second]).to_csv(source, index=False)
    options = TextImportOptions(columns=[ColumnSpec(n, "text" if n == "sensor" else "float", "sensor" if n == "sensor" else "", "s" if n == "time" else "nT") for n in frame])
    db = store.import_file(source, text_options=options)
    step = {"id": "comp", "operation": "compensation", "channels": {n: n for n in frame},
            "parameters": {"date": "2020-07-30", "max_gap_seconds": .3,
                           "calibrations": [p.relative_to(store.root).as_posix() for p in (path_a, path_b)]}}
    plan = create_survey_job(store, db, [step])
    for _ in range(2):
        record, _ = run_survey_job(store, plan)
        output = read_channels(store, db, record["steps"][0]["channels"].values())
        np.testing.assert_allclose(output[record["steps"][0]["channels"]["value"]], 50000, atol=.001)
        assert len(record["steps"][0]["details"]["groups"]) == 2
    step["parameters"]["calibrations"] = [path_a.relative_to(store.root).as_posix()]
    with pytest.raises(ValueError, match="missing.*sensor/date"):
        run_survey_job(store, create_survey_job(store, db, [step]))
    path_a.write_text(path_a.read_text()+" ")
    with pytest.raises(ValueError, match="changed"):
        run_survey_job(store, plan)


def gradient_data():
    return {"value": [10, 20, 14, 28], "sensor": ["A", "A", "B", "B"],
            "date": ["2020-07-30"]*4, "time": [1., 2., 1., 2.],
            "x": [0., 1., 2., 3.], "y": [0.]*4, "height": [100.]*4}


def test_signed_gradient_exact_pairs_and_nulls():
    data = gradient_data()
    out, units, report = sensor_gradient(data, sensor_a="A", sensor_b="B", crs="EPSG:32632")
    np.testing.assert_allclose(out["value"][:2], [2, 4])
    assert np.isnan(out["value"][2:]).all()
    assert units["value"] == "nT/m" and report["pairs"] == 2
    data["time"][3] = 2.1
    out, _, report = sensor_gradient(data, sensor_a="A", sensor_b="B", crs="EPSG:32632")
    assert report["pairs"] == 1 and np.isnan(out["value"][1])


@pytest.mark.parametrize("failure", ["zero", "degrees", "duplicate", "different_day"])
def test_gradient_invalid_geometry_or_pairing(failure):
    data = gradient_data()
    crs = "EPSG:32632"
    if failure == "zero":
        data["x"] = [0.]*4
    elif failure == "degrees":
        crs = "EPSG:4326"
    elif failure == "duplicate":
        data["time"] = [1.]*4
    else:
        data["date"][2:] = ["2020-07-31"]*2
    with pytest.raises(ValueError):
        sensor_gradient(data, sensor_a="A", sensor_b="B", crs=crs)
