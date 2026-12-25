"""Compose independent inversion controls on one native QGIS 3D canvas."""

from dataclasses import asdict
from pathlib import Path
from types import SimpleNamespace
import math
import uuid
from time import monotonic, sleep

import numpy as np
from qgis.core import (
    QgsApplication, QgsCoordinateReferenceSystem, QgsPathResolver, QgsProject, QgsRectangle, QgsTask, QgsVector3D,
)
from qgis.PyQt import sip
from qgis.PyQt.QtCore import QEvent, QEventLoop, QSignalBlocker, Qt
from qgis.PyQt.QtGui import QColor, QPixmap
from qgis.PyQt.QtWidgets import (
    QApplication, QDockWidget, QHBoxLayout, QInputDialog, QLabel, QMessageBox, QPushButton,
    QDialog, QScrollArea, QSizePolicy, QSlider, QStackedWidget, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget,
)

from ..qgis_plugin.integrated_scene_project import (
    MODEL_PARTS, active_scene, camera_state, pack_record, project_exaggerations, project_group,
    restore_camera, unpack_record,
)
from ..qgis_plugin.inversion_cartography import CAGE_PARTS, apply_scene_theme, scene_frame
from ..qgis_plugin.inversion_scene import (
    build_display_record, camera_controller, load_scene, open_canvas, restyle_scene_layer, retire_scene_layers, scene_color_state,
    set_scene_layer_opacity,
)
from ..terraworkbench_core.inversion_viewer import ColorState, load_inversion_result
from ..qgis_plugin.scene_render_queue import MAX_LAYERS, MAX_TRIANGLES, SAFE_LAYERS, SAFE_TRIANGLES, SceneRenderQueue
from ..qgis_plugin.scene_texture import NativeDrapeTextures
from ..qgis_plugin.scene_session import SceneSession
from ..qgis_plugin.scene_levels import LEVEL_PARTS
from ..qgis_plugin.scene_tubes import set_tube_settings
from ..qgis_plugin.scene_element_style import STYLE_KEY, set_element_style
from .host_errors import host_error
from .i18n import inversion_property_label, inversion_scene_part_label, text, translate
from .numeric_widgets import CompactDoubleSpinBox
from .inversion_3d import SceneControls
from .inversion_3d_context import ContextDialog, ContextSelection
from .inversion_review import ColorBar
from .scene_element_style import ElementStyleDialog
from .scene_panel_actions import add_scene_actions
from .scene_view_tools import SceneViewTools


class SceneAsset(QWidget):
    """Controls for a durable imported dataset with fixed display geometry."""

    def __init__(self, packed, model, record, layers, scene):
        super().__init__()
        self.asset = packed
        self.scene = scene
        self.model, self.record, self.layers = model, record, layers
        self.source = Path(packed["source"])
        self.task = None
        layout = QVBoxLayout(self)
        route = str(self.source)
        label = QLabel(route.replace("\\", "\\\u200b").replace("/", "/\u200b"))
        label.setTextFormat(Qt.TextFormat.PlainText)
        label.setWordWrap(True)
        label.setToolTip(route)
        label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Minimum)
        layout.addWidget(label)
        from .scene_drop_dialog import vertical_labels

        layout.addWidget(QLabel(vertical_labels()[packed["vertical"]]))
        units = record["units"]
        layout.addWidget(QLabel(f'{units} · {record["exaggeration"]:g}×' if units not in ("", "1")
                                else f'{record["exaggeration"]:g}×'))
        if "block_range" in record:
            low, high = record["block_range"]
            cutoff = CompactDoubleSpinBox()
            span = abs(high - low)
            digits = 3 - math.floor(math.log10(span)) if span > 0 else 3
            cutoff.setDecimals(min(12, max(1, digits)))
            cutoff.setRange(low, high)
            if span > 0:
                cutoff.setSingleStep(span / 100.0)
            cutoff.setValue(record.get("block_threshold", low))
            cutoff.setKeyboardTracking(False)
            layout.addWidget(QLabel(text("Show cells ≥", "Mostrar celdas ≥", "Mostrar células ≥")))
            layout.addWidget(cutoff)
            cutoff.valueChanged.connect(self.set_block_threshold)
            if cutoff.value() != low:
                self.set_block_threshold(cutoff.value())
        layout.addStretch()

    def set_block_threshold(self, value):
        if self.scene.defer(("block threshold", id(self)), lambda: self.set_block_threshold(value)):
            return
        self.record["block_threshold"] = value
        for layer in self.layers:
            if layer.customProperty("TerraWorkbench/scenePart") == "blocks":
                layer.setSubsetString(f'"value" >= {value:.17g}')
                layer.trigger3DUpdate()
        self.scene.refresh_layers(tree=False)


def scene_title():
    return text("Integrated 3D scene", "Escena 3D integrada", "Cena 3D integrada")


def model_crs_error():
    return text("The inversions use different CRS. Reproject the model before adding it.",
                "Las inversiones deben compartir el mismo CRS. El modelo requiere reproyección antes de incorporarse.",
                "As inversões usam SRC diferentes. Reprojete o modelo antes de adicioná-lo.")


