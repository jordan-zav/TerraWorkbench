"""Portable publication rendering using displayed QGIS geometry and camera pose."""

import json
from pathlib import Path

import numpy as np
from qgis.PyQt.QtCore import QBuffer, QIODevice, QPointF, QRectF, Qt
from qgis.PyQt.QtGui import QBrush, QColor, QFont, QImage, QPainter, QPainterPath, QPen, QPolygonF, QTransform

from ..terraworkbench_core.inversion_cartography import cage_graduations, grid_north
from ..terraworkbench_core.scene_interpretation import scale_distance
from ..terraworkbench_core.inversion_viewer import display_ticks, format_display
from ..terraworkbench_core.scene_raster_style import texture_uv
from ..ui.i18n import inversion_property_label, text, translate
from .inversion_cartography import CAGE_PARTS, CONTEXT_LINES, scene_palette


NO_DATA_COLOR = "#8b929a"
TUBE_KEY = "TerraWorkbench/tubes"


MODEL_PARTS = frozenset(("isosurfaces", "voxels", "vectors", "section", "blocks"))


def camera_projection(pose, origin, view, fov, *, orthographic=False, map_target=None):
    """Build the QGIS local Cartesian camera projection in export-panel pixels."""
    pitch, heading = np.deg2rad([pose.pitchAngle(), pose.headingAngle()])
    sin_p, cos_p = np.sin(pitch), np.cos(pitch)
    sin_h, cos_h = np.sin(heading), np.cos(heading)
    right = [cos_h, sin_h, 0.]
    up = [-sin_h * cos_p, cos_h * cos_p, sin_p]
    back = [sin_h * sin_p, -cos_h * sin_p, cos_p]
    distance = pose.distanceFromCenterPoint()
    if map_target is None:
        center = pose.centerPoint()
        target = np.array([origin.x() + center.x(), origin.y() + center.y(), origin.z() + center.z()])
    else:
        target = np.array([map_target.x(), map_target.y(), map_target.z()])
    frame = np.array([right, up, back]).T
    focal = (view.height() / 2) / np.tan(np.deg2rad(fov / 2))

    def project(xyz):
        points = (np.asarray(xyz) - target) @ frame
        depth = distance - points[..., 2]
        scale = view.width() / (2 * distance) if orthographic else focal / np.maximum(depth, distance * 1e-6)
        x = view.center().x() + points[..., 0] * scale
        y = view.center().y() - points[..., 1] * scale
        return np.stack([x, y], axis=-1), depth

    def ray(xy):
        offset = np.asarray(xy) - [view.center().x(), view.center().y()]
        offset[1] *= -1
        eye = target + distance * frame[:, 2]
        if orthographic:
            return eye + frame[:, :2] @ offset * (2 * distance / view.width()), -frame[:, 2]
        return eye, frame @ np.r_[offset / focal, -1.]

    project.ray = ray
    project.orthographic = orthographic
    project.target_scale = view.width() / (2 * distance) if orthographic else focal / distance
    project.view = view
    return project


def line_pieces(points, step):
    """Split a polyline into straight pieces no longer than step."""
    for start, end in zip(points[:-1], points[1:]):
        count = max(1, int(np.ceil(np.linalg.norm(end - start) / step)))
        nodes = start + (end - start) * np.linspace(0, 1, count + 1)[:, None]
        yield from np.stack((nodes[:-1], nodes[1:]), axis=1)


def quad_pieces(ring, step):
    """Split a tube side along the tube; its second and fourth edges run lengthwise."""
    count = max(1, int(np.ceil(np.linalg.norm(ring[3] - ring[0]) / step)))
    fraction = np.linspace(0, 1, count + 1)[:, None]
    first, second = ring[0] + (ring[3] - ring[0]) * fraction, ring[1] + (ring[2] - ring[1]) * fraction
    for i in range(count):
        yield np.array([first[i], second[i], second[i + 1], first[i + 1]])


