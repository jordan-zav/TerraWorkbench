"""Offscreen integration tests using real workspace, spectral and SimPEG engines."""

import csv
import json
import os
from pathlib import Path
from time import monotonic, sleep
import uuid

import numpy as np
import pytest
import rasterio
from PySide6.QtCore import QEventLoop, QMimeData, QPoint, QPointF, QTimer, QUrl, Qt
from PySide6.QtGui import QDragEnterEvent, QDropEvent, QFont, QFontDatabase
from PySide6.QtWidgets import QApplication, QFileDialog

from terraworkbench_core import api
from terraworkbench_core.survey_text_import import ColumnSpec, TextImportOptions

from terraworkbench_desktop.main_window import TerraWorkbenchMainWindow
from terraworkbench_desktop.workflows._bridge import raster_history
from terraworkbench_desktop.workflows.grid_filter_dock import GridFilterStackDock, ProvenanceInspectorDialog
from terraworkbench_desktop.workflows.inversion_studio import Inversion3DDialog, InversionViewerDock
from terraworkbench_desktop.workflows.survey_job_studio import ConnectedJobStudioDialog

SAMPLE = Path(__file__).resolve().parents[2] / "sample_data/synthetic"
CRS = "EPSG:32631"


@pytest.fixture(autouse=True)
def workflow_language():
    from terraworkbench_desktop.engine.i18n import translator

    translator.set_language("en")
    yield
    translator.set_language("en")


@pytest.fixture(scope="module")
def app():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    application = QApplication.instance() or QApplication([])
    if not QFontDatabase.families() and os.environ.get("SystemRoot"):
        fonts = Path(os.environ["SystemRoot"]) / "Fonts"
        for name in ("segoeui.ttf", "segoeuib.ttf", "seguisym.ttf"):
            QFontDatabase.addApplicationFont(str(fonts / name))
        application.setFont(QFont("Segoe UI", 10))
    return application


@pytest.fixture(scope="module")
def session(tmp_path_factory):
    work = os.environ.get("TW_WORKFLOW_TEST_ROOT")
    if work:
        folder = Path(work) / uuid.uuid4().hex
        folder.mkdir()
        return folder
    return tmp_path_factory.mktemp("desktop_workflows")


def await_task(task, start):
    loop = QEventLoop()
    results, errors = [], []
    task.completed.connect(results.append)
    task.failed.connect(errors.append)
    task.busy_changed.connect(lambda busy: loop.quit() if not busy else None)
    timer = QTimer()
    timer.setSingleShot(True)
    timer.timeout.connect(task.cancel)
    timer.start(90000)
    start()
    assert task.busy
    loop.exec()
    assert timer.isActive(), "Background task timed out"
    timer.stop()
    assert not errors, errors
    assert len(results) == 1
    return results[0]


def capture(widget, name):
    directory = os.environ.get("TW_WORKFLOW_CAPTURE")
    if directory:
        widget.show()
        QApplication.processEvents()
        assert widget.grab().save(str(Path(directory) / (name + ".png")))


def test_window_locale_theme_and_examples(app, session):
    window = TerraWorkbenchMainWindow()
    window.show()
    assert window.menuBar().actions()[0].text() == "File"
    window.set_language("es")
    assert window.menuBar().actions()[0].text() == "Archivo"
    window.set_language("pt")
    assert window.menuBar().actions()[0].text() == "Arquivo"
    assert window.theme == "dark"
    window.set_theme("light")
    assert window.theme == "light"
    window.set_language("es")
    await_task(window.workspace_task, lambda: window.load_examples(session / "examples"))
    assert window.store.databases()
    assert window.database
    assert window.active_raster.is_file()
    if window.table_model is not None:
        assert type(window.table_model).__name__ == "VirtualSurveyTableModel"
        assert window.table_model.rowCount() > 0
        deadline = monotonic() + 10
        while monotonic() < deadline:
            app.processEvents()
            if (window.database in window.map.layers and window.profile.survey is not None
                    and window.map._rasters):
                break
            # Let the Python workers acquire the GIL while Qt awaits their results.
            sleep(0.01)
        assert window.database in window.map.layers
        assert window.profile.survey.survey_id == window.database
        assert window.map._rasters
    knowledge = window._knowledge()
    knowledge.query.setText("gravedad")
    assert knowledge.results.count() > 0
    capture(knowledge, "knowledge")
    knowledge.close()
    capture(window, "window")
    window.close()


