"""Offscreen integration tests for the Desktop lineage and Core workflow graphs."""

import json
from pathlib import Path
from time import monotonic, sleep

import numpy as np
import pytest
from PySide6.QtCore import QPoint, QPointF, Qt, QTimer
from PySide6.QtGui import QPainter, QWheelEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QComboBox, QFileDialog, QLineEdit, QMenu, QPushButton

from terraworkbench_core import api
from terraworkbench_core.operations import list_operations
from terraworkbench_core.provenance import build_workspace_lineage_graph
from terraworkbench_desktop.engine.i18n import translator
from terraworkbench_desktop.main_window import TerraWorkbenchMainWindow
from terraworkbench_desktop.views import lineage_graph_dialog
from terraworkbench_desktop.views.lineage_graph_dialog import GraphWire, WorkspaceLineageDialog
from terraworkbench_desktop.workflows import core_workflow_studio
from terraworkbench_desktop.workflows.core_workflow_studio import CoreWorkflowStudioDialog

from test_workflows_qt import app as app, await_task

_SAMPLES = Path(__file__).resolve().parents[2] / "sample_data/workflows"


@pytest.fixture(autouse=True)
def language():
    translator.set_language("en")
    yield
    translator.set_language("en")


@pytest.fixture
def survey(tmp_path):
    source = tmp_path / "survey.csv"
    source.write_text("x,y,magnetic,gravity\n500000,100000,8,3\n500025,100025,4,2\n",
                      encoding="utf-8")
    store = api.SurveyStore(tmp_path / "workspace", create=True)
    database = store.import_file(source, metadata={"crs": "EPSG:32631"})
    return store, database


def _select(dialog, node_id):
    dialog.scene.clearSelection()
    dialog.cards[node_id].setSelected(True)


def _wait(app, condition):
    deadline = monotonic() + 8
    while monotonic() < deadline:
        app.processEvents()
        if condition():
            return
        sleep(0.01)
    pytest.fail("The desktop workspace job did not open the graph.")


def _recipes(filename="gravity_layer.json"):
    return json.loads((_SAMPLES / filename).read_text(encoding="utf-8"))


def _field(dialog, name):
    return next(field for field in dialog.node_scroll.widget().findChildren(QLineEdit)
                if field.accessibleName() == name)


def test_workspace_lineage_channels_and_log(app, survey):
    store, database = survey
    graph = build_workspace_lineage_graph(store, database)
    magnetic = next(node for node in graph["nodes"] if node.get("channel") == "magnetic")
    gravity = next(node for node in graph["nodes"] if node.get("channel") == "gravity")
    magnetic.update(parameters={"cutoff": 2}, warnings=["Recorded warning"], log="logs/step.log")
    gravity["log"] = ""
    log = store.root / "logs" / "step.log"
    log.parent.mkdir(exist_ok=True)
    log.write_text("Recorded step", encoding="utf-8")
    dialog = WorkspaceLineageDialog(graph, store.root, initial_channel="magnetic")
    dialog.show()
    assert dialog.channels.currentData() == "magnetic"
    assert set(dialog.cards) == {magnetic["id"], graph["root"]}
    assert any(isinstance(item, GraphWire) for item in dialog.scene.items())
    assert "Recorded warning" in dialog.details.toPlainText()
    assert "cutoff" in dialog.details.toPlainText()
    assert dialog.log.toPlainText() == "Recorded step"
    for lang, all_channels, details, heading in (
        ("en", "All channels", "Details", "Metadata and units"),
        ("es", "Todos los canales", "Detalles", "Metadatos y unidades"),
        ("pt", "Todos os canais", "Detalhes", "Metadados e unidades"),
    ):
        translator.set_language(lang)
        assert dialog.channels.itemText(0) == all_channels
        assert dialog.channels.currentData() == "magnetic"
        assert dialog.tabs.tabText(0) == details
        assert heading in dialog.details.toPlainText()
    dialog.channels.setCurrentIndex(0)
    assert len(dialog.cards) == len(graph["nodes"])
    dialog.channels.setCurrentIndex(dialog.channels.findData("gravity"))
    assert dialog.log.toPlainText() == "Sem registro."
    dialog.close()


