"""Offscreen QGIS tests for visual recipe editing and execution."""

import importlib.util
import json
import os
from pathlib import Path
import sys
from time import monotonic

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("qgis.core")

from qgis.core import QgsApplication
from qgis.PyQt import sip
from qgis.PyQt.QtCore import QPoint, QPointF, QRectF, Qt, QTimer
from qgis.PyQt.QtGui import QWheelEvent
from qgis.PyQt.QtTest import QTest
from qgis.PyQt.QtWidgets import QComboBox, QListWidget, QPlainTextEdit, QPushButton

ROOT = Path(__file__).resolve().parents[1]
# The feature worktree does not have the installed plugin's directory name.
if "TerraWorkbench" not in sys.modules:
    spec = importlib.util.spec_from_file_location(
        "TerraWorkbench",
        ROOT / "__init__.py",
        submodule_search_locations=[str(ROOT)],
    )
    plugin = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = plugin
    spec.loader.exec_module(plugin)

from TerraWorkbench.qgis_plugin.qgis_compat import qt_enum  # noqa: E402
from TerraWorkbench.terraworkbench_core import workflow_graph  # noqa: E402
from TerraWorkbench.ui.core_presentation import domain_label, operation_title  # noqa: E402
from TerraWorkbench.ui import core_workflow_graph_dialog as graph_ui  # noqa: E402
from TerraWorkbench.ui.core_workflow_dialog import CoreWorkflowDialog  # noqa: E402
from TerraWorkbench.ui.core_workflow_graph_dialog import CoreWorkflowGraphDialog, _wg  # noqa: E402
from TerraWorkbench.ui.i18n import language, set_language  # noqa: E402


RESPONSE = "potential.layer_response"
RECOVER = "potential.apparent_property"
SAMPLE = ROOT / "sample_data" / "workflows" / "gravity_layer.json"


@pytest.fixture(scope="session")
def app():
    current = QgsApplication.instance()
    if current is not None:
        yield current
        return
    application = QgsApplication([], False)
    application.initQgis()
    yield application
    application.exitQgis()


@pytest.fixture
def dialog(app):
    previous = language()
    instances = []

    def create(locale, cls=CoreWorkflowDialog):
        set_language(locale)
        window = cls()
        instances.append(window)
        return window

    yield create
    for window in instances:
        if window.worker is not None:
            window.cancel()
            window.worker.wait(30000)
            app.processEvents()
        sip.delete(window)
    set_language(previous)


def _wait(window, app):
    deadline = monotonic() + 30
    while window.worker is not None and monotonic() < deadline:
        app.processEvents()
        QTest.qWait(5)
    assert window.worker is None


def _recipe():
    return json.loads(SAMPLE.read_text(encoding="utf-8"))


