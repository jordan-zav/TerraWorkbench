"""Exercise the drop target, shared wizard, durable assets and OpenLog handoff."""

import json
import os
from pathlib import Path
import runpy
from time import perf_counter
from types import SimpleNamespace

import numpy as np
from qgis.PyQt.QtCore import QMimeData, QPoint, QPointF, QTimer, QUrl, Qt
from qgis.PyQt.QtGui import QDragEnterEvent, QDropEvent, QFont, QFontDatabase, QImage, QPainter
from qgis.PyQt.QtWidgets import QAction, QApplication
from qgis.core import QgsApplication, QgsCoordinateReferenceSystem, QgsProject
from qgis.utils import iface


ROOT = Path(os.environ["TW_SOURCE"])
SESSION = Path(os.environ["TW_LIFECYCLE_DIR"])
helpers = runpy.run_path(str(ROOT / "tests/qgis_inversion_3d_context_smoke.py"))


def make_inputs():
    folder = SESSION / "synthetic"
    folder.mkdir(exist_ok=True)
    n = 20
    xyz = np.indices((n, n, n), dtype=float)
    model = .045 * np.exp(-sum(((axis - 9.5) / 7) ** 2 for axis in xyz))
    (folder / "susceptibilidad.msh").write_text(f"{n} {n} {n}\n479880 4499860 80\n{n}*14\n{n}*14\n{n}*14\n")
    np.savetxt(folder / "susceptibilidad.sus", model.transpose(1, 0, 2).ravel())
    (folder / "superficie.obj").write_text(
        "v 479800 4499830 62\nv 480160 4499830 53\nv 479800 4499880 79\nv 480160 4499880 69\nf 1 2 3\nf 2 4 3\n")
    with (folder / "muestras.csv").open("w") as stream:
        stream.write("X,Y,Z,ley_pct\n")
        for i in range(21):
            stream.write(f"{479810 + 18*i},{4500190 + 15*np.sin(i/3)},{45 + 22*np.cos(i/4)},{i/15}\n")
    with (folder / "bloques.csv").open("w") as stream:
        stream.write("x,y,z,dx,dy,dz,valor\n")
        for x, y, z in np.ndindex(4, 4, 4):
            stream.write(f"{480185+x*23},{4500050+y*23},{-145+z*22},22,22,22,{x+y+z+1}\n")
    return [folder / name for name in ("susceptibilidad.sus", "superficie.obj", "muestras.csv", "bloques.csv")]


