"""Show a model element with several thresholds, each with its colour and opacity."""

import numpy as np

from ..terraworkbench_core.inversion_viewer import format_display
from ..terraworkbench_core.scene_levels import default_levels, exposed_faces, level_index, normalize_levels

LEVEL_KEY = "TerraWorkbench/levels"
LEVEL_PARTS = frozenset(("blocks", "voxels", "isosurfaces"))
BINS = 32


def set_level_settings(record, part, levels):
    """Store the levels of an element; None restores the single style."""
    record.setdefault("levels", {}).pop(part, None)
    if levels:
        record["levels"][part] = normalize_levels(levels)


def current_levels(record, part, layer):
    """Return the stored levels or those that describe the present display."""
    stored = record.get("levels", {}).get(part)
    if stored:
        return [dict(level) for level in stored]
    if part == "isosurfaces":
        values = sorted(layer.uniqueValues(layer.fields().indexFromName("value")))
        return normalize_levels({"threshold": value, "opacity": layer.opacity()} for value in values[:8])
    lowest = record.get("selection_threshold")
    if lowest is None:
        lowest = layer.minimumValue(layer.fields().indexFromName("value"))
    return normalize_levels([max(float(lowest), float(record.get("block_threshold", lowest)))])


def level_title(levels, index, *, exact=False):
    low = format_display(levels[index]["threshold"], trailing=False)
    if exact:
        return low
    if index == len(levels) - 1:
        return f"≥ {low}"
    return f"{low} – {format_display(levels[index + 1]['threshold'], trailing=False)}"


def level_filter(levels, index, *, exact=False):
    """Expression that selects one class, used by the renderer and the exports."""
    limits = [level["threshold"] for level in levels]
    if exact:
        middle = [(a + b) / 2 for a, b in zip(limits[:-1], limits[1:])]
        low = middle[index - 1] if index else None
        high = middle[index] if index < len(middle) else None
    else:
        low, high = limits[index], limits[index + 1] if index + 1 < len(limits) else None
    terms = ([] if low is None else [f'"value" >= {low:.17g}']) + ([] if high is None else [f'"value" < {high:.17g}'])
    return " AND ".join(terms) or "TRUE"


def level_colors(values, levels, state, *, exact=False):
    """Return the RGBA of each value, with the opacity of its class from 0 to 1."""
    from qgis.PyQt.QtGui import QColor

    values = np.asarray(values, dtype=float)
    index = level_index(values, [level["threshold"] for level in levels], exact=exact)
    rgba = np.asarray(state.rgba(values), dtype=float).copy()
    for number, level in enumerate(levels):
        chosen = index == number
        if level["color"]:
            rgba[chosen, :3] = QColor(level["color"]).getRgb()[:3]
        rgba[chosen, 3] = level["opacity"]
    return rgba, index


def level_renderer(levels, state, *, exact=False, point_size=None, opacity=1.):
    """Build unlit native materials, so the colours match the legend."""
    from qgis._3d import (
        Qgs3DTypes, QgsPhongMaterialSettings, QgsPoint3DSymbol, QgsPolygon3DSymbol, QgsRuleBased3DRenderer,
    )
    from qgis.core import Qgis
    from qgis.PyQt.QtGui import QColor

    root = QgsRuleBased3DRenderer.Rule(None)

    def rule(color, alpha, expression, title):
        if point_size is None:
            symbol = QgsPolygon3DSymbol()
            # Front and back copies with culling draw each side once, so the
            # opacity is the one requested.
            symbol.setAddBackFaces(True)
            symbol.setCullingMode(Qgs3DTypes.CullingMode.Back)
            symbol.setAltitudeBinding(Qgis.AltitudeBinding.Vertex)
        else:
            symbol = QgsPoint3DSymbol()
            symbol.setShape(Qgis.Point3DShape.Cube)
            symbol.setShapeProperties({"size": point_size})
        symbol.setAltitudeClamping(Qgis.AltitudeClamping.Absolute)
        material = QgsPhongMaterialSettings()
        material.setAmbient(QColor(color))
        material.setDiffuse(QColor("#000000"))
        material.setSpecular(QColor("#000000"))
        material.setOpacity(alpha)
        symbol.setMaterialSettings(material)
        item = QgsRuleBased3DRenderer.Rule(symbol)
        item.setFilterExpression(expression)
        item.setDescription(title)
        root.appendChild(item)

    axis = np.geomspace if state.logarithmic else np.linspace
    edges = state.positions if state.discrete else axis(*state.limits, BINS + 1)
    middle = np.sqrt(edges[:-1] * edges[1:]) if state.logarithmic else (edges[:-1] + edges[1:]) / 2
    ramp = [QColor(*map(int, sample[:3])).name() for sample in state.rgba(middle)]
    for index, level in enumerate(levels):
        title, expression = level_title(levels, index, exact=exact), level_filter(levels, index, exact=exact)
        alpha = level["opacity"] * opacity
        if level["color"]:
            rule(level["color"], alpha, expression, title)
        elif exact:
            rule(QColor(*map(int, state.rgba(level["threshold"])[:3])).name(), alpha, expression, title)
        else:
            low = level["threshold"]
            high = levels[index + 1]["threshold"] if index + 1 < len(levels) else np.inf
            for number, color in enumerate(ramp):
                first, last = number == 0, number == len(ramp) - 1
                if (not first and edges[number] >= high) or (not last and edges[number + 1] <= low):
                    continue
                terms = [expression]
                if not first:
                    terms.append(f'"value" >= {edges[number]:.17g}')
                if not last:
                    terms.append(f'"value" < {edges[number + 1]:.17g}')
                rule(color, alpha, " AND ".join(terms), title)
    return QgsRuleBased3DRenderer(root)


