"""Grid checks embedded in the existing survey quality-control form."""

import csv
import json
import math
from pathlib import Path
from uuid import uuid4

from qgis.core import (
    QgsApplication, QgsGraduatedSymbolRenderer, QgsMarkerSymbol, QgsRasterLayer, QgsRendererRange,
    QgsColorRampShader, QgsCoordinateReferenceSystem, QgsMapLayerProxyModel, QgsProcessingUtils, QgsRasterShader, QgsSingleBandPseudoColorRenderer,
    QgsTask, QgsVectorLayer,
)
import numpy as np
from qgis.gui import QgsFieldComboBox, QgsMapLayerComboBox
from qgis.PyQt.QtCore import QTimer, Qt, QUrl, QUrlQuery
from qgis.PyQt.QtGui import QColor, QDoubleValidator, QPixmap
from qgis.PyQt.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QFileDialog, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit,
    QPushButton, QVBoxLayout, QWidget,
)

from ..terraworkbench_core.cli import _jsonable, _read
from ..terraworkbench_core.grid_check_files import write_check_raster
from ..terraworkbench_core.survey_advice_cli import run_advice
from .grid_check_inputs import (
    common_footprint, comparison_sources, polygon_sectors, proposed_azimuth, raster_selection,
    read_raster, review_source, validation_axes,
)
from .numeric_widgets import CompactDoubleSpinBox
from .host_errors import host_error
from ._paths import PLUGIN_ROOT
from .i18n import language, text


def options():
    return (
        (text("Grid review view", "Vista de revisión de la grilla", "Vista de revisão da grade"), "grid-review"),
        (text("Compare two grids", "Comparar dos grillas", "Comparar duas grades"), "grid-compare"),
        (text("Withhold complete lines", "Retirar líneas completas", "Retirar linhas completas"), "grid-lines"),
    )