def test_linked_magnetic_template_and_geotiff(dialog, app, tmp_path):
    from dataclasses import replace
    import hashlib
    import numpy as np
    from osgeo import gdal
    from qgis.core import QgsProject, QgsRasterLayer
    from TerraWorkbench.ui.core_graph_snapshot import RasterBinding

    project = QgsProject.instance()
    raster = ROOT / "sample_data/synthetic/synthetic_magnetic_anomaly.tif"
    original = project.addMapLayer(QgsRasterLayer(str(raster), "Synthetic magnetic anomaly"))
    try:
        window = dialog("en")
        graph = window.graph
        window.load_recipe(SAMPLE.with_name("magnetic_raster_phase.json"))
        name = "magnetic · values"
        assert graph.binding_status(name) == "Pending link"
        graph.bind_source(RasterBinding(original.id(), 1), original.name(), ("values", "spacing"),
                          "values", name=name)
        assert set(graph.bindings) == {name, "magnetic · spacing"}
        assert graph.plan == json.loads(SAMPLE.with_name("magnetic_raster_phase.json").read_text(encoding="utf-8"))
        manual = tmp_path / "manual.npz"
        np.savez(manual, extra=[42])
        window.input_path.setText(str(manual))
        window.output_path.setText(str(tmp_path))
        window.start()
        _wait(window, app)
        assert window.result, window.status.text()
        archive, = tmp_path.glob("inputs_*/inputs.npz")
        provenance = json.loads(archive.with_name("provenance.json").read_text(encoding="utf-8"))
        source = gdal.Open(str(raster))
        with np.load(archive) as arrays:
            np.testing.assert_array_equal(arrays["extra"], [42])
            np.testing.assert_array_equal(arrays[name], source.ReadAsArray()[::-1, :])
            np.testing.assert_array_equal(arrays["magnetic · spacing"], [100, 100])
            assert provenance["sources"][0]["arrays"][name]["sha256"] == hashlib.sha256(arrays[name]).hexdigest()
        sha = hashlib.sha256(archive.read_bytes()).hexdigest()
        assert sha == provenance["sha256"] == graph.run_summary["input_archive_sha256"]
        assert provenance["manual"]["file"] == manual.name
        assert str(tmp_path) not in json.dumps(provenance)
        export = graph.outputs.grid_export
        assert export.button.isEnabled()
        export.choices.setCurrentText("phase_symmetry")
        export.button.click()
        _wait(window, app)
        layer, = [layer for layer in project.mapLayers().values() if layer != original]
        target = gdal.Open(layer.source())
        assert layer.crs() == original.crs()
        assert target.GetGeoTransform() == source.GetGeoTransform()
        from TerraWorkbench.terraworkbench_core.operation_jobs import load_core_job

        phase = load_core_job(Path(window.result["folder"]) / "phase")["result"]["phase_symmetry"]
        np.testing.assert_array_equal(target.ReadAsArray(), phase[::-1, :])
        target = None
        project.removeMapLayer(layer)
        ref, = graph.raster_references["phase"]
        graph.raster_references["phase"] = (replace(ref, shape=(2, 3)),)
        graph.show_outputs()
        assert not export.button.isEnabled()
        assert "matches" in export.button.toolTip()
        np.savez(manual, **{name: [1]})
        window.start()
        _wait(window, app)
        assert "Duplicate input keys" in window.status.text()
        graph.load_plan(graph.plan)
        assert not graph.bindings
    finally:
        project.removeMapLayer(original)


def test_raster_orientation_nodata_and_rejections(dialog, tmp_path):
    import numpy as np
    from osgeo import gdal, osr
    from qgis.core import QgsProject, QgsRasterLayer, QgsRasterRange
    from TerraWorkbench.ui.core_graph_snapshot import RasterBinding

    dialog("en")
    project = QgsProject.instance()

    def raster(name, epsg, transform, band_type, *, user_nodata=False):
        path = str(tmp_path / f"{name}.tif")
        dataset = gdal.GetDriverByName("GTiff").Create(path, 3, 2, 1, band_type)
        dataset.SetGeoTransform(transform)
        spatial_ref = osr.SpatialReference()
        spatial_ref.ImportFromEPSG(epsg)
        dataset.SetProjection(spatial_ref.ExportToWkt())
        band = dataset.GetRasterBand(1)
        band.SetNoDataValue(-999)
        band.WriteArray(np.array([[30, 41, -999], [4, 5, 6]], dtype=float))
        dataset = None
        layer = project.addMapLayer(QgsRasterLayer(path, name))
        try:
            if user_nodata:
                layer.dataProvider().setUserNoDataValue(1, [QgsRasterRange(5, 6, QgsRasterRange.BoundsType.IncludeMin)])
            return RasterBinding(layer.id(), 1).prepare()
        finally:
            project.removeMapLayer(layer)

    transform = (10, 2, 0, 40, 0, -7)
    source = raster("asymmetric", 32618, transform, gdal.GDT_Float32)
    roles = {"values", "spacing"}
    arrays, provenance, reference = source.read(roles, 1024, "step", None)
    np.testing.assert_array_equal(arrays["values"], [[4, 5, 6], [30, 41, np.nan]])
    np.testing.assert_array_equal(arrays["spacing"], [7, 2])
    np.testing.assert_array_equal(reference.storage_order(arrays["values"]), [[30, 41, np.nan], [4, 5, 6]])
    assert provenance["nodata_cells"] == 1
    with_range = raster("nodata_range", 32618, transform, gdal.GDT_Float32, user_nodata=True)
    filtered, provenance, _ = with_range.read(roles, 1024, None, None)
    np.testing.assert_array_equal(filtered["values"], [[4, np.nan, 6], [30, 41, np.nan]])
    assert provenance["nodata_cells"] == 2
    with pytest.raises(ValueError, match="256 MiB"):
        source.read(roles, 20, None, None)
    rotated = raster("rotated", 32618, (10, 2, 1, 40, 0, -7), gdal.GDT_Float32)
    with pytest.raises(ValueError, match="rotation"):
        rotated.read(roles, 1024, None, None)
    geographic = raster("geographic", 4326, transform, gdal.GDT_Float32)
    with pytest.raises(ValueError, match="projected CRS in metres"):
        geographic.read(roles, 1024, "lowpass", None)
    geographic.read(roles, 1024, None, None)
    complex_raster = raster("complex", 32618, transform, gdal.GDT_CFloat32)
    with pytest.raises(ValueError, match="real numeric"):
        complex_raster.read(roles, 1024, None, None)


