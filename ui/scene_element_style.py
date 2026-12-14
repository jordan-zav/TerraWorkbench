"""Style controls for one integrated scene element."""

from qgis.core import Qgis
from qgis.PyQt.QtGui import QColor
from qgis.PyQt.QtWidgets import (
    QCheckBox, QColorDialog, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout, QPushButton,
)

from .i18n import text


class ElementStyleDialog(QDialog):
    def __init__(self, parent, layer, options, *, allow_ramp):
        super().__init__(parent)
        self.layer, self.initial = layer, options
        self.setWindowTitle(layer.name())
        form = QFormLayout(self)
        self.ramp = QComboBox()
        self.ramp.addItem(text("Current style", "Estilo actual", "Estilo atual"), "")
        self.ramp.addItem(text("Single colour", "Color uniforme", "Cor uniforme"), "color")
        if allow_ramp:
            for key, label in (
                ("sequential", text("Sequential", "Secuencial", "Sequencial")),
                ("diverging", text("Diverging", "Divergente", "Divergente")),
                ("electrical", text("Electrical", "Eléctrica", "Elétrica")),
                ("classic", text("Classic", "Clásica", "Clássica")),
            ):
                self.ramp.addItem(label, key)
        self.ramp.setCurrentIndex(max(0, self.ramp.findData(options.get("ramp", "color" if "color" in options else ""))))
        form.addRow(text("Colour", "Color", "Cor"), self.ramp)
        self.swatch = QPushButton(text("Choose colour…", "Elegir color…", "Escolher cor…"))
        self.color = QColor(options.get("color", "#2a8ca1"))
        self.swatch.setStyleSheet(f"border-bottom: 4px solid {self.color.name()}")
        self.swatch.clicked.connect(self.choose_color)
        self.ramp.currentIndexChanged.connect(self.update_swatch)
        self.update_swatch()
        form.addRow(self.swatch)
        self.size = None
        if layer.geometryType() in {Qgis.GeometryType.Point, Qgis.GeometryType.Line}:
            point = layer.geometryType() == Qgis.GeometryType.Point
            self.size = QDoubleSpinBox()
            self.size.setDecimals(2)
            self.size.setRange(0., 2000. if point else 40.)
            self.size.setSpecialValueText(text("Current size", "Tamaño actual", "Tamanho atual"))
            self.size.setValue(options.get("size", 0.))
            form.addRow(text("Point size (m)", "Tamaño de punto (m)", "Tamanho do ponto (m)") if point else
                        text("Line width (px)", "Grosor de línea (px)", "Espessura da linha (px)"), self.size)
        self.labels = QCheckBox(text("Show layer labels", "Mostrar etiquetas de la capa", "Mostrar rótulos da camada"))
        self.labels.setChecked(options.get("labels", layer.labelsEnabled()))
        self.labels.setEnabled(self.size is not None or layer.labeling() is not None)
        form.addRow(self.labels)
        native = QPushButton(text("QGIS layer properties…", "Propiedades de capa de QGIS…",
                                  "Propriedades da camada do QGIS…"))
        native.clicked.connect(lambda: self.done(2))
        form.addRow(native)
        actions = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        actions.button(QDialogButtonBox.Ok).setText(text("Apply", "Aplicar", "Aplicar"))
        actions.button(QDialogButtonBox.Cancel).setText(text("Cancel", "Cancelar", "Cancelar"))
        actions.accepted.connect(self.accept)
        actions.rejected.connect(self.reject)
        form.addRow(actions)

    def update_swatch(self):
        self.swatch.setEnabled(self.ramp.currentData() == "color")

    def choose_color(self):
        picked = QColorDialog.getColor(self.color, self)
        if picked.isValid():
            self.color = picked
            self.swatch.setStyleSheet(f"border-bottom: 4px solid {self.color.name()}")

    def options(self):
        options = {}
        mode = self.ramp.currentData()
        if mode == "color":
            options["color"] = self.color.name()
        elif mode:
            options["ramp"] = mode
        if self.size is not None and self.size.value() > 0:
            options["size"] = self.size.value()
        if self.labels.isEnabled():
            options["labels"] = self.labels.isChecked()
        return options
