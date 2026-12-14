"""Native world-space cage labels and shared 3D scene colours."""

import numpy as np

from ..terraworkbench_core.inversion_cartography import cage_graduations, grid_north


CONTEXT_LINES = frozenset(("mesh_box", "mesh_ticks", "north_arrow", "cage_labels", "drape_contours"))
CAGE_PARTS = frozenset(("mesh_box", "mesh_ticks", "north_arrow", "cage_labels"))


def scene_palette(theme):
    if theme == "light":
        background, text, box, secondary = "#ffffff", "#162431", "#607283", "#415464"
    elif theme == "dark":
        background, text, box, secondary = "#182431", "#edf3f8", "#a7b6c8", "#aebfd0"
    else:
        raise ValueError("Unknown scene theme")
    return {
        "background": background, "text": text, "secondary": secondary,
        "mesh_box": box, "mesh_ticks": secondary, "north_arrow": text,
        "cage_labels": text, "terrain": "#a6b79a", "drape_contours": "#263939",
    }


def cage_label_lines(bounds, vertical_axis):
    """Flatten Arial glyph outlines into 3D linework for QGIS native renderers."""
    from qgis.PyQt.QtGui import QFont, QPainterPath
    from ..ui.i18n import translate

    font = QFont("Arial")
    font.setPixelSize(80)
    span = np.ptp(bounds, axis=0)
    height = .023 * min(span[:2])
    lines = []

    def glyphs(text, anchor, horizontal, vertical, scale):
        path = QPainterPath()
        path.addText(0, 0, font, text)
        rect = path.boundingRect()
        center = rect.center()
        step = scale / 60
        for polygon in path.toSubpathPolygons():
            xy = np.array([[p.x() - center.x(), center.y() - p.y()] for p in polygon])
            lines.append(anchor + step * (xy[:, :1] * horizontal + xy[:, 1:] * vertical))

    for axis, graduation in enumerate(cage_graduations(bounds, vertical_axis)):
        along = np.array(graduation.along)
        outward = np.array(graduation.outward)
        if axis < 2:
            # Baseline and glyph-up form a counterclockwise pair on the XY plane.
            glyph_up = np.cross([0, 0, 1], along)
            for value, mark in zip(graduation.values, graduation.marks):
                glyphs(f"{value:.{graduation.decimals}f}", mark[1] + outward * height,
                       along, glyph_up, height)
        else:
            for value, mark in zip(graduation.values, graduation.marks):
                label = f"{value:.{graduation.decimals}f}"
                glyphs(label, mark[1] + outward * height * (.33 * len(label) + .3),
                       outward, along, height)
            glyph_up = -outward
        anchor = graduation.title_anchor + (1.9 * height * outward if axis == 2 else 0.)
        glyphs(translate(graduation.name) + " (m)", anchor, along, glyph_up, height * 1.12)
    tip = grid_north(bounds)[0, 1]
    glyphs("N", tip + [0., 1.3 * height, 0.], np.array([1, 0, 0]), np.array([0, 1, 0]), 1.4 * height)
    return lines


def scene_frame(bounds, templates, *, pivot, exaggeration, vertical_axis):
    """Create independent frame geometry in display XYZ without modifying cached sources."""
    from types import SimpleNamespace
    from qgis.core import QgsFeature, QgsGeometry, QgsLineString, QgsPoint, QgsVectorLayer
    from ..terraworkbench_core.inversion_scene import mesh_box
    from .inversion_scene import copy_vector_renderer

    lines = {
        "mesh_box": mesh_box(SimpleNamespace(bounds=bounds)),
        "mesh_ticks": [mark for grad in cage_graduations(bounds, vertical_axis) for mark in grad.marks],
        "north_arrow": grid_north(bounds),
        "cage_labels": cage_label_lines(bounds, vertical_axis),
    }
    frame = {}
    for source in templates:
        part = source.customProperty("TerraWorkbench/scenePart")
        if part not in lines:
            continue
        layer = QgsVectorLayer("LineStringZ", source.name(), "memory")
        layer.setCrs(source.crs())
        features = []
        for points in lines[part]:
            feature = QgsFeature()
            displayed = [QgsPoint(float(x), float(y), float(pivot + (z-pivot)*exaggeration)) for x, y, z in points]
            feature.setGeometry(QgsGeometry(QgsLineString(displayed)))
            features.append(feature)
        layer.dataProvider().addFeatures(features)
        layer.updateExtents()
        layer.setCustomProperty("TerraWorkbench/scenePart", part)
        layer.setCustomProperty("TerraWorkbench/transientFrame", True)
        layer.setRenderer(source.renderer().clone())
        renderer = copy_vector_renderer(source)
        for rule in renderer.rootRule().children():
            rule.setFilterExpression("")
        renderer.setLayer(layer)
        layer.setRenderer3D(renderer)
        frame[part] = layer
    return frame


def apply_scene_theme(canvas, record, layers, theme):
    from .inversion_scene import copy_vector_renderer
    from qgis._3d import QgsLine3DSymbol, QgsSimpleLineMaterialSettings
    from qgis.PyQt import sip
    from qgis.PyQt.QtGui import QColor

    palette = scene_palette(theme)
    record["theme"] = theme
    canvas.mapSettings().setBackgroundColor(QColor(palette["background"]))
    for layer in layers:
        part = layer.customProperty("TerraWorkbench/scenePart")
        if part not in CAGE_PARTS:
            continue
        renderer = copy_vector_renderer(layer)
        for rule in renderer.rootRule().children():
            symbol = sip.cast(rule.symbol(), QgsLine3DSymbol)
            material = sip.cast(symbol.materialSettings(), QgsSimpleLineMaterialSettings)
            material.setAmbient(QColor(palette[part]))
        renderer.setLayer(layer)
        layer.setRenderer3D(renderer)
        layer.renderer().symbol().setColor(QColor(palette[part]))
        layer.triggerRepaint()
        layer.trigger3DUpdate()
