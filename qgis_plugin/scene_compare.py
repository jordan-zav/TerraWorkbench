"""Compose two to four views with one camera and one colour scale."""

from dataclasses import dataclass, replace

import numpy as np

from ..terraworkbench_core.inversion_viewer import InversionModel, format_display
from ..terraworkbench_core.scene_levels import normalize_levels
from ..ui.i18n import text
from .integrated_scene_project import MODEL_PARTS
from .scene_levels import LEVEL_KEY, LEVEL_PARTS, level_layer

MAX_PANELS = 4
ENGINE_KEY = "Renderer"


@dataclass
class Panel:
    """One view: its caption and the (record, model, layers) entries it draws."""
    caption: str
    entries: list


def check_panels(count):
    if not 2 <= count <= MAX_PANELS:
        raise ValueError(text("A comparison needs two to four views.", "La comparación requiere de dos a cuatro vistas.",
                              "A comparação exige de duas a quatro vistas."))


def is_model(record):
    """Volumes and isosurfaces with a colour scale, but not plain meshes."""
    return (record.get("legend_constant") is None and not record.get("legend_categorical")
            and any(name in LEVEL_PARTS for name, _ in record["layers"]))


def scene_part(layer):
    return layer.customProperty("TerraWorkbench/scenePart")


def threshold_source(record, model, layer, threshold):
    """Return the stored cells or build the geometry that a threshold needs."""
    from qgis.core import QgsFeature, QgsVectorLayer

    from ..terraworkbench_core.inversion_scene import block_faces, isosurfaces, voxels
    from .inversion_scene import _cut_geometry, _replace_display_features, sync_clip_style

    part = scene_part(layer)
    rows, stored = [], part == "isosurfaces"
    if stored:
        rows = [([(p.x(), p.y(), p.z()) for p in feature.geometry().vertices()][:-1], feature["value"], -1)
                for feature in layer.getFeatures() if np.isclose(feature["value"], threshold, rtol=1e-6, atol=0.)]
        stored = bool(rows)
    else:
        lowest = record.get("selection_threshold")
        if lowest is not None and threshold >= lowest:
            return layer
    shown = f"{format_display(threshold, trailing=False)} {record['units']}"
    if not rows and not isinstance(model, InversionModel):
        raise ValueError(text("The stored geometry does not include the threshold {t}.",
                              "La geometría guardada no incluye el umbral {t}.",
                              "A geometria salva não inclui o limiar {t}.").format(t=shown))
    key, controls = record["property"], record.get("controls", {})
    if rows:
        pass
    elif part == "isosurfaces":
        rows = [(surface.vertices[face], surface.level, -1)
                for surface in isosurfaces(model, key, [threshold], resolution=controls.get("resolution"))
                for face in surface.faces]
    elif part == "blocks":
        rows = [(face, value, cell) for faces, value, cell in
                block_faces(model, key, threshold, limit=controls.get("limit", 20000)) for face in faces]
    else:
        cloud = voxels(model, key, threshold, stride=controls.get("stride", 1), limit=controls.get("limit", 20000))
        rows = [([point], value, cell) for point, value, cell in zip(cloud["points"], cloud["values"], cloud["indices"])]
    if not rows:
        raise ValueError(text("The model has no geometry at the threshold {t}.",
                              "El modelo no tiene geometría en el umbral {t}.",
                              "O modelo não tem geometria no limiar {t}.").format(t=shown))
    result = QgsVectorLayer("PointZ" if part == "voxels" else "PolygonZ", layer.name(), "memory")
    result.setCrs(layer.crs())
    for name in layer.customPropertyKeys():
        result.setCustomProperty(name, layer.customProperty(name))
    fields = [field for field in layer.fields() if field.name() in ("value", "cell_id")]
    result.dataProvider().addAttributes(fields)
    result.updateFields()
    pivot, scale = record["pivot"], record["exaggeration"]
    features = []
    for points, value, cell in rows:
        points = np.array(points, dtype=float)
        if not stored:
            points[:, 2] = pivot + (points[:, 2] - pivot) * scale
        feature = QgsFeature(result.fields())
        feature["value"], feature["cell_id"] = float(value), int(cell)
        feature.setGeometry(_cut_geometry(points, "voxels" if part == "voxels" else "section"))
        features.append(feature)
    result.setRenderer(layer.renderer().clone())
    sync_clip_style(layer, result)
    _replace_display_features(result, features)
    return result


