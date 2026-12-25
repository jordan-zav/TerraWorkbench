"""Small native 3D scene controls; numerical work and persistence run in a task."""

import uuid

import numpy as np
from qgis.core import QgsApplication, QgsProject, QgsTask, QgsCoordinateReferenceSystem, Qgis
from qgis.PyQt.QtWidgets import (
    QDialog, QFormLayout, QComboBox, QLineEdit, QSpinBox,
    QCheckBox, QPushButton, QLabel, QDockWidget, QWidget, QVBoxLayout, QSlider, QFileDialog, QScrollArea,
)
from qgis.PyQt.QtCore import Qt, QEvent, QTimer

from .i18n import text, translate, inversion_property_label, inversion_scene_part_label
from .host_errors import host_error
from .inversion_viewer import CompactValueSpinBox
from .inversion_3d_context import ContextDialog, ContextLegend, ContextSelection, context_label
from .inversion_3d_export import add_exports
from .inversion_scene_sections import SceneSections
from ..terraworkbench_core.inversion_scene import SceneCancelled
from ..terraworkbench_core.inversion_viewer import default_thresholds, display_thresholds, format_display
from ..qgis_plugin.inversion_scene import build_display_record, load_scene, open_canvas
from ..qgis_plugin.inversion_cartography import CAGE_PARTS, apply_scene_theme
from ..qgis_plugin.scene_render_queue import scene_edit


def scene_legend(parent, record, model, layers, canvas=None):
    """Visible companion to a native 3D view, also usable in frame exports."""
    from ..qgis_plugin.inversion_scene import scene_color_state, ramp_color
    from .inversion_review import ColorBar

    dock = QDockWidget(translate("View in 3D"), parent)
    dock.setObjectName("TerraWorkbench3DLegend-" + uuid.uuid4().hex)
    content = QWidget()
    layout = QVBoxLayout(content)
    layout.setContentsMargins(8, 8, 8, 8)
    layout.setSpacing(6)

    def label(text):
        widget = QLabel(text)
        widget.setWordWrap(True)
        layout.addWidget(widget)
        return widget

    property_label = label(inversion_property_label(record["property"]))
    property_label.setStyleSheet("font-size: 18px; font-weight: bold;")
    state = scene_color_state(record, model)
    low, high = state.limits
    colors = state.colors

    def scale(low, high, colors):
        bar = ColorBar()
        bar.set_state(state, record["units"])
        layout.addWidget(bar)
        return bar

    scales = [scale(low, high, colors)]
    representation = "Isosurfaces" if any("isosurfaces_display" in layer.source() for layer in layers) else (
        "Cell boxes" if any("blocks_display" in layer.source() for layer in layers) else
        "Voxel centers" if any("voxels_display" in layer.source() for layer in layers) else "MVI arrows")
    if canvas is None:
        label(translate(representation))
    if canvas is None and record.get("selection_threshold") is not None:
        label(f'≥ {record["selection_threshold"]:.3g} {record["units"]}')
    for layer in layers if canvas is None else []:
        if "isosurfaces_display" in layer.source():
            for value in sorted(layer.uniqueValues(layer.fields().indexFromName("value"))):
                color = ramp_color(value, low, high, colors).name()
                label(f'<span style="color:{color}; font-size:22px">■</span>  {value:.3g} {record["units"]}')
    if canvas is not None or any("section_display" in layer.source() for layer in layers):
        section_title = label(translate("section"))
        scales.append(scale(low, high, colors))
    else:
        section_title = None
    drape_title = label("")
    drape_bar = ColorBar()
    layout.addWidget(drape_bar)
    context_legend = ContextLegend()
    layout.addWidget(context_legend)
    current_record = record
    dock.color_bars = scales

    def refresh_drape(current_record):
        drape_title.setText(current_record.get("drape_name") or "")
        if current_record.get("drape_state") is not None:
            drape_bar.set_state(current_record["drape_state"], current_record["drape_units"])

    def visibility():
        parts = {layer.customProperty("TerraWorkbench/scenePart") for layer in
                 getattr(canvas, "tw_visible_layers", layers)}
        scales[0].setVisible(bool(parts & {"voxels", "vectors", "isosurfaces", "blocks"}))
        drape_title.setVisible("drape" in parts)
        drape_bar.setVisible("drape" in parts)
        if section_title is not None:
            section_title.setVisible("section" in parts)
            scales[1].setVisible("section" in parts)
        context_legend.update_scales(current_record, parts)
    dock.refresh_visibility = visibility
    def refresh(new_record):
        nonlocal current_record
        current_record = new_record
        property_label.setText(inversion_property_label(new_record["property"]))
        for bar in scales:
            bar.set_state(scene_color_state(new_record, model), new_record["units"])
        refresh_drape(new_record)
        visibility()
    dock.refresh_scene = refresh
    if canvas is not None:
        controls = SceneControls(canvas, record, model, layers)
        layout.addWidget(controls)
        dock.controls = controls
    layout.addStretch()
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setWidget(content)
    dock.setWidget(scroll)
    dock.setMinimumWidth(300)
    parent.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, dock)
    viewer = parent.findChild(QDockWidget, "TerraWorkbenchInversionViewer")
    if viewer is not None and not viewer.isFloating():
        parent.tabifyDockWidget(viewer, dock)
    refresh_drape(record)
    visibility()
    dock.show()
    dock.raise_()
    return dock


