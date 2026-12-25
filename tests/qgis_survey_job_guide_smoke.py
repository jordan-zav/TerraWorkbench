"""Review, save, reload and execute guided chains in a real offscreen QGIS profile."""

import argparse
import csv
import importlib.util
import json
import os
from pathlib import Path
import sys
from tempfile import mkdtemp

from radiometry_example import PARAMETERS, import_example

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "sample_data/synthetic"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", required=True, type=Path)
    parser.add_argument("--images", type=Path)
    args = parser.parse_args()
    run = Path(mkdtemp(prefix="guided-", dir=args.work))
    profile = run / "profile"
    profile.mkdir()
    os.environ.update(QT_QPA_PLATFORM="offscreen", QGIS_CUSTOM_CONFIG_PATH=str(profile),
                      QGIS_AUTH_DB_DIR_PATH=str(profile), NUMBA_NUM_THREADS="2")
    sys.path[:0] = [str(ROOT), str(Path(os.environ["QGIS_PREFIX_PATH"]) / "python/plugins")]
    if extra := os.environ.get("TW_QGIS_DEPS"):
        sys.path.append(extra)
    spec = importlib.util.spec_from_file_location(
        "TerraWorkbench", ROOT / "__init__.py", submodule_search_locations=[str(ROOT)])
    package = importlib.util.module_from_spec(spec)
    sys.modules["TerraWorkbench"] = package
    spec.loader.exec_module(package)

    from qgis.PyQt import sip
    from qgis.PyQt.QtCore import QSettings
    from qgis.PyQt.QtGui import QFont, QFontDatabase
    from qgis.PyQt.QtWidgets import QWidget
    from qgis.core import Qgis, QgsApplication, QgsProject
    from processing.core.Processing import Processing
    from TerraWorkbench.qgis_plugin.provider import TerraWorkbenchProvider

    QSettings.setDefaultFormat(QSettings.Format.IniFormat)
    QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope, str(profile / "settings"))
    QgsApplication.setPrefixPath(os.environ["QGIS_PREFIX_PATH"], True)
    app = QgsApplication([], True, str(profile))
    app.initQgis()
    assert app.platformName() == "offscreen" and Qgis.QGIS_VERSION.split("-", 1)[0] == os.environ.get("TW_QGIS_EXPECTED", "3.44.12")
    if os.name == "nt":
        QFontDatabase.addApplicationFont(str(Path(os.environ["WINDIR"]) / "Fonts/arial.ttf"))
    app.setFont(QFont("Arial", 10))
    Processing.initialize()
    registry = QgsApplication.processingRegistry()
    provider = TerraWorkbenchProvider()
    assert registry.addProvider(provider)
    owner = QWidget()
    owner._dispose = False
    # The optional asynchronous QC-map UI is outside this numerical smoke test.
    owner._close_requested = True
    owner.refresh_channels = lambda: None
    owner.start = lambda compute, done: done(compute(lambda: False, None))
    try:
        result = exercise(owner, run, args.images)
        print(json.dumps(result, indent=2), flush=True)
        print(f"PASS QGIS {Qgis.QGIS_VERSION}", flush=True)
    finally:
        owner._dispose = True
        app.processEvents()
        sip.delete(owner)
        QgsProject.instance().clear()
        registry.removeProvider(provider)
        Processing.deinitialize()
        app.exitQgis()


def exercise(owner, run, images):
    from TerraWorkbench.terraworkbench_core import survey_text_import
    from TerraWorkbench.terraworkbench_core.survey_store import SurveyStore
    from TerraWorkbench.ui.i18n import set_language

    owner.store = SurveyStore(run / "workspace", create=True)
    database = gravity_database(owner.store)
    gravity = gravity_chain(owner, database, images)
    set_language("en")
    database = import_example(owner.store, DATA / "radiometry_workflow.csv", survey_text_import)
    radio = radiometry_chain(owner, database)
    magnetic = magnetics_chain(owner, run)
    return dict(gravity=gravity, radiometry=radio, magnetic=magnetic)


