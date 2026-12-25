"""Build bounded, transient display copies using six Cartesian half-spaces."""

import numpy as np
from qgis.core import QgsFeature, QgsField, QgsVectorLayer, QgsWkbTypes
from qgis.PyQt.QtCore import QVariant

from ..terraworkbench_core.inversion_sections import clip_face, clip_half_space
from ..terraworkbench_core.scene_interpretation import plane_cut
from .inversion_scene import _cut_geometry, _replace_display_features, sync_clip_style
from .scene_point_scale import SIZE_FIELD, numeric_attribute, set_size_renderer, size_classes


def is_cuttable_terrain(layer, record):
    if layer.customProperty("TerraWorkbench/scenePart") in {"terrain", "drape", "drape_contours"}:
        return True
    mode = record.get("map_placement_mode")
    if mode is not None or record.get("import_kind") != "planar_map":
        return mode == "drape"
    # Older map assets have no placement metadata. Map cells with horizontal
    # area can be cut as terrain, whereas vertical sections have zero XY area.
    feature = next(layer.getFeatures(), None)
    if feature is None:
        return False
    xy = np.array([(point.x(), point.y()) for point in feature.geometry().vertices()])
    if len(xy) < 4:
        return False
    xy -= xy[0]
    area2 = xy[:-1, 0] @ xy[1:, 1] - xy[:-1, 1] @ xy[1:, 0]
    return abs(area2) > 1e-8


def display_copy(source, bounds=None, offset=0., point_size=None, triangle_limit=None, plane=None):
    kinds = {
        QgsWkbTypes.GeometryType.PointGeometry: ("PointZ", "voxels"),
        QgsWkbTypes.GeometryType.LineGeometry: ("LineStringZ", "vectors"),
        QgsWkbTypes.GeometryType.PolygonGeometry: ("PolygonZ", "section"),
    }
    uri, kind = kinds[source.geometryType()]
    layer = QgsVectorLayer(uri, source.name(), "memory")
    layer.setCrs(source.crs())
    for key in source.customPropertyKeys():
        layer.setCustomProperty(key, source.customProperty(key))
    layer.setCustomProperty("TerraWorkbench/transientDisplay", True)
    layer.setCustomProperty("skipMemoryLayersCheck", 1)
    layer.dataProvider().addAttributes(list(source.fields()))
    originals = list(source.getFeatures()) if point_size else source.getFeatures()
    classes = None
    if point_size:
        scale = size_classes([numeric_attribute(original, point_size[0]) for original in originals], *point_size[1:])
        if scale is not None:
            classes, *legend = scale
            layer.dataProvider().addAttributes([QgsField(SIZE_FIELD, QVariant.Int)])
    layer.updateFields()
    polygon = kind == "section"
    cuts = [] if bounds is None else [
        (axis, bounds[edge][axis], side) for edge, side in enumerate((1, -1)) for axis in range(3)
    ]
    if plane is not None:
        first, second = np.asarray(plane)
        normal = plane_cut(first, second)
    features = []
    triangles = 0
    for index, original in enumerate(originals):
        points = np.array([(p.x(), p.y(), p.z()) for p in original.geometry().vertices()])
        if not len(points):
            continue
        points[:, 2] += offset
        if polygon:
            parts = (points[:-1],)
        elif kind == "vectors":
            parts = (points[i:i + 2] for i in range(len(points) - 1))
        else:
            parts = (points,)
        for part in parts:
            for axis, coordinate, side in cuts:
                part = clip_face(part, axis, coordinate, side, closed=polygon)
                if not len(part):
                    break
            if len(part) and plane is not None:
                part = clip_half_space(part, (part[:, :2] - first) @ normal[:2], closed=polygon)
            if len(part):
                if polygon and triangle_limit is not None:
                    triangles += len(part) - 2
                    if triangles > triangle_limit:
                        return None
                feature = QgsFeature(layer.fields())
                attrs = original.attributes()
                feature.setAttributes(attrs if classes is None else [*attrs, classes[index]])
                feature.setGeometry(_cut_geometry(part, kind))
                features.append(feature)
    layer.setRenderer(source.renderer().clone())
    layer.setOpacity(source.opacity())
    sync_clip_style(source, layer)
    if classes is not None:
        set_size_renderer(source, layer, point_size, legend)
    _replace_display_features(layer, features)
    return layer


def clipped_cloud(source, bounds, ve):
    """Filter a provider's raw point coordinates where subset expressions exist."""
    provider = source.dataProvider()
    if provider is None or not provider.supportsSubsetString():
        return None
    factor = source.elevationProperties().zScale() / ve
    if not factor:
        return None
    raw = np.asarray(bounds).copy()
    raw[:, 2] = sorted(raw[:, 2] / factor)
    terms = [f"{axis} >= {a:.17g} AND {axis} <= {b:.17g}" for axis, a, b in zip("XYZ", *raw)]
    if subset := source.subsetString():
        terms.insert(0, f"({subset})")
    layer = source.clone()
    if layer is None or not layer.setSubsetString(" AND ".join(terms)):
        return None
    layer.setCustomProperty("TerraWorkbench/transientDisplay", True)
    return layer