class GridCheckPanel:
    def __init__(self, dialog):
        self.dialog = dialog
        self.mode = None
        self.last_output = None
        self.default_title = dialog.windowTitle()
        self.last_kind = None
        self.task = None
        self.proposal = None
        self.proposal_key = None
        self.proposal_task = None
        self.controls = QWidget(dialog)
        self.layout = QVBoxLayout(self.controls)
        self.layout.setContentsMargins(0, 0, 0, 0)
        dialog.form.addRow(self.controls)
        self.review, self.form = self.section()
        self.raster = self.raster_field(text("Raster grid", "Grilla ráster", "Grade raster"))
        self.azimuth = QLineEdit()
        self.azimuth.setValidator(QDoubleValidator(0., 360., 8, self.azimuth))
        self.azimuth.setPlaceholderText(text("Automatic", "Automático", "Automático"))
        self.form.addRow(text("Flight azimuth (°)", "Azimut de vuelo (°)", "Azimute de voo (°)"), self.azimuth)
        self.azimuth_note = self.note(text(
            "Azimuth estimated from the direction of the selected lines.",
            "Azimut estimado desde la dirección de las líneas seleccionadas.",
            "Azimute estimado pela direção das linhas selecionadas.",
        ))
        self.relief = QComboBox()
        for title, percentile in (
            (text("Balanced", "Equilibrado", "Equilibrado"), 50.),
            (text("Quiet areas", "Zonas tranquilas", "Áreas calmas"), 25.),
            (text("Strong anomalies", "Anomalías fuertes", "Anomalias fortes"), 90.),
        ):
            self.relief.addItem(title, percentile)
        self.form.addRow(text("Relief emphasis", "Realce del relieve", "Realce do relevo"), self.relief)
        self.traces = QCheckBox(text("Show line traces", "Mostrar trazas de línea", "Mostrar traçados das linhas"))
        self.form.addRow(self.traces)
        self.comparison, compare = self.section()
        self.first = self.raster_field(text("First grid", "Primera grilla", "Primeira grade"), compare)
        self.second = self.raster_field(text("Second grid", "Segunda grilla", "Segunda grade"), compare)
        self.second.setAllowEmptyLayer(True)
        self.second.setLayer(None)
        self.lattice = LatticeFields(compare)
        self.comparison_note = self.note("", compare)
        self.threshold_source = QComboBox()
        compare.addRow(text("Threshold source", "Origen del umbral", "Origem do limiar"), self.threshold_source)
        self.threshold = number(0., 1e15, 0.)
        compare.addRow(text("Difference threshold", "Umbral de diferencia", "Limiar da diferença"), self.threshold)
        self.threshold_source.currentIndexChanged.connect(lambda: visible_row(
            compare, self.threshold, self.threshold_source.currentData() is None,
        ))
        for control in (self.first, self.second):
            control.layerChanged.connect(self.propose_comparison)
        from .grid_check_line_form import GridCheckLineForm

        self.line_check = GridCheckLineForm(self)
        self.sectors, sectors_form = self.section()
        self.sector_layer = QgsMapLayerComboBox(self.sectors)
        self.sector_layer.setProject(dialog.project)
        self.sector_layer.setFilters(QgsMapLayerProxyModel.Filter.PolygonLayer)
        self.sector_layer.setAllowEmptyLayer(True)
        self.sector_layer.setLayer(None)
        sectors_form.addRow(text("Sectors (optional)", "Sectores (opcional)", "Setores (opcional)"), self.sector_layer)
        self.sector_name = QgsFieldComboBox(self.sectors)
        sectors_form.addRow(text("Sector name", "Nombre del sector", "Nome do setor"), self.sector_name)
        self.sector_layer.layerChanged.connect(self.sector_name.setLayer)
        self.sector_layer.layerChanged.connect(lambda layer: visible_row(sectors_form, self.sector_name, layer is not None))
        visible_row(sectors_form, self.sector_name, False)
        self.timer = QTimer(self.controls)
        self.timer.setSingleShot(True)
        self.timer.setInterval(120)
        self.timer.timeout.connect(self.estimate_azimuth)
        for control in (self.raster, dialog.source, dialog.database, dialog.line, dialog.order):
            control.currentIndexChanged.connect(self.schedule_azimuth)
        self.azimuth.textEdited.connect(lambda _: setattr(self, "proposal", None))
        self.imported = None
        self.advanced = QCheckBox(text("Advanced", "Avanzado", "Avançado"))
        self.advanced_actions = actions = QWidget(dialog)
        buttons = QFormLayout(actions)
        buttons.setContentsMargins(0, 0, 0, 0)
        for title, action in (
            (text("Export recipe…", "Exportar receta…", "Exportar receita…"), self.export_recipe),
            (text("Import recipe…", "Importar receta…", "Importar receita…"), self.import_recipe),
            (text("Use form selections", "Usar selecciones del formulario", "Usar seleções do formulário"),
             self.clear_recipe),
        ):
            button = QPushButton(title)
            button.clicked.connect(action)
            buttons.addRow(button)
        self.recipe_note = QLabel()
        self.recipe_note.setWordWrap(True)
        buttons.addRow(self.recipe_note)
        self.advanced.toggled.connect(actions.setVisible)
        actions.hide()
        dialog.form.addRow(self.advanced)
        dialog.form.addRow(actions)
        self.results = QPlainTextEdit()
        self.results.setReadOnly(True)
        self.results.setFixedHeight(110)
        dialog.form.addRow(self.results)

    def section(self):
        widget = QWidget(self.controls)
        form = QFormLayout(widget)
        form.setContentsMargins(0, 0, 0, 0)
        form.setFormAlignment(Qt.AlignmentFlag.AlignTop)
        self.layout.addWidget(widget)
        return widget, form

    def note(self, value, form=None):
        label = QLabel(value)
        label.setWordWrap(True)
        # Nested form layouts give wrapped labels a single line otherwise.
        label.setMinimumHeight(2 * label.fontMetrics().lineSpacing())
        label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        (self.form if form is None else form).addRow(label)
        return label

    def raster_field(self, label, form=None):
        layout = self.form if form is None else form
        combo = QgsMapLayerComboBox(layout.parentWidget())
        combo.setProject(self.dialog.project)
        combo.setFilters(QgsMapLayerProxyModel.Filter.RasterLayer)
        layout.addRow(label, combo)
        return combo

    def refresh(self, mode):
        active = any(mode == key for _, key in options())
        changed = self.mode != mode
        if changed:
            self.mode = mode
            self.clear_recipe()
            self.dialog.setWindowTitle(text("Quality control", "Control de calidad", "Controle de qualidade")
                                       if active else self.default_title)
            QTimer.singleShot(0, self.dialog.adjustSize)
        review, compare = mode == "grid-review", mode == "grid-compare"
        lines = mode == "grid-lines"
        self.controls.setVisible(active)
        self.review.setVisible(review)
        self.comparison.setVisible(compare)
        self.line_check.widget.setVisible(lines)
        self.sectors.setVisible(compare or lines)
        if lines:
            self.line_check.refresh()
        if compare and changed:
            self.propose_comparison()
            self.refresh_thresholds()
        self.advanced.setVisible(active)
        self.advanced_actions.setVisible(active and self.advanced.isChecked())
        self.results.setVisible(active and self.last_kind == mode)
        if review:
            self.schedule_azimuth()
        return active

    def refresh_thresholds(self):
        source = self.threshold_source
        selected = source.currentData()
        source.clear()
        source.addItem(text("Entered value", "Valor indicado", "Valor indicado"), None)
        check = getattr(self.dialog.project, "_tw_last_grid_line_check", None)
        if check:
            for method, stats in check["results"].items():
                title = text("Last line check", "Última prueba de líneas", "Última verificação de linhas")
                for key, label in (("median_absolute", median_title()), ("rms", "RMS")):
                    if stats["field"][key] is not None:
                        source.addItem(f"{title} · {method} · {label} {stats['field'][key]:.3g} {check['unit']}",
                                       [method, key])
        source.setCurrentIndex(max(0, source.findData(selected)))

    def propose_comparison(self, *_):
        if self.first.currentLayer() is None or self.second.currentLayer() is None:
            self.comparison_note.clear()
            return
        try:
            sources = comparison_sources(self.first.currentLayer(), self.second.currentLayer(), None, ask_unit=False)
            self.lattice.set_values(*common_footprint(sources))
        except (ValueError, RuntimeError) as error:
            self.comparison_note.setText(host_error(error))
            return
        self.comparison_note.setText(text(
            "Extent: shared cell centres. Cell size: coarser grid.",
            "Extensión: centros de celda comunes. Celda: la mayor de las dos grillas.",
            "Extensão: centros de célula comuns. Célula: a maior das duas grades.",
        ))

    def compare_payload(self):
        first, second = self.first.currentLayer(), self.second.currentLayer()
        sources = comparison_sources(first, second, self.dialog, ask_unit=True)
        x, y = self.lattice.axes()
        sectors = self.selected_sectors(first.crs())
        method, measure = self.threshold_source.currentData() or (None, None)
        check = getattr(self.dialog.project, "_tw_last_grid_line_check", None) if method else None
        threshold = None if method else self.threshold.value()
        if check is not None and (check["unit"] != sources[0]["unit"]
                                  or QgsCoordinateReferenceSystem(check["crs"]) != first.crs()):
            raise ValueError(text(
                "The last line check has a different CRS or field unit.",
                "La última prueba de líneas tiene otro SRC o unidad de campo.",
                "A última verificação de linhas tem outro SRC ou unidade de campo.",
            ))

        if measure == "median_absolute":
            threshold, method, check = check["results"][method]["field"][measure], None, None

        def prepare(canceled):
            a, b = map(read_raster, sources)
            return dict(first=a, second=b, crs=a["crs"], x_axis=x, y_axis=y, threshold=threshold,
                        method=method, line_check=check, sectors=sectors)

        return prepare

    def selected_sectors(self, crs):
        return polygon_sectors(self.sector_layer.currentLayer(), self.sector_name.currentField(),
                               crs, self.dialog.project)

    def schedule_azimuth(self, *_):
        if self.mode == "grid-review":
            self.timer.start()

    def estimate_azimuth(self):
        d = self.dialog
        layer = self.raster.currentLayer()
        if self.mode != "grid-review" or self.task is not None or layer is None:
            return
        key = (layer.id(), d.database.currentData(), d.source.currentData(),
               d.line.currentData(), d.order.currentData(), id(d.store))
        if key == self.proposal_key:
            return
        self.proposal_key = key
        if self.proposal_task is not None:
            self.proposal_task.cancel()
        self.azimuth.clear()
        self.proposal = None
        try:
            source = review_source(d, layer.crs())
        except (ValueError, RuntimeError) as error:
            self.dialog.message.setText(host_error(error))
            return

        def execute(task):
            return (proposed_azimuth(source(task.isCanceled)),)

        def finish(error, result=None):
            angle = result[0] if result is not None else None
            if self.proposal_task is task:
                self.proposal_task = None
            if error is not None and not task.isCanceled() and self.mode == "grid-review":
                self.dialog.message.setText(host_error(error))
            if (error is None and angle is not None and not task.isCanceled()
                    and self.mode == "grid-review" and not self.azimuth.text()):
                self.proposal = angle
                self.azimuth.setText(self.azimuth.locale().toString(angle, "f", 1))

        task = QgsTask.fromFunction(self.azimuth_note.text(), execute, on_finished=finish)
        self.proposal_task = task
        QgsApplication.taskManager().addTask(task)

    def payload(self, kind):
        if self.imported is not None:
            return lambda canceled: _read(*self.imported)
        if kind == "grid-compare":
            return self.compare_payload()
        if kind == "grid-lines":
            return self.line_check.payload()
        layer = self.raster.currentLayer()
        selection = raster_selection(layer, ask_unit=False)
        if not selection["unit"]:
            selection["unit"] = text("field unit", "unidad de campo", "unidade de campo")
        source = review_source(self.dialog, layer.crs())
        angle = self.proposal
        if self.azimuth.text() and (angle is None
                                    or self.azimuth.text() != self.azimuth.locale().toString(angle, "f", 1)):
            angle, valid = self.azimuth.locale().toDouble(self.azimuth.text())
            if not valid or not self.azimuth.hasAcceptableInput():
                raise ValueError(text("Enter an azimuth from 0 to 360°.", "Indique un azimut de 0 a 360°.",
                                      "Informe um azimute de 0 a 360°."))

        traces, relief = self.traces.isChecked(), self.relief.currentData()

        def prepare(canceled):
            observations = source(canceled)
            return dict(read_raster(selection), xy=observations.xy, tracks=observations.tracks,
                        azimuth=angle, traces=traces, relief_percentile=relief)

        return prepare

    def clear_recipe(self):
        self.imported = None
        self.recipe_note.clear()
        self.controls.setEnabled(True)

    def import_recipe(self):
        path, _ = QFileDialog.getOpenFileName(self.dialog, self.dialog.windowTitle(), "", "JSON (*.json)")
        if path:
            path = Path(path)
            arrays = path.with_suffix(".npz")
            self.imported = (path, arrays if arrays.is_file() else None)
            self.recipe_note.setText(path.name)
            self.controls.setEnabled(False)

    def export_recipe(self):
        path, _ = QFileDialog.getSaveFileName(self.dialog, self.dialog.windowTitle(), "", "JSON (*.json)")
        if not path:
            return
        try:
            prepare = self.payload(self.mode)
        except (ValueError, RuntimeError, OSError) as error:
            self.dialog.message.setText(host_error(error))
            return
        path = Path(path)
        if path.suffix.lower() != ".json":
            path = path.with_suffix(".json")

        def execute(task):
            payload = prepare(task.isCanceled)
            if not task.isCanceled():
                save_recipe(path, payload)
            return path

        self.start_task(execute, lambda output: self.dialog.message.setText(str(output)))

    def run(self, kind):
        d = self.dialog
        if self.task is not None:
            return
        self.last_output = None
        prepare = self.payload(kind)
        destination = Path(d.destination or QgsProcessingUtils.tempFolder())
        titles = review_titles()
        products = self.product_titles(kind)

        def execute(task):
            payload = prepare(task.isCanceled)
            if task.isCanceled():
                return None
            result = run_advice(kind, payload, canceled=task.isCanceled, raster_backend="gdal")
            if task.isCanceled():
                return None
            folder = destination / f"grid-check-{uuid4().hex[:12]}"
            folder.mkdir()
            with (folder / "report.json").open("x", encoding="utf-8") as stream:
                json.dump(_jsonable(result), stream, ensure_ascii=False, indent=2)
            maps = self.outputs(kind, folder, result, products)
            if kind == "grid-review":
                from ..terraworkbench_core.grid_review_figure import review_figure

                review_figure(result, format_titles(titles, result)).savefig(folder / "review.png", dpi=125)
            return result, folder, maps

        def publish(output):
            result, folder, maps = output
            self.last_output = folder
            self.last_kind = kind
            if kind == "grid-lines":
                remember_line_check(d.project, result)
            self.results.setFixedHeight({"grid-review": 45, "grid-compare": 110}.get(kind, 190))
            self.results.setPlainText(self.summary(kind, result))
            self.results.setVisible(self.mode == kind)
            for metadata in maps:
                layer = self.map_layer(*metadata)
                if layer.isValid():
                    d.project.addMapLayer(layer)
            d.message.setText(text("Results saved.", "Resultados guardados.", "Resultados salvos."))
            d.message.setToolTip(str(folder))
            if kind == "grid-review":
                self.preview(folder / "review.png")

        self.start_task(execute, publish)

    def start_task(self, execute, publish):
        d = self.dialog

        def finish(error, output=None):
            d.project.aboutToBeCleared.disconnect(task.cancel)
            self.task = None
            for widget, enabled in controls:
                widget.setEnabled(enabled)
            if task.isCanceled():
                d.message.setText(text("Check canceled.", "Prueba cancelada.", "Verificação cancelada."))
            elif error is not None:
                d.message.setText(host_error(error))
            else:
                publish(output)

        d.message.clear()
        d.message.setToolTip("")
        controls = [(widget, widget.isEnabled()) for i in range(d.form.count())
                    if (widget := d.form.itemAt(i).widget()) is not None
                    and widget not in (d.buttons, d.message)]
        controls.append((d.run_button, d.run_button.isEnabled()))
        for widget, _ in controls:
            widget.setEnabled(False)
        task = QgsTask.fromFunction(d.mode.currentText(), execute, on_finished=finish)
        self.task = task
        d.project.aboutToBeCleared.connect(task.cancel)
        QgsApplication.taskManager().addTask(task)

    def preview(self, path):
        dialog = QDialog(self.dialog)
        dialog.setWindowTitle(text("Grid review", "Revisión de la grilla", "Revisão da grade"))
        layout = QVBoxLayout(dialog)
        label = QLabel()
        label.setScaledContents(True)
        label.setPixmap(QPixmap(str(path)))
        layout.addWidget(label)
        note = QLabel(review_help())
        note.setOpenExternalLinks(True)
        note.setWordWrap(True)
        layout.addWidget(note)
        dialog.resize(1000, 460)
        dialog.exec()

    @staticmethod
    def product_titles(kind):
        if kind == "grid-review":
            return (
                ("along", "1", text("Along-flight relief", "Relieve a lo largo del vuelo", "Relevo ao longo do voo")),
                ("across", "1", text("Cross-flight relief", "Relieve transversal al vuelo", "Relevo transversal ao voo")),
                ("vertical", "/m", review_titles()[2]),
            )
        return (
            ("difference", "", text("Difference", "Diferencia", "Diferença")),
            ("disagreement", "1", text("Disagreement", "Desacuerdo", "Discordância")),
        )

    def outputs(self, kind, folder, result, products):
        if kind != "grid-lines":
            if kind == "grid-compare" and not result["threshold"]:
                products = [product for product in products if product[0] != "disagreement"]
            return self.raster_outputs(folder, result, products)
        maps = []
        scale = max(
            (abs(value) for method in result["results"].values()
             for key, value in (method["field"]["percentiles"] or {}).items() if key in {"p05", "p95"}),
            default=0.,
        )
        for index, (name, method) in enumerate(result["results"].items()):
            path = folder / f"residual-{index + 1}.csv"
            with path.open("x", encoding="utf-8", newline="") as stream:
                writer = csv.writer(stream)
                writer.writerow(("x", "y", "residual", "source_row", "line"))
                for (x, y), residual, row, line in zip(
                    result["xy"], method["residual"], result["source_rows"], result["line"],
                ):
                    if math.isfinite(residual):
                        writer.writerow((x, y, residual, row, line))
            maps.append((path, name))
        return [(path, name, result["crs"], result["unit"], scale) for path, name in maps]

    @staticmethod
    def raster_outputs(folder, result, products):
        maps = []
        for key, unit, title in products:
            unit = result["unit"] + unit if unit != "1" else unit
            path = folder / f"{key}.tif"
            write_check_raster(path, result[key], result["x_axis"], result["y_axis"], result["crs"], unit, backend="gdal")
            values = result[key]
            finite = np.abs(values[np.isfinite(values)])
            limit = max(float(np.percentile(finite, 98)), np.finfo(float).eps) if finite.size else 1.
            maps.append((path, title, result["crs"], unit, limit))
        return maps

    @staticmethod
    def map_layer(path, name, crs, unit, scale=0.):
        title = f"{name} ({unit})"
        if path.suffix == ".tif":
            layer = QgsRasterLayer(str(path), title)
            if layer.isValid():
                style_raster(layer, path.stem, scale)
                layer.setCustomProperty("TerraWorkbench/displayUnits", unit)
            return layer
        url = QUrl.fromLocalFile(str(path))
        query = QUrlQuery()
        for key, value in (("type", "csv"), ("xField", "x"), ("yField", "y"), ("crs", crs)):
            query.addQueryItem(key, value)
        url.setQuery(query)
        layer = QgsVectorLayer(url.toString(), title, "delimitedtext")
        layer.setCustomProperty("TerraWorkbench/displayUnits", unit)
        if layer.isValid() and scale > 0:
            limits = (-1e300, -scale, -scale / 3, scale / 3, scale, 1e300)
            colors = ("#2166ac", "#67a9cf", "#f4f4f4", "#ef8a62", "#b2182b")
            ranges = []
            for low, high, color in zip(limits, limits[1:], colors):
                symbol = QgsMarkerSymbol.createSimple({"size": "1.5", "outline_style": "no"})
                symbol.setColor(QColor(color))
                label = f"{low:.3g} — {high:.3g}"
                if low == limits[0]:
                    label = f"≤ {high:.3g}"
                if high == limits[-1]:
                    label = f"> {low:.3g}"
                ranges.append(QgsRendererRange(low, high, symbol, label))
            layer.setRenderer(QgsGraduatedSymbolRenderer("residual", ranges))
        return layer

    def summary(self, kind, result):
        if kind == "grid-review":
            coverage = text(
                "{cells_used}/{cells_available} cells · {profiles_used}/{profiles_available} lines · {azimuth_samples_used}/{azimuth_samples_available} stations for azimuth",
                "{cells_used}/{cells_available} celdas · {profiles_used}/{profiles_available} líneas · {azimuth_samples_used}/{azimuth_samples_available} estaciones para azimut",
                "{cells_used}/{cells_available} células · {profiles_used}/{profiles_available} linhas · {azimuth_samples_used}/{azimuth_samples_available} estações para azimute",
            ).format(**result)
            ratio = result["stripe_ratio"]
            if ratio is not None:
                coverage += "\n" + text("Directional stripe ratio", "Razón direccional de franjas",
                                          "Razão direcional de faixas") + f" · {ratio:.3g}"
            return coverage
        lines = []
        if kind == "grid-compare":
            interpretation = (
                text("The difference does not say which of the two grids is correct.",
                     "La diferencia no dice cuál de las dos grillas es correcta.",
                     "A diferença não diz qual das duas grades está correta."),
                text("A constant offset can reflect a different IGRF.",
                     "Un sesgo constante puede reflejar un IGRF distinto.",
                     "Um viés constante pode refletir um IGRF diferente."),
            )
            for name, stats in [(text("Total", "Total", "Total"), result["total"]), *result["sectors"].items()]:
                lines.append(f"{name} · {result['unit']} · " + summarize(stats, text(
                    "median difference", "diferencia mediana", "diferença mediana")))
                if stats["used"]:
                    lines.append(text("Deviation {deviation:.3g}", "Desviación {deviation:.3g}",
                                      "Desvio {deviation:.3g}").format(**stats))
                    if result["threshold"]:
                        lines[-1] += " · " + text(
                            "{share:.1f}% of cells above {threshold:.3g}", "{share:.1f} % de celdas sobre {threshold:.3g}",
                            "{share:.1f}% das células acima de {threshold:.3g}",
                        ).format(share=100 * stats["above_threshold"] / stats["used"], threshold=result["threshold"])
            lines.extend(interpretation)
            return "\n".join(lines)
        if result["sampling_note"]:
            lines.append(text(
                "Withholding production lines doubles the local spacing, so the error exceeds that of the final grid. "
                "The gridding distance limits were doubled too.",
                "Retirar líneas de producción duplica la separación local, por lo que el error supera al de la grilla final. "
                "También se duplicaron los límites de distancia del grillado.",
                "Retirar linhas de produção duplica o espaçamento local, e o erro supera o da grade final. "
                "Os limites de distância da interpolação também foram duplicados.",
            ))
        else:
            lines.append(text(
                "With control lines, the error adds gridding, leveling and flight-height differences.",
                "Con líneas de control, el error suma el grillado, la nivelación y las diferencias de altura de vuelo.",
                "Com linhas de controle, o erro soma a interpolação, o nivelamento e as diferenças de altura de voo.",
            ))
        field = next(iter(result["results"].values()))["field"]
        if field["used"] < field["available"] / 2:
            lines.append(text(
                "Only {share:.0f}% of the withheld stations fall inside the gridded area. Review the extent and the distance limits.",
                "Solo el {share:.0f} % de las estaciones retiradas cae dentro del área grillada. Revise la extensión y los límites de distancia.",
                "Apenas {share:.0f}% das estações retiradas ficam dentro da área interpolada. Revise a extensão e os limites de distância.",
            ).format(share=100 * field["used"] / max(field["available"], 1)))
        for name, method in result["results"].items():
            lines.append(name)
            for section, data in [("", method), *method["sectors"].items()]:
                if section:
                    lines.append(section)
                for description, unit, stats in (
                    (text("Field", "Campo", "Campo"), result["unit"], data["field"]),
                    (text("Along-line gradient", "Gradiente a lo largo de línea", "Gradiente ao longo da linha"),
                     result["gradient_unit"], data["gradient"]),
                ):
                    lines.append(f"{description} · {unit} · " + summarize(stats))
        for pair in result["comparisons"]:
            if pair["status"] == "tie":
                lines.append(text("Tie within variation between partitions", "Empate dentro de la variación entre particiones",
                                  "Empate dentro da variação entre partições") + " · " + " / ".join(pair["methods"]))
            elif pair["status"] == "difference":
                first, second = pair["methods"]
                lines.append(text(
                    "{name} gives a lower RMS by {gap:.3g} {unit}; partitions vary by {variation:.3g}",
                    "{name} da un RMS menor en {gap:.3g} {unit}; la variación entre particiones es {variation:.3g}",
                    "{name} dá um RMS menor em {gap:.3g} {unit}; a variação entre partições é {variation:.3g}",
                ).format(name=first if pair["mean_rms_difference"] < 0 else second, unit=result["unit"],
                         gap=abs(pair["mean_rms_difference"]), variation=pair["partition_variation"]))
            elif pair["status"] == "insufficient_partitions":
                lines.append(text(
                    "A single set of withheld lines cannot rank the two interpolators.",
                    "Un solo conjunto de líneas retiradas no permite ordenar las dos interpolaciones.",
                    "Um único conjunto de linhas retiradas não permite ordenar as duas interpolações.",
                ))
        lines.append(text(*PARAMETER_NOTE))
        return "\n".join(lines)


