"""Pick visible features and sample the original scene terrain."""

from dataclasses import dataclass
import json

import numpy as np
from qgis.core import QgsFeatureRequest, QgsRectangle, QgsVariantUtils, QgsWkbTypes
from qgis.PyQt.QtCore import QPoint

from ..terraworkbench_core.scene_interpretation import ray_triangles, terrain_elevations
from .inversion_cartography import CAGE_PARTS


def scene_part(layer):
    return layer.customProperty("TerraWorkbench/scenePart")


def geometry_points(feature):
    return np.array([(p.x(), p.y(), p.z()) for p in feature.geometry().vertices()]).reshape(-1, 3)


def triangles(points):
    return np.stack((np.broadcast_to(points[0], points[1:-1].shape), points[1:-1], points[2:]), axis=1)


def physical_xyz(layer, xyz, record, *, offset=0., bounds=None):
    pivot = float(layer.customProperty("TerraWorkbench/zPivot", record["pivot"]))
    scale = float(layer.customProperty("TerraWorkbench/verticalExaggeration", record["exaggeration"]))
    result = np.array(xyz, dtype=float, copy=True)
    result[..., 2] = pivot + (result[..., 2] - pivot) / scale - offset
    part = scene_part(layer)
    if part in {"drape", "drape_contours"}:
        lift = record.get("drape_lift")
        if lift is None:
            lift = .0005 * np.ptp(bounds, axis=0)[:2].min() if bounds is not None else 0.
        result[..., 2] -= lift * (2 if part == "drape_contours" else 1)
    return result


def terrain_sources(scene):
    for entry, source, _ in scene.elements().values():
        imported_dem = scene_part(source) == "drape" and entry.record.get("import_kind") in {"grid", "raster"}
        if scene_part(source) == "terrain" or imported_dem:
            yield entry, source


def vertical_reference(entry, layer):
    return (layer.customProperty("TerraWorkbench/verticalReference")
            or getattr(entry, "asset", {}).get("vertical")
            or entry.model.metadata.get("vertical_reference") or "unknown")


def original_terrain(scene, *, reference=None, point=None):
    """Use source triangles even while terrain is clipped, hidden or offset."""
    faces = []
    request = QgsFeatureRequest().setNoAttributes()
    if point is not None:
        x, y = point
        request.setFilterRect(QgsRectangle(x - 1e-6, y - 1e-6, x + 1e-6, y + 1e-6))
    for entry, source in terrain_sources(scene):
        ref = vertical_reference(entry, source)
        if reference in {"ellipsoidal", "orthometric"} and ref in {"ellipsoidal", "orthometric"} and ref != reference:
            continue
        for feature in source.getFeatures(request):
            points = geometry_points(feature)
            if len(points) >= 4:
                faces.extend(triangles(physical_xyz(source, points[:-1], entry.record, bounds=entry.model.bounds)))
    return np.asarray(faces).reshape(-1, 3, 3)


def ground_at(scene, xyz, reference):
    return terrain_elevations([xyz[:2]], original_terrain(scene, reference=reference, point=xyz[:2]))[0]


@dataclass
class Hit:
    key: tuple
    entry: object
    layer: object
    feature: object
    display_xyz: np.ndarray
    depth: float

    def xyz(self, scene):
        return physical_xyz(self.layer, self.display_xyz, self.entry.record,
                            offset=scene.options.get(self.key, {}).get("z_offset", 0.), bounds=self.entry.model.bounds)


def pick(scene, project, xy, *, native=False):
    active = set(scene.canvas.tw_visible_layers)
    layers = {}
    for key, (entry, _, display) in scene.elements().items():
        layer = scene.box_layers.get(key, display)
        if layer in active and scene_part(layer) not in CAGE_PARTS:
            layers[layer] = key, entry
    if native and (result := native_pick(scene.canvas, layers, xy)) is not None:
        return result
    eye, direction = project.ray(xy)
    nearest = None
    for layer, (key, entry) in layers.items():
        if not hasattr(layer, "geometryType") or layer.customProperty("TerraWorkbench/integratedOpacity") == 0:
            continue
        mode = layer.geometryType()
        features = list(layer.getFeatures())
        points = [geometry_points(feature) for feature in features]
        if mode == QgsWkbTypes.GeometryType.PolygonGeometry:
            result = polygon_hit(points, eye, direction)
        elif mode == QgsWkbTypes.GeometryType.PointGeometry:
            result = point_hit(points, project, xy)
        else:
            result = line_hit(points, project, xy)
        if result is not None:
            index, xyz, depth = result
            if nearest is None or depth < nearest.depth:
                nearest = Hit(key, entry, layer, features[index], xyz, depth)
    return nearest