def test_workflow_canvas_wires_parameters_and_run(app, tmp_path):
    dialog = CoreWorkflowStudioDialog()
    dialog.show()
    groups = [dialog.palette.topLevelItem(i) for i in range(dialog.palette.topLevelItemCount())]
    operation_ids = [group.child(i).text(0) for group in groups for i in range(group.childCount())]
    assert sorted(operation_ids) == sorted(operation["id"] for operation in list_operations())
    dialog.search.setText("potential.layer_response")
    visible = [item.text(0) for group in dialog._domains.values() if not group.isHidden()
               for i in range(group.childCount()) if not (item := group.child(i)).isHidden()]
    assert visible == ["potential.layer_response"]

    source, target = _recipes()["steps"]
    array = dialog.add_external_array("observations")
    source_values = source["parameters"].pop("values")
    target["parameters"].pop("values")
    # Start with the consumer first to verify that wiring changes the compiled order.
    dialog.add_operation(target["operation"], step_id="recover", parameters=target["parameters"])
    dialog.add_operation(source["operation"], step_id="response", parameters=source["parameters"])
    dialog.connect_ports(array, "response", "values")
    dialog.auto_arrange()
    app.processEvents()
    assert dialog.recipe is None
    assert not dialog.run_button.isEnabled()

    # Drag a real result socket to an input through the QGraphicsView viewport.
    start = dialog.view.mapFromScene(dialog.cards["response"].outputs["predicted"].scenePos())
    end = dialog.view.mapFromScene(dialog.cards["recover"].inputs["values"].scenePos())
    viewport = dialog.view.viewport()
    assert viewport.rect().contains(start) and viewport.rect().contains(end)
    QTest.mousePress(viewport, Qt.MouseButton.LeftButton, pos=start)
    target_port = dialog.cards["recover"].inputs["values"]
    near = end - QPoint(15, 0)
    QTest.mouseMove(viewport, end - QPoint(24, 0))
    assert dialog.view._snap_target is None
    QTest.mouseMove(viewport, near)
    assert dialog.view._snap_target is target_port
    assert target_port.magnetic
    assert dialog.view._preview.path().pointAtPercent(1) == target_port.scenePos()
    QTest.mouseMove(viewport, end - QPoint(24, 0))
    assert not target_port.magnetic
    QTest.mouseRelease(viewport, Qt.MouseButton.LeftButton, pos=near)
    assert dialog.view._snap_target is dialog.view._preview is None
    assert len(dialog.edges) == 2
    assert [step["id"] for step in dialog.recipe["steps"]] == ["response", "recover"]
    assert dialog.recipe["steps"][1]["parameters"]["values"] == {"$result": ["response", "predicted"]}
    assert dialog.cards["recover"].wires
    wire = dialog.cards["recover"].wires[0][0]
    original = wire.path().pointAtPercent(1)
    dialog.cards["recover"].moveBy(40, 20)
    assert wire.path().pointAtPercent(1) != original

    _select(dialog, "response")
    spacing = _field(dialog, "spacing")
    spacing.selectAll()
    QTest.keyClicks(spacing, "bad")
    assert dialog.recipe is None and "spacing" in dialog.validation.text()
    spacing.selectAll()
    QTest.keyClicks(spacing, "[25, 25]")
    assert dialog.recipe["steps"][0]["parameters"]["spacing"] == [25, 25]
    id_field = dialog.node_scroll.widget().findChild(QLineEdit, "workflowStepId")
    id_field.setText("predict")
    id_field.editingFinished.emit()
    assert dialog.recipe["steps"][1]["parameters"]["values"] == {"$result": ["predict", "predicted"]}
    assert json.loads(dialog.recipe_json.toPlainText()) == dialog.recipe

    npz = tmp_path / "input.npz"
    np.savez(npz, observations=source_values)
    dialog.input_npz.setText(str(npz))
    dialog.output_folder.setText(str(tmp_path))
    result = await_task(dialog.task, dialog.run_button.click)
    inspection, error, folder, cancelled = result
    assert not error and not cancelled
    assert Path(folder, "workflow.json").is_file()
    assert inspection["status"] == "completed"
    assert dialog.node_status == {"predict": "completed", "recover": "completed"}
    assert not dialog._pulse_timer.isActive()
    assert any(array["shape"] == [3, 3] and array["dtype"] == "float64"
               and array["min"] < array["max"] for array in inspection["steps"]["predict"]["arrays"])
    assert inspection["steps"]["predict"]["provenance"]["operation_id"] == "potential.layer_response"
    _select(dialog, "predict")
    assert '"dtype": "float64"' in dialog.results.toPlainText()
    for lang, node_title, results_title, badge, heading in (
        ("en", "Node & Parameters", "Execution & Results", "Completed", "Provenance"),
        ("es", "Nodo y parámetros", "Ejecución y resultados", "Completado", "Procedencia"),
        ("pt", "Nó e parâmetros", "Execução e resultados", "Concluído", "Proveniência"),
    ):
        translator.set_language(lang)
        assert dialog.tabs.tabText(0) == node_title
        assert dialog.tabs.tabText(2) == results_title
        assert dialog.cards["predict"].badge.text() == badge
        assert heading in dialog.results.toPlainText()
        assert dialog.recipe["steps"][0]["id"] == "predict"
    dialog.close()


