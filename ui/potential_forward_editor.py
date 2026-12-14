"""Host-neutral Qt editor factory; hosts inject their own Qt binding and Core.

No QGIS, PySide or scientific implementation is imported by this module.
The same public source is bundled as a Desktop resource.
"""

import copy
import csv
import json
from pathlib import Path


def choose_profile(widgets, core, x_m, arrays, units, parent=None, locale="en", reference=""):
    """Explicit channel mapping from an existing host profile; no unit inference."""
    lang = {"en": 0, "es": 1, "pt": 2}.get(locale, 0)

    def tr(*labels):
        return labels[lang]

    dialog = widgets.QDialog(parent)
    dialog.setWindowTitle(tr("Use profile in 2D model", "Usar perfil en modelo 2D", "Usar perfil no modelo 2D"))
    layout = widgets.QFormLayout(dialog)
    layout.addRow(widgets.QLabel(tr("Confirm units, elevation datum and a straight profile. Set field and azimuth in the editor.",
        "Confirme unidades, datum de elevación y perfil recto. Ajuste campo y azimut en el editor.",
        "Confirme unidades, datum de elevação e perfil reto. Ajuste campo e azimute no editor.")))
    choices = {}
    for key, unit, labels in (
        ("z", "m", ("Receiver z up (m)", "z receptor arriba (m)", "z receptor acima (m)")),
        ("topography", "m", ("Topography z up (m)", "Topografía z arriba (m)", "Topografia z acima (m)")),
        ("observed_gravity_mgal", "mgal", ("Observed gravity (mGal)", "Gravedad observada (mGal)", "Gravidade observada (mGal)")),
        ("observed_magnetic_nt", "nt", ("Observed anomaly (nT)", "Anomalía observada (nT)", "Anomalia observada (nT)")),
    ):
        box = widgets.QComboBox()
        absent = (tr("Flat z=0", "Plano z=0", "Plano z=0") if key == "z"
                  else tr("None", "Ninguno", "Nenhum"))
        box.addItem(absent, None)
        for name in arrays:
            if str(units.get(name, "")).strip().lower() == unit:
                box.addItem(f"{name} ({units[name]})", name)
        layout.addRow(tr(*labels), box)
        choices[key] = box
    accept = widgets.QPushButton(tr("Use selected channels", "Usar canales seleccionados", "Usar canais selecionados"))
    accept.clicked.connect(dialog.accept)
    layout.addRow(accept)
    if not dialog.exec():
        return None
    model = core.example_profile()
    z = arrays[choices["z"].currentData()] if choices["z"].currentData() else [0.] * len(x_m)
    model["receivers_xz_m"] = [[float(x), float(up)] for x, up in zip(x_m, z)]
    for key in ("observed_gravity_mgal", "observed_magnetic_nt"):
        channel = choices[key].currentData()
        if channel:
            model[key] = [float(v) for v in arrays[channel]]
    topo = choices["topography"].currentData()
    if topo:
        model["topography_xz_m"] = [[float(x), float(up)] for x, up in zip(x_m, arrays[topo])]
    model["coordinate_reference"] = reference
    model["source"] = {key: box.currentData() for key, box in choices.items()}
    core.forward_profile(model)
    return model