def test_gravity_longman_multibase_bouguer_grid(app, session):
    from terraworkbench_core.survey_job_gravity import _gravity_height_reference

    names = ("x", "y", "time_s", "station_id", "circuit_id", "meter_at_mark_mgal",
             "reading_std_mgal", "MSLZ", "GPSZNAD83")
    units = ("m", "m", "s", "", "", "mGal", "mGal", "m", "m")
    source = session / "network.csv"
    with (SAMPLE / "gravity_multibase.csv").open(newline="", encoding="utf-8") as stream:
        rows = [row for row in csv.reader(stream)][1:]
    rows.append(["500050", "100150", "6000", "single", "C2", "130.5", ".01"])
    with source.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(names)
        for row in rows:
            writer.writerow([*row, "110", "126"])
    store = api.SurveyStore(session / "gravity", create=True)
    database = store.import_file(source, metadata={"crs": CRS}, text_options=TextImportOptions(columns=[
        ColumnSpec(name, "text" if name in ("station_id", "circuit_id") else "float",
                   unit=unit, role=name if name in ("x", "y") else "") for name, unit in zip(names, units)
    ]))
    dialog = ConnectedJobStudioDialog(store, database, discipline="grav", language="es")
    result = dialog.add_step("gravity_record", step_id="record", parameters={
        "drift_mode": "network", "tide_mode": "longman", "tide_epoch": "2026-01-01T12:00:00Z",
        "anchors_mgal": {"A": 978013., "B": 978015.},
    })
    assert result["channels"]["value"] == "meter_at_mark_mgal"
    dialog.add_step("gravity_normal", step_id="normal")
    free_air = dialog.add_step("gravity_free_air", step_id="faa")
    assert free_air["channels"]["value"] == "@record.value"
    assert free_air["channels"]["normal"] == "@normal.value"
    assert free_air["channels"]["height"] == "MSLZ"
    channel = dialog.fields["height"]
    channel.setCurrentIndex(channel.findData("GPSZNAD83"))
    assert _gravity_height_reference(channel.currentData()) == "ellipsoid"
    assert "Datum vertical incompatible" in dialog.datum_warning.text()
    capture(dialog, "gravity-datum")
    channel.setCurrentIndex(channel.findData("MSLZ"))
    assert not dialog.datum_warning.text()
    dialog.add_step("gravity_bouguer", step_id="bouguer")
    grid = dialog.add_step("grid", step_id="grid", parameters={
        "method": "minimum_curvature", "cell_size": 50., "blanking_distance": 100., "max_iterations": 30,
    })
    assert grid["channels"]["value"] == "@bouguer.value"
    emitted = []
    dialog.job_completed.connect(emitted.append)
    output = await_task(dialog.task, dialog.run_job)
    assert emitted == [output]
    record = output["record"]["steps"][0]
    assert record["details"]["tide_model"] == "Longman 1959"
    assert record["details"]["network"]["circuits"] == 2
    assert record["details"]["network"]["anchored_bases"] == 2
    assert record["details"]["network"]["degrees_of_freedom"] > 0
    assert record["details"]["network"]["single_reading_stations"] == ["single"]
    assert dialog.qc_table.rowCount() > len(rows)
    with rasterio.open(output["rasters"][0]) as raster:
        assert raster.units == ("mGal",)
        assert np.isfinite(raster.read(1)).any()
    capture(dialog, "gravity-network-qc")
    dialog.close()