def test_keyboard_connection_and_partial_result(app, tmp_path):
    dialog = CoreWorkflowStudioDialog()
    dialog.show()
    dialog.sample_button.click()
    _select(dialog, "recover")
    disconnect = next(button for button in dialog.node_scroll.widget().findChildren(QPushButton)
                      if button.text() == "Disconnect")
    disconnect.click()
    assert not dialog.edges

    def connect():
        picker = QApplication.activeModalWidget()
        assert picker is not None
        source, output, target = picker.findChildren(QComboBox)
        source.setCurrentText("response")
        output.setCurrentText("predicted")
        target.setCurrentText("values")
        button = next(button for button in picker.findChildren(QPushButton) if button.text() == "Connect")
        QTest.keyClick(button, Qt.Key.Key_Space)

    QTimer.singleShot(0, connect)
    QTest.keyClick(dialog.connect_button, Qt.Key.Key_Space)
    assert dialog.recipe == _recipes()
    _select(dialog, "recover")
    output = _field(dialog, "Output path (key or JSON array)")
    output.setText("missing_output")
    output.editingFinished.emit()
    assert dialog.recipe["steps"][1]["parameters"]["values"] == {"$result": ["response", "missing_output"]}
    dialog.output_folder.setText(str(tmp_path))
    inspection, error, folder, _ = await_task(dialog.task, dialog.run_button.click)
    assert "Result reference does not exist" in error
    assert Path(folder).name.endswith(".partial")
    assert inspection["status"] == "partial"
    assert dialog.node_status == {"response": "completed", "recover": "failed"}
    assert not dialog._pulse_timer.isActive()
    _select(dialog, "response")
    assert '"shape"' in dialog.results.toPlainText()
    dialog.close()


def test_sample_recipe_round_trips_and_missing_files(app, monkeypatch, tmp_path):
    dialog = CoreWorkflowStudioDialog()
    for index, filename in enumerate(("gravity_layer.json", "magnetic_profile_chain.json",
                                      "variogram_kriging_chain.json")):
        dialog.samples.setCurrentIndex(index)
        dialog.sample_button.click()
        assert dialog.recipe == _recipes(filename)
    path = tmp_path / "saved.json"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *_args, **_kwargs: (str(path), "JSON"))
    dialog.save_button.click()
    assert json.loads(path.read_text(encoding="utf-8")) == _recipes("variogram_kriging_chain.json")
    dialog.clear()
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *_args, **_kwargs: (str(path), "JSON"))
    dialog.load_json()
    assert dialog.recipe == _recipes("variogram_kriging_chain.json")
    dialog.close()
    monkeypatch.setattr(core_workflow_studio, "repository_file", lambda _: None)
    dialog = CoreWorkflowStudioDialog()
    assert not dialog.sample_button.isEnabled()
    assert "unavailable" in dialog.samples.itemText(0)
    dialog.close()


