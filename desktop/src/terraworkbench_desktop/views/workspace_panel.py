"""SurveyStore explorer, asynchronous navigation and a bounded virtual table."""

from collections import OrderedDict
from dataclasses import replace

import numpy as np
from PySide6.QtCore import QAbstractTableModel, QModelIndex, Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMenu,
    QMessageBox,
    QPushButton,
    QTableView,
    QTabWidget,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)
from scipy.spatial import ConvexHull, QhullError
from terraworkbench_core.survey_map import (
    _key,
    _station_mode,
    _time_order,
    survey_map_channels,
)
from ..engine.i18n import tr, bind_view, translator

from ._compat import (
    BackgroundJobs,
    CoreBridge,
    CursorSyncState,
    SurveyOverlay,
    crs_info,
    open_store,
)
from .import_dialogs import (
    AppendSurveyDialog,
    ChannelCalculatorDialog,
    ChannelStatsDialog,
    TextImportWizardDialog,
)
from .profile_dock import ProfileSurvey

_ROLE = Qt.ItemDataRole.UserRole


def numeric_array(array):
    import pyarrow as pa
    import pyarrow.compute as pc

    if pa.types.is_integer(array.type) or pa.types.is_floating(array.type):
        return array.to_numpy(zero_copy_only=False).astype(float, copy=False)
    if pa.types.is_timestamp(array.type):
        return (
            pc.cast(array, pa.int64()).to_numpy(zero_copy_only=False)
            / {
                "s": 1,
                "ms": 1e3,
                "us": 1e6,
                "ns": 1e9,
            }[array.type.unit]
        )
    return np.fromiter(
        (_float(value) for value in array.to_pylist()), dtype=float, count=len(array)
    )