def review_titles():
    return (
        text("Along flight · {angle:.0f}°", "A lo largo del vuelo · {angle:.0f}°", "Ao longo do voo · {angle:.0f}°"),
        text("Across flight · {angle:.0f}°", "A través del vuelo · {angle:.0f}°", "Através do voo · {angle:.0f}°"),
        text("First vertical derivative", "Primera derivada vertical", "Primeira derivada vertical"),
    )


def format_titles(titles, result):
    return titles[0].format(angle=result["along_azimuth"]), titles[1].format(angle=result["across_azimuth"]), titles[2]


def review_help():
    names = {
        "en": ("07_leveling_gridding.md", "how-to-distinguish-artifacts"),
        "es": ("07_nivelacion_gridding.md", "cómo-distinguir-artefactos"),
        "pt": ("07_nivelamento_interpolacao.md", "como-distinguir-artefatos"),
    }
    locale = language()
    name, anchor = names.get(locale, names["en"])
    link = (PLUGIN_ROOT / "docs" / "manuals" / locale / name).as_uri() + "#" + anchor
    details = text(
        "Stripes follow flight lines and stand out under cross-flight illumination. Beads interrupt oblique features into aligned patches.",
        "Las franjas siguen las líneas de vuelo y resaltan con luz transversal. Las cuentas interrumpen los rasgos oblicuos en manchas alineadas.",
        "As faixas seguem as linhas de voo e se destacam sob luz transversal. As contas interrompem feições oblíquas em manchas alinhadas.",
    )
    title = text("How to distinguish artifacts", "Cómo distinguir artefactos", "Como distinguir artefatos")
    return f'{details} <a href="{link}">{title}</a>'