def test_main_window_graph_actions(app, survey):
    window = TerraWorkbenchMainWindow()
    window.show()

    def action(text):
        menu_bar = window.menuBar()
        survey_action = menu_bar.actions()[1]
        menu = next(menu for menu in menu_bar.findChildren(QMenu) if menu.menuAction() == survey_action)
        return next(item for item in menu.actions() if item.text() == text)

    action("Workflow graph…").trigger()
    assert "Select a survey database." in window.statusBar().currentMessage()
    store, database = survey
    window.store, window.database = store, database
    window._refresh_native_workspace()
    root = window.workspace_view.tree.currentItem()
    if root.parent() is not None:
        root = root.parent()
    channel = next(root.child(i) for i in range(root.childCount()) if root.child(i).text(0) == "magnetic")
    window.workspace_view.tree.setCurrentItem(channel)
    action("Workflow graph…").trigger()
    _wait(app, lambda: bool(window.workspace_view._dialogs))
    lineage = next(iter(window.workspace_view._dialogs.values()))
    assert isinstance(lineage, WorkspaceLineageDialog)
    assert lineage.channels.currentData() == "magnetic"
    lineage.close()
    core_action = action("Core workflow graph…")
    assert core_action in window.toolbar.actions()
    core_action.trigger()
    studio = next(dialog for dialog in window.dialogs if isinstance(dialog, CoreWorkflowStudioDialog))
    for lang, workspace_title, studio_title in (
        ("es", "Grafo de flujo…", "Grafo de procesos Core…"),
        ("pt", "Grafo de fluxo…", "Grafo de processos Core…"),
        ("en", "Workflow graph…", "Core workflow graph…"),
    ):
        window.set_language(lang)
        assert action(workspace_title)
        assert action(studio_title) in window.toolbar.actions()
        assert studio.windowTitle() == studio_title
    studio.close()
    window.close()


def test_snap_excludes_occupied_and_upstream_inputs(app):
    dialog = CoreWorkflowStudioDialog()
    dialog.load_recipe(_recipes())
    dialog.add_external_array("observations")
    dialog.auto_arrange()
    dialog.show()
    view = dialog.view
    viewport = view.viewport()
    response, recover = (dialog.cards[key] for key in ("response", "recover"))
    occupied = recover.inputs["values"]
    app.processEvents()
    for source, forbidden in (
        (dialog.cards["$array:observations"].outputs["$array"], occupied),
        (next(iter(recover.outputs.values())), response.inputs["values"]),
        (response.outputs["predicted"], response.inputs["values"]),
    ):
        start = view.mapFromScene(source.scenePos())
        mouse = view.mapFromScene(forbidden.scenePos())
        assert viewport.rect().contains(start) and viewport.rect().contains(mouse)
        QTest.mousePress(viewport, Qt.MouseButton.LeftButton, pos=start)
        QTest.mouseMove(viewport, mouse)
        assert view._snap_target is not forbidden
        assert not forbidden.magnetic
        QTest.keyClick(view, Qt.Key.Key_Escape)
        assert view._preview is None and view._snap_target is None
    assert dialog.recipe == _recipes()
    dialog.close()


@pytest.mark.parametrize("hz, interval", [(60, 17), (120, 8), (144, 7), (180, 6), (240, 4)])
def test_refresh_interval(hz, interval):
    class Screen:
        def refreshRate(self):
            return hz

    class Widget:
        def screen(self):
            return Screen()

    assert lineage_graph_dialog._refresh_interval_ms(Widget()) == interval
    assert lineage_graph_dialog._refresh_interval_ms(None, override_hz=hz) == interval


