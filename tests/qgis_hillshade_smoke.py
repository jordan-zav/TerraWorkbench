"""Offscreen quick hillshade smoke with real QGIS layers and task manager."""

import hashlib
import math
import os
from pathlib import Path
import sys
import tempfile
import time
from unittest.mock import patch

import numpy as np
from osgeo import gdal, osr
from qgis.PyQt.QtCore import QObject, QSize, pyqtSignal
from qgis.PyQt.QtGui import QColor, QPainter
from qgis.PyQt.QtWidgets import QCheckBox, QDialog, QFileDialog, QMessageBox
from qgis.core import (
    QgsApplication, QgsMapRendererParallelJob, QgsMapSettings,
    QgsProject, QgsRasterLayer, QgsVectorLayer,
)

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from TerraWorkbench.qgis_plugin.data_import import is_temporary_import, temporary_import_root
from TerraWorkbench.qgis_plugin.hillshade import effect_layer
from TerraWorkbench.ui.i18n import set_language
from TerraWorkbench.ui.workflow_dock import FilterStackDock


class Interface(QObject):
    currentLayerChanged = pyqtSignal(object)

    def __init__(self):
        super().__init__()
        self.active = None
        self.actions = set()

    def activeLayer(self):
        return self.active

    def setActiveLayer(self, layer):
        self.active = layer
        self.currentLayerChanged.emit(layer)

    def addCustomActionForLayerType(self, action, *_args):
        self.actions.add(action)

    def removeCustomActionForLayerType(self, action):
        self.actions.remove(action)


def unexpected(*args, **kwargs):
    raise AssertionError((args, kwargs))


def raster_snapshot(root):
    return {path: hashlib.sha256(path.read_bytes()).hexdigest() for path in root.rglob("*.tif")}


def render(layers, path):
    settings = QgsMapSettings()
    settings.setLayers(layers)
    settings.setDestinationCrs(layers[-1].crs())
    settings.setExtent(layers[-1].extent())
    settings.setOutputSize(QSize(900, 1100))
    settings.setBackgroundColor(QColor("#eef1f3"))
    job = QgsMapRendererParallelJob(settings)
    job.start()
    job.waitForFinished()
    assert job.renderedImage().save(str(path))


def slope_file(path):
    dataset = gdal.GetDriverByName("GTiff").Create(str(path), 11, 13, 1, gdal.GDT_Float32)
    dataset.SetGeoTransform((400000, 20, 0, 200000, 0, -30))
    crs = osr.SpatialReference()
    crs.ImportFromEPSG(27700)
    dataset.SetProjection(crs.ExportToWkt())
    y, x = np.indices((13, 11))
    data = 0.2 * 20 * x + 0.3 * 30 * y
    data[4, 4] = -9999
    band = dataset.GetRasterBand(1)
    band.SetNoDataValue(-9999)
    band.WriteArray(data)
    band = dataset = None


