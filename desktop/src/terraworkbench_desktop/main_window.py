"""TerraWorkbench Desktop workbench shell and survey workflow integration."""

from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import gettempdir, mkdtemp

import numpy as np
from PySide6.QtCore import QRectF, QStandardPaths, Qt, QTemporaryDir, QTimer
from PySide6.QtGui import QAction, QColor, QPainterPath, QPalette, QPen, QPixmap, QTransform
from PySide6.QtWidgets import (
    QComboBox, QDockWidget, QFileDialog, QGraphicsScene, QGraphicsView, QInputDialog,
    QLabel, QListWidget, QMainWindow, QScrollArea, QTableWidget, QVBoxLayout, QWidget,
)

from terraworkbench_core import api, survey_text_import
from terraworkbench_core.inversion_viewer import ColorState
from terraworkbench_core.survey_explorer import read_survey_page, read_survey_profile
from terraworkbench_core.survey_map import survey_map_channels

try:
    from . import contracts
except ImportError:
    contracts = None

try:
    from .engine import core_bridge, i18n, raster_io, theme as theme_engine, workers
except ImportError:
    core_bridge = i18n = raster_io = theme_engine = workers = None

try:
    from .views import import_dialogs, layer_panel, map_canvas, profile_dock, workspace_panel
except ImportError:
    import_dialogs = layer_panel = map_canvas = profile_dock = workspace_panel = None

from .engine.i18n import tr, translate_labels, translate_message, translator

from .workflows._bridge import WorkTask, fill_table, repository_file
from .workflows.grid_filter_dock import (
    GridFilterStackDock, ProvenanceInspectorDialog, StandaloneGriddingDialog, grid_preview, rgba_image,
)
from .workflows.inversion_studio import DepthEstimationDialog, Inversion3DDialog, InversionViewerDock
from .workflows.potential_structure import PotentialStructureDialog
from .workflows.knowledge_dialog import KnowledgeBaseDialog
from .workflows.survey_job_studio import ConnectedJobStudioDialog


from importlib import import_module

try:
    from qgis_plugin import geosoft_grid, grid_drop
except ImportError:
    geosoft_grid = import_module(__package__ + "._resources.qgis_plugin.geosoft_grid")
    grid_drop = import_module(__package__ + "._resources.qgis_plugin.grid_drop")