@pytest.mark.parametrize("outcome", ["completed", "failed", "cancelled", "hide", "close"])
def test_workflow_pulses_and_lifecycle(app, monkeypatch, outcome):
    dialog = CoreWorkflowStudioDialog()
    dialog.load_recipe(_recipes())
    dialog.show()
    dialog._progress("Executing response")
    assert not dialog._pulse_timer.isActive()  # Offscreen takes the synchronous path.
    monkeypatch.setattr(dialog.view, "_should_animate", lambda widget: widget.isVisible())
    now = 0.0
    monkeypatch.setattr(core_workflow_studio, "perf_counter", lambda: now)
    monkeypatch.setattr(core_workflow_studio, "_refresh_interval_ms", lambda widget: 4)
    dialog._progress("Executing recover")
    card = dialog.cards["recover"]
    wire = card.incoming_wires[0]
    assert dialog._pulse_timer.parent() is dialog
    assert dialog._pulse_timer.interval() == 4
    assert dialog._pulse_timer.timerType() == Qt.TimerType.PreciseTimer
    assert dialog._pulse_timer.isActive()
    assert dialog._pulse_cards == {"recover"}
    before = wire.pulse_points(wire.phase)
    now = 1 / 240
    dialog._pulse_timer.timeout.emit()
    assert wire.phase == pytest.approx(0.85 / 240)
    now += 0.2
    dialog._pulse_timer.timeout.emit()
    assert wire.phase == pytest.approx(0.85 / 240 + 0.085)
    assert wire.pulse_points(wire.phase) != before
    assert wire.pulse_points(wire.phase) == (
        wire.path().pointAtPercent(wire.phase), wire.path().pointAtPercent(wire.phase + 0.5),
    )
    if outcome == "completed":
        dialog._run_finished(({}, "", "", False))
    elif outcome == "failed":
        dialog._task_failed("test failure")
    elif outcome == "cancelled":
        dialog._cancel_run()
        assert not dialog._pulse_timer.isActive()
        dialog._progress("Executing response")
        dialog._run_finished(({}, "test cancellation", "", True))
    else:
        dialog.view.zoom(1.25)
        assert dialog.view._camera_animation.isActive()
        getattr(dialog, outcome)()
        assert not dialog.view._camera_animation.isActive()
    assert not dialog._pulse_timer.isActive()
    assert wire.phase is None
    if outcome == "hide":
        dialog.show()
        assert dialog._pulse_timer.isActive()
    dialog.close()
    assert not dialog._pulse_timer.isActive()


def test_workflow_layout_glide_keeps_wires_attached(app, monkeypatch):
    dialog = CoreWorkflowStudioDialog()
    dialog.load_recipe(_recipes())
    dialog.show()
    view = dialog.view
    assert not view._should_animate(view)
    monkeypatch.setattr(view, "_should_animate", lambda widget: widget.isVisible())
    card = dialog.cards["recover"]
    wire, _, port = card.wires[0]
    end = card.pos()
    start = end + QPointF(35, 80)
    card.setPos(start)
    now = 0.0
    monkeypatch.setattr(lineage_graph_dialog, "perf_counter", lambda: now)
    monkeypatch.setattr(lineage_graph_dialog, "_refresh_interval_ms", lambda widget: 6)
    dialog.auto_arrange()
    animation = view._layout_animation
    assert animation.isActive()
    assert card.pos() == start
    view._apply_layout_progress(0.5)
    assert card.pos() == (start + end) / 2
    assert wire.path().pointAtPercent(1) == port.scenePos()
    assert animation.timerType() == Qt.TimerType.PreciseTimer
    assert animation.interval() == 6
    now = 0.1
    animation.timeout.emit()
    assert card.pos() == start + (end - start) * 0.875
    dialog.hide()
    assert card.pos() == end
    assert wire.path().pointAtPercent(1) == port.scenePos()
    assert not animation.isActive()
    assert not view._camera_animation.isActive()
    dialog.close()


