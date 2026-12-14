"""Interactive, read-only survey and channel provenance graph."""

from collections import defaultdict, deque
import json
import math
from pathlib import Path
from time import perf_counter

from PySide6 import QtCore, QtGui, QtWidgets

from terraworkbench_core.provenance import filter_workspace_lineage_graph
from ..engine.i18n import translate_labels, translator


_KINDS = {
    "database": ("Database", "Base de datos", "Banco de dados", "#cbd5e1"),
    "channel": ("Channel", "Canal", "Canal", "#b9e4dc"),
    "job": ("Processing", "Procesamiento", "Processamento", "#d5dafe"),
    "grid": ("Grid", "Grilla", "Grade", "#b9dafa"),
    "filter": ("Filter", "Filtro", "Filtro", "#f6dfad"),
    "hillshade": ("Hillshade", "Sombreado", "Sombreamento", "#e4d5ed"),
    "inversion": ("Inversion", "Inversión", "Inversão", "#f7cdd1"),
}
_INK = QtGui.QColor("#183248")
_WIRE = QtGui.QColor("#678298")


def graph_levels(nodes, edges):
    """Return the longest dependency distance from a root for each node."""
    incoming = dict.fromkeys(nodes, 0)
    outgoing = defaultdict(list)
    for edge in edges:
        source, target = edge["source"], edge["target"]
        outgoing[source].append(target)
        incoming[target] += 1
    pending = deque(key for key, degree in incoming.items() if degree == 0)
    levels = dict.fromkeys(nodes, 0)
    while pending:
        source = pending.popleft()
        for target in outgoing[source]:
            levels[target] = max(levels[target], levels[source] + 1)
            incoming[target] -= 1
            if not incoming[target]:
                pending.append(target)
    return levels


def _refresh_interval_ms(widget, override_hz=None) -> int:
    """Return the timer interval for the widget's current screen."""
    if override_hz is None:
        screen = widget.screen() if hasattr(widget, "screen") else None
        if screen is None:
            screen = QtGui.QGuiApplication.primaryScreen()
        override_hz = getattr(screen, "refreshRate", lambda: 60.0)()
    hz = max(30.0, min(240.0, float(override_hz or 60.0)))
    return max(4, int(round(1000.0 / hz)))


class _Transition(QtCore.QTimer):
    """Drive an OutCubic transition with elapsed time on the current screen."""

    finished = QtCore.Signal()

    def __init__(self, view, duration_ms, update):
        super().__init__(view)
        self._duration_s = duration_ms / 1000
        self._update = update
        self.setTimerType(QtCore.Qt.TimerType.PreciseTimer)
        self.timeout.connect(self._advance)
        view.destroyed.connect(self.stop)

    def begin(self):
        self._start_t = perf_counter()
        self.start(_refresh_interval_ms(self.parent()))

    def _advance(self):
        u = min(1.0, (perf_counter() - self._start_t) / self._duration_s)
        self._update(1.0 - (1.0 - u) ** 3)
        if u >= 1.0:
            self.stop()
            self.finished.emit()


