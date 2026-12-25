"""Measure the integrated scene's project XML using the QGIS offscreen host."""

import json
import os
from pathlib import Path
import runpy
import traceback
from unittest.mock import patch
from xml.etree import ElementTree
from zipfile import ZipFile

import numpy as np
from qgis._3d import Qgs3DMapSettings
from qgis.core import QgsApplication, QgsCoordinateReferenceSystem, QgsProject, QgsReadWriteContext
from qgis.PyQt.QtCore import QCoreApplication, QEvent, QTimer
from qgis.PyQt.QtGui import QGuiApplication
from qgis.PyQt.QtWidgets import QMessageBox
from qgis.PyQt.QtXml import QDomDocument
from qgis.utils import iface


ROOT = Path(os.environ["TW_SOURCE"])
OUTPUT = Path(os.environ["TW_LIFECYCLE_DIR"])
LIMIT = 2_000_000
NATIVE_NAMES = {"Project 3D", "Closed native view"}


def native_views(project):
    """Stage real 3D settings as QgisApp does before writeProject completes."""
    document = QDomDocument()
    assert document.setContent("<qgis><mapViewDocks3D/></qgis>")[0]
    root = document.documentElement()
    container = root.firstChildElement("mapViewDocks3D")
    for name in (*sorted(NATIVE_NAMES), "TerraWorkbench-Integrated"):
        element = document.createElement("view")
        element.setAttribute("name", name)
        element.setAttribute("isOpen", int(name != "Closed native view"))
        settings = Qgs3DMapSettings()
        settings.setCrs(project.crs())
        settings.setTerrainVerticalScale(2.5 if name == "Project 3D" else 1.)
        element.appendChild(settings.writeXml(document, QgsReadWriteContext()))
        container.appendChild(element)
    assert project.viewsManager().readXml(root, document)
    return document


def inspect_project(path):
    if path.suffix == ".qgz":
        with ZipFile(path) as archive:
            member, = [item for item in archive.infolist() if item.filename.endswith(".qgs")]
            assert member.file_size < LIMIT, member.file_size
            xml = archive.read(member)
    else:
        assert path.stat().st_size < LIMIT, path
        xml = path.read_bytes()
    root = ElementTree.fromstring(xml)
    views = root.findall("./mapViewDocks3D/*")
    layers = root.findall("./projectlayers/maplayer")
    scene = root.find("terraWorkbenchIntegratedScene")
    print(f"{path.name} file={path.stat().st_size} xml={len(xml)} layers={len(layers)} "
          f"scene={len(scene.text.encode('utf-8')) if scene is not None else 0} "
          f"view_children={[element.tag for element in views]}", flush=True)
    assert len(root.findall(".//mapViewDocks3D")) == 1
    assert all(element.tag == "view" for element in views)
    assert {element.get("name") for element in views} == NATIVE_NAMES
    assert len(views) == len(NATIVE_NAMES)
    assert all("transientDisplay" not in ElementTree.tostring(layer, encoding="unicode")
               for layer in layers)
    return len(xml), {layer.findtext("id") for layer in layers}


