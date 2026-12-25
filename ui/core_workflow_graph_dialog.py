"""Visual editor for Core recipes and recorded workflow outputs."""

from collections import defaultdict, deque
from copy import deepcopy
import hashlib
import json
import math
from pathlib import Path
import re
from time import perf_counter

from qgis.PyQt.QtCore import QPointF, QRectF, Qt, QTimer, pyqtSignal
from qgis.PyQt.QtGui import (
    QColor, QBrush, QGuiApplication, QPen, QPainter, QPainterPath, QPainterPathStroker, QPixmap, QPolygonF, QTransform,
)
from qgis.PyQt.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QGraphicsEllipseItem,
    QGraphicsItem,
    QGraphicsPathItem,
    QGraphicsRectItem,
    QGraphicsScene,
    QGraphicsSimpleTextItem,
    QGraphicsView,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSplitter,
    QTabWidget,
    QTextBrowser,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..qgis_plugin.qgis_compat import event_point
from ..qgis_plugin.qgis_compat import qt_enum
from ..terraworkbench_core import api
from ..terraworkbench_core import workflow_graph as _wg
from ..terraworkbench_core.operations import list_operations
from ._paths import PLUGIN_ROOT
from .core_parameter_schema import parameter_label
from .core_presentation import domain_label, operation_guidance_html, operation_title
from .core_graph_exports import GridExport, save_diagram
from .core_graph_sources import CHANNEL, RASTER, choose_channel, choose_raster
from .core_workflow_dialog import CoreWorkflowDialog
from .i18n import language
from .parameter_json import _invalid_constant, _unique, read_parameter_json
from .survey_workspace_dialog import tr

_TEMPLATES = PLUGIN_ROOT / "sample_data" / "workflows"
_ID = re.compile(r"[a-z][a-z0-9_]{0,47}")
_WIDTH = 290
_CUSTOM = object()
_COLORS = dict(idle="#475569", running="#a15c00", completed="#087857", failed="#b42318")


def _status(status):
    return {
        "idle": tr("Idle", "Pendiente", "Pendente"),
        "running": tr("Running", "En ejecución", "Em execução"),
        "completed": tr("Completed", "Completado", "Concluído"),
        "failed": tr("Failed", "Fallido", "Falhou"),
        "partial": tr("Partial", "Parcial", "Parcial"),
    }.get(status, status)


def _button(layout, label, action):
    button = QPushButton(label)
    button.setAutoDefault(False)
    button.clicked.connect(action)
    layout.addWidget(button)
    return button


def _json(value):
    return json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False)


def _path_text(path):
    if (
        len(path) == 1
        and isinstance(path[0], str)
        and not path[0].startswith("[")
        and "." not in path[0]
        and path[0] == path[0].strip()
    ):
        return path[0]
    return json.dumps(path, ensure_ascii=False)


def _read_path(text):
    text = text.strip()
    return json.loads(text) if text.startswith("[") else text.split(".")


def _array_labels(folder, step):
    """Map archive member names to output paths from the verified step manifest."""
    manifest = Path(folder) / step["id"] / "manifest.json"
    try:
        if manifest.resolve().parent.parent != Path(folder):
            return {}
        with manifest.open("rb") as stream:
            raw = stream.read(6 * 1024**2 + 1)
        if hashlib.sha256(raw).hexdigest() != step["manifest_sha256"]:
            return {}
        result = json.loads(raw)["result"]
    except (OSError, ValueError, KeyError):
        return {}

    labels = {}

    def visit(node, path):
        kind = node["kind"]
        if kind == "array":
            labels.setdefault(node["name"], (_path_text(path) if path else node["name"], path))
        elif kind == "mapping":
            for key, value in node["entries"]:
                visit(value, [*path, key.get("value", str(key))])
        elif kind in ("list", "tuple"):
            for index, value in enumerate(node["items"]):
                visit(value, [*path, index])

    visit(result, [])
    return labels


def _curve(start, end):
    span = max(45, abs(end.x() - start.x()) * 0.45)
    path = QPainterPath(start)
    path.cubicTo(start + QPointF(span, 0), end - QPointF(span, 0), end)
    return path


class _GraphCard(QGraphicsRectItem):
    def boundingRect(self):
        return self.rect().adjusted(-9, -9, 9, 10)

    def paint(self, painter, option, widget=None):
        rect = self.rect()
        for offset, alpha in ((5, 16), (2, 24)):
            painter.setPen(qt_enum(Qt, "PenStyle", "NoPen"))
            painter.setBrush(QColor(15, 35, 55, alpha))
            painter.drawRoundedRect(rect.translated(0, offset), 8, 8)
        painter.setBrush(self.brush())
        painter.setPen(QPen(QColor("#2563a0"), 2) if self.isSelected() else self.pen())
        painter.drawRoundedRect(rect, 8, 8)


def _refresh_interval_ms(widget, override_hz=None) -> int:
    """Return the timer interval for the widget's current screen."""
    if override_hz is None:
        screen = widget.screen() if hasattr(widget, "screen") else None
        if screen is None:
            screen = QGuiApplication.primaryScreen()
        override_hz = getattr(screen, "refreshRate", lambda: 60.0)()
    hz = max(30.0, min(240.0, float(override_hz or 60.0)))
    return max(4, int(round(1000.0 / hz)))


class _Transition(QTimer):
    """Drive an OutCubic transition with elapsed time on the current screen."""

    finished = pyqtSignal()

    def __init__(self, view, duration_ms, update):
        super().__init__(view)
        self._duration_s = duration_ms / 1000
        self._update = update
        self.setTimerType(qt_enum(Qt, "TimerType", "PreciseTimer"))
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


