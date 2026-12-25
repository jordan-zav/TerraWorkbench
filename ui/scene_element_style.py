"""Style controls for one integrated scene element."""

from qgis.core import Qgis
from qgis.PyQt.QtGui import QColor
from qgis.PyQt.QtWidgets import (
    QCheckBox, QColorDialog, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout, QPushButton,
)

from .i18n import text


class ElementStyleDialog(QDialog):
    def __init__(self, parent, layer, options, *, allow_ramp, tubes=None, levels=False):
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
        self.tube_controls = None
        if tubes is not None:
            self.add_tube_controls(form, tubes)
        self.labels = QCheckBox(text("Show layer labels", "Mostrar etiquetas de la capa", "Mostrar rótulos da camada"))
        self.labels.setChecked(options.get("labels", layer.labelsEnabled()))
        self.labels.setEnabled(self.size is not None or layer.labeling() is not None)
        form.addRow(self.labels)
        if levels:
            thresholds = QPushButton(text("Thresholds, colours and opacity…", "Umbrales, colores y opacidad…",
                                          "Limiares, cores e opacidade…"))
            thresholds.clicked.connect(lambda: self.done(3))
            form.addRow(thresholds)
        native = QPushButton(text("QGIS layer properties…", "Propiedades de capa de QGIS…",
                                  "Propriedades da camada do QGIS…"))
        native.clicked.connect(lambda: self.done(2))
        form.addRow(native)
        actions = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        actions.button(QDialogButtonBox.StandardButton.Ok).setText(text("Apply", "Aplicar", "Aplicar"))
        actions.button(QDialogButtonBox.StandardButton.Cancel).setText(text("Cancel", "Cancelar", "Cancelar"))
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

    def add_tube_controls(self, form, tubes):
        from ..qgis_plugin.scene_point_scale import numeric_fields
        from ..qgis_plugin.scene_tubes import attribute_names, hole_field

        radius = QDoubleSpinBox()
        radius.setDecimals(2)
        radius.setRange(0., 1000.)
        radius.setSpecialValueText(text("Lines", "Líneas", "Linhas"))
        radius.setValue(tubes.get("radius", 0.))
        field, label = QComboBox(), QComboBox()
        field.addItem(text("Current values", "Valores actuales", "Valores atuais"), "")
        for name in numeric_fields(self.layer):
            if name != "value":
                field.addItem(name, name)
        label.addItem(text("No label", "Sin etiqueta", "Sem rótulo"), "")
        names = attribute_names(self.layer)
        for name in names:
            label.addItem(name, name)
        field.setCurrentIndex(max(0, field.findData(tubes.get("field", ""))))
        label.setCurrentIndex(max(0, label.findData(tubes.get("label", "") if tubes else hole_field(names))))
        form.addRow(text("Tube radius (m)", "Radio del tubo (m)", "Raio do tubo (m)"), radius)
        form.addRow(text("Colour tubes by", "Colorear tubos por", "Colorir tubos por"), field)
        form.addRow(text("Drillhole label", "Etiqueta del pozo", "Rótulo do furo"), label)

        def update():
            field.setEnabled(radius.value() > 0)
            label.setEnabled(radius.value() > 0)

        radius.valueChanged.connect(update)
        update()
        self.tube_controls = radius, field, label

    def tube_options(self):
        radius, field, label = self.tube_controls
        if not radius.value():
            return {"radius": 0., "field": "", "label": ""}
        return {"radius": radius.value(), "field": field.currentData(), "label": label.currentData()}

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
