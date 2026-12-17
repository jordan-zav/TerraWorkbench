"""Build and execute connected survey recipes against a workspace database."""

from copy import deepcopy
import json

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QFileDialog, QFormLayout, QHBoxLayout, QInputDialog, QLabel, QLineEdit, QListWidget,
    QPushButton, QScrollArea, QSplitter, QTabWidget, QTableWidget, QVBoxLayout, QWidget,
)

from terraworkbench_core import api
from terraworkbench_core.radiometry import IAEA_STRIPPING_GRADIENTS
from terraworkbench_core.survey_job_gravity import (
    BOUGUER_STEPS, _gravity_channel_defaults, _gravity_height_reference, gravity_bouguer_roles,
    gravity_record_roles,
)
from terraworkbench_core.survey_job_radiometry import (
    CONCENTRATION_NAMES, CONCENTRATION_UNITS, RADIOMETRY_STEPS, SOURCE_NAMES, STP_NAMES,
    required_radiometry_bindings, ternary_recipe_from_history,
)
from terraworkbench_core.survey_jobs import REQUIRED_CHANNELS, survey_job_channel_defaults, survey_job_outputs
from terraworkbench_core.survey_map import survey_map_channels

from ._bridge import TaskDialog, WorkTask, choices, fill_table, load_json, raster_history, save_json, survey_bridge, translated
from ._locale import localized, text
from ..engine.i18n import translator

METHODS = (("idw", "IDW"), ("traverse_cubic", "Bidirectional natural cubic"),
           ("traverse_pchip", "Bidirectional PCHIP"), ("minimum_curvature", "Minimum curvature"))
SMOOTHING = (("none", "None"), ("hann", "Hann"), ("moving_average", "Moving average"),
             ("savitzky_golay", "Savitzky–Golay"))
STRETCHES = (("", "Off"), ("percentile", "P2–P98"), ("equalized", "Equalized"), ("physical", "Fixed limits"))

