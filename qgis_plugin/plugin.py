"""QGIS plugin lifecycle."""

from glob import escape
from pathlib import Path

from qgis.PyQt.QtCore import QSettings, Qt, QTimer
from qgis.PyQt.QtGui import QIcon
from .qgis_compat import QAction
from qgis.core import Qgis, QgsApplication, QgsProject

from ..ui.dependency_dialog import open_dependency_dialog, show_dependency_dialog
from ..ui.i18n import text
from .provider import TerraWorkbenchProvider
from .qgis_compat import qt_enum, dispose_with_workers
from ..ui.workflow_dock import FilterStackDock


BRAND_ICON_PATH = (
    Path(__file__).resolve().parents[1] / "assets" / "branding" / "terraworkbench-icon.png"
)


class TerraWorkbenchPlugin:
    """Register the TerraWorkbench Processing provider."""

    def __init__(self, iface):
        # Register 3D renderer factories before QgsProject deserializes layers.
        try:
            from qgis._3d import Qgs3D
        except ImportError:
            pass
        else:
            Qgs3D.initialize()
        self.iface = iface
        self.provider = None
        self.history_action = None
        self.inversion_viewer = self.inversion_viewer_action = None
        self.filter_stack_dock = None
        self.filter_stack_action = None
        self.knowledge_action = None
        self.dependency_action = None
        self.workspace_action = None
        self.workspace_dialog = None
        self.profile_dock = self.profile_tool = self.profile_action = None
        self.process_action = None
        self.process_dialog = None
        self.graph_editor_action = None
        self.graph_editor_dialog = None
        self.lineaments_action = None
        self.potential_forward_action = None
        self.potential_forward_dialog = None
        self.lineaments_dialog = None
        self.grid_drop_handler = None
        self._drop_queue = None
        self._survey_layer_tree = None
        self._scene_save_policy = False
        self._saved_inversion_path = None
        self._integrated_scene_state = None
        self.scene_drop_action = None
        self._updates = self._update_menu = self._update_menu_item = None
        self._integrated_restore = QTimer(iface.mainWindow(), singleShot=True)
        self._integrated_restore.timeout.connect(self._restore_integrated_scene)

    def initProcessing(self):
        if self.provider is None:
            self.provider = TerraWorkbenchProvider()
            QgsApplication.processingRegistry().addProvider(self.provider)

    def initGui(self):
        # First-run dependency setup must be the first visible TerraWorkbench UI.
        # Scientific algorithms import their heavy stacks lazily, so users can
        # approve installation before opening the workbench itself.
        show_dependency_dialog(self.iface.mainWindow())
        self.initProcessing()
        self._register_updates()
        if self.scene_drop_action is None:
            self.scene_drop_action = QAction(self.iface.mainWindow())
            def add_files():
                from ..ui.integrated_scene import IntegratedScene
                from ..ui.scene_drop_dialog import choose_scene_files

                choose_scene_files(self.iface, IntegratedScene.resume(self.iface))
            self.scene_drop_action.triggered.connect(add_files)
            self.iface.addPluginToRasterMenu("TerraWorkbench", self.scene_drop_action)
        if self.potential_forward_action is None:
            from ..ui.i18n import language
            labels = {"en": "2D GRAV–MAG profile model…", "es": "Modelo de perfil GRAV–MAG 2D…",
                      "pt": "Modelo de perfil GRAV–MAG 2D…"}
            self.potential_forward_action = QAction(labels.get(language(), labels["en"]), self.iface.mainWindow())
            self.potential_forward_action.triggered.connect(self.show_potential_forward)
            self.iface.addPluginToRasterMenu("TerraWorkbench", self.potential_forward_action)
        self._register_history()
        if self._survey_layer_tree is None and hasattr(self.iface, "layerTreeView"):
            self._survey_layer_tree = self.iface.layerTreeView()
            self._survey_layer_tree.contextMenuAboutToShow.connect(self._add_survey_layer_actions)
        if not self._scene_save_policy:
            project = QgsProject.instance()
            project.writeProject.connect(self._prepare_project_save)
            project.readProject.connect(self._remember_inversion_path)
            project.aboutToBeCleared.connect(self._forget_inversion_path)
            project.cleared.connect(self._release_project_view_document)
            project.projectSaved.connect(self._detach_saved_project_views)
            self._remember_inversion_path()
            self._scene_save_policy = True
        from .inversion_viewer_service import register_viewer
        register_viewer(self.show_inversion_viewer)
        if self.inversion_viewer_action is None:
            from ..ui.i18n import translate
            self.inversion_viewer_action = QAction(translate("Inversion viewer"), self.iface.mainWindow())
            self.inversion_viewer_action.triggered.connect(lambda: self.show_inversion_viewer())
            self.iface.addPluginToRasterMenu("TerraWorkbench", self.inversion_viewer_action)
        if self.lineaments_action is None:
            from ..ui.lineament_text import label
            self.lineaments_action = QAction(label('title'), self.iface.mainWindow())
            self.lineaments_action.triggered.connect(self.show_lineaments)
            self.iface.addPluginToRasterMenu('TerraWorkbench', self.lineaments_action)
        if self.filter_stack_dock is None:
            self.filter_stack_dock = FilterStackDock(self.iface.mainWindow(), iface=self.iface)
            self.filter_stack_dock.languageChanged.connect(self.retranslate)
            self.filter_stack_dock.workspaceRequested.connect(self.show_workspace)
            self.iface.addDockWidget(
                qt_enum(Qt, "DockWidgetArea", "RightDockWidgetArea"),
                self.filter_stack_dock,
            )
            self._register_drops()
            self.filter_stack_action = self.filter_stack_dock.toggleViewAction()
            self.filter_stack_action.setText(self.filter_stack_dock.windowTitle())
            self.filter_stack_action.setIcon(QIcon(str(BRAND_ICON_PATH)))
            self.iface.addPluginToRasterMenu("TerraWorkbench", self.filter_stack_action)
            self.iface.addToolBarIcon(self.filter_stack_action)
            self.knowledge_action = QAction(
                QIcon(str(BRAND_ICON_PATH)),
                "TerraWorkbench Knowledge Base",
                self.iface.mainWindow(),
            )
            self.knowledge_action.triggered.connect(
                self.filter_stack_dock.show_knowledge_base
            )
            self.iface.addPluginToRasterMenu("TerraWorkbench", self.knowledge_action)
            self.dependency_action = QAction(
                "TerraWorkbench Dependencies…",
                self.iface.mainWindow(),
            )
            self.dependency_action.triggered.connect(
                lambda: open_dependency_dialog(self.iface.mainWindow())
            )
            self.iface.addPluginToRasterMenu("TerraWorkbench", self.dependency_action)
            self.workspace_action = QAction(
                "TerraWorkbench — Survey databases…", self.iface.mainWindow()
            )
            self.workspace_action.triggered.connect(lambda: self.show_workspace())
            self.iface.addPluginToRasterMenu("TerraWorkbench", self.workspace_action)
            self.process_action = QAction(
                "TerraWorkbench — Geophysical processes…", self.iface.mainWindow()
            )
            self.process_action.triggered.connect(self.show_processes)
            self.iface.addPluginToRasterMenu("TerraWorkbench", self.process_action)
            self.graph_editor_action = QAction(self.iface.mainWindow())
            self.graph_editor_action.triggered.connect(self.show_graph_editor)
            self.iface.addPluginToRasterMenu("TerraWorkbench", self.graph_editor_action)
            self.filter_stack_dock.show()
            profile_icon = QgsApplication.getThemeIcon("/mActionElevationProfile.svg")
            self.profile_action = QAction(profile_icon, "", self.iface.mainWindow())
            self.profile_action.triggered.connect(lambda: self.show_profiles())
            self.iface.addPluginToRasterMenu("TerraWorkbench", self.profile_action)
            self.iface.addToolBarIcon(self.profile_action)
            self.iface.mapCanvas().selectionChanged.connect(self._profile_map_selection)
            self.retranslate()

    def _register_updates(self):
        if self._updates is not None:
            return
        from .update_check import UpdateCheck

        self._updates = UpdateCheck(self.iface)
        if hasattr(self.iface, "helpMenu") and (help_menu := self.iface.helpMenu()) is not None:
            self._update_menu = help_menu.addMenu("TerraWorkbench")
            self._update_menu_item = self._update_menu.addAction("")
            self._update_menu_item.triggered.connect(lambda: self._updates.check(manual=True))
        self._updates.schedule()

    def _register_drops(self):
        from functools import partial

        from .grid_drop import SequentialDropQueue, create_drop_handler, style_native_grids

        dock = self.filter_stack_dock
        self._drop_queue = queue = SequentialDropQueue(
            lambda callback: QTimer.singleShot(0, callback), lambda: dock.drop_import_busy,
        )
        dock.dropImportFinished.connect(queue.resume)
        self.grid_drop_handler = create_drop_handler(
            partial(queue.enqueue, partial(dock._finish_import, temporary=True)),
            import_gdb=partial(queue.enqueue, self._open_dropped_gdb),
            import_archive=partial(queue.enqueue, dock.import_open_archive),
            import_survey_xyz=partial(queue.enqueue, dock.import_survey_xyz),
            open_inversion=partial(queue.enqueue, self.show_inversion_viewer),
        )
        self.iface.registerCustomDropHandler(self.grid_drop_handler)
        QgsProject.instance().legendLayersAdded.connect(style_native_grids)

    def _open_dropped_gdb(self, path):
        from qgis.PyQt.QtWidgets import QMessageBox

        from .data_import import temporary_import_root
        from .grid_drop import find_existing_open_archive

        dock = self.filter_stack_dock
        stem = Path(path).stem
        roots = [root for root in (dock._active_work_directory(), temporary_import_root()) if root]
        search_dirs = roots + [
            subdir for root in roots for subdir in sorted(root.glob(f"{escape(stem)}-*")) if subdir.is_dir()
        ]
        archive = find_existing_open_archive(path, search_dirs)
        if archive is not None:
            dialog = QMessageBox(dock)
            dialog.setWindowTitle("TerraWorkbench")
            dialog.setText(text(
                "A verified open archive is available. Open it immediately without GX, or convert the GDB again?",
                "Hay una copia abierta verificada. Se puede abrir sin GX o volver a convertir el GDB.",
                "Há uma cópia aberta verificada. É possível abri-la sem GX ou converter o GDB novamente.",
            ))
            dialog.setInformativeText(str(archive.parent))
            open_copy = dialog.addButton(
                text("Open copy", "Abrir copia", "Abrir cópia"),
                qt_enum(QMessageBox, "ButtonRole", "AcceptRole"),
            )
            reconvert = dialog.addButton(
                text("Convert again", "Reconvertir", "Converter novamente"),
                qt_enum(QMessageBox, "ButtonRole", "ActionRole"),
            )
            dialog.addButton(qt_enum(QMessageBox, "StandardButton", "Cancel"))
            dialog.setDefaultButton(open_copy)
            (getattr(dialog, "exec", None) or dialog.exec_)()
            selected = dialog.clickedButton()
            dialog.deleteLater()
            if self.filter_stack_dock is not dock:
                return
            if selected == open_copy:
                dock.import_open_archive(archive)
                return
            if selected != reconvert:
                return
        dock.import_geosoft_gdb(path)

    def _add_survey_layer_actions(self, menu):
        from .survey_map_layers import SURVEY_PROPERTY, survey_layer_database

        layer = self._survey_layer_tree.currentLayer()
        if layer is None or layer.type() != Qgis.LayerType.Vector or not layer.customProperty(SURVEY_PROPERTY, ""):
            return
        context = survey_layer_database(QgsProject.instance(), layer)
        if not context:
            return
        survey_menu = menu.addMenu("TerraWorkbench")
        survey_menu.addAction(
            text("Open survey database", "Abrir base del levantamiento", "Abrir banco do levantamento"),
            lambda: self.show_workspace(*context),
        )
        survey_menu.addAction(
            text("Open survey profiles", "Abrir perfiles del levantamiento", "Abrir perfis do levantamento"),
            lambda: self.show_profiles(*context),
        )

    def show_potential_forward(self):
        from qgis.PyQt import QtWidgets, QtGui, QtCore
        from ..ui.i18n import language
        from ..ui.potential_forward_editor import create_editor
        from ..terraworkbench_core import potential_forward
        if self.potential_forward_dialog is None:
            self.potential_forward_dialog = create_editor(
                QtWidgets, QtGui, QtCore, potential_forward, self.iface.mainWindow(), language())
        self.potential_forward_dialog.show()
        self.potential_forward_dialog.raise_()

    def show_inversion_viewer(self, path=None):
        from ..ui.inversion_viewer import InversionViewerDock
        from qgis.core import QgsProject
        from .grid_drop import INVERSION_MODEL_NAMES

        manifest = None
        if path and Path(path).name.casefold() == "viewer_manifest.json":
            manifest = Path(path)
            models = [manifest.parent / name for name in INVERSION_MODEL_NAMES
                      if (manifest.parent / name).is_file()]
            if len(models) != 1:
                self.iface.messageBar().pushWarning("TerraWorkbench", text(
                    "The viewer manifest must be beside exactly one inversion model.",
                    "El manifiesto del visor debe estar en la misma carpeta que un único modelo de inversión.",
                    "O manifesto do visualizador deve estar na mesma pasta que um único modelo de inversão.",
                ))
                return
            path = models[0]

        project = QgsProject.instance()
        if self.inversion_viewer is None:
            self.inversion_viewer = InversionViewerDock(
                self.iface, self.iface.mainWindow(), recipe_callback=self._load_history_recipe,
            )
            self.iface.addDockWidget(qt_enum(Qt, "DockWidgetArea", "RightDockWidgetArea"), self.inversion_viewer)
            if self.filter_stack_dock is not None and not self.filter_stack_dock.isFloating():
                self.iface.mainWindow().tabifyDockWidget(self.filter_stack_dock, self.inversion_viewer)
        self.inversion_viewer.show()
        self.inversion_viewer.raise_()
        saved, exists = project.readEntry("TerraWorkbench", "inversionResult")
        if not path and exists and saved:
            restored = project.pathResolver().readPath(saved)
            if self.inversion_viewer.model is None or self.inversion_viewer.path != Path(restored):
                path = restored
        arguments = (path, manifest) if manifest else (path,)
        if path and self.inversion_viewer.open_result_async(*arguments):
            project.writeEntry(
                "TerraWorkbench", "inversionResult",
                project.pathResolver().writePath(str(Path(path).resolve())),
            )

    def _register_history(self):
        if self.history_action is not None or not hasattr(self.iface, "addCustomActionForLayerType"):
            return
        from ..ui.processing_history_dialog import history_label

        self.history_action = QAction(history_label(), self.iface.mainWindow())
        self.history_action.triggered.connect(self._show_layer_history)
        self.iface.addCustomActionForLayerType(self.history_action, "TerraWorkbench", Qgis.LayerType.Raster, True)
        project = QgsProject.instance()
        project.layersAdded.connect(self._apply_layer_histories)
        self._apply_layer_histories(project.mapLayers().values())

    def _show_layer_history(self):
        from ..ui.processing_history_dialog import show_layer_history

        layer = self.iface.activeLayer()
        layer_id = layer.id() if layer is not None else None
        recipe = (lambda value: self._load_history_recipe(value, layer_id)) if self.filter_stack_dock else None
        return show_layer_history(layer, self.iface.mainWindow(), recipe_callback=recipe)

    def _load_history_recipe(self, value, layer_id):
        if self.filter_stack_dock is not None:
            self.filter_stack_dock.load_history_recipe(
                value, history_layer_id=layer_id, selected_layer=self.iface.activeLayer(),
            )

    @staticmethod
    def _apply_layer_histories(layers):
        from .processing_history import apply_layer_history

        for layer in layers:
            apply_layer_history(layer)

    def retranslate(self):
        if self._update_menu_item is not None:
            self._update_menu_item.setText(text("Check for updates", "Buscar actualizaciones",
                                                "Verificar atualizações"))
        if self.scene_drop_action is not None:
            self.scene_drop_action.setText(text(
                "Add to 3D scene…", "Agregar a la escena 3D…", "Adicionar à cena 3D…"))
        if self.potential_forward_action is not None:
            from ..ui.i18n import language
            labels = {"en": "2D GRAV–MAG profile model…", "es": "Modelo de perfil GRAV–MAG 2D…",
                      "pt": "Modelo de perfil GRAV–MAG 2D…"}
            self.potential_forward_action.setText(labels.get(language(), labels["en"]))
            if self.potential_forward_dialog is not None:
                self.potential_forward_dialog.set_language(language())
        if self.history_action is not None:
            from ..ui.processing_history_dialog import history_label

            self.history_action.setText(history_label())
            self._apply_layer_histories(QgsProject.instance().mapLayers().values())
        if self.inversion_viewer_action is not None:
            from ..ui.i18n import translate
            self.inversion_viewer_action.setText(translate("Inversion viewer"))
        if self.lineaments_action is not None:
            from ..ui.lineament_text import label
            self.lineaments_action.setText(label('title'))
        from ..ui.survey_sheet import tr

        if self.profile_action is not None:
            self.profile_action.setText(tr(
                "Open survey profiles", "Abrir perfiles del levantamiento", "Abrir perfis do levantamento",
            ))
            self.profile_action.setToolTip(tr(
                "Open the Profiles panel", "Abrir el panel de Perfiles", "Abrir o painel de Perfis",
            ))
        for dialog in (self.process_dialog, self.workspace_dialog, self.profile_dock):
            if dialog is not None:
                dialog.retranslate()
        if self.process_action is not None:
            self.process_action.setText(
                tr(
                    "TerraWorkbench — Geophysical processes…",
                    "TerraWorkbench — Procesos geofísicos…",
                    "TerraWorkbench — Processos geofísicos…",
                )
            )
        if self.graph_editor_action is not None:
            self.graph_editor_action.setText(tr("Graph editor…", "Editor de grafos…", "Editor de grafos…"))
        if self.workspace_action is not None:
            self.workspace_action.setText(
                tr(
                    "TerraWorkbench — Survey databases…",
                    "TerraWorkbench — Bases de levantamientos…",
                    "TerraWorkbench — Bancos de levantamentos…",
                )
            )
        if self.filter_stack_action is not None:
            from ..ui.quick_plot import workflow_title

            self.filter_stack_action.setText(workflow_title())
        if self.knowledge_action is not None:
            self.knowledge_action.setText(
                text(
                    "TerraWorkbench Knowledge Base",
                    "Base de conocimiento TerraWorkbench",
                )
            )
        if self.dependency_action is not None:
            self.dependency_action.setText(
                text(
                    "TerraWorkbench Dependencies…",
                    "Dependencias de TerraWorkbench…",
                )
            )

    def show_workspace(self, path="", database_id=""):
        from ..ui.survey_workspace_dialog import SurveyWorkspaceDialog
        from .survey_map_layers import survey_layer_database
        from qgis.core import QgsProject

        if self.workspace_dialog is None:
            self.workspace_dialog = SurveyWorkspaceDialog(self.iface.mainWindow(), iface=self.iface)
            self.workspace_dialog.profilesRequested.connect(self._open_profiles)
            self.workspace_dialog.inversionRequested.connect(self.show_inversion_viewer)
            if self.filter_stack_dock is not None:
                self.workspace_dialog.gdbImportRequested.connect(
                    lambda: self.filter_stack_dock.import_geosoft_gdb()
                )
        self.workspace_dialog._close_requested = False
        context = (path, database_id) if path and database_id else survey_layer_database(
            QgsProject.instance(), getattr(self.iface, "activeLayer", lambda: None)(),
        )
        if context:
            try:
                self.workspace_dialog.select_database(*context)
            except (OSError, ValueError) as error:
                self.iface.messageBar().pushWarning("TerraWorkbench", str(error))
        self.workspace_dialog.show()
        self.workspace_dialog.raise_()
        self.workspace_dialog.activateWindow()

    def _ensure_profile_dock(self):
        from ..ui.survey_profile_dock import SurveyProfileDock

        if self.profile_dock is None:
            self.profile_dock = SurveyProfileDock(self.iface.mainWindow(), self.iface.mapCanvas())
            self.profile_dock.mapPickRequested.connect(self.pick_profile_on_map)
            self.profile_dock.published.connect(self._profile_published)
            self.iface.addDockWidget(
                qt_enum(Qt, "DockWidgetArea", "BottomDockWidgetArea"), self.profile_dock,
            )
        return self.profile_dock

    def _open_profiles(self, store, options):
        self._ensure_profile_dock().open_survey(store, **options)
        self._focus_profiles()

    def _focus_profiles(self):
        self.profile_dock.show()
        self.profile_dock.raise_()
        self.profile_dock.plot.setFocus()

    def show_profiles(self, path="", database_id=""):
        from .survey_map_layers import survey_layer_database
        from ..terraworkbench_core.survey_map import survey_map_channels
        from ..terraworkbench_core.survey_store import SurveyStore
        from ..ui.survey_sheet import tr
        from ..ui.survey_workspace_dialog import KEY_WORKSPACE

        dock = self._ensure_profile_dock()
        project = QgsProject.instance()
        active = (path, database_id) if path and database_id else survey_layer_database(
            project, getattr(self.iface, "activeLayer", lambda: None)(),
        )
        if active and (dock.context is None or (str(dock.context[0]), dock.database) != tuple(active)):
            try:
                store = SurveyStore(active[0])
                if any(row["id"] == active[1] for row in store.databases()):
                    self._open_profiles(store, dict(database=active[1]))
                    return
            except (OSError, ValueError):
                pass
        if dock.context is not None and any(row["id"] == dock.database for row in dock.store.databases()):
            self._focus_profiles()
            return
        if self.workspace_dialog is not None and self.workspace_dialog.store is not None:
            workspace = self.workspace_dialog
            if len(workspace.selected_databases()) == 1:
                workspace._open_line_profiles()
                return
            store = workspace.store
        else:
            saved = QSettings().value(KEY_WORKSPACE, "", type=str)
            try:
                store = SurveyStore(saved) if saved else None
            except (OSError, ValueError):
                store = None
        if store is not None:
            databases = store.databases()
            if databases:
                first = next((row for row in databases if survey_map_channels(store, row["id"])[0].line), databases[0])
                self._open_profiles(store, dict(database=first["id"]))
                return
        for layer in project.mapLayers().values():
            if context := survey_layer_database(project, layer):
                try:
                    store = SurveyStore(context[0])
                    if any(row["id"] == context[1] for row in store.databases()):
                        self._open_profiles(store, dict(database=context[1]))
                        return
                except (OSError, ValueError):
                    continue
        dock.status.setText(tr("Open a survey database to view its profiles.",
                               "Para ver los perfiles se requiere una base de levantamientos abierta.",
                               "Abra um banco de levantamentos para ver seus perfis."))
        self._focus_profiles()

    def _profile_published(self):
        if self.workspace_dialog is not None:
            self.workspace_dialog.refresh_channels()

    def pick_profile_on_map(self):
        """Activate the survey line picker on the QGIS map."""
        from .profile_map_tool import ProfileMapTool

        canvas = self.iface.mapCanvas()
        if self.profile_tool is None:
            self.profile_tool = ProfileMapTool(canvas, self._open_map_profile)
        canvas.setMapTool(self.profile_tool)

    def _open_map_profile(self, layer, feature, point, crs):
        from qgis.core import QgsWkbTypes

        from .profile_map_tool import ProfileMapTool
        from ..terraworkbench_core.survey_map import survey_map_channels
        from ..terraworkbench_core.survey_store import SurveyStore

        context = ProfileMapTool.context(layer)
        if context is None:
            return False
        fields = feature.fields().names()
        try:
            store = SurveyStore(context[0])
            database = context[1]
            if "line_id" in fields and layer.geometryType() == QgsWkbTypes.GeometryType.LineGeometry:
                line = feature["line_id"]
            else:
                roles, _ = survey_map_channels(store, database)
                if roles.line not in fields or layer.geometryType() != QgsWkbTypes.GeometryType.PointGeometry:
                    return False
                line = feature[roles.line]
            self._open_profiles(store, dict(database=database, line=line, point=(point, crs)))
        except (ValueError, OSError) as error:
            self.iface.messageBar().pushWarning("TerraWorkbench", str(error))
            return False
        return True

    def _profile_map_selection(self, layer):
        from qgis.core import QgsPointXY, QgsWkbTypes
        from .profile_map_tool import ProfileMapTool

        if ProfileMapTool.context(layer) is None or layer.selectedFeatureCount() != 1:
            return
        feature = next(layer.getSelectedFeatures())
        geometry = feature.geometry()
        if geometry.isEmpty():
            return
        if layer.geometryType() == QgsWkbTypes.GeometryType.LineGeometry:
            point = geometry.interpolate(geometry.length() / 2)
        elif layer.geometryType() == QgsWkbTypes.GeometryType.PointGeometry:
            point = geometry
        else:
            return
        if not point.isEmpty() and not point.isMultipart():
            self._open_map_profile(layer, feature, QgsPointXY(point.asPoint()), layer.crs())

    def show_processes(self):
        from ..ui.process_centre import ProcessCentre

        if self.process_dialog is None:
            self.process_dialog = ProcessCentre(self.iface.mainWindow(), survey_store=self._graph_survey_store)
        self.process_dialog.show()
        self.process_dialog.raise_()

    def _graph_survey_store(self):
        return self.workspace_dialog.store if self.workspace_dialog is not None else None

    def show_graph_editor(self):
        from ..ui.core_workflow_graph_dialog import CoreWorkflowGraphDialog

        if self.graph_editor_dialog is None:
            self.graph_editor_dialog = CoreWorkflowGraphDialog(
                self.iface.mainWindow(), survey_store=self._graph_survey_store,
            )
        self.graph_editor_dialog.show()
        self.graph_editor_dialog.raise_()

    def show_lineaments(self):
        from ..ui.lineaments_dialog import LineamentsDialog
        if self.lineaments_dialog is None:
            self.lineaments_dialog = LineamentsDialog(self.iface.mainWindow())
        self.lineaments_dialog.show()
        self.lineaments_dialog.raise_()

    def _remember_inversion_path(self, _document=None):
        project = QgsProject.instance()
        saved, exists = project.readEntry("TerraWorkbench", "inversionResult")
        self._saved_inversion_path = (
            Path(project.pathResolver().readPath(saved)).resolve() if exists and saved else None
        )
        if _document is not None:
            from .integrated_scene_project import keep_native_view_document, read_scene_state
            from .scene_session import SceneSession

            if not _document.documentElement().firstChildElement("mapViewDocks3D").firstChildElement("view").isNull():
                keep_native_view_document(project, _document)
            self._integrated_restore.stop()
            self._integrated_scene_state = None
            try:
                self._integrated_scene_state = read_scene_state(_document)
                if self._integrated_scene_state is not None or SceneSession.recovery() is not None:
                    self._integrated_restore.start(0)
            except (TypeError, ValueError) as error:
                self._integrated_scene_warning(error)

    def _forget_inversion_path(self):
        self._saved_inversion_path = None
        self._close_integrated_scene()

    def _release_project_view_document(self):
        QgsProject.instance()._tw_native_view_document = None

    def _detach_saved_project_views(self):
        from qgis.PyQt.QtXml import QDomDocument
        from .integrated_scene_project import detach_native_views

        detach_native_views(QgsProject.instance(), QDomDocument())

    def _integrated_scene_warning(self, error):
        self.iface.messageBar().pushWarning(
            "TerraWorkbench", text("Could not restore the integrated 3D scene",
                                  "No se pudo restaurar la escena 3D integrada",
                                  "Não foi possível restaurar a cena 3D integrada") + f" · {error}")

    def _restore_integrated_scene(self):
        project = QgsProject.instance()
        dirty = project.isDirty()
        try:
            from ..ui.integrated_scene import IntegratedScene

            IntegratedScene.restore_project(self.iface, self._integrated_scene_state)
        except (ImportError, TypeError, KeyError, ValueError, RuntimeError, OSError) as error:
            self._integrated_scene_warning(error)
        finally:
            project.setDirty(dirty)

    def _close_integrated_scene(self):
        self._integrated_restore.stop()
        self._integrated_scene_state = None
        self.iface.mainWindow().tw_closed_integrated_state = None
        from .integrated_scene_project import active_scene

        scene = active_scene(self.iface)
        if scene is not None:
            scene.shutdown()
        self.iface.mainWindow().tw_closed_integrated_state = None

    def _prepare_project_save(self, document):
        """Rebase the result when Save As changes the project's directory."""
        from .inversion_scene import omit_saved_inversion_views
        omit_saved_inversion_views(document)
        from .integrated_scene_project import active_scene, rebase_closed_scene, write_scene_state

        scene = active_scene(self.iface)
        closed = getattr(self.iface.mainWindow(), "tw_closed_integrated_state", None)
        if scene is not None:
            state = scene.snapshot()
        elif closed is not None:
            state = rebase_closed_scene(closed, QgsProject.instance().pathResolver())
        else:
            state = self._integrated_scene_state
        if state is not None:
            write_scene_state(document, state)
        viewer = self.inversion_viewer
        source = viewer.path if viewer is not None and viewer.model is not None else self._saved_inversion_path
        if source is not None:
            project = QgsProject.instance()
            project.writeEntry("TerraWorkbench", "inversionResult",
                               project.pathResolver().writePath(str(source)))
            self._saved_inversion_path = Path(source)

    def unload(self):
        if self._updates is not None:
            self._updates.close()
            self._updates = None
        if self._update_menu is not None:
            self._update_menu.menuAction().setVisible(False)
            self._update_menu.deleteLater()
            self._update_menu = self._update_menu_item = None
        if self.scene_drop_action is not None:
            self.iface.removePluginRasterMenu("TerraWorkbench", self.scene_drop_action)
            self.scene_drop_action.deleteLater()
            self.scene_drop_action = None
        from qgis.PyQt import sip
        from qgis.core import QgsTask

        task = getattr(self.iface.mainWindow(), "tw_scene_import", None)
        if isinstance(task, QgsTask) and not sip.isdeleted(task):
            task.cancel()
        if self.potential_forward_dialog is not None:
            self.potential_forward_dialog.close()
            self.potential_forward_dialog.deleteLater()
            self.potential_forward_dialog = None
        if self.potential_forward_action is not None:
            self.iface.removePluginRasterMenu("TerraWorkbench", self.potential_forward_action)
            self.potential_forward_action.deleteLater()
            self.potential_forward_action = None
        if self.history_action is not None:
            QgsProject.instance().layersAdded.disconnect(self._apply_layer_histories)
            self.iface.removeCustomActionForLayerType(self.history_action)
            self.history_action.deleteLater()
            self.history_action = None
        if self._survey_layer_tree is not None:
            self._survey_layer_tree.contextMenuAboutToShow.disconnect(self._add_survey_layer_actions)
            self._survey_layer_tree = None
        if self._scene_save_policy:
            self._close_integrated_scene()
            project = QgsProject.instance()
            project.writeProject.disconnect(self._prepare_project_save)
            project.readProject.disconnect(self._remember_inversion_path)
            project.aboutToBeCleared.disconnect(self._forget_inversion_path)
            project.cleared.disconnect(self._release_project_view_document)
            project.projectSaved.disconnect(self._detach_saved_project_views)
            self._scene_save_policy = False
        from .inversion_viewer_service import register_viewer
        register_viewer(None)
        if self.grid_drop_handler is not None:
            self._drop_queue.close()
            self.filter_stack_dock.dropImportFinished.disconnect(self._drop_queue.resume)
            self._drop_queue = None
            from .grid_drop import style_native_grids

            QgsProject.instance().legendLayersAdded.disconnect(style_native_grids)
            self.iface.unregisterCustomDropHandler(self.grid_drop_handler)
            self.grid_drop_handler = None
        if self.inversion_viewer is not None:
            self.inversion_viewer.dispose()
            self.iface.removeDockWidget(self.inversion_viewer)
            self.inversion_viewer.deleteLater()
            self.inversion_viewer = None
        if self.inversion_viewer_action is not None:
            self.iface.removePluginRasterMenu("TerraWorkbench", self.inversion_viewer_action)
            self.inversion_viewer_action.deleteLater()
            self.inversion_viewer_action = None
        if self.lineaments_dialog is not None:
            self.lineaments_dialog.dispose()
            self.lineaments_dialog = None
        if self.lineaments_action is not None:
            self.iface.removePluginRasterMenu('TerraWorkbench', self.lineaments_action)
            self.lineaments_action.deleteLater()
            self.lineaments_action = None
        if self.profile_action is not None:
            self.iface.mapCanvas().selectionChanged.disconnect(self._profile_map_selection)
            self.iface.removePluginRasterMenu("TerraWorkbench", self.profile_action)
            self.iface.removeToolBarIcon(self.profile_action)
            self.profile_action.deleteLater()
            self.profile_action = None
        if self.profile_tool is not None:
            self.iface.mapCanvas().unsetMapTool(self.profile_tool)
            self.profile_tool.deleteLater()
            self.profile_tool = None
        if self.profile_dock is not None:
            self.profile_dock.dispose()
            self.iface.removeDockWidget(self.profile_dock)
            self.profile_dock.deleteLater()
            self.profile_dock = None
        if self.process_dialog is not None:
            dispose_with_workers(self.process_dialog)
            self.process_dialog = None
        if self.process_action is not None:
            self.iface.removePluginRasterMenu("TerraWorkbench", self.process_action)
            self.process_action.deleteLater()
            self.process_action = None
        if self.graph_editor_dialog is not None:
            dispose_with_workers(self.graph_editor_dialog)
            self.graph_editor_dialog = None
        if self.graph_editor_action is not None:
            self.iface.removePluginRasterMenu("TerraWorkbench", self.graph_editor_action)
            self.graph_editor_action.deleteLater()
            self.graph_editor_action = None
        if self.workspace_dialog is not None:
            self.workspace_dialog.dispose()
            self.workspace_dialog = None
        if self.workspace_action is not None:
            self.iface.removePluginRasterMenu("TerraWorkbench", self.workspace_action)
            self.workspace_action.deleteLater()
            self.workspace_action = None
        if self.dependency_action is not None:
            self.iface.removePluginRasterMenu("TerraWorkbench", self.dependency_action)
            self.dependency_action.deleteLater()
            self.dependency_action = None
        if self.knowledge_action is not None:
            self.iface.removePluginRasterMenu("TerraWorkbench", self.knowledge_action)
            self.knowledge_action.deleteLater()
            self.knowledge_action = None
        if self.filter_stack_action is not None:
            self.iface.removePluginRasterMenu(
                "TerraWorkbench", self.filter_stack_action
            )
            self.iface.removeToolBarIcon(self.filter_stack_action)
            self.filter_stack_action = None
        if self.filter_stack_dock is not None:
            self.filter_stack_dock.disconnect_project()
            self.iface.removeDockWidget(self.filter_stack_dock)
            dispose_with_workers(self.filter_stack_dock)
            self.filter_stack_dock = None
        if self.provider is not None:
            QgsApplication.processingRegistry().removeProvider(self.provider)
            self.provider = None
