"""Native QGIS --code smoke, isolated profile and Qt offscreen.

Run via a bootstrap using runpy.run_path so timer callbacks retain module globals.
TW_VIEWER_ROOT and TW_VIEWER_SESSION identify the checkout and session.
TW_VIEWER_FROZEN selects the preserved inputs instead of generated meshes.
No source files or usual QGIS profiles are changed.
"""

import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import time
import traceback
from unittest.mock import patch

import numpy as np
from qgis.core import (
    QgsApplication, QgsProject, QgsCoordinateReferenceSystem, QgsRectangle, Qgis,
)
from qgis.PyQt.QtCore import QTimer, QCoreApplication, QEvent
from qgis.PyQt.QtWidgets import QApplication
from qgis.PyQt.QtGui import QPainter, QImage, QColor
from qgis.PyQt import sip
from qgis.utils import iface
from qgis_smoke_fixtures import inversion_inputs

ROOT = Path(os.environ["TW_VIEWER_ROOT"])
SESSION = Path(os.environ["TW_VIEWER_SESSION"])
frozen_source = os.environ.get("TW_VIEWER_FROZEN")
FROZEN = (
    Path(frozen_source) if frozen_source else
    inversion_inputs(SESSION / "generated-inputs", projected=True)
)
sys.path.insert(0, str(ROOT))
for dependency in os.environ.get("TW_3D_DEPS", "").split(os.pathsep):
    if dependency:
        sys.path.append(dependency)
        import PyQt5
        if (Path(dependency)/"PyQt5").is_dir():
            PyQt5.__path__.append(str(Path(dependency)/"PyQt5"))
spec = importlib.util.spec_from_file_location("TerraWorkbench", ROOT / "__init__.py", submodule_search_locations=[str(ROOT)])
package = importlib.util.module_from_spec(spec)
sys.modules["TerraWorkbench"] = package
spec.loader.exec_module(package)

from TerraWorkbench.terraworkbench_core.inversion_viewer import load_inversion_result  # noqa: E402
from TerraWorkbench.terraworkbench_core.inversion_scene import build_scene  # noqa: E402
from TerraWorkbench.terraworkbench_core.inversion_cartography import DrapeGrid  # noqa: E402
from TerraWorkbench.qgis_plugin.inversion_scene import write_scene, load_scene, open_canvas  # noqa: E402
from TerraWorkbench.qgis_plugin.inversion_scene import scene_ramp, ramp_color  # noqa: E402
from TerraWorkbench.ui.inversion_viewer import InversionViewerDock  # noqa: E402
from TerraWorkbench.ui.i18n import set_language  # noqa: E402
from TerraWorkbench.ui.inversion_3d import default_thresholds  # noqa: E402

HOLD = []
CALLBACK_ERRORS = []
def record_callback_error(kind,value,tb):
    CALLBACK_ERRORS.append("".join(traceback.format_exception(kind,value,tb)))
sys.excepthook = record_callback_error
QApplication.setQuitOnLastWindowClosed(False)


def wait_until(predicate, timeout=60):
    deadline = time.monotonic()+timeout
    while not predicate():
        QgsApplication.processEvents()
        time.sleep(.01)
        if time.monotonic() > deadline:
            raise TimeoutError("Native 3D smoke timed out")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def convert(case, prepared, result, output, crs, *, kind):
    before = {str(p): digest(p) for p in (prepared, result)}
    with np.load(prepared, allow_pickle=False) as data:
        widths = [data[k] for k in ("hx", "hy", "hz")]
        origin = data["origin"]
        nodes = [origin[i]+np.r_[0., np.cumsum(w)] for i, w in enumerate(widths)]
        axes = [(n[:-1]+n[1:])/2 for n in nodes]
        centers = np.column_stack([v.ravel(order="F") for v in np.meshgrid(*axes, indexing="ij")])
        cell_widths = np.column_stack([v.ravel(order="F") for v in np.meshgrid(*widths, indexing="ij")])
        active = data["active"]
        terrain = {"topography": data["topo"]} if "topo" in data.files else {}
    with np.load(result, allow_pickle=False) as data:
        values = data["model"]
    folder = output/case
    folder.mkdir()
    np.savez_compressed(folder/"model.npz", model=values.ravel(order="F") if kind == "mvi" else values,
                        active=active, cell_centers=centers, cell_widths=cell_widths, **terrain)
    (folder/"viewer_manifest.json").write_text(json.dumps({"kind": kind, "crs": crs.toWkt(), "source_sha256": before}), encoding="utf-8")
    model = load_inversion_result(folder)
    assert before == {str(p): digest(p) for p in (prepared, result)}
    return model, folder, before