def test_radiometry_hann_and_embedded_rgba_recipe(app, session):
    import sys

    test_path = str(SAMPLE.parents[1] / "tests")
    sys.path.insert(0, test_path)
    try:
        from radiometry_example import import_example, steps
    finally:
        sys.path.remove(test_path)
    from terraworkbench_core import survey_text_import

    store = api.SurveyStore(session / "radiometry", create=True)
    database = import_example(store, SAMPLE / "radiometry_workflow.csv", survey_text_import)
    recipe = steps()
    recipe[-1]["parameters"] = dict(recipe[-1]["parameters"], pre_grid_smooth="hann", ternary_stretch="percentile")
    recipe[-1]["channels"].update(line="line", time="time_s", th="@concentration.th", u="@concentration.u")
    dialog = ConnectedJobStudioDialog(store, database, discipline="rad")
    dialog.set_recipe({"steps": recipe})
    capture(dialog, "radiometry-recipe")
    result = await_task(dialog.task, dialog.run_job)
    grid = result["record"]["steps"][-1]["details"]
    assert grid["pre_grid_smooth"]["method"] == "hann"
    assert grid["ternary_valid_cells"] > 0
    path = result["rasters"][-1]
    with rasterio.open(path) as raster:
        assert raster.count == 4
        assert [item.name for item in raster.colorinterp] == ["red", "green", "blue", "alpha"]
        rgba = raster.read()
        assert np.count_nonzero(rgba[3]) == grid["ternary_valid_cells"]
    inspector = ProvenanceInspectorDialog(path)
    assert set(inspector.branches) == {"K", "eTh", "eU"}
    assert all(branch["sha256"] for branch in inspector.branches.values())
    capture(inspector, "ternary-provenance")
    from copy import deepcopy
    from terraworkbench_desktop.engine.i18n import translator
    from terraworkbench_desktop.workflows._locale import text

    history, branches = deepcopy(inspector.history), deepcopy(inspector.branches)
    for language in ("es", "pt", "en"):
        translator.set_language(language)
        assert inspector.tree.headerItem().text(0) == text("History", language)
        assert inspector.branch_item.text(1) == text("3 branches", language)
        assert inspector.history == history and inspector.branches == branches
        capture(inspector, f"locale-provenance-{language}")
    pinned = dialog.load_ternary_recipe(path)
    assert pinned["steps"][-1]["parameters"]["pre_grid_smooth"] == "hann"
    again = await_task(dialog.task, dialog.run_job)
    with rasterio.open(again["rasters"][-1]) as raster:
        np.testing.assert_array_equal(raster.read(), rgba)


def test_filter_stack_preview_and_geotiff(app, session):
    dock = GridFilterStackDock()
    dock.source.setText(str(SAMPLE / "synthetic_gravity_anomaly.tif"))
    output = session / "stack.tif"
    dock.output.setText(str(output))
    dock.add_filter("UC", {"param": 100.})
    dock.add_filter("1VD")
    preview = await_task(dock.task, lambda: dock.run_stack(preview=True))
    assert np.isfinite(preview).any()
    assert await_task(dock.task, dock.run_stack) == output
    with rasterio.open(output) as raster:
        assert raster.count == 1
        assert "/m" in raster.units[0]
    history = raster_history(output)
    assert [step["title"] for step in history["steps"][-2:]] == [
        "Upward continuation", "First vertical derivative",
    ]
    assert history["product"]["data_sha256"]
    capture(dock, "filter-stack")


