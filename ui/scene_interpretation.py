"""Interactive interpretation tools for the QGIS canvas and painted preview."""

import numpy as np
from qgis.core import QgsVariantUtils
from qgis.PyQt import sip
from qgis.PyQt.QtCore import QEvent, QObject, QRectF, Qt
from qgis.PyQt.QtGui import QColor, QPainter, QPen, QPixmap
from qgis.PyQt.QtWidgets import (
    QApplication, QComboBox, QDialog, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton, QVBoxLayout, QWidget,
)

from ..qgis_plugin.qgis_compat import event_point
from ..qgis_plugin.inversion_scene import scene_image_parameters
from ..qgis_plugin.inversion_scene_image import camera_projection, render_scene_image
from ..qgis_plugin.scene_identify import ground_at, hit_value, pick, vertical_reference
from ..terraworkbench_core.scene_interpretation import distances
from .i18n import inversion_property_label, text


def tools():
    return {
        "identify": text("Identify", "Identificar", "Identificar"),
        "measure": text("Measure distance", "Medir distancia", "Medir distância"),
        "depth": text("Depth below terrain", "Profundidad bajo terreno", "Profundidade sob o terreno"),
    }


class ResultPanel(QWidget):
    def __init__(self, parent):
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.output = QPlainTextEdit()
        self.output.setReadOnly(True)
        self.output.setMaximumHeight(102)
        self.output.setMinimumHeight(68)
        layout.addWidget(self.output, 1)
        copy = QPushButton(text("Copy", "Copiar", "Copiar"))
        copy.clicked.connect(lambda: QApplication.clipboard().setText(self.output.toPlainText()))
        layout.addWidget(copy, alignment=Qt.AlignmentFlag.AlignTop)


class SceneInterpretation(QObject):
    def __init__(self, scene, layout):
        super().__init__(scene)
        self.scene = scene
        self.mode = None
        self.first = None
        self.preview = None
        self.pressed = None
        self.panel = ResultPanel(scene)
        self.panel.hide()
        layout.addWidget(self.panel)
        scene.canvas.installEventFilter(self)

    def start(self, mode=None):
        self.mode, self.first, self.pressed = mode, None, None
        self.panel.setVisible(mode is not None)
        if not sip.isdeleted(self.scene.canvas):
            self.scene.canvas.setCursor(Qt.CursorShape.CrossCursor if mode else Qt.CursorShape.ArrowCursor)
        if mode:
            self.panel.output.setPlainText(prompt(mode))

    def open_preview(self):
        if self.preview is None:
            self.preview = ScenePreview(self)
        self.preview.refresh()
        self.preview.show()
        self.preview.raise_()
        return self.preview

    def stop(self):
        self.start()
        if self.preview is not None:
            self.preview.close()

    def eventFilter(self, watched, event):
        if watched is not self.scene.canvas or self.mode is None or not self.scene.alive:
            return False
        kind = event.type()
        if kind == QEvent.Type.KeyPress and event.key() == Qt.Key.Key_Escape:
            self.start()
            return True
        if kind == QEvent.Type.MouseButtonPress and event.button() == Qt.MouseButton.LeftButton:
            self.pressed = event_point(event)
            return True
        if kind == QEvent.Type.MouseButtonRelease and event.button() == Qt.MouseButton.LeftButton and self.pressed is not None:
            point, self.pressed = self.pressed, None
            if (event_point(event) - point).manhattanLength() <= 4:
                args, options = scene_image_parameters(self.scene.canvas)
                rect = QRectF(0, 0, watched.width(), watched.height())
                project = camera_projection(*args[3:5], rect, args[5], orthographic=options["orthographic"],
                                            map_target=options["map_target"])
                self.click(project, (point.x(), point.y()), self.mode, self.panel, native=True)
            return True
        return False

    def click(self, project, xy, mode, panel, *, native=False):
        if not project.view.contains(*xy):
            return
        hit = pick(self.scene, project, np.asarray(xy), native=native)
        if hit is None:
            result = text("No visible feature at this point.", "No hay un elemento visible en ese punto.",
                          "Não há feição visível nesse ponto.")
        else:
            xyz = hit.xyz(self.scene)
            result = self.describe(hit, xyz, mode)
        panel.output.setPlainText(result)
        return hit

    def describe(self, hit, xyz, mode):
        x, y, z = xyz
        point = f"X {x:.3f}   Y {y:.3f}   Z {z:.3f} m"
        if mode == "measure":
            if self.first is None:
                self.first = xyz
                return point + "\n" + text("Click the second point.", "Seleccione el segundo punto.",
                                            "Selecione o segundo ponto.")
            spatial, horizontal, dz = distances(self.first, xyz)
            self.first = None
            return "\n".join((point, f"3D {spatial:.3f} m   ·   XY {horizontal:.3f} m   ·   ΔZ {dz:+.3f} m"))
        if mode == "depth":
            ground = ground_at(self.scene, xyz, vertical_reference(hit.entry, hit.layer))
            if not np.isfinite(ground):
                return point + "\n" + text("No terrain coverage here.", "No hay terreno en este punto.",
                                            "Não há terreno neste ponto.")
            difference = ground - z
            amount = f"{abs(difference):.3f}".rstrip("0").rstrip(".")
            if difference < -0.0005:
                relation = text("{m} m above terrain", "{m} m sobre el terreno", "{m} m acima do terreno")
            else:
                relation = text("Depth {m} m", "Profundidad {m} m", "Profundidade {m} m")
            return point + "\n" + text("Terrain", "Terreno", "Terreno") + f" {ground:.3f} m   ·   " + relation.format(m=amount)
        title, field, units, value, attributes = hit_value(hit, xyz)
        settings = self.scene.canvas.mapSettings()
        crs = settings.crs().authid() or settings.crs().description()
        caption = f"{point}   ·   {crs}\n{title}"
        if field and not QgsVariantUtils.isNull(value):
            caption += f"   ·   {inversion_property_label(field)} {value:.7g} {units}".rstrip()
        if attributes:
            labels = {"cell_id": text("Cell ID", "ID de celda", "ID da célula")}
            caption += "\n" + "   ·   ".join(f"{labels.get(key, key)} {value}" for key, value in attributes.items()
                                              if value is not None and key != field)
        return caption