class SceneControls(QWidget):
    """Interactive controls on the existing native canvas; canonical XYZ is untouched."""

    def __init__(self, canvas, record, model, layers, *, scene=None):
        super().__init__()
        self.canvas, self.record, self.model, self.layers = canvas, record, model, layers
        self.scene = scene
        self.alive = True
        form = QFormLayout(self)
        form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        self.representation = QComboBox()
        for title,key in (("Isosurfaces","surfaces"),("Cell boxes","blocks"),("Voxel centers","voxels"),("MVI arrows","vectors")):
            if key != "vectors" or "amplitude" in model.properties:
                self.representation.addItem(translate(title),key)
        part = "surfaces" if any(layer.customProperty("TerraWorkbench/scenePart") == "isosurfaces" for layer in layers) else "vectors" if any(layer.customProperty("TerraWorkbench/scenePart") == "vectors" for layer in layers) else "blocks" if any(layer.customProperty("TerraWorkbench/scenePart") == "blocks" for layer in layers) else "voxels"
        self.representation.setCurrentIndex(self.representation.findData(part))
        self.representation.currentIndexChanged.connect(self.change_representation)
        form.addRow(translate("Representation"),self.representation)
        self.threshold = QSlider(Qt.Orientation.Horizontal)
        self.threshold.setRange(0, 100)
        self.threshold.setValue(90)
        self.threshold_label = QLabel()
        self.threshold_label.setWordWrap(True)
        if record.get("selection_threshold") is not None:
            self.threshold_label.setText(f"≥ {format_display(record['selection_threshold'], trailing=False)} {record['units']}")
        else:
            self.threshold_label.setText(", ".join(format_display(value, trailing=False) for value in record.get("display_thresholds",()))+f" {record['units']}")
        form.addRow(translate("Threshold percentile"),self.threshold)
        form.addRow(self.threshold_label)
        self.threshold_timer = QTimer(self)
        self.threshold_timer.setSingleShot(True)
        self.threshold_timer.setInterval(250)
        self.threshold_timer.timeout.connect(self.update_threshold)
        self.threshold.valueChanged.connect(lambda: self.threshold_timer.start())
        self.opacity = QSlider(Qt.Orientation.Horizontal)
        self.opacity.setRange(0,100)
        self.opacity.setValue(round(record["color_state"].opacity*100) if record.get("color_state") else 100)
        form.addRow(translate("Opacity (%)"),self.opacity)
        self.opacity.valueChanged.connect(self.update_opacity)
        self.terrain_opacity = QSlider(Qt.Orientation.Horizontal)
        self.terrain_opacity.setRange(0, 100)
        self.terrain_opacity.setValue(round(record.get("terrain_opacity", .45)*100))
        has_terrain = any(layer.customProperty("TerraWorkbench/scenePart") == "terrain" for layer in layers)
        self.terrain_opacity.setEnabled(has_terrain)
        self.terrain_opacity.setToolTip(translate("Terrain opacity is independent of model opacity") if has_terrain else translate("Terrain was not recorded for this result"))
        form.addRow(translate("Terrain opacity (%)"), self.terrain_opacity)
        self.terrain_opacity.valueChanged.connect(lambda _value: self.update_terrain_opacity())
        self.exaggeration = Inversion3DDialog.number(record["exaggeration"],.1,20.)
        form.addRow(translate("Vertical exaggeration"), self.exaggeration)
        self.exaggeration.editingFinished.connect(self.update_exaggeration)
        self.theme = QComboBox()
        self.theme.addItem(translate("Dark"), "dark")
        self.theme.addItem(translate("Publication white"), "light")
        self.theme.setCurrentIndex(self.theme.findData(record.get("theme", "dark")))
        self.theme.currentIndexChanged.connect(self.update_theme)
        form.addRow(translate("Background"), self.theme)
        self.visibility = {}
        for key in ("isosurfaces", "blocks", "voxels", "vectors", "terrain", "drape", "drape_contours", "mesh_box"):
            check = QCheckBox(inversion_scene_part_label(key))
            present = any(layer.customProperty("TerraWorkbench/scenePart") == key for layer in layers)
            check.setChecked(present)
            check.setEnabled(present)
            check.setToolTip(translate("Choose this representation to generate its layer") if not present else "")
            if not present and key == "terrain":
                check.setToolTip(translate("Terrain was not recorded for this result"))
            check.toggled.connect(self.update_visibility)
            self.visibility[key] = check
            if scene is None:
                form.addRow(check)
        self.sections = SceneSections(self)
        form.addRow(self.sections)
        self.view = QComboBox()
        for title,key in (("Isometric","iso"),("Plan view","top"),("North view","north"),("East view","east")):
            self.view.addItem(translate(title),key)
        form.addRow(translate("Camera"),self.view)
        self.view.currentIndexChanged.connect(self.reset_camera)
        self.reset = QPushButton(translate("Reset camera"))
        self.reset.clicked.connect(self.reset_camera)
        form.addRow(self.reset)
        self.capture = QPushButton(translate("Capture 3D image"))
        self.capture.clicked.connect(lambda: self.capture_image())
        form.addRow(self.capture)
        self.context = QPushButton(context_label())
        self.context.clicked.connect(self.change_context)
        form.addRow(self.context)
        add_exports(form, self)
        self.scale_label = QLabel()
        self.scale_label.setWordWrap(True)
        form.addRow(self.scale_label)
        from ..qgis_plugin.inversion_scene import camera_controller
        camera_controller(canvas).cameraChanged.connect(self.update_scale)
        if scene is None:
            self.reset_camera()
        self.sections.queue()

    def stop(self):
        if not self.alive:
            return
        self.alive = False
        self.threshold_timer.stop()
        from qgis.PyQt import sip
        from ..qgis_plugin.inversion_scene import camera_controller

        if not sip.isdeleted(self.canvas):
            try:
                camera_controller(self.canvas).cameraChanged.disconnect(self.update_scale)
            except (TypeError, RuntimeError):
                pass
        self.sections.stop()

    def change_context(self):
        if self.scene is not None:
            return self.scene.configure_context(self)
        dialog = self.prepare_dialog()
        if dialog is not None and dialog.configure_context():
            dialog.threshold.setText(", ".join(f"{v:.17g}" for v in self.record["display_thresholds"]))
            dialog.start(reuse=self.canvas)

    def change_representation(self):
        if self.scene is not None:
            return self.update_threshold()
        dialog = self.prepare_dialog()
        if dialog is not None:
            dialog.start(reuse=self.canvas)

    def prepare_dialog(self):
        """Restore this snapshot's property/sampling before using the shared form."""
        dialog = getattr(self.canvas,"tw_dialog",None)
        if not self.alive or dialog is None or dialog.disposed:
            return None
        kind = self.representation.currentData()
        dialog.kind.setCurrentIndex(dialog.kind.findData(kind))
        key = "amplitude" if kind == "vectors" else self.record["property"]
        dialog.property.setCurrentIndex(dialog.property.findData(key))
        dialog.defaults()
        options = self.record.get("controls",{})
        for name,control in (("resolution",dialog.spacing),("stride",dialog.stride),
                             ("limit",dialog.limit),("vector_scale",dialog.vector_scale),("voxel_size",dialog.size)):
            if name in options:
                control.setValue(options[name])
        dialog.exaggeration.setValue(self.exaggeration.value())
        dialog.vertical_axis.setCurrentIndex(dialog.vertical_axis.findData(self.record["vertical_axis"]))
        dialog.opacity.setValue(self.opacity.value()/100)
        dialog.section.setChecked(False)
        return dialog

    def visible_layers(self):
        from qgis.PyQt import sip
        visible = []
        for layer in self.layers:
            if sip.isdeleted(layer):
                continue
            part = layer.customProperty("TerraWorkbench/scenePart")
            key = "mesh_box" if part in CAGE_PARTS else part
            if part in self.record.get("context", {}):
                visible.append(layer)
            elif key in self.visibility and self.visibility[key].isChecked():
                visible.append(self.sections.model_layer(layer))
        visible.extend(self.sections.visible_layers())
        return visible

    def update_visibility(self):
        if not self.alive:
            return
        if self.scene is not None:
            return self.scene.refresh_layers()
        visible = self.visible_layers()
        self.canvas.mapSettings().setLayers(visible)
        self.canvas.tw_visible_layers = visible
        legend = getattr(self.canvas, "tw_legend", None)
        if legend is not None:
            legend.refresh_visibility()

    def update_theme(self):
        if self.alive:
            if self.scene is not None:
                self.scene.set_theme(self.theme.currentData())
            else:
                apply_scene_theme(self.canvas, self.record, self.layers, self.theme.currentData())

    def update_threshold(self):
        if not self.alive:
            return
        key = self.scene.target_property(self) if self.scene is not None else self.record["property"]
        values = self.model.properties[key]
        surface = self.representation.currentData() == "surfaces"
        levels = display_thresholds(values,self.threshold.value(),surfaces=surface)
        threshold = levels[-1]
        name = inversion_property_label(key)
        self.threshold_label.setText(f"{'|'+name+'|' if surface else name} ≥ {format_display(threshold, trailing=False)} {self.record['units']}")
        if self.scene is not None:
            return self.scene.rebuild(self, levels)
        dialog = self.prepare_dialog()
        if dialog is not None:
            dialog.threshold.setText(", ".join(f"{v:.17g}" for v in levels))
            dialog.start(reuse=self.canvas)
        else:
            for layer in self.layers:
                if layer.customProperty("TerraWorkbench/scenePart") in ("voxels","vectors","blocks"):
                    layer.setSubsetString(f'"value" >= {threshold:.17g}')
                    layer.trigger3DUpdate()
            self.sections.clip_key = None
            self.sections.refresh()

    def update_opacity(self):
        if not self.alive:
            return
        from dataclasses import replace
        if self.scene is not None:
            from ..qgis_plugin.inversion_scene import scene_color_state
            return self.apply_color_state(replace(scene_color_state(self.record, self.model), opacity=self.opacity.value()/100))
        dialog = getattr(self.canvas, "tw_dialog", None)
        if dialog is not None and not dialog.viewer.applying_palette:
            viewer = dialog.viewer
            state = replace(viewer.color_state(self.record["property"]), opacity=self.opacity.value()/100)
            if viewer.property.currentData() == state.property:
                viewer.opacity.blockSignals(True)
                viewer.opacity.setValue(self.opacity.value())
                viewer.opacity.blockSignals(False)
            viewer.publish_color_state(state)

    @scene_edit
    def update_terrain_opacity(self):
        if not self.alive:
            return
        from ..qgis_plugin.inversion_scene import set_terrain_opacity
        value = self.terrain_opacity.value()/100
        self.record["terrain_opacity"] = value
        self.terrain_opacity.setToolTip(f"{self.terrain_opacity.value()} % · "+translate("Terrain opacity is independent of model opacity"))
        for layer in self.layers:
            if layer.customProperty("TerraWorkbench/scenePart") == "terrain":
                set_terrain_opacity(layer, value)

    @scene_edit
    def apply_color_state(self, state):
        from ..qgis_plugin.inversion_scene import restyle_scene_layer
        self.record["color_state"] = state
        self.record["section_limits"] = state.limits
        self.opacity.blockSignals(True)
        self.opacity.setValue(round(state.opacity*100))
        self.opacity.blockSignals(False)
        for layer in self.layers:
            restyle_scene_layer(layer, state)
        self.sections.apply_color_state(state)
        if self.scene is not None:
            self.scene.apply_opacity_options(self)
            self.scene.refresh_layers()
        else:
            self.canvas.tw_legend.refresh_scene(self.record)

    def update_exaggeration(self, *, shared=False):
        if not self.alive:
            return
        if self.scene is not None and not shared:
            return self.scene.set_exaggeration(self.exaggeration.value())
        from qgis.core import QgsGeometry
        from qgis.PyQt.QtGui import QTransform
        ve = self.exaggeration.value()
        pivot = self.record["pivot"]
        for layer in self.layers:
            old = float(layer.customProperty("TerraWorkbench/verticalExaggeration",1.))
            factor = ve/old
            changes = {}
            for feature in layer.getFeatures():
                geometry = QgsGeometry(feature.geometry())
                geometry.transform(QTransform(),pivot*(1-factor),factor)
                changes[feature.id()] = geometry
            if not layer.dataProvider().changeGeometryValues(changes):
                raise RuntimeError(translate("Cannot update display geometry"))
            layer.setCustomProperty("TerraWorkbench/verticalExaggeration",ve)
            if layer.providerType() == "ogr":
                part = layer.customProperty("TerraWorkbench/scenePart")
                layer.saveNamedStyle(self.record["path"]+f".{part}.qml")
            layer.trigger3DUpdate()
        self.record["exaggeration"] = ve
        self.sections.refresh()

    def reset_camera(self):
        if not self.alive:
            return
        from ..qgis_plugin.inversion_scene import camera_controller
        from qgis.core import QgsVector3D
        bounds = self.scene.bounds() if self.scene is not None else self.model.bounds
        span = np.ptp(bounds,axis=0).copy()
        span[2] *= self.record["exaggeration"]
        distance = float(np.linalg.norm(span)*1.55)
        pitch,heading = {"iso":(62.,32.),"top":(0.,0.),"north":(90.,0.),"east":(90.,90.)}[self.view.currentData()]
        controller = camera_controller(self.canvas)
        center = bounds.mean(axis=0)
        if self.scene is not None:
            pivot = self.record["pivot"]
            center[2] = pivot+(center[2]-pivot)*self.record["exaggeration"]
        center = QgsVector3D(*map(float,center))
        if hasattr(controller,"setLookingAtMapPoint"):
            controller.setLookingAtMapPoint(center,distance,pitch,heading)
        else:
            controller.setLookingAtPoint(QgsVector3D(0.,0.,0.),distance,pitch,heading)
        self.update_scale()

    def update_scale(self):
        if not self.alive:
            return
        from ..qgis_plugin.inversion_scene import camera_controller
        distance = camera_controller(self.canvas).cameraPose().distanceFromCenterPoint()
        metres = 200*distance*np.tan(np.deg2rad(self.canvas.mapSettings().fieldOfView()/2))/max(self.canvas.height(),1)
        self.scale_label.setText(translate("Model span X / Y / Z (m)")+": "+" / ".join(format_display(v) for v in np.ptp(self.model.bounds,axis=0))+"\n"+translate("Scale at camera target")+f": 100 px ≈ {format_display(metres)} m")

    def capture_image(self,path=None):
        if not self.alive:
            return
        if path is None:
            path,_ = QFileDialog.getSaveFileName(self,translate("Capture 3D image"),"","PNG (*.png)")
        if path:
            from ..qgis_plugin.inversion_scene import capture_scene_image
            try:
                return capture_scene_image(self.canvas,path)
            except (OSError, RuntimeError, ValueError) as error:
                self.scale_label.setText(host_error(error))