def gravity_database(store):
    from TerraWorkbench.terraworkbench_core.survey_text_import import ColumnSpec, TextImportOptions

    source = DATA / "gravity_workflow.csv"
    with source.open(encoding="utf-8") as stream:
        names = next(csv.reader(stream))
    units = {"x": "m", "y": "m", "time": "s", "ground_height": "m", "observation_height": "m",
             "gravity_mgal": "mGal", "tide_mgal": "mGal", "base_repeat": "1", "control_mask": "1"}
    columns = [ColumnSpec(name, "text" if name == "line" else "float",
                          name if name in ("x", "y", "time", "line") else
                          "height_orthometric" if name == "observation_height" else "",
                          units.get(name, "")) for name in names]
    return store.import_file(source, metadata={"crs": "EPSG:32631"}, text_options=TextImportOptions(columns=columns))


def drive(job, method, actions):
    """Click the real modal buttons, propagating callback assertions to the test."""
    from qgis.PyQt.QtCore import QTimer
    from qgis.PyQt.QtWidgets import QApplication
    from TerraWorkbench.ui.survey_job_templates import ADD
    from TerraWorkbench.ui.survey_sheet import tr

    errors = []
    actions = list(actions)

    def close_remaining():
        # A failed step can open a confirmation; leaving it open would hang the run.
        dialog = QApplication.activeModalWidget()
        if dialog:
            QTimer.singleShot(0, close_remaining)
            dialog.reject()

    def dispatch():
        dialog = QApplication.activeModalWidget()
        try:
            action = actions.pop(0)
            action(dialog)
        except Exception as error:
            errors.append(error)
            close_remaining()
            return
        if dialog and dialog.isVisible():
            errors.append(AssertionError(f"Dialog remained open: {dialog.windowTitle()} "
                                         + " | ".join(label.text() for label in labels(dialog))))
            close_remaining()
        elif actions:
            QTimer.singleShot(0, dispatch)

    job.guided_method.setCurrentIndex(job.guided_method.findData(method))
    QTimer.singleShot(0, dispatch)
    click(job, tr(*ADD))
    if errors:
        raise errors[0]
    assert not actions


def labels(widget):
    from qgis.PyQt.QtWidgets import QLabel
    return widget.findChildren(QLabel)


def click(widget, text):
    from qgis.PyQt.QtWidgets import QPushButton
    matching = [button for button in widget.findChildren(QPushButton)
                if button.text().replace("&", "") == text]
    assert len(matching) == 1 and matching[0].isEnabled(), (text, [b.text() for b in matching])
    matching[0].click()


def fill(dialog, values):
    from qgis.PyQt.QtWidgets import QComboBox, QLineEdit
    for key, value in values.items():
        widget = dialog.parameters[key]
        if isinstance(widget, QComboBox):
            index = widget.findData(value)
            assert index >= 0, (key, value)
            widget.setCurrentIndex(index)
        elif isinstance(widget, QLineEdit):
            widget.setText(str(value))
        else:
            widget.setValue(value)


def approve(operation, values=None, check=None, catalog=None):
    from TerraWorkbench.ui.survey_job_guide import ACCEPT
    from TerraWorkbench.ui.survey_sheet import tr

    def review(dialog):
        assert dialog.operation == operation, (operation, dialog.operation)
        if check:
            check(dialog)
        fill(dialog, values or {})
        for key, value in (catalog or {}).items():
            dialog.filter_editors[key][0].setText(str(value))
        dialog.confirm.setChecked(True)
        click(dialog, tr(*ACCEPT))
    return review


def choose(dialog, source):
    assert not dialog.continue_button.isEnabled()
    dialog.source.setCurrentIndex(dialog.source.findData(source))


def replay(job):
    from TerraWorkbench.ui.survey_job_dialog import SurveyJobDialog
    job.recipe_name.setText("Guided workflow")
    job.save_recipe()
    assert job.plan and job.plan["version"] == 1, job.status.text()
    reloaded = SurveyJobDialog(job.owner, job.database)
    reloaded.recipes.setCurrentIndex(reloaded.recipes.count() - 1)
    reloaded.load_recipe()
    assert reloaded.steps == job.steps
    reloaded.run()
    assert reloaded.last_record and reloaded.last_record["state"] == "complete", reloaded.status.text()
    return reloaded.last_record