def test_simpeg_inversion_viewer_offscreen(app, session):
    from terraworkbench_desktop.workflows.grid_filter_dock import grid_axes, read_grid

    values, geo, _ = read_grid(SAMPLE / "synthetic_gravity_anomaly.tif")
    x, y = grid_axes(geo)
    rows = slice(44, 53, 4)
    xx, yy = np.meshgrid(x[rows], y[rows])
    observed = values[rows, rows].ravel()
    data = session / "inversion-data.npz"
    np.savez(data, xyz=np.column_stack((xx.ravel(), yy.ravel(), np.full(observed.size, 100.))),
             observed=observed, standard_deviation=np.full(observed.size, .1))
    dialog = Inversion3DDialog()
    terrain = session / "terrain.tif"
    from rasterio.transform import from_origin

    with rasterio.open(terrain, "w", driver="GTiff", width=3, height=3, count=1, dtype="float64",
                       crs=geo["crs"], transform=from_origin(x[44] - 200, y[44] + 200, 400, 400)) as raster:
        raster.write(np.zeros((3, 3)), 1)
    dialog.survey_npz.setText(str(data))
    dialog.terrain_file.setText(str(terrain))
    dialog.destination.setText(str(session / "inversion"))
    dialog.crs.setText("EPSG:32718")
    dialog.regional.setCurrentIndex(dialog.regional.findData("median"))
    dialog.options["iterations"].setText("2")
    dialog.options["padding"].setText("1")
    path = await_task(dialog.task, dialog.run)
    assert path.is_file()
    assert "Weighted RMS" in dialog.log.toPlainText()
    capture(dialog, "inversion-simpeg")
    viewer = InversionViewerDock()
    viewer.resize(940, 710)
    viewer.load_result(path)
    assert viewer.model.units["density"] == "g/cm3"
    for index, plane in enumerate(("xy", "xz", "yz")):
        viewer.tabs.setCurrentIndex(index)
        assert not viewer.sections[plane][2].pixmap().isNull()
        capture(viewer, f"inversion-{plane}")
    data = viewer.fit
    np.testing.assert_allclose(data["observed"] - data["predicted"], data["residual"])
    assert np.isfinite(data["wrms"]) and np.isfinite(data["chi2_per_sample"])
    published = []
    viewer.map_requested.connect(published.append)
    for key in ("observed", "predicted", "residual"):
        viewer.publish(key)
    assert [entry["name"] for entry in published] == ["Observed", "Predicted", "Residual"]
    viewer.tabs.setCurrentIndex(3)
    capture(viewer, "inversion-fit")
    viewer.tabs.setCurrentIndex(4)
    assert viewer.iso.scene["voxels"]["points"].size > 0
    assert len(viewer.iso.scene["terrain"].faces) > 0
    viewer.show()
    QApplication.processEvents()
    assert not viewer.iso.grab().isNull()
    capture(viewer, "inversion-isometric")
    from terraworkbench_desktop.engine.i18n import translator
    from terraworkbench_desktop.workflows._locale import text

    model = viewer.model
    density = model.properties["density"].copy()
    for language in ("es", "pt", "en"):
        translator.set_language(language)
        assert viewer.model is model
        np.testing.assert_array_equal(model.properties["density"], density)
        assert viewer.table.horizontalHeaderItem(3).text() == text("Observed", language)
        assert viewer.tabs.tabText(3) == text("Data fit", language)
        assert not viewer.render_task.busy
        assert text("Weighted RMS {value}", language).split("{value}")[0] in dialog.log.toPlainText()


def test_transect_viewer_offscreen_and_live_locale(app, session):
    from terraworkbench_core.inversion_viewer import InversionModel, fit_diagnostics
    from terraworkbench_desktop.engine.i18n import translator

    viewer = InversionViewerDock()
    model = InversionModel([[.5, .5, .5], [1.5, .5, .5]], np.ones((2, 3)),
                           [1, 1], {"density": [2., 4.]}, {"density": "g/cm3"}, "EPSG:32718")
    fit = fit_diagnostics([[.5, .1, 0], [1.5, .1, 0], [.5, 10, 0]],
                          [2, 4, 99], [1.5, 3.5, 0], [.5, .5, 1])
    fit["crs"] = "EPSG:32718"
    viewer.transect.set_result(model, fit, "density", session)
    viewer.transect.tolerance.setValue(.2)
    viewer.transect.set_polyline([[0, 0], [2, 0]])
    assert viewer.transect.profile["observation_id"].tolist() == ["0", "1"]
    viewer.transect.other = InversionModel(model.centers, model.widths, [1, 1],
                                           {"density": [3., 7.]}, {"density": "g/cm3"}, model.crs)
    viewer.transect.apply()
    assert len(viewer.transect.section_axes) == 3
    viewer.transect.select_row(1)
    for language, caption in (("es", "Tolerancia transversal (m)"),
                              ("pt", "Tolerância transversal (m)"),
                              ("en", "Cross-track tolerance (m)")):
        translator.set_language(language)
        assert viewer.transect.form.labelForField(viewer.transect.tolerance).text() == caption
        assert viewer.transect.profile["observation_id"].tolist() == ["0", "1"]
    viewer.close()


def test_transect_desktop_map_capture_and_cursor(app, session):
    from terraworkbench_core.inversion_viewer import InversionModel, fit_diagnostics

    window = TerraWorkbenchMainWindow()
    view = window.viewer.transect
    model = InversionModel([[.5, .5, .5], [1.5, .5, .5]], np.ones((2, 3)),
                           [1, 1], {"density": [2., 4.]}, {"density": "g/cm3"}, "EPSG:32718")
    fit = fit_diagnostics([[.5, .1, 0], [1.5, .1, 0]], [2, 4], [1.5, 3.5], [.5, .5])
    fit["crs"] = model.crs
    window.viewer.model = model
    view.set_result(model, fit, "density", session)
    window.map.add_points(dict(name="Inversion observations", key="synthetic-inversion",
                               xyz=fit["xyz"], values=fit["observed"], crs=model.crs))
    view.tolerance.setValue(.2)
    view.start_capture()
    window.map.world_clicked.emit(0, 0)
    window.map.world_clicked.emit(2, 0)
    assert len(view.profile["row"]) == 2
    view.select_row(1)
    assert window.map._cursor.station_label == "1"
    assert window.map._cursor.x == 1.5
    window.close()


