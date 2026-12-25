"""Synthetic project context and exports for qgis_inversion_3d_offscreen_host.py."""

import importlib.util
import json
import os
from pathlib import Path
import sys
import time
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
from osgeo import gdal, osr
from qgis.core import QgsApplication, QgsCoordinateReferenceSystem, QgsFeature, QgsGeometry, QgsProject, QgsRasterLayer, QgsVectorLayer
from qgis.PyQt.QtCore import QTimer
from qgis.PyQt.QtGui import QFontDatabase, QImage
from qgis.PyQt.QtWidgets import QFileDialog, QPushButton
from qgis.utils import iface

ROOT = Path(os.environ["TW_SOURCE"])
SESSION = Path(os.environ["TW_LIFECYCLE_DIR"])
ARTIFACTS = Path(os.environ["TW_CONTEXT_ARTIFACTS"])
CRS = "EPSG:26910"
ORIGIN = np.array([480000., 4500000., 0.])
HOLD = []


def load_package():
    for path in os.environ.get("TW_3D_DEPS", "").split(os.pathsep):
        if path:
            sys.path.append(path)
    spec = importlib.util.spec_from_file_location(
        "TerraWorkbench", ROOT / "__init__.py", submodule_search_locations=[str(ROOT)]
    )
    package = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = package
    spec.loader.exec_module(package)


def vector(project, geometry, title, fields, rows):
    source = QgsVectorLayer(f"{geometry}?crs={CRS}&{fields}", title, "memory")
    for wkt, attrs in rows:
        feature = QgsFeature(source.fields())
        feature.setGeometry(QgsGeometry.fromWkt(wkt))
        feature.setAttributes(attrs)
        assert source.dataProvider().addFeatures([feature])[0]
    source.updateExtents()
    project.addMapLayer(source)
    return source


def synthetic_inputs(project):
    axes = (np.arange(-12, 13) * 18., np.arange(-11, 12) * 18., np.arange(-11, 6) * 16.)
    coords = np.column_stack([v.ravel() for v in np.meshgrid(*axes, indexing="ij")])
    density = .32 * np.exp(-np.sum(((coords - [4, 0, -42]) / [109, 94, 62]) ** 2, axis=1))
    def dx(x):
        return 480000 + x

    def dy(y):
        return 4500000 + y
    traces, intervals = [], []
    for index, (x, y) in enumerate(((-154, -75), (4, -140), (161, -64)), 1):
        collar = [dx(x), dy(y), 59 + index * 5]
        middle = [dx(x + 9), dy(y - 2), -8.]
        end = [dx(x + 33), dy(y - 23), -148.]
        wkt = ",".join(" ".join(str(v) for v in p) for p in (collar, middle, end))
        traces.append((f"MULTILINESTRING Z (({wkt}))", [f"SINT-{index}"]))
        for grade, t in enumerate(np.linspace(.05, .95, 8), index):
            p = np.array(middle) * (1 - t) + np.array(end) * t
            intervals.append(("MULTIPOINT Z (({} {} {}))".format(*p), [f"SINT-{index}", grade * .38]))
    traces_layer = vector(project, "MultiLineStringZ", "Trazas sintéticas", "field=hole:string", traces)
    intervals_layer = vector(project, "MultiPointZ", "Intervalos sintéticos", "field=hole:string&field=ley_pct:double",
                             intervals + [(f"MULTIPOINT Z (({dx(165)} {dy(-80)} 15))", ["SINT-3", None])])
    flight_layer = vector(project, "LineString", "Vuelo sintético", "field=cota_m:double",
                          [(f"LINESTRING ({dx(-178)} {dy(130)}, {dx(177)} {dy(130)})", [115.])])
    path = SESSION / "dem.tif"
    raster = gdal.GetDriverByName("GTiff").Create(str(path), 61, 57, 1, gdal.GDT_Float32)
    raster.SetGeoTransform((479756., 8., 0., 4500228., 0., -8.))
    crs = osr.SpatialReference()
    crs.ImportFromEPSG(26910)
    raster.SetProjection(crs.ExportToWkt())
    x, y = np.meshgrid(np.linspace(-1, 1, 61), np.linspace(1, -1, 57))
    z = 49 + 20 * np.exp(-((x + .45) ** 2 + (y - .35) ** 2) * 4) + 7 * np.sin(x * 4 + y * 3)
    z[9:12, 8:12] = -9999
    raster.GetRasterBand(1).SetNoDataValue(-9999)
    raster.GetRasterBand(1).WriteArray(z)
    raster = None
    dem = QgsRasterLayer(str(path), "DEM sintético")
    assert dem.isValid()
    project.addMapLayer(dem)
    return coords, density, traces_layer, intervals_layer, flight_layer, dem


