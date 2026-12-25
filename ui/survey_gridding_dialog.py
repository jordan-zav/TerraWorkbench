"""Interactive retry for the minimum-curvature node limit."""

from qgis import gui
from qgis.gui import QgsProcessingContextGenerator
from qgis.PyQt.QtCore import QTimer
from qgis.PyQt.QtWidgets import QMessageBox

from .i18n import translate
from ..qgis_plugin.qgis_compat import processing_dialog_class


NATIVE_PROCESSING_PANEL = hasattr(gui, "QgsProcessingAlgorithmWidget")
if NATIVE_PROCESSING_PANEL:
    ParametersPanel = gui.QgsProcessingParametersWidget
else:
    from processing.gui.ParametersPanel import ParametersPanel


AlgorithmDialog = processing_dialog_class()


class _PanelContext(QgsProcessingContextGenerator):
    def __init__(self, context):
        super().__init__()
        self.context = context

    def processingContext(self):
        return self.context


class SurveyGriddingParametersPanel(ParametersPanel):
    def __init__(self, parent, algorithm, in_place=False, active_layer=None, message_bar=None):
        if NATIVE_PROCESSING_PANEL:
            super().__init__(algorithm, in_place, active_layer, message_bar, parent)
            from processing.tools.dataobjects import createContext

            self.processing_context = createContext()
            self.context_generator = _PanelContext(self.processing_context)
            self.registerProcessingContextGenerator(self.context_generator)
            self.initWidgets()
        else:
            super().__init__(parent, algorithm, in_place, active_layer)

    def _survey_parameters(self, parameters):
        algorithm = self.algorithm()
        if algorithm.survey_source:
            for key in ("SURVEY_SOURCE", "VALUE_FIELD", "LINE_FIELD"):
                parameters[key] = algorithm.parameterDefinition(key).defaultValue()
        return parameters

    def createProcessingParameters(self, *args, **kwargs):
        return self._survey_parameters(super().createProcessingParameters(*args, **kwargs))

    def createAndValidateParameters(self, flags):
        parameters, validation = super().createAndValidateParameters(flags)
        return self._survey_parameters(parameters), validation


class SurveyGriddingDialog(AlgorithmDialog):
    panel_class = SurveyGriddingParametersPanel

    def getParametersPanel(self, algorithm, parent):
        return self.panel_class(parent, algorithm)

    def createParametersPanel(self, in_place, active_layer, message_bar):
        return self.panel_class(self, self.algorithm(), in_place, active_layer, message_bar)

    def finish(self, successful, result, context, feedback, in_place=False):
        algorithm = self.algorithm()
        prefix = translate(algorithm.NODE_LIMIT_MESSAGE).split("{nodes:,}", 1)[0]
        limit_error = next(
            (line.strip() for line in feedback.textLog().splitlines()
             if line.strip().startswith(prefix)),
            None,
        ) if not successful else None
        from qgis.core import QgsProject, QgsRasterLayer

        project = QgsProject.instance()
        previous = set(project.mapLayers())
        super().finish(successful, result, context, feedback, in_place)
        if successful and result.get("OUTPUT"):
            from ..qgis_plugin.georamp import apply_default_ramp

            for layer in project.mapLayers().values():
                if (layer.id() not in previous and isinstance(layer, QgsRasterLayer)
                        and layer.source() == str(result["OUTPUT"])):
                    apply_default_ramp(layer, algorithm.id())
                    break

        if limit_error:
            # QGIS clears the previous run's context after finish returns.
            QTimer.singleShot(0, lambda: self._offer_large_grid_retry(limit_error))

    def _offer_large_grid_retry(self, message):
        if not self.isVisible():
            return
        prompt = QMessageBox(self)
        try:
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
            clicked = prompt.clickedButton()
        finally:
            prompt.deleteLater()
        if clicked is retry:
            key = self.algorithm().ALLOW_LARGE_GRID
            self.setParameters({key: True})
            try:
                self.runAlgorithm()
            finally:
                self.setParameters({key: False})