PARAMETER_NOTE = (
    "If these data are used to choose settings, they cannot assess that choice. Use nested validation with independent outer lines.",
    "Si estos datos se usan para elegir ajustes, no sirven para juzgar esa elección. Use validación anidada con líneas externas independientes.",
    "Se estes dados forem usados para escolher ajustes, eles não servem para avaliar essa escolha. Use validação aninhada com linhas externas independentes.",
)


def median_title():
    return text("median error", "error mediano", "erro mediano")


def summarize(stats, median=None):
    parts = [text("{used}/{available} used", "{used}/{available} usadas", "{used}/{available} usadas").format(**stats)]
    if stats["used"]:
        parts.extend((
            f"{median or median_title()} {stats['median_absolute']:.3g}", f"RMS {stats['rms']:.3g}",
            text("bias", "sesgo", "viés") + f" {stats['bias']:+.3g}",
        ))
        if stats["worst_squared_percent"] > 25 and stats["used"] >= 100:
            parts.append(text(
                "RMS driven by few values: the largest 1% adds {share:.0f}% of the squared error",
                "RMS influido por pocos valores: el 1 % mayor aporta el {share:.0f} % del error cuadrático",
                "RMS influenciado por poucos valores: o 1% maior soma {share:.0f}% do erro quadrático",
            ).format(share=stats["worst_squared_percent"]))
    return " · ".join(parts)


