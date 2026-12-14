"""Portable transect presentation factory; Qt binding and numerical API are injected.

The desktop bundles this public UI resource; QGIS imports it directly. No Qt
binding is selected here, so Qt5 QGIS and Qt6 Desktop never mix wrappers.
"""

import json
import numpy as np
from matplotlib.figure import Figure
from matplotlib.ticker import MaxNLocator


CAPTIONS = {
    "Transect": ("Transect", "Transecto", "Transecto"),
    "Vertices XY (JSON)": ("Vertices XY (JSON)", "Vértices XY (JSON)", "Vértices XY (JSON)"),
    "Tolerance (m)": ("Cross-track tolerance (m)", "Tolerancia transversal (m)", "Tolerância transversal (m)"),
    "Resolution (m)": ("Sample spacing (m)", "Paso de muestreo (m)", "Passo de amostragem (m)"),
    "Apply": ("Apply", "Aplicar", "Aplicar"),
    "Capture": ("Capture map vertices", "Capturar vértices en mapa", "Capturar vértices no mapa"),
    "Compare": ("Choose B", "Elegir B", "Escolher B"),
    "Survey": ("Observed survey", "Conjunto observado", "Conjunto observado"),
    "gravity": ("Gravity (mGal)", "Gravedad (mGal)", "Gravidade (mGal)"),
    "magnetics": ("Magnetics (nT)", "Magnetometría (nT)", "Magnetometria (nT)"),
    "density": ("Density contrast", "Contraste de densidad", "Contraste de densidade"),
    "susceptibility": ("Susceptibility", "Susceptibilidad", "Suscetibilidade"),
    "Fit frame required": (
        "{file} needs a coordinate reference. Specify the survey CRS in the CSV crs column or its .columns.json file.",
        "{file} necesita una referencia de coordenadas. Indica el SRC del levantamiento en la columna crs del CSV o en su archivo .columns.json.",
        "{file} precisa de uma referência de coordenadas. Informe o SRC do levantamento na coluna crs do CSV ou em seu arquivo .columns.json.",
    ),
    "All": ("All recorded lines", "Todas las líneas registradas", "Todas as linhas registradas"),
    "Observed": ("Observed", "Observado", "Observado"),
    "Predicted": ("Predicted", "Predicho", "Predito"),
    "Normalized": ("(Observed − predicted) / sigma", "(Observado − predicho) / sigma", "(Observado − predito) / sigma"),
    "No sigma": ("Sigma absent: normalized residual unavailable", "Sin sigma: residual normalizado no disponible", "Sem sigma: resíduo normalizado indisponível"),
    "No fit": ("Recorded fit unavailable", "Ajuste guardado no disponible", "Ajuste salvo indisponível"),
    "No support": ("Run has no validated fixed-linear support; no DOI or uncertainty inferred.",
                   "Sin soporte lineal fijo validado; no se infiere DOI ni incertidumbre.",
                   "Sem suporte linear fixo validado; não se infere DOI nem incerteza."),
    "Support": ("Fixed-linear resolution support (not DOI / uncertainty)",
                "Soporte de resolución lineal fija (no DOI / incertidumbre)",
                "Suporte de resolução linear fixa (não DOI / incerteza)"),
    "Distance": ("Distance (m)", "Distancia (m)", "Distância (m)"),
    "Elevation": ("Elevation (m)", "Elevación (m)", "Elevação (m)"),
    "Datum": ("Vertical reference undeclared in both runs", "Referencia vertical sin declarar en ambos runs", "Referência vertical não declarada nos dois runs"),
    "Expand plots": ("Expand plots", "Ampliar gráficos", "Ampliar gráficos"),
    "Show controls": ("Show controls", "Mostrar controles", "Mostrar controles"),
}


