"""Run in qgis_inversion_3d_offscreen_host.py with the archived Cottonwood model."""

import csv
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import traceback
from types import SimpleNamespace

import numpy as np
from qgis.core import Qgis, QgsApplication, QgsCoordinateReferenceSystem, QgsProject, QgsVector3D
from qgis.PyQt.QtCore import QPoint, Qt, QTimer
from qgis.PyQt.QtGui import QImage
from qgis.utils import iface


ROOT = Path(os.environ["TW_SOURCE"])
SESSION = Path(os.environ["TW_LIFECYCLE_DIR"])
SOURCE = Path(os.environ["TW_SECTIONS_MODEL"])
OUT = Path(os.environ["TW_SECTIONS_OUTPUT"])
for dependency in os.environ.get("TW_3D_DEPS", "").split(os.pathsep):
    if dependency:
        sys.path.append(dependency)
spec = importlib.util.spec_from_file_location("TerraWorkbench", ROOT / "__init__.py",
                                              submodule_search_locations=[str(ROOT)])
package = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = package
spec.loader.exec_module(package)


def main():
    from matplotlib.figure import Figure
    from TerraWorkbench.qgis_plugin.inversion_scene import (
        camera_controller, capture_scene_image, load_scene, open_canvas, write_scene,
    )
    from TerraWorkbench.qgis_plugin.inversion_cartography import cage_label_lines
    from TerraWorkbench.terraworkbench_core.inversion_scene import build_scene
    from TerraWorkbench.terraworkbench_core.inversion_viewer import ColorState, load_inversion_result
    from TerraWorkbench.ui.i18n import set_language
    from TerraWorkbench.ui.inversion_section_sheet import draw_section_sheet
    from TerraWorkbench.ui.inversion_viewer import InversionViewerDock

    OUT.mkdir(parents=True, exist_ok=True)
    set_language("es")
    project = QgsProject.instance()
    manifest = SOURCE.with_name("viewer_manifest.json")
    model = load_inversion_result(SOURCE, manifest)
    assert model.crs == "EPSG:26910"
    crs = QgsCoordinateReferenceSystem(model.crs)
    project.setCrs(crs)
    iface.window.setCentralWidget(iface.canvas)
    iface.window.resize(1080, 750)
    iface.canvas.setDestinationCrs(crs)
    viewer = InversionViewerDock(iface)
    viewer.model = model
    key = "susceptibility"
    scene = build_scene(model, key, "surfaces", [.048, .065, .077], resolution=50.)
    record = write_scene(scene, model, SESSION / "cottonwood.gpkg", exaggeration=1.65,
                         label_lines=cage_label_lines(model.bounds, "elevation"))
    state = ColorState(key, (.005, .08), opacity=1.)
    record.update(theme="light", color_state=state)
    layers = load_scene(record, model, project.layerTreeRoot().addGroup("Cottonwood"), opacity=1.)
    canvas = open_canvas(iface, model, layers, record, "TW-sections")
    controls = canvas.tw_legend.controls
    canvas.tw_dialog = SimpleNamespace(viewer=viewer, disposed=False)
    sections = controls.sections
    surface = next(layer for layer in layers if layer.customProperty("TerraWorkbench/scenePart") == "isosurfaces")
    original = [bytes(feat.geometry().asWkb()) for feat in surface.getFeatures()]

    def settle():
        QgsApplication.processEvents()
        assert not sections.status.text(), sections.status.text()

    try:
        assert canvas.scene() is not None
        for axis, target in enumerate([544025., 5879500., -95.]):
            lo, hi = model.bounds[:, axis]
            sections.positions[axis].setValue(round(1000 * (target - lo) / (hi - lo)))
            sections.checks[axis].setChecked(True)
        sections.sides[0].setCurrentIndex(sections.sides[0].findData(-1))
        sections.refresh()
        settle()
        assert len(sections.visible_layers()) == 3
        first_plane = sections.visible_layers()[0]
        assert first_plane.featureCount() > 100
        sections.positions[0].setValue(sections.positions[0].value() + 1)
        sections.refresh()
        assert sections.visible_layers()[0] is first_plane
        cut = sections.coordinate(0)
        clipped = sections.model_layer(surface)
        assert 0 < clipped.featureCount() < surface.featureCount()
        assert all(point.x() <= cut + 1e-7 for feature in clipped.getFeatures()
                   for point in feature.geometry().vertices())
        assert [bytes(feat.geometry().asWkb()) for feat in surface.getFeatures()] == original
        settings = canvas.mapSettings()
        settings.setFieldOfView(42.)
        controller = camera_controller(canvas)
        span = np.ptp(model.bounds, axis=0) * [1, 1, record["exaggeration"]]
        controller.setLookingAtPoint(QgsVector3D(0, 0, 0), np.linalg.norm(span)*1.17, 62., 34.)
        capture_scene_image(canvas, OUT / "01_tres_planos.png", size=(1800, 1200),
                            title="Cottonwood · Tres planos ortogonales")

        for check in sections.checks:
            check.setChecked(False)
        sections.refresh()
        assert sections.model_layer(surface) is surface
        sections.draw.click()
        tool = viewer.tool
        assert iface.canvas.mapTool() is tool
        for x, y in ((543110, 5880110), (543988, 5879540), (544570, 5879280), (546010, 5879010)):
            xy = iface.canvas.getCoordinateTransform().transform(x, y)
            tool.canvasReleaseEvent(SimpleNamespace(button=lambda: Qt.MouseButton.LeftButton,
                                                    pos=lambda: QPoint(round(xy.x()), round(xy.y()))))
        tool.canvasReleaseEvent(SimpleNamespace(button=lambda: Qt.MouseButton.RightButton))
        assert viewer.tool is None
        settle()
        assert len(sections.visible_layers()) == 1 and len(sections.trace) == 4
        assert sections.show_curtain.isChecked() and sections.csv.isEnabled()
        curtain = sections.visible_layers()[0]
        before = next(curtain.getFeatures()).geometry().vertexAt(0).z()
        controls.exaggeration.setValue(2.)
        controls.update_exaggeration()
        after = next(curtain.getFeatures()).geometry().vertexAt(0).z()
        assert np.isclose(after - record["pivot"], (before - record["pivot"]) * 2 / 1.65)
        controller.setLookingAtPoint(QgsVector3D(-300, 0, -650), np.linalg.norm(span)*1.13, 62., 26.)
        capture_scene_image(canvas, OUT / "02_cortina_3d.png", size=(1800, 1200),
                            title="Cottonwood · Cortina de sección")
        sections.show_sheet()
        for code, expected in (("es", "Elevación (m)"), ("en", "Elevation (m)"), ("pt", "Elevação (m)")):
            figure = Figure(figsize=(11, 7))
            draw_section_sheet(figure, *sections.sheet_args(), language_code=code)
            assert figure.axes[0].get_ylabel() == expected and figure.axes[0].get_aspect() == 2.
        assert sections.export("png", OUT / "03_lamina_seccion.png")
        assert sections.export("csv", OUT / "04_seccion.csv")
        sidecar = json.loads((OUT / "04_seccion.csv.json").read_text())
        with (OUT / "04_seccion.csv").open(newline="") as stream:
            reader = csv.DictReader(stream)
            assert reader.fieldnames == ["distance", "x", "y", "z", "value"]
            rows = list(reader)
        assert any(row["value"] == "" for row in rows) and any(row["value"] != "" for row in rows)
        assert sidecar["vertical_exaggeration"] == 2. and sidecar["crs"] == model.crs
        for image in OUT.glob("*.png"):
            assert not QImage(str(image)).isNull()
        evidence = {
            "qgis": Qgis.QGIS_VERSION, "platform": QgsApplication.platformName(),
            "checks": ["three_planes", "reused_layer", "real_half_space", "source_unchanged",
                       "map_tool_curtain", "physical_sheet_axes_en_es_pt", "csv_nodata",
                       "png_exports", "live_exaggeration"],
            "model_sha256": hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
            "manifest_sha256": hashlib.sha256(manifest.read_bytes()).hexdigest(),
            "csv_rows": len(rows), "csv_nodata": sum(row["value"] == "" for row in rows),
            "retained_triangles_before_split": len(original), "cut_easting": cut,
            "trace": sidecar["vertices"], "grid_azimuth_deg": sidecar["grid_azimuth_deg"],
        }
        (OUT / "evidencia_qgis.json").write_text(json.dumps(evidence, indent=2), encoding="utf-8")
        print("SECTIONS_SMOKE_PASS", flush=True)
    finally:
        canvas.tw_release()
        iface.closeMapCanvas3D("TW-sections")


def run():
    try:
        main()
    except Exception:
        (OUT / "qgis_error.txt").write_text(traceback.format_exc(), encoding="utf-8")
        traceback.print_exc()
    finally:
        iface.window.close()


if __name__ == "__main__":
    QTimer.singleShot(0, run)