def scene_items(layers, record, model, palette, project):
    from .inversion_scene import scene_color_state
    from .scene_element_style import STYLE_KEY, styled_transfer
    from .scene_levels import LEVEL_KEY, level_colors

    state = scene_color_state(record, model)
    items = []
    contexts = record.get("context", {})
    step = float(np.linalg.norm(np.ptp(model.bounds, axis=0))) / 150
    for layer in layers:
        part = layer.customProperty("TerraWorkbench/scenePart")
        context = contexts.get(part)
        if not context and (part not in MODEL_PARTS | CONTEXT_LINES | {"terrain", "drape"} or part == "cage_labels"):
            continue
        shape = f"context_{context[2]}" if context else part
        tubes = layer.customProperty(TUBE_KEY)
        if tubes:
            shape = "tube"
        style = layer.customProperty(STYLE_KEY, {})
        levels = layer.customProperty(LEVEL_KEY)
        features = list(layer.getFeatures())
        values = [feature["value"] for feature in features] if part not in palette else []
        if context:
            transfer = context[3]
            missing = [not isinstance(value, (int, float)) for value in values]
            values = [transfer.limits[0] if empty else value for value, empty in zip(values, missing)]
        else:
            transfer = record["drape_state"] if part == "drape" else state
        ramp = style.get("ramp")
        texture = QImage()
        if context and record.get("map_texture") and not ramp and not style.get("color"):
            texture = QImage(str(Path(record["path"]).with_suffix(".png")))
        if ramp:
            transfer = styled_transfer(transfer, ramp)
            values = [feature["value"] if isinstance(feature["value"], (int, float))
                      else transfer.limits[0] for feature in features]
        colors = transfer.rgba(np.asarray(values, dtype=float)) if part not in palette or ramp else [None] * len(features)
        if levels:
            colors, _ = level_colors(values, levels, transfer, exact=part == "isosurfaces")
        for index, (feature, rgba) in enumerate(zip(features, colors)):
            points = np.array([[p.x(), p.y(), p.z()] for p in feature.geometry().vertices()])
            if not len(points):
                continue
            xy, depth = project(points)
            if np.any(depth <= 0):
                continue
            color = QColor(palette[part]) if rgba is None else QColor(*map(int, rgba))
            if context and record.get("map_palette") and not ramp and isinstance(feature["value"], (int, float)):
                color = QColor(record["map_palette"][str(int(feature["value"]))])
            if levels:
                color.setAlphaF(float(rgba[3]))
            elif custom_color := style.get("color"):
                alpha = color.alphaF()
                color = QColor(custom_color)
                color.setAlphaF(alpha)
            elif tubes and missing[index]:
                color = QColor(NO_DATA_COLOR)
            if part == "terrain":
                color.setAlphaF(record.get("terrain_opacity", .45))
            opacity = layer.customProperty("TerraWorkbench/integratedOpacity")
            if opacity is not None:
                color.setAlphaF(float(opacity) * (color.alphaF() if levels else 1.))
            if part in ("isosurfaces", "blocks") or tubes:
                normal = np.cross(points[1] - points[0], points[2] - points[0])
                norm = np.linalg.norm(normal)
                if norm:
                    shade = abs(float(normal @ np.array([-.36, -.48, .8])) / norm)
                    color = color.darker(round(150 - 50 * shade if tubes else 118 - 18 * shade))
            radius = None
            sizes = layer.customProperty("TerraWorkbench/pointSizeLegend")
            if sizes:
                metres = sizes[-1][int(feature["_tw_size_class"])]
                shifted, _ = project(points + [metres / 2, 0., 0.])
                radius = float(np.linalg.norm(shifted[0] - xy[0]))
            if size := style.get("size"):
                if shape in ("context_point", "voxels"):
                    shifted, _ = project(points + [size / 2, 0., 0.])
                    radius = float(np.linalg.norm(shifted[0] - xy[0]))
                else:
                    radius = size
            order_depth = float(depth.mean())
            if context and record.get("map_terrain_anchor"):
                anchor = np.array(json.loads(feature["source_attributes"])["terrain_anchor"])
                lift = record["map_placement"]["terrain"].get("display_lift", 0.)
                pivot = record["pivot"]
                anchor[2] = pivot + (anchor[2] + lift - pivot) * record["exaggeration"]
                _, terrain_depth = project(anchor[None, :])
                order_depth = float(terrain_depth[0]) - .00001
            if not texture.isNull():
                uv = texture_uv(points[:, :2], record["map_texture"]["extent"])
                source_pixels = uv * [texture.width(), texture.height()]
                for corner in range(1, len(xy) - 2):
                    ids = [0, corner, corner + 1]
                    items.append((order_depth, "texture", xy[ids], color, (texture, source_pixels[ids])))
            elif shape in ("context_line", "vectors") or tubes and len(points) == 5:
                # One mean depth cannot place a long line in front of one body and
                # behind another, so each short piece gets its own.
                for piece in line_pieces(points, step) if not tubes else quad_pieces(points, step):
                    piece_xy, piece_depth = project(piece)
                    items.append((float(piece_depth.mean()), shape, piece_xy, color, radius))
            else:
                items.append((order_depth, shape, xy, color, radius))
    return items


