"""Show the lines of a scene element as tubes with a radius in metres."""

import json
from dataclasses import asdict

import numpy as np

from ..terraworkbench_core.inversion_viewer import ColorState, default_color_limits, format_display
from ..terraworkbench_core.scene_tubes import clean_line, tube_faces, tube_sides
from .inversion_scene_image import NO_DATA_COLOR, TUBE_KEY
from .scene_point_scale import finite_number, numeric_attribute


HOLE_FIELDS = ("holeid", "hole_id", "bhid", "dhid", "hole", "borehole", "borehole_id", "drillhole", "drillhole_id",
               "sondaje", "pozo", "sondagem", "furo", "name", "nombre", "nome")
FIELD_COLORS = ("#43c8ff", "#7775ff", "#ef64bf", "#ffd166")
CLASSES = 32


def attributes(feature):
    names = feature.fields().names()
    if "source_attributes" in names:
        try:
            values = json.loads(str(feature["source_attributes"]))
        except ValueError:
            values = None
        if isinstance(values, dict):
            return values
    return {name: feature[name] for name in names}


def attribute_names(layer, limit=200):
    names = {}
    for index, feature in enumerate(layer.getFeatures()):
        if index == limit:
            break
        names.update(dict.fromkeys(attributes(feature)))
    return [name for name in names if name not in ("fid", "cell_id")]


def hole_field(names):
    """Propose the attribute that identifies a drillhole."""
    folded = {name.casefold(): name for name in names}
    return next((folded[key] for key in HOLE_FIELDS if key in folded), "")


def field_state(layer, field):
    """Colour scale of a numeric attribute, with the ramp of the context layers."""
    values = [numeric_attribute(feature, field) for feature in layer.getFeatures()]
    values = np.array([value for value in values if value is not None], dtype=float)
    if not len(values):
        raise ValueError(f"No numeric values: {field}")
    limits = default_color_limits("context", values)
    return ColorState("context", limits, "custom",
                      stops=tuple(zip(np.linspace(*limits, len(FIELD_COLORS)), FIELD_COLORS)))


def tube_settings(record, part):
    return record.get("tubes", {}).get(part)


def set_tube_settings(record, part, layer, settings):
    """Store the tube options and the colour scale; None or radius 0 restores the lines."""
    name, field, geometry, state = record["context"][part]
    if geometry != "line":
        raise ValueError("Tubes need a line element")
    previous = record.setdefault("tubes", {}).pop(part, None)
    if previous:
        name, field, geometry, saved = previous["base"]
        state = ColorState(**saved)
    record["context"][part] = (name, field, geometry, state)
    if not settings or not settings.get("radius"):
        return
    base = [name, field, geometry, asdict(state)]
    color_field = settings.get("field", "")
    if color_field:
        record["context"][part] = (name, color_field, geometry, field_state(layer, color_field))
    record["tubes"][part] = {"radius": float(settings["radius"]), "field": color_field,
                             "label": settings.get("label", ""), "base": base}


def phong(color, opacity):
    from qgis._3d import QgsPhongMaterialSettings
    from qgis.PyQt.QtGui import QColor

    red, green, blue = QColor(color).getRgbF()[:3]
    material = QgsPhongMaterialSettings()
    material.setAmbient(QColor.fromRgbF(.68 * red, .68 * green, .68 * blue))
    material.setDiffuse(QColor.fromRgbF(.45 * red, .45 * green, .45 * blue))
    material.setSpecular(QColor("#2a2a2a"))
    material.setShininess(30.)
    material.setOpacity(opacity)
    return material


