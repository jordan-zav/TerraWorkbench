"""Inline survey advice in the existing elevation and Copernicus control."""

import csv
import json
from pathlib import Path
from uuid import uuid4

import numpy as np
from qgis.core import (
    QgsApplication, QgsGraduatedSymbolRenderer, QgsMarkerSymbol, QgsRendererRange, QgsTask, QgsVectorLayer,
)
from qgis.PyQt.QtCore import QUrl, QUrlQuery
from qgis.PyQt.QtGui import QColor
from qgis.PyQt.QtWidgets import QCheckBox, QFileDialog, QLineEdit, QPlainTextEdit

from ..qgis_plugin.scene_dem import ATTRIBUTION
from ..qgis_plugin.survey_dem_source import database_heights, layer_heights
from ..terraworkbench_core.cli import _jsonable
from ..terraworkbench_core.flight_direction_advice import flight_direction_advice
from ..terraworkbench_core.survey_datum_advice import datum_advice
from ..terraworkbench_core.survey_dem import egm2008_height
from ..terraworkbench_core.survey_elevation_file import elevation_sampler
from ..terraworkbench_core.survey_jobs import read_channels
from ..terraworkbench_core.survey_spacing_advice import spacing_advice
from .grid_check_panel import GridCheckPanel
from .host_errors import host_error
from .i18n import text
from .terrain_quality import terrain_quality_note


GRID_MODES = {"grid-lines", "grid-compare", "grid-review"}
MODES = {"spacing", "datum", "directions"} | GRID_MODES