def native_pick(canvas, layers, xy):
    import qgis._3d as api

    if not hasattr(canvas, "castRay") or not hasattr(api, "QgsRayCastContext"):
        return None
    try:
        result = canvas.castRay(QPoint(*map(round, xy)), api.QgsRayCastContext())
        candidates = []
        for layer in result.layers():
            if layer in layers and hasattr(layer, "getFeature"):
                key, entry = layers[layer]
                for hit in result.layerHits(layer):
                    fid = hit.properties().get("fid")
                    if fid is not None and (feature := layer.getFeature(int(fid))).isValid():
                        point = hit.mapCoordinates()
                        candidates.append(Hit(key, entry, layer, feature, np.array([point.x(), point.y(), point.z()]),
                                              hit.distance()))
        return min(candidates, key=lambda candidate: candidate.depth, default=None)
    except (AttributeError, TypeError, RuntimeError):
        return None


def polygon_hit(points, eye, direction):
    usable = [(i, triangles(face[:-1])) for i, face in enumerate(points) if len(face) >= 4]
    if usable:
        distances = ray_triangles(eye, direction, np.concatenate([face for _, face in usable]))
        index = int(distances.argmin())
        depth = distances[index]
        if np.isfinite(depth):
            ends = np.cumsum([len(face) for _, face in usable])
            return usable[np.searchsorted(ends, index, side="right")][0], eye + depth * direction, depth
    return None


def point_hit(points, project, xy):
    ids = [i for i, point in enumerate(points) if len(point) == 1]
    if not ids:
        return None
    xyz = np.concatenate([points[i] for i in ids])
    screen, depth = project(xyz)
    valid = np.flatnonzero((depth > 0) & (np.linalg.norm(screen - xy, axis=1) <= 8))
    if len(valid):
        i = valid[depth[valid].argmin()]
        return ids[i], xyz[i], depth[i]
    return None


def line_hit(points, project, xy):
    ids = [(i, len(line) - 1) for i, line in enumerate(points) if len(line) > 1]
    if not ids:
        return None
    start = np.concatenate([points[i][:-1] for i, _ in ids])
    end = np.concatenate([points[i][1:] for i, _ in ids])
    a, za = project(start)
    b, zb = project(end)
    edge = b - a
    square = np.einsum("ij,ij->i", edge, edge)
    u = np.clip(np.divide(np.einsum("ij,ij->i", xy - a, edge), square,
                          out=np.zeros_like(square), where=square > 0), 0., 1.)
    valid = np.flatnonzero((za > 0) & (zb > 0) & (np.linalg.norm(a + u[:, None] * edge - xy, axis=1) <= 5))
    if not len(valid):
        return None
    f = u[valid]
    if not project.orthographic:
        f = f * za[valid] / ((1 - f) * zb[valid] + f * za[valid])
    depths = za[valid] + f * (zb[valid] - za[valid])
    j = int(depths.argmin())
    i = valid[j]
    ends = np.cumsum([count for _, count in ids])
    return ids[np.searchsorted(ends, i, side="right")][0], start[i] + f[j] * (end[i] - start[i]), depths[j]


def hit_value(hit, xyz):
    record, feature = hit.entry.record, hit.feature
    part = scene_part(hit.layer)
    value = feature["value"]
    attributes = {}
    if "source_attributes" in feature.fields().names() and not QgsVariantUtils.isNull(feature["source_attributes"]):
        attributes = json.loads(feature["source_attributes"])
    if part in record.get("context", {}):
        title, field, _, _ = record["context"][part]
        return title, field, record.get("context_units", {}).get(part, ""), value, attributes
    if part.startswith("drape"):
        return hit.layer.name(), record.get("drape_name") or "", record.get("drape_units") or "", value, attributes
    if part == "terrain":
        return hit.layer.name(), "Z", "m", xyz[2], attributes
    cell = int(feature["cell_id"])
    if part == "isosurfaces" and hasattr(hit.entry.model, "locate"):
        cell = hit.entry.model.locate([xyz])[0]
        if cell >= 0:
            value = hit.entry.model.properties[record["property"]][cell]
    if cell >= 0:
        attributes["cell_id"] = cell
    return hit.layer.name(), record["property"], record["units"], value, attributes
