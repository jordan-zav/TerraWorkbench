"""Processing entry point for saved inversion model sections."""

from pathlib import Path

from qgis.core import (
    QgsProcessingAlgorithm, QgsProcessingParameterFile,
    QgsProcessingParameterFolderDestination, QgsProcessingParameterNumber,
    QgsProcessingParameterString, QgsProcessingException,
)

from .base import ProcessingAlgorithmBase
from ..ui.i18n import translate
from ..terraworkbench_core.inversion_viewer import load_inversion_result, ColorState
from ..qgis_plugin.inversion_layers import write_section, add_section, result_group
from ..qgis_plugin.qgis_compat import PROCESSING_NUMBER_DOUBLE


class LoadInversionResultAlgorithm(ProcessingAlgorithmBase):
    """Generate default horizontal and vertical sections and load their group."""

    def name(self):
        return "load_inversion_result"

    def displayName(self):
        return translate("Load inversion result")

    def group(self):
        return translate("3D potential-field inversion")

    def groupId(self):
        return "inversion_3d"

    def createInstance(self):
        return type(self)()

    def flags(self):
        # GDAL styling/project publication is owned by QGIS's main thread.
        return super().flags() | QgsProcessingAlgorithm.Flag.FlagNoThreading

    def initAlgorithm(self, config=None):
        self.addParameter(QgsProcessingParameterFile("INPUT", translate("Inversion result (NPZ)"), extension="npz"))
        self.addParameter(QgsProcessingParameterFile("MANIFEST", translate("Result manifest (JSON)"), extension="json", optional=True))
        self.addParameter(QgsProcessingParameterString("PROPERTY", translate("Property (empty: first available)"), optional=True))
        self.addParameter(QgsProcessingParameterNumber("DEPTH", translate("Depth below mesh top (m)"), type=PROCESSING_NUMBER_DOUBLE, defaultValue=1., minValue=0.))
        self.addParameter(QgsProcessingParameterNumber("RESOLUTION", translate("Pixel spacing (m; 0 = native)"), type=PROCESSING_NUMBER_DOUBLE, defaultValue=0., minValue=0.))
        self.addParameter(QgsProcessingParameterFolderDestination("OUTPUT", translate("Section output folder")))

    def processAlgorithm(self, parameters, context, feedback):
        try:
            path = self.parameterAsFile(parameters, "INPUT", context)
            model = load_inversion_result(path, self.parameterAsFile(parameters, "MANIFEST", context) or None)
            property = self.parameterAsString(parameters, "PROPERTY", context) or next(iter(model.properties))
            output = Path(self.parameterAsString(parameters, "OUTPUT", context))
            output.mkdir(parents=True, exist_ok=True)
            if any((output / f"{plane}.{extension}").exists() for plane in ("xy", "xz", "yz") for extension in ("tif", "qml")):
                raise ValueError(translate("Section outputs already exist; choose a fresh folder"))
            self._layers = []
            limits = ColorState.from_values(property, model.properties[property]).limits
            for plane, coordinate in (("xy", None), ("xz", model.centers[:, 1].mean()), ("yz", model.centers[:, 0].mean())):
                if feedback.isCanceled():
                    raise QgsProcessingException(translate("Section loading cancelled"))
                section = model.section(property, plane, coordinate,
                                        depth=self.parameterAsDouble(parameters, "DEPTH", context) if plane == "xy" else None,
                                        resolution=self.parameterAsDouble(parameters, "RESOLUTION", context) or None)
                self._layers.append(write_section(section, output / f"{plane}.tif", limits=limits, model_path=path))
            self._result_name = Path(path).parent.name
            return {"OUTPUT": str(output)}
        except (ValueError, OSError, KeyError) as error:
            raise QgsProcessingException(translate(str(error))) from error

    def postProcessAlgorithm(self, context, feedback):
        project = context.project()
        if project and getattr(self, "_layers", None):
            group = result_group(self._result_name, project)
            for layer in self._layers:
                add_section(layer, group, project)
        return {}

    def shortHelpString(self):
        return translate("Load saved cell models without interpolation. Horizontal sections use the survey CRS; vertical sections use local distance/elevation axes and are hidden on the geographic map. Open Inversion viewer to inspect them. Old files without cell geometry must be exported again.")
