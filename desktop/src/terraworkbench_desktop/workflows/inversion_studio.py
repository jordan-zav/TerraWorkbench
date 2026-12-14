"""Core depth estimation, SimPEG launches and inversion result inspection."""

import csv
import importlib.util
from importlib.util import find_spec
from pathlib import Path
import subprocess
import sys

import numpy as np
from PySide6.QtCore import QPointF, Qt, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPen, QPixmap, QPolygonF
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QDoubleSpinBox, QFileDialog, QFormLayout, QHBoxLayout, QLabel,
    QLineEdit, QPlainTextEdit, QPushButton, QScrollArea, QTabWidget, QTableWidget, QVBoxLayout, QWidget,
)

from terraworkbench_core import api, inversion_scene
from terraworkbench_core.filter_recipes import radial_spectrum
from terraworkbench_core.gridding_methods import _remove_plane
from terraworkbench_core.inversion_viewer import ColorState
from terraworkbench_core.spectral_analysis import fit_spectral_depth
from terraworkbench_core.survey_map import survey_map_channels
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg

from ._bridge import TaskDialog, WorkTask, choices, fill_table
from ._locale import localized, text
from .grid_filter_dock import grid_axes, read_grid, rgba_image
from ..resources import repository_file
from ..contracts import CursorSyncState
from ..engine.i18n import translator


def _transect_factory():
    source = repository_file("ui/inversion_transect.py")
    if source is None:
        raise FileNotFoundError("Bundled transect viewer resource unavailable")
    spec = importlib.util.spec_from_file_location("terraworkbench_transect_view", source)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.create_transect_widget


def write_csv(path, columns, rows):
    with Path(path).open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(columns)
        writer.writerows(rows)


def button(layout, title, callback):
    item = QPushButton(title)
    item.clicked.connect(callback)
    layout.addWidget(item)
    return item


class _Studio(TaskDialog):
    def __init__(self, title, parent):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(720, 610)
        self.layout = QVBoxLayout(self)
        self.editor = QWidget()
        self.layout.addWidget(self.editor)
        self.form = QFormLayout(self.editor)
        self.log = QPlainTextEdit(readOnly=True)
        self.log.setMaximumBlockCount(500)
        self.layout.addWidget(self.log, 1)
        controls = QHBoxLayout()
        self.layout.addLayout(controls)
        self.run_button = button(controls, "Run", self.run)
        button(controls, "Cancel / Close", self.reject)
        self.task = WorkTask(self)
        self.task.progress.connect(self._message)
        self.task.failed.connect(self._message)
        self.task.busy_changed.connect(self._busy)

    def _busy(self, busy):
        self.editor.setEnabled(not busy)
        self.run_button.setEnabled(not busy)

    def _message(self, message):
        self.log.appendPlainText(text(message))

    def path_field(self, label, selected="", *, directory=False):
        row = QHBoxLayout()
        field = QLineEdit(str(selected or ""))
        row.addWidget(field)

        def browse():
            if directory:
                path = QFileDialog.getExistingDirectory(self, text(label))
                path = str(Path(path) / "inversion") if path else ""
            else:
                path, _ = QFileDialog.getOpenFileName(self, text(label))
            if path:
                field.setText(path)

        button(row, "…", browse)
        self.form.addRow(label, row)
        return field