class IntegratedScene(QDockWidget):
    """One project scene. Source layers are durable and cuts are regenerated."""

    def __init__(self, parent, record, model, layers, canvas, iface):
        super().__init__(scene_title(), parent)
        self.canvas, self.iface = canvas, iface
        canvas.tw_visible_layers = layers[:]
        self.entries, self.options, self.order = [], {}, []
        self.frame, self.frame_bounds = {}, None
        self.frame_transform = None
        self.old_frames = []
        self.tube_layers, self.level_layers = {}, {}
        self.box_layers = {}
        self.alive, self.tool = True, None
        self.restoring = False
        self.import_task = None
        self.animation = None
        self.last_camera = camera_state(canvas)
        self.session = canvas.tw_scene_session
        self.safe_mode = canvas.tw_safe_mode
        self.advanced_limits = False
        self.closing = False
        self.fit_pending = False
        self.render_queue = SceneRenderQueue(canvas, self.render_error, self.before_edit, self)
        self.native_textures = NativeDrapeTextures(canvas, self.render_queue)
        camera_controller(canvas).cameraChanged.connect(self.remember_camera)
        canvas.destroyed.connect(self.native_closed)
        parent.installEventFilter(self)
        QgsApplication.instance().aboutToQuit.connect(self.shutdown)
        self.setObjectName("TerraWorkbenchIntegratedScene")
        self.setMinimumWidth(410)
        content = QWidget()
        layout = QVBoxLayout(content)
        tree_panel = QWidget()
        tree_layout = QVBoxLayout(tree_panel)
        tree_layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(tree_panel, 2)
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels([text("Scene element", "Elemento de escena", "Elemento da cena")])
        row_height = self.tree.fontMetrics().height() + 4
        header_height = self.tree.header().sizeHint().height()
        self.tree.setMinimumHeight(header_height + 7 * row_height + 2 * self.tree.frameWidth())
        self.tree.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.tree.setTextElideMode(Qt.TextElideMode.ElideRight)
        self.tree.itemChanged.connect(self.toggle_item)
        self.tree.itemSelectionChanged.connect(self.select_entry)
        tree_layout.addWidget(self.tree, 1)
        self.empty = QLabel(text("Drop files here or use Add.", "Arrastra archivos aquí o usa Agregar.",
                                 "Arraste arquivos para cá ou use Adicionar."))
        self.empty.setWordWrap(True)
        tree_layout.addWidget(self.empty)
        row = QHBoxLayout()
        self.opacity_label = QLabel(translate("Opacity (%)"))
        self.opacity_slider = QSlider(Qt.Orientation.Horizontal)
        self.opacity_slider.setAccessibleName(translate("Opacity (%)"))
        self.opacity_slider.setToolTip(text("Selected element opacity", "Opacidad del elemento seleccionado",
                                            "Opacidade do elemento selecionado"))
        self.opacity_slider.setRange(0, 100)
        self.opacity_slider.setTracking(False)
        self.opacity_slider.valueChanged.connect(self.change_opacity)
        self.opacity_value = QLabel("100%")
        for widget in (self.opacity_label, self.opacity_slider, self.opacity_value):
            row.addWidget(widget)
        for label, tip, action in ((text("Remove", "Quitar", "Remover"),
                                    text("Remove selected asset", "Quitar el conjunto seleccionado",
                                         "Remover o conjunto selecionado"), self.remove_entry),
                                   ("↑", text("Move up", "Subir", "Mover para cima"), lambda: self.move(-1)),
                                   ("↓", text("Move down", "Bajar", "Mover para baixo"), lambda: self.move(1))):
            button = QPushButton(label)
            button.setToolTip(tip)
            button.clicked.connect(action)
            row.addWidget(button)
        tree_layout.addLayout(row)
        self.add_button = QPushButton(text("Add to scene", "Agregar a la escena", "Adicionar à cena"))
        self.add_button.setToolTip(text("Choose files to import", "Elegir archivos para importar",
                                        "Escolher arquivos para importar"))
        self.add_button.clicked.connect(self.choose_files)
        self.legends = QVBoxLayout()
        layout.addLayout(self.legends)
        self.project_button = QPushButton(text("Add to 3D project", "Agregar al proyecto 3D", "Adicionar ao projeto 3D"))
        self.project_button.setToolTip(text("Publish scene layers to the current project",
                                            "Incorporar las capas de la escena al proyecto actual",
                                            "Incorporar as camadas da cena ao projeto atual"))
        self.project_button.clicked.connect(self.add_to_project)
        project_row = QHBoxLayout()
        project_row.addWidget(self.add_button)
        project_row.addStretch()
        project_row.addWidget(self.project_button)
        layout.addLayout(project_row)
        self.view_tools = SceneViewTools(self)
        add_scene_actions(layout, self)
        self.status = QLabel()
        self.status.setWordWrap(True)
        self.status.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Minimum)
        layout.addWidget(self.status)
        self.vertical_status = QLabel()
        self.vertical_status.setWordWrap(True)
        self.vertical_status.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Minimum)
        self.vertical_status.hide()
        layout.addWidget(self.vertical_status)
        self.stack = QStackedWidget()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setWidget(self.stack)
        scroll.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Ignored)
        scroll.setMinimumHeight(145)
        layout.insertWidget(1, scroll, 1)
        self.setFocusProxy(self.tree)
        self.setWidget(content)
        parent.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self)
        self.show()
        parent.resizeDocks([self], [470], Qt.Orientation.Horizontal)
        for target in (self, self.empty, self.tree, self.tree.viewport(), canvas):
            if hasattr(target, "setAcceptDrops"):
                target.setAcceptDrops(True)
            target.installEventFilter(self)
        from qgis.utils import isPluginLoaded

        if isPluginLoaded("Qgis2threejs") or isPluginLoaded("qgis2threejs"):
            self.iface.messageBar().pushWarning("TerraWorkbench", text(
                "Qgis2threejs previews can conflict with open QGIS 3D views.",
                "La vista previa de Qgis2threejs puede entrar en conflicto con vistas 3D de QGIS abiertas.",
                "A prévia do Qgis2threejs pode entrar em conflito com vistas 3D do QGIS abertas.",
            ))

    def defer(self, key, operation):
        if self.restoring or self.render_queue.applying:
            return False
        if not self.closing and self.alive:
            self.render_queue.submit(key, operation)
        return True

    def render_error(self, message):
        self.status.setText(message)
        self.status.setToolTip(message)

    def checkpoint(self):
        if self.entries:
            self.session.checkpoint(self.scene_state(QgsPathResolver(), self.last_camera))

    def before_edit(self, key):
        self.checkpoint()
        self.session.log(str(key[0] if isinstance(key, tuple) else key), layers=len(self.canvas.tw_visible_layers),
                         safe=self.safe_mode)

    def copy_diagnostics(self):
        surface = self.canvas.format()
        self.session.log("graphics", gl_surface=[surface.majorVersion(), surface.minorVersion()],
                         samples=surface.samples())
        QApplication.clipboard().setText(self.session.report())
        self.status.setText(text("3D diagnostics copied to the clipboard.",
                                 "Diagnóstico 3D copiado al portapapeles.",
                                 "Diagnóstico 3D copiado para a área de transferência."))

    def toggle_advanced_limits(self):
        if self.safe_mode:
            return
        if not self.advanced_limits and QMessageBox.question(self, scene_title(), text(
            "Double the display limits? This can increase GPU memory use and make QGIS unstable.",
            "¿Duplicar los límites de visualización? Puede aumentar el uso de memoria de GPU y causar inestabilidad.",
            "Dobrar os limites de exibição? Isso pode aumentar o uso de memória da GPU e causar instabilidade.",
        )) != QMessageBox.StandardButton.Yes:
            return
        self.advanced_limits = not self.advanced_limits
        self.refresh_layers()

    def choose_files(self):
        from .scene_drop_dialog import choose_scene_files

        choose_scene_files(self.iface, self)

    @classmethod
    def add_asset(cls, iface, packed, *, layers=None, entry_id=None, restoring=False, safe=False):
        from ..qgis_plugin.scene_drop_import import assign_mesh_color, name_asset_legend

        scene = cls.current(iface)
        resolver = QgsProject.instance().pathResolver() if restoring else QgsPathResolver()
        record = unpack_record(packed["record"], resolver)
        name_asset_legend(record, packed["source"])
        entries = scene.entries if scene is not None else ()
        recolored = assign_mesh_color(record, (entry.record for entry in entries))
        model = SimpleNamespace(bounds=np.asarray(packed["bounds"]), crs=packed["crs"], metadata={})
        group = project_group()
        if layers is None:
            if packed.get("cloud"):
                from .scene_drop_dialog import open_cloud

                layers = [open_cloud(packed, group)]
            else:
                layers = load_scene(record, model, group, voxel_size=record.get("controls", {}).get("voxel_size", 6.))
            for layer in layers:
                group.findLayer(layer.id()).setItemVisibilityChecked(False)
        elif recolored:
            for layer in layers:
                if layer.customProperty("TerraWorkbench/scenePart") == "isosurfaces":
                    restyle_scene_layer(layer, record["color_state"])
        if scene is None:
            canvas = cls.open(iface, model, record, safe=safe)
            scene = canvas.tw_legend
            scene.restoring = restoring
            iface.mainWindow().tw_integrated_scene = scene
        entry = SceneAsset(packed, model, record, layers, scene)
        entry.scene_id = entry_id or uuid.uuid4().hex
        scene.entries.append(entry)
        if len(scene.entries) == 1:
            scene.frame_owner = entry
        scene.stack.addWidget(entry)
        scene.stack.setCurrentWidget(entry)
        for layer in layers:
            layer.setCustomProperty("TerraWorkbench/verticalReference", packed["vertical"])
            layer.setCustomProperty("TerraWorkbench/units", record["units"])
            layer.setCustomProperty("TerraWorkbench/importKind", record.get("import_kind", ""))
        if not restoring:
            for layer in layers:
                part = layer.customProperty("TerraWorkbench/scenePart")
                if style := record.get("element_styles", {}).get(part):
                    scene.options[entry.scene_id, part] = {"style": dict(style)}
                    set_element_style(layer, style, record, model)
            scene.refresh_layers(fit=record.get("import_kind") != "depth")
        return scene

    current = staticmethod(active_scene)

    @classmethod
    def resume(cls, iface):
        scene = cls.current(iface)
        window = iface.mainWindow()
        closed = getattr(window, "tw_closed_integrated_state", None)
        if scene is None and closed is not None:
            scene = cls.restore(iface, closed)
            window.tw_closed_integrated_state = None
        elif scene is None and SceneSession.recovery() is not None:
            scene = cls.restore_project(iface, None)
        return scene

    @classmethod
    def restore_project(cls, iface, state):
        recovery = SceneSession.recovery()
        if recovery is None:
            return cls.restore(iface, state) if state is not None else None
        message = QMessageBox(QMessageBox.Icon.Warning, scene_title(), text(
            "A 3D session ended unexpectedly. Restore the last scene in safe mode? Safe mode lowers the display "
            "limits and disables terrain draping and point clouds.",
            "Una sesión 3D terminó inesperadamente. ¿Restaurar la última escena en modo seguro, "
            "con límites reducidos y sin rásteres proyectados sobre el terreno ni nubes de puntos?",
            "Uma sessão 3D terminou inesperadamente. Restaurar a última cena em modo seguro, "
            "com limites reduzidos e sem sobreposição de raster no terreno nem nuvens de pontos?",
        ), QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, iface.mainWindow())
        message.setDefaultButton(QMessageBox.StandardButton.Yes)
        if message.exec() == QMessageBox.StandardButton.Yes:
            snapshot = recovery.get("scene") or state
            return cls.restore(iface, snapshot, safe=True) if snapshot is not None else None
        return None

    @classmethod
    def add_result(cls, iface, model, record, source, selection, *, manifest=None, entry_id=None, layers=None, safe=False):
        scene = cls.current(iface)
        restoring = entry_id is not None
        crs = QgsCoordinateReferenceSystem(model.crs)
        if scene is not None and scene.canvas.mapSettings().crs() != crs:
            raise ValueError(model_crs_error())
        group = project_group()
        if layers is None:
            layers = load_scene(record, model, group, voxel_size=record.get("controls", {}).get("voxel_size", 10.))
            for layer in layers:
                group.findLayer(layer.id()).setItemVisibilityChecked(False)
        if scene is None:
            canvas = cls.open(iface, model, record, safe=safe, zoom_map=not restoring)
            scene = canvas.tw_legend
            scene.restoring = restoring
            iface.mainWindow().tw_integrated_scene = scene
        entry = SceneControls(scene.canvas, record, model, layers, scene=scene)
        entry.scene_id = entry_id or uuid.uuid4().hex
        entry.source = Path(source).resolve() if source else None
        entry.manifest = Path(manifest).resolve() if manifest else None
        entry.selection, entry.task = selection, None
        scene.entries.append(entry)
        if len(scene.entries) == 1:
            scene.frame_owner = entry
        scene.stack.addWidget(entry)
        scene.stack.setCurrentWidget(entry)
        if not restoring:
            scene.refresh_layers(fit=True)
            scene.show()
            scene.raise_()
        return scene

    @classmethod
    def open(cls, iface, model, record, *, safe, zoom_map=False):
        session = SceneSession()
        session.begin(safe=safe)
        return open_canvas(iface, model, [], record, "TerraWorkbench-Integrated",
                           legend_factory=lambda *args: cls(*args, iface), zoom_map=zoom_map,
                           scene_session=session, safe=safe)

    @property
    def controls(self):
        return self.stack.currentWidget()

    def update_extent(self, bounds, *, fit):
        low, high = bounds
        pose = camera_state(self.canvas)
        self.canvas.mapSettings().setExtent(QgsRectangle(low[0], low[1], high[0], high[1]))
        if fit:
            camera_controller(self.canvas).setLookingAtMapPoint(
                QgsVector3D(*map(float, bounds.mean(axis=0))), float(np.linalg.norm(high-low)*1.55), 62., 32.,
            )
        else:
            restore_camera(self.canvas, pose)

    def bounds(self):
        if self.frame_bounds is None:
            return self.frame_owner.model.bounds.copy()
        bounds = self.frame_bounds.copy()
        pivot, ve, _ = self.frame_transform
        bounds[:, 2] = pivot + (bounds[:, 2] - pivot) / ve
        return bounds

    def rebuild_frame(self, entries, *, fit):
        boxes = []
        for key, (entry, _, layer) in entries:
            if key[0] == "frame":
                continue
            extent = layer.extent3D()
            box = np.array([[extent.xMinimum(), extent.yMinimum(), extent.zMinimum()],
                            [extent.xMaximum(), extent.yMaximum(), extent.zMaximum()]])
            if not np.isfinite(box).all() or np.any(box[1] < box[0]):
                box = entry.model.bounds.copy()
                pivot, ve = (entry.record[name] for name in ("pivot", "exaggeration"))
                box[:, 2] = pivot + (box[:, 2] - pivot) * ve
            box[:, 2] += self.options.get(key, {}).get("z_offset", 0.) * entry.record["exaggeration"]
            boxes.append(box)
        if not boxes:
            return
        boxes = np.array(boxes)
        bounds = np.stack((boxes[:, 0].min(axis=0), boxes[:, 1].max(axis=0)))
        padding = max(float(np.ptp(bounds, axis=0).max()) * .01, .01)
        flat = bounds[0] == bounds[1]
        bounds[0, flat] -= padding
        bounds[1, flat] += padding
        record = self.frame_owner.record
        transform = (record["pivot"], record["exaggeration"], record["vertical_axis"])
        if not np.array_equal(self.frame_bounds, bounds) or self.frame_transform != transform:
            self.old_frames.extend(self.frame.values())
            self.frame_bounds, self.frame_transform = bounds, transform
            self.frame = scene_frame(self.bounds(), self.frame_owner.layers, pivot=transform[0],
                                     exaggeration=transform[1], vertical_axis=transform[2])
            self.update_extent(bounds, fit=fit)

    def remove_entry(self):
        entry = self.controls
        if entry is None:
            return
        if self.defer("remove entry", self.remove_entry):
            return
        if not isinstance(entry, SceneAsset):
            entry.stop()
        if entry.task is not None:
            entry.task.cancel()
            entry.task = None
        self.entries.remove(entry)
        self.stack.removeWidget(entry)
        entry.deleteLater()
        if entry is self.frame_owner:
            self.frame_owner = self.entries[0] if self.entries else SimpleNamespace(
                record=entry.record, model=entry.model, scene_id=entry.scene_id, asset=getattr(entry, "asset", {}),
            )
            self.frame_bounds = None
        if not self.entries:
            self.canvas.tw_visible_layers = []
            self.canvas.mapSettings().setLayers([])
            self.frame.clear()
            self.old_frames.clear()
            self.options.clear()
            self.order.clear()
            self.status.clear()
            self.vertical_status.hide()
            self.refresh_tree({})
            self.refresh_legend([])
            QgsProject.instance().setDirty(True)
            self.checkpoint()
        self.refresh_layers(fit=True)
        retire_scene_layers(self.canvas, [layer for layer in entry.layers if not sip.isdeleted(layer)
                                          and not layer.customProperty("TerraWorkbench/publishedToProject")])

    def label(self, entry):
        if fault := entry.record.get("fault"):
            return fault["trace"]
        if title := entry.record.get("title"):
            return title
        prop = inversion_property_label(entry.record["property"])
        name = entry.source.stem if entry.source else prop
        name = name[:1].upper() + name[1:]
        units = entry.record["units"]
        fields = [item for item in (prop if prop not in ("value", name) else "", units if units != "1" else "") if item]
        return f"{name} ({' · '.join(fields)})" if fields else name

    def elements(self):
        result = {}
        for entry in self.entries:
            for source in entry.layers:
                if not sip.isdeleted(source):
                    part = source.customProperty("TerraWorkbench/scenePart")
                    if part in CAGE_PARTS and entry is not self.frame_owner:
                        continue
                    key = self.element_key(entry, part)
                    display = (self.frame.get(part, source) if part in CAGE_PARTS else
                               source if isinstance(entry, SceneAsset) else entry.sections.model_layer(source))
                    result[key] = (entry, source, display)
            if isinstance(entry, SceneAsset):
                continue
            for plane, (layer, _, _) in entry.sections.planes.items():
                if layer in entry.sections.visible_layers():
                    result[entry.scene_id, f"section/{plane}"] = (entry, layer, layer)
        return result

    @staticmethod
    def element_key(entry, part):
        return ("frame" if part in CAGE_PARTS else entry.scene_id, part)

    @staticmethod
    def context_branch(entry, part):
        if part.startswith("context_"):
            category = entry.record.get("context_categories", {}).get(part)
            if category is None:
                from ..qgis_plugin.integrated_scene_project import DRILLHOLE_NAME, OPENLOG_TRACE
                name = entry.record["context"][part][0]
                category = "drillholes" if DRILLHOLE_NAME.search(name) or OPENLOG_TRACE.match(name) else "flight"
            return category
        return "terrain"

    def visible_elements(self, elements):
        return [(key, elements[key]) for key in self.order
                if key in elements and self.options.get(key, {}).get("visible", True)]

    def refresh_layers(self, *, tree=True, fit=False):
        if not self.alive or self.restoring or not self.entries:
            return
        self.fit_pending |= fit
        if self.defer("layers", self.refresh_layers):
            return
        fit, self.fit_pending = self.fit_pending, False
        elements = self.elements()
        self.order.extend(key for key in elements if key not in self.order)
        triangle_limit = SAFE_TRIANGLES if self.safe_mode else MAX_TRIANGLES * (2 if self.advanced_limits else 1)
        layer_limit = SAFE_LAYERS if self.safe_mode else MAX_LAYERS * (2 if self.advanced_limits else 1)
        candidates = self.visible_elements(elements)
        allowed = [(key, value) for key, value in candidates if self.within_limits(value[2], triangle_limit)][:layer_limit]
        self.rebuild_frame(allowed, fit=fit)
        elements = self.elements()
        visible = self.apply_clip_box([(key, elements[key][2]) for key, _ in allowed], triangle_limit)
        if len(visible) != len(candidates):
            self.render_error(text("Some layers exceed the 3D limits or lack support for the active settings.",
                                   "Algunas capas superan los límites 3D o no admiten los ajustes activos.",
                                   "Algumas camadas excedem os limites 3D ou não aceitam os ajustes ativos."))
        if not any(layer.customProperty("TerraWorkbench/scenePart") not in CAGE_PARTS for layer in visible):
            visible = []
        records = {self.box_layers.get(key, display).id(): entry.record
                   for key, (entry, _, display) in elements.items() if entry.record.get("map_texture")}
        native = self.native_textures.layers(visible, records)
        if native != self.canvas.mapSettings().layers():
            self.canvas.mapSettings().setLayers(native)
        if visible != self.canvas.tw_visible_layers:
            self.canvas.tw_visible_layers = visible
            self.session.log("layers applied", count=len(visible), limits=[layer_limit, triangle_limit],
                             features=[layer.featureCount() if hasattr(layer, "featureCount") else None
                                       for layer in visible])
        if self.old_frames:
            self.render_queue.submit("release frame", self.old_frames.clear)
        if tree:
            self.refresh_tree(elements)
        self.empty.setVisible(not self.entries)
        self.refresh_legend(visible)
        references = {entry.asset["vertical"] if isinstance(entry, SceneAsset)
                      else entry.model.metadata.get("vertical_reference", "unknown") for entry in self.entries}
        visible_refs = {str(ref or "unknown") for ref in references}
        self.vertical_status.setVisible(len(visible_refs) > 1)
        if len(visible_refs) > 1:
            from .scene_drop_dialog import vertical_labels

            labels = vertical_labels()
            listed = ", ".join(labels.get(ref, ref) for ref in sorted(visible_refs))
            warning = text("Mixed vertical references", "Referencias verticales distintas",
                           "Referências verticais diferentes") + f" · {listed}"
            self.vertical_status.setText(warning)
            self.vertical_status.setToolTip(warning)
        QgsProject.instance().setDirty(True)
        self.checkpoint()

    def apply_clip_box(self, layers, triangle_limit):
        from ..qgis_plugin.scene_clip_box import clipped_cloud, display_copy, is_cuttable_terrain

        self.old_frames.extend(self.box_layers.values())
        self.box_layers = {}
        box = self.view_tools.state.get("clip_box")
        terrain_cut = self.view_tools.state.get("terrain_cut") or {}
        records = {entry.scene_id: entry.record for entry in self.entries}
        display = []
        tubes, self.tube_layers = self.tube_layers, {}
        levels, self.level_layers = self.level_layers, {}
        elements = self.elements()
        for key, layer in layers:
            settings = records.get(key[0], {}).get("levels", {}).get(key[1])
            if settings:
                self.level_layers[key] = drawn = self.level_display(
                    key, *elements[key][:2], settings, box, triangle_limit, levels.get(key))
                if drawn[1] is not None:
                    self.box_layers[key] = drawn[1]
                    display.append(drawn[1])
                continue
            settings = records.get(key[0], {}).get("tubes", {}).get(key[1])
            if settings:
                self.tube_layers[key] = drawn = self.tube_display(
                    key, layer, settings, records[key[0]], box, triangle_limit, tubes.get(key))
                if drawn[1] is not None:
                    self.box_layers[key] = drawn[1]
                    display.append(drawn[1])
                    continue
            options = self.options.get(key, {})
            offset, size = options.get("z_offset", 0.), options.get("point_size")
            terrain = terrain_cut if terrain_cut and is_cuttable_terrain(layer, records.get(key[0], {})) else {}
            layer_box = terrain.get("box", box)
            plane = terrain.get("plane")
            if key[0] == "frame" or (layer_box is None and plane is None and not offset and size is None):
                display.append(layer)
            elif hasattr(layer, "geometryType"):
                pivot = float(layer.customProperty("TerraWorkbench/zPivot", 0.))
                scale = float(layer.customProperty("TerraWorkbench/verticalExaggeration", 1.))
                bounds = None if layer_box is None else np.array(layer_box)
                if bounds is not None:
                    bounds[:, 2] = pivot + (bounds[:, 2] - pivot) * scale
                clipped = display_copy(layer, bounds, offset * scale, size, triangle_limit, plane=plane)
                if clipped is not None:
                    self.box_layers[key] = clipped
                    display.append(clipped)
            else:
                entry = next(item for item in self.entries if item.scene_id == key[0])
                clipped = clipped_cloud(layer, layer_box, entry.record["exaggeration"])
                if clipped is not None:
                    self.box_layers[key] = clipped
                    display.append(clipped)
        return display

    def selected_surface(self):
        key = self.selected()
        if key is None:
            return None
        part = key[1]
        element = self.elements().get(key)
        if element and (part in {"terrain", "drape"} or
                        part == "isosurfaces" and isinstance(element[0], SceneAsset)):
            return key
        return None

    def set_surface_offset(self, key, offset):
        if self.defer(("surface offset", key), lambda: self.set_surface_offset(key, offset)):
            return
        if key not in self.elements():
            return
        self.options.setdefault(key, {})["z_offset"] = offset
        self.refresh_layers()

    def selected_points(self):
        from qgis.core import QgsWkbTypes

        key = self.selected()
        element = self.elements().get(key)
        if element and hasattr(element[1], "geometryType") and element[1].geometryType() == QgsWkbTypes.GeometryType.PointGeometry:
            return key, element[1]
        return None

    def set_point_size(self, key, settings):
        if self.defer(("point sizes", key), lambda: self.set_point_size(key, settings)):
            return
        element = self.elements().get(key)
        if element is None:
            return
        options = self.options.setdefault(key, {})
        options["point_size"] = settings
        if "style" in options:
            options["style"].pop("size", None)
            element[1].setCustomProperty(STYLE_KEY, options["style"])
        self.refresh_layers()

    def within_limits(self, layer, triangle_limit):
        from qgis.core import QgsMapLayerType, QgsWkbTypes

        part = layer.customProperty("TerraWorkbench/scenePart")
        if self.safe_mode and (part == "drape_contours" or part == "drape" and
                               layer.customProperty("TerraWorkbench/importKind") not in ("grid", "raster")):
            return False
        if layer.type() == QgsMapLayerType.PointCloudLayer:
            return not self.safe_mode
        return (not hasattr(layer, "geometryType") or layer.geometryType() != QgsWkbTypes.GeometryType.PolygonGeometry
                or layer.featureCount() <= triangle_limit)

    def refresh_tree(self, elements):
        self.empty.setVisible(not self.entries)
        self.project_button.setEnabled(bool(self.entries))
        selected = self.selected()
        if selected is None and self.controls is not None:
            selected = (self.controls.scene_id, "")
        with QSignalBlocker(self.tree):
            self.tree.clear()
            entries = {}
            def branch(parent, label):
                item = QTreeWidgetItem(parent, [label])
                item.setToolTip(0, label)
                item.setExpanded(True)
                return item

            asset_groups = {}
            categories = {
                "volumes": text("Volumes", "Volúmenes", "Volumes"),
                "surfaces": text("Surfaces", "Superficies", "Superfícies"),
                "context": text("Context / Drillholes", "Contexto y sondajes", "Contexto / sondagens"),
                "points": text("Points", "Puntos", "Pontos"),
                "flight": text("Flight lines", "Líneas de vuelo", "Linhas de voo"),
            }
            for entry in self.entries:
                target = self.tree
                if isinstance(entry, SceneAsset):
                    category = entry.asset["category"]
                    if category not in asset_groups:
                        asset_groups[category] = branch(self.tree, categories[category])
                    target = asset_groups[category]
                parent = branch(target, self.label(entry))
                parent.setData(0, Qt.ItemDataRole.UserRole, (entry.scene_id, ""))
                entries[entry.scene_id] = parent
                if selected == (entry.scene_id, ""):
                    self.tree.setCurrentItem(parent)
            context = branch(self.tree, text("Context", "Contexto", "Contexto"))
            context_groups = {
                "drillholes": branch(context, text("Drillholes", "Sondajes", "Sondagens")),
                "terrain": branch(context, text("Terrain", "Terreno", "Terreno")),
                "flight": branch(context, text("Flight lines", "Líneas de vuelo", "Linhas de voo")),
            }
            frame = branch(self.tree, text("Frame", "Marco", "Moldura"))
            for key in self.order:
                if key not in elements:
                    continue
                entry, source, _ = elements[key]
                part = key[1]
                parent = (frame if part in CAGE_PARTS else entries[entry.scene_id]
                          if isinstance(entry, SceneAsset) or part in MODEL_PARTS or part.startswith("section/")
                          else context_groups[self.context_branch(entry, part)])
                label = inversion_scene_part_label(part) if part in MODEL_PARTS else source.name()
                if isinstance(entry, SceneAsset) and entry.asset["category"] == "surfaces":
                    kind = entry.record.get("import_kind")
                    if part in ("isosurfaces", "drape"):
                        if kind in ("obj", "mesh") or entry.source.suffix.lower() in (".obj", ".ply", ".stl"):
                            label = text("Mesh", "Malla", "Malha")
                        else:
                            label = text("Surface", "Superficie", "Superfície")
                if part.startswith("context_"):
                    from ..qgis_plugin.integrated_scene_project import OPENLOG_TRACE

                    if isinstance(entry, SceneAsset) and entry.record.get("context", {}).get(part, (None, None))[1] == "value":
                        label = text("Value", "Valor", "Valor")
                    if match := OPENLOG_TRACE.match(label):
                        prefix = (text("OpenLog - planned traces", "OpenLog - trazas planificadas",
                                       "OpenLog - trajetórias planejadas")
                                  if label.casefold().startswith("planned ") else
                                  text("OpenLog - traces", "OpenLog - trazas", "OpenLog - trajetórias"))
                        simulated = label[match.end():].rstrip("]").casefold() == "openlog simulado"
                        label = (text("OpenLog - simulated traces", "OpenLog - trazas simuladas",
                                      "OpenLog - trajetórias simuladas") if simulated else
                                 f"{prefix} · {label[match.end():].rstrip(']')}")
                item = QTreeWidgetItem(parent, [label])
                item.setToolTip(0, label if label != inversion_scene_part_label(part) else source.name())
                item.setData(0, Qt.ItemDataRole.UserRole, key)
                option = self.options.get(key, {})
                item.setCheckState(0, Qt.CheckState.Checked if option.get("visible", True) else Qt.CheckState.Unchecked)
                if key == selected:
                    self.tree.setCurrentItem(item)
            for group in context_groups.values():
                group.setHidden(group.childCount() == 0)
            context.setHidden(all(group.isHidden() for group in context_groups.values()))
        self.select_entry()

    def refresh_legend(self, layers):
        from ..qgis_plugin.inversion_scene_image import colorbars, context_legend, point_size_legends

        while self.legends.count():
            widget = self.legends.takeAt(0).widget()
            widget.hide()
            widget.deleteLater()
        bars = []
        for record, model, visible in self.image_entries(layers):
            parts = {layer.customProperty("TerraWorkbench/scenePart") for layer in visible}
            for state, title in colorbars(record, model, parts, layers=visible):
                bars.append((state, title))
        bars.extend(point_size_legends(layers))
        for state, title in sorted(bars, key=context_legend):
            label = QLabel(title)
            label.setTextFormat(Qt.TextFormat.PlainText)
            label.setWordWrap(True)
            if isinstance(state, str):
                row = QWidget()
                layout = QHBoxLayout(row)
                layout.setContentsMargins(0, 0, 0, 0)
                swatch = QLabel()
                pixmap = QPixmap(14, 14)
                pixmap.fill(QColor(state))
                swatch.setPixmap(pixmap)
                layout.addWidget(swatch)
                layout.addWidget(label, 1)
                self.legends.addWidget(row)
            else:
                self.legends.addWidget(label)
            if state is not None and not isinstance(state, str):
                bar = ColorBar()
                bar.set_state(state, "")
                self.legends.addWidget(bar)

    def tube_display(self, key, layer, settings, record, box, limit, previous):
        """Rebuild the tubes only when something that shapes them has changed."""
        from ..qgis_plugin.scene_clip_box import display_copy
        from ..qgis_plugin.scene_tubes import tube_layer

        offset = self.options.get(key, {}).get("z_offset", 0.)
        signature = repr((layer.id(), settings, box, offset, limit, layer.customProperty(STYLE_KEY),
                          layer.customProperty("TerraWorkbench/integratedOpacity"), record["context"][key[1]][3]))
        if previous is not None and previous[0] == signature:
            return previous
        source = layer
        if box is not None or offset:
            pivot, scale = record["pivot"], record["exaggeration"]
            bounds = None if box is None else np.array(box, dtype=float)
            if bounds is not None:
                bounds[:, 2] = pivot + (bounds[:, 2] - pivot) * scale
            source = display_copy(layer, bounds, offset * scale)
        return signature, tube_layer(source, settings, record["context"][key[1]][3], limit=limit)

    def level_display(self, key, entry, source, settings, box, limit, previous):
        """Rebuild the classes of a model element only when something in them has changed."""
        from ..qgis_plugin.scene_levels import level_layer

        record = entry.record
        state = scene_color_state(record, entry.model)
        cuts = () if isinstance(entry, SceneAsset) else entry.sections.cuts()
        offset = self.options.get(key, {}).get("z_offset", 0.)
        signature = repr((source.id(), source.subsetString(), settings, state, cuts, box, offset, limit,
                          record["exaggeration"], source.customProperty(STYLE_KEY),
                          source.customProperty("TerraWorkbench/integratedOpacity")))
        if previous is not None and previous[0] == signature:
            return previous
        return signature, self.clip_display(key, entry, level_layer(source, settings, state), limit)

    def clip_display(self, key, entry, layer, limit=None):
        """Apply the section cuts, the clip box and the offset to a display copy."""
        from ..qgis_plugin.inversion_scene import clipped_scene_layer
        from ..qgis_plugin.scene_clip_box import display_copy

        record, box = entry.record, self.view_tools.state.get("clip_box")
        cuts = () if isinstance(entry, SceneAsset) else entry.sections.cuts()
        offset = self.options.get(key, {}).get("z_offset", 0.)
        if cuts:
            cut = clipped_scene_layer(layer, None, cuts)
            for name in layer.customPropertyKeys():
                cut.setCustomProperty(name, layer.customProperty(name))
            layer = cut
        if box is not None or offset:
            pivot, scale = record["pivot"], record["exaggeration"]
            bounds = None if box is None else np.array(box, dtype=float)
            if bounds is not None:
                bounds[:, 2] = pivot + (bounds[:, 2] - pivot) * scale
            layer = display_copy(layer, bounds, offset * scale, None, limit)
        return layer

    def set_levels(self, key, levels):
        """Show an element with several thresholds, or with a single style when levels is None."""
        from ..qgis_plugin.scene_levels import set_level_settings

        if self.defer(("levels", key), lambda: self.set_levels(key, levels)):
            return
        element = self.elements().get(key)
        if element is None:
            return
        entry, source, _ = element
        set_level_settings(entry.record, key[1], levels)
        levels = entry.record["levels"].get(key[1])
        if levels and not isinstance(entry, SceneAsset):
            wanted = [level["threshold"] for level in levels]
            present = sorted(entry.record.get("display_thresholds", ()))
            # Surfaces need one geometry per threshold. Cells are stored from the lowest one.
            if wanted != present if key[1] == "isosurfaces" else not present or wanted[0] < present[0]:
                self.rebuild(entry, wanted)
                return
        self.refresh_layers()

    def set_tubes(self, key, settings):
        """Draw a line element as tubes, or as lines again when settings is None."""
        if self.defer(("tubes", key), lambda: self.set_tubes(key, settings)):
            return
        if element := self.elements().get(key):
            set_tube_settings(element[0].record, key[1], element[1], settings)
            self.refresh_layers()

    def image_entries(self, layers=None):
        visible = self.canvas.tw_visible_layers if layers is None else layers
        elements = self.elements()
        return [(entry.record, SimpleNamespace(bounds=self.bounds(), crs=entry.model.crs,
                                                properties=getattr(entry.model, "properties", {}))
                 if entry is self.frame_owner and self.frame_bounds is not None else entry.model,
                 [display for key, (owner, _, layer) in elements.items()
                  if owner is entry and (display := self.box_layers.get(key, layer)) in visible])
                for entry in self.entries]

    def selected(self):
        row = self.tree.currentItem()
        return row.data(0, Qt.ItemDataRole.UserRole) if row is not None else None

    def select_entry(self):
        key = self.selected()
        element = self.elements().get(key)
        can_change = element is not None and hasattr(element[1], "setOpacity")
        self.opacity_slider.setEnabled(can_change)
        self.opacity_label.setEnabled(can_change)
        self.opacity_value.setEnabled(can_change)
        opacity = 100
        if can_change:
            entry, layer, _ = element
            default = (entry.opacity.value() if not isinstance(entry, SceneAsset)
                       and (key[1] in MODEL_PARTS or key[1].startswith("section/")) else layer.opacity()*100)
            opacity = round(self.options.get(key, {}).get("opacity", default/100)*100)
        with QSignalBlocker(self.opacity_slider):
            self.opacity_slider.setValue(opacity)
        self.opacity_value.setText(f"{opacity}%" if can_change else "—")
        if key:
            entry = element[0] if element else next((e for e in self.entries if e.scene_id == key[0]), None)
            if entry is not None:
                self.stack.setCurrentWidget(entry)

    def toggle_item(self, item, column):
        key = item.data(0, Qt.ItemDataRole.UserRole)
        if key and key[1]:
            self.options.setdefault(key, {})["visible"] = item.checkState(column) == Qt.CheckState.Checked
            self.refresh_layers(tree=False)

    def move(self, offset):
        key = self.selected()
        if key is None:
            return
        if not key[1]:
            entry = self.controls
            pos = self.entries.index(entry)
            neighbor = pos + offset
            if 0 <= neighbor < len(self.entries):
                self.entries[pos], self.entries[neighbor] = self.entries[neighbor], self.entries[pos]
                order = {entry.scene_id: index for index, entry in enumerate(self.entries)}
                self.order.sort(key=lambda item: order.get(item[0], len(order)))
                self.refresh_layers()
            return
        siblings = [item for item in self.order if item[0] == key[0] and item in self.elements()]
        if key not in siblings:
            return
        index = siblings.index(key) + offset
        if 0 <= index < len(siblings):
            i, j = self.order.index(key), self.order.index(siblings[index])
            self.order[i], self.order[j] = self.order[j], self.order[i]
            self.refresh_layers()

    def change_opacity(self, opacity):
        self.opacity_value.setText(f"{opacity}%")
        if key := self.selected():
            self.set_opacity(key, opacity / 100)

    def set_opacity(self, key, opacity):
        if self.defer(("opacity", key), lambda: self.set_opacity(key, opacity)):
            return
        if key not in self.elements():
            return
        _, source, displayed = self.elements()[key]
        for layer in (source,) if source is displayed else (source, displayed):
            set_scene_layer_opacity(layer, opacity)
            layer.setCustomProperty("TerraWorkbench/integratedOpacity", opacity)
        self.options.setdefault(key, {})["opacity"] = opacity
        self.refresh_layers(tree=False)

    def edit_style(self):
        key = self.selected()
        if key is None:
            return
        element = self.elements().get(key)
        if element and hasattr(element[1], "geometryType") and key[1] not in CAGE_PARTS:
            entry, layer, _ = element
            if entry.record.get("map_placement"):
                from .scene_map_edit import edit_map

                edit_map(self, key, entry)
                return
            options = self.options.get(key, {}).get("style", {})
            context = entry.record.get("context", {}).get(key[1])
            can_tube = bool(context) and context[2] == "line" and entry.record.get("import_kind") != "flight"
            tubes = entry.record.get("tubes", {}).get(key[1], {}) if can_tube else None
            dialog = ElementStyleDialog(self, layer, options, allow_ramp=not entry.record.get("map_palette"),
                                        tubes=tubes, levels=key[1] in LEVEL_PARTS)
            result = dialog.exec()
            if result == QDialog.DialogCode.Accepted:
                self.set_element_style(key, dialog.options())
                if can_tube and dialog.tube_options() != {name: tubes.get(name, empty) for name, empty in
                                                          (("radius", 0.), ("field", ""), ("label", ""))}:
                    self.set_tubes(key, dialog.tube_options())
            elif result == 3:
                self.edit_levels(key)
            elif result == 2:
                self.iface.showLayerProperties(layer)
                layer.trigger3DUpdate()
            dialog.deleteLater()
            return
        if isinstance(element[0] if element else self.controls, SceneAsset):
            if element is not None:
                self.iface.showLayerProperties(element[1])
            return
        if key[1] and key[1] not in MODEL_PARTS and not key[1].startswith("section/"):
            if element is None:
                return
            layer = element[1]
            layer_id = layer.id()
            self.iface.showLayerProperties(layer)
            if QgsProject.instance().mapLayer(layer_id) is layer:
                layer.trigger3DUpdate()
            return
        entry = element[0] if element else self.controls
        state = scene_color_state(entry.record, entry.model)
        choices = {"sequential": text("Sequential", "Secuencial", "Sequencial"),
                   "diverging": text("Diverging", "Divergente", "Divergente"),
                   "electrical": text("Electrical", "Eléctrica", "Elétrica"),
                   "classic": text("Classic", "Clásica", "Clássica")}
        picked, accepted = QInputDialog.getItem(self, self.label(entry),
                                                text("Colour ramp", "Rampa de color", "Rampa de cores"),
                                                list(choices.values()), list(choices).index(state.ramp)
                                                if state.ramp in choices else 0, False)
        if accepted:
            ramp = next(key for key, value in choices.items() if value == picked)
            entry.apply_color_state(ColorState.from_values(
                state.property, entry.model.properties[state.property], limits=state.limits,
                ramp=ramp, opacity=state.opacity, logarithmic=state.logarithmic))

    def edit_levels(self, key):
        from ..qgis_plugin.scene_levels import current_levels
        from .scene_levels import LevelsDialog

        entry, layer, _ = self.elements()[key]
        record, state = entry.record, scene_color_state(entry.record, entry.model)
        dialog = LevelsDialog(self, current_levels(record, key[1], layer), state, record["units"],
                              fixed=key[1] == "isosurfaces" and isinstance(entry, SceneAsset))
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.set_levels(key, dialog.levels())
        dialog.deleteLater()

    def apply_opacity_options(self, entry):
        for key, (owner, _, _) in self.elements().items():
            opacity = self.options.get(key, {}).get("opacity")
            if owner is entry and opacity is not None:
                self.set_opacity(key, opacity)
            style = self.options.get(key, {}).get("style")
            if owner is entry and style:
                self.set_element_style(key, style)

    def set_element_style(self, key, style):
        if self.defer(("style", key), lambda: self.set_element_style(key, style)):
            return
        if element := self.elements().get(key):
            entry, source, displayed = element
            options = self.options.setdefault(key, {})
            previous = options.get("style", {})
            updated = previous | style
            if "color" in style:
                updated.pop("ramp", None)
            if "ramp" in style:
                updated.pop("color", None)
            if "size" in style:
                options.pop("point_size", None)
            options["style"] = updated
            for layer in (source,) if source is displayed else (source, displayed):
                set_element_style(layer, updated, entry.record, entry.model)
            self.refresh_layers(tree=False)

    def add_to_project(self):
        """Expose durable native layers to other QGIS 3D views and map themes."""
        group = project_group()
        for entry in self.entries:
            for layer in entry.layers:
                if sip.isdeleted(layer):
                    continue
                node = group.findLayer(layer.id())
                if node is not None:
                    part = layer.customProperty("TerraWorkbench/scenePart")
                    key = self.element_key(entry, part)
                    node.setItemVisibilityChecked((part not in CAGE_PARTS or entry is self.frame_owner)
                                                  and self.options.get(key, {}).get("visible", True))
                    layer.setCustomProperty("TerraWorkbench/publishedToProject", True)
        group.setItemVisibilityChecked(True)
        QgsProject.instance().setDirty(True)
        self.status.setText(text("Layers are available in the QGIS 3D layer tree.",
                                 "Las capas están disponibles en el árbol 3D de QGIS.",
                                 "As camadas estão disponíveis na árvore 3D do QGIS."))

    def choose_project_exaggeration(self):
        values = project_exaggerations(QgsProject.instance(), self.canvas.tw_name)
        if hasattr(self.iface, "mapCanvases3D"):
            for canvas in self.iface.mapCanvases3D():
                if canvas is not self.canvas:
                    value = canvas.mapSettings().terrainVerticalScale()
                    if .1 <= value <= 20 and value != 1:
                        values[canvas.objectName() or f"3D {len(values)+1}"] = value
        if not values:
            self.status.setText(text("No other 3D view has a custom Z scale.",
                                     "Las otras vistas 3D no tienen una escala Z personalizada.",
                                     "As outras vistas 3D não têm uma escala Z personalizada."))
            return
        choices = {f"{name} · {value:g}×": value for name, value in values.items()}
        choice, accepted = QInputDialog.getItem(self, scene_title(), translate("Vertical exaggeration"),
                                                list(choices), 0, False)
        if accepted:
            self.set_exaggeration(choices[choice])

    def set_exaggeration(self, value):
        if self.defer("vertical exaggeration", lambda: self.set_exaggeration(value)):
            return
        if any(isinstance(entry, SceneAsset) and entry.record["exaggeration"] != value for entry in self.entries):
            self.status.setText(text("Reimport files to change the scene Z scale.",
                                     "El cambio de escala Z requiere volver a importar los archivos.",
                                     "Importe novamente os arquivos para mudar a escala Z."))
            return
        if any(entry.task is not None for entry in self.entries):
            return
        for entry in self.entries:
            entry.exaggeration.setValue(value)
            if entry.record["exaggeration"] != value:
                entry.update_exaggeration(shared=True)

    def set_theme(self, theme):
        if self.defer("theme", lambda: self.set_theme(theme)):
            return
        for entry in self.entries:
            if isinstance(entry, SceneAsset):
                continue
            with QSignalBlocker(entry.theme):
                entry.theme.setCurrentIndex(entry.theme.findData(theme))
            apply_scene_theme(self.canvas, entry.record, entry.layers, theme)
            self.apply_opacity_options(entry)
        apply_scene_theme(self.canvas, self.frame_owner.record, self.frame.values(), theme)

    def configure_context(self, entry):
        parent = entry
        parent.viewer = SimpleNamespace(iface=self.iface)
        dialog = ContextDialog(parent, entry.selection)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            entry.selection = dialog.selection
            self.rebuild(entry, entry.record.get("display_thresholds"), snapshot=dialog.snapshot)

    @staticmethod
    def target_property(entry):
        return ("amplitude" if entry.representation.currentData() == "vectors"
                else entry.record.get("source_property", entry.record["property"]))

    def rebuild(self, entry, levels, *, snapshot=None):
        if entry.task is not None:
            entry.task.cancel()
            entry.task = None
        record, model = entry.record, entry.model
        try:
            context, terrain, drape = entry.selection.snapshot(model, safe=self.safe_mode) if snapshot is None else snapshot
            if self.safe_mode:
                drape = None
        except (ValueError, RuntimeError) as error:
            self.status.setText(host_error(error))
            return
        size = record["controls"]["voxel_size"]
        kind, prop, axis = entry.representation.currentData(), self.target_property(entry), record["vertical_axis"]
        levels = [float(level) for level in levels]
        part = "isosurfaces" if kind == "surfaces" else kind
        # The styles remain while they describe the requested thresholds.
        kept = {}
        stored = record.get("levels", {}).get(part)
        if stored and [level["threshold"] for level in stored] == sorted(set(levels)):
            kept["levels"] = {part: stored}
        path = Path(record["path"]).with_name("scene-" + uuid.uuid4().hex[:16] + ".gpkg")
        def work(task):
            result = build_display_record(
                model, prop, kind, levels, path, context=context, terrain=terrain, drape=drape,
                vertical_axis=axis, exaggeration=record["exaggeration"], pivot=record["pivot"],
                controls=record["controls"], section_z=record.get("section_z"), cancel=task.isCanceled,
            )
            result["source_property"] = record.get("source_property", record["property"])
            return result

        def finished(error, result=None):
            if not self.alive or entry.task is not task:
                return
            entry.task = None
            self.defer(("replace geometry", id(entry)), lambda: publish(error, result))

        def publish(error, result):
            if not self.alive or entry not in self.entries:
                return
            if error or result is None:
                self.status.setText(host_error(error))
                return
            try:
                result["theme"] = record.get("theme", "dark")
                result["terrain_opacity"] = record.get("terrain_opacity", .45)
                result.update(kept)
                if prop == record["property"]:
                    result["color_state"] = scene_color_state(record, model)
                result["section_limits"] = scene_color_state(result, model).limits
                group = project_group()
                old = entry.layers[:]
                exposed = any(group.findLayer(layer.id()).itemVisibilityChecked() for layer in old
                              if group.findLayer(layer.id()) is not None)
                entry.layers[:] = load_scene(result, model, group, voxel_size=size)
                for layer in entry.layers:
                    part = layer.customProperty("TerraWorkbench/scenePart")
                    key = self.element_key(entry, part)
                    group.findLayer(layer.id()).setItemVisibilityChecked(
                        exposed and (part not in CAGE_PARTS or entry is self.frame_owner)
                        and self.options.get(key, {}).get("visible", True))
                parts = {layer.customProperty("TerraWorkbench/scenePart"): layer for layer in entry.layers}
                for name, saved in record.get("tubes", {}).items():
                    if name in parts and result["context"][name][:2] == tuple(saved["base"][:2]):
                        set_tube_settings(result, name, parts[name], saved)
                entry.record = result
                entry.sections.refresh()
                entry.apply_color_state(scene_color_state(result, model))
                retire_scene_layers(self.canvas, old)
                self.status.clear()
            except (ValueError, RuntimeError, OSError) as failure:
                self.status.setText(host_error(failure))

        self.status.setText(translate("Building 3D scene…"))
        task = QgsTask.fromFunction(scene_title(), work, on_finished=finished)
        entry.task = task
        QgsApplication.taskManager().addTask(task)

    def start_pick(self, sections):
        from .inversion_viewer import TransectMapTool

        self.stop_pick()
        context = SimpleNamespace(iface=self.iface, model=sections.model, status=sections.status,
                                  stop_pick=self.stop_pick)
        self.tool = TransectMapTool(context, sections.set_trace)
        self.iface.mapCanvas().setMapTool(self.tool)

    def stop_pick(self):
        if self.tool is not None:
            tool, self.tool = self.tool, None
            tool.dispose()

    def snapshot(self):
        resolver = QgsProject.instance().pathResolver()
        return self.scene_state(resolver, camera_state(self.canvas))

    def scene_state(self, resolver, camera):
        entries = []
        for entry in self.entries:
            if isinstance(entry, SceneAsset):
                packed = dict(entry.asset)
                packed.update(id=entry.scene_id, source=resolver.writePath(str(entry.source)),
                              layers=[layer.id() for layer in entry.layers if not sip.isdeleted(layer)],
                              record=pack_record(entry.record, resolver))
                packed["asset"] = True
                entries.append(packed)
                continue
            sections = entry.sections
            entries.append(dict(
                id=entry.scene_id, source=resolver.writePath(str(entry.source)) if entry.source else "",
                manifest=resolver.writePath(str(entry.manifest)) if entry.manifest else "",
                layers=[layer.id() for layer in entry.layers if not sip.isdeleted(layer)],
                record=pack_record(entry.record, resolver), selection=asdict(entry.selection),
                planes=[[check.isChecked(), slider.value(), side.currentData()] for check, slider, side in
                        zip(sections.checks, sections.positions, sections.sides)],
                threshold=entry.threshold.value(), trace=sections.trace.tolist() if sections.trace is not None else None,
                curtain=sections.show_curtain.isChecked(),
            ))
        return dict(entries=entries, camera=camera, frame_owner=self.frame_owner.scene_id,
                    order=self.order, options=[[key, value] for key, value in self.options.items()],
                    view_tools=self.view_tools.state)

    @classmethod
    def restore(cls, iface, state, *, safe=False):
        project = QgsProject.instance()
        resolver = project.pathResolver()
        scene = None
        prepared = []
        for item in state["entries"]:
            source = resolver.readPath(item["source"])
            if item.get("asset"):
                prepared.append((item, source, None, SimpleNamespace(crs=item["crs"]), None))
                continue
            manifest = resolver.readPath(item["manifest"]) if item.get("manifest") else None
            model = load_inversion_result(source, manifest)
            record = unpack_record(item["record"], resolver)
            prepared.append((item, source, manifest, model, record))
        if prepared and any(QgsCoordinateReferenceSystem(model.crs) !=
                            QgsCoordinateReferenceSystem(prepared[0][3].crs)
                            for _, _, _, model, _ in prepared[1:]):
            raise ValueError(model_crs_error())
        for item, source, manifest, model, record in prepared:
            layers = [project.mapLayer(key) for key in item["layers"]]
            layers = [layer for layer in layers if layer is not None and layer.isValid()]
            if item.get("asset"):
                scene = cls.add_asset(iface, dict(item, source=source), layers=layers or None,
                                      entry_id=item["id"], restoring=True, safe=safe)
                continue
            for layer in layers:
                part = layer.customProperty("TerraWorkbench/scenePart")
                layer.setCustomProperty("TerraWorkbench/canonicalXYZ", record["path"] + f"|layername={part}_xyz")
            if not layers or any(layer.renderer3D() is None for layer in layers):
                layers = None
            selection = dict(item["selection"])
            selection["vectors"] = tuple(tuple(vector) for vector in selection.get("vectors", ()))
            scene = cls.add_result(iface, model, record, source, ContextSelection(**selection),
                                   manifest=manifest, entry_id=item["id"], layers=layers, safe=safe)
            entry = scene.controls
            with QSignalBlocker(entry.threshold):
                entry.threshold.setValue(item["threshold"])
            sections = entry.sections
            for (checked, position, side), check, slider, combo in zip(
                    item["planes"], sections.checks, sections.positions, sections.sides):
                check.setChecked(checked)
                slider.setValue(position)
                combo.setCurrentIndex(combo.findData(side))
            if item["trace"] is not None:
                sections.set_trace(item["trace"])
                sections.show_curtain.setChecked(item["curtain"])
            sections.refresh()
        if scene is not None:
            owner_id = state.get("frame_owner", scene.entries[0].scene_id)
            scene.frame_owner = next((entry for entry in scene.entries if entry.scene_id == owner_id), scene.entries[0])
            def restore_key(key):
                owner, part = key
                if part not in CAGE_PARTS or owner == "frame":
                    return owner, part
                if owner == scene.frame_owner.scene_id:
                    return "frame", part

            scene.options = {restored: value for key, value in state["options"]
                             if (restored := restore_key(key)) is not None}
            scene.order = [restored for key in state["order"] if (restored := restore_key(key)) is not None]
            for entry in scene.entries:
                scene.apply_opacity_options(entry)
            scene.restoring = False
            scene.view_tools.restore(state.get("view_tools", {}))
            scene.refresh_layers()
            scene.defer("restore camera", lambda: restore_camera(scene.canvas, state["camera"]))
        return scene

    def stop(self):
        if not self.alive:
            return
        self.alive = False
        self.render_queue.stop()
        if self.animation is not None:
            self.animation.finish()
        for signal, handler in ((camera_controller(self.canvas).cameraChanged, self.remember_camera),
                                (self.canvas.destroyed, self.native_closed),
                                (QgsApplication.instance().aboutToQuit, self.shutdown)):
            try:
                signal.disconnect(handler)
            except (RuntimeError, TypeError):
                pass
        self.stop_pick()
        self.interpretation.stop()
        if self.import_task is not None:
            self.import_task.cancel()
        for entry in self.entries:
            if entry.task is not None:
                entry.task.cancel()
            if not isinstance(entry, SceneAsset):
                entry.stop()

    def remember_camera(self):
        if self.alive:
            self.last_camera = camera_state(self.canvas)
            QgsProject.instance().setDirty(True)

    def native_closed(self):
        if sip.isdeleted(self) or not self.alive:
            return
        # The native view owns its camera. The dock still owns the controls.
        self.iface.mainWindow().tw_closed_integrated_state = self.scene_state(QgsPathResolver(), self.last_camera)
        self.alive = False
        self.session.finish()
        self.stop_pick()
        self.interpretation.stop()
        if self.import_task is not None:
            self.import_task.cancel()
        for entry in self.entries:
            if isinstance(entry, SceneAsset):
                continue
            entry.alive = False
            entry.threshold_timer.stop()
            entry.sections.timer.stop()
            if entry.task is not None:
                entry.task.cancel()

    def eventFilter(self, watched, event):
        if watched is self.parentWidget() and event.type() == QEvent.Type.Close:
            self.shutdown()
        if watched is self.canvas and event.type() == QEvent.Type.Close and self.alive and not self.closing:
            event.ignore()
            self.dispose()
            return True
        if self.alive and event.type() in (QEvent.Type.DragEnter, QEvent.Type.DragMove, QEvent.Type.Drop):
            from .scene_drop_dialog import scene_drop_event

            if scene_drop_event(self.iface, self, event):
                return True
        return super().eventFilter(watched, event)

    def dispose(self):
        if not self.alive:
            return
        if sip.isdeleted(self.canvas):
            self.native_closed()
        elif not self.closing:
            self.closing = True
            self.render_queue.pending.clear()
            self.render_queue.submit("detach layers", self.detach)

    def detach(self):
        self.canvas.tw_visible_layers = []
        self.canvas.mapSettings().setLayers([])
        self.render_queue.submit("close", self.close_native)

    def close_native(self):
        window = self.iface.mainWindow()
        window.tw_closed_integrated_state = self.scene_state(QgsPathResolver(), self.last_camera)
        name, session = self.canvas.tw_name, self.session
        self.canvas.destroyed.connect(lambda: session.finish())
        if getattr(window, "tw_integrated_scene", None) is self:
            window.tw_integrated_scene = None
        window.removeEventFilter(self)
        self.canvas.tw_release()
        self.canvas.tw_release = None
        self.iface.closeMapCanvas3D(name)

    def shutdown(self):
        """Drain normal detach before the host synchronously clears project providers."""
        if not self.alive:
            return
        self.dispose()
        deadline = monotonic() + 2
        while self.alive and monotonic() < deadline:
            QApplication.processEvents(QEventLoop.ProcessEventsFlag.ExcludeUserInputEvents)
            sleep(.01)
        if self.alive:
            self.session.log("host shutdown while awaiting chunks", pending=self.render_queue.pending_jobs())
            self.close_native()
