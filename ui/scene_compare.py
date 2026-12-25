"""Choose the thresholds or models of a comparison figure."""

from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtWidgets import (
    QComboBox, QDialog, QDialogButtonBox, QFormLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem,
)

from ..qgis_plugin.scene_compare import (
    MAX_PANELS, check_panels, is_model, model_panels, render_comparison, scene_part, threshold_panels,
)
from ..qgis_plugin.scene_levels import LEVEL_PARTS, current_levels
from ..terraworkbench_core.inversion_viewer import format_display
from .i18n import inversion_scene_part_label, text


def compare_title():
    return text("Export comparison (PNG)…", "Exportar comparación (PNG)…", "Exportar comparação (PNG)…")


class SceneCompareDialog(QDialog):
    def __init__(self, scene):
        super().__init__(scene)
        self.scene = scene
        self.setWindowTitle(text("Export comparison", "Exportar comparación", "Exportar comparação"))
        self.setMinimumWidth(440)
        form = QFormLayout(self)
        visible = set(scene.canvas.tw_visible_layers)
        shown = {key: (entry, layer) for key, (entry, layer, display) in scene.elements().items()
                 if key[1] in LEVEL_PARTS and is_model(entry.record) and scene.box_layers.get(key, display) in visible}
        self.elements = list(shown.items())
        self.entries = [entry for entry in scene.entries if any(entry is owner for owner, _ in shown.values())]
        self.mode = QComboBox()
        self.mode.addItem(text("Thresholds of one model", "Umbrales de un modelo", "Limiares de um modelo"), "levels")
        self.mode.addItem(text("Several models", "Varios modelos", "Vários modelos"), "models")
        form.addRow(text("Compare", "Comparar", "Comparar"), self.mode)
        self.element = QComboBox()
        for index, (key, (entry, _)) in enumerate(self.elements):
            self.element.addItem(f"{scene.label(entry)} · {inversion_scene_part_label(key[1])}", index)
        form.addRow(text("Model", "Modelo", "Modelo"), self.element)
        self.thresholds = QLineEdit()
        form.addRow(text("Thresholds (2 to 4, separated by semicolons)", "Umbrales (de 2 a 4, separados por punto y coma)",
                         "Limiares (de 2 a 4, separados por ponto e vírgula)"), self.thresholds)
        self.models = QListWidget()
        for index, entry in enumerate(self.entries):
            item = QListWidgetItem(scene.label(entry))
            item.setData(Qt.ItemDataRole.UserRole, index)
            item.setCheckState(Qt.CheckState.Checked if index < MAX_PANELS else Qt.CheckState.Unchecked)
            self.models.addItem(item)
        self.models.setMaximumHeight(130)
        form.addRow(text("Visible models (2 to 4)", "Modelos visibles (de 2 a 4)", "Modelos visíveis (de 2 a 4)"),
                    self.models)
        note = QLabel(text("All views use the current camera and the same colour scale.",
                           "Todas las vistas usan la cámara actual y la misma escala de color.",
                           "Todas as vistas usam a câmera atual e a mesma escala de cores."))
        note.setWordWrap(True)
        form.addRow(note)
        self.message = QLabel()
        self.message.setWordWrap(True)
        form.addRow(self.message)
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.buttons.button(QDialogButtonBox.StandardButton.Ok).setText(text("Continue…", "Continuar…", "Continuar…"))
        self.buttons.button(QDialogButtonBox.StandardButton.Cancel).setText(text("Cancel", "Cancelar", "Cancelar"))
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        form.addRow(self.buttons)
        self.element.currentIndexChanged.connect(self.propose)
        self.mode.currentIndexChanged.connect(self.refresh)
        self.thresholds.textChanged.connect(self.refresh)
        self.models.itemChanged.connect(self.refresh)
        self.propose()

    def propose(self):
        """Start from the thresholds on screen and fill up to three."""
        if self.elements:
            key, (entry, layer) = self.elements[self.element.currentIndex()]
            values = [level["threshold"] for level in current_levels(entry.record, key[1], layer)][:MAX_PANELS]
            top = layer.maximumValue(layer.fields().indexFromName("value"))
            if len(values) == 1 and top is not None and float(top) > values[0]:
                step = (float(top) - values[0]) / 3
                values += [float(f"{values[0] + step * index:.2g}") for index in (1, 2)]
            self.thresholds.setText("; ".join(format_display(value, trailing=False) for value in dict.fromkeys(values)))
        self.refresh()

    def levels(self):
        return [float(value) for value in self.thresholds.text().split(";") if value.strip()]

    def chosen(self):
        items = (self.models.item(index) for index in range(self.models.count()))
        return [self.entries[item.data(Qt.ItemDataRole.UserRole)] for item in items
                if item.checkState() == Qt.CheckState.Checked]

    def refresh(self):
        single = self.mode.currentData() == "levels"
        self.element.setEnabled(single)
        self.thresholds.setEnabled(single)
        self.models.setEnabled(not single)
        message = ""
        if not self.elements:
            message = text("The scene has no visible model.", "La escena no tiene ningún modelo visible.",
                           "A cena não tem nenhum modelo visível.")
        else:
            try:
                check_panels(len(set(self.levels())) if single else len(self.chosen()))
            except ValueError as error:
                message = (str(error) if not single or "float" not in str(error) else
                           text("Enter numbers separated by semicolons.", "Los umbrales deben ser números separados por punto y coma.",
                                "Informe números separados por ponto e vírgula."))
        self.message.setText(message)
        self.buttons.button(QDialogButtonBox.StandardButton.Ok).setEnabled(not message)

    def panels(self):
        """Build the views from what the scene shows now."""
        scene, entries = self.scene, self.scene.image_entries()
        if self.mode.currentData() == "models":
            chosen = self.chosen()
            return model_panels(entries, [entry.record for entry in chosen], [scene.label(entry) for entry in chosen])
        key, (entry, source) = self.elements[self.element.currentIndex()]
        shown = next(layer for record, _, layers in entries if record is entry.record for layer in layers
                     if scene_part(layer) == key[1])
        # The scene frame can stand in for the model; the geometry needs the original.
        entries = [(record, entry.model if record is entry.record else model, layers) for record, model, layers in entries]
        return threshold_panels(entries, entry.record, shown, self.levels(), source=source,
                                clip=lambda layer: scene.clip_display(key, entry, layer))


def comparison(scene, panels, **options):
    """Render the views with the camera and lights of the open scene."""
    from ..qgis_plugin.inversion_scene import scene_image_parameters

    (record, model, _, pose, origin, fov), view = scene_image_parameters(scene.canvas)
    view.pop("entries")
    return render_comparison(panels, record, model, pose, origin, fov, settings=scene.canvas.mapSettings(),
                             **view, **options)
