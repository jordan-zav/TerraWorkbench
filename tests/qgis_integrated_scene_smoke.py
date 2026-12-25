"""Synthetic native QGIS integration exercised by qgis_inversion_3d_offscreen_host.py."""

import ctypes
import faulthandler
import json
import os
from pathlib import Path
import runpy
import time
import traceback

import numpy as np
from qgis.core import QgsApplication, QgsCoordinateReferenceSystem, QgsProject, QgsVector3D
from qgis.PyQt import sip
from qgis.PyQt.QtCore import QCoreApplication, QEvent, QTimer, QT_VERSION_STR, QVariant
from qgis.PyQt.QtGui import QFontDatabase, QImage, QPainter
from qgis.utils import iface


ROOT = Path(os.environ["TW_SOURCE"])
SESSION = Path(os.environ["TW_LIFECYCLE_DIR"])
helpers = runpy.run_path(str(ROOT / "tests/qgis_inversion_3d_context_smoke.py"))
HOLD = []


def native_capture(canvas, path):
    """Call QGIS 3.44's native image export, which is absent from Windows SIP."""
    helpers["wait_for"](lambda: canvas.scene().totalPendingJobsCount() == 0)
    print(f"NATIVE_CAPTURE_REQUEST exposed={canvas.isExposed()} visible={canvas.isVisible()} "
          f"size={canvas.width()}x{canvas.height()} platform={QgsApplication.platformName()}", flush=True)
    qt = ctypes.CDLL(f"Qt{QT_VERSION_STR.split('.', 1)[0]}Core.dll")
    data = getattr(qt, "?constData@QVariant@@QEBAPEBXXZ")
    data.argtypes, data.restype = [ctypes.c_void_p], ctypes.c_void_p
    qgis = ctypes.CDLL("qgis_3d.dll")
    capture = getattr(qgis, "?saveAsImage@Qgs3DMapCanvas@@QEAAXAEBVQString@@0@Z")
    capture.argtypes, capture.restype = [ctypes.c_void_p] * 3, None
    filename, format_name = QVariant(str(path)), QVariant("PNG")
    capture(sip.unwrapinstance(canvas), data(sip.unwrapinstance(filename)), data(sip.unwrapinstance(format_name)))

    deadline = time.monotonic() + 8
    while time.monotonic() < deadline:
        canvas.requestUpdate()
        QgsApplication.processEvents()
        if path.is_file():
            output = QImage(str(path))
            if output.width() >= 400:
                if varied_pixels(output, 0, 0, output.width(), output.height()) > 5:
                    return
                raise RuntimeError(f"QGIS native capture returned a {output.width()}x{output.height()} blank frame")
        time.sleep(.02)

    raise RuntimeError("QGIS native capture did not save an image within 8 seconds")


def varied_pixels(image, x, y, width, height):
    return len({image.pixel(x + dx, y + dy)
                for dx in range(0, width, 5) for dy in range(0, height, 5)})


