"""Build, run and inspect Core recipes with editable dependency wires."""

from collections import defaultdict
import json
import math
from pathlib import Path
import re
from time import perf_counter

from PySide6 import QtCore, QtGui, QtWidgets

from terraworkbench_core.operation_workflows import run_core_workflow
from terraworkbench_core.operations import list_operations
from terraworkbench_core.workflow_graph import (
    inspect_workflow_run,
    operation_signature_ports,
    recipe_to_workflow_graph,
    workflow_graph_to_recipe,
)
from ..engine.i18n import translate_labels, translator
from ..views.lineage_graph_dialog import GraphCard, GraphView, GraphWire, _refresh_interval_ms, graph_levels
from ._bridge import TaskDialog, WorkTask, repository_file


_SAMPLES = (
    ("gravity_layer.json", ("Gravity layer", "Capa gravimétrica", "Camada gravimétrica")),
    ("magnetic_profile_chain.json", ("Magnetic profile", "Perfil magnético", "Perfil magnético")),
    ("variogram_kriging_chain.json", ("Variogram and kriging", "Variograma y kriging", "Variograma e krigagem")),
)
_STATES = {
    "idle": ("Idle", "En espera", "Em espera", "#557489"),
    "running": ("Running", "En ejecución", "Em execução", "#2465b3"),
    "completed": ("Completed", "Completado", "Concluído", "#26714a"),
    "failed": ("Failed", "Fallido", "Falhou", "#b13b50"),
    "cancelled": ("Cancelled", "Cancelado", "Cancelado", "#825b25"),
}
_DOMAINS = {
    "calibration": ("Calibración", "Calibração"),
    "channel": ("Canal", "Canal"),
    "depth": ("Profundidad", "Profundidade"),
    "depth-space": ("Profundidad y espacio", "Profundidade e espaço"),
    "distance": ("Distancia", "Distância"),
    "electrode-geometry": ("Geometría de electrodos", "Geometria de eletrodos"),
    "electrode-network": ("Red de electrodos", "Rede de eletrodos"),
    "frequency": ("Frecuencia", "Frequência"),
    "frequency-calibration": ("Calibración en frecuencia", "Calibração em frequência"),
    "frequency-space": ("Frecuencia y espacio", "Frequência e espaço"),
    "measurement-space": ("Espacio de medición", "Espaço de medição"),
    "model-parameter": ("Parámetro del modelo", "Parâmetro do modelo"),
    "photon-energy": ("Energía de fotones", "Energia de fótons"),
    "photon-energy/spectra": ("Espectros de energía de fotones", "Espectros de energia de fótons"),
    "space": ("Espacio", "Espaço"),
    "space-time": ("Espacio y tiempo", "Espaço e tempo"),
    "space-time-frequency": ("Espacio, tiempo y frecuencia", "Espaço, tempo e frequência"),
    "space-wavenumber": ("Espacio y número de onda", "Espaço e número de onda"),
    "spatial-frequency": ("Frecuencia espacial", "Frequência espacial"),
    "time": ("Tiempo", "Tempo"),
    "time-energy": ("Tiempo y energía", "Tempo e energia"),
    "time-frequency": ("Tiempo y frecuencia", "Tempo e frequência"),
    "time-space": ("Tiempo y espacio", "Tempo e espaço"),
    "time/station-network": ("Tiempo y red de estaciones", "Tempo e rede de estações"),
}
_INK = QtGui.QColor("#183248")
_INPUT = QtGui.QColor("#247a70")
_OUTPUT = QtGui.QColor("#336cad")
_WIDTH = 304


def _json(value, *, indent=None):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, indent=indent)


def _decode(text):
    def unique_pairs(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"Duplicate JSON key: {key}")
            result[key] = value
        return result

    value = json.loads(text, object_pairs_hook=unique_pairs)
    _json(value)  # Reject nonfinite constants and overflows such as 1e999.
    return value


def _path_text(path):
    if (len(path) == 1 and isinstance(path[0], str) and path[0]
            and path[0].strip() == path[0] and not path[0].startswith("[")):
        return path[0]
    return _json(path)


def _output_path(text):
    text = text.strip()
    if not text:
        raise ValueError(text)
    path = _decode(text) if text.startswith("[") else [text]
    if (not isinstance(path, list) or not 1 <= len(path) <= 8
            or any(type(key) not in (str, int) for key in path)):
        raise ValueError(text)
    return path


def _is_literal(value):
    if isinstance(value, dict):
        return "$result" not in value and set(value) != {"$array"} and all(map(_is_literal, value.values()))
    if isinstance(value, list):
        return all(map(_is_literal, value))
    return True


class _Port(QtWidgets.QGraphicsEllipseItem):
    def __init__(self, card, name, direction, index):
        super().__init__(-5, -5, 10, 10, card)
        self.card = card
        self.name = name
        self.direction = direction
        self.magnetic = False
        self.setPos(0 if direction == "input" else _WIDTH, 86 + 20 * index)
        self.setBrush(QtGui.QBrush(_INPUT if direction == "input" else _OUTPUT))
        self.setPen(QtGui.QPen(QtGui.QColor("#ffffff")))
        self.setZValue(2)
        self.setToolTip(str(name) if name is not None else "$result")

    def boundingRect(self):
        return self.rect().adjusted(-6, -6, 6, 6)

    def set_magnetic(self, active):
        self.magnetic = active
        self.update()

    def paint(self, painter, option, widget=None):
        if self.magnetic:
            painter.setPen(QtCore.Qt.PenStyle.NoPen)
            painter.setBrush(QtGui.QColor(36, 167, 142, 62))
            painter.drawEllipse(QtCore.QPointF(), 11, 11)
            painter.setBrush(QtGui.QColor(36, 167, 142, 128))
            painter.drawEllipse(QtCore.QPointF(), 8, 8)
        super().paint(painter, option, widget)