class _GraphView(QGraphicsView):
    """Shared canvas rendering, camera and item motion for the two graphs."""

    def __init__(self, scene, parent):
        super().__init__(scene, parent)
        self._animations_enabled = True
        self._layout_moves = []
        self._camera_start = self._camera_end = None
        self._wheel_anchor = None
        self._camera_animation = _Transition(self, 180, self._interpolate_camera)
        self._layout_animation = _Transition(self, 200, self._interpolate_layout)
        self._layout_animation.finished.connect(self.stop_layout)
        self.setRenderHints(
            qt_enum(QPainter, "RenderHint", "Antialiasing")
            | qt_enum(QPainter, "RenderHint", "TextAntialiasing")
        )
        self.setTransformationAnchor(qt_enum(QGraphicsView, "ViewportAnchor", "AnchorUnderMouse"))

    def _should_animate(self, widget):
        return bool(
            self._animations_enabled and widget.isVisible()
            and QGuiApplication.platformName() != "offscreen"
        )

    def drawBackground(self, painter, rect):
        painter.fillRect(rect, QColor("#f4f7fb"))
        spacing = 20
        scale = self.transform().m11()
        while spacing * scale < 14 or rect.width() * rect.height() / spacing**2 > 12000:
            spacing *= 2
        left = math.ceil(rect.left() / spacing)
        right = math.floor(rect.right() / spacing)
        top = math.ceil(rect.top() / spacing)
        bottom = math.floor(rect.bottom() / spacing)
        dots = [
            QPointF(x * spacing, y * spacing)
            for y in range(top, bottom + 1)
            for x in range(left, right + 1)
        ]
        if dots:
            painter.setPen(QPen(QColor("#c8d5e3"), 2 / scale))
            painter.drawPoints(QPolygonF(dots))

    @staticmethod
    def _clamp_scale(scale):
        return min(3.0, max(0.25, scale))

    def wheelEvent(self, event):
        delta = event.angleDelta().y()
        if not delta:
            event.ignore()
            return
        scale = self.transform().m11()
        queued_scale = scale
        if self._wheel_anchor and self._camera_animation.isActive():
            queued_scale = self._camera_end[0]
        target = self._clamp_scale(queued_scale * 1.25 ** (delta / 120))
        point = event_point(event)
        self._animate_camera(target, self._center(), wheel_anchor=(self.mapToScene(point), point))
        event.accept()

    def _center(self):
        return self.mapToScene(self.viewport().rect().center())

    def _set_camera(self, scale, center):
        anchor = self.transformationAnchor()
        self.setTransformationAnchor(qt_enum(QGraphicsView, "ViewportAnchor", "NoAnchor"))
        self.setTransform(QTransform.fromScale(scale, scale))
        self.centerOn(center)
        self.setTransformationAnchor(anchor)

    def _interpolate_camera(self, progress):
        start_scale, start_center = self._camera_start
        end_scale, end_center = self._camera_end
        scale = end_scale if progress == 1.0 else start_scale + (end_scale - start_scale) * progress
        center = end_center if progress == 1.0 else start_center + (end_center - start_center) * progress
        if self._wheel_anchor is not None:
            origin, point = self._wheel_anchor
            center = origin + QPointF(self.viewport().rect().center() - point) / scale
        self._set_camera(scale, center)

    def _animate_camera(self, scale, center, *, wheel_anchor=None):
        self._camera_animation.stop()
        self._camera_start = self.transform().m11(), self._center()
        self._camera_end = self._clamp_scale(scale), center
        self._wheel_anchor = wheel_anchor
        if self._camera_start == self._camera_end:
            return
        if self._should_animate(self):
            self._camera_animation.begin()
        else:
            self._interpolate_camera(1.0)

    def zoom(self, factor):
        self._animate_camera(self.transform().m11() * factor, self._center())

    def fit(self, bounds, max_scale=3.0):
        if bounds.isEmpty():
            return
        viewport = self.viewport().rect().adjusted(4, 4, -4, -4)
        scale = min(max_scale, viewport.width() / bounds.width(), viewport.height() / bounds.height())
        self._animate_camera(scale, bounds.center())

    def animate_layout(self, positions):
        self.stop_layout()
        self._layout_moves = [
            (item, item.pos(), target) for item, target in positions.items() if item.pos() != target
        ]
        if self._layout_moves and self._should_animate(self):
            self._layout_animation.begin()
        else:
            self.stop_layout(settle=True)

    def _interpolate_layout(self, progress):
        for item, start, target in self._layout_moves:
            item.setPos(target if progress == 1.0 else start + (target - start) * progress)

    def stop_layout(self, *, settle=False):
        self._layout_animation.stop()
        if settle:
            self._interpolate_layout(1.0)
        self._layout_moves.clear()

    def stop_animations(self):
        self._camera_animation.stop()
        self.stop_layout(settle=True)

    def hideEvent(self, event):
        self.stop_animations()
        super().hideEvent(event)

    def closeEvent(self, event):
        self.stop_animations()
        super().closeEvent(event)


class _Port(QGraphicsEllipseItem):
    def __init__(self, card, key, y, output):
        super().__init__(-6, -6, 12, 12, card)
        self.card, self.key, self.output = card, key, output
        self.setPos(_WIDTH if output else 0, y)
        self.setBrush(QBrush(QColor("#256f9e")))
        self.setPen(QPen(QColor("#ffffff")))
        self.setZValue(2)

    def highlight(self, active):
        self.setBrush(QColor("#2dbcef" if active else "#256f9e"))
        self.setPen(QPen(QColor(48, 174, 236, 120), 7) if active else QPen(QColor("#ffffff")))


