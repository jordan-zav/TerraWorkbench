"""Exercise real native QGIS view ownership without detached Qt3D windows."""

import os
import sys
import json
import time
import traceback
import importlib.util
from pathlib import Path
import numpy as np
from qgis.utils import iface
from qgis.core import QgsApplication, QgsProject, QgsCoordinateReferenceSystem, Qgis
from qgis.PyQt.QtCore import QTimer, QEvent, QCoreApplication
from qgis.PyQt.QtWidgets import QApplication
from qgis.PyQt import sip

for dependency in os.environ.get("TW_3D_DEPS", "").split(os.pathsep):
    if dependency:
        sys.path.append(dependency)

S = Path(os.environ["TW_LIFECYCLE_DIR"])
ROOT = Path(os.environ["TW_SOURCE"])
CASE = os.environ["TW_CASE"]
spec = importlib.util.spec_from_file_location(
    "TerraWorkbench", ROOT / "__init__.py", submodule_search_locations=[str(ROOT)]
)
pkg = importlib.util.module_from_spec(spec)
sys.modules["TerraWorkbench"] = pkg
spec.loader.exec_module(pkg)
HOLD = []
record = {
    "case": CASE,
    "platform": QgsApplication.platformName(),
    "qgis": Qgis.QGIS_VERSION,
    "steps": [],
}


def save(step):
    record["steps"].append(step)
    (S / "result.json").write_text(json.dumps(record, indent=2), encoding="utf8")
    print(step, flush=True)


def pump(seconds):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        QgsApplication.processEvents()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        time.sleep(0.01)