def capture(canvas, path):
    """Capture Qt3D's rendered frame, never a desktop or QWidget screenshot."""
    from qgis.PyQt.Qt3DRender import QRenderCapture, QRenderSettings, QNoDraw
    root = canvas.scene()
    while root.parent():
        root = root.parent()
    settings = root.findChildren(QRenderSettings)
    if not settings:
        raise RuntimeError("No Qt3D render settings in native scene")
    frame = settings[0].activeFrameGraph()
    # Append a final no-draw branch: every native scene pass has completed before
    # reading the virtual offscreen window framebuffer. Leave depth/shadow targets
    # and QGIS's optional diagnostic capture branch untouched.
    final = QNoDraw(frame)
    node = QRenderCapture(final)
    HOLD.extend([final, node])
    reply = node.requestCapture()
    HOLD.append(reply)
    wait_until(reply.isComplete, 45)
    image = reply.image()
    assert not image.isNull()
    assert image.width() >= 1000 and image.height() >= 650, (image.width(), image.height())
    # The same live legend shown beside the native view accompanies exports.
    # Geometry pixels come directly from Qt3D; no resampling of a small frame.
    legend = canvas.tw_legend.widget()
    legend.resize(300, min(800, image.height()-40))
    painter = QPainter(image)
    painter.drawPixmap(20, 20, legend.grab())
    painter.end()
    assert image.save(str(path))
    return image


def size_canvas(canvas):
    # Resize the GUI-owned view: keep QWindow/container/engine ownership intact.
    for window in QApplication.topLevelWidgets():
        if window.windowTitle() == canvas.tw_name:
            window.resize(1640, 1100)


def close_canvas(name, canvas):
    canvas.tw_release()
    iface.closeMapCanvas3D(name)
    QgsApplication.processEvents()
    QCoreApplication.sendPostedEvents(None,QEvent.Type.DeferredDelete)
    assert sip.isdeleted(canvas)