OPERATIONS = {
    "qc": "Flight QC", "magnetic": "Diurnal / base correction", "igrf": "IGRF removal",
    "formula": "Meter calibration / channel formula", "gravity_record": "Meter, drift, tides and Eötvös", "gravity_normal": "Normal gravity · GRS80",
    "gravity_free_air": "Free-air / gravity disturbance", "gravity_bouguer": "Simple Bouguer",
    "gravity_complete": "Complete / coastal Bouguer · TC_Omega", "gravity_density": "Density estimate",
    "rad_qc": "Window and live-time QC", "rad_live": "Live / dead time",
    "rad_background": "Aircraft and cosmic background", "rad_radon": "Radon",
    "rad_stripping": "Compton stripping", "rad_height": "STP effective height",
    "rad_concentration": "Concentrations and absorbed dose", "rad_ratios": "Radioelement ratios",
    "level": "Control-line levelling", "grid": "Gridding / ternary RGBA", "microlevel": "Microlevelling",
    "filter": "Airy isostatic residual",
}
DISCIPLINES = {
    "mag": ("qc", "magnetic", "igrf", "level", "grid", "microlevel"),
    "grav": ("formula",) + tuple(key for key in OPERATIONS if key.startswith("gravity_")) + ("level", "grid", "filter"),
    "rad": (*RADIOMETRY_STEPS, "level", "grid"),
}
OPTIONS = {
    "magnetic": {"clock": "GPS_SECONDS_1980", "base": {}, "corrections": {}, "base_reference_mode": (("median", "Median"), ("", "First reference"))},
    "igrf": {"date": ""},
    "formula": {"expression": "value", "unit": "mGal"},
    "gravity_record": {
        "drift_mode": (("none", "Off"), ("rate", "Linear rate"), ("repeat", "Fixed base repeats"),
                       ("network", "Sparse circuit network · multibase_linear")),
        "drift_rate": 0., "base_gravity": 0., "anchors_mgal": {},
        "tide_mode": (("none", "Off"), ("field", "Measured"), ("longman", "Longman 1959")),
        "tide_epoch": "", "tide_factor": None,
        "eotvos_sign": ((0, "Off"), (1, "+1"), (-1, "−1")),
        "eotvos_model": (("spherical", "Spherical"), ("harlan_airborne", "Harlan airborne (1968)")),
        "eotvos_ellipsoid": (("WGS84", "WGS84"), ("GRS80", "GRS80")),
        "flight_height_reference": (("ellipsoid", "Ellipsoid"), ("MSL", "MSL")),
        "reading_error": .01, "outlier_sigma": 3.,
    },
    "gravity_free_air": {"height_reference": (("MSL", "Orthometric · MSL"), ("ellipsoid", "First-order ellipsoidal disturbance"))},
    "gravity_bouguer": {"density": 2670., "water_density": None,
                        "bouguer_mode": (("land", "Land"), ("coastal", "Coastal / marine"))},
    "gravity_complete": {"density": 2670., "water_density": None, "dem": "",
                         "bouguer_mode": (("land", "Land"), ("coastal", "Coastal / marine")),
                         "terrain_mode": (("station_relative", "TC_Omega · station plane"), ("finite_mass", "Finite mass"))},
    "rad_qc": {"interval_ms": 1000},
    "rad_live": {"mode": (("live", "Live time"), ("dead", "Dead time")), "interval_ms": 1000, "dead_time_s": None},
    "rad_background": {"hann_cosmic": 1, **dict.fromkeys(
        (prefix + key for prefix in ("aircraft_", "cosmic_") for key in ("k", "u", "th", "total", "upward")), 0.)},
    "rad_radon": {"mode": (("channel", "Supplied channel"), ("upward", "Calibrated upward detector")),
                  "a1": 0., "a2": 0., "au": 0., "ath": 0., "bu": 0., "bth": 0.,
                  "response_k": 0., "response_u": 1., "response_th": 0., "response_total": 0.,
                  "hann_u": 1, "hann_th": 1, "hann_upward": 1},
    "rad_stripping": {**dict.fromkeys(("alpha", "beta", "gamma", "a", "b", "g"), 0.),
                      **dict(zip(("slope_alpha", "slope_beta", "slope_gamma"), IAEA_STRIPPING_GRADIENTS))},
    "rad_height": {"mode": (("effective", "Direct effective height"), ("stp", "Measured pressure and T"),
                           ("barometric", "ISA barometric altitude and T")),
                   "reference_m": 0., **dict.fromkeys(("mu_k", "mu_u", "mu_th", "mu_total"), 0.)},
    "rad_concentration": {**dict.fromkeys(("sensitivity_k", "sensitivity_u", "sensitivity_th", "total_sensitivity"), None)},
    "rad_ratios": {"method": (("point", "Point"), ("accumulated", "Window accumulation")),
                   "min_k_pct": 0.15, "min_eu_ppm": 0., "min_eth_ppm": 0., "radius": 20,
                   "sum_k": 1, "sum_u": 5, "sum_th": 5},
    "level": {"method": (("constant", "Constant per line"), ("variable", "Variable along the line"))},
    "grid": {"method": METHODS, "cell_size": 100., "search_radius": 300., "blanking_distance": 300.,
             "working_factor": None, "line_azimuth": None,
             "pre_grid_smooth": SMOOTHING, "smooth_samples": 5, "ternary_stretch": STRETCHES,
             "ternary_limits": None, "tension": .25, "max_iterations": 50},
    "filter": {"grid_step": "", "algorithm_id": "desktop:airy_residual", "unit": "mGal",
               "filter_parameters": {"mode": "spatial", "dem": "", "reference_depth": 30000., "block_size": 2}},
    "microlevel": {"grid_step": "", "line_azimuth": None, "across_wavelength": None, "along_wavelength": None,
                   "maximum_correction": None, "along_smoothing": None},
}
SPATIAL = {"igrf", "gravity_record", "gravity_normal", "gravity_complete", "level", "grid", "microlevel", "filter"}
OPTIONAL = {
    "formula": ("value",), "qc": ("line", "clearance"), "magnetic": ("x", "y", "azimuth", "sensor"),
    "igrf": ("date",), "level": ("sensor", "height"), "grid": ("line", "control", "time", "u", "th", "transverse_gradient"),
    "microlevel": ("line",),
    "gravity_record": ("time", "x", "y", "height", "tide", "line", "flight_height", "geoid_height",
                       "station", "circuit", "reading_std", "base_repeat"),
    "gravity_bouguer": ("water_depth",), "gravity_complete": ("water_depth",),
}
RAD_WINDOWS = {"k", "u", "th", "total", "upward", "cosmic", "radon"}


