"""Choose the printed size, resolution and content of a scene image."""

from qgis.PyQt.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout, QLabel, QSpinBox,
)

from ..qgis_plugin.scene_native_render import MAX_SIDE, native_available
from .i18n import text


UNITS = {"cm": 2.54, "in": 1.}
DEFAULTS = {"width": 16., "height": 10.5, "unit": "cm", "dpi": 300, "background": "theme", "text_scale": 1.7,
            "show_title": True, "show_legends": True, "show_box": True, "shading": True, "shadows": False,
            "occlusion": False}
SMALLEST_TEXT = 13
READABLE_POINTS = 6.


def pixel_size(options):
    factor = options["dpi"] / UNITS[options["unit"]]
    return round(options["width"] * factor), round(options["height"] * factor)


def smallest_points(options):
    width, height = pixel_size(options)
    return SMALLEST_TEXT * min(width / 1600, height / 1050) * options["text_scale"] * 72 / options["dpi"]


def image_arguments(options):
    """Translate the dialog values into render_scene_image arguments."""
    names = ("dpi", "background", "text_scale", "show_title", "show_legends", "show_box",
             "shading", "shadows", "occlusion")
    return dict({name: options[name] for name in names}, size=pixel_size(options))


class SceneImageDialog(QDialog):
    def __init__(self, parent=None, options=None):
        super().__init__(parent)
        options = DEFAULTS | (options or {})
        self.setWindowTitle(text("Export image", "Exportar imagen", "Exportar imagem"))
        form = QFormLayout(self)
        self.width_box, self.height_box = QDoubleSpinBox(), QDoubleSpinBox()
        for control in (self.width_box, self.height_box):
            control.setDecimals(2)
            control.setRange(.5, 400.)
        self.unit = QComboBox()
        self.unit.addItem("cm", "cm")
        self.unit.addItem(text("inches", "pulgadas", "polegadas"), "in")
        self.unit.setCurrentIndex(self.unit.findData(options["unit"]))
        self.width_box.setValue(options["width"])
        self.height_box.setValue(options["height"])
        self.last_unit = options["unit"]
        self.dpi = QSpinBox()
        self.dpi.setRange(72, 1200)
        self.dpi.setValue(options["dpi"])
        self.background = QComboBox()
        for label, key in ((text("As in the scene", "Como en la escena", "Como na cena"), "theme"),
                           (text("White", "Blanco", "Branco"), "white"),
                           (text("Transparent", "Transparente", "Transparente"), "transparent")):
            self.background.addItem(label, key)
        self.background.setCurrentIndex(self.background.findData(options["background"]))
        self.text_scale = QSpinBox()
        self.text_scale.setRange(50, 400)
        self.text_scale.setSingleStep(10)
        self.text_scale.setSuffix(" %")
        self.text_scale.setValue(round(options["text_scale"] * 100))
        form.addRow(text("Width", "Ancho", "Largura"), self.width_box)
        form.addRow(text("Height", "Alto", "Altura"), self.height_box)
        form.addRow(text("Unit", "Unidad", "Unidade"), self.unit)
        form.addRow(text("Resolution (DPI)", "Resolución (DPI)", "Resolução (DPI)"), self.dpi)
        form.addRow(text("Background", "Fondo", "Fundo"), self.background)
        form.addRow(text("Text and line size", "Tamaño de textos y líneas", "Tamanho de textos e linhas"),
                    self.text_scale)
        self.checks = {}
        native = native_available()
        for key, label in (
            ("show_title", text("Title", "Título", "Título")),
            ("show_legends", text("Legends", "Leyendas", "Legendas")),
            ("show_box", text("Box, axes and north arrow", "Caja, ejes y flecha norte", "Caixa, eixos e seta norte")),
            ("shading", text("Relief from the main light", "Relieve con la luz principal",
                             "Relevo com a luz principal")),
            ("shadows", text("Cast shadows", "Sombras proyectadas", "Sombras projetadas")),
            ("occlusion", text("Ambient occlusion", "Oclusión ambiental", "Oclusão ambiental")),
        ):
            check = QCheckBox(label)
            check.setChecked(options[key])
            check.toggled.connect(self.refresh)
            form.addRow(check)
            self.checks[key] = check
        self.checks["shading"].setEnabled(native)
        self.checks["occlusion"].setEnabled(native)
        self.native = native
        self.status = QLabel()
        self.status.setWordWrap(True)
        self.status.setMinimumWidth(330)
        form.addRow(self.status)
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        self.buttons.button(QDialogButtonBox.StandardButton.Save).setText(text("Save…", "Guardar…", "Salvar…"))
        self.buttons.button(QDialogButtonBox.StandardButton.Cancel).setText(text("Cancel", "Cancelar", "Cancelar"))
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        form.addRow(self.buttons)
        self.unit.currentIndexChanged.connect(self.convert)
        for control in (self.width_box, self.height_box, self.dpi, self.text_scale):
            control.valueChanged.connect(self.refresh)
        self.refresh()

    def convert(self):
        """Keep the printed size when the unit changes."""
        factor = UNITS[self.unit.currentData()] / UNITS[self.last_unit]
        self.last_unit = self.unit.currentData()
        for control in (self.width_box, self.height_box):
            control.setValue(control.value() * factor)
        self.refresh()

    def options(self):
        return {"width": self.width_box.value(), "height": self.height_box.value(), "unit": self.unit.currentData(),
                "dpi": self.dpi.value(), "background": self.background.currentData(),
                "text_scale": self.text_scale.value() / 100,
                **{key: check.isChecked() for key, check in self.checks.items()}}

    def refresh(self):
        options = self.options()
        width, height = pixel_size(options)
        points = smallest_points(options)
        self.checks["shadows"].setEnabled(self.native and options["shading"])
        lines = [f"{width} × {height} px · " + text("smallest text", "texto menor", "menor texto") + f" {points:.1f} pt"]
        valid = width >= 640 and height >= 480 and max(width, height) <= MAX_SIDE
        if not valid:
            lines.append(text("The image must measure between 640 × 480 and {n} pixels per side.",
                              "La imagen debe medir entre 640 × 480 y {n} píxeles por lado.",
                              "A imagem deve medir entre 640 × 480 e {n} pixels por lado.").format(n=MAX_SIDE))
        elif points < READABLE_POINTS:
            lines.append(text("The text will be hard to read in print.", "El texto será difícil de leer impreso.",
                              "O texto será difícil de ler impresso."))
        if not self.native:
            lines.append(text("Without OpenGL the image uses the simplified drawing.",
                              "Sin OpenGL la imagen usa el dibujo simplificado.",
                              "Sem OpenGL a imagem usa o desenho simplificado."))
        self.status.setText("\n".join(lines))
        self.buttons.button(QDialogButtonBox.StandardButton.Save).setEnabled(valid)