class _SignalWire(GraphWire):
    phase = None

    def boundingRect(self):
        return super().boundingRect().adjusted(-6, -6, 6, 6)

    def pulse_points(self, phase):
        path = self.path()
        return tuple(path.pointAtPercent((phase + offset) % 1.0) for offset in (0.0, 0.5))

    def set_pulse(self, phase):
        for frame in (self.phase, phase):
            if frame is not None:
                for point in self.pulse_points(frame):
                    self.update(QtCore.QRectF(point.x() - 6, point.y() - 6, 12, 12))
        self.phase = phase

    def paint(self, painter, option, widget=None):
        super().paint(painter, option, widget)
        if self.phase is not None:
            points = self.pulse_points(self.phase)
            painter.setPen(QtCore.Qt.PenStyle.NoPen)
            for radius, color in ((5.5, QtGui.QColor(52, 146, 229, 85)), (2.6, QtGui.QColor("#64c6ff"))):
                painter.setBrush(color)
                for point in points:
                    painter.drawEllipse(point, radius, radius)


class _Card(GraphCard):
    def __init__(self, studio, node, inputs, outputs):
        height = 97 + 20 * max(0, len(inputs) - 1, len(outputs) - 1)
        super().__init__(0, 0, _WIDTH, height)
        self.studio = studio
        self.node = node
        self.wires = []
        self.incoming_wires = []
        self.setFlags(self.GraphicsItemFlag.ItemIsSelectable |
                      self.GraphicsItemFlag.ItemIsMovable |
                      self.GraphicsItemFlag.ItemSendsGeometryChanges)
        self.setBrush(QtGui.QBrush(QtGui.QColor(
            "#e5f1ed" if node["kind"] == "input_array" else "#eaf1f8")))
        self.title = self._label("", 10, 7, _WIDTH - 20)
        self.identity = self._label("", 10, 27, _WIDTH - 20)
        self.badge = self._label("", 10, 49, _WIDTH - 20)
        self.inputs, self.outputs = {}, {}
        for direction, names, ports in (("input", inputs, self.inputs), ("output", outputs, self.outputs)):
            for index, name in enumerate(names):
                port = ports[name] = _Port(self, name, direction, index)
                text = str(name) if name is not None else "$result"
                label = self._label(text, 9, port.y() - 9, 132)
                if direction == "output":
                    label.setX(_WIDTH - 9 - label.boundingRect().width())
        self.setToolTip(node.get("operation", node["id"]))
        self.relabel()

    def _label(self, text, x, y, width):
        label = QtWidgets.QGraphicsSimpleTextItem(self)
        label.setBrush(QtGui.QBrush(_INK))
        label.setAcceptedMouseButtons(QtCore.Qt.MouseButton.NoButton)
        label.setPos(x, y)
        self._set_label(label, text, width)
        return label

    def _set_label(self, label, text, width):
        label.setText(self.studio.fontMetrics().elidedText(text, QtCore.Qt.TextElideMode.ElideRight, width))

    def relabel(self):
        title = self.node.get("operation") or self.studio._text("External array", "Arreglo externo", "Array externo")
        identity = self.node["id"] if self.node["kind"] == "step" else f'$array: {self.node["array_name"]}'
        self._set_label(self.title, title, _WIDTH - 20)
        self._set_label(self.identity, identity, _WIDTH - 20)
        if self.node["kind"] == "step":
            *labels, color = _STATES[self.studio.node_status.get(self.node["id"], "idle")]
            self.badge.setText(self.studio._text(*labels))
            self.badge.setBrush(QtGui.QBrush(QtGui.QColor(color)))
        else:
            color = _INPUT.name()
        self.setPen(QtGui.QPen(QtGui.QColor(color), 2))

    def itemChange(self, change, value):
        if change == self.GraphicsItemChange.ItemPositionHasChanged:
            self.node.update(x=value.x(), y=value.y())
            for wire, source, target in self.wires:
                wire.route(source.scenePos(), target.scenePos())
        return super().itemChange(change, value)

    def paint(self, painter, option, widget=None):
        if self.node["id"] in self.studio._pulse_cards:
            breath = 0.5 + 0.5 * math.sin(math.tau * self.studio._pulse_phase)
            painter.setBrush(QtCore.Qt.BrushStyle.NoBrush)
            painter.setPen(QtGui.QPen(QtGui.QColor(52, 146, 229, round(28 + 60 * breath)), 4))
            painter.drawRoundedRect(self.rect().adjusted(-4, -4, 4, 4), 12, 12)
        super().paint(painter, option, widget)


class _WorkflowView(GraphView):
    SNAP_RADIUS = 22

    def __init__(self, studio):
        super().__init__(studio.scene)
        self.studio = studio
        self._source = self._preview = self._snap_target = None
        self._blocked_nodes, self._occupied_inputs = set(), set()

    def _set_snap_target(self, port):
        if port is self._snap_target:
            return
        if self._snap_target is not None:
            self._snap_target.set_magnetic(False)
        self._snap_target = port
        if port is not None:
            port.set_magnetic(True)

    def cancel_wire(self):
        self._set_snap_target(None)
        if self._preview is not None:
            self.scene().removeItem(self._preview)
            self._source = self._preview = None

    def _update_preview(self, cursor):
        radius = self.SNAP_RADIUS
        rect = QtCore.QRectF(cursor.x() - radius, cursor.y() - radius, 2 * radius, 2 * radius)
        transform = self.viewportTransform()
        to_scene = transform.inverted()[0]
        scene_rect = to_scene.mapRect(rect)
        nearest, nearest_distance = None, radius ** 2
        for port in self.scene().items(scene_rect):
            if not isinstance(port, _Port) or port.direction != "input":
                continue
            node_id = port.card.node["id"]
            if node_id in self._blocked_nodes or (node_id, port.name) in self._occupied_inputs:
                continue
            offset = transform.map(port.scenePos()) - cursor
            distance = QtCore.QPointF.dotProduct(offset, offset)
            if distance <= nearest_distance:
                nearest, nearest_distance = port, distance
        self._set_snap_target(nearest)
        endpoint = nearest.scenePos() if nearest is not None else to_scene.map(cursor)
        self._preview.route(self._source.scenePos(), endpoint)

    def mousePressEvent(self, event):
        port = self.itemAt(event.position().toPoint())
        if port is not None and event.button() == QtCore.Qt.MouseButton.LeftButton:
            self.stop_layout()
        if (event.button() == QtCore.Qt.MouseButton.LeftButton and isinstance(port, _Port)
                and port.direction == "output" and not self.studio.task.busy):
            self._camera_animation.stop()
            self._source = port
            self._blocked_nodes = self.studio._upstream_nodes(port.card.node["id"])
            self._occupied_inputs = {(edge["target"], edge["target_param"]) for edge in self.studio.edges}
            self._preview = GraphWire(self.scene())
            self._update_preview(event.position())
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._source is not None:
            self._update_preview(event.position())
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if self._source is None:
            super().mouseReleaseEvent(event)
            return
        self._update_preview(event.position())
        source, port = self._source, self._snap_target
        self.cancel_wire()
        if port is not None:
            self.studio._wire_ports(source, port)
        event.accept()

    def keyPressEvent(self, event):
        if event.key() == QtCore.Qt.Key.Key_Escape and self._source is not None:
            self.cancel_wire()
            event.accept()
        else:
            super().keyPressEvent(event)