def threshold_panels(entries, record, layer, thresholds, *, source=None, clip=None):
    """Repeat the scene with one threshold of an element in each view.

    layer is the displayed element that every view replaces, source the element
    before clipping and clip the function that applies the cuts of the scene.
    """
    from .inversion_scene import scene_color_state

    levels = normalize_levels(thresholds)
    check_panels(len(levels))
    panels = []
    for level in levels:
        threshold = level["threshold"]
        shown = []
        for entry, model, layers in entries:
            if entry is record:
                drawn = level_layer(threshold_source(entry, model, source or layer, threshold),
                                    normalize_levels([threshold]), scene_color_state(entry, model))
                drawn = drawn if clip is None else clip(drawn)
                layers = [drawn if item is layer else item for item in layers]
            shown.append((entry, model, layers))
        sign = "" if scene_part(layer) == "isosurfaces" else "≥ "
        units = "" if record["units"] in ("", "1") else f' {record["units"]}'
        panels.append(Panel(f"{sign}{format_display(threshold, trailing=False)}{units}", shown))
    return panels


def common_state(items):
    """Join the colour limits of several models with the same units."""
    from .inversion_scene import scene_color_state

    if len({record["units"] for record, _ in items}) > 1:
        raise ValueError(text("The models need the same units to share the colour scale.",
                              "Los modelos requieren las mismas unidades para compartir la escala de color.",
                              "Os modelos exigem as mesmas unidades para compartilhar a escala de cores."))
    states = [scene_color_state(record, model) for record, model in items]
    first = states[0]
    if any(state.discrete or state.logarithmic != first.logarithmic for state in states):
        raise ValueError(text("The models need continuous scales of the same type.",
                              "Los modelos requieren escalas continuas del mismo tipo.",
                              "Os modelos exigem escalas contínuas do mesmo tipo."))
    limits = min(state.limits[0] for state in states), max(state.limits[1] for state in states)
    return first if limits == tuple(first.limits) else first.with_limits(limits)


def recolored(layer, state):
    """Copy a model layer with the shared scale instead of its own colours."""
    from .inversion_scene import copy_vector_renderer, restyle_scene_layer
    from .scene_element_style import STYLE_KEY
    from .scene_levels import level_renderer, point_size

    clone = layer.clone()
    clone.setCustomProperty(STYLE_KEY, {})
    levels = layer.customProperty(LEVEL_KEY)
    if levels:
        levels = [dict(level, color="") for level in levels]
        opacity = layer.customProperty("TerraWorkbench/integratedOpacity")
        part = scene_part(layer)
        renderer = level_renderer(levels, state, exact=part == "isosurfaces",
                                  point_size=point_size(layer) if part == "voxels" else None,
                                  opacity=1. if opacity is None else float(opacity))
        clone.setCustomProperty(LEVEL_KEY, levels)
    else:
        renderer = copy_vector_renderer(layer)
    renderer.setLayer(clone)
    clone.setRenderer3D(renderer)
    if not levels:
        restyle_scene_layer(clone, state)
    return clone


def model_panels(entries, chosen, captions):
    """Show one model in each view and the shared context in all of them."""
    check_panels(len(chosen))
    state = common_state([(record, model) for record, model, _ in entries if any(record is item for item in chosen)])
    panels = []
    for current, caption in zip(chosen, captions):
        shown = []
        for record, model, layers in entries:
            keep = [layer for layer in layers if scene_part(layer) not in MODEL_PARTS or not is_model(record)]
            if record is current:
                own = [recolored(layer, state) for layer in layers if scene_part(layer) in MODEL_PARTS]
                if not own:
                    raise ValueError(text("The model {n} has no visible elements.",
                                          "El modelo {n} no tiene elementos visibles.",
                                          "O modelo {n} não tem elementos visíveis.").format(n=caption))
                keep = own + keep
                record = dict(record, color_state=replace(state, property=record["property"]))
            shown.append((record, model, keep))
        panels.append(Panel(caption, shown))
    return panels


