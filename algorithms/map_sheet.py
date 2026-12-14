"""Export a raster sheet through the core map renderers."""

import math
from pathlib import Path

import numpy as np
from qgis.core import (
    QgsCoordinateReferenceSystem,
    QgsProcessingException,
    QgsProcessingParameterBand,
    QgsProcessingParameterEnum,
    QgsProcessingParameterFileDestination,
    QgsProcessingParameterRasterLayer,
    QgsProcessingParameterString,
    QgsVariantUtils,
)

from .base import ProcessingAlgorithmBase
from ..qgis_plugin.raster_io import nodata_mask, read_raster
from ..terraworkbench_core import rendering
from ..terraworkbench_core.survey_metadata_date import parse_survey_date, survey_metadata_date
from ..ui.i18n import language, text
from ..ui.sheet_north import north_parameters, sheet_presentation_parameters


PAGE_ORIENTATIONS = ("auto", "landscape", "portrait")


def render_grid_sheet(grid, output, *, crs, source, preset="auto", units=None,
                      render=rendering.render_map, **options):
    """Render a regular raster using the common sheet conventions."""
    x0, dx, rx, y0, ry, dy = grid.geotransform
    if rx or ry or not (dx and dy):
        raise QgsProcessingException(text(
            "Use a regular raster with no rotation.", "Se requiere un ráster regular con cuadrícula sin rotación.",
            "A prancha requer um raster regular, sem rotação."))
    rows, columns = grid.values.shape
    x = x0 + (np.arange(columns) + 0.5) * dx
    y = y0 + (np.arange(rows) + 0.5) * dy
    crs_label = (crs.authid() or crs.toWkt()) if crs and crs.isValid() else None
    return render(
        np.where(nodata_mask(grid), np.nan, grid.values), x, y, output,
        crs=crs_label, language=language(), units=(grid.unit or None) if units is None else units,
        preset=preset, source=source, **options,
    )


