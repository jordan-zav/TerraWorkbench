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
    from processing.gui.AlgorithmDialog import AlgorithmDialog

    dialog = AlgorithmDialog(algorithm, parent=parent)
    compact_processing_numbers(dialog)
    browser = dialog.findChild(QTextBrowser, "textShortHelp")
    if browser is not None and browser.palette().color(QPalette.Base).lightness() < 128:
        # QGIS 3.44's short-help HTML carries a fixed dark foreground.
        cursor = QTextCursor(browser.document())
        cursor.select(QTextCursor.Document)
        style = QTextCharFormat()
        style.setForeground(browser.palette().brush(QPalette.Text))
        cursor.mergeCharFormat(style)
    return dialog