def draw_scene_items(painter, items, palette, scale):
    # Painter ordering approximates depth for translucent/intersecting surfaces.
    for _, part, xy, color, radius in sorted(items, key=lambda item: -item[0]):
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, part in CONTEXT_LINES or part in
                              ("vectors", "voxels", "context_point", "context_line", "tube"))
        polygon = QPolygonF([QPointF(float(x), float(y)) for x, y in xy])
        if part == "texture":
            image, uv = radius
            local = uv[1:] - uv[0]
            if abs(np.linalg.det(local)) < 1.e-12:
                continue
            axes = np.linalg.solve(local, xy[1:] - xy[0])
            offset = xy[0] - uv[0] @ axes
            painter.save()
            clip = QPainterPath()
            clip.addPolygon(polygon)
            painter.setClipPath(clip, Qt.ClipOperation.IntersectClip)
            painter.setOpacity(color.alphaF())
            painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            painter.setWorldTransform(QTransform(*axes.ravel(), *offset), True)
            painter.drawImage(QPointF(), image)
            painter.restore()
        elif part == "voxels":
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(color))
            radius = 2.6 * scale if radius is None else max(scale, radius)
            painter.drawRect(QRectF(polygon[0].x() - radius, polygon[0].y() - radius, 2 * radius, 2 * radius))
        elif part == "context_point":
            radius = 5 * scale if radius is None else max(scale, radius)
            painter.setPen(QPen(QColor(palette["background"]), 1.0 * scale))
            painter.setBrush(QBrush(color))
            painter.drawEllipse(polygon[0], radius, radius)
        elif part in CONTEXT_LINES or part in ("vectors", "context_line"):
            width = 3.0 if part == "context_line" else 2.0 if part == "north_arrow" else 1.1
            painter.setPen(QPen(color, (width if radius is None else radius) * scale))
            painter.drawPolyline(polygon)
        else:
            painter.setPen(QPen(color, .7 * scale) if part == "tube" and color.alpha() == 255 else Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(color))
            painter.drawPolygon(polygon)


