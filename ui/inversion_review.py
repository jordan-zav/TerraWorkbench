"""Presentation widgets for reviewing saved inversion diagnostics."""

import numpy as np
from qgis.core import QgsCoordinateReferenceSystem
from ..qgis_plugin.qgis_compat import event_point
from .profile_ticks import profile_ticks
from qgis.PyQt.QtCore import QPointF, QRectF, Qt, pyqtSignal
from qgis.PyQt.QtGui import QColor, QPainter, QPen, QPolygonF
from qgis.PyQt.QtWidgets import (
    QLabel, QWidget, QDialog, QVBoxLayout, QHBoxLayout, QTabWidget,
    QPushButton, QFileDialog, QTableWidget, QTableWidgetItem, QHeaderView,
)

from .i18n import inversion_property_label, translate
from ..terraworkbench_core.inversion_viewer import format_display, display_ticks


def fit_outcome(target_met, iteration_limit):
    parts = []
    if target_met is True:
        parts.append(translate("Fit target met"))
    elif target_met is False:
        parts.append(translate("Fit target unmet"))
    if iteration_limit:
        parts.append(translate("Iteration limit reached"))
    return " · ".join(parts) or translate("Fit status unavailable")


def coordinate_frame_label(value):
    """Keep CRS definitions in tooltips, with a readable identifier in tables."""
    if not value:
        return translate("Recorded coordinates; CRS not declared")
    crs = QgsCoordinateReferenceSystem(str(value))
    if crs.isValid():
        return crs.authid() or crs.description() or str(value)
    # Local engineering frames need not be registered in QGIS/PROJ.
    import re
    name = re.match(r'(?:LOCAL_CS|ENGCRS)\s*\[\s*"([^"]+)"', str(value))
    if name:
        return "Local: " + name.group(1)
    return str(value)


def review_rows(review):
    """Format inspection facts in the current interface language."""
    missing = "—"
    yes_no = {True: translate("Yes"), False: translate("No"), None: missing}

    def fmt(value):
        return missing if value is None else format_display(value)

    labels = {"": "", "gravity": translate("Gravity"), "magnetics": translate("Magnetics")}
    rows = [(translate("Outcome"), fit_outcome(review["target_met"], review["iteration_limit"]))]
    if review.get("data") is not None:
        rows.append((translate("Observation coordinate frame"),
                     coordinate_frame_label(review["data"].get("crs"))))
    if review["outer_convergence"] is not None:
        rows.append((translate("Joint solver convergence"), yes_no[review["outer_convergence"]]))
    rows.append((translate("Iterations completed / maximum"),
                 " / ".join(missing if review[key] is None else f"{review[key]:g}" for key in ("iterations", "iterations_requested"))))
    for name, wrms, chi, target in review["fits"]:
        rows.append((" · ".join(filter(None, (labels[name], translate("WRMS / χ / target χ")))),
                     f"{fmt(wrms)} / {fmt(chi)} / {fmt(target)}"))
    if not review["fits"]:
        rows.append((translate("WRMS / χ / target χ"), missing))
    for name, values in review["uncertainties"].items():
        rows.append((" · ".join(filter(None, (labels.get(name, name),
                                             translate("Uncertainty σ (min / median / max)")))),
                     " / ".join(map(fmt, values))))
    if not review["uncertainties"]:
        rows.append((translate("Uncertainty σ (min / median / max)"), missing))
    terrain = {"survey": translate("Survey terrain"),
               "flat": translate("Flat surface below the lowest receiver"),
               "mesh": translate("Supplied mesh and active-cell mask"),
               "recorded": translate("Recorded terrain surface")}
    treatment = {"input": translate("Input values used as supplied. No regional or median removed by this run."),
                 "supplied": translate("Supplied regional predictions subtracted before fitting")}
    regional_value = treatment.get(review["regional_treatment"], missing)
    if review["regional_channels"]:
        regional_value += " · " + " / ".join(labels[field] for field in review["regional_channels"])
    terrain_value = terrain.get(review["terrain"], missing)
    if review["terrain"] == "survey" and review["terrain_field"]:
        terrain_value += " · " + review["terrain_field"]
    rows.extend([
        (translate("Terrain"), terrain_value),
        (translate("Regional / median"), regional_value),
        (translate("Mesh and active cells"), f'{translate(review["mesh"]) if review["mesh"] else missing} · {review["active_cells"]:,} / {review["mesh_cells"]:,}'),
        (translate("Active cell sizes X × Y × Z (m), min / max"),
         " / ".join(" × ".join(map(fmt, review[key])) for key in ("minimum_cell", "maximum_cell"))),
        (translate("Requested depth / mesh vertical span (m)"),
         f'{fmt(review["requested_depth"])} / {fmt(review["mesh_depth"])}'),
    ])
    bounds = review["bounds"]
    if isinstance(bounds, dict):
        for field, values in bounds.items():
            rows.append((translate("Model bounds") + " · " + inversion_property_label(field),
                         " / ".join(map(fmt, values))))
    else:
        rows.append((translate("Model bounds"), " / ".join(map(fmt, bounds)) if bounds else missing))
    return rows