def main():
    helpers["load_package"]()
    from TerraWorkbench.qgis_plugin.integrated_scene_project import camera_state, drillhole_layers, project_exaggerations
    from TerraWorkbench.qgis_plugin.inversion_scene import camera_controller, capture_scene_image
    from TerraWorkbench.qgis_plugin.plugin import TerraWorkbenchPlugin
    from TerraWorkbench.terraworkbench_core.inversion_viewer import load_inversion_result
    from TerraWorkbench.ui.i18n import set_language
    from TerraWorkbench.ui.integrated_scene import IntegratedScene
    from TerraWorkbench.ui.inversion_3d import Inversion3DDialog
    from TerraWorkbench.ui.inversion_viewer import InversionViewerDock
    from TerraWorkbench.ui.inversion_3d_context import ContextSelection
    from TerraWorkbench.terraworkbench_core.inversion_cartography import cage_graduations

    font_dir = Path(os.environ["WINDIR"]) / "Fonts"
    QFontDatabase.addApplicationFont(str(font_dir / "arial.ttf"))
    set_language("es")
    project = QgsProject.instance()
    crs = QgsCoordinateReferenceSystem(helpers["CRS"])
    project.setCrs(crs)
    iface.mapCanvas().setDestinationCrs(crs)
    coords, density, traces, intervals, flight, _ = helpers["synthetic_inputs"](project)
    traces.setName("Trace - [OpenLog simulado]")
    intervals.setCustomProperty("OpenLog/simulation", True)
    intervals.setName("OpenLog - intervalos simulados")
    assert {layer.id() for layer in drillhole_layers(project)} == {traces.id(), intervals.id()}
    assert flight.id() not in {layer.id() for layer in drillhole_layers(project)}
    print("DETECTION_OK", flush=True)
    plugin = TerraWorkbenchPlugin(iface)
    project.writeProject.connect(plugin._prepare_project_save)
    project.readProject.connect(plugin._remember_inversion_path)
    project.aboutToBeCleared.connect(plugin._forget_inversion_path)
    project.cleared.connect(plugin._release_project_view_document)
    project.projectSaved.connect(plugin._detach_saved_project_views)
    HOLD.append(plugin)

    def add(name, values, levels, *, model_crs=helpers["CRS"], vectors=()):
        path = SESSION / f"{name}.npz"
        np.savez(path, cell_centers=coords + helpers["ORIGIN"],
                 cell_widths=np.broadcast_to([18., 18., 16.], coords.shape),
                 active=np.ones(len(coords), bool), **{name: values})
        path.with_suffix(".json").write_text(json.dumps({"crs": model_crs}), encoding="utf-8")
        viewer = InversionViewerDock(iface, iface.mainWindow())
        viewer.timer.stop()
        viewer.path, viewer.model, viewer.output = path, load_inversion_result(path), SESSION
        viewer.property.addItem(name, name)
        dialog = Inversion3DDialog(viewer)
        dialog.threshold.setText(levels)
        if vectors:
            dialog.context_selection = ContextSelection(vectors)
            dialog.context_snapshot = dialog.context_selection.snapshot(viewer.model)
        HOLD.extend((viewer, dialog))
        dialog.integrate.click()
        helpers["wait_for"](lambda: dialog.task is None)
        print(f"ADD_{name}={dialog.status.text()}", flush=True)
        return dialog

    add("density", density, ".19")
    scene = IntegratedScene.current(iface)
    assert scene and len(scene.entries) == 1
    susceptibility = .05 * np.exp(-np.sum(((coords - [101, 16, -67]) / [57, 76, 49]) ** 2, axis=1))
    mismatch = add("susceptibility", susceptibility, ".028", model_crs="EPSG:26911")
    assert "El modelo requiere reproyección antes de incorporarse." in mismatch.status.text()
    assert len(scene.entries) == 1
    add("susceptibility", susceptibility, ".028", vectors=((flight.id(), "", "cota_m"),))
    assert len(scene.entries) == 2
    first, second = scene.entries
    from dataclasses import replace
    from TerraWorkbench.qgis_plugin.inversion_scene import scene_color_state
    from TerraWorkbench.qgis_plugin.inversion_scene_image import colorbars
    from qgis._3d import QgsPhongMaterialSettings, QgsPolygon3DSymbol, QgsRuleBased3DRenderer
    from qgis.PyQt.QtGui import QColor

    def assert_style(entry, ramp, level):
        state = scene_color_state(entry.record, entry.model)
        assert state.ramp == ramp
        layer = next(layer for layer in entry.layers
                     if layer.customProperty("TerraWorkbench/scenePart") == "isosurfaces")
        rule, = sip.cast(layer.renderer3D(), QgsRuleBased3DRenderer).rootRule().children()
        material = sip.cast(sip.cast(rule.symbol(), QgsPolygon3DSymbol).materialSettings(), QgsPhongMaterialSettings)
        assert material.ambient().name() == QColor(*map(int, state.rgba(level)[:3])).name()
        return state

    density_style = assert_style(first, "diverging", .19)
    magnetic_style = assert_style(second, "sequential", .028)
    assert first.record["units"] == "g/cm³"
    second.apply_color_state(replace(magnetic_style, opacity=.89))
    first.apply_color_state(replace(density_style, opacity=.83))
    scene.set_exaggeration(1.25)
    helpers["wait_for"](lambda: not scene.render_queue.pending and not scene.render_queue.pending_jobs())
    assert len(scene.image_entries()) == 2 and scene.legends.count() == 6
    assert sum(key[1].startswith("context_") for key in scene.elements()) == 3
    assert sum(key[0] == "frame" for key in scene.elements()) == 4
    assert 4 <= len(list(cage_graduations(first.model.bounds))[2].values) <= 6
    captions = [title for record, model, layers in scene.image_entries()
                for _, title in colorbars(record, model, {layer.customProperty("TerraWorkbench/scenePart")
                                                          for layer in layers})]
    assert "Sondajes - ley_pct" in captions
    roots = [scene.tree.topLevelItem(i) for i in range(scene.tree.topLevelItemCount())]
    assert [item.text(0) for item in roots[-2:]] == ["Contexto", "Marco"]
    assert roots[-1].childCount() == 4
    assert [roots[-2].child(i).childCount() for i in range(3)] == [2, 0, 1]
    assert roots[-2].child(1).isHidden()
    assert any(roots[-2].child(0).child(i).text(0) == "OpenLog - trazas simuladas" for i in range(2))
    assert all(item.toolTip(0) for item in roots)
    controller = camera_controller(scene.canvas)
    target = QgsVector3D(*map(float, scene.bounds().mean(axis=0)))
    controller.setLookingAtMapPoint(target, 1030., 62., 32.)
    decorated = SESSION / "escena_3d_leyendas.png"
    capture_scene_image(scene.canvas, decorated)
    scene.setFloating(True)
    scene.resize(470, 1050)
    scene.tree.setMinimumHeight(285)
    QgsApplication.processEvents()
    panel_pixels = scene.grab().toImage()
    frame = QImage(str(decorated))
    assert not panel_pixels.isNull() and not frame.isNull()
    geometry_colors = varied_pixels(frame, 300, 200, 950, 620)
    print(f"CAMERA={camera_state(scene.canvas)} FOV={scene.canvas.mapSettings().fieldOfView()} "
          f"GEOMETRY_COLORS={geometry_colors}", flush=True)
    assert geometry_colors > 30, "Integrated PNG has no rendered inversion geometry"
    combined = QImage(frame.width()+panel_pixels.width(), frame.height(), QImage.Format.Format_RGB32)
    combined.fill(scene.palette().window().color())
    painter = QPainter(combined)
    painter.drawImage(0, 0, frame)
    painter.drawImage(frame.width(), 0, panel_pixels)
    painter.end()
    # The Windows style of QGIS 4 needs a taller panel than the frame.
    assert panel_pixels.height() >= frame.height(), (panel_pixels.size(), frame.size())
    assert not scene.tree.horizontalScrollBar().isVisible()
    assert combined.save(str(SESSION / "escena_3d_integrada.png"))
    print("THREE_LEGENDS_AND_TREE_OK", flush=True)

    first.sections.checks[0].setChecked(True)
    first.sections.sides[0].setCurrentIndex(first.sections.sides[0].findData(-1))
    first.sections.refresh()
    second.sections.set_trace([[479900., 4499960.], [480210., 4500050.]])
    scene.set_opacity((first.scene_id, "isosurfaces"), .62)
    flight_key = next(key for key in scene.elements() if key[0] == second.scene_id and key[1].startswith("context_"))
    scene.options[flight_key] = {"visible": False}
    scene.refresh_layers()
    helpers["wait_for"](lambda: not scene.render_queue.pending and not scene.render_queue.pending_jobs())
    surface = next(layer for layer in first.layers
                   if layer.customProperty("TerraWorkbench/scenePart") == "isosurfaces")
    assert abs(surface.opacity() - .62) < 1e-6
    scene.project_button.click()
    layer_tree = project.layerTreeRoot()
    exported = [layer for entry in scene.entries for layer in entry.layers
                if layer_tree.findLayer(layer.id()).itemVisibilityChecked()]
    assert exported and all(layer.renderer3D() for layer in exported)
    assert all(layer.customProperty("TerraWorkbench/verticalExaggeration") == 1.25 for layer in exported)
    print("NATIVE_RENDERERS_OK", flush=True)
    from qgis._3d import Qgs3DMapSettings
    settings = Qgs3DMapSettings()
    settings.setTerrainVerticalScale(1.25)
    from qgis.core import QgsReadWriteContext
    from qgis.PyQt.QtXml import QDomDocument
    doc = QDomDocument()
    views = doc.createElement("mapViewDocks3D")
    view = doc.createElement("view")
    view.setAttribute("name", "Native project 3D")
    view.appendChild(settings.writeXml(doc, QgsReadWriteContext()))
    views.appendChild(view)
    root = doc.createElement("qgis")
    root.appendChild(views)
    doc.appendChild(root)
    project.viewsManager().readXml(root, doc)
    assert project_exaggerations(project) == {"Native project 3D": 1.25}
    print("PROJECT_Z_SCALES_OK", flush=True)
    saved_pose = camera_state(scene.canvas)
    first_id = first.scene_id
    file = SESSION / "scene.qgz"
    project.setFileName(str(file))
    assert project.write()
    print("QGZ_WRITTEN", flush=True)
    # This host uses deleteLater() for its window containers. Release the
    # integrated canvas before QGIS clears the live layers on project.read().
    scene.shutdown()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    QgsApplication.processEvents()
    assert IntegratedScene.current(iface) is None
    print("INTEGRATED_CANVAS_CLOSED", flush=True)
    assert project.read(str(file))
    print("QGZ_READ", flush=True)
    faulthandler.dump_traceback_later(20)
    helpers["wait_for"](lambda: IntegratedScene.current(iface) is not None)
    faulthandler.cancel_dump_traceback_later()
    print("RESTORE_CALLBACK_RETURNED", flush=True)
    restored = IntegratedScene.current(iface)
    helpers["wait_for"](lambda: not restored.render_queue.pending and not restored.render_queue.pending_jobs())
    assert len(restored.entries) == 2
    assert restored.entries[0].sections.cuts()
    assert restored.entries[1].sections.show_curtain.isChecked()
    assert restored.options[(first_id, "isosurfaces")]["opacity"] == .62
    assert restored is not scene
    assert restored.legends.count() == 6
    assert restored.options[flight_key]["visible"] is False
    assert len(restored.elements()) == len(scene.order)
    assert restored.entries[0].threshold.value() == 90
    assert restored.entries[0].sections.sides[0].currentData() == -1
    assert_style(restored.entries[0], "diverging", .19)
    assert assert_style(restored.entries[1], "sequential", .028).opacity == .89
    capture_scene_image(restored.canvas, SESSION / "escena_3d_reabierta.png")
    reopened = QImage(str(SESSION / "escena_3d_reabierta.png"))
    assert varied_pixels(reopened, 300, 200, 950, 620) > 30
    np.testing.assert_allclose(camera_state(restored.canvas)[0], saved_pose[0], atol=1e-4)
    np.testing.assert_allclose(camera_state(restored.canvas)[1:], saved_pose[1:], atol=1e-4)
    assert all(entry.record["exaggeration"] == 1.25 for entry in restored.entries)
    assert all(group_layer.renderer3D() for entry in restored.entries for group_layer in entry.layers)
    print("QGZ_ROUNDTRIP_OK", flush=True)

    if os.environ.get("TW_SCENE_PHASE") == "round4":
        exercise = runpy.run_path(str(ROOT / "tests/qgis_scene_round4_smoke.py"))["exercise"]
        exercise(iface, restored, plugin, helpers["wait_for"], SESSION)
        print("INTEGRATED_SCENE_SMOKE_OK", flush=True)
        return

    if os.environ.get("TW_SCENE_STRESS") == "1":
        exercise = runpy.run_path(str(ROOT / "tests/qgis_scene_stability_smoke.py"))["exercise"]
        exercise(iface, restored, file, helpers["wait_for"])
        print("INTEGRATED_SCENE_SMOKE_OK", flush=True)
        return

    original = restored.canvas.mapSettings()
    origin, extent, background = original.origin(), original.extent(), original.backgroundColor()
    restored.shutdown()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    native = iface.createNewMapCanvas3D("QGIS - proyecto 3D")
    iface.views["QGIS - proyecto 3D"][1].raise_()
    settings = native.mapSettings()
    settings.setCrs(crs)
    settings.setTransformContext(project.transformContext())
    settings.setOrigin(origin)
    settings.setExtent(extent)
    settings.setTerrainRenderingEnabled(False)
    settings.setBackgroundColor(background)
    from qgis._3d import QgsDirectionalLightSettings
    light = QgsDirectionalLightSettings()
    light.setDirection(QgsVector3D(-.5, -.4, 1.))
    light.setIntensity(1.)
    settings.setLightSources([light])
    settings.setLayers([layer for entry in restored.entries for layer in entry.layers
                        if project.layerTreeRoot().findLayer(layer.id()).itemVisibilityChecked()])
    camera_controller(native).setLookingAtMapPoint(target, 1030., 62., 32.)
    QgsApplication.processEvents()
    helpers["wait_for"](lambda: native.scene().totalPendingJobsCount() == 0)
    try:
        native_capture(native, SESSION / "vista_qgis_proyecto_3d.png")
        print("NATIVE_CAPTURE_OK", flush=True)
    except RuntimeError as error:
        print(f"NATIVE_CAPTURE_FAILED {error}", flush=True)
    finally:
        iface.closeMapCanvas3D("QGIS - proyecto 3D")
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    print("INTEGRATED_SCENE_SMOKE_OK", flush=True)


def run():
    try:
        main()
    except Exception:
        traceback.print_exc()
        for name in list(iface.views):
            canvas, _ = iface.views[name]
            if hasattr(canvas, "tw_release"):
                canvas.tw_release()
            iface.closeMapCanvas3D(name)
        QgsApplication.instance().exit(1)
    else:
        QgsApplication.instance().quit()


if __name__ == "__main__":
    QTimer.singleShot(0, run)
