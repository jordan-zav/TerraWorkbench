"""Jobs publish aligned immutable channel versions and replay reviewed roots."""

import json

import numpy as np
import pytest

from terraworkbench_core.survey_store import SurveyStore
from terraworkbench_core.survey_text_import import ColumnSpec, TextImportOptions
from terraworkbench_core.survey_jobs import (
    create_survey_job,
    run_survey_job,
    read_channels,
    validate_survey_job,
)


@pytest.fixture
def survey(tmp_path):
    source = tmp_path / "source.csv"
    source.write_text(
        "x,y,time,raw,reference,line\n"
        + "".join(
            f"{i % 5},{i // 5},{1596117435 + i},{100 + i},2,L\n" for i in range(30)
        )
    )
    store = SurveyStore(tmp_path / "workspace", create=True)
    options = TextImportOptions(
        columns=[
            ColumnSpec(n, "text" if n == "line" else "float")
            for n in ("x", "y", "time", "raw", "reference", "line")
        ]
    )
    database = store.import_file(source, text_options=options)
    return store, database


def test_connected_correction_qc_and_replay_keep_rows_and_raw(survey):
    store, db = survey
    store.derive(db, "observed", "c('raw')", "nT")
    steps = [
        {
            "id": "clock",
            "operation": "clock",
            "channels": {"time": "time"},
            "parameters": {"scale": "POSIX"},
        },
        {
            "id": "base",
            "operation": "formula",
            "channels": {"value": "observed", "reference": "reference"},
            "parameters": {"expression": "c('value')-c('reference')", "unit": "nT"},
        },
        {
            "id": "qc",
            "operation": "qc",
            "channels": {
                "x": "x",
                "y": "y",
                "value": "@base.value",
                "time": "@clock.seconds",
                "line": "line",
            },
            "parameters": {"maximum_time_gap": 2},
        },
        {
            "id": "correct",
            "operation": "magnetic",
            "channels": {
                "value": "@base.value",
                "time": "@clock.seconds",
                "line": "line",
            },
            "parameters": {"corrections": {"max_gap_seconds": 2}},
        },
    ]
    plan = create_survey_job(store, db, steps)
    first, path = run_survey_job(store, plan)
    second, _ = run_survey_job(store, json.loads(json.dumps(plan)))
    assert first["state"] == second["state"] == "complete"
    a, b = (
        first["steps"][-1]["channels"]["corrected"],
        second["steps"][-1]["channels"]["corrected"],
    )
    values = read_channels(store, db, [a, b, "raw"])
    np.testing.assert_array_equal(values[a], values["raw"] - 2)
    np.testing.assert_array_equal(values[a], values[b])
    assert a != b and len(values[a]) == 30
    assert json.loads(path.read_text())["recipe"] == plan
    store.derive(db, "observed", "c('raw')+1", "nT")
    before = list((store.root / "results").iterdir())
    with pytest.raises(ValueError, match="input versions changed"):
        run_survey_job(store, plan)
    assert before == list((store.root / "results").iterdir())


def test_bad_references_and_failed_job_never_replace_originals(survey):
    store, db = survey
    step = {
        "id": "bad",
        "operation": "formula",
        "channels": {"value": "@future.value"},
        "parameters": {"expression": "c('value')"},
    }
    with pytest.raises(ValueError, match="backward"):
        validate_survey_job(
            {
                "schema": "terraworkbench-survey-job",
                "version": 1,
                "database_id": db,
                "inputs": {"raw": "x"},
                "steps": [step],
            }
        )
    step["channels"] = {"value": "raw"}
    step["parameters"]["expression"] = "c('missing')"
    plan = create_survey_job(store, db, [step])
    before = store.channels(db)
    with pytest.raises(ValueError, match="unbound"):
        run_survey_job(store, plan)
    assert store.channels(db) == before
    manifests = list((store.root / "results").glob("survey_job_*/job.json"))
    assert json.loads(manifests[-1].read_text())["state"] == "failed"


