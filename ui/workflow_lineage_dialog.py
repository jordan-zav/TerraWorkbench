"""Interactive database and channel lineage for the QGIS workspace."""

from collections import defaultdict, deque
import json

from qgis.PyQt.QtCore import QPointF, Qt
from qgis.PyQt.QtGui import QBrush, QColor, QPainterPath, QPen, QPolygonF
from qgis.PyQt.QtWidgets import (
    QComboBox, QDialog, QGraphicsItem, QGraphicsScene, QGraphicsView, QHBoxLayout,
    QLabel, QPlainTextEdit, QPushButton, QSplitter, QTabWidget, QVBoxLayout,
)

from ..qgis_plugin.processing_history import locate_log
from ..qgis_plugin.qgis_compat import qt_enum
from ..terraworkbench_core.provenance import filter_workspace_lineage_graph
from .i18n import text


class WorkflowLineageDialog(QDialog):
    """Explore a recorded graph without modifying the workspace."""

    def __init__(self, graph, folder, parent=None):
        super().__init__(parent)
        self.graph, self.folder = graph, folder
        self.nodes = {node["id"]: node for node in graph["nodes"]}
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
            (text("Zoom in", "Acercar", "Ampliar"), lambda: self.view.scale(1.25, 1.25)),
            (text("Zoom out", "Alejar", "Reduzir"), lambda: self.view.scale(0.8, 0.8)),
            (text("Fit graph", "Ajustar grafo", "Ajustar grafo"), self.fit),
        ):
            button = QPushButton(caption)
            button.clicked.connect(callback)
            controls.addWidget(button)
        splitter = QSplitter(self)
        layout.addWidget(splitter, 1)
        self.scene = QGraphicsScene(self)
        self.view = QGraphicsView(self.scene, self)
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

    def draw(self):
        graph = filter_workspace_lineage_graph(self.graph, self.channels.currentData())
        self.scene.clear()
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
        width, height = 212, 62
        for key, node in nodes.items():
            column = depth[key]
            x, y = column * 274, rows[column] * 86
            rows[column] += 1
            positions[key] = (x, y)
            box = self.scene.addRect(x, y, width, height, QPen(QColor("#426582")),
                                     QBrush(QColor("#edf4fa")))
            box.setData(0, key)
            box.setZValue(1)
            box.setFlag(qt_enum(QGraphicsItem, "GraphicsItemFlag", "ItemIsSelectable"))
            box.setToolTip(node["title"])
            kind = self.labels[node["kind"]]
            if node["kind"] == "channel":
                kind += f" · v{node['metadata']['number']}"
            for caption, offset in ((kind, 6), (node["title"], 31)):
                label = self.scene.addSimpleText(caption)
                label.setParentItem(box)
                label.setPos(x + 9, y + offset)
                label.setBrush(QBrush(QColor("#173550")))
                label.setAcceptedMouseButtons(qt_enum(Qt, "MouseButton", "NoButton"))
                label.setText(self.fontMetrics().elidedText(
                    caption, qt_enum(Qt, "TextElideMode", "ElideRight"), width - 18,
                ))
            if key == graph["root"]:
                box.setSelected(True)

        pen = QPen(QColor("#546f84"))
        for edge in graph["edges"]:
            x, y = positions[edge["source"]]
            tx, ty = positions[edge["target"]]
            start, end = QPointF(x + width, y + height / 2), QPointF(tx, ty + height / 2)
            mid = (start.x() + end.x()) / 2
            path = QPainterPath(start)
            path.cubicTo(QPointF(mid, start.y()), QPointF(mid, end.y()), end)
            self.scene.addPath(path, pen)
            self.scene.addPolygon(
                QPolygonF([end, end + QPointF(-8, -4), end + QPointF(-8, 4)]),
                pen, QBrush(pen.color()),
            )
        self.scene.setSceneRect(self.scene.itemsBoundingRect().adjusted(-16, -16, 16, 16))
        self.view.resetTransform()
        self.view.centerOn(0, 0)

    def fit(self):
        self.view.fitInView(self.scene.sceneRect(), qt_enum(Qt, "AspectRatioMode", "KeepAspectRatio"))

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
