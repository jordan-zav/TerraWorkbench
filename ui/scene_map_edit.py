"""Rebuild a raster element in place after changing its map settings."""

from pathlib import Path
from types import SimpleNamespace

import numpy as np
from qgis.core import QgsApplication, QgsPathResolver, QgsProject, QgsTask
from qgis.PyQt.QtWidgets import QDialog, QDialogButtonBox, QLabel, QVBoxLayout

from ..qgis_plugin.integrated_scene_project import project_group, unpack_record
from ..qgis_plugin.inversion_scene import load_scene, retire_scene_layers
from ..qgis_plugin.scene_planar import planar_asset
from .host_errors import host_error
from .i18n import text
from .scene_map_dialog import MapPlacement


class EditMapDialog(QDialog):
    def __init__(self, scene, entry):
        super().__init__(scene)
        self.setWindowTitle(text("Raster map settings", "Ajustes del mapa ráster", "Configurações do mapa raster"))
        settings = entry.record["map_placement"]
        self.placement = MapPlacement(scene, scene.canvas.mapSettings().crs(), entry.source,
                                      product=settings.get("product"), raster=True, units=settings.get("units", ""))
        self.placement.restore(settings)
        layout = QVBoxLayout(self)
        layout.addWidget(self.placement)
        self.message = QLabel()
        self.message.setWordWrap(True)
        layout.addWidget(self.message)
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.buttons.button(QDialogButtonBox.StandardButton.Ok).setText(text("Apply", "Aplicar", "Aplicar"))
        self.buttons.button(QDialogButtonBox.StandardButton.Cancel).setText(text("Cancel", "Cancelar", "Cancelar"))
        self.buttons.accepted.connect(self.submit)
        self.buttons.rejected.connect(self.reject)
        layout.addWidget(self.buttons)
        self.result_settings = {key: value for key, value in settings.items() if key in {"title", "rendered", "color_state"}}
        self.resize(480, self.sizeHint().height())

    def submit(self):
        try:
            self.result_settings.update(self.placement.options())
            if self.result_settings.get("rendered"):
                self.result_settings["use_extent"] = True
            self.accept()
        except (ValueError, RuntimeError) as error:
            self.message.setText(host_error(error))


def edit_map(scene, key, entry):
    if scene.import_task is not None:
        scene.render_error(text("An import is already running.", "Ya hay una importación en curso.",
                                "Já existe uma importação em andamento."))
        return
    dialog = EditMapDialog(scene, entry)
    if dialog.exec() != QDialog.DialogCode.Accepted:
        dialog.deleteLater()
        return
    settings = dialog.result_settings
    caption = dialog.windowTitle()
    dialog.deleteLater()
    source, destination = entry.source, Path(entry.record["path"]).parent
    config = dict(crs=entry.model.crs, pivot=entry.record["pivot"], ve=entry.record["exaggeration"],
                  vertical=entry.asset["vertical"])
    project = QgsProject.instance()

    def run(task):
        return planar_asset(source, destination, settings, config, cancel=task.isCanceled)

    def publish(packed):
        if entry not in scene.entries:
            return
        record = unpack_record(packed["record"], QgsPathResolver())
        model = SimpleNamespace(bounds=np.asarray(packed["bounds"]), crs=packed["crs"], metadata={})
        group = project_group()
        old = entry.layers
        layers = load_scene(record, model, group)
        scene.before_edit(("raster map", key))
        was_published = any(layer.customProperty("TerraWorkbench/publishedToProject", False) for layer in old)
        for layer in layers:
            group.findLayer(layer.id()).setItemVisibilityChecked(was_published)
            layer.setCustomProperty("TerraWorkbench/publishedToProject", was_published)
            layer.setCustomProperty("TerraWorkbench/importKind", record["import_kind"])
            layer.setCustomProperty("TerraWorkbench/units", record["units"])
            layer.setCustomProperty("TerraWorkbench/verticalReference", packed["vertical"])
        entry.asset, entry.model, entry.record, entry.layers = packed, model, record, layers
        scene.apply_opacity_options(entry)
        scene.refresh_layers()
        retire_scene_layers(scene.canvas, old)
        project.setDirty(True)

    def finished(error, packed=None):
        project.aboutToBeCleared.disconnect(task.cancel)
        scene.import_task = None
        if scene.closing or not scene.alive or task.isCanceled():
            return
        if error is not None:
            scene.render_error(host_error(error))
        elif not scene.defer(("edit raster", key), lambda: publish(packed)):
            publish(packed)

    task = QgsTask.fromFunction(caption, run, on_finished=finished)
    project.aboutToBeCleared.connect(task.cancel)
    scene.import_task = task
    QgsApplication.taskManager().addTask(task)