def _alias(rows, names, units=()):
    for candidate in names:
        for row in rows:
            unit = row["unit"].strip().casefold()
            if row["name"].casefold() == candidate and (not unit or not units or unit in units):
                return row["name"]
    return None


def suggest_channels(store, database, operation, previous, parameters):
    rows = store.channels(database)
    detected, metadata = survey_map_channels(store, database)
    defaults = survey_job_channel_defaults(rows, detected, metadata, previous, operation)
    defaults = _gravity_channel_defaults(rows, operation, defaults)
    if operation == "formula" and parameters.get("unit") == "mGal":
        defaults = _gravity_channel_defaults(rows, "gravity_record", defaults)
    if operation == "gravity_record":
        calibrated = next((step for step in reversed(previous) if step["operation"] == "formula"
                           and step["parameters"].get("unit") == "mGal"), None)
        if calibrated:
            defaults["value"] = f"@{calibrated['id']}.value"
    defaults["control"] = defaults.get("control") or _alias(rows, ("control_mask", "tie_mask", "is_control"))
    defaults["time"] = defaults.get("time") or _alias(rows, ("time_s", "time_seconds", "time"))
    if operation in RADIOMETRY_STEPS:
        for role in RAD_WINDOWS:
            if operation in ("rad_qc", "rad_live") and not str(defaults.get(role) or "").startswith("@"):
                defaults[role] = _alias(rows, SOURCE_NAMES[role], ("cps", "counts/s", "count/s", "c/s", "s-1"))
        defaults["temperature"] = _alias(rows, SOURCE_NAMES["temperature"], ("c", "°c", "degc"))
        if operation == "rad_height":
            mode = parameters.get("mode", "effective")
            defaults["clearance"] = _alias(rows, STP_NAMES if mode == "effective" else SOURCE_NAMES["clearance"], ("m",))
            defaults["pressure"] = _alias(rows, SOURCE_NAMES["pressure"], ("kpa",)) if mode == "stp" else None
            defaults["pressure_hpa"] = (
                _alias(rows, SOURCE_NAMES["pressure_hpa"], ("hpa", "mbar"))
                if mode == "stp" and not defaults["pressure"] else None
            )
            defaults["barometric_altitude"] = _alias(rows, SOURCE_NAMES["barometric_altitude"], ("m",))
        if operation == "rad_stripping":
            defaults["clearance"] = _alias(rows, SOURCE_NAMES["clearance"] + STP_NAMES, ("m",))
    if operation == "rad_ratios" or (operation == "grid" and parameters.get("ternary_stretch")):
        for role, names in CONCENTRATION_NAMES.items():
            reference = next((f"@{step['id']}.{role}" for step in reversed(previous)
                              if step["operation"] == "rad_concentration"), None)
            defaults["value" if role == "k" and operation == "grid" else role] = (
                reference or _alias(rows, names, (CONCENTRATION_UNITS[role],))
            )
    return defaults


def execute_job(store, plan, canceled, progress):
    from .grid_filter_dock import connected_grid_filter

    def report(fraction, step):
        progress(f"{fraction:.0%}  {step}")

    bridge = survey_bridge(store)
    if bridge:
        record, path = bridge.run_job(plan, canceled=canceled, progress=report, grid_filter_runner=connected_grid_filter)
    else:
        record, path = api.run_survey_job(store, plan, canceled=canceled, progress=report, grid_filter_runner=connected_grid_filter)
    records = record["steps"]
    qc = []
    for step in records:
        if network := step["details"].get("network"):
            qc.extend((key, value) for key, value in network.items())
            names = {key: step["channels"][key] for key in ("leverage", "outlier", "station_readings")}
            values = api.read_channels(store, plan["database_id"], names.values())
            count = len(values[names["leverage"]])
            qc.extend((str(index + 1), "  |  ".join(f"{key}={values[name][index]:.4g}"
                                                     for key, name in names.items()))
                      for index in range(min(5000, count)))
            if count > 5000:
                qc.append(("Additional rows", f"{count - 5000} · see published diagnostic channels"))
    return {
        "record": record, "path": path, "database": plan["database_id"], "network_qc": qc,
        "channels": [name for step in records for name in step["channels"].values()],
        "rasters": [store.root / step["details"][key] for step in records
                    for key in ("raster", "ternary_raster", "tilt_noise_review") if step["details"].get(key)],
    }


