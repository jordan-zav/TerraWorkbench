"""Offscreen QGIS coverage for plot guidance and figure/report exports."""

import importlib.util
import os
from pathlib import Path
import sys
from time import monotonic

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("qgis.core")

from qgis.core import QgsApplication
from qgis.PyQt import sip
from qgis.PyQt.QtGui import QImage
from qgis.PyQt.QtTest import QTest
from qgis.PyQt.QtWidgets import QFileDialog, QMessageBox

ROOT = Path(__file__).resolve().parents[1]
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
from TerraWorkbench.terraworkbench_core import api  # noqa: E402
from TerraWorkbench.ui.core_presentation import operation_guidance_html, operation_title  # noqa: E402
from TerraWorkbench.ui.core_workflow_graph_dialog import CoreWorkflowGraphDialog  # noqa: E402
from TerraWorkbench.ui.i18n import language_preference, set_language  # noqa: E402
from TerraWorkbench.ui.survey_workspace_dialog import SurveyWorkspaceDialog  # noqa: E402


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
def locale(app):
    previous = language_preference()
    set_language("en")
    yield set_language
    set_language(previous)


@pytest.fixture
def graph_window(app, locale):
    window = CoreWorkflowGraphDialog()
    yield window
    if window.worker is not None:
        window.cancel()
        window.worker.wait(30000)
        app.processEvents()
    sip.delete(window)


@pytest.fixture
def profile_window(locale):
    window = SurveyWorkspaceDialog()
    window.profile_plot.set_profile(
        {"segments": [
            {"x": [0, 10], "y": [40, 42], "label": "Line A"},
            {"x": [30, 40], "y": [43, 41], "label": "Line A"},
            {"x": [5, 15, 25], "y": [39, 38, 40], "label": "Line B"},
        ]},
        "Distance (m)",
        "Magnetic field (nT)",
    )
    yield window
    window.dispose()
    sip.delete(window)


@pytest.mark.parametrize(("language", "titles", "guidance"), [
    ("en", ("Magnetogram", "Stacked profiles", "Geophysical map"),
     ("Contours are optional", "shared distance axis", "Optional hillshade")),
    ("es", ("Magnetograma", "Perfiles apilados", "Mapa geofísico"),
     ("contornos son opcionales", "eje de distancia común", "sombreado opcional")),
    ("pt", ("Magnetograma", "Perfis empilhados", "Mapa geofísico"),
     ("curvas de nível são opcionais", "eixo de distância comum", "sombreamento opcional")),
])
def test_plot_presentation(locale, language, titles, guidance):
    locale(language)
    operations = ("plot.magnetogram", "plot.stacked_profiles", "plot.map")
    for operation, title, phrase in zip(operations, titles, guidance):
        assert operation_title(operation) == title
        assert phrase in operation_guidance_html(operation)