@pytest.mark.parametrize("language", ("en", "es", "pt"))
def test_workflow_locale_open_and_live_preserves_values(app, session, language):
    """Real widgets keep recipes, bindings and JSON text intact across locale changes."""
    from copy import deepcopy
    from PySide6.QtWidgets import QLabel
    from terraworkbench_desktop.engine.i18n import translator
    from terraworkbench_desktop.workflows._locale import text
    from terraworkbench_desktop.workflows.grid_filter_dock import StandaloneGriddingDialog
    from terraworkbench_desktop.workflows.inversion_studio import DepthEstimationDialog
    from terraworkbench_desktop.workflows.knowledge_dialog import KnowledgeBaseDialog
    from terraworkbench_desktop.workflows.survey_job_studio import OPERATIONS

    translator.set_language(language)
    source = session / f"locale-{language}.csv"
    source.write_text("x,y,value\n500000,100000,10\n500100,100100,20\n", encoding="utf-8")
    store = api.SurveyStore(session / f"locale-{language}", create=True)
    database = store.import_file(source, metadata={"crs": CRS}, text_options=TextImportOptions(columns=[
        ColumnSpec("x", "float", unit="m", role="x"), ColumnSpec("y", "float", unit="m", role="y"),
        ColumnSpec("value", "float", unit="nT"),
    ]))
    connected = ConnectedJobStudioDialog(store, database)
    # Exercise every dynamic form, including Mag / Grav / Rad option variants.
    for operation in OPERATIONS:
        connected.add_step(operation)
    for index in range(len(connected.steps)):
        connected.step_list.setCurrentRow(index)
        assert connected._workflow_locale.language == language
    plan = deepcopy(connected.steps)
    pinned = {"schema": "sentinel", "steps": deepcopy(plan)}
    connected.pinned_plan = pinned
    grid = StandaloneGriddingDialog(store, database)
    grid_plan = grid.recipe()
    filters = GridFilterStackDock()
    filters.add_filter("UC", {"param": 150.})
    filters.add_filter("1VD")
    recipe = filters.recipe()
    filters.parameters.setText('{"param": 171.25}')
    source_path = "data/Observed.tif"
    filters.source.setText(source_path)
    filters.run_stack()
    depth = DepthEstimationDialog()
    depth.params.setText("[]")
    depth.run()
    inversion = Inversion3DDialog(store, database)
    inversion.options["depth"].setText("731.25")
    viewer = InversionViewerDock()
    knowledge = KnowledgeBaseDialog()
    widgets = (connected, grid, filters, depth, inversion, viewer, knowledge)
    edits = []
    filters.operator.currentIndexChanged.connect(lambda value: edits.append(("operator", value)))
    filters.parameters.textChanged.connect(lambda value: edits.append(("parameters", value)))
    assert filters.windowTitle() == text("Grid filter stack", language)
    assert depth.windowTitle() == text("Source-depth estimation", language)
    assert knowledge.language.currentData() == language
    assert any(label.text() == text("Depth (m)", language) for label in inversion.findChildren(QLabel))
    for target in ("es", "pt", "en", language):
        translator.set_language(target)
        app.processEvents()
        assert filters.windowTitle() == text("Grid filter stack", target)
        assert filters.stack.item(0).text() == text("Upward continuation", target)
        assert filters.status.text() == text("Choose source and output GeoTIFF paths.", target)
        assert depth.log.toPlainText() == text("Options must be a JSON object.", target)
        assert viewer.tabs.tabText(3) == text("Data fit", target)
        assert knowledge.language.currentData() == target
        assert knowledge.results.count() > 0
        assert connected.steps == plan
        assert connected.pinned_plan is pinned
        assert grid.recipe() == grid_plan
        assert filters.recipe() == recipe
        assert filters.parameters.text() == '{"param": 171.25}'
        assert filters.source.text() == source_path
        assert not edits
        assert inversion.options["depth"].text() == "731.25"
        assert not any(widget.task.busy for widget in (connected, grid, filters, depth, inversion))
        for index in range(len(connected.steps)):
            connected.step_list.setCurrentRow(index)
        assert connected.steps == plan
        capture(filters, f"locale-filters-{target}")
        capture(connected, f"locale-connected-{target}")
        capture(viewer, f"locale-viewer-{target}")
    # A local handbook choice remains supported and follows subsequent global changes.
    knowledge.language.setCurrentIndex(knowledge.language.findData("pt"))
    assert knowledge.language.currentData() == "pt"
    assert translator.language == language
    for widget in widgets:
        widget.close()
        widget.deleteLater()


