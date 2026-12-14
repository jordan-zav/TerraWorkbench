"""Scientific notation for the joint inversion weight in Processing."""

from processing.gui.wrappers import DIALOG_BATCH, DIALOG_MODELER, WidgetWrapper, dialogTypes
from qgis.gui import QgsGui
from qgis.PyQt.QtCore import QLocale
from qgis.PyQt.QtGui import QDoubleValidator
from qgis.PyQt.QtWidgets import QLineEdit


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
        field = QLineEdit()
        parameter = self.parameterDefinition()
        validator = QDoubleValidator(parameter.minimum(), parameter.maximum(), -1, field)
        validator.setNotation(QDoubleValidator.ScientificNotation)
        locale = field.locale()
        locale.setNumberOptions(QLocale.RejectGroupSeparator | QLocale.OmitGroupSeparator)
        validator.setLocale(locale)
        field.setValidator(validator)
        field.textChanged.connect(lambda: self.widgetValueHasChanged.emit(self))
        return field

    def setValue(self, value):
        locale = self.widget.validator().locale()
        text = "" if value is None else locale.toString(float(value), "g", QLocale.FloatingPointShortest)
        self.widget.setText(text)

    def value(self):
        if not self.widget.hasAcceptableInput():
            return None
        value, valid = self.widget.validator().locale().toDouble(self.widget.text())
        return value if valid else None