def main():
    set_language("es")
    assert Qgis.QGIS_VERSION.startswith("3.44.12")
    assert str(SESSION).casefold() in QgsApplication.qgisSettingsDirPath().casefold()
    output = SESSION/("native-3d-"+time.strftime("%H%M%S"))
    output.mkdir()
    # G/M/V use fictitious coordinates: the engineering frame is explicit.
    engineering = QgsCoordinateReferenceSystem()
    assert engineering.createFromWkt('LOCAL_CS["Synthetic inversion metres",LOCAL_DATUM["Synthetic datum",0],UNIT["metre",1],AXIS["Easting",EAST],AXIS["Northing",NORTH]]')
    records = []
    # Display defaults retain signs, skip nonfinite cells and use two significant figures.
    values = np.r_[np.linspace(-.012345, .012345, 101), np.nan, np.inf]
    levels = default_thresholds(values, "x")
    assert len(levels) == 4 and levels == sorted(set(levels))
    assert levels[0] == -levels[-1] and levels[1] == -levels[-2]
    assert default_thresholds(np.array([np.nan]), "density") == []
    iface.mainWindow().resize(1440, 1000)
    last_folder = None
    cases = [(c, FROZEN/"prepared-02"/f"{c}.npz", FROZEN/"runs"/c/"result.npz", kind, engineering)
             for c, kind in (("G", "gravity"), ("M", "susceptibility"), ("V", "mvi"))]
    cases.append(("V-component", FROZEN/"prepared-02/V.npz", FROZEN/"runs/V/result.npz", "mvi", engineering))
    cottonwood = FROZEN/"real-runs/RV/result.npz"
    if cottonwood.is_file():
        # CRS is taken from the public frozen Cottonwood preparation record below,
        # never inferred from coordinate magnitudes.
        # Frozen preparation protocol explicitly declares NAD83 / UTM 10N.
        protocol = (FROZEN/"prepare_real_protocol.py").read_text(encoding="utf-8")
        assert "NAD83 UTM 10N" in protocol
        crs = QgsCoordinateReferenceSystem("EPSG:26910")
        assert crs.isValid()
        cases.append(("Cottonwood", FROZEN/"cottonwood-prepared/inputs.npz", cottonwood, "mvi", crs))
    elif not frozen_source:
        crs = QgsCoordinateReferenceSystem("EPSG:26910")
        assert crs.isValid()
        cases.append(("Projected-V", FROZEN/"prepared-02/Projected-V.npz",
                      FROZEN/"runs/Projected-V/result.npz", "mvi", crs))
    for case, source, result, kind, frame in cases:
        model, folder, hashes = convert(case, source, result, output, frame, kind=kind)
        property = {"gravity": "density", "susceptibility": "susceptibility", "mvi": "amplitude"}[kind]
        if case == "V-component":
            property = "x"
        thresholds = default_thresholds(model.properties[property], property)
        assert thresholds and all(float(f"{v:.2g}") == v for v in thresholds)
        scene = build_scene(model, property, "surfaces", thresholds, resolution=float(model.widths.min()))
        assert scene["surfaces"], case
        record = write_scene(scene, model, folder/"scene.gpkg")
        ramp_low, ramp_high, stops = scene_ramp(record, model)
        if property in ("density", "x"):
            assert ramp_low == -ramp_high
            assert ramp_color(0., ramp_low, ramp_high, stops).name() == "#f7f7f7"
        else:
            assert stops[0] == "#440154" and stops[-1] == "#fde725"
        group = QgsProject.instance().layerTreeRoot().addGroup(case)
        layers = load_scene(record, model, group, voxel_size=float(model.widths.min())*.6)
        QgsProject.instance().setCrs(frame)
        iface.mapCanvas().setDestinationCrs(frame)
        iface.mapCanvas().setLayers(layers)
        low, high = model.bounds
        iface.mapCanvas().setExtent(QgsRectangle(float(low[0]), float(low[1]), float(high[0]), float(high[1])))
        iface.mapCanvas().refresh()
        canvas = open_canvas(iface, model, layers, record, "TW-3D-"+case)
        size_canvas(canvas)
        HOLD.append(canvas)
        # Allow Qt3D's asynchronous layer loaders and framegraph to settle.
        start = time.monotonic()
        wait_until(lambda: time.monotonic()-start > 3.)
        image = capture(canvas, output/(case+"-3d.png"))
        pixels = image.convertToFormat(image.Format_RGBA8888)
        ptr = pixels.bits()
        ptr.setsize(pixels.byteCount())
        rgb = np.frombuffer(ptr, dtype=np.uint8).reshape(pixels.height(), pixels.bytesPerLine())[:, :pixels.width()*4].reshape(-1, 4)[:, :3]
        assert len(np.unique(rgb, axis=0)) > 25, "Blank 3D engine frame"
        records.append({"case": case, "image": case+"-3d.png", "thresholds": thresholds,
                        "size": [image.width(), image.height()], "legend": True,
                        "triangles": sum(len(s.faces) for s in scene["surfaces"]), "source_sha256": hashes})
        # Persistent geometry and styles survive project save/reload.
        QgsProject.instance().setFileName(str(folder/"scene.qgz"))
        assert QgsProject.instance().write()
        close_canvas("TW-3D-"+case, canvas)
        assert hashes == {str(p): digest(p) for p in (source, result)}
        if case == "V":
            last_folder = folder
    # Exercise the real dock/button/dialog, worker completion, representations,
    # cancellation and unload. No mouse, keyboard or external program input.
    dock = InversionViewerDock(iface, iface.mainWindow())
    set_language("es")
    iface.addDockWidget(2, dock)
    assert dock.open_result(last_folder/"model.npz")
    wait_until(lambda: not dock.section_tasks and not dock.timer.isActive())
    dock.property.setCurrentIndex(dock.property.findData("amplitude"))
    wait_until(lambda: not dock.section_tasks and not dock.timer.isActive())
    dock.three_d.click()
    dialog = dock.scene_dialogs[-1]
    dialog.property.setCurrentIndex(dialog.property.findData("amplitude"))
    maximum = float(np.nanmax(dock.model.properties["amplitude"]))
    dialog.threshold.setText(f"{.25*maximum:.2g}, {.5*maximum:.2g}")
    dialog.section.setChecked(True)
    lo, hi = dock.model.terrain[:, :2].min(axis=0), dock.model.terrain[:, :2].max(axis=0)
    grid = DrapeGrid(np.linspace(lo[0], hi[0], 6), np.linspace(lo[1], hi[1], 6),
                     np.add.outer(np.arange(6.), np.arange(6.)), "Drape test", "nT", (3.,))
    assert dock.show_3d(drape=grid) is dialog
    dialog.vertical_axis.setCurrentIndex(dialog.vertical_axis.findData("depth"))
    dialog.start()
    wait_until(lambda: dialog.task is None)
    assert len(dialog.canvases) == 1, dialog.status.text()
    _, canvas = dialog.canvases[-1]
    size_canvas(canvas)
    start = time.monotonic()
    wait_until(lambda: time.monotonic()-start > 2.)
    capture(canvas, output/"multiple-isosurfaces-3d.png")
    isosurface_layer = next(layer for layer in canvas.mapSettings().layers() if "isosurfaces_display" in layer.source())
    assert len(isosurface_layer.uniqueValues(isosurface_layer.fields().indexFromName("value"))) == 2
    section_layer = next(layer for layer in canvas.mapSettings().layers() if "section_display" in layer.source())
    reference = dock.layers["xy"].renderer()
    assert section_layer.renderer().ranges()[0].lowerValue() == reference.classificationMin()
    assert section_layer.renderer().ranges()[-1].upperValue() == reference.classificationMax()
    records.append({"case": "multiple-isosurfaces", "image": "multiple-isosurfaces-3d.png", "ui_task": True})
    controls = canvas.tw_legend.controls
    cartography = {"mesh_ticks", "cage_labels", "north_arrow", "drape", "drape_contours"}
    parts = {layer.customProperty("TerraWorkbench/scenePart") for layer in canvas.mapSettings().layers()}
    assert cartography <= parts
    controls.theme.setCurrentIndex(controls.theme.findData("light"))
    assert canvas.mapSettings().backgroundColor().name() == "#ffffff"
    controls.visibility["mesh_box"].setChecked(False)
    assert not any(layer.customProperty("TerraWorkbench/scenePart") in {"mesh_ticks", "cage_labels", "north_arrow"}
                   for layer in canvas.mapSettings().layers())
    controls.visibility["mesh_box"].setChecked(True)
    path = output / "publication-cartography.png"
    assert controls.capture_image(path) == path
    publication = QImage(str(path))
    assert publication.pixelColor(0, 0).name() == "#ffffff"
    assert publication.text("Font") == "Arial"
    assert controls.record["vertical_axis"] == "depth"
    records.append({"case": "cartography", "image": path.name, "theme": "light", "drape": True,
                    "contours": True, "depth_axis": True, "cage_visibility": True})
    dialog.drape = None
    # Repeated opens update the same canvas and result group.
    first_canvas = canvas
    dock.show_3d()
    assert dock.scene_dialogs[-1] is dialog
    dialog.kind.setCurrentIndex(dialog.kind.findData("voxels"))
    dialog.spacing.setValue(dialog.spacing.value()*2)
    dialog.start()
    wait_until(lambda: dialog.task is None)
    assert len(dialog.canvases) == 1
    assert dialog.canvases[-1][1] is first_canvas
    assert len([g for g in dock.group.findGroups() if g.customProperty("TerraWorkbench/sceneGroup", False)]) == 1
    assert any("voxels_display" in layer.source() for layer in canvas.mapSettings().layers())
    name, _ = dialog.canvases.pop()
    close_canvas(name, canvas)
    for representation in ("voxels", "vectors"):
        dialog.kind.setCurrentIndex(dialog.kind.findData(representation))
        dialog.limit.setValue(70)
        dialog.stride.setValue(3)
        dialog.exaggeration.setValue(2.)
        dialog.section.setChecked(False)
        dialog.start()
        wait_until(lambda: dialog.task is None)
        assert dialog.canvases, dialog.status.text()
        assert len(dialog.canvases) == 1, dialog.status.text()
        # Canonical survey Z and explicitly derived display Z are both persisted.
        from osgeo import ogr
        new_layer = next(layer for layer in QgsProject.instance().mapLayers().values()
                         if layer.customProperty("TerraWorkbench/verticalExaggeration") == 2.
                         and f"{representation}_display" in layer.source())
        database = ogr.Open(new_layer.source().split("|")[0])
        canonical = database.GetLayerByName(representation+"_xyz")
        displayed = database.GetLayerByName(representation+"_display")
        assert canonical.GetFeatureCount() == displayed.GetFeatureCount()
        first, second = canonical.GetNextFeature(), displayed.GetNextFeature()
        z = first.GetGeometryRef().GetPoint(0)[2]
        exaggerated = second.GetGeometryRef().GetPoint(0)[2]
        pivot = float(new_layer.customProperty("TerraWorkbench/zPivot"))
        assert abs(exaggerated-(pivot+2*(z-pivot))) < 1e-8
        database = None
        name, canvas = dialog.canvases[-1]
        expected_ids = {layer.id() for layer in getattr(canvas, "tw_visible_layers", canvas.tw_layers)}
        assert new_layer.id() in expected_ids
        iface.mapCanvas().setLayers([dock.layers["xy"]])
        QgsApplication.processEvents()
        # QGIS updates native views from its layer bridge. The scene pins its
        # own layers on a queued callback after the host has finished updating.
        wait_until(lambda: {layer.id() for layer in canvas.mapSettings().layers()} == expected_ids)
        size_canvas(canvas)
        start = time.monotonic()
        wait_until(lambda: time.monotonic()-start > 2.)
        capture(canvas, output/(representation+"-3d.png"))
        if representation == "vectors":
            controls=canvas.tw_legend.controls
            controls.opacity.setValue(60)
            controls.exaggeration.setValue(2.5)
            controls.exaggeration.editingFinished.emit()
            controls.visibility["vectors"].setChecked(False)
            assert not any(layer.customProperty("TerraWorkbench/scenePart") == "vectors" for layer in canvas.mapSettings().layers())
            controls.visibility["vectors"].setChecked(True)
            controls.threshold.setValue(60)
            start=time.monotonic()
            wait_until(lambda: time.monotonic()-start > .5)
            wait_until(lambda: dialog.task is None)
            assert dialog.canvases[-1][1] is canvas and len(dialog.canvases) == 1
            for axis in range(3):
                controls.sections.checks[axis].setChecked(True)
                controls.sections.positions[axis].setValue(300+axis*200)
                start=time.monotonic()
                wait_until(lambda: time.monotonic()-start > .4)
            path=output/"vectors-controls-export.png"
            with patch('TerraWorkbench.ui.inversion_3d.QFileDialog.getSaveFileName',return_value=(str(path),"")):
                controls.capture.click()
            wait_until(path.is_file)
            assert not QImage(str(path)).isNull()
            records.append({"case":"live-vectors-controls","same_canvas":True,"XYZ_planes":True,"button_capture":True})
        records.append({"case": representation, "image": representation+"-3d.png", "ui_task": True, "status": dialog.status.text()})
        dialog.canvases.pop()
        close_canvas(name, canvas)
    before = len(dialog.canvases)
    dialog.kind.setCurrentIndex(dialog.kind.findData("surfaces"))
    dialog.start()
    dialog.cancel()
    wait_until(lambda: dialog.task is None)
    assert len(dialog.canvases) == before
    for locale in ("en", "es", "pt"):
        set_language(locale)
        dock.show_3d()
        localized = dock.scene_dialogs[-1]
        assert localized.windowTitle() == {"en": "View in 3D", "es": "Ver en 3D", "pt": "Ver em 3D"}[locale]
        for field in (localized.exaggeration, localized.spacing, localized.size, localized.vector_scale, localized.opacity):
            assert field.decimals() == 12
            assert field.textFromValue(1.) == "1"
        # Keep native control text at its original size on a full evidence frame.
        frame = QImage(1600, 1000, QImage.Format.Format_ARGB32)
        frame.fill(QColor("#182431"))
        painter = QPainter(frame)
        controls = localized.grab()
        painter.drawPixmap((1600-controls.width())//2, (1000-controls.height())//2, controls)
        painter.end()
        assert frame.save(str(output/("controls-"+locale+".png")))
    dock.dispose()
    iface.removeDockWidget(dock)
    dock.deleteLater()
    QgsApplication.processEvents()
    project_file = last_folder/"scene.qgz"
    restored = QgsProject()
    assert restored.read(str(project_file))
    scene_layers = [layer for layer in restored.mapLayers().values() if layer.customProperty("TerraWorkbench/scene3D")]
    assert scene_layers and all(layer.isValid() and layer.renderer3D() for layer in scene_layers)
    restored.clear()
    assert not CALLBACK_ERRORS,CALLBACK_ERRORS
    (output/"results.json").write_text(json.dumps(records, indent=2), encoding="utf-8")
    (SESSION/"native-3d-result.json").write_text(json.dumps({"ok": True, "output": str(output), "cases": records}, indent=2), encoding="utf-8")


def guarded():
    try:
        main()
    except Exception:
        (SESSION/"native-3d-error.log").write_text(traceback.format_exc(), encoding="utf-8")
        (SESSION/"native-3d-result.json").write_text(json.dumps({"ok": False, "error": traceback.format_exc()}), encoding="utf-8")
    finally:
        iface.mapCanvas().setLayers([])
        QgsProject.instance().clear()
        QgsProject.instance().setDirty(False)
        QCoreApplication.sendPostedEvents(None,QEvent.Type.DeferredDelete)
        iface.mainWindow().close()


if __name__ == "__main__":
    QTimer.singleShot(2000, guarded)