def visible_row(form, widget, visible):
    widget.setVisible(visible)
    label = form.labelForField(widget)
    if label is not None:
        label.setVisible(visible)


def number(low, high, value):
    widget = CompactDoubleSpinBox()
    widget.setDecimals(9)
    widget.setRange(low, high)
    widget.setValue(value)
    return widget


class LatticeFields:
    def __init__(self, form):
        self.cell = number(1e-9, 1e9, 1.)
        form.addRow(text("Cell size (m)", "Tamaño de celda (m)", "Tamanho da célula (m)"), self.cell)
        self.fields = []
        for title in (text("West / south", "Oeste / sur", "Oeste / sul"),
                      text("East / north", "Este / norte", "Leste / norte")):
            row = QHBoxLayout()
            for _ in range(2):
                widget = number(-1e12, 1e12, 0.)
                self.fields.append(widget)
                row.addWidget(widget)
            form.addRow(title, row)

    def set_values(self, bounds, cell):
        self.cell.setValue(cell)
        for widget, value in zip(self.fields, bounds):
            widget.setValue(value)

    def axes(self, **kwargs):
        return validation_axes([widget.value() for widget in self.fields], self.cell.value(), **kwargs)


def style_raster(layer, product, limit):
    if product in {"along", "across", "disagreement"}:
        points = [(0., "#ffffff"), (1., "#363636")] if product == "disagreement" else [
            (0., "#000000"), (1., "#ffffff"),
        ]
    else:
        points = [(-limit, "#2166ac"), (0., "#f4f4f4"), (limit, "#b2182b")]
    low, high = points[0][0], points[-1][0]
    colors = QgsColorRampShader(low, high)
    colors.setColorRampItemList([
        QgsColorRampShader.ColorRampItem(value, QColor(color), f"{value:.3g}") for value, color in points
    ])
    shader = QgsRasterShader(low, high)
    shader.setRasterShaderFunction(colors)
    renderer = QgsSingleBandPseudoColorRenderer(layer.dataProvider(), 1, shader)
    renderer.setClassificationMin(low)
    renderer.setClassificationMax(high)
    layer.setRenderer(renderer)