@localized
class DepthEstimationDialog(_Studio):
    solutions_ready = Signal(dict)

    def __init__(self, raster=None, parent=None):
        super().__init__("Source-depth estimation", parent)
        self.raster = self.path_field("Source GeoTIFF", raster)
        self.method = choices(self.form, "Method", (("euler", "Euler 3D"), ("werner", "Werner"),
                                                    ("spi", "SPI"), ("spectrum", "Radial power spectrum")))
        self.params = QLineEdit()
        self.params.setPlaceholderText("Optional Core options as JSON")
        self.form.addRow("Options", self.params)
        self.table = QTableWidget()
        self.layout.insertWidget(1, self.table, 2)
        self.result = None
        button(self.layout, "Send solutions to map", self.publish)
        button(self.layout, "Export CSV", self._export)
        self.task.completed.connect(self._completed)

    def run(self):
        import json

        source, method = self.raster.text(), self.method.currentData()
        try:
            options = json.loads(self.params.text() or "{}")
            if not isinstance(options, dict):
                raise ValueError("Options must be a JSON object.")
        except ValueError as error:
            self.log.appendPlainText(str(error))
            return

        def work(canceled, progress):
            values, profile, unit = read_grid(source)
            x, y = grid_axes(profile)
            progress(f"Computing {method}")
            if canceled():
                raise InterruptedError("Canceled")
            if method == "spectrum":
                dx, dy = profile["transform"].a, -profile["transform"].e
                if not np.isclose(dx, dy):
                    raise ValueError("Radial spectrum requires square cells.")
                fit_range = options.pop("fit_range", None)
                result = radial_spectrum(values[::-1], dx, units=unit, canceled=canceled, **options)
                k, power = result["wavenumber_rad_per_m"], result["mean_power"]
                summary = ""
                if fit_range is not None:
                    depth = fit_spectral_depth(k, power, fit_range=fit_range)
                    summary = f"Fitted depth {depth['depth_m']:.3g} m"
                return {"columns": ("k (rad/m)", "Power"), "rows": list(zip(k, power)), "summary": summary}
            settings = {"depth_bounds": (0., 5000.)}
            if method in ("euler", "werner"):
                settings.update(window_size=15, stride=3, max_relative_residual=.2, max_condition=1e6)
            if method == "euler":
                settings.update(structural_index=1., max_relative_depth_error=.2)
            elevation = options.pop("elevation", 0.)
            result, _ = api.run_operation("depth.interpret_grid", method=method, x=x, y=y[::-1],
                                          elevation=elevation, field=values[::-1], **{**settings, **options})
            rows = [(item["x"], item["y"], item["depth"]) for item in result["solutions"]]
            return {"columns": ("Easting", "Northing", "Depth (m)"), "rows": rows,
                    "crs": str(profile["crs"]), "summary": f"{len(rows)} solutions"}

        self.task.start(work)

    def _completed(self, result):
        self.result = result
        fill_table(self.table, result["columns"], result["rows"][:5000])
        self.log.appendPlainText(result["summary"])

    def publish(self):
        if self.result and self.result.get("crs") and self.result["rows"]:
            rows = np.array(self.result["rows"])
            self.solutions_ready.emit(dict(name=text("Source depth"), xyz=rows, values=rows[:, 2],
                                           unit="m", crs=self.result["crs"]))

    def _export(self):
        if self.result:
            path, _ = QFileDialog.getSaveFileName(self, text("Depth results"), "", "CSV (*.csv)")
            if path:
                try:
                    write_csv(path, self.result["columns"], self.result["rows"])
                except OSError as error:
                    self.log.appendPlainText(str(error))