def test_lineage_channel_glide_keeps_wires_attached(app, monkeypatch):
    dialog = WorkspaceLineageDialog({
        "root": "survey",
        "nodes": [
            {"id": "survey", "kind": "database", "title": "Survey"},
            {"id": "first", "kind": "channel", "channel": "first", "title": "First"},
            {"id": "second", "kind": "channel", "channel": "second", "title": "Second"},
        ],
        "edges": [{"source": "survey", "target": name} for name in ("first", "second")],
    })
    dialog.show()
    view = dialog.view
    monkeypatch.setattr(view, "_should_animate", lambda widget: widget.isVisible())
    box = dialog.cards["second"][0]
    start = box.pos()
    end = dialog.cards["first"][0].pos()
    dialog.channels.setCurrentIndex(dialog.channels.findData("second"))
    box = dialog.cards["second"][0]
    wire = box.wires[0][0]
    assert box.pos() == start
    view._apply_layout_progress(0.5)
    assert box.pos() == (start + end) / 2
    assert wire.path().pointAtPercent(1) == box.mapToScene(0, box.rect().height() / 2)
    dialog.close()
    assert box.pos() == end
    assert not view._layout_animation.isActive()
    assert not view._camera_animation.isActive()


def test_graph_camera_and_wheel_zoom(app, monkeypatch):
    dialog = CoreWorkflowStudioDialog()
    dialog.load_recipe(_recipes())
    dialog.show()
    app.processEvents()
    view = dialog.view
    view.setSceneRect(-4000, -4000, 8000, 8000)
    view.move_camera(1.0, QPointF())
    assert view.renderHints() & QPainter.RenderHint.Antialiasing
    assert view.renderHints() & QPainter.RenderHint.TextAntialiasing
    assert view.transformationAnchor() == view.ViewportAnchor.AnchorUnderMouse
    viewport = view.viewport()
    cursor = viewport.rect().center() + QPoint(80, 60)
    anchor = view.mapToScene(cursor)

    def wheel(delta):
        event = QWheelEvent(QPointF(cursor), QPointF(viewport.mapToGlobal(cursor)), QPoint(),
                            QPoint(0, delta), Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier,
                            Qt.ScrollPhase.NoScrollPhase, False)
        QApplication.sendEvent(viewport, event)
        return view.transform().m11()

    assert wheel(120) == pytest.approx(1.25)
    assert (view.mapFromScene(anchor) - cursor).manhattanLength() <= 1
    assert wheel(12000) == pytest.approx(3.0)
    assert wheel(-12000) == pytest.approx(0.25)
    assert not view._camera_animation.isActive()

    monkeypatch.setattr(view, "_should_animate", lambda widget: widget.isVisible())
    zoom_in = next(button for button in dialog.findChildren(QPushButton) if button.text() == "Zoom in")
    now = 0.0
    monkeypatch.setattr(lineage_graph_dialog, "perf_counter", lambda: now)
    zoom_in.click()
    animation = view._camera_animation
    assert animation.isActive()
    assert animation.timerType() == Qt.TimerType.PreciseTimer
    now = 0.09
    animation.timeout.emit()
    assert view.transform().m11() == pytest.approx(0.25 + (0.3125 - 0.25) * 0.875)
    now = 0.18
    animation.timeout.emit()
    assert not animation.isActive()
    assert view.transform().m11() == pytest.approx(0.3125)

    fit = next(button for button in dialog.findChildren(QPushButton) if button.text() == "Fit graph")
    now = 0.0
    fit.click()
    assert animation.isActive()
    now = 0.18
    animation.timeout.emit()
    assert not animation.isActive()
    bounds = dialog.scene.itemsBoundingRect()
    assert view.viewport().rect().contains(view.mapFromScene(bounds).boundingRect())
    assert (view.mapFromScene(bounds.center()) - viewport.rect().center()).manhattanLength() <= 2
    dialog.close()