def test_full_grid_is_bounded_and_preserves_invalid_rows(survey):
    store, db = survey
    plan = create_survey_job(
        store,
        db,
        [
            {
                "id": "grid",
                "operation": "grid",
                "channels": {"x": "x", "y": "y", "value": "raw"},
                "parameters": {
                    "crs": "EPSG:32632",
                    "cell_size": 1,
                    "search_radius": 2,
                    "neighbours": 4,
                },
            }
        ],
    )
    record, _ = run_survey_job(store, plan)
    output = record["steps"][0]
    assert output["details"]["observations"] == 30
    values = read_channels(store, db, ["raw", output["channels"]["value"]])
    np.testing.assert_allclose(values["raw"], values[output["channels"]["value"]])
    assert (output["details"]["raster"]).endswith("grid.tif")


@pytest.mark.parametrize("cell, distance", [(1, 0.), (.5, .3)])
def test_connected_gravity_minimum_curvature_grid_and_portable_recipe(survey, cell, distance):
    from terraworkbench_core import provenance

    rasterio = pytest.importorskip("rasterio")
    store, db = survey
    store.derive(db, "gravity", "c('raw')", "mGal")
    plan = create_survey_job(store, db, [{
        "id": "grid", "operation": "grid", "channels": {"x": "x", "y": "y", "value": "gravity"},
        "parameters": {"method": "minimum_curvature", "crs": "EPSG:32632", "cell_size": cell,
                       "blanking_distance": distance, "max_iterations": 25},
    }])
    result, _ = run_survey_job(store, json.loads(json.dumps(plan)))
    details = result["steps"][0]["details"]
    assert details["minimum_curvature"]["max_iterations"] == 25
    with rasterio.open(store.root / details["raster"]) as src:
        tags = src.tags(ns=provenance.DOMAIN)
        history = provenance.decode(tags["TW_PROVENANCE"], tags["TW_PROVENANCE_ENCODING"])
        raster = src.read(1)
        assert src.units == ("mGal",)
    params = history["steps"][-1]["parameters"]
    assert params["method"] == "minimum_curvature" and params["tension"] == 0
    assert params["blanking_distance"] == distance and params["cell_size"] == cell
    assert params["max_iterations"] == 25 and not params["convex_hull"]
    np.testing.assert_allclose(raster[::-1, ::1][::int(1/cell), ::int(1/cell)],
                               np.arange(100, 130).reshape(6, 5), rtol=0, atol=1e-10)
    assert np.isnan(raster).any() == bool(distance)


@pytest.mark.parametrize("source", ["step", "published_channel", "published_raster"])
def test_microlevel_support_sources(survey, source):
    from terraworkbench_core.survey_jobs import published_survey_grids

    store, db = survey
    crs = "EPSG:32632"
    grid = dict(id="grid", operation="grid", channels=dict(x="x", y="y", value="raw"),
                parameters=dict(crs=crs, cell_size=1, search_radius=2, neighbours=4))
    micro = dict(id="micro", operation="microlevel", channels=grid["channels"],
                 parameters=dict(crs=crs, line_azimuth=55, across_wavelength=2, along_wavelength=4))
    if source == "step":
        micro["parameters"]["grid_step"] = "grid"
        plan = create_survey_job(store, db, [grid, micro])
    else:
        previous, _ = run_survey_job(store, create_survey_job(store, db, [grid]))
        if source == "published_raster":
            raster = previous["steps"][0]["details"]["raster"]
            store.record_processing_result(db, {
                "algorithm": "terraworkbench:grid_survey_points",
                "input": dict(database=db, crs=crs, value="raw"),
            }, {"OUTPUT": raster})
        support = published_survey_grids(store, db, crs)[0]
        assert support["observation"] == "raw"
        assert not published_survey_grids(store, db, "EPSG:32633")
        assert not published_survey_grids(store, "foreign", crs)
        micro["parameters"]["published_grid"] = support
        plan = create_survey_job(store, db, [micro])
    record, _ = run_survey_job(store, plan)
    step = record["steps"][-1]
    assert record["state"] == "complete"
    if source != "step":
        assert step["details"]["support_grid"]["sha256"]
        assert step["details"]["support_grid"]["path"] == support["path"]
        with (store.root / support["path"]).open("ab") as artifact:
            artifact.write(b"modified")
        with pytest.raises(ValueError, match="changed after publication"):
            run_survey_job(store, plan)