def _float(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return np.nan


def _label(value):
    return "" if value is None else str(value)


def _named_channels(store, database_id):
    nav, meta = survey_map_channels(store, database_id)
    channels = {row["name"]: row for row in store.channels(database_id)}
    if crs_info(nav.crs or "")[0] == "geographic":
        by_id = {value["id"]: name for name, value in channels.items()}
        roles = meta.get("channel_roles", {})

        def axis(role, short):
            return by_id.get(roles.get(role)) or next(
                (name for name in channels if _key(name) in (role, short)), None
            )

        nav = replace(
            nav, x=nav.x or axis("longitude", "lon"), y=nav.y or axis("latitude", "lat")
        )
    station = next(
        (
            name
            for name in channels
            if _key(name)
            in {
                "station",
                "stationid",
                "stationcode",
                "stationnumber",
            }
        ),
        None,
    )
    is_station = bool(station) or _station_mode(nav.line, channels)
    return nav, meta, channels, station, is_station


def _stacked(store, database_id, names, labels=()):
    names = list(dict.fromkeys(name for name in names if name))
    if not names:
        return {}
    _, values = CoreBridge(store).read_channels(database_id, names)

    def numeric(array):
        if array.dtype.kind in "biuf":
            return array.astype(float, copy=False)
        if array.dtype.kind == "M":
            return np.where(
                np.isnat(array),
                np.nan,
                array.astype("datetime64[us]").astype(float) / 1e6,
            )
        return np.fromiter(map(_float, array), dtype=float, count=len(array))

    return {
        name: array if name in labels else numeric(array)
        for name, array in values.items()
    }


def _vertical(meta):
    detail = meta.get("vertical_datum_detail")
    return detail or meta.get("vertical_datum") or ""


def _coordinates(data, nav, size):
    empty = np.full(size, np.nan) if not nav.x or not nav.y else None
    return data.get(nav.x, empty), data.get(nav.y, empty)


def _hull(x, y):
    valid = np.isfinite(x) & np.isfinite(y)
    xy = np.column_stack((x[valid], y[valid]))
    if len(xy) >= 3:
        try:
            return xy[ConvexHull(xy).vertices]
        except QhullError:
            pass
    return None


def _survey_overlay(store, database, channel):
    key = database["id"]
    nav, meta, columns, station, is_station = _named_channels(store, key)
    if not nav.x or not nav.y:
        raise ValueError("El levantamiento requiere canales de coordenadas X e Y.")
    labels = (nav.line, nav.line_type, station)
    data = _stacked(store, key, (nav.x, nav.y, channel, *labels), labels)
    x, y = data[nav.x], data[nav.y]
    values = data[channel] if channel else None
    if values is not None and values.dtype == object:
        raise ValueError("Seleccione un canal numérico para colorear el mapa.")
    hull = _hull(x, y) if is_station else None
    return SurveyOverlay(
        key,
        database["name"],
        x,
        y,
        np.arange(len(x)),
        line=data.get(nav.line),
        line_type=data.get(nav.line_type),
        station=data.get(station),
        values=values,
        value_channel=channel or "",
        crs=nav.crs or "",
        vertical_datum=_vertical(meta),
        is_station_survey=is_station,
        hull_xy=hull,
        unit=columns[channel]["unit"] if channel else "",
    )


def _profile_survey(store, database, preferred=None):
    key = database["id"]
    nav, _, columns, station, is_station = _named_channels(store, key)
    numeric = [
        name
        for name, column in columns.items()
        if column["data_type"].startswith(("double", "float", "int", "uint", "decimal"))
        and name not in (nav.x, nav.y, nav.line, station, nav.line_type)
    ]
    if not numeric:
        numeric = [
            name for name in columns if name not in (nav.line, station, nav.line_type)
        ]
    if preferred in numeric:
        numeric.remove(preferred)
        numeric.insert(0, preferred)
    horizontal = nav.fiducial or nav.time
    labels = tuple(
        name
        for name in (nav.line, station, nav.time if not nav.fiducial else None)
        if name
    )
    data = _stacked(store, key, (*numeric, nav.x, nav.y, horizontal, *labels), labels)
    rows = np.arange(len(next(iter(data.values()))) if data else 0)
    x, y = _coordinates(data, nav, len(rows))
    axis = data.get(horizontal)
    if horizontal == nav.time and axis is not None:
        if axis.dtype.kind == "M":
            axis = np.where(
                np.isnat(axis),
                np.nan,
                axis.astype("datetime64[us]").astype(float) / 1e6,
            )
        else:
            axis = _time_order(axis.tolist())
    return ProfileSurvey(
        key,
        database["name"],
        x,
        y,
        rows,
        {name: data[name] for name in numeric},
        {name: columns[name]["unit"] for name in numeric},
        line=data.get(nav.line),
        station=data.get(station),
        fiducial=axis,
        crs=nav.crs or "",
        is_station_survey=is_station,
    )


def _properties(store, database):
    key = database["id"]
    nav, meta, _, station, is_station = _named_channels(store, key)
    data = _stacked(store, key, (nav.x, nav.y, nav.line, station), (nav.line, station))
    area = None
    x, y = data.get(nav.x), data.get(nav.y)
    kind, factor = crs_info(nav.crs or "")
    if x is not None and y is not None and kind == "projected":
        hull = _hull(x, y)
        if hull is not None:
            shifted = hull - hull[0]
            area = (
                abs(
                    np.dot(shifted[:, 0], np.roll(shifted[:, 1], 1))
                    - np.dot(shifted[:, 1], np.roll(shifted[:, 0], 1))
                )
                * 0.5
                * (factor / 1000) ** 2
            )
        else:
            area = 0.0
    station_count = "—"
    if station:
        station_count = len(
            {value for value in data[station] if value not in ("", None)}
        )
    elif is_station and x is not None and y is not None:
        valid = np.isfinite(x) & np.isfinite(y)
        station_count = len(np.unique(np.column_stack((x[valid], y[valid])), axis=0))
    circuits = (
        len({value for value in data[nav.line] if value not in ("", None)})
        if nav.line
        else 0
    )
    return "\n".join(
        (
            tr("view.observations", value=f"{database['rows']:,}"),
            tr("view.unique_stations", value=f"{station_count}"),
            f"{tr('Circuitos') if is_station else tr('Líneas')}  {circuits}",
            tr("view.hull", value=f"{area:.6g}")
            if area is not None
            else tr('Envolvente convexa  requiere navegación y CRS proyectado'),
            f"CRS  {nav.crs or tr('Sin declarar')}",
            tr("crs.vertical_label", value=_vertical(meta) or tr("Sin declarar")),
        )
    )


class VirtualSurveyTableModel(QAbstractTableModel):
    chunk_ready = Signal(int)
    read_failed = Signal(str)

    def __init__(
        self,
        store=None,
        database_id=None,
        parent=None,
        *,
        chunk_size=2048,
        cache_chunks=8,
    ):
        super().__init__(parent)
        if chunk_size < 1 or cache_chunks < 1:
            raise ValueError(
                tr('El tamaño de bloque y el límite de caché deben ser positivos')
            )
        self.chunk_size = chunk_size
        self.cache_chunks = cache_chunks
        self._cache = OrderedDict()
        self._jobs = BackgroundJobs(self)
        self._queue = OrderedDict()
        self._active = False
        self._generation = 0
        self._row_count = 0
        self._columns = []
        self.store = None
        self.database_id = None
        if store is not None and database_id is not None:
            self.set_survey(store, database_id)

    def set_survey(self, store, database_id):
        database = next(
            record for record in store.databases() if record["id"] == database_id
        )
        snapshot = store._sheet_channels(database_id)
        nav, meta, _, station, _ = _named_channels(store, database_id)
        self.beginResetModel()
        self.store = store
        self.database_id = database_id
        self._row_count = database["rows"]
        self._snapshot = snapshot
        self._columns = snapshot
        self._nav, self._station = nav, station
        self.crs = nav.crs or ""
        self.vertical_datum = _vertical(meta)
        self._generation += 1
        self._cache.clear()
        self._queue.clear()
        self.endResetModel()

    def clear_survey(self):
        self.beginResetModel()
        self.store = None
        self.database_id = None
        self._row_count = 0
        self._columns = []
        self._generation += 1
        self._cache.clear()
        self._queue.clear()
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else self._row_count

    def columnCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self._columns)

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):
        if role != Qt.ItemDataRole.DisplayRole:
            return None
        if orientation == Qt.Orientation.Vertical:
            return str(section + 1)
        field = self._columns[section]
        return f"{field['name']} ({field['unit']})" if field["unit"] else field["name"]

    def read_chunk(self, start):
        """Read a page against this model's immutable column version snapshot."""
        if not 0 <= start < self._row_count:
            raise IndexError(start)
        start -= start % self.chunk_size
        return self.store._sheet_rows(
            self._snapshot, range(start, min(start + self.chunk_size, self._row_count))
        )

    def _request(self, start):
        if start not in self._cache:
            self._queue[start] = None
            self._queue.move_to_end(start)
            if len(self._queue) > self.cache_chunks:
                self._queue.popitem(last=False)
            self._dispatch()

    def _dispatch(self):
        if self._active or not self._queue:
            return
        start, _ = self._queue.popitem()
        generation = self._generation
        store, snapshot = self.store, self._snapshot
        stop = min(start + self.chunk_size, self._row_count)
        self._active = True

        def loaded(chunk, error):
            self._active = False
            if generation == self._generation:
                self._queue.pop(start, None)
                if error is not None:
                    self.read_failed.emit(str(error))
                else:
                    self._cache[start] = chunk
                    while len(self._cache) > self.cache_chunks:
                        self._cache.popitem(last=False)
                    if self.columnCount():
                        self.dataChanged.emit(
                            self.index(start, 0),
                            self.index(stop - 1, self.columnCount() - 1),
                            [Qt.ItemDataRole.DisplayRole],
                        )
                    self.chunk_ready.emit(start)
            self._dispatch()

        self._jobs.submit(
            lambda: store._sheet_rows(snapshot, range(start, stop)), loaded
        )

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid() or role not in (Qt.ItemDataRole.DisplayRole, _ROLE):
            return None
        row = index.row()
        start = row - row % self.chunk_size
        chunk = self._cache.get(start)
        if chunk is None:
            self._request(start)
            return "…" if role == Qt.ItemDataRole.DisplayRole else None
        self._cache.move_to_end(start)
        value = chunk[self._columns[index.column()]["name"]][row - start]
        return _label(value) if role == Qt.ItemDataRole.DisplayRole else value

    def cursor_state(self, row, column=0):
        start = row - row % self.chunk_size
        chunk = self._cache.get(start)
        if chunk is None:
            self._request(start)
            return None
        offset = row - start

        def read(name):
            return chunk[name][offset] if name in chunk else None

        channel = self._columns[column]
        sample = _float(read(channel["name"]))
        return CursorSyncState(
            self.database_id,
            row,
            _float(read(self._nav.x)),
            _float(read(self._nav.y)),
            _label(read(self._nav.line)),
            _label(read(self._station)),
            sample if np.isfinite(sample) else None,
            channel["unit"],
        )


