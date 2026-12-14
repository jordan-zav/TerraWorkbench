"""Source-row-linked profiles for regular, interleaved and station surveys."""

from dataclasses import dataclass, field

import numpy as np
from PySide6.QtCore import QLine, QLineF, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen, QPixmap, QPolygonF
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QGridLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..engine.i18n import tr, bind_view, translator

from ._compat import CursorSyncState, crs_info, translate

_AXES = ("Muestra", "Distancia en línea (m)", "Tiempo / Fiducial", "Este X", "Norte Y")
_MODES = ("Eje compartido", "Doble eje (A izq. / B der.)", "Centrado (retirar media)")
_BLUE = "#72c8fc"
_AMBER = "#ffc66d"


@dataclass
class ProfileSurvey:
    survey_id: str
    name: str
    x: np.ndarray
    y: np.ndarray
    source_row: np.ndarray
    channels: dict
    units: dict = field(default_factory=dict)
    line: np.ndarray | None = None
    station: np.ndarray | None = None
    fiducial: np.ndarray | None = None
    crs: str = ""
    is_station_survey: bool = False


def _label(values, index):
    if values is None or values[index] is None:
        return ""
    return str(values[index])


def _range(*arrays):
    finite = [array[np.isfinite(array)] for array in arrays if array is not None]
    finite = [array for array in finite if len(array)]
    if not finite:
        return 0.0, 1.0
    low = min(array.min() for array in finite)
    high = max(array.max() for array in finite)
    if low == high:
        padding = max(abs(low) * 0.01, 0.5)
        return low - padding, high + padding
    return float(low), float(high)


class _Trace:
    def __init__(self, x, y, stations):
        self.x, self.y = x, y
        self.valid = np.isfinite(x) & np.isfinite(y)
        self.indices = np.flatnonzero(self.valid)
        self.points = stations or (
            len(self.indices) > 1
            and len(self.indices) < len(x) * 0.65
            and np.median(np.diff(self.indices)) > 1
        )

    def draw(self, painter, rect, x_range, limits, color):
        if not len(self.indices):
            return
        lo, hi = x_range
        vmin, vmax = limits
        index = self.indices
        x = (self.x[index] - lo) * rect.width() / (hi - lo) + rect.left()
        y = rect.bottom() - (self.y[index] - vmin) * rect.height() / (vmax - vmin)
        painter.setPen(
            QPen(
                QColor(color),
                2.5 if self.points else 1.15,
                Qt.PenStyle.SolidLine,
                Qt.PenCapStyle.RoundCap,
            )
        )
        breaks = np.diff(index) != 1
        if len(index) > rect.width() * 4:
            buckets = np.floor(x).astype(int)
            changes = buckets[:-1] != buckets[1:]
            if not self.points:
                changes |= breaks
            starts = np.r_[0, np.flatnonzero(changes) + 1]
            pixel = buckets[starts]
            visible = (pixel >= rect.left()) & (pixel <= rect.right())
            if np.count_nonzero(visible) > rect.width() * 6:
                # Rapid X revisits or gaps can create many runs in one pixel.
                # Draw occupied cells without joining disjoint observations.
                inside = (buckets >= rect.left()) & (buckets <= rect.right())
                cells = np.unique(
                    np.column_stack((buckets[inside], np.rint(y[inside]).astype(int))),
                    axis=0,
                )
                painter.drawPoints(QPolygonF([QPointF(px, py) for px, py in cells]))
                return
            upper = np.rint(np.minimum.reduceat(y, starts)[visible]).astype(int)
            lower = np.rint(np.maximum.reduceat(y, starts)[visible]).astype(int)
            painter.setPen(QPen(QColor(color), 0))
            lines = np.column_stack(
                (pixel[visible], upper, pixel[visible], np.maximum(upper + 1, lower))
            )
            painter.drawLines([QLine(*segment) for segment in lines.tolist()])
        elif self.points:
            painter.drawPoints(QPolygonF([QPointF(px, py) for px, py in zip(x, y)]))
        else:
            for run in np.split(np.column_stack((x, y)), np.flatnonzero(breaks) + 1):
                if len(run) == 1:
                    painter.drawPoint(QPointF(*run[0]))
                else:
                    painter.drawPolyline(QPolygonF([QPointF(*point) for point in run]))