class _Map(QGraphicsView):
    """Georeferenced raster and point canvas for installs without desktop views."""

    def __init__(self):
        super().__init__()
        self.setScene(QGraphicsScene(self))
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.crs = None
        self.rasters = {}
        self.overlays = {}

    def _frame(self):
        bounds = self.scene().itemsBoundingRect()
        if not bounds.isEmpty():
            self.scene().setSceneRect(bounds)
            self.fitInView(bounds, Qt.AspectRatioMode.KeepAspectRatio)

    def add_raster(self, path):
        import rasterio

        with rasterio.open(path) as source:
            crs = source.crs
            if self.crs is None:
                self.crs = crs
            if self.crs != crs:
                from rasterio.vrt import WarpedVRT

                if not source.crs or not self.crs:
                    raise ValueError(tr("shell.raster_crs"))
                with WarpedVRT(source, crs=self.crs) as vrt:
                    self._draw_raster(path, vrt)
            else:
                self._draw_raster(path, source)
        self._frame()

    def _draw_raster(self, path, source):
        if path in self.rasters:
            return
        scale = max(1., max(source.shape) / 1300)
        height, width = max(1, int(source.height / scale)), max(1, int(source.width / scale))
        if source.count >= 4 and source.colorinterp[3].name == "alpha":
            pixels = source.read((1, 2, 3, 4), out_shape=(4, height, width))
            image = rgba_image(np.moveaxis(pixels, 0, -1))
        else:
            values = source.read(1, out_shape=(height, width), masked=True).astype(float).filled(np.nan)
            image = grid_preview(values)
        item = self.scene().addPixmap(QPixmap.fromImage(image))
        affine = source.transform
        sx, sy = source.width / width, source.height / height
        item.setTransform(QTransform(affine.a * sx, -affine.d * sx, affine.b * sy,
                                     -affine.e * sy, affine.c, -affine.f))
        item.setZValue(len(self.rasters))
        self.rasters[path] = item

    def add_points(self, payload):
        from pyproj import CRS, Transformer

        xyz = np.asarray(payload["xyz"], float)
        values = np.asarray(payload.get("values", np.ones(len(xyz))), float)
        keep = np.isfinite(xyz[:, :2]).all(axis=1) & np.isfinite(values)
        if not keep.any():
            return
        name, crs = payload["name"], payload.get("crs")
        if crs:
            self.crs = self.crs or CRS.from_user_input(crs)
            projection = Transformer.from_crs(crs, self.crs, always_xy=True)
        elif self.crs:
            raise ValueError(tr("shell.point_crs"))
        else:
            projection = None
        xy = xyz[keep, :2]
        values = values[keep]
        if len(xy) > 12000:
            ids = np.linspace(0, len(xy) - 1, 12000, dtype=int)
            xy, values = xy[ids], values[ids]
        if projection:
            xy = np.column_stack(projection.transform(*xy.T))
        colors = ColorState.from_values(name, values).rgba(values)
        paths = {}
        radius = max(float(np.ptp(xy, axis=0).max()) / 450, .25)
        for (x, y), rgb in zip(xy, colors[:, :3] // 32 * 32):
            outline = paths.setdefault(tuple(rgb), QPainterPath())
            outline.addEllipse(QRectF(x - radius, -y - radius, 2 * radius, 2 * radius))
        group = self.scene().createItemGroup([])
        for rgb, outline in paths.items():
            color = QColor(*[int(v) for v in rgb])
            group.addToGroup(self.scene().addPath(outline, QPen(Qt.PenStyle.NoPen), color))
        group.setZValue(1000 + len(self.overlays))
        key = payload.get("key", name)
        old = self.overlays.get(key)
        if old:
            old.hide()
        self.overlays[key] = group
        self._frame()

    def wheelEvent(self, event):
        factor = 1.2 if event.angleDelta().y() > 0 else 1 / 1.2
        self.scale(factor, factor)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if not getattr(self, "_sized", False) and not self.scene().itemsBoundingRect().isEmpty():
            self._frame()
            self._sized = True


class _Profile(QWidget):
    """Bounded line-profile preview using the core survey reader."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.store = self.database = self.geometry = None
        layout = QVBoxLayout(self)
        self.channel = QComboBox()
        self.summary = QLabel()
        self.plot = QGraphicsView()
        self.plot.setScene(QGraphicsScene(self.plot))
        self.plot.setMinimumHeight(160)
        for widget in (self.channel, self.summary, self.plot):
            layout.addWidget(widget)
        self.channel.currentIndexChanged.connect(self.render)

    def set_database(self, store, database, geometry, rows):
        self.store, self.database, self.geometry = store, database, geometry
        self.channel.blockSignals(True)
        selected = self.channel.currentData()
        self.channel.clear()
        coordinates = (geometry.x, geometry.y, geometry.line)
        for row in rows:
            if row["data_type"] not in ("string", "text") and row["name"] not in coordinates:
                self.channel.addItem(f"{row['name']} [{row['unit']}]", row["name"])
        self.channel.setCurrentIndex(max(0, self.channel.findData(selected)))
        self.channel.blockSignals(False)
        if self.isVisible():
            self.render()

    def render(self):
        if not self.store or not self.channel.currentData():
            return
        scene = self.plot.scene()
        scene.clear()
        geometry = self.geometry
        try:
            result = read_survey_profile(self.store, self.database, self.channel.currentData(),
                                         axis=geometry.fiducial, group=geometry.line,
                                         max_samples=250000, max_points=3000, max_segments=256)
        except (OSError, ValueError) as error:
            self.summary.setText(str(error))
            return
        if not result["segments"]:
            self.summary.setText(tr('No finite profile samples.'))
            return
        lo, hi = result["minimum"], result["maximum"]
        left = min(seg["x"].min() for seg in result["segments"])
        right = max(seg["x"].max() for seg in result["segments"])
        yax = max(hi - lo, 1e-12)
        xax = max(right - left, 1e-12)
        colors = ("#4b9cd3", "#e48243", "#70aa85", "#ad85cf")
        for index, segment in enumerate(result["segments"]):
            px = 800 * (segment["x"] - left) / xax
            py = 180 * (hi - segment["y"]) / yax
            painter = QPainterPath()
            if segment["markers"] or len(px) == 1:
                for x, y in zip(px, py):
                    painter.addEllipse(QRectF(x - 1, y - 1, 2, 2))
            else:
                painter.moveTo(px[0], py[0])
                for x, y in zip(px[1:], py[1:]):
                    painter.lineTo(x, y)
            scene.addPath(painter, QPen(QColor(colors[index % len(colors)]), 1))
        scene.setSceneRect(-4, -4, 808, 188)
        self.plot.fitInView(scene.sceneRect(), Qt.AspectRatioMode.KeepAspectRatio)
        self.summary.setText(tr("shell.readings", count=result["valid_rows"], lo=f"{lo:.4g}", hi=f"{hi:.4g}"))


class TerraWorkbenchMainWindow(QMainWindow):
    def __init__(self, parent=None, *, language="en", theme="dark"):
        super().__init__(parent)
        self.setWindowTitle("TerraWorkbench Desktop")
        self.resize(1450, 860)
        self.language = language
        self.theme = theme
        self.store = self.database = self.active_raster = None
        self.dialogs = set()
        self.tasks = workers.TaskManager(self) if workers else None
        if i18n:
            i18n.set_language(language)
        self.workspace_task = WorkTask(self)
        self.workspace_task.completed.connect(self._workspace_ready)
        self.workspace_task.failed.connect(self._message)
        self.workspace_task.progress.connect(self._message)
        self._drop_queue = grid_drop.SequentialDropQueue(
            lambda callback: QTimer.singleShot(0, callback), lambda: self.workspace_task.busy,
        )
        self.workspace_task.busy_changed.connect(self._drop_queue.resume)
        self._drop_raster_dir = None
        self.setAcceptDrops(True)

        self.map = map_canvas.MapCanvasWidget(self) if map_canvas else _Map()
        self.map.setObjectName("mapCanvas")
        self.map.setMinimumSize(160, 120)
        self.setCentralWidget(self.map)
        self.layer_list = None if layer_panel else QListWidget()
        if self.layer_list is not None:
            self.layer_list.currentTextChanged.connect(self._raster_selected)
        self.layer_dock = (layer_panel.LayerPanelDock(self) if layer_panel
                           else self._dock("Layers", self.layer_list, Qt.DockWidgetArea.LeftDockWidgetArea))
        if layer_panel:
            self.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, self.layer_dock)
            self.layer_dock.provenance_requested.connect(self._layer_provenance)
            self.layer_dock.layers_list.currentItemChanged.connect(self._native_raster_selected)
        if map_canvas:
            self.map.render_failed.connect(self._message)
        if workspace_panel:
            self.workspace_view = workspace_panel.WorkspaceExplorerWidget(parent=self)
            self.table_model = self.workspace_view.table.model()
            self.workspace_view.survey_selected.connect(self._native_survey_selected)
            self.table_model.read_failed.connect(self._message)
        else:
            self.workspace_view = QWidget()
            self.table_model = None
            layout = QVBoxLayout(self.workspace_view)
            self.databases = QComboBox()
            self.databases.currentIndexChanged.connect(self._database_selected)
            self.channels = QTableWidget()
            layout.addWidget(self.databases)
            layout.addWidget(self.channels, 1)
        workspace_scroll = QScrollArea()
        workspace_scroll.setWidgetResizable(True)
        workspace_scroll.setWidget(self.workspace_view)
        self.workspace_dock = self._dock("Workspace", workspace_scroll, Qt.DockWidgetArea.LeftDockWidgetArea)
        profile = profile_dock.ProfileDockWidget(self) if profile_dock else _Profile(self)
        self.profile = profile
        self.profile_dock = self._dock("Profiles", profile, Qt.DockWidgetArea.BottomDockWidgetArea)
        self.profile_dock.hide()
        if isinstance(self.profile, _Profile):
            self.profile_dock.visibilityChanged.connect(lambda visible: self.profile.render() if visible else None)
        self.filters = GridFilterStackDock(self)
        self.filters.raster_created.connect(self.open_raster)
        self.filter_dock = self._dock("Filter stack", self.filters, Qt.DockWidgetArea.RightDockWidgetArea)
        self.filter_dock.hide()
        self.viewer = InversionViewerDock(self)
        self.viewer.map_requested.connect(self._add_points)
        self.inversion_dock = self._dock("Inversion viewer", self.viewer, Qt.DockWidgetArea.RightDockWidgetArea)
        self.inversion_dock.hide()
        self.toolbar = self.addToolBar("TerraWorkbench")
        self.toolbar.setObjectName("workbenchTools")
        self._menus()
        translator.language_changed.connect(self._language_changed)
        self.set_theme(theme)
        self._message(tr("shell.welcome"))

    def trio(self, *labels):
        return translate_labels(*labels, lang=self.language)

    def _dock(self, title, widget, area):
        dock = QDockWidget(title, self)
        dock.setObjectName(title)
        dock.setWidget(widget)
        self.addDockWidget(area, dock)
        return dock

    def _menus(self):
        self.toolbar.clear()
        self.menuBar().clear()

        def menu(*labels):
            return self.menuBar().addMenu(self.trio(*labels))

        def action(parent, labels, fn, toolbar=False):
            item = QAction(self.trio(*labels), parent)
            item.triggered.connect(fn)
            parent.addAction(item)
            if toolbar:
                self.toolbar.addAction(item)
            return item

        file = menu("File", "Archivo", "Arquivo")
        action(file, ("Open workspace…", "Abrir espacio…", "Abrir espaço…"), self._pick_workspace, True)
        action(file, ("New workspace…", "Nuevo espacio…", "Novo espaço…"), lambda: self._pick_workspace(True))
        action(file, ("Open raster…", "Abrir ráster…", "Abrir raster…"), self._pick_raster, True)
        survey = menu("Survey", "Levantamiento", "Levantamento")
        action(survey, ("2D GRAV–MAG profile model…", "Modelo de perfil GRAV–MAG 2D…", "Modelo de perfil GRAV–MAG 2D…"),
               self._potential_forward)
        action(survey, ("Import observations…", "Importar observaciones…", "Importar observações…"), self._import)
        action(survey, ("Connected jobs…", "Trabajos conectados…", "Trabalhos conectados…"), self._survey)
        action(survey, ("Workflow graph…", "Grafo de flujo…", "Grafo de fluxo…"), self._workspace_lineage)
        action(survey, ("Core workflow graph…", "Grafo de procesos Core…", "Grafo de processos Core…"),
               self._core_workflow, True)
        for key, names in (
            ("mag", ("Magnetometry", "Magnetometría", "Magnetometria")),
            ("grav", ("Gravity", "Gravimetría", "Gravimetria")),
            ("rad", ("Radiometry", "Radiometría", "Radiometria")),
        ):
            parent = menu(*names)
            action(parent, ("Connected studio…", "Estudio conectado…", "Estúdio conectado…"),
                   lambda _, discipline=key: self._survey(discipline))
            if key == "grav":
                action(parent, ("Airy isostatic residual…", "Residual isostático Airy…", "Residual isostático Airy…"),
                       self._airy)
        grids = menu("Grids & Filters", "Grillas y Filtros", "Grades e Filtros")
        action(grids, ("Grid channel…", "Grillar canal…", "Interpolar canal…"), self._grid, True)
        action(grids, ("Filter stack", "Pila de filtros", "Pilha de filtros"), self._show_filters, True)
        action(grids, ("Processing history…", "Procedencia…", "Proveniência…"), self._provenance)
        inversion = menu("Depth & 3D Inversion", "Profundidad e Inversión 3D", "Profundidade e Inversão 3D")
        action(inversion, ("Estimate source depth…", "Estimar profundidad…", "Estimar profundidade…"), self._depth)
        action(inversion, ("Potential structure and robustness…", "Estructura de potenciales y robustez…", "Estrutura de potenciais e robustez…"), lambda: self._show(PotentialStructureDialog(self)))
        action(inversion, ("Run 3D inversion…", "Ejecutar inversión 3D…", "Executar inversão 3D…"), self._invert)
        action(inversion, ("Load model NPZ…", "Cargar modelo NPZ…", "Carregar modelo NPZ…"), self._pick_model)
        view = menu("View", "Vista", "Vista")
        for dock, title in (
            (self.layer_dock, ("Layers", "Capas", "Camadas")),
            (self.workspace_dock, ("Workspace", "Espacio de trabajo", "Espaço de trabalho")),
            (self.profile_dock, ("Profiles", "Perfiles", "Perfis")),
            (self.filter_dock, ("Filter stack", "Pila de filtros", "Pilha de filtros")),
            (self.inversion_dock, ("Inversion viewer", "Visor de inversión", "Visualizador de inversão")),
        ):
            dock.setWindowTitle(self.trio(*title))
            view.addAction(dock.toggleViewAction())
        languages = menu("Language", "Idioma", "Idioma")
        for code, title in (("en", "English"), ("es", "Español"), ("pt", "Português")):
            item = action(languages, (title,) * 3, lambda _, key=code: self.set_language(key))
            item.setCheckable(True)
            item.setChecked(code == self.language)
        themes = menu("Theme", "Tema", "Tema")
        self.theme_actions = {}
        for key, labels in (("dark", ("Dark", "Oscuro", "Escuro")), ("light", ("Light", "Claro", "Claro"))):
            item = action(themes, labels, lambda _, name=key: self.set_theme(name))
            item.setCheckable(True)
            item.setChecked(key == self.theme)
            self.theme_actions[key] = item
        help_menu = menu("Help & CC0 Data", "Ayuda y Datos CC0", "Ajuda e Dados CC0")
        action(help_menu, ("Knowledge base…", "Base de conocimiento…", "Base de conhecimento…"), self._knowledge)
        action(help_menu, ("Inversion review by transect…", "Revisión de inversión por transecto…",
                           "Revisão de inversão por transecto…"), lambda: self._knowledge(query="transect"))
        action(help_menu, ("Load bundled examples", "Cargar datos de ejemplo incluidos", "Carregar dados de exemplo incluídos"),
               self.load_examples, True)

    def _workspace_lineage(self):
        if self.database and workspace_panel:
            self.workspace_view._show_lineage()
        else:
            self._message(tr('Select a survey database.'))

    def _core_workflow(self):
        from .workflows.core_workflow_studio import CoreWorkflowStudioDialog

        return self._show(CoreWorkflowStudioDialog(self))

    def _potential_forward(self):
        from .potential_forward import open_editor
        if getattr(self, "_potential_forward_dialog", None) is None:
            self._potential_forward_dialog = open_editor(self, self.language)
            translator.language_changed.connect(self._potential_forward_dialog.set_language)
        self._potential_forward_dialog.show()
        self._potential_forward_dialog.raise_()

    def set_language(self, language):
        if language not in ("en", "es", "pt"):
            raise ValueError("Choose en, es or pt.")
        self.language = language
        if i18n and hasattr(i18n, "set_language"):
            i18n.set_language(language)

    def _language_changed(self, language):
        self.language = language
        self._menus()
        self.statusBar().showMessage(translate_message(self.statusBar().currentMessage()))

    def set_theme(self, theme):
        if theme not in ("dark", "light"):
            raise ValueError("Choose dark or light.")
        self.theme = theme
        for key, item in self.theme_actions.items():
            item.setChecked(key == theme)
        if theme_engine and hasattr(theme_engine, "apply_theme"):
            from PySide6.QtWidgets import QApplication

            theme_engine.apply_theme(QApplication.instance(), theme)
            return
        palette = QPalette()
        colors = (("#18222e", "#101924", "#edf3f9", "#243443", "#3a91cb") if theme == "dark"
                  else ("#edf1f5", "#ffffff", "#172435", "#dbe5ef", "#237aaf"))
        window, base, text, button, highlight = map(QColor, colors)
        for role, color in (
            (QPalette.ColorRole.Window, window), (QPalette.ColorRole.Base, base),
            (QPalette.ColorRole.AlternateBase, window), (QPalette.ColorRole.Text, text),
            (QPalette.ColorRole.WindowText, text), (QPalette.ColorRole.Button, button),
            (QPalette.ColorRole.ButtonText, text), (QPalette.ColorRole.Highlight, highlight),
            (QPalette.ColorRole.HighlightedText, QColor("white")),
        ):
            palette.setColor(role, color)
        self.setPalette(palette)
        self.setStyleSheet(f"""
            QMainWindow {{ background: {window.name()}; }}
            QToolBar, QMenuBar {{ spacing: 8px; padding: 5px; }}
            QDockWidget::title {{ background: {button.name()}; padding: 6px; }}
        """)

    def _message(self, text):
        self.statusBar().showMessage(str(text))

    def _pick_workspace(self, create=False):
        directory = QFileDialog.getExistingDirectory(self, tr('Workspace'))
        if directory:
            self.open_workspace(directory, create=create)

    def open_workspace(self, path, *, create=False):
        try:
            open_store = core_bridge.open_store if core_bridge else api.SurveyStore
            self.store = open_store(path, create=create)
            self.database = None
            self._refresh_workspace()
        except (ValueError, OSError) as error:
            self._message(error)

    def _workspace_ready(self, payload):
        self.store, self.database = payload["store"], payload.get("database")
        self._refresh_workspace()
        for raster in payload.get("rasters", ()):
            self.open_raster(raster)
        if workspace_panel and self.database and payload.get("rasters"):
            self.workspace_view._send_map()
            self.workspace_view._send_profile()

    def _refresh_workspace(self):
        if workspace_panel:
            self._refresh_native_workspace()
            return
        self.databases.blockSignals(True)
        self.databases.clear()
        for entry in self.store.databases():
            self.databases.addItem(entry["name"], entry["id"])
        index = self.databases.findData(self.database)
        self.databases.setCurrentIndex(max(index, 0))
        self.databases.blockSignals(False)
        self._database_selected()

    def _refresh_native_workspace(self):
        explorer = self.workspace_view
        requested = self.database
        if explorer.store is self.store:
            explorer.refresh()
        else:
            explorer.set_store(self.store)
        for row in range(explorer.tree.topLevelItemCount()):
            item = explorer.tree.topLevelItem(row)
            if item.data(0, Qt.ItemDataRole.UserRole)[0] == requested:
                selected = explorer.tree.currentItem()
                if selected is None or selected.data(0, Qt.ItemDataRole.UserRole)[0] != requested:
                    explorer.tree.setCurrentItem(item)
                break

    def _native_survey_selected(self, database):
        self.database = database

    def _database_selected(self):
        self.database = self.databases.currentData()
        if not self.database:
            self.channels.setRowCount(0)
            return
        rows = self.store.channels(self.database)
        fill_table(self.channels, ["Channel", "Unit"], [(row["name"], row["unit"]) for row in rows])
        geom, _ = survey_map_channels(self.store, self.database)
        if isinstance(self.profile, _Profile):
            self.profile.set_database(self.store, self.database, geom, rows)
        if geom.x and geom.y and geom.crs:
            data = read_survey_page(self.store, self.database, [geom.x, geom.y], limit=1500)["data"]
            try:
                points = np.column_stack((data[geom.x], data[geom.y])).astype(float)
                self._add_points(dict(name=self.databases.currentText(), key=self.database, xyz=points, crs=geom.crs))
            except (ValueError, TypeError) as error:
                self._message(error)

    def _add_points(self, payload):
        try:
            self.map.add_points(payload)
        except (ValueError, AttributeError, TypeError) as error:
            self._message(error)

    @staticmethod
    def _drop_paths(mime):
        for url in mime.urls():
            if url.isLocalFile():
                yield Path(url.toLocalFile())

    def _drop_callback(self, path):
        if path.suffix.casefold() == ".grd" and path.is_file():
            return self._open_dropped_grid
        if grid_drop.is_geosoft_gdb(path) or grid_drop.is_open_archive(path):
            return self._open_dropped_survey
        return None

    def dragEnterEvent(self, event):
        if any(self._drop_callback(path) for path in self._drop_paths(event.mimeData())):
            event.acceptProposedAction()
        else:
            super().dragEnterEvent(event)

    def dropEvent(self, event):
        handled = False
        for path in self._drop_paths(event.mimeData()):
            callback = self._drop_callback(path)
            if callback is not None:
                self._drop_queue.enqueue(callback, path)
                handled = True
        if handled:
            event.acceptProposedAction()
        else:
            super().dropEvent(event)

    def _open_dropped_grid(self, path):
        if grid_drop.is_geosoft_grd(path):
            try:
                import rasterio

                try:
                    with rasterio.open(path):
                        pass
                except rasterio.errors.RasterioIOError:
                    path = self._convert_dropped_grid(path)
            except (ImportError, OSError, ValueError, RuntimeError) as error:
                self._message(error)
                return
        self.open_raster(path)

    def _convert_dropped_grid(self, path):
        from harmonica import load_oasis_montaj_grid

        east, north, values, dx, dy = geosoft_grid.regular_grid(load_oasis_montaj_grid(path))
        bounds = (east[0] - dx / 2, north[-1] - dy / 2, east[-1] + dx / 2, north[0] + dy / 2)
        epsg = re.search(r"\d{4,6}", geosoft_grid.read_sidecar_metadata(path).get("EPSG", ""))
        if self._drop_raster_dir is None:
            self._drop_raster_dir = QTemporaryDir(str(Path(gettempdir()) / "terraworkbench-grids-XXXXXX"))
        if not self._drop_raster_dir.isValid():
            raise OSError(self._drop_raster_dir.errorString())
        folder = mkdtemp(dir=self._drop_raster_dir.path())
        return raster_io.save_scalar_geotiff(
            Path(folder) / f"{path.stem}.tif", values, bounds, f"EPSG:{epsg.group()}" if epsg else "",
        )

    def _open_dropped_survey(self, path):
        from terraworkbench_core.gdb_archive import attach_archive

        app_data = Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppLocalDataLocation))
        archive_dir = app_data / "GDB archives"
        workspace = self.store.root if self.store else app_data / "Dropped surveys"
        is_gdb = grid_drop.is_geosoft_gdb(path)

        def work(canceled, progress):
            if is_gdb:
                stat = path.stat()
                identity = (str(path.resolve()), stat.st_size, stat.st_mtime_ns)
                cache = archive_dir / sha256(repr(identity).encode("utf-8")).hexdigest()
                batches = [folder for folder in sorted(cache.glob("*")) if folder.is_dir()]
                source = grid_drop.find_existing_open_archive(path, batches)
                if source is None:
                    progress(translate_labels(
                        "Converting Geosoft GeoDatabase?", "Convirtiendo GeoDatabase Geosoft?",
                        "Convertendo GeoDatabase Geosoft?",
                    ))
                    source = self._convert_dropped_gdb(path, cache, canceled)
            else:
                source = path
            if canceled():
                raise InterruptedError("Canceled")
            progress(translate_labels(
                "Opening verified survey archive?", "Abriendo copia verificada del levantamiento?",
                "Abrindo c?pia verificada do levantamento?",
            ))
            if source.is_file():
                source = source.parent
            target = app_data / "Dropped surveys" if source.resolve() == workspace.resolve() else workspace
            store = api.SurveyStore(target, create=True)
            database = attach_archive(store, source, canceled=canceled)
            return {"store": store, "database": database}

        self.workspace_task.start(work)

    @staticmethod
    def _convert_dropped_gdb(path, destination, canceled):
        bridge = repository_file("qgis_plugin/geosoft_bridge.py")
        if bridge is None or sys.platform != "win32":
            raise ValueError(translate_labels(
                "Open a verified TerraWorkbench archive to use this GDB without Geosoft GX.",
                "Abra una copia verificada de TerraWorkbench para usar este GDB sin Geosoft GX.",
                "Abra uma c?pia verificada do TerraWorkbench para usar este GDB sem Geosoft GX.",
            ))
        destination.mkdir(parents=True, exist_ok=True)
        output = Path(mkdtemp(prefix=f"{path.stem}-", dir=destination))
        command = [sys.executable, str(bridge), "--input", str(path), "--output", str(output), "--open-archive"]
        with subprocess.Popen(
            command, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, encoding="utf-8",
            errors="replace", creationflags=subprocess.CREATE_NO_WINDOW,
        ) as process:
            while True:
                try:
                    _, error = process.communicate(timeout=0.25)
                    break
                except subprocess.TimeoutExpired:
                    if canceled():
                        process.kill()
                        process.communicate()
                        raise InterruptedError("Canceled")
        archive = output / f"{path.stem}.twarchive"
        if process.returncode or not grid_drop.is_open_archive(archive):
            diagnostic = (error or "").strip().splitlines()
            message = translate_labels(
                "GDB conversion requires configured Geosoft GX. You can open an existing verified archive.",
                "La conversi?n de GDB requiere Geosoft GX configurado. Puede abrir una copia verificada existente.",
                "A convers?o de GDB requer Geosoft GX configurado. Voc? pode abrir uma c?pia verificada existente.",
            )
            raise ValueError(f"{message} {diagnostic[-1]}" if diagnostic else message)
        return archive

    def _pick_raster(self):
        title = self.trio("Open raster…", "Abrir ráster…", "Abrir raster…")
        path, _ = QFileDialog.getOpenFileName(self, title, "", "GeoTIFF (*.tif *.tiff)")
        if path:
            self.open_raster(path)

    def open_raster(self, path):
        path = Path(path).expanduser().resolve()
        try:
            if not path.is_file():
                raise FileNotFoundError(str(path))
            self.map.add_raster(path)
        except (ValueError, OSError, TypeError, AttributeError) as error:
            self._message(error)
            return
        if self.layer_list is None:
            self._raster_selected(path)
        else:
            item = self.layer_list.findItems(str(path), Qt.MatchFlag.MatchExactly)
            if not item:
                self.layer_list.addItem(str(path))
            self.layer_list.setCurrentRow(self.layer_list.row(item[0]) if item else self.layer_list.count() - 1)
        self._message(path.name)

    def _native_raster_selected(self, item, _):
        if item is not None:
            layer = self.map.layers.get(item.data(Qt.ItemDataRole.UserRole))
            path = getattr(layer, "path", None)
            if path:
                self._raster_selected(path)

    def _layer_provenance(self, layer_id):
        layer = self.map.layers.get(layer_id)
        path = getattr(layer, "path", None)
        if path:
            self._show_provenance(path)
        else:
            self._message(tr('Select a GeoTIFF layer.'))

    def _raster_selected(self, path):
        if path:
            self.active_raster = Path(path)
            self.filters.source.setText(str(path))

    def load_examples(self, directory=None):
        if self.workspace_task.busy:
            return
        sample = repository_file("sample_data/synthetic")
        if sample is None:
            self._message(tr('Bundled CC0 examples are unavailable.'))
            return
        if not directory:
            directory = Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppLocalDataLocation))
            directory = directory / "TerraWorkbench" / "CC0-synthetic"
        self._message(tr('Loading bundled CC0 examples…'))

        def work(canceled, progress):
            store = api.SurveyStore(directory, create=True)
            manifest = json.loads((sample / "manifest.json").read_text(encoding="utf-8"))
            known = {row["name"]: row["id"] for row in store.databases()}
            for name, details in manifest["files"].items():
                if not name.endswith(".csv"):
                    continue
                path = sample / name
                if path.stem not in known:
                    progress(path.name)
                    options, _, _ = survey_text_import.inspect_text(path)
                    known[path.stem] = store.import_file(
                        path, text_options=options, canceled=canceled,
                        metadata={"crs": details.get("crs", manifest["crs"])},
                    )
            return {"store": store, "database": known.get("synthetic_survey_points"),
                    "rasters": sorted(sample.glob("synthetic_*.tif"))}

        self.workspace_task.start(work)

    def _import(self):
        if not self.store or self.workspace_task.busy:
            self._message(tr('Open or create a workspace first.'))
            return
        if import_dialogs:
            store = self.store
            dialog = import_dialogs.TextImportWizardDialog(store, parent=self)
            dialog.accepted.connect(lambda: self._workspace_ready({"store": store, "database": dialog.result_value})
                                    if self.store is store else None)
            return self._show(dialog)
        path, _ = QFileDialog.getOpenFileName(self, tr('Survey observations'), "", tr("shell.tables"))
        if not path:
            return
        crs, accepted = QInputDialog.getText(self, tr('Coordinate reference system'), tr("shell.crs_example"))
        if not accepted:
            return
        store = self.store

        def work(canceled, progress):
            progress(tr('Importing observations…'))
            options, _, _ = survey_text_import.inspect_text(path)
            database = store.import_file(path, text_options=options, metadata={"crs": crs}, canceled=canceled)
            return {"store": store, "database": database}

        self.workspace_task.start(work)

    def _show(self, dialog):
        self.dialogs.add(dialog)
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialog.finished.connect(lambda _: self.dialogs.discard(dialog))
        dialog.show()
        return dialog

    def _survey(self, discipline=None):
        if self.database:
            dialog = ConnectedJobStudioDialog(self.store, self.database, self, discipline=discipline, language=self.language)
            dialog.job_completed.connect(self._job_done)
            return self._show(dialog)
        self._message(tr('Select a survey database.'))

    def _grid(self):
        if self.database:
            dialog = StandaloneGriddingDialog(self.store, self.database, self, language=self.language)
            dialog.job_completed.connect(self._job_done)
            return self._show(dialog)
        self._message(tr('Select a survey database.'))

    def _job_done(self, result):
        if self.store and self.database == result["database"]:
            self._refresh_workspace()
        for raster in result["rasters"]:
            self.open_raster(raster)

    def _show_filters(self):
        self.filter_dock.show()
        self.filter_dock.raise_()

    def _airy(self):
        self.filters.operator.setCurrentIndex(self.filters.operator.findData("AIRY"))
        self._show_filters()

    def _provenance(self):
        if self.active_raster:
            return self._show_provenance(self.active_raster)
        self._message(tr('Select a raster.'))

    def _show_provenance(self, path):
        try:
            return self._show(ProvenanceInspectorDialog(path, self))
        except (ValueError, OSError) as error:
            self._message(error)

    def _knowledge(self, *, query=""):
        dialog = KnowledgeBaseDialog(self, language=self.language)
        dialog.query.setText(query)
        return self._show(dialog)

    def _depth(self):
        dialog = DepthEstimationDialog(self.active_raster, self)
        dialog.solutions_ready.connect(self._add_points)
        return self._show(dialog)

    def _invert(self):
        dialog = Inversion3DDialog(self.store, self.database, self)
        dialog.inversion_completed.connect(self._load_model)
        return self._show(dialog)

    def _pick_model(self):
        path, _ = QFileDialog.getOpenFileName(self, tr('Inversion result'), "", "NPZ (*.npz)")
        if path:
            self._load_model(path)

    def _load_model(self, path):
        try:
            self.viewer.load_result(path)
        except (ValueError, OSError) as error:
            self._message(error)
            return
        self.inversion_dock.show()
        self.inversion_dock.raise_()

    def closeEvent(self, event):
        self._drop_queue.clear()
        active = [task for task in [self.workspace_task, self.filters.task, self.viewer.render_task,
                                   *(getattr(dialog, "task", None) for dialog in self.dialogs)]
                  if task and task.busy]
        if active:
            for task in active:
                task.cancel()
            self._message(tr('Canceling running tasks…'))
            event.ignore()
            return
        super().closeEvent(event)
