"""Thresholds, depth markers, comparison and script images on a synthetic model.

Run by qgis_inversion_3d_offscreen_host.py, like qgis_scene_image_smoke.py.
"""

import json
import os
from pathlib import Path
import runpy
import sys
import traceback

import numpy as np
from qgis.core import (
    Qgis, QgsApplication, QgsCoordinateReferenceSystem, QgsFeature, QgsGeometry, QgsPoint, QgsProject, QgsVectorLayer,
)
from qgis.PyQt.QtCore import QCoreApplication, QEvent, QTimer
from qgis.PyQt.QtGui import QColor, QImage
from qgis.utils import iface

ROOT = Path(os.environ["TW_SOURCE"])
SESSION = Path(os.environ["TW_LIFECYCLE_DIR"])
CRS = "EPSG:32718"
CENTER = np.array([500000., 8000000., 0.])
COLORS = ["#2a9d8f", "#e9c46a", "#d7263d"]


def build_model(InversionModel, factor=1.):
    axis = np.arange(-4, 5) * 25.
    centers = np.stack(np.meshgrid(axis, axis, axis, indexing="ij"), axis=-1).reshape(-1, 3)
    distance = np.abs(centers).max(axis=1)
    values = np.select([distance < 20, distance < 45, distance < 70], [.3, .2, .1], .01) * factor
    return InversionModel(centers + CENTER, np.full(centers.shape, 25.), np.ones(len(centers), bool),
                          {"density": values}, {"density": "g/cm3"}, CRS)


def drillholes():
    """SINT-1 crosses the centre and SINT-2 stays outside the anomaly."""
    layer = QgsVectorLayer(f"LineStringZ?crs={CRS}&field=hole_id:string&field=from:double&field=cu:double",
                           "Sondajes sintéticos", "memory")
    features = []
    for name, x in (("SINT-1", 0.), ("SINT-2", 90.)):
        for index, top in enumerate(np.arange(100., -100., -20.)):
            feature = QgsFeature(layer.fields())
            feature.setAttributes([name, 100. - float(top), .1 * index])
            feature.setGeometry(QgsGeometry.fromPolyline([
                QgsPoint(*(CENTER + [x, 0., float(z)])) for z in (top, top - 20.)]))
            features.append(feature)
    assert layer.dataProvider().addFeatures(features)[0]
    return layer


def rejects(function, error=ValueError):
    try:
        function()
    except error:
        return True
    return False