def smoke():
    from TerraWorkbench.qgis_plugin.inversion_scene import capture_scene_image
    from TerraWorkbench.qgis_plugin.scene_drop_import import build_asset
    from TerraWorkbench.terraworkbench_core.scene_drop_detect import detect_files
    from TerraWorkbench.ui import scene_drop_dialog as import_ui
    from TerraWorkbench.ui.i18n import set_language
    from TerraWorkbench.ui.integrated_scene import IntegratedScene

    set_language("es")
    for name in ("arial.ttf", "arialbd.ttf"):
        QFontDatabase.addApplicationFont(str(Path(os.environ["WINDIR"]) / "Fonts" / name))
    QApplication.setFont(QFont("Arial", 10))
    project = QgsProject.instance()
    project.setCrs(QgsCoordinateReferenceSystem("EPSG:32618"))
    iface.mapCanvas().setDestinationCrs(project.crs())
    project.setFileName(str(SESSION / "importacion.qgz"))
    paths = make_inputs()
    # Start with an empty project through the same wizard entry point as the menu.
    def accept_next():
        dialog = QApplication.activeModalWidget()
        assert isinstance(dialog, import_ui.SceneImportDialog)
        for form in dialog.forms:
            form.vertical.setCurrentIndex(form.vertical.findData("orthometric"))
            if form.detection.kind == "ubc":
                form.units.setText("SI")
            elif form.detection.kind == "points":
                form.units.setText("%")
                form.vertical.setCurrentIndex(form.vertical.findData("ellipsoidal"))
            elif form.detection.kind == "blocks":
                form.units.setText("g/cm³")
                form.density.setCurrentIndex(form.density.findData("contrast"))
        dialog.import_button.click()
        if dialog.isVisible():
            print(f"WIZARD_FAILED {dialog.message.text()}", flush=True)
            dialog.reject()

    QTimer.singleShot(0, accept_next)
    import_ui.import_paths(iface, paths[:1])
    helpers["wait_for"](lambda: getattr(iface.mainWindow(), "tw_scene_import", None) is None)
    scene = IntegratedScene.current(iface)
    assert scene is not None, iface.messageBar().currentItem().text() if iface.messageBar().currentItem() else ""
    scene.setFloating(True)
    scene.resize(470, 920)
    mime = QMimeData()
    mime.setUrls([QUrl.fromLocalFile(str(path)) for path in paths[1:]])
    target = scene.tree.viewport()
    enter = QDragEnterEvent(QPoint(6, 6), Qt.DropAction.CopyAction, mime, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
    QApplication.sendEvent(target, enter)
    assert enter.isAccepted()
    event = QDropEvent(QPointF(6, 6), Qt.DropAction.CopyAction, mime, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
    QTimer.singleShot(150, accept_next)
    QApplication.sendEvent(target, event)
    assert event.isAccepted()
    helpers["wait_for"](lambda: len(scene.entries) == 4)
    helpers["wait_for"](lambda: not scene.render_queue.pending and not scene.render_queue.pending_jobs())
    assert {"volumes", "surfaces", "points"} == {entry.asset["category"] for entry in scene.entries}
    assert not scene.vertical_status.isHidden()
    assert {e.record["units"] for e in scene.entries} == {"SI", "1", "%", "g/cm³"}
    assert any(key[1] == "isosurfaces" for key in scene.elements())
    assert any(key[1] == "blocks" for key in scene.elements())
    captions = [
        label.text()
        for i in range(scene.legends.count())
        if (widget := scene.legends.itemAt(i).widget()) is not None
        for label in ([widget] if isinstance(widget, import_ui.QLabel)
                      else widget.findChildren(import_ui.QLabel))
        if label.text()
    ]
    print(f"MIXED_LEGENDS {captions}", flush=True)
    assert scene.frame_bounds[0, 0] <= 479800 and scene.frame_bounds[1, 0] >= 480255
    assert scene.frame_bounds[1, 1] >= 4500190
    capture_scene_image(scene.canvas, SESSION / "escena_mixta_render.png")
    frame = QImage(str(SESSION / "escena_mixta_render.png"))
    panel = scene.grab().toImage()
    combined = QImage(frame.width()+panel.width(), max(frame.height(), panel.height()), QImage.Format.Format_RGB32)
    combined.fill(scene.palette().window().color())
    painter = QPainter(combined)
    painter.drawImage(0, 0, frame)
    painter.drawImage(frame.width(), 0, panel)
    painter.end()
    assert combined.save(str(SESSION / "escena_mixta.png"))
    assert [caption for caption in captions if "superficie" in caption.casefold()] == ["superficie.obj"], captions
    assert len({frame.pixel(x, y) for x in range(100, 1000, 11) for y in range(150, 750, 11)}) > 20
    print("DROP_FOUR_TYPES_OK", flush=True)
    assert project.write()

    # Supply the public QGIS menu path of an active simulated OpenLog plugin.
    api = SimpleNamespace(updateAvailablePlugins=lambda: None, available_plugins=["openlog"],
                          isPluginLoaded=lambda plugin: plugin == "openlog")
    menu = iface.mainWindow().menuBar().addMenu("OpenLog")
    action = QAction("Import collars", menu)
    found = []
    action.triggered.connect(lambda: found.append(True))
    menu.addAction(action)
    assert import_ui.openlog_action(iface, api) is action
    dataset = ROOT / "tests" / "data" / "scene_drop" / "camp_assay.csv"
    wizard = import_ui.SceneImportDialog(iface, [dataset], scene)
    for path, table, spatial, combos in wizard.forms[0].drill_fields:
        reference = "orthometric" if table.role == "collar" else "collar_depth"
        spatial.vertical.setCurrentIndex(spatial.vertical.findData(reference))
        assert spatial.options()["crs_label"] == "EPSG:32618", path
        assert all(combos[column].currentData() == key for key, column in table.mapping.items())
    plan = wizard.forms[0].drillhole_plan()
    wizard.forms[0].drill_tabs.setCurrentIndex(0)
    wizard.show()
    QgsApplication.processEvents()
    assert wizard.grab().save(str(SESSION / "asistente_sondajes.png"))
    instructions = import_ui.open_drillholes(iface, plan, window := iface.mainWindow(), api)
    launch = next(button for button in instructions.findChildren(import_ui.QPushButton)
                  if "importador" in button.text().lower())
    launch.click()
    helpers["wait_for"](lambda: found)
    instructions.close()
    wizard.close()
    window.menuBar().removeAction(menu.menuAction())
    print("OPENLOG_SIMULATED_OK", flush=True)

    if os.environ.get("TW_SCENE_BENCHMARK") == "1":
        detection, = detect_files(paths[:1])
        settings = import_ui.SourceForm(detection, project.crs())
        settings.vertical.setCurrentIndex(settings.vertical.findData("orthometric"))
        settings.units.setText("SI")
        options = settings.options() | {"ve": 1., "pivot": 0., "scene_crs": project.crs().toWkt()}
        large = SESSION / "large"
        large.mkdir()
        n = 150
        (large / "bench.msh").write_text(f"{n} {n} {n}\n479880 4499860 80\n{n}*2\n{n}*2\n{n}*2\n")
        x, y, z = np.ogrid[:n, :n, :n]
        values = np.exp(-((x - 75)**2 + (y - 75)**2 + (z - 75)**2) / 2200)
        np.savetxt(large / "bench.sus", values.ravel(), fmt="%.7g")
        item, = detect_files([large / "bench.sus"])
        start = perf_counter()
        packed = build_asset(item, options, large)
        cold = perf_counter() - start
        start = perf_counter()
        assert build_asset(item, options, large) == packed
        warm = perf_counter() - start
        stats = {"cells": item.cells, "cold_seconds": cold, "cache_seconds": warm}
        (SESSION / "rendimiento.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")
        print(f"BENCHMARK {stats}", flush=True)
    from qgis.PyQt.QtCore import QCoreApplication, QEvent

    scene.shutdown()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    assert project.read(str(SESSION / "importacion.qgz"))
    helpers["wait_for"](lambda: IntegratedScene.current(iface) is not None)
    restored = IntegratedScene.current(iface)
    helpers["wait_for"](lambda: not restored.render_queue.pending and not restored.render_queue.pending_jobs())
    assert len(restored.entries) == 4
    assert all(layer.renderer3D() for entry in restored.entries for layer in entry.layers)
    assert not restored.vertical_status.isHidden()
    restored.shutdown()
    print("DROP_QGZ_ROUNDTRIP_OK", flush=True)


if __name__ == "__main__":
    def run():
        from qgis.PyQt.QtCore import QCoreApplication, QEvent
        import traceback

        helpers["load_package"]()
        from TerraWorkbench.qgis_plugin.plugin import TerraWorkbenchPlugin

        plugin = TerraWorkbenchPlugin(iface)
        project = QgsProject.instance()
        project.writeProject.connect(plugin._prepare_project_save)
        project.readProject.connect(plugin._remember_inversion_path)
        project.aboutToBeCleared.connect(plugin._forget_inversion_path)
        completed = False
        try:
            smoke()
            completed = True
        except Exception:
            traceback.print_exc()
        finally:
            plugin._close_integrated_scene()
            QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
            app = QgsApplication.instance()
            if not completed:
                app.exit(1)
            elif os.environ.get("TW_SCENE_ROUNDTRIP") == "1":
                project.writeProject.disconnect(plugin._prepare_project_save)
                project.readProject.disconnect(plugin._remember_inversion_path)
                project.aboutToBeCleared.disconnect(plugin._forget_inversion_path)
                project.clear()
                runpy.run_path(str(ROOT / "tests" / "qgis_integrated_scene_smoke.py"))
            else:
                app.quit()

    QTimer.singleShot(0, run)