def review_tooltip(value):
    """Explain absent facts without filling historical exports with guesses."""
    if "—" in value or value == translate("Fit status unavailable"):
        return translate("Unavailable in the saved result or its metadata; this value cannot be inferred reliably.")
    return value


class ComparisonDiagnostics(QTabWidget):
    """One complete facts table; convergence plots have their own full-height tab."""

    def __init__(self, reviews, parent=None):
        super().__init__(parent)
        columns = [dict(review_rows(review)) for review in reviews]
        headings = list(dict.fromkeys(heading for column in columns for heading in column))
        self.table = QTableWidget(len(headings), 3, self)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
        self.table.verticalHeader().hide()
        self.table.setHorizontalHeaderLabels([translate("Diagnostics"), translate("Current result"), translate("Comparison result")])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        for row, heading in enumerate(headings):
            for col, value in enumerate([heading, *[column.get(heading, "—") for column in columns]]):
                item = QTableWidgetItem(value)
                item.setToolTip(review_tooltip(value))
                if col and heading == translate("Observation coordinate frame"):
                    item.setToolTip((reviews[col-1].get("data") or {}).get("crs") or review_tooltip(value))
                self.table.setItem(row, col, item)
        self.addTab(self.table, translate("Diagnostics"))
        plots = QWidget()
        layout = QHBoxLayout(plots)
        for review in reviews:
            layout.addWidget(ConvergencePlot(review["history"]) if review["history"] else
                             plain_label(translate("Convergence history not recorded")), 1)
        self.addTab(plots, translate("Convergence"))

    def hasHeightForWidth(self):
        # QTabWidget's wrapped-content estimate omits our reserved rows and
        # plots. Using it in QVBoxLayout can overlap the following colour bar.
        return False

    def fit_table(self):
        self.table.resizeRowsToContents()
        # Reserve the actual row heights at the current font and translation.
        height = self.table.verticalHeader().length()+self.table.horizontalHeader().height()+2*self.table.frameWidth()
        self.setFixedHeight(height+self.tabBar().height()+4)


class ConvergencePlot(QWidget):
    """Draw the stored objective history on independent, labeled linear axes."""

    def __init__(self, history, parent=None):
        super().__init__(parent)
        self.history = history
        self.setMinimumHeight(250)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        metrics = (("phi_d", translate("Data misfit (φd)"), "#2166ac"),
                   ("phi_m", translate("Regularization (φm)"), "#b2182b"))
        for index, (key, label, color) in enumerate(metrics):
            line = [(row["iteration"], row[key]) for row in self.history
                    if key in row and "iteration" in row and np.isfinite([row["iteration"], row[key]]).all()]
            if not line:
                continue
            x, y = np.asarray(line).T
            height = self.height() / 2
            rect = QRectF(76, index * height + 23, self.width() - 96, height - 53)
            x_low, x_high = int(x.min()), int(x.max())
            y_low, y_high = float(y.min()), float(y.max())
            if y_low == y_high:
                y_high += max(abs(y_high) * 0.05, 1e-12)
            painter.setPen(self.palette().text().color())
            painter.drawText(76, int(rect.top()) - 5, label)
            painter.drawRect(rect)
            for value, pos in ((y_low, rect.bottom()), (y_high, rect.top())):
                painter.drawText(QRectF(0, pos - 8, 72, 16), Qt.AlignmentFlag.AlignRight, format_display(value))
            painter.drawText(rect.adjusted(0, rect.height() + 4, 0, 22), Qt.AlignmentFlag.AlignLeft, str(x_low))
            if x_high != x_low:
                painter.drawText(rect.adjusted(0, rect.height() + 4, 0, 22), Qt.AlignmentFlag.AlignRight, str(x_high))
            painter.drawText(rect.adjusted(0, rect.height() + 4, 0, 22), Qt.AlignmentFlag.AlignHCenter, translate("Iteration"))
            points = QPolygonF([
                QPointF(rect.left() + (a - x_low) / max(x_high - x_low, 1) * rect.width(),
                        rect.bottom() - (b - y_low) / (y_high - y_low) * rect.height())
                for a, b in line
            ])
            painter.setPen(QPen(QColor(color), 2))
            painter.drawPolyline(points)
            if len(points) == 1:
                painter.drawEllipse(points[0], 3, 3)


