"""Docked model viewer with a separate local-axis canvas for vertical sections."""

from pathlib import Path
import json
import uuid

import numpy as np
from qgis.PyQt.QtCore import Qt, QTimer, QEvent
from qgis.PyQt.QtWidgets import (
    QDockWidget, QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QComboBox,
    QDoubleSpinBox, QSlider, QLabel, QFileDialog, QCheckBox,
    QDialog, QFormLayout, QGridLayout, QScrollArea, QTabWidget, QSplitter,
)
from qgis.core import (
    QgsCoordinateReferenceSystem, QgsCoordinateTransform, QgsProject,
    QgsApplication, QgsTask, QgsRasterLayer, QgsRectangle, Qgis,
)
from qgis.gui import QgsMapCanvas, QgsMapToolEmitPoint, QgsMapToolIdentify, QgsRubberBand
from qgis.PyQt.QtGui import QColor

from ..qgis_plugin.qgis_compat import event_point, flags_without
from .host_errors import host_error
from .i18n import translate, inversion_property_label, language, text
from .inversion_transect import CAPTIONS, create_transect_widget
from .inversion_review import (
    ColorBar, ConvergencePlot, ComparisonDiagnostics, SectionAxis,
    fit_outcome, plain_label, review_rows, review_tooltip,
)
from ..terraworkbench_core.inversion_viewer import (
    inversion_review, load_fit_diagnostics, load_inversion_result, property_color_limits, read_processing_review,
    display_statistics, section_coordinates, section_distance, section_table,
    ColorState, format_display, section_exaggeration, default_color_limits,
)
from ..qgis_plugin.processing_history import full_paths
from ..qgis_plugin.inversion_layers import (
    write_section, write_section_data, load_section, add_section, style_section, result_group, load_observations,
    unique_section_path, update_profile_trace,
)


def create_result_offer(iface, path, callback):
    """Build the host's nonmodal completion message with an explicit open button."""
    bar = iface.messageBar()
    item = bar.createMessage(translate("Inversion result ready"))
    try:
        result = Path(path)
        summary = read_processing_review(result.parent, joint=result.name == "joint_inversion_model.npz")
        solver = summary.get("solver_diagnostics", {})
    except (OSError, json.JSONDecodeError):
        solver = {}
    if solver:
        item.layout().addWidget(plain_label(fit_outcome(
            solver.get("target_reached", solver.get("unit_weighted_rms_met")),
            solver.get("iteration_limit_reached"))))
    button = QPushButton(translate("Open in inversion viewer"), item)
    button.clicked.connect(lambda: callback(str(path)))
    item.layout().addWidget(button)
    bar.pushWidget(item)
    return bar, item


class CompactValueSpinBox(QDoubleSpinBox):
    """Keep numeric precision while displaying ordinary values without zero padding."""

    def textFromValue(self, value):
        # Editing retains all stored decimals; the resting view is compact.
        if self.hasFocus():
            return super().textFromValue(value)
        if getattr(self, "display_precision", 6) == 3:
            return format_display(value).replace(".", self.locale().decimalPoint())
        if 1e3 <= abs(value) < 1e9:
            # Projected coordinates: plain metres, without exponent or thousands separators.
            text = format(value, ".3f").rstrip("0").rstrip(".")
            return text.replace(".", self.locale().decimalPoint())
        return self.locale().toString(value, "g", getattr(self,"display_precision",6))

    def focusInEvent(self, event):
        super().focusInEvent(event)
        self.lineEdit().setText(super().textFromValue(self.value()))
        self.selectAll()

    def focusOutEvent(self, event):
        super().focusOutEvent(event)
        self.lineEdit().setText(self.textFromValue(self.value()))
        self.setToolTip(format(self.value(), ".17g"))


def activate_profile_trace(project, active):
    """Show only the current section trace, including across reopened results."""
    for layer in project.mapLayers().values():
        if layer.customProperty("TerraWorkbench/profilePlane"):
            node = project.layerTreeRoot().findLayer(layer.id())
            if node is not None:
                node.setItemVisibilityChecked(layer.id() == active.id())


def cancel_task(task):
    """QGIS owns task wrappers and may delete a queued task during cancellation."""
    from qgis.PyQt import sip
    if task is not None and not sip.isdeleted(task):
        task.cancel()


class SectionMapTool(QgsMapToolEmitPoint):
    """Collect survey-coordinate vertices and restore the previous map tool."""

    def __init__(self, viewer, line=False):
        super().__init__(viewer.iface.mapCanvas())
        self.viewer, self.line = viewer, line
        self.previous = self.canvas().mapTool()
        self.points = []
        self.band = QgsRubberBand(self.canvas())
        self.band.setColor(QColor("#e65100"))
        self.band.setWidth(2)

    def canvasReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.RightButton:
            self.finish()
            return
        self.add_vertex(self.toMapCoordinates(event_point(event)))

    def add_vertex(self, point):
        """Transform a map vertex to survey coordinates without desktop input."""
        self.band.addPoint(point)
        transform = QgsCoordinateTransform(
            self.canvas().mapSettings().destinationCrs(),
            QgsCoordinateReferenceSystem(self.viewer.model.crs), QgsProject.instance())
        point = transform.transform(point)
        self.points.append([point.x(), point.y()])
        if not self.line:
            self.viewer.x.setValue(point.x())
            self.viewer.y.setValue(point.y())
            self.viewer.stop_pick()
            plane = "yz" if self.viewer.vertical_plane == "yz" else "xz"
            self.viewer.render_section(plane)

    def finish(self):
        """Complete a captured polyline through the same API as right-click."""
        points = list(self.points)
        self.viewer.stop_pick()
        if self.line and len(points) >= 2:
            self.viewer.render_section("line", polyline=points)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.viewer.stop_pick()

    def dispose(self):
        self.band.reset()
        self.canvas().scene().removeItem(self.band)
        if self.canvas().mapTool() is self:
            self.canvas().unsetMapTool(self)
            if self.previous:
                self.canvas().setMapTool(self.previous)
        self.deleteLater()


class ResidualMapTool(QgsMapToolIdentify):
    """Identify a residual feature at the clicked location."""

    def __init__(self, viewer):
        super().__init__(viewer.iface.mapCanvas())
        self.viewer = viewer
        self.previous = self.canvas().mapTool()

    def canvasReleaseEvent(self, event):
        layers = [layer for layer in self.viewer.observation_layers
                  if layer.customProperty("TerraWorkbench/observationField") == "residual"]
        active = self.viewer.iface.activeLayer() if hasattr(self.viewer.iface, "activeLayer") else None
        if active in layers:
            layers = [active]
        matches = self.identify(event_point(event).x(), event_point(event).y(), layers, QgsMapToolIdentify.IdentifyMode.TopDownStopAtFirst)
        if matches:
            hit = matches[0]
            hit.mLayer.selectByIds([hit.mFeature.id()])

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.viewer.stop_pick()

    def dispose(self):
        if self.canvas().mapTool() is self:
            self.canvas().unsetMapTool(self)
            if self.previous:
                self.canvas().setMapTool(self.previous)
        self.deleteLater()


class TransectMapTool(QgsMapToolEmitPoint):
    """Capture a survey CRS polyline for the linked transect tab."""

    def __init__(self, viewer, on_trace=None):
        super().__init__(viewer.iface.mapCanvas())
        self.viewer = viewer
        self.on_trace = on_trace or viewer.transect.set_polyline
        self.previous = self.canvas().mapTool()
        self.points = []
        self.band = QgsRubberBand(self.canvas())
        self.band.setColor(QColor("#e65100"))
        self.band.setWidth(2)

    def canvasReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.RightButton:
            self.finish()
            return
        point = self.toMapCoordinates(event_point(event))
        transform = QgsCoordinateTransform(
            self.canvas().mapSettings().destinationCrs(),
            QgsCoordinateReferenceSystem(self.viewer.model.crs), QgsProject.instance())
        try:
            survey = transform.transform(point)
        except RuntimeError as error:
            self.viewer.status.setText(host_error(error))
            return
        self.band.addPoint(point)
        self.points.append([survey.x(), survey.y()])

    def finish(self):
        points = list(self.points)
        self.viewer.stop_pick()
        if len(points) >= 2:
            self.on_trace(points)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.viewer.stop_pick()

    def dispose(self):
        self.band.reset()
        self.canvas().scene().removeItem(self.band)
        if self.canvas().mapTool() is self:
            self.canvas().unsetMapTool(self)
            if self.previous:
                self.canvas().setMapTool(self.previous)
        self.deleteLater()