def test_microlevel_without_support_requires_grid(survey):
    store, db = survey
    with pytest.raises(ValueError, match="No support grid.*Add a grid step"):
        create_survey_job(store, db, [
            dict(id="micro", operation="microlevel", channels=dict(x="x", y="y", value="raw")),
        ])


def test_channel_defaults_prefer_geometry_dates_and_primary_magnetic_outputs():
    from terraworkbench_core.survey_jobs import survey_job_channel_defaults
    from terraworkbench_core.survey_map import MapChannels

    names = ["altlas_heli", "altrad_heli", "ave_diu", "date", "date_iso",
             "east", "gpsz", "north", "rmi_lev", "rmi_lev_correction", "rmi_main_field"]
    rows = [dict(id=name, name=name, unit="nT" if name.startswith(("ave_", "rmi_")) else "",
                 provenance=json.dumps({"step": {"operation": "level"}} if name.startswith("rmi_lev") else {}))
            for name in names]
    detected = MapChannels("east", "north", "EPSG:32632", None, None, None, "date", None)
    defaults = survey_job_channel_defaults(rows, detected, {}, [], "igrf")
    assert [defaults[key] for key in ("x", "y", "height", "date", "value")] == [
        "east", "north", "gpsz", "date_iso", "rmi_lev",
    ]
    previous = [dict(id="leveled", operation="level"), dict(id="gridded", operation="grid")]
    assert survey_job_channel_defaults(rows, detected, {}, previous, "grid")["value"] == "@leveled.value"
    assert survey_job_channel_defaults(rows[:2], detected, {}, [], "igrf")["height"] is None


def test_catalog_recipe_roundtrip_requires_explicit_host(survey):
    store, db = survey
    steps = [
        dict(id="grid", operation="grid", channels={"x":"x", "y":"y", "value":"raw"},
             parameters=dict(crs="EPSG:32632", cell_size=1, search_radius=2, neighbours=4)),
        dict(id="filtered", operation="filter", channels={"x":"x", "y":"y"},
             parameters=dict(crs="EPSG:32632", grid_step="grid",
                             algorithm_id="terraworkbench:decorrugation",
                             filter_parameters={"LINE_AZIMUTH":90., "ORDER":4})),
    ]
    plan = json.loads(json.dumps(create_survey_job(store, db, steps)))
    with pytest.raises(ValueError, match="host grid_filter_runner"):
        run_survey_job(store, plan)
    calls = []

    def host(grid, x, y, crs, algorithm, parameters, folder, canceled):
        calls.append((algorithm, parameters))
        return grid * 2, {"algorithm_id":algorithm, "parameters":parameters}

    record, _ = run_survey_job(store, plan, grid_filter_runner=host)
    assert record["state"] == "complete"
    assert calls == [("terraworkbench:decorrugation", {"LINE_AZIMUTH":90., "ORDER":4})]
    result = record["steps"][-1]
    arrays = read_channels(store, db, ["raw", result["channels"]["value"]])
    np.testing.assert_allclose(arrays[result["channels"]["value"]], arrays["raw"] * 2)
    assert result["details"]["filter_recipe"]["parameters"]["ORDER"] == 4


