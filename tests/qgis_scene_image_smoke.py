"""Scene image and drillhole tubes, run by qgis_inversion_3d_offscreen_host.py.

With QT_QPA_PLATFORM=offscreen the images use the 2D drawing. With a platform
that offers OpenGL the same checks run on the QGIS 3D engine as well.
"""

import os
from pathlib import Path
import runpy
import traceback

import numpy as np
from qgis.core import Qgis, QgsApplication, QgsCoordinateReferenceSystem, QgsProject
from qgis.PyQt.QtCore import QTimer
from qgis.PyQt.QtGui import QColor, QImage
from qgis.utils import iface

ROOT = Path(os.environ["TW_SOURCE"])
SESSION = Path(os.environ["TW_LIFECYCLE_DIR"])
CRS = "EPSG:32718"
CENTER = np.array([500000., 8000000., 0.])


def main():
    helpers = runpy.run_path(str(ROOT / "tests/qgis_inversion_3d_context_smoke.py"))
    helpers["load_package"]()
    from TerraWorkbench.qgis_plugin.inversion_scene import (
        build_display_record, camera_controller, capture_scene_image, scene_image_parameters,
    )
    from TerraWorkbench.qgis_plugin.inversion_scene_image import NO_DATA_COLOR, TUBE_KEY, render_scene_image
    from TerraWorkbench.qgis_plugin.scene_context import VectorContext
    from TerraWorkbench.qgis_plugin.scene_native_render import native_available
    from TerraWorkbench.terraworkbench_core.inversion_viewer import ColorState, InversionModel
    from TerraWorkbench.ui.i18n import set_language
    from TerraWorkbench.ui.integrated_scene import IntegratedScene
    from TerraWorkbench.ui.inversion_3d_context import ContextSelection
    from TerraWorkbench.ui.scene_element_style import ElementStyleDialog
    from TerraWorkbench.ui.scene_image_dialog import SceneImageDialog, image_arguments, pixel_size
    from qgis.core import QgsVector3D

    set_language("es")
    project = QgsProject.instance()
    project.setCrs(QgsCoordinateReferenceSystem(CRS))
    axis = np.arange(-4, 5) * 25.
    centers = np.stack(np.meshgrid(axis, axis, axis, indexing="ij"), axis=-1).reshape(-1, 3)
    values = np.where(np.abs(centers).max(axis=1) <= 50, .3, 0.)
    model = InversionModel(centers + CENTER, np.full(centers.shape, 25.), np.ones(len(centers), bool),
                           {"density": values}, {"density": "g/cm3"}, CRS)
    # One hole crosses the opaque cube from side to side. The other passes behind it.
    records, attributes = [], {}
    for hole, (x, y) in enumerate(((0., 0.), (0., 110.))):
        nodes = np.linspace(110., -110., 23)
        for index, (top, bottom) in enumerate(zip(nodes[:-1], nodes[1:])):
            fid = len(records)
            grade = None if hole and index == 0 else .2 + .05 * index
            records.append(([tuple(CENTER + [x, y, top]), tuple(CENTER + [x, y, bottom])], 0., fid))
            attributes[fid] = {"hole_id": f"SINT-{hole + 1}", "cu_pct": grade}
    state = ColorState("context", (0., 1.), "custom", stops=((0., "#27a9bc"), (1., "#27a9bc")))
    context = VectorContext("Sondajes sintéticos", "", "line", records, attributes, state, "drillholes")
    record = build_display_record(model, "density", "blocks", [.2], SESSION / "image-scene.gpkg",
                                  context=[context], controls={"voxel_size": 20.})
    record["theme"] = "light"
    scene = IntegratedScene.add_result(iface, model, record, SESSION / "model.npz", ContextSelection())
    entry = scene.entries[0]

    def settle():
        for _ in range(6):
            QgsApplication.processEvents()
        helpers["wait_for"](lambda: not scene.render_queue.pending and not scene.render_queue.applying)

    settle()
    key = (entry.scene_id, "context_0")
    stored = [(f.geometry().asWkt(6), f["value"], f["source_attributes"])
              for f in scene.elements()[key][1].getFeatures()]
    controller = camera_controller(scene.canvas)
    controller.setLookingAtMapPoint(QgsVector3D(*CENTER), 700., 75., 0.)
    settle()

    settings = {"radius": 6., "field": "cu_pct", "label": "hole_id"}
    scene.set_tubes(key, settings)
    settle()
    tubes = scene.box_layers[key]
    assert tubes.geometryType() == Qgis.GeometryType.Polygon and tubes in scene.canvas.tw_visible_layers
    info = tubes.customProperty(TUBE_KEY)
    assert info["radius"] == 6 and sorted(label[0] for label in info["labels"]) == ["SINT-1", "SINT-2"]
    heights = {label[0]: label[3] for label in info["labels"]}
    assert np.allclose(list(heights.values()), 110.)
    assert record["context"]["context_0"][1] == "cu_pct"
    assert stored == [(f.geometry().asWkt(6), f["value"], f["source_attributes"])
                      for f in scene.elements()[key][1].getFeatures()], "The stored lines changed"
    scene.refresh_layers()
    settle()
    assert scene.box_layers[key] is tubes, "Unchanged tubes were rebuilt"

    engines = ["painter"] + (["native"] if native_available() else [])
    print("QGIS", Qgis.QGIS_VERSION, "ENGINES", engines, flush=True)
    args, options = scene_image_parameters(scene.canvas)
    grey = QColor(NO_DATA_COLOR)
    for engine in engines:
        for scale in (1, 2):
            image, project_xy = render_scene_image(
                *args, size=(1600 * scale, 1050 * scale), settings=scene.canvas.mapSettings(), engine=engine,
                background="white", show_box=False, **options)

            def colour(xyz):
                xy, _ = project_xy(CENTER + np.asarray(xyz, dtype=float))
                return image.pixelColor(*map(round, xy))

            def hue(xyz):
                return colour(xyz).hsvHue()

            body = colour([40., -62.5, 0.])
            assert body != QColor("white"), engine
            # The body hides the hole inside it and the hole behind it.
            for inside in ([0., 0., 0.], [0., 0., 45.], [0., 0., -45.]):
                assert abs(hue(inside) - body.hsvHue()) < 8, (engine, "inside", inside, colour(inside).name())
            for outside in ([0., 0., 98.], [0., 0., -98.]):
                assert colour(outside) != QColor("white"), (engine, "outside", outside)
                assert abs(hue(outside) - body.hsvHue()) > 25, (engine, "outside", colour(outside).name())
            # A sample without grade is grey rather than the lowest colour.
            assert colour([0., 110., 106.]).hsvSaturation() < 60, (engine, colour([0., 110., 106.]).name(), grey.name())
            # The tube has the requested width: 6 m on each side of the axis.
            assert colour([4.8, 0., 98.]) != QColor("white") and colour([7.4, 0., 98.]) == QColor("white"), engine
        assert image.save(str(SESSION / f"occlusion-{engine}.png"))

    for unit, width, height in (("cm", 20., 15.), ("in", 5., 4.)):
        dialog = SceneImageDialog(None, {"width": width, "height": height, "unit": unit, "dpi": 200,
                                         "background": "transparent", "show_title": False})
        chosen = dialog.options()
        path = capture_scene_image(scene.canvas, SESSION / f"size-{unit}.png", **image_arguments(chosen))
        saved = QImage(str(path))
        assert (saved.width(), saved.height()) == pixel_size(chosen)
        assert abs(saved.dotsPerMeterX() * .0254 - 200) < 1
        assert saved.pixelColor(2, 2).alpha() == 0 and saved.hasAlphaChannel()
        dialog.close()

    for locale in ("en", "es", "pt"):
        set_language(locale)
        dialog = SceneImageDialog(None, {"background": "white"})
        dialog.unit.setCurrentIndex(dialog.unit.findData("in"))
        assert abs(dialog.width_box.value() - 16 / 2.54) < .01
        dialog.unit.setCurrentIndex(dialog.unit.findData("cm"))
        dialog.width_box.setValue(16.)
        dialog.height_box.setValue(10.5)
        style = ElementStyleDialog(None, scene.elements()[key][1], {}, allow_ramp=True, tubes=settings)
        assert style.tube_options() == settings
        for widget, name in ((dialog, "image-options"), (style, "tube-options")):
            widget.adjustSize()
            QgsApplication.processEvents()
            assert widget.grab().save(str(SESSION / f"{name}-{locale}.png"))
            widget.close()
    set_language("es")

    # The scene state keeps the tubes, and removing them restores the lines.
    state = scene.snapshot()
    saved = next(item for item in state["entries"] if item["id"] == entry.scene_id)
    assert saved["record"]["tubes"]["context_0"]["radius"] == 6
    scene.set_tubes(key, None)
    settle()
    assert key not in scene.box_layers and record["context"]["context_0"][1] == ""
    print("SCENE_IMAGE_OK", flush=True)


def run():
    code = 0
    try:
        main()
    except Exception:
        traceback.print_exc()
        code = 1
    for name, (canvas, _) in list(iface.views.items()):
        if hasattr(canvas, "tw_release"):
            canvas.tw_release()
        iface.closeMapCanvas3D(name)
    QgsApplication.instance().exit(code)


if __name__ == "__main__":
    QTimer.singleShot(0, run)