def test_historical_channel_and_one_line_keep_rows(dialog, tmp_path):
    import numpy as np
    from qgis.PyQt.QtWidgets import QDialog, QDialogButtonBox, QLineEdit
    from TerraWorkbench.terraworkbench_core.survey_store import SurveyStore

    window = dialog("en")
    graph = window.graph
    path = tmp_path / "points.csv"
    path.write_text("line,x,y,mag\n001,10,40,100\n002,11,42,210\n001,12,41,\n", encoding="utf-8")
    store = SurveyStore(tmp_path / "workspace", create=True)
    db = store.import_file(path)
    store.configure_geometry(db, "x", "y", "EPSG:32718", line="line")
    version = next(row["id"] for row in store.channel_versions(db) if row["name"] == "mag")
    appended = tmp_path / "append.csv"
    appended.write_text("line,x,y,mag\n001,50,60,300\n", encoding="utf-8")
    store.append_file(db, appended)
    graph.survey_store = lambda: store

    def select_channel():
        picker, = [child for child in graph.findChildren(QDialog) if child.isVisible()]
        database, channel, versions = picker.findChildren(QComboBox)
        channel.setCurrentText("mag")
        versions.setCurrentText("1")
        picker.findChild(QLineEdit).setText("001")
        picker.findChild(QDialogButtonBox).button(qt_enum(QDialogButtonBox, "StandardButton", "Ok")).click()

    QTimer.singleShot(25, select_channel)
    next(button for button in graph.findChildren(QPushButton) if button.text() == "Add channel…").click()
    assert {role for _, role in graph.bindings.values()} == {"values", "x", "y"}
    sources = {item for item, _ in graph.bindings.values()}
    source, = sources
    assert source.version_id == version
    arrays, provenance, reference = source.read({"values", "x", "y"}, 1024, None, None)
    np.testing.assert_array_equal(arrays["values"], [100, np.nan])
    np.testing.assert_array_equal(arrays["x"], [10, 12])
    np.testing.assert_array_equal(arrays["y"], [40, 41])
    assert provenance["version"] == provenance["columns"]["x"]["version"] == 1
    assert provenance["extent"] == [10, 40, 12, 41]
    assert reference is None


