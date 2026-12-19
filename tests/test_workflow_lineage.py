"""Exercise the workspace lineage catalogue and its optional QGIS canvas."""

import json

import pytest

from terraworkbench_core import provenance
from terraworkbench_core.survey_store import SurveyStore


@pytest.fixture
def workspace(tmp_path):
    source = tmp_path / "survey.csv"
    source.write_text("x,y,mag,gravity\n0,0,50,9\n1,1,51,10\n", encoding="utf-8")
    store = SurveyStore(tmp_path / "workspace", create=True)
    database = store.import_file(source)
    return store, database


def test_connected_grid_filter_and_channel_selection(workspace):
    store, database = workspace
    original = {row["name"]: row["version_id"] for row in store.channels(database)}
    corrected = store.publish_channels(
        database, {"corrected_mag": [48, 49]}, units={"corrected_mag": "nT"},
        inputs={"mag": original["mag"]},
        provenance={"operation": "survey_job_step", "job": "run", "step": {"id": "correct"}},
    )
    corrected_id = corrected["outputs"]["corrected_mag"]
    steps = [
        {"id": "correct", "operation": "magnetic", "channels": {"value": "mag"},
         "parameters": {"offset": 2}},
        {"id": "grid", "operation": "grid", "channels": {"value": "@correct.value"},
         "parameters": {"cell": 25}},
        {"id": "filter", "operation": "filter", "channels": {},
         "parameters": {"grid_step": "grid", "algorithm_id": "terraworkbench:thdr"}},
        {"id": "inversion", "operation": "invert_magnetic", "channels": {"value": "@correct.value"},
         "parameters": {"mesh": 25}},
    ]
    folder = store.root / "results" / "run"
    folder.mkdir()
    (folder / "job.json").write_text(json.dumps({
        "id": "run", "state": "complete", "recipe": {"steps": steps, "inputs": original},
        "steps": [
            {"id": "correct", "channels": {"value": "corrected_mag"}, "versions": corrected},
            {"id": "grid", "details": {"grid": "results/run/grid.npz", "unit": "nT"}},
            {"id": "filter", "details": {"raster": "results/run/thdr.tif", "unit": "nT/m"}},
            {"id": "inversion", "details": {"model": "results/run/inversion.npz"}},
        ],
    }), encoding="utf-8")
    store.record_processing_result(database, {"algorithm": "terraworkbench:survey_job"},
                                   {"JOB": "results/run/job.json"}, run_id="run", log="logs/run.log")
    # An unrelated branch must stay out of the magnetic view even though it shares a database.
    store.derive(database, "gravity_scaled", "c('gravity') * 2", "mGal")

    graph = provenance.build_workspace_lineage_graph(store, database)
    nodes = {node["id"]: node for node in graph["nodes"]}
    processing = {node["kind"]: node for node in nodes.values() if node["kind"] in {"grid", "filter", "inversion"}}
    correction = next(node for node in nodes.values() if node["title"] == "magnetic")
    edges = {(edge["source"], edge["target"]) for edge in graph["edges"]}
    assert {
        (graph["root"], original["mag"]), (original["mag"], correction["id"]),
        (correction["id"], corrected_id), (corrected_id, processing["grid"]["id"]),
        (processing["grid"]["id"], processing["filter"]["id"]),
        (corrected_id, processing["inversion"]["id"]),
    } <= edges
    assert processing["grid"]["parameters"] == {"cell": 25}
    assert processing["filter"]["metadata"]["details"]["unit"] == "nT/m"
    assert processing["filter"]["log"] == "logs/run.log"
    assert processing["filter"]["outputs"] == [{"name": "results/run/thdr.tif"}]
    assert nodes[corrected_id]["metadata"]["unit"] == "nT"
    assert graph == provenance.build_workspace_lineage_graph(store, database)

    filtered = provenance.build_workspace_lineage_graph(store, database, channel_filter="corrected_mag")
    filtered_ids = {node["id"] for node in filtered["nodes"]}
    assert {graph["root"], original["mag"], corrected_id, processing["filter"]["id"]} <= filtered_ids
    assert original["gravity"] not in filtered_ids
    assert not any(node["channel"] == "gravity_scaled" for node in filtered["nodes"])
    assert all({edge["source"], edge["target"]} <= filtered_ids for edge in filtered["edges"])