@localized
class Inversion3DDialog(_Studio):
    inversion_completed = Signal(object)

    def __init__(self, store=None, database=None, parent=None):
        super().__init__("3D inversion · SimPEG", parent)
        self.store, self.database = store, database
        self.kind = choices(self.form, "Model", (("gravity", "Density contrast (g/cm³)"),
                                                 ("susceptibility", "Scalar susceptibility (SI)"),
                                                 ("mvi", "Vector MVI (effective SI)")))
        self.regional = choices(self.form, "Remove regional", (("none", "None"), ("median", "Median"),
                                                               ("plane", "Local plane")))
        self.options = {}
        for key, caption, value in (
            ("cell_xy", "Horizontal cell (m)", "400"), ("cell_z", "Vertical cell (m)", "200"),
            ("depth", "Depth (m)", "600"), ("padding", "Padding cells", "2"),
            ("iterations", "Maximum iterations", "10"), ("lower", "Lower bound", ""),
            ("upper", "Upper bound", ""), ("sigma", "Constant uncertainty (mGal or nT)", ""),
            ("field_inclination", "Field inclination (°)", "60"),
            ("field_declination", "Field declination (°)", "0"),
            ("field_amplitude", "Field amplitude (nT)", "50000"),
        ):
            self.options[key] = QLineEdit(value)
            self.form.addRow(caption, self.options[key])
        self.sign = choices(self.form, "Gravity component", (("down", "Positive down"), ("up", "Positive up")))
        rows = store.channels(database) if store and database else []
        names = [("", "—")] + [(row["name"], f"{row['name']} [{row['unit']}]") for row in rows]
        geometry = survey_map_channels(store, database)[0] if rows else None
        self.bindings = {}
        for key, label, default in (
            ("x", "Easting", geometry.x if geometry else None), ("y", "Northing", geometry.y if geometry else None),
            ("z", "Receiver elevation (positive up)", None), ("value", "Corrected data", None),
            ("uncertainty", "Uncertainty channel (optional)", None),
        ):
            self.bindings[key] = choices(self.form, label, names, default, captions=False)
        self.survey_npz = self.path_field("Survey NPZ (optional)")
        self.terrain_file = self.path_field("Terrain GeoTIFF (optional)")
        self.crs = QLineEdit(geometry.crs or "" if geometry else "")
        self.form.addRow("Projected CRS", self.crs)
        self.destination = self.path_field("New output directory", directory=True)
        self.task.completed.connect(self._completed)

    def run(self):
        try:
            options = {key: (int(field.text()) if key in ("padding", "iterations") else float(field.text()))
                       for key, field in self.options.items() if field.text().strip()}
            destination = self.destination.text().strip()
            if not destination:
                raise ValueError("Choose a new output directory.")
        except ValueError as error:
            self.log.appendPlainText(str(error))
            return
        source = self.survey_npz.text().strip()
        channels = {key: widget.currentData() for key, widget in self.bindings.items()}
        store, database = self.store, self.database
        crs, terrain = self.crs.text().strip(), self.terrain_file.text().strip()
        kind, regional = self.kind.currentData(), self.regional.currentData()
        if kind == "gravity":
            options["gravity_component"] = self.sign.currentData()
        constant = options.pop("sigma", None)

        def work(canceled, progress):
            if source:
                with np.load(source, allow_pickle=False) as data:
                    xyz, values = data["xyz"], data["observed"]
                    sigma = data["standard_deviation"] if "standard_deviation" in data else constant
            else:
                if not store or not database or any(not channels[key] for key in ("x", "y", "z", "value")):
                    raise ValueError("Choose workspace channels or a survey NPZ.")
                arrays = api.read_channels(store, database, [name for name in channels.values() if name])
                xyz = np.column_stack([arrays[channels[key]] for key in ("x", "y", "z")])
                values = arrays[channels["value"]]
                sigma = arrays[channels["uncertainty"]] if channels["uncertainty"] else constant
            if sigma is None:
                raise ValueError("Specify uncertainty in data units.")
            sigma = np.broadcast_to(np.asarray(sigma, float), values.shape)
            valid = np.isfinite(xyz).all(axis=1) & np.isfinite(values) & np.isfinite(sigma)
            progress(f"{valid.sum()} finite observations · {len(valid) - valid.sum()} omitted")
            xyz, values, sigma = xyz[valid], values[valid], sigma[valid]
            if not len(values):
                raise ValueError("No finite observations.")
            prediction = None
            if regional == "median":
                prediction = np.full_like(values, np.median(values), dtype=float)
            elif regional == "plane":
                points = xyz[:, :2]
                _, residual = _remove_plane(points, values, points.mean(axis=0),
                                            np.maximum(np.ptp(points, axis=0), 1), canceled)
                prediction = values - residual
            if crs:
                from pyproj import CRS

                projection = CRS.from_user_input(crs)
                if not projection.is_projected or any(axis.unit_conversion_factor != 1 for axis in projection.axis_info[:2]):
                    raise ValueError("Inversion coordinates require a projected metre CRS.")
            if terrain:
                elevation, profile, _ = read_grid(terrain)
                if not crs or profile["crs"] != crs:
                    raise ValueError("Terrain and inversion coordinates must have the same declared CRS.")
                xx, yy = np.meshgrid(*grid_axes(profile))
                keep = np.isfinite(elevation)
                options["topography"] = np.column_stack((xx[keep], yy[keep], elevation[keep]))
            progress("Starting SimPEG")

            def iteration(index):
                progress(f"SimPEG iteration {index}/{options.get('iterations', 20)}")

            result = api.run_inversion_workflow(
                kind, xyz, values, sigma, output_directory=destination, crs=crs, regional_prediction=prediction,
                cancel_callback=canceled, progress_callback=iteration, **options,
            )
            progress(f"Weighted RMS {result.diagnostics['weighted_rms']:.4g}")
            return Path(destination) / "model.npz"

        self.task.start(work)

    def _completed(self, path):
        self.log.appendPlainText(str(path))
        self.inversion_completed.emit(path)