def result_arrays(job, step, roles):
    from TerraWorkbench.terraworkbench_core.survey_jobs import read_channels
    channels = [step["channels"][role] for role in roles]
    data = read_channels(job.store, job.database, channels)
    return [data[name] for name in channels]


def gravity_chain(owner, database, images):
    import numpy as np
    from TerraWorkbench.ui.evidence_api import capture_widget
    from TerraWorkbench.ui.i18n import set_language
    from TerraWorkbench.ui.survey_job_dialog import SurveyJobDialog
    from TerraWorkbench.ui.survey_job_guide import ACCEPT, STOP
    from TerraWorkbench.ui.survey_sheet import tr

    continue_label = ("Review selected steps", "Revisar pasos seleccionados", "Revisar etapas selecionadas")

    def select(dialog, *, capture=None):
        choose(dialog, "relative")
        assert not dialog.selection["gravity_complete"][0].isEnabled()
        assert not dialog.selection["microlevel"][0].isEnabled()
        assert "gravity_record" in dialog.selection
        dialog.moving.setChecked(True)
        if capture:
            capture_widget(dialog, images / f"guided-{capture}-list.png", width=790, height=660)
        else:
            dialog.dem = str(DATA / "gravity_dem.tif")
            dialog.refresh()
        assert dialog.selection["microlevel"][0].isEnabled()
        dialog.selection["microlevel"][0].setChecked(True)
        click(dialog, tr(*continue_label))

    if images:
        for language in ("en", "es", "pt"):
            set_language(language)
            preview = SurveyJobDialog(owner, database)
            preview.show()
            assert preview.minimumSizeHint().width() <= 1000

            def captured_step(dialog):
                assert dialog.operation == "gravity_record"
                fill(dialog, dict(drift_mode="repeat", base_gravity=978020, eotvos_sign=1))
                capture_widget(dialog, images / f"guided-{language}-step.png", width=790, height=660)
                assert any(label.text().startswith(tr("Step 1 of ", "Paso 1 de ", "Etapa 1 de ")) for label in labels(dialog))
                assert any(button.text() == tr(*ACCEPT) for button in dialog.buttons.buttons())
                click(dialog, tr(*STOP))

            drive(preview, "gravity", [lambda dialog: select(dialog, capture=language), captured_step])
            assert not preview.steps
            preview.close()
    set_language("en")
    job = SurveyJobDialog(owner, database)

    def absolute(dialog):
        choose(dialog, "absolute")
        assert "gravity_record" not in dialog.selection
        assert not dialog.selection["microlevel"][0].isChecked()
        dialog.reject()

    drive(job, "gravity", [absolute])
    drive(job, "gravity", [
        select,
        approve("gravity_record", dict(drift_mode="repeat", base_gravity=978020, eotvos_sign=1)),
        approve("gravity_normal"), approve("gravity_free_air"), approve("gravity_density"),
        approve("gravity_bouguer", dict(density=2450)), approve("gravity_complete", dict(density=2450)),
        approve("level"), approve("grid", dict(cell_size=25, search_radius=60)),
        approve("microlevel", dict(line_azimuth=90, across_wavelength=75, along_wavelength=250)),
        approve("filter", catalog={"WAVELENGTH": 200}), approve("filter"),
    ])
    residual, regional = job.steps[-1], job.steps[-2]
    assert residual["parameters"]["grid_step"] == regional["parameters"]["grid_step"]
    assert residual["parameters"]["filter_parameters"]["WAVELENGTH"] == 200
    record = replay(job)
    entries = record["steps"]
    value, drift, tide, motion = result_arrays(job, entries[0], ("value", "drift", "tide", "eotvos"))
    np.testing.assert_allclose(value[[0, -1]], 978020, rtol=0, atol=1e-9)
    np.testing.assert_allclose([drift.min(), drift.max(), tide.min(), tide.max()],
                               [0, 1.2, 0.1, 0.16], rtol=0, atol=1e-8)
    assert abs(motion.max() - 374.37) < 0.01
    assert entries[5]["details"]["finite_rows"] == 56
    assert entries[6]["details"]["crossovers"] == 9
    # Cubic gridding keeps the traverses and leaves the control lines out.
    assert entries[7]["details"]["observations"] == 27
    assert entries[-2]["details"]["unit"] == entries[-1]["details"]["unit"] == "mGal"
    return dict(steps=len(entries), bases_mgal=value[[0, -1]].tolist(), eotvos_max_mgal=float(motion.max()))


