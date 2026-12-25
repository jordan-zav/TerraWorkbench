"""Processing forms for creating layouts and exporting only on request."""

from qgis.core import (
    QgsProcessing,
    QgsProcessingAlgorithm,
    QgsProcessingException,
    QgsProcessingOutputString,
    QgsProcessingParameterEnum,
    QgsProcessingParameterFile,
    QgsProcessingParameterFolderDestination,
    QgsProcessingParameterLayout,
    QgsProcessingParameterMultipleLayers,
    QgsProcessingParameterString,
)

from .base import ProcessingAlgorithmBase
from ..qgis_plugin.campaign_layout import (
    KINDS,
    create_campaign_layout,
    export_campaign_layout,
    inversion_metrics,
    template_names,
)
from ..ui.i18n import translate


class CampaignLayoutBase(ProcessingAlgorithmBase):
    def flags(self):
        return super().flags() | QgsProcessingAlgorithm.Flag.FlagNoThreading

    def createInstance(self):
        return type(self)()

    def group(self):
        return translate("Campaign layouts")

    def groupId(self):
        return "campaign_layouts"


class CreateCampaignLayoutAlgorithm(CampaignLayoutBase):
    def name(self):
        return "create_campaign_layout"

    def displayName(self):
        return translate("Create campaign layout")

    def shortHelpString(self):
        return translate(
            "Create an editable layout in the project. List overlays first and the layer defining the map extent last. For inversion reports choose the inversion summary JSON. Open the result under Project > Layouts."
        )

    def initAlgorithm(self, config=None):
        self.addParameter(
            QgsProcessingParameterEnum(
                "TEMPLATE",
                translate("Layout template"),
                template_names(),
                defaultValue=0,
            )
        )
        self.addParameter(
            QgsProcessingParameterMultipleLayers(
                "LAYERS", translate("Map layers"), QgsProcessing.SourceType.TypeMapLayer
            )
        )
        for name, label in (
            ("TITLE", translate("Layout title")),
            ("CREDITS", translate("Data credits")),
            ("LICENCE", translate("Data licence")),
            ("CHAIN", translate("Processing history")),
        ):
            self.addParameter(QgsProcessingParameterString(name, label))
        self.addParameter(
            QgsProcessingParameterFile(
                "INVERSION",
                translate("Inversion summary JSON"),
                extension="json",
                optional=True,
            )
        )
        self.addOutput(
            QgsProcessingOutputString("LAYOUT", translate("Campaign layout name"))
        )

    def processAlgorithm(self, parameters, context, feedback):
        kind = KINDS[self.parameterAsEnum(parameters, "TEMPLATE", context)]
        try:
            path = self.parameterAsFile(parameters, "INVERSION", context)
            metrics = inversion_metrics(path) if kind == "inversion" and path else None
            labels = [
                self.parameterAsString(parameters, key, context).strip()
                for key in ("TITLE", "CREDITS", "LICENCE", "CHAIN")
            ]
            layout = create_campaign_layout(
                context.project(),
                self.parameterAsLayerList(parameters, "LAYERS", context),
                kind,
                *labels,
                metrics=metrics,
            )
        except (ValueError, OSError, TypeError, AttributeError) as error:
            raise QgsProcessingException(str(error)) from error
        name = layout.name()
        feedback.pushInfo(name)
        return {"LAYOUT": name}


class ExportCampaignLayoutAlgorithm(CampaignLayoutBase):
    def name(self):
        return "export_campaign_layout"

    def displayName(self):
        return translate("Export campaign layout package")

    def shortHelpString(self):
        return translate(
            "Choose a TerraWorkbench layout and a new folder. Export the current layout as PNG or PDF with a JSON manifest and document checksum."
        ) + "\n" + translate("Layouts and manifest only; project and source data are not bundled.")

    def initAlgorithm(self, config=None):
        self.addParameter(
            QgsProcessingParameterLayout("LAYOUT", translate("Campaign layout"))
        )
        self.addParameter(
            QgsProcessingParameterEnum(
                "FORMAT", translate("Export format"), ["PNG", "PDF"], defaultValue=0
            )
        )
        self.addParameter(
            QgsProcessingParameterFolderDestination(
                "OUTPUT", translate("New package folder")
            )
        )
        self.addOutput(
            QgsProcessingOutputString("DOCUMENT", translate("Layout document"))
        )
        self.addOutput(
            QgsProcessingOutputString("MANIFEST", translate("Package manifest"))
        )

    def processAlgorithm(self, parameters, context, feedback):
        layout = self.parameterAsLayout(parameters, "LAYOUT", context)
        if layout is None:
            raise QgsProcessingException(
                translate("Select a single-page TerraWorkbench campaign layout.")
            )
        folder = self.parameterAsString(parameters, "OUTPUT", context)
        extension = ("png", "pdf")[self.parameterAsEnum(parameters, "FORMAT", context)]
        try:
            document, manifest = export_campaign_layout(layout, folder, extension)
        except FileExistsError as error:
            raise QgsProcessingException(
                translate("Choose a new package folder.")
            ) from error
        except (ValueError, OSError) as error:
            raise QgsProcessingException(str(error)) from error
        return {"OUTPUT": folder, "DOCUMENT": document, "MANIFEST": manifest}