class _Isometric(QWidget):
    """Draw vectorized projected centers and real-coordinate scene extents."""

    projection = np.array([[.707, .408], [-.707, .408], [0., -.816]])

    def __init__(self):
        super().__init__()
        self.setMinimumSize(320, 220)
        self.scene = None

    def paintEvent(self, _):
        if self.scene is None:
            return
        with QPainter(self) as painter:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            box = self.scene["box"] @ self.projection
            lo, hi = box.min(axis=(0, 1)), box.max(axis=(0, 1))
            scale = np.min((np.array([self.width(), self.height()]) - 36) / np.maximum(hi - lo, 1e-9))
            offset = (np.array([self.width(), self.height()]) - (lo + hi) * scale) / 2
            painter.setPen(QPen(self.palette().text().color(), 1))
            for a, b in box * scale + offset:
                painter.drawLine(QPointF(*a), QPointF(*b))
            if (terrain := self.scene["terrain"]) is not None:
                painter.setPen(QPen(QColor("#78a886"), 1))
                xy = (terrain.vertices @ self.projection) * scale + offset
                for face in terrain.faces[:3000]:
                    painter.drawPolygon(QPolygonF([QPointF(*xy[i]) for i in face]))
            voxels = self.scene["voxels"]
            xy = (voxels["points"] @ self.projection) * scale + offset
            for points, caption in ((xy[voxels["values"] < 0], "#52a3ea"), (xy[voxels["values"] >= 0], "#e1874e")):
                pen = QPen(QColor(caption), 4)
                pen.setCapStyle(Qt.PenCapStyle.RoundCap)
                painter.setPen(pen)
                if len(points):
                    painter.drawPoints(QPolygonF([QPointF(*point) for point in points]))


_VTK_RENDER = """
import sys
import pyvista as pv
from PIL import Image
from terraworkbench_core.api import load_inversion_result
from terraworkbench_core.inversion_scene import build_scene

path, prop, mode = sys.argv[1:]
model = load_inversion_result(path)
values = model.properties[prop][model.active]
import numpy as np
level = float(np.nanpercentile(values, 75)) if mode == 'surfaces' else float(np.nanmin(values))
scene = build_scene(model, prop, mode, [level])
plot = pv.Plotter(off_screen=True, window_size=(900, 640))
plot.set_background('#17212c')
for edge in scene['box']:
    plot.add_mesh(pv.Line(*edge), color='#87939d')
if scene['voxels'] is not None:
    data = scene['voxels']
    offsets = np.array([[x, y, z] for z in (-.5, .5) for y in (-.5, .5) for x in (-.5, .5)])
    vertices = (data['points'][:, None, :] + model.widths[data['indices'], None, :] * offsets).reshape(-1, 3)
    cells = np.column_stack((np.full(len(data['points']), 8), np.arange(len(vertices)).reshape(-1, 8)))
    mesh = pv.UnstructuredGrid(cells.ravel(), np.full(len(cells), pv.CellType.VOXEL, np.uint8), vertices)
    mesh.cell_data[scene['units']] = data['values']
    plot.add_mesh(mesh, scalars=scene['units'])
for surface in [*scene['surfaces'], scene['terrain']]:
    if surface is not None:
        faces = np.column_stack((np.full(len(surface.faces), 3), surface.faces))
        plot.add_mesh(pv.PolyData(surface.vertices, faces), color='#93ad9e' if surface is scene['terrain'] else '#f0ad67')
plot.view_isometric()
image = plot.show(screenshot=True, return_img=True, auto_close=True)
Image.fromarray(image).save(sys.stdout.buffer, format='PNG')
"""