def test_accepted_heading_dispatch_and_hash_guard(survey):
    from terraworkbench_core.survey_calibration import fit_heading, save_calibration

    store, db = survey
    angle = np.arange(30) * 12.0
    fitted = fit_heading(np.zeros(30), 2 * np.cos(np.deg2rad(angle)), angle)
    path = save_calibration(
        store.root,
        fitted,
        sensor="A",
        date="2020-07-30",
        row_ids=np.arange(30),
        inputs={"raw": "evidence"},
        reference="independent reference",
        accepted=True,
    )
    store.publish_channels(
        db,
        {"azimuth": angle},
        units={"azimuth": "degrees"},
        inputs={
            c["name"]: c["version_id"] for c in store.channels(db) if c["name"] == "raw"
        },
        provenance={"operation": "test"},
    )
    step = {
        "id": "correct",
        "operation": "magnetic",
        "channels": {
            "value": "raw",
            "time": "time",
            "line": "line",
            "azimuth": "azimuth",
        },
        "parameters": {
            "sensor": "A",
            "date": "2020-07-30",
            "calibrations": [path.relative_to(store.root).as_posix()],
        },
    }
    plan = create_survey_job(store, db, [step])
    record, _ = run_survey_job(store, plan)
    name = record["steps"][0]["channels"]["corrected"]
    values = read_channels(store, db, [name, "raw"])
    np.testing.assert_allclose(
        values[name], values["raw"] + 2 * np.cos(np.deg2rad(angle))
    )
    path.write_text(path.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="Calibration changed"):
        run_survey_job(store, plan)


def test_base_station_explicit_duplicate_policy_and_coverage(survey):
    from terraworkbench_core.survey_jobs import prepare_job_base
    from terraworkbench_core.survey_calibration import validate_base_clock

    store, db = survey
    station = {"database_id": db, "time": "time", "value": "raw", "scale": "POSIX"}
    plan = create_survey_job(
        store,
        db,
        [
            {
                "id": "base",
                "operation": "magnetic",
                "channels": {"value": "raw", "time": "time", "line": "line"},
                "parameters": {
                    "base": {"stations": [station, station], "duplicate_policy": "mean"}
                },
            }
        ],
    )
    specification = plan["steps"][0]["parameters"]["base"]
    time, values, details = prepare_job_base(store, specification)
    assert len(time) == 30 and len(values) == 30
    assert np.all(np.diff(time) > 0)
    with pytest.raises(ValueError, match="repeated"):
        prepare_job_base(store, {**specification, "duplicate_policy": "reject"})
    with pytest.raises(ValueError, match="coverage"):
        validate_base_clock(
            [time[0] - 1],
            time,
            survey_clock="GPS_SECONDS_1980",
            base_clock="GPS_SECONDS_1980",
        )


def test_leveling_explicit_controls_and_unconstrained_nulls():
    from terraworkbench_core.survey_job_products import _level

    arrays = {
        "x": np.array([-1, 1, 0, 0, 5, 6.0]),
        "y": np.array([0, 0, -1, 1, 5, 5.0]),
        "value": np.array([10, 10, 12, 12, 30, 30.0]),
        "line": np.array(["L", "L", "C", "C", "U", "U"]),
        "control": np.array([0, 0, 1, 1, 0, 0.0]),
    }
    values, details = _level(arrays, {})
    assert details["crossovers"] == 1 and details["unconstrained_rows"] == 2
    assert details["statistics"]["rms_after"] < 1e-10
    mistie = details["misties"][0]
    assert {mistie["line_a"], mistie["line_b"]} == {"L", "C"}
    assert mistie["x"] == mistie["y"] == 0
    assert abs(mistie["before"]) == 2 and abs(mistie["after"]) < 1e-10
    assert mistie["accepted"] is True
    assert np.isnan(values["value"][-2:]).all()
    with pytest.raises(ValueError, match="Select and accept"):
        _level({**arrays, "control": np.zeros(6)}, {})


