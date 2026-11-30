"""Interactive retry for the minimum-curvature node limit."""

from processing.gui.AlgorithmDialog import AlgorithmDialog
from processing.gui.ParametersPanel import ParametersPanel
from qgis.PyQt.QtCore import QTimer
from qgis.PyQt.QtWidgets import QMessageBox

from .i18n import text, translate


class SurveyGriddingParametersPanel(ParametersPanel):
    def createProcessingParameters(self, *args, **kwargs):
        parameters = super().createProcessingParameters(*args, **kwargs)
        algorithm = self.algorithm()
        if algorithm.survey_source:
            for key in ("SURVEY_SOURCE", "VALUE_FIELD", "LINE_FIELD"):
                parameters[key] = algorithm.parameterDefinition(key).defaultValue()
        return parameters


class SurveyGriddingDialog(AlgorithmDialog):
    def getParametersPanel(self, algorithm, parent):
        return SurveyGriddingParametersPanel(parent, algorithm)

    def finish(self, successful, result, context, feedback, in_place=False):
        algorithm = self.algorithm()
        prefix = translate(algorithm.NODE_LIMIT_MESSAGE).split("{nodes:,}", 1)[0]
        limit_error = next(
            (line.strip() for line in feedback.textLog().splitlines()
             if line.strip().startswith(prefix)),
            None,
        ) if not successful else None
        super().finish(successful, result, context, feedback, in_place)
        if successful and result.get("OUTPUT") and self.mainWidget().wrappers["OUTPUT"].customProperties().get("OPEN_AFTER_RUNNING"):
            from osgeo import gdal
            from qgis.core import QgsProject, QgsRasterLayer, QgsUnitTypes
            from ..qgis_plugin.georamp import apply_default_ramp

            path = str(result["OUTPUT"])
            layer = next((layer for layer in QgsProject.instance().mapLayers().values()
                          if isinstance(layer, QgsRasterLayer) and layer.source() == path), None)
            if layer is None:
                layer = QgsRasterLayer(path, translate("Gridded GeoTIFF"))
                if layer.isValid():
                    QgsProject.instance().addMapLayer(layer)
            if layer.isValid():
                dataset = gdal.Open(path)
                if dataset is not None:
                    channel = dataset.GetMetadataItem("VALUE_FIELD")
                    cell = dataset.GetMetadataItem("CELL_SIZE")
                    dataset = None
                    if channel and cell:
                        units = QgsUnitTypes.toAbbreviatedString(layer.crs().mapUnits())
                        layer.setName(text(
                            "Grid {channel} {size:g} {units}",
                            "Grilla {channel} {size:g} {units}",
                            "Grade {channel} {size:g} {units}",
                        ).format(channel=channel, size=float(cell), units=units).rstrip())
                apply_default_ramp(layer, self.algorithm().id())


        if limit_error:
            # QGIS clears the previous run's context after finish returns.
            QTimer.singleShot(0, lambda: self._offer_large_grid_retry(limit_error))

    def _offer_large_grid_retry(self, message):
        if not self.isVisible():
            return
        prompt = QMessageBox(self)
        prompt.setWindowTitle(self.algorithm().displayName())
        prompt.setIcon(QMessageBox.Icon.Warning)
        prompt.setText(message)
        prompt.setInformativeText(
            translate("A large grid can require substantially more memory and time.")
        )
        retry = prompt.addButton(
            translate("Continue only this time"), QMessageBox.ButtonRole.AcceptRole
        )
        cancel = prompt.addButton(QMessageBox.StandardButton.Cancel)
        prompt.setDefaultButton(cancel)
        prompt.exec()
        if prompt.clickedButton() is retry:
            key = self.algorithm().ALLOW_LARGE_GRID
            self.setParameters({key: True})
            try:
                self.runAlgorithm()
            finally:
                self.setParameters({key: False})