def main():
    evidence = Path(os.environ.get("TW_HILLSHADE_EVIDENCE", str(Path(tempfile.gettempdir()) / "hillshade-evidence")))
    evidence.mkdir(exist_ok=True)
    work = evidence / "rasters"
    work.mkdir(exist_ok=True)
    app = QgsApplication([], True)
    app.initQgis()
    project = QgsProject.instance()
    iface = Interface()
    dock = FilterStackDock(iface=iface)
    tool = dock.hillshade

    def add(path, name):
        layer = QgsRasterLayer(str(path), name)
        assert layer.isValid()
        project.addMapLayer(layer)
        iface.setActiveLayer(layer)
        return layer

    def run(layer, directions, factor=None, combined=False):
        before = set(project.mapLayers())
        task = tool.start_calculation(layer, directions, 45, factor, combined)
        deadline = time.monotonic() + 60
        while tool.tasks and time.monotonic() < deadline:
            app.processEvents()
            time.sleep(0.02)
        assert not tool.tasks and task is not None
        outputs = [layer for key, layer in project.mapLayers().items() if key not in before]
        assert len(outputs) == (1 if combined else len(directions))
        return outputs

    try:
        with patch.object(QMessageBox, "warning", new=unexpected):
            assert len(iface.actions) == 1
            vector = QgsVectorLayer("Point?crs=EPSG:27700", "Vector", "memory")
            project.addMapLayer(vector)
            iface.setActiveLayer(vector)
            assert not tool.button.isEnabled() and tool.button.toolTip()
            set_language("en")
            dock.retranslate()
            assert tool.button.text() == "Hillshade"
            set_language("pt")
            dock.retranslate()
            assert tool.calculate_action.text() == "Calcular sombreamento…"
            set_language("es")
            dock.retranslate()
            assert tool.button.text() == "Sombreado"

            sample = Path(__file__).resolve().parents[1] / "sample_data/synthetic/synthetic_dem.tif"
            before = raster_snapshot(evidence)
            temporary_before = raster_snapshot(temporary_import_root())
            source = add(sample, "Sample DEM")
            tool.button.click()
            shade = effect_layer(project, source)
            assert shade is not None and shade.source() == source.source()
            group = project.layerTreeRoot().findLayer(source.id()).parent()
            assert [node.layerId() for node in group.findLayers()] == [shade.id(), source.id()]
            count = len(project.mapLayers())
            tool.button.click()
            assert not group.findLayer(shade.id()).itemVisibilityChecked()
            tool.button.click()
            assert group.findLayer(shade.id()).itemVisibilityChecked()
            assert len(project.mapLayers()) == count
            assert before == raster_snapshot(evidence)
            assert temporary_before == raster_snapshot(temporary_import_root())

            slope = evidence / "slope.tif"
            slope_file(slope)
            inclined = add(slope, "Analytic plane")
            dock._set_work_directory(None)
            output, = run(inclined, (315,), 1)
            assert is_temporary_import(output)
            assert Path(output.source()).is_relative_to(temporary_import_root())
            assert output.name().endswith("(temporal)")
            assert project.layerTreeRoot().findLayer(output.id()).parent() == project.layerTreeRoot().findLayer(inclined.id()).parent()
            result = gdal.Open(output.source())
            reference = gdal.Open(inclined.source())
            assert result.GetGeoTransform() == reference.GetGeoTransform()
            assert result.GetProjection() == reference.GetProjection()
            band = result.GetRasterBand(1)
            assert band.DataType == gdal.GDT_Float32 and band.GetNoDataValue() == -9999
            actual = band.ReadAsArray()
            assert actual.shape == (13, 11) and actual[4, 4] == -9999
            analytic = (0.2 / 2 + 0.3 / 2 + math.sqrt(0.5)) / math.sqrt(1 + 0.2**2 + 0.3**2)
            np.testing.assert_allclose(actual[actual != -9999], analytic, atol=1e-6)
            assert result.GetMetadataItem("TW_HILLSHADE_AZIMUTH") == "315"
            assert result.GetMetadataItem("TW_HILLSHADE_ALTITUDE") == "45"
            assert result.GetMetadataItem("TW_HILLSHADE_Z_FACTOR") == "1.0"
            band = result = reference = None

            # Use a generated temporary raster as the base, then save through the dock.
            iface.setActiveLayer(output)
            tool.toggle()
            linked = effect_layer(project, output)
            assert linked is not None
            dock._set_work_directory(work)
            dock.layer_combo.setCurrentIndex(dock.layer_combo.findData(output.id()))
            original_name = output.name()
            output.setName("MAG renamed by user")
            app.processEvents()
            index = dock.layer_combo.findData(output.id())
            assert dock.layer_combo.itemText(index) == "MAG renamed by user", dock.layer_combo.itemText(index)
            assert dock.layer_combo.currentData() == output.id()
            linked.setName("My hillshade")
            output.setName(original_name)
            app.processEvents()
            assert linked.name() == "My hillshade"
            print("PASS: filter source list follows layer renames and preserves the selected ID")
            with patch.object(QFileDialog, "getSaveFileName", new=unexpected):
                dock.save_import_action.trigger()
            assert Path(output.source()).is_relative_to(work)
            assert linked.source() == output.source() and linked.renderer().type() == "hillshade"

            field = Path(os.environ.get("TW_HILLSHADE_MAGNETIC", str(
                Path(__file__).resolve().parents[1] / "sample_data/synthetic/synthetic_magnetic_anomaly.tif"
            )))
            magnetic = add(field, "Britain magnetic anomaly")
            render([magnetic], evidence / "01-original.png")
            tool.toggle()
            magnetic_shade = effect_layer(project, magnetic)
            render([magnetic], evidence / "02-classic-unshaded.png")
            render([magnetic_shade, magnetic], evidence / "03-multiply.png")
            magnetic_shade.setBlendMode(QPainter.CompositionMode_Overlay)
            render([magnetic_shade, magnetic], evidence / "04-overlay.png")
            magnetic_shade.setBlendMode(QPainter.CompositionMode_Multiply)
            assert (evidence / "02-classic-unshaded.png").read_bytes() != (evidence / "03-multiply.png").read_bytes()

            directions = (0, 90, 180, 270, 315)
            separate = run(magnetic, directions)
            assert {Path(layer.source()).stem.split("_hs_")[-1] for layer in separate} == {
                f"az{azimuth}_alt45" for azimuth in directions
            }
            northwest = next(layer for layer in separate if "_az315_" in layer.source())
            def accept_combined(dialog):
                checks = {box.text(): box for box in dialog.findChildren(QCheckBox)}
                checks["Combinado (multidireccional)"].setChecked(True)
                for label in ("NE", "SE", "SO"):
                    checks[label].setChecked(False)
                assert checks["Factor z automático"].isChecked()
                return True

            ids_before = set(project.mapLayers())
            with patch.object(QDialog, "exec", new=accept_combined):
                tool.calculate_action.trigger()
            deadline = time.monotonic() + 60
            while tool.tasks and time.monotonic() < deadline:
                app.processEvents()
                time.sleep(0.02)
            assert not tool.tasks
            combined, = [layer for key, layer in project.mapLayers().items() if key not in ids_before]
            render([northwest], evidence / "05-calculated-315.png")
            render([combined], evidence / "06-calculated-multidirectional.png")
            assert Path(northwest.source()).is_relative_to(work)
            assert Path(combined.source()).name.endswith("_hs_multi.tif")
            # Compare the combined pixels with the documented equally weighted mean.
            components = np.stack([gdal.Open(layer.source()).ReadAsArray() for layer in separate])
            dataset = gdal.Open(combined.source())
            combined_data = dataset.ReadAsArray()
            nodata = dataset.GetRasterBand(1).GetNoDataValue()
            mask = np.isfinite(combined_data) & (combined_data != nodata)
            np.testing.assert_allclose(combined_data[mask], components[:, mask].mean(axis=0), atol=1e-6)
            dataset = None
            filename = evidence / "hillshade.qgz"
            assert project.write(str(filename))
            magnetic_id, shade_id = magnetic.id(), magnetic_shade.id()
            iface.setActiveLayer(None)
            assert project.read(str(filename))
            magnetic = project.mapLayer(magnetic_id)
            assert effect_layer(project, magnetic).id() == shade_id
            iface.setActiveLayer(magnetic)
            tool.toggle()
            assert not project.layerTreeRoot().findLayer(shade_id).itemVisibilityChecked()
            print(f"PASS: Float32, NoData, geometry, analytical plane, separate and combined outputs: {work}")
            print(f"PASS: temporary path, repoint, hot translation, vector disables, visual toggle: {temporary_import_root()}")
    finally:
        dock.disconnect_project()
        assert not iface.actions
        iface.setActiveLayer(None)
        dock.deleteLater()
        app.processEvents()
        project.clear()
        app.exitQgis()


if __name__ == "__main__":
    main()
