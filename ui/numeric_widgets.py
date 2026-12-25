"""Numeric controls that keep input precision and omit zero padding."""
from qgis.PyQt.QtCore import QSignalBlocker, QTimer
from qgis.PyQt.QtGui import QPalette, QTextCharFormat, QTextCursor
from qgis.PyQt.QtWidgets import QDoubleSpinBox, QLineEdit, QTextBrowser


def compact_decimal(text, separator):
    """Trim redundant fractional zeros from a fixed-point localized value."""
    if separator in text:
        return text.rstrip("0").removesuffix(separator)
    return text


class CompactDoubleSpinBox(QDoubleSpinBox):
    """Keep Qt's validator, range and precision while shortening the display."""

    def textFromValue(self, value):
        return compact_decimal(super().textFromValue(value), self.locale().decimalPoint())


def compact_processing_numbers(dialog):
    """Format the settled text of native Processing fields without replacing them."""
    for spin in dialog.findChildren(QDoubleSpinBox):
        editor = spin.findChild(QLineEdit)
        timer = QTimer(spin)
        timer.setSingleShot(True)

        def refresh(field=spin, line=editor):
            # Qt owns the live editor, including partial expressions and prefix/suffix.
            if field.hasFocus() or line.hasFocus() or field.prefix() or field.suffix():
                return
            value_text = field.cleanText()
            value, ok = field.locale().toDouble(value_text)
            if ok and value == field.value():
                with QSignalBlocker(line):
                    line.setText(compact_decimal(value_text, field.locale().decimalPoint()))

        timer.timeout.connect(refresh)
        spin.valueChanged.connect(lambda _value, pending=timer: pending.start())
        spin.editingFinished.connect(timer.start)
        timer.start()


def inversion_dialog(algorithm, parent):
    from qgis import gui
    from ..qgis_plugin.qgis_compat import processing_dialog_class

    dialog_class = processing_dialog_class()
    if hasattr(gui, "QgsProcessingAlgorithmWidget") and hasattr(algorithm, "COUPLING"):
        dialog_class = _native_joint_dialog(dialog_class)
    dialog = dialog_class(algorithm, parent=parent)
    compact_processing_numbers(dialog)
    browser = dialog.findChild(QTextBrowser, "textShortHelp")
    if browser is not None and browser.palette().color(QPalette.ColorRole.Base).lightness() < 128:
        # QGIS 3.44's short-help HTML carries a fixed dark foreground.
        cursor = QTextCursor(browser.document())
        cursor.select(QTextCursor.SelectionType.Document)
        style = QTextCharFormat()
        style.setForeground(browser.palette().brush(QPalette.ColorRole.Text))
        cursor.mergeCharFormat(style)
    return dialog


def _native_joint_dialog(base):
    from qgis.gui import QgsProcessingParametersGenerator
    from .i18n import text
    from .inversion_weight import ScientificWeightEdit

    class JointDialog(base):
        def createParametersPanel(self, in_place, active_layer, message_bar):
            panel = super().createParametersPanel(in_place, active_layer, message_bar)
            key = self.algorithm().COUPLING
            parameter = self.algorithm().parameterDefinition(key)
            wrapper = panel.wrapper(key)
            original = wrapper.wrappedWidget()
            self.coupling_edit = ScientificWeightEdit(parameter, original.parentWidget())
            self.coupling_edit.setValue(parameter.defaultValue())
            original.parentWidget().layout().replaceWidget(original, self.coupling_edit)
            original.hide()
            label = wrapper.wrappedLabel()
            if label is not None:
                label.setBuddy(self.coupling_edit)

            build_parameters = panel.createAndValidateParameters

            def parameters(flags):
                values, validation = build_parameters(flags)
                values[key] = self.coupling_edit.value()
                return values, validation

            panel.createAndValidateParameters = parameters
            return panel

        def setParameters(self, values):
            super().setParameters(values)
            key = self.algorithm().COUPLING
            if key in values:
                self.coupling_edit.setValue(values[key])

        def createProcessingParameters(self, flags=QgsProcessingParametersGenerator.Flags()):
            values = super().createProcessingParameters(flags)
            values[self.algorithm().COUPLING] = self.coupling_edit.value()
            return values

        def runAlgorithm(self):
            if self.coupling_edit.value() is None:
                self.messageBar().pushWarning(self.windowTitle(), text(
                    "Enter a valid cross-gradient coupling weight.",
                    "Introduce un peso de acoplamiento cross-gradient válido.",
                    "Informe um peso de acoplamento cross-gradient válido.",
                ))
                self.coupling_edit.setFocus()
                return
            super().runAlgorithm()

    return JointDialog
