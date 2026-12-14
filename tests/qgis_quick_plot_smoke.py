"""Run both Quick Plot button paths in one isolated offscreen QGIS process."""

import importlib
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import patch

from qgis.core import QgsApplication, QgsProcessingContext, QgsProcessingFeedback, QgsProject
from qgis.PyQt.QtCore import QObject, Qt, QTimer, pyqtSignal
from qgis.PyQt.QtGui import QImage
from qgis.PyQt.QtWidgets import QMainWindow, QMessageBox
from qgis.gui import QgsMessageBar


class Interface(QObject):
    currentLayerChanged = pyqtSignal(object)

    def __init__(self, window):
        super().__init__(window)
        self.active = None
        self.messages = QgsMessageBar(window)
        self.actions = set()

    def activeLayer(self):
        return self.active

    def messageBar(self):
        return self.messages

    def mainWindow(self):
        return self.parent()

    def addCustomActionForLayerType(self, action, *_args):
        self.actions.add(action)

    def removeCustomActionForLayerType(self, action):
        self.actions.remove(action)


def main(output, app=None):
    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root.parent))
    sys.path.insert(0, str(Path(os.environ["QGIS_PREFIX_PATH"]) / "python" / "plugins"))
    if app is None:
        QgsApplication.setPrefixPath(os.environ["QGIS_PREFIX_PATH"], True)
        app = QgsApplication([], True, os.environ["QGIS_CUSTOM_CONFIG_PATH"])
        app.initQgis()
    processing = importlib.import_module("processing.core.Processing")
    processing.Processing.initialize()

    def module(name):
        return importlib.import_module(f"{root.name}.{name}")

    dependencies = module("qgis_plugin.dependencies")
    managed_path = dependencies.activate_dependency_path()
    print(f"QGIS profile: {QgsApplication.qgisSettingsDirPath()}", flush=True)
    if expected := os.environ.get("TW_QUICK_PLOT_DEPENDENCIES"):
        assert managed_path.resolve() == Path(expected).resolve(), managed_path
    harmonica = dependencies.import_harmonica()
    if expected:
        assert Path(harmonica.__file__).resolve().is_relative_to(managed_path.resolve())
    print(f"Harmonica {harmonica.__version__}: {harmonica.__file__}", flush=True)

    project = QgsProject.instance()
    project.setFileName(str(output / "quick_plot.qgz"))
    assert project.write()
    window = QMainWindow()
    iface = Interface(window)
    messages = iface.messageBar()
    plugin = module("qgis_plugin.plugin").TerraWorkbenchPlugin(iface)
    plugin.initProcessing()
    dock = module("ui.workflow_dock").FilterStackDock(window, iface=iface)
    plugin.filter_stack_dock = dock
    plugin.filter_stack_action = dock.toggleViewAction()
    window.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, dock)
    window.show()
    app.processEvents()
    assert dock.quick_plot_button.isVisible()
    assert dock.objectName() == "TerraWorkbenchFilterStackDock"
    set_language = module("ui.i18n").set_language
    for code, title, button in (
        ("en", "TerraWorkbench Workflow", "Quick Plot"),
        ("pt", "Fluxo de trabalho TerraWorkbench", "Prancha rápida"),
        ("es", "Flujo de trabajo TerraWorkbench", "Lámina rápida"),
    ):
        set_language(code)
        dock.retranslate()
        plugin.retranslate()
        assert dock.windowTitle() == plugin.filter_stack_action.text() == title
        assert dock.quick_plot_button.text() == button
        assert dock.quick_plot_button.toolTip() == dock.quick_plot_button.whatsThis()

    dock.quick_plot_button.click()
    assert "campo numérico" in messages.currentItem().text()
    messages.clearWidgets()
    quick_plot = module("ui.quick_plot")
    opened, options, selected, rendered = [], [], [], []
    real_render = quick_plot.render_grid_sheet

    def capture_render(grid, target, **kwargs):
        options.append((grid.metadata, kwargs))
        result = real_render(grid, target, **kwargs)
        rendered.append(result)
        return result

    def capture_open(url):
        opened.append(Path(url.toLocalFile()))
        return True

    def accept_grid():
        dialog = app.activeModalWidget()
        selected.append((dialog.field.currentText(), dialog.cell.value()))
        dialog.accept() if dialog.cell.value() > 0 else dialog.reject()

    def click():
        dock.quick_plot_button.click()
        item = messages.currentItem()
        assert item is not None
        print(f"{item.title()} | {item.text()}", flush=True)
        messages.clearWidgets()

    source = root / "sample_data/nrcan/Hydraulic/BC_2004_G_Hydraulic_mag_res.GRD"
    imports = output / "imports"
    imports.mkdir()
    dock._set_work_directory(imports)
    dependency_dialog = module("ui.dependency_dialog")
    with (patch.dict(sys.modules, {"harmonica": None}),
          patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes) as question,
          patch.object(dependency_dialog, "open_dependency_dialog") as open_manager):
        assert dock._finish_import(source) is None
        assert "Harmonica" in question.call_args.args[2]
        open_manager.assert_called_once_with(dock)
    print("HARMONICA_INSTALLER_OFFER_OK", flush=True)

    with (patch.object(quick_plot, "QDesktopServices", SimpleNamespace(openUrl=capture_open)),
          patch.object(quick_plot, "render_grid_sheet", capture_render)):
        with patch.object(dock, "_import_error", side_effect=AssertionError):
            iface.active = dock._finish_import(source, layer_name="Hydraulic mag res")
        assert iface.active.isValid()
        assert iface.active.crs().authid() == "EPSG:26910"
        reserved = output / "Hydraulic_mag_res_quick_plot"
        reserved.mkdir()
        sentinel = reserved / "Hydraulic_mag_res_quick_plot.png"
        sentinel.write_bytes(b"existing")
        click()
        assert sentinel.read_bytes() == b"existing"
        assert len(opened) == 1 and opened[0].parent.name == reserved.name + "_2"
        assert options[0][1]["survey_date"] == "2005-07-19"
        print("HYDRAULIC_OK", flush=True)

        iface.active = dock.load_sample_points()
        assert iface.active.isValid()
        iface.active.setName("Synthetic MAG survey points")
        configured = output / "configured"
        configured.mkdir()
        dock.output_directory.setText(str(configured))
        previous = set(project.mapLayers())
        QTimer.singleShot(0, accept_grid)
        click()
        assert len(opened) == 2 and opened[1].parent.parent == configured
        assert selected[0][0] == "magnetic_nt" and selected[0][1] > 0
        new_layer, = set(project.mapLayers()) - previous
        raster = project.mapLayer(new_layer)
        assert raster.crs() == iface.active.crs()
        assert raster.customProperty("TerraWorkbench/preset") == "tmi"
        preset = module("terraworkbench_core.geophysical_presets").get_geophysical_preset("tmi")
        assert rendered[1]["preset"] == "tmi"
        assert rendered[1]["units"] == raster.customProperty("TerraWorkbench/displayUnits") == preset.units
        assert rendered[1]["ramp"] == preset.ramp
        assert options[1][0]["INTERPOLATION"] == "Minimum curvature (multilevel)"
        assert options[1][0]["VALUE_FIELD"] == "magnetic_nt"
        print("POINTS_OK", flush=True)

    qgis_core = importlib.import_module("qgis.core")
    lines = qgis_core.QgsVectorLayer("LineString?crs=EPSG:32718&field=magnetic_nt:double",
                                    "MAG lines", "memory")
    for x in (450000, 450100, 450200):
        feature = qgis_core.QgsFeature(lines.fields())
        feature.setAttributes([x / 1000])
        feature.setGeometry(qgis_core.QgsGeometry.fromWkt(
            f"LINESTRING ({x} 8649700, {x} 8649750, {x} 8649800)"))
        assert lines.dataProvider().addFeatures([feature])[0]
    lines.updateExtents()
    context = QgsProcessingContext()
    context.setProject(project)
    feedback = QgsProcessingFeedback()
    points, line_field = quick_plot._point_source(lines, "line", context, feedback)
    samples, _, line_ids = quick_plot.SurveyPointGriddingAlgorithm.collect_observations(
        points, "magnetic_nt", line_field, None, None, "", feedback,
    )
    assert len(samples) == 9 and len(set(line_ids)) == 3
    assert quick_plot.suggested_cell_size(samples, line_ids) == 25
    print("LINE_VERTICES_OK", flush=True)

    results = []
    for path, (metadata, kwargs) in zip(opened, options):
        image = QImage(str(path))
        assert not image.isNull() and image.width() > 500 and image.height() > 500
        results.append({"png": str(path), "size": [image.width(), image.height()],
                        "crs": kwargs["crs"].authid(), "date": kwargs["survey_date"],
                        "cell_size": metadata.get("CELL_SIZE")})
    print(json.dumps(results), flush=True)
    dock.disconnect_project()
    window.close()
    print("QUICK_PLOT_OK", flush=True)


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