def grid_shape(count, width, height):
    """Choose the columns that leave the largest views."""
    options = [(columns, -(-count // columns)) for columns in range(1, count + 1)]
    return max(options, key=lambda shape: min(width / shape[0] / 1.25, height / shape[1]))


def shared_bars(panels):
    from .inversion_scene_image import colorbars, context_legend, point_size_legends

    groups = {}
    for panel in panels:
        for record, model, layers in panel.entries:
            bars = list(colorbars(record, model, {scene_part(layer) for layer in layers}, layers=layers))
            for state, title in bars + list(point_size_legends(layers)):
                key = state if isinstance(state, str) else repr((state.limits, state.colors)) if state else title
                titles = groups.setdefault(key, (state, []))[1]
                if title not in titles:
                    titles.append(title)
    return sorted(((state, " / ".join(titles)) for state, titles in groups.values()), key=context_legend)


def render_comparison(panels, record, model, pose, origin, fov, *, size, title=None, background="white",
                      show_title=True, show_legends=True, text_scale=1., dpi=None, **options):
    """Draw every panel with the same camera and return the composed QImage."""
    from qgis.PyQt.QtCore import QPointF, QRectF, Qt
    from qgis.PyQt.QtGui import QColor, QFont, QPainter, QPen

    from ..ui.inversion_review import coordinate_frame_label
    from .inversion_cartography import scene_palette
    from .inversion_scene_image import blank_image, draw_legends, render_scene_image

    check_panels(len(panels))
    width, height = size
    scale = min(width / 1600, height / 1050) * text_scale
    palette = scene_palette(record.get("theme", "dark") if background == "theme" else "light")
    image = blank_image(width, height, background, palette, dpi)
    margin, gap, caption = 48 * scale, 26 * scale, 34 * scale
    bars = shared_bars(panels) if show_legends else []
    columns = max(1, min(3, len(bars), int((width - margin) / (margin + 230 * scale))))
    footer = (-(-len(bars) // columns) * 59 + 45) * scale if bars else 24 * scale
    top = 120 * scale if show_title else 20 * scale
    across, down = grid_shape(len(panels), width - 2 * margin, height - top - footer)
    cell_width = int((width - 2 * margin - (across - 1) * gap) / across)
    cell_height = int((height - top - footer - (down - 1) * gap) / down - caption)
    if min(cell_width, cell_height) < 200:
        raise ValueError(text("The views are too small. Enlarge the image or reduce the text size.",
                              "Las vistas quedan demasiado pequeñas. Se requiere ampliar la imagen o reducir el texto.",
                              "As vistas ficam pequenas demais. Amplie a imagem ou reduza o texto."))
    title = title or text("Comparison", "Comparación", "Comparação")
    metadata = (f'{text("Same camera and colour scale", "Misma cámara y escala de color", "Mesma câmera e escala de cores")}'
                f'   ·   {text("Vertical exaggeration", "Exageración vertical", "Exagero vertical")} '
                f'{record["exaggeration"]:g}×   ·   {text("CRS", "CRS", "SRC")} {coordinate_frame_label(model.crs)}'
                f'   ·   {text("Scale at view centre", "Escala al centro de la vista", "Escala no centro da vista")}')
    image.setText("Title", title)
    image.setText("Description", metadata)
    painter = QPainter(image)
    painter.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)

    def write(content, x, y, pixels, available, *, bold=False, color="text"):
        font = QFont("Arial")
        font.setPixelSize(max(1, round(pixels * scale)))
        font.setBold(bold)
        painter.setFont(font)
        painter.setPen(QColor(palette[color]))
        painter.drawText(QPointF(x, y), painter.fontMetrics().elidedText(
            content, Qt.TextElideMode.ElideRight, round(available)))

    try:
        if show_title:
            write(title, margin, 63 * scale, 34, width - 2 * margin, bold=True)
            write(metadata, margin, 94 * scale, 17, width - 2 * margin, color="secondary")
        painter.setPen(QPen(QColor(palette["mesh_box"]), scale))
        for y in ([112 * scale] if show_title else []) + ([height - footer + 6 * scale] if bars else []):
            painter.drawLine(QPointF(margin, y), QPointF(width - margin, y))
        for index, panel in enumerate(panels):
            row, column = divmod(index, across)
            x = round(margin + column * (cell_width + gap))
            y = round(top + row * (cell_height + caption + gap))
            layers = [layer for _, _, items in panel.entries for layer in items]
            view, _ = render_scene_image(
                record, model, layers, pose, origin, fov, size=(cell_width, cell_height), entries=panel.entries,
                background=background, show_title=False, show_legends=False, panel=True,
                text_scale=scale / min(cell_width / 1600, cell_height / 1050), **options)
            image.setText(ENGINE_KEY, view.text(ENGINE_KEY))
            write(f"{'abcd'[index]})  {panel.caption}", x, y + 24 * scale, 21, cell_width, bold=True)
            target = QRectF(x, y + caption, cell_width, cell_height)
            painter.drawImage(target.topLeft(), view)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor(palette["mesh_box"]), scale))
            painter.drawRect(target)
        draw_legends(painter, bars, palette, width, height - footer + 30 * scale, margin, columns, scale)
    finally:
        painter.end()
    return image