class ExportMapSheetAlgorithm(ProcessingAlgorithmBase):
    def createInstance(self):
        return type(self)()

    def name(self):
        return "export_map_sheet"

    def displayName(self):
        return text("Export geophysical map sheet", "Exportar lámina geofísica",
                    "Exportar prancha geofísica")

    def group(self):
        return text("Campaign layouts", "Diseños de campaña", "Layouts de campanha")

    def groupId(self):
        return "campaign_layouts"

    def shortHelpString(self):
        return "\n".join([
            text("Exports the selected grid band with product styling inferred from the source name. "
                 "The sheet uses the TerraWorkbench language. The map keeps the input grid proportions.",
                 "Exporta la banda seleccionada con el estilo inferido del nombre del ráster. La lámina usa el "
                 "idioma de TerraWorkbench. El mapa conserva las proporciones de la cuadrícula.",
                 "Exporta a banda selecionada com o estilo de produto inferido do nome da origem. "
                 "A prancha usa o idioma do TerraWorkbench. O mapa preserva as proporções da grade de entrada."),
            self.date_help(),
            text("A verified projected CRS is required for convergence and magnetic north.",
                 "La convergencia y el norte magnético requieren un CRS proyectado verificable.",
                 "A convergência e o norte magnético exigem um SRC projetado verificável."),
            *(f"{label}. {help_text}" for _, label, help_text in north_parameters()),
            *(f"{label}. {help_text}" for key, label, help_text in sheet_presentation_parameters()
              if key == "page_orientation"),
        ])

    @staticmethod
    def date_help():
        return text(
            "The default 'auto' uses a documented acquisition or survey start date. Clear it to omit the date.",
            "El valor inicial 'auto' usa una fecha documentada de adquisición o inicio del levantamiento. Si se deja en blanco, se omite la fecha.",
            "O valor padrão 'auto' usa a data documentada de aquisição ou de início do levantamento. "
            "O campo vazio omite a data da prancha.",
        )

    def initAlgorithm(self, config=None):
        self.addParameter(QgsProcessingParameterRasterLayer(
            "INPUT", text("Input raster", "Ráster de entrada", "Raster de entrada")))
        self.addParameter(QgsProcessingParameterBand(
            "BAND", text("Input band", "Banda de entrada", "Banda de entrada"),
            parentLayerParameterName="INPUT", defaultValue=1))
        self.addParameter(QgsProcessingParameterString(
            "TITLE", text("Custom title", "Título personalizado", "Título personalizado"), optional=True))
        parameter = QgsProcessingParameterEnum(
            "PAGE_ORIENTATION", text("Page orientation", "Orientación de página", "Orientação da página"),
            options=[text("Automatic", "Automática", "Automática"),
                     text("Landscape", "Apaisada", "Paisagem"),
                     text("Portrait", "Vertical", "Retrato")], defaultValue=0)
        self.addParameter(parameter)
        for key, label, help_text in north_parameters():
            is_date = key == "survey_date"
            parameter = QgsProcessingParameterString(
                key.upper(), label, defaultValue="auto" if is_date else None, optional=True)
            parameter.setHelp(f"{help_text} {self.date_help()}" if is_date else help_text)
            self.addParameter(parameter)
        self.addParameter(QgsProcessingParameterFileDestination(
            "OUTPUT", text("Map sheet", "Lámina", "Prancha"),
            fileFilter="PNG (*.png);;PDF (*.pdf);;SVG (*.svg)"))

    def _north_options(self, parameters, context, grid, feedback):
        options = {}
        for key, label, _ in north_parameters():
            name = key.upper()
            raw = parameters.get(name)
            value = ("" if name in parameters and (QgsVariantUtils.isNull(raw) or raw == "")
                     else self.parameterAsString(parameters, name, context).strip())
            if not value:
                options[key] = None
                continue
            if key == "survey_date":
                automatic = value.casefold() == "auto"
                day = (survey_metadata_date(grid.source_path, grid.metadata) if automatic
                       else parse_survey_date(value))
                if day is None and not automatic:
                    raise QgsProcessingException(text(
                        "Enter a complete survey date.", "Se requiere una fecha de levantamiento completa.",
                        "É necessária uma data de levantamento completa."))
                options[key] = day.isoformat() if day else None
                if automatic and day:
                    feedback.pushInfo(f"{label} ({text('metadata', 'metadatos', 'metadados')}): {day}")
            else:
                try:
                    angle = float(value.replace(",", "."))
                    if not math.isfinite(angle):
                        raise ValueError
                except ValueError as error:
                    raise QgsProcessingException(text(
                        "Enter a finite number for {label}.", "El parámetro {label} requiere un número finito.",
                        "Informe um número finito para {label}.").format(label=label)) from error
                options[key] = angle
        return options

    def render(self, *args, **options):
        return rendering.render_map(*args, **options)

    def processAlgorithm(self, parameters, context, feedback):
        layer = self.parameterAsRasterLayer(parameters, "INPUT", context)
        if layer is None:
            raise QgsProcessingException(self.invalidRasterError(parameters, "INPUT"))
        grid = read_raster(layer, self.parameterAsInt(parameters, "BAND", context))
        output = self.parameterAsFileOutput(parameters, "OUTPUT", context)
        crs = QgsCoordinateReferenceSystem.fromWkt(grid.projection) if grid.projection else None
        render_grid_sheet(
            grid, output, crs=crs, source=Path(grid.source_path).name, render=self.render,
            title=self.parameterAsString(parameters, "TITLE", context).strip() or None,
            page_orientation=PAGE_ORIENTATIONS[self.parameterAsEnum(parameters, "PAGE_ORIENTATION", context)],
            **self._north_options(parameters, context, grid, feedback),
        )
        return {"OUTPUT": output}


class ExportMagnetogramAlgorithm(ExportMapSheetAlgorithm):
    def name(self):
        return "export_magnetogram"

    def displayName(self):
        return text("Export magnetogram", "Exportar magnetograma", "Exportar magnetograma")

    def render(self, *args, **options):
        return rendering.render_magnetogram(*args, **options)
