"""Regenerate the mixed smoke test publication PNG without starting QGIS or Qt3D."""

import importlib.util
import json
import os
from pathlib import Path
import sqlite3
import sys
from types import SimpleNamespace
from xml.etree import ElementTree
from zipfile import ZipFile

import numpy as np
from qgis.core import QgsGeometry, QgsLineString, QgsPoint, QgsVector3D
from qgis.PyQt.QtGui import QFontDatabase
from qgis.PyQt.QtWidgets import QApplication


class Layer:
    def __init__(self, part, features):
        self.part = part
        self.features = features

    def customProperty(self, key):
        return self.part if key == "TerraWorkbench/scenePart" else None

    def getFeatures(self):
        return iter(self.features)


class Feature:
    def __init__(self, geometry, value=None):
        self.geom, self.value = geometry, value

    def geometry(self):
        return self.geom

    def __getitem__(self, key):
        assert key == "value"
        return self.value


def geometry(blob):
    envelope = (blob[3] >> 1) & 7
    result = QgsGeometry()
    result.fromWkb(blob[8 + (0, 32, 48, 48, 64)[envelope]:])
    return result


def main(root, project, output):
    sys.path.extend(filter(None, os.environ.get("TW_3D_DEPS", "").split(os.pathsep)))
    spec = importlib.util.spec_from_file_location("TerraWorkbench", root / "__init__.py",
                                                  submodule_search_locations=[str(root)])
    package = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = package
    spec.loader.exec_module(package)
    from TerraWorkbench.qgis_plugin.inversion_scene_image import export_scene_image
    from TerraWorkbench.terraworkbench_core.inversion_cartography import cage_graduations, grid_north
    from TerraWorkbench.terraworkbench_core.inversion_scene import mesh_box
    from TerraWorkbench.terraworkbench_core.inversion_viewer import ColorState
    from TerraWorkbench.ui.i18n import set_language

    app = QApplication([])
    QFontDatabase.addApplicationFont(str(Path(os.environ["WINDIR"]) / "Fonts/arial.ttf"))
    set_language("es")
    with ZipFile(project) as archive:
        document = next(name for name in archive.namelist() if name.endswith(".qgs"))
        state = json.loads(ElementTree.fromstring(archive.read(document)).findtext("terraWorkbenchIntegratedScene"))
    entries, all_points = [], []
    for item in state["entries"]:
        record = item["record"]
        assert item["asset"] and record["exaggeration"] == 1
        record["color_state"] = ColorState(**record["color_state"])
        record["context"] = {key: (*data[:3], ColorState(**data[3])) for key, data in record["context"].items()}
        model = SimpleNamespace(bounds=np.asarray(item["bounds"]), crs=item["crs"])
        database = (project.parent / record["path"]).resolve()
        layers = []
        with sqlite3.connect(database.as_uri() + "?mode=ro&immutable=1", uri=True) as connection:
            for part in ("isosurfaces", "context_0", "blocks"):
                name = f"{part}_display"
                if not connection.execute("SELECT 1 FROM gpkg_contents WHERE table_name=?", (name,)).fetchone():
                    continue
                features = [Feature(geometry(blob), value)
                            for blob, value in connection.execute(f'SELECT geom, value FROM "{name}"')]
                layers.append(Layer(part, features))
                all_points.extend((p.x(), p.y(), p.z()) for feature in features for p in feature.geom.vertices())
        entries.append((record, model, layers))

    record, model, layers = entries[0]
    points = np.array(all_points)
    model.bounds = np.stack((points.min(axis=0), points.max(axis=0)))
    assert any(layer.part == "blocks" and layer.features for _, _, layers in entries for layer in layers)
    frame = {"mesh_box": mesh_box(model), "north_arrow": grid_north(model.bounds),
             "mesh_ticks": [mark for axis in cage_graduations(model.bounds, record["vertical_axis"])
                            for mark in axis.marks]}
    for part, lines in frame.items():
        layers.append(Layer(part, [Feature(QgsGeometry(QgsLineString([QgsPoint(*line) for line in points])))
                                   for points in lines]))
    layers.append(Layer("cage_labels", []))
    center, distance, pitch, heading = state["camera"]
    pose = SimpleNamespace(pitchAngle=lambda: pitch, headingAngle=lambda: heading,
                           distanceFromCenterPoint=lambda: distance)
    result = export_scene_image(output, record, model, layers, pose, QgsVector3D(), 45, entries=entries,
                                map_target=QgsVector3D(*center))
    print(result)
    app.quit()


if __name__ == "__main__":
    main(*(Path(argument).resolve() for argument in sys.argv[1:]))