def create_editor(widgets, gui, qt, core, parent=None, locale="en", recipe=None):
    """Return an independent GRAV/MAG dialog for QGIS Qt5/6 or Desktop Qt6."""
    def tr(en, es, pt):
        return (en, es, pt)[{"en": 0, "es": 1, "pt": 2}.get(locale, 0)]

    class Canvas(widgets.QWidget):
        def __init__(self, editor):
            super().__init__(editor)
            self.editor = editor
            self.setMinimumSize(380, 235)

        def paintEvent(self, event):
            painter = gui.QPainter(self)
            painter.fillRect(self.rect(), gui.QColor("#172532"))
            painter.setPen(gui.QColor("#eef4fa"))
            if self.editor.result is None:
                painter.drawText(20, 30, tr("Invalid model: preview unavailable", "Modelo inválido: vista no disponible",
                                           "Modelo inválido: prévia indisponível"))
                return
            model, result = self.editor.model, self.editor.result
            receivers = model["receivers_xz_m"]
            xs = [p[0] for p in receivers]
            band_height = self.height() * .30
            for index, (method, unit) in enumerate((("gravity", "mgal"), ("magnetic", "nt"))):
                top = index * band_height
                keys = [f"{method}_{unit}", f"observed_{method}_{unit}", f"residual_{method}_{unit}"]
                curves = [(key, result[key]) for key in keys if key in result]
                values = [v for _, array in curves for v in array]
                ymin, ymax = min(values), max(values)
                span = max(ymax - ymin, 1e-12)
                label = tr("Gravity", "Gravedad", "Gravidade") if index == 0 else tr("Magnetic", "Magnetismo", "Magnetismo")
                painter.setPen(gui.QColor("#eef4fa"))
                painter.drawText(12, int(top + 18), f"{label} ({'mGal' if index == 0 else 'nT'})   [{ymin:.4g}, {ymax:.4g}]")
                for (key, array), color in zip(curves, ("#72c8fc", "#ffc66d", "#fa8492")):
                    points = [qt.QPointF(65 + (x-min(xs)) / max(max(xs)-min(xs), 1.) * (self.width()-90),
                                        top + 28 + (ymax-y) / span * (band_height - 34)) for x, y in zip(xs, array)]
                    painter.setPen(gui.QPen(gui.QColor(color), 1.8))
                    painter.drawPolyline(gui.QPolygonF(points))
            top = self.height() * .62
            vertices = [p for b in model["bodies"] for p in b["vertices_xz_m"]] + receivers
            vertices += model.get("topography_xz_m", [])
            xmin, xmax = min(p[0] for p in vertices), max(p[0] for p in vertices)
            zmin, zmax = min(p[1] for p in vertices), max(p[1] for p in vertices)
            # Equal metric scale in section, with upward z.
            scale = min((self.width()-100)/max(xmax-xmin, 1.), (self.height()-top-35)/max(zmax-zmin, 1.))

            def point(p):
                return qt.QPointF(65+(p[0]-xmin)*scale, top+25+(zmax-p[1])*scale)

            painter.setPen(gui.QColor("#eef4fa"))
            painter.drawText(12, int(top), f"x (m): {xmin:.4g} … {xmax:.4g}; z ↑ (m): {zmin:.4g} … {zmax:.4g}")
            for body in model["bodies"]:
                painter.setPen(gui.QPen(gui.QColor("#72c8fc"), 2))
                painter.setBrush(gui.QColor("#315c72"))
                painter.drawPolygon(gui.QPolygonF([point(p) for p in body["vertices_xz_m"]]))
            painter.setBrush(gui.QBrush())
            painter.setPen(gui.QPen(gui.QColor("#ffc66d"), 2))
            for p in receivers:
                painter.drawEllipse(point(p), 2., 2.)
            painter.setPen(gui.QPen(gui.QColor("#8ed99e"), 2))
            if model.get("topography_xz_m"):
                painter.drawPolyline(gui.QPolygonF([point(p) for p in model["topography_xz_m"]]))
            painter.end()

    class Editor(widgets.QDialog):
        def __init__(self):
            super().__init__(parent)
            self.setFont(gui.QFont("Segoe UI", 10))
            self.captions = []
            self.caption(self.setWindowTitle, ("2D GRAV–MAG profile model", "Modelo de perfil GRAV–MAG 2D", "Modelo de perfil GRAV–MAG 2D"))
            available = self.screen().availableGeometry()
            self.resize(min(1240, available.width() - 24), min(790, available.height() - 55))
            self.model = copy.deepcopy(recipe) if recipe is not None else core.example_profile()
            if recipe is None:
                self.model["bodies"][0]["name"] = tr("Body 1", "Cuerpo 1", "Corpo 1")
                self.model["coordinate_reference"] = tr("Synthetic local metres; z upward",
                    "Metros locales sintéticos; z arriba", "Metros locais sintéticos; z acima")
            self.result = None
            self.current_body = 0
            self.loading = False
            layout = widgets.QVBoxLayout(self)
            toolbar = widgets.QHBoxLayout()
            layout.addLayout(toolbar)

            def button(labels, callback, row=toolbar):
                item = widgets.QPushButton()
                self.caption(item.setText, labels)
                item.clicked.connect(callback)
                row.addWidget(item)
                return item

            button(("Open recipe", "Abrir receta", "Abrir receita"), self.open_recipe)
            button(("Import profile CSV", "Importar perfil CSV", "Importar perfil CSV"), self.import_csv)
            self.export_button = button(("Export run", "Exportar ejecución", "Exportar execução"), self.export_run)
            layout.addWidget(self.label(
                "Induced only · infinite strike · x along azimuth, z up (m) · gravity down (mGal) · linear TMI (nT)",
                "Solo inducida · rumbo infinito · x según azimut, z arriba (m) · gravedad abajo (mGal) · TMI lineal (nT)",
                "Somente induzida · direção infinita · x segundo azimute, z acima (m) · gravidade abaixo (mGal) · TMI linear (nT)"))
            form = widgets.QHBoxLayout()
            layout.addLayout(form)
            self.fields = {}
            for key, label, low, high in (
                ("field_nt", ("B₀ (nT)",)*3, 1., 1e7), ("declination_deg", ("D (° E)",)*3, -360., 360.),
                ("inclination_deg", ("I (° ↓)",)*3, -90., 90.),
                ("profile_azimuth_deg", ("Profile azimuth (° N)", "Azimut de perfil (° N)", "Azimute do perfil (° N)"), -360., 360.),
            ):
                form.addWidget(self.label(*label))
                spin = widgets.QDoubleSpinBox()
                spin.setRange(low, high)
                spin.setDecimals(3)
                form.addWidget(spin)
                self.fields[key] = spin
                spin.valueChanged.connect(self.schedule)
            middle = widgets.QHBoxLayout()
            layout.addLayout(middle, 1)
            left = widgets.QVBoxLayout()
            middle.addLayout(left, 1)
            left.addWidget(self.label("Bodies: contrasts relative to background", "Cuerpos: contrastes respecto al fondo",
                                      "Corpos: contrastes em relação ao fundo"))
            self.bodies = widgets.QTableWidget(0, 3)
            self.bodies.setMinimumHeight(46)
            header = self.bodies.horizontalHeader()
            header.setSectionResizeMode(type(header.sectionResizeMode(0)).Stretch)
            self.caption(lambda title: self.bodies.setHorizontalHeaderLabels([title, "Δρ (kg/m³)", "Δχ (SI)"]),
                         ("Name", "Nombre", "Nome"))
            left.addWidget(self.bodies)
            controls = widgets.QHBoxLayout()
            left.addLayout(controls)
            button(("Add body", "Añadir cuerpo", "Adicionar corpo"), self.add_body, controls)
            button(("Remove body", "Quitar cuerpo", "Remover corpo"), self.remove_body, controls)
            left.addWidget(self.label("Vertices of selected body", "Vértices del cuerpo seleccionado", "Vértices do corpo selecionado"))
            controls2 = widgets.QHBoxLayout()
            left.addLayout(controls2)
            button(("Add vertex", "Añadir vértice", "Adicionar vértice"), self.add_vertex, controls2)
            button(("Remove vertex", "Quitar vértice", "Remover vértice"), self.remove_vertex, controls2)
            self.vertices = widgets.QTableWidget(0, 2)
            self.vertices.setMinimumHeight(46)
            self.vertices.setHorizontalHeaderLabels(["x (m)", "z ↑ (m)"])
            left.addWidget(self.vertices)
            self.canvas = Canvas(self)
            middle.addWidget(self.canvas, 2)
            layout.addWidget(self.label("Blue: predicted · amber: observed / receivers · pink: observed − predicted · green: topography",
                                               "Azul: predicho · ámbar: observado / receptores · rosa: observado − predicho · verde: topografía",
                                               "Azul: previsto · âmbar: observado / receptores · rosa: observado − previsto · verde: topografia"))
            self.status = widgets.QLabel()
            self.status.setWordWrap(True)
            layout.addWidget(self.status)
            self.timer = qt.QTimer(self)
            self.timer.setSingleShot(True)
            self.timer.setInterval(250)
            self.timer.timeout.connect(self.evaluate)
            self.bodies.itemChanged.connect(self.schedule)
            self.vertices.itemChanged.connect(self.schedule)
            self.bodies.currentCellChanged.connect(self.select_body)
            self.populate()

        def caption(self, setter, labels):
            self.captions.append((setter, labels))
            setter(tr(*labels))

        def label(self, *labels):
            label = widgets.QLabel()
            label.setWordWrap(True)
            self.caption(label.setText, labels)
            return label

        def set_language(self, code):
            nonlocal locale
            if code == locale:
                return
            locale = code
            for setter, labels in self.captions:
                setter(tr(*labels))
            self.evaluate()

        def validation_error(self, error):
            detail = str(error)
            if detail == "Repeated/degenerate polygon edge":
                message = tr(detail, "Arista del polígono repetida o degenerada. Revisa los vértices consecutivos.",
                             "Aresta do polígono repetida ou degenerada. Confira os vértices consecutivos.")
            else:
                message = detail
            self.status.setText(tr("Validation", "Validación", "Validação") + ": " + message)
            self.status.setToolTip(detail)

        def schedule(self, *args):
            if not self.loading:
                self.result = None
                self.export_button.setEnabled(False)
                self.canvas.update()
                self.timer.start()

        def populate(self):
            self.loading = True
            for key, spin in self.fields.items():
                spin.setValue(self.model["field"][key])
            self.bodies.setRowCount(len(self.model["bodies"]))
            for row, body in enumerate(self.model["bodies"]):
                for col, key in enumerate(("name", "density_kg_m3", "susceptibility_si")):
                    self.bodies.setItem(row, col, widgets.QTableWidgetItem(str(body.get(key, ""))))
            self.current_body = min(self.current_body, len(self.model["bodies"])-1)
            self.show_vertices()
            self.loading = False
            self.evaluate()

        def show_vertices(self):
            old = self.loading
            self.loading = True
            points = self.model["bodies"][self.current_body]["vertices_xz_m"]
            self.vertices.setRowCount(len(points))
            for row, point in enumerate(points):
                for col, value in enumerate(point):
                    self.vertices.setItem(row, col, widgets.QTableWidgetItem(str(value)))
            self.loading = old

        def read_tables(self):
            for row, body in enumerate(self.model["bodies"]):
                body["name"] = self.bodies.item(row, 0).text()
                body["density_kg_m3"] = float(self.bodies.item(row, 1).text())
                body["susceptibility_si"] = float(self.bodies.item(row, 2).text())
            self.model["bodies"][self.current_body]["vertices_xz_m"] = [
                [float(self.vertices.item(row, col).text()) for col in range(2)]
                for row in range(self.vertices.rowCount())]
            self.model["field"] = {key: spin.value() for key, spin in self.fields.items()}

        def select_body(self, row, col, oldrow, oldcol):
            if self.loading or row < 0 or row == self.current_body:
                return
            try:
                self.read_tables()
            except (ValueError, AttributeError):
                self.status.setText(tr("Correct invalid cells first", "Corrija las celdas inválidas primero", "Corrija as células inválidas primeiro"))
                self.loading = True
                self.bodies.setCurrentCell(self.current_body, 0)
                self.loading = False
                return
            self.current_body = row
            self.show_vertices()
            self.schedule()

        def evaluate(self):
            try:
                self.read_tables()
                self.result = core.forward_profile(self.model)
                self.status.setToolTip("")
                self.status.setText(tr("Valid model", "Modelo válido", "Modelo válido") + f" · {len(self.model['receivers_xz_m'])} " +
                                    tr("receivers", "receptores", "receptores") + " · " + self.model.get("coordinate_reference", ""))
                self.export_button.setEnabled(True)
            except (ValueError, KeyError, TypeError, AttributeError, OverflowError) as error:
                self.result = None
                self.validation_error(error)
                self.export_button.setEnabled(False)
            self.canvas.update()

        def add_body(self):
            if self.result is None or len(self.model["bodies"]) >= 128:
                return
            self.read_tables()
            body = copy.deepcopy(self.model["bodies"][self.current_body])
            body["name"] = tr("Body", "Cuerpo", "Corpo") + f" {len(self.model['bodies'])+1}"
            self.model["bodies"].append(body)
            self.current_body = len(self.model["bodies"])-1
            self.populate()

        def remove_body(self):
            if len(self.model["bodies"]) > 1:
                self.model["bodies"].pop(self.current_body)
                self.current_body = 0
                self.populate()

        def add_vertex(self):
            row = self.vertices.rowCount()
            self.vertices.insertRow(row)
            for col in range(2):
                self.vertices.setItem(row, col, widgets.QTableWidgetItem("0"))
            self.schedule()

        def remove_vertex(self):
            if self.vertices.rowCount() > 3:
                self.vertices.removeRow(max(0, self.vertices.currentRow()))
                self.schedule()

        def open_recipe(self):
            path, _ = widgets.QFileDialog.getOpenFileName(self, self.windowTitle(), "", "JSON (*.json)")
            if not path:
                return
            try:
                model = json.loads(Path(path).read_text(encoding="utf-8"))
                core.forward_profile(model)
                self.model, self.current_body = model, 0
                self.populate()
            except (ValueError, KeyError, TypeError, OSError) as error:
                self.status.setText(str(error))

        def import_csv(self):
            path, _ = widgets.QFileDialog.getOpenFileName(self, self.windowTitle(), "", "CSV (*.csv)")
            if not path:
                return
            try:
                with Path(path).open(encoding="utf-8-sig", newline="") as stream:
                    rows = list(csv.DictReader(stream))
                model = copy.deepcopy(self.model)
                model["receivers_xz_m"] = [[float(r["x_m"]), float(r["z_up_m"])] for r in rows]
                for key in ("observed_gravity_mgal", "observed_magnetic_nt"):
                    model.pop(key, None)
                    if rows and key in rows[0]:
                        model[key] = [float(r[key]) for r in rows]
                model["source"] = str(Path(path).name)
                model["coordinate_reference"] = tr("Imported profile: verify local metric coordinates and vertical datum",
                    "Perfil importado: verifique coordenadas métricas locales y datum vertical",
                    "Perfil importado: verifique coordenadas métricas locais e datum vertical")
                core.forward_profile(model)
                self.model = model
                self.populate()
            except (ValueError, KeyError, TypeError, OSError) as error:
                self.status.setText(str(error))

        def export_run(self):
            self.evaluate()
            if self.result is None:
                return
            path, _ = widgets.QFileDialog.getSaveFileName(self, tr("New output directory", "Directorio nuevo de salida", "Novo diretório de saída"))
            if path:
                try:
                    core.export_forward_profile(self.model, path)
                    self.status.setText(tr("Exported: ", "Exportado: ", "Exportado: ") + path)
                except (OSError, ValueError) as error:
                    self.status.setText(str(error))

    return Editor()
