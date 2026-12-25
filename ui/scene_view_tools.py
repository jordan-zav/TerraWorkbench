"""View controls shared by the integrated scene entries."""

from dataclasses import asdict
from math import isfinite
from pathlib import Path

from qgis.core import QgsApplication, QgsProject, QgsTask
from qgis.PyQt.QtWidgets import (
    QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout, QInputDialog, QMenu, QPushButton,
)

from ..qgis_plugin.integrated_scene_project import camera_state, restore_camera
from ..qgis_plugin.inversion_scene import DEFAULT_SCENE_LIGHT, set_scene_light
from .host_errors import host_error
from .i18n import text


def presets():
    return (
        (text("Plan", "Planta", "Planta"), 0., 0.),
        (text("N–S profile", "Perfil N–S", "Perfil N–S"), 90., 90.),
        (text("E–W profile", "Perfil E–O", "Perfil L–O"), 90., 0.),
        (text("Oblique", "Oblicua", "Oblíqua"), 62., 32.),
    )


def number_form(parent, title, fields):
    dialog = QDialog(parent)
    dialog.setWindowTitle(title)
    layout = QFormLayout(dialog)
    controls = []
    for label, value, low, high in fields:
        control = QDoubleSpinBox()
        control.setDecimals(6)
        control.setRange(low, high)
        control.setValue(value)
        layout.addRow(label, control)
        controls.append(control)
    buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
    buttons.accepted.connect(dialog.accept)
    buttons.rejected.connect(dialog.reject)
    layout.addRow(buttons)
    return [control.value() for control in controls] if dialog.exec() else None