class ColorBar(QWidget):
    """Show the ramp used by the QGIS renderer, including physical limits."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(54)
        self.items = []
        self.units = ""
        self.state = None

    def set_layer(self, layer):
        self.items = layer.renderer().shader().rasterShaderFunction().colorRampItemList() if layer else []
        self.units = layer.customProperty("TerraWorkbench/units", "") if layer else ""
        self.state = None
        if layer and self.items:
            from qgis.core import QgsColorRampShader
            from ..terraworkbench_core.inversion_viewer import ColorState
            renderer = layer.renderer()
            self.state = ColorState.from_shader(layer.customProperty("TerraWorkbench/property", ""),
                (renderer.classificationMin(), renderer.classificationMax()),
                [(i.value, i.color.name()) for i in self.items],
                discrete=renderer.shader().rasterShaderFunction().colorRampType() == QgsColorRampShader.Type.Discrete,
                logarithmic=bool(layer.customProperty("TerraWorkbench/logScale", False)), opacity=renderer.opacity())
        self.update()

    def set_state(self, state, units=""):
        self.state, self.units = state, units
        self.setToolTip(f"{format_display(state.limits[0])} … {format_display(state.limits[1])} {units}")
        self.update()

    def paintEvent(self, event):
        if not self.items and self.state is None:
            return
        from qgis.PyQt.QtGui import QLinearGradient

        painter = QPainter(self)
        metrics = painter.fontMetrics()
        margin = max(8, metrics.horizontalAdvance("-0.000") / 2)
        width = self.width() - 2*margin
        gradient = QLinearGradient(margin, 0, self.width() - margin, 0)
        if self.state is not None:
            low, high = self.state.limits
            positions = np.linspace(low, high, 256)
            colors = [QColor(*map(int, c[:3])) for c in self.state.rgba(positions)]
        else:
            low, high = self.items[0].value, self.items[-1].value
            positions, colors = [i.value for i in self.items], [i.color for i in self.items]
        for value, color in zip(positions, colors):
            gradient.setColorAt((value-low)/(high-low), color)
        painter.setPen(self.palette().text().color())
        painter.drawText(QRectF(margin, 0, width, 18), Qt.AlignmentFlag.AlignRight, self.units)
        painter.fillRect(QRectF(margin, 20, width, 10), gradient)
        from ..qgis_plugin.inversion_scene_image import layout_legend_ticks

        self.tick_rects = []
        logarithmic = bool(self.state and self.state.logarithmic)
        for x, left, text_width, label in layout_legend_ticks(
            low, high, metrics, margin, width, logarithmic=logarithmic, margin=margin,
        ):
            rect = QRectF(left, 35, text_width, 18)
            painter.drawLine(QPointF(x, 30), QPointF(x, 34))
            painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, label)
            self.tick_rects.append(rect)


def plain_label(value):
    label = QLabel(value)
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setWordWrap(True)
    return label





class SectionAxis(QWidget):
    """Distance or elevation ticks aligned to the rendered section viewport."""

    def __init__(self, canvas, elevation=False):
        super().__init__()
        self.canvas = canvas
        self.elevation = elevation
        self.origin = 0.
        self.ready = False
        self.exaggeration = 1.
        if elevation:
            self.setFixedWidth(89)
        else:
            self.setFixedHeight(46)
        canvas.extentsChanged.connect(self.update)

    def paintEvent(self, event):
        if not self.ready or self.canvas.extent().isEmpty():
            return
        extent = self.canvas.extent()
        painter = QPainter(self)
        painter.setPen(self.palette().text().color())
        if self.elevation:
            low = extent.yMinimum()/self.exaggeration
            span = extent.height()/self.exaggeration
            for value, label in profile_ticks(low, low + span, max(2, self.height() // 80)):
                fraction = (value - low) / span
                y = (1 - fraction) * self.height()
                painter.drawLine(self.width() - 5, int(y), self.width(), int(y))
                painter.drawText(QRectF(18, max(0., min(y-10, self.height()-20)), self.width() - 26, 20),
                                 Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight, label)
            painter.translate(12, self.height() / 2)
            painter.rotate(-90)
            painter.drawText(QRectF(-self.height() / 2, -12, self.height(), 18),
                             Qt.AlignmentFlag.AlignCenter, translate("Elevation (m)"))
        else:
            low = extent.xMinimum() - self.origin
            span = extent.width()
            for value, label in profile_ticks(low, low + span, max(2, self.width() // 100)):
                fraction = (value - low) / span
                x = fraction * self.width()
                painter.drawLine(int(x), 0, int(x), 5)
                left = max(0., min(x-38, self.width()-76))
                painter.drawText(QRectF(left, 7, 76, 18), Qt.AlignmentFlag.AlignCenter, label)
            painter.drawText(QRectF(0, 27, self.width(), 18), Qt.AlignmentFlag.AlignCenter, translate("Distance (m)"))


class HistogramPlot(QWidget):
    """Cell-count histogram with physical units; 2–98 percentiles available in Color."""

    limitsChanged = pyqtSignal(float, float)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.statistics = None
        self.limits = None
        self.dragging = None
        self.setMinimumHeight(68)
        self.setToolTip(translate("Drag the histogram limits"))

    def set_statistics(self, statistics):
        self.statistics = statistics
        self.update()

    def set_limits(self, limits):
        self.limits = limits
        self.update()

    def position(self, value):
        edges = self.statistics["edges"]
        lo, hi = edges[0], edges[-1]
        if np.all(edges > 0) and np.allclose(np.diff(np.log(edges)), np.diff(np.log(edges))[0]):
            value, lo, hi = np.log(max(value, lo)), np.log(lo), np.log(hi)
        return 12+(self.width()-24)*np.clip((value-lo)/(hi-lo), 0, 1)

    def mousePressEvent(self, event):
        if self.statistics is None or self.limits is None:
            return
        self.dragging = int(np.argmin([abs(event_point(event).x()-self.position(v)) for v in self.limits]))
        self.mouseMoveEvent(event)

    def mouseMoveEvent(self, event):
        if self.dragging is None:
            return
        edges = self.statistics["edges"]
        fraction = np.clip((event_point(event).x()-12)/max(self.width()-24, 1), 0, 1)
        logarithmic = np.all(edges > 0) and np.allclose(np.diff(np.log(edges)), np.diff(np.log(edges))[0])
        value = (np.exp(np.log(edges[0])+fraction*np.log(edges[-1]/edges[0])) if logarithmic else
                 edges[0]+fraction*(edges[-1]-edges[0]))
        limits = list(self.limits)
        other = limits[1-self.dragging]
        epsilon = (edges[-1]-edges[0])*1e-8
        limits[self.dragging] = min(value, other-epsilon) if self.dragging == 0 else max(value, other+epsilon)
        self.limitsChanged.emit(*limits)

    def mouseReleaseEvent(self, event):
        self.dragging = None

    def paintEvent(self, event):
        if self.statistics is None:
            p = QPainter(self)
            p.drawText(self.rect(),Qt.AlignmentFlag.AlignCenter,translate("NoData"))
            return
        p = QPainter(self)
        rect = QRectF(12, 24, self.width()-24, self.height()-50)
        counts = self.statistics["counts"]
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#3687a5"))
        for i, count in enumerate(counts):
            height = rect.height()*count/max(float(counts.max()), 1.)
            p.drawRect(QRectF(rect.left()+i*rect.width()/len(counts), rect.bottom()-height,
                              max(1., rect.width()/len(counts)-1), height))
        p.setPen(self.palette().text().color())
        p.drawText(QRectF(12, 0, self.width()-24, 22), translate("Histogram (cell count)"))
        low, high = self.statistics["edges"][[0,-1]]
        p.drawText(QRectF(12, self.height()-22, self.width()-24, 20), Qt.AlignmentFlag.AlignLeft, format_display(low))
        p.drawText(QRectF(12, self.height()-22, self.width()-24, 20), Qt.AlignmentFlag.AlignRight, format_display(high))
        if self.limits:
            p.setPen(QPen(QColor("#c34c1b"), 2))
            for value in self.limits:
                x = self.position(value)
                p.drawLine(QPointF(x, rect.top()), QPointF(x, rect.bottom()))
                p.setBrush(QColor("#c34c1b"))
                p.drawPolygon(QPolygonF([QPointF(x-5, rect.top()), QPointF(x+5, rect.top()), QPointF(x, rect.top()+7)]))


def export_widget(widget, path):
    """Export the actual Qt/QGIS widget including axes and legend, as PNG or SVG."""
    from pathlib import Path
    from qgis.PyQt.QtCore import QSize
    path = Path(path)
    if path.exists():
        raise FileExistsError(path)
    if path.suffix.lower() == ".svg":
        from qgis.PyQt.QtSvg import QSvgGenerator
        generator = QSvgGenerator()
        generator.setFileName(str(path))
        generator.setSize(QSize(widget.width(), widget.height()))
        generator.setViewBox(widget.rect())
        painter = QPainter(generator)
        widget.render(painter)
        painter.end()
    elif path.suffix.lower() == ".png":
        if not widget.grab().save(str(path)):
            raise OSError(translate("Cannot save image"))
    else:
        raise ValueError(translate("Choose PNG or SVG"))


class FitPlots(QWidget):
    """Saved observation maps on one scale, normalized residuals and parity plot."""

    def __init__(self, diagnostics, unit="", parent=None):
        super().__init__(parent)
        self.data, self.unit = diagnostics, unit
        self.crs_caption = "CRS: " + coordinate_frame_label(diagnostics.get("crs"))
        self.setToolTip(str(diagnostics.get("crs") or ""))
        self.setMinimumSize(640, 450)

    def paintEvent(self, event):
        from ..terraworkbench_core.inversion_viewer import ColorState
        from qgis.PyQt.QtGui import QLinearGradient
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), self.palette().base())
        ink = self.palette().text().color()
        d = self.data
        w, h = self.width(), self.height()

        def text(rect, value, alignment=Qt.AlignmentFlag.AlignCenter):
            p.setPen(ink)
            p.drawText(rect, alignment, value)

        def axes(rect, xlim, ylim, xlabel, ylabel, *, km=False):
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(ink)
            p.drawRect(rect)
            for limits, horizontal in ((xlim, True), (ylim, False)):
                for value in display_ticks(*limits, count=4):
                    fraction = (value-limits[0])/(limits[1]-limits[0])
                    label = f"{value:.3f}".rstrip("0").rstrip(".") if km else format_display(value, trailing=False)
                    if horizontal:
                        x = rect.left()+fraction*rect.width()
                        p.drawLine(QPointF(x, rect.bottom()), QPointF(x, rect.bottom()+4))
                        text(QRectF(x-35, rect.bottom()+5, 70, 18), label)
                    else:
                        y = rect.bottom()-fraction*rect.height()
                        p.drawLine(QPointF(rect.left()-4, y), QPointF(rect.left(), y))
                        text(QRectF(rect.left()-62, y-9, 55, 18), label, Qt.AlignmentFlag.AlignRight)
            text(QRectF(rect.left()-5, rect.bottom()+24, rect.width()+10, 20), xlabel)
            p.save()
            p.translate(rect.left()-65, rect.center().y())
            p.rotate(-90)
            text(QRectF(-rect.height()/2, -10, rect.height(), 20), ylabel)
            p.restore()

        # Coordinates in kilometres retain metre precision without scientific offsets.
        xy = d["xyz"][:, :2]/1000.
        lowxy, highxy = xy.min(axis=0), xy.max(axis=0)
        span = highxy-lowxy
        pad = np.maximum(span*.025, .001)
        lowxy, highxy = lowxy-pad, highxy+pad
        span = highxy-lowxy
        for i, (key, title) in enumerate((("observed", "Observed data"), ("predicted", "Predicted data"), ("residual", "Residual"))):
            column = w/3
            frame = QRectF(i*column+76, 32, column-98, h*.32)
            # Use the same true map aspect and ticks in all three panels.
            scale = min(frame.width()/span[0], frame.height()/span[1])
            rect = QRectF(frame.center().x()-span[0]*scale/2, frame.top(), span[0]*scale, span[1]*scale)
            text(QRectF(i*column, 4, column, 22), translate(title))
            axes(rect, (lowxy[0], highxy[0]), (lowxy[1], highxy[1]), "X (km)", "Y (km)", km=True)
            state = ColorState("", d["residual_limits"] if key == "residual" else d["limits"],
                               "diverging" if key == "residual" else "sequential")
            p.setPen(Qt.PenStyle.NoPen)
            for point, rgba in zip(xy, state.rgba(d[key])):
                p.setBrush(QColor(*map(int, rgba)))
                p.drawEllipse(QPointF(rect.left()+(point[0]-lowxy[0])*scale, rect.bottom()-(point[1]-lowxy[1])*scale), 2.8, 2.8)
            bar = QRectF(i*column+76, h*.32+82, column-98, 10)
            gradient = QLinearGradient(bar.left(), 0, bar.right(), 0)
            for pos, color in zip(np.linspace(0, 1, len(state.colors)), state.colors):
                gradient.setColorAt(float(pos), QColor(color))
            p.fillRect(bar, gradient)
            text(QRectF(bar.left(), bar.bottom()+2, bar.width(), 20), format_display(state.limits[0]), Qt.AlignmentFlag.AlignLeft)
            text(QRectF(bar.left(), bar.bottom()+2, bar.width(), 20), format_display(state.limits[1]), Qt.AlignmentFlag.AlignRight)
            text(QRectF(bar.left(), bar.bottom()+20, bar.width(), 18), self.unit)
        text(QRectF(20, h*.32+127, w-40, 22), self.crs_caption)
        top = max(h*.55, h*.32+215)
        height = h-top-62
        histogram = QRectF(76, top, w*.5-111, height)
        text(QRectF(20, top-52, w*.5-25, 22), translate("Normalized residuals (observed − predicted) / σ"))
        normalized = d["normalized"]
        if normalized is None:
            text(histogram, translate("Uncertainty not recorded"))
        else:
            bound = max(3., float(np.max(np.abs(normalized)))*1.05)
            counts, edges = np.histogram(normalized, bins=24, range=(-bound, bound))
            xref = np.linspace(-bound, bound, 401)
            expected = len(normalized)*np.diff(edges)[0]*np.exp(-xref*xref/2)/np.sqrt(2*np.pi)
            ymax = max(float(counts.max()), float(expected.max()), 1.)*1.12
            axes(histogram, (-bound, bound), (0., ymax), translate("Normalized residual"), translate("Count"))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#3687a5"))
            for i, count in enumerate(counts):
                bh = histogram.height()*count/ymax
                p.drawRect(QRectF(histogram.left()+i*histogram.width()/len(counts), histogram.bottom()-bh, histogram.width()/len(counts), bh))
            p.setPen(QPen(QColor("#bf3f35"), 2))
            p.drawPolyline(QPolygonF([QPointF(histogram.left()+(x+bound)/(2*bound)*histogram.width(), histogram.bottom()-y/ymax*histogram.height()) for x, y in zip(xref, expected)]))
            p.setPen(QPen(ink, 1, Qt.PenStyle.DashLine))
            p.drawLine(int(histogram.center().x()), int(histogram.top()), int(histogram.center().x()), int(histogram.bottom()))
            stats = (f"μ = {format_display(d['normalized_mean'])} · σ = {format_display(d['normalized_std'])} · "
                     f"χ²/N = {format_display(d['chi2_per_sample'])} · N(0,1)")
            text(QRectF(20, top-30, w*.5-25, 22), stats)
        rect = QRectF(w*.5+85, top, w*.5-115, height)
        lo, hi = d["limits"]
        axes(rect, (lo, hi), (lo, hi), translate("Observed data")+f" ({self.unit})", translate("Predicted data")+f" ({self.unit})")
        text(QRectF(w*.5+30, top-52, w*.5-40, 22), translate("Observed vs predicted"))
        r2 = "—" if d["r2"] is None else format_display(d["r2"])
        text(QRectF(w*.5+30, top-30, w*.5-40, 22), f"RMS = {format_display(d['rms'])} {self.unit} · R² = {r2}")
        p.setPen(QPen(QColor("#bf3f35"), 1.5, Qt.PenStyle.DashLine))
        p.drawLine(rect.bottomLeft(), rect.topRight())
        text(QRectF(rect.left()+5, rect.top()+4, rect.width()-10, 20), translate("1:1 reference"), Qt.AlignmentFlag.AlignLeft)
        p.setPen(QColor("#2166ac"))
        for observed, predicted in zip(d["observed"], d["predicted"]):
            p.drawEllipse(QPointF(rect.left()+(observed-lo)/(hi-lo)*rect.width(), rect.bottom()-(predicted-lo)/(hi-lo)*rect.height()), 2.2, 2.2)


class InversionReviewDialog(QDialog):
    """Nonmodal fit review and portable HTML report using the same recorded arrays."""

    def __init__(self, viewer):
        super().__init__(viewer)
        self.viewer = viewer
        self.review = viewer.review
        self.setWindowTitle(translate("Review inversion"))
        self.resize(1120, 850)
        layout = QVBoxLayout(self)
        self.tabs = QTabWidget()
        layout.addWidget(self.tabs, 1)
        self.plots = None
        diagnostics = self.review.get("data")
        if diagnostics is not None:
            unit = "mGal" if viewer.model.metadata.get("kind") == "gravity" or "density" in viewer.model.properties else "nT"
            self.plots = FitPlots(diagnostics, unit)
            self.tabs.addTab(self.plots, translate("Data fit"))
        else:
            self.tabs.addTab(plain_label(translate("No recorded observation and prediction arrays")), translate("Data fit"))
        self.tabs.addTab(viewer.review_contents(self.review), translate("Diagnostics"))
        self.export = QPushButton(translate("Export HTML report"))
        self.export.clicked.connect(lambda: self.export_html())
        layout.addWidget(self.export)
        layout.addWidget(plain_label(translate("Data fit alone does not establish model recovery or spatial resolution.")))

    def export_html(self, path=None):
        from pathlib import Path
        from html import escape
        import base64
        from qgis.PyQt.QtCore import QBuffer, QIODevice
        if path is None:
            path, _ = QFileDialog.getSaveFileName(self, translate("Export HTML report"), "", "HTML (*.html)")
        if not path:
            return
        try:
            rows = "".join(f"<tr><th>{escape(a)}</th><td>{escape(b)}</td></tr>" for a,b in review_rows(self.review))
            if self.plots is not None:
                d = self.plots.data
                for label, value in (("RMS", d["rms"]), ("R²", d["r2"]), ("μ", d["normalized_mean"]),
                                     ("σ", d["normalized_std"]), ("χ²/N", d["chi2_per_sample"])):
                    rows += f"<tr><th>{label}</th><td>{format_display(value) if value is not None else '—'}</td></tr>"
            images = []
            charts = [self.plots] if self.plots is not None else []
            if self.review["history"]:
                convergence = ConvergencePlot(self.review["history"])
                convergence.resize(1000, 350)
                charts.append(convergence)
            for chart in charts:
                buffer = QBuffer()
                buffer.open(QIODevice.OpenModeFlag.WriteOnly)
                chart.grab().save(buffer, "PNG")
                encoded = base64.b64encode(bytes(buffer.data())).decode("ascii")
                images.append('<img alt="'+escape(translate("Data fit"))+'" src="data:image/png;base64,'+encoded+'">')
            title = escape(translate("Review inversion"))
            note = escape(translate("Data fit alone does not establish model recovery or spatial resolution."))
            html = f'<!doctype html><html><meta charset="utf-8"><title>{title}</title><style>body{{font:15px sans-serif;margin:2em;max-width:1200px}}th,td{{text-align:left;padding:.4em;border-bottom:1px solid #ccc}}img{{width:100%;height:auto}}footer{{font-size:12px}}</style><h1>{title}</h1><p>{escape(str(self.viewer.path))}</p><table>{rows}</table>'+"".join(images)+f'<footer>{note}</footer></html>'
            with Path(path).open("x", encoding="utf-8") as stream:
                stream.write(html)
            return str(path)
        except OSError as error:
            from .host_errors import host_error
            self.viewer.status.setText(host_error(error))