def wait_for(condition):
    deadline = time.monotonic() + 45
    while not condition():
        QgsApplication.processEvents()
        assert time.monotonic() < deadline, "QGIS task did not complete"
        time.sleep(.02)


def main():
    load_package()
    from TerraWorkbench.terraworkbench_core.inversion_viewer import InversionModel
    from TerraWorkbench.ui.drillhole_plugins import plugin_states
    from TerraWorkbench.ui.i18n import set_language
    from TerraWorkbench.ui.inversion_3d import Inversion3DDialog
    from TerraWorkbench.ui.inversion_3d_context import ContextDialog, ContextSelection
    from TerraWorkbench.ui.inversion_viewer import InversionViewerDock

    if windows := os.environ.get("WINDIR"):
        for font in ("arial.ttf", "arialbd.ttf"):
            path = Path(windows) / "Fonts" / font
            if path.exists():
                QFontDatabase.addApplicationFont(str(path))
    set_language("es")
    installed = plugin_states()
    assert set(installed) == {"Geoscience", "OpenLog"}
    simulated = SimpleNamespace(available_plugins=["geoscience", "openlog"],
                                updateAvailablePlugins=lambda: None,
                                isPluginLoaded=lambda key: key == "geoscience")
    assert plugin_states(simulated) == {"Geoscience": "active", "OpenLog": "installed"}
    simulated.available_plugins = ["geoscience"]
    assert plugin_states(simulated)["OpenLog"] == "missing"
    print(f"PLUGIN_STATES={installed}", flush=True)

    project = QgsProject.instance()
    crs = QgsCoordinateReferenceSystem(CRS)
    project.setCrs(crs)
    iface.mapCanvas().setDestinationCrs(crs)
    coords, density, traces, intervals, flight, dem = synthetic_inputs(project)
    viewer = InversionViewerDock(iface, iface.mainWindow())
    viewer.timer.stop()
    viewer.model = InversionModel(coords + ORIGIN, np.broadcast_to([18., 18., 16.], coords.shape),
                                  np.ones(len(coords), bool), {"density": density}, {"density": "g/cm³"}, CRS)
    viewer.output = SESSION
    viewer.group = project.layerTreeRoot().addGroup("Contexto 3D sintético")
    viewer.property.addItem("density", "density")
    dialog = Inversion3DDialog(viewer)
    HOLD.extend((viewer, dialog))
    config = ContextDialog(dialog, ContextSelection())
    for source, field, z in ((traces, "", ""), (intervals, "ley_pct", ""), (flight, "", "cota_m")):
        config.layer.setCurrentIndex(config.layer.findData(source.id()))
        config.field.setCurrentIndex(config.field.findData(field))
        config.elevation.setCurrentIndex(config.elevation.findData(z))
        config.add_vector()
    config.dem.setCurrentIndex(config.dem.findData(dem.id()))
    config.raster.setCurrentIndex(config.raster.findData(dem.id()))
    config.units.setText("m")
    config.accept()
    from qgis.PyQt.QtWidgets import QDialog

    assert config.result() == QDialog.DialogCode.Accepted, config.status.text()
    dialog.context_selection, dialog.context_snapshot = config.selection, config.snapshot
    vectors, terrain, _drape = config.snapshot
    assert len(vectors[0].records) == 3 and len(vectors[1].records) == 25
    assert vectors[2].records[0][0][0][2] == 115.
    assert np.isfinite(terrain.vertices).all() and len(terrain.faces) < 2 * 47**2
    dialog.exaggeration.setValue(1.35)
    dialog.threshold.setText("0.127, 0.238")
    viewer.level.setRange(0., 272.)
    viewer.level.setValue(120.)
    viewer.timer.stop()
    dialog.section.setChecked(True)
    dialog.start()
    wait_for(lambda: dialog.task is None)
    assert dialog.canvases, dialog.status.text()
    canvas = dialog.canvases[-1][1]
    assert canvas.scene() is not None
    controls = canvas.tw_legend.controls
    layers = {item.customProperty("TerraWorkbench/scenePart"): item for item in canvas.tw_layers}
    assert {"context_0", "context_1", "context_2", "terrain", "drape", "isosurfaces"} <= layers.keys()
    assert "section" not in layers
    sections = controls.sections
    assert sections.checks[2].isChecked()
    assert controls.record["section_z"] == viewer.model.bounds[1, 2] - viewer.level.value()
    assert np.isclose(sections.coordinate(2), controls.record["section_z"], atol=.272)
    for name, z in (("context_0", 64.), ("context_2", 115.)):
        layer = layers[name]
        assert layer.renderer3D() is not None
        feature = next(layer.getFeatures())
        canonical = QgsVectorLayer(layer.customProperty("TerraWorkbench/canonicalXYZ"), "", "ogr")
        # Keep the feature referenced: its vertex iterator does not own the geometry.
        source = next(canonical.getFeatures())
        true_z = next(source.geometry().vertices()).z()
        assert true_z == z
        shown_z = next(feature.geometry().vertices()).z()
        pivot = controls.record["pivot"]
        assert np.isclose(shown_z, pivot + 1.35 * (z - pivot))
    assay = next(layers["context_1"].getFeatures())
    assert json.loads(assay["source_attributes"]) == {"hole": "SINT-1", "ley_pct": .38}
    assert len(list(traces.getFeatures())) == 3
    controls.visibility["drape"].setChecked(False)
    controls.theme.setCurrentIndex(controls.theme.findData("light"))
    controls.terrain_opacity.setValue(32)
    assert controls.record["terrain_opacity"] == .32
    for axis, position in ((0, 610), (1, 645)):
        sections.positions[axis].setValue(position)
        sections.checks[axis].setChecked(True)
    sections.sides[0].setCurrentIndex(sections.sides[0].findData(-1))
    sections.set_trace(ORIGIN[:2] + [[-175, 90], [-70, 67], [90, 128], [176, 75]])
    assert not sections.status.text(), sections.status.text()
    planes = sections.visible_layers()
    surface = layers["isosurfaces"]
    clipped = sections.model_layer(surface)
    assert clipped is not surface and clipped.featureCount() > 0
    assert any(vertex.x() > sections.coordinate(0) for item in surface.getFeatures()
               for vertex in item.geometry().vertices())
    assert all(vertex.x() <= sections.coordinate(0) + 1e-7 for item in clipped.getFeatures()
               for vertex in item.geometry().vertices())
    visible = canvas.mapSettings().layers()
    assert len(planes) == 4 and all(layer in visible for layer in planes)
    assert all(layers[name] in visible for name in ("context_0", "context_1", "context_2", "terrain"))
    assert clipped in visible and surface not in visible
    png = ARTIFACTS / "contexto_y_planos_3d.png"
    png.parent.mkdir(parents=True, exist_ok=True)
    from TerraWorkbench.qgis_plugin.inversion_scene import capture_scene_image

    capture_scene_image(canvas, png, title="Contexto y secciones 3D · datos sintéticos")
    image = QImage(str(png))
    assert (image.width(), image.height()) == (1600, 1050)
    assert "1.35" in image.text("Description") and CRS in image.text("Description")
    buttons = {button.text(): button for button in controls.findChildren(QPushButton)}
    for title, filename in (("Exportar bloques (CSV)", "bloques.csv"),
                            ("Exportar isosuperficies (OBJ)", "isosuperficies.obj")):
        file = ARTIFACTS / filename
        with patch.object(QFileDialog, "getSaveFileName", return_value=(str(file), "")):
            buttons[title].click()
        wait_for(lambda: file.exists() and QgsApplication.taskManager().countActiveTasks() == 0)
        metadata = json.loads(file.with_suffix(file.suffix + ".json").read_text(encoding="utf8"))
        assert metadata["crs"] == CRS and metadata["vertical_exaggeration"] == 1.
        assert metadata["scene_vertical_exaggeration"] == 1.35
    print(f"CONTEXT_SMOKE_OK layers={sorted(layers)}, planes=3, curtain=1, clipped={clipped.featureCount()}", flush=True)


def run():
    import traceback

    try:
        main()
    except Exception:
        traceback.print_exc()
        (SESSION / "context-smoke-failed").touch()
    finally:
        for dialog in HOLD[1:]:
            dialog.dispose()
        iface.mainWindow().close()


if __name__ == "__main__":
    QTimer.singleShot(0, run)