class SurveyTableView(QTableView):
    row_Activated = Signal(object)

    def __init__(self, model=None, parent=None):
        super().__init__(parent)
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.setWordWrap(False)
        self.verticalHeader().setDefaultSectionSize(24)
        self.verticalHeader().setSectionResizeMode(
            self.verticalHeader().ResizeMode.Fixed
        )
        self._pending = None
        self._syncing = False
        self.setModel(
            model if model is not None else VirtualSurveyTableModel(parent=self)
        )

    def setModel(self, model):
        previous = self.model()
        if isinstance(previous, VirtualSurveyTableModel):
            previous.chunk_ready.disconnect(self._page_ready)
            previous.modelReset.disconnect(self._reset_pending)
        super().setModel(model)
        if isinstance(model, VirtualSurveyTableModel):
            model.chunk_ready.connect(self._page_ready)
            model.modelReset.connect(self._reset_pending)

    def _reset_pending(self):
        self._pending = None

    def currentChanged(self, current, previous):
        super().currentChanged(current, previous)
        if (
            current.isValid()
            and not self._syncing
            and isinstance(self.model(), VirtualSurveyTableModel)
        ):
            self._activate(current.row(), current.column())
        else:
            self._pending = None

    def _activate(self, row, column):
        state = self.model().cursor_state(row, column)
        self._pending = (row, column) if state is None else None
        if state is not None:
            self.row_Activated.emit(state)

    def _page_ready(self, start):
        if (
            self._pending is not None
            and start <= self._pending[0] < start + self.model().chunk_size
        ):
            self._activate(*self._pending)

    def set_sync_cursor(self, state):
        model = self.model()
        if (
            state is None
            or state.survey_id != model.database_id
            or not 0 <= state.row < model.rowCount()
        ):
            return
        current = self.currentIndex()
        if current.isValid() and current.row() == state.row:
            return
        index = model.index(state.row, max(0, current.column()))
        self._syncing = True
        try:
            self.setCurrentIndex(index)
            self.scrollTo(index, QAbstractItemView.ScrollHint.EnsureVisible)
        finally:
            self._syncing = False