@pytest.mark.parametrize(
    ("locale", "builder", "parameters", "badge"),
    [
        ("en", "Graph builder", "Step & Parameters", "Completed"),
        ("es", "Editor de grafos", "Paso y parámetros", "Completado"),
        ("pt", "Editor de grafos", "Etapa e parâmetros", "Concluído"),
    ],
)
def test_visual_workflow(dialog, app, tmp_path, locale, builder, parameters, badge):
    window = dialog(locale, CoreWorkflowGraphDialog if locale == "pt" else CoreWorkflowDialog)
    graph = window.graph
    assert window.workflow_tabs.tabText(0) == builder
    assert graph.tabs.tabText(0).replace("&&", "&") == parameters
    assert isinstance(window.steps, QListWidget)
    for name in (
        "recipe_path",
        "input_path",
        "output_path",
        "status",
        "run_button",
        "cancel_button",
        "controls",
        "load_recipe",
        "start",
        "cancel",
        "progress",
    ):
        assert getattr(window, name) is not None

    plan = _recipe()
    response, recover = plan["steps"]
    literals = recover["parameters"].copy()
    literals.pop("values")
    graph.add_step(RECOVER, "recover", literals)
    graph.add_step(RESPONSE, "response", response["parameters"])
    assert graph.plan is None
    assert window.recipe_text is None
    graph.search.setText(RESPONSE)
    groups = [graph.palette.topLevelItem(i) for i in range(graph.palette.topLevelItemCount())]
    visible = [group for group in groups if not group.isHidden()]
    assert len(visible) == 1
    assert visible[0].text(0) == domain_label(graph.nodes["response"]["domain"])
    choices = [visible[0].child(i) for i in range(visible[0].childCount())]
    assert [item.text(0) for item in choices if not item.isHidden()] == [operation_title(RESPONSE)]

    edge = graph.connect("response", "recover", "values", ["predicted"])
    assert graph.validation.text() == "1. response → 2. recover"
    assert json.loads(window.recipe_text) == plan
    assert json.loads(graph.recipe_preview.toPlainText()) == plan
    assert window.steps.count() == 2
    assert operation_title(RESPONSE) in window.steps.item(0).text()
    assert not window.recipe_path.text()
    graph.rename_step("response", "renamed")
    assert graph.plan["steps"][1]["parameters"]["values"] == {"$result": ["renamed", "predicted"]}
    graph.rename_step("renamed", "response")
    with pytest.raises(ValueError):
        graph.connect("recover", "response", "values", ["contrast"])
    graph.unwire(edge)
    assert graph.plan is None
    graph.connect("response", "recover", "values", ["predicted"])

    window.resize(900, 640)
    window.show()
    app.processEvents()
    assert window.width() <= 902 and window.height() <= 642
    window.output_path.setText(str(tmp_path))
    window.start()
    _wait(window, app)
    assert window.result is not None, window.status.text()
    assert graph.node_status == {"response": "completed", "recover": "completed"}
    assert graph.cards["recover"].badge.text() == badge
    summary = _wg.inspect_workflow_run(window.result["folder"])
    assert summary == graph.run_summary
    assert summary["status"] == "completed"
    predicted = next(
        array for array in summary["steps"]["response"]["arrays"] if array["name"] == "array_0000"
    )
    assert predicted["shape"] == [3, 3]
    assert predicted["dtype"] == "float64"
    assert predicted["min"] < predicted["max"]
    assert predicted["nbytes"] == 72
    graph.select_node("response")
    assert "float64" in graph.outputs.toPlainText()
    assert "predicted" in graph.outputs.toPlainText()

    window.load_recipe(SAMPLE)
    assert window.recipe_path.text() == str(SAMPLE)
    assert json.loads(window.recipe_text) == plan
    assert len(graph.cards) == 2 and len(graph.wires) == 1
    bad = tmp_path / "duplicate.json"
    bad.write_text('{"steps":[],"steps":[]}', encoding="utf-8")
    with pytest.raises(ValueError):
        window.load_recipe(bad)
    assert json.loads(window.recipe_text) == plan


def test_drag_wire_delete_and_external_array(dialog, app):
    window = dialog("en")
    graph = window.graph
    plan = _recipe()
    response, recover = plan["steps"]
    recover["parameters"].pop("values")
    graph.add_step(RESPONSE, "response", response["parameters"])
    graph.add_step(RECOVER, "recover", recover["parameters"])
    window.show()
    app.processEvents()
    graph.arrange()
    view = graph.view
    start = view.mapFromScene(graph.cards["response"].outputs["predicted"].scenePos())
    end = view.mapFromScene(graph.cards["recover"].inputs["values"].scenePos())
    left = qt_enum(Qt, "MouseButton", "LeftButton")
    QTest.mousePress(view.viewport(), left, pos=start)
    QTest.mouseMove(view.viewport(), end)
    QTest.mouseRelease(view.viewport(), left, pos=end)
    assert len(graph.wires) == 1
    graph.scene.clearSelection()
    graph.wires[0].setSelected(True)
    QTest.keyClick(view, qt_enum(Qt, "Key", "Key_Delete"))
    assert not graph.edges
    external = graph.add_external_array("observations")
    assert external == "$array:observations"
    graph.connect(external, "recover", "values")
    recipe = graph.plan
    assert recipe["steps"][1]["parameters"]["values"] == {"$array": "observations"}
    graph.load_plan(recipe)
    assert graph.plan == recipe
    assert graph.edges[0]["kind"] == "array"


def test_partial_workflow_inspection(dialog, app, tmp_path):
    window = dialog("en")
    plan = _recipe()
    plan["steps"][1]["parameters"]["kind"] = "invalid"
    window.graph.load_plan(plan)
    window.output_path.setText(str(tmp_path))
    window.start()
    _wait(window, app)
    assert window.result is None
    assert window.graph.node_status == {"response": "completed", "recover": "failed"}
    assert window.graph.run_summary["status"] == "partial"
    assert window.graph._run_folder.endswith(".partial")
    assert "response" in window.graph.run_summary["steps"]
    window.graph.select_node("response")
    assert "float64" in window.graph.outputs.toPlainText()


