"""Survey project manager. Long I/O runs on a cancellable worker thread."""

from dataclasses import replace
from pathlib import Path
import json
import csv
import uuid
from html import escape
from tempfile import mkdtemp
from threading import Event
import weakref

from qgis.PyQt.QtCore import QSettings, QThread, QTimer, pyqtSignal
from qgis.PyQt.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QGridLayout,
    QMessageBox,
    QProgressDialog,
    QPushButton,
    QTableView,
    QHeaderView,
    QVBoxLayout,
    QWidget,
    QSplitter,
    QTabWidget,
    QMenu,
    QMenuBar,
)
from qgis.core import QgsProject, QgsCoordinateReferenceSystem, QgsRasterLayer

from ..qgis_plugin.qgis_compat import qt_enum
from ..compat.survey_store import SurveyStore
from ..terraworkbench_core.survey_store import available_name
from ..terraworkbench_core.survey_explorer import (
    read_survey_page,
    read_survey_profile,
    survey_group_values,
    compare_survey_profiles,
)
from .i18n import APPEND_DATABASE_ACTION
from .survey_profile_widget import SurveyProfileWidget
from .survey_sheet import (
    SurveySheetModel, background, channel_description, channel_tooltip, channel_label, line_label, line_spans, tr,
)
from .survey_properties_dialog import ACTION as PROPERTIES_ACTION
from qgis.PyQt.QtCore import Qt

KEY_WORKSPACE = "TerraWorkbench/surveyWorkspace"


def describe_result(result):
    """Short, translated status text for a finished database operation."""
    items = result if isinstance(result, (list, tuple)) else [result]
    if result is None or not items:
        return tr("Done.", "Listo.", "Concluído.")
    parts = []
    for item in items:
        if isinstance(item, dict) and item.get("name"):
            text = str(item["name"])
            if item.get("version") is not None:
                text += f" v{item['version']}"
            if isinstance(item.get("rows"), int):
                text += " · " + f"{item['rows']:,} " + tr("rows", "filas", "linhas")
            if item.get("invalid_rows"):
                text += f" · {item['invalid_rows']:,} " + tr("invalid", "inválidas", "inválidas")
            if "filled_values" in item:
                text += f" · {item['filled_values']:,} " + tr("values filled", "valores rellenados", "valores preenchidos")
            if "retained_values" in item:
                text += f" · {item['valid_values']:,} " + tr("valid outputs", "salidas válidas", "saídas válidas")
            parts.append(text)
        elif isinstance(item, (str, Path)) and ("\\" in str(item) or "/" in str(item)):
            parts.append(Path(item).name)
        elif isinstance(item, (str, int, float)):
            parts.append(str(item))
        else:
            return tr("Done.", "Listo.", "Concluído.")
    return tr("Done: ", "Listo: ", "Concluído: ") + "; ".join(parts)


def notify_survey_database(iface, root, database_id, name, owner):
    if iface is None:
        return
    message_bar = iface.messageBar()
    widget = message_bar.createMessage("TerraWorkbench", name)
    button = QPushButton(widget)
    properties = QPushButton(widget)
    properties.setObjectName('noticeViewPropertiesButton')
    actions = QWidget(widget)
    actions_layout = QHBoxLayout(actions)
    actions_layout.setContentsMargins(0, 0, 0, 0)
    actions_layout.addWidget(button)
    actions_layout.addWidget(properties)
    widget.setWidget(actions)
    notices = owner.__dict__.setdefault("_survey_notices", {})
    notices[id(widget)] = widget, button, name, message_bar
    widget.destroyed.connect(lambda _object=None, key=id(widget): notices.pop(key, None))
    translate_survey_notices(owner)
    reference = weakref.ref(owner)

    def open_database():
        target = reference()
        if target is None or getattr(target, "_tw_disposing", False):
            return
        if isinstance(target, SurveyWorkspaceDialog):
            target._close_requested = False
            target.select_database(root, database_id)
            target.show()
            target.raise_()
        else:
            target.workspaceRequested.emit(str(root), database_id)
        message_bar.popWidget(widget)

    button.clicked.connect(open_database)

    def view_properties():
        target = reference()
        if target is None or getattr(target, '_tw_disposing', False):
            return
        if isinstance(target, SurveyWorkspaceDialog):
            workspace = target
        else:
            workspace = SurveyWorkspaceDialog(iface.mainWindow(), iface=iface)
            target._import_properties_workspace = workspace
        workspace.select_database(root, database_id)
        workspace.show()
        from qgis.PyQt.QtCore import QTimer
        if workspace.worker is not None:
            workspace.worker.finished.connect(lambda: QTimer.singleShot(0, lambda: workspace.survey_properties(database=database_id)))
        else:
            workspace.survey_properties(database=database_id)
        message_bar.popWidget(widget)

    properties.clicked.connect(view_properties)
    widget.setDuration(0)
    message_bar.pushItem(widget)


def translate_survey_notices(owner):
    for widget, button, name, _bar in getattr(owner, "_survey_notices", {}).values():
        widget.setText(tr("Survey imported", "Levantamiento importado", "Levantamento importado") + f" · {name}")
        button.setText(tr("Open database", "Abrir base de datos", "Abrir banco de dados"))
        properties = widget.findChild(QPushButton, 'noticeViewPropertiesButton')
        if properties is not None:
            properties.setText(tr('View properties', 'Ver propiedades', 'Ver propriedades'))


def close_survey_notices(owner):
    for widget, _button, _name, bar in tuple(getattr(owner, "_survey_notices", {}).values()):
        bar.popWidget(widget)


class StoreWorker(QThread):
    completed = pyqtSignal(object)
    failed = pyqtSignal(str)
    progress = pyqtSignal(str)
    cancelled = pyqtSignal()

    def __init__(self, operation, parent=None):
        super().__init__(parent)
        self.operation = operation

    def run(self):
        try:
            result = self.operation(
                self.isInterruptionRequested,
                lambda count: self.progress.emit(str(count)),
            )
            self.completed.emit(result)
        except InterruptedError:
            self.cancelled.emit()
        except Exception as error:
            self.failed.emit(str(error))