class WorkspaceExplorerWidget(QWidget):
    map_requested = Signal(object)
    profile_requested = Signal(object)
    survey_selected = Signal(str)
    workspace_changed = Signal(object)

    def __init__(self, store=None, parent=None):
        if isinstance(store, QWidget) and parent is None:
            parent, store = store, None
        super().__init__(parent)
        self._host = parent
        self.store = store
        self._jobs = BackgroundJobs(self)
        self._databases = {}
        self._dialogs = {}
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(
            (tr('Levantamiento / Canal'), tr('Filas / Versión'), tr('Tipo / Unidad'))
        )
        self.tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self._context_menu)
        self.tree.currentItemChanged.connect(self._selected)
        self.table = SurveyTableView(parent=self)
        self.tabs = QTabWidget()
        self.tabs.addTab(self.tree, tr('Levantamientos'))
        self.tabs.addTab(self.table, tr('Tabla'))
        self.table.model().read_failed.connect(self._table_error)
        self.message = QLabel()
        self.message.setWordWrap(True)
        create_button = QPushButton(tr('Crear workspace'))
        open_button = QPushButton(tr('Abrir workspace'))
        create_button.clicked.connect(lambda: self._choose_workspace(True))
        open_button.clicked.connect(lambda: self._choose_workspace(False))
        self.import_button = QPushButton(tr('Importar CSV / XYZ / TSV'))
        self.import_button.clicked.connect(self._import)
        self._actions = (
            ('Anexar archivo a base actual', self._append),
            ('Enviar al Mapa', self._send_map),
            ('Ver en Perfiles', self._send_profile),
            ('Calculadora de canales', self._calculate),
            ('Estadísticas e histograma', self._stats),
            ('Propiedades del levantamiento', self._show_properties),
            ('Grafo de flujo…', self._show_lineage),
        )
        controls = QHBoxLayout()
        for button in (create_button, open_button, self.import_button):
            controls.addWidget(button)
        layout = QVBoxLayout(self)
        layout.addLayout(controls)
        layout.addWidget(self.tabs)
        layout.addWidget(self.message)
        self.refresh()
        if self._host is not None:
            QTimer.singleShot(0, self._link_host)

        self._translation = bind_view(self, exclude=(self.table,))
        translator.language_changed.connect(self._language_changed)

    def _language_changed(self, *_):
        # Change only the GUI-owned type column, without resetting the tree/model.
        for index in range(self.tree.topLevelItemCount()):
            item = self.tree.topLevelItem(index)
            key, _ = item.data(0, _ROLE)
            station = _named_channels(self.store, key)[-1]
            item.setText(2, tr("Estaciones / circuitos" if station else "Líneas de vuelo"))

    def _table_error(self, error):
        self.message.setText(error)

    def _link_host(self):
        canvas = getattr(self._host, "map", None)
        profile = getattr(self._host, "profile", None)
        if hasattr(canvas, "sample_clicked") and hasattr(profile, "cursor_synced"):
            self.connect_views(canvas, profile, self.table)
            dock = getattr(self._host, "profile_dock", None)
            if dock is not None:
                self.profile_requested.connect(lambda _: dock.show())

    def _choose_workspace(self, create):
        path = QFileDialog.getExistingDirectory(self, tr('Carpeta del workspace'))
        if path:
            host_open = getattr(self._host, "open_workspace", None)
            if callable(host_open):
                host_open(path, create=create)
            else:
                self._jobs.submit(
                    lambda: open_store(path, create=create), self._workspace_ready
                )

    def _workspace_ready(self, store, error):
        if error is not None:
            self.message.setText(str(error))
        else:
            self.set_store(store)

    def set_store(self, store):
        self.store = store
        self.table.model().clear_survey()
        self.message.setText(str(store.root))
        self.workspace_changed.emit(store)
        self.refresh()

    set_workspace = set_store

    def refresh(self):
        selection = self._selection()
        self.tree.clear()
        self._databases = {}
        self.import_button.setEnabled(self.store is not None)
        if self.store is None:
            return
        for database in self.store.databases():
            key = database["id"]
            self._databases[key] = database
            _, _, channels, _, station = _named_channels(self.store, key)
            item = QTreeWidgetItem(
                self.tree,
                (
                    database["name"],
                    f"{database['rows']:,}",
                    tr('Estaciones / circuitos') if station else tr('Líneas de vuelo'),
                ),
            )
            item.setData(0, _ROLE, (key, None))
            if selection == (key, None):
                self.tree.setCurrentItem(item)
            for field in channels.values():
                child = QTreeWidgetItem(
                    item, (field["name"], f"v{field['number']}", field["unit"])
                )
                child.setData(0, _ROLE, (key, field["name"]))
                if selection == (key, field["name"]):
                    item.setExpanded(True)
                    self.tree.setCurrentItem(child)
        if self.tree.currentItem() is None and self.tree.topLevelItemCount():
            self.tree.setCurrentItem(self.tree.topLevelItem(0))

    def _selection(self):
        item = self.tree.currentItem()
        return item.data(0, _ROLE) if item is not None else (None, None)

    def _selected(self, *_):
        key, _ = self._selection()
        if key is not None:
            self.table.model().set_survey(self.store, key)
            self.survey_selected.emit(key)

    def _context_menu(self, point):
        menu = QMenu(self)
        menu.addAction(tr('Importar CSV / XYZ / TSV'), self._import).setEnabled(
            self.store is not None
        )
        item = self.tree.itemAt(point)
        if item is not None:
            self.tree.setCurrentItem(item)
            for title, callback in self._actions:
                menu.addAction(tr(title), callback)
        menu.exec(self.tree.viewport().mapToGlobal(point))

    def _dialog(self, dialog, *, refresh=False):
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self._dialogs[id(dialog)] = dialog
        if refresh:
            dialog.accepted.connect(self.refresh)
        key = id(dialog)
        dialog.finished.connect(lambda: self._dialogs.pop(key, None))
        dialog.open()

    def _import(self):
        if self.store is not None:
            self._dialog(TextImportWizardDialog(self.store, parent=self), refresh=True)

    def _append(self):
        key, _ = self._selection()
        self._dialog(AppendSurveyDialog(self.store, key, parent=self), refresh=True)

    def _calculate(self):
        key, _ = self._selection()
        self._dialog(ChannelCalculatorDialog(self.store, key, self), refresh=True)

    def _stats(self):
        key, channel = self._selection()
        self._dialog(ChannelStatsDialog(self.store, key, channel, self))

    def _load(self, operation, display):
        store = self.store
        key, channel = self._selection()
        if key is None:
            return
        database = self._databases[key]
        self.message.setText(tr('Leyendo levantamiento…'))

        def ready(value, error):
            if self.store is not store:
                return
            if error is not None:
                self.message.setText(str(error))
            else:
                self.message.clear()
                display(value)

        self._jobs.submit(lambda: operation(store, database, channel), ready)

    def _send_map(self):
        self._load(_survey_overlay, self.map_requested.emit)

    def _send_profile(self):
        self._load(_profile_survey, self.profile_requested.emit)

    def _show_properties(self):
        def show(summary):
            QMessageBox.information(self, tr('Propiedades del levantamiento'), summary)

        self._load(lambda store, database, _channel: _properties(store, database), show)

    def _show_lineage(self):
        from terraworkbench_core.provenance import build_workspace_lineage_graph
        from .lineage_graph_dialog import WorkspaceLineageDialog

        if self.store is None or self._selection()[0] is None:
            self.message.setText(tr('Select a survey database.'))
            return
        layers = getattr(getattr(self._host, "map", None), "layers", {})
        histories = tuple(
            history for layer in layers.values()
            if isinstance(history := getattr(layer, "provenance", None), dict)
            and history.get("product") and history.get("steps")
        )

        def load(store, database, channel):
            graph = build_workspace_lineage_graph(
                store, database["id"], product_histories=histories,
            )
            return graph, store.root, channel

        def show(result):
            graph, folder, channel = result
            self._dialog(WorkspaceLineageDialog(graph, folder, initial_channel=channel, parent=self))

        self._load(load, show)

    def connect_views(self, canvas, profile, table=None):
        """Connect navigator outputs and link cursors without feedback loops."""
        self.map_requested.connect(canvas.add_survey)
        self.profile_requested.connect(profile.add_survey)
        canvas.sample_hovered.connect(profile.set_sync_cursor)
        canvas.sample_clicked.connect(profile.set_sync_cursor)
        profile.cursor_synced.connect(canvas.set_sync_cursor)
        if table is not None:
            model = table.model()
            if table is not self.table:
                self.survey_selected.connect(
                    lambda key: model.set_survey(self.store, key)
                )
            table.row_Activated.connect(profile.center_on_sample)
            table.row_Activated.connect(canvas.center_on_sample)
            canvas.sample_clicked.connect(table.set_sync_cursor)
            profile.cursor_synced.connect(table.set_sync_cursor)
            self._selected()
