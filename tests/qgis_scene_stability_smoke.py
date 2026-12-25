"""Stress the real QGIS canvas and collect cycle timings and process memory."""

import ctypes
from dataclasses import replace
import json
import os
from pathlib import Path
from time import perf_counter
import weakref

import numpy as np
from osgeo import gdal
from qgis.core import QgsApplication, QgsProject, QgsRasterLayer
from qgis.PyQt import sip
from qgis.PyQt.QtCore import QCoreApplication, QEvent, QTimer
from qgis.PyQt.QtGui import QImage
from qgis.PyQt.QtWidgets import QApplication, QMessageBox


def working_set():
    class Counters(ctypes.Structure):
        _fields_ = [("size", ctypes.c_ulong), ("faults", ctypes.c_ulong)] + [
            (name, ctypes.c_size_t) for name in ("peak", "working", "peak_pool", "pool", "peak_page_pool",
                                                "page_pool", "page", "peak_page", "private")
        ]

    values = Counters()
    values.size = ctypes.sizeof(values)
    process = ctypes.windll.kernel32.GetCurrentProcess
    process.restype = ctypes.c_void_p
    query = ctypes.windll.psapi.GetProcessMemoryInfo
    query.argtypes = (ctypes.c_void_p, ctypes.POINTER(Counters), ctypes.c_ulong)
    if not query(process(), ctypes.byref(values), values.size):
        raise ctypes.WinError()
    return values.working, values.peak, values.private


def raster_files(session, scene):
    low, high = scene.entries[0].model.bounds
    east, north = low[:2] - 40
    dx, dy = (high[:2] + 40 - (east, north)) / 64
    files = []
    for name, driver, base in (("dem-a.tif", "GTiff", 20.), ("dem-b.img", "HFA", 40.), ("drape.tif", "GTiff", 0.)):
        path = session / name
        file = gdal.GetDriverByName(driver).Create(str(path), 64, 64, 1, gdal.GDT_Float32)
        file.SetGeoTransform((east, dx, 0., north + 64*dy, 0., -dy))
        file.SetProjection(scene.canvas.mapSettings().crs().toWkt())
        y, x = np.mgrid[:64, :64]
        file.GetRasterBand(1).WriteArray(base + .2*x + .3*y + 2*np.sin(x/8))
        file = None
        layer = QgsRasterLayer(str(path), name, "gdal")
        assert layer.isValid()
        QgsProject.instance().addMapLayer(layer, False)
        files.append(layer.id())
    return files


def exercise(iface, scene, file, wait_for):
    from TerraWorkbench.qgis_plugin.inversion_scene import capture_scene_image
    from TerraWorkbench.qgis_plugin.scene_session import SceneSession, _atomic_json
    from TerraWorkbench.ui.integrated_scene import IntegratedScene

    session = Path(os.environ["TW_LIFECYCLE_DIR"])
    project = QgsProject.instance()
    print(f"STRESS_BEGIN pid={os.getpid()} platform={QgsApplication.platformName()}", flush=True)

    def settled(scene):
        wait_for(lambda: not scene.render_queue.pending and not scene.render_queue.pending_jobs())

    def active():
        wait_for(lambda: IntegratedScene.current(iface) is not None)
        result = IntegratedScene.current(iface)
        settled(result)
        return result

    def parts(scene):
        return {layer.customProperty("TerraWorkbench/scenePart") for layer in scene.canvas.tw_visible_layers}

    def context(scene, index, dem, drape):
        entry = scene.entries[index]
        previous = entry.record["path"]
        entry.selection = replace(entry.selection, vectors=(), dem=dem, raster=drape, raster_units="nT")
        scene.rebuild(entry, entry.record["display_thresholds"])
        wait_for(lambda: entry.task is None)
        settled(scene)
        assert entry.record["path"] != previous, scene.status.text()
        assert "terrain" in parts(scene)

    dem_a, dem_b, drape = raster_files(session, scene)
    start = perf_counter()
    log = session / "estres.jsonl"
    closed_canvases = []
    for n in range(1, 21):
        cycle = perf_counter()
        print(f"STRESS_CYCLE_BEGIN {n}", flush=True)
        canvas = scene.canvas
        ve = 1.1 if n % 2 else 1.25
        scene.set_exaggeration(ve)
        settled(scene)
        assert all(entry.record["exaggeration"] == ve for entry in scene.entries)
        context(scene, 0, dem_a, drape)
        assert "drape" in parts(scene)
        context(scene, 0, dem_b, "" if n % 2 else drape)
        assert ("drape" in parts(scene)) == (n % 2 == 0)
        key = (scene.entries[0].scene_id, "isosurfaces")
        scene.options.setdefault(key, {})["visible"] = False
        scene.refresh_layers()
        settled(scene)
        assert scene.elements()[key][2] not in canvas.tw_visible_layers
        scene.options[key]["visible"] = True
        scene.refresh_layers()
        settled(scene)
        assert scene.elements()[key][2] in canvas.tw_visible_layers
        assert scene.canvas is canvas
        assert project.write()
        scene.dispose()
        wait_for(lambda: not scene.alive)
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        closed_canvases.append(weakref.ref(canvas))
        del canvas
        assert project.read(str(file))
        scene = active()
        assert len(scene.entries) == 2 and scene.entries[0].selection.dem == dem_b
        rss, peak, private = working_set()
        wrappers = [ref() for ref in closed_canvases if ref() is not None]
        row = {"cycle": n, "seconds": perf_counter() - cycle, "rss_bytes": rss, "peak_rss_bytes": peak,
               "private_bytes": private, "project_layers": len(project.mapLayers()),
               "closed_canvas_wrappers": len(wrappers), "closed_native_canvases_live": sum(
                   not sip.isdeleted(wrapper) for wrapper in wrappers)}
        del wrappers
        with log.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(row) + "\n")
        print(f"STRESS_CYCLE {row}", flush=True)
    print(f"STRESS_20_OK {perf_counter() - start:.3f}s", flush=True)

    # Reproduce the persistent state an interrupted previous process leaves.
    state = scene.scene_state(project.pathResolver(), scene.last_camera)
    absolute_state = scene.scene_state(type(project.pathResolver())(), scene.last_camera)
    marker = next(iter(scene.session.markers))
    scene.shutdown()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    if os.environ.get("TW_SCENE_SEED_RECOVERY") == "1":
        _atomic_json(marker, {"active": True, "pid": os.getpid(), "scene": absolute_state})
        print(f"RECOVERY_SEEDED pid={os.getpid()} marker={marker}", flush=True)
        return
    _atomic_json(marker, {"active": True, "pid": 0, "scene": absolute_state})
    assert SceneSession.recovery()["scene"]["entries"]

    def accept_recovery():
        dialog = QApplication.activeModalWidget()
        assert isinstance(dialog, QMessageBox)
        dialog.button(QMessageBox.StandardButton.Yes).click()

    QTimer.singleShot(0, accept_recovery)
    safe = IntegratedScene.restore_project(iface, state)
    settled(safe)
    assert safe.safe_mode and "drape" not in parts(safe) and "terrain" in parts(safe)
    assert len(safe.canvas.tw_visible_layers) <= 12
    safe.copy_diagnostics()
    assert "adapters" in QApplication.clipboard().text()
    path = capture_scene_image(safe.canvas, session / "escena_3d_modo_seguro.png")
    assert not QImage(str(path)).isNull()
    safe.shutdown()
    QgsApplication.processEvents()
    assert SceneSession.recovery() is None
    print("RECOVERY_SAFE_MODE_OK", flush=True)