def test_completed_magnetogram_preview_and_report(graph_window, app, tmp_path, monkeypatch):
    window = graph_window
    graph = window.graph
    outputs = graph.outputs
    assert outputs.preview.isHidden()
    assert not outputs.report_button.isEnabled()

    png = tmp_path / "magnetogram.png"
    graph.add_step("plot.magnetogram", "magnetogram", {
        "values": [[1, 2], [3, 5]],
        "x_axis": [10, 20],
        "y_axis": [30, 40],
        "output_path": str(png),
        "dpi": 100,
    })
    window.output_path.setText(str(tmp_path))
    window.show()
    window.start()
    deadline = monotonic() + 30
    while window.worker is not None and monotonic() < deadline:
        app.processEvents()
        QTest.qWait(5)
    assert window.worker is None
    assert window.result is not None, window.status.text()
    assert graph.tabs.currentWidget() is outputs
    assert outputs.preview.isVisible()
    assert graph.run_summary["steps"]["magnetogram"]["scalars"]["path"] == str(png)
    preview = outputs.preview.pixmap()
    assert not preview.isNull()
    original = QImage(str(png))
    assert preview.width() < original.width()
    assert preview.width() / preview.height() == pytest.approx(
        original.width() / original.height(), rel=0.01
    )
    graph.scene.clearSelection()
    assert outputs.preview.isHidden()
    graph.select_node("magnetogram")
    assert outputs.preview.isVisible()

    report = tmp_path / "report.html"
    calls = []

    def export(folder, target):
        calls.append((folder, target))
        Path(target).write_text("<h1>Test report</h1>", encoding="utf-8")

    def save_dialog(_parent, _caption, _path, filters):
        assert filters == "HTML (*.html)"
        return str(report), filters

    monkeypatch.setattr(api, "export_workflow_report", export, raising=False)
    monkeypatch.setattr(QFileDialog, "getSaveFileName", save_dialog)
    assert outputs.report_button.isEnabled()
    outputs.report_button.click()
    assert calls == [(window.result["folder"], str(report))]
    assert report.is_file()
    graph.reset_execution()
    assert outputs.preview.isHidden()
    assert not outputs.report_button.isEnabled()


def test_partial_report_and_missing_api(graph_window, tmp_path, monkeypatch):
    window = graph_window
    partial = tmp_path / "workflow.partial"
    partial.mkdir()
    window._partial_folder = str(partial)
    window.failed("test failure")
    button = window.graph.outputs.report_button
    assert button.isEnabled()
    assert window.result is None
    monkeypatch.setattr(api, "export_workflow_report", None, raising=False)
    messages = []
    monkeypatch.setattr(QMessageBox, "information", lambda _parent, _title, message: messages.append(message))
    button.click()
    assert messages and "Update Core" in messages[0]


@pytest.mark.parametrize(("suffix", "selected_filter", "signature"), [
    (".svg", "SVG (*.svg)", b"<svg"),
    (".pdf", "PDF (*.pdf)", b"%PDF-"),
    (".png", "PNG 300 dpi (*.png)", b"\x89PNG\r\n\x1a\n"),
])
def test_publication_profile_export(profile_window, tmp_path, monkeypatch, suffix, selected_filter, signature):
    target = tmp_path / f"profile{suffix}"

    def save_dialog(_parent, _title, _filename, filters):
        assert filters == "PNG 300 dpi (*.png);;SVG (*.svg);;PDF (*.pdf);;Screen PNG (*.png)"
        return str(target), selected_filter

    monkeypatch.setattr(QFileDialog, "getSaveFileName", save_dialog)
    profile_window.export_profile_view()
    assert signature in target.read_bytes()[:1024]
    if suffix == ".png":
        image = QImage(str(target))
        assert (image.width(), image.height()) == (2400, 1500)
        assert image.dotsPerMeterX() * 0.0254 == pytest.approx(300, abs=0.1)


def test_profile_replace_and_screen_capture(profile_window, tmp_path, monkeypatch):
    stem = tmp_path / "profile"
    existing = stem.with_suffix(".svg")
    existing.write_text("existing profile", encoding="utf-8")
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *_: (str(stem), "SVG (*.svg)"))
    monkeypatch.setattr(
        QMessageBox, "question", lambda *_: qt_enum(QMessageBox, "StandardButton", "No")
    )
    profile_window.export_profile_view()
    assert existing.read_text(encoding="utf-8") == "existing profile"
    monkeypatch.setattr(
        QMessageBox, "question", lambda *_: qt_enum(QMessageBox, "StandardButton", "Yes")
    )
    profile_window.export_profile_view()
    assert b"<svg" in existing.read_bytes()[:1024]

    screen = tmp_path / "screen.png"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *_: (str(screen), "Screen PNG (*.png)"))
    profile_window.export_profile_view()
    grabbed = profile_window.profile_plot.grab()
    assert QImage(str(screen)).size() == grabbed.size()
