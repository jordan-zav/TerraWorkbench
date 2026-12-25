"""QGIS 3.44 smoke and localized captures for DEM datum and scene outputs."""

import json
import os
from pathlib import Path
import runpy
import subprocess
from time import perf_counter
import traceback
from unittest.mock import patch

import numpy as np
from osgeo import gdal, osr
from qgis import core
from qgis.core import QgsApplication, QgsCoordinateReferenceSystem, QgsProject
from qgis.PyQt.QtCore import QPoint, QTimer
from qgis.PyQt.QtWidgets import QFileDialog, QMenu, QMessageBox
from qgis.utils import iface


ROOT = Path(os.environ["TW_SOURCE"])
SESSION = Path(os.environ["TW_LIFECYCLE_DIR"])
CRS = "EPSG:32718"
WEST, SOUTH = 278000., 8667000.


def main():
    helpers = runpy.run_path(str(ROOT / "tests/qgis_inversion_3d_context_smoke.py"))
    helpers["load_package"]()
    wait = helpers["wait_for"]
    from pyproj import datadir
    from TerraWorkbench.qgis_plugin import scene_planar
    from TerraWorkbench.qgis_plugin.inversion_scene import capture_scene_image
    from TerraWorkbench.qgis_plugin.plugin import TerraWorkbenchPlugin
    from TerraWorkbench.qgis_plugin.scene_context import VectorContext
    from TerraWorkbench.qgis_plugin.scene_dem import ATTRIBUTION
    from TerraWorkbench.qgis_plugin.scene_drop_import import build_asset
    from TerraWorkbench.qgis_plugin.scene_flight import flight_asset
    from TerraWorkbench.qgis_plugin import scene_point_export
    from TerraWorkbench.qgis_plugin.scene_raster_style import raster_ramp
    from TerraWorkbench.qgis_plugin.survey_dem import survey_dem_job
    from TerraWorkbench.qgis_plugin.survey_dem_source import SurveyHeights
    from TerraWorkbench.terraworkbench_core.inversion_viewer import ColorState
    from TerraWorkbench.terraworkbench_core.scene_drop_detect import detect_files
    from TerraWorkbench.terraworkbench_core.survey_dem import egm2008_operation
    from TerraWorkbench.ui.i18n import set_language
    from TerraWorkbench.ui.integrated_scene import IntegratedScene
    from TerraWorkbench.ui.scene_point_export import point_export_title
    from TerraWorkbench.ui.scene_portable_export import _export, _snapshot
    from TerraWorkbench.ui.survey_dem_dialog import SurveyDemDialog

    project = QgsProject.instance()
    project.setFileName(str(SESSION / "scene.qgz"))
    project.setCrs(QgsCoordinateReferenceSystem(CRS))
    plugin = TerraWorkbenchPlugin(iface)
    with patch("TerraWorkbench.qgis_plugin.plugin.show_dependency_dialog"):
        plugin.initGui()
    print("QGIS", core.Qgis.QGIS_VERSION, "QgsPointCloudLayerExporter", hasattr(core, "QgsPointCloudLayerExporter"))
    assert egm2008_operation() is None, "Use a fresh PROJ user directory for the missing-grid capture"

    def grab(widget, name):
        widget.ensurePolished()
        widget.show()
        QgsApplication.processEvents()
        assert widget.grab().save(str(SESSION / f"{name}.png"))

    for locale in ("es", "en", "pt"):
        set_language(locale)
        dialog = SurveyDemDialog(iface)
        dialog.reference.setCurrentIndex(dialog.reference.findData("ellipsoidal"))

        def offer():
            box = dialog.findChild(QMessageBox)
            grab(box, f"grid-offer-{locale}")
            next(button for button in box.buttons() if box.buttonRole(button) == QMessageBox.ButtonRole.RejectRole).click()

        dialog.show()
        QTimer.singleShot(0, offer)
        dialog.geoid.click()
        dialog.close()
    datadir.append_data_dir(str(Path(os.environ["TW_GRID"]).parent))
    assert egm2008_operation() is not None
    for locale in ("es", "en", "pt"):
        set_language(locale)
        dialog = SurveyDemDialog(iface)
        dialog.reference.setCurrentIndex(dialog.reference.findData("ellipsoidal"))
        assert dialog.grid_available is True
        grab(dialog, f"grid-detected-{locale}")
        dialog.close()

    reference, raster = SESSION / "dem.tif", SESSION / "fine.tif"
    srs = osr.SpatialReference()
    srs.ImportFromEPSG(32718)
    for path, n in ((reference, 40), (raster, 1000)):
        dataset = gdal.GetDriverByName("GTiff").Create(str(path), n, n, 1, gdal.GDT_Float32)
        dataset.SetProjection(srs.ExportToWkt())
        dataset.SetGeoTransform((WEST, 1000 / n, 0, SOUTH + 1000, 0, -1000 / n))
        y, x = np.ogrid[:n, :n]
        values = (90 + 12 * np.sin(x / 6) * np.cos(y / 8) if path == reference else
                  9 * np.sin(x / 3) * np.cos(y / 4) + (x + y) / 130)
        if path == reference:
            dataset.SetMetadataItem("VERTICAL_DATUM", "EGM2008")
            dataset.SetMetadataItem("ATTRIBUTION", ATTRIBUTION)
        else:
            values[:, 470:515] = np.nan
            dataset.GetRasterBand(1).SetNoDataValue(float("nan"))
        dataset.GetRasterBand(1).WriteArray(values)
        dataset = None
    metadata = dict(crs=CRS, ve=1.25, pivot=90., vertical="orthometric")
    xy = np.array([[WEST + x, SOUTH + y] for x in (150., 200., 250.) for y in (120., 170., 220.)])
    source = SurveyHeights(xy, np.full(len(xy), 130.), None, {}, [], np.arange(len(xy)))
    dem_result = survey_dem_job(
        source, reference, SESSION, metadata,
        dict(mode="station", reference="ellipsoidal", undulation=None, cell=50., radius=100., spike=0.,
             fusion=False, fusion_tolerance=3., add_flight=False))
    assert "us_nga_egm08_25.tif" in dem_result["conversion"]
    print("SURVEY_DEM_PROJ", dem_result["statistics"])
    placement = dict(mode="drape", coordinates=(1.5, WEST, SOUTH, WEST + 1000, SOUTH + 1000),
                     terrain=dict(kind="dem", path=str(reference), crs=CRS), resolution=40, units="nT",
                     raster_style=dict(ramp=raster_ramp("scalar"), stretch="percentile", shade="grid",
                                       azimuth=315., altitude=45., intensity=.6), title="1000 × 1000 · nT")

    def bake():
        start = perf_counter()
        item = scene_planar.planar_asset(raster, SESSION, placement, metadata)
        print("DRAPE_BUILD", bool(item["record"].get("map_texture")), round(perf_counter() - start, 4))
        return item

    with patch.object(scene_planar, "TEXTURE_CELL_THRESHOLD", 10_000_000):
        before = bake()
    after = bake()
    assert after["record"]["map_texture"]["size"] == [1000, 1000]
    png = Path(after["record"]["path"]).with_suffix(".png")
    texture = gdal.Open(str(png))
    assert texture.RasterCount == 4 and texture.GetRasterBand(4).ReadAsArray()[:, 490].max() == 0
    texture = None
    set_language("es")
    scene = IntegratedScene.add_asset(iface, after)
    wait(lambda: not scene.render_queue.pending and not scene.render_queue.pending_jobs())
    assert len(scene.native_textures.active) == 1
    logical = scene.entries[0].layers
    cover, obj, _ = next(iter(scene.native_textures.active.values()))
    assert cover in scene.canvas.mapSettings().layers() and cover.renderer3D() is not None
    native_uv = np.array([list(map(float, line.split()[1:])) for line in obj.read_text().splitlines()
                          if line.startswith("vt ")])
    assert not ((native_uv[:, 0] > .48) & (native_uv[:, 0] < .50)).any()
    print("NATIVE_TEXTURE_LAYER", obj.stat().st_size, "faces", [layer.featureCount() for layer in logical])
    scene.view_tools.show_preset(0., 0.)
    wait(lambda: not scene.render_queue.pending)
    layers, frame = _snapshot(scene)

    class Task:
        isCanceled = staticmethod(lambda: False)
        setProgress = staticmethod(lambda _: None)

    _export(Task(), SESSION / "texture.glb", layers, frame, None, "en")
    template = (ROOT / "assets/runtime/scene_viewer.html").read_text(encoding="utf-8")
    _export(Task(), SESSION / "texture.html", layers, frame, template, "es")
    assert any(layer.texture for layer in layers)
    for locale, title in (("es", "Vista previa · Textura del drapeado"),
                          ("en", "Preview · Drape texture"), ("pt", "Prévia · Textura sobre o terreno")):
        set_language(locale)
        start = perf_counter()
        capture_scene_image(scene.canvas, SESSION / f"texture-preview-{locale}.png", title=title, size=(950, 650))
        print("DRAPE_PREVIEW", locale, round(perf_counter() - start, 4))
    previous = IntegratedScene.add_asset(iface, before).entries[-1]
    set_language("es")
    scene.options[(scene.entries[0].scene_id, "context_0")] = {"visible": False}
    scene.refresh_layers()
    wait(lambda: not scene.render_queue.pending)
    for locale, title in (("es", "Vista previa · Color por celda"),
                          ("en", "Preview · Colour by cell"), ("pt", "Prévia · Cor por célula")):
        set_language(locale)
        start = perf_counter()
        capture_scene_image(scene.canvas, SESSION / f"texture-before-{locale}.png", title=title, size=(950, 650))
        print("DRAPE_BASELINE", locale, round(perf_counter() - start, 4), previous.layers[-1].featureCount())

    points = SESSION / "points.csv"
    points.write_text("x,y,z,valor\n" + f"{WEST+320},{SOUTH+400},110,1.25\n{WEST+480},{SOUTH+510},135,2.5\n",
                      encoding="ascii")
    model = SESSION / "blocks.csv"
    model.write_text("x,y,z,dx,dy,dz,valor\n" + f"{WEST+260},{SOUTH+500},80,20,20,20,3.5\n"
                     f"{WEST+285},{SOUTH+500},82,20,20,20,4.5\n", encoding="ascii")
    for path, kind in ((points, "points"), (model, "blocks")):
        detection, = detect_files([path])
        mapping = dict(x="x", y="y", z="z", dx="dx", dy="dy", dz="dz", value="valor")
        settings = dict(kind=kind, crs=CRS, scene_crs=CRS, ve=1.25, pivot=90., vertical="orthometric",
                        units="nT", density="", z_factor=1., attribute="valor", mapping=mapping, representation="blocks")
        IntegratedScene.add_asset(iface, build_asset(detection, settings, SESSION))
    positions = np.array([[WEST+130, SOUTH+400, 150], [WEST+170, SOUTH+400, 160], [WEST+220, SOUTH+410, 170]])
    flight = VectorContext("Survey", "value", "line", [(positions, 5.5, 0)], {0: {}},
                           ColorState.from_values("context", [5.5]))
    config = dict(dem=None, terrain=None, radar=False, posts=False, profile=False, units="nT", vertical="scene",
                  no_coverage="No coverage")
    IntegratedScene.add_asset(iface, flight_asset(flight, SESSION, config, metadata))
    wait(lambda: not scene.render_queue.pending)
    pdal = scene_point_export.pdal_executable()
    assert pdal
    print(subprocess.check_output([pdal, "--version"], text=True).strip())
    for locale, suffix in (("es", "las"), ("en", "laz"), ("pt", "las")):
        set_language(locale)
        name = point_export_title()
        # Rebuild the actual scene menu in the selected language.
        from qgis.PyQt.QtWidgets import QVBoxLayout, QWidget
        from TerraWorkbench.ui.scene_panel_actions import add_scene_actions

        panel = QWidget(scene)
        layout = QVBoxLayout(panel)
        add_scene_actions(layout, scene)
        menu = next(menu for menu in panel.findChildren(QMenu) if any(a.text() == name for a in menu.actions()))
        menu.popup(panel.mapToGlobal(QPoint(0, 0)))
        grab(menu, f"point-export-{locale}")
        menu.hide()
        target = SESSION / f"points-{locale}.{suffix}"
        with patch.object(QFileDialog, "getSaveFileName", return_value=(str(target), "")):
            next(action for action in menu.actions() if action.text() == name).trigger()
        wait(lambda: target.is_file() and scene._point_export_task is None)
        data = json.loads(subprocess.check_output([pdal, "info", "--metadata", str(target)], text=True))
        assert data["metadata"]["count"] == 7 and "32718" in data["metadata"]["srs"]["wkt"]
        data = json.loads(subprocess.check_output([pdal, "info", "--point", "0-6", str(target)], text=True))
        observed = sorted((row["SourceType"], row["Value"], row["Z"]) for row in data["points"]["point"])
        assert observed == [(1, 1.25, 110), (1, 2.5, 135), (2, 5.5, 150), (2, 5.5, 160), (2, 5.5, 170),
                            (3, 3.5, 80), (3, 4.5, 82)], observed
        print("POINT_READBACK", locale, suffix, observed)
        panel.deleteLater()
    sources, models = scene_point_export.point_sources(scene)
    run_pdal = scene_point_export._run

    def unavailable_laz(exe, pipeline, cancel):
        if json.loads(pipeline.read_text(encoding="utf-8"))[-1]["filename"].endswith(".laz"):
            return 1, "LAZ compression unsupported"
        return run_pdal(exe, pipeline, cancel)

    with patch.object(scene_point_export, "_run", side_effect=unavailable_laz):
        fallback, count = scene_point_export.export_scene_points(SESSION / "fallback.laz", CRS, sources, models, pdal)
    assert fallback.suffix == ".las" and fallback.is_file() and count == 7
    print("POINT_LAZ_FALLBACK_OK")
    print("SCENE_OUTPUTS_OK", flush=True)
    scene.shutdown()
    plugin.unload()


def run():
    try:
        main()
    except Exception:
        traceback.print_exc()
        for name in list(iface.views):
            iface.closeMapCanvas3D(name)
        QgsApplication.instance().exit(1)
    else:
        QgsApplication.instance().quit()


if __name__ == "__main__":
    QTimer.singleShot(0, run)