def radiometry_chain(owner, database):
    import numpy as np
    from osgeo import gdal
    from TerraWorkbench.terraworkbench_core.survey_jobs import read_channels
    from TerraWorkbench.ui.survey_job_dialog import SurveyJobDialog
    from TerraWorkbench.ui.survey_job_guide import DISCARD, SKIP, STOP

    job = SurveyJobDialog(owner, database)

    def raw(dialog):
        choose(dialog, "raw")
        click(dialog, "Review selected steps")

    def published(dialog):
        choose(dialog, "published")
        assert "rad_qc" not in dialog.selection
        assert not dialog.selection["ternary"][0].isChecked()
        assert not dialog.selection["ternary"][0].isEnabled()
        dialog.reject()

    drive(job, "radiometry", [published])

    def skip_background_input(dialog):
        assert dialog.fields["k"].currentData() == "@step1.k"
        click(dialog, STOP[0])

    drive(job, "radiometry", [raw, approve("rad_qc"), lambda dialog: click(dialog, SKIP[0]),
                             skip_background_input, lambda dialog: click(dialog, "Keep accepted steps")])
    assert [step["operation"] for step in job.steps] == ["rad_qc"]
    drive(job, "radiometry", [raw, approve("rad_qc"), lambda dialog: click(dialog, STOP[0]),
                             lambda dialog: click(dialog, DISCARD[0])])
    assert [step["id"] for step in job.steps] == ["step1"]

    def no_automatic_accept(dialog):
        from TerraWorkbench.ui.survey_job_guide import ACCEPT
        click(dialog, ACCEPT[0])
        assert dialog.isVisible()
        assert any("Review and confirm the step first." in label.text() for label in labels(dialog))
        click(dialog, STOP[0])

    drive(job, "radiometry", [raw, no_automatic_accept])
    job = SurveyJobDialog(owner, database)
    phases = ("qc", "live", "background", "radon", "stripping", "height", "concentration", "ratios")
    drive(job, "radiometry", [
        raw, *(approve(f"rad_{phase}", PARAMETERS[phase]) for phase in phases),
        *(approve("level") for _ in range(3)),
        approve("grid", dict(cell_size=50, search_radius=120)),
        approve("grid", dict(cell_size=50, search_radius=120)),
    ])
    record = replay(job)
    entries = record["steps"]
    truth_names = ("true_k", "true_u", "true_th", "true_total")
    truth = read_channels(job.store, job.database, truth_names)
    data = result_arrays(job, entries[6], ("k", "u", "th", "total"))
    worst = {}
    for array, name in zip(data, truth_names):
        np.testing.assert_allclose(array, truth[name], rtol=0, atol=2e-11)
        worst[name] = float(np.max(np.abs(array - truth[name])))
    ternary = gdal.Open(str(job.store.root / entries[-1]["details"]["ternary_raster"]))
    assert ternary.RasterCount == 4
    assert np.any(ternary.GetRasterBand(4).ReadAsArray() == 255)
    return dict(steps=len(entries), samples=len(data[0]), max_absolute_error=worst)


