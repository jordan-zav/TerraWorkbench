"""Shared Processing algorithm foundations."""

from functools import wraps

from qgis.core import (
    QgsProcessingAlgorithm,
    QgsProcessingParameterDefinition,
    QgsProcessingException,
    QgsProcessingParameterBand,
    QgsProcessingParameterRasterDestination,
    QgsProcessingParameterRasterLayer,
)

from ..qgis_plugin.raster_io import read_raster
from ..ui.i18n import language, translate
from ..ui.filter_search import processing_reference, processing_tags
from ..ui.host_errors import host_error
from ..qgis_plugin.crs_utils import require_metre_projected_crs


class ProcessingAlgorithmBase(QgsProcessingAlgorithm):
    """Apply host-owned optional markers on every initialized algorithm copy."""

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)
        operation = cls.__dict__.get("processAlgorithm")
        if operation is not None:
            @wraps(operation)
            def localized(self, *args, **kwargs):
                try:
                    return operation(self, *args, **kwargs)
                except InterruptedError:
                    raise
                except Exception as error:
                    raise QgsProcessingException(host_error(error)) from error
            localized._tw_localized = True
            cls.processAlgorithm = localized

    def tags(self):
        return processing_tags("terraworkbench:" + self.name())

    def addParameter(self, parameter, createOutput=True):
        from ..ui.processing_labels import optional_description

        if parameter.flags() & QgsProcessingParameterDefinition.FlagOptional:
            parameter.setDescription(optional_description(parameter.description(), language()))
        return super().addParameter(parameter, createOutput)


class RasterAlgorithmBase(ProcessingAlgorithmBase):
    """Base class for one-band raster algorithms."""

    raster_group = ("gravity_magnetics", "Gravity and magnetics")

    INPUT = "INPUT"
    BAND = "BAND"
    OUTPUT = "OUTPUT"
    implementation_details = (
        ("Numerical implementation", "TerraWorkbench algorithms using NumPy"),
        ("Host and raster I/O", "QGIS Processing and GDAL"),
    )

    def add_raster_parameters(self):
        self.addParameter(
            QgsProcessingParameterRasterLayer(self.INPUT, self.tr("Input raster"))
        )
        self.addParameter(
            QgsProcessingParameterBand(
                self.BAND,
                self.tr("Input band"),
                parentLayerParameterName=self.INPUT,
                defaultValue=1,
            )
        )
        self.addParameter(
            QgsProcessingParameterRasterDestination(
                self.OUTPUT, self.tr("Output GeoTIFF")
            )
        )

    def input_grid(
        self, parameters, context, require_projected=False, require_metric=False
    ):
        layer = self.parameterAsRasterLayer(parameters, self.INPUT, context)
        if layer is None or not layer.isValid():
            raise QgsProcessingException("A valid input raster is required.")
        if require_projected and layer.crs().isGeographic():
            raise QgsProcessingException(
                "This transformation requires a projected CRS. Reproject the raster "
                "to a suitable metric CRS before processing."
            )
        if require_metric:
            try:
                require_metre_projected_crs(
                    layer.crs().toWkt(), "This physical transformation"
                )
            except ValueError as error:
                raise QgsProcessingException(str(error)) from error
        band = self.parameterAsInt(parameters, self.BAND, context)
        return read_raster(layer, band)

    def output_path(self, parameters, context):
        return self.parameterAsOutputLayer(parameters, self.OUTPUT, context)

    def group(self):
        return self.tr(self.raster_group[1])

    def groupId(self):
        return self.raster_group[0]

    def shortHelpString(self):
        details = self.technicalHelpString()
        reference = processing_reference().get("terraworkbench:" + self.name(), {})
        if not reference.get("filter_stack"):
            return details
        locale = language()
        row = reference[locale]
        labels = {
            "en": ("Input", "Output", "Caution"),
            "es": ("Entrada", "Salida", "Precaución"),
            "pt": ("Entrada", "Saída", "Atenção"),
        }[locale]
        fields = ("inputs", "outputs", "risk")
        sections = [row["description"]]
        sections.extend(f"{label}: {row[field]}" for label, field in zip(labels, fields))
        if details:
            sections.append(details)
        return "\n\n".join(sections)

    def technicalHelpString(self):
        return super().shortHelpString()

    def createInstance(self):
        return type(self)()

    def tr(self, text):
        return translate(text)
