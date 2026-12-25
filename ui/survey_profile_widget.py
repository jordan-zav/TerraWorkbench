"""Native Qt profile rendering; no Matplotlib, resampling or scientific edits."""

import numpy as np
from qgis.PyQt.QtCore import QPointF, QRectF, Qt, pyqtSignal
from qgis.PyQt.QtGui import QBrush, QColor, QPainter, QPen, QPolygonF, QPalette
from qgis.PyQt.QtWidgets import QComboBox, QWidget

from ..qgis_plugin.qgis_compat import qt_enum
from .i18n import language


def _comparison_modes():
    locale = {"en": 0, "es": 1, "pt": 2}.get(language(), 0)
    return {
        key: labels[locale] for key, labels in (
            ("shared", ("Shared axis", "Eje compartido", "Eixo compartilhado")),
            ("dual", ("Dual axis (A left / B right)", "Doble eje (A izq. / B der.)",
                      "Eixo duplo (A esq. / B dir.)")),
            ("centered", ("Centered (remove mean)", "Centrado (sin media)", "Centrado (sem média)")),
        )
    }


def _initial_scale(arrays, units):
    if units[0] != units[1]:
        return "dual"
    finite = [values[np.isfinite(values)] for values in arrays]
    if any(not values.size for values in finite):
        return "shared"
    low, high = np.array([(v.min(), v.max()) for v in finite]).T
    span = high - low
    separation = max(0, low.max() - high.min())
    return "dual" if separation > span.max() or span.max() > 10 * span.min() else "shared"


def _limits(values):
    low, high = float(values.min()), float(values.max())
    pad = (high - low) * 0.05 if low != high else max(abs(low) * 0.01, 1.0)
    return low - pad, high + pad



