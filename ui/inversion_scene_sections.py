"""Independent plane, clipping and curtain controls for the native 3D view."""

from pathlib import Path

from qgis.core import QgsProject
from qgis.PyQt.QtCore import Qt, QTimer
from qgis.PyQt.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QFileDialog, QFormLayout, QGroupBox, QLabel,
    QPushButton, QSlider, QVBoxLayout,
)

from ..qgis_plugin.inversion_scene import (
    clipped_scene_layer, restyle_scene_layer, retire_scene_layers, scene_color_state,
    section_layer, set_section_tiles, sync_clip_style,
)
from ..qgis_plugin.scene_render_queue import scene_edit
from ..terraworkbench_core.inversion_sections import PLANES, display_elevation, volume_section
from .host_errors import host_error
from .i18n import language, translate


def format_plane_distance(coordinate):
    """Keep physical coordinates readable without locale-dependent grouping."""
    unit = "km" if abs(coordinate) >= 10000 else "m"
    value = coordinate / 1000 if unit == "km" else coordinate
    digits = 3 if unit == "km" else 2
    label = f"{value:.{digits}f}".rstrip("0").rstrip(".")
    return f"{'0' if label == '-0' else label} {unit}"


class SceneSections(QGroupBox):
    """Manage transient, reusable render layers without editing the scene source."""

    def __init__(self, controls):
        super().__init__(translate("Volume sections"))
        self.controls = controls
        self.model = controls.model
        self.planes, self.clips, self.sections = {}, {}, {}
        self.trace = self.sheet = self.capture_tool = None
        self.clip_key = None
        self.checks, self.positions, self.labels, self.sides = [], [], [], []
        form = QFormLayout(self)
        self.timer = QTimer(self, interval=180, singleShot=True)
        self.timer.timeout.connect(self.refresh)
        for axis, title in enumerate(("Easting", "Northing", "Elevation")):
            check, slider, label, side = QCheckBox(translate(title)), QSlider(Qt.Orientation.Horizontal), QLabel(), QComboBox()
            slider.setRange(1, 999)
            slider.setValue(500)
            slider.setAccessibleName(translate(title))
            lower, upper = ("Keep below", "Keep above") if axis == 2 else ("Keep lower side", "Keep upper side")
            for key, direction in (("Full volume", 0), (lower, -1), (upper, 1)):
                side.addItem(translate(key), direction)
            side.setAccessibleName(translate(title) + " · " + translate("Volume clipping"))
            self.checks.append(check)
            self.positions.append(slider)
            self.labels.append(label)
            self.sides.append(side)
            form.addRow(check, slider)
            form.addRow(label, side)
            slider.valueChanged.connect(self.queue)
            check.toggled.connect(self.queue)
            side.currentIndexChanged.connect(self.queue)
        self.status = QLabel()
        self.status.setWordWrap(True)
        self.draw = QPushButton(translate("Draw curtain on QGIS map"))
        self.draw.clicked.connect(self.start_capture)
        self.show_curtain = QCheckBox(translate("Show curtain"))
        self.show_curtain.setEnabled(False)
        self.show_curtain.toggled.connect(self.queue)
        self.preview = QPushButton(translate("Section sheet"))
        self.csv = QPushButton(translate("Export section CSV"))
        self.png = QPushButton(translate("Export section PNG"))
        self.preview.clicked.connect(self.show_sheet)
        self.csv.clicked.connect(lambda: self.export("csv"))
        self.png.clicked.connect(lambda: self.export("png"))
        for widget in (self.draw, self.show_curtain, self.preview, self.csv, self.png, self.status):
            form.addRow(widget)
        self.cut_actions(False)
        self.set_initial_elevation()
        self.update_labels()

    @property
    def record(self):
        return self.controls.record

    def cut_actions(self, enabled):
        for button in (self.preview, self.csv, self.png):
            button.setEnabled(enabled)

    def set_initial_elevation(self):
        if self.record.get("section_z") is not None:
            lo, hi = self.model.bounds[:, 2]
            self.positions[2].setValue(round(1000 * (self.record["section_z"] - lo) / (hi - lo)))
            self.checks[2].setChecked(True)

    def queue(self):
        self.update_labels()
        self.timer.start()

    def update_labels(self):
        depth = self.record.get("vertical_axis") == "depth"
        self.checks[2].setText(translate("Depth below mesh top" if depth else "Elevation"))
        self.positions[2].setInvertedAppearance(depth)
        for axis, (slider, label, side, check) in enumerate(
                zip(self.positions, self.labels, self.sides, self.checks)):
            coordinate = self.coordinate(axis)
            shown = self.model.bounds[1, 2] - coordinate if axis == 2 and depth else coordinate
            label.setText(format_plane_distance(shown))
            slider.setEnabled(check.isChecked())
            side.setEnabled(check.isChecked())

    def coordinate(self, axis):
        lo, hi = self.model.bounds[:, axis]
        return float(lo + (hi - lo) * self.positions[axis].value() / 1000)

    def set_trace(self, points):
        if not self.controls.alive:
            return
        self.capture_tool = None
        try:
            section = volume_section(self.model, self.record["property"], "line", trace=points)
        except ValueError:
            self.status.setText(translate("The curtain requires a valid trace with at least two distinct points."))
            return
        self.trace = section.trace
        self.sections["line"] = (self.record["property"], section)
        self.show_curtain.setEnabled(True)
        self.show_curtain.setChecked(True)
        self.refresh()

    def start_capture(self):
        if self.controls.scene is not None:
            self.controls.scene.start_pick(self)
            self.status.setText(translate("Click vertices on the map. Right-click to finish, or press Esc to cancel."))
            return
        dialog = getattr(self.controls.canvas, "tw_dialog", None)
        if dialog is not None and not dialog.disposed:
            viewer = dialog.viewer
            viewer.start_transect_pick(self.set_trace)
            self.capture_tool = viewer.tool
            self.status.setText(translate("Click vertices on the map. Right-click to finish, or press Esc to cancel."))

    @scene_edit
    def refresh(self):
        self.timer.stop()
        if not self.controls.alive:
            return
        try:
            key = self.record["property"]
            self.update_labels()
            for axis, check in enumerate(self.checks):
                if check.isChecked():
                    coordinate, plane = self.coordinate(axis), PLANES[axis]
                    existing = self.sections.get(plane)
                    if existing is None or existing[0] != key or existing[1].coordinate != coordinate:
                        self.sections[plane] = (key, volume_section(self.model, key, plane, coordinate))
                    self.update_layer(plane, check.text())
            if self.trace is not None:
                if self.sections["line"][0] != key:
                    self.sections["line"] = (key, volume_section(self.model, key, "line", trace=self.trace))
                if self.show_curtain.isChecked():
                    self.update_layer("line", translate("Show curtain"))
            self.update_clips()
            self.controls.update_visibility()
            self.cut_actions(self.trace is not None)
            self.status.setText("")
            self.redraw_sheet()
        except (ValueError, RuntimeError) as error:
            self.status.setText(host_error(error))

    def update_layer(self, plane, name):
        _, section = self.sections[plane]
        ve = self.record["exaggeration"]
        layer, previous, old_ve = self.planes.get(plane, (None, None, None))
        if layer is None:
            layer = section_layer(self.model, self.record, name)
            self.register_display_layer(layer)
            self.planes[plane] = (layer, None, None)
        if section is not previous or ve != old_ve:
            set_section_tiles(layer, section, self.record)
            self.planes[plane] = (layer, section, ve)

    def register_display_layer(self, layer):
        if self.controls.scene is None:
            QgsProject.instance().addMapLayer(layer, False)
        else:
            # The scene persists the section parameters and regenerates the
            # geometry. Saving a project-owned copy would accumulate orphans.
            layer.setCustomProperty("TerraWorkbench/transientDisplay", True)

    def visible_layers(self):
        selected = [plane for plane, check in zip(PLANES, self.checks) if check.isChecked()]
        if self.show_curtain.isChecked():
            selected.append("line")
        return [self.planes[plane][0] for plane in selected if plane in self.planes]

    def cuts(self):
        cuts = []
        for axis, side in enumerate(self.sides):
            if self.checks[axis].isChecked() and side.currentData():
                coordinate = self.coordinate(axis)
                if axis == 2:
                    coordinate = display_elevation(coordinate, self.record["pivot"], self.record["exaggeration"])
                cuts.append((axis, coordinate, side.currentData()))
        return tuple(cuts)

    def update_clips(self):
        cuts = self.cuts()
        sources = {layer.id(): layer for layer in self.controls.layers
                   if layer.customProperty("TerraWorkbench/scenePart") in ("voxels", "vectors", "isosurfaces", "blocks")}
        previous = [self.clips.pop(key) for key in list(self.clips) if key not in sources]
        retire_scene_layers(self.controls.canvas, previous)
        clip_key = (cuts, tuple(sources), self.record["exaggeration"])
        if cuts and clip_key != self.clip_key:
            for key, source in sources.items():
                layer = clipped_scene_layer(source, self.clips.get(key), cuts)
                if key not in self.clips:
                    self.register_display_layer(layer)
                    self.clips[key] = layer
        self.clip_key = clip_key

    def model_layer(self, source):
        return self.clips.get(source.id(), source) if self.clip_key and self.clip_key[0] else source

    def apply_color_state(self, state):
        for layer, _, _ in self.planes.values():
            restyle_scene_layer(layer, state)
        for source in self.controls.layers:
            if source.id() in self.clips:
                sync_clip_style(source, self.clips[source.id()])
        self.redraw_sheet()

    def sheet_args(self):
        return (self.sections["line"][1], self.model, scene_color_state(self.record, self.model),
                self.record["exaggeration"])

    def show_sheet(self):
        from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
        from matplotlib.figure import Figure

        if self.sheet is None:
            self.sheet = QDialog(self)
            self.sheet.setWindowTitle(translate("Section sheet"))
            self.sheet.resize(980, 620)
            canvas = FigureCanvasQTAgg(Figure(figsize=(11, 7)))
            self.sheet.plot = canvas
            QVBoxLayout(self.sheet).addWidget(canvas)
        self.sheet.show()
        self.sheet.raise_()
        self.redraw_sheet()

    def redraw_sheet(self):
        if self.sheet is not None and self.sheet.isVisible():
            from .inversion_section_sheet import draw_section_sheet

            plot = self.sheet.plot
            draw_section_sheet(plot.figure, *self.sheet_args(), language_code=language())
            plot.draw_idle()

    def export(self, kind, path=None):
        from matplotlib.figure import Figure
        from .inversion_section_sheet import save_section_csv, save_section_png, section_metadata

        if self.trace is None:
            return
        if path is None:
            title = translate("Export section CSV" if kind == "csv" else "Export section PNG")
            path, _ = QFileDialog.getSaveFileName(self, title, "", f"{kind.upper()} (*.{kind})")
        if path:
            try:
                path = Path(path)
                if path.suffix.casefold() != "." + kind:
                    path = path.with_suffix("." + kind)
                self.refresh()
                if kind == "csv":
                    save_section_csv(path, self.sheet_args()[0], section_metadata(*self.sheet_args()))
                else:
                    save_section_png(path, Figure(figsize=(11, 7)), *self.sheet_args())
                return path
            except (OSError, RuntimeError, ValueError) as error:
                self.status.setText(host_error(error))

    def stop(self):
        self.timer.stop()
        dialog = getattr(self.controls.canvas, "tw_dialog", None)
        if dialog is not None and self.capture_tool is not None and dialog.viewer.tool is self.capture_tool:
            dialog.viewer.stop_pick()
        if self.sheet is not None:
            self.sheet.close()
        retire_scene_layers(self.controls.canvas, [layer for layer, _, _ in self.planes.values()]
                            + list(self.clips.values()))
        self.planes.clear()
        self.clips.clear()