def point_size(layer):
    """Read the cube size of a voxel layer from its native symbol."""
    from qgis._3d import QgsPoint3DSymbol
    from qgis.PyQt import sip

    from .inversion_scene import copy_vector_renderer

    symbol = sip.cast(copy_vector_renderer(layer).rootRule().children()[0].symbol(), QgsPoint3DSymbol)
    return float(symbol.shapeProperties().get("size", 10.))


def level_layer(source, levels, state):
    """Build a transient copy with the visible faces of each class."""
    from qgis.core import QgsFeature, QgsFillSymbol, QgsMarkerSymbol, QgsSingleSymbolRenderer, QgsVectorLayer

    from .inversion_scene import _replace_display_features
    from .scene_element_style import STYLE_KEY, styled_transfer

    part = source.customProperty("TerraWorkbench/scenePart")
    exact, points = part == "isosurfaces", part == "voxels"
    ramp = (source.customProperty(STYLE_KEY, {}) or {}).get("ramp")
    if ramp:
        state = styled_transfer(state, ramp)
    originals = [feature for feature in source.getFeatures()
                 if feature.hasGeometry() and isinstance(feature["value"], (int, float))]
    index = level_index([feature["value"] for feature in originals],
                        [level["threshold"] for level in levels], exact=exact)
    keep = index >= 0
    if part == "blocks" and len(originals):
        shapes = [np.array([(p.x(), p.y(), p.z()) for p in feature.geometry().vertices()]) for feature in originals]
        whole = np.array([len(shape) == 4 for shape in shapes]) & keep
        faces = np.flatnonzero(whole)
        if len(faces):
            solid = [level["opacity"] >= 1 for level in levels]
            keep[faces] = exposed_faces([shapes[i][:3] for i in faces], index[faces], solid)
    layer = QgsVectorLayer("PointZ" if points else "PolygonZ", source.name(), "memory")
    layer.setCrs(source.crs())
    for key in source.customPropertyKeys():
        layer.setCustomProperty(key, source.customProperty(key))
    layer.setCustomProperty("TerraWorkbench/transientDisplay", True)
    layer.setCustomProperty("skipMemoryLayersCheck", 1)
    layer.dataProvider().addAttributes(list(source.fields()))
    layer.updateFields()
    features = []
    for feature in (feature for feature, shown in zip(originals, keep) if shown):
        item = QgsFeature(layer.fields())
        item.setAttributes(feature.attributes())
        item.setGeometry(feature.geometry())
        features.append(item)
    opacity = source.customProperty("TerraWorkbench/integratedOpacity")
    renderer = level_renderer(levels, state, exact=exact, point_size=point_size(source) if points else None,
                              opacity=1. if opacity is None else float(opacity))
    renderer.setLayer(layer)
    layer.setRenderer3D(renderer)
    layer.setRenderer(QgsSingleSymbolRenderer(QgsMarkerSymbol.createSimple({}) if points else
                                              QgsFillSymbol.createSimple({"outline_style": "no"})))
    layer.setCustomProperty(LEVEL_KEY, [dict(level) for level in levels])
    _replace_display_features(layer, features)
    return layer


def level_parts(layer):
    """Split a level layer into (single-class copy, colour or "", opacity) for the portable exports."""
    levels = layer.customProperty(LEVEL_KEY)
    exact = layer.customProperty("TerraWorkbench/scenePart") == "isosurfaces"
    total = layer.customProperty("TerraWorkbench/integratedOpacity")
    for index, level in enumerate(levels):
        part = layer.clone()
        if not part.setSubsetString(level_filter(levels, index, exact=exact)):
            raise RuntimeError("Cannot select the cells of a threshold")
        if part.featureCount():
            yield (part, level["color"], level["opacity"] * (1. if total is None else float(total)),
                   level_title(levels, index, exact=exact))


__all__ = ["LEVEL_KEY", "LEVEL_PARTS", "current_levels", "default_levels", "level_colors", "level_layer",
           "level_parts", "level_title", "set_level_settings"]