def test_workflow_catalog_parity_and_external_diagnostics():
    from terraworkbench_desktop.workflows._locale import CATALOG, text
    from terraworkbench_desktop.workflows.survey_job_studio import OPERATIONS, OPTIONS
    from terraworkbench_desktop.workflows.grid_filter_dock import FILTERS

    for source, labels in CATALOG.items():
        assert len(labels) == 3 and all(labels), source
        for language, label in zip(("en", "es", "pt"), labels):
            assert text(source, language) == label
    for title in [*OPERATIONS.values(), *(value[0] for value in FILTERS.values())]:
        assert title in CATALOG or title in ("Theta", "Radon")
    for options in OPTIONS.values():
        for key, specification in options.items():
            label = key.replace("_", " ").capitalize()
            assert label in CATALOG or key in ("a1", "a2", "au", "ath", "bu", "bth", "alpha", "beta", "gamma", "a", "b", "g")
            if isinstance(specification, tuple):
                for _, caption in specification:
                    assert caption in CATALOG or caption in ("Longman 1959", "WGS84", "GRS80", "MSL", "+1", "−1", "IDW", "PCHIP", "Hann", "Savitzky–Golay", "P2–P98")
    for operation in OPERATIONS:
        defaults = {key: spec[0][0] if isinstance(spec, tuple) else spec
                    for key, spec in OPTIONS.get(operation, {}).items()}
        for role in ConnectedJobStudioDialog._roles(operation, defaults):
            label = role.replace("_", " ").capitalize()
            assert label in CATALOG or role in ("x", "y", "k", "u", "th", "radon")
    assert text("ValueError: Add at least one filter.", "es") == "ValueError: Agrega al menos un filtro."
    assert text("SimPEG external diagnostic: solver abc", "pt") == "SimPEG external diagnostic: solver abc"
    assert text("Computing spectrum", "pt") == "Calculando spectrum"
    assert text("1/2  Upward continuation", "es") == "1/2  Continuación ascendente"


@pytest.mark.parametrize(("locale", "title"), [
    ("en", "Open raster…"), ("es", "Abrir ráster…"), ("pt", "Abrir raster…"),
])
def test_open_raster_dialog_uses_menu_language(app, monkeypatch, locale, title):
    window = TerraWorkbenchMainWindow(language=locale)
    calls = []

    def select(parent, caption, directory, file_filter):
        calls.append((parent, caption, directory, file_filter))
        return "", ""

    monkeypatch.setattr(QFileDialog, "getOpenFileName", select)
    window._pick_raster()
    assert calls == [(window, title, "", "GeoTIFF (*.tif *.tiff)")]
    window.close()


def test_window_dispatches_local_drops_off_the_event_loop(app, tmp_path, monkeypatch):
    window = TerraWorkbenchMainWindow()
    grd = tmp_path / "surfer.grd"
    grd.write_bytes(b"DSBB")
    gdb = tmp_path / "survey.gdb"
    gdb.write_bytes(b"!CBD")
    esri = tmp_path / "esri.gdb"
    esri.mkdir()
    archive = tmp_path / "survey.twarchive"
    (archive / "databases").mkdir(parents=True)
    (archive / "databases/samples.parquet").touch()
    (archive / "catalog.sqlite").touch()
    manifest = archive / "archive.json"
    manifest.write_text(json.dumps({
        "format": "TerraWorkbench GDB open archive", "schema_version": 1,
        "database_id": "survey", "parquet_sha256": "0" * 64,
    }), encoding="utf-8")
    (archive / "verification.json").write_text(
        '{"verified":true,"status":"verified"}', encoding="utf-8",
    )
    calls = []
    monkeypatch.setattr(window, "open_raster", lambda path: calls.append(("grid", path)))
    monkeypatch.setattr(window, "_open_dropped_survey", lambda path: calls.append(("survey", path)))
    mime = QMimeData()
    mime.setUrls([QUrl.fromLocalFile(str(esri)), QUrl("https://example.com/survey.gdb")])
    action, buttons, modifiers = Qt.DropAction.CopyAction, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier
    rejected = QDragEnterEvent(QPoint(), action, mime, buttons, modifiers)
    window.dragEnterEvent(rejected)
    assert not rejected.isAccepted()

    mime.setUrls(mime.urls() + [QUrl.fromLocalFile(str(path)) for path in (gdb, manifest, grd, archive)])
    enter = QDragEnterEvent(QPoint(), action, mime, buttons, modifiers)
    drop = QDropEvent(QPointF(), action, mime, buttons, modifiers)
    window.dragEnterEvent(enter)
    window.dropEvent(drop)
    assert enter.isAccepted() and drop.isAccepted()
    assert not calls
    for _ in range(4):
        app.processEvents()
    assert calls == [("survey", gdb), ("survey", manifest), ("grid", grd), ("survey", archive)]
    window.close()


