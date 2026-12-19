"""Interactive database and channel lineage for the QGIS workspace."""

from collections import defaultdict, deque
import json

from qgis.PyQt.QtCore import QPointF, QRectF, Qt
from qgis.PyQt.QtGui import QBrush, QColor, QPen
from qgis.PyQt.QtWidgets import (
    QComboBox, QDialog, QGraphicsItem, QGraphicsPathItem, QGraphicsScene, QGraphicsSimpleTextItem,
    QGraphicsView, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton, QSplitter, QTabWidget,
    QVBoxLayout,
)

from ..qgis_plugin.processing_history import locate_log
from ..qgis_plugin.qgis_compat import qt_enum
from ..terraworkbench_core.lineage_diagram import lineage_graph_to_svg
from ..terraworkbench_core.provenance import filter_workspace_lineage_graph
from .core_graph_exports import save_diagram
from .core_workflow_graph_dialog import _GraphCard, _GraphView, _curve
from .i18n import language, text


class _LineageCard(_GraphCard):
    def __init__(self, key, title, kind, font_metrics):
        super().__init__(0, 0, 212, 62)
        self.wires = []
        self.setData(0, key)
        self.setZValue(1)
        self.setToolTip(title)
        self.setPen(QPen(QColor("#426582")))
        self.setBrush(QBrush(QColor("#edf4fa")))
        for flag in ("ItemIsSelectable", "ItemSendsGeometryChanges"):
            self.setFlag(qt_enum(QGraphicsItem, "GraphicsItemFlag", flag))
        for caption, offset in ((kind, 6), (title, 31)):
            label = QGraphicsSimpleTextItem(
                font_metrics.elidedText(
                    caption, qt_enum(Qt, "TextElideMode", "ElideRight"), 194,
                ),
                self,
            )
            label.setPos(9, offset)
            label.setBrush(QBrush(QColor("#173550")))
            label.setAcceptedMouseButtons(qt_enum(Qt, "MouseButton", "NoButton"))

    def itemChange(self, change, value):
        if change == qt_enum(QGraphicsItem, "GraphicsItemChange", "ItemPositionHasChanged"):
            for wire in self.wires:
                wire.reposition()
        return super().itemChange(change, value)


class _LineageWire(QGraphicsPathItem):
    def __init__(self, source, target):
        super().__init__()
        self.source, self.target = source, target
        self.setPen(QPen(QColor("#546f84"), 1.5))
        source.wires.append(self)
        target.wires.append(self)
        self.reposition()

    def reposition(self):
        start = self.source.mapToScene(self.source.rect().topRight() + QPointF(0, 31))
        end = self.target.mapToScene(QPointF(0, 31))
        path = _curve(start, end)
        path.moveTo(end + QPointF(-8, -4))
        path.lineTo(end)
        path.lineTo(end + QPointF(-8, 4))
        self.setPath(path)