class InversionViewerDock(QDockWidget):
    """Open saved results, select properties and explore exact cell sections."""

    def __init__(self, iface, parent=None, *, recipe_callback=None):
        super().__init__(translate("Inversion viewer"), parent)
        self.recipe_callback = recipe_callback
        from .quantities import quantity_help
        self.setToolTip(quantity_help())
        self.scene_dialogs = []
        self.disposed = False
        self.setObjectName("TerraWorkbenchInversionViewer")
        self.iface, self.model, self.tool = iface, None, None
        self.layers, self.observation_layers = {}, []
        self.profile_trace = None
        self.vertical_preview = None
        self.vertical_plane, self.last_line = "xz", None
        self.group = None
        self.path = None
        self.review_button = QPushButton(translate("Review inversion"))
        self.compare_button = QPushButton(translate("Compare variants"))
        self.review_button.setEnabled(False)
        self.compare_button.setEnabled(False)
        self.output = None
        self.section_tasks = {}
        self.load_task = self.comparison_task = None
        self.section_generation = {}
        self.sections = {}
        self.color_states = {}
        self.applying_palette = False
        self.pending_palette_layer = None
        self.palette_timer = QTimer(self)
        self.palette_timer.setSingleShot(True)
        self.palette_timer.timeout.connect(self.adopt_palette)
        widget = QWidget(self)
        layout = QVBoxLayout(widget)
        root = QWidget(self)
        root_layout = QVBoxLayout(root)
        root_layout.setContentsMargins(4, 4, 4, 4)
        self.splitter = QSplitter(Qt.Orientation.Vertical)
        root_layout.addWidget(self.splitter, 1)
        self.tabs = QTabWidget()
        self.splitter.addWidget(self.tabs)
        def tab(title, body=None):
            body = body or QWidget()
            page = QScrollArea()
            page.setWidgetResizable(True)
            page.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            page.setFrameShape(QScrollArea.Shape.NoFrame)
            page.setWidget(body)
            self.tabs.addTab(page, translate(title))
            return QVBoxLayout(body) if body.layout() is None else body.layout()
        tab("Model", widget)
        from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
        from qgis.PyQt import QtWidgets
        from ..terraworkbench_core import api as core_api
        self.transect = create_transect_widget(
            QtWidgets, FigureCanvasQTAgg, core_api, language=language(),
            parent=self, on_cursor=self.show_transect_cursor)
        self.transect.action_buttons["Capture"].hide()
        locale = {"en": 0, "es": 1, "pt": 2}.get(language(), 0)
        self.tabs.addTab(self.transect, CAPTIONS["Transect"][locale])
        self.transect_pick_button = QPushButton(
            ("Capture transect on QGIS map", "Capturar transecto en mapa QGIS",
             "Capturar transecto no mapa QGIS")[locale], self.transect)
        self.transect.controls_panel.layout().insertWidget(1, self.transect_pick_button)
        self.transect_pick_button.clicked.connect(self.start_transect_pick)
        self.setWidget(root)
        self.setMinimumWidth(360)
        self.choose = QPushButton(translate("Choose inversion result"))
        self.choose.clicked.connect(self.choose_result)
        choose_row = QHBoxLayout()
        choose_row.addWidget(self.choose)
        choose_row.addStretch()
        layout.addLayout(choose_row)
        self.cancel_button = QPushButton(translate("Cancel"))
        self.cancel_button.clicked.connect(self.cancel_sections)
        self.cancel_button.hide()
        root_layout.addWidget(self.cancel_button)
        self.result_label = QLabel(text(
            "Choose the NPZ model saved by an inversion to view its sections and diagnostics.",
            "Elige el modelo NPZ que guardó la inversión para ver sus secciones y diagnósticos.",
            "Escolha o modelo NPZ salvo pela inversão para ver suas seções e diagnósticos.",
        ))
        self.result_label.setWordWrap(True)
        layout.addWidget(self.result_label)
        from .processing_history_dialog import history_label

        self.history_button = QPushButton(history_label())
        self.history_button.setEnabled(False)
        self.history_button.clicked.connect(self.show_processing_history)
        choose_row.insertWidget(1, self.history_button)
        self.three_d = QPushButton(translate("View in 3D"))
        self.three_d.setEnabled(False)
        for button in (self.three_d, self.review_button, self.compare_button):
            button.setToolTip(translate("Load an inversion result first"))
        self.three_d.clicked.connect(self.show_3d)
        row = QHBoxLayout()
        row.addWidget(self.three_d)
        for button, callback in ((self.review_button, self.show_review), (self.compare_button, self.choose_variant)):
            row.addWidget(button)
            button.clicked.connect(callback)
        row.addStretch()
        layout.addLayout(row)
        self.property = QComboBox()
        property_form = QFormLayout()
        property_form.addRow(text("Model property", "Propiedad del modelo", "Propriedade do modelo"), self.property)
        layout.addLayout(property_form)
        self.property.currentIndexChanged.connect(self.property_changed)
        layout.addStretch()
        layout = tab("Slice")
        self.mode = QComboBox()
        self.mode.addItems([translate("Depth below mesh top (m)"), translate("Elevation (m)")])
        layout.addWidget(self.mode)
        self.level = self.spin()
        layout.addWidget(self.level)
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(0, 1000)
        self.depth_label = QLabel(translate("Depth below mesh top (m)"))
        layout.addWidget(self.depth_label)
        layout.addWidget(self.slider)
        row = QHBoxLayout()
        self.previous_depth = QPushButton(translate("Previous depth"))
        self.next_depth = QPushButton(translate("Next depth"))
        self.play = QPushButton(translate("Animate"))
        self.play.setToolTip(translate("Play depths"))
        self.play.setCheckable(True)
        for button in (self.previous_depth, self.play, self.next_depth):
            row.addWidget(button)
        layout.addLayout(row)
        self.previous_depth.clicked.connect(lambda: self.step_depth(-1))
        self.next_depth.clicked.connect(lambda: self.step_depth(1))
        self.animation = QTimer(self)
        self.animation.setInterval(650)
        self.animation.timeout.connect(self.advance_depth)
        self.play.toggled.connect(lambda active: self.animation.start() if active else self.animation.stop())
        self.export_raster = QPushButton(translate("Export horizontal GeoTIFF"))
        self.export_raster.clicked.connect(lambda: self.export_horizontal())
        layout.addWidget(self.export_raster)
        self.resolution = self.spin()
        self.resolution.setRange(0., 1e9)
        row = QHBoxLayout()
        row.addWidget(QLabel(translate("Pixel spacing (m; 0 = native)")))
        row.addWidget(self.resolution)
        layout.addLayout(row)
        self.resolution.valueChanged.connect(self.queue_horizontal)
        self.mode.currentIndexChanged.connect(self.change_level_mode)
        self.level.valueChanged.connect(self.level_changed)
        self.slider.valueChanged.connect(self.slider_changed)
        layout.addStretch()
        layout = tab("Section")
        self.x, self.y = self.spin(), self.spin()
        for label, spin, plane in (("X (m)", self.x, "yz"), ("Y (m)", self.y, "xz")):
            row = QHBoxLayout()
            row.addWidget(QLabel(label))
            row.addWidget(spin)
            button = QPushButton(plane.upper())
            button.clicked.connect(lambda checked=False, p=plane: self.render_section(p))
            row.addWidget(button)
            layout.addLayout(row)
        row = QHBoxLayout()
        for title, line in ((translate("Pick map point"), False), (translate("Draw section line"), True)):
            button = QPushButton(title)
            button.clicked.connect(lambda checked=False, value=line: self.start_pick(value))
            row.addWidget(button)
        layout.addLayout(row)
        self.export_image = QPushButton(translate("Export section PNG / SVG"))
        self.export_image.clicked.connect(lambda: self.export_section_image())
        layout.addWidget(self.export_image)
        self.export_csv = QPushButton(translate("Export section CSV"))
        self.export_csv.clicked.connect(lambda: self.export_section_csv())
        layout.addWidget(self.export_csv)
        layout.addStretch()
        layout = tab("Color")
        layout.setContentsMargins(3, 3, 3, 3)
        layout.setSpacing(2)
        self.automatic = QCheckBox(translate("Automatic color limits"))
        self.automatic.setToolTip(translate("Automatic: percentiles 2–98 %; signed MVI: ±P98 of absolute values. Outliers saturate."))
        self.automatic.setChecked(True)
        self.minimum, self.maximum = self.spin(), self.spin()
        self.minimum.display_precision = self.maximum.display_precision = 3
        row = QHBoxLayout()
        row.addWidget(self.automatic)
        self.minimum.setToolTip(translate("Color minimum / maximum"))
        self.maximum.setToolTip(translate("Color minimum / maximum"))
        row.addWidget(self.minimum)
        row.addWidget(self.maximum)
        layout.addLayout(row)
        apply = QPushButton(translate("Apply color limits"))
        apply.clicked.connect(self.apply_colors)
        self.ramp = QComboBox()
        for title, key in (("Sequential", "sequential"), ("Diverging", "diverging"), ("Electrical", "electrical"),
                           ("Geophysical", "classic"), ("Custom", "custom")):
            self.ramp.addItem(translate(title), key)
        self.log_scale = QCheckBox(translate("Log scale (positive amplitudes)"))
        row = QHBoxLayout()
        row.addWidget(self.ramp, 1)
        row.addWidget(self.log_scale)
        layout.addLayout(row)
        self.opacity = QSlider(Qt.Orientation.Horizontal)
        self.opacity.setRange(0, 100)
        self.opacity.setValue(100)
        row = QHBoxLayout()
        row.addWidget(QLabel(translate("Opacity (%)")))
        row.addWidget(self.opacity, 1)
        self.opacity_label = QLabel("100 %")
        row.addWidget(self.opacity_label)
        layout.addLayout(row)
        self.percentiles = QPushButton(translate("Use percentiles 2–98 %"))
        self.percentiles.clicked.connect(self.robust_colors)
        from .inversion_review import HistogramPlot
        self.histogram = HistogramPlot()
        layout.addWidget(self.histogram, 1)
        self.histogram.limitsChanged.connect(self.histogram_limits)
        self.ramp.currentIndexChanged.connect(self.apply_colors)
        self.log_scale.toggled.connect(self.apply_colors)
        self.opacity.valueChanged.connect(self.apply_colors)
        self.automatic.toggled.connect(self.apply_colors)
        self.georamp_target = QComboBox()
        self.georamp_target.addItems([translate("Horizontal map colors"), translate("Vertical section colours")])
        self.georamp_target.hide()
        georamp = QPushButton(translate("Adjust colours (GeoRamp)"))
        georamp.setToolTip(georamp.text())
        georamp.setText("GeoRamp")
        apply.setToolTip(apply.text())
        apply.setText(translate("Apply"))
        self.percentiles.setToolTip(self.percentiles.text())
        self.percentiles.setText("2–98 %")
        georamp.clicked.connect(self.adjust_georamp)
        row = QHBoxLayout()
        row.addWidget(self.percentiles)
        row.addWidget(apply)
        row.addWidget(georamp)
        layout.addLayout(row)
        self.map_colors = ColorBar()
        layout.addWidget(self.map_colors)
        layout = tab("Data")
        self.observations = QCheckBox(translate("Show observations and residuals (CSV)"))
        self.observations.toggled.connect(self.show_observations)
        layout.addWidget(self.observations)
        self.inspect = QPushButton(translate("Pick residual on map"))
        self.inspect.clicked.connect(self.start_residual_pick)
        layout.addWidget(self.inspect)
        self.observation_label = plain_label("")
        self.observation_label.setMinimumHeight(3 * self.observation_label.fontMetrics().lineSpacing())
        self.observation_label.hide()
        layout.addWidget(self.observation_label)
        layout.addStretch()
        self.section_panel = QWidget()
        self.splitter.addWidget(self.section_panel)
        layout = QVBoxLayout(self.section_panel)
        layout.setContentsMargins(0, 0, 0, 0)
        self.section_label = QLabel(translate("Vertical section — local distance / elevation (m)"))
        self.section_label.setWordWrap(True)
        layout.addWidget(self.section_label)
        row = QHBoxLayout()
        self.section_auto = QCheckBox(translate("Fit section to panel"))
        self.section_auto.setChecked(True)
        self.section_ve = self.spin()
        self.section_ve.setRange(.01, 10000.)
        self.section_ve.setValue(1.)
        self.section_ve.setSuffix(" ×")
        self.section_ve.display_precision = 3
        self.section_ve.setToolTip(translate("Vertical exaggeration"))
        row.addWidget(self.section_auto)
        row.addWidget(QLabel(translate("Vertical exaggeration")))
        row.addWidget(self.section_ve)
        layout.addLayout(row)
        self.canvas = QgsMapCanvas(widget)
        self.canvas.setMinimumSize(160, 180)
        self.canvas.setCanvasColor(QColor("white"))
        self.canvas.installEventFilter(self)
        self.section_fit_timer = QTimer(self)
        self.section_fit_timer.setSingleShot(True)
        self.section_fit_timer.setInterval(80)
        self.section_fit_timer.timeout.connect(self.fit_vertical_section)
        self.section_auto.toggled.connect(self.fit_vertical_section)
        self.section_ve.editingFinished.connect(self.manual_section_exaggeration)
        section = QHBoxLayout()
        self.elevation_axis = SectionAxis(self.canvas, elevation=True)
        section.addWidget(self.elevation_axis)
        section.addWidget(self.canvas, 1)
        layout.addLayout(section, 1)
        axis_row = QHBoxLayout()
        axis_row.setContentsMargins(0, 0, 0, 0)
        axis_row.addSpacing(self.elevation_axis.width())
        self.distance_axis = SectionAxis(self.canvas)
        axis_row.addWidget(self.distance_axis)
        layout.addLayout(axis_row)
        self.section_colors = ColorBar()
        layout.addWidget(self.section_colors)
        self.tabs.removeTab(self.tabs.indexOf(self.transect))
        self.tabs.addTab(self.transect, CAPTIONS["Transect"][locale])
        self.readout = QLabel(translate("Move over map or section to inspect a cell"))
        self.readout.setWordWrap(True)
        root_layout.addWidget(self.readout)
        self.status = QLabel()
        self.status.setWordWrap(True)
        root_layout.addWidget(self.status)
        self.tabs.currentChanged.connect(self._show_section_preview)
        self.splitter.setSizes([310, 450])
        from qgis.gui import QgsVertexMarker
        self.map_marker = QgsVertexMarker(self.iface.mapCanvas())
        self.section_marker = QgsVertexMarker(self.canvas)
        for marker in (self.map_marker, self.section_marker):
            marker.setIconType(QgsVertexMarker.IconType.ICON_CROSS)
            marker.setColor(QColor("#111111"))
            marker.setIconSize(16)
            marker.setPenWidth(2)
            marker.hide()
        self.iface.mapCanvas().xyCoordinates.connect(self.probe_map)
        self.iface.mapCanvas().xyCoordinates.connect(self.probe_transect_map)
        self.canvas.xyCoordinates.connect(self.probe_section)
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(160)
        self.timer.timeout.connect(lambda: self.render_section("xy"))
        # Native 3D render jobs still reference project vector layers. Release
        # the views before QGIS deletes those layers, including during read().
        QgsProject.instance().aboutToBeCleared.connect(self.project_cleared)

    @staticmethod
    def spin():
        """Use metre/SI ranges without truncating small susceptibility values."""
        spin = CompactValueSpinBox()
        spin.setDecimals(17)
        spin.setRange(-1e12, 1e12)
        spin.setMinimumWidth(85)
        spin.setMaximumWidth(150)
        spin.valueChanged.connect(lambda value: spin.setToolTip(format(value, ".17g")))
        return spin

    def choose_result(self):
        """Open one self-contained inversion NPZ."""
        path, _ = QFileDialog.getOpenFileName(self, translate("Choose inversion result"), "", "NPZ (*.npz)")
        if path:
            self.open_result_async(path)

    def open_result_async(self, path, manifest=None):
        """User-facing entry: decompress NPZ and read review metadata off-thread."""
        if self.load_task:
            previous, self.load_task = self.load_task, None
            cancel_task(previous)
        source = Path(path)
        folder = source if source.is_dir() else source.parent
        def work(task):
            model = load_inversion_result(source, manifest)
            if task.isCanceled():
                return None
            review = inversion_review(model, folder)
            return model, review
        # QgsTaskWrapper passes only the error on cancellation. Its virtual
        # finished hook owns completion; a taskTerminated lambda can outlive
        # its Python closure when a queued task is deleted by the manager.
        def finished(error, prepared=None):
            if self.load_task is not task:
                return
            self.load_task = None
            self.update_busy()
            if task.isCanceled() or prepared is None or error:
                if error:
                    self.status.setText(host_error(error))
                return
            self.open_result(source, manifest, prepared=prepared)
        task = QgsTask.fromFunction(translate("Inversion viewer"), work, on_finished=finished)
        self.load_task = task
        self.update_busy()
        QgsApplication.taskManager().addTask(task)
        return True

    def open_result(self, path, manifest=None, prepared=None):
        """Load a result without changing source artifacts or recomputing inversion."""
        try:
            model = prepared[0] if prepared else load_inversion_result(path, manifest)
            path = Path(path)
            folder = path if path.is_dir() else path.parent
            review = prepared[1] if prepared else inversion_review(model, folder)
            for dialog in self.scene_dialogs:
                dialog.dispose()
            self.scene_dialogs.clear()
            self.stop_pick()
            self.timer.stop()
            self.play.setChecked(False)
            self.cancel_sections()
            self.section_tasks.clear()
            self.comparison_task = None
            self.update_busy()
            self.sections.clear()
            self.color_states.clear()
            self.observations.setChecked(False)
            self.model, self.path, self.folder, self.review = model, path, folder, review
            self.manifest = manifest
            transect_fit_data, survey_fits = None, {}
            try:
                if model.metadata.get("kind") == "joint":
                    for survey in ("gravity", "magnetics"):
                        fit = load_fit_diagnostics(folder, model_crs=model.crs, survey=survey)
                        if fit is not None:
                            survey_fits[survey] = fit
                if not survey_fits:
                    transect_fit_data = load_fit_diagnostics(folder, model_crs=model.crs)
            except (ValueError, OSError) as error:
                self.status.setText(host_error(error))
            self.transect.set_result(model, transect_fit_data,
                                     next(iter(model.properties)), folder, survey_fits=survey_fits)
            self.history_button.setEnabled(True)
            # Persist from the first render, even before the project has a name.
            # Moving the result folder together with a relative-path QGIS project
            # preserves these sources without QGIS temporary files.
            self.output = folder / "viewer-sections" / uuid.uuid4().hex
            self.output.mkdir(parents=True, exist_ok=False)
            self.review_button.setEnabled(True)
            self.compare_button.setEnabled(True)
            self.three_d.setEnabled(True)
            for button in (self.three_d, self.review_button, self.compare_button):
                button.setToolTip("")
            self.observation_label.hide()
            self.layers, self.observation_layers = {}, []
            self.profile_trace = None
            self.group = result_group(self.folder.name, source=self.path, iface=self.iface)
            outcome = fit_outcome(self.review["target_met"], self.review["iteration_limit"])
            self.result_label.setText(f"{self.folder.name} / {self.path.name}\n{outcome}")
            self.result_label.setToolTip(str(self.path))
            self.property.blockSignals(True)
            self.property.clear()
            for key in model.properties:
                self.property.addItem(f"{inversion_property_label(key)} ({model.units[key]})", key)
            self.property.blockSignals(False)
            self.x.setValue(float(model.centers[:, 0].mean()))
            self.y.setValue(float(model.centers[:, 1].mean()))
            self.change_level_mode()
            initial_z = float(np.median(np.unique(model.centers[model.active, 2])))
            self.level.setValue(float(model.bounds[1, 2] - initial_z) if self.mode.currentIndex() == 0 else initial_z)
            self.reset_color_limits()
            self.show()
            self.render_section("xy")
            self.render_section("xz")
            project = QgsProject.instance()
            project.writeEntry(
                "TerraWorkbench", "inversionResult",
                project.pathResolver().writePath(str(self.path.resolve())),
            )
            return True
        except Exception as error:
            self.status.setText(translate("Cannot display result: {error}").format(error=host_error(error)))
            return False
        return True

    def change_level_mode(self):
        """Switch explicitly between mesh-top depth and absolute elevation."""
        if self.model is None:
            return
        low, high = self.model.bounds[:, 2]
        margin = self.model.widths[:, 2].min() / 2
        z = self.sections["xy"][1] if "xy" in self.sections else None
        self.level.blockSignals(True)
        self.level.setRange(float(margin), float(high-low-margin)) if self.mode.currentIndex() == 0 else self.level.setRange(float(low+margin), float(high-margin))
        if z is not None:
            self.level.setValue(float(high-z) if self.mode.currentIndex() == 0 else float(z))
        self.level.blockSignals(False)
        self.queue_horizontal()
        self.level_changed()

    def show_3d(self, *, drape=None):
        from ..qgis_plugin.inversion_viewer_service import open_inversion_3d

        return open_inversion_3d(self, drape=drape)

    def property_changed(self):
        """Refresh all visible section properties and their physical color limits."""
        if self.model is None or self.property.currentData() is None:
            return
        self.transect.key = self.property.currentData()
        if self.transect.polyline is not None:
            self.transect.apply()
        self.reset_color_limits()
        self.queue_horizontal()
        selected = self.vertical_plane
        planes = [plane for plane in self.layers if plane != "xy"]
        for plane in sorted(planes, key=lambda p: p == selected):
            self.render_section(plane, self.last_line if plane == "line" else None)

    def reset_color_limits(self):
        key = self.property.currentData()
        signed = key in ("x","y","z")
        self.ramp.setEnabled(not signed)
        self.ramp.setToolTip(translate("Signed MVI components use a diverging palette centered on zero") if signed else "")
        state = self.color_states.get(key) or ColorState.from_values(key, self.model.properties[key])
        self.color_states[key] = state
        self.ramp.blockSignals(True)
        self.ramp.setCurrentIndex(self.ramp.findData(state.ramp))
        self.ramp.blockSignals(False)
        finite = self.model.properties[key][np.isfinite(self.model.properties[key])]
        positive = bool(finite.size and finite.min() >= 0 and finite.max() > 0 and key not in ("x","y","z","inclination","declination"))
        self.log_scale.setEnabled(positive)
        self.log_scale.setToolTip(translate("Log scale requires a nonnegative amplitude property with positive values") if not positive else "")
        if not positive:
            self.log_scale.blockSignals(True)
            self.log_scale.setChecked(False)
            self.log_scale.blockSignals(False)
        low, high = state.limits
        self.minimum.setValue(low)
        self.maximum.setValue(high)
        self.log_scale.blockSignals(True)
        self.log_scale.setChecked(state.logarithmic)
        self.log_scale.blockSignals(False)
        self.opacity.blockSignals(True)
        self.opacity.setValue(round(state.opacity*100))
        self.opacity.blockSignals(False)
        self.opacity_label.setText(f"{round(state.opacity*100)} %")
        self.automatic.blockSignals(True)
        default = ColorState.from_values(key, self.model.properties[key], logarithmic=state.logarithmic)
        self.automatic.setChecked(state.limits == default.limits)
        self.automatic.blockSignals(False)
        self.histogram.set_statistics(display_statistics(finite) if finite.size else None)
        self.histogram.set_limits(state.limits)

    def color_state(self, key=None):
        key = key or self.property.currentData()
        if key not in self.color_states:
            self.color_states[key] = ColorState.from_values(key, self.model.properties[key])
        return self.color_states[key]

    def histogram_limits(self, low, high):
        self.automatic.blockSignals(True)
        self.automatic.setChecked(False)
        self.automatic.blockSignals(False)
        self.minimum.setValue(low)
        self.maximum.setValue(high)
        self.apply_colors()

    def eventFilter(self, watched, event):
        if watched is getattr(self, "canvas", None) and event.type() == QEvent.Type.Resize:
            self.section_fit_timer.start()
        return super().eventFilter(watched, event)

    def manual_section_exaggeration(self):
        self.section_auto.blockSignals(True)
        self.section_auto.setChecked(False)
        self.section_auto.blockSignals(False)
        self.fit_vertical_section()

    def fit_vertical_section(self):
        layer = self.layers.get(self.vertical_plane)
        if layer is None or self.disposed:
            return
        extent = layer.extent()
        ve = (section_exaggeration(extent.width(), extent.height(), self.canvas.width(), self.canvas.height())
              if self.section_auto.isChecked() else self.section_ve.value())
        self.section_ve.setValue(ve)
        self.elevation_axis.exaggeration = ve
        self.vertical_preview = self.display_section(self.canvas, layer, exaggeration=ve)
        self.distance_axis.update()
        self.elevation_axis.update()

    def level_changed(self):
        """Synchronize numeric elevation/depth with the debounced slider."""
        span = self.level.maximum() - self.level.minimum()
        self.slider.blockSignals(True)
        self.slider.setValue(round(1000 * (self.level.value()-self.level.minimum()) / span) if span else 0)
        self.slider.blockSignals(False)
        self.depth_label.setText(f"{self.mode.currentText()}: {format_display(self.level.value())}")
        self.queue_horizontal()

    def update_busy(self):
        self.cancel_button.setVisible(bool(self.load_task or self.comparison_task or self.section_tasks))

    def step_depth(self, direction=1):
        if self.model is not None:
            self.level.setValue(self.level.value()+direction*float(self.model.widths[:, 2].min()))

    def advance_depth(self):
        if self.model is None or self.section_tasks or self.timer.isActive():
            return
        if self.level.value() >= self.level.maximum():
            self.level.setValue(self.level.minimum())
        else:
            self.step_depth()

    def probe_map(self, point):
        if self.model is None or "xy" not in self.sections:
            return
        try:
            transform = QgsCoordinateTransform(self.iface.mapCanvas().mapSettings().destinationCrs(),
                                               QgsCoordinateReferenceSystem(self.model.crs), QgsProject.instance())
            p = transform.transform(point)
            section, z, _ = self.sections["xy"]
            xyz = np.array([p.x(), p.y(), z])
            self.show_probe(xyz)
            if self.vertical_plane in self.sections:
                _, _, line = self.sections[self.vertical_plane]
                u = section_distance(xyz[:2], self.vertical_plane, polyline=line)
                from qgis.core import QgsPointXY
                self.section_marker.setCenter(QgsPointXY(float(u), float(z)*self.elevation_axis.exaggeration))
                self.section_marker.show()
        except (ValueError, RuntimeError):
            self.hide_probe()

    def probe_section(self, point):
        if self.model is None or self.vertical_plane not in self.sections:
            return
        try:
            _, coordinate, line = self.sections[self.vertical_plane]
            xyz = section_coordinates(self.vertical_plane, point.x(), point.y()/self.elevation_axis.exaggeration, coordinate, polyline=line)
            self.show_probe(xyz)
            self.section_marker.setCenter(point)
            self.section_marker.show()
        except (ValueError, RuntimeError):
            self.hide_probe()

    def show_probe(self, xyz):
        from qgis.core import QgsPointXY
        key = self.property.currentData()
        value = self.model.sample(np.asarray(xyz).reshape(1, 3), key)[0]
        text = f"{format_display(value)} {self.model.units[key]}" if np.isfinite(value) else translate("NoData")
        self.readout.setText(f"X {xyz[0]:.3f} · Y {xyz[1]:.3f} · Z {xyz[2]:.3f} m\n{inversion_property_label(key)}: {text}")
        transform = QgsCoordinateTransform(QgsCoordinateReferenceSystem(self.model.crs),
                                           self.iface.mapCanvas().mapSettings().destinationCrs(), QgsProject.instance())
        self.map_marker.setCenter(transform.transform(QgsPointXY(float(xyz[0]), float(xyz[1]))))
        self.map_marker.show()

    def show_transect_cursor(self, hit):
        """Link a stable source observation to the existing QGIS map marker."""
        from qgis.core import QgsPointXY
        xyz = hit["xyz"]
        transform = QgsCoordinateTransform(
            QgsCoordinateReferenceSystem(self.model.crs),
            self.iface.mapCanvas().mapSettings().destinationCrs(), QgsProject.instance())
        self.map_marker.setCenter(transform.transform(QgsPointXY(float(xyz[0]), float(xyz[1]))))
        self.map_marker.show()
        self.readout.setText(f"ID {hit['observation_id']} · X {xyz[0]:.3f} · Y {xyz[1]:.3f} · d {hit['distance']:.3f} m")

    def hide_probe(self):
        self.map_marker.hide()
        self.section_marker.hide()

    def show_processing_history(self):
        from ..qgis_plugin.processing_history import layer_history, read_raster_history
        from .processing_history_dialog import ProcessingHistoryDialog

        layer = self.layers.get("xy")
        value = layer_history(layer) if layer else read_raster_history(self.path)
        folder = Path(layer.source()).parent if layer else Path(self.path).parent
        layer_id = layer.id() if layer else None
        recipe = (lambda history: self.recipe_callback(history, layer_id)) if self.recipe_callback else None
        dialog = ProcessingHistoryDialog(value, folder, self, recipe_callback=recipe)
        dialog.show()
        return dialog

    def export_horizontal(self, path=None):
        if "xy" not in self.sections:
            return
        if path is None:
            path, _ = QFileDialog.getSaveFileName(self, translate("Export horizontal GeoTIFF"), "", "GeoTIFF (*.tif)")
        if not path:
            return
        try:
            section, _, _ = self.sections["xy"]
            layer = write_section(section, path, model_path=self.path)
            layer.setRenderer(self.layers["xy"].renderer().clone())
            layer.saveNamedStyle(str(Path(path).with_suffix(".qml")))
            QgsProject.instance().addMapLayer(layer)
            return layer
        except (ValueError, OSError) as error:
            self.status.setText(host_error(error))

    def export_section_csv(self, path=None):
        if self.vertical_plane not in self.sections:
            return
        if path is None:
            path, _ = QFileDialog.getSaveFileName(self, translate("Export section CSV"), "", "CSV (*.csv)")
        if path:
            section, coordinate, line = self.sections[self.vertical_plane]
            try:
                with Path(path).open("x", encoding="utf-8", newline="") as stream:
                    stream.write(f"# {section.property} [{section.units}]; CRS={self.model.crs}; plane={section.plane}\n")
                    np.savetxt(stream, section_table(section, coordinate, polyline=line), delimiter=",",
                               header="u_m,v_m,x_m,y_m,z_m,cell_id,value", comments="", fmt="%.17g")
            except (ValueError, OSError) as error:
                self.status.setText(host_error(error))

    def export_section_image(self, path=None):
        if self.vertical_plane not in self.sections:
            return
        if path is None:
            path, _ = QFileDialog.getSaveFileName(self, translate("Export section PNG / SVG"), "", "PNG (*.png);;SVG (*.svg)")
        if not path:
            return
        from .inversion_review import export_widget
        try:
            export_widget(self.section_panel, path)
        except (ValueError, OSError) as error:
            self.status.setText(host_error(error))

    def robust_colors(self):
        if self.model is None:
            return
        if not np.isfinite(self.model.properties[self.property.currentData()]).any():
            self.status.setText(translate("NoData"))
            return
        try:
            self.automatic.setChecked(True)
            self.apply_colors()
        except ValueError as error:
            self.status.setText(host_error(error))

    def slider_changed(self, value):
        """Set numeric depth/elevation before refreshing the horizontal slice."""
        self.level.setValue(self.level.minimum() + value / 1000 * (self.level.maximum()-self.level.minimum()))

    def queue_horizontal(self, *args):
        """Coalesce slider events to avoid repeated disk writes during dragging."""
        if self.model is not None:
            self.timer.start()

    def cancel_sections(self):
        self.timer.stop()
        self.play.setChecked(False)
        for dialog in self.scene_dialogs:
            dialog.cancel()
        tasks = [self.load_task,self.comparison_task,*self.section_tasks.values()]
        self.load_task = self.comparison_task = None
        self.section_tasks.clear()
        for task in tasks:
            cancel_task(task)
        self.update_busy()

    def render_section(self, plane, polyline=None):
        """Snapshot controls, sample/write in a cancellable task, load on main."""
        if self.model is None:
            return
        old_task = self.section_tasks.pop(plane, None)
        if old_task:
            cancel_task(old_task)
        generation = self.section_generation.get(plane, 0) + 1
        self.section_generation[plane] = generation
        model = self.model
        model_path = self.path
        property = self.property.currentData()
        coordinate = {"xy": self.level.value(), "xz": self.y.value(), "yz": self.x.value(), "line": None}[plane]
        options = {"polyline": polyline, "resolution": self.resolution.value() or None}
        if plane == "xy" and self.mode.currentIndex() == 0:
            coordinate = float(model.bounds[1, 2] - coordinate)
        output = unique_section_path(self.output, plane)
        use_full_paths = full_paths()
        def work(task):
            if task.isCanceled():
                return None
            section = model.section(property, plane, coordinate, **options)
            if task.isCanceled():
                return None
            write_section_data(section, output, model_path=model_path, use_full_paths=use_full_paths)
            if task.isCanceled():
                Path(output).unlink(missing_ok=True)
                return None
            return section
        def finished(error, section=None):
            if self.section_tasks.get(plane) is not task:
                Path(output).unlink(missing_ok=True)
                return
            if self.section_generation.get(plane) != generation or self.model is not model:
                Path(output).unlink(missing_ok=True)
                return
            self.section_tasks.pop(plane, None)
            self.update_busy()
            if error or section is None:
                Path(output).unlink(missing_ok=True)
                if error:
                    from .host_errors import host_error
                    self.status.setText(host_error(error))
                return
            from qgis.PyQt import sip

            previous = self.layers.get(plane)
            if previous is not None and sip.isdeleted(previous):
                previous = None
            name = (previous.name() if previous is not None
                    and previous.customProperty("TerraWorkbench/property") == property else None)
            try:
                state = self.color_state(property)
                layer = load_section(section, output, name=name, state=state)
            except (ValueError,OSError) as failure:
                self.status.setText(host_error(failure))
                return
            add_section(layer, self.group)
            layer.setCustomProperty("TerraWorkbench/sourceModel", str(self.path))
            self.layers[plane] = layer
            self.sections[plane] = (section, coordinate, polyline)
            layer.rendererChanged.connect(self.refresh_palette)
            if plane == "xy":
                self.map_colors.set_layer(layer)
            else:
                self.profile_trace = update_profile_trace(
                    self.profile_trace, model, plane, coordinate, polyline, self.output, self.group)
                activate_profile_trace(QgsProject.instance(), self.profile_trace)
                self.iface.mapCanvas().refresh()
                self.section_colors.set_layer(layer)
                self.distance_axis.origin = layer.extent().xMinimum()
                self.distance_axis.ready = self.elevation_axis.ready = True
                self.vertical_plane = plane
                if plane == "line":
                    self.last_line = polyline
                self.section_label.setText(translate("Vertical section — local distance / elevation (m)") + f"\n{plane.upper()} · {self.property.currentText()}")
                # QGIS render jobs require a valid destination CRS. This private
                # display copy uses an engineering frame; the published layer
                # and GeoTIFF retain their deliberately unspecified CRS.
                self.fit_vertical_section()
                self.distance_axis.update()
                self.elevation_axis.update()
            if previous:
                QgsProject.instance().removeMapLayer(previous.id())
            self.status.setText(translate("Containing cell values; inactive cells are NoData. Right-click finishes a line; Esc cancels."))
        task = QgsTask.fromFunction(translate("Inversion viewer"), work, on_finished=finished)
        self.section_tasks[plane] = task
        self.update_busy()
        QgsApplication.taskManager().addTask(task)

    @staticmethod
    def display_section(canvas, layer, extent=None, *, exaggeration=1.):
        """Use a private display grid; published sections remain ungeoreferenced."""
        canvas.setRenderFlag(False)
        canvas.waitWhileRendering()
        canvas.setLayers([])
        previous_id = getattr(canvas, "tw_section_preview_id", None)
        previous_key = getattr(canvas, "tw_section_preview_key", None)
        preview_key = None
        preview = layer
        if not layer.crs().isValid():
            # QGIS otherwise inserts the geographic project's main annotation
            # layer into every render, including this engineering section.
            canvas.setFlags(flags_without(canvas.flags(), Qgis.MapCanvasFlag.ShowMainAnnotationLayer))
            from osgeo import gdal
            # QGIS render contexts attempt geographic distance transforms even
            # for an engineering LOCAL_CS. This metric grid is ONLY a renderer
            # frame: no coordinates are transformed and it is never assigned
            # to the published section, exports or the survey project.
            local = QgsCoordinateReferenceSystem("EPSG:3857")
            preview_key = (layer.id(), float(exaggeration))
            if previous_id and previous_key == preview_key:
                preview = canvas.tw_section_project.mapLayer(previous_id)
            else:
                source = Path(layer.source())
                display_path = source.with_suffix(f".preview-{float(exaggeration).hex()}.vrt")
                if not display_path.is_file():
                    dataset = gdal.Translate(str(display_path), str(source), format="VRT", outputSRS=local.toWkt())
                    if dataset is None:
                        raise OSError(translate("Cannot create local section preview"))
                    transform = list(dataset.GetGeoTransform())
                    transform[3] *= exaggeration
                    transform[5] *= exaggeration
                    dataset.SetGeoTransform(transform)
                    dataset.SetMetadataItem("TW_DISPLAY_ONLY", "YES; section axes have no geographic meaning")
                    dataset = None
                options = QgsRasterLayer.LayerOptions()
                options.skipCrsValidation = True
                preview = QgsRasterLayer(str(display_path), layer.name(), "gdal", options)
                if not preview.isValid():
                    raise OSError(translate("Cannot create local section preview"))
                preview.setCustomProperty("TerraWorkbench/displayOnlySectionFrame", True)
                if not hasattr(canvas, "tw_section_project"):
                    # A sibling outlives the canvas: destroying a child project
                    # signals its half-destroyed parent canvas in QGIS 4.
                    canvas.tw_section_project = QgsProject(canvas.parentWidget())
                    canvas.setProject(canvas.tw_section_project)
                canvas.tw_section_project.setCrs(preview.crs())
                canvas.tw_section_project.addMapLayer(preview, False)
            preview.setRenderer(layer.renderer().clone())
        if previous_id and previous_key != preview_key:
            canvas.tw_section_project.removeMapLayer(previous_id)
        canvas.tw_section_preview_key = preview_key
        canvas.tw_section_preview_id = preview.id() if preview_key is not None else None
        canvas.setDestinationCrs(preview.crs())
        canvas.setLayers([preview])
        canvas.setExtent(extent if extent is not None else preview.extent())
        canvas.setRenderFlag(True)
        canvas.refresh()
        return preview

    def review_contents(self, review):
        body = QWidget()
        layout = QVBoxLayout(body)
        form = QGridLayout()
        form.setColumnStretch(0, 2)
        form.setColumnStretch(1, 3)
        for row, (heading, value) in enumerate(review_rows(review)):
            form.addWidget(plain_label(heading), row, 0)
            label = plain_label(value)
            label.setToolTip(review_tooltip(value))
            form.addWidget(label, row, 1)
        layout.addLayout(form)
        if review["history"]:
            layout.addWidget(ConvergencePlot(review["history"]), 1)
        else:
            layout.addWidget(plain_label(translate("Convergence history not recorded")))
        note = plain_label(translate("Data fit alone does not establish model recovery or spatial resolution."))
        layout.addWidget(note)
        if not review["history"]:
            layout.addStretch()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(body)
        return scroll

    def show_review(self):
        if self.model is None:
            return
        from .inversion_review import InversionReviewDialog
        dialog = InversionReviewDialog(self)
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialog.show()
        return dialog

    def choose_variant(self):
        path, _ = QFileDialog.getOpenFileName(self, translate("Choose comparison result"), "", "NPZ (*.npz)")
        if path:
            try:
                self.compare_variant_async(path)
            except (ValueError, OSError) as error:
                self.status.setText(translate("Cannot display result: {error}").format(error=host_error(error)))

    def compare_variant_async(self, path):
        """Prepare comparison sampling and both GeoTIFFs without Qt in the worker."""
        if self.model is None:
            return
        if self.comparison_task:
            previous, self.comparison_task = self.comparison_task, None
            cancel_task(previous)
        model = self.model
        model_path = self.path
        key = self.property.currentData()
        z = self.level.value()
        if self.mode.currentIndex() == 0:
            z = float(model.bounds[1, 2] - z)
        resolution = self.resolution.value() or None
        fixed = None if self.automatic.isChecked() else (self.minimum.value(), self.maximum.value())
        selected_state = self.color_state()
        paths = [unique_section_path(self.output, "compare") for _ in range(2)]
        use_full_paths = full_paths()
        def work(task):
            other = load_inversion_result(path)
            if key not in other.properties or model.units[key] != other.units[key]:
                raise ValueError("Comparison requires the same property, units and survey CRS")
            if any(not m.bounds[0, 2] <= z < m.bounds[1, 2] for m in (model, other)):
                raise ValueError("Choose an elevation inside both meshes")
            sections = []
            for current in (model, other):
                if task.isCanceled():
                    return None
                sections.append(current.section(key, "xy", z, resolution=resolution))
            limits = property_color_limits(key, limits=fixed) if fixed else default_color_limits(
                key, np.concatenate([current.properties[key] for current in (model, other)]),
                logarithmic=selected_state.logarithmic)
            state = selected_state.with_limits(limits)
            for section, output, source in zip(sections, paths, (model_path, path)):
                if task.isCanceled():
                    return None
                write_section_data(section, output, model_path=source, use_full_paths=use_full_paths)
            return other, sections, state, paths, inversion_review(other, Path(path).parent), z, key
        def finished(error, prepared=None):
            if self.comparison_task is not task or task.isCanceled() or self.model is not model or error or prepared is None:
                for output in paths:
                    Path(output).unlink(missing_ok=True)
                if self.comparison_task is task:
                    self.comparison_task = None
                    self.update_busy()
                if error:
                    self.status.setText(host_error(error))
                return
            self.comparison_task = None
            self.update_busy()
            try:
                self.compare_variant(path, prepared)
            except Exception as error:
                self.status.setText(host_error(error))
        task = QgsTask.fromFunction(translate("Compare variants"), work, on_finished=finished)
        self.comparison_task = task
        self.update_busy()
        QgsApplication.taskManager().addTask(task)

    def compare_variant(self, path, prepared=None):
        """Display variants at the same absolute XY slice with one color scale."""
        other = prepared[0] if prepared else load_inversion_result(path)
        key = prepared[6] if prepared else self.property.currentData()
        left_crs = QgsCoordinateReferenceSystem(self.model.crs)
        right_crs = QgsCoordinateReferenceSystem(other.crs)
        if (key not in other.properties or self.model.units[key] != other.units[key]
                or not left_crs.isValid() or left_crs != right_crs):
            raise ValueError(translate("Comparison requires the same property, units and survey CRS"))
        if prepared:
            _, sections, state, paths, _, z, _ = prepared
            layers = [load_section(section, output, limits=state.limits) for section, output in zip(sections, paths)]
        else:
            z = self.level.value()
            if self.mode.currentIndex() == 0:
                z = float(self.model.bounds[1, 2] - z)
            if any(not model.bounds[0, 2] <= z < model.bounds[1, 2] for model in (self.model, other)):
                raise ValueError(translate("Choose an elevation inside both meshes"))
            sections = [model.section(key, "xy", z, resolution=self.resolution.value() or None)
                        for model in (self.model, other)]
            fixed = None if self.automatic.isChecked() else (self.minimum.value(), self.maximum.value())
            selected_state = self.color_state()
            limits = property_color_limits(key, limits=fixed) if fixed else default_color_limits(
                key, np.concatenate([current.properties[key] for current in (self.model, other)]),
                logarithmic=selected_state.logarithmic)
            state = selected_state.with_limits(limits)
            layers = [write_section(section, unique_section_path(self.output, "compare"), limits=state.limits,
                                    model_path=source)
                      for section, source in zip(sections, (self.path, path))]
        for layer in layers:
            style_section(layer, state=state)
        extent = QgsRectangle(layers[0].extent())
        extent.combineExtentWith(layers[1].extent())
        dialog = QDialog(self)
        dialog.setWindowTitle(translate("Compare variants"))
        layout = QVBoxLayout(dialog)
        layout.addWidget(plain_label(f"{self.property.currentText()} · {translate('Elevation (m)')} {format_display(z)}"))
        grid = QHBoxLayout()
        layout.addLayout(grid, 1)
        reviews = (self.review, prepared[4] if prepared else inversion_review(other, Path(path).parent))
        dialog.canvases = []
        dialog.layers = layers
        dialog.color_state = state
        for index, (folder, layer, review) in enumerate(zip((self.folder, Path(path).parent), layers, reviews)):
            column = QVBoxLayout()
            side = translate("Current result") if index == 0 else translate("Comparison result")
            column.addWidget(plain_label(f"{side} · {folder.name}"))
            canvas = QgsMapCanvas(dialog)
            canvas.setMinimumSize(300, 240)
            column.addWidget(canvas, 1)
            dialog.canvases.append(canvas)
            self.display_section(canvas, layer, extent)
            grid.addLayout(column, 1)
        diagnostics = ComparisonDiagnostics(reviews, dialog)
        dialog.diagnostics = diagnostics
        layout.addWidget(diagnostics)
        legend = ColorBar()
        legend.set_layer(layers[0])
        layout.addWidget(legend)
        dialog.resize(1040, 790)
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialog.show()
        diagnostics.fit_table()
        # Row wrapping changes the required height after the first layout.
        # Reflow now so the newly reserved table cannot overlap the color bar.
        layout.invalidate()
        layout.activate()
        dialog.resize(1040, max(790, layout.minimumSize().height(),
                                layout.totalHeightForWidth(1040)))
        left, right = dialog.canvases
        left.setExtent(extent)
        right.setExtent(extent)
        left.refresh()
        right.refresh()
        left.extentsChanged.connect(lambda: self.sync_variant_extent(left, right))
        right.extentsChanged.connect(lambda: self.sync_variant_extent(right, left))
        return dialog

    @staticmethod
    def sync_variant_extent(source, target):
        prior = target.blockSignals(True)
        try:
            target.setExtent(source.extent())
            target.refresh()
        finally:
            target.blockSignals(prior)

    def adjust_georamp(self):
        """Edit the shared palette using the georeferenced horizontal grid."""
        from ..qgis_plugin.georamp import open_georamp, installed_georamp
        # Published vertical grids intentionally have no geographic CRS. GeoRamp
        # renders its preview in a geographic canvas; use the survey grid while
        # the shared palette broadcasts its edits to every section and scene.
        layer = self.layers.get("xy")
        if layer is not None:
            plugin = installed_georamp()
            dialog = getattr(plugin, "dialog", None)
            if dialog is not None and dialog.isVisible() and dialog.layer_combo.currentData() == layer.id():
                # Reopening the same shared editor must not reset its live task
                # queue or discard the user's current, potentially custom ramp.
                dialog.show()
                return
            key = self.property.currentData()
            open_georamp(self.iface, layer, "residual" if key in ("x", "y", "z") else "susceptibility")

    def refresh_palette(self):
        """Defer external edits until the emitting renderer setter has returned."""
        if self.applying_palette or self.model is None:
            return
        layer = self.sender()
        if layer not in self.layers.values():
            return
        self.pending_palette_layer = layer
        self.palette_timer.start(0)

    def adopt_palette(self):
        """Adopt a finished GeoRamp edit without reentering QgsRasterLayer.setRenderer."""
        layer, self.pending_palette_layer = self.pending_palette_layer, None
        if self.disposed or layer not in self.layers.values():
            return
        renderer = layer.renderer()
        items = renderer.shader().rasterShaderFunction().colorRampItemList()
        if len(items) < 2:
            return
        key = layer.customProperty("TerraWorkbench/property")
        from qgis.core import QgsColorRampShader
        try:
            state = ColorState.from_shader(key, (renderer.classificationMin(), renderer.classificationMax()),
                [(i.value, i.color.name()) for i in items],
                discrete=renderer.shader().rasterShaderFunction().colorRampType() == QgsColorRampShader.Type.Discrete,
                logarithmic=bool(layer.customProperty("TerraWorkbench/logScale", False)), opacity=renderer.opacity())
        except ValueError as error:
            self.status.setText(host_error(error))
            return
        self.color_states[key] = state
        self.minimum.setValue(state.limits[0])
        self.maximum.setValue(state.limits[1])
        for control, value in ((self.ramp, state.ramp), (self.log_scale, state.logarithmic), (self.opacity, round(state.opacity*100))):
            control.blockSignals(True)
            if control is self.ramp:
                control.setCurrentIndex(control.findData(value))
            elif control is self.log_scale:
                control.setChecked(value)
            else:
                control.setValue(value)
            control.blockSignals(False)
        self.automatic.blockSignals(True)
        self.automatic.setChecked(False)
        self.automatic.blockSignals(False)
        self.publish_color_state(state, source_layer=layer)

    def publish_color_state(self, state, *, source_layer=None):
        """Update all live layers and scene legends without rebuilding geometry."""
        from qgis.PyQt import sip
        self.color_states[state.property] = state
        self.applying_palette = True
        try:
            for layer in self.layers.values():
                if layer.customProperty("TerraWorkbench/property") == state.property:
                    if layer is not source_layer:
                        style_section(layer, state=state)
                    layer.saveNamedStyle(str(Path(layer.source()).with_suffix(".qml")))
            self.map_colors.set_layer(self.layers.get("xy"))
            if self.vertical_preview is not None:
                vertical = self.layers[self.vertical_plane]
                self.vertical_preview.setRenderer(vertical.renderer().clone())
                self.section_colors.set_layer(vertical)
            for dialog in self.scene_dialogs:
                for _, canvas in dialog.canvases:
                    if not sip.isdeleted(canvas) and canvas.tw_legend.controls.alive:
                        controls = canvas.tw_legend.controls
                        if controls.record["property"] == state.property:
                            controls.apply_color_state(state)
            if state.property == self.property.currentData():
                self.histogram.set_limits(state.limits)
                self.opacity_label.setText(f"{round(state.opacity*100)} %")
            self.canvas.refresh()
            self.iface.mapCanvas().refresh()
        finally:
            self.applying_palette = False

    def apply_colors(self):
        """One model-wide automatic range, or one user-selected physical range."""
        if self.model is None:
            return
        self.palette_timer.stop()
        try:
            values = self.model.properties[self.property.currentData()]
            stats = display_statistics(values, logarithmic=self.log_scale.isChecked()) if np.isfinite(values).any() else None
            self.histogram.set_statistics(stats)
            limits = None if self.automatic.isChecked() else (self.minimum.value(), self.maximum.value())
            state = ColorState.from_values(self.property.currentData(), values, limits=limits,
                                          ramp=self.ramp.currentData(), logarithmic=self.log_scale.isChecked(),
                                          opacity=self.opacity.value()/100)
            previous = self.color_state()
            if state.ramp == "custom" and previous.stops:
                # Preserve custom positions relative to the physical limits.
                from dataclasses import replace
                low, high = previous.limits
                new_low, new_high = state.limits
                positions = np.array([p for p, _ in previous.stops])
                fractions = ((np.log(positions)-np.log(low))/(np.log(high)-np.log(low)) if previous.logarithmic else
                             (positions-low)/(high-low))
                positions = (np.exp(np.log(new_low)+fractions*(np.log(new_high)-np.log(new_low))) if state.logarithmic else
                             new_low+fractions*(new_high-new_low))
                positions[0], positions[-1] = new_low, new_high
                state = replace(state, stops=tuple((float(p), c) for p, (_, c) in zip(positions, previous.stops)), discrete=previous.discrete)
            self.minimum.setValue(state.limits[0])
            self.maximum.setValue(state.limits[1])
            self.publish_color_state(state)
        except ValueError as error:
            self.status.setText(host_error(error))

    def start_pick(self, line=False):
        """Enable point/line capture only with a valid survey coordinate system."""
        if self.model is None:
            return
        if not QgsCoordinateReferenceSystem(self.model.crs).isValid():
            self.status.setText(translate("Map picking requires a valid survey CRS"))
            return
        self.stop_pick()
        self.tool = SectionMapTool(self, line)
        self.iface.mapCanvas().setMapTool(self.tool)

    def _show_section_preview(self, _index):
        # The transect has its own linked plot, status and observation readout.
        visible = self.tabs.currentWidget() is not self.transect
        for widget in (self.section_panel, self.readout, self.status):
            widget.setVisible(visible)

    def start_transect_pick(self, on_trace=None):
        if self.model is None or not QgsCoordinateReferenceSystem(self.model.crs).isValid():
            self.status.setText(translate("Map picking requires a valid survey CRS"))
            return
        self.stop_pick()
        self.tool = TransectMapTool(self, on_trace if callable(on_trace) else None)
        self.iface.mapCanvas().setMapTool(self.tool)

    def probe_transect_map(self, point):
        data = self.transect.profile
        if self.model is None or data is None or not len(data["row"]):
            return
        try:
            transform = QgsCoordinateTransform(
                self.iface.mapCanvas().mapSettings().destinationCrs(),
                QgsCoordinateReferenceSystem(self.model.crs), QgsProject.instance())
            xy = transform.transform(point)
            distance = np.linalg.norm(data["xyz"][:, :2] - [xy.x(), xy.y()], axis=1)
            index = int(np.argmin(distance))
            if distance[index] <= self.transect.tolerance.value():
                self.transect.select_row(index)
        except (ValueError, RuntimeError):
            return

    def stop_pick(self):
        """Restore the previous canvas interaction and remove the preview line."""
        if self.tool:
            tool, self.tool = self.tool, None
            tool.dispose()

    def show_observations(self, visible):
        """Publish CSV observations and residuals once, then toggle their group nodes."""
        if self.model is None:
            return
        try:
            if visible and not self.observation_layers:
                self.observation_layers = load_observations(self.folder, self.model.crs, self.group)
                for layer in self.observation_layers:
                    layer.selectionChanged.connect(lambda *args, layer=layer: self.show_selected_observation(layer))
            for layer in self.observation_layers:
                node = QgsProject.instance().layerTreeRoot().findLayer(layer.id())
                if node:
                    node.setItemVisibilityChecked(visible and
                                                  layer.customProperty("TerraWorkbench/observationField") == "residual")
            if not visible:
                self.observation_label.hide()
                if isinstance(self.tool, ResidualMapTool):
                    self.stop_pick()
        except Exception as error:
            self.status.setText(translate("Cannot display result: {error}").format(error=host_error(error)))

    def start_residual_pick(self):
        if self.model is None:
            return
        if not QgsCoordinateReferenceSystem(self.model.crs).isValid():
            self.status.setText(translate("Map picking requires a valid survey CRS"))
            return
        self.observations.setChecked(True)
        if not self.observation_layers:
            self.observation_label.setText(translate("No residual observations available"))
            self.observation_label.show()
            return
        self.stop_pick()
        self.tool = ResidualMapTool(self)
        self.iface.mapCanvas().setMapTool(self.tool)

    def show_selected_observation(self, layer):
        if layer not in self.observation_layers:
            return
        feature = next(layer.getSelectedFeatures(), None)
        if feature is None:
            self.observation_label.hide()
            return
        labels = (("observed", translate("Observed data")), ("predicted", translate("Predicted data")),
                  ("residual", translate("Residual")))
        values = []
        for field, label in labels:
            value = feature[field]
            display = format_display(value) if isinstance(value, (float, int)) else translate("Not recorded")
            values.append(f"{label}  {display}")
        self.observation_label.setText(layer.name() + "\n" + " · ".join(values))
        self.observation_label.show()

    def project_cleared(self):
        """Release native views before the host deletes project-owned layers."""
        for dialog in self.findChildren(QDialog):
            if hasattr(dialog, "color_state") and hasattr(dialog, "canvases"):
                for canvas in dialog.canvases:
                    canvas.stopRendering()
                    canvas.setLayers([])
                dialog.close()
        for dialog in self.scene_dialogs:
            dialog.dispose()
        self.scene_dialogs.clear()
        self.three_d.setEnabled(False)
        self.stop_pick()
        self.timer.stop()
        self.play.setChecked(False)
        self.cancel_sections()
        self.load_task = self.comparison_task = None
        for task in self.section_tasks.values():
            task.cancel()
        self.section_tasks.clear()
        self.sections.clear()
        self.update_busy()
        self.hide_probe()
        self.canvas.setLayers([])
        self.profile_trace = None
        self.vertical_preview = None
        self.model, self.group = None, None
        self.review_button.setEnabled(False)
        self.compare_button.setEnabled(False)
        self.map_colors.set_layer(None)
        self.section_colors.set_layer(None)
        self.distance_axis.ready = self.elevation_axis.ready = False
        self.distance_axis.update()
        self.elevation_axis.update()
        self.observation_label.hide()
        self.result_label.setText(translate("No result loaded"))
        self.layers, self.observation_layers = {}, []

    def closeEvent(self, event):
        """Cancel map capture when the dock is hidden."""
        self.stop_pick()
        self.play.setChecked(False)
        super().closeEvent(event)

    def dispose(self):
        """Disconnect project callbacks before plugin unload."""
        if self.disposed:
            return
        self.disposed = True
        self.project_cleared()
        self.iface.mapCanvas().xyCoordinates.disconnect(self.probe_map)
        self.iface.mapCanvas().xyCoordinates.disconnect(self.probe_transect_map)
        self.canvas.xyCoordinates.disconnect(self.probe_section)
        self.iface.mapCanvas().scene().removeItem(self.map_marker)
        self.canvas.scene().removeItem(self.section_marker)
        QgsProject.instance().aboutToBeCleared.disconnect(self.project_cleared)
