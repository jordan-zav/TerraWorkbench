"""Offscreen real widgets: wide import, per-sensor fits, replay, maps and grids.

TW_UAV_AUDIT optionally selects the preserved CC0 original public files. No
desktop control and no user profile. All generated evidence is in TW_SESSION.
"""

# QGIS and the plugin package are initialized before host-dependent imports.
# ruff: noqa: E402

from qgis_smoke_fixtures import qgis_smoke_application

import csv
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import time

import numpy as np

ROOT = Path(os.environ["TW_SOURCE"])
SESSION = Path(os.environ["TW_SESSION"]) / ("qgis-"+time.strftime("%Y%m%d_%H%M%S"))
SESSION.mkdir()
spec = importlib.util.spec_from_file_location("TerraWorkbench", ROOT / "__init__.py", submodule_search_locations=[str(ROOT)])
sys.modules[spec.name] = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sys.modules[spec.name])
sys.path.insert(0, str(Path(os.environ["QGIS_PREFIX_PATH"]) / "python/plugins"))
sys.path.extend(filter(None, os.environ.get("TW_QGIS_DEPS", "").split(os.pathsep)))

from qgis.core import QgsApplication, Qgis, QgsProject
from qgis.PyQt.QtCore import QSettings
from qgis.PyQt.QtGui import QFont, QFontDatabase
from qgis.gui import QgsMapCanvas
from processing.core.Processing import Processing

from TerraWorkbench.terraworkbench_core.survey_store import SurveyStore
from TerraWorkbench.terraworkbench_core.survey_text_import import ColumnSpec, TextImportOptions
from TerraWorkbench.terraworkbench_core.survey_jobs import read_channels, create_survey_job, run_survey_job
from TerraWorkbench.ui.survey_workspace_dialog import SurveyWorkspaceDialog
from TerraWorkbench.ui.survey_compensation_dialog import SurveyCompensationDialog, WideSensorDialog
from TerraWorkbench.ui.survey_job_dialog import SurveyJobDialog, SurveyStepDialog
from TerraWorkbench.ui.i18n import set_language
from TerraWorkbench.ui.evidence_api import capture_widget
from TerraWorkbench.qgis_plugin.provider import TerraWorkbenchProvider
from TerraWorkbench.qgis_plugin.survey_compensation_layers import comparison_layers

QSettings.setDefaultFormat(QSettings.Format.IniFormat)
QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope, str(SESSION / "settings"))
def wait():
    deadline = time.monotonic()+600
    while owner.worker is not None and time.monotonic() < deadline:
        app.processEvents()
        time.sleep(.01)
    assert owner.worker is None, "worker timeout"
    assert not errors, errors


def choose(combo, value):
    index = combo.findData(value)
    assert index >= 0, value
    combo.setCurrentIndex(index)


def import_original(store, path, public=False):
    delimiter = "\t" if public else ","
    with path.open(encoding="utf-8-sig") as stream:
        names = next(csv.reader(stream, delimiter=delimiter))
    roles = {"E1": "x", "N1": "y", "height1": "height_ellipsoidal", "MAG_POSIXtime": "time"} if public else {"x1": "x", "y1": "y", "h1": "height_ellipsoidal", "t": "time", "day": "date"}
    columns = [ColumnSpec(n, "text" if n in ("time", "utmzone", "day") else "float", roles.get(n, ""),
                          "s" if roles.get(n) == "time" else "m" if n in ("E", "N", "E1", "E2", "N1", "N2", "height", "height1", "height2", "x1", "x2", "y1", "y2", "h1", "h2") else "" if n == "day" else "nT") for n in names]
    db = store.import_file(path, text_options=TextImportOptions(columns=columns, delimiter=delimiter, time_scale="POSIX", null_values=("", "NaN", "nan")))
    store.configure_geometry(db, "E1" if public else "x1", "N1" if public else "y1", "EPSG:32632")
    return db


def expand(store, db, public=False):
    owner.select_database(store.root, db)
    form = WideSensorDialog(owner, db)
    for row in range(2):
        s = row+1
        mapping = dict(value=f"BT{s}", bx=f"B{s}_1", by=f"B{s}_2", bz=f"B{s}_3", x=f"E{s}", y=f"N{s}", height=f"height{s}", time="MAG_POSIXtime") if public else dict(value=f"v{s}", bx=f"bx{s}", by=f"by{s}", bz=f"bz{s}", x=f"x{s}", y=f"y{s}", height=f"h{s}", time="t")
        for col, key in enumerate(form.keys, 1):
            choose(form.table.cellWidget(row, col), mapping[key.removeprefix("sensor_")])
    form.convert()
    wait()
    assert not form.status.text(), form.status.text()
    result = owner.selected_databases()[0]
    assert result != db
    form.close()
    return result