def test_connect_and_edit_in_inspector(dialog, app):
    window = dialog("en")
    graph = window.graph
    plan = _recipe()
    graph.load_plan(plan)
    graph.unwire(graph.edges[0]["id"])
    graph.select_node("recover")

    def choose_ports():
        modal = app.activeModalWidget()
        fields = {field.accessibleName(): field for field in modal.findChildren(QComboBox)}
        fields["Output key or JSON path"].setEditText('["predicted", 0]')
        fields["Target parameter"].setCurrentText("values")
        next(
            button for button in modal.findChildren(QPushButton) if button.text() == "Connect"
        ).click()

    connect = next(
        button
        for button in graph.step_panel.findChildren(QPushButton)
        if button.text() == "Connect…"
    )
    QTimer.singleShot(0, choose_ports)
    connect.click()
    assert graph.edges[0]["output_path"] == ["predicted", 0]
    editor = graph.step_panel.findChild(QPlainTextEdit)
    parameters = json.loads(editor.toPlainText())
    assert "values" not in parameters
    parameters["background"] = 10
    editor.setPlainText(json.dumps(parameters))
    next(
        button
        for button in graph.step_panel.findChildren(QPushButton)
        if button.text() == "Apply parameters"
    ).click()
    compiled = json.loads(window.recipe_text)["steps"][1]["parameters"]
    assert compiled["background"] == 10
    assert compiled["values"] == {"$result": ["response", "predicted", 0]}


@pytest.mark.parametrize("filename", [
    "gravity_layer.json", "magnetic_profile_chain.json", "variogram_kriging_chain.json",
])
def test_core_workflow_samples(dialog, app, tmp_path, filename):
    assert _wg is workflow_graph
    window = dialog("en")
    path = SAMPLE.with_name(filename)
    plan = json.loads(path.read_text(encoding="utf-8"))
    window.load_recipe(path)
    assert window.graph.plan == plan
    assert window.graph.edges == workflow_graph.recipe_to_workflow_graph(plan)["edges"]
    window.output_path.setText(str(tmp_path))
    window.start()
    _wait(window, app)
    assert window.result is not None, window.status.text()
    assert window.graph.run_summary == workflow_graph.inspect_workflow_run(window.result["folder"])
    assert window.graph.run_summary["status"] == "completed"
    assert set(window.graph.node_status.values()) == {"completed"}
    assert not window.graph._pulse_timer.isActive()


@pytest.mark.parametrize("hz, interval", [(60, 17), (120, 8), (144, 7), (180, 6), (240, 4)])
def test_refresh_interval(hz, interval):
    class Screen:
        def refreshRate(self):
            return hz

    class Widget:
        def screen(self):
            return Screen()

    assert graph_ui._refresh_interval_ms(Widget()) == interval
    assert graph_ui._refresh_interval_ms(None, override_hz=hz) == interval


@pytest.mark.parametrize("interval", [1 / 60, 1 / 144, 1 / 240])
def test_pulse_lifecycle_and_cubic_points(dialog, app, monkeypatch, interval):
    window = dialog("en")
    graph = window.graph
    graph.load_plan(_recipe())
    timer = graph._pulse_timer
    graph.running("response")
    assert not timer.isActive()
    window.show()
    app.processEvents()
    assert not timer.isActive()
    now = 0.0
    monkeypatch.setattr(graph_ui, "perf_counter", lambda: now)
    monkeypatch.setattr(graph.view, "_should_animate", lambda widget: widget.isVisible())
    monkeypatch.setattr(graph_ui, "_refresh_interval_ms", lambda widget: 7)
    graph._sync_pulse_timer()
    assert timer.isActive() and timer.interval() == 7
    assert timer.timerType() == qt_enum(Qt, "TimerType", "PreciseTimer")
    graph.running("recover")
    wire = graph.wires[0]
    graph._pulse_phase = 0.0
    previous = wire.pulse_points(0)
    for frame in range(round(0.5 / interval)):
        now = (frame + 1) * interval
        timer.timeout.emit()
        points = wire.pulse_points(graph._pulse_phase)
        assert points == tuple(wire.curve.pointAtPercent(graph._pulse_phase + offset)
                               for offset in (0, 0.5))
        assert all(point.x() > old.x() for point, old in zip(points, previous))
        assert graph._pulse_phase == pytest.approx(now * 0.85)
        previous = points
    assert graph._pulse_phase == pytest.approx(0.425)
    now += 1.0
    timer.timeout.emit()
    assert graph._pulse_phase == pytest.approx(0.51)
    # Exercise the active node and wire painters on the actual viewport.
    assert not graph.view.viewport().grab().isNull()
    graph.finish_execution()
    assert not timer.isActive()
    graph.running("recover")
    graph.finish_execution(failed=True)
    assert not timer.isActive()
    graph.running("recover")
    window.hide()
    assert not timer.isActive()
    window.show()
    assert timer.isActive()
    window.close()
    assert not timer.isActive() and not graph._fit_timer.isActive()