class SurveyWorkspaceDialog(QDialog):
    profilesRequested = pyqtSignal(object, object)
    inversionRequested = pyqtSignal(str)
    gdbImportRequested = pyqtSignal()

    def __init__(self, parent=None, *, iface=None):
        super().__init__(parent)
        self._translations = []
        self._results = {}
        self._profile_axis_text = None
        self._bind_text(
            self.setWindowTitle,
            "Survey databases",
            "Bases de levantamientos",
            "Bancos de levantamentos",
        )
        self.setWindowFlags(self.windowFlags() | qt_enum(Qt, "WindowType", "WindowMinMaxButtonsHint"))
        self.resize(1120, 760)
        geometry = QSettings().value("TerraWorkbench/surveyWindowGeometry")
        if geometry is not None:
            self.restoreGeometry(geometry)
        self.setMinimumSize(780, 580)
        self.store = None
        self.worker = None
        self._dispose = False
        self._close_requested = False
        self._last_db_ids = ()
        self._page_offset = 0
        self._page_context = None
        self._page_has_next = False
        self._channel_info = {}
        self._sheet_key = None
        self._sheet_columns = []
        self._sheet_channel = None
        self._sheet_row = None
        self._lines = {}
        self._index_cancel = Event()
        self._page_generation = 0
        self._profile_generation = 0
        self._auto_profile = False
        self._show_all_requested = False
        self.iface = iface
        layout = QVBoxLayout(self)
        self.controls = QWidget()
        body = QVBoxLayout(self.controls)
        layout.addWidget(self.controls)
        buttons = QHBoxLayout()
        body.addLayout(buttons)
        for labels, callback in (
            (("New project…", "Nuevo proyecto…", "Novo projeto…"), self.new_project),
            (("Open project…", "Abrir proyecto…", "Abrir projeto…"), self.open_project),
            (
                (
                    "Import text / Parquet…",
                    "Importar texto / Parquet…",
                    "Importar texto / Parquet…",
                ),
                self.import_files,
            ),
        ):
            button = self._translated_widget(QPushButton, *labels)
            button.clicked.connect(callback)
            buttons.addWidget(button)
        buttons.addStretch()
        analysis = QHBoxLayout()
        self.path_label = self._result_label(
            "Create or open a project to organize and import survey files.",
            "Crea o abre un proyecto para organizar e importar archivos de levantamiento.",
            "Crie ou abra um projeto para organizar e importar arquivos de levantamento.",
        )
        self.path_label.setWordWrap(True)
        processes = self._translated_widget(
            QPushButton,
            "All geophysical processes…",
            "Todos los procesos geofísicos…",
            "Todos os processos geofísicos…",
        )
        processes.clicked.connect(self.show_processes)
        analysis.insertWidget(0, processes)
        grid = self._translated_widget(
            QPushButton,
            "Grid selected channel…",
            "Crear grilla del canal seleccionado…",
            "Gerar grade do canal selecionado…",
        )
        self._bind_text(
            grid.setToolTip,
            "Select one survey database and the numeric channel to grid.",
            "Selecciona una base de levantamiento y el canal numérico que quieres convertir en grilla.",
            "Selecione um banco de levantamento e o canal numérico a converter em grade.",
        )
        grid.clicked.connect(self.grid_selected_channel)
        analysis.insertWidget(1, grid)
        analyze = self._translated_widget(
            QPushButton, "Analyze channel", "Analizar canal", "Analisar canal"
        )
        menu = QMenu(analyze)
        for labels, callback in (
            (
                ("Normalize clock…", "Normalizar reloj…", "Normalizar relógio…"),
                self.normalize_clock,
            ),
            (
                (
                    "Segment flight tracks…",
                    "Segmentar trayectorias…",
                    "Segmentar trajetórias…",
                ),
                self.segment_tracks,
            ),
            (
                (
                    "Convert height reference…",
                    "Convertir referencia de altura…",
                    "Converter referência de altura…",
                ),
                self.convert_heights,
            ),
        ):
            action = menu.addAction(tr(*labels))
            self._bind_text(action.setText, *labels)
            action.triggered.connect(callback)
        menu.addSeparator()
        for labels, algorithm in (
            (
                ("Flight QC…", "QC de vuelo…", "QC de voo…"),
                "flight_line_quality_control",
            ),
            (
                ("Line spacing QC…", "QC de espaciamiento…", "QC de espaçamento…"),
                "interline_spacing_quality_control",
            ),
            (
                ("Terrain clearance QC…", "QC de despeje…", "QC de altura livre…"),
                "drape_dem_quality_control",
            ),
            (
                (
                    "Repeat line QC…",
                    "QC de líneas repetidas…",
                    "QC de linhas repetidas…",
                ),
                "repeat_line_quality_control",
            ),
            (
                (
                    "Estimate channel lag…",
                    "Estimar desfase entre canales…",
                    "Estimar atraso entre canais…",
                ),
                "automatic_channel_lag",
            ),
            (
                ("Base station QC…", "QC de estación base…", "QC de estação base…"),
                "base_station_quality_control",
            ),
            (
                (
                    "Magnetic corrections…",
                    "Correcciones magnéticas…",
                    "Correções magnéticas…",
                ),
                "correct_magnetic_survey_lines",
            ),
            (
                (
                    "Crossover leveling…",
                    "Nivelación por cruces…",
                    "Nivelamento por cruzamentos…",
                ),
                "crossover_line_leveling",
            ),
            (
                (
                    "Remove IGRF by date…",
                    "Retirar IGRF por fecha…",
                    "Remover IGRF por data…",
                ),
                "remove_igrf_main_field",
            ),
            (
                (
                    "Scalar magnetic inversion…",
                    "Inversión magnética escalar…",
                    "Inversão magnética escalar…",
                ),
                "invert_magnetic_susceptibility_3d",
            ),
            (
                (
                    "Magnetic vector inversion…",
                    "Inversión magnética vectorial…",
                    "Inversão magnética vetorial…",
                ),
                "invert_magnetic_vector_3d",
            ),
        ):
            action = menu.addAction(tr(*labels))
            self._bind_text(action.setText, *labels)
            action.triggered.connect(
                lambda checked=False, key=algorithm: self.to_qgis(process=key)
            )
        analyze.setMenu(menu)
        self._analysis_menu = menu
        analysis.addWidget(analyze)
        analysis.addStretch()
        body.addWidget(self.path_label)
        body.addLayout(analysis)
        geometry_tools = QHBoxLayout()
        self.crs_label = QLabel()
        self.crs_label.setWordWrap(True)
        geometry_tools.addWidget(self.crs_label, 1)
        for labels, mode in (
            (("Assign coordinates / CRS…", "Asignar coordenadas / CRS…", "Atribuir coordenadas / SRC…"), 0),
            (("Reproject coordinates…", "Reproyectar coordenadas…", "Reprojetar coordenadas…"), 1),
        ):
            button = self._translated_widget(QPushButton, *labels)
            button.clicked.connect(lambda checked=False, m=mode: self.coordinates(mode=m))
            geometry_tools.addWidget(button)
        body.addLayout(geometry_tools)
        splitter = QSplitter(qt_enum(Qt, "Orientation", "Horizontal"))
        body.addWidget(splitter, 1)
        sidebar = QWidget()
        side = QVBoxLayout(sidebar)
        side.setContentsMargins(0, 0, 6, 0)
        side.addWidget(self._translated_widget(QLabel, "Databases", "Bases", "Bancos"))
        hint = self._translated_widget(
            QLabel,
            "Select databases to see their common channels.",
            "Selecciona bases para ver sus canales comunes.",
            "Selecione bancos para ver seus canais comuns.",
        )
        hint.setWordWrap(True)
        side.addWidget(hint)
        splitter.addWidget(sidebar)
        viewer = QWidget()
        view = QVBoxLayout(viewer)
        view.setContentsMargins(6, 0, 0, 0)
        splitter.addWidget(viewer)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([275, 825])
        splitter.setSizes([280, 820])
        self.databases_list = QListWidget()
        self.databases_list.setSelectionMode(
            qt_enum(QAbstractItemView, "SelectionMode", "ExtendedSelection")
        )
        self.databases_list.itemSelectionChanged.connect(self.refresh_channels)
        self.channels_list = QListWidget()
        self.channels_list.setSelectionMode(
            qt_enum(QAbstractItemView, "SelectionMode", "ExtendedSelection")
        )
        side.addWidget(self.databases_list, 1)
        side.addWidget(
            self._translated_widget(
                QLabel,
                "Channels · units · version",
                "Canales · unidades · versión",
                "Canais · unidades · versão",
            )
        )
        side.addWidget(self.channels_list, 2)
        filtering = QHBoxLayout()
        self.filter_toggle = self._translated_widget(
            QPushButton,
            "View / export filters…",
            "Filtros de vista / exportación…",
            "Filtros de visualização / exportação…",
        )
        self.filter_toggle.setCheckable(True)
        self.filter_panel = QWidget()
        filter_layout = QVBoxLayout(self.filter_panel)
        filter_layout.setContentsMargins(0, 0, 0, 0)
        self.filter_toggle.toggled.connect(self.filter_panel.setVisible)
        filter_row = QHBoxLayout()
        filter_row.addWidget(self.filter_toggle)
        filter_row.addStretch()
        view.addLayout(filter_row)
        view.addWidget(self.filter_panel)
        self.filter_panel.hide()
        filtering.addWidget(
            self._translated_widget(
                QLabel,
                "Additional view/export filter",
                "Filtro adicional de vista/exportación",
                "Filtro adicional de visualização/exportação",
            )
        )
        self.filter_channel = QComboBox()
        self.filter_values = QLineEdit()
        self._bind_text(
            self.filter_values.setPlaceholderText,
            "Values separated by commas",
            "Valores separados por comas",
            "Valores separados por vírgulas",
        )
        filtering.addWidget(self.filter_channel)
        filtering.addWidget(self.filter_values)
        filter_layout.addLayout(filtering)
        grouping = QGridLayout()
        self.profile_group = QComboBox()
        self.profile_sensor = QComboBox()
        self.group_values = QLineEdit()
        self.sensor_values = QLineEdit()
        self.group_choices, self.sensor_choices = QComboBox(), QComboBox()
        for choices, entry, source in (
            (self.group_choices, self.group_values, self.profile_group),
            (self.sensor_choices, self.sensor_values, self.profile_sensor),
        ):
            choices.setMinimumContentsLength(8)
            self._translated_option(
                choices, None, "Choose value…", "Elegir valor…", "Escolher valor…"
            )
            choices.currentIndexChanged.connect(
                lambda index, c=choices, e=entry, s=source: (
                    e.setText(
                        '"' + c.itemData(index).replace('"', '""') + '"'
                        if any(ch in c.itemData(index) for ch in ',"')
                        or c.itemData(index) != c.itemData(index).strip()
                        else c.itemData(index)
                    )
                    if c.itemData(index) is not None
                    and c.property("source_channel") == s.currentData()
                    else None
                )
            )
        self._bind_text(
            self.group_values.setPlaceholderText,
            "All / comma-separated values",
            "Todas / valores separados por comas",
            "Todos / valores separados por vírgulas",
        )
        self._bind_text(
            self.sensor_values.setPlaceholderText,
            "All / comma-separated values",
            "Todos / valores separados por comas",
            "Todos / valores separados por vírgulas",
        )
        for row, (label, combo, values) in enumerate(
            (
                (
                    ("Transect channel", "Canal de transecta", "Canal de transecto"),
                    self.profile_group,
                    self.group_values,
                ),
                (
                    ("Sensor channel", "Canal de sensor", "Canal de sensor"),
                    self.profile_sensor,
                    self.sensor_values,
                ),
            )
        ):
            grouping.addWidget(self._translated_widget(QLabel, *label), row, 0)
            grouping.addWidget(combo, row, 1)
            grouping.addWidget(values, row, 2)
        grouping.setColumnStretch(2, 1)
        grouping.addWidget(self.group_choices, 0, 3)
        grouping.addWidget(self.sensor_choices, 1, 3)
        self.discover_groups = self._translated_widget(
            QPushButton,
            "Find transects / sensors",
            "Buscar transectas / sensores",
            "Buscar transectos / sensores",
        )
        self.discover_groups.clicked.connect(self.load_group_values)
        grouping.addWidget(self.discover_groups, 2, 1, 1, 3)
        filter_layout.addLayout(grouping)
        for entry in (self.filter_values, self.group_values, self.sensor_values):
            entry.textChanged.connect(self.update_filter_caption)
        self.actions_button = self._translated_widget(
            QPushButton, "Channel actions…", "Acciones de canales…", "Ações de canais…"
        )
        menu = QMenu(self.actions_button)
        self.actions_button.setMenu(menu)
        self._channel_actions = {}
        self._bind_text(menu.setTitle, "Channel actions…", "Acciones de canales…", "Ações de canais…")
        side.addWidget(self.actions_button)
        self.properties_button = self._translated_widget(QPushButton, *PROPERTIES_ACTION)
        self.properties_button.setObjectName('surveyPropertiesButton')
        self.properties_button.clicked.connect(self.survey_properties)
        side.addWidget(self.properties_button)
        self.import_properties_button = self._translated_widget(
            QPushButton, 'View properties', 'Ver propiedades', 'Ver propriedades')
        self.import_properties_button.setObjectName('importViewPropertiesButton')
        self.import_properties_button.clicked.connect(
            lambda: self.survey_properties(database=getattr(self, '_last_import_database', None)))
        self.import_properties_button.hide()
        side.addWidget(self.import_properties_button)
        for index, (labels, callback) in enumerate(
            (
                (("Preview", "Vista previa", "Prévia"), self.preview),
                (("Calculate…", "Calcular…", "Calcular…"), self.calculate),
                (("Duplicate…", "Duplicar…", "Duplicar…"), self.duplicate),
                (
                    (
                        "Rename / units…",
                        "Renombrar / unidades…",
                        "Renomear / unidades…",
                    ),
                    self.rename,
                ),
                (("Statistics…", "Estadísticas…", "Estatísticas…"), self.channel_statistics),
                (("Archive channel…", "Archivar canal…", "Arquivar canal…"), self.delete_channel),
                (("Restore channel…", "Restaurar canal…", "Restaurar canal…"), self.restore_channel),
                (("Delete permanently…", "Eliminar definitivamente…", "Excluir definitivamente…"), self.purge_channel),
                (("Export CSV", "Exportar CSV", "Exportar CSV"), self.export),
                (
                    (
                        "Add survey to map…",
                        "Añadir levantamiento al mapa…",
                        "Adicionar levantamento ao mapa…",
                    ),
                    self.to_qgis,
                ),
                (("History", "Historial", "Histórico"), self.history),
                (("Workflow graph…", "Grafo de flujo…", "Grafo de fluxo…"), self.workflow_lineage),
                (
                    (
                        "Coordinates and CRS…",
                        "Coordenadas y CRS…",
                        "Coordenadas e SRC…",
                    ),
                    self.coordinates,
                ),
                (
                    ("Filter channel…", "Filtrar canal…", "Filtrar canal…"),
                    self.filter_signal,
                ),
                (
                    ("Channel pipeline…", "Pipeline del canal…", "Pipeline do canal…"),
                    self.channel_pipeline,
                ),
                (
                    (
                        "Connected survey job…",
                        "Trabajo conectado del levantamiento…",
                        "Trabalho conectado do levantamento…",
                    ),
                    self.survey_job,
                ),
                (
                    (
                        "Controls, lag and heading…",
                        "Controles, lag y rumbo…",
                        "Controles, lag e rumo…",
                    ),
                    self.survey_calibration,
                ),
                (
                    ("UAV sensor compensation…", "Compensación de sensores UAV…", "Compensação de sensores UAV…"),
                    self.survey_compensation,
                ),
                (
                    ("Prepare wide sensors…", "Preparar sensores anchos…", "Preparar sensores largos…"),
                    self.wide_sensors,
                ),
            )
        ):
            action = menu.addAction("")
            self._bind_text(action.setText, *labels)
            action.triggered.connect(lambda checked=False, fn=callback: fn())
            self._channel_actions[callback.__name__] = action
        self._build_menus(body)
        self.views = QTabWidget()
        view.addWidget(self.views, 1)
        table_page = QWidget()
        table_layout = QVBoxLayout(table_page)
        table_layout.setContentsMargins(0, 6, 0, 0)
        line_tools = QHBoxLayout()
        self.line_selector = QComboBox()
        self.line_selector.setEditable(True)
        self.line_selector.setInsertPolicy(
            qt_enum(QComboBox, "InsertPolicy", "NoInsert")
        )
        self.line_selector.completer().setFilterMode(
            qt_enum(Qt, "MatchFlag", "MatchContains")
        )
        self.line_previous = self._translated_widget(QPushButton, "‹", "‹", "‹")
        self.line_next = self._translated_widget(QPushButton, "›", "›", "›")
        self.line_previous.setFixedWidth(30)
        self.line_next.setFixedWidth(30)
        self._bind_text(
            self.line_previous.setToolTip,
            "Previous line",
            "Línea anterior",
            "Linha anterior",
        )
        self._bind_text(
            self.line_next.setToolTip, "Next line", "Línea siguiente", "Próxima linha"
        )
        self.line_field = self._translated_widget(
            QPushButton, "Line channel…", "Canal de línea…", "Canal de linha…"
        )
        self.line_field.clicked.connect(self._choose_line_channel)
        columns = self._translated_widget(
            QPushButton, "Columns…", "Columnas…", "Colunas…"
        )
        columns.clicked.connect(self._choose_columns)
        profiles = self._translated_widget(
            QPushButton, "Profiles", "Perfiles", "Perfis"
        )
        profiles.setObjectName("surveyProfiles")
        profiles.clicked.connect(self._open_line_profiles)
        for widget in (
            self.line_previous,
            self.line_selector,
            self.line_next,
            self.line_field,
            columns,
            profiles,
        ):
            line_tools.addWidget(widget, 1 if widget is self.line_selector else 0)
        table_layout.addLayout(line_tools)
        self.line_previous.clicked.connect(
            lambda: self.line_selector.setCurrentIndex(
                self.line_selector.currentIndex() - 1
            )
        )
        self.line_next.clicked.connect(
            lambda: self.line_selector.setCurrentIndex(
                self.line_selector.currentIndex() + 1
            )
        )
        self.line_selector.currentIndexChanged.connect(self._select_line)
        navigation = QHBoxLayout()
        self.page_first = self._translated_widget(
            QPushButton, "First", "Primera", "Primeira"
        )
        self.page_previous = self._translated_widget(
            QPushButton, "Previous", "Anterior", "Anterior"
        )
        self.page_next = self._translated_widget(
            QPushButton, "Next", "Siguiente", "Próxima"
        )
        self.page_reload = self._translated_widget(
            QPushButton, "Load selection", "Cargar selección", "Carregar seleção"
        )
        self.page_size = QComboBox()
        for size in (200, 500, 1000):
            self.page_size.addItem(str(size), size)
        for widget in (
            self.page_first,
            self.page_previous,
            self.page_next,
            self.page_reload,
            self.page_size,
        ):
            navigation.addWidget(widget)
        self.page_first.clicked.connect(lambda: self.load_page(0))
        self.page_previous.clicked.connect(
            lambda: self.load_page(
                max(0, self._page_offset - self.page_size.currentData())
            )
        )
        self.page_next.clicked.connect(
            lambda: self.load_page(self._page_offset + self.page_size.currentData())
        )
        self.page_reload.clicked.connect(self.preview)
        self._bind_text(
            self.page_size.setToolTip,
            "Rows per page",
            "Filas por página",
            "Linhas por página",
        )
        self.page_first.setEnabled(False)
        self.page_previous.setEnabled(False)
        self.page_next.setEnabled(False)
        self.page_controls = QWidget()
        navigation.setContentsMargins(0, 0, 0, 0)
        self.page_controls.setLayout(navigation)
        table_layout.addWidget(self.page_controls)
        self.table = QTableView()
        self.sheet_model = SurveySheetModel(self.table)
        self.sheet_model.failed.connect(
            lambda error: self._set_result(self.page_status, error)
        )
        self.table.setModel(self.sheet_model)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setSectionResizeMode(
            qt_enum(QHeaderView, "ResizeMode", "Fixed")
        )
        self.table.verticalHeader().setDefaultSectionSize(
            self.table.fontMetrics().height() + 8
        )
        self.table.horizontalHeader().setContextMenuPolicy(
            qt_enum(Qt, "ContextMenuPolicy", "CustomContextMenu")
        )
        self.table.horizontalHeader().customContextMenuRequested.connect(
            self._column_menu
        )
        self.table.clicked.connect(self._sheet_clicked)
        self.table.horizontalHeader().sectionClicked.connect(self._sheet_column_clicked)
        self.table.selectionModel().currentChanged.connect(
            lambda current, previous: self._sheet_clicked(current) if current.isValid() else None
        )
        for widget, callback in ((self.databases_list, self._database_menu),
                                 (self.channels_list, self._channel_menu),
                                 (self.line_selector, self._line_menu)):
            widget.setContextMenuPolicy(qt_enum(Qt, "ContextMenuPolicy", "CustomContextMenu"))
            widget.customContextMenuRequested.connect(callback)
        self.table.setEditTriggers(
            qt_enum(QAbstractItemView, "EditTrigger", "NoEditTriggers")
        )
        table_layout.addWidget(self.table, 1)
        self.page_status = self._result_label(
            "Select one database to open its sheet.",
            "Selecciona una base para abrir su hoja.",
            "Selecione um banco para abrir sua planilha.",
        )
        self.page_status.setWordWrap(True)
        table_layout.addWidget(self.page_status)
        self._translated_tab(table_page, "Table", "Tabla", "Tabela")
        profile_page = QWidget()
        profile_layout = QVBoxLayout(profile_page)
        profile_controls = QGridLayout()
        self.profile_channel = QComboBox()
        self.profile_axis = QComboBox()
        self.profile_compare = QComboBox()
        self.profile_compare_mode = QComboBox()
        self._translated_option(
            self.profile_compare_mode,
            "overlay",
            "Overlay A / B",
            "Superponer A / B",
            "Sobrepor A / B",
        )
        self._translated_option(
            self.profile_compare_mode,
            "difference",
            "Difference B − A",
            "Diferencia B − A",
            "Diferença B − A",
        )
        self.profile_load = self._translated_widget(
            QPushButton, "Draw profile", "Dibujar perfil", "Desenhar perfil"
        )
        profile_controls.addWidget(
            self._translated_widget(QLabel, "Channel", "Canal", "Canal"), 0, 0
        )
        profile_controls.addWidget(self.profile_channel, 0, 1)
        profile_controls.addWidget(
            self._translated_widget(QLabel, "X axis", "Eje X", "Eixo X"), 1, 0
        )
        profile_controls.addWidget(self.profile_axis, 1, 1)
        profile_controls.addWidget(self.profile_load, 0, 2, 2, 1)
        profile_controls.setColumnStretch(1, 1)
        self.profile_distance = self._translated_widget(
            QCheckBox,
            "Distance along profile (m), using saved XY / CRS",
            "Distancia del perfil (m), usando XY / CRS guardados",
            "Distância do perfil (m), usando XY / SRC salvos",
        )
        self.profile_distance.toggled.connect(
            lambda checked: self.profile_axis.setEnabled(not checked)
        )
        self._bind_text(
            self.profile_distance.setToolTip,
            "PyProj: CRS unit conversion and ellipsoidal horizontal distance. No vertical datum correction or 3-D path is inferred.",
            "PyProj: conversión de unidades del CRS y distancia horizontal elipsoidal. No se infiere corrección de datum vertical ni trayectoria 3D.",
            "PyProj: conversão de unidades do SRC e distância horizontal elipsoidal. Não se infere correção de datum vertical nem trajetória 3D.",
        )
        profile_controls.addWidget(self.profile_distance, 2, 0, 1, 3)
        profile_controls.addWidget(
            self._translated_widget(QLabel, "Compare B", "Comparar B", "Comparar B"),
            3,
            0,
        )
        profile_controls.addWidget(self.profile_compare, 3, 1)
        profile_controls.addWidget(self.profile_compare_mode, 3, 2)
        profile_layout.addLayout(profile_controls)
        self.profile_legend = QLabel()
        self.profile_legend.setWordWrap(True)
        self.profile_legend.setTextFormat(qt_enum(Qt, "TextFormat", "RichText"))
        profile_layout.addWidget(self.profile_legend)
        self.profile_plot = SurveyProfileWidget()
        self._bind_text(
            self._set_profile_empty_text,
            "Choose a numeric channel and draw its profile.",
            "Elige un canal numérico y dibuja su perfil.",
            "Escolha um canal numérico e desenhe seu perfil.",
        )
        self._bind_text(
            self.profile_plot.setAccessibleName,
            "Channel profile",
            "Perfil de canal",
            "Perfil de canal",
        )
        profile_layout.addWidget(self.profile_plot, 1)
        toolbar = QHBoxLayout()
        for caption, callback in (
            (("+", "+", "+"), lambda: self.profile_plot.zoom(0.8)),
            (("−", "−", "−"), lambda: self.profile_plot.zoom(1.25)),
            (("Fit", "Ajustar", "Ajustar"), self.profile_plot.fit),
            (
                ("Export profile…", "Exportar perfil…", "Exportar perfil…"),
                self.export_profile_view,
            ),
        ):
            button = self._translated_widget(QPushButton, *caption)
            button.clicked.connect(callback)
            toolbar.addWidget(button)
        profile_layout.addLayout(toolbar)
        self.profile_cursor = self._result_label(
            "Wheel: zoom · drag: pan · statistics refer to the full loaded selection",
            "Rueda: zoom · arrastrar: desplazar · estadísticas de toda la selección cargada",
            "Roda: zoom · arrastar: deslocar · estatísticas de toda a seleção carregada",
        )
        self.profile_cursor.setWordWrap(True)
        self.profile_plot.positionChanged.connect(
            lambda value: self._set_result(self.profile_cursor, value)
        )
        profile_layout.addWidget(self.profile_cursor)
        self.profile_statistics = self._result_label(
            "Display only. No channel values are changed.",
            "Solo visualización. No se modifica ningún valor.",
            "Apenas visualização. Nenhum valor é alterado.",
        )
        self.profile_statistics.setWordWrap(True)
        profile_layout.addWidget(self.profile_statistics)
        self.profile_load.clicked.connect(self.load_profile)
        self._translated_tab(profile_page, "Profiles", "Perfiles", "Perfis")
        self.views.currentChanged.connect(self._refresh_sheet_profile)
        self.channels_list.itemSelectionChanged.connect(self._sidebar_channels_changed)
        self.status = self._result_label(
            "Immutable originals · versioned channels · PyArrow/Parquet + SQLite",
            "Originales inmutables · canales versionados · PyArrow/Parquet + SQLite",
            "Originais imutáveis · canais versionados · PyArrow/Parquet + SQLite",
        )
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        from .task_history_widget import TaskHistoryWidget

        self.tasks = TaskHistoryWidget(tr, self)
        self._bind_option(
            self.profile_axis,
            None,
            "Selected sample",
            "Muestra seleccionada",
            "Amostra selecionada",
        )
        self.tasks.cancelRequested.connect(
            self._request_task_interruption
        )
        layout.addWidget(self.tasks)
        self._fill_line_selector()
        self.line_field.setEnabled(False)
        saved = QSettings().value(KEY_WORKSPACE, "", type=str)
        if saved and (Path(saved) / "catalog.sqlite").is_file():
            try:
                self.set_project(saved)
            except Exception as error:
                self._set_result(self.status, str(error))

    def _build_menus(self, body):
        """One discoverable menu bar; existing actions keep their original slots."""
        self.menu_bar = QMenuBar(self.controls)
        self.menu_bar.setNativeMenuBar(False)
        self.menu_bar.setObjectName("surveyMenuBar")
        body.insertWidget(0, self.menu_bar)
        self.workspace_menus = {}
        for key, labels in (
            ("database", ("Database", "Base", "Banco")),
            ("line", ("Line", "Línea", "Linha")),
            ("channel", ("Channel", "Canal", "Canal")),
            ("tools", ("Tools", "Herramientas", "Ferramentas")),
        ):
            menu = self.menu_bar.addMenu("")
            menu.setObjectName("surveyMenu_" + key)
            self._bind_text(menu.setTitle, *labels)
            self.workspace_menus[key] = menu

        def add(menu, labels, callback, key):
            action = menu.addAction("")
            action.setObjectName("surveyAction_" + key)
            self._bind_text(action.setText, *labels)
            action.triggered.connect(lambda checked=False: callback())
            return action

        base = self.workspace_menus["database"]
        add(base, PROPERTIES_ACTION, self.survey_properties, 'survey_properties')
        add(base, APPEND_DATABASE_ACTION, self.append_file, "append_file")
        for key, labels in (
            ("new_project", ("New project…", "Nuevo proyecto…", "Novo projeto…")),
            ("open_project", ("Open project…", "Abrir proyecto…", "Abrir projeto…")),
        ):
            add(base, labels, lambda key=key: getattr(self, key)(), key)
        imports = base.addMenu("")
        imports.setObjectName("surveyMenu_import")
        self._bind_text(imports.setTitle, "Import", "Importar", "Importar")
        add(imports, ("Text, CSV, XYZ or TSV…", "Texto, CSV, XYZ o TSV…", "Texto, CSV, XYZ ou TSV…"),
            self.import_files, "import_text")
        add(imports, ("Parquet…", "Parquet…", "Parquet…"), self.import_files, "import_parquet")
        add(imports, ("Geosoft GeoDatabase (.gdb)…", "GeoDatabase Geosoft (.gdb)…", "GeoDatabase Geosoft (.gdb)…"),
            self.gdbImportRequested.emit, "import_gdb")
        base.addAction(self._channel_actions["export"])
        base.addSeparator()
        for key, labels in (
            ("rename", ("Rename database…", "Renombrar base…", "Renomear banco…")),
            ("duplicate", ("Duplicate database…", "Duplicar base…", "Duplicar banco…")),
            ("delete", ("Archive database…", "Archivar base…", "Arquivar banco…")),
            ("restore", ("Restore database…", "Restaurar base…", "Restaurar banco…")),
            ("purge", ("Delete permanently…", "Eliminar definitivamente…", "Excluir definitivamente…")),
        ):
            add(base, labels, lambda key=key: self.database_action(key), "database_" + key)
        base.addSeparator()
        base.addAction(self._channel_actions["coordinates"])
        add(base, ("Reproject coordinates…", "Reproyectar coordenadas…", "Reprojetar coordenadas…"),
            lambda: self.coordinates(mode=1), "reproject")
        base.addAction(self._channel_actions["to_qgis"])
        base.addAction(self._channel_actions["workflow_lineage"])
        from .survey_dem_dialog import survey_dem_title
        base.addAction(survey_dem_title(), self._open_survey_dem)

        line = self.workspace_menus["line"]
        add(line, ("Choose line…", "Elegir línea…", "Escolher linha…"), lambda: self.line_selector.showPopup(), "choose_line")
        add(line, ("All rows", "Todas las filas", "Todas as linhas"),
            lambda: self.line_selector.setCurrentIndex(self.line_selector.count() - 1), "all_lines")
        add(line, ("Line channel…", "Canal de línea…", "Canal de linha…"), self._choose_line_channel, "line_channel")
        add(line, ("Profiles", "Perfiles", "Perfis"), self._open_line_profiles, "profiles")
        for key, labels in (
            ("traverse", ("Set traverse", "Asignar vuelo", "Atribuir voo")),
            ("tie", ("Set tie", "Asignar control", "Atribuir controle")),
            ("other", ("Set other", "Asignar otra", "Atribuir outra")),
        ):
            add(line, labels, lambda key=key: self.line_type(key), "line_type_" + key)

        from .database_tools_dialog import TITLES as DATABASE_TITLES
        for key in ("split", "join", "statistics"):
            add(line, DATABASE_TITLES[key], lambda key=key: self.database_tool(key), "db_" + key)

        from .database_structure_dialog import TITLES as STRUCTURE_TITLES
        for key in ("renumber", "reverse", "kinematics"):
            add(line, STRUCTURE_TITLES[key], lambda key=key: self.database_structure_tool(key), "db_" + key)
        for key in ("clip", "resample"):
            add(self.workspace_menus["database"], STRUCTURE_TITLES[key], lambda key=key: self.database_structure_tool(key), "db_" + key)
        channel = self.workspace_menus["channel"]
        for key in ("preview", "calculate", "filter_signal"):
            channel.addAction(self._channel_actions[key])
        from .channel_operation_dialog import TITLES
        for key in ("fill_gaps", "decimate", "derivative"):
            add(channel, TITLES[key], lambda key=key: self.channel_operation(key), key)
        channel.addSeparator()
        for key in ("duplicate", "rename", "channel_statistics"):
            channel.addAction(self._channel_actions[key])
        add(channel, STRUCTURE_TITLES["format"], lambda: self.database_structure_tool("format"), "db_format")
        add(channel, ("Histogram…", "Histograma…", "Histograma…"), self.channel_histogram, "histogram")
        for key in ("delete_channel", "restore_channel", "purge_channel", "history", "channel_pipeline", "workflow_lineage"):
            channel.addAction(self._channel_actions[key])

        tools = self.workspace_menus["tools"]
        for key in ("survey_job", "survey_calibration", "survey_compensation", "wide_sensors"):
            tools.addAction(self._channel_actions[key])
        add(tools, ("Grid selected channel…", "Crear grilla del canal seleccionado…", "Gerar grade do canal selecionado…"), self.grid_selected_channel, "grid")
        tools.addMenu(self._analysis_menu)
        self._bind_text(self._analysis_menu.setTitle, "Analyze channel", "Analizar canal", "Analisar canal")
        add(tools, ("All geophysical processes…", "Todos los procesos geofísicos…", "Todos os processos geofísicos…"), self.show_processes, "all_processes")

    def channel_operation(self, operation):
        selection = self.require_selection(channels=False, single=True)
        if not selection:
            return
        from .channel_operation_dialog import FillGapsDialog, DecimateChannelDialog, AlongLineDerivativeDialog
        from ..terraworkbench_core.channel_operations import publish_channel_operation
        database, names = selection[0][0], selection[1]
        cls = {"fill_gaps": FillGapsDialog, "decimate": DecimateChannelDialog, "derivative": AlongLineDerivativeDialog}[operation]
        dialog = cls(self.store, database, names[0] if names else "", self, line=getattr(self, "_line_channel", ""))
        try:
            if dialog.exec() != qt_enum(QDialog, "DialogCode", "Accepted"):
                return
            options, source, output = dialog.options, dialog.input_name, dialog.output_name
        finally:
            dialog.deleteLater()
        store = self.store
        names = {source, options.line} | ({options.axis} if options.domain != "samples" else set())
        versions = {c["name"]: c["version_id"] for c in store.channels(database) if c["name"] in names}
        self.start(lambda cancel, progress: publish_channel_operation(
            store, database, source, output, options, cancel=cancel, progress=progress,
            expected_versions=versions))

    def channel_histogram(self):
        selection = self.require_selection(single=True)
        if not selection or len(selection[1]) != 1:
            return
        from ..terraworkbench_core.channel_operations import channel_histogram
        from .channel_histogram_dialog import ChannelHistogramDialog
        database, channel = selection[0][0], selection[1][0]
        store, filters = self.store, self.filters()
        line = self.line_selector.currentData()
        if line is not None and getattr(self, "_line_channel", None):
            filters[self._line_channel] = [str(line)]

        def show(result):
            self._set_result(self.status, lambda: describe_result(result))
            dialog = ChannelHistogramDialog(result, self)
            dialog.setAttribute(qt_enum(Qt, "WidgetAttribute", "WA_DeleteOnClose"))
            dialog.show()
        self.start(lambda cancel, progress: channel_histogram(store, database, channel,
            filters=filters, cancel=cancel, progress=progress), show)

    def _bind_text(self, setter, *labels):
        self._translations.append((setter, labels))
        setter(tr(*labels))

    def _translated_widget(self, widget_class, *labels):
        widget = widget_class()
        self._bind_text(widget.setText, *labels)
        return widget

    def _translated_tab(self, page, *labels):
        index = self.views.addTab(page, "")
        self._bind_text(lambda value: self.views.setTabText(index, value), *labels)

    def _bind_option(self, combo, key, *labels):
        def update(value):
            index = combo.findData(key)
            if index >= 0:
                combo.setItemText(index, value)

        self._bind_text(update, *labels)

    def _translated_option(self, combo, key, *labels):
        combo.addItem("", key)
        self._bind_option(combo, key, *labels)

    def _set_profile_empty_text(self, value):
        self.profile_plot.empty_text = value
        self.profile_plot.update()

    def _result_label(self, *labels):
        widget = QLabel()
        self._set_result(widget, lambda: tr(*labels))
        return widget

    def _set_result(self, widget, value):
        if callable(value):
            self._results[widget] = value
            widget.setText(value())
        else:
            self._results.pop(widget, None)
            widget.setText(value)

    def retranslate(self):
        for setter, labels in self._translations:
            setter(tr(*labels))
        for widget, render in self._results.items():
            widget.setText(render())
        self.update_filter_caption()
        self._update_crs_header(self.selected_databases())
        self.sheet_model.retranslate()
        translate_survey_notices(self)
        self._fill_line_selector(preserve=True)
        for index in range(self.channels_list.count()):
            item = self.channels_list.item(index)
            if channel := self._channel_info.get(item.data(256)):
                item.setToolTip(channel_tooltip(channel))
        if self._profile_axis_text is not None:
            self.profile_plot.x_label = self._profile_axis_text()
            self.profile_plot.update()
        self.tasks.retranslate()
        if self.worker is not None:
            self.progress_dialog.setCancelButtonText(
                tr("Cancel", "Cancelar", "Cancelar")
            )
            rows = self.tasks.active["rows"] if self.tasks.active else None
            self.progress_dialog.setLabelText(
                tr("Rows: ", "Filas: ", "Linhas: ") + rows
                if rows is not None
                else tr("Working…", "Procesando…", "Processando…")
            )

    def set_project(self, path, create=False):
        self.store = SurveyStore(path, create=create)
        QSettings().setValue(KEY_WORKSPACE, str(self.store.root))
        self._set_result(self.path_label, str(self.store.root))
        self.tasks.use_workspace(self.store.root)
        self.refresh()

    def select_database(self, path, database_id):
        if self.store is None or self.store.root != Path(path).resolve():
            self.set_project(path)
        else:
            self.refresh()
        for index in range(self.databases_list.count()):
            item = self.databases_list.item(index)
            if item.data(256) == database_id:
                self.databases_list.blockSignals(True)
                self.databases_list.clearSelection()
                self.databases_list.setCurrentRow(index)
                item.setSelected(True)
                self.databases_list.blockSignals(False)
                self.refresh_channels()
                self._show_all_requested = False
                self.views.setCurrentIndex(0)
                if self._lines:
                    self.line_selector.setCurrentIndex(0)
                break

    def show_processes(self):
        from .process_centre import ProcessCentre

        dialog = ProcessCentre(self)
        dialog.exec()
        dialog.deleteLater()

    def new_project(self):
        parent = QFileDialog.getExistingDirectory(
            self, tr("Parent folder", "Carpeta contenedora", "Pasta principal")
        )
        if not parent:
            return
        name, ok = QInputDialog.getText(
            self,
            tr("New project", "Nuevo proyecto", "Novo projeto"),
            tr("Folder name", "Nombre de carpeta", "Nome da pasta"),
        )
        if not ok or not name.strip():
            return
        if name in (".", "..") or any(c in name for c in '/\\:*?"<>|'):
            self.fail(
                tr(
                    "Invalid folder name",
                    "Nombre de carpeta inválido",
                    "Nome de pasta inválido",
                )
            )
            return
        try:
            self.set_project(Path(parent) / name, create=True)
        except Exception as error:
            self.fail(str(error))

    def open_project(self):
        path = QFileDialog.getExistingDirectory(
            self, tr("Project folder", "Carpeta de proyecto", "Pasta do projeto")
        )
        if path:
            try:
                self.set_project(path)
            except Exception as error:
                self.fail(str(error))

    def refresh(self):
        selected = set(self.selected_databases())
        self.databases_list.blockSignals(True)
        self.databases_list.clear()
        if self.store:
            for row in self.store.databases():
                item = QListWidgetItem(f"{row['name']} ({row['rows']:,})")
                item.setData(256, row["id"])
                self.databases_list.addItem(item)
                item.setSelected(row["id"] in selected)
            if not self.databases_list.selectedItems() and self.databases_list.count():
                self.databases_list.item(0).setSelected(True)
        self.databases_list.blockSignals(False)
        self.refresh_channels()

    def selected_databases(self):
        selected = [item.data(256) for item in self.databases_list.selectedItems()]
        if not selected and self.databases_list.count() == 1:
            return [self.databases_list.item(0).data(256)]
        return selected

    def selected_channels(self):
        columns = self.table.selectionModel().selectedColumns()
        if columns:
            return [self.sheet_model.channels[index.column()]["name"] for index in columns
                    if index.column() < len(self.sheet_model.channels)]
        if self._sheet_channel in self._channel_info:
            return [self._sheet_channel]
        return self._sidebar_channels()

    def _sidebar_channels(self):
        return [item.data(256) for item in self.channels_list.selectedItems()]

    def refresh_channels(self):
        selected = set(self._sidebar_channels())
        self.channels_list.blockSignals(True)
        filter_name = self.filter_channel.currentData()
        choices = [
            (self.profile_compare, self.profile_compare.currentData()),
            (self.profile_channel, self.profile_channel.currentData()),
            (self.profile_axis, self.profile_axis.currentData()),
            (self.profile_group, self.profile_group.currentData()),
            (self.profile_sensor, self.profile_sensor.currentData()),
        ]
        self.channels_list.clear()
        self.filter_channel.clear()
        self.filter_channel.addItem("—", None)
        ids = self.selected_databases()
        self._update_crs_header(ids)
        changed = tuple(ids) != self._last_db_ids
        self._channel_info = {}
        for combo, _ in choices:
            combo.clear()
            if combo is self.profile_axis:
                combo.addItem(
                    tr(
                        "Selected sample", "Muestra seleccionada", "Amostra selecionada"
                    ),
                    None,
                )
            elif combo is not self.profile_channel:
                combo.addItem("—", None)
        if changed:
            self._last_db_ids = tuple(ids)
            self._page_context = None
            self._page_offset = 0
            self._page_has_next = False
            self._show_all_requested = False
            self._set_result(
                self.page_status,
                lambda: tr(
                    "Select one database to open its sheet.",
                    "Selecciona una base para abrir su hoja.",
                    "Selecione um banco para abrir sua planilha.",
                ),
            )
            self.profile_plot.clear()
            self._profile_axis_text = None
            self.profile_legend.clear()
            self._set_result(
                self.profile_statistics,
                lambda: tr(
                    "Select a channel to inspect.",
                    "Selecciona un canal para inspeccionar.",
                    "Selecione um canal para inspecionar.",
                ),
            )
            self.page_first.setEnabled(False)
            self.page_previous.setEnabled(False)
            self.page_next.setEnabled(False)
            self.group_values.clear()
            self.sensor_values.clear()
            self.filter_values.clear()
            for value_choices in (self.group_choices, self.sensor_choices):
                value_choices.clear()
                value_choices.addItem(
                    tr("Choose value…", "Elegir valor…", "Escolher valor…"), None
                )
        if not ids or not self.store:
            self.channels_list.blockSignals(False)
            self._refresh_sheet(ids)
            return
        rows = self.store.channels(ids[0])
        common = {c["name"] for c in rows}
        for database in ids[1:]:
            common.intersection_update(c["name"] for c in self.store.channels(database))
        for row in rows:
            if row["name"] not in common:
                continue
            self._channel_info[row["name"]] = row
            item = QListWidgetItem(channel_description(row) if len(ids) == 1 else channel_label(row))
            item.setData(256, row["name"])
            item.setToolTip(channel_tooltip(row))
            self.channels_list.addItem(item)
            item.setSelected(row["name"] in selected)
            self.filter_channel.addItem(channel_label(row), row["name"])
            for combo, _ in choices:
                combo.addItem(channel_label(row), row["name"])
        self.filter_channel.setCurrentIndex(
            max(0, self.filter_channel.findData(filter_name))
        )
        for combo, value in choices:
            combo.setCurrentIndex(max(0, combo.findData(value)))
        if changed and len(ids) == 1:
            metadata = json.loads(
                next(d for d in self.store.databases() if d["id"] == ids[0])["metadata"]
            )
            roles = metadata.get("channel_roles", {})
            by_id = {row["id"]: row["name"] for row in rows}
            date = by_id.get(roles.get("date"))
            if date:
                self.filter_channel.setCurrentIndex(self.filter_channel.findData(date))
            for combo, role, aliases in (
                (self.profile_group, "line", ("line", "track", "transect", "traverse")),
                (self.profile_sensor, "sensor", ("sensor", "sensor_id", "sensor id")),
            ):
                suggested = by_id.get(roles.get(role)) or next(
                    (name for name in common if name.lower() in aliases), None
                )
                if suggested:
                    combo.setCurrentIndex(max(0, combo.findData(suggested)))
        self.channels_list.blockSignals(False)
        self._refresh_sheet(ids)

    def _sheet_setting(self, name):
        return f"TerraWorkbench/surveySheet/{self.selected_databases()[0]}/{name}"

    def _refresh_sheet(self, ids, force=False):
        if len(ids) != 1 or self.store is None:
            self._index_cancel.set()
            self._page_generation += 1
            self._profile_generation += 1
            self._sheet_key = None
            self._sheet_columns = []
            self._line_channel = None
            self._lines = {}
            self.sheet_model.reset([])
            self._fill_line_selector()
            self.line_field.setEnabled(False)
            self.page_controls.hide()
            return
        from ..terraworkbench_core.survey_map import survey_map_channels

        database = next(row for row in self.store.databases() if row["id"] == ids[0])
        stored = self.store._sheet_channels(ids[0])
        key = (self.store.root, ids[0], database["metadata"],
               tuple((row["name"], row["unit"], row["version_id"]) for row in stored))
        if key == self._sheet_key and not force:
            return
        previous = self.line_selector.currentData() if self._sheet_key and key[:2] == self._sheet_key[:2] else None
        self._sheet_key = key
        self._index_cancel.set()
        self._index_cancel = Event()
        self._page_generation += 1
        self._profile_generation += 1
        self._sheet_channel = self._sheet_row = None
        channels, metadata = survey_map_channels(self.store, ids[0])
        by_id = {channel["id"]: channel["name"] for channel in stored}
        by_name = {channel["name"]: channel for channel in stored}
        roles = metadata.get("channel_roles", {})
        override = QSettings().value(self._sheet_setting("line"), "", type=str)
        self._line_channel = by_id.get(override) or by_id.get(roles.get("line")) or channels.line
        self.sheet_model.line_channel = self._line_channel
        leading = [self._line_channel, channels.fiducial or channels.time, channels.x, channels.y]
        ordered = dict.fromkeys(name for name in [*leading, *by_name] if name in by_name)
        self._sheet_columns = [by_name[name] for name in ordered]
        self._lines = {}
        self.sheet_model.reset(self._sheet_columns)
        self._apply_columns()
        self._fill_line_selector()
        self.line_field.setEnabled(bool(stored))
        self.page_controls.hide()
        if not self._line_channel:
            self._select_line()
            return
        self._set_result(self.page_status, lambda: tr(
            "Reading line identifiers…", "Leyendo identificadores de línea…",
            "Lendo identificadores de linha…",
        ))
        store, field, canceled = self.store, self._line_channel, self._index_cancel
        background(
            (canceled, previous),
            lambda: line_spans(store, ids[0], field, channels.line_type, metadata, canceled.is_set),
            self._line_index_ready,
        )

    def _line_index_ready(self, key, result, error):
        canceled, previous = key
        if canceled is not self._index_cancel or canceled.is_set():
            return
        self._lines = result or {}
        self._fill_line_selector(value=previous)
        if self._show_all_requested:
            self.line_selector.blockSignals(True)
            self.line_selector.setCurrentIndex(self.line_selector.count() - 1)
            self.line_selector.blockSignals(False)
            self._update_line_arrows()
            if self._page_context is not None or self.worker is not None:
                return
        self._select_line()
        if error:
            self._set_result(self.status, error)

    def _fill_line_selector(self, preserve=False, value=None):
        if preserve:
            value = self.line_selector.currentData()
        was_all = preserve and value is None
        self.line_selector.blockSignals(True)
        self.line_selector.clear()
        kinds = {
            "traverse": tr("Traverse", "Vuelo", "Voo"),
            "tie": tr("Tie", "Control", "Controle"),
            "other": tr("Other", "Otra", "Outra"),
        }
        for line, (_, _, kind) in self._lines.items():
            title = line_label(line)
            label = kinds.get(kind)
            self.line_selector.addItem(f"{title} · {label}" if label else title, line)
        self.line_selector.addItem(tr("All rows", "Todas las filas", "Todas as linhas"), None)
        index = self.line_selector.count() - 1 if was_all else self.line_selector.findData(value)
        self.line_selector.setCurrentIndex(max(0, index) if value is not None or was_all else 0)
        self.line_selector.setEnabled(bool(self._lines))
        self.line_selector.blockSignals(False)
        channel = getattr(self, "_line_channel", None)
        caption = tr("Line channel…", "Canal de línea…", "Canal de linha…")
        if channel:
            channel = channel_label(self._channel_info.get(channel, {"name": channel}))
            short = self.line_field.fontMetrics().elidedText(
                channel, qt_enum(Qt, "TextElideMode", "ElideMiddle"), 135
            )
            self.line_field.setText(f"{caption.rstrip('…')}: {short}")
            self.line_field.setToolTip(f"{caption.rstrip('…')}: {channel}")
        else:
            self.line_field.setText(caption)
            self.line_field.setToolTip(caption)
        self._update_line_arrows()

    def _update_line_arrows(self):
        current = self.line_selector.currentIndex()
        count = len(self._lines)
        self.line_previous.setEnabled(count > 0 and current > 0)
        self.line_next.setEnabled(0 <= current < count - 1)

    def _select_line(self, *_args):
        self._update_line_arrows()
        self._sheet_row = None
        self.profile_plot.set_selected_sample(None)
        self._page_generation += 1
        line = self.line_selector.currentData()
        self._show_all_requested = line is None and bool(self._lines)
        self.page_controls.setVisible(line is None and bool(self._sheet_columns))
        if line is None:
            if self._sheet_columns:
                self.sheet_model.reset(self._sheet_columns)
                self._apply_columns()
                self.load_page(0, automatic=True)
            return
        spans, ends, _ = self._lines[line]
        self.sheet_model.reset(self._sheet_columns, store=self.store, spans=spans, ends=ends)
        self._apply_columns()
        self.table.scrollToTop()
        self._set_result(self.page_status, lambda: tr(
            "{count:,} rows · read-only", "{count:,} filas · solo lectura",
            "{count:,} linhas · somente leitura",
        ).format(count=ends[-1]))
        self._refresh_sheet_profile()

    def _open_survey_dem(self):
        from .integrated_scene import IntegratedScene
        from .survey_dem_dialog import open_survey_dem

        if self.iface is None or self.store is None:
            return
        ids = self.selected_databases()
        open_survey_dem(self.iface, IntegratedScene.current(self.iface), (self.store, ids[0] if len(ids) == 1 else None))

    def _open_line_profiles(self):
        ids = self.selected_databases()
        if self.store is not None and len(ids) == 1:
            self.profilesRequested.emit(self.store, dict(
                database=ids[0], line=self.line_selector.currentData(),
                field=self._line_channel, indexed=self._lines or None,
                channels=self._sidebar_channels() or [self._sheet_channel],
            ))

    def _choose_line_channel(self):
        if not self._sheet_columns:
            return
        automatic = tr("Automatic", "Automático", "Automático")
        names = [channel["name"] for channel in self._sheet_columns]
        labels = [channel_label(channel) for channel in self._sheet_columns]
        options = [automatic, *labels]
        initial = names.index(self._line_channel) + 1 if self._line_channel in names else 0
        chosen, ok = QInputDialog.getItem(self, self.line_field.text(), tr(
            "Line identifier", "Identificador de línea", "Identificador de linha",
        ), options, initial, False)
        if ok:
            name = names[labels.index(chosen)] if chosen in labels else None
            value = self._channel_info[name]["id"] if name else ""
            QSettings().setValue(self._sheet_setting("line"), value)
            self._refresh_sheet(self.selected_databases(), force=True)

    def _hidden_columns(self):
        return set(QSettings().value(self._sheet_setting("hidden"), [], type=list)) if self._sheet_columns else set()

    def _apply_columns(self):
        hidden = self._hidden_columns()
        metrics = self.table.fontMetrics()
        for index, channel in enumerate(self.sheet_model.channels):
            self.table.setColumnHidden(index, channel["id"] in hidden)
            width = max(metrics.horizontalAdvance(channel[key]) for key in ("name", "unit"))
            self.table.setColumnWidth(index, max(92, width + 24))
        self.table.horizontalHeader().setMinimumHeight(metrics.height() * 2 + 8)

    def _save_columns(self, hidden):
        if self._sheet_columns and len(hidden) < len(self._sheet_columns):
            QSettings().setValue(self._sheet_setting("hidden"), sorted(hidden))
            self._apply_columns()
            self._refresh_sheet_profile()

    def _choose_columns(self):
        if not self._sheet_columns:
            return
        dialog = QDialog(self)
        dialog.setWindowTitle(tr("Columns", "Columnas", "Colunas"))
        layout = QVBoxLayout(dialog)
        checks = QListWidget(dialog)
        layout.addWidget(checks)
        hidden = self._hidden_columns()
        checked = qt_enum(Qt, "CheckState", "Checked")
        unchecked = qt_enum(Qt, "CheckState", "Unchecked")
        for channel in self._sheet_columns:
            item = QListWidgetItem(channel_description(channel), checks)
            item.setData(256, channel["id"])
            item.setCheckState(unchecked if channel["id"] in hidden else checked)
        ok = qt_enum(QDialogButtonBox, "StandardButton", "Ok")
        cancel = qt_enum(QDialogButtonBox, "StandardButton", "Cancel")
        buttons = QDialogButtonBox(ok | cancel, parent=dialog)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        checks.itemChanged.connect(lambda _item: buttons.button(ok).setEnabled(
            any(checks.item(index).checkState() == checked for index in range(checks.count()))
        ))
        if dialog.exec():
            self._save_columns({checks.item(index).data(256) for index in range(checks.count())
                                if checks.item(index).checkState() != checked})
        dialog.deleteLater()

    def _column_menu(self, point):
        header = self.table.horizontalHeader()
        section = header.logicalIndexAt(point)
        if section < 0:
            return
        channel = self.sheet_model.channels[section]
        self._sheet_column_clicked(section)
        hidden = self._hidden_columns()
        menu = QMenu(header)
        menu.addMenu(self.actions_button.menu())
        hide = menu.addAction(tr("Hide column", "Ocultar columna", "Ocultar coluna"))
        hide.setEnabled(len(hidden) < len(self._sheet_columns) - 1)
        hide.triggered.connect(lambda: self._save_columns(hidden | {channel["id"]}))
        menu.addAction(tr("Columns…", "Columnas…", "Colunas…"), self._choose_columns)
        menu.exec(header.mapToGlobal(point))
        menu.deleteLater()

    def _sidebar_channels_changed(self):
        self.table.clearSelection()
        self._sheet_channel = None
        self._refresh_sheet_profile()

    def _sheet_column_clicked(self, section):
        if 0 <= section < len(self.sheet_model.channels):
            self._sheet_channel = self.sheet_model.channels[section]["name"]
            self._refresh_sheet_profile()

    def _sheet_clicked(self, index):
        if not index.isValid() or index.column() >= len(self.sheet_model.channels):
            return
        self._sheet_channel = self.sheet_model.channels[index.column()]["name"]
        self._sheet_row = index.row() + 1 if self.line_selector.currentData() is not None else None
        if self._auto_profile:
            self.profile_plot.set_selected_sample(self._sheet_row)

    def require_selection(self, channels=True, single=False):
        ids, names = self.selected_databases(), self.selected_channels()
        if (
            not self.store
            or not ids
            or (channels and not names)
            or (single and len(ids) != 1)
        ):
            self.fail(
                tr(
                    "Select a project, database(s) and channel(s); this action may require one database.",
                    "Selecciona un proyecto, bases y canales; esta acción puede requerir una sola base.",
                    "Selecione um projeto, bancos e canais; esta ação pode exigir apenas um banco.",
                )
            )
            return None
        return ids, names

    def filters(self):
        result = {}
        for combo, entry in (
            (self.filter_channel, self.filter_values),
            (self.profile_group, self.group_values),
            (self.profile_sensor, self.sensor_values),
        ):
            key = combo.currentData()
            values = [
                value
                for value in next(
                    csv.reader([entry.text().strip()], skipinitialspace=True), []
                )
                if value
            ]
            if key and values:
                result[key] = (
                    [v for v in values if v in result[key]] if key in result else values
                )
        return result

    def update_filter_caption(self, *_):
        active = len(self.filters())
        self.filter_toggle.setText(
            tr(
                "View / export filters · {n} active",
                "Filtros de vista / exportación · {n} activos",
                "Filtros de visualização / exportação · {n} ativos",
            ).format(n=active)
        )

    def load_group_values(self):
        selected = self.require_selection(channels=False, single=True)
        if not selected:
            return
        names = [
            name
            for name in (
                self.profile_group.currentData(),
                self.profile_sensor.currentData(),
            )
            if name
        ]
        if not names:
            self.fail(
                tr(
                    "Choose transect/sensor columns first.",
                    "Primero elige los canales de transecta/sensor.",
                    "Primeiro escolha os canais de transecto/sensor.",
                )
            )
            return
        store, database = self.store, selected[0][0]

        def run(cancel, progress):
            return survey_group_values(
                store, database, names, cancel=cancel, progress=progress
            )

        def display(result):
            for source, choices in (
                (self.profile_group, self.group_choices),
                (self.profile_sensor, self.sensor_choices),
            ):
                choices.blockSignals(True)
                choices.setProperty("source_channel", source.currentData())
                choices.clear()
                choices.addItem(
                    tr("Choose value…", "Elegir valor…", "Escolher valor…"), None
                )
                for value in result["values"].get(source.currentData(), []):
                    choices.addItem(value, value)
                choices.blockSignals(False)
                choices.setEnabled(choices.count() > 1)

            def summary():
                message = tr(
                    "Read {rows:,} rows · selectors loaded; blank fields include all values",
                    "Leídas {rows:,} filas · selectores cargados; campos vacíos incluyen todos los valores",
                    "Lidas {rows:,} linhas · seletores carregados; campos vazios incluem todos os valores",
                ).format(rows=result["rows"])
                if any(result["truncated"].values()):
                    message += " · " + tr(
                        "List limited to 2000 values per channel; manual values still accepted",
                        "Lista limitada a 2000 valores por canal; se aceptan valores manuales",
                        "Lista limitada a 2000 valores por canal; valores manuais continuam aceitos",
                    )
                return message

            self.status.clear()

        self.start(
            run,
            display,
            tr(
                "Discover transects / sensors",
                "Descubrir transectas / sensores",
                "Descobrir transectos / sensores",
            ),
        )

    def start(self, operation, success=None, title=None):
        if self.worker is not None:
            return
        self._task_state = "running"
        self.tasks.begin(
            title or tr("Database operation", "Operación de base", "Operação de banco")
        )
        self.controls.setEnabled(False)
        self.progress_dialog = QProgressDialog(
            tr("Working…", "Procesando…", "Processando…"),
            tr("Cancel", "Cancelar", "Cancelar"),
            0,
            0,
            self,
        )
        self.worker = StoreWorker(operation, self)
        self.progress_dialog.setAutoClose(False)
        self.progress_dialog.setAutoReset(False)
        self.progress_dialog.canceled.connect(self.tasks.request_cancel)
        self.worker.progress.connect(self._show_worker_progress)
        self.worker.completed.connect(lambda result: self.completed(result, success))
        self.worker.failed.connect(self.task_failed)
        self.worker.progress.connect(self.tasks.progress)
        self.worker.cancelled.connect(lambda: setattr(self, "_task_state", "cancelled"))
        self.worker.cancelled.connect(
            lambda: self._set_result(
                self.status,
                lambda: tr(
                    "Cancelled.",
                    "Cancelado.",
                    "Cancelado.",
                ),
            )
        )
        self.worker.finished.connect(self.finished)
        self.progress_dialog.show()
        self.worker.start()

    def _request_task_interruption(self):
        if self.worker is None:
            return
        self.worker.requestInterruption()
        self.progress_dialog.setLabelText(tr(
            'Cancelling…', 'Cancelando…', 'Cancelando…'))
        button = self.progress_dialog.findChild(QPushButton)
        if button is not None:
            button.setEnabled(False)

    def _show_worker_progress(self, value):
        if self.tasks.active and self.tasks.active['state'] == 'cancel_requested':
            return
        if value.endswith("%") and value[:-1].isdecimal():
            self.progress_dialog.setRange(0, 100)
            self.progress_dialog.setValue(int(value[:-1]))
            return
        self.progress_dialog.setLabelText(
            tr("Rows: ", "Filas: ", "Linhas: ") + value if value.isdecimal() else value
        )

    def completed(self, result, callback):
        self._task_state = "completed"
        if callback is None:
            self._set_result(self.status, lambda: describe_result(result))
        self.refresh()
        if callback:
            try:
                callback(result)
            except Exception as error:
                self._task_state = "failed"
                self.fail(str(error))

    def task_failed(self, message):
        self._task_state = "failed"
        self.fail(message)

    def finished(self):
        self.tasks.finish(
            self._task_state if self._task_state != "running" else "failed",
            self.status.text(),
        )
        self.progress_dialog.canceled.disconnect(self.tasks.request_cancel)
        self.progress_dialog.close()
        self.progress_dialog.deleteLater()
        self.worker.deleteLater()
        self.worker = None
        self.controls.setEnabled(True)
        self.refresh()
        if self._dispose:
            if not getattr(self, "_tw_dispose_pending", 0):
                self.deleteLater()
        elif self._close_requested:
            self.close()

    @staticmethod
    def _localized_error(message):
        return {
            "This database name is already in use (including archived entries).": tr(
                "This database name is already in use (including archived entries).",
                "El nombre de la base ya está en uso, incluidas las bases archivadas.",
                "O nome do banco já está em uso, incluindo os bancos arquivados."),
            "This channel name is already in use (including archived entries).": tr(
                "This channel name is already in use (including archived entries).",
                "El nombre del canal ya está en uso, incluidos los canales archivados.",
                "O nome do canal já está em uso, incluindo os canais arquivados."),
            "Archive the database before permanently deleting it.": tr(
                "Archive the database before permanently deleting it.",
                "Archiva la base antes de eliminarla definitivamente.",
                "Arquive o banco antes de excluí-lo definitivamente."),
            "Archive the channel before permanently deleting it.": tr(
                "Archive the channel before permanently deleting it.",
                "Archiva el canal antes de eliminarlo definitivamente.",
                "Arquive o canal antes de excluí-lo definitivamente."),
            "Channel operation exceeds the 3,000,000 row memory budget": tr(
                "This operation supports up to 3,000,000 rows per database.",
                "Esta operación admite hasta 3.000.000 de filas por base.",
                "Esta operação admite até 3.000.000 de linhas por banco."),
            "Choose a new output channel name": tr(
                "Choose a new output channel name.", "Elige un nombre nuevo para el canal de salida.",
                "Escolha um nome novo para o canal de saída."),
            "Choose numeric signal and axis channels": tr(
                "Choose numeric signal and axis channels.", "Elige canales numéricos de señal y eje.",
                "Escolha canais numéricos de sinal e eixo."),
            "Signal contains infinite values": tr(
                "The input channel contains infinite values; review it before processing.",
                "El canal de entrada contiene valores infinitos; revísalo antes de procesar.",
                "O canal de entrada contém valores infinitos; revise antes de processar."),
            "Channel has an assigned role; assign a replacement first": tr(
                "Channel has an assigned role; assign a replacement first.",
                "El canal tiene un rol asignado; asigna primero un reemplazo.",
                "O canal tem uma função atribuída; atribua primeiro um substituto."),
            "Unknown line type": tr("Unknown line type.", "Tipo de línea desconocido.", "Tipo de linha desconhecido."),
            "Unknown database": tr("Unknown database.", "Base desconocida.", "Banco desconhecido."),
            "Unknown channel": tr("Unknown channel.", "Canal desconocido.", "Canal desconhecido."),
        }.get(message, message)

    def fail(self, message):
        message = self._localized_error(message)
        self._set_result(self.status, message)
        if not self._dispose:
            QMessageBox.warning(self, "TerraWorkbench", message)

    def closeEvent(self, event):
        QSettings().setValue("TerraWorkbench/surveyWindowGeometry", self.saveGeometry())
        if self.worker is not None:
            self._close_requested = True
            self.worker.requestInterruption()
            event.ignore()
        else:
            event.accept()

    def dispose(self):
        self._dispose = True
        self._index_cancel.set()
        self.sheet_model.canceled.set()
        self._profile_generation += 1
        close_survey_notices(self)
        from ..qgis_plugin.qgis_compat import dispose_with_workers

        dispose_with_workers(self)

    def append_file(self):
        ids = self.selected_databases()
        if not self.store or len(ids) != 1:
            self.fail(tr("Select one survey database.", "Selecciona una base de levantamiento.",
                         "Selecione um banco de levantamento."))
            return
        if self.worker is not None:
            return
        title = tr(*APPEND_DATABASE_ACTION)
        path, _ = QFileDialog.getOpenFileName(
            self, title, "",
            tr("Survey text / Parquet", "Texto de levantamiento / Parquet", "Texto de levantamento / Parquet")
            + " (*.csv *.tsv *.txt *.asc *.dat *.xyz *.parquet)",
        )
        if not path:
            return
        store, database = self.store, ids[0]
        options = None
        if Path(path).suffix.lower() != ".parquet":
            from .text_import_dialog import TextImportDialog

            wizard = TextImportDialog(path, self)
            # Preserve legacy text channels when the destination used raw CSV.
            destination = {c["name"]: c for c in store.channels(database, include_archived=True)}
            try:
                original = wizard.configuration().columns
            except (ValueError, LookupError):
                original = []
            columns = [
                replace(col, data_type="text") if destination.get(col.name, {}).get("data_type") == "string"
                else col for col in original
            ]
            if columns != original:
                wizard.set_columns(columns)
                wizard.refresh_preview()
            accepted = wizard.exec() == qt_enum(QDialog, "DialogCode", "Accepted")
            options = wizard.options if accepted else None
            wizard.deleteLater()
            if not accepted:
                return

        def run(cancel, progress):
            return store.append_file(database, path, text_options=options,
                                     canceled=cancel, progress=progress)

        def appended(result):
            self._set_result(self.status, tr(
                "Added {added:,} rows. Database total: {total:,}.",
                "Se anexaron {added:,} filas. Total de la base: {total:,}.",
                "Foram anexadas {added:,} linhas. Total do banco: {total:,}.",
            ).format(added=result["rows_added"], total=result["rows"]))
            QTimer.singleShot(0, refresh_map)

        def refresh_map():
            if self._dispose or self._close_requested or self.store is not store:
                return
            if self.worker is not None:
                QTimer.singleShot(10, refresh_map)
                return

            def show(result):
                if result[2] or result[3]:
                    self._show_survey_maps(store, [result])

            self.start(
                lambda cancel, progress: self._try_survey_map(store, database, cancel, progress, automatic=True),
                show,
                tr("Refresh survey map", "Actualizar mapa del levantamiento", "Atualizar mapa do levantamento"),
            )

        self.start(run, appended, title)

    def import_files(self):
        if not self.store:
            self.fail(
                tr(
                    "Create or open a project first.",
                    "Primero crea o abre un proyecto.",
                    "Crie ou abra um projeto primeiro.",
                )
            )
            return
        paths, _ = QFileDialog.getOpenFileNames(
            self,
            tr("Import observations", "Importar observaciones", "Importar observações"),
            "",
            "Survey text / Parquet (*.csv *.tsv *.txt *.asc *.dat *.xyz *.parquet);;All files (*)",
        )
        if not paths:
            return
        from .text_import_dialog import TextImportDialog

        store = self.store
        used_names = {row["name"] for row in store.databases(include_archived=True)}
        text_options, import_metadata, create_maps, import_names = {}, {}, {}, {}
        for path in paths:
            base = Path(path).stem
            name = available_name(base, used_names)
            if name != base:
                name, ok = QInputDialog.getText(self, self.windowTitle(), tr(
                    "That database name is in use, including archived databases. Choose a free name.",
                    "Ese nombre ya está en uso, incluidas las bases archivadas. Elige un nombre libre.",
                    "Esse nome já está em uso, incluindo bancos arquivados. Escolha um nome livre.",
                ), text=name)
                if not ok:
                    return
                name = name.strip()
                if not name or len(name) > 200:
                    self.fail(tr("Use a name with 1–200 characters.",
                                 "Usa un nombre de 1 a 200 caracteres.",
                                 "Use um nome de 1 a 200 caracteres."))
                    return
                if name in used_names:
                    self.fail("This database name is already in use (including archived entries).")
                    return
            import_names[path] = name
            used_names.add(name)
            if Path(path).suffix.lower() != ".parquet":
                wizard = TextImportDialog(path, self)
                accepted = wizard.exec() == qt_enum(QDialog, "DialogCode", "Accepted")
                if not accepted:
                    wizard.deleteLater()
                    return
                text_options[path] = wizard.options
                import_metadata[path] = wizard.survey_metadata
                create_maps[path] = wizard.create_map.isChecked()
                wizard.deleteLater()
        def run(cancel, progress):
            results = []
            for path in paths:
                try:
                    name = import_names[path]
                    label = tr("Importing rows", "Importando filas", "Importando linhas")
                    progress(f"{name} · {label}")
                    database_id = store.import_file(
                        path,
                        name=name,
                        canceled=cancel,
                        progress=lambda rows: progress(f"{name} · {label} · {rows:,}"),
                        text_options=text_options.get(path),
                        metadata=import_metadata.get(path),
                    )
                    if create_maps.get(path, True):
                        results.append(
                            self._try_survey_map(store, database_id, cancel, progress, automatic=True)
                        )
                    else:
                        results.append((database_id, name, None, tr(
                            "Table imported. Map deferred; normalize the clock and segment tracks from Analyze channel to create the navigation map.",
                            "Tabla importada. Mapa aplazado: normaliza el reloj y segmenta las trayectorias desde Analizar canal para crear el mapa de navegación.",
                            "Tabela importada. Mapa adiado: normalize o relógio e segmente as trajetórias em Analisar canal para criar o mapa de navegação.",
                        )))
                except InterruptedError:
                    raise
                except Exception as error:
                    results.append((None, Path(path).name, None, self._localized_error(str(error))))
            return results

        def imported(results):
            imported_ids = [r[0] for r in results if r[0]]
            if imported_ids:
                self._last_import_database = imported_ids[-1]
                self.import_properties_button.show()
            for database_id, name, _package, _error in results:
                if database_id:
                    notify_survey_database(self.iface, store.root, database_id, name, self)
            deferred = {import_names[path] for path in paths if not create_maps.get(path, True)}
            self._show_survey_maps(store, results, informational=deferred)
            if imported_ids:
                rows = sum(d['rows'] for d in store.databases() if d['id'] in imported_ids)
                self._set_result(self.status, tr(
                    'Imported: {bases} databases, {rows:,} samples. View properties to inspect the survey.',
                    'Importado: {bases} bases, {rows:,} muestras. Ver propiedades para revisar el levantamiento.',
                    'Importado: {bases} bancos, {rows:,} amostras. Ver propriedades para revisar o levantamento.'
                ).format(bases=len(imported_ids), rows=rows) + ' ' + self.status.text())

        self.start(run, imported)

    def preview(self):
        self._show_all_requested = True
        self.line_selector.blockSignals(True)
        self.line_selector.setCurrentIndex(self.line_selector.count() - 1)
        self.line_selector.blockSignals(False)
        self._update_line_arrows()
        self.page_controls.show()
        self.load_page(0)

    def load_page(self, offset=0, *, automatic=False):
        ids = self.selected_databases()
        if len(ids) != 1 or not self._sheet_columns:
            if not automatic:
                self.require_selection(channels=False, single=True)
            return
        columns = self._sheet_columns
        names = [channel["name"] for channel in columns]
        store, filters = self.store, self.filters()
        limit = self.page_size.currentData()
        self._page_generation += 1
        generation = self._page_generation
        context = (
            str(store.root),
            ids[0],
            tuple(names),
            repr(sorted(filters.items())),
            limit,
            tuple(self._channel_info[name]["version_id"] for name in names),
        )
        if context != self._page_context:
            offset = 0

        def run(cancel, progress):
            return read_survey_page(
                store,
                ids[0],
                names,
                offset=offset,
                limit=limit,
                filters=filters,
                cancel=cancel,
                progress=progress,
            )

        def display(result):
            if generation != self._page_generation or self.line_selector.currentData() is not None:
                return
            self.sheet_model.reset(columns, page=result["data"], offset=offset)
            self._apply_columns()
            self.table.scrollToTop()
            self._page_offset, self._page_has_next, self._page_context = (
                offset,
                result["has_next"],
                context,
            )
            self.page_first.setEnabled(offset > 0)
            self.page_previous.setEnabled(offset > 0)
            self.page_next.setEnabled(result["has_next"])
            total = next(d["rows"] for d in store.databases() if d["id"] == ids[0])

            def summary():
                message = tr(
                    "Selection rows {first}–{last} · database: {total:,} rows · read-only",
                    "Filas {first}–{last} de la selección · base: {total:,} filas · solo lectura",
                    "Linhas {first}–{last} da seleção · banco: {total:,} linhas · somente leitura",
                ).format(
                    first=offset + 1 if result["rows"] else 0,
                    last=offset + result["rows"] if result["rows"] else 0,
                    total=total,
                )
                return message

            self._set_result(self.page_status, summary)
            # Background table refreshes must preserve the last operation result.
            if not automatic:
                self._set_result(self.status, "")
            self.views.setCurrentIndex(0)

        if automatic:
            canceled = self._index_cancel
            self._auto_page = generation, display
            background(generation, lambda: run(canceled.is_set, None), self._automatic_page_ready)
        else:
            self.start(
                run, display,
                tr("Load table page", "Cargar página de tabla", "Carregar página da tabela"),
            )

    def _automatic_page_ready(self, generation, result, error):
        if generation != self._page_generation or self._auto_page[0] != generation:
            return
        if error:
            self._set_result(self.page_status, error)
        else:
            self._auto_page[1](result)

    def _refresh_sheet_profile(self, *_args):
        self._profile_generation += 1
        if self.views.currentIndex() != 1 or self.line_selector.currentData() is None:
            return
        line, field = self.line_selector.currentData(), self._line_channel
        store, database = self.store, self.selected_databases()[0]
        hidden = self._hidden_columns()
        selected = self._sidebar_channels() or ([self._sheet_channel] if self._sheet_channel else [])
        numeric = [
            channel for channel in self._sheet_columns if channel["id"] not in hidden
            and channel["name"] != field
            and channel["data_type"].startswith(("double", "float", "int", "uint", "decimal"))
        ]
        selected_rows = [channel for channel in numeric if channel["name"] in selected]
        channel = self.profile_channel.currentData()
        if not selected_rows and not selected:
            selected_rows = [row for row in numeric if row["name"] == channel] or numeric[:1]
        self._auto_profile = True
        self.profile_plot.clear()
        self.profile_legend.clear()
        if not selected_rows:
            return
        self._set_result(self.profile_statistics, lambda: tr(
            "Reading line profiles…", "Leyendo perfiles de línea…", "Lendo perfis de linha…",
        ))
        filters = {field: [line]}
        canceled = self._index_cancel

        def run():
            profiles = []
            for row in selected_rows:
                result = read_survey_profile(
                    store, database, row["name"], filters=filters, cancel=canceled.is_set,
                )
                label = f"{row['name']} [{row['unit']}]" if row["unit"] else row["name"]
                profiles.extend({**segment, "label": label} for segment in result["segments"])
            return profiles

        background(self._profile_generation, run, self._sheet_profile_ready)

    def _sheet_profile_ready(self, generation, segments, error):
        if generation != self._profile_generation:
            return
        if error:
            self._set_result(self.profile_statistics, error)
            return
        self._profile_axis_text = lambda: tr("Selected sample", "Muestra seleccionada", "Amostra selecionada")
        self.profile_plot.set_profile({"segments": segments}, self._profile_axis_text(), "")
        self.profile_plot.set_selected_sample(self._sheet_row)
        self.profile_legend.setText(" &nbsp; ".join(
            f'<span style="color:{color.name()}">■ {escape(name)}</span>'
            for name, color in self.profile_plot.series_colors().items()
        ))
        self._set_result(self.profile_statistics, lambda: tr(
            "Line profiles · units shown in the legend",
            "Perfiles de la línea · unidades en la leyenda",
            "Perfis da linha · unidades na legenda",
        ))

    def load_profile(self):
        selection = self.require_selection(channels=False, single=True)
        if not selection or not self.profile_channel.currentData():
            return
        database = selection[0][0]
        store, filters = self.store, self.filters()
        if self.line_selector.currentData() is not None:
            filters[self._line_channel] = [self.line_selector.currentData()]
        self._profile_generation += 1
        channel, axis = (
            self.profile_channel.currentData(),
            self.profile_axis.currentData(),
        )
        group, sensor = (
            self.profile_group.currentData(),
            self.profile_sensor.currentData(),
        )
        info = self._channel_info.copy()
        comparison_channel = self.profile_compare.currentData()
        comparison_mode = self.profile_compare_mode.currentData()
        distance_columns, source_crs = None, None
        if self.profile_distance.isChecked():
            metadata = json.loads(
                next(
                    row["metadata"]
                    for row in store.databases()
                    if row["id"] == database
                )
            )
            geometry = metadata.get("geometry", {})
            by_id = {row["id"]: row["name"] for row in info.values()}
            distance_columns = [
                by_id.get(geometry.get("x_channel_id")),
                by_id.get(geometry.get("y_channel_id")),
            ]
            source_crs = geometry.get("crs")
            if not all(distance_columns) or not source_crs:
                self.fail(
                    tr(
                        "Configure database X/Y and CRS before using physical distance.",
                        "Configura X/Y y CRS de la base antes de usar distancia física.",
                        "Configure X/Y e SRC do banco antes de usar distância física.",
                    )
                )
                return
            axis = None

        def run(cancel, progress):
            if comparison_channel:
                return compare_survey_profiles(
                    store,
                    database,
                    channel,
                    comparison_channel,
                    axis=axis,
                    group=group,
                    sensor=sensor,
                    distance_columns=distance_columns,
                    source_crs=source_crs,
                    filters=filters,
                    cancel=cancel,
                    progress=progress,
                )
            return read_survey_profile(
                store,
                database,
                channel,
                axis=axis,
                group=group,
                sensor=sensor,
                distance_columns=distance_columns,
                source_crs=source_crs,
                filters=filters,
                cancel=cancel,
                progress=progress,
            )

        def display(result):
            self._auto_profile = False
            self.profile_plot.set_selected_sample(None)
            comparison = result if comparison_channel else None
            if comparison:
                if comparison_mode == "difference":
                    result = comparison["difference"]
                else:
                    result = dict(comparison["primary"])
                    result["segments"] = [
                        {**segment, "label": f"{name} · {segment['label']}"}
                        for name, field in (
                            (channel, "primary"),
                            (comparison_channel, "secondary"),
                        )
                        for segment in comparison[field]["segments"]
                    ]
                    result["display_points"] = sum(
                        len(s["x"]) for s in result["segments"]
                    )
                    result["reduced"] = (
                        comparison["primary"]["reduced"]
                        or comparison["secondary"]["reduced"]
                    )

            def label(name):
                unit = info.get(name, {}).get("unit", "")
                return f"{name} [{unit}]" if unit else name

            self._profile_axis_text = lambda: (
                tr(
                    "Distance within continuous segment (m)",
                    "Distancia por tramo continuo (m)",
                    "Distância por trecho contínuo (m)",
                )
                if distance_columns
                else label(axis)
                if axis
                else tr(
                    "Selected sample", "Muestra seleccionada", "Amostra selecionada"
                )
            )
            comparison_unit = f" [{comparison['unit']}]" if comparison and comparison["unit"] else ""
            self.profile_plot.set_profile(
                result,
                self._profile_axis_text(),
                f"{comparison_channel} − {channel}{comparison_unit}"
                if comparison and comparison_mode == "difference"
                else f"{channel} / {comparison_channel}{comparison_unit}"
                if comparison
                else label(channel),
            )
            colors = self.profile_plot.series_colors()
            self.profile_legend.setText(
                " &nbsp; ".join(
                    f'<span style="color:{color.name()}">■ {escape(name or channel)}</span>'
                    for name, color in list(colors.items())[:8]
                )
                + (f" · +{len(colors) - 8}" if len(colors) > 8 else "")
            )

            def statistics():
                def number(key):
                    return "—" if result[key] is None else f"{result[key]:.6g}"

                message = tr(
                    "{valid:,}/{rows:,} valid · min {minimum} · max {maximum} · mean {mean} · SD {std}\n{shown:,} display points · gaps preserved · source values unchanged",
                    "{valid:,}/{rows:,} válidas · mín. {minimum} · máx. {maximum} · media {mean} · desv. {std}\n{shown:,} puntos de visualización · huecos conservados · valores originales sin cambios",
                    "{valid:,}/{rows:,} válidas · mín. {minimum} · máx. {maximum} · média {mean} · desvio {std}\n{shown:,} pontos de visualização · lacunas preservadas · valores originais inalterados",
                ).format(
                    valid=result["valid_rows"],
                    rows=result["rows"],
                    shown=result["display_points"],
                    **{
                        key: number(key)
                        for key in ("minimum", "maximum", "mean", "std")
                    },
                )
                if result["reduced"]:
                    message += "\n" + tr(
                        "Reduced min/max envelope; statistics use the complete valid selection.",
                        "Envolvente mín./máx. reducida; las estadísticas usan toda la selección válida.",
                        "Envelope mín./máx. reduzido; as estatísticas usam toda a seleção válida.",
                    )
                if comparison:
                    if comparison["units_undeclared"]:
                        message += "\n" + tr(
                            "Neither channel declares a unit. Verify that both use the same unit before interpreting the comparison or difference.",
                            "Ningún canal declara unidad. Verifica que ambos usen la misma antes de interpretar la comparación o la diferencia.",
                            "Nenhum canal declara unidade. Confirme que ambos usam a mesma unidade antes de interpretar a comparação ou a diferença.",
                        )
                    a, b, delta = (
                        comparison["primary"],
                        comparison["secondary"],
                        comparison["difference"],
                    )

                    def mean_text(record):
                        return (
                            "—" if record["mean"] is None else f"{record['mean']:.6g}"
                        )

                    message += "\n" + tr(
                        "A: {a} valid, mean {am} · B: {b} valid, mean {bm} · B−A: {d} paired, mean {dm}; same database row positions, no interpolation",
                        "A: {a} válidas, media {am} · B: {b} válidas, media {bm} · B−A: {d} pares, media {dm}; mismas filas de la base, sin interpolación",
                        "A: {a} válidas, média {am} · B: {b} válidas, média {bm} · B−A: {d} pares, média {dm}; mesmas linhas do banco, sem interpolação",
                    ).format(
                        a=a["valid_rows"],
                        am=mean_text(a),
                        b=b["valid_rows"],
                        bm=mean_text(b),
                        d=delta["valid_rows"],
                        dm=mean_text(delta),
                    )
                    if comparison_mode == "overlay":
                        message += "\n" + tr(
                            "Switch to Difference B − A to inspect the paired difference on its own scale.",
                            "Selecciona Diferencia B − A para revisar la diferencia pareada en su propia escala.",
                            "Selecione Diferença B − A para examinar a diferença pareada em sua própria escala.",
                        )
                        message = (
                            tr(
                                "Primary A statistics · ",
                                "Estadísticas del canal A · ",
                                "Estatísticas do canal A · ",
                            )
                            + message
                        )
                return message

            self._set_result(self.profile_statistics, statistics)
            self._set_result(
                self.status,
                lambda: tr(
                    "Read-only profile loaded",
                    "Perfil de solo lectura cargado",
                    "Perfil somente leitura carregado",
                ),
            )
            self.views.blockSignals(True)
            self.views.setCurrentIndex(1)
            self.views.blockSignals(False)

        self.start(
            run,
            display,
            tr(
                "Load channel profile",
                "Cargar perfil de canal",
                "Carregar perfil de canal",
            ),
        )

    def export_profile_view(self):
        if not self.profile_plot.profile:
            return
        publication_png = "PNG 300 dpi (*.png)"
        screen_png = tr("Screen PNG (*.png)", "Captura PNG (*.png)", "Captura PNG (*.png)")
        path, selected_filter = QFileDialog.getSaveFileName(
            self,
            tr(
                "Save displayed profile",
                "Guardar perfil mostrado",
                "Salvar perfil exibido",
            ),
            "profile.png",
            f"{publication_png};;SVG (*.svg);;PDF (*.pdf);;{screen_png}",
        )
        if not path:
            return
        target = Path(path)
        fmt = target.suffix.lower().lstrip(".")
        if selected_filter == screen_png or (
            fmt not in {"svg", "pdf"}
            and selected_filter not in {publication_png, "SVG (*.svg)", "PDF (*.pdf)"}
        ):
            if not self.profile_plot.grab().save(path, "PNG"):
                self.fail(
                    tr(
                        "Could not save the profile view.",
                        "No se pudo guardar la vista del perfil.",
                        "Não foi possível salvar a vista do perfil.",
                    )
                )
            return

        if fmt not in {"svg", "pdf"}:
            fmt = {"SVG (*.svg)": "svg", "PDF (*.pdf)": "pdf"}.get(selected_filter, "png")
        changed_suffix = target.suffix.lower() != f".{fmt}"
        if changed_suffix:
            target = target.with_suffix(f".{fmt}")
        overwrite = target.exists()
        # The save dialog only confirms the filename it returns.
        if changed_suffix and overwrite:
            yes = qt_enum(QMessageBox, "StandardButton", "Yes")
            no = qt_enum(QMessageBox, "StandardButton", "No")
            if QMessageBox.question(
                self,
                tr("Replace file?", "¿Reemplazar archivo?", "Substituir arquivo?"),
                tr(
                    "Replace the existing file {path}?",
                    "¿Reemplazar el archivo existente {path}?",
                    "Substituir o arquivo existente {path}?",
                ).format(path=target),
                yes | no,
                no,
            ) != yes:
                return
        try:
            self._render_profile_export(target, fmt, overwrite=overwrite)
        except (ImportError, OSError, RuntimeError, ValueError) as error:
            self.fail(
                tr(
                    "Could not export the profile.",
                    "No se pudo exportar el perfil.",
                    "Não foi possível exportar o perfil.",
                )
                + f"\n{error}"
            )

    def _render_profile_export(self, target, fmt, *, overwrite):
        import numpy as np

        from ..terraworkbench_core.rendering import render_stacked_profiles

        plot = self.profile_plot
        segments = [segment for segment in plot.profile["segments"] if len(segment["x"])]
        if not segments:
            raise ValueError(
                tr("The profile has no samples.", "El perfil no tiene muestras.", "O perfil não tem amostras.")
            )

        # Give each segment its own slice of the common axis and leave a NaN
        # between slices so the renderer preserves gaps and sample order.
        size = sum(len(segment["x"]) for segment in segments) + len(segments) - 1
        distance = np.empty(size)
        labels = dict.fromkeys(segment["label"] for segment in segments)
        series = {label: np.full(size, np.nan) for label in labels}
        start = 0
        for segment in segments:
            if start:
                distance[start] = distance[start - 1]
                start += 1
            stop = start + len(segment["x"])
            distance[start:stop] = segment["x"]
            series[segment["label"]][start:stop] = segment["y"]
            start = stop

        # The core renderer creates files exclusively. Stage a replacement
        # beside the confirmed target so a rendering failure leaves it intact.
        staging = Path(mkdtemp(prefix=".profile-", dir=target.parent)) if overwrite else None
        output = staging / target.name if staging else target
        try:
            render_stacked_profiles(
                distance,
                series,
                output,
                title=tr("Channel profile", "Perfil de canal", "Perfil de canal"),
                xlabel=plot.x_label,
                ylabel=plot.y_label,
                dpi=300,
                fmt=fmt,
            )
            if staging:
                output.replace(target)
        finally:
            if staging:
                output.unlink(missing_ok=True)
                staging.rmdir()

    def calculate(self):
        self.database_tool("calculator")

    def database_tool(self, operation):
        from .database_tools_dialog import DatabaseToolDialog, LineStatisticsDialog
        from ..terraworkbench_core.line_operations import publish_line_operation, line_statistics
        selection = self.require_selection(channels=False, single=True)
        if not selection:
            return
        database, names = selection[0][0], selection[1]
        store = self.store
        dialog = DatabaseToolDialog(store, database, operation, names[0] if names else "",
                                    getattr(self, "_line_channel", ""), self)
        try:
            if dialog.exec() != qt_enum(QDialog, "DialogCode", "Accepted"):
                return
            request = dialog.request
        finally:
            dialog.deleteLater()
        if operation == "calculator":
            from ..terraworkbench_core.survey_store import Formula
            channels = Formula(request["expression"]).channels
            versions = {c["name"]: c["version_id"] for c in store.channels(database) if c["name"] in channels}
            self.start(lambda cancel, progress: store.derive(
                database, request["output"], request["expression"], request["unit"], cancel, progress,
                expected_versions=versions, new_channel_only=True))
        elif operation == "statistics":
            def show(result):
                channel = next(c for c in store.channels(database) if c["name"] == request["channel"])
                report = LineStatisticsDialog(result, self, channel=channel_label(channel), unit=channel["unit"],
                                              decimals=channel.get("display_format", {}).get("decimals", 3))
                report.setAttribute(qt_enum(Qt, "WidgetAttribute", "WA_DeleteOnClose"))
                report.show()
            self.start(lambda cancel, progress: line_statistics(store, database, cancel=cancel, **request), show)
        else:
            self.start(lambda cancel, progress: publish_line_operation(
                store, database, operation=operation, cancel=cancel, **request))

    def database_structure_tool(self, operation):
        from .database_structure_dialog import DatabaseStructureDialog
        from ..terraworkbench_core.database_operations import execute_database_operation, set_channel_format
        selection = self.require_selection(channels=False, single=True)
        if not selection:
            return
        database, names = selection[0][0], selection[1]
        store = self.store
        dialog = DatabaseStructureDialog(store, database, operation, names[0] if names else "",
                                         getattr(self, "_line_channel", ""), self)
        try:
            if dialog.exec() != qt_enum(QDialog, "DialogCode", "Accepted"):
                return
            request = dialog.request
        finally:
            dialog.deleteLater()
        if operation == "format":
            self.start(lambda cancel, progress: set_channel_format(store, database, **request))
        else:
            self.start(lambda cancel, progress: execute_database_operation(store, database, cancel=cancel, **request))

    def duplicate(self):
        selection = self.require_selection(single=True)
        if not selection or len(selection[1]) != 1:
            return
        ids, names = selection
        name, ok = QInputDialog.getText(
            self,
            tr("Duplicate channel", "Duplicar canal", "Duplicar canal"),
            tr("New name", "Nuevo nombre", "Novo nome"),
        )
        if ok:
            try:
                self.store.duplicate_channel(ids[0], names[0], name)
                self.refresh_channels()
            except Exception as error:
                self.fail(str(error))

    def rename(self):
        selection = self.require_selection(single=True)
        if not selection or len(selection[1]) != 1:
            return
        ids, names = selection
        name, ok = QInputDialog.getText(
            self,
            tr("Rename channel", "Renombrar canal", "Renomear canal"),
            tr("Name", "Nombre", "Nome"),
            text=names[0],
        )
        if not ok:
            return
        current = next(c for c in self.store.channels(ids[0]) if c["name"] == names[0])
        unit, ok = QInputDialog.getText(
            self,
            tr("Units", "Unidades", "Unidades"),
            tr("Units", "Unidades", "Unidades"),
            text=current["unit"],
        )
        if ok:
            try:
                self.store.rename_channel(ids[0], names[0], name, unit)
                self.refresh_channels()
            except Exception as error:
                self.fail(str(error))

    def export(self):
        selection = self.require_selection()
        if not selection:
            return
        ids, names = selection
        store, filters = self.store, self.filters()

        def run(cancel, progress):
            outputs = []
            for database in ids:
                path = store.root / "results" / f"{database}_{uuid.uuid4().hex[:8]}.csv"
                try:
                    store.export_csv(database, names, path, filters, cancel, progress)
                    outputs.append(str(path))
                except Exception as error:
                    done = ", ".join(Path(item).name for item in outputs) or "-"
                    raise RuntimeError(f"Exported {done}; {error}") from error
            return outputs

        def exported(outputs):
            files = ", ".join(Path(item).name for item in outputs)
            self._set_result(
                self.status,
                lambda: tr("Exported CSV: ", "CSV exportado: ", "CSV exportado: ")
                + files,
            )

        self.start(run, exported)

    def workflow_lineage(self):
        selection = self.require_selection(channels=False, single=True)
        if not selection:
            return
        from ..qgis_plugin.processing_history import layer_history
        from ..terraworkbench_core.provenance import build_workspace_lineage_graph
        from .workflow_lineage_dialog import WorkflowLineageDialog

        try:
            histories = (layer_history(layer) for layer in QgsProject.instance().mapLayers().values()
                         if isinstance(layer, QgsRasterLayer))
            graph = build_workspace_lineage_graph(
                self.store, selection[0][0], product_histories=(value for value in histories if value),
            )
            dialog = WorkflowLineageDialog(graph, self.store.root, self)
            dialog.exec()
            dialog.deleteLater()
        except Exception as error:
            self.fail(str(error))

    def channel_pipeline(self):
        selection = self.require_selection(single=True)
        if not selection:
            return
        ids, names = selection
        if len(names) != 1:
            self.fail(
                tr(
                    "Select one channel to inspect its pipeline.",
                    "Selecciona un canal para ver su pipeline.",
                    "Selecione um canal para ver seu pipeline.",
                )
            )
            return
        from .channel_pipeline_dialog import ChannelPipelineDialog

        try:
            dialog = ChannelPipelineDialog(
                self.store.channel_pipeline(ids[0], names[0]), self
            )
            dialog.exec()
            requested = dialog.requested_step
            dialog.deleteLater()
            if requested is not None:
                self.reuse_channel_step(ids[0], requested)
        except Exception as error:
            self.fail(str(error))

    def reuse_channel_step(self, database, node):
        from ..terraworkbench_core.survey_recipes import prepare_channel_step
        from ..compat.survey_store import Formula

        plan = prepare_channel_step(self.store, database, node)
        if plan["operation"] == "channel_filter":
            self.filter_signal(template=(node, plan))
            return
        expression, ok = QInputDialog.getText(
            self,
            tr(
                "Edit formula step",
                "Editar etapa de fórmula",
                "Editar etapa de fórmula",
            ),
            tr(
                "Formula · reviewed current input versions only",
                "Fórmula · solo versiones de entrada actuales revisadas",
                "Fórmula · apenas versões de entrada atuais revisadas",
            ),
            text=plan["expression"],
        )
        if not ok:
            return
        existing = {row["name"] for row in self.store.channels(database)}
        stem = node["name"][:175] + "__rerun"
        suggested, index = stem, 2
        while suggested in existing:
            suggested, index = f"{stem}_{index}", index + 1
        output, ok = QInputDialog.getText(
            self,
            tr("New channel", "Canal nuevo", "Novo canal"),
            tr(
                "New output name; originals stay unchanged",
                "Nombre de salida nuevo; originales sin cambios",
                "Novo nome de saída; originais inalterados",
            ),
            text=suggested,
        )
        if not ok:
            return
        if output.strip() in existing or not output.strip():
            raise ValueError(
                tr(
                    "Choose a new channel name.",
                    "Elige un nombre de canal nuevo.",
                    "Escolha um novo nome de canal.",
                )
            )
        unit, ok = QInputDialog.getText(
            self,
            tr("Output unit", "Unidad de salida", "Unidade de saída"),
            tr(
                "Confirm output unit",
                "Confirma la unidad de salida",
                "Confirme a unidade de saída",
            ),
            text=plan["unit"],
        )
        if not ok:
            return
        prepare_channel_step(self.store, database, node)
        names = Formula(expression).channels
        current = {
            row["name"]: row["version_id"] for row in self.store.channels(database)
        }
        expected = {name: current[name] for name in names}
        store = self.store
        self.start(
            lambda cancel, progress: store.derive(
                database,
                output.strip(),
                expression,
                unit,
                cancel,
                progress,
                expected_versions=expected,
                reused_from=plan["source_version"],
                new_channel_only=True,
            ),
            title=tr(
                "Run edited formula as new channel",
                "Ejecutar fórmula editada como canal nuevo",
                "Executar fórmula editada como novo canal",
            ),
        )

    def filter_signal(self, template=None):
        selection = self.require_selection(channels=False, single=True)
        if not selection:
            return
        from .channel_filter_dialog import ChannelFilterDialog

        ids, names = selection
        dialog = ChannelFilterDialog(
            self.store,
            ids[0],
            template[1]["channel"] if template else names[0] if names else "",
            self,
        )
        if template:
            from ..compat.channel_filters import ChannelFilterOptions

            try:
                dialog.apply_options(
                    template[1]["channel"],
                    ChannelFilterOptions(**template[1]["parameters"]),
                )
            except Exception:
                dialog.deleteLater()
                raise
        if dialog.exec() == qt_enum(QDialog, "DialogCode", "Accepted"):
            store, options = self.store, dialog.options
            source, output = dialog.input_name, dialog.output_name
            if template:
                from ..terraworkbench_core.survey_recipes import prepare_channel_step

                prepare_channel_step(store, ids[0], template[0])
            current = {row["name"]: row["version_id"] for row in store.channels(ids[0])}
            expected = {
                name: current[name]
                for name in (source, options.axis, options.group, options.sensor)
                if name
            }

            def run(cancel, progress):
                return store.filter_channel(
                    ids[0],
                    source,
                    output,
                    options,
                    cancel,
                    progress,
                    expected_versions=expected,
                    reused_from=template[1]["source_version"] if template else None,
                )

            def display(result):
                for index in range(self.channels_list.count()):
                    item = self.channels_list.item(index)
                    item.setSelected(item.data(256) == output)
                self._set_result(
                    self.status,
                    lambda: tr(
                        "Created {output}: {rows} rows; {output_null_rows} null outputs; {short_segments} short segments; {spikes_replaced} spikes replaced. Open Channel pipeline to inspect.",
                        "Creado {output}: {rows} filas; {output_null_rows} salidas nulas; {short_segments} tramos cortos; {spikes_replaced} picos reemplazados. Abre Pipeline del canal para inspeccionar.",
                        "Criado {output}: {rows} linhas; {output_null_rows} saídas nulas; {short_segments} trechos curtos; {spikes_replaced} picos substituídos. Abra Pipeline do canal para inspecionar.",
                    ).format(**result),
                )

            self.start(run, display)
        dialog.deleteLater()

    def _update_crs_header(self, ids):
        text = tr("CRS: unassigned", "CRS: sin asignar", "SRC: não atribuído")
        if self.store and len(ids) == 1:
            from ..terraworkbench_core.survey_map import survey_map_channels
            channels, _ = survey_map_channels(self.store, ids[0])
            crs = QgsCoordinateReferenceSystem(channels.crs or "")
            if crs.isValid():
                text = f"{crs.authid() or crs.description()} · X: {channels.x} · Y: {channels.y}"
        self.crs_label.setText(text)

    def _database_menu(self, point):
        item = self.databases_list.itemAt(point)
        if item and not item.isSelected():
            self.databases_list.clearSelection()
            item.setSelected(True)
        menu = QMenu(self)
        menu.addAction(tr(*PROPERTIES_ACTION), self.survey_properties)
        for labels, operation in (
            (("Rename database…", "Renombrar base…", "Renomear banco…"), "rename"),
            (("Duplicate database…", "Duplicar base…", "Duplicar banco…"), "duplicate"),
            (("Archive database…", "Archivar base…", "Arquivar banco…"), "delete"),
            (("Restore database…", "Restaurar base…", "Restaurar banco…"), "restore"),
            (("Delete permanently…", "Eliminar definitivamente…", "Excluir definitivamente…"), "purge"),
        ):
            menu.addAction(tr(*labels), lambda checked=False, op=operation: self.database_action(op))
        menu.exec(self.databases_list.mapToGlobal(point))
        menu.deleteLater()

    def survey_properties(self, checked=False, *, database=None, complete=False):
        if not self.store or self.worker is not None:
            return
        if database is None:
            selection = self.require_selection(channels=False, single=True)
            if not selection:
                return
            database = selection[0][0]
        from ..terraworkbench_core.survey_properties import estimate_survey_area, survey_properties
        from .survey_properties_dialog import SurveyPropertiesDialog, TITLE
        store = self.store

        def snapshot():
            row = next((row for row in store.databases() if row['id'] == database), None)
            line_id = QSettings().value(
                f"TerraWorkbench/surveySheet/{database}/line", "", type=str)
            return row, store.channels(database) if row is not None else [], line_id

        original_snapshot = snapshot()
        line_channel_id = original_snapshot[2]

        def require_same_snapshot():
            if self.store is not store or snapshot() != original_snapshot:
                raise ValueError(tr('Survey changed; reopen properties.',
                                    'El levantamiento cambió. Vuelve a abrir sus propiedades.',
                                    'O levantamento mudou. Reabra as propriedades.'))

        def calculate(stage, canceled, progress):
            if stage == 'estimate':
                return estimate_survey_area(
                    store, database, line_channel_id=line_channel_id, canceled=canceled)

            def report(percent):
                if stage == 'detailed' and percent == 95:
                    progress(tr('Calculating survey boundary…', 'Calculando el contorno del levantamiento…',
                                'Calculando o contorno do levantamento…'))
                progress(f'{percent}%')

            return survey_properties(store, database, line_channel_id=line_channel_id,
                                     canceled=canceled, progress=report, stage=stage)

        def display(summary):
            require_same_snapshot()
            previous = getattr(self, '_properties_dialog', None)
            if previous is not None:
                previous.close()
            dialog = SurveyPropertiesDialog(summary, self, run_properties=run)
            dialog.setAttribute(qt_enum(Qt, 'WidgetAttribute', 'WA_DeleteOnClose'))
            dialog.destroyed.connect(lambda: self._clear_properties_dialog(dialog))
            self._properties_dialog = dialog
            dialog.show()

        def run(stage):
            dialog = getattr(self, '_properties_dialog', None)
            if not dialog or self.worker is not None:
                return
            try:
                require_same_snapshot()
            except ValueError as error:
                QMessageBox.warning(dialog, tr(*TITLE), str(error))
                return
            if stage == 'detailed':
                message = tr(
                    'The detailed area took 9 min 26 s on Search III and may take longer. You can cancel it while it runs. Continue?',
                    'El área detallada tardó 9 min 26 s en Search III y puede tardar más. Puedes cancelarla mientras se calcula. ¿Continuar?',
                    'A área detalhada levou 9 min 26 s em Search III e pode demorar mais. Você pode cancelar durante o cálculo. Continuar?')
                yes = qt_enum(QMessageBox, 'StandardButton', 'Yes')
                no = qt_enum(QMessageBox, 'StandardButton', 'No')
                if QMessageBox.question(dialog, tr(*TITLE), message, yes | no, no) != yes:
                    return

            def update(result):
                if getattr(self, '_properties_dialog', None) is not dialog:
                    return
                require_same_snapshot()
                if stage == 'estimate':
                    result = {**dialog.summary, 'estimated_area': result}
                else:
                    if 'estimated_area' in dialog.summary:
                        result['estimated_area'] = dialog.summary['estimated_area']
                    if stage == 'metrics':
                        result['extent']['boundary_km2'] = dialog.summary['extent']['boundary_km2']
                dialog.update_summary(result)

            self.start(lambda cancel, progress: calculate(stage, cancel, progress), update,
                       title=tr(*TITLE))

        stage = 'detailed' if complete else 'inventory'
        self.start(lambda cancel, progress: calculate(stage, cancel, progress), display,
                   title=tr(*TITLE))

    def _clear_properties_dialog(self, dialog):
        if getattr(self, '_properties_dialog', None) is dialog:
            self._properties_dialog = None

    def _channel_menu(self, point):
        item = self.channels_list.itemAt(point)
        if item and not item.isSelected():
            self.channels_list.clearSelection()
            item.setSelected(True)
        self._sheet_channel = None
        self.actions_button.menu().exec(self.channels_list.mapToGlobal(point))

    def _line_menu(self, point):
        menu = QMenu(self)
        menu.addAction(tr("All rows", "Todas las filas", "Todas as linhas"),
                       lambda: self.line_selector.setCurrentIndex(self.line_selector.count() - 1))
        menu.addAction(tr("Choose line…", "Elegir línea…", "Escolher linha…"), self.line_selector.showPopup)
        for key, labels in (("traverse", ("Set traverse", "Asignar vuelo", "Atribuir voo")),
                            ("tie", ("Set tie", "Asignar control", "Atribuir controle")),
                            ("other", ("Set other", "Asignar otra", "Atribuir outra"))):
            action = menu.addAction(tr(*labels), lambda checked=False, kind=key: self.line_type(kind))
            action.setEnabled(self.line_selector.currentData() is not None)
        menu.exec(self.line_selector.mapToGlobal(point))
        menu.deleteLater()

    def line_type(self, kind):
        selection = self.require_selection(channels=False, single=True)
        line = self.line_selector.currentData()
        if selection and line is not None:
            try:
                self.store.set_line_type(selection[0][0], line, kind)
                self._refresh_sheet(selection[0], force=True)
            except Exception as error:
                self.fail(str(error))

    def _confirm_archive(self):
        return QMessageBox.question(self, self.windowTitle(), tr(
            "Remove from the catalogue view? Files and versions are retained. Use Restore to undo.",
            "¿Retirar de la vista del catálogo? Se conservan archivos y versiones. Restaurar permite deshacer.",
            "Remover da visualização do catálogo? Arquivos e versões são preservados. Restaurar permite desfazer."),
            qt_enum(QMessageBox, "StandardButton", "Yes") | qt_enum(QMessageBox, "StandardButton", "No"),
            qt_enum(QMessageBox, "StandardButton", "No")) == qt_enum(QMessageBox, "StandardButton", "Yes")

    def database_action(self, operation):
        try:
            if operation in ("restore", "purge"):
                if not self.store:
                    return
                rows = [d for d in self.store.databases(include_archived=True)
                        if json.loads(d["metadata"]).get("archived")]
                if not rows:
                    if operation == "purge":
                        self.fail(tr("There are no archived databases.", "No hay bases archivadas.",
                                     "Não há bancos arquivados."))
                    return
                prompt = (tr("Restore database", "Restaurar base", "Restaurar banco")
                          if operation == "restore" else self._purge_prompt())
                name, ok = QInputDialog.getItem(self, self.windowTitle(), prompt, [d["name"] for d in rows], 0, False)
                if ok:
                    row = next(d for d in rows if d["name"] == name)
                    if operation == "restore":
                        self.store.archive(row["id"], archived=False)
                    elif self._confirm_purge(name, row["rows"]):
                        self.store.delete_archived_database(row["id"])
            else:
                selection = self.require_selection(channels=False, single=True)
                if not selection:
                    return
                database = selection[0][0]
                if operation == "delete":
                    if self._confirm_archive():
                        self.store.archive(database)
                else:
                    current = next(d["name"] for d in self.store.databases() if d["id"] == database)
                    name, ok = QInputDialog.getText(self, self.windowTitle(),
                        tr("Database name", "Nombre de la base", "Nome do banco"),
                        text=current if operation == "rename" else available_name(current[:195] + "_copy", {
                            d["name"] for d in self.store.databases(include_archived=True)
                        }))
                    if ok:
                        function = self.store.rename_database if operation == "rename" else self.store.duplicate_database
                        function(database, name)
            self.refresh()
        except Exception as error:
            self.fail(str(error))

    def delete_channel(self):
        selection = self.require_selection(single=True)
        if selection and len(selection[1]) == 1 and self._confirm_archive():
            try:
                self.store.archive(selection[0][0], selection[1][0])
                self.refresh_channels()
            except Exception as error:
                self.fail(str(error))

    def restore_channel(self):
        self._archived_channel_action()

    def purge_channel(self):
        self._archived_channel_action(purge=True)

    @staticmethod
    def _purge_prompt():
        return tr("Choose an archived entry to delete permanently.",
                  "Elige una entrada archivada para eliminarla definitivamente.",
                  "Escolha uma entrada arquivada para excluí-la definitivamente.")

    def _confirm_purge(self, name, rows, *, channel=False):
        message = tr(
            'Permanently delete “{name}” ({rows:,} rows)? This cannot be undone.',
            '¿Eliminar definitivamente «{name}» ({rows:,} filas)? No se puede deshacer.',
            'Excluir definitivamente “{name}” ({rows:,} linhas)? Não é possível desfazer.',
        ).format(name=name, rows=rows)
        if channel:
            message += "\n\n" + tr(
                "Shared files remain intact and release no space. Derived channels keep their values and recorded provenance, including references to this channel.",
                "Los archivos compartidos se conservan y no liberan espacio. Los canales derivados conservan sus valores y la procedencia registrada, incluidas las referencias a este canal.",
                "Arquivos compartilhados são preservados e não liberam espaço. Os canais derivados mantêm seus valores e a proveniência registrada, incluindo referências a este canal.",
            )
        yes, no = (qt_enum(QMessageBox, "StandardButton", key) for key in ("Yes", "No"))
        return QMessageBox.question(self, self.windowTitle(), message, yes | no, no) == yes

    def _archived_channel_action(self, purge=False):
        selection = self.require_selection(channels=False, single=True)
        if not selection:
            return
        database = selection[0][0]
        visible = {c["id"] for c in self.store.channels(database)}
        names = [c["name"] for c in self.store.channels(database, include_archived=True) if c["id"] not in visible]
        if purge and not names:
            self.fail(tr("There are no archived channels in this database.",
                         "No hay canales archivados en esta base.",
                         "Não há canais arquivados neste banco."))
        if names:
            prompt = self._purge_prompt() if purge else tr("Restore channel", "Restaurar canal", "Restaurar canal")
            name, ok = QInputDialog.getItem(self, self.windowTitle(), prompt, names, 0, False)
            if ok:
                try:
                    if purge:
                        rows = next(d["rows"] for d in self.store.databases() if d["id"] == database)
                        if not self._confirm_purge(name, rows, channel=True):
                            return
                        self.store.delete_archived_channel(database, name)
                    else:
                        self.store.archive(database, name, archived=False)
                    self.refresh_channels()
                except Exception as error:
                    self.fail(str(error))

    def channel_statistics(self):
        selection = self.require_selection(single=True)
        if not selection or len(selection[1]) != 1:
            return
        database, channel = selection[0][0], selection[1][0]
        store, filters = self.store, self.filters()
        line = self.line_selector.currentData()
        if line is not None and getattr(self, "_line_channel", None):
            filters[self._line_channel] = [str(line)]
        def show(result):
            labels = (
                ("rows", ("Rows", "Filas", "Linhas")),
                ("valid_rows", ("Valid", "Válidas", "Válidas")),
                ("excluded_rows", ("Excluded", "Excluidas", "Excluídas")),
                ("minimum", ("Minimum", "Mínimo", "Mínimo")),
                ("maximum", ("Maximum", "Máximo", "Máximo")),
                ("mean", ("Mean", "Media", "Média")),
                ("std", ("Population SD", "DE poblacional", "DP populacional")),
            )
            QMessageBox.information(self, tr("Channel statistics", "Estadísticas del canal", "Estatísticas do canal"),
                channel + "\n" + tr("Active view filters; all valid samples.", "Filtros de vista activos; todas las muestras válidas.",
                    "Filtros de visualização ativos; todas as amostras válidas.") + "\n" +
                "\n".join(f"{tr(*label)}: {result[key]}" for key, label in labels))
        self.start(lambda cancel, progress: read_survey_profile(
            store, database, channel, filters=filters, cancel=cancel, progress=progress), show)

    def coordinates(self, *, mode=0):
        selection = self.require_selection(channels=False, single=True)
        if not selection:
            return
        from .survey_coordinates_dialog import (
            SurveyCoordinatesDialog,
            coordinate_operation,
        )

        database_id = selection[0][0]
        dialog = SurveyCoordinatesDialog(self.store, database_id, self)
        dialog.mode.setCurrentIndex(mode)
        if dialog.exec() == qt_enum(QDialog, "DialogCode", "Accepted"):
            request = dialog.request
            if "target" in request:
                self.start(
                    coordinate_operation(
                        self.store, database_id, request, dialog.context
                    ), lambda result: self.refresh_channels()
                )
            else:
                try:
                    metadata = json.loads(next(
                        row["metadata"] for row in self.store.databases()
                        if row["id"] == database_id
                    ))
                    line_id = metadata.get("geometry", {}).get("line_channel_id")
                    line_name = next((
                        row["name"] for row in self.store.channels(database_id)
                        if row["id"] == line_id
                    ), None)
                    self.store.configure_geometry(
                        database_id, request["x"], request["y"], request["source"],
                        line=line_name,
                    )
                    self._update_crs_header([database_id])
                    self._set_result(
                        self.status,
                        lambda: tr(
                            "CRS assigned; coordinate values unchanged.",
                            "CRS asignado; valores de coordenadas sin cambios.",
                            "SRC atribuído; valores das coordenadas sem alterações.",
                        ),
                    )
                except Exception as error:
                    self.fail(str(error))
        dialog.deleteLater()

    @staticmethod
    def _try_survey_map(
        store, database_id, cancel, progress, channels=None, columns=None, filters=None,
        row_key=None, expected_versions=None, *, automatic=False,
    ):
        from functools import partial

        from ..qgis_plugin.survey_map_layers import (
            write_survey_geopackage,
            qgis_boundary, qgis_overview_boundary,
        )
        from ..terraworkbench_core.survey_map import (
            build_survey_map,
            survey_map_channels,
        )

        database = next(row for row in store.databases() if row["id"] == database_id)
        name = database["name"]
        try:
            if columns is None:
                columns = [row["name"] for row in store.channels(database_id)]
            rows = database["rows"]
            # Large imports only need the geometry channels for a styled overview.
            overview = automatic and (rows > 500_000 or rows * len(columns) > 10_000_000)
            channels = channels or survey_map_channels(store, database_id)[0]
            if not (
                channels.x
                and channels.y
                and channels.x != channels.y
                and QgsCoordinateReferenceSystem(channels.crs or "").isValid()
            ):
                return database_id, name, None, None
            progress(tr(
                "Building survey coverage and navigation map. Large surveys may take several minutes.",
                "Creando cobertura y mapa de navegación. Los levantamientos grandes pueden tardar varios minutos.",
                "Criando cobertura e mapa de navegação. Levantamentos grandes podem levar vários minutos.",
            ))
            survey = build_survey_map(
                store,
                database_id,
                channels=channels,
                sample_columns=() if overview else columns,
                overview_budget=60_000 if overview else None,
                filters=filters,
                canceled=cancel,
                boundary_builder=partial(
                    qgis_overview_boundary if overview else qgis_boundary, canceled=cancel
                ),
                row_key=row_key,
                expected_versions=expected_versions,
            )
            progress(tr(
                "Writing survey map to GeoPackage…",
                "Guardando mapa del levantamiento en GeoPackage…",
                "Salvando mapa do levantamento em GeoPackage…",
            ))
            return (
                database_id,
                name,
                write_survey_geopackage(store, database_id, survey, cancel, progress),
                None,
            )
        except InterruptedError:
            raise
        except Exception as error:
            return database_id, name, None, str(error)

    def _show_survey_maps(self, store, results, *, informational=()):
        from ..qgis_plugin.survey_map_layers import add_survey_map

        if self._dispose or self._close_requested:
            return
        messages, retry = [], []
        for database_id, name, package, error in results:
            if error:
                if self.worker is not None and (not database_id or name not in informational):
                    self._task_state = "failed"
                messages.append(f"{name}: {error}")
            elif package is None:
                from .survey_map_dialog import choose_map_channels
                from ..terraworkbench_core.survey_map import survey_map_channels

                fields = [row["name"] for row in store.channels(database_id)]
                current = survey_map_channels(store, database_id)[0]
                channels = choose_map_channels(self, current, fields)
                if channels is not None:
                    store.configure_geometry(
                        database_id,
                        channels.x,
                        channels.y,
                        channels.crs,
                        line=channels.line,
                    )
                    retry.append(database_id)
            else:
                add_survey_map(QgsProject.instance(), store, database_id, name, package)
                summary = package[2]

                def describe(name=name, summary=summary):
                    message = tr(
                        "Survey added to map",
                        "Levantamiento añadido al mapa",
                        "Levantamento adicionado ao mapa",
                    )
                    if not summary["has_line_channel"]:
                        message += " · " + tr(
                            "No line channel; samples and boundary only",
                            "Sin canal de línea; solo muestras y contorno",
                            "Sem canal de linha; apenas amostras e limite",
                        )
                    if summary["invalid_samples"]:
                        message += " · " + tr(
                            "{n} invalid coordinate pairs omitted",
                            "{n} pares de coordenadas inválidos omitidos",
                            "{n} pares de coordenadas inválidos omitidos",
                        ).format(n=summary["invalid_samples"])
                    return f"{name}: {message}"

                messages.append(describe)
        self._set_result(
            self.status,
            lambda: " | ".join(
                message() if callable(message) else message for message in messages
            ),
        )
        if retry:
            # completed is emitted before finished; wait until start can own a new worker.
            def rebuild():
                if self._dispose or self._close_requested:
                    return
                if self.worker is not None:
                    QTimer.singleShot(10, rebuild)
                    return
                self.start(
                    lambda cancel, progress: [
                        self._try_survey_map(store, db, cancel, progress)
                        for db in retry
                    ],
                    lambda value: self._show_survey_maps(store, value),
                )

            QTimer.singleShot(0, rebuild)

    def grid_selected_channel(self):
        self.to_qgis(process="grid_survey_points")

    def survey_job(self):
        from .survey_job_dialog import SurveyJobDialog

        selection = self.require_selection(channels=False, single=True)
        if selection:
            self._survey_job_window = SurveyJobDialog(self, selection[0][0])
            self._survey_job_window.show()

    def survey_compensation(self):
        if not self.require_selection(channels=False, single=True):
            return
        from .survey_compensation_dialog import SurveyCompensationDialog

        dialog = SurveyCompensationDialog(self, self.selected_databases()[0])
        dialog.exec()

    def wide_sensors(self):
        if not self.require_selection(channels=False, single=True):
            return
        from .survey_compensation_dialog import WideSensorDialog

        dialog = WideSensorDialog(self, self.selected_databases()[0])
        dialog.exec()

    def survey_calibration(self):
        from .survey_calibration_dialog import SurveyCalibrationDialog

        selection = self.require_selection(channels=False, single=True)
        if selection:
            self._survey_calibration_window = SurveyCalibrationDialog(
                self, selection[0][0]
            )
            self._survey_calibration_window.show()

    def normalize_clock(self):
        from ..terraworkbench_core.survey_acquisition import normalize_survey_clock
        from ..terraworkbench_core.survey_map import survey_map_channels

        selection = self.require_selection(channels=False, single=True)
        if not selection:
            return
        store, database = self.store, selection[0][0]
        channels, metadata = survey_map_channels(store, database)
        time = channels.time
        scale = metadata.get("text_import", {}).get("time_scale")
        if not time or not scale:
            self.fail(tr(
                "Declare the source clock and scale on import.",
                "Declara el reloj y la escala de origen al importar.",
                "Declare o relógio e a escala de origem na importação.",
            ))
            return
        rows = {row["name"]: row for row in store.channels(database)}
        unit = rows[time]["unit"].strip().lower() or "s"
        names = list(dict.fromkeys(name for name in (time, channels.date) if name))
        inputs = {name: rows[name]["version_id"] for name in names}
        output, accepted = QInputDialog.getText(
            self, self.windowTitle(), tr("Output channel", "Canal de salida", "Canal de saída"),
            text="time_gps_seconds",
        )
        if not accepted:
            return

        def run(cancel, progress):
            import numpy as np

            values = []
            for batch in store.batches(database, names, canceled=cancel):
                dates = batch.column(names.index(channels.date)).to_pylist() if channels.date else None
                values.append(normalize_survey_clock(
                    batch.column(0).to_pylist(), scale, unit=unit, dates=dates,
                ))
            store.publish_channels(
                database, {output: np.concatenate(values)}, units={output: "s"},
                inputs=inputs, canceled=cancel,
                provenance={"operation": "normalize_survey_clock", "source_scale": scale,
                            "source_unit": unit, "epoch": "1980-01-06", "scale": "GPS",
                            "iers_table_valid_before": "2027-01-01"},
            )

        self.start(run, lambda _result: self.refresh_channels())

    def segment_tracks(self):
        from ..terraworkbench_core.survey_acquisition import segment_survey_track
        from ..terraworkbench_core.survey_map import survey_map_channels

        selection = self.require_selection(channels=False, single=True)
        if not selection:
            return
        store, database = self.store, selection[0][0]
        channels, metadata = survey_map_channels(store, database)
        crs = QgsCoordinateReferenceSystem(channels.crs or "")
        if not channels.x or not channels.y or not crs.isValid() or crs.isGeographic():
            self.fail(tr(
                "Configure projected survey coordinates first.",
                "Configura primero las coordenadas proyectadas.",
                "Configure primeiro as coordenadas projetadas.",
            ))
            return
        rows = {row["name"]: row for row in store.channels(database)}
        clocks = [name for name, row in rows.items() if row["unit"].strip().lower() == "s" and row["data_type"] != "string"]
        if not clocks:
            self.fail(tr(
                "Normalize the clock or import a numeric seconds channel.",
                "Normaliza el reloj o importa un canal numérico en segundos.",
                "Normalize o relógio ou importe um canal numérico em segundos.",
            ))
            return
        clock, accepted = QInputDialog.getItem(
            self, self.windowTitle(), tr("Clock channel", "Canal de reloj", "Canal de relógio"),
            clocks, clocks.index("time_gps_seconds") if "time_gps_seconds" in clocks else 0, False,
        )
        if not accepted:
            return
        gap, accepted = QInputDialog.getDouble(
            self, self.windowTitle(), tr("Maximum time gap (s)", "Hueco temporal máximo (s)", "Intervalo máximo de tempo (s)"),
            3.0, 0.001, 86400.0, 3,
        )
        if not accepted:
            return
        turn, accepted = QInputDialog.getDouble(
            self, self.windowTitle(), tr("Maximum turn (degrees)", "Giro máximo (grados)", "Curva máxima (graus)"),
            35.0, 0.01, 180.0, 2,
        )
        if not accepted:
            return
        output, accepted = QInputDialog.getText(
            self, self.windowTitle(), tr("Output line channel", "Canal de línea de salida", "Canal de linha de saída"),
            text="track_segment",
        )
        if not accepted:
            return
        role_names = {row["id"]: name for name, row in rows.items()}
        flight = role_names.get(metadata.get("channel_roles", {}).get("flight"))
        group_names = list(dict.fromkeys(name for name in (flight, channels.line) if name))
        names = list(dict.fromkeys([channels.x, channels.y, clock, *group_names]))
        inputs = {name: rows[name]["version_id"] for name in names}

        def run(cancel, progress):
            import pyarrow as pa

            table = pa.Table.from_batches(list(store.batches(database, names, canceled=cancel)))
            groups = list(zip(*(table[name].to_pylist() for name in group_names))) if group_names else [()] * len(table)
            segments = segment_survey_track(
                table[channels.x].to_numpy(), table[channels.y].to_numpy(), table[clock].to_numpy(),
                groups, max_gap_s=gap, max_turn_deg=turn,
            )
            store.publish_channels(
                database, {output: segments}, units={output: ""}, inputs=inputs,
                canceled=cancel, provenance={"operation": "segment_survey_track", "max_gap_s": gap,
                                             "max_turn_deg": turn, "clock": clock},
            )
            store.configure_geometry(database, channels.x, channels.y, channels.crs, line=output)
            return [self._try_survey_map(store, database, cancel, progress)]

        self.start(run, lambda results: self._show_survey_maps(store, results))

    def convert_heights(self):
        import pyarrow as pa

        from ..terraworkbench_core.survey_acquisition import convert_survey_heights
        from ..terraworkbench_core.survey_map import survey_map_channels

        selection = self.require_selection(single=True)
        if not selection or len(selection[1]) != 1:
            return
        store, database, height = self.store, selection[0][0], selection[1][0]
        channels, metadata = survey_map_channels(store, database)
        rows = {row["name"]: row for row in store.channels(database)}
        types = {"agl": "AGL", "ellipsoidal": tr("Ellipsoidal", "Elipsoidal", "Elipsoidal"),
                 "orthometric": tr("Orthometric", "Ortométrica", "Ortométrica")}
        roles = metadata.get("channel_roles", {})
        source = next((kind for kind in types if roles.get(f"height_{kind}") == rows[height]["id"]), None)
        if source is None or rows[height]["unit"].strip().lower() != "m":
            self.fail(tr(
                "Select a declared height channel in metres.",
                "Selecciona un canal de altura declarado en metros.",
                "Selecione um canal de altura declarado em metros.",
            ))
            return
        targets = [kind for kind in types if kind != source]
        target_label, accepted = QInputDialog.getItem(
            self, self.windowTitle(), tr("Target height reference", "Referencia de altura de destino",
                                        "Referência de altura de destino"),
            [types[kind] for kind in targets], 0, False,
        )
        if not accepted:
            return
        target = next(kind for kind in targets if types[kind] == target_label)
        names = [height]
        surface = vertical = None
        if "agl" in (source, target):
            absolute = target if source == "agl" else source
            surfaces = [name for name, row in rows.items() if name != height
                        and row["unit"].strip().lower() == "m" and row["data_type"] != "string"]
            if not surfaces:
                self.fail(tr("Import a terrain height channel in metres.", "Importa un canal de terreno en metros.",
                             "Importe um canal de terreno em metros."))
                return
            surface, accepted = QInputDialog.getItem(
                self, self.windowTitle(),
                tr("Terrain channel confirmed in {datum} datum", "Canal de terreno confirmado en datum {datum}",
                   "Canal de terreno confirmado no datum {datum}").format(datum=types[absolute]),
                surfaces, 0, False,
            )
            if not accepted:
                return
            names.append(surface)
        else:
            if not channels.x or not channels.y or not channels.crs:
                self.fail(tr("Configure survey coordinates first.", "Configura primero las coordenadas.",
                             "Configure primeiro as coordenadas."))
                return
            vertical, accepted = QInputDialog.getInt(
                self, self.windowTitle(),
                tr("Orthometric vertical EPSG code", "Código EPSG vertical ortométrico", "Código EPSG vertical ortométrico"),
                5773, 1,
            )
            if not accepted:
                return
            names.extend((channels.x, channels.y))
        names = list(dict.fromkeys(names))
        inputs = {name: rows[name]["version_id"] for name in names}
        output, accepted = QInputDialog.getText(
            self, self.windowTitle(), tr("Output channel", "Canal de salida", "Canal de saída"),
            text=f"height_{target}_converted",
        )
        if not accepted:
            return

        def run(cancel, progress):
            table = pa.Table.from_batches(list(store.batches(database, names, canceled=cancel)))
            options = (
                {"surface": table[surface].to_numpy(), "surface_datum": absolute}
                if surface else {"x": table[channels.x].to_numpy(), "y": table[channels.y].to_numpy(),
                                 "horizontal_crs": channels.crs, "orthometric_epsg": vertical}
            )
            values, details = convert_survey_heights(table[height].to_numpy(), source, target, **options)
            return store.publish_channels(
                database, {output: values}, units={output: "m"}, inputs=inputs, canceled=cancel,
                provenance={"operation": "convert_survey_heights", "source": source,
                            "target": target, "surface": surface, **details},
            )

        self.start(run, lambda _result: self.refresh_channels())

    def to_qgis(self, *, process=None):
        from .survey_map_dialog import choose_map_channels
        from ..terraworkbench_core.survey_map import survey_map_channels

        selection = self.require_selection(channels=False, single=True)
        if not selection:
            return
        ids, names = selection
        if process and len(names) != 1:
            self.fail(
                tr(
                    "Select one observation channel.",
                    "Selecciona un canal de observaciones.",
                    "Selecione um canal de observações.",
                )
            )
            return
        database_id = ids[0]
        store, filters = self.store, self.filters()
        channels, metadata = survey_map_channels(store, database_id)
        channel_rows = store.channels(database_id)
        fields = [row["name"] for row in channel_rows]
        if (
            not channels.x
            or not channels.y
            or channels.x == channels.y
            or not QgsCoordinateReferenceSystem(channels.crs or "").isValid()
        ):
            channels = choose_map_channels(self, channels, fields)
            if channels is None:
                return
            try:
                store.configure_geometry(
                    database_id,
                    channels.x,
                    channels.y,
                    channels.crs,
                    line=channels.line,
                )
            except Exception as error:
                self.fail(str(error))
                return

        gridding = process == "grid_survey_points"
        versions = {row["name"]: row["version_id"] for row in channel_rows}
        if gridding:
            from ..qgis_plugin.metadata_utils import survey_date_channel

            x, y, line = channels.x, channels.y, channels.line
            date_field = survey_date_channel(fields)
            gradient = next((key for key in fields if key.casefold() == "transgrad"), None)
            source = {
                "workspace": str(store.root), "database": database_id,
                "x": x, "y": y, "crs": channels.crs,
                "value": names[0], "line": line or "", "filters": filters,
                "date_field": date_field,
                "transverse_gradient": gradient or "",
                "versions": {key: versions[key] for key in (x, y, line, names[0], date_field, gradient, *filters) if key},
            }
            name = next(row["name"] for row in store.databases() if row["id"] == database_id)
            self._open_workspace_process(
                store, (database_id, name, None, None), process, {}, filters,
                survey_source=source,
            )
            return
        qc = process == "flight_line_quality_control"
        igrf = process == "remove_igrf_main_field"
        inversion = process in (
            "invert_magnetic_susceptibility_3d",
            "invert_magnetic_vector_3d",
        )
        columns = names if not process else fields
        defaults = {}
        if process:
            defaults = {
                "DATA_FIELD": names[0],
                "VALUE_FIELD": names[0],
                "RESPONSE_FIELD": names[0],
                "LINE_FIELD": channels.line,
                "LINE_TYPE_FIELD": channels.line_type,
            }
            clock = next(
                (
                    row["name"]
                    for row in channel_rows
                    if row["name"] in ("time_gps_seconds", channels.time)
                    and row["unit"].strip().lower() == "s"
                    and row["data_type"] != "string"
                ),
                None,
            )
            defaults.update(TIME_FIELD=clock, ORDER_FIELD=clock)
        if qc:
            from ..terraworkbench_core.survey_map import qc_seconds_channel
            from ..qgis_plugin.survey_map_layers import write_qc_source_geopackage

            clock = qc_seconds_channel(channels, channel_rows)
            defaults.update(TIME_FIELD=clock, ORDER_FIELD=clock)
            defaults["CLEARANCE_FIELD"] = next((
                row["name"] for row in channel_rows
                if row["name"].casefold() == "altrad_heli" and row["unit"].casefold() == "m"
            ), None)
            name = next(row["name"] for row in store.databases() if row["id"] == database_id)

            def qc_points(cancel, progress):
                return database_id, name, write_qc_source_geopackage(
                    store, database_id, channels, fields, filters, versions,
                    canceled=cancel, progress=progress,
                ), None

            self.start(
                qc_points,
                lambda result: self._open_workspace_process(store, result, process, defaults, filters),
                tr("Preparing QC points", "Preparando puntos para QC", "Preparando pontos para QC"),
            )
            return
        elif igrf:
            if channels.date:
                defaults["DATE_FIELD"] = channels.date
            height = metadata.get("channel_roles", {}).get("height_ellipsoidal")
            for row in channel_rows:
                if row["id"] == height and row["unit"].strip().lower() == "m":
                    defaults["ALTITUDE_FIELD"] = row["name"]
        elif inversion:
            roles = metadata.get("channel_roles", {})
            heights = [
                row["name"]
                for row in channel_rows
                if row["id"]
                in (roles.get("height_ellipsoidal"), roles.get("height_orthometric"))
                and row["unit"].strip().lower() == "m"
                and row["data_type"] != "string"
            ]
            if len(heights) == 1:
                defaults["ELEVATION_FIELD"] = heights[0]

        row_key = None
        if not process or process in (
            "crossover_line_leveling",
            "remove_igrf_main_field",
            "correct_magnetic_survey_lines",
        ):
            row_key = "__tw_source_row"
            while row_key in fields:
                row_key = "_" + row_key

        def run(cancel, progress):
            return [
                self._try_survey_map(
                    store,
                    database_id,
                    cancel,
                    progress,
                    channels,
                    columns or fields,
                    filters,
                    row_key,
                    versions,
                )
            ]

        self.start(
            run,
            lambda results: (
                self._open_workspace_process(
                    store, results[0], process, defaults, filters, row_key, versions
                )
                if process and results[0][2] is not None
                else self._show_survey_maps(store, results)
            ),
            tr("Build survey map", "Construir mapa", "Gerar mapa"),
        )

    def _open_workspace_process(self, store, result, process, defaults, filters,
                                row_key=None, versions=None, *, survey_source=None):
        from ..qgis_plugin.survey_map_layers import add_survey_map
        from ..qgis_plugin.qgis_compat import processing_dialog_class
        from .channel_gridding_dialog import ChannelGriddingDialog
        from qgis.core import (
            QgsApplication,
            QgsProcessingFeatureSourceDefinition,
            QgsProcessingParameterFeatureSink,
            QgsProcessingOutputLayerDefinition,
        )

        database, name, package, _ = result
        try:
            algorithm = QgsApplication.processingRegistry().createAlgorithmById(
                f"terraworkbench:{process}"
            )
            if algorithm is None:
                raise ValueError(
                    tr(
                        "This survey process is unavailable.",
                        "Este proceso de levantamiento no está disponible.",
                        "Este processo de levantamento está indisponível.",
                    )
                )
            if survey_source:
                configured = type(algorithm)(survey_source)
                configured.setProvider(algorithm.provider())
                configured.initAlgorithm()
                algorithm = configured
                dialog = ChannelGriddingDialog(algorithm, parent=self)
                dialog.setWindowTitle(f"{dialog.windowTitle()} — {name} · {survey_source['value']}")
                fields, params = {}, {}
            else:
                layer_name = name
                if process == "flight_line_quality_control":
                    layer_name = tr("QC points", "Puntos para QC", "Pontos para QC") + " · " + name
                layer = add_survey_map(
                    QgsProject.instance(), store, database, layer_name, package,
                    replace_existing=process != "flight_line_quality_control",
                )["samples"]
                dialog = processing_dialog_class()(algorithm, parent=self)
                fields = package[2]["sample_fields"]
                params = {key: fields[name] for key, name in defaults.items()
                          if name and name in fields and algorithm.parameterDefinition(key) is not None}
                params["INPUT"] = layer.id()
            dialog.setAttribute(qt_enum(Qt, "WidgetAttribute", "WA_DeleteOnClose"))
            destinations = {
                parameter.name(): f"{parameter.name().lower()}.gpkg"
                for parameter in algorithm.parameterDefinitions()
                if isinstance(parameter, QgsProcessingParameterFeatureSink)
            } or {"OUTPUT": "grid.tif" if process == "grid_survey_points" else "model"}

            def new_job():
                path = store.root / "results" / f"{process}_{uuid.uuid4().hex}"
                path.mkdir()
                return path

            job = new_job()
            params.update({key: str(job / value) for key, value in destinations.items()})
            dialog.setParameters(params)
            actual = None

            def plain(value):
                if isinstance(value, QgsProcessingOutputLayerDefinition):
                    return value.sink.staticValue()
                if survey_source and isinstance(value, QgsCoordinateReferenceSystem):
                    return value.authid() or value.toWkt()
                return value

            def prepare(_context):
                nonlocal job, actual
                actual = None
                try:
                    current_dialog = getattr(dialog, "advanced_dialog", None) or dialog
                    current = current_dialog.mainWidget().createProcessingParameters()
                except Exception:
                    # QGIS's Run handler displays its own parameter validation.
                    return
                if any(job.iterdir()):
                    retained = [
                        key for key, filename in destinations.items()
                        if plain(current.get(key)) == str(job / filename)
                    ]
                    if retained:
                        try:
                            job = new_job()
                        except OSError as error:
                            current_dialog.setParameters({key: "" for key in retained})
                            self.fail(str(error))
                            return
                        updates = {key: str(job / destinations[key]) for key in retained}
                        current_dialog.setParameters(updates)
                        current.update(updates)
                actual = current

            def record(successful, outputs):
                if not successful or actual is None:
                    return

                try:
                    source = actual.get("INPUT")
                    if isinstance(source, QgsProcessingFeatureSourceDefinition):
                        if source.selectedFeaturesOnly or source.filterExpression or source.featureLimit >= 0:
                            return
                        source = source.source.staticValue()
                    if not survey_source and source != layer.id():
                        return
                    published = {}
                    for key in destinations:
                        if not outputs.get(key):
                            continue
                        path = Path(str(outputs[key])).resolve()
                        if job.resolve() not in path.parents:
                            continue
                        published[key] = path.relative_to(store.root).as_posix()
                    if published:
                        used_fields = {value for value in actual.values() if isinstance(value, str)}
                        input_versions = {
                            name: version for name, version in (versions or {}).items()
                            if fields.get(name) in used_fields
                        }
                        recipe = {
                            "algorithm": algorithm.id(),
                            "input": (
                                {"type": "survey_store", **{key: value for key, value in survey_source.items()
                                                           if key != "workspace"}}
                                if survey_source else package[0].relative_to(store.root).as_posix()
                            ),
                            "filters": filters,
                            "input_versions": input_versions,
                            "parameters": json.loads(json.dumps(
                                {key: plain(value) for key, value in actual.items()
                                 if key not in ("INPUT", "SURVEY_SOURCE") and key not in published},
                                default=str,
                            )),
                        }
                        from ..qgis_plugin.processing_history import read_raster_history

                        history = read_raster_history(store._path(published["OUTPUT"])) if "OUTPUT" in published else None
                        last = history["steps"][-1] if history and history["steps"] else {}
                        store.record_processing_result(database, recipe, published,
                                                       run_id=last.get("run_id"), log=last.get("log"))
                        channel_outputs = {
                            "crossover_line_leveling": ("CORRECTED", "tw_corrected"),
                            "remove_igrf_main_field": ("OUTPUT", "tw_mag_anom"),
                            "correct_magnetic_survey_lines": ("OUTPUT", "tw_mag"),
                        }
                        if row_key and process in channel_outputs:
                            key, field = channel_outputs[process]
                            if key in published:
                                self._publish_processing_channel(
                                    store, database, published[key], fields[row_key],
                                    field, versions, recipe,
                                )
                except Exception as error:
                    self.fail(str(error))

            dialog.algorithmAboutToRun.connect(prepare)
            dialog.algorithmFinished.connect(lambda ok, result, *_: record(ok, result))
            dialog.show()
        except Exception as error:
            self.fail(str(error))

    def _publish_processing_channel(self, store, database, relative, row_key,
                                    field, versions, recipe):
        from ..qgis_plugin.survey_map_layers import publish_processing_channel

        self.start(
            lambda cancel, progress: publish_processing_channel(
                store, database, relative, row_key, field, versions, recipe, canceled=cancel,
            ),
            lambda _result: self.refresh_channels(),
        )

    def history(self):
        selection = self.require_selection(channels=False, single=True)
        if not selection:
            return None
        from ..qgis_plugin.processing_history import full_paths
        from ..terraworkbench_core.provenance import workspace_document
        from .processing_history_dialog import ProcessingHistoryDialog

        database = selection[0][0]
        value = workspace_document(self.store, database, full_paths=full_paths(), include_results=True)
        models = self._recorded_inversions(database)
        dialog = ProcessingHistoryDialog(value, self.store.root, self,
                                         inversion_callback=(lambda: self._open_recorded_inversion(models))
                                         if models and self.iface is not None else None)
        dialog.show()
        return dialog

    def _recorded_inversions(self, database):
        models = {}
        for row in self.store.history(database):
            if row["action"] != "processing_result":
                continue
            entry = json.loads(row["details"])
            for output in entry.get("outputs", {}).values():
                candidate = self.store._path(output)
                if candidate.name == "job.json":
                    try:
                        job = json.loads(candidate.read_text(encoding="utf-8"))
                    except (OSError, ValueError):
                        continue
                    for item in job.get("steps", []):
                        model = item.get("details", {}).get("model")
                        if model:
                            path = self.store._path(model)
                            if path.is_file():
                                models[f"{row['id']} · {item['id']} · {row['created']}"] = path
                elif candidate.is_dir():
                    for path in candidate.glob("*inversion_model.npz"):
                        models[f"{row['id']} · {path.stem} · {row['created']}"] = path
        return models

    def _open_recorded_inversion(self, models):
        model, selected = QInputDialog.getItem(
            self, tr("History", "Historial", "Histórico"),
            tr("Published inversion", "Inversión publicada", "Inversão publicada"),
            list(reversed(models)), 0, False,
        )
        if selected:
            self.inversionRequested.emit(str(models[model]))