def calibrate(store, db, method, reference, public=False):
    owner.select_database(store.root, db)
    label = "public" if public else "synthetic" if method == "vector_norm" else "synthetic-tolles"
    for sensor in ("1", "2"):
        form = SurveyCompensationDialog(owner, db)
        choose(form.method, method)
        choose(form.fields["sensor"], "sensor_id")
        form.sensor.setText(sensor)
        form.date.setText("2020-07-30")
        form.reference.setText("CC0 calibration flight; independent stationary base magnitude; low spatial gradient is an experimental assumption, not certified" if public else "Known synthetic 50000 nT independent reference")
        form.reference_nt.setValue(reference)
        form.low_gradient.setChecked(True)
        form.gap.setValue(.1)
        form.fit()
        wait()
        assert form.fit_result is not None, form.status.text()
        form.save(False)
        assert form.status.text().startswith(("Saved", "Guardado", "Salvo")), form.status.text()
        form.review.setChecked(True)
        form.save(True)
        assert form.status.text().startswith(("Saved", "Guardado", "Salvo")), form.status.text()
        for locale in ("en", "es", "pt") if not public else ("es",):
            set_language(locale)
            # Reconstruct the widget to exercise authored translations.
            capture = SurveyCompensationDialog(owner, db)
            capture.sensor.setText(sensor)
            capture.date.setText("2020-07-30")
            choose(capture.method, method)
            capture.gap.setValue(.1)
            capture.reference_nt.setValue(reference)
            capture.reference.setText(form.reference.text())
            capture.low_gradient.setChecked(True)
            capture.display_fit(form.fit_result)
            capture_widget(capture, SESSION / f"{label}-{locale}-sensor{sensor}.png")
            if label == "synthetic" and sensor == "1":
                manual_capture = SESSION / f"manual-{locale}.png"
                capture_widget(capture, manual_capture)
            capture.close()
        form.close()
    set_language("en")


