"""Edit the thresholds of a model element with their colour and opacity."""

from qgis.PyQt.QtCore import QSignalBlocker
from qgis.PyQt.QtGui import QColor
from qgis.PyQt.QtWidgets import (
    QAbstractItemView, QColorDialog, QDialog, QDialogButtonBox, QHBoxLayout, QHeaderView, QLabel, QPushButton,
    QSpinBox, QTableWidget, QVBoxLayout,
)

from ..terraworkbench_core.scene_levels import MAX_LEVELS, normalize_levels
from .i18n import text
from .numeric_widgets import CompactDoubleSpinBox


class LevelsDialog(QDialog):
    """fixed keeps the thresholds of imported surfaces, whose geometry already exists."""

    def __init__(self, parent, levels, state, units, *, fixed=False):
        super().__init__(parent)
        self.state, self.fixed = state, fixed
        self.setWindowTitle(text("Thresholds, colours and opacity", "Umbrales, colores y opacidad",
                                 "Limiares, cores e opacidade"))
        layout = QVBoxLayout(self)
        note = QLabel(text(
            "Each row shows the values from its threshold up to the next one.",
            "Cada fila muestra los valores desde su umbral hasta el siguiente.",
            "Cada linha mostra os valores do seu limiar até o próximo."))
        note.setWordWrap(True)
        layout.addWidget(note)
        name = text("Threshold", "Umbral", "Limiar")
        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels([
            f"{name} ({units})" if units not in ("", "1") else name, text("Colour", "Color", "Cor"),
            text("Opacity", "Opacidad", "Opacidade")])
        self.table.verticalHeader().hide()
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setMinimumSize(400, 190)
        layout.addWidget(self.table)
        row = QHBoxLayout()
        self.add = QPushButton(text("Add threshold", "Agregar umbral", "Adicionar limiar"))
        self.remove = QPushButton(text("Remove", "Quitar", "Remover"))
        self.ramp = QPushButton(text("Colour from the scale", "Color de la escala", "Cor da escala"))
        self.add.clicked.connect(self.add_level)
        self.remove.clicked.connect(self.remove_level)
        self.ramp.clicked.connect(self.use_ramp)
        for button in (self.add, self.remove, self.ramp):
            row.addWidget(button)
        layout.addLayout(row)
        self.status = QLabel()
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.buttons.button(QDialogButtonBox.StandardButton.Ok).setText(text("Apply", "Aplicar", "Aplicar"))
        self.buttons.button(QDialogButtonBox.StandardButton.Cancel).setText(text("Cancel", "Cancelar", "Cancelar"))
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        layout.addWidget(self.buttons)
        for level in levels:
            self.insert(level)
        self.table.setCurrentCell(0, 0)
        self.refresh()

    def insert(self, level):
        row = self.table.rowCount()
        self.table.insertRow(row)
        threshold = CompactDoubleSpinBox()
        threshold.setDecimals(6)
        threshold.setRange(-1e12, 1e12)
        span = self.state.limits[1] - self.state.limits[0]
        threshold.setSingleStep(span / 50 if span > 0 else 1.)
        threshold.setValue(level["threshold"])
        threshold.setEnabled(not self.fixed)
        color = QPushButton()
        color.setProperty("levelColor", level["color"])
        color.clicked.connect(lambda: self.choose(color))
        opacity = QSpinBox()
        opacity.setRange(0, 100)
        opacity.setSuffix(" %")
        opacity.setValue(round(level["opacity"] * 100))
        for column, widget in enumerate((threshold, color, opacity)):
            self.table.setCellWidget(row, column, widget)
        threshold.valueChanged.connect(self.refresh)

    def rows(self):
        return [[self.table.cellWidget(row, column) for column in range(3)] for row in range(self.table.rowCount())]

    def values(self):
        return [{"threshold": threshold.value(), "color": color.property("levelColor"),
                 "opacity": opacity.value() / 100} for threshold, color, opacity in self.rows()]

    def levels(self):
        return normalize_levels(self.values())

    def choose(self, button):
        picked = QColorDialog.getColor(QColor(button.property("levelColor") or "#2a8ca1"), self)
        if picked.isValid():
            button.setProperty("levelColor", picked.name())
            self.refresh()

    def use_ramp(self):
        row = self.table.currentRow()
        if row >= 0:
            self.table.cellWidget(row, 1).setProperty("levelColor", "")
            self.refresh()

    def add_level(self):
        values = sorted(self.values(), key=lambda level: level["threshold"])
        top = values[-1]["threshold"]
        high = self.state.limits[1]
        value = (top + high) / 2 if high > top else top + max(abs(top) * .1, 1e-6)
        # A solid outer class would hide the new one.
        with QSignalBlocker(self.table):
            if self.table.rowCount() == 1 and self.rows()[0][2].value() > 30:
                self.rows()[0][2].setValue(30)
            self.insert({"threshold": float(f"{value:.3g}"), "color": "", "opacity": 1.})
        self.table.setCurrentCell(self.table.rowCount() - 1, 0)
        self.refresh()

    def remove_level(self):
        row = self.table.currentRow()
        if row >= 0 and self.table.rowCount() > 1:
            self.table.removeRow(row)
            self.refresh()

    def refresh(self):
        for threshold, button, _ in self.rows():
            chosen = button.property("levelColor")
            color = chosen or QColor(*map(int, self.state.rgba(threshold.value())[:3])).name()
            button.setText(chosen if chosen else text("Scale", "Escala", "Escala"))
            button.setStyleSheet(f"border-bottom: 4px solid {color}")
        self.add.setEnabled(not self.fixed and self.table.rowCount() < MAX_LEVELS)
        self.remove.setEnabled(not self.fixed and self.table.rowCount() > 1)
        try:
            self.levels()
            message = ""
        except ValueError:
            message = text("Each threshold must be different.", "Cada umbral debe ser distinto.",
                           "Cada limiar deve ser diferente.")
        self.status.setText(message)
        self.buttons.button(QDialogButtonBox.StandardButton.Ok).setEnabled(not message)
