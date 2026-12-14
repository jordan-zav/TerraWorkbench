"""Supply explicit raster UVs to QGIS 3D through a model point symbol."""

from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

import numpy as np
from osgeo import gdal
from qgis.core import Qgis, QgsFeature, QgsFeatureRequest, QgsGeometry, QgsPoint, QgsVectorLayer
from qgis.PyQt.QtGui import QColor

from ..terraworkbench_core.scene_raster_style import mask_drape_faces, texture_uv
from .scene_element_style import STYLE_KEY


class NativeDrapeTextures:
    """Keep native model layers and their mesh files alive across queued 3D updates."""

    def __init__(self, canvas, queue):
        self.canvas = canvas
        self.queue = queue
        self.folder = None
        self.active = {}
        self.retired = []
        canvas.destroyed.connect(self.close)

    def close(self):
        self.active.clear()
        self.release()
        if self.folder is not None:
            self.folder.cleanup()
            self.folder = None

    def release(self):
        for layer, obj, _ in self.retired:
            layer.deleteLater()
            obj.unlink(missing_ok=True)
        self.retired.clear()

    def layers(self, layers, records):
        result = []
        keep = set()
        for layer in layers:
            layer_id = layer.id()
            record = records.get(layer_id, {})
            style = layer.customProperty(STYLE_KEY, {})
            texture = record.get("map_texture")
            if not texture or style.get("ramp") or style.get("color"):
                result.append(layer)
                continue
            png = Path(record["path"]).with_suffix(".png")
            if not png.is_file():
                result.append(layer)
                continue
            part = layer.customProperty("TerraWorkbench/scenePart")
            opacity = float(layer.customProperty("TerraWorkbench/integratedOpacity", record["context"][part][3].opacity))
            keep.add(layer_id)
            if layer_id not in self.active:
                if self.folder is None:
                    self.folder = TemporaryDirectory(prefix="tw-native-drape-")
                obj = Path(self.folder.name) / f"{uuid4().hex}.obj"
                native = _native_layer(layer, obj, png, texture["extent"])
                if native is None:
                    result.append(layer)
                    continue
                self.active[layer_id] = (native, obj, None)
            native, obj, old_opacity = self.active[layer_id]
            if old_opacity != opacity:
                _renderer(native, obj, png, opacity)
                self.active[layer_id] = (native, obj, opacity)
            result.append(native)
        for stale in self.active.keys() - keep:
            self.retired.append(self.active.pop(stale))
        if self.retired:
            self.queue.submit("release native drape models", self.release)
        return result


def _native_layer(source, obj, png, extent):
    xyz = []
    for feature in source.getFeatures(QgsFeatureRequest().setNoAttributes()):
        for part in feature.geometry().constParts():
            ring = [(p.x(), p.y(), p.z()) for p in part.vertices()][:-1]
            xyz.extend([ring[0], ring[i], ring[i + 1]] for i in range(1, len(ring) - 1))
    # QGIS 3.44's Phong texture shader uses the RGB channels. Cut the
    # transparent footprint at bounded resolution before applying its material.
    dataset = gdal.Open(str(png))
    scale = min(1., 256 / max(dataset.RasterXSize, dataset.RasterYSize))
    nx, ny = max(1, round(dataset.RasterXSize * scale)), max(1, round(dataset.RasterYSize * scale))
    alpha = dataset.GetRasterBand(4).ReadAsArray(buf_xsize=nx, buf_ysize=ny)
    triangles = np.asarray(list(mask_drape_faces(np.asarray(xyz), alpha > 0, extent)))
    if not len(triangles):
        return None
    origin = (triangles.min(axis=(0, 1)) + triangles.max(axis=(0, 1))) / 2
    # QGIS's model symbol uses scene XYZ with a local origin for float precision.
    uv = texture_uv(triangles[..., :2], extent)
    normals = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])
    facing_down = normals[:, 2] < 0
    normals[facing_down] *= -1
    normals /= np.maximum(1.e-15, np.linalg.norm(normals, axis=1, keepdims=True))
    with obj.open("w", encoding="ascii") as stream:
        for triangle, coords, normal in zip(triangles - origin, uv, normals):
            for (x, y, z), (u, v) in zip(triangle, coords):
                stream.write(f"v {x:.9g} {y:.9g} {z:.9g}\nvt {u:.9g} {v:.9g}\n")
            stream.write(f"vn {normal[0]:.9g} {normal[1]:.9g} {normal[2]:.9g}\n")
        for i, reverse in enumerate(facing_down):
            a, b, c = range(3 * i + 1, 3 * i + 4)
            if reverse:
                b, c = c, b
            stream.write(f"f {a}/{a}/{i+1} {b}/{b}/{i+1} {c}/{c}/{i+1}\n")
            stream.write(f"f {c}/{c}/{i+1} {b}/{b}/{i+1} {a}/{a}/{i+1}\n")
    layer = QgsVectorLayer("PointZ", source.name(), "memory")
    layer.setCrs(source.crs())
    feature = QgsFeature(layer.fields())
    feature.setGeometry(QgsGeometry(QgsPoint(*origin)))
    layer.dataProvider().addFeatures([feature])
    layer.updateExtents()
    return layer


def _renderer(layer, obj, png, opacity):
    from qgis._3d import QgsPhongTexturedMaterialSettings, QgsPoint3DSymbol, QgsVectorLayer3DRenderer

    material = QgsPhongTexturedMaterialSettings()
    material.setDiffuseTexturePath(str(png))
    material.setAmbient(QColor("#505050"))
    material.setSpecular(QColor("#000000"))
    material.setOpacity(opacity)
    symbol = QgsPoint3DSymbol()
    symbol.setShape(Qgis.Point3DShape.Model)
    symbol.setShapeProperties({"model": str(obj)})
    symbol.setAltitudeClamping(Qgis.AltitudeClamping.Absolute)
    symbol.setMaterialSettings(material)
    renderer = QgsVectorLayer3DRenderer(symbol)
    renderer.setLayer(layer)
    layer.setRenderer3D(renderer)