def remember_line_check(project, result):
    if not hasattr(project, "_tw_last_grid_line_check"):
        project.aboutToBeCleared.connect(lambda: setattr(project, "_tw_last_grid_line_check", None))
    project._tw_last_grid_line_check = dict(
        unit=result["unit"], crs=result["crs"],
        results={key: {"field": {name: method["field"][name] for name in ("rms", "median_absolute")}} for key, method in result["results"].items()},
    )


def save_recipe(path, payload):
    """Write CLI parameters and an automatically generated, pickle-free array bundle."""
    from ..terraworkbench_core.operation_jobs import MAX_INPUT_BYTES

    arrays = {}

    def pack(value):
        if isinstance(value, np.ndarray):
            key = f"data_{len(arrays)}"
            arrays[key] = value
            return {"$array": key}
        if isinstance(value, dict):
            return {key: pack(item) for key, item in value.items()}
        if isinstance(value, (list, tuple)):
            if value and all(isinstance(item, np.ndarray) for item in value):
                if len({item.shape for item in value}) == 1:
                    return pack(np.stack(value))
                # Keep the CLI's list of unequal-length tracks while moving
                # the largest tracks into its bounded array bundle.
                take = sorted(range(len(value)), key=lambda index: value[index].size, reverse=True)[:240]
                archived = set(take)
                return [pack(item) if index in archived else _jsonable(item) for index, item in enumerate(value)]
            return [pack(item) for item in value]
        return _jsonable(value)

    config = json.dumps(pack(payload), ensure_ascii=False, allow_nan=False, indent=2)
    if (len(config.encode("utf-8")) > 1024**2 or len(arrays) > 256
            or sum(array.nbytes + 256 for array in arrays.values()) > MAX_INPUT_BYTES):
        raise ValueError(text("The recipe exceeds the CLI input limit.", "La receta supera el límite de la CLI.",
                              "A receita ultrapassa o limite da CLI."))
    if arrays:
        np.savez_compressed(path.with_suffix(".npz"), **arrays)
    path.write_text(config + "\n", encoding="utf-8")