class _Card(_GraphCard):
    def __init__(self, graph, node, inputs, outputs):
        super().__init__(0, 0, _WIDTH, 82 + 19 * max(len(inputs), len(outputs)))
        self.graph, self.key = graph, node["id"]
        self.array_name = node.get("array_name")
        self.inputs, self.outputs = {}, {}
        self.setBrush(QBrush(QColor("#f8fafc")))
        self.setZValue(1)
        for flag in ("ItemIsMovable", "ItemIsSelectable", "ItemSendsGeometryChanges"):
            self.setFlag(qt_enum(QGraphicsItem, "GraphicsItemFlag", flag))
        title = graph.title(node)
        self.setToolTip(title)
        self._label(title, 10, 7, _WIDTH - 20)
        self._label(node.get("array_name", self.key), 10, 29, _WIDTH - 20)
        self.badge = self._label("", 10, 51, _WIDTH - 20)
        for output, names, ports in ((False, inputs, self.inputs), (True, outputs, self.outputs)):
            for index, key in enumerate(names):
                y = 82 + 19 * index
                port = ports[key] = _Port(self, key, y, output)
                caption = tr("+ key…", "+ clave…", "+ chave…") if key is _CUSTOM else str(key)
                port.setToolTip(caption)
                label = self._label(caption, 10, y - 9, _WIDTH // 2 - 16)
                if output:
                    label.setX(_WIDTH - 10 - label.boundingRect().width())
        self.update_status()

    def _label(self, caption, x, y, width):
        label = QGraphicsSimpleTextItem(
            self.graph.fontMetrics().elidedText(
                caption,
                qt_enum(Qt, "TextElideMode", "ElideRight"),
                width,
            ),
            self,
        )
        label.setPos(x, y)
        label.setBrush(QBrush(QColor("#132b40")))
        label.setAcceptedMouseButtons(qt_enum(Qt, "MouseButton", "NoButton"))
        return label

    def update_status(self):
        status = self.graph.node_status.get(self.key, "idle")
        color = QColor(_COLORS[status])
        self.setPen(QPen(color, 2))
        self.badge.setText(self.graph.binding_status(self.array_name) if self.array_name else _status(status))
        self.badge.setBrush(QBrush(color))

    def paint(self, painter, option, widget=None):
        if self.graph.node_status.get(self.key) == "running":
            intensity = 0.5 + 0.5 * math.sin(2 * math.pi * self.graph._pulse_phase)
            painter.setBrush(qt_enum(Qt, "BrushStyle", "NoBrush"))
            painter.setPen(QPen(QColor(248, 166, 38, round(35 + 80 * intensity)), 4))
            painter.drawRoundedRect(self.rect().adjusted(-4, -4, 4, 4), 12, 12)
        super().paint(painter, option, widget)

    def itemChange(self, change, value):
        if change == qt_enum(QGraphicsItem, "GraphicsItemChange", "ItemPositionHasChanged"):
            self.graph.move_card(self.key, value)
        return super().itemChange(change, value)


class _Wire(QGraphicsPathItem):
    def __init__(self, graph, edge):
        super().__init__()
        self.graph, self.edge = graph, edge
        self.setFlag(qt_enum(QGraphicsItem, "GraphicsItemFlag", "ItemIsSelectable"))
        self.setPen(QPen(QColor("#406d89"), 2))
        output = "array" if edge["kind"] == "array" else _path_text(edge["output_path"])
        caption = f"{output} → {edge['target_param']}"
        self.label = QGraphicsSimpleTextItem(
            graph.fontMetrics().elidedText(
                caption,
                qt_enum(Qt, "TextElideMode", "ElideRight"),
                180,
            ),
            self,
        )
        self.label.setBrush(QBrush(QColor("#173550")))
        self.label.setAcceptedMouseButtons(qt_enum(Qt, "MouseButton", "NoButton"))
        self.setToolTip(caption)
        self.reposition()

    def shape(self):
        stroke = QPainterPathStroker()
        stroke.setWidth(12)
        return stroke.createStroke(self.path())

    def boundingRect(self):
        return super().boundingRect().adjusted(-7, -7, 7, 7)

    def pulse_points(self, phase):
        return tuple(self.curve.pointAtPercent((phase + offset) % 1.0) for offset in (0, 0.5))

    def paint(self, painter, option, widget=None):
        super().paint(painter, option, widget)
        if self.graph.node_status.get(self.edge["target"]) == "running":
            painter.setPen(qt_enum(Qt, "PenStyle", "NoPen"))
            for point in self.pulse_points(self.graph._pulse_phase):
                painter.setBrush(QColor(20, 155, 221, 74))
                painter.drawEllipse(point, 6, 6)
                painter.setBrush(QColor("#159bd4"))
                painter.drawEllipse(point, 3, 3)

    def reposition(self):
        edge = self.edge
        outputs = self.graph.cards[edge["source"]].outputs
        output = "array" if edge["kind"] == "array" else edge["output_path"][0]
        start = outputs.get(output, outputs.get(_CUSTOM)).scenePos()
        end = self.graph.cards[edge["target"]].inputs[edge["target_param"]].scenePos()
        end -= QPointF(7, 0)
        self.curve = _curve(start, end)
        path = QPainterPath(self.curve)
        label_pos = path.pointAtPercent(0.5)
        path.moveTo(end + QPointF(-9, -4))
        path.lineTo(end)
        path.lineTo(end + QPointF(-9, 4))
        self.setPath(path)
        self.label.setPos(label_pos + QPointF(2, -20))


class _Canvas(_GraphView):
    def __init__(self, graph):
        super().__init__(graph.scene, graph)
        self.graph = graph
        self.source = self.preview = self.snap_target = None
        self.setDragMode(qt_enum(QGraphicsView, "DragMode", "RubberBandDrag"))
        self.setAccessibleName(tr("Workflow canvas", "Lienzo del flujo", "Área do fluxo"))

    def mousePressEvent(self, event):
        self.stop_layout()
        self._camera_animation.stop()
        port = self.itemAt(event_point(event))
        if (
            event.button() == qt_enum(Qt, "MouseButton", "LeftButton")
            and isinstance(port, _Port)
            and port.output
            and self.graph.editable
        ):
            self.source = port
            self.preview = self.scene().addPath(
                QPainterPath(port.scenePos()),
                QPen(QColor("#256f9e"), 2),
            )
            self.preview.setZValue(3)
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self.source is None:
            super().mouseMoveEvent(event)
        else:
            self._preview_at(event_point(event))

    def nearest_input(self, source, position, radius=22):
        nearest, limit = None, radius**2
        wired = {(edge["target"], edge["target_param"]) for edge in self.graph.edges}
        for key, card in self.graph.cards.items():
            if not card.inputs or self.graph._depends_on(source.card.key, key):
                continue
            for name, port in card.inputs.items():
                if (key, name) in wired:
                    continue
                offset = QPointF(position) - self.viewportTransform().map(port.scenePos())
                distance = offset.x() ** 2 + offset.y() ** 2
                if distance <= limit:
                    nearest, limit = port, distance
        return nearest

    def _preview_at(self, position):
        target = self.nearest_input(self.source, position)
        if target is not self.snap_target:
            if self.snap_target is not None:
                self.snap_target.highlight(False)
            self.snap_target = target
            if target is not None:
                target.highlight(True)
        end = target.scenePos() if target is not None else self.mapToScene(position)
        self.preview.setPath(_curve(self.source.scenePos(), end))

    def cancel_wire(self):
        if self.snap_target is not None:
            self.snap_target.highlight(False)
        if self.preview is not None:
            self.scene().removeItem(self.preview)
        self.source = self.preview = self.snap_target = None

    def mouseReleaseEvent(self, event):
        if self.source is None:
            super().mouseReleaseEvent(event)
            self.graph._update_bounds()
            return
        source = self.source
        port = self.nearest_input(source, event_point(event))
        self.cancel_wire()
        if port is not None:
            self.graph.connect_ports(source, port)
        event.accept()

    def keyPressEvent(self, event):
        if event.key() == qt_enum(Qt, "Key", "Key_Delete"):
            self.graph.remove_selected()
        elif self.source is not None and event.key() == qt_enum(Qt, "Key", "Key_Escape"):
            self.cancel_wire()
        else:
            super().keyPressEvent(event)


class _OutputPreview(QLabel):
    def __init__(self):
        super().__init__()
        self._image = QPixmap()
        self.setAlignment(qt_enum(Qt, "AlignmentFlag", "AlignCenter"))
        self.setSizePolicy(
            qt_enum(QSizePolicy, "Policy", "Ignored"),
            qt_enum(QSizePolicy, "Policy", "Fixed"),
        )
        self.setFixedHeight(220)
        self.hide()

    def set_path(self, path):
        self._image = QPixmap(str(path)) if path else QPixmap()
        self._scale_image()
        self.setVisible(not self._image.isNull())

    def _scale_image(self):
        if self._image.isNull():
            self.clear()
            return
        size = self.contentsRect().size() * self.devicePixelRatioF()
        size = size.boundedTo(self._image.size())
        pixmap = self._image.scaled(
            size,
            qt_enum(Qt, "AspectRatioMode", "KeepAspectRatio"),
            qt_enum(Qt, "TransformationMode", "SmoothTransformation"),
        )
        pixmap.setDevicePixelRatio(self.devicePixelRatioF())
        self.setPixmap(pixmap)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._scale_image()


class _ExecutionOutputs(QWidget):
    def __init__(self, export_report, load_grid):
        super().__init__()
        layout = QVBoxLayout(self)
        self.report_button = _button(
            layout,
            tr("Export HTML report…", "Exportar reporte HTML…", "Exportar relatório HTML…"),
            export_report,
        )
        self.grid_export = GridExport(layout, load_grid)
        self.preview = _OutputPreview()
        self.preview.setAccessibleName(
            tr("Output preview", "Vista previa de la salida", "Prévia da saída")
        )
        layout.addWidget(self.preview)
        self.details = QPlainTextEdit()
        self.details.setReadOnly(True)
        layout.addWidget(self.details)

    def toPlainText(self):
        return self.details.toPlainText()


class CoreWorkflowGraphWidget(QWidget):
    """Edit and compile a recipe graph, and inspect the latest execution."""

    recipe_changed = pyqtSignal(object)
    recipe_path_changed = pyqtSignal(str)
    grid_requested = pyqtSignal(object)

    def __init__(self, parent=None, *, survey_store=None):
        super().__init__(parent)
        self.nodes, self.edges, self.cards, self.wires = {}, [], {}, []
        self.node_status, self.run_summary, self.port_specs = {}, {}, {}
        self.bindings = {}
        self.has_manual_npz = False
        self.survey_store = survey_store or (lambda: None)
        self.plan = self.active_step = None
        self._run_folder = None
        self._run_array_labels = {}
        self.editable = True
        self._fit_on_show = False
        self._edge_sequence = 0
        self._pulse_phase = 0.0
        self._pulse_timer = QTimer(self)
        self._pulse_timer.setTimerType(qt_enum(Qt, "TimerType", "PreciseTimer"))
        self._pulse_timer.timeout.connect(self.step_pulse)
        self.destroyed.connect(self._pulse_timer.stop)
        self._fit_timer = QTimer(self)
        self._fit_timer.setSingleShot(True)
        self._fit_timer.setTimerType(qt_enum(Qt, "TimerType", "PreciseTimer"))
        self._fit_timer.timeout.connect(self.fit)
        self.destroyed.connect(self._fit_timer.stop)

        layout = QVBoxLayout(self)
        toolbar = QHBoxLayout()
        layout.addLayout(toolbar)
        self.edit_controls = [
            _button(toolbar, tr("Auto-arrange", "Ordenar", "Organizar"), self.arrange),
            _button(
                toolbar,
                tr("Remove selected", "Quitar selección", "Remover seleção"),
                self.remove_selected,
            ),
            _button(toolbar, tr("Clear", "Limpiar", "Limpar"), self.clear),
        ]
        toolbar.addStretch()
        navigation = QHBoxLayout()
        layout.addLayout(navigation)
        _button(navigation, tr("Zoom in", "Acercar", "Ampliar"), lambda: self.zoom(1.25))
        _button(navigation, tr("Zoom out", "Alejar", "Reduzir"), lambda: self.zoom(0.8))
        _button(navigation, tr("Fit graph", "Ajustar grafo", "Ajustar grafo"), self.fit)
        navigation.addStretch()

        splitter = QSplitter(self)
        layout.addWidget(splitter, 1)
        palette = QWidget()
        splitter.addWidget(palette)
        self._build_palette(QVBoxLayout(palette))

        self.scene = QGraphicsScene(self)
        self.view = _Canvas(self)
        self.view._layout_animation.finished.connect(self._update_bounds)
        splitter.addWidget(self.view)
        self.scene.selectionChanged.connect(self.show_selection)

        self.tabs = QTabWidget()
        self.tabs.setUsesScrollButtons(True)
        self.tabs.setElideMode(qt_enum(Qt, "TextElideMode", "ElideRight"))
        self.tabs.setSizePolicy(
            qt_enum(QSizePolicy, "Policy", "Ignored"),
            qt_enum(QSizePolicy, "Policy", "Preferred"),
        )
        self.tabs.setMinimumWidth(205)
        splitter.addWidget(self.tabs)
        splitter.setChildrenCollapsible(False)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([210, 520, 350])

        details = QScrollArea()
        details.setWidgetResizable(True)
        panel = QWidget()
        detail_layout = QVBoxLayout(panel)
        details.setWidget(panel)
        self.tabs.addTab(
            details, tr("Step && Parameters", "Paso y parámetros", "Etapa e parâmetros")
        )
        _button(detail_layout, tr("Validate DAG", "Validar grafo", "Validar grafo"), self.validate)
        self.validation = QLabel()
        self.validation.setTextFormat(qt_enum(Qt, "TextFormat", "PlainText"))
        self.validation.setWordWrap(True)
        detail_layout.addWidget(self.validation)
        self.step_panel = QWidget()
        self.step_layout = QVBoxLayout(self.step_panel)
        self.step_layout.setContentsMargins(0, 0, 0, 0)
        detail_layout.addWidget(self.step_panel)
        detail_layout.addStretch()

        recipe = QWidget()
        recipe_layout = QVBoxLayout(recipe)
        self.tabs.addTab(recipe, tr("Recipe JSON", "Receta JSON", "Receita JSON"))
        self.recipe_preview = QPlainTextEdit()
        self.recipe_preview.setReadOnly(True)
        recipe_layout.addWidget(self.recipe_preview)
        self.edit_controls.append(
            _button(
                recipe_layout,
                tr("Load JSON…", "Cargar JSON…", "Carregar JSON…"),
                self.choose_recipe,
            )
        )
        self.save_button = _button(
            recipe_layout,
            tr("Save JSON…", "Guardar JSON…", "Salvar JSON…"),
            self.save_recipe,
        )

        self.diagram_button = _button(
            recipe_layout,
            tr("Export diagram…", "Exportar diagrama…", "Exportar diagrama…"),
            self.export_diagram,
        )

        self.outputs = _ExecutionOutputs(self.export_report, self.request_grid)
        self.tabs.addTab(
            self.outputs, tr("Execution && Outputs", "Ejecución y salidas", "Execução e saídas")
        )
        self.show_selection()
        self.validate()

    def showEvent(self, event):
        super().showEvent(event)
        self._sync_pulse_timer()
        if self._fit_on_show:
            self._fit_on_show = False
            self._fit_timer.start(0)

    def _stop_animations(self):
        self._pulse_timer.stop()
        if self._fit_timer.isActive():
            self._fit_on_show = True
        self._fit_timer.stop()
        self.view.cancel_wire()
        self.view.stop_animations()
        self._update_bounds()

    def hideEvent(self, event):
        self._stop_animations()
        super().hideEvent(event)

    def closeEvent(self, event):
        self._stop_animations()
        super().closeEvent(event)

    def _build_palette(self, layout):
        self.search = QLineEdit()
        caption = tr("Search operations", "Buscar operaciones", "Buscar operações")
        self.search.setPlaceholderText(caption)
        self.search.setAccessibleName(caption)
        self.search.textChanged.connect(self._filter_palette)
        layout.addWidget(self.search)
        self.palette = QTreeWidget()
        self.palette.setHeaderHidden(True)
        self.palette.setAccessibleName(tr("Core operations", "Operaciones Core", "Operações Core"))
        role = qt_enum(Qt, "ItemDataRole", "UserRole")
        groups = {}
        for operation in sorted(
            list_operations(), key=lambda item: operation_title(item["id"]).casefold()
        ):
            domain, key = operation["domain"], operation["id"]
            if domain not in groups:
                groups[domain] = QTreeWidgetItem(self.palette, [domain_label(domain)])
            item = QTreeWidgetItem(groups[domain], [operation_title(key)])
            item.setData(0, role, key)
            item.setToolTip(0, key)
        self.palette.sortItems(0, qt_enum(Qt, "SortOrder", "AscendingOrder"))
        self.palette.itemDoubleClicked.connect(lambda item, _column: self._add_palette_step(item))
        layout.addWidget(self.palette, 1)
        self.edit_controls.append(
            _button(
                layout,
                tr("Add step", "Añadir paso", "Adicionar etapa"),
                lambda: self._add_palette_step(self.palette.currentItem()),
            )
        )
        array_button = _button(
            layout, tr("Add $array…", "Añadir $array…", "Adicionar $array…"), self._prompt_array
        )
        array_button.setToolTip(
            tr("Add external array", "Añadir matriz externa", "Adicionar matriz externa")
        )
        self.edit_controls.append(array_button)
        for caption, picker in ((RASTER, choose_raster), (CHANNEL, self._choose_channel)):
            self.edit_controls.append(_button(
                layout, tr(*caption), lambda checked=False, select=picker: self._pick_source(select)
            ))
        self.templates = QComboBox()
        self.templates.setAccessibleName(
            tr("Workflow templates", "Plantillas de flujo", "Modelos de fluxo")
        )
        for path in sorted(_TEMPLATES.glob("*.json")):
            self.templates.addItem(path.stem, str(path))
        layout.addWidget(self.templates)
        self.edit_controls.extend(
            (
                self.palette,
                self.templates,
                _button(
                    layout,
                    tr("Load template", "Cargar plantilla", "Carregar modelo"),
                    lambda: self._open(self.templates.currentData()),
                ),
            )
        )

    def _filter_palette(self, query):
        query = query.strip().casefold()
        for index in range(self.palette.topLevelItemCount()):
            group = self.palette.topLevelItem(index)
            matches = 0
            for child in range(group.childCount()):
                item = group.child(child)
                match = query in f"{group.text(0)} {item.text(0)} {item.toolTip(0)}".casefold()
                item.setHidden(not match)
                matches += match
            group.setHidden(not matches)
            if query and matches:
                group.setExpanded(True)

    def _add_palette_step(self, item):
        if item is not None and self.editable:
            key = item.data(0, qt_enum(Qt, "ItemDataRole", "UserRole"))
            if key:
                self._attempt(lambda: self.add_step(key))

    def title(self, node):
        if node["kind"] == "step":
            return operation_title(node["operation"])
        return tr("External array", "Matriz externa", "Matriz externa")

    def _ports(self, operation):
        if operation not in self.port_specs:
            self.port_specs[operation] = _wg.operation_signature_ports(operation)
        return self.port_specs[operation]

    def _prompt_array(self):
        name, accepted = QInputDialog.getText(
            self,
            tr("External array", "Matriz externa", "Matriz externa"),
            tr("Name in the NPZ archive", "Nombre en el archivo NPZ", "Nome no arquivo NPZ"),
        )
        if accepted:
            self._attempt(lambda: self.add_external_array(name))

    def add_external_array(self, name):
        name = name.strip()
        if not name:
            raise ValueError(
                tr(
                    "Enter an array name.",
                    "Introduce un nombre de matriz.",
                    "Informe um nome para a matriz.",
                )
            )
        key = "$array:" + name
        if key not in self.nodes:
            self.nodes[key] = dict(
                id=key,
                kind="input_array",
                array_name=name,
                known_outputs=["array"],
                level=0,
                x=0,
                y=0,
            )
            self._place_new(key)
        else:
            self.select_node(key)
        return key

    def binding_status(self, name):
        if name in self.bindings:
            return tr("Linked source", "Fuente vinculada", "Fonte vinculada")
        if self.has_manual_npz:
            return tr("Input NPZ", "NPZ de entrada", "NPZ de entrada")
        return tr("Pending link", "Pendiente de vincular", "Aguardando vínculo")

    def set_manual_npz(self, path):
        self.has_manual_npz = bool(path.strip())
        self.validate()
        self._refresh_status()

    def _choose_channel(self, parent, current):
        return choose_channel(parent, self.survey_store(), current)

    def _pick_source(self, picker, name=None):
        def select():
            current = (name.rsplit(" · ", 1)[-1] if name else None)
            choice = picker(self, current)
            if choice:
                self.bind_source(*choice, name=name)

        self._attempt(select)

    def bind_source(self, source, label, roles, component=None, *, name=None):
        """Bind a source to new arrays or rebind a portable recipe's input."""
        if name is None:
            stem = re.sub(r'[/\\\x00-\x1f]', "_", label).strip()[:100] or "input"
            unique = stem
            index = 2
            while any(f"$array:{unique} · {role}" in self.nodes for role in roles):
                unique = f"{stem} ({index})"
                index += 1
            for role in roles:
                key = f"{unique} · {role}"
                self.bindings[key] = (source, role)
                self.add_external_array(key)
                self.nodes["$array:" + key]["source_label"] = label
            self.show_selection()
        else:
            previous = self.bindings.get(name, (None, None))[0]
            self.bindings[name] = (source, component)
            self.nodes["$array:" + name]["source_label"] = label
            # The names generated by this editor let recipe siblings be linked together.
            stem, separator, suffix = name.rpartition(" · ")
            if separator and suffix == component:
                for role in roles:
                    sibling = f"{stem} · {role}"
                    sibling_key = "$array:" + sibling
                    if sibling_key in self.nodes and self.bindings.get(sibling, (previous,))[0] == previous:
                        self.bindings[sibling] = (source, role)
                        self.nodes[sibling_key]["source_label"] = label
            self._changed("$array:" + name)

    def add_step(self, operation, step_id=None, parameters=None):
        spec = self._ports(operation)
        if step_id is None:
            name = operation.rsplit(".", 1)[-1][:48]
            step_id = name
            index = 2
            while step_id in self.nodes:
                suffix = f"_{index}"
                step_id = name[: 48 - len(suffix)] + suffix
                index += 1
        self._check_id(step_id)
        self.nodes[step_id] = dict(
            id=step_id,
            kind="step",
            operation=operation,
            domain=spec["domain"],
            parameters=deepcopy(parameters or {}),
            literal_parameters=deepcopy(parameters or {}),
            known_outputs=list(spec["known_outputs"]),
            level=0,
            x=0,
            y=0,
        )
        self._place_new(step_id)
        return step_id

    def _place_new(self, key):
        self.nodes[key]["y"] = max(
            (card.sceneBoundingRect().bottom() + 42 for card in self.cards.values()), default=0
        )
        self._changed(key)
        self.view.ensureVisible(self.cards[key])

    def _check_id(self, key):
        if not _ID.fullmatch(key) or key in self.nodes:
            raise ValueError(
                tr(
                    "Use a unique step ID matching [a-z][a-z0-9_]{0,47}.",
                    "Usa un ID de paso único con el formato [a-z][a-z0-9_]{0,47}.",
                    "Use um ID de etapa único com o formato [a-z][a-z0-9_]{0,47}.",
                )
            )

    def rename_step(self, key, new_key):
        if key == new_key:
            return
        self._check_id(new_key)
        node = self.nodes[key]
        node["id"] = new_key
        self.nodes = {new_key if name == key else name: item for name, item in self.nodes.items()}
        for edge in self.edges:
            for endpoint in ("source", "target"):
                if edge[endpoint] == key:
                    edge[endpoint] = new_key
        self._changed(new_key)

    def _inputs(self, node):
        if node["kind"] != "step":
            return []
        return list(
            dict.fromkeys(
                [
                    *(port["name"] for port in self._ports(node["operation"])["inputs"]),
                    *node["literal_parameters"],
                    *(edge["target_param"] for edge in self.edges if edge["target"] == node["id"]),
                ]
            )
        )

    def connect(self, source, target, target_param, output_path=None, param_path=()):
        source_node, target_node = self.nodes[source], self.nodes[target]
        if target_node["kind"] != "step" or not target_param:
            raise ValueError(
                tr(
                    "Choose a step parameter.",
                    "Elige un parámetro del paso.",
                    "Escolha um parâmetro da etapa.",
                )
            )
        kind = "array" if source_node["kind"] == "input_array" else "result"
        output = ["array"] if kind == "array" else list(output_path or ())
        self._check_output(output)
        path = [target_param, *param_path]
        for edge in self.edges:
            if edge["target"] == target:
                other = edge["param_path"]
                if path[: len(other)] == other or other[: len(path)] == path:
                    raise ValueError(
                        tr(
                            "Unwire the overlapping input first.",
                            "Desconecta primero la entrada que se superpone.",
                            "Desconecte primeiro a entrada sobreposta.",
                        )
                    )
        if self._depends_on(source, target):
            raise ValueError(
                tr(
                    "This wire would create a cycle.",
                    "Esta conexión crearía un ciclo.",
                    "Esta conexão criaria um ciclo.",
                )
            )
        existing = {edge["id"] for edge in self.edges}
        self._edge_sequence += 1
        while f"wire_{self._edge_sequence}" in existing:
            self._edge_sequence += 1
        edge_id = f"wire_{self._edge_sequence}"
        self.edges.append(
            dict(
                id=edge_id,
                kind=kind,
                source=source,
                target=target,
                target_param=target_param,
                output_path=output,
                param_path=path,
            )
        )
        self._changed(target)
        return edge_id

    def _depends_on(self, source, target):
        pending, seen = [source], set()
        while pending:
            current = pending.pop()
            if current == target:
                return True
            if current not in seen:
                seen.add(current)
                pending.extend(edge["source"] for edge in self.edges if edge["target"] == current)
        return False

    def connect_ports(self, source, target):
        if source.key is _CUSTOM:
            output, ok = QInputDialog.getText(
                self,
                tr("Output path", "Ruta de salida", "Caminho de saída"),
                tr(
                    "Key or JSON list of keys and indices",
                    "Clave o lista JSON de claves e índices",
                    "Chave ou lista JSON de chaves e índices",
                ),
            )
            if ok:
                self._attempt(
                    lambda: self.connect(
                        source.card.key,
                        target.card.key,
                        target.key,
                        _read_path(output),
                    )
                )
        else:
            self._attempt(
                lambda: self.connect(
                    source.card.key,
                    target.card.key,
                    target.key,
                    [source.key],
                )
            )

    @staticmethod
    def _check_output(path):
        if (
            not isinstance(path, list)
            or not 1 <= len(path) <= 8
            or any(type(part) not in (str, int) or part == "" for part in path)
        ):
            raise ValueError(
                tr(
                    "Enter an explicit output path.",
                    "Introduce una ruta de salida.",
                    "Informe um caminho de saída explícito.",
                )
            )

    def set_output_path(self, edge, path):
        self._check_output(path)
        edge["output_path"] = path
        self._changed(edge["target"])

    def unwire(self, edge_id):
        edge = next(edge for edge in self.edges if edge["id"] == edge_id)
        self.edges.remove(edge)
        self._changed(edge["target"])

    def remove_selected(self):
        if not self.editable:
            return
        selected = self.scene.selectedItems()
        nodes = {item.key for item in selected if isinstance(item, _Card)}
        wires = {item.edge["id"] for item in selected if isinstance(item, _Wire)}
        if nodes or wires:
            for key in nodes:
                node = self.nodes.pop(key)
                self.bindings.pop(node.get("array_name"), None)
            self.edges[:] = [
                edge
                for edge in self.edges
                if edge["id"] not in wires
                and edge["source"] not in nodes
                and edge["target"] not in nodes
            ]
            self._changed()

    def clear(self):
        if self.nodes:
            self.nodes.clear()
            self.edges.clear()
            self.bindings.clear()
            self._changed()

    def _changed(self, selected=None):
        self.reset_execution()
        self._draw(selected)
        self.validate()
        self.recipe_path_changed.emit("")

    def move_card(self, key, position):
        self.nodes[key].update(x=position.x(), y=position.y())
        for wire in self.wires:
            if key in (wire.edge["source"], wire.edge["target"]):
                wire.reposition()

    def _draw(self, selected=None):
        self.view.stop_animations()
        self.view.cancel_wire()
        self.scene.blockSignals(True)
        try:
            self.cards.clear()
            self.wires.clear()
            self.scene.clear()
            self.scene.setSceneRect(self.scene.itemsBoundingRect())
            for key, node in self.nodes.items():
                outputs = list(dict.fromkeys(node["known_outputs"]))
                if node["kind"] == "step":
                    outputs.append(_CUSTOM)
                card = self.cards[key] = _Card(self, node, self._inputs(node), outputs)
                self.scene.addItem(card)
                card.setPos(node["x"], node["y"])
            for edge in self.edges:
                wire = _Wire(self, edge)
                self.wires.append(wire)
                self.scene.addItem(wire)
            if selected in self.cards:
                self.cards[selected].setSelected(True)
            self._update_bounds()
        finally:
            self.scene.blockSignals(False)
        self.show_selection()

    def select_node(self, key):
        self.scene.clearSelection()
        self.cards[key].setSelected(True)

    def arrange(self):
        incoming = dict.fromkeys(self.nodes, 0)
        outgoing = defaultdict(list)
        for edge in self.edges:
            incoming[edge["target"]] += 1
            outgoing[edge["source"]].append(edge["target"])
        levels = dict.fromkeys(self.nodes, 0)
        pending = deque(key for key in self.nodes if not incoming[key])
        while pending:
            key = pending.popleft()
            for target in outgoing[key]:
                levels[target] = max(levels[target], levels[key] + 1)
                incoming[target] -= 1
                if not incoming[target]:
                    pending.append(target)
        rows, positions = defaultdict(float), {}
        bounds = QRectF()
        for key, card in self.cards.items():
            level = levels[key]
            self.nodes[key]["level"] = level
            position = positions[card] = QPointF(level * (_WIDTH + 110), rows[level])
            bounds = bounds.united(card.boundingRect().united(card.childrenBoundingRect()).translated(position))
            rows[level] += card.rect().height() + 48
        self.view.animate_layout(positions)
        if positions:
            self._fit_on_show = not self.isVisible()
            self._update_bounds()
            target = bounds.adjusted(-20, -20, 20, 20)
            self.scene.setSceneRect(self.scene.sceneRect().united(target))
            self.view.fit(target, max_scale=1.0)

    def _update_bounds(self):
        self.scene.setSceneRect(self.scene.itemsBoundingRect().adjusted(-20, -20, 20, 20))

    def fit(self):
        if self.cards:
            self._fit_on_show = not self.isVisible()
            self._update_bounds()
            self.view.fit(self.scene.sceneRect(), max_scale=1.0)

    def zoom(self, factor):
        self.view.zoom(factor)

    def validate(self):
        try:
            plan = _wg.workflow_graph_to_recipe(list(self.nodes.values()), self.edges)
            preview = _json(plan)
        except (ValueError, TypeError, KeyError, OverflowError, RecursionError) as error:
            plan, preview = None, ""
            message = tr("Invalid graph", "Grafo no válido", "Grafo inválido")
            steps = [node for node in self.nodes.values() if node["kind"] == "step"]
            if not steps:
                detail = tr(
                    "Add at least one step.",
                    "Añade al menos un paso.",
                    "Adicione pelo menos uma etapa.",
                )
            elif len(steps) > 16:
                detail = tr(
                    "Use at most 16 steps.", "Usa como máximo 16 pasos.", "Use no máximo 16 etapas."
                )
            elif isinstance(error, TypeError):
                detail = tr(
                    "Review required parameters and argument names.",
                    "Revisa los parámetros obligatorios y sus nombres.",
                    "Revise os parâmetros obrigatórios e seus nomes.",
                )
            else:
                detail = str(error)
            self.validation.setText(f"{message} · {detail}")
        else:
            order = " → ".join(f"{i}. {step['id']}" for i, step in enumerate(plan["steps"], 1))
            if not self.has_manual_npz and any(
                edge["kind"] == "array" and self.nodes[edge["source"]]["array_name"] not in self.bindings
                for edge in self.edges
            ):
                order += "\n" + tr(
                    "Select a pending array to link a raster layer or survey channel, or choose an input NPZ.",
                    "Selecciona una matriz pendiente para vincular una capa ráster o un canal, o elige un NPZ de entrada.",
                    "Selecione uma matriz pendente para vincular uma camada raster ou um canal, ou escolha um NPZ de entrada.",
                )
            self.validation.setText(order)
            for step in plan["steps"]:
                self.nodes[step["id"]]["parameters"] = deepcopy(step["parameters"])
        self.plan = plan
        self.recipe_preview.setPlainText(preview)
        self.save_button.setEnabled(plan is not None)
        self.diagram_button.setEnabled(plan is not None)
        self.recipe_changed.emit(plan)
        return plan

    def load_plan(self, plan):
        graph = _wg.recipe_to_workflow_graph(plan)
        self.bindings.clear()
        self.nodes = {node["id"]: node for node in graph["nodes"]}
        self.edges = graph["edges"]
        self._changed()
        self.arrange()

    def load_recipe(self, path):
        plan, _ = read_parameter_json(path, None)
        self.load_plan(plan)
        self.recipe_path_changed.emit(str(path))

    def _attempt(self, action):
        try:
            action()
        except (OSError, ValueError, TypeError, KeyError, RecursionError) as error:
            QMessageBox.warning(
                self, tr("Workflow", "Flujo de trabajo", "Fluxo de trabalho"), str(error)
            )

    def choose_recipe(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            tr("Load recipe", "Cargar receta", "Carregar receita"),
            str(_TEMPLATES),
            "JSON (*.json)",
        )
        self._open(path)

    def _open(self, path):
        if path:
            self._attempt(lambda: self.load_recipe(path))

    def save_recipe(self):
        if self.plan is None:
            return
        path, _ = QFileDialog.getSaveFileName(
            self,
            tr("Save recipe…", "Guardar receta…", "Salvar receita…"),
            "",
            "JSON (*.json)",
        )
        if path:

            def save():
                Path(path).write_text(_json(self.plan) + "\n", encoding="utf-8")
                self.recipe_path_changed.emit(path)

            self._attempt(save)

    def export_diagram(self):
        plan = self.plan
        if plan is None:
            return
        labels = {step["operation"]: operation_title(step["operation"]) for step in plan["steps"]}
        locale = language()
        arguments = {}
        for name in {name for step in plan["steps"] for name in step.get("parameters", {})}:
            try:
                arguments[name] = parameter_label(name, locale)
            except KeyError:
                arguments[name] = name.replace("_", " ").capitalize()
        save_diagram(self, "workflow", lambda: api.recipe_to_workflow_svg(
            plan, language=locale, operation_labels=labels, parameter_labels=arguments,
        ))

    def _selection(self):
        return next(iter(self.scene.selectedItems()), None)

    def show_selection(self):
        while self.step_layout.count():
            widget = self.step_layout.takeAt(0).widget()
            widget.hide()
            widget.setParent(None)
            widget.deleteLater()
        selected = self._selection()
        if isinstance(selected, _Card):
            node = self.nodes[selected.key]
            if node["kind"] == "step":
                self._show_step(node)
            else:
                caption = f"$array · {node['array_name']}"
                if node.get("source_label"):
                    caption += "\n" + node["source_label"]
                label = QLabel(caption)
                label.setTextFormat(qt_enum(Qt, "TextFormat", "PlainText"))
                label.setWordWrap(True)
                self.step_layout.addWidget(label)
                for caption, picker in (
                    (("Link raster layer…", "Vincular capa ráster…", "Vincular camada raster…"), choose_raster),
                    (("Link channel…", "Vincular canal…", "Vincular canal…"), self._choose_channel),
                ):
                    _button(self.step_layout, tr(*caption), lambda checked=False, select=picker:
                            self._pick_source(select, node["array_name"]))
        elif isinstance(selected, _Wire):
            self._show_wire(self.step_layout, selected.edge)
        else:
            label = QLabel(
                tr(
                    "Select a step to edit its parameters.",
                    "Selecciona un paso para editar sus parámetros.",
                    "Selecione uma etapa para editar seus parâmetros.",
                )
            )
            label.setWordWrap(True)
            self.step_layout.addWidget(label)
        self.step_panel.setEnabled(self.editable)
        self.show_outputs()

    def _show_step(self, node):
        key = node["id"]
        form = QWidget()
        fields = QFormLayout(form)
        caption = tr("Step ID", "ID del paso", "ID da etapa")
        step_id = QLineEdit(key)
        step_id.setAccessibleName(caption)
        fields.addRow(caption, step_id)
        button = QPushButton(tr("Apply ID", "Aplicar ID", "Aplicar ID"))
        button.setAutoDefault(False)
        button.clicked.connect(
            lambda: self._attempt(lambda: self.rename_step(key, step_id.text().strip())),
        )
        fields.addRow(button)
        self.step_layout.addWidget(form)
        guide = QTextBrowser()
        guide.setHtml(operation_guidance_html(node["operation"]))
        guide.setFixedHeight(100)
        self.step_layout.addWidget(guide)
        _button(
            self.step_layout,
            tr("Connect…", "Conectar…", "Conectar…"),
            lambda: self._connect_dialog(node),
        )
        for edge in self.edges:
            if edge["target"] == key:
                self._show_wire(self.step_layout, edge)
        label = QLabel(
            tr(
                "Literal parameters (JSON)",
                "Parámetros literales (JSON)",
                "Parâmetros literais (JSON)",
            )
        )
        self.step_layout.addWidget(label)
        wired = self._wired_parameters(key)
        editor = QPlainTextEdit(
            _json(
                {
                    name: value
                    for name, value in node["literal_parameters"].items()
                    if name not in wired
                }
            )
        )
        editor.setAccessibleName(label.text())
        label.setBuddy(editor)
        editor.setMinimumHeight(105)
        self.step_layout.addWidget(editor)
        _button(
            self.step_layout,
            tr("Apply parameters", "Aplicar parámetros", "Aplicar parâmetros"),
            lambda: self._attempt(lambda: self._apply_parameters(node, editor.toPlainText())),
        )

    def _wired_parameters(self, key):
        return {
            edge["target_param"]
            for edge in self.edges
            if edge["target"] == key and len(edge["param_path"]) == 1
        }

    def _apply_parameters(self, node, text):
        values = json.loads(text, object_pairs_hook=_unique, parse_constant=_invalid_constant)

        def has_reference(value):
            if isinstance(value, dict):
                return bool({"$result", "$array"} & value.keys()) or any(
                    has_reference(item) for item in value.values()
                )
            return isinstance(value, list) and any(has_reference(item) for item in value)

        if not isinstance(values, dict) or has_reference(values):
            raise ValueError(
                tr(
                    "Enter a JSON object with literals. Use Connect for references.",
                    "Introduce un objeto JSON con valores literales. Usa Conectar para las referencias.",
                    "Informe um objeto JSON com valores literais. Use Conectar para referências.",
                )
            )
        _json(values)
        wired = self._wired_parameters(node["id"])
        if wired & values.keys():
            raise ValueError(
                tr(
                    "Unwire a parameter before editing its literal value.",
                    "Desconecta un parámetro antes de editar su valor literal.",
                    "Desconecte um parâmetro antes de editar seu valor literal.",
                )
            )
        if node["operation"] in {"plot.map", "plot.magnetogram"}:
            from ..terraworkbench_core.survey_metadata_date import parse_survey_date

            for name in ("survey_date", "declination_deg", "annual_change_deg"):
                if values.get(name) is None or not str(values[name]).strip():
                    values.pop(name, None)
            if "survey_date" in values:
                day = parse_survey_date(values["survey_date"])
                if day is None:
                    raise ValueError(tr(
                        "Enter a complete survey date.", "Introduce una fecha de levantamiento completa.",
                        "Informe uma data de levantamento completa."))
                values["survey_date"] = day.isoformat()
        node["literal_parameters"] = {
            **{name: value for name, value in node["literal_parameters"].items() if name in wired},
            **values,
        }
        self._changed(node["id"])

    def _show_wire(self, layout, edge):
        target = edge["target_param"]
        if len(edge["param_path"]) > 1:
            target += json.dumps(edge["param_path"][1:], ensure_ascii=False)
        label = QLabel(f"{edge['source']} → {edge['target']} · {target}")
        label.setTextFormat(qt_enum(Qt, "TextFormat", "PlainText"))
        label.setWordWrap(True)
        layout.addWidget(label)
        row = QHBoxLayout()
        panel = QWidget()
        panel.setLayout(row)
        row.setContentsMargins(0, 0, 0, 0)
        output = QLineEdit("array" if edge["kind"] == "array" else _path_text(edge["output_path"]))
        output.setAccessibleName(tr("Output path", "Ruta de salida", "Caminho de saída"))
        row.addWidget(output, 1)
        if edge["kind"] == "result":
            _button(
                row,
                tr("Apply", "Aplicar", "Aplicar"),
                lambda: self._attempt(
                    lambda: self.set_output_path(edge, _read_path(output.text())),
                ),
            )
        else:
            output.setReadOnly(True)
        _button(row, tr("Unwire", "Desconectar", "Desconectar"), lambda: self.unwire(edge["id"]))
        layout.addWidget(panel)

    def _connect_dialog(self, node):
        dialog = QDialog(self)
        dialog.setWindowTitle(tr("Connect", "Conectar", "Conectar"))
        form = QFormLayout(dialog)
        sources, outputs, inputs = QComboBox(), QComboBox(), QComboBox()
        outputs.setEditable(True)
        for key, source in self.nodes.items():
            if key != node["id"]:
                sources.addItem(key + " · " + self.title(source), key)
        inputs.addItems(self._inputs(node))
        inputs.setEditable(self._ports(node["operation"])["accepts_kwargs"])
        for caption, field in (
            (tr("Source node", "Nodo de origen", "Nó de origem"), sources),
            (tr("Output key or JSON path", "Clave o ruta JSON", "Chave ou caminho JSON"), outputs),
            (tr("Target parameter", "Parámetro de destino", "Parâmetro de destino"), inputs),
        ):
            field.setAccessibleName(caption)
            form.addRow(caption, field)

        def choose_source():
            outputs.clear()
            source = self.nodes.get(sources.currentData())
            if source is not None:
                outputs.addItems([_path_text([name]) for name in source["known_outputs"]])
                outputs.setEnabled(source["kind"] == "step")

        sources.currentIndexChanged.connect(choose_source)
        choose_source()
        ok = qt_enum(QDialogButtonBox, "StandardButton", "Ok")
        cancel = qt_enum(QDialogButtonBox, "StandardButton", "Cancel")
        buttons = QDialogButtonBox(ok | cancel)
        buttons.button(ok).setText(tr("Connect", "Conectar", "Conectar"))
        buttons.button(cancel).setText(tr("Cancel", "Cancelar", "Cancelar"))
        buttons.button(ok).setEnabled(sources.count() > 0)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        form.addRow(buttons)
        execute = getattr(dialog, "exec", None) or dialog.exec_
        if execute() == qt_enum(QDialog, "DialogCode", "Accepted"):
            self._attempt(
                lambda: self.connect(
                    sources.currentData(),
                    node["id"],
                    inputs.currentText().strip(),
                    _read_path(outputs.currentText()),
                )
            )
        dialog.deleteLater()

    def set_editable(self, editable):
        self.editable = editable
        if not editable:
            self.view.cancel_wire()
        for widget in self.edit_controls + [self.step_panel]:
            widget.setEnabled(editable)
        for card in self.cards.values():
            card.setFlag(qt_enum(QGraphicsItem, "GraphicsItemFlag", "ItemIsMovable"), editable)
        self.show_outputs()

    def reset_execution(self):
        self.node_status.clear()
        self.run_summary = {}
        self._run_folder = None
        self._run_array_labels.clear()
        self.raster_references = {}
        self.run_notices = []
        self.active_step = None
        self._refresh_status()

    def running(self, key):
        if self.active_step and self.active_step != key:
            self.node_status[self.active_step] = "completed"
        self.active_step = key
        self.node_status[key] = "running"
        self._refresh_status()

    def finish_execution(self, folder=None, *, failed=False):
        if self.active_step:
            self.node_status[self.active_step] = "failed" if failed else "completed"
            self.active_step = None
        self._sync_pulse_timer()
        try:
            if folder:
                self._run_folder = str(Path(folder).resolve())
                self.run_summary = _wg.inspect_workflow_run(folder)
                recorded = self.run_summary["steps"]
                self._run_array_labels = {
                    key: _array_labels(self._run_folder, step)
                    for key, step in recorded.items() if step["arrays"]
                }
                for key, step in recorded.items():
                    self.node_status[key] = (
                        "completed" if step["status"] == "completed" else "failed"
                    )
                selected = self._selection()
                if recorded and (not isinstance(selected, _Card) or selected.key not in recorded):
                    last = next((key for key in reversed(recorded) if key in self.cards), None)
                    if last is not None:
                        self.select_node(last)
        finally:
            self._refresh_status()

    def _refresh_status(self):
        self._sync_pulse_timer()
        for card in self.cards.values():
            card.update_status()
        for wire in self.wires:
            wire.update()
        self.show_outputs()

    def _sync_pulse_timer(self):
        if "running" in self.node_status.values() and self.view._should_animate(self.view):
            if not self._pulse_timer.isActive():
                self._pulse_last_t = perf_counter()
                self._pulse_timer.start(_refresh_interval_ms(self.view))
        else:
            self._pulse_timer.stop()

    def step_pulse(self):
        now = perf_counter()
        dt = min(0.1, now - self._pulse_last_t)
        self._pulse_last_t = now
        self._pulse_phase = (self._pulse_phase + dt * 0.85) % 1.0
        for key, card in self.cards.items():
            if self.node_status.get(key) == "running":
                card.update()
        for wire in self.wires:
            if self.node_status.get(wire.edge["target"]) == "running":
                wire.update()

    def show_outputs(self):
        lines = []
        preview_path = None
        if self.run_summary:
            lines.append(f"{_status(self.run_summary['status'])} · {Path(self._run_folder).name}")
        self.outputs.details.setToolTip(self._run_folder or "")
        lines.extend(getattr(self, "run_notices", ()))
        for key, node in self.nodes.items():
            if node["kind"] == "step":
                caption = _status(self.node_status.get(key, "idle"))
                lines.append(f"{key} · {caption}")
        selected = self._selection()
        step = None
        labels = {}
        if isinstance(selected, _Card):
            step = self.run_summary.get("steps", {}).get(selected.key)
            if step:
                path = step["scalars"].get("path")
                if step["status"] == "completed" and isinstance(path, str):
                    candidate = Path(self._run_folder) / path
                    if candidate.suffix.lower() == ".png" and candidate.is_file():
                        preview_path = candidate
                lines.extend(("", selected.key))
                lines.append(tr("Arrays", "Matrices", "Matrizes"))
                labels = self._run_array_labels.get(selected.key, {})
                for item in step["arrays"]:
                    name = labels.get(item["name"], (item["name"], None))[0]
                    lines.append(
                        f"{name} · {item['shape']} · {item['dtype']} · "
                        f"min {item['min']} · max {item['max']}"
                    )
                lines.extend(
                    (
                        "",
                        tr("Scalars", "Escalares", "Escalares"),
                        _json(step["scalars"]),
                        "",
                        tr("Provenance", "Procedencia", "Proveniência"),
                        _json(step["provenance"]),
                    )
                )
        self.outputs.details.setPlainText("\n".join(lines))
        self.outputs.preview.set_path(preview_path)
        self.outputs.report_button.setEnabled(bool(self._run_folder))
        key = selected.key if isinstance(selected, _Card) else None
        self.outputs.grid_export.refresh(
            step, labels, getattr(self, "raster_references", {}).get(key, ()), self.editable,
            self.nodes.get(key, {}).get("operation"),
        )

    def request_grid(self):
        selected = self._selection()
        choice = self.outputs.grid_export.choices.currentData()
        if self.editable and self._run_folder and isinstance(selected, _Card) and choice:
            self.grid_requested.emit((self._run_folder, selected.key, *choice))

    def export_report(self):
        if not self._run_folder:
            return
        caption = tr("Export HTML report…", "Exportar reporte HTML…", "Exportar relatório HTML…")
        export = getattr(api, "export_workflow_report", None)
        if export is None:
            QMessageBox.information(
                self,
                caption,
                tr(
                    "This version of TerraWorkbench Core does not include HTML report export. Update Core to use this feature.",
                    "Esta versión de TerraWorkbench Core no incluye la exportación de reportes HTML. Actualiza Core para usar esta función.",
                    "Esta versão do TerraWorkbench Core não inclui a exportação de relatórios HTML. Atualize o Core para usar este recurso.",
                ),
            )
            return
        target, _ = QFileDialog.getSaveFileName(
            self, caption, str(Path(self._run_folder).with_suffix(".html")), "HTML (*.html)"
        )
        if target:
            try:
                export(self._run_folder, target)
            except (OSError, ValueError, TypeError, KeyError, RuntimeError) as error:
                QMessageBox.warning(self, caption, str(error))


class CoreWorkflowGraphDialog(CoreWorkflowDialog):
    """Standalone graph editor with the standard workflow runner."""
