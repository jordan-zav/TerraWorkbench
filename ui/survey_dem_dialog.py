"""Configure survey terrain and Copernicus quality control in QGIS."""

import os

import numpy as np
from pathlib import Path
from shutil import which

from qgis.core import (
    Qgis, QgsApplication, QgsCoordinateTransform, QgsProject, QgsProviderRegistry, QgsRectangle,
    QgsTask, QgsVectorLayer, QgsWkbTypes,
)
from qgis.PyQt.QtCore import QProcess, QProcessEnvironment, Qt, QUrl, QUrlQuery
from qgis.PyQt.QtGui import QDoubleValidator
from qgis.PyQt.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout, QLabel, QLineEdit, QMessageBox, QPushButton,
)

from ..qgis_plugin.data_import import import_working_directory
from ..qgis_plugin.survey_dem import survey_dem_job
from ..qgis_plugin.survey_dem_source import database_heights, height_fields, layer_heights
from ..terraworkbench_core.survey_dem import GEOID_GRID, GeoidUnavailable, egm2008_operation
from ..terraworkbench_core.survey_map import survey_map_channels
from ..terraworkbench_core.survey_store import SurveyStore
from .host_errors import host_error
from .i18n import text
from .numeric_widgets import CompactDoubleSpinBox
from .scene_dem_dialog import dem_title, obtain_dem
from .scene_map_dialog import dem_layers, transformed_extent
from .survey_dem_report import SurveyDemReport, product_names, report_text, result_layers
from .grid_check_panel import options as grid_check_options
from .survey_advice_panel import MODES, SurveyAdvicePanel
from .terrain_quality import terrain_quality_note


def survey_dem_title():
    return text("Survey DEM and Copernicus check…", "DEM del levantamiento y control Copernicus…",
                "MDE do levantamento e controle Copernicus…")