class SurveyProfileWidget(QWidget):
    positionChanged = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(320, 240)
        self.profile = None
        self.x_label = ""
        self.y_label = ""
        self.empty_text = ""
        self.viewport = None
        self.selected_sample = None
        self._drag = None
        self.setMouseTracking(True)
        self.scale = QComboBox(self)
        self.scale.setObjectName("profileComparisonScale")
        self.scale.setSizeAdjustPolicy(qt_enum(QComboBox, "SizeAdjustPolicy", "AdjustToContents"))
        self.scale.currentIndexChanged.connect(self._scale_changed)
        self.scale.hide()
        self._pair = ()
        self._ab = {}
        self._right_limits = None
        self._scaled_segments = []

    def set_profile(self, profile, x_label, y_label):
        self.profile = profile
        self.x_label, self.y_label = x_label, y_label
        self.viewport = None
        self._set_scale()
        self._scale_changed()

    def _set_scale(self):
        self._ab = {}
        for segment in self.profile["segments"]:
            side = segment.get("comparison_axis")
            if side:
                self._ab.setdefault(side, []).append(segment)
        self.scale.setVisible(len(self._ab) == 2)
        if len(self._ab) != 2:
            self._pair = ()
            return
        a, b = (self._ab[key][0] for key in ("A", "B"))
        pair = tuple(item["comparison_channel"] for item in (a, b))
        mode = self.scale.currentData() if pair == self._pair else _initial_scale(
            [np.concatenate([item["y"] for item in self._ab[key]]) for key in ("A", "B")],
            (a["comparison_unit"], b["comparison_unit"]),
        )
        self._pair = pair
        self.scale.blockSignals(True)
        self.scale.clear()
        for key, label in _comparison_modes().items():
            self.scale.addItem(label, key)
        self.scale.setCurrentIndex(self.scale.findData(mode))
        self.scale.blockSignals(False)
        width = max(self.scale.fontMetrics().horizontalAdvance(label) for label in _comparison_modes().values())
        self.scale.resize(width + 42, self.scale.sizeHint().height())
        self.scale.move(8, 3)

    def _display_segments(self):
        self._right_limits = None
        segments = self.profile["segments"] if self.profile else []
        mode = self.scale.currentData() if len(self._ab) == 2 else None
        if mode == "centered":
            return [{**item, "y": item["y"] - item["comparison_mean"]} for item in segments]
        if mode == "dual":
            left, right = (
                _limits(np.concatenate([item["y"] for item in self._ab[key]]))
                for key in ("A", "B")
            )
            self._right_limits = left, right
            return [
                {**item, "y": left[0] + (item["y"] - right[0]) * (left[1] - left[0]) / (right[1] - right[0])}
                if item["comparison_axis"] == "B" else item
                for item in segments
            ]
        return segments

    def _scale_changed(self, *_):
        self._scaled_segments = self._display_segments()
        self.fit()

    def clear(self):
        self.profile = None
        self.viewport = None
        self._ab = {}
        self._pair = ()
        self.scale.hide()
        self._scale_changed()

    def set_selected_sample(self, sample):
        self.selected_sample = sample
        self.update()

    def plot_box(self):
        comparison = len(self._ab) == 2
        top = self.scale.height() + 31 if comparison else 25
        right = 82 if comparison and self.scale.currentData() == "dual" else 25
        return QRectF(80, top, max(1, self.width() - 80 - right), max(1, self.height() - top - 60))

    def bounds(self):
        if self.viewport is not None:
            return self.viewport
        segments = self._scaled_segments
        if not segments:
            return None
        x = np.concatenate([s["x"] for s in segments])
        y = np.concatenate([s["y"] for s in segments])
        lx, hx = x.min(), x.max()
        if lx == hx:
            lx, hx = lx - 0.5, hx + 0.5
        limits = self._right_limits[0] if self._right_limits else _limits(y)
        return lx, hx, *limits

    def fit(self):
        self.viewport = None
        self.update()

    def zoom(self, factor, anchor=None):
        bounds = self.bounds()
        if bounds is None:
            return
        lx, hx, ly, hy = bounds
        fx, fy = anchor or (0.5, 0.5)
        cx, cy = lx + fx * (hx - lx), ly + fy * (hy - ly)
        updated = (
            cx + (lx - cx) * factor,
            cx + (hx - cx) * factor,
            cy + (ly - cy) * factor,
            cy + (hy - cy) * factor,
        )
        if (
            np.isfinite(updated).all()
            and updated[1] > updated[0]
            and updated[3] > updated[2]
        ):
            self.viewport = updated
            self.update()

    @staticmethod
    def event_position(event):
        return event.position() if hasattr(event, "position") else QPointF(event.pos())

    def wheelEvent(self, event):
        point, box = self.event_position(event), self.plot_box()
        if box.contains(point):
            self.zoom(
                0.8 if event.angleDelta().y() > 0 else 1.25,
                (
                    (point.x() - box.left()) / box.width(),
                    (box.bottom() - point.y()) / box.height(),
                ),
            )
            event.accept()
        else:
            event.ignore()

    def mousePressEvent(self, event):
        if (
            event.button() == qt_enum(Qt, "MouseButton", "LeftButton")
            and self.bounds() is not None
        ):
            point = self.event_position(event)
            if self.plot_box().contains(point):
                self._drag = (point, self.bounds())

    def mouseReleaseEvent(self, event):
        self._drag = None

    def mouseMoveEvent(self, event):
        point, box = self.event_position(event), self.plot_box()
        if self._drag is not None:
            origin, (lx, hx, ly, hy) = self._drag
            dx = (point.x() - origin.x()) / box.width() * (hx - lx)
            dy = (point.y() - origin.y()) / box.height() * (hy - ly)
            self.viewport = (lx - dx, hx - dx, ly + dy, hy + dy)
            self.update()
        bounds = self.bounds()
        if bounds is not None and box.contains(point):
            lx, hx, ly, hy = bounds
            x = lx + (point.x() - box.left()) / box.width() * (hx - lx)
            segments = self.profile["segments"]
            if self._ab or any(item.get("markers") for item in segments):
                readings = []
                for group in self._ab.values() if self._ab else (segments,):
                    def nearest(item):
                        index = int(np.argmin(np.abs(item["x"] - x)))
                        return abs(item["x"][index] - x), item["x"][index], item["y"][index]
                    _, position, value = min(map(nearest, group))
                    label = group[0].get("comparison_channel", self.y_label)
                    readings.append(f"{label}: {value:.7g} ({self.x_label} {position:.7g})")
                self.positionChanged.emit(" · ".join(readings))
            else:
                value = ly + (box.bottom() - point.y()) / box.height() * (hy - ly)
                self.positionChanged.emit(f"{self.x_label}: {x:.7g} · {self.y_label}: {value:.7g}")

    def series_colors(self):
        colors = [
            self.palette().color(
                qt_enum(QPalette, "ColorGroup", "Active"),
                qt_enum(QPalette, "ColorRole", "Highlight"),
            ),
            QColor("#d47b27"),
            QColor("#2b9a72"),
            QColor("#a45cab"),
        ]
        labels = (
            list(dict.fromkeys(s["label"] for s in self.profile["segments"]))
            if self.profile
            else []
        )
        if self._ab:
            return {
                segment["label"]: colors[int(side == "B")]
                for side, segments in self._ab.items() for segment in segments
            }
        return {label: colors[index % len(colors)] for index, label in enumerate(labels)}

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(qt_enum(QPainter, "RenderHint", "Antialiasing"))
        palette = self.palette()
        painter.fillRect(self.rect(), palette.base())
        painter.setPen(palette.text().color())
        segments = self._scaled_segments
        if not segments:
            text = self.empty_text
            if self.profile and self.profile.get("incompatible_units"):
                text = {
                    "en": "Paired difference requires matching units.",
                    "es": "La diferencia pareada requiere unidades iguales.",
                    "pt": "A diferença pareada requer unidades iguais.",
                }.get(language(), text)
            painter.drawText(QRectF(self.rect()), 0x84, text)
            return
        box = self.plot_box()
        low_x, high_x, low_y, high_y = self.bounds()
        colors = self.series_colors()
        grid = QColor(palette.text().color())
        grid.setAlpha(45)
        for step in range(5):
            fraction = step / 4
            px, py = (
                box.left() + fraction * box.width(),
                box.bottom() - fraction * box.height(),
            )
            painter.setPen(QPen(QBrush(grid), 1))
            painter.drawLine(QPointF(px, box.top()), QPointF(px, box.bottom()))
            painter.drawLine(QPointF(box.left(), py), QPointF(box.right(), py))
            painter.setPen(palette.text().color())
            painter.drawText(
                QRectF(px - 48, box.bottom() + 5, 96, 20),
                0x84,
                f"{low_x + fraction * (high_x - low_x):.5g}",
            )
            if self._right_limits:
                left, right = self._right_limits
                tick = right[0] + ((low_y + fraction * (high_y - low_y)) - left[0]) * (
                    right[1] - right[0]) / (left[1] - left[0])
                painter.setPen(colors[self._ab["B"][0]["label"]])
                painter.drawText(QRectF(box.right() + 7, py - 10, 72, 20), 0x81, f"{tick:.5g}")
                painter.setPen(colors[self._ab["A"][0]["label"]])
            painter.drawText(
                QRectF(0, py - 10, box.left() - 7, 20),
                0x82,
                f"{low_y + fraction * (high_y - low_y):.5g}",
            )
        painter.setPen(palette.mid().color())
        painter.drawRect(box)
        painter.save()
        painter.setClipRect(box)
        for segment in segments:
            painter.setPen(QPen(QBrush(colors[segment["label"]]), 1.4))
            points = QPolygonF(
                [
                    QPointF(
                        box.left() + (a - low_x) / (high_x - low_x) * box.width(),
                        box.bottom() - (b - low_y) / (high_y - low_y) * box.height(),
                    )
                    for a, b in zip(segment["x"], segment["y"])
                ]
            )
            if segment.get("markers") or len(points) == 1:
                painter.setPen(QPen(QBrush(colors[segment["label"]]), 4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                painter.drawPoints(points)
            else:
                painter.drawPolyline(points)
        if self.selected_sample is not None:
            x = box.left() + (self.selected_sample - low_x) / (high_x - low_x) * box.width()
            painter.setPen(QPen(palette.text(), 1.25, Qt.PenStyle.DashLine))
            painter.drawLine(QPointF(x, box.top()), QPointF(x, box.bottom()))
        painter.restore()
        painter.setPen(palette.text().color())
        painter.drawText(
            QRectF(box.left(), box.bottom() + 30, box.width(), 25), 0x84, self.x_label
        )
        if len(self._ab) == 2:
            for index, side in enumerate(("A", "B")):
                item = self._ab[side][0]
                painter.setPen(colors[item["label"]])
                unit = item["comparison_unit"]
                label = f"{side} · {item['comparison_channel']}" + (f" [{unit}]" if unit else "")
                half = box.width() / 2
                painter.drawText(QRectF(box.left() + index * half, box.top() - 23, half, 22),
                                 0x82 if index else 0x81, label)
        else:
            painter.drawText(QRectF(box.left(), 0, box.width(), 23), 0x84, self.y_label)