class GraphView(QtWidgets.QGraphicsView):
    MIN_SCALE = 0.25
    MAX_SCALE = 3.0

    def __init__(self, scene, parent=None):
        super().__init__(scene, parent)
        self.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        self.setRenderHint(QtGui.QPainter.RenderHint.TextAntialiasing)
        self.setCacheMode(self.CacheModeFlag.CacheBackground)
        self.setDragMode(self.DragMode.ScrollHandDrag)
        self.setTransformationAnchor(self.ViewportAnchor.AnchorUnderMouse)
        self._animations_enabled = True
        self._layout_moves = {}
        self._layout_animation = _Transition(self, 200, self._apply_layout_progress)
        self._layout_animation.finished.connect(self._layout_moves.clear)
        self._camera_animation = _Transition(self, 180, self._apply_camera_progress)

    def _should_animate(self, widget) -> bool:
        return bool(self._animations_enabled and widget.isVisible()
                    and QtGui.QGuiApplication.platformName() != "offscreen")

    def hideEvent(self, event):
        self.stop_animations()
        super().hideEvent(event)

    def closeEvent(self, event):
        self.stop_animations()
        super().closeEvent(event)

    def drawBackground(self, painter, rect):
        painter.fillRect(rect, self.palette().base())
        scale = painter.worldTransform().m11()
        spacing = 24.0
        # Keep the grid aligned to the origin and bound the number of points.
        viewport = self.viewport().size()
        minimum = max(16, viewport.width() / 128, viewport.height() / 128) / scale
        while spacing < minimum:
            spacing *= 2
        dots = QtGui.QPolygonF([
            QtCore.QPointF(col * spacing, row * spacing)
            for row in range(math.ceil(rect.top() / spacing), math.floor(rect.bottom() / spacing) + 1)
            for col in range(math.ceil(rect.left() / spacing), math.floor(rect.right() / spacing) + 1)
        ])
        color = self.palette().text().color()
        color.setAlpha(48)
        pen = QtGui.QPen(color, 1.8 / scale)
        pen.setCapStyle(QtCore.Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        painter.drawPoints(dots)

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QtCore.QEvent.Type.PaletteChange:
            self.resetCachedContent()

    def animate_layout(self, positions):
        self.stop_layout()
        self._layout_moves.update({item: (item.pos(), end) for item, end in positions.items() if item.pos() != end})
        if self._layout_moves and self._should_animate(self):
            self._layout_animation.begin()
        else:
            self._apply_layout_progress(1.0)
            self._layout_moves.clear()

    def _apply_layout_progress(self, progress):
        for item, (start, end) in self._layout_moves.items():
            item.setPos(start + (end - start) * progress)

    def stop_layout(self, *, finish=False):
        self._layout_animation.stop()
        if finish:
            self._apply_layout_progress(1.0)
        self._layout_moves.clear()

    def stop_animations(self):
        self.stop_layout(finish=True)
        self._camera_animation.stop()

    def move_camera(self, scale, center, cursor=None):
        self._camera_animation.stop()
        self._start_scale = self.transform().m11()
        self._target_scale = min(self.MAX_SCALE, max(self.MIN_SCALE, scale))
        self._start_center = self.mapToScene(self.viewport().rect().center())
        self._target_center = center
        self._camera_anchor = (cursor, self.mapToScene(cursor)) if cursor is not None else None
        if self._should_animate(self) and (
            self._start_scale != self._target_scale or self._start_center != center
        ):
            self._camera_animation.begin()
        else:
            self._apply_camera_progress(1.0)

    def _apply_camera_progress(self, progress):
        scale = self._start_scale + (self._target_scale - self._start_scale) * progress
        self.setTransformationAnchor(self.ViewportAnchor.NoAnchor)
        self.setTransform(QtGui.QTransform.fromScale(scale, scale))
        if self._camera_anchor is None:
            self.centerOn(self._start_center + (self._target_center - self._start_center) * progress)
        else:
            cursor, scene_point = self._camera_anchor
            offset = self.mapFromScene(scene_point) - cursor
            horizontal, vertical = self.horizontalScrollBar(), self.verticalScrollBar()
            horizontal.setValue(horizontal.value() + offset.x())
            vertical.setValue(vertical.value() + offset.y())
        self.setTransformationAnchor(self.ViewportAnchor.AnchorUnderMouse)

    def zoom(self, factor, cursor=None):
        scale = (self._target_scale if self._camera_animation.isActive()
                 else self.transform().m11())
        self.move_camera(scale * factor, self.mapToScene(self.viewport().rect().center()), cursor)

    def wheelEvent(self, event):
        delta = event.pixelDelta().y() or event.angleDelta().y()
        if delta:
            self.zoom(1.25 ** (delta / 120), event.position().toPoint())
            event.accept()
        else:
            super().wheelEvent(event)

    def mousePressEvent(self, event):
        self._camera_animation.stop()
        super().mousePressEvent(event)

    def fit(self, bounds=None):
        if bounds is None:
            bounds = self.scene().itemsBoundingRect()
        if not bounds.isEmpty():
            bounds = bounds.adjusted(-20, -20, 20, 20)
            viewport = self.viewport().size()
            scale = min(viewport.width() / bounds.width(), viewport.height() / bounds.height())
            self.move_camera(scale, bounds.center())


class GraphCard(QtWidgets.QGraphicsRectItem):
    def boundingRect(self):
        return self.rect().adjusted(-8, -8, 8, 8)

    def paint(self, painter, option, widget=None):
        rect = self.rect()
        painter.setPen(QtCore.Qt.PenStyle.NoPen)
        for offset, alpha in ((5, 15), (2, 23)):
            painter.setBrush(QtGui.QColor(24, 50, 72, alpha))
            painter.drawRoundedRect(rect.translated(0, offset), 9, 9)
        painter.setBrush(self.brush())
        painter.setPen(self.pen())
        painter.drawRoundedRect(rect, 9, 9)
        if self.isSelected():
            painter.setBrush(QtCore.Qt.BrushStyle.NoBrush)
            painter.setPen(QtGui.QPen(QtGui.QColor("#336cad"), 1.5, QtCore.Qt.PenStyle.DashLine))
            painter.drawRoundedRect(rect.adjusted(3, 3, -3, -3), 7, 7)


class GraphWire(QtWidgets.QGraphicsPathItem):
    """A cubic connection with a forward-facing arrow and optional caption."""

    def __init__(self, scene, caption=""):
        super().__init__()
        self.setPen(QtGui.QPen(_WIRE, 1.6))
        self.setZValue(-1)
        self.setAcceptedMouseButtons(QtCore.Qt.MouseButton.NoButton)
        self.arrow = QtWidgets.QGraphicsPolygonItem(self)
        self.arrow.setBrush(QtGui.QBrush(_WIRE))
        self.arrow.setPen(QtGui.QPen(QtCore.Qt.PenStyle.NoPen))
        self.arrow.setAcceptedMouseButtons(QtCore.Qt.MouseButton.NoButton)
        self.label = QtWidgets.QGraphicsSimpleTextItem(caption, self)
        self.label.setBrush(QtGui.QBrush(scene.palette().text().color()))
        self.label.setAcceptedMouseButtons(QtCore.Qt.MouseButton.NoButton)
        scene.addItem(self)

    def route(self, start, end):
        bend = max(42, abs(end.x() - start.x()) / 2)
        offset = QtCore.QPointF(bend, 0)
        path = QtGui.QPainterPath(start)
        path.cubicTo(start + offset, end - offset, end)
        self.setPath(path)
        self.arrow.setPolygon(QtGui.QPolygonF([
            end, end + QtCore.QPointF(-9, -4), end + QtCore.QPointF(-9, 4),
        ]))
        midpoint = path.pointAtPercent(0.5)
        self.label.setPos(midpoint - QtCore.QPointF(self.label.boundingRect().width() / 2, 20))


class _LineageCard(GraphCard):
    def __init__(self):
        super().__init__(0, 0, 205, 62)
        self.wires = []
        self.setFlags(self.GraphicsItemFlag.ItemIsSelectable | self.GraphicsItemFlag.ItemSendsGeometryChanges)

    def itemChange(self, change, value):
        if change == self.GraphicsItemChange.ItemPositionHasChanged:
            for connection in self.wires:
                self.route_wire(*connection)
        return super().itemChange(change, value)

    @staticmethod
    def route_wire(wire, source, target):
        wire.route(source.mapToScene(source.rect().width(), source.rect().height() / 2),
                   target.mapToScene(0, target.rect().height() / 2))


class WorkspaceLineageDialog(QtWidgets.QDialog):
    """Explore a recorded graph by selecting channel versions and processing steps."""

    def __init__(self, graph: dict, workspace_folder: str | Path | None = None, *,
                 initial_channel: str | None = None, parent=None):
        super().__init__(parent)
        self.graph = graph
        self.nodes = {node["id"]: node for node in graph["nodes"]}
        self.folder = Path(workspace_folder).resolve() if workspace_folder is not None else None
        self.language = getattr(parent, "language", translator.language)
        self.resize(1120, 620)
        layout = QtWidgets.QVBoxLayout(self)
        controls = QtWidgets.QHBoxLayout()
        layout.addLayout(controls)
        self.channels = QtWidgets.QComboBox()
        self.channel_label = QtWidgets.QLabel()
        self.channel_label.setBuddy(self.channels)
        controls.addWidget(self.channel_label)
        controls.addWidget(self.channels, 1)
        self.channels.addItem("", None)
        for channel in sorted({node["channel"] for node in self.nodes.values()
                               if node["kind"] == "channel" and node.get("channel")},
                              key=lambda name: (name.casefold(), name)):
            self.channels.addItem(channel, channel)
        self.channels.setCurrentIndex(max(0, self.channels.findData(initial_channel)))

        self.scene = QtWidgets.QGraphicsScene(self)
        self.view = GraphView(self.scene)
        self.buttons = []
        for labels, callback in (
            (("Zoom in", "Acercar", "Ampliar"), lambda: self.view.zoom(1.25)),
            (("Zoom out", "Alejar", "Reduzir"), lambda: self.view.zoom(0.8)),
            (("Fit graph", "Ajustar grafo", "Ajustar grafo"), lambda: self.view.fit()),
        ):
            button = QtWidgets.QPushButton()
            button.clicked.connect(callback)
            controls.addWidget(button)
            self.buttons.append((button, labels))

        splitter = QtWidgets.QSplitter()
        layout.addWidget(splitter, 1)
        splitter.addWidget(self.view)
        self.tabs = QtWidgets.QTabWidget()
        splitter.addWidget(self.tabs)
        splitter.setSizes([720, 400])
        self.details, self.log = QtWidgets.QPlainTextEdit(), QtWidgets.QPlainTextEdit()
        for widget in (self.details, self.log):
            widget.setReadOnly(True)
            self.tabs.addTab(widget, "")
        close = QtWidgets.QPushButton()
        close.clicked.connect(self.accept)
        self.buttons.append((close, ("Close", "Cerrar", "Fechar")))
        layout.addWidget(close)
        self.cards = {}
        self.channels.currentIndexChanged.connect(self.draw)
        self.scene.selectionChanged.connect(self.show_selection)
        translator.language_changed.connect(self.set_language)
        self.set_language(self.language)
        self.draw()

    def _text(self, *labels):
        return translate_labels(*labels, lang=self.language)

    def set_language(self, language):
        self.language = language
        self.setWindowTitle(self._text("Workflow graph…", "Grafo de flujo…", "Grafo de fluxo…"))
        self.view.setAccessibleName(self.windowTitle())
        self.channel_label.setText(self._text("Channel", "Canal", "Canal"))
        self.channels.setAccessibleName(self.channel_label.text())
        self.channels.setItemText(0, self._text("All channels", "Todos los canales", "Todos os canais"))
        self.tabs.setTabText(0, self._text("Details", "Detalles", "Detalhes"))
        self.tabs.setTabText(1, self._text("Log", "Registro", "Registro"))
        for button, labels in self.buttons:
            button.setText(self._text(*labels))
        for key, (_, label) in self.cards.items():
            label.setText(self._kind_caption(self.nodes[key]))
        self.show_selection()

    def _kind_caption(self, node):
        kind = node["kind"]
        labels = _KINDS.get(kind)
        caption = self._text(*labels[:3]) if labels else kind
        version = node.get("metadata", {}).get("number")
        if kind == "channel" and version is not None:
            caption += f" · v{version}"
        return caption

    def draw(self):
        channel = self.channels.currentData()
        graph = filter_workspace_lineage_graph(self.graph, channel)
        self.view.stop_layout()
        previous = {key: box.pos() for key, (box, _) in self.cards.items()}
        self.cards.clear()
        self.scene.clear()
        levels = graph_levels([node["id"] for node in graph["nodes"]], graph["edges"])
        rows = defaultdict(int)
        positions = {}
        bounds = QtCore.QRectF()
        selected = graph["root"]
        for node in graph["nodes"]:
            key, kind = node["id"], node["kind"]
            level = levels[key]
            box = _LineageCard()
            box.setPen(QtGui.QPen(_INK))
            box.setBrush(QtGui.QBrush(QtGui.QColor(_KINDS.get(kind, _KINDS["job"])[3])))
            self.scene.addItem(box)
            positions[box] = QtCore.QPointF(level * 268, rows[level] * 88)
            box.setPos(previous.get(key, positions[box]))
            bounds = bounds.united(box.boundingRect().translated(positions[box]))
            rows[level] += 1
            box.setZValue(1)
            box.setData(0, key)
            box.setToolTip(node["title"])
            captions = []
            for caption, y in ((self._kind_caption(node), 7), (node["title"], 33)):
                label = QtWidgets.QGraphicsSimpleTextItem(box)
                label.setText(self.fontMetrics().elidedText(caption, QtCore.Qt.TextElideMode.ElideRight, 185))
                label.setBrush(QtGui.QBrush(_INK))
                label.setPos(10, y)
                label.setAcceptedMouseButtons(QtCore.Qt.MouseButton.NoButton)
                captions.append(label)
            self.cards[key] = box, captions[0]
            if kind == "channel" and channel is not None and node["channel"] == channel:
                selected = key

        for edge in graph["edges"]:
            source, _ = self.cards[edge["source"]]
            target, _ = self.cards[edge["target"]]
            wire = GraphWire(self.scene)
            connection = (wire, source, target)
            source.wires.append(connection)
            target.wires.append(connection)
            _LineageCard.route_wire(*connection)
        if selected in self.cards:
            self.cards[selected][0].setSelected(True)
        self.view.animate_layout(positions)
        bounds = bounds.united(self.scene.itemsBoundingRect())
        self.scene.setSceneRect(bounds.adjusted(-20, -20, 20, 20))
        if selected in self.cards:
            box = self.cards[selected][0]
            self.view.move_camera(1.0, positions[box] + box.rect().center())
        self.show_selection()

    def hideEvent(self, event):
        self.view.stop_animations()
        super().hideEvent(event)

    def closeEvent(self, event):
        self.view.stop_animations()
        super().closeEvent(event)

    def show_selection(self):
        selected = self.scene.selectedItems()
        if not selected:
            self.details.clear()
            self.log.clear()
            return
        node = self.nodes[selected[0].data(0)]
        details = [node["title"]]
        for key, labels in (
            ("channel", ("Channel", "Canal", "Canal")),
            ("timestamp", ("Time (UTC)", "Fecha y hora (UTC)", "Data e hora (UTC)")),
            ("parameters", ("Parameters", "Parámetros", "Parâmetros")),
            ("metadata", ("Metadata and units", "Metadatos y unidades", "Metadados e unidades")),
            ("outputs", ("Outputs", "Salidas", "Saídas")),
            ("warnings", ("Warnings", "Advertencias", "Avisos")),
        ):
            value = node.get(key)
            if value:
                display = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, indent=2)
                details.append(f"{self._text(*labels)}\n{display}")
        self.details.setPlainText("\n\n".join(details))
        reference = node.get("log")
        content = self._read_log(reference, node.get("outputs", []))
        self.log.setPlainText(content if content is not None else reference or
                              self._text("No log recorded.", "Sin registro.", "Sem registro."))

    def _read_log(self, reference, outputs):
        if self.folder is None or not isinstance(reference, str) or not reference:
            return None
        folders = [self.folder]
        for output in outputs:
            name = output.get("name") if isinstance(output, dict) else output
            if isinstance(name, str):
                try:
                    path = (self.folder / name).resolve()
                    if path.is_relative_to(self.folder):
                        folder = path if path.is_dir() else path.parent
                        folders.extend(p for p in (folder, *folder.parents) if p.is_relative_to(self.folder))
                except (OSError, ValueError, RuntimeError):
                    continue
        for folder in dict.fromkeys(folders):
            try:
                path = (folder / reference).resolve()
                if path.is_relative_to(self.folder) and path.is_file():
                    return path.read_text(encoding="utf-8", errors="replace")
            except (OSError, ValueError, RuntimeError):
                continue
        return None