class SceneViewTools(QPushButton):
    def __init__(self, scene):
        super().__init__(text("View", "Vista", "Vista"), scene)
        self.setToolTip(text("Camera, lighting and scene limits", "Cámara, iluminación y límites de escena",
                             "Câmera, iluminação e limites da cena"))
        self.scene = scene
        self.state = {"views": {}}
        menu = QMenu(self)
        menu.setToolTipsVisible(True)
        menu.aboutToShow.connect(self.populate)
        self.setMenu(menu)

    def restore(self, state):
        self.state.update(state)
        if "light" in state:
            self.set_light(state["light"])

    def populate(self):
        menu = self.menu()
        menu.clear()
        for label, pitch, heading in presets():
            menu.addAction(label, lambda p=pitch, h=heading: self.show_preset(p, h))
        menu.addSeparator()
        for name in self.state["views"]:
            menu.addAction(name.replace("&", "&&"), lambda key=name: self.show_view(self.state["views"][key]))
        menu.addAction(text("Save or replace named view…", "Guardar o reemplazar vista…", "Salvar ou substituir vista…"),
                       self.save_view)
        if self.state["views"]:
            menu.addAction(text("Delete named view…", "Quitar vista guardada…", "Remover vista salva…"), self.remove_view)
        menu.addSeparator()
        menu.addAction(text("Clip box extents…", "Extensión de caja de recorte…", "Extensão da caixa de recorte…"),
                       self.edit_clip_box)
        if self.state.get("clip_box") is not None:
            menu.addAction(text("Disable clip box", "Desactivar caja de recorte", "Desativar caixa de recorte"),
                           lambda: self.set_clip_box(None))
        menu.addAction(text("Main light…", "Luz principal…", "Luz principal…"), self.edit_light)
        if self.scene.selected_surface() is not None:
            menu.addAction(text("Surface Z offset…", "Desplazamiento Z de superficie…",
                                "Deslocamento Z da superfície…"), self.edit_surface_offset)
        if self.scene.selected_points() is not None:
            menu.addAction(text("Scale points by attribute…", "Escalar puntos por atributo…",
                                "Escalar pontos por atributo…"), self.edit_point_scale)
        scale = menu.addAction(text("Use project Z scale", "Usar escala Z del proyecto", "Usar escala Z do projeto"),
                               self.scene.choose_project_exaggeration)
        scale.setEnabled(bool(self.scene.entries))
        menu.addAction(text("Advanced limits", "Límites avanzados", "Limites avançados"),
                       self.scene.toggle_advanced_limits)
        for action in menu.actions():
            action.setToolTip(action.text())

    def animate(self):
        from .scene_animation import choose_animation

        choose_animation(self.scene)

    def create_fault(self):
        from qgis.core import QgsVectorLayer, QgsWkbTypes
        from ..qgis_plugin.scene_context import vector_context
        from ..qgis_plugin.scene_faults import fault_asset

        title = text("Create fault ribbon", "Crear cinta de falla", "Criar faixa de falha")
        lines = {f"{layer.name()} · {i}": layer
                 for i, layer in enumerate(QgsProject.instance().mapLayers().values(), 1)
                 if isinstance(layer, QgsVectorLayer) and layer.geometryType() == QgsWkbTypes.GeometryType.LineGeometry
                 and layer.customProperty("TerraWorkbench/scenePart")
                 not in {"mesh_box", "mesh_ticks", "north_arrow", "cage_labels"}}
        if not lines:
            self.scene.render_error(text("Load a line layer first.", "Se requiere una capa de líneas en el proyecto.",
                                         "Carregue primeiro uma camada de linhas."))
            return
        choice, accepted = QInputDialog.getItem(self, title, text("Fault trace", "Traza de falla", "Traço da falha"),
                                                 list(lines), editable=False)
        if not accepted:
            return
        layer = lines[choice]
        low, high = self.scene.bounds()
        fields = [
            (text("Dip (°)", "Buzamiento (°)", "Mergulho (°)"), 70., 1., 90.),
            (text("Dip direction (°)", "Dirección del buzamiento (°)", "Direção do mergulho (°)"), 90., 0., 360.),
            (text("Vertical depth (m)", "Profundidad vertical (m)", "Profundidade vertical (m)"),
             max(1., (high[2] - low[2]) / 2), .001, 1e7),
        ]
        has_z = QgsWkbTypes.hasZ(layer.wkbType())
        if not has_z:
            fields.append((text("Trace elevation (m)", "Cota de la traza (m)", "Cota do traço (m)"),
                           high[2], -1e7, 1e7))
        values = number_form(self, title, fields)
        if values is None:
            return
        owner = self.scene.frame_owner
        path = Path(owner.record["path"]).parent
        try:
            context = vector_context(layer, self.scene.canvas.mapSettings().crs(),
                                     fixed_z=None if has_z else values[3], limit=1200 if self.scene.safe_mode else 6000)
        except (ValueError, RuntimeError) as error:
            self.scene.render_error(host_error(error))
            return
        import numpy as np

        pivot = float(layer.customProperty("TerraWorkbench/zPivot", 0.))
        ve = float(layer.customProperty("TerraWorkbench/verticalExaggeration", 1.))
        traces = [np.array(row[0]) for row in context.records]
        for trace in traces:
            trace[:, 2] = pivot + (trace[:, 2] - pivot) / ve
        self.start_asset_task(title, fault_asset, layer.name(), path, traces, *values[:3])

    def edit_point_scale(self):
        from ..qgis_plugin.scene_point_scale import numeric_fields

        selected = self.scene.selected_points()
        if selected is None:
            return
        key, layer = selected
        fields = numeric_fields(layer)
        if not fields:
            return
        fixed = text("Fixed size", "Tamaño fijo", "Tamanho fixo")
        name, accepted = QInputDialog.getItem(self, layer.name(), text("Size attribute", "Atributo de tamaño",
                                                                       "Atributo de tamanho"),
                                               [fixed, *fields], editable=False)
        if not accepted:
            return
        if name == fixed:
            self.scene.set_point_size(key, None)
            return
        maximum = max(1., float((self.scene.bounds()[1] - self.scene.bounds()[0]).max()) / 8)
        fields = [(text("Small size (m)", "Tamaño menor (m)", "Tamanho menor (m)"), maximum / 10, .001, maximum),
                  (text("Large size (m)", "Tamaño mayor (m)", "Tamanho maior (m)"), maximum / 3, .001, maximum)]
        sizes = number_form(self, layer.name(), fields)
        if sizes is not None:
            self.scene.set_point_size(key, [name, *sorted(sizes)])

    def place_map(self):
        from ..qgis_plugin.scene_planar import planar_asset
        from .scene_map_dialog import SceneMapDialog, map_title

        dialog = SceneMapDialog(self.scene)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            source, destination, placement = dialog.result_map
            ramp = next((entry.record["drape_state"] for entry in self.scene.entries
                         if entry.record.get("drape_state") and entry.source and entry.source == Path(source)), None)
            if ramp:
                placement["color_state"] = asdict(ramp)
            self.start_asset_task(map_title(), planar_asset, source, destination, placement)
        dialog.deleteLater()

    def start_asset_task(self, title, build, *args, native_layer=None):
        scene = self.scene
        if scene.import_task is not None or scene.closing:
            scene.render_error(text("An import is already running.", "Ya hay una importación en curso.",
                                    "Já existe uma importação em andamento."))
            return
        owner = scene.frame_owner
        metadata = dict(crs=scene.canvas.mapSettings().crs().toWkt(), ve=owner.record["exaggeration"],
                        pivot=owner.record["pivot"], vertical=getattr(owner, "asset", {}).get("vertical", "unknown"))
        native_id = native_layer.id() if native_layer is not None else None

        def run(task):
            return build(*args, metadata, cancel=task.isCanceled)

        def finished(error, result=None):
            scene.import_task = None
            if not scene.alive or scene.closing or task.isCanceled():
                return
            if error is not None:
                scene.render_error(host_error(error))
            else:
                def publish():
                    updated = type(scene).add_asset(scene.iface, result)
                    if native_id is not None:
                        layers = updated.entries[-1].layers
                        key = "TerraWorkbench/elevationSource"
                        for layer in layers:
                            layer.setCustomProperty(key, native_id)
                        for canvas in scene.iface.mapCanvases3D():
                            if canvas is not scene.canvas:
                                settings = canvas.mapSettings()
                                previous = [layer for layer in settings.layers() if layer.id() != native_id
                                            and layer.customProperty(key) != native_id]
                                settings.setLayers([*layers, *previous])

                scene.defer("publish scene geometry", publish)

        task = QgsTask.fromFunction(title, run, on_finished=finished)
        scene.import_task = task
        QgsApplication.taskManager().addTask(task)

    def edit_surface_offset(self):
        key = self.scene.selected_surface()
        if key is None:
            return
        offset = self.scene.options.get(key, {}).get("z_offset", 0.)
        label = text("Vertical offset (m)", "Desplazamiento vertical (m)", "Deslocamento vertical (m)")
        values = number_form(self, label, [(label, offset, -1e7, 1e7)])
        if values is not None:
            self.scene.set_surface_offset(key, values[0])

    def edit_light(self):
        current = self.state.get("light", DEFAULT_SCENE_LIGHT)
        fields = (
            (text("Azimuth (°)", "Azimut (°)", "Azimute (°)"), current[0], 0., 360.),
            (text("Elevation (°)", "Altura (°)", "Altura (°)"), current[1], 0., 90.),
            (text("Intensity", "Intensidad", "Intensidade"), current[2], 0., 2.),
        )
        values = number_form(self, text("Main light", "Luz principal", "Luz principal"), fields)
        if values is not None:
            self.set_light(values)

    def set_light(self, light):
        if len(light) != 3 or not all(0 <= val <= maximum for val, maximum in zip(light, (360, 90, 2))):
            raise ValueError(text("Invalid light settings.", "Ajustes de luz inválidos.", "Configuração de luz inválida."))
        if self.scene.defer("main light", lambda: self.set_light(light)):
            return
        set_scene_light(self.scene.canvas.mapSettings(), light)
        self.state["light"] = light
        self.changed()

    def edit_clip_box(self):
        limits = self.state.get("clip_box") or self.scene.bounds().tolist()
        fields = [(f"{axis} {edge}", value, -1e12, 1e12)
                  for edge, row in zip(("min", "max"), limits) for axis, value in zip("XYZ", row)]
        values = number_form(self, text("Clip box (model coordinates)", "Caja de recorte (coordenadas del modelo)",
                                        "Caixa de recorte (coordenadas do modelo)"), fields)
        if values is not None:
            try:
                self.set_clip_box([values[:3], values[3:]])
            except ValueError as error:
                self.scene.render_error(str(error))

    def set_clip_box(self, bounds):
        if bounds is not None and (len(bounds) != 2 or any(len(row) != 3 for row in bounds) or
                                   any(not isfinite(a) or not isfinite(b) or a >= b for a, b in zip(*bounds))):
            raise ValueError(text("Each minimum must be below its maximum.", "Cada mínimo debe ser menor que su máximo.",
                                  "Cada mínimo deve ser menor que seu máximo."))
        if self.scene.defer("clip box", lambda: self.set_clip_box(bounds)):
            return
        self.state["clip_box"] = bounds
        self.scene.refresh_layers()

    def show_preset(self, pitch, heading):
        self.show_view([*camera_state(self.scene.canvas)[:2], pitch, heading])

    def show_view(self, pose):
        if self.scene.defer("camera view", lambda: self.show_view(pose)):
            return
        restore_camera(self.scene.canvas, pose)
        self.changed()

    def save_view(self):
        name, accepted = QInputDialog.getText(self, self.text(), text("View name", "Nombre de vista", "Nome da vista"))
        if accepted and name.strip():
            self.edit_view(name.strip(), camera_state(self.scene.canvas))

    def remove_view(self):
        name, accepted = QInputDialog.getItem(self, self.text(), text("View name", "Nombre de vista", "Nome da vista"),
                                              list(self.state["views"]), editable=False)
        if accepted:
            self.edit_view(name, None)

    def edit_view(self, name, pose):
        if self.scene.defer(("named view", name), lambda: self.edit_view(name, pose)):
            return
        if pose is None:
            self.state["views"].pop(name, None)
        else:
            self.state["views"][name] = pose
        self.changed()

    def changed(self):
        QgsProject.instance().setDirty(True)
        self.scene.checkpoint()
