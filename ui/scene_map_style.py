"""Colour and relief controls shared by raster import and raster editing."""

from qgis.PyQt.QtWidgets import QComboBox, QFormLayout, QWidget

from ..qgis_plugin.scene_raster_style import raster_ramp
from ..terraworkbench_core.geophysical_presets import get_geophysical_preset
from .i18n import text
from .numeric_widgets import CompactDoubleSpinBox


class MapStyle(QWidget):
    def __init__(self, product, *, ramp=None, units=""):
        super().__init__()
        self.product = product
        self.ramp = ramp or raster_ramp(product)
        self.units = str(units or (get_geophysical_preset(product).units if product not in {None, "scalar"} else ""))
        self.form = QFormLayout(self)
        self.form.setContentsMargins(0, 0, 0, 0)
        self.stretch = QComboBox()
        for key, caption in stretch_labels().items():
            self.stretch.addItem(caption, key)
        if product in {"tmi", "rmi", "rtp", "1vd", "thdr", "analytic_signal"}:
            self.stretch.setCurrentIndex(self.stretch.findData("equalized"))
        elif product and product != "scalar":
            self.stretch.setCurrentIndex(self.stretch.findData("percentile"))
        if product:
            self.form.addRow(text("Colour stretch", "Estirado de color", "Realce de cores"), self.stretch)
        self.shade = QComboBox()
        for key, caption in shade_labels().items():
            if key != "grid" or product:
                self.shade.addItem(caption, key)
        self.form.addRow(text("Shading source", "Fuente del sombreado", "Fonte do sombreamento"), self.shade)
        self.numbers = {}
        for key, caption, default, maximum in (
            ("azimuth", text("Azimuth (°)", "Azimut (°)", "Azimute (°)"), 315, 360),
            ("altitude", text("Light elevation (°)", "Altura de la luz (°)", "Altura da luz (°)"), 45, 90),
            ("intensity", text("Intensity", "Intensidad", "Intensidade"), .9, 1),
        ):
            field = self.numbers[key] = CompactDoubleSpinBox()
            field.setRange(0, maximum)
            field.setValue(default)
            self.form.addRow(caption, field)
        self.shade.currentIndexChanged.connect(self.update_shade)
        self.update_shade()

    def update_shade(self):
        for field in self.numbers.values():
            visible = self.shade.currentData() != "none"
            field.setVisible(visible)
            self.form.labelForField(field).setVisible(visible)

    def options(self):
        return {"ramp": self.ramp, "stretch": self.stretch.currentData(), "shade": self.shade.currentData(),
                **{key: field.value() for key, field in self.numbers.items()}}

    def restore(self, style):
        self.ramp = style["ramp"]
        self.stretch.setCurrentIndex(self.stretch.findData(style["stretch"]))
        self.shade.setCurrentIndex(self.shade.findData(style["shade"]))
        for key, field in self.numbers.items():
            field.setValue(style[key])


def stretch_labels():
    return {
        "linear": text("Linear", "Lineal", "Linear"),
        "percentile": text("Percentiles 2–98", "Percentiles 2–98", "Percentis 2–98"),
        "equalized": text("Histogram equalization", "Ecualización de histograma", "Equalização de histograma"),
    }


def shade_labels():
    return {
        "none": text("None", "Ninguna", "Nenhuma"),
        "grid": text("Grid values", "Valores de la grilla", "Valores da grade"),
        "terrain": text("Terrain elevation", "Elevación del terreno", "Elevação do terreno"),
    }
