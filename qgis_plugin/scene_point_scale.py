"""Five native size classes, independent of the point colour rules."""

import json
from math import isfinite

import numpy as np
from qgis._3d import QgsPoint3DSymbol, QgsRuleBased3DRenderer
from qgis.core import QgsExpression
from qgis.PyQt import sip

from .inversion_scene import copy_vector_renderer


SIZE_FIELD = "_tw_size_class"
CLASS_COUNT = 5


def numeric_attribute(feature, name):
    value = feature[name] if name in feature.fields().names() else None
    if value is None and "source_attributes" in feature.fields().names():
        try:
            value = json.loads(str(feature["source_attributes"])).get(name)
        except (ValueError, AttributeError):
            return None
    return finite_number(value)


def finite_number(value):
    if isinstance(value, bool):
        return None
    try:
        value = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return value if isfinite(value) else None


def numeric_fields(layer):
    names = {field.name() for field in layer.fields() if field.isNumeric() and field.name() not in {"fid", "cell_id"}}
    if "source_attributes" in layer.fields().names():
        for feature in layer.getFeatures():
            try:
                values = json.loads(str(feature["source_attributes"]))
            except ValueError:
                continue
            if isinstance(values, dict):
                names.update(key for key, value in values.items() if finite_number(value) is not None)
    return sorted(names)


def size_classes(values, minimum, maximum):
    finite = [value for value in values if value is not None]
    if not finite:
        return None
    low, high = min(finite), max(finite)
    sizes = np.linspace(minimum, maximum, CLASS_COUNT).tolist() if low != high else [minimum]
    classes = [0 if value is None or low == high else min(int((value - low) / (high - low) * CLASS_COUNT),
                                                          CLASS_COUNT - 1) for value in values]
    return classes, low, high, sizes


def set_size_renderer(source, layer, settings, legend):
    field = QgsExpression.quotedColumnRef(SIZE_FIELD)
    renderer = copy_vector_renderer(source)
    root = QgsRuleBased3DRenderer.Rule(None)
    for color_rule in renderer.rootRule().children():
        color = color_rule.filterExpression() or "TRUE"
        for size_class, size in enumerate(legend[2]):
            # The rule owns the symbol while the SIP cast borrows it.
            rule = color_rule.clone()
            point = sip.cast(rule.symbol(), QgsPoint3DSymbol)
            point.setShapeProperties(dict(point.shapeProperties(), size=size))
            rule.setFilterExpression(f"({color}) AND {field} = {size_class}")
            root.appendChild(rule)
    scaled = QgsRuleBased3DRenderer(root)
    scaled.setTilingSettings(renderer.tilingSettings())
    scaled.setLayer(layer)
    layer.setRenderer3D(scaled)
    layer.setCustomProperty("TerraWorkbench/pointSizeLegend", [settings[0], *legend])
