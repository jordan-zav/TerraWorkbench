"""QGIS entry point for a sheet of the active survey layer."""

from itertools import count
from pathlib import Path
import re

from qgis.core import (
    QgsCoordinateTransform,
    QgsCsException,
    QgsProcessingContext,
    QgsProcessingException,
    QgsProcessingFeedback,
    QgsProject,
    QgsProviderRegistry,
    QgsRasterLayer,
    QgsUnitTypes,
    QgsVectorLayer,
    QgsWkbTypes,
)
from qgis.PyQt.QtCore import QUrl
from qgis.PyQt.QtGui import QDesktopServices
from qgis.PyQt.QtWidgets import (
    QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout, QLabel,
)

from ..algorithms.map_sheet import render_grid_sheet
from ..algorithms.survey_gridding import SurveyPointGriddingAlgorithm
from ..qgis_plugin.georamp import DISPLAY_UNITS_PROPERTY, apply_default_ramp, apply_inferred_ramp
from ..qgis_plugin.quick_plot_options import plot_route, preferred_field, suggested_cell_size
from ..qgis_plugin.raster_io import read_raster
from ..terraworkbench_core.survey_metadata_date import survey_metadata_date
from .i18n import text
from .numeric_widgets import CompactDoubleSpinBox


def workflow_title():
    return text("TerraWorkbench Workflow", "Flujo de trabajo TerraWorkbench", "Fluxo de trabalho TerraWorkbench")


def quick_plot_label():
    return text("Quick Plot", "Lámina rápida", "Prancha rápida")


def quick_plot_help():
    return text(
        "Export the active single-band raster or grid survey points or lines by minimum curvature, "
        "then open the PNG. Uses the output folder or the saved project's folder.",
        "Exporta un ráster de una banda o interpola puntos o líneas de levantamiento por mínima "
        "curvatura y abre el PNG. Usa la carpeta de salida o la carpeta del proyecto guardado.",
        "Exporta o raster ativo de uma banda ou interpola pontos ou linhas de levantamento por curvatura mínima "
        "multinível. O PNG abre no visualizador do sistema. A saída fica na pasta configurada ou na pasta do projeto salvo.",
    )


def _reserve_output(root, name):
    stem = re.sub(r'[^\w.-]+', '_', name).strip("._-")[:75] or "survey"
    for number in count(1):
        folder = root / (f"{stem}_quick_plot" + (f"_{number}" if number > 1 else ""))
        try:
            folder.mkdir()
        except FileExistsError:
            continue
        return folder / f"{stem}_quick_plot.png"


def _point_source(layer, kind, context, feedback):
    if kind == "point":
        names = {field.casefold(): field for field in layer.fields().names()}
        configured = str(layer.customProperty("TerraWorkbench/lineChannel", "")).casefold()
        line = next((names[key] for key in (configured, "line_id", "line", "flightline", "flight_line",
                                            "linha", "linea", "línea") if key in names), "")
        return layer, line
    from processing import run

    # Keep each input line's identity when QGIS creates the vertex features.
    line = "_tw_quick_plot_line"
    while layer.fields().indexFromName(line) != -1:
        line += "_"
    tagged = run("native:fieldcalculator", {
        "INPUT": layer, "FIELD_NAME": line, "FIELD_TYPE": 2, "FORMULA": "to_string($id)",
        "OUTPUT": "memory:",
    }, context=context, feedback=feedback)["OUTPUT"]
    points = run("native:extractvertices", {"INPUT": tagged, "OUTPUT": "memory:"},
                 context=context, feedback=feedback)["OUTPUT"]
    return points, line


class GridOptionsDialog(QDialog):
    def __init__(self, parent, fields, preferred, suggest, units):
        super().__init__(parent)
        self.setWindowTitle(quick_plot_label())
        self.setWindowIcon(parent.windowIcon())
        form = QFormLayout(self)
        self.field = QComboBox(self)
        self.field.addItems(fields)
        self.field.setCurrentText(preferred)
        self.cell = CompactDoubleSpinBox(self)
        self.cell.setDecimals(12)
        self.cell.setRange(0, 1e12)
        self.cell.setSuffix(f" {units}" if units else "")
        self.cell.setToolTip(text(
            "Output grid spacing in the units of the coordinate reference system.",
            "Separación de las celdas en las unidades del sistema de coordenadas.",
            "Espaçamento das células nas unidades do sistema de coordenadas.",
        ))
        self.status = QLabel(self)
        self.status.setWordWrap(True)
        form.addRow(text("Numeric field", "Campo numérico", "Campo numérico"), self.field)
        form.addRow(text("Cell size", "Tamaño de celda", "Tamanho da célula"), self.cell)
        form.addRow(self.status)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel, self)
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText(text("Cancel", "Cancelar", "Cancelar"))
        create = buttons.button(QDialogButtonBox.StandardButton.Ok)
        create.setText(text("Create sheet", "Crear lámina", "Criar prancha"))
        create.setDefault(True)
        form.addRow(buttons)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        def update_suggestion():
            try:
                self.cell.setValue(suggest(self.field.currentText()))
            except (ValueError, QgsProcessingException) as error:
                self.cell.setValue(0)
                self.status.setText(str(error))
            else:
                self.status.clear()

        def update_status(value):
            self.status.setVisible(value <= 0)
            create.setEnabled(value > 0)

        self.cell.valueChanged.connect(update_status)
        self.field.currentTextChanged.connect(update_suggestion)
        update_suggestion()
        update_status(self.cell.value())

    def accept(self):
        if self.cell.value() > 0:
            super().accept()


