"""Shared Processing algorithm foundations."""

from functools import wraps
from pathlib import Path

from qgis.core import (
    Qgis,
    QgsProcessing,
    QgsProcessingAlgorithm,
    QgsProcessingOutputLayerDefinition,
    QgsProcessingUtils,
    QgsVariantUtils,
    QgsProcessingParameterDefinition,
    QgsProcessingException,
    QgsProcessingParameterBand,
    QgsProcessingParameterRasterDestination,
    QgsProcessingParameterRasterLayer,
)

from ..qgis_plugin.raster_io import read_raster
from ..qgis_plugin.processing_history import model_history, processing_run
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
            def localized(self, parameters, context, feedback):
                try:
                    with processing_run(self, parameters, context, feedback) as (record, recording_feedback):
                        result = operation(self, parameters, context, recording_feedback)
                        if record.kind == "inversion":
                            model_history(result, record)
                        return result
                except InterruptedError:
                    raise
                except Exception as error:
                    raise QgsProcessingException(host_error(error)) from error
            localized._tw_localized = True
            cls.processAlgorithm = localized

    def parameterAsOutputLayer(self, parameters, name, context):
        output = super().parameterAsOutputLayer(parameters, name, context)
        if (output and isinstance(self.parameterDefinition(name), QgsProcessingParameterRasterDestination)
                and context.willLoadLayerOnCompletion(output)):
            self.configure_raster_destination(parameters, name, context, output)
        return output

    def configure_raster_destination(self, parameters, name, context, output, *, source_name=None):
        definition = parameters.get(name)
        details = context.layerToLoadOnCompletionDetails(output)
        if isinstance(definition, QgsProcessingOutputLayerDefinition) and definition.destinationName:
            details.name = definition.destinationName
        elif self._uses_temporary_output(parameters, name):
            details.name = self.temporary_raster_name(parameters, name, context)
        else:
            details.name = Path(output).stem
        details.forceName = True
        self.configure_product_style(context, details, name, source_name)

    def configure_product_style(self, context, details, name, source_name=None):
        from ..qgis_plugin.georamp import attach_preset_postprocessor, processing_preset

        if details.postProcessor() is None:
            preset = processing_preset(self.id(), name, source_name=source_name)
            if preset is not None:
                attach_preset_postprocessor(details, preset, source_name=source_name, context=context)

    def _uses_temporary_output(self, parameters, name):
        definition = parameters.get(name, self.parameterDefinition(name).defaultValue())
        if isinstance(definition, QgsProcessingOutputLayerDefinition):
            if definition.destinationName or definition.sink.propertyType() != Qgis.PropertyType.Static:
                return False
            definition = definition.sink.staticValue()
        return QgsVariantUtils.isNull(definition) or definition in ("", QgsProcessing.TEMPORARY_OUTPUT)

    def temporary_raster_name(self, parameters, name, context):
        return self.displayName()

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

    def configure_raster_destination(self, parameters, name, context, output):
        from ..ui.processing_labels import filter_result_name, layer_filter_lineage, short_operator_name

        source = self.parameterAsRasterLayer(parameters, self.INPUT, context)
        super().configure_raster_destination(
            parameters, name, context, output, source_name=source.name() if source is not None else None,
        )
        if source is None:
            return
        label = (short_operator_name(self.displayName()) if name == self.OUTPUT
                 else self.parameterDefinition(name).description())
        step = {
            "algorithm": self.id(),
            "label": label,
            "parameters": {
                key: value for key, value in parameters.items()
                if key not in (self.INPUT, name) and isinstance(value, (str, int, float, bool))
            },
        }
        generated, lineage = filter_result_name(source.name(), [step], layer_filter_lineage(source))
        if self._uses_temporary_output(parameters, name):
            context.layerToLoadOnCompletionDetails(output).name = generated
        if not hasattr(self, "_output_lineage"):
            self._output_lineage = {}
        self._output_lineage[output] = lineage

    def postProcessAlgorithm(self, context, feedback):
        from ..ui.processing_labels import store_filter_lineage

        outputs = getattr(self, "_output_lineage", {})
        self._output_lineage = {}
        if not feedback.isCanceled():
            for output, lineage in outputs.items():
                layer = QgsProcessingUtils.mapLayerFromString(
                    output, context, typeHint=QgsProcessingUtils.LayerHint.Raster,
                )
                if layer is not None and context.temporaryLayerStore().mapLayer(layer.id()) is not None:
                    store_filter_lineage(layer, lineage)
        return {}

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