def main():
    helpers = runpy.run_path(str(ROOT / "tests/qgis_inversion_3d_context_smoke.py"))
    helpers["load_package"]()
    from TerraWorkbench.qgis_plugin.integrated_scene_project import camera_state, project_exaggerations
    from TerraWorkbench.qgis_plugin.inversion_scene import build_display_record
    from TerraWorkbench.qgis_plugin.plugin import TerraWorkbenchPlugin
    from TerraWorkbench.qgis_plugin.scene_drop_import import build_asset
    from TerraWorkbench.qgis_plugin.scene_faults import fault_asset
    from TerraWorkbench.qgis_plugin.scene_layer_elevation import apply_layer_elevation, elevation_expression
    from TerraWorkbench.qgis_plugin.scene_planar import planar_asset
    from TerraWorkbench.qgis_plugin.scene_session import SceneSession
    from TerraWorkbench.qgis_plugin.scene_vector_z import export_vector_z, publish_vector_z
    from TerraWorkbench.terraworkbench_core.inversion_viewer import load_inversion_result
    from TerraWorkbench.terraworkbench_core.scene_drop_detect import detect_files
    from TerraWorkbench.ui.inversion_3d_context import ContextSelection
    from TerraWorkbench.ui.integrated_scene import IntegratedScene

    project = QgsProject.instance()
    plugin = TerraWorkbenchPlugin(iface)
    with patch("TerraWorkbench.qgis_plugin.plugin.show_dependency_dialog"):
        plugin.initGui()
    project.setCrs(QgsCoordinateReferenceSystem(helpers["CRS"]))
    iface.mapCanvas().setDestinationCrs(project.crs())
    wait = helpers["wait_for"]
    print(f"qpa={QGuiApplication.platformName()} project={QgsApplication.platformName()}", flush=True)

    def save(stage):
        results = {}
        for suffix in ("qgs", "qgz"):
            path = OUTPUT / f"{stage}.{suffix}"
            print(f"save={path.name}", flush=True)
            assert project.write(str(path)), project.error()
            results[suffix] = inspect_project(path)
        return results

    # Hold the input DOM during the first save, as the native host does.
    # This isolates the plugin's inspection/filtering from the input producer.
    native_document = native_views(project)
    save("00-native-views")
    del native_document
    crs = project.crs().toWkt()
    meta = dict(crs=crs, ve=1., pivot=0., vertical="orthometric")
    coords, density, traces, intervals, flight, dem = helpers["synthetic_inputs"](project)

    def import_source(path, kind, **options):
        item, = detect_files([path])
        options = dict(kind=kind, crs=crs, scene_crs=crs, vertical="orthometric", z_factor=1.,
                       ve=1., pivot=0., units="", density="", attribute="", mapping={},
                       representation="surfaces") | options
        return IntegratedScene.add_asset(iface, build_asset(item, options, OUTPUT))

    def settle(scene):
        wait(lambda: not scene.render_queue.pending and not scene.render_queue.pending_jobs())

    scene = import_source(OUTPUT / "dem.tif", "raster")
    settle(scene)
    save("01-terrain")
    source = OUTPUT / "points.csv"
    source.write_text("x,y,z,mass\n" + "".join(
        f"{479800 + i % 180 * 2},{4499820 + i // 180 * 2},{47 + i % 9},{i % 101}\n"
        for i in range(9000)), encoding="utf-8")
    import_source(source, "points", mapping={"x": "x", "y": "y", "z": "z", "value": "mass"})
    point_key = (scene.entries[-1].scene_id, "context_0")
    settle(scene)
    save("02-points")
    scene.set_point_size(point_key, ["mass", 7., 30.])
    settle(scene)
    assert scene.box_layers[point_key].featureCount() == 9000
    assert project.mapLayer(scene.box_layers[point_key].id()) is None
    save("03-scaled")

    # The original test used small scratch layers. The evaluated display layer
    # persists through its GeoPackage and preserves the elevation after reload.
    expression = '"cota_m"'
    path = export_vector_z(flight, elevation_expression(expression, 12.), 12., OUTPUT)
    derived = publish_vector_z(flight, path, "Evaluated flight height")
    apply_layer_elevation(flight, "absolute", 12., expression=expression)
    derived_id = derived.id()
    moved = next(derived.getFeatures())
    assert next(moved.geometry().vertices()).z() == 127
    save("04-height-expression")
    bounds = dem.extent()
    placement = dict(mode="horizontal", coordinates=[
        35., bounds.xMinimum(), bounds.yMinimum(), bounds.xMaximum(), bounds.yMaximum()])
    IntegratedScene.add_asset(iface, planar_asset(OUTPUT / "dem.tif", OUTPUT, placement, meta))
    IntegratedScene.add_asset(iface, planar_asset(
        OUTPUT / "dem.tif", OUTPUT, placement | {
            "mode": "drape", "terrain": dict(kind="dem", path=dem.source(), crs=crs)}, meta))
    fault_trace = np.array([[479825., 4499840., 65.], [479965., 4500020., 40.], [480060., 4500060., 25.]])
    IntegratedScene.add_asset(iface, fault_asset("Fault", OUTPUT, [fault_trace], 60., 100., 50., meta))
    settle(scene)
    save("05-planar-drape-fault")
    source = OUTPUT / "inversion.npz"
    np.savez(source, density=density, cell_centers=coords + helpers["ORIGIN"],
             cell_widths=np.broadcast_to([18., 18., 16.], coords.shape), active=np.ones(len(coords), bool))
    source.with_suffix(".json").write_text(json.dumps({"crs": crs}), encoding="utf-8")
    model = load_inversion_result(source)
    record = build_display_record(model, "density", "surfaces", [.19], OUTPUT / "inversion.gpkg",
                                  controls={"voxel_size": 6.})
    IntegratedScene.add_result(iface, model, record, source, ContextSelection())
    sections = scene.entries[-1].sections
    sections.checks[2].setChecked(True)
    sections.refresh()
    settle(scene)
    assert sections.visible_layers() and all(project.mapLayer(layer.id()) is None
                                             for layer in sections.visible_layers())
    save("06-live-section")
    for layer in (traces, intervals, flight):
        project.removeMapLayer(layer.id())
    scene.view_tools.edit_view("Plan", camera_state(scene.canvas))
    scene.view_tools.set_light([125., 43., 1.2])
    scene.view_tools.set_clip_box([[479870., 4499800., -100.], [480250., 4500200., 150.]])
    scene.add_to_project()
    settle(scene)
    assert 0 < scene.box_layers[point_key].featureCount() < 9000
    assert project_exaggerations(project) == {"Project 3D": 2.5}
    original = save("07-clipped-and-published")
    expected = scene.snapshot()
    for cycle in range(1, 6):
        previous = "07-clipped-and-published" if cycle == 1 else f"cycle-{cycle - 1}"
        extension = "qgz" if cycle % 2 else "qgs"
        assert project.read(str(OUTPUT / f"{previous}.{extension}")), project.error()
        wait(lambda: IntegratedScene.current(iface) is not None)
        scene = IntegratedScene.current(iface)
        scene.refresh_layers()
        settle(scene)
        snapshot = scene.snapshot()
        assert [entry["layers"] for entry in snapshot["entries"]] == [entry["layers"] for entry in expected["entries"]]
        assert snapshot["view_tools"] == expected["view_tools"]
        assert snapshot["entries"][-1]["planes"] == expected["entries"][-1]["planes"]
        assert scene.options[point_key]["point_size"] == ["mass", 7., 30.]
        assert project.mapLayer(derived_id).featureCount() == 1
        assert project_exaggerations(project) == {"Project 3D": 2.5}
        for suffix, (size, ids) in save(f"cycle-{cycle}").items():
            original_size, original_ids = original[suffix]
            assert ids == original_ids
            assert abs(size - original_size) < 8192, (cycle, suffix, size, original_size)

    state = scene.snapshot()
    scene.shutdown()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    session = SceneSession()
    session.checkpoint(state)
    marker, = session.markers
    recovery = json.loads(marker.read_text(encoding="utf-8"))
    marker.write_text(json.dumps(recovery | {"pid": 0}), encoding="utf-8")
    with patch.object(QMessageBox, "exec", return_value=QMessageBox.StandardButton.Yes):
        scene = IntegratedScene.restore_project(iface, None)
    assert scene is not None and scene.safe_mode
    settle(scene)
    for suffix, (size, ids) in save("08-safe-recovery").items():
        assert size < original[suffix][0] + 8192
        assert ids == original[suffix][1]
    scene.shutdown()
    plugin.unload()
    print("PROJECT_SIZE_OK", flush=True)


def run():
    try:
        main()
    except Exception:
        traceback.print_exc()
        for name in list(iface.views):
            canvas, _ = iface.views[name]
            if getattr(canvas, "tw_release", None):
                canvas.tw_release()
            iface.closeMapCanvas3D(name)
        QgsApplication.instance().exit(1)
    else:
        QgsApplication.instance().quit()


QTimer.singleShot(0, run)
