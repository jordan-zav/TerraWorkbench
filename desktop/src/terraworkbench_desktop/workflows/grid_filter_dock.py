"""Point gridding, sequential raster operators and portable product history."""

from copy import deepcopy
from pathlib import Path
import json

import numpy as np
from PySide6.QtCore import Signal
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import (
    QApplication, QAbstractItemView, QDialog, QFileDialog, QFormLayout, QHBoxLayout, QLabel,
    QLineEdit, QListWidget, QListWidgetItem, QPushButton, QTreeWidget, QTreeWidgetItem,
    QVBoxLayout, QWidget,
)
from PySide6.QtCore import Qt

from terraworkbench_core import api, gravity_corrections as gravity, isostasy, provenance, radiometry, spectral
from terraworkbench_core.gdb_archive import file_sha256
from terraworkbench_core.harmonica_filters import harmonica_product
from terraworkbench_core.magmap_filters import matched_layer_model, matched_transfer, susceptibility_transfer
from terraworkbench_core.terrain_gravity import terrain_correction_prisms
from terraworkbench_core.tilt_noise_advice import tilt_noise_advice
from terraworkbench_core.survey_job_radiometry import ternary_recipe_from_history

from ._bridge import WorkTask, choices, load_json, raster_history, save_json
from ._locale import localized, text
from .survey_job_studio import ConnectedJobStudioDialog

GRADIENT_PREPARATION = dict(
    preparation="historical", detrend_order=1, padding_percent=25.,
    taper_percent=100., transition_distance=6000., edge_distance=0.,
)
FILTERS = {
    "UC": ("Upward continuation", {"param": 100.}),
    "DC": ("Stabilized downward continuation", {"height": 50., "wavelength": 400., "order": 2, "max_gain": 8.}),
    "1VD": ("First vertical derivative", {}), "2VD": ("Second vertical derivative", {}),
    "DX": ("Easting derivative", {}), "DY": ("Northing derivative", {}),
    "THDR": ("Total horizontal derivative", {}), "AS": ("Total gradient amplitude", GRADIENT_PREPARATION),
    "TDR": ("Tilt angle", dict(GRADIENT_PREPARATION, noise_scale=None, crossover_rms=None,
                               horizontal_method=0, cutoff=0., positive_down=True)), "THETA": ("Theta", {}),
    "RTP": ("Reduction to pole", {"inclination": None, "declination": None}),
    "RTE": ("Reduction to equator", {"inclination": None, "declination": None}),
    "LP": ("Gaussian regional", {"param": 300.}), "HP": ("Gaussian residual", {"param": 300.}),
    "BUTTER_LOW": ("Butterworth regional", {"wavelength": 400., "order": 2}),
    "BUTTER_HIGH": ("Butterworth residual", {"wavelength": 400., "order": 2}),
    "COSINE": ("Directional cosine", {"azimuth": 0., "degree": 2.}),
    "MATCHED": ("Matched layer filter", {"shallow": 0., "deep": 0., "output": 0}),
    "SUS": ("Apparent susceptibility", {"field_nt": 50000., "depth": 0., "thickness": 100., "inclination": 90., "declination": 0.}),
    "DENSITY": ("Apparent density", {"kind": "density", "top_depth_m": 0., "thickness_m": 100., "background": 0., "regularization_response": .001, "max_inverse_gain": 10., "minimum_wavelength_m": 200.}),
    "PSEUDOGRAVITY": ("Pseudogravity", {"inclination": None, "declination": None, "scale": 1.}),
    "BOUGUER": ("Simple Bouguer from free-air", {"dem": "", "density_crust": 2670., "density_water": 1040.}),
    "TERRAIN": ("Terrain correction from DEM", {"density_crust": 2670., "density_water": 1040., "clearance_m": .1}),
    "MOHO": ("Airy Moho depth", {"reference_depth": 30000., "density_crust": 2670., "density_mantle": 3270.}),
    "AIRY": ("Spatial Airy residual", {"dem": "", "reference_depth": 30000., "block_size": 2}),
    "AIRY_FFT": ("FFT Airy residual", {"dem": "", "boundary": "periodic", "reference_depth": 30000.}),
    "RGB": ("Ternary RGBA · K / eTh / eU", {"u": "", "th": "", "stretch": "percentile", "lower_percentile": 2., "upper_percentile": 98., "limits": None}),
    "F": ("Radiometric F parameter · K / eTh / eU", {"u": "", "th": "", "minimum_thorium": 0.}),
    "MIRAGE": ("MIRAGE lineaments", {}),
}
CORE_FILTERS = {"UC", "1VD", "2VD", "DX", "DY", "THDR", "AS", "TDR", "RTP", "LP", "HP"}