class SurveyAdvicePanel:
    def __init__(self, dialog):
        self.dialog = dialog
        self.local_path = None
        self.parked_rows = []
        self.grid_checks = GridCheckPanel(dialog)
        self.confirm = QCheckBox(text("Selected radar/laser is height above ground in metres",
                                      "El radar/láser elegido mide altura sobre el terreno en metros",
                                      "O radar/laser selecionado mede altura sobre o terreno em metros"))
        dialog.form.addRow(self.confirm)
        self.local = dialog.button(text("Use a local elevation file…", "Usar un modelo de elevación local…",
                                        "Usar um modelo de elevação local…"), self.choose_model)
        self.model = dialog.combo(text("Local model type", "Tipo de modelo local", "Tipo de modelo local"),
                                  [("—", None), ("DTM", "DTM"), ("DSM", "DSM")])
        self.vertical = self.field(text("Local model vertical reference", "Referencia vertical del modelo local",
                                        "Referência vertical do modelo local"))
        self.clear_local = dialog.button(text("Clear local DEM", "Quitar DEM local", "Remover MDE local"),
                                         self.reset_local)
        self.aligned = QCheckBox(text("Sensor altitude and local model share the vertical reference",
                                      "La altitud del sensor y el modelo local comparten referencia vertical",
                                      "A altitude do sensor e o modelo local compartilham a referência vertical"))
        dialog.form.addRow(self.aligned)
        self.gradient = QCheckBox(text("Review gradient sampling", "Revisar muestreo de gradientes",
                                       "Revisar amostragem de gradientes"))
        dialog.form.addRow(self.gradient)
        self.zones = self.field(text("Spacing band boundaries (m, separated by spaces)",
                                     "Límites de zonas por separación (m, separados por espacios)",
                                     "Limites de zonas por espaçamento (m, separados por espaços)"))
        self.map = QCheckBox(text("Add ratio map", "Agregar mapa de la razón", "Adicionar mapa da razão"))
        dialog.form.addRow(self.map)
        self.candidate = self.field(text("Proposed datum CRS (optional EPSG code)", "SRC del datum propuesto (EPSG opcional)",
                                         "SRC do datum proposto (EPSG opcional)"))
        self.search = dialog.number(text("Horizontal search radius (m)", "Radio de búsqueda horizontal (m)",
                                         "Raio de busca horizontal (m)"), 20, 2000, 900)
        self.azimuth = self.field(text("Traverse azimuth (degrees clockwise from grid north)",
                                       "Azimut de vuelo (grados desde el norte de grilla, sentido horario)",
                                       "Azimute de voo (graus do norte da grade, sentido horário)"))
        self.stages = self.field(text("Stage channels in nT (comma-separated)",
                                      "Canales de etapa en nT (separados por comas)",
                                      "Canais de etapa em nT (separados por vírgulas)"))
        self.sectors = self.field(text("Sectors: name, west, east, south, north (separate sectors with ;)",
                                       "Sectores por nombre, oeste, este, sur, norte (separar sectores con ;)",
                                       "Setores por nome, oeste, leste, sul, norte (separar setores com ;)"))
        self.max_gradient = self.field(text("Maximum gradient of the first channel (nT/m, optional)",
                                            "Gradiente máximo del primer canal (nT/m, opcional)",
                                            "Gradiente máximo do primeiro canal (nT/m, opcional)"))
        self.results = QPlainTextEdit()
        self.results.setReadOnly(True)
        self.results.setMaximumHeight(130)
        dialog.form.addRow(self.results)
        self.confirm.toggled.connect(self.refresh)
        dialog.altimeter.currentIndexChanged.connect(lambda: self.confirm.setChecked(False))

    def field(self, label):
        widget = QLineEdit()
        self.dialog.form.addRow(label, widget)
        return widget

    def choose_model(self):
        path, _ = QFileDialog.getOpenFileName(self.dialog, self.local.text(), "", "GeoTIFF (*.tif *.tiff)")
        if path:
            self.local_path = Path(path)
            self.local.setToolTip(self.local_path.name)
            self.model.setCurrentIndex(0)
            self.vertical.clear()
            self.aligned.setChecked(False)
            self.refresh()

    def reset_local(self):
        self.local_path = None
        self.local.setToolTip("")
        self.refresh()

    def show(self, widget, visible):
        widget.setVisible(visible)
        label = self.dialog.form.labelForField(widget)
        if label:
            label.setVisible(visible)

    def refresh(self, *_):
        dialog = self.dialog
        for index, label, field in self.parked_rows:
            if label is None:
                dialog.form.insertRow(index, field)
            else:
                dialog.form.insertRow(index, label, field)
        self.parked_rows.clear()
        mode = dialog.mode.currentData()
        grid = self.grid_checks.refresh(mode)
        active = mode in MODES and not grid
        range_only = mode == "spacing" and self.confirm.isChecked()
        elevation = mode == "datum" or mode == "spacing" and not range_only
        for widget in (self.local, dialog.dem, dialog.dem_button, dialog.terrain_note):
            self.show(widget, elevation if active else widget != self.local)
        for widget in (self.model, self.vertical, self.aligned, self.clear_local):
            self.show(widget, elevation and self.local_path is not None)
        for widget in (self.gradient, self.zones, self.map):
            self.show(widget, mode == "spacing")
        for widget in (self.stages, self.sectors, self.max_gradient):
            self.show(widget, mode == "directions")
        for widget in (self.candidate, self.search):
            self.show(widget, mode == "datum")
        self.show(self.confirm, mode in {"spacing", "datum"})
        self.show(self.azimuth, active)
        self.show(self.results, active)
        for widget in (dialog.cell, dialog.radius, dialog.spike, dialog.threshold, dialog.fusion, dialog.tolerance):
            self.show(widget, not active)
        self.show(dialog.height, not range_only and mode != "directions")
        dialog.form.labelForField(dialog.height).setText(
            text("Barometric altitude (m)", "Altitud barométrica (m)", "Altitude barométrica (m)")
            if mode == "datum" else text("Height channel (m)", "Canal de altura (m)", "Canal de altura (m)")
        )
        self.show(dialog.reference, not range_only and mode != "directions" and not (active and self.local_path))
        if active:
            dialog.altimeter.setEnabled(mode != "directions")
            dialog.order.setEnabled(True)
            dialog.line.setEnabled(True)
        if range_only or mode == "directions" or active and self.local_path:
            for widget in (dialog.geoid, dialog.geoid_status, dialog.manual, dialog.undulation):
                self.show(widget, False)
        else:
            self.show(dialog.manual, True)
            self.show(dialog.undulation, True)
        if grid:
            for widget in (self.local, dialog.open_database, dialog.source, dialog.database, dialog.height,
                           dialog.altimeter, dialog.line, dialog.order, dialog.reference,
                           dialog.manual, dialog.undulation, dialog.geoid, dialog.geoid_status,
                           dialog.dem, dialog.dem_button, dialog.terrain_note, dialog.cell,
                           dialog.radius, dialog.spike, dialog.threshold, dialog.fusion, dialog.tolerance):
                self.show(widget, False)
            if mode in {"grid-review", "grid-lines"}:
                for widget in (dialog.open_database, dialog.database, dialog.line, dialog.order):
                    self.show(widget, True)
                self.show(dialog.source, mode == "grid-review" and not dialog.database.currentData())
                dialog.line.setEnabled(True)
                dialog.order.setEnabled(True)
            self.compact_grid_rows()
        else:
            for widget in (dialog.open_database, dialog.source, dialog.database, dialog.altimeter, dialog.line, dialog.order):
                self.show(widget, True)

    def compact_grid_rows(self):
        from qgis.PyQt.QtWidgets import QFormLayout

        form = self.dialog.form
        grid = self.grid_checks
        managed = (grid.controls, grid.advanced, grid.advanced_actions, grid.results, self.dialog.message)
        for index in reversed(range(form.rowCount())):
            item = form.itemAt(index, QFormLayout.ItemRole.FieldRole) or form.itemAt(index, QFormLayout.ItemRole.SpanningRole)
            field = item.widget() if item is not None else None
            if field is not None and field not in managed and field.isHidden():
                row = form.takeRow(index)
                label = row.labelItem.widget() if row.labelItem is not None else None
                self.parked_rows.append((index, label, field))
        self.parked_rows.reverse()

    def run(self):
        d = self.dialog
        mode = d.mode.currentData()
        if mode in GRID_MODES:
            return self.grid_checks.run(mode)
        crs = d.target_crs()
        database, layer = d.database.currentData(), d.layer()
        if not (database or layer) or not crs.isValid() or crs.isGeographic() or crs.mapUnits() != d.metric_unit:
            raise ValueError(text("Select a survey and a projected CRS in metres.",
                                  "Seleccione un levantamiento y un SRC proyectado en metros.",
                                  "Selecione um levantamento e um SRC projetado em metros."))
        if mode in {"datum", "directions"} and not d.order.currentData():
            raise ValueError(text("Select a station-order or fiducial channel to identify flight direction.",
                                  "Seleccione un canal de orden de estaciones o fiducial para identificar el sentido de vuelo.",
                                  "Selecione um canal de ordem das estações ou fiducial para identificar o sentido de voo."))
        if mode == "datum" and not self.confirm.isChecked():
            raise ValueError(text("Confirm that the selected radar channel measures height above ground.",
                                  "Confirme que el radar seleccionado mide altura sobre el terreno.",
                                  "Confirme que o radar selecionado mede altura sobre o terreno."))
        direct = mode == "spacing" and self.confirm.isChecked()
        if mode == "spacing" and d.altimeter.currentData() and not direct:
            raise ValueError(text(
                "Confirm ground clearance or clear the radar/laser selection to use altitude and an elevation model.",
                "Confirme la altura sobre el terreno o quite la selección de radar/láser para usar altitud y un modelo de elevación.",
                "Confirme a altura sobre o terreno ou desmarque o radar/laser para usar altitude e um modelo de elevação.",
            ))
        fields = dict(height=d.height.currentData() if mode != "directions" and not direct else None,
                      altimeter=d.altimeter.currentData() if self.confirm.isChecked() else None,
                      line=d.line.currentData(), order=d.order.currentData())
        if self.confirm.isChecked() and mode != "directions" and not fields["altimeter"]:
            raise ValueError(text("Select the confirmed radar/laser channel.", "Seleccione el canal radar/láser confirmado.",
                                  "Selecione o canal de radar/laser confirmado."))
        azimuth = float(self.azimuth.text()) if self.azimuth.text().strip() else None
        crs_wkt = crs.toWkt()
        path, model, vertical, attribution = None, None, None, None
        reference, undulation = d.reference.currentData(), None
        if not direct and mode != "directions":
            if self.local_path:
                path, model, vertical = self.local_path, self.model.currentData(), self.vertical.text().strip()
                if not model or not vertical or mode == "spacing" and not self.aligned.isChecked():
                    raise ValueError(text("Declare DTM or DSM and its vertical reference. For clearance, confirm matching references.",
                                          "Declare DTM o DSM y su referencia vertical. Para altura libre, confirme que las referencias coinciden.",
                                          "Declare DTM ou DSM e a referência vertical. Para altura livre, confirme referências coincidentes."))
            elif dem := d.project.mapLayer(d.dem.currentData() or ""):
                path, model, vertical, attribution = dem.source(), "DSM", "EGM2008", ATTRIBUTION
                if not reference and mode == "spacing":
                    raise ValueError(text("Declare the vertical reference of the sensor altitude.",
                                          "Declare la referencia vertical de la altitud del sensor.",
                                          "Declare a referência vertical da altitude do sensor."))
                if reference == "ellipsoidal" and d.manual.isChecked():
                    if not d.undulation.hasAcceptableInput():
                        raise ValueError(text("Enter a known geoid undulation.", "Indique una ondulación geoidal conocida.",
                                              "Informe uma ondulação geoidal conhecida."))
                    undulation, _ = d.undulation.locale().toDouble(d.undulation.text())
        if mode == "datum" and (path is None or fields["height"] is None):
            raise ValueError(text("Datum review needs an elevation model and barometric altitude.",
                                  "La revisión del datum requiere un modelo de elevación y altitud barométrica.",
                                  "A revisão do datum requer um modelo de elevação e altitude barométrica."))
        source = None if database else layer_heights(layer, crs, fields)
        options = dict(
            gradient=self.gradient.isChecked(),
            zone_breaks=[float(i) for i in self.zones.text().split()] if mode == "spacing" else (),
        )
        radius, candidate, store = self.search.value(), self.candidate.text().strip() or None, d.store
        if candidate and candidate.isdecimal():
            candidate = "EPSG:" + candidate
        sectors, stages, maximum = {}, [], None
        if mode == "directions":
            stages = [name.strip() for name in self.stages.text().split(",") if name.strip()]
            if not database or not stages or not self.sectors.text().strip() or azimuth is None:
                raise ValueError(text("Select a workspace database and specify channels, sectors and azimuth.",
                                      "Seleccione una base del trabajo e indique canales, sectores y azimut.",
                                      "Selecione um banco do trabalho e informe canais, setores e azimute."))
            for sector in self.sectors.text().split(";"):
                name, *bounds = sector.split(",")
                if len(bounds) != 4:
                    raise ValueError(text("Enter four bounds per sector.", "Indique cuatro límites por sector.",
                                          "Informe quatro limites por setor."))
                sectors[name.strip()] = tuple(map(float, bounds))
            maximum = float(self.max_gradient.text()) if self.max_gradient.text().strip() else None
            units = {row["name"]: row["unit"].strip().lower() for row in store.channels(database)}
            if any(units.get(name) != "nt" for name in stages):
                raise ValueError(text("Stage channels must declare nT units.", "Los canales deben declarar unidades nT.",
                                      "Os canais devem declarar unidades nT."))
        destination, add_map = d.destination, self.map.isChecked()

        def run(task):
            observations = source if source is not None else database_heights(
                store, database, crs_wkt, fields, canceled=task.isCanceled, limit=None, traverses_only=True,
            )
            xy, tracks = observations.xy, observations.tracks
            elevation = None
            if path:
                elevation = elevation_sampler(path, crs_wkt, xy, margin=radius if mode == "datum" else 0.)
            if mode == "datum":
                result = datum_advice(xy, tracks, observations.height, observations.altimeter, elevation,
                                      radius=radius, candidate_datum=candidate, crs=crs_wkt,
                                      azimuth=azimuth, canceled=task.isCanceled)
            elif mode == "spacing":
                heights = observations.height
                if elevation and attribution and reference:
                    heights, _ = egm2008_height(xy, heights, crs_wkt, reference, undulation)
                result = spacing_advice(xy, tracks, clearance=observations.altimeter if direct else None,
                                        altitude=heights, elevation=elevation(xy) if elevation else None,
                                        model_type=model, azimuth=azimuth, **options)
            else:
                arrays = read_channels(store, database, stages)
                arrays = {name: np.asarray(array, float)[observations.source_rows] for name, array in arrays.items()}
                result = flight_direction_advice(
                    xy, tracks, arrays, sectors, gradient_channel=arrays[stages[0]],
                    maximum_gradient=maximum, minimum_overlap=600, sample_step=25, azimuth=azimuth,
                )
            if path:
                result["elevation_model"] = dict(name=Path(path).name, model_type=model,
                                                 vertical_reference=vertical, attribution=attribution)
            return observations, result

        def finish(error, output=None):
            d.project.aboutToBeCleared.disconnect(task.cancel)
            d.setEnabled(True)
            if task.isCanceled():
                return
            if error is not None:
                d.message.setText(host_error(error))
                return
            observations, result = output
            report = self.summary(mode, result)
            self.results.setPlainText(report)
            if destination:
                try:
                    folder = Path(destination) / f"survey-advice-{uuid4().hex[:12]}"
                    folder.mkdir()
                    if mode == "spacing":
                        path = folder / "spacing.csv"
                        with path.open("x", encoding="utf-8", newline="") as stream:
                            writer = csv.writer(stream)
                            writer.writerow(("source_row", "x", "y", "spacing_m", "clearance_m", "ratio"))
                            for row, (x, y), *values in zip(observations.source_rows, observations.xy,
                                                           result.pop("spacing_m"), result.pop("clearance_m"),
                                                           result.pop("ratio")):
                                writer.writerow((row, x, y, *[item if np.isfinite(item) else "" for item in values]))
                        if add_map:
                            self.add_map(path, crs)
                    (folder / "report.txt").write_text(report, encoding="utf-8")
                    (folder / "report.json").write_text(json.dumps(_jsonable(result), indent=2), encoding="utf-8")
                    d.message.setText(str(folder))
                except (OSError, ValueError, RuntimeError) as failure:
                    d.message.setText(host_error(failure))

        d.message.clear()
        d.setEnabled(False)
        task = QgsTask.fromFunction(d.windowTitle(), run, on_finished=finish)
        d.project.aboutToBeCleared.connect(task.cancel)
        QgsApplication.taskManager().addTask(task)

    def add_map(self, path, crs):
        url = QUrl.fromLocalFile(str(path))
        query = QUrlQuery()
        for key, value in (("type", "csv"), ("xField", "x"), ("yField", "y"), ("crs", crs.authid() or crs.toWkt())):
            query.addQueryItem(key, value)
        url.setQuery(query)
        layer = QgsVectorLayer(url.toString(), text("Spacing / clearance", "Separación / altura libre",
                                                    "Espaçamento / altura livre"), "delimitedtext")
        if layer.isValid():
            ranges = []
            for low, high, label, color in (
                (0., 1., "≤ 1", "#abc7de"), (1., 2., "1–2", "#497ca7"),
                (2., np.finfo(float).max, "> 2", "#1a3864"),
            ):
                symbol = QgsMarkerSymbol.createSimple({"size": "1.4", "outline_style": "no"})
                symbol.setColor(QColor(color))
                ranges.append(QgsRendererRange(low, high, symbol, label))
            layer.setRenderer(QgsGraduatedSymbolRenderer("ratio", ranges))
            self.dialog.project.addMapLayer(layer)

    def summary(self, mode, result):
        lines = []
        if mode == "spacing":
            lines.append(text(
                "Reid (1980), table 2: up to 2 for total field and 1 for gradients. Reid uses height above magnetic sources; this ratio uses height above terrain.",
                "Reid (1980), tabla 2: hasta 2 para campo total y 1 para gradientes. Reid usa altura sobre las fuentes magnéticas; esta razón usa altura sobre el terreno.",
                "Reid (1980), tabela 2: até 2 para campo total e 1 para gradientes. Reid usa altura sobre as fontes magnéticas; esta razão usa altura sobre o terreno.",
            ))
            if result["missing"]:
                lines.append(text("Need ground clearance or aligned altitude and DEM, and overlapping traverses.",
                                  "Se requiere altura libre o altitud y DEM en la misma referencia, además de líneas solapadas.",
                                  "São necessários altura livre ou altitude e MDE na mesma referência, além de linhas sobrepostas."))
            if str(result["source"]).startswith("estimated"):
                lines.append(text("Estimated clearance from altitude minus elevation.",
                                  "Altura libre estimada por altitud menos elevación.",
                                  "Altura livre estimada por altitude menos elevação."))
            lines.append(text("Stations without a ratio: {count:,}", "Estaciones sin razón: {count:,}",
                              "Estações sem razão: {count:,}").format(count=result["unmeasured"]))
            for zone in result["zones"]:
                label = f"{zone['minimum_m']:g}–{zone['maximum_m']:g} m" if zone["maximum_m"] else f"≥{zone['minimum_m']:g} m"
                lines.append(text("{zone} · median {median:.2f} · P95 {p95:.2f} · {above}/{stations} above {limit:g}",
                                  "{zone} · mediana {median:.2f} · P95 {p95:.2f} · {above}/{stations} sobre {limit:g}",
                                  "{zone} · mediana {median:.2f} · P95 {p95:.2f} · {above}/{stations} acima de {limit:g}",
                                  ).format(zone=label, limit=result["limit"], **zone))
        elif mode == "datum":
            if result["status"] == "inconclusive":
                lines.append(text("Inconclusive. Check relief, DEM coverage and opposing tracks, or the uncertainty of the fit.",
                                  "No concluyente. Revise el relieve, la cobertura del DEM, los sentidos opuestos o la incertidumbre del ajuste.",
                                  "Inconclusivo. Verifique relevo, cobertura do MDE, sentidos opostos ou incerteza do ajuste."))
            if "shift_m" in result:
                shift, error = result["shift_m"], result["uncertainty_m"]
                lines.append(f"E {shift[0]:+.0f} ± {error[0]:.0f} m · N {shift[1]:+.0f} ± {error[1]:.0f} m")
                for fit in [result, *result["directions"]]:
                    sign = f"{fit['sign']:+d} · " if "sign" in fit else ""
                    lines.append(f"{sign}σ {fit['dispersion_before_m']:.1f} → {fit['dispersion_after_m']:.1f} m"
                                 + (f" · E {fit['shift_m'][0]:+.0f} m · N {fit['shift_m'][1]:+.0f} m" if sign else ""))
                for operation in result["operations"]:
                    if operation["compatible"]:
                        codes = ", ".join(f"EPSG:{code}" for code in operation["epsg"])
                        lines.append(f"{codes} · {operation['name']}")
                lines.append(text("Uncertainty is orientative and includes the spread between flight directions.",
                                  "La incertidumbre es orientativa e incluye la dispersión entre sentidos de vuelo.",
                                  "A incerteza é orientativa e inclui a dispersão entre sentidos de voo."))
        else:
            for sector, stages in result["sectors"].items():
                lines.append(sector)
                for name, stage in stages.items():
                    value = stage["difference_nT"]
                    measure = f"{value:+.2f} ± {stage['uncertainty_nT']:.2f} nT" if value is not None else text(
                        "Inconclusive: too few triplets in both directions",
                        "No concluyente: faltan tripletes en ambos sentidos",
                        "Inconclusivo: faltam trios nos dois sentidos",
                    )
                    lines.append(f"{name} · {measure} · n = {stage['lines']}/{stage['available_lines']}")
            lines.append(text("Orientative uncertainty · use on quiet sectors · n = lines used/available.",
                              "Incertidumbre orientativa · usar en sectores tranquilos · n = líneas usadas/disponibles.",
                              "Incerteza orientativa · usar em setores tranquilos · n = linhas usadas/disponíveis."))
        if model := result.get("elevation_model"):
            lines.append(f"{model['name']} · {model['model_type']} · {model['vertical_reference']}")
            if model["attribution"]:
                lines.extend((terrain_quality_note(), model["attribution"]))
        return "\n".join(lines)