def test_destroying_visible_graph_stops_its_qt_objects(app, monkeypatch):
    window = CoreWorkflowDialog()
    graph = window.graph
    graph.load_plan(_recipe())
    window.show()
    app.processEvents()
    view = graph.view
    monkeypatch.setattr(view, "_should_animate", lambda _widget: True)
    graph.running("recover")
    card = graph.cards["recover"]
    view.animate_layout({card: card.pos() + QPointF(0, 50)})
    view.zoom(1.25)
    timer = graph._pulse_timer
    camera, layout = view._camera_animation, view._layout_animation
    assert timer.isActive()
    assert camera.isActive() and layout.isActive()
    timer_states, animation_states = [], []
    graph.destroyed.connect(lambda: timer_states.append(timer.isActive()))
    view.destroyed.connect(lambda: animation_states.append((camera.isActive(), layout.isActive())))
    sip.delete(window)
    assert timer_states == [False]
    assert animation_states == [(False, False)]
    assert all(sip.isdeleted(obj) for obj in (timer, camera, layout))


def test_layout_glide_camera_and_magnetic_snap(dialog, app, monkeypatch):
    window = dialog("en")
    graph = window.graph
    graph.load_plan(_recipe())
    window.show()
    app.processEvents()
    view = graph.view
    assert not view._should_animate(view)
    source = graph.cards["response"].outputs["predicted"]
    target_card = graph.cards["recover"]
    target = target_card.inputs["values"]
    point = view.mapFromScene(target.scenePos())
    assert view.nearest_input(source, point) is not target  # Already wired.
    graph.unwire(graph.edges[0]["id"])
    source = graph.cards["response"].outputs["predicted"]
    target_card = graph.cards["recover"]
    target = target_card.inputs["values"]
    point = view.mapFromScene(target.scenePos())
    assert view.nearest_input(source, point + QPoint(16, 0)) is target
    assert view.nearest_input(source, point + QPoint(30, 0)) is None
    own_input = graph.cards["response"].inputs["values"]
    assert view.nearest_input(source, view.mapFromScene(own_input.scenePos())) is None
    QTest.mousePress(view.viewport(), qt_enum(Qt, "MouseButton", "LeftButton"),
                     pos=view.mapFromScene(source.scenePos()))
    view._preview_at(point + QPoint(16, 0))
    assert view.snap_target is target
    assert view.preview.path().currentPosition() == target.scenePos()
    QTest.mouseRelease(view.viewport(), qt_enum(Qt, "MouseButton", "LeftButton"),
                       pos=point + QPoint(16, 0))
    assert view.snap_target is None

    target_card = graph.cards["recover"]
    target = target_card.pos()
    start = target + QPointF(0, 160)
    target_card.setPos(start)
    monkeypatch.setattr(view, "_should_animate", lambda _widget: True)
    now = 0.0
    interval_ms = 4
    monkeypatch.setattr(graph_ui, "perf_counter", lambda: now)
    monkeypatch.setattr(graph_ui, "_refresh_interval_ms", lambda widget: interval_ms)
    graph.arrange()
    layout = view._layout_animation
    assert layout.isActive()
    assert layout.timerType() == qt_enum(Qt, "TimerType", "PreciseTimer")
    assert layout.interval() == 4
    now = 0.1
    layout.timeout.emit()
    assert target_card.pos() == start + (target - start) * 0.875
    view._interpolate_layout(0.5)
    assert target_card.pos() == (start + target) / 2
    wire = graph.wires[0]
    assert wire.curve.currentPosition() == target_card.inputs["values"].scenePos() - QPointF(7, 0)
    now = 0.2
    layout.timeout.emit()
    assert target_card.pos() == target and not layout.isActive()
    interval_ms = 8
    now = 0.0
    graph.zoom(100)
    assert view._camera_animation.isActive()
    assert view._camera_animation.interval() == 8
    assert view._camera_animation.timerType() == qt_enum(Qt, "TimerType", "PreciseTimer")
    now = 0.18
    view._camera_animation.timeout.emit()
    assert view.transform().m11() == 3.0
    assert not view._camera_animation.isActive()
    now = 0.0
    graph.zoom(0.001)
    now = 0.18
    view._camera_animation.timeout.emit()
    assert view.transform().m11() == 0.25
    graph.fit()
    graph.hide()
    assert not view._camera_animation.isActive() and not view._layout_animation.isActive()
    assert target_card.pos() == target