def draw_text_box(painter, rect, label, palette, *, transparent=False, alpha=255):
    """Keep labels readable over the scene; a transparent image gets a halo instead of a box."""
    background = QColor(palette["background"])
    if transparent:
        metrics = painter.fontMetrics()
        path = QPainterPath()
        path.addText(rect.center().x() - metrics.horizontalAdvance(label) / 2,
                     rect.center().y() + (metrics.ascent() - metrics.descent()) / 2, painter.font(), label)
        painter.setPen(QPen(background, max(2., metrics.height() * .2), Qt.PenStyle.SolidLine,
                            Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(path)
        painter.fillPath(path, QColor(palette["text"]))
        return
    background.setAlpha(alpha)
    painter.fillRect(rect, background)
    painter.setPen(QColor(palette["text"]))
    painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, label)


def draw_element_labels(painter, layers, palette, project, view, scale, *, transparent=False, taken=()):
    from qgis.core import QgsExpression, QgsExpressionContext, QgsExpressionContextUtils

    from .scene_element_style import STYLE_KEY

    font = QFont("Arial")
    font.setPixelSize(round(13 * scale))
    painter.setFont(font)
    metrics = painter.fontMetrics()
    occupied = list(taken)

    def place(point, value):
        xy, depth = project(np.asarray(point, dtype=float)[None, :])
        x, y = xy[0]
        label = metrics.elidedText(str(value), Qt.TextElideMode.ElideRight, int(270 * scale))
        width, height = metrics.horizontalAdvance(label) + 8*scale, metrics.height() + 3*scale
        if depth[0] <= 0:
            return
        # Close places first. The farther ones need a line back to the point.
        near = (y - metrics.height(), y + 4*scale)
        far = [y + sign * step * (height + 3*scale) for step in (2, 3, 4) for sign in (1, -1)]
        for top in (*near, *far):
            for left in (x + 7*scale, x - 7*scale - width):
                box = QRectF(left, top, width, height)
                if not view.contains(box) or any(box.intersects(rect) for rect in occupied):
                    continue
                occupied.append(box)
                if top in far:
                    painter.setPen(QPen(QColor(palette["secondary"]), scale))
                    painter.drawLine(QPointF(x, y), QPointF(left if left > x else left + width,
                                                            top if top > y else top + height))
                draw_text_box(painter, box, label, palette, transparent=transparent)
                return

    # Measured labels take the free places before the names of the drillholes.
    for layer in layers:
        if not layer.customProperty(STYLE_KEY, {}).get("labels") or not layer.labelsEnabled():
            continue
        settings = layer.labeling().settings()
        context = QgsExpressionContext()
        context.appendScopes(QgsExpressionContextUtils.globalProjectLayerScopes(layer))
        expression = QgsExpression(settings.fieldName if settings.isExpression
                                   else QgsExpression.quotedColumnRef(settings.fieldName))
        for feature in layer.getFeatures():
            if len(occupied) - len(taken) >= 40:
                break
            if not feature.hasGeometry():
                continue
            context.setFeature(feature)
            value = expression.evaluate(context)
            if value is None or expression.hasEvalError():
                continue
            points = np.array([(p.x(), p.y(), p.z()) for p in feature.geometry().vertices()])
            if not len(points):
                continue
            place(points[len(points)//2], value)
    for layer in layers:
        for name, *top in (layer.customProperty(TUBE_KEY) or {}).get("labels", ()):
            place(top, name)


def draw_cage_text(painter, model, record, palette, project, view, scale, *, show_north=True, show_axes=True,
                   transparent=False):
    """Write the axes and the north, and return the space they take."""
    bounds = model.bounds
    pivot, exaggeration = record["pivot"], record["exaggeration"]
    occupied = []

    def label(text, at, direction=None, *, bold=False):
        world = np.array([at] if direction is None else [at, at + direction], dtype=float)
        world[:, 2] = pivot + (world[:, 2] - pivot) * exaggeration
        xy, depth = project(world)
        if depth[0] <= 0:
            return
        font = QFont("Arial")
        font.setPixelSize(round((18 if bold else 14) * scale))
        font.setBold(bold)
        painter.setFont(font)
        metrics = painter.fontMetrics()
        x, y = xy[0]
        if len(world) > 1:
            offset = xy[1] - xy[0]
            length = np.linalg.norm(offset)
            if length:
                # Anchor at the label edge, so long eastings do not cover ticks.
                ux, uy = offset / length
                x += ux * (metrics.horizontalAdvance(text) / 2 + 7 * scale)
                y += uy * (metrics.height() / 2 + 5 * scale)
        width = metrics.horizontalAdvance(text) + 8 * scale
        height = metrics.height() + 3 * scale
        rect = QRectF(x - width / 2, y - height / 2, width, height)
        if not view.contains(rect) or any(rect.intersects(other) for other in occupied):
            return
        occupied.append(rect)
        draw_text_box(painter, rect, text, palette, transparent=transparent, alpha=222)

    if show_north:
        north = grid_north(bounds)
        label("N", north[0, 1], np.array([0., 1., 0.]), bold=True)
    if not show_axes:
        return occupied
    axes = tuple(cage_graduations(bounds, record.get("vertical_axis", "elevation")))
    min_span = min(np.ptp(bounds, axis=0)[:2])
    vertical = axes[2]
    low, high = bounds
    xy_corners = np.array([[x, y] for x in (low[0], high[0]) for y in (low[1], high[1])])
    mids = np.column_stack((xy_corners, np.full(4, pivot + (bounds[:, 2].mean() - pivot) * exaggeration)))
    pixel, depths = project(mids)
    extremes = (int(pixel[:, 0].argmin()), int(pixel[:, 0].argmax()))
    left = extremes[0]
    choices = sorted(extremes, key=lambda index: pixel[index, 0] - view.left() if index == left
                     else view.right() - pixel[index, 0], reverse=True)
    count_before_z = len(occupied)
    for index in choices:
        if depths[index] <= 0:
            continue
        corner = xy_corners[index]
        direction = np.r_[corner - bounds[:, :2].mean(axis=0), 0.]
        direction /= max(1., np.linalg.norm(direction))
        for value, mark in zip(vertical.values, vertical.marks):
            label(f"{value:.{vertical.decimals}f}", np.r_[corner, mark[1, 2]], direction)
        label(translate(vertical.name) + " (m)", np.r_[corner, vertical.title_anchor[2]] + direction * (.12 * min_span),
              direction, bold=True)
        if len(occupied) > count_before_z:
            break
    tick = .018 * min_span
    z_low_display = pivot + (low[2] - pivot) * exaggeration

    def front_edge(candidates):
        best = candidates[0]
        best_y = -float("inf")
        for coord, outward in candidates:
            xy, d = project(np.array([[coord[0], coord[1], z_low_display]], dtype=float))
            if d[0] > 0 and xy[0, 1] > best_y:
                best_y = xy[0, 1]
                best = (coord, outward)
        return best

    easting_mid, easting_out = front_edge([
        (((low[0] + high[0]) / 2, low[1]), np.array([0., -1., 0.])),
        (((low[0] + high[0]) / 2, high[1]), np.array([0., 1., 0.])),
    ])
    northing_mid, northing_out = front_edge([
        ((low[0], (low[1] + high[1]) / 2), np.array([-1., 0., 0.])),
        ((high[0], (low[1] + high[1]) / 2), np.array([1., 0., 0.])),
    ])
    edge_specs = (
        (axes[0], easting_mid[1], easting_out, lambda v, y_e=easting_mid[1]: np.array([v, y_e, low[2]]),
         np.array([easting_mid[0], easting_mid[1], low[2]])),
        (axes[1], northing_mid[0], northing_out, lambda v, x_e=northing_mid[0]: np.array([x_e, v, low[2]]),
         np.array([northing_mid[0], northing_mid[1], low[2]])),
    )
    for axis, _, outward, point_at, center in edge_specs:
        for value in axis.values:
            label(f"{value:.{axis.decimals}f}", point_at(value) + outward * tick, outward)
        label(translate(axis.name) + " (m)", center + outward * (4.6 * tick + .075 * min_span),
              outward, bold=True)
    return occupied


def draw_colorbar(painter, state, label, palette, x, y, width, scale, *, caption_width=None):
    text_width = width if caption_width is None else caption_width
    if state is None or isinstance(state, str):
        if state:
            painter.fillRect(QRectF(x, y - 9 * scale, 14 * scale, 14 * scale), QColor(state))
            x += 22 * scale
            text_width -= 22 * scale
        painter.setPen(QColor(palette["text"]))
        painter.drawText(QRectF(x, y - 14 * scale, text_width, 20 * scale), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                         painter.fontMetrics().elidedText(label, Qt.TextElideMode.ElideRight, round(text_width)))
        return
    low, high = state.limits
    samples = (np.geomspace if state.logarithmic else np.linspace)(low, high, 256)
    strip = QImage(256, 1, QImage.Format.Format_RGB32)
    for index, rgba in enumerate(state.rgba(samples)):
        strip.setPixelColor(index, 0, QColor(*map(int, rgba[:3])))
    painter.drawImage(QRectF(x, y + 8 * scale, width, 10 * scale), strip)
    painter.setPen(QColor(palette["text"]))
    caption = painter.fontMetrics().elidedText(label, Qt.TextElideMode.ElideRight, round(text_width))
    painter.drawText(QRectF(x, y - 14 * scale, text_width, 20 * scale), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, caption)
    for _, left, label_width, tick in layout_legend_ticks(
        low, high, painter.fontMetrics(), x, width, logarithmic=state.logarithmic, gap=4 * scale,
    ):
        painter.drawText(QRectF(left, y + 21 * scale, label_width, 20 * scale), Qt.AlignmentFlag.AlignCenter, tick)


def legend_ticks(low, high, *, logarithmic=False):
    """Keep endpoints clear and use the same number format for every label."""
    candidates = [low, high]
    if not logarithmic:
        # Labels at the ends may be shifted inward to stay inside the legend.
        clearance = .14 * (high - low)
        candidates.extend(value for value in display_ticks(low, high, 5, match_count=False)
                          if min(value - low, high - value) >= clearance)
    labels = {}
    zero_tolerance = np.finfo(float).eps * max(abs(low), abs(high)) if not logarithmic else 0.
    for value in candidates:
        if abs(value) <= zero_tolerance:
            label = "0"
        elif abs(value) >= 1000:
            places = max(0, min(4, 2 - int(np.floor(np.log10(high - low)))))
            label = f"{value:,.{places}f}".replace(",", "\u202f")
            if places:
                label = label.rstrip("0").rstrip(".")
        else:
            label = format_display(value, trailing=False)
        labels.setdefault(label, value)
    return sorted((value, label) for label, value in labels.items())


def layout_legend_ticks(low, high, metrics, x, width, *, logarithmic=False, margin=0, gap=6):
    """Position labels within the available width, giving endpoints priority."""
    ticks = legend_ticks(low, high, logarithmic=logarithmic)
    occupied = []
    for value, label in sorted(ticks, key=lambda item: item[0] not in (low, high)):
        # Both views currently label only the endpoints of logarithmic bars.
        position = x + (value - low) / (high - low) * width
        label_width = metrics.horizontalAdvance(label) + 4
        left = max(x - margin, min(x + width + margin - label_width, position - label_width / 2))
        right = left + label_width
        if all(right + gap <= start or left >= end + gap for start, end in occupied):
            occupied.append((left, right))
            yield position, left, label_width, label


def context_legend(bar):
    return getattr(bar[0], "property", None) in {"context", "drape"}


def colorbars(record, model, parts, *, layers=()):
    from .inversion_scene import scene_color_state
    from .scene_element_style import STYLE_KEY, styled_transfer
    from .scene_levels import LEVEL_KEY, level_title
    from ..ui.i18n import inversion_scene_part_label

    levels = {layer.customProperty("TerraWorkbench/scenePart"): layer.customProperty(LEVEL_KEY)
              for layer in layers if layer.customProperty(LEVEL_KEY)}
    overrides = {layer.customProperty("TerraWorkbench/scenePart"): layer.customProperty(STYLE_KEY, {})
                 for layer in layers}

    def override(part, state):
        style = overrides.get(part, {})
        if color := style.get("color"):
            return color
        if ramp := style.get("ramp"):
            return styled_transfer(state, ramp)
        return state

    def legend(state, name, units):
        title = f"{name} ({units})" if units and units != "1" else name
        value = record.get("legend_constant")
        return ((None, f"{title} · {format_display(value, trailing=False)}")
                if value is not None and not isinstance(state, str) else (state, title))

    model_parts = parts & MODEL_PARTS
    if model_parts:
        name = record.get("legend_name") or inversion_property_label(record["property"])
        if name == record["property"] and name != "value":
            name = inversion_property_label(name)
        if name == "value":
            name = text("Value", "Valor", "Valor")
        base = scene_color_state(record, model)
        for part in sorted(model_parts & levels.keys()):
            for index, level in enumerate(levels[part]):
                if level["color"]:
                    yield level["color"], (f'{name} {level_title(levels[part], index, exact=part == "isosurfaces")}'
                                           + (f' {record["units"]}' if record["units"] not in ("", "1") else ""))
        # A bar explains nothing when every threshold has its own colour.
        styles = {part: override(part, base) for part in sorted(model_parts)
                  if part not in levels or not all(level["color"] for level in levels[part])}
        if any(style is base for style in styles.values()):
            if record.get("legend_categorical"):
                yield record.get("mesh_color"), name
            else:
                yield legend(base, name, record["units"])
        for part, style in styles.items():
            if style is not base:
                yield legend(style, f"{name} · {inversion_scene_part_label(part)}", record["units"])
    if "drape" in parts:
        yield legend(override("drape", record["drape_state"]), record["drape_name"], record["drape_units"])
        if record.get("terrain_attribution"):
            yield None, f'{record["terrain_vertical_datum"]} · {record["terrain_attribution"]}'
    for part, (name, field, _geometry, state) in record.get("context", {}).items():
        if part not in parts:
            continue
        style = override(part, state)
        if record.get("map_palette") or record.get("map_texture"):
            from ..ui.scene_map_style import stretch_labels

            placement = record.get("map_placement", {})
            raster_style = placement.get("raster_style") or {}
            units = record.get("units", "")
            details = [f"{name} ({units})" if units and units != "1" else name]
            if placement.get("mode") == "relief":
                details.append(text("Z: scaled values", "Z: valores escalados", "Z: valores escalados"))
            if record.get("map_scalar") and "stretch" in raster_style:
                details.append(stretch_labels()[raster_style["stretch"]])
            shade = raster_style.get("shade", "none")
            if shade != "none":
                surface = text("DEM", "DEM", "MDE") if shade == "terrain" else text("grid", "grilla", "grade")
                details.append(text("Shade", "Sombreado", "Sombra") + f" {surface}")
            if texture := record.get("map_texture"):
                details.append(f'{texture["size"][0]} × {texture["size"][1]} px')
            elif record.get("map_texture_cells"):
                details.append(text("Raster cell colours", "Color por celda", "Cor por célula"))
            elif record.get("map_sampled"):
                details.append(text("Sampled on terrain faces", "Muestreo por cara", "Amostragem por face"))
            yield legend(style if record.get("map_scalar") or isinstance(style, str) else None, " · ".join(details), "")
        elif field or isinstance(style, str):
            if record.get("context_categories", {}).get(part) == "drillholes":
                name = text("Drillholes", "Sondajes", "Sondagens")
            units = record["units"] if record.get("imported") else ""
            yield legend(style, name if field in {"value", ""} else f"{name} - {field}", units)


def point_size_legends(layers):
    for layer in layers:
        settings = layer.customProperty("TerraWorkbench/pointSizeLegend")
        if settings:
            name, low, high, sizes = settings
            first = f"{format_display(low)} → {format_display(sizes[0])} m"
            last = f"{format_display(high)} → {format_display(sizes[-1])} m"
            yield None, f"{name} · {first}" if low == high else f"{name} · {first}  |  {last}"


def blank_image(width, height, background, palette, dpi):
    transparent = background == "transparent"
    image = QImage(width, height, QImage.Format.Format_ARGB32_Premultiplied if transparent
                   else QImage.Format.Format_RGB32)
    if image.isNull():
        raise ValueError(text("The image is too large for the available memory.",
                              "La imagen es demasiado grande para la memoria disponible.",
                              "A imagem é grande demais para a memória disponível."))
    image.fill(Qt.GlobalColor.transparent if transparent else QColor(palette["background"]))
    if dpi:
        image.setDotsPerMeterX(round(dpi / .0254))
        image.setDotsPerMeterY(round(dpi / .0254))
    return image


def draw_legends(painter, bars, palette, width, top, margin, columns, scale, *, widest=370):
    """Place the colour bars in columns below the scene."""
    font = QFont("Arial")
    font.setPixelSize(max(1, round(17 * scale)))
    painter.setFont(font)
    col_width = (width - (columns + 1) * margin) / columns
    bar_width = min(widest * scale, col_width)
    for index, (state, caption) in enumerate(bars):
        row, col = divmod(index, columns)
        x = margin + col * (width - 2 * margin - bar_width) / max(1, columns - 1)
        draw_colorbar(painter, state, caption, palette, x, top + row * 59 * scale, bar_width, scale,
                      caption_width=col_width)


def render_scene_image(record, model, layers, pose, origin, fov, *, size=None, title=None, orthographic=False,
                       entries=None, map_target=None, settings=None, engine="auto", background="theme",
                       show_title=True, show_legends=True, show_box=True, shading=True, shadows=False,
                       occlusion=False, text_scale=1., dpi=None, panel=False):
    """Compose the scene image and return its exact screen projection.

    engine: "native" draws the scene with the QGIS 3D engine, "painter" uses the
    portable 2D drawing and "auto" selects the first one when OpenGL is available.
    background: "theme", "white" or "transparent".
    settings: map settings of an open 3D view, whose lights are reused.
    shading, shadows, occlusion: relief from the main light, cast shadows and
    ambient occlusion. They apply to the native engine.
    size: width and height in pixels. dpi is stored in the image, and text and
    line widths grow with the size and with text_scale.
    panel: view of a composed image, without the outer margins.
    """
    from ..ui.inversion_review import coordinate_frame_label
    from .scene_native_render import centered_pose, native_available, render_native, scene_settings

    width, height = size or (1600, 1050)
    if not panel and (width < 640 or height < 480):
        raise ValueError(text(
            "Image size must be at least 640 × 480.",
            "El tamaño mínimo de imagen es 640 × 480.",
            "O tamanho mínimo da imagem é 640 × 480.",
        ))
    if engine not in ("auto", "native", "painter") or background not in ("theme", "white", "transparent"):
        raise ValueError("Unknown image option")
    if engine == "native" and not native_available():
        raise RuntimeError(text("The QGIS 3D engine needs an OpenGL context.",
                                "El motor 3D de QGIS requiere un contexto OpenGL.",
                                "O motor 3D do QGIS requer um contexto OpenGL."))
    native = engine != "painter" and native_available()
    transparent = background == "transparent"
    scale = min(width / 1600, height / 1050) * text_scale
    palette = scene_palette(record.get("theme", "dark") if background == "theme" else "light")
    image = blank_image(width, height, background, palette, dpi)
    integrated = entries is not None
    entries = entries if integrated else [(record, model, layers)]
    if not show_box:
        def without_box(items):
            return [layer for layer in items if layer.customProperty("TerraWorkbench/scenePart") not in CAGE_PARTS]

        layers = without_box(layers)
        entries = [(entry, entry_model, without_box(visible)) for entry, entry_model, visible in entries]
    parts = {layer.customProperty("TerraWorkbench/scenePart") for layer in layers}
    prop = inversion_property_label(record["property"])
    title = title or (text("Integrated 3D scene", "Escena 3D integrada", "Cena 3D integrada")
                      if integrated else translate("3D inversion model"))
    crs = coordinate_frame_label(model.crs)
    framing = f'{translate("Vertical exaggeration")} {record["exaggeration"]:g}×   ·   {text("CRS", "CRS", "SRC")} {crs}'
    metadata = framing if integrated else f'{prop} ({record["units"]})   ·   {framing}'
    image.setText("Title", title)
    image.setText("Description", metadata)
    image.setText("Font", "Arial")
    image.setText("Renderer", "QGIS 3D" if native else "TerraWorkbench 2D")
    margin = (8 if panel else 48) * scale
    attribution = {entry["terrain_attribution"] for entry, _, visible in entries if entry.get("terrain_attribution")
                   and any(layer.customProperty("TerraWorkbench/scenePart") == "drape" for layer in visible)}
    credit = " · ".join(sorted(attribution))
    if credit:
        image.setText("Copyright", credit)
    bars = [bar for entry, entry_model, entry_layers in entries
            for bar in colorbars(entry, entry_model,
                                 {layer.customProperty("TerraWorkbench/scenePart") for layer in entry_layers},
                                 layers=entry_layers) if not any(value in bar[1] for value in attribution)]
    bars.extend(point_size_legends(layers))
    if integrated:
        bars.sort(key=context_legend)
    if not show_legends:
        bars = []
    columns = max(1, min(3, len(bars), int((width - margin) / (margin + 230 * scale))))
    credit_height = 39 * scale if credit else 0
    rows = -(-len(bars) // columns)
    footer = (59 * scale + rows * 59 * scale if rows else (24 if panel else 43) * scale) + credit_height
    top = 120 * scale if show_title else (8 if panel else 24) * scale
    left, top = round(margin), round(top)
    view = QRectF(left, top, round(width - margin) - left, round(height - footer) - top)
    if view.width() < 100 or view.height() < 100:
        raise ValueError(text("The text leaves no room for the scene. Reduce the text size or enlarge the image.",
                              "El texto no deja espacio para la escena. Se requiere reducir el texto o ampliar la imagen.",
                              "O texto não deixa espaço para a cena. Reduza o texto ou amplie a imagem."))
    project = camera_projection(pose, origin, view, fov, orthographic=orthographic, map_target=map_target)
    scene_picture = None
    if native:
        corners = model.bounds
        scene_picture = render_native(
            settings if settings is not None else scene_settings(model, origin, fov),
            [layer for layer in layers if layer.customProperty("TerraWorkbench/scenePart") != "cage_labels"],
            centered_pose(pose, origin, map_target), int(view.width()), int(view.height()),
            extent_size=float(np.linalg.norm(np.ptp(corners, axis=0) * [1., 1., record["exaggeration"]])),
            line_scale=scale, shading=shading,
            shadows=shadows, occlusion=occlusion, line_colors=None if background == "theme" else palette,
            orthographic=orthographic,
        )
    scale_label = None
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)
    try:
        painter.save()
        painter.setClipRect(view)
        if native:
            painter.drawImage(view.topLeft(), scene_picture)
        else:
            items = [item for entry, entry_model, entry_layers in entries
                     for item in scene_items(entry_layers, entry, entry_model, palette, project)]
            draw_scene_items(painter, items, palette, scale)
        taken = []
        if integrated:
            for entry, entry_model, entry_layers in entries:
                cartography = {layer.customProperty("TerraWorkbench/scenePart") for layer in entry_layers}
                if cartography & {"north_arrow", "cage_labels"}:
                    taken += draw_cage_text(painter, entry_model, entry, palette, project, view, scale,
                                            show_north="north_arrow" in cartography,
                                            show_axes="cage_labels" in cartography, transparent=transparent)
        elif "mesh_box" in parts:
            taken = draw_cage_text(painter, model, record, palette, project, view, scale, transparent=transparent)
        draw_element_labels(painter, layers, palette, project, view, scale, transparent=transparent, taken=taken)
        painter.restore()

        def line_of_text(content, y, pixels, color, *, bold=False):
            font = QFont("Arial")
            font.setPixelSize(max(1, round(pixels * scale)))
            font.setBold(bold)
            painter.setFont(font)
            painter.setPen(QColor(palette[color]))
            painter.drawText(QPointF(margin, y * scale), painter.fontMetrics().elidedText(
                content, Qt.TextElideMode.ElideRight, round(width - 2 * margin)))

        rules = [view.bottom() + 19 * scale] if rows else []
        if show_title:
            line_of_text(title, 63, 34, "text", bold=True)
            line_of_text(metadata, 94, 17, "secondary")
            rules.append(112 * scale)
        else:
            font = QFont("Arial")
            font.setPixelSize(max(1, round(17 * scale)))
            painter.setFont(font)
        painter.setPen(QPen(QColor(palette["mesh_box"]), scale))
        for y in rules:
            painter.drawLine(QPointF(margin, y), QPointF(width - margin, y))
        if integrated:
            scale_label = draw_scale_bar(painter, project, view, palette, scale, short=panel)
        map_legends = any(entry.get("map_placement") for entry, _, visible in entries if visible)
        draw_legends(painter, bars, palette, width, view.bottom() + 50 * scale, margin, columns, scale,
                     widest=690 if map_legends else 370)
        if credit:
            painter.setPen(QColor(palette["secondary"]))
            painter.drawText(QRectF(margin, height - 43 * scale, width - 2 * margin, credit_height),
                             Qt.AlignmentFlag.AlignLeft | Qt.TextFlag.TextWordWrap, credit)
    finally:
        painter.end()
    if scale_label is not None:
        image.setText("ScaleBar", scale_label)
    return image, project


def draw_scale_bar(painter, project, view, palette, scale, *, short=False):
    distance = scale_distance(150 * scale / project.target_scale)
    width = distance * project.target_scale
    x, y = view.left(), view.bottom() + 9 * scale
    painter.setPen(QPen(QColor(palette["text"]), 1.5 * scale))
    painter.drawLine(QPointF(x, y), QPointF(x + width, y))
    for end in (x, x + width):
        painter.drawLine(QPointF(end, y - 4 * scale), QPointF(end, y + 4 * scale))
    label = f"{distance:g} m"
    if distance >= 1000:
        label = f"{distance / 1000:g} km"
    qualifier = text("at view centre", "al centro de la vista", "no centro da vista")
    scale_label = f"{label} · {qualifier}"
    painter.drawText(QPointF(x + width + 10 * scale, y + 5 * scale), label if short else scale_label)
    return scale_label


def export_scene_image(path, record, model, layers, pose, origin, fov, **options):
    """Save the decorated preview as a PNG."""
    if Path(path).exists():
        raise FileExistsError(path)
    image, _ = render_scene_image(record, model, layers, pose, origin, fov, **options)
    return save_png(image, path)


def save_png(image, path):
    """Write a new file; an existing one is never replaced."""
    path = Path(path)
    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    if not image.save(buffer, "PNG"):
        raise OSError(translate("Cannot save image"))
    with path.open("xb") as output:
        output.write(bytes(buffer.data()))
    return path