def test_window_attaches_open_archive_when_geosoft_gdb_is_dropped(app, tmp_path, monkeypatch):
    from terraworkbench_core.gdb_archive import convert_database

    class Reader:
        def catalogue(self):
            return {
                "channels": [{"name": "MAG", "dtype": "<f8", "array_width": 1, "dummy": -1e32}],
                "lines": [{"name": "L100", "kind": "traverse", "selected": True}],
            }

        def read(self, _line, _channel):
            return np.array([12., 13.]), (0., 1.)

    gdb = tmp_path / "observations.gdb"
    gdb.write_bytes(b"!CBD")
    archive = tmp_path / "observations.twarchive"
    report = convert_database(Reader(), archive, {"source_path": str(gdb)})
    assert report["verified"], report
    workspace = tmp_path / "workspace"
    window = TerraWorkbenchMainWindow()
    window.open_workspace(workspace, create=True)

    def fail_conversion(*_args):
        pytest.fail("A verified sibling archive should bypass GX")

    monkeypatch.setattr(window, "_convert_dropped_gdb", fail_conversion)
    await_task(window.workspace_task, lambda: window._open_dropped_survey(gdb))
    assert window.store.root == workspace
    assert window.store.databases()[0]["id"] == window.database
    assert window.store.databases()[0]["rows"] == 2
    assert gdb.read_bytes() == b"!CBD"
    window.close()


def test_connected_cubic_and_capped_microleveling(app, session):
    x, y = np.meshgrid(np.arange(0, 450, 5), np.arange(0, 360, 60))
    path = session / "cubic-flight.csv"
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(("x", "y", "mag", "line", "control_mask"))
        writer.writerows(
            (500000 + east, 4600000 + north, np.cos(east / 90 + north / 120), north // 60, 0)
            for east, north in zip(x.ravel(), y.ravel())
        )
    store = api.SurveyStore(session / "cubic-workspace", create=True)
    options = TextImportOptions(columns=[
        ColumnSpec("x", "float", "x", "m"), ColumnSpec("y", "float", "y", "m"),
        ColumnSpec("mag", "float", "magnetic", "nT"), ColumnSpec("line", "integer", "line"),
        ColumnSpec("control_mask", "integer"),
    ])
    database = store.import_file(path, text_options=options)
    store.configure_geometry(database, "x", "y", CRS, line="line")
    dialog = ConnectedJobStudioDialog(store, database, discipline="mag", language="es")
    grid = dialog.add_step("grid")
    assert grid["parameters"]["method"] == "traverse_cubic"
    assert grid["parameters"]["working_factor"] == 4
    grid["parameters"]["cell_size"] = 15.
    micro = dialog.add_step("microlevel")
    assert micro["channels"]["line"] == "line"
    assert micro["parameters"]["maximum_correction"] is None
    assert dialog.parameters["maximum_correction"].placeholderText() == "Automático"
    micro["parameters"].update(line_azimuth=90., along_wavelength=150., across_wavelength=200.)
    payload = await_task(dialog.task, dialog.run_job)
    steps = payload["record"]["steps"]
    assert steps[0]["details"]["cross_method"] == "cubic"
    assert "capped_percent" in steps[1]["details"]["microlevel"]
    assert "muestras topadas" in dialog.status.text()
    dialog.close()
