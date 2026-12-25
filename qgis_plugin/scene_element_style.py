"""Apply per-element style to native scene materials and preview metadata."""

import numpy as np
from qgis.core import Qgis, QgsExpression, QgsPalLayerSettings, QgsVectorLayerSimpleLabeling
from qgis.PyQt import sip
from qgis.PyQt.QtGui import QColor

from ..terraworkbench_core.inversion_viewer import ColorState
from .inversion_scene import copy_vector_renderer, scene_color_state


STYLE_KEY = "TerraWorkbench/elementStyle"


def element_transfer(record, model, part):
    context = record.get("context", {}).get(part)
    return context[3] if context else record.get("drape_state") if part == "drape" else scene_color_state(record, model)


def styled_transfer(state, ramp):
    return ColorState.from_values(state.property, state.limits, limits=state.limits, ramp=ramp,
                                  opacity=state.opacity, logarithmic=state.logarithmic)


def set_element_style(layer, options, record, model):
    from qgis._3d import (
        QgsLine3DSymbol, QgsPhongMaterialSettings, QgsPoint3DSymbol, QgsPolygon3DSymbol, QgsRuleBased3DRenderer,
        QgsSimpleLineMaterialSettings, QgsVectorLayer3DRenderer,
    )

    renderer = copy_vector_renderer(layer)
    symbol_type = {Qgis.GeometryType.Point: QgsPoint3DSymbol, Qgis.GeometryType.Line: QgsLine3DSymbol,
                   Qgis.GeometryType.Polygon: QgsPolygon3DSymbol}.get(layer.geometryType())
    if symbol_type is None:
        return
    if isinstance(renderer, QgsRuleBased3DRenderer):
        symbols = [sip.cast(rule.symbol(), symbol_type) for rule in renderer.rootRule().descendants()
                   if rule.symbol() is not None]
    elif isinstance(renderer, QgsVectorLayer3DRenderer):
        symbols = [sip.cast(renderer.symbol(), symbol_type)]
    else:
        return
    part = layer.customProperty("TerraWorkbench/scenePart")
    color = options.get("color")
    ramp = options.get("ramp")
    if ramp and symbols:
        state = styled_transfer(element_transfer(record, model, part), ramp)
        axis = np.geomspace if state.logarithmic else np.linspace
        edges = axis(*state.limits, len(symbols)+1)
        values = sorted(layer.uniqueValues(layer.fields().indexFromName("value"))) if part == "isosurfaces" else []
        colors = [QColor(*map(int, sample[:3]))
                  for sample in state.rgba(np.asarray(values or (edges[:-1] + edges[1:]) / 2))]
    else:
        colors = [QColor(color) if color else None] * len(symbols)
    for symbol, shade in zip(symbols, colors):
        material = symbol.materialSettings()
        if shade is not None and material.type() in ("phong", "simpleline"):
            material = sip.cast(material, QgsPhongMaterialSettings if material.type() == "phong"
                                else QgsSimpleLineMaterialSettings)
            shade.setAlphaF(material.ambient().alphaF())
            material.setAmbient(shade)
            if material.type() == "phong":
                material.setDiffuse(QColor("#000000"))
                material.setSpecular(QColor("#000000"))
        size = options.get("size")
        if size is not None and isinstance(symbol, QgsPoint3DSymbol):
            properties = symbol.shapeProperties()
            properties.update(size=size, radius=size / 2)
            symbol.setShapeProperties(properties)
        elif size is not None and isinstance(symbol, QgsLine3DSymbol):
            symbol.setWidth(size)
    renderer.setLayer(layer)
    layer.setRenderer3D(renderer)
    if "labels" in options:
        if options["labels"] and layer.labeling() is None:
            settings = QgsPalLayerSettings()
            fields = {field.name().casefold(): field.name() for field in layer.fields()}
            name = next((fields[key] for key in ("name", "nombre", "nome", "label", "value") if key in fields), None)
            attribute = record.get("label_attribute")
            if attribute:
                key = QgsExpression.quotedString(attribute)
                settings.fieldName = f'map_get(json_to_map("source_attributes"), {key})'
            else:
                settings.fieldName = name or QgsExpression.quotedString(layer.name())
            settings.isExpression = bool(attribute) or name is None
            layer.setLabeling(QgsVectorLayerSimpleLabeling(settings))
        layer.setLabelsEnabled(options["labels"])
    layer.setCustomProperty(STYLE_KEY, options)
    layer.trigger3DUpdate()
