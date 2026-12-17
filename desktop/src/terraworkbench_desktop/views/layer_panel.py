"""Editable map layer stack."""

from dataclasses import replace

from PySide6.QtCore import QSignalBlocker, Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QDockWidget,
    QFrame,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QScrollArea,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from ..engine.i18n import tr, bind_view

from ._compat import RasterLayer, translate

_RAMPS = (
    "viridis",
    "inferno",
    "magma",
    "cividis",
    "greys",
    "terrain",
    "spectral_r",
    "rdbu_r",
)
_STRETCHES = (
    ("P2–P98", "p2_p98"),
    ("Ecualizado", "equalize"),
    ("Min–Max", "minmax"),
    ("Cotas fijas", "fixed"),
)


class LayerPanelDock(QDockWidget):
    provenance_requested = Signal(str)

    def __init__(self, canvas=None, parent=None):
        if canvas is not None and not hasattr(canvas, "layers_changed"):
            parent, canvas = canvas, getattr(canvas, "map", None)
        super().__init__(tr('Capas'), parent)
        self.setObjectName("layerPanelDock")
        body = QWidget()
        scroll = QScrollArea(self)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidgetResizable(True)
        scroll.setWidget(body)
        self.setWidget(scroll)
        self.canvas = None
        self.layers_list = QListWidget()
        self.layers_list.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.layers_list.setAccessibleName(tr('Capas del mapa'))
        self.ramp = QComboBox()
        self.ramp.addItems(_RAMPS)
        self.stretch = QComboBox()
        for label, value in _STRETCHES:
            self.stretch.addItem(tr(label), value)
        self.opacity = QSlider(Qt.Orientation.Horizontal)
        self.opacity.setRange(0, 100)
        self.hillshade = QCheckBox(tr('Sombreado (Hillshade)'))
        self.minimum = QLineEdit()
        self.maximum = QLineEdit()
        self.message = QLabel()
        self.message.setWordWrap(True)
        self.zoom = QPushButton(tr('Zoom a capa'))
        self.review = QPushButton(tr("grid.review.title"))
        self.history = QPushButton(tr('Ver historial de procesamiento'))
        self.remove = QPushButton(tr('Quitar capa'))
        form = QFormLayout()
        form.addRow(tr('Rampa'), self.ramp)
        form.addRow(tr('Estiramiento'), self.stretch)
        form.addRow(tr('Mínimo fijo'), self.minimum)
        form.addRow(tr('Máximo fijo'), self.maximum)
        form.addRow(translate("raster.opacity", "Opacidad"), self.opacity)
        form.addRow(self.hillshade)
        buttons = QHBoxLayout()
        buttons.addWidget(self.zoom)
        buttons.addWidget(self.remove)
        layout = QVBoxLayout(body)
        layout.addWidget(self.layers_list, 1)
        layout.addLayout(form)
        layout.addWidget(self.message)
        layout.addLayout(buttons)
        layout.addWidget(self.history)
        layout.addWidget(self.review)

        self.layers_list.currentItemChanged.connect(self._load)
        self.layers_list.itemChanged.connect(self._visibility)
        self.layers_list.model().rowsMoved.connect(self._reorder)
        self.ramp.currentTextChanged.connect(self._apply)
        self.stretch.currentIndexChanged.connect(self._apply)
        self.hillshade.toggled.connect(self._apply)
        self.opacity.valueChanged.connect(self._apply_opacity)
        self.minimum.editingFinished.connect(self._apply)
        self.maximum.editingFinished.connect(self._apply)
        self.zoom.clicked.connect(self._zoom)
        self.review.clicked.connect(self._review)
        self.history.clicked.connect(self._history)
        self.remove.clicked.connect(self._remove)
        if canvas is not None:
            self.set_canvas(canvas)
        else:
            self._load()

        self._translation = bind_view(self, exclude=(self.layers_list,))

    def set_canvas(self, canvas):
        if self.canvas is not None:
            self.canvas.layers_changed.disconnect(self.refresh)
            self.canvas.render_failed.disconnect(self.message.setText)
        self.canvas = canvas
        canvas.layers_changed.connect(self.refresh)
        canvas.render_failed.connect(self.message.setText)
        self.refresh()

    def _key(self):
        item = self.layers_list.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item is not None else None

    def refresh(self):
        key = self._key()
        with QSignalBlocker(self.layers_list):
            self.layers_list.clear()
            for layer_id, layer in reversed(self.canvas.layers.items()):
                item = QListWidgetItem(layer.name, self.layers_list)
                item.setData(Qt.ItemDataRole.UserRole, layer_id)
                item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                item.setCheckState(
                    Qt.CheckState.Checked if layer.visible else Qt.CheckState.Unchecked
                )
                if key == layer_id:
                    self.layers_list.setCurrentItem(item)
            if self.layers_list.currentItem() is None:
                self.layers_list.setCurrentRow(0)
        self._load()

    def _visibility(self, item):
        if self.canvas is not None:
            self.canvas.update_layer(
                item.data(Qt.ItemDataRole.UserRole),
                visible=item.checkState() == Qt.CheckState.Checked,
            )

    def _reorder(self, *args):
        keys = [
            self.layers_list.item(row).data(Qt.ItemDataRole.UserRole)
            for row in reversed(range(self.layers_list.count()))
        ]
        self.canvas.reorder_layers(keys)

    def _load(self, *_):
        key = self._key()
        layer = self.canvas.layers.get(key) if self.canvas is not None else None
        scalar = layer is not None and (
            not layer.is_rgba
            if isinstance(layer, RasterLayer)
            else layer.values is not None
        )
        for widget in (self.zoom, self.history, self.remove, self.opacity):
            widget.setEnabled(layer is not None)
        self.ramp.setEnabled(scalar)
        self.stretch.setEnabled(scalar)
        self.hillshade.setEnabled(scalar and isinstance(layer, RasterLayer))
        self.review.setEnabled(scalar and isinstance(layer, RasterLayer) and bool(layer.path))
        if layer is not None:
            spec = layer.colormap
            with (
                QSignalBlocker(self.ramp),
                QSignalBlocker(self.stretch),
                QSignalBlocker(self.opacity),
                QSignalBlocker(self.hillshade),
            ):
                if self.ramp.findText(spec.name) < 0:
                    self.ramp.addItem(spec.name)
                self.ramp.setCurrentText(spec.name)
                index = self.stretch.findData(spec.stretch)
                self.stretch.setCurrentIndex(max(0, index))
                self.opacity.setValue(round(spec.opacity * 100))
                self.hillshade.setChecked(spec.hillshade)
                self.minimum.setText("" if spec.vmin is None else str(spec.vmin))
                self.maximum.setText("" if spec.vmax is None else str(spec.vmax))
        for widget in (self.minimum, self.maximum):
            widget.setEnabled(scalar and self.stretch.currentData() == "fixed")
        self.message.clear()

    def _apply_opacity(self, value):
        key = self._key()
        if key is not None:
            spec = self.canvas.layers[key].colormap
            self.canvas.update_layer(key, colormap=replace(spec, opacity=value / 100))

    def _apply(self, *_):
        key = self._key()
        if key is None:
            return
        import math

        fixed = self.stretch.currentData() == "fixed"
        self.minimum.setEnabled(fixed)
        self.maximum.setEnabled(fixed)
        spec = self.canvas.layers[key].colormap
        try:
            lo = float(self.minimum.text()) if self.minimum.text().strip() else None
            hi = float(self.maximum.text()) if self.maximum.text().strip() else None
            if fixed and (
                lo is None
                or hi is None
                or not math.isfinite(lo)
                or not math.isfinite(hi)
                or not lo < hi
            ):
                raise ValueError
        except ValueError:
            self.message.setText(
                tr('Indique un mínimo y un máximo finitos, en orden ascendente.')
            )
            return
        self.message.clear()
        self.canvas.update_layer(
            key,
            colormap=replace(
                spec,
                name=self.ramp.currentText(),
                stretch=self.stretch.currentData(),
                vmin=lo,
                vmax=hi,
                hillshade=self.hillshade.isChecked(),
            ),
        )

    def _zoom(self):
        key = self._key()
        if key is not None:
            self.canvas.zoom_to_layer(key)

    def _review(self):
        from .grid_review import open_grid_review

        key = self._key()
        if key is not None:
            open_grid_review(self, self.canvas.layers[key])

    def _history(self):
        key = self._key()
        if key is not None:
            self.provenance_requested.emit(key)

    def _remove(self):
        key = self._key()
        if key is not None:
            self.canvas.remove_layer(key)