def main():
    helpers = runpy.run_path(str(ROOT / "tests/qgis_inversion_3d_context_smoke.py"))
    helpers["load_package"]()
    from TerraWorkbench.qgis_plugin.inversion_scene import build_display_record, camera_controller, capture_scene_image
    from TerraWorkbench.qgis_plugin.scene_context import vector_context
    from TerraWorkbench.qgis_plugin.scene_levels import LEVEL_KEY, level_parts
    from TerraWorkbench.qgis_plugin.scene_native_render import native_available
    from TerraWorkbench.qgis_plugin.scene_script import comparison_image, scene_image
    from TerraWorkbench.terraworkbench_core.inversion_viewer import ColorState, InversionModel
    from TerraWorkbench.ui.i18n import set_language
    from TerraWorkbench.ui.integrated_scene import IntegratedScene
    from TerraWorkbench.ui.inversion_3d_context import ContextSelection
    from TerraWorkbench.ui.scene_compare import SceneCompareDialog, comparison
    from TerraWorkbench.ui.scene_depth import SceneDepthDialog
    from TerraWorkbench.ui.scene_levels import LevelsDialog
    from TerraWorkbench.ui.scene_portable_export import _snapshot
    from qgis.core import QgsVector3D

    set_language("es")
    project = QgsProject.instance()
    project.setCrs(QgsCoordinateReferenceSystem(CRS))
    print("QGIS", Qgis.QGIS_VERSION, "NATIVE", native_available(), flush=True)
    model, holes = build_model(InversionModel), drillholes()

    # Script images first, before any window exists.
    windows = len(iface.views)
    common = dict(size=(900, 700), unit="px", image={"show_box": False, "shading": False}, terrain=False)
    levels = [dict(threshold=value, color=color, opacity=1.) for value, color in zip((.1, .2, .3), COLORS)]
    camera = dict(distance=500., pitch=90., heading=0.)
    seen = {}
    for name, chosen in (("solid", levels), ("outer", levels[:1])):
        path = scene_image(SESSION / f"script-{name}.png", model, representation="blocks", thresholds=chosen,
                           camera=camera, **common)
        image = QImage(str(path))
        assert (image.width(), image.height()) == (900, 700)
        seen[name] = {image.pixelColor(x, y).hsvHue() // 12 for x in range(300, 600, 9) for y in range(200, 500, 9)}
    assert len(seen["outer"]) >= 1
    # The clip box opens the outer class and shows the inner ones with their own colours.
    path = scene_image(SESSION / "script-cut.png", model, representation="blocks", thresholds=levels, camera=camera,
                       clip_box=[CENTER - [200., 0., 200.], CENTER + 200.], **common)
    image = QImage(str(path))
    hues = [image.pixelColor(x, y).hsvHue() for x in range(200, 700, 3) for y in range(100, 600, 3)
            if image.pixelColor(x, y).hsvSaturation() > 80]
    for color in COLORS:
        wanted = QColor(color).hsvHue()
        assert any(min(abs(hue - wanted), 360 - abs(hue - wanted)) < 12 for hue in hues), color
    assert rejects(lambda: scene_image(path, model, **common), FileExistsError)
    assert rejects(lambda: scene_image(SESSION / "x.png", model, unknown=1, **common), TypeError)
    scene_image(SESSION / "script-depth.png", model, representation="blocks", thresholds=levels, drillholes=holes,
                hole_radius=4., hole_field="cu", hole_label="hole_id", depth_threshold=.2, size=(16, 10.5), dpi=150)
    comparison_image(SESSION / "script-compare.png", model, representation="blocks", thresholds=[.1, .2, .3],
                     drillholes=holes, hole_radius=4., terrain=False, dpi=100)
    comparison_image(SESSION / "script-models.png", [model, build_model(InversionModel, .7)], captions=["A", "B"],
                     representation="blocks", thresholds=[.06], terrain=False, dpi=100)
    assert rejects(lambda: comparison_image(SESSION / "x.png", model, thresholds=[.1], terrain=False))
    assert len(iface.views) == windows and not project.mapLayers(), "The script left layers or windows"

    project.addMapLayer(holes)
    context = vector_context(holes, QgsCoordinateReferenceSystem(CRS), category="drillholes")
    record = build_display_record(model, "density", "blocks", [.1], SESSION / "levels-scene.gpkg", context=[context],
                                  controls={"voxel_size": 20.})
    record["color_state"] = ColorState.from_values("density", model.properties["density"])
    scene = IntegratedScene.add_result(iface, model, record, SESSION / "model.npz",
                                       ContextSelection(vectors=((holes.id(), "", ""),)))
    entry = scene.entries[0]

    def settle():
        for _ in range(6):
            QgsApplication.processEvents()
        helpers["wait_for"](lambda: not scene.render_queue.pending and not scene.render_queue.applying)

    settle()
    camera_controller(scene.canvas).setLookingAtMapPoint(QgsVector3D(*CENTER), 600., 62., 32.)
    settle()
    key, lines = (entry.scene_id, "blocks"), (entry.scene_id, "context_0")

    def cells():
        return sorted((f["cell_id"], f["value"], f.geometry().asWkt(6)) for f in scene.elements()[key][1].getFeatures())

    before = cells()
    scene.set_levels(key, [dict(level, opacity=opacity) for level, opacity in zip(levels, (.2, .5, 1.))])
    settle()
    shown = scene.box_layers[key]
    assert len(shown.customProperty(LEVEL_KEY)) == 3 and shown in scene.canvas.tw_visible_layers
    assert cells() == before, "The stored cells changed"
    assert [round(opacity, 2) for _, _, opacity, _ in level_parts(shown)] == [.2, .5, 1.]
    scene.refresh_layers()
    settle()
    assert scene.box_layers[key] is shown, "Unchanged levels were rebuilt"
    portable = [item[0] if isinstance(item, (tuple, list)) else item for item in _snapshot(scene)[0]]
    assert len(portable) >= 4, "The portable scene needs one mesh per threshold"
    capture_scene_image(scene.canvas, SESSION / "scene-levels.png", size=(1600, 1050), background="white")

    # A lower threshold needs more cells. The scene rebuilds them and keeps levels and tubes.
    tubes = {"radius": 4., "field": "cu", "label": "hole_id"}
    scene.set_tubes(lines, tubes)
    settle()
    scene.set_levels(key, [dict(threshold=.005, color="", opacity=.1), *levels[1:]])
    helpers["wait_for"](lambda: min(entry.record["display_thresholds"]) == .005)
    settle()
    assert len(cells()) > len(before)
    assert [level["threshold"] for level in entry.record["levels"]["blocks"]] == [.005, .2, .3]
    assert entry.record["tubes"]["context_0"]["radius"] == 4 and lines in scene.box_layers

    # Depth markers: the threshold .2 starts 37.5 m above the centre and the collar is at 100 m.
    dialog = SceneDepthDialog(scene)
    dialog.threshold.setValue(.2)
    assert dialog.name.currentData() == "hole_id"
    dialog.calculate()
    found = {hole.name: contact for hole, contact in dialog.results}
    assert abs(found["SINT-1"].depth - 62.5) < 1e-6 and found["SINT-1"].cell_height == 25 and found["SINT-2"] is None
    count = len(scene.entries)
    dialog.submit()
    helpers["wait_for"](lambda: len(scene.entries) == count + 1)
    settle()
    marks = scene.entries[-1]
    assert marks.record["import_kind"] == "depth" and len(marks.record["context"]) == 2
    labels = []
    for layer in marks.layers:
        assert layer.labelsEnabled(), "Depth markers without labels"
        labels += [feature["source_attributes"] for feature in layer.getFeatures()]
    assert any("62.5" in label for label in labels) and any("no alcanza" in label for label in labels)
    capture_scene_image(scene.canvas, SESSION / "scene-depth.png", size=(1600, 1050), background="white")

    # Comparison from the window, with the clip box of the scene.
    scene.view_tools.state["clip_box"] = [list(CENTER - [200., 0., 200.]), list(CENTER + 200.)]
    scene.refresh_layers()
    settle()
    choice = SceneCompareDialog(scene)
    choice.thresholds.setText("0.1; 0.2; 0.3")
    panels = choice.panels()
    captions = [panel.caption for panel in panels]
    assert [caption.split()[1] for caption in captions] == ["0.1", "0.2", "0.3"], captions
    assert all(caption.endswith(entry.record["units"]) for caption in captions), captions
    assert comparison(scene, panels, size=(1800, 1050)).save(str(SESSION / "scene-compare.png"))
    choice.thresholds.setText("0.1; x")
    assert choice.message.text() and "float" not in choice.message.text()
    scene.view_tools.state.pop("clip_box")

    state = json.loads(json.dumps(scene.snapshot()))
    saved = next(item for item in state["entries"] if item["id"] == entry.scene_id)
    assert len(saved["record"]["levels"]["blocks"]) == 3
    level_state = entry.record["color_state"]
    for locale in ("en", "es", "pt"):
        set_language(locale)
        editor = LevelsDialog(None, levels, level_state, "g/cm3")
        editor.add_level()
        assert len(editor.levels()) == 4
        depth = SceneDepthDialog(scene)
        depth.threshold.setValue(.2)
        depth.calculate()
        for widget, name in ((editor, "levels"), (depth, "depth"), (SceneCompareDialog(scene), "compare")):
            widget.adjustSize()
            QgsApplication.processEvents()
            assert widget.grab().save(str(SESSION / f"{name}-{locale}.png"))
            widget.close()
    set_language("es")

    scene.set_levels(key, None)
    settle()
    assert key not in scene.box_layers or not scene.box_layers[key].customProperty(LEVEL_KEY)

    # Closing and restoring keeps the levels, tubes and depth labels.
    scene.shutdown()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    module = sys.modules[IntegratedScene.__module__]
    load, module.load_inversion_result = module.load_inversion_result, lambda *_: model
    try:
        scene = IntegratedScene.restore(iface, state)
        settle()
    finally:
        module.load_inversion_result = load
    assert len(scene.entries) == count + 1
    assert len(scene.box_layers[key].customProperty(LEVEL_KEY)) == 3 and lines in scene.box_layers
    assert all(layer.labelsEnabled() for layer in scene.entries[-1].layers)
    capture_scene_image(scene.canvas, SESSION / "scene-restored.png", size=(1600, 1050), background="white")
    print("SCENE_LEVELS_OK", flush=True)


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