def magnetics_chain(owner, run):
    import numpy as np
    from pyproj import Transformer
    from TerraWorkbench.terraworkbench_core.geomagnetism import evaluate_igrf
    from TerraWorkbench.terraworkbench_core.survey_text_import import ColumnSpec, TextImportOptions
    from TerraWorkbench.ui.survey_job_dialog import SurveyJobDialog

    path = run / "magnetic.csv"
    crs = "EPSG:32631"
    x, y, line, mask = [], [], [], []
    for fixed in (100, 200, 300):
        for control in (0, 1):
            for position in range(0, 401, 50):
                east, north = (fixed, position) if control else (position, fixed)
                x.append(500000 + east)
                y.append(100000 + north)
                line.append(f"{'T' if control else 'L'}{fixed}")
                mask.append(control)
    dates = "2025-01-01"
    lon, lat = Transformer.from_crs(crs, 4326, always_xy=True).transform(x, y)
    main = np.linalg.norm(evaluate_igrf(lon, lat, np.full(len(x), 0.1), dates), axis=0)
    expected = 4 + (np.array(x) - 500000) / 100 + (np.array(y) - 100000) / 100
    disturbance = np.linspace(-2, 2, len(x))
    anomaly = expected + 2 * (1 - np.array(mask))
    observations = main + anomaly + disturbance
    clock = 1419724818 + np.arange(len(x))
    base_path = run / "base.csv"
    with base_path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(("t", "base"))
        writer.writerows(zip(clock, 50000 + disturbance))
    base = owner.store.import_file(base_path, text_options=TextImportOptions(
        columns=[ColumnSpec("t", "float", unit="s"), ColumnSpec("base", "float", unit="nT")]))
    columns = ("x", "y", "line", "control_mask", "time_gps_seconds", "date_iso", "height_ellipsoidal", "tmi")
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(columns)
        writer.writerows(zip(x, y, line, mask, clock,
                             [dates] * len(x), [100] * len(x), observations))
    roles = {"x": "x", "y": "y", "line": "line", "time_gps_seconds": "time", "date_iso": "date",
             "height_ellipsoidal": "height_ellipsoidal"}
    units = {"x": "m", "y": "m", "time_gps_seconds": "s", "height_ellipsoidal": "m", "tmi": "nT"}
    specs = [ColumnSpec(name, "text" if name in ("line", "date_iso") else "float",
                        roles.get(name, ""), units.get(name, "")) for name in columns]
    db = owner.store.import_file(path, metadata={"crs": crs}, text_options=TextImportOptions(columns=specs))
    job = SurveyJobDialog(owner, db)

    def magnetic(dialog):
        assert not dialog.selection["reduction"][0].isEnabled()
        dialog.inclination.setText("-10")
        assert dialog.selection["reduction"][0].isChecked()
        assert "RTE" in dialog.selection["reduction"][1].text()
        assert not dialog.selection["regrid"][0].isEnabled()
        dialog.selection["microlevel"][0].setChecked(True)
        assert dialog.selection["regrid"][0].isChecked()
        click(dialog, "Review selected steps")

    def bind_base(dialog):
        dialog.base_stations = [dict(database_id=base, time="t", value="base", scale="GPS")]

    def cubic_default(dialog):
        assert dialog.parameters["method"].currentData() == "traverse_cubic"
        assert dialog.parameters["working_factor"].value() == 4

    drive(job, "magnetic", [
        magnetic, approve("qc"),
        approve("magnetic", dict(base_reference_mode="specified", base_reference=50000), check=bind_base),
        approve("igrf"), approve("level"),
        approve("grid", dict(cell_size=25), check=cubic_default),
        approve("microlevel", dict(line_azimuth=90, across_wavelength=75, along_wavelength=250)),
        approve("grid", dict(cell_size=25), check=cubic_default), approve("filter"), approve("filter"),
    ])
    assert job.steps[-2]["parameters"]["grid_step"] == job.steps[-3]["id"]
    record = replay(job)
    entries = record["steps"]
    assert entries[4]["details"]["cross_method"] == "cubic"
    assert entries[4]["details"]["working_factor"] == 4
    assert "microlevel" in entries[5]["details"]
    corrected, field = result_arrays(job, entries[2], ("value", "main_field"))
    np.testing.assert_allclose(field, main, rtol=0, atol=1e-8)
    np.testing.assert_allclose(corrected, anomaly, rtol=0, atol=1e-8)
    leveling, = result_arrays(job, entries[3], ("value",))
    # Crossover leveling preserves the network's constant datum.
    np.testing.assert_allclose(leveling - expected, 1, rtol=0, atol=1e-8)

    def duplicate(dialog):
        assert not dialog.selection["igrf"][0].isEnabled()
        assert "already has IGRF removed" in dialog.selection["igrf"][1].text()
        dialog.reject()

    drive(job, "magnetic", [duplicate])
    drive(SurveyJobDialog(owner, db), "magnetic", [duplicate])
    return dict(steps=len(entries), crossings=entries[3]["details"]["crossovers"],
                anomaly_max_error_nt=float(np.max(np.abs(corrected - anomaly))))


if __name__ == "__main__":
    main()
