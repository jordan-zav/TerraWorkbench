"""Find the depth where each drillhole reaches a model threshold."""

from pathlib import Path

import numpy as np
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtWidgets import (
    QAbstractItemView, QApplication, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QHeaderView, QLabel,
    QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout,
)

from ..qgis_plugin.scene_depth import (
    canonical_layer, depth_asset, depth_contexts, has_cells, metres, model_cells, threshold_depths,
)
from ..qgis_plugin.scene_tubes import attribute_names, hole_field
from ..terraworkbench_core.inversion_viewer import format_display
from .host_errors import host_error
from .i18n import text
from .numeric_widgets import CompactDoubleSpinBox


def depth_title():
    return text("Depth to a threshold…", "Profundidad a un umbral…", "Profundidade a um limiar…")


def drillhole_elements(scene):
    """Line elements that are not flight lines."""
    for key, (entry, layer, _) in scene.elements().items():
        context = entry.record.get("context", {}).get(key[1])
        if context and context[2] == "line" and entry.record.get("import_kind") != "flight":
            yield key, entry, layer


def choose_depth(scene):
    dialog = SceneDepthDialog(scene)
    dialog.exec()
    dialog.deleteLater()


class SceneDepthDialog(QDialog):
    def __init__(self, scene):
        super().__init__(scene)
        self.scene, self.results = scene, None
        self.setWindowTitle(depth_title())
        self.setMinimumWidth(620)
        layout = QVBoxLayout(self)
        form = QFormLayout()
        layout.addLayout(form)
        self.holes, self.name, self.model = QComboBox(), QComboBox(), QComboBox()
        self.elements = list(drillhole_elements(scene))
        for index, (_, _, layer) in enumerate(self.elements):
            self.holes.addItem(layer.name(), index)
        self.models = [entry for entry in scene.entries if has_cells(entry.record, entry.model)]
        for index, entry in enumerate(self.models):
            self.model.addItem(scene.label(entry), index)
        self.threshold = CompactDoubleSpinBox()
        self.threshold.setDecimals(6)
        self.threshold.setRange(-1e12, 1e12)
        form.addRow(text("Drillholes", "Sondajes", "Sondagens"), self.holes)
        form.addRow(text("Drillhole label", "Etiqueta del pozo", "Rótulo do furo"), self.name)
        form.addRow(text("Model", "Modelo", "Modelo"), self.model)
        form.addRow(text("Threshold", "Umbral", "Limiar"), self.threshold)
        self.compute = QPushButton(text("Calculate", "Calcular", "Calcular"))
        self.compute.clicked.connect(self.calculate)
        form.addRow(self.compute)
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels([
            text("Drillhole", "Sondaje", "Furo"), text("Along hole", "A lo largo", "Ao longo"),
            text("Vertical", "Vertical", "Vertical"), text("Elevation", "Cota", "Cota"),
            text("Cell height", "Alto de celda", "Altura da célula")])
        self.table.verticalHeader().hide()
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.table)
        self.message = QLabel()
        self.message.setWordWrap(True)
        layout.addWidget(self.message)
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.add = self.buttons.button(QDialogButtonBox.StandardButton.Ok)
        self.add.setText(text("Add to scene", "Agregar a la escena", "Adicionar à cena"))
        self.buttons.button(QDialogButtonBox.StandardButton.Cancel).setText(text("Close", "Cerrar", "Fechar"))
        self.buttons.accepted.connect(self.submit)
        self.buttons.rejected.connect(self.reject)
        layout.addWidget(self.buttons)
        self.holes.currentIndexChanged.connect(self.load_names)
        self.model.currentIndexChanged.connect(self.load_threshold)
        for signal in (self.name.currentIndexChanged, self.threshold.valueChanged):
            signal.connect(self.reset)
        self.load_names()
        self.load_threshold()
        ready = bool(self.elements and self.models)
        self.compute.setEnabled(ready)
        if not ready:
            self.message.setText(text(
                "The scene needs drillhole lines and a model with cells.",
                "La escena requiere líneas de sondajes y un modelo con celdas.",
                "A cena requer linhas de sondagens e um modelo com células."))

    def load_names(self):
        self.name.clear()
        if self.elements:
            key, entry, layer = self.elements[self.holes.currentIndex()]
            names = attribute_names(layer)
            for name in names:
                self.name.addItem(name, name)
            chosen = entry.record.get("tubes", {}).get(key[1], {}).get("label") or hole_field(names)
            self.name.setCurrentIndex(max(0, self.name.findData(chosen)))
        self.reset()

    def load_threshold(self):
        if self.models:
            record = self.models[self.model.currentIndex()].record
            levels = next(iter(record.get("levels", {}).values()), None)
            present = [level["threshold"] for level in levels] if levels else record.get("display_thresholds")
            self.threshold.setSuffix("" if record["units"] in ("", "1") else f' {record["units"]}')
            if present:
                self.threshold.setValue(max(present))
        self.reset()

    def reset(self):
        self.results = None
        self.table.setRowCount(0)
        self.add.setEnabled(False)
        self.message.clear()

    def calculate(self):
        self.reset()
        _, entry, layer = self.elements[self.holes.currentIndex()]
        target = self.models[self.model.currentIndex()]
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            source = canonical_layer(entry.record, layer.customProperty("TerraWorkbench/scenePart"))
            self.results = threshold_depths(source, self.name.currentData(), model_cells(target.record, target.model),
                                            self.threshold.value())
        except (ValueError, RuntimeError) as error:
            self.message.setText(host_error(error))
            return
        finally:
            QApplication.restoreOverrideCursor()
        self.table.setRowCount(len(self.results))
        for row, (hole, found) in enumerate(self.results):
            cells = [hole.name, text("Not reached", "No alcanza", "Não atinge"), "—", "—", "—"] if found is None else [
                hole.name, metres(found.depth, found.cell_height), metres(found.vertical_depth, found.cell_height),
                metres(found.point[2], found.cell_height), f"{found.cell_height:g} m"]
            for column, value in enumerate(cells):
                self.table.setItem(row, column, QTableWidgetItem(value))
        reached = sum(found is not None for _, found in self.results)
        self.message.setText(text(
            "{n} of {t} drillholes reach the threshold. The contact lies on a cell face, so its position depends "
            "on the cell height.",
            "{n} de {t} sondajes alcanzan el umbral. El contacto cae en una cara de celda, por lo que su posición "
            "depende del alto de la celda.",
            "{n} de {t} sondagens atingem o limiar. O contato fica em uma face de célula, portanto sua posição "
            "depende da altura da célula.").format(n=reached, t=len(self.results)))
        self.add.setEnabled(True)

    def submit(self):
        if self.results is None:
            return
        target = self.models[self.model.currentIndex()]
        record = target.record
        contexts = depth_contexts(self.results, self.threshold.value(), record["units"])
        size = marker_size(self.scene.bounds())
        self.scene.view_tools.start_asset_task(depth_title(), depth_asset, contexts,
                                               Path(self.scene.frame_owner.record["path"]).parent, size)
        self.accept()


def marker_size(bounds):
    return float(format_display(np.linalg.norm(np.ptp(bounds, axis=0)) / 90).replace(",", ""))