def test_portable_filter_stack_extends_only_a_registered_branch(workspace):
    store, database = workspace
    mag = next(row["version_id"] for row in store.channels(database) if row["name"] == "mag")
    grid = store.root / "grids" / "mag.tif"
    grid.touch()
    source = provenance.document({"name": "mag.tif", "unit": "nT"}, [
        provenance.step("grid", "Grid", id="published-grid"),
    ])
    provenance.write_sidecar(grid, source)
    store.record_processing_result(database, {
        "algorithm": "terraworkbench:grid_survey_points",
        "input": {"value": "mag", "versions": {"mag": mag}},
    }, {"OUTPUT": "grids/mag.tif"})
    first = provenance.document({"name": "derivative.tif"}, [
        provenance.step("filter", "Derivative", id="derivative", warnings=["edge support"]),
    ], parents=[source])
    second = provenance.document({"name": "shade.tif"}, [
        provenance.step("filter", "Smooth", id="smooth"),
        provenance.step("hillshade", "Hillshade", id="shade", parameters={"azimuth": 315}),
    ], parents=[first])
    unrelated = provenance.document({"name": "mag.tif"}, [
        provenance.step("grid", "Grid", id="unrelated-grid"),
        provenance.step("filter", "Other", id="other"),
    ])
    graph = provenance.build_workspace_lineage_graph(
        store, database, channel_filter="mag", product_histories=[second, unrelated],
    )
    nodes = {node["id"]: node for node in graph["nodes"]}
    grid_id = next(node["id"] for node in nodes.values() if node["kind"] == "grid")
    assert {(edge["source"], edge["target"]) for edge in graph["edges"]} >= {
        (mag, grid_id), (grid_id, "product:derivative"), ("product:derivative", "product:smooth"),
        ("product:smooth", "product:shade"),
    }
    assert nodes["product:derivative"]["warnings"] == ["edge support"]
    assert nodes["product:shade"]["parameters"] == {"azimuth": 315}
    assert "product:other" not in nodes


def test_qgis_lineage_canvas_and_channel_glide(workspace, monkeypatch, tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    pytest.importorskip("qgis.core")
    from test_core_workflow_graph_ui import graph_ui, qt_enum, language, set_language
    from TerraWorkbench.ui.workflow_lineage_dialog import WorkflowLineageDialog
    from qgis.core import QgsApplication
    from qgis.PyQt import sip
    from qgis.PyQt.QtCore import QPointF, QRectF, Qt
    from qgis.PyQt.QtGui import QImage, QPainter
    from qgis.PyQt.QtWidgets import QFileDialog, QPushButton

    store, database = workspace
    graph = provenance.build_workspace_lineage_graph(store, database)
    existing = QgsApplication.instance()
    app = existing or QgsApplication([], False)
    if existing is None:
        app.initQgis()
    previous = language()
    try:
        for locale, title, all_channels in (
            ("en", "Workflow graph…", "All channels"),
            ("es", "Grafo de flujo…", "Todos los canales"),
            ("pt", "Grafo de fluxo…", "Todos os canais"),
        ):
            set_language(locale)
            window = WorkflowLineageDialog(graph, store.root)
            try:
                window.show()
                app.processEvents()
                view = window.view
                assert window.windowTitle() == title
                assert window.channels.itemText(0) == all_channels
                for hint in ("Antialiasing", "TextAntialiasing"):
                    assert view.renderHints() & qt_enum(QPainter, "RenderHint", hint)
                image = QImage(100, 100, qt_enum(QImage, "Format", "Format_ARGB32"))
                painter = QPainter(image)
                try:
                    painter.setRenderHints(view.renderHints())
                    view.drawBackground(painter, QRectF(0, 0, 100, 100))
                finally:
                    painter.end()
                assert image.pixelColor(20, 20) != image.pixelColor(25, 25)

                key, card = max(window.cards.items(), key=lambda item: item[1].y())
                start = card.pos()
                assert start.y() > 0
                channel = window.nodes[key]["channel"]
                monkeypatch.setattr(view, "_should_animate", lambda _widget: True)
                now = 0.0
                monkeypatch.setattr(graph_ui, "perf_counter", lambda: now)
                window.channels.setCurrentIndex(window.channels.findData(channel))
                filtered = provenance.filter_workspace_lineage_graph(graph, channel)
                assert set(window.cards) == {node["id"] for node in filtered["nodes"]}
                svg = tmp_path / f"{locale}.svg"
                png = tmp_path / f"{locale}.png"
                for path in (svg, png):
                    monkeypatch.setattr(QFileDialog, "getSaveFileName",
                                        lambda *_, result=path: (str(result), ""))
                    button = next(button for button in window.findChildren(QPushButton)
                                  if button.text() in {"Export diagram…", "Exportar diagrama…"})
                    button.click()
                from terraworkbench_core import api
                from TerraWorkbench.ui.survey_job_dialog import LABELS as job_labels
                from TerraWorkbench.ui.i18n import text
                labels = {key: text(*value) for key, value in job_labels.items()}
                labels.update({f"kind:{key}": value for key, value in window.labels.items()})
                assert svg.read_text(encoding="utf-8") == api.lineage_graph_to_svg(
                    filtered, language=locale, labels=labels)
                assert not QImage(str(png)).isNull()
                card = window.cards[key]
                assert view._layout_animation.isActive()
                assert card.pos() == start
                view._interpolate_layout(0.5)
                assert card.pos() == QPointF(start.x(), start.y() / 2)
                wire = card.wires[0]
                assert wire.path().elementAt(3).y == card.y() + 31
                assert view._layout_animation.timerType() == qt_enum(Qt, "TimerType", "PreciseTimer")
                now = 0.2
                view._layout_animation.timeout.emit()
                assert not view._layout_animation.isActive()
                assert card.pos() == QPointF(start.x(), 0)
                view.zoom(0.8)
                assert view._camera_animation.isActive()
                window.hide()
                assert not view._camera_animation.isActive() and not view._layout_animation.isActive()
                window.show()
                window.fit()
                window.close()
                assert not view._camera_animation.isActive()
            finally:
                sip.delete(window)
    finally:
        set_language(previous)
        if existing is None:
            app.exitQgis()