class SurveyDemDialog(QDialog):
    metric_unit = Qgis.DistanceUnit.Meters

    def __init__(self, iface, scene=None, survey=None):
        super().__init__(scene or iface.mainWindow())
        self.iface, self.scene = iface, scene
        self.project = QgsProject.instance()
        self.store, database = survey or (None, None)
        self.destination = import_working_directory(self.project)
        self.process = None
        self.grid_available = None
        self.setWindowTitle(survey_dem_title())
        self.resize(600, 540)
        self.form = QFormLayout(self)
        self.source = self.combo(text("Point or line layer", "Capa de puntos o líneas", "Camada de pontos ou linhas"))
        for layer in self.project.mapLayers().values():
            if (isinstance(layer, QgsVectorLayer) and not layer.customProperty("TerraWorkbench/scenePart")
                    and layer.geometryType() in (QgsWkbTypes.GeometryType.PointGeometry, QgsWkbTypes.GeometryType.LineGeometry)):
                self.source.addItem(layer.name(), layer.id())
        active = iface.activeLayer()
        if active and (index := self.source.findData(active.id())) >= 0:
            self.source.setCurrentIndex(index)
        self.open_database = self.button(text("Open survey database…", "Abrir base de levantamientos…", "Abrir banco de levantamentos…"),
                    self.choose_store)
        self.database = self.combo(text("Survey database", "Base de levantamientos", "Banco de levantamentos"))
        self.mode = self.combo(text("Quality check or elevation source", "Control de calidad o fuente de elevación", "Controle de qualidade ou fonte de elevação"), (
            (text("Sensor height − radar/laser", "Altura del sensor − radar/láser", "Altura do sensor − radar/laser"), "radar"),
            (text("Contractor DTM channel", "Canal DTM del contratista", "Canal DTM do contratante"), "dtm"),
            (text("Ground station elevation", "Cota de estación terrestre", "Cota da estação terrestre"), "station"),
            (text("Sensor only: clearance", "Solo sensor: altura libre", "Somente sensor: altura livre"), "clearance"),
            (text("Spacing / ground clearance", "Separación / altura sobre el terreno", "Espaçamento / altura sobre o terreno"), "spacing"),
            (text("Horizontal datum review", "Revisión del datum horizontal", "Revisão do datum horizontal"), "datum"),
            (text("Opposite flight directions by sector", "Sentidos de vuelo opuestos por sector",
                  "Sentidos de voo opostos por setor"), "directions"),
            *grid_check_options(),
        ))
        self.height = self.combo(text("Height channel (m)", "Canal de altura (m)", "Canal de altura (m)"))
        self.altimeter = self.combo(text("Radar or laser range (m)", "Distancia radar o láser (m)", "Distância radar ou laser (m)"))
        self.line = self.combo(text("Line ID", "ID de línea", "ID da linha"))
        self.order = self.combo(text("Station order", "Orden de estaciones", "Ordem das estações"))
        self.reference = self.combo(text("Vertical reference of height", "Referencia vertical de la altura",
                                         "Referência vertical da altura"), (
            (text("Select the declared reference", "Seleccione la referencia declarada", "Selecione a referência declarada"), None),
            ("EGM2008", "egm2008"),
            (text("WGS 84 ellipsoid", "Elipsoide WGS 84", "Elipsoide WGS 84"), "ellipsoidal"),
        ))
        self.manual = QCheckBox(text("Use a known constant geoid undulation",
                                    "Usar una ondulación constante conocida", "Usar uma ondulação constante conhecida"))
        self.form.addRow(self.manual)
        self.undulation = QLineEdit()
        validator = QDoubleValidator(-200., 200., 6, self.undulation)
        validator.setLocale(self.undulation.locale())
        validator.setNotation(QDoubleValidator.Notation.StandardNotation)
        self.undulation.setValidator(validator)
        self.form.addRow(text("Geoid N = h − H (m)", "Geoide N = h − H (m)", "Geoide N = h − H (m)"), self.undulation)
        self.geoid_status = QLabel()
        self.geoid_status.setWordWrap(True)
        self.form.addRow(self.geoid_status)
        self.geoid = self.button("", self.download_geoid)
        self.dem = self.combo("Copernicus GLO-30 · EGM2008")
        self.dem_button = self.button(dem_title(), self.get_dem)
        self.terrain_note = QLabel(terrain_quality_note())
        self.terrain_note.setWordWrap(True)
        self.form.addRow(self.terrain_note)
        self.cell = self.number(text("Grid cell size (m)", "Tamaño de celda (m)", "Tamanho da célula (m)"), .1, 100000., 30.)
        self.radius = self.number(text("Distance mask (m)", "Máscara de distancia (m)", "Máscara de distância (m)"),
                                  .1, 100000., 120.)
        self.spike = self.number(text("Minimum spike residual (m, 0 disables)", "Residuo mínimo de pico (m, 0 desactiva)",
                                      "Resíduo mínimo de pico (m, 0 desativa)"), 0., 10000., 12.)
        self.threshold = self.number(text("Clearance warning (m)", "Aviso de altura libre (m)", "Aviso de altura livre (m)"),
                                     0., 10000., 50.)
        self.fusion = QCheckBox(text("Blend terrain if residuals pass", "Fusionar terreno si los residuos pasan el control",
                                    "Combinar terreno se os resíduos passarem no controle"))
        self.form.addRow(self.fusion)
        self.tolerance = self.number(text("Fusion tolerance (m)", "Tolerancia de fusión (m)", "Tolerância de combinação (m)"),
                                     .1, 1000., 10.)
        self.advice = SurveyAdvicePanel(self)
        self.folder = self.button("", self.choose_folder)
        self.folder_label()
        self.message = QLabel()
        self.message.setWordWrap(True)
        self.form.addRow(self.message)
        buttons = self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.run_button = buttons.button(QDialogButtonBox.StandardButton.Ok)
        self.run_button.setText(text("Run", "Ejecutar", "Executar"))
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText(text("Cancel", "Cancelar", "Cancelar"))
        buttons.accepted.connect(self.submit)
        buttons.rejected.connect(self.reject)
        self.form.addRow(buttons)
        self.source.currentIndexChanged.connect(self.source_changed)
        self.database.currentIndexChanged.connect(self.source_changed)
        self.mode.currentIndexChanged.connect(self.mode_changed)
        for signal in (self.reference.currentIndexChanged, self.manual.toggled, self.fusion.toggled):
            signal.connect(self.update_controls)
        self.load_databases(database)
        self.refresh_dem()
        self.source_changed()

    def combo(self, label, items=()):
        combo = QComboBox()
        for title, value in items:
            combo.addItem(title, value)
        self.form.addRow(label, combo)
        return combo

    def number(self, label, low, high, value):
        control = CompactDoubleSpinBox()
        control.setDecimals(3)
        control.setRange(low, high)
        control.setValue(value)
        self.form.addRow(label, control)
        return control

    def button(self, title, callback):
        button = QPushButton(title)
        button.clicked.connect(callback)
        self.form.addRow(button)
        return button

    def load_databases(self, selected=None):
        self.database.blockSignals(True)
        self.database.clear()
        self.database.addItem(text("Use a project layer", "Usar una capa del proyecto", "Usar uma camada do projeto"), None)
        if self.store:
            for row in self.store.databases():
                self.database.addItem(row["name"], row["id"])
        self.database.setCurrentIndex(max(0, self.database.findData(selected)))
        self.database.blockSignals(False)

    def choose_store(self):
        folder = QFileDialog.getExistingDirectory(self, survey_dem_title())
        if folder:
            try:
                self.store = SurveyStore(folder)
                self.load_databases()
                self.database.setCurrentIndex(min(1, self.database.count()-1))
            except (OSError, ValueError, RuntimeError) as error:
                self.message.setText(host_error(error))

    def folder_label(self):
        self.folder.setText(text("Output directory…", "Carpeta de resultados…", "Pasta de resultados…"))
        self.folder.setToolTip(str(self.destination) if self.destination else "")

    def choose_folder(self):
        folder = QFileDialog.getExistingDirectory(self, self.folder.text(), str(self.destination or ""))
        if folder:
            self.destination = Path(folder)
            self.folder_label()

    def layer(self):
        return self.project.mapLayer(self.source.currentData() or "")

    def source_changed(self):
        database = self.database.currentData()
        layer = self.layer()
        self.source.setEnabled(not database)
        self.reference.setCurrentIndex(0)
        if database:
            rows = self.store.channels(database)
            names = [row["name"] for row in rows]
            numbers = [row["name"] for row in rows if row["data_type"].startswith(("float", "double", "int", "uint"))
                       and row["unit"].strip().casefold() in {"", "m", "metre", "meter", "metres", "meters", "metro", "metros"}]
            geometry, metadata = survey_map_channels(self.store, database)
            reference = metadata.get("vertical_datum")
            has_z = False
        else:
            names = layer.fields().names() if layer else []
            numbers = [field.name() for field in layer.fields() if field.isNumeric()] if layer else []
            geometry = None
            reference = layer.customProperty("TerraWorkbench/verticalDatum") if layer else None
            has_z = bool(layer and QgsWkbTypes.hasZ(layer.wkbType()))
        self.suggestions = height_fields(numbers)
        ids = height_fields(names)
        self._fields(self.height, numbers, None, geometry_z=has_z)
        self._fields(self.altimeter, numbers, self.suggestions["altimeter"])
        self._fields(self.line, names, geometry.line if geometry else ids["line"])
        self._fields(self.order, names, (geometry.fiducial or geometry.time) if geometry else ids["order"])
        if str(reference).casefold() == "egm2008":
            self.reference.setCurrentIndex(self.reference.findData("egm2008"))
        suggested = ("radar" if self.suggestions["sensor"] and self.suggestions["altimeter"] else
                     "dtm" if self.suggestions["dtm"] else "clearance" if self.suggestions["sensor"] else "station")
        if not (self.mode.currentData() or '').startswith('grid-'):
            self.mode.setCurrentIndex(self.mode.findData(suggested))
        self.mode_changed()

    def _fields(self, combo, names, selected, *, geometry_z=False):
        combo.clear()
        combo.addItem(text("Select a field", "Seleccione un campo", "Selecione um campo"), None)
        if geometry_z:
            combo.addItem(text("Geometry Z", "Z de la geometría", "Z da geometria"), "")
        for name in names:
            combo.addItem(name, name)
        combo.setCurrentIndex(max(0, combo.findData(selected)))

    def mode_changed(self):
        mode = self.mode.currentData()
        role = "sensor" if mode in {"radar", "clearance", "spacing"} else mode
        self.height.setCurrentIndex(max(0, self.height.findData(self.suggestions.get(role))))
        self.update_controls()

    def update_controls(self):
        mode = self.mode.currentData()
        ellipsoidal = self.reference.currentData() == "ellipsoidal"
        self.manual.setEnabled(ellipsoidal)
        self.undulation.setEnabled(ellipsoidal and self.manual.isChecked())
        automatic = ellipsoidal and not self.manual.isChecked()
        if automatic and self.grid_available is None:
            try:
                self.grid_available = egm2008_operation() is not None
            except ImportError:
                self.grid_available = False
        self.geoid_status.setVisible(automatic)
        self.geoid_status.setText(
            text("Local EGM2008 grid detected.", "Grilla EGM2008 local detectada.", "Grade EGM2008 local detectada.")
            if self.grid_available else
            text("EGM2008 grid missing locally. Offline, enter a known constant undulation.",
                 "Falta la grilla EGM2008 local. Sin conexión, introduzca una ondulación constante conocida.",
                 "Falta a grade EGM2008 local. Sem conexão, informe uma ondulação constante conhecida."))
        self.geoid.setVisible(automatic and not self.grid_available or self.process is not None)
        self.geoid.setText(
            text("Cancel download", "Cancelar descarga", "Cancelar download") if self.process is not None else
            text("Download EGM2008 grid (80.6 MB)…", "Descargar grilla EGM2008 (80,6 MB)…",
                 "Baixar grade EGM2008 (80,6 MB)…"))
        self.altimeter.setEnabled(mode == "radar")
        self.line.setEnabled(mode != "station")
        self.order.setEnabled(mode != "station")
        for widget in (self.cell, self.radius, self.spike, self.fusion):
            widget.setEnabled(mode != "clearance")
        self.tolerance.setEnabled(mode != "clearance" and self.fusion.isChecked())
        self.threshold.setEnabled(mode == "clearance")
        self.advice.refresh()

    def refresh_dem(self, *_):
        self.dem.clear()
        self.dem.addItem(text("Continue without a DEM", "Continuar sin DEM", "Continuar sem MDE"), None)
        for layer in dem_layers():
            if (layer.customProperty("TerraWorkbench/verticalDatum") == "EGM2008"
                    and not layer.customProperty("TerraWorkbench/surveyDemProduct")):
                self.dem.addItem(layer.name(), layer.id())
        if self.dem.count() > 1:
            self.dem.setCurrentIndex(self.dem.count()-1)

    def get_dem(self):
        layer = self.layer() if not self.database.currentData() else None
        crs = self.target_crs()
        extent = transformed_extent(layer.extent(), layer.crs(), crs) if layer and crs.isValid() else None
        if database := self.database.currentData():
            try:
                fields = dict(height=None, altimeter=None, line=None, order=None)
                survey = database_heights(self.store, database, crs.toWkt(), fields, connect=False, limit=None)
                extent = QgsRectangle(*np.min(survey.xy, axis=0), *np.max(survey.xy, axis=0))
            except (RuntimeError, ValueError, OSError) as error:
                self.message.setText(host_error(error))
                return
        if extent is None and self.mode.currentData() in MODES:
            self.message.setText(text("Select a survey to determine its extent.",
                                      "Seleccione un levantamiento para determinar su extensión.",
                                      "Selecione um levantamento para determinar sua extensão."))
            return
        margin = self.advice.search.value() if self.mode.currentData() == "datum" else max(30., self.cell.value())
        obtain_dem(self, self.scene, crs, extent, finished=self.refresh_dem, margin=margin)

    def target_crs(self):
        crs = self.scene.canvas.mapSettings().crs() if self.scene and self.scene.entries else self.project.crs()
        return crs.horizontalCrs() if hasattr(crs, "horizontalCrs") else crs

    def download_geoid(self):
        if self.process is not None:
            self.process.kill()
            return
        box = QMessageBox(QMessageBox.Icon.Question, "EGM2008",
                          text("Download the NGA grid (80.6 MB) from PROJ to the PROJ user directory?",
                               "¿Descargar la grilla de NGA (80,6 MB) desde PROJ al directorio de usuario de PROJ?",
                               "Baixar a grade da NGA (80,6 MB) do PROJ para o diretório de usuário do PROJ?"),
                          parent=self)
        box.addButton(text("Cancel", "Cancelar", "Cancelar"), QMessageBox.ButtonRole.RejectRole)
        download = box.addButton(text("Download", "Descargar", "Baixar"), QMessageBox.ButtonRole.AcceptRole)
        box.exec()
        if box.clickedButton() != download:
            return
        try:
            from pyproj import datadir

            cache = Path(datadir.get_user_data_dir(create=True))
        except (ImportError, OSError) as error:
            self.message.setText(host_error(error))
            return
        folder = Path(QgsApplication.applicationDirPath())
        executable = which("projsync") or next(
            (str(path) for path in (folder / "projsync.exe", folder.parent / "bin" / "projsync.exe")
             if path.is_file()), "projsync")
        self.process = QProcess(self)
        process = self.process
        environment = QProcessEnvironment.systemEnvironment()
        if os.name == "nt" and not environment.contains("PROJ_NATIVE_CA"):
            environment.insert("PROJ_NATIVE_CA", "ON")
        process.setProcessEnvironment(environment)
        self.update_controls()

        def finished(success):
            if self.process is not process:
                return
            if success and (cache / GEOID_GRID).is_file():
                datadir.append_data_dir(str(cache))
                self.grid_available = egm2008_operation() is not None
                self.message.clear()
            else:
                self.message.setText(text("Download interrupted. Enter a known geoid undulation or retry.",
                                          "Descarga interrumpida. Introduzca una ondulación conocida o reintente.",
                                          "Download interrompido. Informe uma ondulação conhecida ou tente novamente."))
            self.process = None
            process.deleteLater()
            self.update_controls()

        process.finished.connect(lambda code, _: finished(code == 0))
        process.errorOccurred.connect(lambda _: finished(False))
        self.message.setText(text("Downloading the EGM2008 grid…", "Descargando la grilla EGM2008…", "Baixando a grade EGM2008…"))
        process.start(executable, ["--file", GEOID_GRID, "--target-dir", str(cache)])

    def reject(self):
        grid = self.advice.grid_checks
        if grid.task is not None:
            grid.task.cancel()
            return
        for proposal in (grid.proposal_task, grid.line_check.proposal_task):
            if proposal is not None:
                proposal.cancel()
        if self.process is not None:
            self.process.kill()
        super().reject()

    def submit(self):
        mode, reference = self.mode.currentData(), self.reference.currentData()
        if mode in MODES:
            try:
                self.advice.run()
            except (ValueError, RuntimeError, OSError) as error:
                self.message.setText(host_error(error))
            return
        fields = dict(height=self.height.currentData(), altimeter=self.altimeter.currentData() if mode == "radar" else None,
                      line=self.line.currentData() if mode != "station" else None,
                      order=self.order.currentData() if mode != "station" else None)
        dem = self.project.mapLayer(self.dem.currentData() or "")
        layer, database = self.layer(), self.database.currentData()
        crs = self.target_crs()
        if (not (layer or database) or fields["height"] is None or mode == "radar" and not fields["altimeter"]
                or not reference or dem is None or not self.destination):
            self.message.setText(text("Select a survey, height channels, vertical reference, Copernicus DEM and output directory.",
                                      "Seleccione levantamiento, canales de altura, referencia vertical, DEM Copernicus y carpeta de resultados.",
                                      "Selecione levantamento, canais de altura, referência vertical, MDE Copernicus e pasta de resultados."))
            return
        if not crs.isValid() or crs.isGeographic() or crs.mapUnits() != Qgis.DistanceUnit.Meters:
            self.message.setText(text("Choose a projected CRS in metres.", "Seleccione un CRS proyectado en metros.",
                                      "Selecione um SRC projetado em metros."))
            return
        if self.reference.currentData() == "ellipsoidal" and self.process is not None:
            return
        if self.scene and (self.scene.import_task is not None or self.scene.closing):
            return
        undulation = None
        if reference == "ellipsoidal" and self.manual.isChecked():
            if not self.undulation.hasAcceptableInput():
                self.message.setText(text("Enter the known geoid undulation in metres.",
                                          "Introduzca la ondulación geoidal conocida en metros.",
                                          "Informe a ondulação geoidal conhecida em metros."))
                self.undulation.setFocus()
                return
            undulation, _ = self.undulation.locale().toDouble(self.undulation.text())
        try:
            source = (self.store, database, fields) if database else layer_heights(layer, crs, fields, connect=mode != "station")
            path = QgsProviderRegistry.instance().decodeUri(dem.providerType(), dem.source()).get("path")
            if not path:
                raise ValueError(dem.name())
        except (OSError, ValueError, RuntimeError) as error:
            self.message.setText(host_error(error))
            return
        options = dict(mode=mode, reference=reference, undulation=undulation, cell=self.cell.value(),
                       radius=self.radius.value(), spike=self.spike.value(), threshold=self.threshold.value(),
                       fusion=self.fusion.isChecked(), fusion_tolerance=self.tolerance.value(), add_flight=True,
                       clearance_title=text("Flight clearance", "Altura libre de vuelo", "Altura livre de voo"),
                       terrain_title=product_names()["survey_terrain"])
        owner = self.scene.frame_owner if self.scene and self.scene.entries else None
        asset = getattr(owner, "asset", {})
        vertical = asset.get("vertical", "unknown")
        datum = asset.get("vertical_datum") or getattr(owner, "record", {}).get("terrain_vertical_datum")
        scene = dict(crs=crs.toWkt(), ve=owner.record["exaggeration"] if owner else 1.,
                     pivot=owner.record["pivot"] if owner else 0., vertical=vertical,
                     vertical_datum=datum, attach=owner is not None)
        self._start(source, path, scene, options, crs)

    def _start(self, source, path, scene, options, crs):
        def run(task):
            return survey_dem_job(source, path, self.destination, scene, options, cancel=task.isCanceled)

        def finished(error, result=None):
            self.project.aboutToBeCleared.disconnect(task.cancel)
            if self.scene and self.scene.alive:
                self.scene.import_task = None
            if task.isCanceled():
                return
            if error is not None:
                self.setEnabled(True)
                self.message.setText(text("EGM2008 grid missing. Download it or enter a known geoid undulation.",
                                          "Falta la grilla EGM2008. Descárguela o introduzca una ondulación conocida.",
                                          "Falta a grade EGM2008. Baixe-a ou informe uma ondulação conhecida.")
                                     if isinstance(error, GeoidUnavailable) else host_error(error))
                return
            self.setEnabled(True)
            self.accept()
            self.publish(result, options, crs)

        self.setEnabled(False)
        task = QgsTask.fromFunction(survey_dem_title(), run, on_finished=finished)
        self.project.aboutToBeCleared.connect(task.cancel)
        if self.scene:
            self.scene.import_task = task
        QgsApplication.taskManager().addTask(task)

    def publish(self, result, options, crs):
        from .integrated_scene import IntegratedScene

        try:
            report = report_text(result)
            (result["directory"] / "report.txt").write_text(report, encoding="utf-8")
            layers = result_layers(result)
            if result.get("rows"):
                url = QUrl.fromLocalFile(str(result["rows"]))
                query = QUrlQuery()
                for key, value in (("type", "csv"), ("xField", "x"), ("yField", "y"), ("crs", crs.authid() or crs.toWkt())):
                    query.addQueryItem(key, value)
                url.setQuery(query)
                layer = QgsVectorLayer(url.toString(), options["clearance_title"], "delimitedtext")
                if layer.isValid():
                    self.project.addMapLayer(layer)
            if packed := result.get("flight") or result.get("surface_asset"):
                scene = IntegratedScene.current(self.iface)
                owner = scene.frame_owner if scene and scene.entries else None
                asset = getattr(owner, "asset", {})
                datum = asset.get("vertical_datum") or getattr(owner, "record", {}).get("terrain_vertical_datum")
                if owner and datum not in {"EGM2008", "WGS 84 ellipsoid"} and asset.get("vertical") != "ellipsoidal":
                    self.iface.messageBar().pushWarning("TerraWorkbench", text(
                        "Declare the scene's vertical datum before adding the result to it.",
                        "Declare el datum vertical de la escena antes de agregarle el resultado.",
                        "Declare o datum vertical da cena antes de adicionar o resultado."))
                else:
                    IntegratedScene.add_asset(self.iface, packed)
            if layers:
                layer = next((item for item in layers if item.customProperty("TerraWorkbench/surveyDemProduct") == "difference"), layers[0])
                canvas = self.iface.mapCanvas()
                transform = QgsCoordinateTransform(layer.crs(), canvas.mapSettings().destinationCrs(), self.project)
                canvas.setExtent(transform.transformBoundingBox(layer.extent()))
                self.iface.setActiveLayer(layer)
                canvas.refresh()
            if any(line["below"] for line in result.get("lines", ())):
                self.iface.messageBar().pushWarning("TerraWorkbench", text("Flight stations below the clearance threshold.",
                    "Hay estaciones de vuelo bajo el umbral de altura libre.", "Há estações de voo abaixo do limite de altura livre."))
            dialog = SurveyDemReport(self.iface.mainWindow(), report, result["directory"])
            dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
            dialog.open()
        except (OSError, RuntimeError, ValueError) as error:
            self.iface.messageBar().pushWarning("TerraWorkbench", host_error(error))


def open_survey_dem(iface, scene=None, survey=None, *, initial_mode=None):
    dialog = SurveyDemDialog(iface, scene, survey)
    if initial_mode is not None:
        dialog.mode.setCurrentIndex(dialog.mode.findData(initial_mode))
    dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
    dialog.open()