class _ProfilePlot(QWidget):
    def __init__(self, owner):
        super().__init__(owner)
        self.owner = owner
        self.setMinimumHeight(155)
        self.setMouseTracking(True)
        self._pixmap = None

    def refresh(self):
        self._pixmap = None
        self.update()

    def resizeEvent(self, event):
        self.refresh()
        super().resizeEvent(event)

    def plot_rect(self):
        return QRectF(65, 22, max(1, self.width() - 130), max(1, self.height() - 62))

    def _base(self, painter, rect):
        owner = self.owner
        painter.fillRect(self.rect(), QColor("#19272f"))
        painter.setPen(QColor("#80939f"))
        painter.drawRect(rect)
        if not len(owner._x):
            painter.drawText(
                rect, Qt.AlignmentFlag.AlignCenter, "Sin muestras para este eje"
            )
            return
        a, b = owner._traces
        for ratio in np.linspace(0, 1, 5):
            py = rect.bottom() - ratio * rect.height()
            px = rect.left() + ratio * rect.width()
            painter.setPen(QColor("#3d535e"))
            painter.drawLine(QLineF(rect.left(), py, rect.right(), py))
            painter.drawLine(QLineF(px, rect.top(), px, rect.bottom()))
            va = owner._limits[0][0] + ratio * np.ptp(owner._limits[0])
            painter.setPen(QColor(_BLUE))
            painter.drawText(QPointF(6, py + 4), f"{va:.5g}")
            if b is not None and owner.scale_mode.currentIndex() == 1:
                vb = owner._limits[1][0] + ratio * np.ptp(owner._limits[1])
                painter.setPen(QColor(_AMBER))
                painter.drawText(QPointF(rect.right() + 7, py + 4), f"{vb:.5g}")
            vx = owner._x_range[0] + ratio * np.ptp(owner._x_range)
            painter.setPen(QColor("#d5e5eb"))
            painter.drawText(QPointF(px - 12, rect.bottom() + 16), f"{vx:.6g}")
        painter.setPen(QColor(_BLUE))
        painter.drawText(QPointF(rect.left(), 15), owner._legend(owner.channel_a))
        if b is not None:
            label = owner._legend(owner.channel_b)
            painter.setPen(QColor(_AMBER))
            painter.drawText(
                QPointF(
                    rect.right() - painter.fontMetrics().horizontalAdvance(label), 15
                ),
                label,
            )
        painter.setPen(QColor("#d5e5eb"))
        painter.drawText(
            QRectF(0, rect.bottom() + 20, self.width(), 20),
            Qt.AlignmentFlag.AlignCenter,
            owner.horizontal_axis.currentText(),
        )
        painter.save()
        painter.setClipRect(rect.adjusted(-1, -1, 1, 1))
        if a is not None:
            a.draw(painter, rect, owner._x_range, owner._limits[0], _BLUE)
        if b is not None:
            b.draw(painter, rect, owner._x_range, owner._limits[1], _AMBER)
        painter.restore()

    def paintEvent(self, event):
        rect = self.plot_rect()
        if self._pixmap is None:
            ratio = self.devicePixelRatioF()
            self._pixmap = QPixmap(self.size() * ratio)
            self._pixmap.setDevicePixelRatio(ratio)
            self._pixmap.fill(QColor("#19272f"))
            base = QPainter(self._pixmap)
            self._base(base, rect)
            base.end()
        painter = QPainter(self)
        painter.drawPixmap(0, 0, self._pixmap)
        pos = self.owner._cursor_pos
        if pos is not None and np.isfinite(self.owner._x[pos]):
            lo, hi = self.owner._x_range
            px = rect.left() + (self.owner._x[pos] - lo) * rect.width() / (hi - lo)
            if rect.left() <= px <= rect.right():
                painter.setPen(QPen(QColor("#fff176"), 1.5))
                painter.drawLine(QLineF(px, rect.top(), px, rect.bottom()))
        painter.end()

    def mouseMoveEvent(self, event):
        self._pick(event.position())

    def mousePressEvent(self, event):
        self._pick(event.position())

    def wheelEvent(self, event):
        rect = self.plot_rect()
        ratio = (event.position().x() - rect.left()) / rect.width()
        if 0 <= ratio <= 1 and len(self.owner._x):
            lo, hi = self.owner._x_range
            anchor = lo + ratio * (hi - lo)
            factor = 1.2 ** (-event.angleDelta().y() / 120)
            left, right = (
                anchor + (lo - anchor) * factor,
                anchor + (hi - anchor) * factor,
            )
            if right > left:
                self.owner._x_range = left, right
                self.refresh()
            event.accept()

    def _pick(self, point):
        rect = self.plot_rect()
        if rect.contains(point):
            lo, hi = self.owner._x_range
            x = lo + (point.x() - rect.left()) / rect.width() * (hi - lo)
            self.owner.pick_x(x)


