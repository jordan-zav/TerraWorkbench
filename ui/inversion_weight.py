"""Scientific notation for the joint inversion weight in Processing."""

from qgis import gui
from qgis.gui import QgsGui
from qgis.PyQt.QtCore import QLocale
from qgis.PyQt.QtGui import QDoubleValidator
from qgis.PyQt.QtWidgets import QLineEdit


class ScientificWeightEdit(QLineEdit):
    def __init__(self, parameter, parent=None):
        super().__init__(parent)
        validator = QDoubleValidator(parameter.minimum(), parameter.maximum(), -1, self)
        validator.setNotation(QDoubleValidator.Notation.ScientificNotation)
        locale = self.locale()
        locale.setNumberOptions(
            QLocale.NumberOption.RejectGroupSeparator | QLocale.NumberOption.OmitGroupSeparator
        )
        validator.setLocale(locale)
        self.setValidator(validator)

    def setValue(self, value):
        locale = self.validator().locale()
        text = "" if value is None else locale.toString(
            float(value), "g", QLocale.FloatingPointPrecisionOption.FloatingPointShortest,
        )
        self.setText(text)

    def value(self):
        if not self.hasAcceptableInput():
            return None
        value, valid = self.validator().locale().toDouble(self.text())
        return value if valid else None


if not hasattr(gui, "QgsProcessingAlgorithmWidget"):
    from processing.gui.wrappers import DIALOG_BATCH, DIALOG_MODELER, WidgetWrapper, dialogTypes

    class CouplingWeightWidgetWrapper(WidgetWrapper):
        def __new__(cls, param, dialog, row=0, col=0):
            mode = dialogTypes.get(type(dialog).__name__)
            registry = QgsGui.processingGuiRegistry()
            if mode == DIALOG_MODELER:
                return registry.createModelerParameterWidget(
                    dialog.model, dialog.childId, param, dialog.context,
                )
            if mode == DIALOG_BATCH:
                wrapper = registry.createParameterWidgetWrapper(param, mode)
                wrapper.setDialog(dialog)
                return wrapper
            return super().__new__(cls)

        def createWidget(self, **kwargs):
            field = ScientificWeightEdit(self.parameterDefinition())
            field.textChanged.connect(lambda: self.widgetValueHasChanged.emit(self))
            return field

        def setValue(self, value):
            self.widget.setValue(value)

        def value(self):
            return self.widget.value()