class WorkflowLineageDialog(QDialog):
    """Explore a recorded graph without modifying the workspace."""

    def __init__(self, graph, folder, parent=None):
        super().__init__(parent)
        self.graph, self.folder = graph, folder
        self.nodes = {node["id"]: node for node in graph["nodes"]}
        self.cards = {}
        self.labels = {
            "database": text("Database", "Base de datos", "Banco de dados"),
            "channel": text("Channel", "Canal", "Canal"),
            "job": text("Processing", "Procesamiento", "Processamento"),
            "grid": text("Grid", "Grilla", "Grade"),
            "filter": text("Filter", "Filtro", "Filtro"),
            "hillshade": text("Hillshade", "Sombreado", "Sombreamento"),
            "inversion": text("Inversion", "Inversión", "Inversão"),
        }
        self.setWindowTitle(text("Workflow graph…", "Grafo de flujo…", "Grafo de fluxo…"))
        self.resize(1180, 640)
        layout = QVBoxLayout(self)
        controls = QHBoxLayout()
        layout.addLayout(controls)
        self.channels = QComboBox(self)
        label = QLabel(text("Channel", "Canal", "Canal"), self)
        label.setBuddy(self.channels)
        self.channels.setAccessibleName(label.text())
        controls.addWidget(label)
        self.channels.addItem(text("All channels", "Todos los canales", "Todos os canais"), None)
        for channel in sorted({node["channel"] for node in self.nodes.values()
                               if node["kind"] == "channel"}, key=str.casefold):
            self.channels.addItem(channel, channel)
        controls.addWidget(self.channels, 1)
        for caption, callback in (
            (text("Zoom in", "Acercar", "Ampliar"), lambda: self.view.zoom(1.25)),
            (text("Zoom out", "Alejar", "Reduzir"), lambda: self.view.zoom(0.8)),
            (text("Export diagram…", "Exportar diagrama…", "Exportar diagrama…"), self.export_diagram),
            (text("Fit graph", "Ajustar grafo", "Ajustar grafo"), self.fit),
        ):
            button = QPushButton(caption)
            button.clicked.connect(callback)
            controls.addWidget(button)
        splitter = QSplitter(self)
        layout.addWidget(splitter, 1)
        self.scene = QGraphicsScene(self)
        self.view = _GraphView(self.scene, self)
        self.view._layout_animation.finished.connect(self._update_bounds)
        self.view.setDragMode(qt_enum(QGraphicsView, "DragMode", "ScrollHandDrag"))
        self.view.setAccessibleName(self.windowTitle())
        splitter.addWidget(self.view)
        tabs = QTabWidget(self)
        splitter.addWidget(tabs)
        splitter.setSizes([750, 430])
        self.details, self.log = QPlainTextEdit(), QPlainTextEdit()
        for widget, caption in (
            (self.details, text("Details", "Detalles", "Detalhes")),
            (self.log, text("Log", "Registro", "Registro")),
        ):
            widget.setReadOnly(True)
            tabs.addTab(widget, caption)
        close = QPushButton(text("Close", "Cerrar", "Fechar"))
        close.clicked.connect(self.accept)
        layout.addWidget(close)
        self.scene.selectionChanged.connect(self.show_selection)
        self.channels.currentIndexChanged.connect(self.draw)
        self.draw()

    def export_diagram(self):
        from .survey_job_dialog import LABELS as job_labels

        labels = {key: text(*names) for key, names in job_labels.items()}
        labels.update({f"kind:{key}": label for key, label in self.labels.items()})
        graph = filter_workspace_lineage_graph(self.graph, self.channels.currentData())
        save_diagram(self, "lineage", lambda: lineage_graph_to_svg(graph, language=language(), labels=labels))

    def draw(self):
        self.view.stop_layout()
        previous = {key: card.pos() for key, card in self.cards.items()}
        graph = filter_workspace_lineage_graph(self.graph, self.channels.currentData())
        self.scene.blockSignals(True)
        self.scene.clear()
        self.cards.clear()
        nodes = {node["id"]: node for node in graph["nodes"]}
        incoming = dict.fromkeys(nodes, 0)
        outgoing = defaultdict(list)
        for edge in graph["edges"]:
            outgoing[edge["source"]].append(edge["target"])
            incoming[edge["target"]] += 1
        pending = deque(key for key in nodes if not incoming[key])
        depth = dict.fromkeys(nodes, 0)
        while pending:
            source = pending.popleft()
            for target in outgoing[source]:
                depth[target] = max(depth[target], depth[source] + 1)
                incoming[target] -= 1
                if not incoming[target]:
                    pending.append(target)

        positions, rows = {}, defaultdict(int)
        bounds = QRectF()
        for key, node in nodes.items():
            column = depth[key]
            position = QPointF(column * 274, rows[column] * 86)
            rows[column] += 1
            kind = self.labels[node["kind"]]
            if node["kind"] == "channel":
                kind += f" · v{node['metadata']['number']}"
            card = self.cards[key] = _LineageCard(key, node["title"], kind, self.fontMetrics())
            self.scene.addItem(card)
            card.setPos(previous.get(key, position))
            positions[card] = position
            bounds = bounds.united(card.boundingRect().translated(position))

        for edge in graph["edges"]:
            self.scene.addItem(_LineageWire(self.cards[edge["source"]], self.cards[edge["target"]]))
        if graph["root"] in self.cards:
            self.cards[graph["root"]].setSelected(True)
        self.scene.blockSignals(False)
        self.show_selection()
        self.view.animate_layout(positions)
        self._update_bounds()
        if self.view._layout_animation.isActive():
            self.scene.setSceneRect(self.scene.sceneRect().united(bounds.adjusted(-16, -16, 16, 16)))

    def _update_bounds(self):
        self.scene.setSceneRect(self.scene.itemsBoundingRect().adjusted(-16, -16, 16, 16))

    def fit(self):
        self.view.fit(self.scene.sceneRect())

    def hideEvent(self, event):
        self.view.stop_animations()
        self._update_bounds()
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
        details = (
            (text("Channel", "Canal", "Canal"), node["channel"]),
            (text("Time (UTC)", "Fecha y hora (UTC)", "Data e hora (UTC)"), node["timestamp"]),
            (text("Parameters", "Parámetros", "Parâmetros"), node["parameters"]),
            (text("Metadata and units", "Metadatos y unidades", "Metadados e unidades"), node["metadata"]),
            (text("Outputs", "Salidas", "Saídas"), node["outputs"]),
            (text("Warnings", "Advertencias", "Avisos"), node["warnings"]),
        )
        self.details.setPlainText("\n\n".join([
            node["title"],
            *(f"{label}\n{value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, indent=2)}"
              for label, value in details if value),
        ]))
        relative = node["log"]
        paths = [self.folder]
        for output in node["outputs"]:
            name = output.get("name") if isinstance(output, dict) else output
            if isinstance(name, str):
                candidate = (self.folder / name).resolve()
                if candidate.is_relative_to(self.folder):
                    paths.append(candidate if candidate.is_dir() else candidate.parent)
        log_path = next((found for path in paths if (found := locate_log(relative, path))), None)
        if log_path is not None:
            try:
                self.log.setPlainText(log_path.read_text(encoding="utf-8", errors="replace"))
                return
            except OSError:
                pass
        self.log.setPlainText(relative or text("No log recorded.", "Sin registro.", "Sem registro."))