class Inversion3DDialog(QDialog):
    """Each Apply creates a persistent snapshot; older scenes remain in the project."""

    def __init__(self, viewer):
        super().__init__(viewer)
        self.viewer, self.model = viewer, viewer.model
        self.task = None
        self.drape = None
        self.context_selection = ContextSelection()
        self.context_snapshot = ((), None, None)
        self.canvases = []
        self.disposed = False
        # Release native Qt3D views before the host tears down its providers.
        viewer.iface.mainWindow().installEventFilter(self)
        QgsApplication.instance().aboutToQuit.connect(self.dispose)
        self.setWindowTitle(translate("View in 3D"))
        self.resize(460, 500)
        form = QFormLayout(self)
        self.property = QComboBox()
        for key in self.model.properties:
            self.property.addItem(f"{inversion_property_label(key)} ({self.model.units[key].replace('g/cm3', 'g/cm³')})", key)
        self.property.setCurrentIndex(self.property.findData(viewer.property.currentData()))
        form.addRow(translate("Property"), self.property)
        self.kind = QComboBox()
        for title, key in (("Isosurfaces", "surfaces"), ("Cell boxes", "blocks"), ("Voxel centers", "voxels"),
                           ("MVI arrows", "vectors")):
            if key != "vectors" or "amplitude" in self.model.properties:
                self.kind.addItem(translate(title), key)
        form.addRow(translate("Representation"), self.kind)
        self.threshold = QLineEdit()
        form.addRow(translate("Thresholds (comma separated; up to 8)"), self.threshold)
        self.exaggeration = self.number(1., .1, 20.)
        form.addRow(translate("Vertical exaggeration"), self.exaggeration)
        self.vertical_axis = QComboBox()
        self.vertical_axis.addItem(translate("Elevation"), "elevation")
        self.vertical_axis.addItem(translate("Depth below mesh top"), "depth")
        form.addRow(translate("Vertical axis"), self.vertical_axis)
        self.spacing = self.number(float(self.model.widths.min()), .001, 1e9)
        form.addRow(translate("Sampling spacing (m)"), self.spacing)
        self.stride = QSpinBox()
        self.stride.setRange(1, 1000000)
        form.addRow(translate("Cell stride"), self.stride)
        self.limit = QSpinBox()
        self.limit.setRange(1, 20000)
        self.limit.setValue(5000)
        form.addRow(translate("Maximum cells"), self.limit)
        self.size = self.number(float(self.model.widths.min())*.65, .01, 1e9)
        form.addRow(translate("Voxel size (m)"), self.size)
        amplitude = self.model.properties.get("amplitude", np.array([1.]))
        self.vector_scale = self.number(float(2*self.model.widths.min()/max(np.nanmax(amplitude), 1e-12)), .001, 1e12)
        form.addRow(translate("Vector scale (m/SI)"), self.vector_scale)
        self.opacity = self.number(viewer.color_state().opacity, 0., 1.)
        form.addRow(translate("Surface opacity"), self.opacity)
        self.section = QCheckBox(translate("Include active horizontal section"))
        form.addRow(self.section)
        context = QPushButton(context_label())
        context.clicked.connect(self.configure_context)
        form.addRow(context)
        self.status = QLabel(translate("3D limits: 2 million samples, 100000 triangles, 20000 cells. Sampling does not add model resolution."))
        self.status.setWordWrap(True)
        form.addRow(self.status)
        self.apply = QPushButton(translate("View in 3D"))
        self.apply.clicked.connect(self.start)
        form.addRow(self.apply)
        self.integrate = QPushButton(text("Add to integrated 3D scene", "Añadir a la escena 3D integrada", "Adicionar à cena 3D integrada"))
        self.integrate.clicked.connect(lambda: self.start(integrated=True))
        form.addRow(self.integrate)
        cancel = QPushButton(translate("Cancel"))
        cancel.clicked.connect(self.cancel)
        form.addRow(cancel)
        self.property.currentIndexChanged.connect(self.defaults)
        self.kind.currentIndexChanged.connect(self.defaults)
        self.defaults()

    def configure_context(self):
        dialog = ContextDialog(self, self.context_selection)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return False
        self.context_selection = dialog.selection
        self.context_snapshot = dialog.snapshot
        return True

    @staticmethod
    def number(value, low, high):
        spin = CompactValueSpinBox()
        spin.setDecimals(12)
        spin.setRange(low, high)
        spin.setValue(value)
        return spin

    def defaults(self):
        vectors = self.kind.currentData() == "vectors"
        if vectors:
            self.property.setCurrentIndex(self.property.findData("amplitude"))
        self.property.setEnabled(not vectors)
        self.property.setToolTip(translate("MVI arrows are colored by vector amplitude") if vectors else "")
        key = self.property.currentData()
        values = self.model.properties[key]
        levels = default_thresholds(values, key, surfaces=self.kind.currentData() == "surfaces")
        self.threshold.setText(", ".join(format(value, ".2g") for value in levels))
        self.vector_scale.setEnabled(vectors)
        self.vector_scale.setToolTip(translate("Vector scale is available for MVI arrows") if not vectors else "")

    def cancel(self):
        from .inversion_viewer import cancel_task
        task,self.task = self.task,None
        cancel_task(task)
        if task is not None and not self.disposed:
            self.apply.setEnabled(True)
            self.status.setText(translate("Cancelled"))

    def start(self, checked=False, *, reuse=None, integrated=False):
        if self.disposed:
            return
        if self.task:
            self.cancel()
        if reuse is None and not integrated:
            from qgis.PyQt import sip
            reuse = next((canvas for _, canvas in reversed(self.canvases) if not sip.isdeleted(canvas)), None)
        model = self.model
        crs = QgsCoordinateReferenceSystem(model.crs)
        if not crs.isValid() or crs.isGeographic() or crs.mapUnits() != Qgis.DistanceUnit.Meters:
            self.status.setText(translate("3D requires an explicitly declared projected CRS in metres."))
            return
        try:
            levels = [float(s.strip()) for s in self.threshold.text().split(",")]
            if not 1 <= len(levels) <= 8 or not np.isfinite(levels).all():
                raise ValueError()
        except ValueError:
            self.status.setText(translate("Enter one to eight finite thresholds."))
            return
        key, kind = self.property.currentData(), self.kind.currentData()
        options = dict(resolution=self.spacing.value(), stride=self.stride.value(), limit=self.limit.value(),
                       vector_scale=self.vector_scale.value())
        vertical_axis = self.vertical_axis.currentData()
        ve, opacity, size = self.exaggeration.value(), self.opacity.value(), self.size.value()
        pivot, scene, skipped = None, None, []
        if integrated:
            from .integrated_scene import IntegratedScene, model_crs_error
            try:
                scene = IntegratedScene.resume(self.viewer.iface)
            except (TypeError, KeyError, ValueError, RuntimeError, OSError) as error:
                self.status.setText(host_error(error))
                return
            if scene is not None:
                if crs != scene.canvas.mapSettings().crs():
                    self.status.setText(model_crs_error())
                    return
                ve, pivot = scene.controls.record["exaggeration"], scene.controls.record["pivot"]
        context, terrain, raster_drape = self.context_snapshot
        selection = self.context_selection
        from dataclasses import replace
        if integrated and not selection.vectors and scene is None:
            from ..qgis_plugin.integrated_scene_project import drillhole_color_fields, drillhole_layers
            from ..qgis_plugin.scene_context import vector_context

            detected, snapshots, skipped = [], [], []
            for layer in list(drillhole_layers(QgsProject.instance()))[:8]:
                for field in (*drillhole_color_fields(layer), ""):
                    try:
                        snapshot = vector_context(layer, crs, field=field, category="drillholes")
                    except (ValueError, RuntimeError):
                        continue
                    snapshots.append(snapshot)
                    detected.append((layer.id(), field, ""))
                    break
                else:
                    skipped.append(layer.name())
            selection = replace(selection, vectors=tuple(detected))
            context = tuple(snapshots)
        drape = raster_drape if raster_drape is not None else self.drape
        state = replace(self.viewer.color_state(key), opacity=opacity)
        self.viewer.publish_color_state(state)
        if self.viewer.property.currentData() == key:
            self.viewer.opacity.blockSignals(True)
            self.viewer.opacity.setValue(round(opacity*100))
            self.viewer.opacity.blockSignals(False)
        section_z = None
        if self.section.isChecked():
            section_z = self.viewer.level.value()
            if self.viewer.mode.currentIndex() == 0:
                section_z = model.bounds[1, 2]-section_z
        # Leave room for SQLite's journal suffix in deep Windows workspaces.
        # write_scene still rejects an existing destination or staging file.
        path = self.viewer.output / ("scene-"+uuid.uuid4().hex[:16]+".gpkg")
        self.apply.setEnabled(False)
        self.status.setText(translate("Building 3D scene…"))

        def work(task):
            return build_display_record(
                model, key, kind, levels, path, context=context, terrain=terrain, drape=drape,
                vertical_axis=vertical_axis, exaggeration=ve, pivot=pivot, section_z=section_z,
                controls=dict(options, voxel_size=size), cancel=task.isCanceled,
            )

        def finished(error, record=None):
            if self.task is not task:
                return
            self.task = None
            self.apply.setEnabled(True)
            if task.isCanceled() or isinstance(error, SceneCancelled):
                self.status.setText(translate("Cancelled"))
                return
            if error or record is None:
                self.status.setText(host_error(error))
                return
            try:
                record["color_state"] = self.viewer.color_state(record["property"])
                if integrated and record["color_state"].ramp != "custom":
                    scale = record["color_state"]
                    valid_levels = [level for level in levels if level > 0 or not scale.logarithmic]
                    if valid_levels:
                        low, high = scale.limits
                        record["color_state"] = scale.with_limits((min(low, *valid_levels), max(high, *valid_levels)))
                record["section_limits"] = record["color_state"].limits
                if integrated:
                    from .integrated_scene import IntegratedScene
                    panel = IntegratedScene.add_result(self.viewer.iface, model, record, self.viewer.path,
                                                       selection, manifest=getattr(self.viewer, "manifest", None))
                    if scene is None and not self.context_selection.vectors and skipped:
                        panel.status.setText(text("Context layers skipped", "Capas de contexto omitidas",
                                                  "Camadas de contexto ignoradas") + " · " + ", ".join(skipped))
                    self.status.setText(text("Added to the integrated scene.", "Añadido a la escena integrada.",
                                             "Adicionado à cena integrada."))
                    return
                record["theme"] = reuse.tw_legend.controls.theme.currentData() if reuse is not None else "dark"
                record["terrain_opacity"] = reuse.tw_legend.controls.terrain_opacity.value()/100 if reuse is not None else .45
                group = next((item for item in self.viewer.group.findGroups()
                              if item.customProperty("TerraWorkbench/sceneGroup", False)
                              or item.name() in ("View in 3D", "Ver en 3D", "Ver em 3D")), None)
                if group is None:
                    group = self.viewer.group.addGroup(translate("View in 3D"))
                old = list(reuse.tw_layers) if reuse is not None else [
                    node.layer() for node in group.findLayers() if node.layer() is not None
                ]
                layer_names = {
                    layer.customProperty("TerraWorkbench/scenePart"): layer.name()
                    for layer in old
                    if layer.customProperty("TerraWorkbench/property") == record["property"]
                }
                group.setCustomProperty("TerraWorkbench/sceneGroup", True)
                layers = load_scene(record, model, group, opacity=opacity, voxel_size=size, layer_names=layer_names)
                if reuse is None and old:
                    QgsProject.instance().removeMapLayers([layer.id() for layer in old])
                if reuse is None:
                    name = "TerraWorkbench-"+uuid.uuid4().hex[:8]
                    canvas = open_canvas(self.viewer.iface, model, layers, record, name)
                    canvas.tw_dialog = self
                    canvas.tw_legend.controls.opacity.setValue(round(opacity*100))
                    self.canvases.append((name, canvas))
                else:
                    old_parts = {layer.customProperty("TerraWorkbench/scenePart") for layer in old}
                    reuse.tw_layers[:] = layers
                    reuse.mapSettings().setLayers(layers)
                    controls = reuse.tw_legend.controls
                    if record["property"] == controls.record["property"]:
                        record["section_limits"] = controls.record.get("section_limits")
                    controls.record = record
                    controls.sections.set_initial_elevation()
                    controls.terrain_opacity.setEnabled(any(
                        layer.customProperty("TerraWorkbench/scenePart") == "terrain" for layer in layers
                    ))
                    controls.threshold_label.setText(
                        ("≥ " if record.get("selection_threshold") is not None else "")+
                        ", ".join(format_display(value, trailing=False) for value in record["display_thresholds"])+f" {record['units']}")
                    reuse.tw_legend.refresh_scene(record)
                    for key,check in controls.visibility.items():
                        present = any(layer.customProperty("TerraWorkbench/scenePart") == key for layer in layers)
                        check.blockSignals(True)
                        check.setChecked(present and (check.isChecked() if key in old_parts else True))
                        check.setEnabled(present)
                        check.setToolTip(translate("Choose this representation to generate its layer") if not present else "")
                        check.blockSignals(False)
                    controls.update_opacity()
                    if record["exaggeration"] != controls.exaggeration.value():
                        controls.update_exaggeration()
                    controls.sections.refresh()
                    from ..qgis_plugin.inversion_scene import retire_scene_layers
                    retire_scene_layers(reuse, old)
                sampling = record["sampling"]
                label = f'{inversion_property_label(record["property"])} ({record["units"]}) · VE {ve:g}'
                if sampling:
                    label += "\n" + translate("Shown {shown} of {eligible} eligible cells; stride {stride}, cap {limit}.").format(**sampling)
                self.status.setText(label)
            except Exception as failure:
                self.status.setText(host_error(failure))
        task = QgsTask.fromFunction(translate("View in 3D"), work, on_finished=finished)
        self.task = task
        QgsApplication.taskManager().addTask(task)

    def dispose(self):
        if self.disposed:
            return
        self.disposed = True
        self.cancel()
        self.task = None
        self.viewer.iface.mainWindow().removeEventFilter(self)
        try:
            QgsApplication.instance().aboutToQuit.disconnect(self.dispose)
        except (TypeError, RuntimeError):
            pass
        from qgis.PyQt import sip
        for name, canvas in self.canvases:
            if not sip.isdeleted(canvas):
                canvas.tw_release()
                self.viewer.iface.closeMapCanvas3D(name)
        self.canvases.clear()
        self.close()
        # Reloading the viewer replaces this dialog. The dock otherwise
        # retains the hidden child and its previous model indefinitely.
        self.deleteLater()

    def eventFilter(self, watched, event):
        if watched is self.viewer.iface.mainWindow() and event.type() == QEvent.Type.Close:
            self.dispose()
        return super().eventFilter(watched, event)

    def closeEvent(self, event):
        self.cancel()
        super().closeEvent(event)