def test_leveling_exposes_optional_weight_and_keeps_unconstrained_rows_null():
    from terraworkbench_core.survey_job_products import _level

    arrays = {
        "x": np.array([-1, 1, -1, 1, -1, 1, 0, 0.]),
        "y": np.array([0, 0, 1, 1, 2, 2, -1, 1.5]),
        "value": np.array([10, 10, 20, 20, 25, 25, 15, 15.]),
        "line": np.array(["L1", "L1", "L2", "L2", "L3", "L3", "C", "C"]),
        "control": np.array([0, 0, 0, 0, 0, 0, 1, 1.]),
    }
    historic, _ = _level(arrays, {})
    regularized, details = _level(arrays, {"neighbor_weight": 4})
    assert details["neighbor_pairs_used"] == 1
    assert details["neighbor_weight"] == 4
    assert np.isnan(regularized["value"][4:6]).all()
    assert abs(regularized["correction"][0] - regularized["correction"][2]) < 2
    assert abs(historic["correction"][0] - historic["correction"][2]) > 9


def test_job_inversion_preserves_rows_and_native_model(survey):
    pytest.importorskip("simpeg")
    store, db = survey
    store.publish_channels(
        db,
        {"height": np.full(30, 100.0)},
        units={"height": "m"},
        inputs={
            c["name"]: c["version_id"] for c in store.channels(db) if c["name"] == "raw"
        },
        provenance={"operation": "test"},
    )
    plan = create_survey_job(
        store,
        db,
        [
            {
                "id": "inverse",
                "operation": "inversion",
                "channels": {"value": "raw", "x": "x", "y": "y", "height": "height"},
                "parameters": {
                    "crs": "EPSG:32632",
                    "sigma": 10,
                    "remove_median": True,
                    "options": {
                        "cell_xy": 5,
                        "cell_z": 5,
                        "depth": 10,
                        "padding": 0,
                        "max_cells": 64,
                        "iterations": 1,
                    },
                },
            }
        ],
    )
    record, _ = run_survey_job(store, plan)
    output = record["steps"][0]
    assert output["details"]["observations"] == 30
    with np.load(store.root / output["details"]["model"]) as model:
        assert model["cell_centers"].shape[1] == 3
    values = read_channels(store, db, ["raw", *output["channels"].values()])
    np.testing.assert_allclose(
        values["raw"],
        values[output["channels"]["predicted"]]
        + values[output["channels"]["residual"]],
    )


def test_readable_job_names_collisions_and_provenance(survey):
    store, db = survey
    plan = create_survey_job(store, db, [{"id": "step1", "operation": "formula",
        "channels": {"value": "raw"}, "parameters": {"expression": "c('value')", "unit": "nT"}}])
    for expected in ("raw_calc", "raw_calc_2", "raw_calc_3"):
        record, _ = run_survey_job(store, plan)
        assert record["steps"][0]["channels"]["value"] == expected
        row = next(c for c in store.channels(db) if c["name"] == expected)
        provenance = json.loads(row["provenance"])
        assert provenance["job"] == record["id"]
        assert provenance["inputs"] == plan["inputs"]
    assert not any(c["name"].startswith("job_") for c in store.channels(db))


def test_operation_stems_and_legacy_labels():
    from terraworkbench_core.survey_jobs import _readable_output_name, _channel_display_rows
    for operation, suffix in (("igrf", "igrf"), ("level", "lev"), ("microlevel", "mlev")):
        assert _readable_output_name(operation, "value", {"value": "MagRTC"}) == "MagRTC_" + suffix
    rows = [{"name": "MagRTC", "provenance": "{}"}]
    for job in ("1111111111", "2222222222"):
        rows.extend([
            {"name": f"job_{job}_step1_value", "provenance": json.dumps({"step": {
                "operation": "igrf", "channels": {"value": "MagRTC"}}, "inputs": {"MagRTC": "v1"}})},
            {"name": f"job_{job}_step2_value", "provenance": json.dumps({"step": {
                "operation": "level", "channels": {"value": "@step1.value"}},
                "inputs": {f"job_{job}_step1_value": "v2"}})}])
    original = [dict(row) for row in rows]
    labeled = _channel_display_rows(rows)
    assert [r["display_name"] for r in labeled] == ["MagRTC", "MagRTC_igrf", "MagRTC_igrf_lev", "MagRTC_igrf_2", "MagRTC_igrf_2_lev"]
    assert [{k:v for k,v in r.items() if k != "display_name"} for r in labeled] == original


