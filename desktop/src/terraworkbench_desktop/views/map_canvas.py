"""Painter-based map with cached rasters, viewport LOD and linked cursors."""

from collections import OrderedDict
from dataclasses import astuple, replace
from functools import lru_cache
from math import floor, hypot, isfinite, log10
from pathlib import Path

import numpy as np
from PySide6.QtCore import QLine, QLineF, QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPen, QPixmap, QPolygonF, QRegion
from PySide6.QtWidgets import QFileDialog, QHBoxLayout, QMenu, QPushButton, QWidget
from scipy.spatial import cKDTree

from ..engine.i18n import tr, bind_view, translator

from ._compat import (
    BackgroundJobs,
    CursorSyncState,
    RasterLayer,
    SurveyOverlay,
    color_index,
    crs_info,
    decimate_points_viewport,
    load_raster_layer,
    palette,
    rgba_pixels,
    rgba_to_qimage,
    sample_raster_value,
)


def _sample(array, index):
    if array is None:
        return ""
    value = array[index]
    return "" if value is None or str(value) in ("nan", "None") else str(value)


def _bounds_rect(bounds):
    xmin, ymin, xmax, ymax = bounds
    return QRectF(xmin, ymin, xmax - xmin, ymax - ymin)


@lru_cache(maxsize=128)
def _same_crs(crs, other):
    if crs == other:
        return True
    if crs_info(crs)[1] is None and crs_info(crs)[0] != "geographic":
        return False
    if crs_info(other)[1] is None and crs_info(other)[0] != "geographic":
        return False
    from pyproj import CRS

    return CRS(crs).equals(CRS(other), ignore_axis_order=True)


class _SurveyGeometry:
    def __init__(self, layer):
        self.rows = np.flatnonzero(np.isfinite(layer.x) & np.isfinite(layer.y))
        self.xy = np.column_stack(
            (np.asarray(layer.x)[self.rows], np.asarray(layer.y)[self.rows])
        )
        self.tree = cKDTree(self.xy)
        self.bounds = (
            (*self.xy.min(axis=0), *self.xy.max(axis=0)) if len(self.xy) else None
        )
        self.segments = []
        if layer.is_station_survey or layer.values is not None or len(self.xy) < 2:
            return
        labels = np.asarray(layer.line)[self.rows] if layer.line is not None else None
        breaks = np.diff(self.rows) != 1
        if labels is not None:
            breaks |= labels[:-1] != labels[1:]
        types = (
            np.asarray(layer.line_type)[self.rows]
            if layer.line_type is not None
            else None
        )
        if types is not None:
            breaks |= types[:-1] != types[1:]
        boundaries = np.r_[0, np.flatnonzero(breaks) + 1, len(self.xy)]
        for first, last in zip(boundaries[:-1], boundaries[1:]):
            kind = _sample(layer.line_type, self.rows[first]).strip().casefold()
            tie = kind in {
                "2",
                "2.0",
                "tie",
                "control",
                "amarre",
                "tieline",
            } or kind.startswith("tie")
            for start in range(first, last - 1, 512):
                points = self.xy[start : min(start + 513, last)]
                bounds = (*points.min(axis=0), *points.max(axis=0))
                self.segments.append((points, bounds, tie))
        self.segment_bounds = np.asarray([item[1] for item in self.segments])
        self.tie = np.array([item[2] for item in self.segments], dtype=bool)
        self.endpoints = np.array(
            [
                (points[0, 0], points[0, 1], points[-1, 0], points[-1, 1])
                for points, _, _ in self.segments
            ]
        )