def create_transect_widget(widgets, canvas_class, api, *, language="en", parent=None, on_cursor=None):
    """Construct a bounded, containing-cell review with linked map/profile cursors."""
    index = {"en": 0, "es": 1, "pt": 2}.get(language, 0)

    def tr(key):
        return CAPTIONS.get(key, (key, key, key))[index]

    class TransectWidget(widgets.QWidget):
        def __init__(self):
            super().__init__(parent)
            self.model = self.fit = self.other = self.support = None
            self.survey_fits = {}
            self.capture = False
            self.capture_points = []
            self.profile = None
            self.cursor_artists = []
            self.cursor_row = None
            self.key = None
            self.polyline = None
            layout = widgets.QVBoxLayout(self)
            self.controls_panel = widgets.QWidget()
            controls_layout = widgets.QVBoxLayout(self.controls_panel)
            controls_layout.setContentsMargins(0, 0, 0, 0)
            layout.addWidget(self.controls_panel)
            fields = self.fields = widgets.QScrollArea()
            fields.setWidgetResizable(True)
            fields.setMinimumHeight(45)
            fields.setMaximumHeight(210)
            content = widgets.QWidget()
            fields.setWidget(content)
            controls_layout.addWidget(fields)
            form = widgets.QFormLayout(content)
            policy = type(form.rowWrapPolicy())
            form.setRowWrapPolicy(policy.WrapLongRows)
            self.form = form
            self.vertices = widgets.QLineEdit()
            form.addRow(tr("Vertices XY (JSON)"), self.vertices)
            self.tolerance = widgets.QDoubleSpinBox()
            self.tolerance.setRange(0, 1e7)
            self.tolerance.setDecimals(3)
            self.tolerance.setValue(0)
            form.addRow(tr("Tolerance (m)"), self.tolerance)
            self.resolution = widgets.QDoubleSpinBox()
            self.resolution.setRange(.001, 1e7)
            self.resolution.setDecimals(3)
            self.resolution.setValue(1)
            form.addRow(tr("Resolution (m)"), self.resolution)
            self.surveys = widgets.QComboBox()
            form.addRow(tr("Survey"), self.surveys)
            self.surveys.hide()
            form.labelForField(self.surveys).hide()
            self.surveys.currentIndexChanged.connect(self.select_survey)
            self.lines = widgets.QComboBox()
            self.lines.addItem(tr("All"), None)
            form.addRow(tr("Transect"), self.lines)
            self.lines.currentIndexChanged.connect(self.select_line)
            row = widgets.QGridLayout()
            controls_layout.addLayout(row)
            self.action_buttons = {}
            for label, callback, position in (("Capture", self.start_capture, (0, 0, 1, 2)),
                                               ("Apply", self.apply, (1, 0, 1, 1)),
                                               ("Compare", self.choose_b, (1, 1, 1, 1))):
                control = widgets.QPushButton(tr(label))
                control.clicked.connect(callback)
                row.addWidget(control, *position)
                self.action_buttons[label] = control
            self.status = widgets.QLabel()
            self.status.setWordWrap(True)
            status_row = widgets.QHBoxLayout()
            status_row.addWidget(self.status, 1)
            self.plot_focus = widgets.QPushButton(tr("Expand plots"))
            self.plot_focus.setCheckable(True)
            self.plot_focus.toggled.connect(self.expand_plot)
            status_row.addWidget(self.plot_focus)
            layout.addLayout(status_row)
            self.figure = Figure(figsize=(11, 8), layout="constrained")
            self.canvas = canvas_class(self.figure)
            self.canvas.setMinimumSize(720, 640)
            self.canvas.setFocusPolicy(type(self.canvas.focusPolicy()).StrongFocus)
            self.canvas.setAccessibleName(tr("Transect"))
            plot = widgets.QScrollArea()
            plot.setWidgetResizable(True)
            plot.setMinimumHeight(48)
            plot.setWidget(self.canvas)
            layout.addWidget(plot, 1)
            self.canvas.mpl_connect("button_press_event", self.click)
            self.canvas.mpl_connect("motion_notify_event", self.hover)
            self.canvas.mpl_connect("key_press_event", self.step_cursor)

        def set_language(self, code):
            nonlocal index
            index = {"en": 0, "es": 1, "pt": 2}.get(code, 0)
            for field, key in ((self.vertices, "Vertices XY (JSON)"),
                               (self.tolerance, "Tolerance (m)"),
                               (self.resolution, "Resolution (m)"), (self.lines, "Transect"),
                               (self.surveys, "Survey")):
                self.form.labelForField(field).setText(tr(key))
            for key, control in self.action_buttons.items():
                control.setText(tr(key))
            self.lines.setItemText(0, tr("All"))
            for row in range(self.surveys.count()):
                self.surveys.setItemText(row, tr(self.surveys.itemData(row)))
            self.canvas.setAccessibleName(tr("Transect"))
            self.expand_plot(self.plot_focus.isChecked())
            if self.polyline is not None:
                self.apply()
            elif self.model is not None:
                self.status.setText(tr("No support"))

        def expand_plot(self, expanded):
            self.controls_panel.setVisible(not expanded)
            self.plot_focus.setText(tr("Show controls" if expanded else "Expand plots"))

        def set_result(self, model, fit, key, folder, *, survey_fits=None):
            self.model, self.fit, self.key = model, fit, key
            self.other = None
            self.polyline = self.profile = None
            self.cursor_row = None
            self.cursor_artists = []
            self.survey_fits = survey_fits or {}
            self.surveys.blockSignals(True)
            self.surveys.clear()
            for survey in self.survey_fits:
                self.surveys.addItem(tr(survey), survey)
            self.surveys.blockSignals(False)
            self.surveys.setVisible(bool(self.survey_fits))
            self.form.labelForField(self.surveys).setVisible(bool(self.survey_fits))
            self.fields.setMinimumHeight(190 if self.survey_fits else 45)
            if self.survey_fits:
                self.fit = self.survey_fits[self.surveys.currentData()]
            self.support = None
            self.support_error = ""
            try:
                self.support = api.recorded_support(model, folder)
            except (ValueError, OSError, TypeError) as error:
                self.support_error = str(error)
            self.reset_lines()
            self.resolution.setValue(max(float(model.widths.min()), float(np.ptp(model.bounds, axis=0).max()/500)))
            # Display map without inventing an initial transect through unrelated rows.
            self.draw_survey_map()

        def reset_lines(self):
            self.lines.blockSignals(True)
            self.lines.clear()
            self.lines.addItem(tr("All"), None)
            if self.fit is not None and "line" in self.fit:
                for line in dict.fromkeys(np.asarray(self.fit["line"]).astype(str)):
                    self.lines.addItem(line, line)
            self.lines.blockSignals(False)

        def draw_survey_map(self):
            self.figure.clear()
            self.map_axis = self.figure.add_subplot(111)
            if self.missing_fit_frame():
                self.request_fit_frame()
            else:
                self.status.setText(tr("No support") + (" " + self.support_error if self.support_error else ""))
            if self.fit is not None and not self.missing_fit_frame():
                self.map_axis.scatter(self.fit["xyz"][:, 0], self.fit["xyz"][:, 1], s=5)
            self.map_axis.set_aspect("equal", adjustable="datalim")
            self.map_axis.set_xlabel("X (m)")
            self.map_axis.set_ylabel("Y (m)")
            self.canvas.draw_idle()

        def missing_fit_frame(self):
            return (self.fit is not None and self.fit.get("crs_declared") is False
                    and not self.fit.get("crs_inferred"))

        def request_fit_frame(self):
            self.status.setText(tr("Fit frame required").format(file=self.fit["source_file"]))

        def select_survey(self, *_):
            self.fit = self.survey_fits[self.surveys.currentData()]
            self.reset_lines()
            if self.polyline is None:
                self.draw_survey_map()
            else:
                self.apply()

        def select_line(self, *_):
            line = self.lines.currentData()
            if line is not None and self.fit is not None and not self.missing_fit_frame():
                points = self.fit["xyz"][np.asarray(self.fit["line"]).astype(str) == line, :2]
                # Original acquisition order, consecutive duplicates omitted only.
                points = points[np.r_[True, np.any(np.diff(points, axis=0) != 0, axis=1)]]
                if len(points) >= 2:
                    self.set_polyline(points)

        def set_polyline(self, points):
            self.vertices.setText(json.dumps(np.asarray(points).tolist()))
            self.apply()

        def start_capture(self, *_):
            self.capture = True
            self.capture_points = []

        def choose_b(self, *_):
            path, _ = widgets.QFileDialog.getOpenFileName(self, tr("Compare"), "", "NPZ (*.npz)")
            if path:
                try:
                    self.other = api.load_inversion_result(path)
                    self.apply()
                except (ValueError, OSError) as error:
                    self.status.setText(str(error))

        def apply(self, *_):
            if self.model is None:
                return
            try:
                line = np.asarray(json.loads(self.vertices.text()), dtype=float)
                api.require_metric_crs(self.model.crs, self.model.crs)
                missing_frame = self.missing_fit_frame()
                self.profile = None if self.fit is None or missing_frame else api.transect_fit(
                    self.model, self.fit, line, self.tolerance.value(), line=self.lines.currentData())
                section = self.model.section(self.key, "line", polyline=line, resolution=self.resolution.value(), max_pixels=350_000)
                comparison = None if self.other is None else api.compare_transect(
                    self.model, self.other, self.key, line, resolution=self.resolution.value(), max_pixels=350_000)
                self.polyline = line
                self.render(section, comparison)
                if missing_frame:
                    self.request_fit_frame()
            except (ValueError, OSError, KeyError, TypeError) as error:
                self.status.setText(str(error))

        def render(self, section, comparison):
            self.figure.clear()
            self.cursor_artists = []
            self.cursor_row = None
            grid = self.figure.add_gridspec(
                4, 6, height_ratios=[1.1, .75, 1.4, .08],
                hspace=.14, wspace=.12)
            self.map_axis = self.figure.add_subplot(grid[0, :2])
            self.map_axis.set_aspect("equal", adjustable="datalim")
            if self.fit is not None and not self.missing_fit_frame():
                xy = self.fit["xyz"][:, :2]
                self.map_axis.scatter(xy[:, 0], xy[:, 1], s=4, color="0.65")
            self.map_axis.plot(*self.polyline.T, color="#ed8a25")
            self.map_axis.set_xlabel("X (m)")
            self.map_axis.set_ylabel("Y (m)")
            self.map_axis.xaxis.set_major_locator(MaxNLocator(3, prune="both"))
            self.map_axis.yaxis.set_major_locator(MaxNLocator(3, prune="both"))
            self.profile_axis = self.figure.add_subplot(grid[0, 2:])
            self.residual_axis = self.figure.add_subplot(grid[1, 2:], sharex=self.profile_axis)
            self.profile_axis.tick_params(labelbottom=False)
            self.profile_axis.yaxis.set_major_locator(MaxNLocator(4, prune="both"))
            self.residual_axis.yaxis.set_major_locator(MaxNLocator(4, prune="both"))
            data = self.profile
            if data is not None:
                # Points only: large acquisition gaps and nearby lines are never joined.
                self.profile_axis.errorbar(data["distance"], data["observed"], yerr=data["sigma"], fmt=".", label=tr("Observed"))
                self.profile_axis.plot(data["distance"], data["predicted"], ".", label=tr("Predicted"))
                self.profile_axis.legend(fontsize=7)
                if self.survey_fits:
                    self.profile_axis.set_ylabel(tr(self.surveys.currentData()), fontsize=7)
                self.residual_axis.axhline(0, color="0.7")
                if data["normalized"] is not None:
                    self.residual_axis.plot(data["distance"], data["normalized"], ".")
                self.residual_axis.set_ylabel(tr("Normalized") if data["normalized"] is not None else tr("No sigma"), fontsize=7)
            else:
                self.profile_axis.set_title(tr("No fit"))
            self.section_axes = []
            sections = [("A", section)] if comparison is None else [("A", comparison["a"]), ("B", comparison["b"]), ("B−A", comparison["difference"])]
            # Bottom row holds all model panels with the identical distance extent.
            limits = api.property_color_limits(self.key, *(s.values for name, s in sections if name != "B−A"))
            for i, (name, current) in enumerate(sections):
                width = 6 // len(sections)
                axis = self.figure.add_subplot(grid[2, i*width:(i+1)*width], sharex=self.profile_axis)
                t = current.transform
                extent = [t[0], t[0]+t[1]*current.values.shape[1], t[3]+t[5]*current.values.shape[0], t[3]]
                lo, hi = limits
                if name == "B−A":
                    bound = float(np.nanmax(np.abs(current.values))) or 1e-12
                    lo, hi = -bound, bound
                im = axis.imshow(current.values, extent=extent, aspect="auto", interpolation="nearest", vmin=lo, vmax=hi, cmap="RdBu_r")
                bar = self.figure.add_subplot(grid[3, i*width:(i+1)*width])
                self.figure.colorbar(im, cax=bar, orientation="horizontal",
                                     ticks=MaxNLocator(4, prune="both"))
                bar.tick_params(labelsize=7)
                axis.set_title(f"{name} [{current.units}]", fontsize=9)
                axis.set_xlabel(tr("Distance"), fontsize=8)
                if i == 0:
                    axis.set_ylabel(tr("Elevation"), fontsize=8)
                axis.tick_params(labelsize=7)
                self.section_axes.append(axis)
            self.profile_axis.set_xlim(0, np.linalg.norm(np.diff(self.polyline, axis=0), axis=1).sum())
            self.residual_axis.set_xlabel(tr("Distance"))
            self.support_axis = self.figure.add_subplot(grid[1, :2])
            if self.support is not None and self.support["evidence"]["parameterization"] == self.key:
                values = self.support["values"]
                # Same containing-cell IDs as A, no resampling across holes.
                indices = section.cell_indices
                image = np.full(indices.shape, np.nan)
                good = indices >= 0
                image[good] = values[indices[good]]
                t = section.transform
                self.support_axis.imshow(image, extent=[t[0], t[0]+t[1]*image.shape[1], t[3]+t[5]*image.shape[0], t[3]], aspect="auto", interpolation="nearest")
                self.support_axis.set_title(tr("Support"), fontsize=7)
            else:
                self.support_axis.set_axis_off()
                self.support_axis.text(0, .5, tr("No support").replace("; ", ";\n"),
                                       wrap=True, fontsize=7, transform=self.support_axis.transAxes)
            count = 0 if data is None else len(data["row"])
            status = f"N={count} · ±{self.tolerance.value():g} m · Δ={self.resolution.value():g} m · {tr(self.key)} [{section.units}]"
            if comparison is not None and not comparison["vertical_reference_declared"]:
                status += " · " + tr("Datum")
            self.status.setText(status)
            self.canvas.draw_idle()

        def click(self, event):
            if event.inaxes is self.map_axis and self.capture and event.xdata is not None:
                self.capture_points.append([event.xdata, event.ydata])
                if event.dblclick and len(self.capture_points) >= 2:
                    points = np.asarray(self.capture_points)
                    points = points[np.r_[True, np.any(np.diff(points, axis=0) != 0, axis=1)]]
                    self.capture = False
                    if len(points) >= 2:
                        self.set_polyline(points)
            else:
                self.hover(event)

        def hover(self, event):
            if self.profile is None or not len(self.profile["row"]) or self.polyline is None:
                return
            data = self.profile
            if event.inaxes is self.map_axis and event.xdata is not None:
                row = int(np.argmin(np.linalg.norm(data["xyz"][:, :2]-[event.xdata, event.ydata], axis=1)))
            elif event.inaxes in [getattr(self, "profile_axis", None), getattr(self, "residual_axis", None), *getattr(self, "section_axes", [])] and event.xdata is not None:
                row = int(np.argmin(abs(data["distance"]-event.xdata)))
            else:
                return
            self.select_row(row)

        def step_cursor(self, event):
            if self.profile is None or not len(self.profile["row"]) or event.key not in ("left", "right"):
                return
            last = len(self.profile["row"]) - 1
            if self.cursor_row is None:
                target = 0 if event.key == "right" else last
            else:
                target = self.cursor_row + (1 if event.key == "right" else -1)
            self.select_row(max(0, min(last, target)))

        def select_row(self, row):
            data = self.profile
            if data is None or not 0 <= row < len(data["row"]):
                return
            self.cursor_row = row
            for artist in self.cursor_artists:
                artist.remove()
            distance = data["distance"][row]
            self.cursor_artists = [axis.axvline(distance, color="#e99a17", linewidth=.8) for axis in [self.profile_axis, self.residual_axis, *self.section_axes]]
            xyz = data["xyz"][row]
            self.cursor_artists += self.map_axis.plot(xyz[0], xyz[1], "o", color="#e99a17")
            self.status.setText(f"ID={data['observation_id'][row]} · d={distance:.3f} m · cross={data['cross_track'][row]:.3f} m · ±{data['tolerance']:g} m")
            if on_cursor:
                on_cursor(dict(observation_id=str(data["observation_id"][row]), row=int(data["row"][row]), xyz=xyz.copy(), distance=float(distance)))
            self.canvas.draw_idle()

    return TransectWidget()