def test_repeated_segments_reuse_identical_line(survey):
    store, db = survey
    plan = create_survey_job(store, db, [{"id": "step1", "operation": "segments",
        "channels": {"x": "x", "y": "y", "time": "time"},
        "parameters": {"max_gap_seconds": 2, "maximum_turn": 120}}])
    first, _ = run_survey_job(store, plan)
    before = store.channels(db)
    second, _ = run_survey_job(store, plan)
    assert first["steps"][0]["channels"] == second["steps"][0]["channels"]
    assert first["steps"][0]["versions"]["outputs"] == second["steps"][0]["versions"]["outputs"]
    assert store.channels(db) == before


def test_original_line_reused_without_publishing(survey, monkeypatch):
    import terraworkbench_core.survey_jobs as jobs
    store, db = survey
    pin = {c["name"]: c["version_id"] for c in store.channels(db) if c["name"] == "raw"}
    store.publish_channels(db, {"original_line": np.ones(30)}, units={"original_line": "1"},
                           inputs=pin, provenance={"operation": "test"})
    store.configure_geometry(db, "x", "y", "EPSG:32632", line="original_line")
    plan = create_survey_job(store, db, [{"id": "step1", "operation": "segments",
        "channels": {"x": "x", "y": "y", "time": "time"},
        "parameters": {"max_gap_seconds": 2, "maximum_turn": 120}}])
    monkeypatch.setattr(jobs, "_execute", lambda *a, **k: ({"line": np.ones(30)}, {"line": "1"}, {}))
    before = store.channels(db)
    result, path = run_survey_job(store, plan)
    assert result["steps"][0]["channels"] == {"line": "original_line"}
    assert store.channels(db) == before
    assert json.loads(path.read_text())["state"] == "complete"


def test_legacy_display_does_not_mutate_catalogue_or_values(survey):
    import hashlib
    store, db = survey
    pin = {c["name"]: c["version_id"] for c in store.channels(db) if c["name"] == "raw"}
    name = "job_1234567890_step1_value"
    store.publish_channels(db, {name: np.arange(30.)}, units={name: "nT"}, inputs=pin,
        provenance={"operation": "survey_job_step", "job": "1234567890", "step": {
            "id": "step1", "operation": "igrf", "channels": {"value": "raw"}}})
    paths = [store.root / "catalog.sqlite", *store.root.rglob("*.parquet")]
    before = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
    row = next(c for c in store.channels(db) if c["name"] == name)
    assert row["display_name"] == "raw_igrf"
    assert row["name"] == name
    np.testing.assert_array_equal(read_channels(store, db, [name])[name], np.arange(30.))
    assert before == {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}


def test_repeated_chain_counters_only_at_end(survey):
    store, db = survey
    plan = create_survey_job(store, db, [
        {"id": "first", "operation": "formula", "channels": {"value": "raw"},
         "parameters": {"expression": "c('value') + 1"}},
        {"id": "second", "operation": "formula", "channels": {"value": "@first.value"},
         "parameters": {"expression": "c('value') + 2"}}])
    before = read_channels(store, db, ["raw"])["raw"].copy()
    for n in range(1, 4):
        record, _ = run_survey_job(store, plan)
        suffix = "" if n == 1 else f"_{n}"
        assert record["steps"][0]["channels"]["value"] == "raw_calc" + suffix
        name = record["steps"][1]["channels"]["value"]
        assert name == "raw_calc_calc" + suffix
        np.testing.assert_allclose(read_channels(store, db, [name])[name], before + 3)
    np.testing.assert_array_equal(read_channels(store, db, ["raw"])["raw"], before)