class MapCanvasWidget(QWidget):
    sample_hovered = Signal(object)
    sample_clicked = Signal(object)
    world_clicked = Signal(float, float)
    layers_changed = Signal()
    render_failed = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.layers = OrderedDict()
        self._geometry = {}
        self._rasters = {}
        self._raster_cache = OrderedDict()
        self._reference_layer = None
        self._zoom_pending = None
        self._colors = {}
        self._jobs = BackgroundJobs(self)
        self._pending = {}
        self._auto_fit = True
        self._pixmap = None
        self._cursor = None
        self._drag = None
        self._moved = False
        self._center = QPointF()
        self._scale = 1.0
        self.setMouseTracking(True)
        self.setMinimumSize(360, 240)
        translator.language_changed.connect(self._language_changed)

    def _language_changed(self, *_):
        self.set_sync_cursor(self._cursor)
        self._invalidate()

    def contextMenuEvent(self, event):
        menu = QMenu(self)
        menu.addAction(tr('Ajustar extensión'), self.fit_extent)
        menu.addAction(tr('Exportar vista PNG'), self._choose_export)
        menu.exec(event.globalPos())

    def toolbar(self, parent=None):
        bar = QWidget(parent)
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(0, 0, 0, 0)
        fit = QPushButton(tr('Ajustar extensión'))
        fit.clicked.connect(self.fit_extent)
        save = QPushButton(tr('Exportar vista PNG'))
        save.clicked.connect(self._choose_export)
        layout.addWidget(fit)
        layout.addWidget(save)
        layout.addStretch()
        bar._translation = bind_view(bar)
        return bar

    @staticmethod
    def layer_id(layer):
        return layer.id if isinstance(layer, RasterLayer) else layer.survey_id

    def add_layer(self, layer):
        key = self.layer_id(layer)
        first = not self.layers
        self.layers[key] = layer
        self._rasters.pop(key, None)
        for cache_key in [item for item in self._raster_cache if item[0] == key]:
            self._raster_cache.pop(cache_key)
        self._colors.pop(key, None)
        self._geometry.pop(key, None)
        self._prepare(key, geometry=True)
        if first or self._auto_fit:
            self.fit_extent()
        self.layers_changed.emit()

    def add_raster(self, layer_or_path):
        if isinstance(layer_or_path, RasterLayer):
            self.add_layer(layer_or_path)
            return
        source_path = Path(layer_or_path)

        def ready(layer, error):
            if error is None:
                self.add_layer(layer)
            else:
                self.render_failed.emit(str(error))

        self._jobs.submit(lambda: load_raster_layer(source_path), ready)

    add_survey = add_layer

    def add_points(self, payload):
        xyz = np.asarray(payload["xyz"], dtype=float)
        if xyz.ndim != 2 or xyz.shape[1] < 2:
            raise ValueError(tr('Las soluciones requieren al menos las coordenadas X e Y.'))
        name = payload["name"]
        key = payload.get("key", name)
        if key in self.layers and "values" not in payload:
            return
        values = payload.get("values")
        unit = payload.get("unit", "")
        channel = payload.get("value_channel") or (
            "z_m" if unit == "m" and xyz.shape[1] >= 3 else ""
        )
        if channel.casefold() == "z_m" and values is None and xyz.shape[1] >= 3:
            values = xyz[:, 2]
        if values is not None:
            values = np.asarray(values, dtype=float)
            if values.shape != (len(xyz),):
                raise ValueError(tr('Cada punto requiere un valor o un nulo.'))
        self.add_survey(
            SurveyOverlay(
                key,
                name,
                xyz[:, 0],
                xyz[:, 1],
                np.arange(len(xyz)),
                values=values,
                value_channel=channel,
                crs=payload.get("crs") or "",
                vertical_datum=payload.get("vertical_datum", ""),
                is_station_survey=True,
                unit=unit,
            )
        )

    def _prepare(self, key, geometry=False):
        layer = self.layers[key]
        ticket = object()
        self._pending[key] = ticket
        signature = replace(layer.colormap, opacity=1.0)
        cache_key = (key, astuple(signature))
        if isinstance(layer, RasterLayer) and cache_key in self._raster_cache:
            self._rasters[key] = self._raster_cache[cache_key]
            self._raster_cache.move_to_end(cache_key)
            self._pending.pop(key)
            return

        def prepare():
            if isinstance(layer, RasterLayer):
                pixels, limits = rgba_pixels(layer)
                return signature, rgba_to_qimage(pixels), limits
            index = _SurveyGeometry(layer) if geometry else None
            values = layer.values
            colors = None
            if values is not None:
                indices, valid, limits = color_index(values, layer.colormap)
                colors = indices, valid, limits, layer.colormap
            return index, colors

        def ready(result, error):
            if self._pending.get(key) is not ticket:
                return
            self._pending.pop(key)
            if error is not None:
                self.render_failed.emit(str(error))
                return
            if isinstance(layer, RasterLayer):
                self._rasters[key] = result
                self._raster_cache[cache_key] = result
                while len(self._raster_cache) > 8:
                    self._raster_cache.popitem(last=False)
            else:
                index, colors = result
                if index is not None:
                    self._geometry[key] = index
                self._colors[key] = colors
            if self._zoom_pending == key:
                self.zoom_to_layer(key)
            elif self._auto_fit:
                self.fit_extent()
            else:
                self._invalidate()

        self._jobs.submit(prepare, ready)

    def update_layer(self, layer_id, **changes):
        old = self.layers[layer_id]
        new = replace(old, **changes)
        self.layers[layer_id] = new
        if replace(old.colormap, opacity=1.0) != replace(new.colormap, opacity=1.0):
            self._prepare(layer_id, geometry=layer_id not in self._geometry)
        self._invalidate()

    def remove_layer(self, layer_id):
        self.layers.pop(layer_id)
        self._geometry.pop(layer_id, None)
        self._rasters.pop(layer_id, None)
        self._colors.pop(layer_id, None)
        self._pending.pop(layer_id, None)
        self._invalidate()
        self.layers_changed.emit()

    def reorder_layers(self, layer_ids):
        self.layers = OrderedDict((key, self.layers[key]) for key in layer_ids)
        self._invalidate()

    def _layer_bounds(self, key):
        layer = self.layers[key]
        if isinstance(layer, RasterLayer):
            return layer.bounds
        index = self._geometry.get(key)
        return index.bounds if index is not None else None

    def _visible_keys(self):
        keys = [key for key, layer in self.layers.items() if layer.visible]
        if not keys:
            return [], False
        reference = self._reference_layer if self._reference_layer in keys else keys[0]
        crs = self.layers[reference].crs
        compatible = [key for key in keys if _same_crs(crs, self.layers[key].crs)]
        return compatible, len(compatible) != len(keys)

    def fit_extent(self):
        self._auto_fit = True
        self._zoom_pending = None
        keys, _ = self._visible_keys()
        self._fit([self._layer_bounds(key) for key in keys])

    def zoom_to_layer(self, layer_id):
        self._auto_fit = False
        self._reference_layer = layer_id
        bounds = self._layer_bounds(layer_id)
        self._zoom_pending = (
            layer_id if bounds is None and layer_id in self._pending else None
        )
        self._fit([bounds])

    def _fit(self, bounds):
        bounds = [b for b in bounds if b is not None]
        if bounds:
            values = np.asarray(bounds)
            xmin, ymin = values[:, :2].min(axis=0)
            xmax, ymax = values[:, 2:].max(axis=0)
            self._center = QPointF((xmin + xmax) / 2, (ymin + ymax) / 2)
            self._scale = min(
                max(self.width() - 60, 1) / max(xmax - xmin, 1e-12),
                max(self.height() - 78, 1) / max(ymax - ymin, 1e-12),
                400.0,
            )
        self._invalidate()

    def _invalidate(self):
        self._pixmap = None
        self.update()

    def resizeEvent(self, event):
        if self._auto_fit:
            self.fit_extent()
        else:
            self._invalidate()
        super().resizeEvent(event)

    def _viewport(self):
        return QRectF(0, 0, self.width(), max(1, self.height() - 30))

    def world_to_screen(self, x, y):
        center = self._viewport().center()
        return QPointF(
            center.x() + (x - self._center.x()) * self._scale,
            center.y() - (y - self._center.y()) * self._scale,
        )

    def screen_to_world(self, point):
        delta = (point - self._viewport().center()) / self._scale
        return self._center.x() + delta.x(), self._center.y() - delta.y()

    def _world_window(self):
        rect = self._viewport()
        xmin, ymax = self.screen_to_world(rect.topLeft())
        xmax, ymin = self.screen_to_world(rect.bottomRight())
        return xmin, ymin, xmax, ymax

    def _polygon(self, points):
        return QPolygonF([self.world_to_screen(x, y) for x, y in points])

    def _draw_survey(self, painter, key, layer):
        geom = self._geometry.get(key)
        if geom is None or geom.bounds is None:
            return
        hull = layer.hull_xy
        if layer.is_station_survey and hull is not None and len(hull) >= 3:
            painter.setPen(QPen(QColor("#7cc9d9"), 1))
            painter.setBrush(QColor(82, 194, 219, 45))
            painter.drawPolygon(self._polygon(hull))
        xmin, ymin, xmax, ymax = self._world_window()
        if geom.segments:
            b = geom.segment_bounds
            visible = np.flatnonzero(
                (b[:, 2] >= xmin)
                & (b[:, 0] <= xmax)
                & (b[:, 3] >= ymin)
                & (b[:, 1] <= ymax)
            )
            for tie, limit in ((False, 2000), (True, 500)):
                indices = visible[geom.tie[visible] == tie]
                self._draw_flight(painter, geom, indices, tie, limit)
        else:
            self._draw_points(
                painter, geom, layer, self._colors.get(key), xmin, ymin, xmax, ymax
            )

    def _draw_flight(self, painter, geom, indices, tie, limit):
        if not len(indices):
            return
        stride = max(1, (len(indices) + limit - 1) // limit)
        indices = indices[::stride]
        budget = max(2, limit // len(indices) + 1)
        if budget == 2:
            coordinates = geom.endpoints[indices]
        else:
            segments = []
            for index in indices:
                points, bounds, _ = geom.segments[index]
                span = hypot(bounds[2] - bounds[0], bounds[3] - bounds[1]) * self._scale
                count = min(budget, max(2, int(span / 2)), len(points))
                if count == 2:
                    segments.append(geom.endpoints[index : index + 1])
                else:
                    run = points[np.linspace(0, len(points) - 1, count, dtype=int)]
                    segments.append(np.column_stack((run[:-1], run[1:])))
            coordinates = np.concatenate(segments)
        center = self._viewport().center()
        coordinates[:, ::2] = (
            coordinates[:, ::2] - self._center.x()
        ) * self._scale + center.x()
        coordinates[:, 1::2] = (
            self._center.y() - coordinates[:, 1::2]
        ) * self._scale + center.y()
        painter.setPen(QPen(QColor("#f7c16c" if tie else "#6bc4dc"), 0))
        if np.max(np.abs(coordinates)) < 32760:
            integer = np.rint(coordinates).astype(np.int32)
            painter.drawLines([QLine(*segment) for segment in integer.tolist()])
        else:
            painter.drawLines([QLineF(*segment) for segment in coordinates])

    def _draw_points(self, painter, geom, layer, colors, xmin, ymin, xmax, ymax):
        radius = max(xmax - xmin, ymax - ymin) / 2
        center = ((xmin + xmax) / 2, (ymin + ymax) / 2)
        count = geom.tree.query_ball_point(center, radius, p=np.inf, return_length=True)
        columns = min(64, max(1, int(self.width() / 12)))
        rows = min(50, max(1, int(self.height() / 12)))
        if count > 10000:
            # A coarse world-aligned grid keeps pan cost bounded in dense views.
            gx, gy = np.meshgrid(
                np.linspace(xmin, xmax, columns), np.linspace(ymin, ymax, rows)
            )
            distance, indices = geom.tree.query(
                np.column_stack((gx.ravel(), gy.ravel()))
            )
            indices = np.unique(
                indices[distance < max(xmax - xmin, ymax - ymin) / min(columns, rows)]
            )
        else:
            indices = np.asarray(
                geom.tree.query_ball_point(center, radius, p=np.inf), dtype=int
            )
        coords = geom.xy[indices]
        x, y, _, indices = decimate_points_viewport(
            coords[:, 0],
            coords[:, 1],
            None,
            indices,
            (xmin, ymin, xmax, ymax),
            columns,
            rows,
        )
        coords = np.column_stack((x, y))
        if not len(indices):
            return
        if len(indices) > 3300:
            stride = (len(indices) + 3299) // 3300
            coords, indices = coords[::stride], indices[::stride]
        depth = layer.value_channel.casefold() == "z_m"
        if colors is None:
            painter.setPen(
                QPen(
                    QColor("#73d1e5"),
                    5 if layer.is_station_survey else 2.5,
                    Qt.PenStyle.SolidLine,
                    Qt.PenCapStyle.RoundCap,
                )
            )
            painter.drawPoints(self._polygon(coords))
            return
        color_ids, valid, _, spec = colors
        source = geom.rows[indices]
        bins = np.where(valid[source], color_ids[source] // 16, -1)
        ramp = palette(spec.name, spec.reverse)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        for group in np.unique(bins):
            color = (
                QColor("#8095a1")
                if group < 0
                else QColor(*map(int, ramp[group * 16 + 8]))
            )
            size = (
                float(3 + group * 0.65)
                if depth and group >= 0
                else (5.0 if layer.is_station_survey else 2.5)
            )
            points = self._polygon(coords[bins == group])
            if depth:
                painter.setPen(QPen(color, 1.4))
                for point in points:
                    painter.drawEllipse(point, size / 2, size / 2)
            else:
                painter.setPen(
                    QPen(color, size, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
                )
                painter.drawPoints(points)

    def _draw_base(self, painter):
        rect = self._viewport()
        painter.fillRect(rect, QColor("#19272f"))
        keys, mixed = self._visible_keys()
        painter.save()
        painter.setClipRect(rect)
        legends = []
        for key in keys:
            layer = self.layers[key]
            painter.setOpacity(layer.colormap.opacity)
            if isinstance(layer, RasterLayer):
                cached = self._rasters.get(key)
                if cached is None:
                    continue
                signature, image, limits = cached
                xmin, ymin, xmax, ymax = layer.bounds
                target = QRectF(
                    self.world_to_screen(xmin, ymax), self.world_to_screen(xmax, ymin)
                )
                if target.intersects(rect):
                    painter.drawImage(target, image)
                    legends.append((layer, signature, limits))
            else:
                self._draw_survey(painter, key, layer)
        painter.restore()
        self._draw_map_guides(painter, keys, mixed, legends)

    def _draw_map_guides(self, painter, keys, mixed, legends):
        bottom = self._viewport().bottom()
        kind, factor = crs_info(self.layers[keys[0]].crs if keys else "")
        painter.setPen(QPen(QColor("#f5fafb"), 1.6))
        painter.drawText(21, 24, "N")
        painter.drawLine(26, 30, 26, 55)
        painter.drawLine(26, 30, 21, 39)
        painter.drawLine(26, 30, 31, 39)
        if kind == "projected":
            target = min(120, self.width() / 4) / self._scale * factor
            power = 10 ** floor(log10(target))
            size = max(step * power for step in (1, 2, 5, 10) if step * power <= target)
            length = size * self._scale / factor
            y = bottom - 14
            painter.drawLine(QLineF(20, y, 20 + length, y))
            for x in (20, 20 + length):
                painter.drawLine(QLineF(x, y - 4, x, y + 4))
            label = f"{size / 1000:g} km" if size >= 1000 else f"{size:g} m"
            painter.drawText(QPointF(20, y - 8), label)
        elif keys:
            message = {
                "geographic": tr('CRS geográfico en grados · escala métrica no disponible'),
                "missing": tr('CRS sin declarar · escala métrica no disponible'),
                "invalid": tr('CRS sin escala métrica verificable'),
            }[kind]
            painter.drawText(QPointF(20, bottom - 16), message)
        if mixed:
            painter.drawText(
                QPointF(48, 24), tr('Capas con CRS distinto: se requiere reproyección')
            )
        if self._pending:
            painter.drawText(QPointF(48, 44), "Preparando capas…")
        y = 14
        for layer, signature, limits in reversed(legends):
            x = self.width() - 128
            height = 28 if limits is None else 88
            if y + height >= bottom - 24:
                break
            painter.fillRect(QRectF(x - 7, y, 125, height), QColor(22, 33, 40, 224))
            if limits is None:
                painter.drawText(QPointF(x, y + 18), "R: K · G: eTh · B: eU")
            else:
                from PySide6.QtGui import QLinearGradient

                gradient = QLinearGradient(x, y + 69, x, y + 28)
                for i, color in enumerate(
                    palette(signature.name, signature.reverse)[::17]
                ):
                    gradient.setColorAt(i / 15, QColor(*map(int, color)))
                painter.drawText(QPointF(x, y + 17), layer.unit or layer.name[:17])
                painter.fillRect(QRectF(x, y + 28, 12, 42), gradient)
                painter.drawText(QPointF(x + 17, y + 35), f"{limits[1]:.5g}")
                painter.drawText(QPointF(x + 17, y + 71), f"{limits[0]:.5g}")
            y += height + 5

    def _nearest(self, x, y):
        best = 12 / self._scale
        state = None
        for key in reversed(self._visible_keys()[0]):
            geom = self._geometry.get(key)
            if geom is None or not len(geom.xy):
                continue
            distance, index = geom.tree.query((x, y), distance_upper_bound=best)
            if distance < best:
                best = distance
                layer = self.layers[key]
                pos = geom.rows[index]
                value = None if layer.values is None else float(layer.values[pos])
                state = CursorSyncState(
                    key,
                    int(layer.row_index[pos]),
                    float(layer.x[pos]),
                    float(layer.y[pos]),
                    _sample(layer.line, pos),
                    _sample(layer.station, pos),
                    value if value is not None and np.isfinite(value) else None,
                    layer.unit,
                )
        return state

    def _raster_value(self, x, y):
        for key in reversed(self._visible_keys()[0]):
            layer = self.layers[key]
            if not isinstance(layer, RasterLayer) or layer.is_rgba:
                continue
            value = sample_raster_value(layer, x, y)
            if value is not None:
                return f"{value:.6g} {layer.unit}".strip()
        return "—"

    def _draw_cursor(self, painter):
        rect = self._viewport()
        state = self._cursor
        if state is not None and isfinite(state.x) and isfinite(state.y):
            point = self.world_to_screen(state.x, state.y)
            keys, _ = self._visible_keys()
            if rect.contains(point) and (
                state.survey_id in keys or state.survey_id not in self.layers
            ):
                painter.setPen(QPen(QColor("#fff176"), 2))
                painter.drawEllipse(point, 7, 7)
                painter.drawLine(
                    QLineF(point.x() - 13, point.y(), point.x() + 13, point.y())
                )
                painter.drawLine(
                    QLineF(point.x(), point.y() - 13, point.x(), point.y() + 13)
                )
        painter.fillRect(QRectF(0, rect.bottom(), self.width(), 30), QColor("#111c23"))
        painter.setPen(QColor("#e7f2f5"))
        keys, _ = self._visible_keys()
        active = self.layers.get(state.survey_id) if state is not None else None
        crs = (
            active.crs
            if active is not None
            else self.layers[keys[0]].crs
            if keys
            else ""
        )
        datum = getattr(active, "vertical_datum", "") or next(
            (
                self.layers[key].vertical_datum
                for key in reversed(keys)
                if getattr(self.layers[key], "vertical_datum", "")
            ),
            "",
        )
        hud = getattr(self, "_hud", "")
        badge = f"{crs or tr('CRS sin declarar')} · Datum {datum or tr('sin declarar')}"
        painter.drawText(
            QRectF(8, rect.bottom(), self.width() - 16, 30),
            Qt.AlignmentFlag.AlignVCenter,
            painter.fontMetrics().elidedText(
                f"{hud}  |  {badge}" if hud else badge,
                Qt.TextElideMode.ElideMiddle,
                self.width() - 16,
            ),
        )

    def paintEvent(self, event):
        if self._pixmap is None:
            ratio = self.devicePixelRatioF()
            self._pixmap = QPixmap(self.size() * ratio)
            self._pixmap.setDevicePixelRatio(ratio)
            self._pixmap.fill(QColor("#19272f"))
            base = QPainter(self._pixmap)
            self._draw_base(base)
            base.end()
        painter = QPainter(self)
        painter.drawPixmap(0, 0, self._pixmap)
        self._draw_cursor(painter)
        painter.end()

    def _status(self, x, y, state):
        sample = ""
        if state is not None:
            sample = " · ".join(
                filter(
                    None,
                    (
                        tr("view.line", value=state.line_label) if state.line_label else "",
                        tr("view.station", value=state.station_label)
                        if state.station_label
                        else "",
                        tr("view.row", value=state.row + 1),
                    ),
                )
            )
        self._hud = f"X {x:.3f}, Y {y:.3f}  |  {self._raster_value(x, y)}  |  {sample}"

    def _cursor_region(self, state):
        if state is None or not isfinite(state.x) or not isfinite(state.y):
            return QRegion()
        point = self.world_to_screen(state.x, state.y)
        return QRegion(QRectF(point.x() - 16, point.y() - 16, 32, 32).toAlignedRect())

    def _update_cursor_region(self, previous, state):
        dirty = self._cursor_region(previous) | self._cursor_region(state)
        hud = QRectF(0, self._viewport().bottom(), self.width(), 30)
        self.update(dirty | QRegion(hud.toAlignedRect()))

    def set_sync_cursor(self, state):
        previous = self._cursor
        self._cursor = state
        if state is not None:
            self._status(state.x, state.y, state)
        else:
            self._hud = ""
        self._update_cursor_region(previous, state)

    def center_on_sample(self, state):
        self.set_sync_cursor(state)
        if state is None or not isfinite(state.x) or not isfinite(state.y):
            return
        keys, _ = self._visible_keys()
        if state.survey_id in self.layers and state.survey_id not in keys:
            return
        self._auto_fit = False
        self._center = QPointF(state.x, state.y)
        self._invalidate()

    def wheelEvent(self, event):
        before = self.screen_to_world(event.position())
        self._auto_fit = False
        self._scale = float(
            np.clip(self._scale * 1.2 ** (event.angleDelta().y() / 120), 1e-12, 1e10)
        )
        after = self.screen_to_world(event.position())
        self._center += QPointF(before[0] - after[0], before[1] - after[1])
        self._invalidate()
        event.accept()

    def mousePressEvent(self, event):
        if event.button() in (Qt.MouseButton.LeftButton, Qt.MouseButton.MiddleButton):
            self._drag = event.position()
            self._moved = False

    def mouseMoveEvent(self, event):
        if self._drag is not None:
            delta = event.position() - self._drag
            if not self._moved and delta.manhattanLength() < 3:
                return
            self._moved = True
            self._drag = event.position()
            self._auto_fit = False
            self._center += QPointF(-delta.x(), delta.y()) / self._scale
            self._invalidate()
        else:
            x, y = self.screen_to_world(event.position())
            previous = self._cursor
            self._cursor = self._nearest(x, y)
            self._status(x, y, self._cursor)
            self.sample_hovered.emit(self._cursor)
            self._update_cursor_region(previous, self._cursor)

    def mouseReleaseEvent(self, event):
        if (
            self._drag is not None
            and not self._moved
            and event.button() == Qt.MouseButton.LeftButton
        ):
            self.world_clicked.emit(*self.screen_to_world(event.position()))
            state = self._nearest(*self.screen_to_world(event.position()))
            self.set_sync_cursor(state)
            if state is not None:
                self.sample_clicked.emit(state)
        self._drag = None

    def mouseDoubleClickEvent(self, event):
        self.fit_extent()

    def export_png(self, path, scale=2):
        size = QSize(round(self.width() * scale), round(self.height() * scale))
        image = QImage(size, QImage.Format.Format_RGBA8888)
        image.fill(QColor("#19272f"))
        painter = QPainter(image)
        painter.scale(scale, scale)
        self._draw_base(painter)
        self._draw_cursor(painter)
        painter.end()
        return image.save(str(Path(path)), "PNG")

    def _choose_export(self):
        path, _ = QFileDialog.getSaveFileName(
            self, tr('Exportar vista PNG'), "mapa.png", "PNG (*.png)"
        )
        if path and not self.export_png(path):
            self.render_failed.emit(tr('No se pudo guardar la imagen PNG.'))