def chain(store, db, stations, name):
    owner.select_database(store.root, db)
    models = [p.relative_to(store.root).as_posix() for p in (store.root/"calibrations").glob("*.json")]
    def step(key, op, channels, **parameters):
        return dict(id=key, operation=op, channels=channels, parameters=parameters)
    geometry = dict(x="sensor_x", y="sensor_y")
    steps = [step("clock", "clock", {"time": "sensor_time"}, scale="POSIX"),
             step("segments", "segments", {**geometry, "time": "@clock.seconds", "group": "sensor_id"}, max_gap_seconds=.1, maximum_turn=45),
             step("comp", "compensation", {"value": "sensor_value", "bx": "sensor_bx", "by": "sensor_by", "bz": "sensor_bz", "time": "@clock.seconds", "sensor": "sensor_id"}, date="2020-07-30", max_gap_seconds=.1, calibrations=models),
             step("base", "magnetic", {"value": "@comp.value", "time": "@clock.seconds", "line": "@segments.line", "sensor": "sensor_id"}, clock="GPS_SECONDS_1980", base_reference_mode="median", corrections={"max_gap_seconds": .1}, **({"base": {"stations": stations, "duplicate_policy": "mean", "maximum_gap_seconds": 2}} if stations else {})),
             step("igrf", "igrf", {**geometry, "value": "@base.corrected", "height": "sensor_height"}, crs="EPSG:32632", date="2020-07-30")]
    # Exact pairing requires a date role; publish an explicit declared day through import.
    for sensor in ("1", "2"):
        steps.append(step("grid"+sensor, "grid", {**geometry, "value": "@igrf.value", "sensor": "sensor_id"}, crs="EPSG:32632", cell_size=5, search_radius=25, neighbours=8, sensor_filter=sensor))
    steps.append(step("gradient", "sensor_gradient", {**geometry, "value": "@comp.value", "height": "sensor_height", "time": "@clock.seconds", "sensor": "sensor_id"}, crs="EPSG:32632", sensor_a="1", sensor_b="2", minimum_baseline=.01, date="2020-07-30"))
    plan = create_survey_job(store, db, steps)
    # Construct and submit the same form used by a non-programming operator.
    form = SurveyJobDialog(owner, db)
    form.steps, form.plan = plan["steps"], plan
    form.update_steps()
    form.recipe_name.setText(name)
    form.save_recipe()
    project = QgsProject.instance()
    previous_layers = set(project.mapLayers())
    form.run()
    wait()
    assert form.last_record, form.status.text()
    record = form.last_record
    assert record["state"] == "complete"
    capture_widget(form, SESSION / (name+"-job.png"))
    form.close()
    map_layers = [layer for key, layer in project.mapLayers().items()
                  if key not in previous_layers and layer.customProperty("terraworkbench/comparison_sensor")]
    assert len(map_layers) >= 4, [layer.name() for layer in map_layers]
    canvas = QgsMapCanvas()
    canvas.resize(1000, 700)
    canvas.setDestinationCrs(map_layers[0].crs())
    for layer in map_layers:
        canvas.setLayers([layer])
        canvas.setExtent(layer.extent())
        canvas.refresh()
        canvas.waitWhileRendering()
        capture_widget(canvas, SESSION / (name+"-map-"+layer.id()+".png"))
    canvas.close()
    # Native recipe/Processing replay, independent from the widget submit.
    import processing
    recipe = store.root / "recipes" / (name+"-recipe.json")
    recipe.write_text(json.dumps(plan, indent=2))
    processing.run("terraworkbench:survey_job", {"WORKSPACE": str(store.root), "RECIPE": str(recipe)})
    # A missing sensor cannot quietly reuse another sensor's model.
    missing = json.loads(json.dumps(plan))
    missing["steps"][2]["parameters"]["calibrations"] = models[:1]
    try:
        run_survey_job(store, missing)
        raise AssertionError("missing calibration accepted")
    except ValueError as error:
        assert "missing" in str(error), error
    layers = comparison_layers(store, db, plan, record["steps"][2], record)
    assert len(layers) == 4
    project.setFileName(str(SESSION / (name+".qgz")))
    assert project.write()
    data = read_channels(store, db, [record["steps"][2]["channels"]["value"], record["steps"][-1]["channels"]["value"]])
    return {"database": db, "rows": len(next(iter(data.values()))), "steps": record["steps"],
            "finite_compensated": int(np.isfinite(data[record["steps"][2]["channels"]["value"]]).sum()),
            "finite_gradient": int(np.isfinite(data[record["steps"][-1]["channels"]["value"]]).sum())}


def import_station(store, path):
    columns = [
        ColumnSpec(name, "float", "time" if name == "t" else "", "s" if name == "t" else "nT")
        for name in ("t", "bx", "by", "bz", "te", "ts", "status")
    ]
    database = store.import_file(path, text_options=TextImportOptions(
        columns=columns, mode="whitespace", header_row=0, data_row=1, time_scale="POSIX",
    ))
    return dict(database_id=database, time="t", vector=["bx", "by", "bz"], scale="POSIX")


def synthetic_stations(store, directory, start):
    stations = []
    for index, offsets in enumerate((np.arange(-1., 4.), np.arange(3., 8.))):
        path = directory / f"base-{index}.A101"
        with path.open("w", encoding="utf-8") as out:
            for offset in offsets:
                out.write(f"{start + offset:.2f} {50000 + offset:.2f} 0 0 0 0 1\n")
        stations.append(import_station(store, path))
    return stations