def read_grid(path, preview=False):
    import rasterio
    from affine import Affine

    with rasterio.open(path) as source:
        transform = source.transform
        crs = source.crs
        if (not crs or not crs.is_projected or crs.linear_units_factor[1] != 1
                or transform.b or transform.d or transform.a <= 0 or transform.e >= 0):
            raise ValueError("A north-up raster in a projected metre CRS is required.")
        scale = max(1, int(np.ceil(max(source.shape) / 360))) if preview else 1
        if min(source.shape) < 2 * scale:
            scale = max(1, min(source.shape) // 2)
        height, width = source.height // scale, source.width // scale
        from rasterio.windows import Window

        values = source.read(1, window=Window(0, 0, width * scale, height * scale),
                             out_shape=(height, width), masked=True).astype(float).filled(np.nan)
        transform *= Affine.scale(scale)
        profile = source.profile.copy()
        profile.update(transform=transform, width=values.shape[1], height=values.shape[0])
        return values, profile, source.units[0] or source.tags(1).get("UNITTYPE", "")


def grid_axes(profile):
    affine = profile["transform"]
    x = affine.c + affine.a * (np.arange(profile["width"]) + .5)
    y = affine.f + affine.e * (np.arange(profile["height"]) + .5)
    return x, y


def _spectral(values, dx, dy, operator, options):
    prepared, state = spectral.prepare_fft_grid(values[::-1], -1, 0, 0,
                                                padding_cells=(16, 16), nodata_policy="nearest")
    east, north, radial = spectral.frequency_grid(prepared.shape, dy, dx)
    if operator in ("RTE", "PSEUDOGRAVITY"):
        dest = (0, options["declination"]) if operator == "RTE" else (90, 0)
        transfer = spectral.magnetic_field_transform(
            east, north, radial, options["inclination"], options["declination"], *dest, max_gain=100,
        )
        if operator == "PSEUDOGRAVITY":
            transfer *= spectral.pseudogravity_transfer(radial, options["scale"])
    elif operator == "DC":
        transfer = spectral.stabilized_downward_continuation(
            radial, options["height"], options["wavelength"], options["order"], options["max_gain"])
    elif operator in ("BUTTER_LOW", "BUTTER_HIGH"):
        function = spectral.butterworth_lowpass if operator == "BUTTER_LOW" else spectral.butterworth_highpass
        transfer = function(radial, options["wavelength"], options["order"])
    elif operator == "COSINE":
        transfer = spectral.directional_cosine(east, north, options["azimuth"], options["degree"])
    elif operator == "MATCHED":
        model = matched_layer_model(prepared, dx, options["shallow"], options["deep"])
        transfer = matched_transfer(radial, model, options["output"])
    else:
        transfer = susceptibility_transfer(east, north, radial, **options)
    return spectral.finish_fft_grid(spectral.apply_transfer(prepared, transfer), state, False)[::-1]


def _airy(values, dem, x, y, mode, options, canceled):
    if mode == "periodic":
        options = {key: value for key, value in options.items() if key != "block_size"}
        dx, dy = x[1] - x[0], y[0] - y[1]
        effect, details = isostasy.airy_root_effect_fft(dem, (dx, dy), boundary="periodic",
                                                      cancelled=canceled, **options)
    elif mode == "spatial":
        from harmonica import prism_gravity

        prisms, density = isostasy.airy_prisms(x, y[::-1], dem[::-1], **options)
        xx, yy = np.meshgrid(x, y)
        effect = isostasy.airy_root_effect((xx, yy, dem), prisms, density, cancelled=canceled,
                                          gravity_backend=prism_gravity)
        details = {"prisms": len(prisms)}
    else:
        raise ValueError("Choose spatial or periodic Airy treatment.")
    return isostasy.airy_residual(values, effect), details


def connected_grid_filter(values, x, y, crs, algorithm, parameters, _folder, canceled):
    """Run the desktop's connected raster extension through the Core job runner."""
    if algorithm != "desktop:airy_residual":
        raise ValueError(f"Unsupported connected raster operator: {algorithm}")
    options = dict(parameters)
    path = options.pop("dem")
    mode = options.pop("mode", "spatial")
    dem, profile, _ = read_grid(path)
    easting, northing = grid_axes(profile)
    if (values.shape != dem.shape or profile["crs"] != crs
            or not np.allclose(x, easting, rtol=0., atol=1e-6)
            or not np.allclose(y, northing[::-1], rtol=0., atol=1e-6)):
        raise ValueError("Airy DEM must share the upstream gridding bounds, spacing and CRS.")
    residual, details = _airy(values[::-1], dem, x, y[::-1], mode, options, canceled)
    return residual[::-1], {"mode": mode, "parameters": options, "diagnostics": details,
                            "source": provenance.file_reference(path)}


def apply_stack(source, steps, *, output=None, preview=False, canceled=None, progress=None):
    """Apply ordered Core operators and persist an embedded provenance document."""
    import rasterio

    values, profile, units = read_grid(source, preview)
    x, y = grid_axes(profile)
    transform = profile["transform"]
    dx, dy = transform.a, -transform.e
    histories = [] if preview else [raster_history(source)]
    inputs = [] if preview else [provenance.file_reference(source, unit=units)]
    history_steps = []
    noise_outputs = []
    rgba = False

    def support(path):
        arrays, other, other_units = read_grid(path, preview)
        if arrays.shape != (len(y), len(x)) or any(other[k] != profile[k] for k in ("crs", "transform")):
            raise ValueError("Support grids must share the source grid alignment and CRS.")
        if not preview:
            histories.append(raster_history(path))
            inputs.append(provenance.file_reference(path, unit=other_units))
        return arrays

    if not steps:
        raise ValueError("Add at least one filter.")
    for index, step in enumerate(steps):
        if canceled and canceled():
            raise InterruptedError("Filter stack canceled.")
        operator, options = step["operator"], deepcopy(step["parameters"])
        title = FILTERS[operator][0]
        if progress:
            progress(f"{index + 1}/{len(steps)}  {title}")
        warnings = []
        if rgba:
            raise ValueError("An RGBA product must be last in the stack.")
        preparation = options.get("preparation", "historical")
        if operator in {"TDR", "AS"} and preparation != "historical":
            from terraworkbench_core.field_units import potential_field_unit
            from terraworkbench_core.prepared_gradient import prepared_gradient

            if preparation not in {"reflect", "nearest"}:
                raise ValueError("Choose historical, reflect or nearest FFT preparation.")
            values_before = values
            options.pop("preparation")
            noise_scale = options.pop("noise_scale", None)
            crossover_rms = options.pop("crossover_rms", None)
            if preparation == "reflect":
                options["transition_distance"] = 0.
            product = "tilt" if operator == "TDR" else "amplitude"
            values = prepared_gradient(values[::-1], x, y[::-1], product=product, **options)[::-1]
            units = "degrees" if operator == "TDR" else potential_field_unit(units, 1, "m")
            warnings.append(f"NoData and edge exclusion: {int(np.isfinite(values).sum())}/{values.size} cells")
            if operator == "TDR" and not preview and (noise_scale is not None or crossover_rms is not None):
                amplitude = prepared_gradient(values_before[::-1], x, y[::-1], product="amplitude", **options)
                review, metrics = tilt_noise_advice(amplitude[::-1], dx, noise_scale=noise_scale,
                                                   crossover_rms=crossover_rms)
                noise_outputs.append((index+1, review, metrics))
                warnings.append(f"Tilt noise review: {metrics['flagged']}/{metrics['cells']} cells")
        elif operator in CORE_FILTERS:
            if operator in {"TDR", "AS"}:
                for key in (*GRADIENT_PREPARATION, "horizontal_method", "cutoff", "positive_down"):
                    options.pop(key, None)
            if not np.isclose(dx, dy):
                raise ValueError("Sequential FFT filters require square cells.")
            angles = {key: options.pop(key, None) for key in ("inclination", "declination")}
            noise_scale = options.pop("noise_scale", None) if operator == "TDR" else None
            crossover_rms = options.pop("crossover_rms", None) if operator == "TDR" else None
            proposals = [{"name": "result", "base": "raw", "steps": [{"filter": operator, **options}]}]
            if not preview and (noise_scale is not None or crossover_rms is not None):
                proposals.append({"name": "TGA", "base": "raw", "steps": [{"filter": "AS"}]})
            data, recipe = api.apply_proposals(values[::-1], dx, proposals, base_units={"raw": units or "1"},
                                               canceled=canceled, **angles)
            values = data["result"][::-1]
            units = recipe["product_units"]["result"]
            warnings = list(recipe["limitations"])
            if "TGA" in data:
                review, metrics = tilt_noise_advice(data["TGA"][::-1], dx, noise_scale=noise_scale,
                                                   crossover_rms=crossover_rms)
                noise_outputs.append((index+1, review, metrics))
                warnings.append(f"Tilt noise review: {metrics['flagged']}/{metrics['cells']} cells")
        elif operator == "THETA":
            from xarray import DataArray

            mask = ~np.isfinite(values)
            ascending = spectral.nearest_fill_workspace(values)[::-1]
            grid = DataArray(ascending, coords={"northing": y[::-1], "easting": x},
                             dims=("northing", "easting"))
            values = harmonica_product(grid, "theta").values[::-1]
            values[mask] = np.nan
            units = "degrees"
        elif operator in ("BOUGUER", "AIRY", "AIRY_FFT"):
            dem = support(options.pop("dem"))
            if operator == "BOUGUER":
                values = gravity.complete_bouguer_anomaly_from_free_air(values, gravity.bouguer_plate_correction(dem, **options), 0., 0.)
            else:
                mode = options.pop("boundary", "periodic") if operator == "AIRY_FFT" else "spatial"
                values, _ = _airy(values, dem, x, y, mode, options, canceled)
            units = "mGal"
        elif operator == "TERRAIN":
            result = terrain_correction_prisms(x, y[::-1], values[::-1], canceled=canceled, **options)
            values, units = result["terrain_mgal"][::-1], "mGal"
        elif operator == "MOHO":
            values, units = gravity.airy_moho_depth(values, **options), "m"
        elif operator in ("RGB", "F"):
            u, th = (support(options.pop(key)) for key in ("u", "th"))
            rgba = operator == "RGB"
            function = radiometry.ternary_rgb if rgba else radiometry.alteration_f_parameter
            values, units = function(values, u, th, **options), "1" if rgba else "%"
        elif operator == "MIRAGE":
            result, record = api.extract_lineaments(values, pixel_size=dx, preview=preview,
                                                     cancelled=canceled, **options)
            evidence = result if isinstance(result, dict) else vars(result)
            values = next((evidence[key] for key in ("strength", "probability", "response", "mask", "edges")
                           if key in evidence and np.shape(evidence[key]) == values.shape), None)
            if values is None:
                raise ValueError("MIRAGE did not return an aligned raster response.")
            values, units = np.asarray(values, dtype=float), "1"
            warnings = [str(record)]
        elif operator == "DENSITY":
            result, _ = api.run_operation("potential.apparent_property", values=values[::-1], spacing=(dy, dx),
                                          **options)
            values, units = result["property"][::-1], result["recipe"]["property_units"]
        else:
            values = _spectral(values, dx, dy, operator, options)
            if operator == "SUS":
                units = "SI"
            elif operator == "PSEUDOGRAVITY":
                units = "scaled pseudogravity"
        history_steps.append(provenance.step(
            "filter", title, f"terraworkbench:desktop:{operator}", inputs=inputs.copy(),
            parameters=step["parameters"], unit=units, warnings=warnings,
        ))

    if preview:
        return values
    path = Path(output)
    diagnostics = [(path.with_name(f"{path.stem}-tilt-noise-{index}.tif"), review, metrics)
                   for index, review, metrics in noise_outputs]
    for destination in [path, *(file for file, _, _ in diagnostics)]:
        if destination.exists():
            raise FileExistsError(f"Choose a new GeoTIFF path: {destination}")

    def history(bands):
        product = provenance.raster_product(path, arrays=bands, unit=units, crs=str(profile["crs"]), cell_size=dx)
        return provenance.document(product, history_steps, parents=histories)

    if rgba:
        radiometry.write_ternary_geotiff(path, values, transform.to_gdal(), profile["crs"], lambda _, bands: history(bands))
    else:
        with rasterio.open(path, "w", driver="GTiff", height=len(y), width=len(x), count=1,
                           dtype="float64", crs=profile["crs"], transform=transform, nodata=np.nan) as raster:
            raster.write(values, 1)
            if units:
                raster.set_band_unit(1, units)
            raster.update_tags(ns=provenance.DOMAIN, **provenance.metadata(history([values])))
    for destination, review, metrics in diagnostics:
        with rasterio.open(destination, "w", driver="GTiff", height=len(y), width=len(x), count=1,
                           dtype="float64", crs=profile["crs"], transform=transform, nodata=np.nan) as raster:
            raster.write(review, 1)
            raster.set_band_unit(1, "1")
            raster.update_tags(TW_TILT_NOISE=json.dumps(metrics))
    return path


def grid_preview(values):
    from terraworkbench_core.inversion_viewer import ColorState

    if values.ndim == 3:
        valid = np.isfinite(values).all(axis=0)
        rgba = np.zeros((*valid.shape, 4), dtype=np.uint8)
        rgba[valid, :3] = values[:, valid].T.astype(np.uint8)
        rgba[..., 3] = valid * 255
    else:
        color = ColorState.from_values("raster", values)
        rgba = color.rgba(values)
    return rgba_image(rgba)


def rgba_image(values):
    pixels = np.ascontiguousarray(values, dtype=np.uint8)
    height, width = pixels.shape[:2]
    return QImage(pixels.data, width, height, 4 * width, QImage.Format.Format_RGBA8888).copy()


@localized
class StandaloneGriddingDialog(ConnectedJobStudioDialog):
    def __init__(self, store, database, parent=None, *, language=None):
        super().__init__(store, database, parent, language=language, operations=("grid",))
        self.setWindowTitle(self.trio("Grid a point channel", "Interpolar un canal puntual", "Interpolar canal pontual"))
        self.add_button.setEnabled(False)
        self.add_button.hide()
        self.remove_button.hide()
        self.add_step("grid")


@localized
class GridFilterStackDock(QWidget):
    raster_created = Signal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Grid filter stack")
        self.task = WorkTask(self)
        self.task.completed.connect(self._completed)
        self.task.progress.connect(self._status)
        self.task.failed.connect(self._status)
        self.task.busy_changed.connect(self._busy)
        self.source = QLineEdit()
        self.output = QLineEdit()
        self.parameters = QLineEdit()
        self.parameters.setPlaceholderText("Filter parameters as a JSON object")
        root = QVBoxLayout(self)
        self.editor = QWidget()
        root.addWidget(self.editor)
        fields = QVBoxLayout(self.editor)
        form = QFormLayout()
        fields.addLayout(form)
        for title, widget, action in (("Input", self.source, self._open), ("Output", self.output, self._destination)):
            row = QHBoxLayout()
            row.addWidget(widget)
            self._button(row, "…", action)
            form.addRow(title, row)
        self.operator = choices(form, "Operator", [(key, title) for key, (title, _) in FILTERS.items()])
        form.addRow("Parameters", self.parameters)
        self.operator.currentIndexChanged.connect(self._defaults)
        self._defaults()
        self.stack = QListWidget()
        self.stack.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        fields.addWidget(self.stack, 1)
        bar = QHBoxLayout()
        fields.addLayout(bar)
        self._button(bar, "Add", self._add)
        self._button(bar, "Update", self._replace)
        self._button(bar, "Remove", self._remove)
        self.stack.currentItemChanged.connect(self._select)
        bar = QHBoxLayout()
        fields.addLayout(bar)
        self._button(bar, "Save recipe", lambda: self._recipe_file(True))
        self._button(bar, "Load recipe", lambda: self._recipe_file(False))
        self._button(bar, "Quick preview", lambda: self.run_stack(preview=True))
        self._button(bar, "Run to GeoTIFF", self.run_stack)
        self.preview = QLabel()
        self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        root.addWidget(self.preview)
        self.status = QLabel()
        self.status.setWordWrap(True)
        root.addWidget(self.status)
        self.cancel_button = self._button(root, "Cancel", self.task.cancel)
        self.cancel_button.setEnabled(False)

    def _button(self, row, caption, fn):
        button = QPushButton(caption)
        button.clicked.connect(fn)
        row.addWidget(button)
        return button

    def _status(self, message):
        self.status.setText(message)

    def _busy(self, busy):
        self.editor.setEnabled(not busy)
        self.cancel_button.setEnabled(busy)

    def _open(self):
        path, _ = QFileDialog.getOpenFileName(self, text("Source grid"), "", "GeoTIFF (*.tif *.tiff)")
        if path:
            self.source.setText(path)

    def _destination(self):
        path, _ = QFileDialog.getSaveFileName(self, text("Output grid"), "", "GeoTIFF (*.tif *.tiff)")
        if path:
            self.output.setText(path)

    def _defaults(self):
        self.parameters.setText(json.dumps(FILTERS[self.operator.currentData()][1]))

    def _parameters(self):
        parameters = json.loads(self.parameters.text() or "{}")
        if not isinstance(parameters, dict):
            raise ValueError("Enter a JSON object for filter parameters.")
        return parameters

    def _add(self):
        try:
            self.add_filter(self.operator.currentData(), self._parameters())
        except ValueError as error:
            self._status(str(error))

    def _replace(self):
        item = self.stack.currentItem()
        if item:
            try:
                self._set_item(item, self.operator.currentData(), self._parameters())
            except ValueError as error:
                self._status(str(error))

    def _remove(self):
        if self.stack.currentRow() >= 0:
            self.stack.takeItem(self.stack.currentRow())

    def _select(self, item, _):
        if item:
            step = item.data(Qt.ItemDataRole.UserRole)
            self.operator.setCurrentIndex(self.operator.findData(step["operator"]))
            self.parameters.setText(json.dumps(step["parameters"]))

    @staticmethod
    def _set_item(item, operator, parameters):
        title, defaults = FILTERS[operator]
        item.setText(title)
        item.setData(Qt.ItemDataRole.UserRole, {"operator": operator, "parameters": {**defaults, **parameters}})

    def add_filter(self, operator, parameters=None):
        item = QListWidgetItem()
        self._set_item(item, operator, parameters or {})
        self.stack.addItem(item)
        return item

    def recipe(self):
        return {"schema": "terraworkbench-desktop-filter-stack", "version": 1,
                "steps": [self.stack.item(i).data(Qt.ItemDataRole.UserRole) for i in range(self.stack.count())]}

    def _recipe_file(self, saving):
        pick = QFileDialog.getSaveFileName if saving else QFileDialog.getOpenFileName
        path, _ = pick(self, text("Filter recipe"), "", "JSON (*.json)")
        if path:
            try:
                if saving:
                    save_json(path, self.recipe())
                else:
                    value = load_json(path)
                    if (value["schema"], value["version"]) != ("terraworkbench-desktop-filter-stack", 1):
                        raise ValueError("Unsupported filter recipe.")
                    loaded = []
                    for step in value["steps"]:
                        item = QListWidgetItem()
                        self._set_item(item, step["operator"], step["parameters"])
                        loaded.append(item)
                    self.stack.clear()
                    for item in loaded:
                        self.stack.addItem(item)
            except (ValueError, OSError, KeyError, TypeError) as error:
                self._status(str(error))

    def run_stack(self, *, preview=False):
        source, output = self.source.text().strip(), self.output.text().strip()
        steps = self.recipe()["steps"]
        if not source or (not preview and not output):
            self._status("Choose source and output GeoTIFF paths.")
            return
        self.task.start(lambda canceled, progress: apply_stack(
            source, steps, output=output, preview=preview, canceled=canceled, progress=progress,
        ))

    def _completed(self, result):
        if isinstance(result, Path):
            self._status(str(result))
            self.raster_created.emit(result)
        else:
            self.preview.setPixmap(QPixmap.fromImage(grid_preview(result)).scaled(
                360, 240, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
            self._status("Decimated preview · verify the full-resolution product before interpretation.")


@localized
class ProvenanceInspectorDialog(QDialog):
    def __init__(self, path, parent=None):
        super().__init__(parent)
        self.path = Path(path)
        self.history = raster_history(path)
        self.setWindowTitle(f"Processing history · {self.path.name}")
        self.resize(880, 560)
        root = QVBoxLayout(self)
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["History", "Value"])
        root.addWidget(self.tree)
        source = QTreeWidgetItem(self.tree, [self.path.name, file_sha256(self.path)])
        self.branches = self._ternary_branches()
        if self.branches:
            branch_item = QTreeWidgetItem(source, ["Ternary · K / eTh / eU", "3 branches"])
            self.branch_item = branch_item
            self._children(branch_item, self.branches)
            branch_item.setExpanded(True)
            for index in range(branch_item.childCount()):
                branch_item.child(index).setExpanded(True)
        self._children(source, self.history)
        source.setExpanded(True)
        self.tree.setColumnWidth(0, 290)
        buttons = QHBoxLayout()
        root.addLayout(buttons)
        copy = QPushButton("Copy summary")
        copy.clicked.connect(self._copy)
        export = QPushButton("Export JSON")
        export.clicked.connect(self._export)
        buttons.addWidget(copy)
        buttons.addWidget(export)

    def _ternary_branches(self):
        import rasterio

        with rasterio.open(self.path) as dataset:
            if [band.name for band in dataset.colorinterp] != ["red", "green", "blue", "alpha"]:
                return {}
            try:
                plan = ternary_recipe_from_history(self.history)
            except ValueError:
                plan = None
            steps = {step["id"]: step for step in plan["steps"]} if plan else {}
            bindings = plan["steps"][-1]["channels"] if plan else {}
            metadata = self.history["steps"][-1] if self.history["steps"] else {}
            sources = metadata.get("inputs", [])

            def trace(binding):
                lineage, channels = {}, {}
                pending = [binding]
                while pending:
                    reference = pending.pop()
                    if not reference.startswith("@"):
                        channels[reference] = plan.get("input_metadata", {}).get(reference, {})
                        continue
                    parent, _ = reference[1:].split(".", 1)
                    if parent not in lineage:
                        lineage[parent] = steps[parent]
                        pending.extend(steps[parent]["channels"].values())
                return {"binding": binding, "channels": channels,
                        "steps": [step for step in steps.values() if step["id"] in lineage]}

            return {
                element: {"name": element, "unit": unit, "band": index,
                          "sha256": provenance.array_digest([dataset.read(index)]),
                          "source": trace(bindings[key]) if key in bindings else (
                              sources[source_index] if len(sources) > source_index else {}
                          )}
                for index, (element, unit, key, source_index) in enumerate(
                    (("K", "%", "value", 0), ("eTh", "ppm", "th", 2), ("eU", "ppm", "u", 1)), 1)
            }

    def _children(self, parent, data):
        entries = data.items() if isinstance(data, dict) else enumerate(data)
        for key, value in entries:
            if isinstance(value, (dict, list)):
                label = value.get("title", value.get("name", str(key))) if isinstance(value, dict) else str(key)
                item = QTreeWidgetItem(parent, [str(label), f"{len(value)}"])
                self._children(item, value)
            else:
                item = QTreeWidgetItem(parent, [str(key), str(value)])
                item.setToolTip(1, str(value))

    def _copy(self):
        product = self.history["product"]
        steps = "\n".join(f"• {step['title']} [{step['kind']}]" for step in self.history["steps"])
        QApplication.clipboard().setText(f"{self.path.name}\n{product.get('unit', '')}\n{steps}")

    def _export(self):
        path, _ = QFileDialog.getSaveFileName(self, text("Export history"), str(self.path.with_suffix(".json")), "JSON (*.json)")
        if path:
            try:
                save_json(path, self.history)
            except OSError as error:
                self.setWindowTitle(str(error))
