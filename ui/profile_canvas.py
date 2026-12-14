"""Fast Qt rendering for stacked line profiles."""

import numpy as np
from qgis.PyQt.QtCore import QPointF, QRectF, Qt, pyqtSignal
from qgis.PyQt.QtGui import QColor, QPainter, QPen, QPixmap, QPolygonF
from qgis.PyQt.QtWidgets import QWidget

from ..qgis_plugin.qgis_compat import qt_enum
from .profile_ticks import profile_ticks
from .survey_profile_widget import SurveyProfileWidget


class ProfileCanvas(QWidget):
    """Draw independent channel axes and select original sample positions."""

    hovered = pyqtSignal(int)
    selected = pyqtSignal(int, int)
    navigate = pyqtSignal(int)
    channelClicked = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(420, 310)
        self.setMouseTracking(True)
        self.setFocusPolicy(qt_enum(Qt, "FocusPolicy", "StrongFocus"))
        self.axis = np.empty(0)
        self.series = {}
        self.comparison = None
        self.station_mode = False
        self.breaks = np.empty(0, dtype=bool)
        self._hover_rows = np.empty(0, dtype=int)
        self._hover_axis = np.empty(0)
        self.preview = np.empty(0, dtype=int)
        self.active = ""
        self.axis_label = ""
        self.selection = None
        self.cursor = None
        self._drag = None
        self._image = None
        self._view = None

    def set_data(
        self, axis, series, label, active, preview, *, reset=False,
        comparison=None, station_mode=False, breaks=None,
    ):
        """Install full-resolution samples and invalidate the render cache."""
        self.axis, self.series, self.axis_label = axis, series, label
        self.active, self.preview = active, preview
        self.comparison, self.station_mode = comparison, station_mode
        self.breaks = np.zeros(len(axis), dtype=bool) if breaks is None else breaks
        if reset:
            valid = np.flatnonzero(np.isfinite(axis))
            order = np.argsort(axis[valid], kind="stable")
            self._ordered = valid[order]
            self._sorted = axis[self._ordered]
            if valid.size:
                low, high = self._sorted[0], self._sorted[-1]
                self._view = (low, high) if high > low else (low - 0.5, high + 0.5)
            else:
                self._view = None
            self.selection = self.cursor = None
        if self._view is not None and active in series:
            self._hover_rows = self._ordered[np.isfinite(series[active][1][self._ordered])]
        else:
            self._hover_rows = np.empty(0, dtype=int)
        self._hover_axis = self.axis[self._hover_rows]
        self._invalidate()

    def _invalidate(self):
        self._image = None
        self.update()

    def _plot(self):
        right = 100 if self.comparison == "dual" else 37
        return QRectF(95, 4, max(1, self.width() - 95 - right), max(1, self.height() - 43))

    def _pixel(self, x):
        low, high = self._view
        plot = self._plot()
        return plot.left() + (x - low) / (high - low) * plot.width()

    def _sample(self, point, *, valid_only=False):
        low, high = self._view
        plot = self._plot()
        x = low + (point.x() - plot.left()) / plot.width() * (high - low)
        if valid_only and self._hover_rows.size:
            ordered = self._hover_rows
            sorted_axis = self._hover_axis
        else:
            ordered, sorted_axis = self._ordered, self._sorted
        right = min(int(np.searchsorted(sorted_axis, x)), len(ordered) - 1)
        left = max(0, right - 1)
        index = left if abs(x - sorted_axis[left]) <= abs(x - sorted_axis[right]) else right
        return int(ordered[index])

    def _render(self):
        self._image = QPixmap(self.size())
        palette = self.palette()
        self._image.fill(palette.base().color())
        if self._view is None or not self.series:
            return
        painter = QPainter(self._image)
        plot = self._plot()
        if self.comparison:
            box = QRectF(plot.left(), plot.top() + 24, plot.width(), max(1, plot.height() - 28))
            limits = None
            if self.comparison != "dual":
                ranges = [self._visible_limits(values) for _, values in self.series.values()]
                ranges = [bounds for bounds in ranges if bounds is not None]
                if ranges:
                    limits = min(bounds[0] for bounds in ranges), max(bounds[1] for bounds in ranges)
            for index, (key, (label, values)) in enumerate(self.series.items()):
                color = QColor("#296eb2" if index == 0 else "#b55b12")
                self._draw_series(painter, box, key, label, values, color, limits, index)
        else:
            height = plot.height() / len(self.series)
            for index, (key, (label, values)) in enumerate(self.series.items()):
                top = plot.top() + index * height
                box = QRectF(plot.left(), top + 20, plot.width(), max(1, height - 24))
                color = palette.highlight().color() if key == self.active else QColor("#268273")
                self._draw_series(painter, box, key, label, values, color)
        painter.setPen(palette.text().color())
        for value, label in profile_ticks(*self._view, intervals=5):
            x = self._pixel(value)
            painter.drawLine(QPointF(x, plot.bottom() - 4), QPointF(x, plot.bottom()))
            painter.drawText(QRectF(x - 42, plot.bottom(), 84, 17), 0x84, label)
        painter.drawText(
            QRectF(plot.left(), plot.bottom() + 17, plot.width(), 20),
            0x84,
            self.axis_label,
        )
        painter.end()

    def _visible_limits(self, values):
        low, high = self._view
        visible = np.isfinite(values) & (self.axis >= low) & (self.axis <= high)
        if visible.any():
            return values[visible].min(), values[visible].max()
        return None

    def _draw_series(self, painter, box, key, label, values, color, limits=None, index=0):
        painter.setPen(color)
        right = index == 1 and self.comparison == "dual"
        if self.comparison:
            half = box.width() / 2
            title = QRectF(box.left() + index * half, box.top() - 24, half - 5, 22)
            text = painter.fontMetrics().elidedText(label, qt_enum(Qt, "TextElideMode", "ElideRight"), int(title.width()))
            painter.drawText(title, 0x82 if index else 0x81, text)
        else:
            painter.drawText(QPointF(box.left(), box.top() - 4), label)
        if not index:
            painter.setPen(self.palette().mid().color())
            painter.drawRect(box)
        painter.setPen(color)
        low, high = self._view
        bounds = limits or self._visible_limits(values)
        if bounds is None:
            return
        bottom, top = bounds
        if bottom == top:
            bottom, top = bottom - 1, top + 1
        intervals = min(4, max(1, int(box.height() / 24)))
        if not index or right:
            edge = box.right() if right else box.left()
            for value, tick in profile_ticks(bottom, top, intervals):
                y = box.bottom() - (value - bottom) / (top - bottom) * box.height()
                painter.drawLine(QPointF(edge, y), QPointF(edge + (-4 if right else 4), y))
                rect = (QRectF(edge + 6, y - 7, self.width() - edge - 6, 14)
                        if right else QRectF(0, y - 7, edge - 6, 14))
                painter.drawText(rect, 0x81 if right else 0x82, tick)
        visible = np.isfinite(values) & (self.axis >= low) & (self.axis <= high)
        painter.save()
        painter.setClipRect(box.adjusted(-2, -2, 2, 2))
        rows = np.flatnonzero(visible)
        x = box.left() + (self.axis[rows] - low) / (high - low) * box.width()
        y = box.bottom() - (values[rows] - bottom) / (top - bottom) * box.height()
        painter.setPen(QPen(color, 1.15))
        if rows.size > box.width() * 2:
            # One min/max envelope per occupied pixel column preserves spikes.
            pixels = x.astype(int)
            order = np.argsort(pixels, kind="stable")
            pixels, y = pixels[order], y[order]
            starts = np.r_[0, np.flatnonzero(np.diff(pixels)) + 1]
            for px, lo, hi in zip(
                pixels[starts],
                np.minimum.reduceat(y, starts),
                np.maximum.reduceat(y, starts),
            ):
                painter.drawLine(QPointF(px, lo), QPointF(px, max(lo + 0.5, hi)))
        else:
            cuts = np.flatnonzero(
                (np.diff(rows) != 1) | self.breaks[rows[1:]] | (np.diff(x) < 0)
            ) + 1
            points = QPolygonF([QPointF(px, py) for px, py in zip(x, y)])
            if self.station_mode:
                painter.setPen(QPen(color, 5, cap=qt_enum(Qt, "PenCapStyle", "RoundCap")))
                painter.drawPoints(points)
            else:
                for segment in np.split(np.arange(rows.size), cuts):
                    if len(segment) == 1:
                        painter.setPen(QPen(color, 5, cap=qt_enum(Qt, "PenCapStyle", "RoundCap")))
                        painter.drawPoint(points[int(segment[0])])
                    elif len(segment):
                        painter.setPen(QPen(color, 1.15))
                        painter.drawPolyline(QPolygonF([points[int(i)] for i in segment]))
        if key == self.active and self.preview.size:
            candidates = self.preview[visible[self.preview]]
            painter.setPen(QPen(QColor("#d26d22"), 1.5))
            px = self._pixel(self.axis[candidates])
            py = (
                box.bottom()
                - (values[candidates] - bottom) / (top - bottom) * box.height()
            )
            pixels = np.column_stack((px, py)).astype(int)
            for x_dot, y_dot in np.unique(pixels, axis=0)[:10000]:
                painter.drawEllipse(QPointF(x_dot, y_dot), 3, 3)
        painter.restore()

    def paintEvent(self, event):
        if self._image is None or self._image.size() != self.size():
            self._render()
        painter = QPainter(self)
        painter.drawPixmap(0, 0, self._image)
        if self._view is None:
            return
        box = self._plot()
        painter.setClipRect(box)
        color = self.palette().highlight().color()
        if self.selection:
            first, last = self.selection
            x, end = sorted(self._pixel(self.axis[[first, last]]))
            color.setAlpha(45)
            painter.fillRect(
                QRectF(x - 1, box.top(), max(2, end - x), box.height()), color
            )
        if self.cursor is not None and np.isfinite(self.axis[self.cursor]):
            x = self._pixel(self.axis[self.cursor])
            painter.setPen(
                QPen(
                    self.palette().text().color(),
                    1,
                    qt_enum(Qt, "PenStyle", "DashLine"),
                )
            )
            painter.drawLine(QPointF(x, box.top()), QPointF(x, box.bottom()))

    def wheelEvent(self, event):
        point = SurveyProfileWidget.event_position(event)
        if self._view is None or not self._plot().contains(point):
            event.ignore()
            return
        low, high = self._view
        ratio = (point.x() - self._plot().left()) / self._plot().width()
        anchor = low + ratio * (high - low)
        factor = 0.8 if event.angleDelta().y() > 0 else 1.25
        start, end = anchor + (low - anchor) * factor, anchor + (high - anchor) * factor
        if np.isfinite([start, end]).all() and end > start:
            self._view = start, end
            self._invalidate()
        event.accept()

    def mousePressEvent(self, event):
        point = SurveyProfileWidget.event_position(event)
        if not self.series or self._view is None or not self._plot().contains(point):
            return
        if event.button() == qt_enum(Qt, "MouseButton", "LeftButton"):
            index = int(
                (point.y() - self._plot().top())
                / self._plot().height()
                * len(self.series)
            )
            if not self.comparison:
                self.channelClicked.emit(list(self.series)[min(index, len(self.series) - 1)])
            sample = self._sample(point)
            self.setFocus()
            self._drag = ("select", sample)
            self._select(sample, sample)
        elif event.button() in (
            qt_enum(Qt, "MouseButton", "RightButton"),
            qt_enum(Qt, "MouseButton", "MiddleButton"),
        ):
            self._drag = ("pan", point.x(), self._view)

    def mouseMoveEvent(self, event):
        if self._view is None:
            return
        point = SurveyProfileWidget.event_position(event)
        if self._drag and self._drag[0] == "pan":
            _, origin, (low, high) = self._drag
            shift = (point.x() - origin) / self._plot().width() * (high - low)
            self._view = low - shift, high - shift
            self._invalidate()
        elif self._plot().contains(point):
            row = self._sample(point, valid_only=self._drag is None)
            if self._drag:
                self._select(self._drag[1], row)
            self.cursor = row
            self.hovered.emit(row)
            self.update()

    def _select(self, first, last):
        self.selection = tuple(sorted((first, last)))
        self.selected.emit(*self.selection)
        self.update()

    def mouseReleaseEvent(self, event):
        self._drag = None

    def keyPressEvent(self, event):
        if event.key() == qt_enum(Qt, "Key", "Key_Left"):
            self.navigate.emit(-1)
        elif event.key() == qt_enum(Qt, "Key", "Key_Right"):
            self.navigate.emit(1)
        else:
            super().keyPressEvent(event)