def test_traverse_support_reduces_known_line_offsets_without_flattening_geology(tmp_path):
    from terraworkbench_core.microlevel import stripe_rms

    east = np.arange(17) * 250.
    north = np.arange(121) * 50.
    x, y = np.meshgrid(east, north, indexing="ij")
    geology = 40 * np.cos(y / 1200) + 15 * np.cos(x / 1100)
    offset = 8 * (-1.) ** np.arange(len(east))
    samples = [(a, b, int(line), 0, value) for line in range(len(east))
               for a, b, value in zip(x[line], y[line], geology[line] + offset[line])]
    samples.extend((a, north[60], 99, 1, 900.) for a in east)
    source = tmp_path / "lines.csv"
    source.write_text("x,y,line,control,raw\n" + "".join(
        ",".join(map(str, row)) + "\n" for row in samples
    ))
    store = SurveyStore(tmp_path / "workspace", create=True)
    db = store.import_file(source, text_options=TextImportOptions(
        columns=[ColumnSpec(n, "float") for n in ("x", "y", "line", "control", "raw")]
    ))
    geometry = {"x": "x", "y": "y"}
    steps = [
        {"id": "support", "operation": "grid",
         "channels": {**geometry, "value": "raw", "line": "line", "control": "control"},
         "parameters": {"crs": "EPSG:26909", "cell_size": 50, "method": "traverse_pchip"}},
        {"id": "micro", "operation": "microlevel",
         "channels": {**geometry, "value": "raw"},
         "parameters": {"crs": "EPSG:26909", "grid_step": "support", "line_azimuth": 0,
                        "across_wavelength": 1000, "along_wavelength": 1500}},
    ]
    plan = json.loads(json.dumps(create_survey_job(store, db, steps)))
    record, _ = run_survey_job(store, plan)
    support, micro = record["steps"]
    assert record["state"] == "complete"
    assert support["details"]["observations"] == x.size
    with np.load(store.root / support["details"]["grid"]) as uncorrected, \
            np.load(store.root / micro["details"]["grid"]) as corrected:
        before = stripe_rms(uncorrected["values"], 50, 50, 0)
        after = stripe_rms(corrected["values"], 50, 50, 0)
        assert before > 5
        assert after < before * 0.3
        a, b = np.meshgrid(corrected["x"], corrected["y"])
        field = 40 * np.cos(b / 1200) + 15 * np.cos(a / 1100)
        assert np.sqrt(np.nanmean((corrected["values"] - field)**2)) < 3.0

    steps[0]["channels"].pop("control")
    with pytest.raises(ValueError, match="control"):
        create_survey_job(store, db, steps)


def test_capped_microlevel_preserves_observations_and_records_warning(survey):
    store, db = survey
    crs = "EPSG:32632"
    bindings = dict(x="x", y="y", value="raw")
    steps = [
        dict(id="grid", operation="grid", channels=bindings,
             parameters=dict(crs=crs, cell_size=1., search_radius=2., neighbours=4)),
        dict(id="micro", operation="microlevel", channels={**bindings, "line": "line"},
             parameters=dict(crs=crs, grid_step="grid", line_azimuth=55.,
                             across_wavelength=6., along_wavelength=2.,
                             maximum_correction=.2, along_smoothing=1., crossover_rms=0.)),
    ]
    record, _ = run_survey_job(store, create_survey_job(store, db, steps))
    step = record["steps"][-1]
    names = step["channels"]
    data = read_channels(store, db, ["raw", names["value"], names["removed"]])
    removed = data[names["removed"]]
    np.testing.assert_allclose(data[names["value"]], data["raw"] - removed)
    assert np.max(abs(removed)) <= .2
    metrics = step["details"]["microlevel"]
    assert metrics["correction_mean_square"] > 0
    assert metrics["exceeds_crossover_rms"]
    assert "crossover" in step["details"]["warning"]