def main():
    import faulthandler

    trace = (S / "stack.log").open("w")
    HOLD.append(trace)
    faulthandler.enable(file=trace)
    faulthandler.dump_traceback_later(25, repeat=True, file=trace)
    from qgis.core import QgsSettings

    QgsSettings().setValue("qgis/askToSaveProjectChanges", False)
    if CASE == "bare-exit":
        QgsProject.instance().setCrs(QgsCoordinateReferenceSystem("EPSG:32718"))
        iface.mapCanvas().setDestinationCrs(QgsCoordinateReferenceSystem("EPSG:32718"))
        from qgis.core import QgsRectangle, QgsVectorLayer

        layer = QgsVectorLayer("Point?crs=EPSG:32718", "native baseline", "memory")
        QgsProject.instance().addMapLayer(layer)
        iface.mapCanvas().setLayers([layer])
        iface.mapCanvas().setExtent(QgsRectangle(500000, 8500000, 500100, 8500100))
        iface.mapCanvas().refresh()
        canvas = iface.createNewMapCanvas3D("Upstream baseline")
        HOLD.append(canvas)
        save("opened-without-plugin")
        pump(3.0)
        QgsProject.instance().setDirty(False)
        save("exit-requested")
        iface.mainWindow().close()
        return
    assert Qgis.QGIS_VERSION.startswith("3.44.12")
    assert os.path.normcase(os.path.realpath(QgsApplication.qgisSettingsDirPath())).startswith(
        os.path.normcase(os.path.realpath(S))
    )
    from TerraWorkbench.embedded_qpip import activate_dependency_path

    activate_dependency_path()
    from TerraWorkbench.terraworkbench_core.inversion_viewer import InversionModel
    from TerraWorkbench.terraworkbench_core.inversion_scene import build_scene
    from TerraWorkbench.qgis_plugin.inversion_scene import (
        write_scene,
        load_scene,
        open_canvas,
    )
    from TerraWorkbench.ui.inversion_viewer import InversionViewerDock
    from TerraWorkbench.ui.inversion_3d import Inversion3DDialog

    plugin = pkg.classFactory(iface)
    import TerraWorkbench.qgis_plugin.plugin as lifecycle_module

    lifecycle_module.show_dependency_dialog = lambda *args: None
    save("dependencies-loaded")
    if QgsApplication.platformName() == "offscreen":
        plugin.initProcessing()
    else:
        plugin.initGui()
    if CASE == "exit":
        import qgis.utils

        qgis.utils.plugins["TerraWorkbench"] = plugin
        qgis.utils.active_plugins.append("TerraWorkbench")
    save("plugin-initialized")
    viewer = InversionViewerDock(iface, iface.mainWindow())
    plugin.inversion_viewer = viewer
    iface.addDockWidget(2, viewer)
    axes = [np.arange(-4.0, 5.0) * 10] * 3
    local = np.column_stack([v.ravel() for v in np.meshgrid(*axes, indexing="ij")])
    centers = local + [500000.0, 8500000.0, 100.0]
    model = InversionModel(
        centers,
        np.full_like(centers, 10.0),
        np.ones(len(local), bool),
        {"density": 30.0 - np.linalg.norm(local, axis=1)},
        {"density": "g/cm3"},
        "EPSG:32718",
    )
    viewer.model = model
    viewer.output = S
    viewer.property.addItem("density", "density")
    viewer.timer.stop()
    viewer.group = QgsProject.instance().layerTreeRoot().addGroup("Lifecycle")
    dialog = Inversion3DDialog(viewer)
    viewer.scene_dialogs.append(dialog)
    scene = build_scene(model, "density", "surfaces", [0.0], resolution=10.0)
    geometry = write_scene(scene, model, S / "scene.gpkg")
    layers = load_scene(geometry, model, viewer.group)
    QgsProject.instance().setCrs(QgsCoordinateReferenceSystem(model.crs))
    iface.mapCanvas().setDestinationCrs(QgsCoordinateReferenceSystem(model.crs))
    iface.mapCanvas().setLayers(layers)
    canvas = open_canvas(iface, model, layers, geometry, "TW-lifecycle")
    dialog.canvases.append(("TW-lifecycle", canvas))
    canvas.tw_dialog = dialog
    HOLD.extend([plugin, viewer, dialog, canvas, layers])
    save("opened")
    pump(3.0)
    assert canvas.scene() is not None
    save("rendered")
    if CASE in {"window", "names"}:
        controls = canvas.tw_legend.controls
        controls.opacity.setValue(65)
        layers[0].setName("Interpreted model Z ×1")
        controls.exaggeration.setValue(1.5)
        controls.update_exaggeration()
        assert layers[0].name() == "Interpreted model Z ×1"
        section_check = controls.sections.checks[2]
        section_check.setChecked(True)
        controls.sections.refresh()
        section = controls.sections.visible_layers()[0]
        section.setName("Interpreted 3D section")
        controls.sections.refresh()
        assert any(layer.name() == "Interpreted 3D section" for layer in controls.sections.visible_layers())
        save("user-layer-name-preserved")
    if CASE == "window":
        for axis in range(3):
            controls.sections.checks[axis].setChecked(True)
            controls.sections.positions[axis].setValue(350+100*axis)
            pump(.4)
        for check in controls.visibility.values():
            if check.isEnabled():
                check.setChecked(False)
                check.setChecked(True)
        for view in range(controls.view.count()):
            controls.view.setCurrentIndex(view)
        controls.reset.click()
        controls.threshold.setValue(65)
        pump(.5)
        deadline = time.monotonic()+60
        while dialog.task is not None:
            pump(.05)
            assert time.monotonic() < deadline,dialog.status.text()
        assert len(dialog.canvases) == 1 and dialog.canvases[0][1] is canvas
        assert canvas.mapSettings().layers()
        from TerraWorkbench.qgis_plugin.inversion_scene import native_image_action
        native=native_image_action(canvas)
        assert native is not None
        save("interactive-controls-completed")
    if CASE in {"window", "names"}:
        iface.closeMapCanvas3D("TW-lifecycle")
    elif CASE == "project":
        release_order = []

        def before_layers_removed(ids):
            if any(layer.id() in ids for layer in layers if not sip.isdeleted(layer)):
                assert dialog.disposed, "3D views must be disposed before project vector sources are deleted"
                release_order.append("disposed-before-layer-removal")

        QgsProject.instance().layersWillBeRemoved.connect(before_layers_removed)
        iface.newProject(False)
        QgsProject.instance().layersWillBeRemoved.disconnect(before_layers_removed)
        assert release_order
        save("disposed-before-layer-removal")
    elif CASE == "unload":
        dialog.start()
        plugin.unload()
        assert dialog.disposed and dialog.task is None
        dialog.start()
        assert dialog.task is None
    elif CASE == "exit":

        def quitting():
            record["canvas_deleted_at_quit"] = sip.isdeleted(canvas)
            record["ok"] = dialog.disposed
            save("about-to-quit")

        QgsApplication.instance().aboutToQuit.connect(quitting)
        QgsProject.instance().setDirty(False)
        save("exit-requested")
        iface.mainWindow().close()
        return
    pump(2.0)
    iface.mapCanvas().setLayers([])
    pump(0.1)
    save("action-completed")
    assert sip.isdeleted(canvas), "3D canvas survived close"
    if CASE != "unload":
        plugin.unload()
    QgsProject.instance().clear()
    QgsProject.instance().setDirty(False)
    pump(0.3)
    record["ok"] = True
    save("complete")
    iface.mainWindow().close()


def guarded():
    try:
        main()
    except Exception:
        record["ok"] = False
        record["error"] = traceback.format_exc()
        save("error")
        QgsProject.instance().setDirty(False)
        QApplication.quit()


QTimer.singleShot(1500, guarded)