@localized
class InversionViewerDock(QWidget):
    map_requested = Signal(dict)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Inversion viewer")
        self.host = parent if hasattr(parent, "map") else None
        self.model = self.fit = None
        self.render_task = WorkTask(self, use_pool=True)
        self.render_task.completed.connect(self._rendered)
        self.render_task.failed.connect(self._render_failed)
        root = QVBoxLayout(self)
        fields = QFormLayout()
        root.addLayout(fields)
        self.property = choices(fields, "Property", [])
        self.property.currentIndexChanged.connect(self._update)
        self.tabs = QTabWidget()
        root.addWidget(self.tabs)

        def add_scrollable_tab(panel, title):
            page = QScrollArea()
            page.setWidgetResizable(True)
            page.setWidget(panel)
            self.tabs.addTab(page, title)

        self.sections = {}
        for plane in ("xy", "xz", "yz"):
            panel = QWidget()
            layout = QVBoxLayout(panel)
            controls = QFormLayout()
            layout.addLayout(controls)
            coordinate = QDoubleSpinBox(decimals=3, minimum=-1e12, maximum=1e12)
            controls.addRow("Elevation / coordinate (m)", coordinate)
            depth = QCheckBox("XY depth below mesh top")
            if plane == "xy":
                controls.addRow(depth)
            image = QLabel(alignment=Qt.AlignmentFlag.AlignCenter)
            colorbar = QLabel(alignment=Qt.AlignmentFlag.AlignCenter)
            layout.addWidget(image, 1)
            layout.addWidget(colorbar)
            self.sections[plane] = (coordinate, depth, image, colorbar)
            coordinate.valueChanged.connect(lambda _, p=plane: self._section(p))
            depth.toggled.connect(lambda _, p=plane: self._section(p))
            add_scrollable_tab(panel, plane.upper())
        data = QWidget()
        layout = QVBoxLayout(data)
        self.metrics = QLabel()
        layout.addWidget(self.metrics)
        self.table = QTableWidget()
        layout.addWidget(self.table, 1)
        row = QHBoxLayout()
        layout.addLayout(row)
        for key in ("observed", "predicted", "residual"):
            button(row, f"Map {key}", lambda _, name=key: self.publish(name))
        button(row, "Export CSV", self._export)
        add_scrollable_tab(data, "Data fit")
        from PySide6 import QtWidgets
        self.transect = _transect_factory()(QtWidgets, FigureCanvasQTAgg, api,
                                            language=translator.language, parent=self,
                                            on_cursor=self._transect_cursor)
        translator.language_changed.connect(self._transect_language)
        if parent is not None and hasattr(parent, "map"):
            parent.map.world_clicked.connect(self._transect_map_click)
            parent.map.sample_hovered.connect(self._transect_map_hover)
        view = QWidget()
        view_layout = QVBoxLayout(view)
        self.iso = _Isometric()
        self.rendered = QLabel(alignment=Qt.AlignmentFlag.AlignCenter)
        self.rendered.hide()
        self.scene_status = QLabel("Isometric projection")
        view_layout.addWidget(self.iso, 1)
        view_layout.addWidget(self.rendered, 1)
        view_layout.addWidget(self.scene_status)
        row = QHBoxLayout()
        view_layout.addLayout(row)
        button(row, "Isometric", self._show_iso)
        self.vtk_buttons = [button(row, title, lambda _, mode=mode: self._vtk(mode)) for title, mode in
                            (("PyVista voxels", "voxels"), ("PyVista isosurface", "surfaces"))]
        for control in self.vtk_buttons:
            control.setVisible(bool(find_spec("pyvista")) and QApplication.platformName() not in ("offscreen", "minimal"))
        add_scrollable_tab(view, "3D")
        self.tabs.addTab(self.transect, ("Transect", "Transecto", "Transecto")[("en", "es", "pt").index(translator.language)])

    def load_result(self, path):
        self.path = Path(path)
        self.model = api.load_inversion_result(self.path)
        self.fit = api.load_fit_diagnostics(self.path.parent, model_crs=self.model.crs)
        self.transect.set_result(self.model, self.fit, next(iter(self.model.properties)), self.path.parent)
        if self.fit is not None and self.fit.get("crs_declared", True) and self.host is not None:
            self.map_requested.emit(dict(
                key=f"inversion-observations:{self.path.resolve()}",
                name=text("Observed"), xyz=self.fit["xyz"],
                values=self.fit["observed"], crs=self.fit["crs"],
                unit="mGal" if self.model.metadata.get("kind") == "gravity" else "nT"))
        self.property.blockSignals(True)
        self.property.clear()
        for key, unit in self.model.units.items():
            self.property.addItem(f"{key} [{unit}]", key)
        preferred = self.property.findData("amplitude")
        self.property.setCurrentIndex(max(0, preferred))
        self.property.blockSignals(False)
        for plane, axis in (("xy", 2), ("xz", 1), ("yz", 0)):
            field, depth, _, _ = self.sections[plane]
            field.blockSignals(True)
            depth.blockSignals(True)
            depth.setChecked(False)
            field.setValue(float(np.median(self.model.centers[self.model.active, axis])))
            field.blockSignals(False)
            depth.blockSignals(False)
        if self.fit is not None:
            data = self.fit
            self.metrics.setText(f"WRMS {data['wrms'] if data['wrms'] is not None else '—'}   ·   χ²/N "
                                 f"{data['chi2_per_sample'] if data['chi2_per_sample'] is not None else '—'}")
            fill_table(self.table, ("X", "Y", "Z", "Observed", "Predicted", "Residual"),
                       np.column_stack((data["xyz"], data["observed"], data["predicted"], data["residual"]))[:5000])
        else:
            self.metrics.setText("Data fit unavailable")
            self.table.setRowCount(0)
        self._update()

    def _section(self, plane):
        key = self.property.currentData()
        if not self.model or not key:
            return
        coord, depth, image, legend = self.sections[plane]
        value = coord.value()
        options = {"depth": max(0., value)} if depth.isChecked() else {"coordinate": value}
        span = np.ptp(self.model.bounds, axis=0)
        resolution = max(float(self.model.widths.min()), float(span.max() / 650))
        section = self.model.section(key, plane=plane, resolution=resolution, **options)
        color = ColorState.from_values(key, self.model.properties[key])
        pixels = rgba_image(color.rgba(section.values))
        image.setPixmap(QPixmap.fromImage(pixels).scaled(560, 345, Qt.AspectRatioMode.KeepAspectRatio))
        lo, hi = color.limits
        ramp = rgba_image(color.rgba(np.tile(np.linspace(lo, hi, 256), (12, 1))))
        legend.setPixmap(QPixmap.fromImage(ramp))
        legend.setToolTip(section.units)
        image.setToolTip(f"{lo:.4g} … {hi:.4g} {section.units}")
        coord.setSuffix(f"  ·  {lo:.3g} … {hi:.3g} {section.units}")

    def _update(self):
        key = self.property.currentData()
        if not self.model or not key:
            return
        self.transect.key = key
        if self.transect.polyline is not None:
            self.transect.apply()
        for plane in self.sections:
            self._section(plane)
        finite = self.model.properties[key]
        finite = finite[self.model.active & np.isfinite(finite)]
        if finite.size:
            try:
                self.iso.scene = inversion_scene.build_scene(self.model, key, "voxels", [float(finite.min())])
            except ValueError:
                self.iso.scene = {"box": inversion_scene.mesh_box(self.model), "terrain": None,
                                  "voxels": inversion_scene.voxels(self.model, key, float(finite.min()))}
            self.iso.update()
        self._show_iso()

    def _show_iso(self):
        self.iso.show()
        self.rendered.hide()
        self.scene_status.setText("Isometric · active cell centers")

    def _transect_map_click(self, x, y):
        view = self.transect
        if not view.capture or view.model is None:
            return
        parent = self.host
        if parent is None or not hasattr(parent, "map"):
            return
        keys, _ = parent.map._visible_keys()
        if keys:
            try:
                api.require_metric_crs(view.model.crs, parent.map.layers[keys[0]].crs)
            except ValueError as error:
                view.status.setText(str(error))
                return
        view.capture_points.append([x, y])
        if len(view.capture_points) >= 2:
            view.set_polyline(view.capture_points)

    def _transect_language(self, code):
        self.transect.set_language(code)
        self.tabs.setTabText(self.tabs.indexOf(self.transect),
                             ("Transect", "Transecto", "Transecto")[("en", "es", "pt").index(code)])

    def _transect_map_hover(self, state):
        view = self.transect
        data = view.profile
        if state is None or data is None or not len(data["row"]):
            return
        parent = self.host
        if parent is None or state.survey_id not in parent.map.layers:
            return
        try:
            api.require_metric_crs(view.model.crs, parent.map.layers[state.survey_id].crs)
        except ValueError:
            return
        distance = np.linalg.norm(data["xyz"][:, :2] - [state.x, state.y], axis=1)
        index = int(np.argmin(distance))
        if distance[index] <= view.tolerance.value():
            view.select_row(index)

    def _transect_cursor(self, hit):
        parent = self.host
        if parent is None or not hasattr(parent, "map"):
            return
        keys, _ = parent.map._visible_keys()
        if keys:
            try:
                api.require_metric_crs(self.model.crs, parent.map.layers[keys[0]].crs)
            except ValueError:
                return
        xyz = hit["xyz"]
        parent.map.set_sync_cursor(CursorSyncState("inversion-transect", hit["row"],
                                                    float(xyz[0]), float(xyz[1]),
                                                    station_label=hit["observation_id"]))

    def _vtk(self, mode):
        if self.model is None or self.render_task.busy:
            return
        path, key = str(self.path), self.property.currentData()
        self.scene_status.setText("Rendering with PyVista…")

        def work(canceled, progress):
            process = subprocess.run([sys.executable, "-c", _VTK_RENDER, path, key, mode],
                                     capture_output=True, timeout=35, check=False,
                                     creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            if process.returncode:
                raise RuntimeError("VTK rendering failed")
            return process.stdout

        self.render_task.start(work)

    def _render_failed(self, _):
        self._show_iso()
        self.scene_status.setText("VTK unavailable · isometric projection")

    def _rendered(self, data):
        image = QImage.fromData(data, "PNG")
        if image.isNull():
            self._render_failed("")
            return
        self.iso.hide()
        self.rendered.setPixmap(QPixmap.fromImage(image).scaledToWidth(660, Qt.TransformationMode.SmoothTransformation))
        self.rendered.show()
        self.scene_status.setText("PyVista / VTK")

    def publish(self, key):
        if self.fit is not None:
            self.map_requested.emit({"name": text(key.capitalize()), "xyz": self.fit["xyz"], "values": self.fit[key],
                                     "crs": self.fit["crs"],
                                     "unit": "mGal" if self.model.metadata.get("kind") == "gravity" else "nT"})

    def _export(self):
        if self.fit is not None:
            path, _ = QFileDialog.getSaveFileName(self, text("Data fit"), "", "CSV (*.csv)")
            if path:
                try:
                    data = self.fit
                    sigma = data["sigma"] if data["sigma"] is not None else np.full(len(data["xyz"]), np.nan)
                    write_csv(path, ("x", "y", "z", "observed", "predicted", "residual", "sigma"),
                              np.column_stack((data["xyz"], data["observed"], data["predicted"], data["residual"], sigma)))
                except OSError as error:
                    self.metrics.setText(str(error))