def prompt(mode):
    return (text("Click the first point.", "Seleccione el primer punto.", "Selecione o primeiro ponto.")
            if mode == "measure" else text("Click a visible feature.", "Seleccione un elemento visible.",
                                           "Selecione uma feição visível."))


class ScenePreview(QDialog):
    def __init__(self, controller):
        super().__init__(controller.scene)
        self.controller = controller
        self.setWindowTitle(text("TerraWorkbench preview", "Vista previa de TerraWorkbench", "Prévia do TerraWorkbench"))
        layout = QVBoxLayout(self)
        row = QHBoxLayout()
        self.mode = QComboBox()
        for key, label in tools().items():
            self.mode.addItem(label, key)
        self.mode.currentIndexChanged.connect(self.reset)
        row.addWidget(self.mode)
        refresh = QPushButton(text("Refresh view", "Actualizar vista", "Atualizar vista"))
        refresh.clicked.connect(self.refresh)
        row.addWidget(refresh)
        row.addStretch()
        layout.addLayout(row)
        self.image = QLabel()
        self.image.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        self.image.setCursor(Qt.CursorShape.CrossCursor)
        self.image.installEventFilter(self)
        layout.addWidget(self.image)
        self.panel = ResultPanel(self)
        layout.addWidget(self.panel)
        self.project = None
        self.layers = ()
        self.first = None
        self.pixmap = None
        self.marks = []
        self.reset()

    def reset(self):
        self.first = None
        self.marks.clear()
        if self.pixmap is not None:
            self.image.setPixmap(self.pixmap)
        self.panel.output.setPlainText(prompt(self.mode.currentData()))

    def refresh(self):
        scene = self.controller.scene
        if not scene.alive or not scene.entries:
            return
        args, options = scene_image_parameters(scene.canvas)
        image, self.project = render_scene_image(*args, size=(1000, 620), engine="painter", **options)
        self.pixmap = QPixmap.fromImage(image)
        self.layers = tuple(scene.canvas.tw_visible_layers)
        self.reset()

    def eventFilter(self, watched, event):
        if (watched is self.image and event.type() == QEvent.Type.MouseButtonRelease and event.button() == Qt.MouseButton.LeftButton
                and self.project is not None and self.controller.scene.alive):
            if self.layers != tuple(self.controller.scene.canvas.tw_visible_layers):
                self.refresh()
                return True
            position = event_point(event)
            mode = self.mode.currentData()
            native_first, self.controller.first = self.controller.first, self.first
            try:
                hit = self.controller.click(self.project, (position.x(), position.y()), mode, self.panel)
                if hit is not None:
                    if mode != "measure" or self.first is None:
                        self.marks.clear()
                    self.marks.append(position)
                    self.draw_marks()
                self.first = self.controller.first
            finally:
                self.controller.first = native_first
            return True
        return super().eventFilter(watched, event)

    def draw_marks(self):
        pixmap = self.pixmap.copy()
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        for color, width in (("#182431", 4), ("#ffffff", 1.5)):
            painter.setPen(QPen(QColor(color), width))
            if len(self.marks) == 2:
                painter.drawLine(*self.marks)
            for mark in self.marks:
                painter.drawEllipse(mark, 6, 6)
        painter.end()
        self.image.setPixmap(pixmap)