def test_wheel_zoom_keeps_cursor_anchor_during_animation(dialog, app, monkeypatch):
    window = dialog("en")
    window.show()
    app.processEvents()
    view = window.graph.view
    view.scene().setSceneRect(QRectF(-2000, -2000, 4000, 4000))
    view.centerOn(0, 0)
    point = view.viewport().rect().center() + QPoint(35, 55)
    origin = view.mapToScene(point)
    event = QWheelEvent(
        QPointF(point), QPointF(view.viewport().mapToGlobal(point)), QPoint(), QPoint(0, 120),
        qt_enum(Qt, "MouseButton", "NoButton"), qt_enum(Qt, "KeyboardModifier", "NoModifier"),
        qt_enum(Qt, "ScrollPhase", "NoScrollPhase"), False,
    )
    monkeypatch.setattr(view, "_should_animate", lambda _widget: True)
    now = 0.0
    monkeypatch.setattr(graph_ui, "perf_counter", lambda: now)
    view.wheelEvent(event)
    view.wheelEvent(event)
    assert event.isAccepted()
    for frame in (60, 120, 180):
        now = frame / 1000
        view._camera_animation.timeout.emit()
        assert (view.mapToScene(point) - origin).manhattanLength() <= 3
    assert view.transform().m11() == 1.25**2


@pytest.mark.parametrize("locale", ("es", "en", "pt"))
def test_export_diagram_button(dialog, tmp_path, monkeypatch, locale):
    from xml.etree import ElementTree

    from qgis.PyQt.QtGui import QImage
    from qgis.PyQt.QtWidgets import QFileDialog
    from TerraWorkbench.ui.core_parameter_schema import parameter_label

    window = dialog(locale, CoreWorkflowGraphDialog)
    graph = window.graph
    assert not graph.diagram_button.isEnabled()
    window.load_recipe(SAMPLE.with_name("magnetic_raster_phase.json"))
    assert graph.diagram_button.isEnabled()
    assert graph.diagram_button.text() == ("Export diagram…" if locale == "en" else "Exportar diagrama…")
    # Export the edited plan even though its raster inputs have yet to be linked.
    graph.nodes["lowpass"]["literal_parameters"]["max_abs_gain"] = 2
    graph.validate()
    for suffix in ("svg", "png"):
        monkeypatch.setattr(QFileDialog, "getSaveFileName",
                            lambda *_, ext=suffix: (str(tmp_path / locale), f"{ext.upper()} (*.{ext})"))
        graph.diagram_button.click()
    svg = (tmp_path / f"{locale}.svg").read_text(encoding="utf-8")
    assert "lowpass.filtered → phase.values" in svg
    root = ElementTree.fromstring(svg)
    texts = ["".join(item.itertext()) for item in root.findall(".//{*}text")]
    visible = " ".join(texts)
    for name in ("wavenumbers_rad_per_m", "sigma_on_f", "noise_threshold", "padding_cells"):
        assert parameter_label(name, locale) + ":" in visible
    assert parameter_label("max_abs_gain", locale) + ": 2" in visible
    assert "lowpass" not in texts and "phase" not in texts
    assert any(path.get("d", "").endswith(" h15") for path in root.findall(".//{*}path"))
    assert not QImage(str(tmp_path / f"{locale}.png")).isNull()
