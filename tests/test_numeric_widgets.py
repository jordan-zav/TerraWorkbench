"""Numeric presentation keeps the input ranges and locale intact."""

import pytest

pytest.importorskip("qgis.PyQt")
from qgis.PyQt.QtCore import QLocale
from qgis.PyQt.QtWidgets import QApplication, QDialog, QDoubleSpinBox

from ui.numeric_widgets import CompactDoubleSpinBox, compact_decimal, compact_processing_numbers


@pytest.mark.parametrize(("text", "separator", "expected"), [
    ("250.000000", ".", "250"),
    ("-0,001250", ",", "-0,00125"),
    ("1200", ".", "1200"),
    ("0.000000000001", ".", "0.000000000001"),
])
def test_compact_decimal(text, separator, expected):
    assert compact_decimal(text, separator) == expected


def test_spin_boxes_preserve_native_values_and_precision():
    app = QApplication.instance() or QApplication([])
    parent = QDialog()
    for widget_type in (QDoubleSpinBox, CompactDoubleSpinBox):
        field = widget_type(parent)
        field.setLocale(QLocale("pt_BR"))
        field.setDecimals(12)
        field.setRange(-10000, 10000)
        field.setValue(-12.000001)
    compact_processing_numbers(parent)
    app.processEvents()

    for field in parent.findChildren(QDoubleSpinBox):
        assert field.cleanText() == "-12,000001"
        field.interpretText()
        assert field.value() == -12.000001
        assert field.decimals() == 12
        assert (field.minimum(), field.maximum()) == (-10000, 10000)
        field.setValue(250)
    app.processEvents()
    assert [field.cleanText() for field in parent.findChildren(QDoubleSpinBox)] == ["250", "250"]