class ProfileDockWidget(QWidget):
    cursor_synced = Signal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._surveys = {}
        self._groups = {}
        self._group_for_pos = np.array([], dtype=int)
        self._sorted_rows = np.array([], dtype=int)
        self._source_order = np.array([], dtype=int)
        self._indices = np.array([], dtype=int)
        self._x = np.array([])
        self._x_range = (0.0, 1.0)
        self._pick_axis = np.array([])
        self._cursor_pos = None
        self._traces = (None, None)
        self._limits = ((0.0, 1.0), (0.0, 1.0))
        self._loading = False
        self.current_state = None
        self.comparison_statistics = None

        self.survey_selector = QComboBox()
        self.line_selector = QComboBox()
        self.horizontal_axis = QComboBox()
        for index, label in enumerate(_AXES):
            self.horizontal_axis.addItem(tr(label), ("sample", "distance", "fiducial", "x", "y")[index])
        self.channel_a = QComboBox()
        self.channel_b = QComboBox()
        self.compare = QCheckBox(tr('Comparar A/B'))
        self.scale_mode = QComboBox()
        for index, label in enumerate(_MODES):
            self.scale_mode.addItem(tr(label), ("shared", "dual", "centered")[index])
        for selector in (
            self.survey_selector,
            self.line_selector,
            self.channel_a,
            self.channel_b,
        ):
            selector.setSizeAdjustPolicy(
                QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
            )
            selector.setMinimumContentsLength(10)
        self.previous = QPushButton(tr('< Anterior'))
        self.next = QPushButton(tr('Siguiente >'))
        fit = QPushButton(tr('Ajustar vista'))
        self.plot = _ProfilePlot(self)
        self.statistics_label = QLabel()
        self.statistics_label.setWordWrap(True)
        self.cursor_label = QLabel(tr('Mueva el cursor sobre el perfil'))
        self.cursor_label.setWordWrap(True)

        controls = QGridLayout()
        for column, (label, widget) in enumerate(
            (
                (tr('Levantamiento'), self.survey_selector),
                (tr('Línea / Circuito'), self.line_selector),
                (tr('Eje horizontal'), self.horizontal_axis),
                (translate("field.channel_a", "Canal A"), self.channel_a),
                (translate("field.channel_b", "Canal B"), self.channel_b),
                (tr('Escala'), self.scale_mode),
            )
        ):
            controls.addWidget(QLabel(label), 0, column)
            controls.addWidget(widget, 1, column)
        controls.addWidget(self.previous, 2, 0)
        controls.addWidget(self.next, 2, 1)
        controls.addWidget(fit, 2, 2)
        controls.addWidget(self.compare, 2, 4)
        forward = QPushButton("2D GRAV–MAG…")
        forward.clicked.connect(self._forward_model)
        controls.addWidget(forward, 2, 3)
        layout = QVBoxLayout(self)
        layout.addLayout(controls)
        layout.addWidget(self.plot, 1)
        layout.addWidget(self.statistics_label)
        layout.addWidget(self.cursor_label)

        self.survey_selector.currentIndexChanged.connect(self._survey_changed)
        for widget in (
            self.line_selector,
            self.horizontal_axis,
            self.channel_a,
            self.channel_b,
            self.scale_mode,
        ):
            widget.currentIndexChanged.connect(self._refresh)
        self.compare.toggled.connect(self._refresh)
        self.previous.clicked.connect(
            lambda: self.line_selector.setCurrentIndex(
                self.line_selector.currentIndex() - 1
            )
        )
        self.next.clicked.connect(
            lambda: self.line_selector.setCurrentIndex(
                self.line_selector.currentIndex() + 1
            )
        )
        fit.clicked.connect(self.fit_view)
        self._refresh()

        self._translation = bind_view(self, exclude=(self.survey_selector, self.line_selector, self.channel_a, self.channel_b))
        translator.language_changed.connect(self._language_changed)

    def _language_changed(self, *_):
        if self.survey is not None and self.survey.line is None:
            self.line_selector.setItemText(0, tr("Todas las muestras"))
        view_range = self._x_range
        self._refresh()
        self._x_range = view_range
        self.plot.refresh()

    @property
    def survey(self):
        return self._surveys.get(self.survey_selector.currentData())

    def add_survey(self, survey):
        order = np.argsort(survey.source_row, kind="stable")
        rows = np.asarray(survey.source_row)[order]
        if len(rows) > 1 and np.any(np.diff(rows) == 0):
            raise ValueError(tr('Las filas de origen del perfil deben ser únicas'))
        self._surveys[survey.survey_id] = survey
        index = self.survey_selector.findData(survey.survey_id)
        if index < 0:
            self.survey_selector.blockSignals(True)
            self.survey_selector.addItem(survey.name, survey.survey_id)
            self.survey_selector.blockSignals(False)
            index = self.survey_selector.count() - 1
        if self.survey_selector.currentIndex() == index:
            self._survey_changed()
        else:
            self.survey_selector.setCurrentIndex(index)

    set_survey = add_survey

    def _survey_changed(self):
        survey = self.survey
        if survey is None:
            return
        self._loading = True
        self.line_selector.clear()
        self.channel_a.clear()
        self.channel_b.clear()
        names = list(survey.channels)
        for name in names:
            self.channel_a.addItem(name, name)
        for name in names:
            self.channel_b.addItem(name, name)
        if len(names) > 1:
            self.channel_b.setCurrentIndex(1)
        self._source_order = np.argsort(survey.source_row, kind="stable")
        self._sorted_rows = np.asarray(survey.source_row)[self._source_order]
        count = len(survey.source_row)
        if survey.line is None:
            self._groups = {0: np.arange(count)}
            self.line_selector.addItem(tr('Todas las muestras'))
            self._group_for_pos = np.zeros(count, dtype=int)
        else:
            labels = np.asarray(survey.line).astype(str)
            names, first, inverse = np.unique(
                labels, return_index=True, return_inverse=True
            )
            chronological = np.argsort(first)
            renumber = np.argsort(chronological)
            self._group_for_pos = renumber[inverse]
            order = np.argsort(self._group_for_pos, kind="stable")
            groups = np.split(order, np.cumsum(np.bincount(self._group_for_pos))[:-1])
            self._groups = dict(enumerate(groups))
            self.line_selector.addItems(names[chronological].tolist())
        self._loading = False
        self._refresh()

    def _legend(self, combo):
        name = combo.currentText()
        survey = self.survey
        unit = survey.units.get(name, "") if survey is not None else ""
        return f"{name} ({unit})" if unit else name

    def _forward_model(self):
        from ..potential_forward import open_profile_editor
        from ..engine.i18n import translator
        try:
            self._forward_editor = open_profile_editor(self, translator.language)
            if self._forward_editor is not None:
                self._forward_editor.show()
        except (ValueError, KeyError, TypeError, AttributeError, ImportError) as error:
            self.statistics_label.setText(str(error))

    def _axis(self, survey, indices):
        choice = self.horizontal_axis.currentIndex()
        if choice == 0:
            return np.asarray(survey.source_row)[indices].astype(float) + 1
        if choice == 1:
            kind, factor = crs_info(survey.crs)
            if kind != "projected":
                return np.full(len(indices), np.nan)
            dx = np.diff(np.asarray(survey.x, dtype=float)[indices])
            dy = np.diff(np.asarray(survey.y, dtype=float)[indices])
            steps = np.hypot(dx, dy) * factor
            return np.r_[0.0, np.cumsum(np.where(np.isfinite(steps), steps, 0))]
        source = (survey.fiducial, survey.x, survey.y)[choice - 2]
        return (
            np.asarray(source, dtype=float)[indices]
            if source is not None
            else np.full(len(indices), np.nan)
        )

    def _refresh(self):
        if self._loading:
            return
        survey = self.survey
        group = self.line_selector.currentIndex()
        self.previous.setEnabled(group > 0)
        self.next.setEnabled(0 <= group < self.line_selector.count() - 1)
        show_b = self.compare.isChecked()
        self.channel_b.setEnabled(show_b)
        self.scale_mode.setEnabled(show_b)
        self.comparison_statistics = None
        self.statistics_label.clear()
        if survey is None:
            return
        previous = self.current_state
        self.current_state = None
        self._cursor_pos = None
        self.cursor_label.setText(tr('Mueva el cursor sobre el perfil'))
        self._indices = self._groups.get(group, np.array([], dtype=int))
        self._x = (
            self._axis(survey, self._indices) if len(self._indices) else np.array([])
        )
        axis_index = np.flatnonzero(np.isfinite(self._x))
        self._pick_order = axis_index[np.argsort(self._x[axis_index], kind="stable")]
        self._pick_axis = self._x[self._pick_order]
        name_a, name_b = self.channel_a.currentText(), self.channel_b.currentText()
        self._a = a = (
            np.asarray(survey.channels[name_a], dtype=float)[self._indices]
            if name_a
            else None
        )
        self._b = b = (
            np.asarray(survey.channels[name_b], dtype=float)[self._indices]
            if show_b and name_b
            else None
        )
        mode = self.scale_mode.currentIndex()
        if a is not None and b is not None:
            if mode == 0:
                unit = survey.units.get(name_a, "").strip()
                if unit and unit == survey.units.get(name_b, "").strip():
                    paired = np.isfinite(a) & np.isfinite(b)
                    if paired.any():
                        difference = a[paired] - b[paired]
                        mean = float(difference.mean())
                        rms = float(
                            np.linalg.norm(difference) / np.sqrt(len(difference))
                        )
                        self.comparison_statistics = mean, rms
                        self.statistics_label.setText(
                            tr("view.difference", mean=f"{mean:.6g}", rms=f"{rms:.6g}", unit=unit)
                        )
                    else:
                        self.statistics_label.setText(
                            tr('Sin pares válidos para Media(A − B) y RMS(A − B)')
                        )
                else:
                    self.statistics_label.setText(
                        tr('Media y RMS requieren unidades declaradas e iguales.')
                    )
            elif mode == 2:
                mean_a = a[np.isfinite(a)]
                mean_b = b[np.isfinite(b)]
                a = a - mean_a.mean() if len(mean_a) else a
                b = b - mean_b.mean() if len(mean_b) else b
        if len(self._x) and not len(self._pick_axis):
            warning = (
                tr('La distancia métrica requiere CRS proyectado y declarado.')
                if self.horizontal_axis.currentIndex() == 1
                else tr('No hay valores para este eje.')
            )
            self.statistics_label.setText(
                " ".join(filter(None, [warning, self.statistics_label.text()]))
            )
        self._limits = (_range(a), _range(b)) if mode == 1 else (_range(a, b),) * 2
        self._traces = tuple(
            _Trace(self._x, array, survey.is_station_survey)
            if array is not None
            else None
            for array in (a, b)
        )
        self.fit_view()
        if previous is not None and previous.survey_id == survey.survey_id:
            self._set_row(previous.row, switch_group=False)

    def fit_view(self):
        self._x_range = _range(self._x)
        self.plot.refresh()

    def pick_x(self, x):
        if not len(self._pick_axis):
            return None
        right = int(np.searchsorted(self._pick_axis, x))
        right = min(right, len(self._pick_axis) - 1)
        left = max(0, right - 1)
        nearest = (
            left
            if abs(x - self._pick_axis[left]) <= abs(x - self._pick_axis[right])
            else right
        )
        self._update_cursor(int(self._pick_order[nearest]))
        self.cursor_synced.emit(self.current_state)
        return self.current_state

    def _update_cursor(self, local):
        survey = self.survey
        pos = self._indices[local]

        def value(array):
            return (
                float(array[local])
                if array is not None and np.isfinite(array[local])
                else None
            )

        self._cursor_pos = local
        state = CursorSyncState(
            survey.survey_id,
            int(survey.source_row[pos]),
            float(survey.x[pos]),
            float(survey.y[pos]),
            _label(survey.line, pos),
            _label(survey.station, pos),
            value(self._a),
            survey.units.get(self.channel_a.currentText(), ""),
            value(self._b),
            survey.units.get(self.channel_b.currentText(), "")
            if self._b is not None
            else "",
        )
        self.current_state = state
        pieces = [tr("view.row", value=state.row + 1)]
        for label, number, unit in (
            ("A", state.value_a, state.unit_a),
            ("B", state.value_b, state.unit_b),
        ):
            if label == "A" or self._b is not None:
                formatted = repr(number) if number is not None else "—"
                pieces.append(f"{label} {formatted} {unit}".strip())
        self.cursor_label.setText("  |  ".join(pieces))
        self.plot.update()

    def _set_row(self, row, *, switch_group):
        position = int(np.searchsorted(self._sorted_rows, row))
        if position == len(self._sorted_rows) or self._sorted_rows[position] != row:
            return
        source = self._source_order[position]
        group = int(self._group_for_pos[source])
        if group != self.line_selector.currentIndex():
            if not switch_group:
                return
            self.line_selector.setCurrentIndex(group)
        local = int(np.searchsorted(self._indices, source))
        self._update_cursor(local)

    def center_on_sample(self, state):
        self.set_sync_cursor(state)
        if state is None or self.current_state is None or self._cursor_pos is None:
            return
        if (
            self.current_state.survey_id != state.survey_id
            or self.current_state.row != state.row
        ):
            return
        coordinate = self._x[self._cursor_pos]
        if np.isfinite(coordinate):
            half_span = (self._x_range[1] - self._x_range[0]) / 2
            self._x_range = coordinate - half_span, coordinate + half_span
            self.plot.refresh()

    def set_sync_cursor(self, state):
        if state is None:
            self._cursor_pos = None
            self.current_state = None
            self.cursor_label.setText(tr('Mueva el cursor sobre el perfil'))
            self.plot.update()
            return
        index = self.survey_selector.findData(state.survey_id)
        if index >= 0:
            self.survey_selector.setCurrentIndex(index)
            self._set_row(state.row, switch_group=True)
