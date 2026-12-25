"""Controls and background input preparation for withholding complete lines."""

from qgis.core import QgsApplication, QgsTask
from qgis.PyQt.QtCore import QTimer
from qgis.PyQt.QtWidgets import QComboBox, QPushButton, QSpinBox

from ..terraworkbench_core.survey_map import survey_map_channels
from .grid_check_inputs import ask_field_unit, raster_selection
from .grid_check_lines import (
    channel_provenance, choose_settings, line_suggestions, projected_survey_crs, settings_from_layer,
    shared_support, survey_channels, unavailable_settings,
)
from .host_errors import host_error
from .i18n import text
from .survey_job_dialog import control_mask_channels


METHODS = {
    "traverse_cubic": ("Natural cubic", "Cúbico natural", "Cúbico natural"),
    "traverse_pchip": ("PCHIP", "PCHIP", "PCHIP"),
    "minimum_curvature": ("Minimum curvature", "Mínima curvatura", "Curvatura mínima"),
    "idw": ("IDW", "IDW", "IDW"),
}


class GridCheckLineForm:
    def __init__(self, panel):
        from .grid_check_panel import LatticeFields, number, visible_row

        self.panel, self.dialog = panel, panel.dialog
        self.widget, form = panel.section()
        self.form = form
        self.value = QComboBox()
        form.addRow(text("Field channel", "Canal del campo", "Canal do campo"), self.value)
        self.partition = QComboBox()
        self.partition.addItem(text("Accepted control lines", "Líneas de control aceptadas",
                                    "Linhas de controle aceitas"), "controls")
        self.partition.addItem(text("Every N production lines", "Una de cada N líneas de producción",
                                    "Uma a cada N linhas de produção"), "production")
        form.addRow(text("Lines to withhold", "Líneas que se retiran", "Linhas a retirar"), self.partition)
        self.mask = QComboBox()
        form.addRow(text("Accepted control mask", "Máscara de control aceptada",
                         "Máscara de controle aceita"), self.mask)
        self.every = QSpinBox()
        self.every.setRange(2, 10000)
        self.every.setValue(5)
        form.addRow("N", self.every)
        self.partition.currentIndexChanged.connect(
            lambda: visible_row(form, self.every, self.partition.currentData() == "production"),
        )
        visible_row(form, self.every, False)
        self.provenance = panel.raster_field(
            text("Gridding from a raster (optional)", "Grillado de un ráster (opcional)",
                 "Interpolação de um raster (opcional)"), form,
        )
        self.provenance.setAllowEmptyLayer(True)
        self.provenance.setLayer(None)
        self.method = QComboBox()
        self.alternative = QComboBox()
        self.alternative.addItem(text("None", "Ninguna", "Nenhuma"), None)
        for key, labels in METHODS.items():
            if key != "idw":
                for combo in (self.method, self.alternative):
                    combo.addItem(text(*labels), key)
        form.addRow(text("Primary gridding", "Grillado principal", "Interpolação principal"), self.method)
        self.settings_button = QPushButton(text("Gridding form…", "Formulario de grillado…",
                                                "Formulário de interpolação…"))
        form.addRow(self.settings_button)
        self.settings_button.clicked.connect(self.configure)
        form.addRow(text("Second interpolation", "Segunda interpolación", "Segunda interpolação"), self.alternative)
        self.lattice = LatticeFields(form)
        self.step = number(1e-9, 1e9, 1.)
        form.addRow(text("Gradient step (m)", "Paso de gradiente (m)", "Passo do gradiente (m)"), self.step)
        self.note = panel.note("", form)
        self.method.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
        self.source_key = self.proposal_key = None
        self.proposal_task = None
        self.settings = {}
        self.units = {}
        self.rows = []
        self.timer = QTimer(self.widget)
        self.timer.setSingleShot(True)
        self.timer.setInterval(120)
        self.timer.timeout.connect(self.propose)
        for control in (self.value, self.mask, self.dialog.line, self.dialog.order):
            control.currentIndexChanged.connect(lambda: self.timer.start())
        self.provenance.layerChanged.connect(self.change_provenance)
        self.method.currentIndexChanged.connect(self.reset_settings)

    def refresh(self):
        d = self.dialog
        database = d.database.currentData()
        key = (id(d.store), database)
        if key != self.source_key:
            self.source_key = key
            self.rows = d.store.channels(database) if database else []
            names = [row["name"] for row in self.rows if row["data_type"].startswith(("float", "double", "int", "uint"))]
            field = next((row for row in self.rows if row["name"] in names
                          and row["unit"].strip() and row["unit"].strip().lower() not in {"1", "m", "s", "deg"}), None)
            d._fields(self.value, names, field["name"] if field else None)
            masks = control_mask_channels(self.rows)
            reviewed = [row["name"] for row in sorted(self.rows, key=lambda row: row["created"])
                        if row["name"] in masks
                        and channel_provenance(row).get("operation") == "reviewed_map_controls"]
            d._fields(self.mask, reviewed, reviewed[-1] if reviewed else None)
        if self.panel.mode == "grid-lines":
            self.timer.start()

    def selection(self):
        d = self.dialog
        database, value, line = d.database.currentData(), self.value.currentData(), d.line.currentData()
        if not (database and value and line):
            raise ValueError(text(
                "Select a survey database, field channel and line channel.",
                "Seleccione una base de levantamiento, un canal del campo y un canal de línea.",
                "Selecione um banco de levantamento, um canal do campo e um canal de linha.",
            ))
        geometry, _ = survey_map_channels(d.store, database)
        crs = projected_survey_crs(d, geometry)
        return database, geometry, crs, dict(height=value, line=line, altimeter=self.mask.currentData(),
                                             order=d.order.currentData())

    def propose(self):
        if self.panel.mode != "grid-lines":
            return
        try:
            database, geometry, crs, fields = self.selection()
        except ValueError as error:
            self.note.setText(str(error))
            return
        divisor = self.settings.get("divisor", 4)
        key = self.source_key, crs.toWkt(), tuple(fields.values()), divisor
        if self.proposal_key == key:
            return
        self.proposal_key = key
        if self.proposal_task is not None:
            self.proposal_task.cancel()
        store, wkt = self.dialog.store, crs.toWkt()

        def execute(task):
            survey = survey_channels(store, database, wkt, fields, geometry.line_type, task.isCanceled)
            return line_suggestions(survey, divisor=divisor)

        def finish(error, result=None):
            if self.proposal_task is task:
                self.proposal_task = None
            if task.isCanceled() or self.panel.mode != "grid-lines":
                return
            if error:
                self.note.setText(host_error(error))
            else:
                bounds, cell, step = result
                self.step.setValue(step)
                if self.provenance.currentLayer() is None:
                    chosen = self.settings.get("cell_size", 0.) or cell
                    self.lattice.set_values(bounds, chosen)
                self.explain()

        task = QgsTask.fromFunction(text("Estimate grid and sampling", "Estimar malla y muestreo",
                                        "Estimar malha e amostragem"), execute, on_finished=finish)
        self.proposal_task = task
        QgsApplication.taskManager().addTask(task)

    def explain(self):
        if self.provenance.currentLayer() is not None:
            explanation = text("Cell and extent from raster.", "Celda y extensión del ráster.",
                               "Célula e extensão do raster.")
        elif self.settings.get("cell_size", 0.) > 0.:
            explanation = text("Cell from gridding form. Extent from survey.",
                               "Celda del formulario. Extensión del levantamiento.",
                               "Célula do formulário. Extensão do levantamento.")
        else:
            explanation = text("Cell: line spacing / {n}. Extent: survey.",
                               "Celda: separación entre líneas / {n}. Extensión: levantamiento.",
                               "Célula: espaçamento entre linhas / {n}. Extensão: levantamento.",
                               ).format(n=self.settings.get("divisor", 4))
        self.note.setText(explanation + " " + text(
            "Gradient: median station spacing.",
            "Gradiente: mediana del paso entre estaciones.",
            "Gradiente: mediana do espaçamento entre estações.",
        ))

    def reset_settings(self):
        self.settings = {}

    def change_provenance(self, layer):
        self.method.setEnabled(layer is None)
        self.settings_button.setEnabled(layer is None)
        if layer is None:
            if self.method.currentData() == "idw":
                self.method.setCurrentIndex(0)
            if (index := self.method.findData("idw")) >= 0:
                self.method.removeItem(index)
            self.proposal_key = None
            self.timer.start()
            return
        try:
            selection = raster_selection(layer, ask_unit=False)
            settings = settings_from_layer(layer)
            method = settings["method"]
            if self.method.findData(method) < 0:
                self.method.addItem(text(*METHODS[method]), method)
            self.method.setCurrentIndex(self.method.findData(method))
            x, y = selection["x_axis"], selection["y_axis"]
            self.lattice.set_values((x[0], y[0], x[-1], y[-1]), x[1] - x[0])
            self.explain()
        except (ValueError, RuntimeError) as error:
            self.note.setText(host_error(error))

    def configure(self):
        try:
            database, geometry, crs, fields = self.selection()
            settings = choose_settings(self.dialog, database, geometry, self.rows, fields["height"], fields["line"],
                                       self.method.currentData(), self.lattice.cell.value(), crs)
            if settings:
                self.method.setCurrentIndex(self.method.findData(settings["method"]))
                self.settings = settings
                if settings["cell_size"]:
                    self.lattice.cell.setValue(settings["cell_size"])
                self.proposal_key = None
                self.timer.start()
        except (ValueError, RuntimeError) as error:
            self.note.setText(host_error(error))

    def payload(self):
        database, geometry, crs, fields = self.selection()
        d = self.dialog
        if self.proposal_task is not None or self.timer.isActive():
            raise ValueError(text("Wait for the sampling proposal.", "Espere la propuesta de muestreo.",
                                  "Aguarde a proposta de amostragem."))
        every = self.every.value() if self.partition.currentData() == "production" else None
        if every is None and not fields["altimeter"]:
            raise ValueError(text("Select an accepted mask or choose production lines.",
                                  "Seleccione una máscara aceptada o elija líneas de producción.",
                                  "Selecione uma máscara aceita ou escolha linhas de produção."))
        row = next(row for row in self.rows if row["name"] == fields["height"])
        version = row["version_id"]
        unit = row["unit"].strip() or self.units.get(version)
        if not unit:
            unit = self.units[version] = ask_field_unit(d, fields["height"])
        cell = self.lattice.cell.value()
        layer = self.provenance.currentLayer()
        if layer is not None:
            selection = raster_selection(layer, ask_unit=False)
            if layer.crs() != crs or selection["unit"] and selection["unit"] != unit:
                raise ValueError(text("The raster and channel need the same CRS and field unit.",
                                      "El ráster y el canal deben tener el mismo SRC y unidad de campo.",
                                      "O raster e o canal precisam ter o mesmo SRC e unidade do campo."))
            primary = settings_from_layer(layer)
        else:
            primary = dict(self.settings or {"method": self.method.currentData()})
        if primary.get("cross_method", "cubic") not in {"cubic", "pchip"}:
            raise ValueError(unavailable_settings())
        alternative = self.alternative.currentData()
        methods = {text(*METHODS[primary["method"]]): dict(primary, cell_size=cell)}
        if alternative:
            label = text(*METHODS[alternative])
            if label in methods:
                raise ValueError(text("Choose a different second interpolation.", "Elija otra segunda interpolación.",
                                      "Escolha outra segunda interpolação."))
            methods[label] = dict(method=alternative, cell_size=cell)
        node_limit = min(settings.get("max_nodes", 500_000 if settings["method"].startswith("traverse_") else 250_000)
                         for settings in methods.values())
        x, y = self.lattice.axes(node_limit=node_limit)
        sectors = self.panel.selected_sectors(crs)
        step, store, wkt = self.step.value(), d.store, crs.toWkt()

        def prepare(canceled):
            survey = survey_channels(store, database, wkt, fields, geometry.line_type, canceled)
            data = survey[0]
            if alternative or primary.get("blanking_distance") == -1.:
                divisor = primary.get("divisor", 4)
                _, implied, _ = line_suggestions(survey, divisor=divisor)
                chosen, *others = methods.values()
                if chosen.get("blanking_distance") == -1.:
                    chosen["blanking_distance"] = 2 * divisor * implied
                support = shared_support(chosen, divisor * implied)
                for settings in others:
                    if settings["method"] == "minimum_curvature":
                        settings["blanking_distance"] = support["blanking_distance"]
                    else:
                        settings.update(support)
                        if "line_azimuth" in chosen:
                            settings["line_azimuth"] = chosen["line_azimuth"]
            return dict(channels=data, methods=methods, x_axis=x, y_axis=y, crs=wkt, unit=unit, every=every,
                        gradient_step=step, sectors=sectors)

        return prepare