def tube_renderer(state, opacity, color=None):
    from qgis._3d import QgsPolygon3DSymbol, QgsRuleBased3DRenderer
    from qgis.core import Qgis
    from qgis.PyQt.QtGui import QColor

    root = QgsRuleBased3DRenderer.Rule(None)

    def rule(shade, expression, description=""):
        symbol = QgsPolygon3DSymbol()
        symbol.setAddBackFaces(True)
        symbol.setAltitudeBinding(Qgis.AltitudeBinding.Vertex)
        symbol.setAltitudeClamping(Qgis.AltitudeClamping.Absolute)
        symbol.setMaterialSettings(phong(shade, opacity))
        item = QgsRuleBased3DRenderer.Rule(symbol)
        item.setFilterExpression(expression)
        item.setDescription(description)
        root.appendChild(item)

    if color:
        rule(color, "")
    else:
        edges = np.linspace(*state.limits, CLASSES + 1)
        for index, sample in enumerate(state.rgba((edges[:-1] + edges[1:]) / 2)):
            low = "" if index == 0 else f' AND "value" >= {edges[index]:.17g}'
            high = "" if index == CLASSES - 1 else f' AND "value" < {edges[index + 1]:.17g}'
            rule(QColor(*map(int, sample[:3])), f'"value" IS NOT NULL{low}{high}', format_display(edges[index]))
        rule(NO_DATA_COLOR, '"value" IS NULL')
    return QgsRuleBased3DRenderer(root)


def tube_layer(source, settings, state, *, limit):
    """Build a transient polygon copy; the stored lines and values are untouched.

    settings: radius in metres, field for the colour ("" keeps the loaded value)
    and label with the attribute that names each hole. Returns None when even the
    simplest section would exceed the face limit of the scene.
    """
    from qgis.core import QgsFeature, QgsFillSymbol, QgsSingleSymbolRenderer, QgsVectorLayer

    from .inversion_scene import _cut_geometry, _replace_display_features
    from .scene_element_style import STYLE_KEY, styled_transfer

    lines = []
    for feature in source.getFeatures():
        for part in feature.geometry().constParts():
            points = clean_line([(p.x(), p.y(), p.z()) for p in part.vertices()])
            if len(points) > 1:
                lines.append((feature, points))
    sides = tube_sides(sum(len(points) - 1 for _, points in lines), len(lines), limit)
    if sides is None:
        return None
    layer = QgsVectorLayer("PolygonZ", source.name(), "memory")
    layer.setCrs(source.crs())
    for key in source.customPropertyKeys():
        layer.setCustomProperty(key, source.customProperty(key))
    layer.setCustomProperty("TerraWorkbench/transientDisplay", True)
    layer.setCustomProperty("skipMemoryLayersCheck", 1)
    layer.dataProvider().addAttributes(list(source.fields()))
    layer.updateFields()
    value_index = layer.fields().indexFromName("value")
    features, tops = [], {}
    for feature, points in lines:
        row = feature.attributes()
        if settings.get("field"):
            row[value_index] = numeric_attribute(feature, settings["field"])
        elif state is not None and finite_number(row[value_index]) is None:
            row[value_index] = None
        for face in tube_faces(points, settings["radius"], sides):
            item = QgsFeature(layer.fields())
            item.setAttributes(row)
            item.setGeometry(_cut_geometry(face, "section"))
            features.append(item)
        if settings.get("label"):
            name = attributes(feature).get(settings["label"])
            top = points[points[:, 2].argmax()]
            if name not in (None, "") and (name not in tops or top[2] > tops[name][2]):
                tops[name] = top
    style = source.customProperty(STYLE_KEY, {}) or {}
    if style.get("ramp"):
        state = styled_transfer(state, style["ramp"])
    opacity = source.customProperty("TerraWorkbench/integratedOpacity")
    renderer = tube_renderer(state, state.opacity if opacity is None else float(opacity), style.get("color"))
    renderer.setLayer(layer)
    layer.setRenderer3D(renderer)
    layer.setRenderer(QgsSingleSymbolRenderer(QgsFillSymbol.createSimple({"outline_style": "no"})))
    layer.setCustomProperty(TUBE_KEY, {
        "radius": float(settings["radius"]), "sides": sides,
        "labels": [[str(name), *map(float, top)] for name, top in tops.items()],
    })
    _replace_display_features(layer, features)
    return layer