def _grid_options(dock, layer, kind, fields, context, feedback):
    source_crs = layer.crs()
    if not source_crs.isValid():
        raise QgsProcessingException(text(
            "Assign a verified CRS to the survey layer before gridding.",
            "La interpolación requiere un CRS verificable en la capa del levantamiento.",
            "A interpolação requer um SRC verificável na camada de levantamento."))
    algorithm = SurveyPointGriddingAlgorithm()
    source, line = _point_source(layer, kind, context, feedback)
    target_crs = algorithm._automatic_target_crs(source, source_crs, feedback)
    transform = (QgsCoordinateTransform(source_crs, target_crs, context.transformContext())
                 if source_crs != target_crs else None)

    def suggest(field):
        if line:
            # Rows with no line ID are still observations for point spacing and gridding.
            try:
                line_points, _, line_ids = algorithm.collect_observations(
                    source, field, line, transform, None, "", feedback,
                )
                return suggested_cell_size(line_points, line_ids)
            except QgsProcessingException:
                pass
        coordinates, _, _ = algorithm.collect_observations(source, field, "", transform, None, "", feedback)
        return suggested_cell_size(coordinates, None)

    dialog = GridOptionsDialog(dock, fields, preferred_field(fields, layer.name()), suggest,
                               QgsUnitTypes.toAbbreviatedString(target_crs.mapUnits()))
    if not dialog.exec():
        return None
    return {
        "INPUT": source, "VALUE_FIELD": dialog.field.currentText(), "TARGET_CRS": target_crs,
        "CELL_SIZE": dialog.cell.value(), "METHOD": 5,
    }


def _survey_day(layer, grid):
    keys = ("TW_SURVEY_DATE", "SURVEY_DATE", "ACQUISITION_DATE", "FLIGHT_DATE", "SURVEY_START")
    properties = {key: layer.customProperty(key, "") for key in keys}
    path = grid.source_path
    if isinstance(layer, QgsVectorLayer):
        original = QgsProviderRegistry.instance().decodeUri(layer.providerType(), layer.source()).get("path")
        if original and Path(original).is_file():
            path = original
    day = survey_metadata_date(path, grid.metadata, properties)
    return day.isoformat() if day else None


def run_quick_plot(dock):
    if dock.iface is None:
        return
    layer = dock.iface.activeLayer()
    messages = dock.iface.messageBar()
    fields = []
    kind = None
    if isinstance(layer, QgsRasterLayer) and layer.isValid():
        kind = "raster"
    elif isinstance(layer, QgsVectorLayer) and layer.isValid():
        kind = {QgsWkbTypes.GeometryType.PointGeometry: "point", QgsWkbTypes.GeometryType.LineGeometry: "line"}.get(layer.geometryType())
        fields = [field.name() for field in layer.fields() if field.isNumeric()]
    route = plot_route(kind, band_count=layer.bandCount() if kind == "raster" else 0, fields=fields)
    if route is None:
        messages.pushWarning(quick_plot_label(), text(
            "Activate a valid single-band raster or a survey point or line layer with a numeric field.",
            "Se requiere un ráster válido de una banda o una capa de puntos o líneas con un campo numérico.",
            "A camada ativa deve ser um raster válido de uma banda ou uma camada de pontos ou linhas com um campo numérico."))
        return
    project = QgsProject.instance()
    try:
        context = QgsProcessingContext()
        context.setProject(project)
        feedback = QgsProcessingFeedback()
        parameters = _grid_options(dock, layer, kind, fields, context, feedback) if route == "grid" else None
        if route == "grid" and parameters is None:
            return
        directory = dock.output_directory.text().strip() or (project.homePath() if project.fileName() else "")
        if not directory:
            directory = QFileDialog.getExistingDirectory(dock, text(
                "Choose an output folder", "Elegir carpeta de salida", "Escolha uma pasta de saída"))
            if not directory:
                return
        output = _reserve_output(Path(directory).expanduser(), layer.name())
        raster = layer
        preset, units = None, None
        if parameters is not None:
            from processing import run

            grid_path = output.with_suffix(".tif")
            result = run("terraworkbench:grid_survey_points", {**parameters, "OUTPUT": str(grid_path)},
                         context=context, feedback=feedback)
            raster = QgsRasterLayer(result["OUTPUT"], layer.name(), "gdal")
            if not raster.isValid():
                raise QgsProcessingException(text(
                    "Could not open the generated grid.", "No se pudo abrir la grilla generada.",
                    "Não foi possível abrir a grade gerada."))
            preset = apply_inferred_ramp(raster, layer.name())
            if preset is None:
                apply_default_ramp(raster)
            else:
                units = raster.customProperty(DISPLAY_UNITS_PROPERTY)
        grid = read_raster(raster, 1)
        render_grid_sheet(grid, output, crs=raster.crs(), source=layer.name(),
                          preset=preset or "auto", units=units,
                          survey_date=_survey_day(layer, grid), page_orientation="auto")
        if parameters is not None:
            project.addMapLayer(raster)
        if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(output.resolve()))):
            messages.pushWarning(quick_plot_label(), text(
                "Could not open the PNG. Saved to {path}", "El PNG se guardó en {path}. No fue posible abrirlo.",
                "O visualizador do sistema não conseguiu abrir o PNG salvo em {path}.").format(path=output))
        else:
            messages.pushSuccess(quick_plot_label(), str(output))
    except (ImportError, KeyError, OSError, RuntimeError, ValueError, QgsCsException, QgsProcessingException) as error:
        messages.pushWarning(quick_plot_label(), str(error))