def exercise():
    import pandas as pd

    target = SESSION / "synthetic"
    target.mkdir()
    store = SurveyStore(target / "workspace", create=True)
    rng = np.random.default_rng(713)
    direction = rng.normal(size=(600, 3))
    direction /= np.linalg.norm(direction, axis=1)[:, None]
    data = {"t": 1596117435+np.arange(600)*.01, "day": ["2020-07-30"]*600}
    for s in (1, 2):
        matrix = np.array([[1+.01*s, 0, 0], [.01*s, 1-.01*s, 0], [-.01, .02, 1.02]])
        observed = np.linalg.solve(matrix, (50000*direction).T).T + [100*s, -50, 20]
        for i, key in enumerate(("bx", "by", "bz")):
            data[key+str(s)] = observed[:, i]
        data["v"+str(s)] = np.linalg.norm(observed, axis=1)
        data["x"+str(s)] = 482000+np.arange(600)%30+(s-1)*.5
        data["y"+str(s)] = 5928000+np.arange(600)//30
        data["h"+str(s)] = np.full(600, 100.)
    source = target / "wide.csv"
    pd.DataFrame(data).to_csv(source, index=False)
    wide = import_original(store, source)
    db = expand(store, wide)
    calibrate(store, db, "vector_norm", 50000)
    report = {"qgis": Qgis.QGIS_VERSION, "platform": app.platformName(), "synthetic": chain(store, db, [], "synthetic")}
    for locale in ("en", "es", "pt"):
        set_language(locale)
        job = SurveyJobDialog(owner, db)
        for operation in ("compensation", "sensor_gradient", "grid"):
            dialog = SurveyStepDialog(job, operation, [])
            capture_widget(dialog, SESSION / (locale+"-step-"+operation+".png"))
            dialog.close()
        wide_dialog = WideSensorDialog(owner, db)
        capture_widget(wide_dialog, SESSION / (locale+"-wide.png"))
        job.close()
        wide_dialog.close()
    set_language("en")
    if os.environ.get("TW_UAV_AUDIT"):
        audit = Path(os.environ["TW_UAV_AUDIT"])
        target = SESSION / "public-uav"
        target.mkdir()
        store = SurveyStore(target / "workspace", create=True)
        sources = []
        def source(name, expected):
            path = audit / "sources" / name
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            assert digest == expected
            sources.append(dict(path=str(path), sha256=digest, license="CC0-1.0", citation="Kulüke 2022, doi:10.7910/DVN/ETDBI9"))
            return path
        cal = source("uav-calibration.dat", "50259eb2acdee7bb652568a14a59e8e6695b193da86f13cbf43e80f95f10ea40")
        flight = source("uav-survey1.dat", "12fe4d828a47ec3003173b73d877e24efe1090d3dd737a61c04fd7ad12549613")
        stations = []
        for hour, digest in ((13, "1a0b09cd3a8513502c6f049511aa481fbae4e81b674610807757b5d761362cd5"), (14, "943291b86a4b7483ab5ff19e5c9e4cc7afd08b83438d382efd11a0a0cdef1a86")):
            path = source(f"uav-base{hour}-retry.A101", digest)
            stations.append(import_station(store, path))
        reference_data = read_channels(store, stations[0]["database_id"], ["bx", "by", "bz"])
        reference = float(np.median(np.linalg.norm(np.column_stack([reference_data[n] for n in ("bx", "by", "bz")]), axis=1)))
        cal_db = expand(store, import_original(store, cal, True), True)
        calibrate(store, cal_db, "tolles_lawson", reference, True)
        flight_db = expand(store, import_original(store, flight, True), True)
        report["public_uav"] = chain(store, flight_db, stations, "public-uav")
        report["sources"] = sources
        report["public_reference_nt"] = reference
        report["public_limit"] = "Published body/scalar channels already calibrated; constant independent station norm is an experimental reference; low spatial gradient not certified. Models accepted for functional replay only, validated=false. No recovery of true field interference coefficients is asserted."
    else:
        target = SESSION / "synthetic-with-base"
        target.mkdir()
        store = SurveyStore(target / "workspace", create=True)
        stations = synthetic_stations(store, target, float(data["t"][0]))
        expanded = expand(store, import_original(store, source))
        calibrate(store, expanded, "tolles_lawson", 50000)
        replay = chain(store, expanded, stations, "synthetic-with-base")
        report["synthetic_with_base"] = replay
        assert replay["rows"] == replay["finite_compensated"] == 1200
        assert replay["finite_gradient"] == 600
        base = replay["steps"][3]["details"]
        assert base["enabled"]["base"] and base["valid_output_rows"] == 1200
        assert base["base"]["unique_timestamps"] == 9 and base["base"]["duplicate_policy"] == "mean"
    (SESSION / "qgis-compensation.json").write_text(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")
    owner.close()


def main():
    global app, owner, errors
    app = QgsApplication([], False, str(SESSION / "qgis-profile"))
    with qgis_smoke_application(app):
        assert app.platformName() == "offscreen"
        assert Qgis.QGIS_VERSION.split("-", 1)[0] == os.environ.get("TW_QGIS_EXPECTED", "3.44.12")
        QFontDatabase.addApplicationFont(str(Path(os.environ["WINDIR"]) / "Fonts/arial.ttf"))
        app.setFont(QFont("Arial", 10))
        Processing.initialize()
        provider = TerraWorkbenchProvider()
        assert app.processingRegistry().addProvider(provider)
        errors = []
        owner = SurveyWorkspaceDialog()
        owner.fail = errors.append
        owner.task_failed = errors.append
        exercise()
    print("QGIS_COMPENSATION_OK", flush=True)


if __name__ == "__main__":
    main()