class CoreWorkflowStudioDialog(TaskDialog):
    """Edit graph structure, compile recipes and execute them on a worker thread."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.language = getattr(parent, "language", translator.language)
        self.nodes, self.edges = [], []
        self.cards = {}
        self.node_status = {}
        self._pulse_phase = 0.0
        self._pulse_cards = set()
        self._pulse_timer = QtCore.QTimer(self)
        self._pulse_timer.setTimerType(QtCore.Qt.TimerType.PreciseTimer)
        self._pulse_timer.timeout.connect(self.step_pulse)
        self.destroyed.connect(self._pulse_timer.stop)
        self.inspection = {}
        self.recipe = None
        self._ports = {}
        self._drafts = {}
        self._running_step = None
        self._run_notice = None
        self._action_error = ""
        self._captions = []
        self._editing_controls = []
        self._domains = {}
        self.task = WorkTask(self)
        self.task.progress.connect(self._progress)
        self.task.completed.connect(self._run_finished)
        self.task.failed.connect(self._task_failed)
        self.task.busy_changed.connect(self._busy_changed)
        self.resize(1450, 760)
        layout = QtWidgets.QVBoxLayout(self)
        splitter = QtWidgets.QSplitter()
        layout.addWidget(splitter)
        self._build_palette(splitter)
        self._build_canvas(splitter)
        self._build_inspector(splitter)
        splitter.setSizes([238, 795, 417])
        self.scene.selectionChanged.connect(self._show_selection)
        translator.language_changed.connect(self.set_language)
        self.set_language(self.language)
        self._busy_changed(False)

    def _text(self, *labels):
        return translate_labels(*labels, lang=self.language)

    def _button(self, layout, labels, callback, *, editing=False):
        button = QtWidgets.QPushButton()
        button.setAutoDefault(False)
        button.clicked.connect(callback)
        layout.addWidget(button)
        self._captions.append((button.setText, labels))
        if editing:
            self._editing_controls.append(button)
        return button

    def _build_palette(self, splitter):
        palette = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(palette)
        self.search = QtWidgets.QLineEdit()
        self.search.setClearButtonEnabled(True)
        self._captions.extend([
            (self.search.setPlaceholderText, ("Search operations…", "Buscar operaciones…", "Buscar operações…")),
            (self.search.setAccessibleName, ("Search operations", "Buscar operaciones", "Buscar operações")),
        ])
        layout.addWidget(self.search)
        self.palette = QtWidgets.QTreeWidget()
        self.palette.setHeaderHidden(True)
        self._captions.append((self.palette.setAccessibleName, ("Operations", "Operaciones", "Operações")))
        layout.addWidget(self.palette, 1)
        for info in sorted(list_operations(), key=lambda entry: (entry["domain"], entry["id"])):
            domain = info["domain"]
            if domain not in self._domains:
                self._domains[domain] = QtWidgets.QTreeWidgetItem(self.palette, [domain])
            item = QtWidgets.QTreeWidgetItem(self._domains[domain], [info["id"]])
            item.setToolTip(0, info["id"])
        self.palette.itemActivated.connect(lambda *_: self._add_palette_selection())
        self.search.textChanged.connect(self._filter_palette)
        self._button(layout, ("Add operation", "Añadir operación", "Adicionar operação"),
                     self._add_palette_selection, editing=True)
        self._button(layout, ("+ External array ($array)", "+ Arreglo externo ($array)", "+ Array externo ($array)"),
                     self._add_array, editing=True)
        self.samples = QtWidgets.QComboBox()
        for filename, _ in _SAMPLES:
            path = repository_file(f"sample_data/workflows/{filename}")
            self.samples.addItem("", path)
            if path is None:
                self.samples.model().item(self.samples.count() - 1).setEnabled(False)
        available = next((index for index in range(self.samples.count()) if self.samples.itemData(index)), 0)
        self.samples.setCurrentIndex(available)
        layout.addWidget(self.samples)
        self._editing_controls.append(self.samples)
        self.sample_button = self._button(layout, ("Load sample", "Cargar ejemplo", "Carregar exemplo"),
                                          self._load_sample, editing=True)
        self.samples.currentIndexChanged.connect(self._update_actions)
        splitter.addWidget(palette)

    def _build_canvas(self, splitter):
        center = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(center)
        tools = QtWidgets.QGridLayout()
        layout.addLayout(tools)
        self.scene = QtWidgets.QGraphicsScene(self)
        self.view = _WorkflowView(self)
        self._captions.append((self.view.setAccessibleName, ("Workflow canvas", "Lienzo del flujo", "Área do fluxo")))
        for index, (labels, fn, editing) in enumerate((
            (("Auto-arrange", "Ordenar automáticamente", "Organizar automaticamente"), self.auto_arrange, True),
            (("Remove selected", "Quitar selección", "Remover seleção"), self.remove_selected, True),
            (("Clear", "Limpiar", "Limpar"), self.clear, True),
            (("Zoom in", "Acercar", "Ampliar"), lambda: self.view.zoom(1.25), False),
            (("Zoom out", "Alejar", "Reduzir"), lambda: self.view.zoom(0.8), False),
            (("Fit graph", "Ajustar grafo", "Ajustar grafo"), lambda: self.view.fit(), False),
        )):
            cell = QtWidgets.QHBoxLayout()
            tools.addLayout(cell, index // 3, index % 3)
            self._button(cell, labels, fn, editing=editing)
        layout.addWidget(self.view, 1)
        splitter.addWidget(center)

    def _build_inspector(self, splitter):
        self.tabs = QtWidgets.QTabWidget()
        splitter.addWidget(self.tabs)
        node_tab = QtWidgets.QWidget()
        node_layout = QtWidgets.QVBoxLayout(node_tab)
        self.validation = QtWidgets.QLabel()
        self.validation.setWordWrap(True)
        self.validation.setTextFormat(QtCore.Qt.TextFormat.PlainText)
        self.validation.setTextInteractionFlags(QtCore.Qt.TextInteractionFlag.TextSelectableByMouse)
        node_layout.addWidget(self.validation)
        self.connect_button = self._button(
            node_layout, ("Connect port…", "Conectar puerto…", "Conectar porta…"),
            self._choose_connection, editing=True)
        self.node_scroll = QtWidgets.QScrollArea()
        self.node_scroll.setWidgetResizable(True)
        node_layout.addWidget(self.node_scroll, 1)
        self.tabs.addTab(node_tab, "")

        recipe_tab = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(recipe_tab)
        self.recipe_json = self._plain()
        layout.addWidget(self.recipe_json)
        self._button(layout, ("Load JSON…", "Cargar JSON…", "Carregar JSON…"), self.load_json, editing=True)
        self.save_button = self._button(layout, ("Save JSON…", "Guardar JSON…", "Salvar JSON…"), self.save_json)
        self.tabs.addTab(recipe_tab, "")

        result_tab = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(result_tab)
        for attr, labels, callback in (
            ("input_npz", ("Input NPZ…", "NPZ de entrada…", "NPZ de entrada…"), self._pick_npz),
            ("output_folder", ("Output folder…", "Carpeta de salida…", "Pasta de saída…"), self._pick_output),
        ):
            row = QtWidgets.QHBoxLayout()
            layout.addLayout(row)
            field = QtWidgets.QLineEdit()
            setattr(self, attr, field)
            self._captions.append((field.setAccessibleName, labels))
            self._editing_controls.append(field)
            row.addWidget(field, 1)
            self._button(row, labels, callback, editing=True)
        self._captions.append((self.input_npz.setPlaceholderText, ("Optional", "Opcional", "Opcional")))
        self.output_folder.textChanged.connect(self._update_actions)
        row = QtWidgets.QHBoxLayout()
        layout.addLayout(row)
        self.run_button = self._button(row, ("Run workflow", "Ejecutar flujo", "Executar fluxo"), self.run)
        self.cancel_button = self._button(row, ("Cancel", "Cancelar", "Cancelar"), self._cancel_run)
        self.run_status = QtWidgets.QLabel()
        self.run_status.setWordWrap(True)
        self.run_status.setTextFormat(QtCore.Qt.TextFormat.PlainText)
        self.run_status.setTextInteractionFlags(QtCore.Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(self.run_status)
        self.results = self._plain()
        layout.addWidget(self.results, 1)
        self.tabs.addTab(result_tab, "")
        for index, labels in enumerate((
            ("Node & Parameters", "Nodo y parámetros", "Nó e parâmetros"),
            ("Recipe JSON", "Receta JSON", "Receita JSON"),
            ("Execution & Results", "Ejecución y resultados", "Execução e resultados"),
        )):
            self._captions.append((lambda text, index=index: self.tabs.setTabText(index, text), labels))

    @staticmethod
    def _plain():
        widget = QtWidgets.QPlainTextEdit()
        widget.setReadOnly(True)
        return widget


    def set_language(self, language):
        self.language = language
        self.setWindowTitle(self._text("Core workflow graph…", "Grafo de procesos Core…", "Grafo de processos Core…"))
        for setter, labels in self._captions:
            setter(self._text(*labels))
        for index, (_, labels) in enumerate(_SAMPLES):
            text = self._text(*labels)
            if self.samples.itemData(index) is None:
                text += self._text(" (unavailable)", " (no disponible)", " (indisponível)")
            self.samples.setItemText(index, text)
        self.samples.setAccessibleName(self._text("Sample workflow", "Flujo de ejemplo", "Fluxo de exemplo"))
        for domain, item in self._domains.items():
            name = domain.replace("-", " ").capitalize()
            item.setText(0, self._text(name, *_DOMAINS.get(domain, (name, name))))
        self._filter_palette(self.search.text())
        for card in self.cards.values():
            card.relabel()
        self._validate()
        self._show_selection()
        self._show_run_notice()

    def _filter_palette(self, text):
        text = text.strip().casefold()
        for name, domain in self._domains.items():
            visible = False
            for index in range(domain.childCount()):
                child = domain.child(index)
                match = text in child.text(0).casefold() or text in domain.text(0).casefold() or text in name
                child.setHidden(not match)
                visible |= match
            domain.setHidden(not visible)
            if text and visible:
                domain.setExpanded(True)

    def _signature(self, operation):
        if operation not in self._ports:
            self._ports[operation] = operation_signature_ports(operation)
        return self._ports[operation]

    def _add_palette_selection(self):
        item = self.palette.currentItem()
        if item is not None and item.parent() and not self.task.busy:
            try:
                self.add_operation(item.text(0))
            except (ImportError, ValueError, TypeError, OSError) as error:
                self._report_error(error)

    def add_operation(self, operation, *, step_id=None, parameters=None):
        if self.task.busy:
            return
        signature = self._signature(operation)
        base = re.sub(r"[^a-z0-9_]", "_", operation.rsplit(".", 1)[-1].lower())[:42]
        if not base or not base[0].isalpha():
            base = f"step_{base}"
        node_id = step_id if step_id is not None else self._unique_id(base)
        self._check_id(node_id)
        values = _decode(_json(dict(parameters or {})))
        if not _is_literal(values):
            raise ValueError(self._text("Use a wire for references.", "Usa una conexión para las referencias.",
                                       "Use uma conexão para referências."))
        node = {"id": node_id, "kind": "step", "operation": operation,
                "literal_parameters": values, "known_outputs": signature["known_outputs"]}
        self._insert_node(node)
        return node_id

    def _add_array(self):
        name, accepted = QtWidgets.QInputDialog.getText(
            self, self._text("External array", "Arreglo externo", "Array externo"),
            self._text("Array name in the NPZ", "Nombre del arreglo en el NPZ", "Nome do array no NPZ"))
        if accepted:
            try:
                self.add_external_array(name)
            except ValueError as error:
                self._report_error(error)

    def add_external_array(self, name):
        if self.task.busy:
            return
        name = name.strip()
        if not name:
            raise ValueError(self._text("Enter an array name.", "Indica un nombre de arreglo.", "Informe um nome de array."))
        node_id = f"$array:{name}"
        if node_id in self.cards:
            self.scene.clearSelection()
            self.cards[node_id].setSelected(True)
        else:
            self._insert_node({"id": node_id, "kind": "input_array", "array_name": name})
        return node_id

    def _unique_id(self, base):
        if base not in self.cards:
            return base
        index = 2
        while f"{base}_{index}" in self.cards:
            index += 1
        return f"{base}_{index}"

    def _check_id(self, node_id):
        if not re.fullmatch(r"[a-z][a-z0-9_]{0,47}", node_id):
            raise ValueError(self._text(
                "Use a lowercase letter followed by up to 47 lowercase letters, digits or underscores.",
                "Usa una letra minúscula seguida de hasta 47 letras minúsculas, dígitos o guiones bajos.",
                "Use uma letra minúscula seguida de até 47 letras minúsculas, dígitos ou sublinhados."))
        if node_id in self.cards:
            raise ValueError(self._text("This ID is already in use.", "Este ID ya está en uso.", "Este ID já está em uso."))

    def _insert_node(self, node):
        x = max((item.x() + _WIDTH for item in self.cards.values()), default=-80) + 80
        node.update(x=x, y=0)
        self.nodes.append(node)
        self._changed(node["id"])
        self.view.ensureVisible(self.cards[node["id"]])

    def _input_names(self, node):
        if node["kind"] == "input_array":
            return []
        inputs = [port["name"] for port in self._signature(node["operation"])["inputs"]]
        names = (edge["target_param"] for edge in self.edges if edge["target"] == node["id"])
        return list(dict.fromkeys([*inputs, *node["literal_parameters"], *names]))

    def _output_names(self, node):
        if node["kind"] == "input_array":
            return ["$array"]
        used = [edge["output_path"][0] for edge in self.edges if edge["source"] == node["id"]]
        return list(dict.fromkeys([*node["known_outputs"], *used, None]))

    def _redraw(self, selected=None):
        self.view.cancel_wire()
        self.view.stop_layout()
        with QtCore.QSignalBlocker(self.scene):
            self.cards.clear()
            self.scene.clear()
            self.scene.setSceneRect(QtCore.QRectF())
            for node in self.nodes:
                card = _Card(self, node, self._input_names(node), self._output_names(node))
                self.cards[node["id"]] = card
                self.scene.addItem(card)
                card.setPos(node.get("x", 0), node.get("y", 0))
            for edge in self.edges:
                source = self.cards[edge["source"]]
                target = self.cards[edge["target"]]
                output = "$array" if edge["kind"] == "array" else edge["output_path"][0]
                start, end = source.outputs[output], target.inputs[edge["target_param"]]
                wire = _SignalWire(self.scene, _path_text(edge["param_path"]))
                wire.setToolTip(_path_text(edge["output_path"]) if edge["output_path"] else "$array")
                wire.route(start.scenePos(), end.scenePos())
                source.wires.append((wire, start, end))
                target.wires.append((wire, start, end))
                target.incoming_wires.append(wire)
            if selected in self.cards:
                self.cards[selected].setSelected(True)
        self._show_selection()

    def auto_arrange(self):
        levels = graph_levels([node["id"] for node in self.nodes], self.edges)
        heights = defaultdict(int)
        positions = {}
        bounds = QtCore.QRectF()
        for node in self.nodes:
            card = self.cards[node["id"]]
            level = levels[node["id"]]
            position = QtCore.QPointF(level * (_WIDTH + 100), heights[level])
            positions[card] = position
            bounds = bounds.united(card.boundingRect().translated(position))
            heights[level] += card.rect().height() + 32
        self.view.animate_layout(positions)
        self.view.fit(bounds)

    def _selected(self):
        return next((item.node for item in self.scene.selectedItems() if isinstance(item, _Card)), None)

    def remove_selected(self):
        if self.task.busy:
            return
        node = self._selected()
        if node is not None:
            node_id = node["id"]
            self.nodes.remove(node)
            self.edges = [edge for edge in self.edges if node_id not in (edge["source"], edge["target"])]
            self._drafts = {key: value for key, value in self._drafts.items() if key[0] != node_id}
            self._changed()

    def clear(self):
        if not self.task.busy:
            self.nodes.clear()
            self.edges.clear()
            self._drafts.clear()
            self._changed()

    def _renamed(self, node, field):
        value = field.text().strip()
        previous = node["id"]
        if value == previous or self.task.busy or previous not in self.cards:
            return
        try:
            self._check_id(value)
        except ValueError as error:
            field.setText(previous)
            self._report_error(error)
            return
        node["id"] = value
        self.cards[value] = self.cards.pop(previous)
        field.setText(value)
        for edge in self.edges:
            for endpoint in ("source", "target"):
                if edge[endpoint] == previous:
                    edge[endpoint] = value
        self._drafts = {(value if node_id == previous else node_id, param): draft
                        for (node_id, param), draft in self._drafts.items()}
        self._reset_run()
        self._validate()

    def _wire_ports(self, source, target):
        try:
            path = None if source.name is None else [source.name]
            if source.name is None:
                path, accepted = QtWidgets.QInputDialog.getText(
                    self, self.connect_button.text(), self._output_prompt())
                if not accepted:
                    return
            self.connect_ports(source.card.node["id"], target.card.node["id"], target.name,
                               path if source.card.node["kind"] == "step" else None)
        except ValueError as error:
            self._report_error(error)

    def _output_prompt(self):
        return self._text("Output path (key or JSON array)", "Ruta de salida (clave o arreglo JSON)",
                          "Caminho de saída (chave ou array JSON)")

    def _choose_connection(self):
        target = self._selected()
        if self.task.busy or target is None or target["kind"] != "step" or len(self.nodes) < 2:
            return
        dialog = QtWidgets.QDialog(self)
        dialog.setWindowTitle(self.connect_button.text())
        form = QtWidgets.QFormLayout(dialog)
        sources, outputs, inputs = (QtWidgets.QComboBox() for _ in range(3))
        for node in self.nodes:
            if node is not target:
                sources.addItem(node["id"], node["id"])
        outputs.setEditable(True)
        inputs.setEditable(self._signature(target["operation"])["accepts_kwargs"])
        inputs.addItems(self._input_names(target))
        form.addRow(self._text("Source node", "Nodo de origen", "Nó de origem"), sources)
        form.addRow(self._output_prompt(), outputs)
        form.addRow(self._text("Input parameter", "Parámetro de entrada", "Parâmetro de entrada"), inputs)
        error = QtWidgets.QLabel()
        error.setWordWrap(True)
        error.setTextFormat(QtCore.Qt.TextFormat.PlainText)
        form.addRow(error)

        def populate():
            source = self.cards[sources.currentData()].node
            outputs.clear()
            outputs.addItems([_path_text([key]) for key in self._output_names(source) if key is not None])
            outputs.setEnabled(source["kind"] == "step")

        def apply():
            try:
                self.connect_ports(sources.currentData(), target["id"], inputs.currentText().strip(),
                                   outputs.currentText())
            except ValueError as exc:
                error.setText(str(exc))
            else:
                dialog.accept()

        buttons = QtWidgets.QDialogButtonBox()
        confirm = buttons.addButton(self._text("Connect", "Conectar", "Conectar"), buttons.ButtonRole.AcceptRole)
        buttons.addButton(self._text("Cancel", "Cancelar", "Cancelar"), buttons.ButtonRole.RejectRole)
        confirm.clicked.connect(apply)
        buttons.rejected.connect(dialog.reject)
        form.addRow(buttons)
        sources.currentIndexChanged.connect(populate)
        populate()
        dialog.exec()
        dialog.deleteLater()

    def connect_ports(self, source, target, parameter, output_path=None):
        """Connect an output to a named input through the same path used by mouse wiring."""
        if self.task.busy:
            return
        if source not in self.cards or target not in self.cards or self.cards[target].node["kind"] != "step":
            raise ValueError(self._text("Choose a source and a target step.",
                                       "Elige un origen y un paso de destino.", "Escolha uma origem e uma etapa de destino."))
        target_node = self.cards[target].node
        if not parameter or (parameter not in self._input_names(target_node)
                             and not self._signature(target_node["operation"])["accepts_kwargs"]):
            raise ValueError(self._text("Choose an input parameter.", "Elige un parámetro de entrada.",
                                       "Escolha um parâmetro de entrada."))
        for edge in self.edges:
            if edge["target"] == target and edge["target_param"] == parameter:
                raise ValueError(self._text("Disconnect the existing input first.",
                                           "Primero desconecta la entrada existente.",
                                           "Desconecte primeiro a entrada existente."))
        if target in self._upstream_nodes(source):
            raise ValueError(self._text("This connection would create a cycle.",
                                       "Esta conexión crearía un ciclo.", "Esta conexão criaria um ciclo."))
        external = self.cards[source].node["kind"] == "input_array"
        path = [] if external else self._parse_path(output_path)
        self.edges.append({"kind": "array" if external else "result", "source": source, "target": target,
                           "target_param": parameter, "param_path": [parameter], "output_path": path})
        self._drafts.pop((target, parameter), None)
        self._changed(target)

    def _upstream_nodes(self, source):
        parents = defaultdict(list)
        for edge in self.edges:
            parents[edge["target"]].append(edge["source"])
        pending, seen = [source], set()
        while pending:
            node_id = pending.pop()
            if node_id not in seen:
                seen.add(node_id)
                pending.extend(parents[node_id])
        return seen

    def _parse_path(self, path):
        try:
            return _output_path(path if isinstance(path, str) else _json(path) if path is not None else "")
        except ValueError as error:
            raise ValueError(self._text("Enter an output key or a JSON array of keys and indices.",
                                       "Indica una clave de salida o un arreglo JSON de claves e índices.",
                                       "Informe uma chave de saída ou um array JSON de chaves e índices.")) from error


    def _show_selection(self):
        node = self._selected()
        panel = QtWidgets.QWidget()
        form = QtWidgets.QFormLayout(panel)
        old = self.node_scroll.takeWidget()
        if old is not None:
            old.deleteLater()
        self.node_scroll.setWidget(panel)
        if node is None:
            form.addRow(QtWidgets.QLabel(self._text("Select a node to inspect it.", "Selecciona un nodo para inspeccionarlo.",
                                                   "Selecione um nó para inspecioná-lo.")))
        elif node["kind"] == "input_array":
            array = QtWidgets.QLabel(node["array_name"])
            array.setTextFormat(QtCore.Qt.TextFormat.PlainText)
            form.addRow("$array", array)
        else:
            field = QtWidgets.QLineEdit(node["id"])
            field.setObjectName("workflowStepId")
            field.editingFinished.connect(lambda: self._renamed(node, field))
            form.addRow(self._text("Step ID", "ID del paso", "ID da etapa"), field)
            self._show_edges(form, node["id"])
            self._show_parameters(form, node)
        panel.setEnabled(not self.task.busy)
        self._update_actions()
        self._show_results()

    def _show_edges(self, form, node_id):
        for edge in self.edges:
            if edge["target"] != node_id:
                continue
            line = QtWidgets.QHBoxLayout()
            source = QtWidgets.QLabel(edge["source"])
            source.setTextFormat(QtCore.Qt.TextFormat.PlainText)
            line.addWidget(source)
            if edge["kind"] == "result":
                field = QtWidgets.QLineEdit(_path_text(edge["output_path"]))
                field.setAccessibleName(self._output_prompt())
                field.editingFinished.connect(lambda e=edge, f=field: self._edit_output_path(e, f))
                line.addWidget(field, 1)
            button = QtWidgets.QPushButton(self._text("Disconnect", "Desconectar", "Desconectar"))
            button.setAutoDefault(False)
            button.clicked.connect(lambda _checked=False, e=edge: self._disconnect(e))
            line.addWidget(button)
            form.addRow(_path_text(edge["param_path"]), line)

    def _edit_output_path(self, edge, field):
        if self.task.busy or edge not in self.edges:
            return
        try:
            path = self._parse_path(field.text())
        except ValueError as error:
            field.setText(_path_text(edge["output_path"]))
            self._report_error(error)
            return
        if path != edge["output_path"]:
            edge["output_path"] = path
            selected = self._selected()
            self._changed(selected["id"] if selected is not None else None)

    def _disconnect(self, edge):
        self.edges.remove(edge)
        self._changed(edge["target"])

    def _show_parameters(self, form, node):
        signatures = {param["name"]: param for param in self._signature(node["operation"])["inputs"]}
        wired = {edge["target_param"] for edge in self.edges if edge["target"] == node["id"]
                 and len(edge["param_path"]) == 1}
        values = node["literal_parameters"]
        for name in self._input_names(node):
            if name in wired:
                continue
            parameter = signatures.get(name, {})
            field = QtWidgets.QLineEdit()
            field.setMaxLength(1024**2)
            field.setAccessibleName(name)
            if parameter.get("required"):
                field.setPlaceholderText(self._text("Required · JSON", "Obligatorio · JSON", "Obrigatório · JSON"))
            elif parameter.get("has_default"):
                field.setPlaceholderText(self._text("Default", "Predeterminado", "Padrão") + " · " + _json(parameter["default"]))
            field.setToolTip(self._text("Enter JSON. Quote text values and connect references on the graph.",
                                        "Introduce JSON. Pon el texto entre comillas y conecta las referencias en el grafo.",
                                        "Digite JSON. Use aspas para texto e conecte as referências no grafo."))
            key = (node["id"], name)
            field.setText(self._drafts.get(key, _json(values[name]) if name in values else ""))
            field.textEdited.connect(lambda text, n=node, p=name: self._edit_parameter(n, p, text))
            form.addRow(name, field)

    def _edit_parameter(self, node, name, text):
        key = (node["id"], name)
        values = node["literal_parameters"]
        self._drafts.pop(key, None)
        try:
            if text.strip():
                value = _decode(text)
                if not _is_literal(value):
                    raise ValueError(text)
                values[name] = value
            else:
                values.pop(name, None)
        except (ValueError, RecursionError):
            self._drafts[key] = text
        self._reset_run()
        self._validate()

    def _validate(self):
        self.recipe = None
        if self._drafts:
            _, name = next(iter(self._drafts))
            message = self._text("Enter a JSON literal in {name}. Use a wire for references.",
                                 "Introduce un literal JSON en {name}. Usa una conexión para las referencias.",
                                 "Informe um literal JSON em {name}. Use uma conexão para referências.").format(name=name)
        elif not self.nodes:
            message = self._text("Add an operation to start.", "Añade una operación para empezar.",
                                 "Adicione uma operação para começar.")
        else:
            try:
                self.recipe = workflow_graph_to_recipe(self.nodes, self.edges)
            except (ValueError, TypeError, ImportError, RecursionError) as error:
                heading = self._text("Workflow incomplete or invalid", "Flujo incompleto o no válido",
                                     "Fluxo incompleto ou inválido")
                message = f"{heading}\n{error}"
            else:
                order = " → ".join(step["id"] for step in self.recipe["steps"])
                heading = self._text("Execution order", "Orden de ejecución", "Ordem de execução")
                message = f"{heading}\n{order}"
        self.validation.setText("\n".join(filter(None, (self._action_error, message))))
        self.recipe_json.setPlainText(_json(self.recipe, indent=2) if self.recipe is not None else "")
        self._update_actions()

    def _report_error(self, error):
        self._action_error = str(error)
        self._validate()

    def _changed(self, selected=None):
        self._reset_run()
        self._redraw(selected)
        self._validate()

    def _reset_run(self):
        self._action_error = ""
        self._run_notice = None
        self.node_status.clear()
        self.inspection.clear()
        self._show_run_notice()
        self._refresh_run_display()

    def load_recipe(self, recipe):
        if self.task.busy:
            return
        graph = recipe_to_workflow_graph(recipe)
        for node in graph["nodes"]:
            if node["kind"] == "step":
                self._signature(node["operation"])
        self.nodes, self.edges = graph["nodes"], graph["edges"]
        self._drafts.clear()
        self._changed(graph["order"][0])
        self.auto_arrange()

    def _load_recipe_file(self, path):
        try:
            with Path(path).open("rb") as stream:
                raw = stream.read(1024**2 + 1)
            if len(raw) > 1024**2:
                raise ValueError(self._text("Recipe exceeds 1 MiB.", "La receta supera 1 MiB.", "A receita excede 1 MiB."))
            self.load_recipe(_decode(raw))
        except (OSError, ValueError, TypeError, ImportError, RecursionError) as error:
            self._report_error(error)
            self.tabs.setCurrentIndex(0)

    def _load_sample(self):
        path = self.samples.currentData()
        if path is not None:
            self._load_recipe_file(path)

    def load_json(self):
        path, _ = QtWidgets.QFileDialog.getOpenFileName(
            self, self._text("Load JSON…", "Cargar JSON…", "Carregar JSON…"), filter="JSON (*.json)")
        if path:
            self._load_recipe_file(path)

    def save_json(self):
        if self.recipe is None:
            return
        path, _ = QtWidgets.QFileDialog.getSaveFileName(
            self, self._text("Save JSON…", "Guardar JSON…", "Salvar JSON…"), filter="JSON (*.json)")
        if path:
            try:
                Path(path).write_text(_json(self.recipe, indent=2) + "\n", encoding="utf-8")
            except OSError as error:
                self._report_error(error)
                self.tabs.setCurrentIndex(0)

    def _pick_npz(self):
        path, _ = QtWidgets.QFileDialog.getOpenFileName(
            self, self.input_npz.accessibleName(), filter="NPZ (*.npz)")
        if path:
            self.input_npz.setText(path)

    def _pick_output(self):
        path = QtWidgets.QFileDialog.getExistingDirectory(self, self.output_folder.accessibleName())
        if path:
            self.output_folder.setText(path)

    def run(self):
        if not self.run_button.isEnabled():
            return
        recipe = _json(self.recipe)
        root = self.output_folder.text().strip()
        input_npz = self.input_npz.text().strip() or None
        self._reset_run()
        self._running_step = None
        self._run_notice = "running", "", ""
        self._show_run_notice()
        self.tabs.setCurrentIndex(2)

        def work(cancel, progress):
            folder, error = None, ""
            try:
                folder = run_core_workflow(recipe, root, input_npz=input_npz,
                                           cancel=cancel, progress=progress)["folder"]
            except Exception as exc:
                error = str(exc)
                # The runner reports the exact retained path, including for cancellation.
                _, marker, retained = error.rpartition("; unpublished workflow retained at ")
                if marker:
                    candidate = Path(retained).resolve()
                    if (candidate.parent == Path(root).resolve() and candidate.is_dir()
                            and re.fullmatch(r"workflow_[0-9a-f]{32}\.partial", candidate.name)):
                        folder = candidate
            inspection = {}
            if folder is not None:
                try:
                    inspection = inspect_workflow_run(folder)
                except (OSError, ValueError, KeyError, TypeError) as exc:
                    error = "\n".join(filter(None, (error, str(exc))))
            return inspection, error, str(folder or ""), cancel()

        self.task.start(work)

    def _progress(self, message):
        if self.task.cancel_event.is_set():
            return
        prefix, _, rest = message.partition(" ")
        step_id, _, _ = rest.partition(" ")
        if prefix == "Executing" and step_id in self.cards:
            if self._running_step is not None:
                self.node_status[self._running_step] = "completed"
            self._running_step = step_id
            self.node_status[step_id] = "running"
            self._run_notice = "running", step_id, ""
            self._show_run_notice()
            self._refresh_run_display()

    def _run_finished(self, result):
        self._pulse_timer.stop()
        self.inspection, error, folder, cancelled = result
        for step_id, summary in self.inspection.get("steps", {}).items():
            if summary["status"] in ("completed", "failed"):
                self.node_status[step_id] = summary["status"]
        state = "cancelled" if error and cancelled else "failed" if error else "completed"
        for step_id, status in self.node_status.items():
            if status == "running":
                self.node_status[step_id] = state
        self._running_step = None
        self._run_notice = state, error, folder
        self._show_run_notice()
        self._refresh_run_display()

    def _task_failed(self, error):
        self._run_finished(({}, error, "", self.task.cancel_event.is_set()))

    def _busy_changed(self, busy):
        if busy:
            self.view.cancel_wire()
            self.view.stop_layout(finish=True)
        for control in self._editing_controls:
            control.setEnabled(not busy)
        self.cancel_button.setEnabled(busy)
        for card in self.cards.values():
            card.setFlag(card.GraphicsItemFlag.ItemIsMovable, not busy)
        self.node_scroll.widget().setEnabled(not busy)
        self._update_actions()

    def _update_actions(self, *_):
        selected = self._selected()
        self.connect_button.setEnabled(not self.task.busy and selected is not None
                                       and selected["kind"] == "step" and len(self.nodes) > 1)
        self.sample_button.setEnabled(not self.task.busy and self.samples.currentData() is not None)
        self.run_button.setEnabled(not self.task.busy and self.recipe is not None
                                   and bool(self.output_folder.text().strip()))
        self.save_button.setEnabled(self.recipe is not None)

    def _show_run_notice(self):
        if self._run_notice is None:
            self.run_status.clear()
            return
        state, detail, folder = self._run_notice
        self.run_status.setText("\n".join(filter(None, (self._text(*_STATES[state][:3]), detail, folder))))

    def _refresh_run_display(self):
        self._sync_pulse()
        for card in self.cards.values():
            card.relabel()
        self._show_results()

    def _paint_pulses(self, nodes, phase):
        for node_id in nodes:
            card = self.cards[node_id]
            card.update()
            for wire in card.incoming_wires:
                wire.set_pulse(phase)

    def step_pulse(self):
        now = perf_counter()
        dt = min(0.1, now - self._pulse_last_t)
        self._pulse_last_t = now
        self._pulse_phase = (self._pulse_phase + dt * 0.85) % 1.0
        self._paint_pulses(self._pulse_cards, self._pulse_phase)

    def _sync_pulse(self):
        running = set()
        if self.isVisible() and not self.task.cancel_event.is_set():
            running = {key for key, status in self.node_status.items() if status == "running" and key in self.cards}
        previous, self._pulse_cards = self._pulse_cards, running
        self._paint_pulses(previous - running, None)
        self._paint_pulses(running - previous, self._pulse_phase)
        if running and self.view._should_animate(self):
            if not self._pulse_timer.isActive():
                self._pulse_last_t = perf_counter()
                self._pulse_timer.start(_refresh_interval_ms(self.view))
        else:
            self._pulse_timer.stop()

    def _stop_pulse(self):
        self._pulse_timer.stop()
        previous, self._pulse_cards = self._pulse_cards, set()
        self._paint_pulses(previous, None)

    def _cancel_run(self):
        self.task.cancel()
        self._stop_pulse()

    def showEvent(self, event):
        super().showEvent(event)
        self._sync_pulse()

    def _stop_visuals(self):
        self._stop_pulse()
        self.view.cancel_wire()
        self.view.stop_animations()

    def hideEvent(self, event):
        self._stop_visuals()
        super().hideEvent(event)

    def reject(self):
        if self.task.busy:
            self._cancel_run()
        else:
            super().reject()

    def closeEvent(self, event):
        self._stop_visuals()
        super().closeEvent(event)

    def _show_results(self):
        node = self._selected()
        summary = self.inspection.get("steps", {}).get(node["id"]) if node is not None else None
        if summary is None:
            self.results.setPlainText(self._text("Select a step with saved results.",
                                                 "Selecciona un paso con resultados guardados.",
                                                 "Selecione uma etapa com resultados salvos."))
            return
        sections = [summary["id"]]
        for key, labels in (
            ("arrays", ("Arrays", "Arreglos", "Arrays")),
            ("scalars", ("Scalars", "Escalares", "Escalares")),
            ("provenance", ("Provenance", "Procedencia", "Proveniência")),
        ):
            sections.append(f"{self._text(*labels)}\n{_json(summary[key], indent=2)}")
        self.results.setPlainText("\n\n".join(sections))