@localized
class ConnectedJobStudioDialog(TaskDialog):
    job_completed = Signal(dict)

    def __init__(self, store, database, parent=None, *, discipline=None, language=None, operations=None):
        super().__init__(parent)
        self.store, self.database = store, database
        self.language = language or translator.language
        self.steps = []
        self.pinned_plan = None
        self.fields, self.parameters = {}, {}
        self.available = operations or DISCIPLINES.get(discipline, tuple(OPERATIONS))
        self.setWindowTitle(self.trio("Connected Survey Jobs", "Trabajos conectados", "Trabalhos conectados"))
        self.resize(930, 680)
        self.task = WorkTask(self)
        self.task.completed.connect(self._completed)
        self.task.failed.connect(self._error)
        self.task.progress.connect(self._status)
        self.task.busy_changed.connect(self._busy)

        root = QVBoxLayout(self)
        self.tabs = QTabWidget()
        root.addWidget(self.tabs)
        editor = QWidget()
        self.tabs.addTab(editor, self.trio("Recipe", "Receta", "Receita"))
        body = QVBoxLayout(editor)
        splitter = QSplitter()
        body.addWidget(splitter)
        self.step_list = QListWidget()
        splitter.addWidget(self.step_list)
        self.step_list.currentRowChanged.connect(self._show_step)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        splitter.addWidget(self.scroll)
        splitter.setStretchFactor(1, 2)
        addbar = QHBoxLayout()
        body.addLayout(addbar)
        self.operation = choices(QFormLayout(), "", [(op, OPERATIONS[op]) for op in self.available])
        addbar.addWidget(self.operation, 1)
        self.add_button = self._button(addbar, self.trio("Add step", "Agregar paso", "Adicionar etapa"),
                                       lambda: self.add_step(self.operation.currentData()))
        self.remove_button = self._button(addbar, self.trio("Remove last", "Quitar último", "Remover última"), self._remove_last)
        self.qc_table = QTableWidget()
        self.network_tab = self.tabs.addTab(self.qc_table, "Multibase QC")
        self.tabs.setTabEnabled(self.network_tab, False)

        self.status = QLabel()
        self.status.setWordWrap(True)
        root.addWidget(self.status)
        bar = QHBoxLayout()
        root.addLayout(bar)
        self.save_button = self._button(bar, self.trio("Save JSON", "Guardar JSON", "Salvar JSON"), self._save)
        self.load_button = self._button(bar, self.trio("Load JSON", "Cargar JSON", "Carregar JSON"), self._load)
        self.tif_button = self._button(bar, self.trio("Load recipe from GeoTIFF", "Receta desde GeoTIFF", "Receita do GeoTIFF"),
                                       lambda: self._load(True))
        bar.addStretch()
        self.run_button = self._button(bar, self.trio("Run", "Ejecutar", "Executar"), self.run_job)
        self._button(bar, self.trio("Cancel / Close", "Cancelar / Cerrar", "Cancelar / Fechar"), self.reject)
        self._show_step(-1)

    def trio(self, *labels):
        return translated(self.language, *labels)

    def _button(self, layout, title, fn):
        button = QPushButton(title)
        layout.addWidget(button)
        button.clicked.connect(fn)
        return button

    def _error(self, message):
        self._status(message)

    def _status(self, message):
        self.status.setText(message)

    def _busy(self, busy):
        for widget in (self.operation, self.step_list, self.scroll, self.add_button, self.remove_button,
                       self.run_button, self.save_button, self.load_button, self.tif_button):
            widget.setEnabled(not busy)

    def add_step(self, operation, *, step_id=None, channels=None, parameters=None):
        options = {key: val[0][0] if isinstance(val, tuple) else deepcopy(val)
                   for key, val in OPTIONS.get(operation, {}).items()
                   if val is not None and val != ""}
        options.update(parameters or {})
        if operation in SPATIAL:
            detected, _ = survey_map_channels(self.store, self.database)
            if detected.crs:
                options.setdefault("crs", detected.crs)
        if operation in ("microlevel", "filter") and not options.get("grid_step"):
            options["grid_step"] = next((step["id"] for step in reversed(self.steps)
                                         if step["operation"] == "grid"), "")
        ordered = suggest_channels(self.store, self.database, operation, self.steps, options)
        if parameters is None and operation == "grid" and ordered.get("line") and ordered.get("control"):
            options.update(method="traverse_cubic", working_factor=4)
            options.pop("blanking_distance", None)
        if parameters is None and operation == "microlevel":
            options.update(maximum_correction=None, along_smoothing=None)
            self._microlevel_defaults(options, detected)
        if channels is None:
            channels = {key: ordered.get(key) for key in self._roles(operation, options)}
            channels = {key: value for key, value in channels.items() if value}
        step_id = step_id or next(f"s{i}" for i in range(len(self.steps) + 1, len(self.steps) * 2 + 3)
                                  if all(step["id"] != f"s{i}" for step in self.steps))
        step = {"id": step_id, "operation": operation, "channels": dict(channels), "parameters": options}
        self.pinned_plan = None
        self.steps.append(step)
        self.step_list.addItem(f"{step_id} · {OPERATIONS.get(operation, operation)}")
        self.step_list.setCurrentRow(len(self.steps) - 1)
        return step

    def _microlevel_defaults(self, options, detected):
        from terraworkbench_core.microlevel import suggest_microlevel_wavelengths
        from terraworkbench_core.survey_map import build_survey_map

        summary = {}
        if detected.line:
            try:
                summary = build_survey_map(self.store, self.database, channels=detected,
                                           boundary_builder=lambda *args: None).summary
            except (ValueError, ImportError):
                pass
        spacing = summary.get("traverse_spacing_m")
        if spacing:
            options.update(line_spacing_m=spacing, along_smoothing=2 * spacing)
        across, along = suggest_microlevel_wavelengths(spacing)
        if summary.get("traverse_azimuth_deg") is not None:
            options["line_azimuth"] = summary["traverse_azimuth_deg"]
        options.update(across_wavelength=across, along_wavelength=along)

    @staticmethod
    def _roles(operation, parameters):
        required = set(REQUIRED_CHANNELS.get(operation, ()))
        optional = set(OPTIONAL.get(operation, ()))
        if operation == "gravity_record":
            try:
                required, active = gravity_record_roles(parameters)
                optional.update(active)
            except ValueError:
                pass
        if operation in BOUGUER_STEPS:
            required, active = gravity_bouguer_roles(operation, parameters)
            optional.update(active)
        if operation in RADIOMETRY_STEPS:
            required = required_radiometry_bindings(operation, parameters)
            optional.update(RADIOMETRY_STEPS[operation][1])
        return sorted(required | optional)

    def _remove_last(self):
        if self.steps:
            self.pinned_plan = None
            self.steps.pop()
            self.step_list.takeItem(self.step_list.count() - 1)
            self._show_step(self.step_list.currentRow())

    def _show_step(self, index):
        panel = QWidget()
        layout = QVBoxLayout(panel)
        self.scroll.setWidget(panel)
        self.fields, self.parameters = {}, {}
        if index < 0 or index >= len(self.steps):
            layout.addWidget(QLabel(self.trio("Add a step to start.", "Agrega un paso.", "Adicione uma etapa.")))
            return
        step = self.steps[index]
        options = step["parameters"]
        operation = step["operation"]
        bindings = step["channels"]
        form = QFormLayout()
        layout.addLayout(form)
        entries = [("", "—")]
        for row in self.store.channels(self.database):
            entries.append((row["name"], f"{row['name']} [{row['unit']}]" if row["unit"] else row["name"]))
        for earlier in self.steps[:index]:
            for output in survey_job_outputs(earlier):
                reference = f"@{earlier['id']}.{output}"
                entries.append((reference, reference))
        self.datum_warning = QLabel()
        self.datum_warning.setStyleSheet("color: #ce7b23; font-weight: bold;")
        self.datum_warning.setWordWrap(True)
        layout.addWidget(self.datum_warning)
        for role in sorted(set(self._roles(operation, options)) | bindings.keys()):
            values = list(entries)
            selected = bindings.get(role, "")
            if selected not in dict(values):
                values.append((selected, selected))
            combo = choices(form, role.replace("_", " ").capitalize(), values, selected, captions=False)
            self.fields[role] = combo
            combo.currentIndexChanged.connect(
                lambda _, k=role, widget=combo: self._binding_changed(step, k, widget.currentData())
            )
        specifications = OPTIONS.get(operation, {})
        for key, value in specifications.items():
            self._parameter_field(form, step, key, value)
        for key in sorted((options.keys() | ({"crs"} if operation in SPATIAL else set())) - specifications.keys()):
            self._parameter_field(form, step, key, options.get(key, ""))
        if operation in ("gravity_complete", "filter"):
            self._button(layout, "DEM GeoTIFF…", lambda: self._choose_dem(step))
        if operation == "magnetic":
            self._button(layout, self.trio("Add base station…", "Agregar estación base…", "Adicionar estação-base…"),
                         lambda: self._choose_base(step))
        self._button(layout, self.trio("Suggest empty bindings", "Sugerir canales vacíos", "Sugerir canais vazios"),
                     lambda: self._suggest(step, index))
        self._update_datum(step)
        layout.addStretch()

    def _parameter_field(self, form, step, key, specification):
        options = step["parameters"]
        labels = {
            "maximum_correction": ("Maximum correction (field units)", "Corrección máxima (unidades del campo)",
                                   "Correção máxima (unidades do campo)"),
            "along_smoothing": ("Along-line smoothing FWHM (m)", "Suavizado longitudinal FWHM (m)",
                                "Suavização longitudinal FWHM (m)"),
            "line_azimuth": ("Traverse azimuth (degrees)", "Azimut de vuelo (grados)", "Azimute de voo (graus)"),
            "method": ("Method", "Método", "Método"),
            "working_factor": ("Working subdivisions per output cell", "Subdivisiones de trabajo por celda de salida",
                               "Subdivisões de trabalho por célula de saída"),
        }
        label = self.trio(*labels[key]) if key in labels else key.replace("_", " ").capitalize()
        value = options.get(key, "")
        if isinstance(specification, tuple):
            values = list(specification)
            if key in options and value not in dict(values):
                values.append((value, str(value)))
            if key == "method":
                local = self.trio("Bidirectional natural cubic", "Cúbico natural bidireccional",
                                  "Cúbica natural bidirecional")
                values = [(key, local if key == "traverse_cubic" else title) for key, title in values]
            if step["operation"] == "level" and key == "method":
                values = [
                    ("constant", self.trio("Constant per line", "Constante por línea", "Constante por linha")),
                    ("variable", self.trio("Variable along the line", "Variable a lo largo de la línea",
                                           "Variável ao longo da linha")),
                ]
            widget = choices(form, label, values, value)
            widget.currentIndexChanged.connect(lambda _: self._set_parameter(step, key, widget.currentData()))
        else:
            widget = QLineEdit(value if isinstance(value, str) else json.dumps(value, ensure_ascii=False))
            if isinstance(specification, (dict, list)) or specification is None:
                widget.setPlaceholderText("JSON")
            if key in ("maximum_correction", "along_smoothing") and key in options:
                widget.setPlaceholderText(self.trio("Automatic", "Automático", "Automático"))
                if value is None:
                    widget.clear()
            form.addRow(label, widget)
            widget.textChanged.connect(lambda text: self._parse_parameter(step, key, text))
        self.parameters[key] = widget

    def _set_parameter(self, step, key, value):
        self.pinned_plan = None
        operation = step["operation"]
        options = step["parameters"]
        update_roles = {
            ("rad_height", "mode"): ("clearance", "temperature", "pressure", "pressure_hpa", "barometric_altitude"),
            ("grid", "ternary_stretch"): ("value", "u", "th"),
        }.get((operation, key), ())
        old_defaults = {}
        if update_roles:
            previous = self.steps[:self.step_list.currentRow()]
            old_defaults = suggest_channels(self.store, self.database, operation, previous, options)
        if value == "":
            options.pop(key, None)
        else:
            options[key] = value
        if update_roles:
            suggestions = suggest_channels(self.store, self.database, operation, previous, options)
            for role in update_roles:
                widget = self.fields[role]
                if not widget.currentData() or widget.currentData() == old_defaults.get(role):
                    widget.setCurrentIndex(max(0, widget.findData(suggestions.get(role))))
        self._update_datum(step)

    def _parse_parameter(self, step, key, text):
        try:
            value = json.loads(text)
        except ValueError:
            value = text.strip()
        if value == "" and key in ("maximum_correction", "along_smoothing"):
            value = None
        self._set_parameter(step, key, value)

    def _choose_dem(self, step):
        path, _ = QFileDialog.getOpenFileName(self, text("DEM"), "", "GeoTIFF (*.tif *.tiff)")
        if path:
            if step["operation"] == "filter":
                options = {**step["parameters"]["filter_parameters"], "dem": path}
                self.parameters["filter_parameters"].setText(json.dumps(options))
            else:
                self.parameters["dem"].setText(path)

    def _choose_base(self, step):
        databases = {row["name"]: row["id"] for row in self.store.databases()}
        name, accepted = QInputDialog.getItem(self, text("Magnetic base"), text("Survey database"), list(databases), editable=False)
        if not accepted:
            return
        database = databases[name]
        available = [row["name"] for row in self.store.channels(database)]
        clock, accepted = QInputDialog.getItem(self, text("Magnetic base"), text("Time channel"), available, editable=False)
        if not accepted:
            return
        scale, accepted = QInputDialog.getItem(self, text("Magnetic base"), text("Time scale"), ["GPS", "UTC", "POSIX"], editable=False)
        if not accepted:
            return
        field, accepted = QInputDialog.getItem(self, text("Magnetic base"), text("Total field channel (nT)"), available, editable=False)
        if accepted:
            base = deepcopy(step["parameters"].get("base", {}))
            base.setdefault("stations", []).append({"database_id": database, "time": clock, "scale": scale, "value": field})
            self.parameters["base"].setText(json.dumps(base))

    def _suggest(self, step, index):
        defaults = suggest_channels(self.store, self.database, step["operation"], self.steps[:index], step["parameters"])
        for key, widget in self.fields.items():
            value = widget.findData(defaults.get(key))
            if value > 0 and not widget.currentData():
                widget.setCurrentIndex(value)

    def _binding_changed(self, step, role, value):
        self.pinned_plan = None
        if value:
            step["channels"][role] = value
        else:
            step["channels"].pop(role, None)
        self._update_datum(step)

    def _update_datum(self, step):
        message = ""
        if step["operation"] == "gravity_free_air":
            selected = step["parameters"].get("height_reference", "MSL")
            actual = _gravity_height_reference(step["channels"].get("height", ""))
            if actual and actual != selected:
                message = self.trio(
                    "Vertical datum mismatch. Use orthometric MSL/NAVD88 for classic free-air and GPS ellipsoidal height for disturbance.",
                    "Datum vertical incompatible. Usa altura ortométrica MSL/NAVD88 para aire libre clásico y altura elipsoidal GPS para perturbación.",
                    "Datum vertical incompatível. Use altitude ortométrica MSL/NAVD88 para ar livre clássico e altura elipsoidal GPS para perturbação.",
                )
        self.datum_warning.setText(message)

    def set_recipe(self, value):
        steps = value["steps"]
        if value.get("schema") == "terraworkbench-survey-job":
            api.validate_survey_job(value)
            if value["database_id"] != self.database:
                raise ValueError("This recipe pins inputs in a different survey database.")
        self.steps.clear()
        self.step_list.clear()
        for step in steps:
            self.add_step(step["operation"], step_id=step["id"], channels=step["channels"], parameters=step["parameters"])
        if value.get("schema") == "terraworkbench-survey-job":
            self.steps = deepcopy(steps)
            self._show_step(self.step_list.currentRow())
            self.pinned_plan = deepcopy(value)

    def recipe(self):
        if self.pinned_plan:
            return deepcopy(self.pinned_plan)
        return api.create_survey_job(self.store, self.database, self.steps)

    def _save(self):
        path, _ = QFileDialog.getSaveFileName(self, text("Recipe"), "", "JSON (*.json)")
        if path:
            try:
                save_json(path, self.recipe())
            except (ValueError, OSError, KeyError) as error:
                self._error(str(error))

    def _load(self, raster=False):
        path, _ = QFileDialog.getOpenFileName(self, text("Recipe"), "", "GeoTIFF (*.tif *.tiff)" if raster else "JSON (*.json)")
        if path:
            try:
                if raster:
                    self.load_ternary_recipe(path)
                else:
                    self.set_recipe(load_json(path))
            except (ValueError, OSError, KeyError) as error:
                self._error(str(error))

    def load_ternary_recipe(self, path):
        plan = ternary_recipe_from_history(raster_history(path))
        self.set_recipe(plan)
        return plan

    def run_job(self):
        store, steps, pinned = self.store, deepcopy(self.steps), deepcopy(self.pinned_plan)
        database = self.database

        def work(canceled, progress):
            plan = pinned or api.create_survey_job(store, database, steps)
            return execute_job(store, plan, canceled, progress)

        self.task.start(work)

    def _completed(self, payload):
        rows = payload["network_qc"]
        if rows:
            fill_table(self.qc_table, ["Diagnostic / row", "Value"], rows)
            self._qc_overflow = next(((index, value) for index, (key, value) in enumerate(rows)
                                      if key == "Additional rows"), None)
            self.qc_table.resizeColumnsToContents()
            self.tabs.setTabEnabled(self.network_tab, True)
            self.tabs.setCurrentIndex(self.network_tab)
        summary = [self.trio("Complete", "Completado", "Concluído")]
        for step in payload["record"]["steps"]:
            leveling = step["details"].get("variable_leveling")
            if leveling:
                decision = {
                    "validated": self.trio("Variable leveling applied", "Nivelación variable aplicada",
                                           "Nivelamento variável aplicado"),
                    "within_fold_variation": self.trio(
                        "Weighted constant retained · gain within fold variability",
                        "Constante ponderada · ganancia dentro de la variación entre particiones",
                        "Constante ponderada · ganho dentro da variação entre partições",
                    ),
                    "insufficient_controls": self.trio(
                        "Weighted constant retained · insufficient independent controls",
                        "Constante ponderada · controles independientes insuficientes",
                        "Constante ponderada · controles independentes insuficientes",
                    ),
                }
                summary.append(decision[leveling["reason"]] + " · " + self.trio(
                    "{reliable_crossovers} reliable crossings · median uncertainty {median_sigma:.3g} nT · peak correction {maximum_correction:.3g} nT",
                    "{reliable_crossovers} cruces fiables · incertidumbre mediana {median_sigma:.3g} nT · corrección máxima {maximum_correction:.3g} nT",
                    "{reliable_crossovers} cruzamentos confiáveis · incerteza mediana {median_sigma:.3g} nT · correção máxima {maximum_correction:.3g} nT",
                ).format(**leveling))
            if advice := step["details"].get("microlevel_advice"):
                values = [advice[key] for key in ("correction_rms", "crossover_rms", "field_amplitude")]
                values = ["—" if item is None else f"{item:.4g}" for item in values]
                message = self.trio(
                    "Microlevel RMS, crossover RMS, field P95–P05",
                    "RMS de micronivelación, RMS de cruces, campo P95–P05",
                    "RMS de micronivelamento, RMS de cruzamentos, campo P95–P05",
                ) + " · " + " / ".join(values)
                if advice["negligible"]:
                    message += " · " + self.trio("Negligible correction (orientative)",
                                                 "Corrección despreciable (orientativo)",
                                                 "Correção desprezível (orientativo)")
                if advice["missing"]:
                    message += " · " + self.trio("Comparison needs all three measurements",
                                                 "La comparación requiere las tres medidas",
                                                 "A comparação requer as três medidas")
                summary.append(message + " · " + self.trio(
                    "Automatic cap tested on two surveys.",
                    "Tope automático probado en dos levantamientos.",
                    "Limite automático testado em dois levantamentos.",
                ))
            metrics = step["details"].get("microlevel")
            if metrics is None:
                continue
            summary.append(self.trio(
                "Microleveling · cap {maximum_correction:.4g} · clipped {capped_percent:.2f}% · mean-square energy {correction_mean_square:.4g}",
                "Micronivelación · tope {maximum_correction:.4g} · {capped_percent:.2f}% de muestras topadas · energía cuadrática media {correction_mean_square:.4g}",
                "Micronivelamento · limite {maximum_correction:.4g} · {capped_percent:.2f}% de amostras limitadas · energia quadrática média {correction_mean_square:.4g}",
            ).format(**metrics))
            if metrics["exceeds_crossover_rms"]:
                summary.append(self.trio(
                    "Microlevel correction exceeds the post-leveling crossover RMS.",
                    "La corrección de micronivelación supera el RMS de cruces tras nivelar.",
                    "A correção de micronivelamento excede o RMS dos cruzamentos após o nivelamento.",
                ))
        self._status("\n".join(summary))
        self.job_completed.emit(payload)
