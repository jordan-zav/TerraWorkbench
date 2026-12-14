"""Select scene context and show its independent colour scales."""

from dataclasses import dataclass, replace

from qgis.core import QgsCoordinateReferenceSystem, QgsProject, QgsRasterLayer, QgsVectorLayer, QgsWkbTypes
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtWidgets import (
    QComboBox, QDialog, QDialogButtonBox, QFormLayout, QLabel, QLineEdit, QListWidget,
    QPushButton, QVBoxLayout, QWidget,
)

from ..qgis_plugin.scene_context import dem_surface, raster_grid, terrain_grid, vector_context
from .drillhole_plugins import add_plugin_information
from .host_errors import host_error
from .i18n import text


def context_label():
    return text("Drillholes and context", "Sondajes y contexto", "Sondagens e contexto")


@dataclass(frozen=True)
class ContextSelection:
    vectors: tuple = ()
    dem: str = ""
    raster: str = ""
    raster_units: str = ""

    def snapshot(self, model, *, safe=False):
        from ..qgis_plugin.integrated_scene_project import drillhole_layers

        project = QgsProject.instance()
        crs = QgsCoordinateReferenceSystem(model.crs)

        def layer(key):
            found = project.mapLayer(key)
            if found is None or not found.isValid():
                raise ValueError(text("A selected layer has been removed or is unavailable.",
                                      "Una capa seleccionada se quitó o no está disponible.",
                                      "Uma camada selecionada foi removida ou está indisponível."))
            return found

        drillholes = {item.id() for item in drillhole_layers(project)}
        vectors = tuple(vector_context(layer(key), crs, field=field, elevation=z,
                                       category="drillholes" if key in drillholes else "flight")
                        for key, field, z in self.vectors)
        terrain = dem_surface(terrain_grid(layer(self.dem), crs, model.bounds, nodes=24 if safe else 48)) if self.dem else None
        drape = (replace(raster_grid(layer(self.raster), crs, model.bounds), units=self.raster_units)
                 if self.raster and not safe else None)
        return vectors, terrain, drape


class ContextDialog(QDialog):
    def __init__(self, parent, selection):
        super().__init__(parent)
        self.setWindowTitle(context_label())
        self.resize(530, 590)
        self.model = parent.model
        self.selection = selection
        self.vectors = list(selection.vectors)
        self.project = QgsProject.instance()
        form = QFormLayout(self)
        add_plugin_information(form, self, parent.viewer.iface)
        help_text = QLabel(text(
            "Context layers require compatible vertical references and positive-up elevations in metres. "
            "Survey stations or flight lines without geometry Z require an absolute elevation field.",
            "Se requieren elevaciones compatibles, en metros y con Z positiva hacia arriba. Las estaciones "
            "o líneas de vuelo sin Z requieren un campo de cota absoluta.",
            "Use camadas do projeto com elevações compatíveis em metros, Z para cima. "
            "Para estações ou linhas de voo sem Z, selecione um campo de elevação absoluta."))
        help_text.setWordWrap(True)
        form.addRow(help_text)
        none = text("None", "Ninguno", "Nenhum")
        self.layer = QComboBox()
        self.layer.addItem(none, "")
        self.field = QComboBox()
        self.elevation = QComboBox()
        self.dem = QComboBox()
        self.raster = QComboBox()
        for combo in (self.dem, self.raster):
            combo.addItem(none, "")
        for item in sorted(self.project.mapLayers().values(), key=lambda layer: layer.name().casefold()):
            if not item.isValid() or item.customProperty("TerraWorkbench/scene3D", False):
                continue
            if isinstance(item, QgsVectorLayer) and item.geometryType() in (
                    QgsWkbTypes.LineGeometry, QgsWkbTypes.PointGeometry):
                self.layer.addItem(item.name(), item.id())
            if isinstance(item, QgsRasterLayer):
                for combo in (self.dem, self.raster):
                    combo.addItem(item.name(), item.id())
        self.layer.currentIndexChanged.connect(self.set_fields)
        form.addRow(text("Project layer", "Capa del proyecto", "Camada do projeto"), self.layer)
        form.addRow(text("Numeric colour field", "Campo numérico de color", "Campo numérico de cor"), self.field)
        form.addRow(text("Elevation field (m)", "Campo de elevación (m)", "Campo de elevação (m)"), self.elevation)
        add = QPushButton(text("Add layer", "Añadir capa", "Adicionar camada"))
        add.clicked.connect(self.add_vector)
        form.addRow(add)
        self.layers = QListWidget()
        self.layers.setMaximumHeight(105)
        self.refresh_vectors()
        form.addRow(self.layers)
        if getattr(parent, "scene", None) is not None:
            detect = QPushButton(text("Detect drillholes", "Detectar sondajes", "Detectar sondagens"))
            detect.clicked.connect(self.detect_drillholes)
            form.addRow(detect)
        remove = QPushButton(text("Remove selected layer", "Quitar capa seleccionada", "Remover camada selecionada"))
        remove.clicked.connect(self.remove_vector)
        form.addRow(remove)
        self.dem.setCurrentIndex(max(0, self.dem.findData(selection.dem)))
        self.raster.setCurrentIndex(max(0, self.raster.findData(selection.raster)))
        self.units = QLineEdit(selection.raster_units)
        form.addRow(text("DEM (band 1, m)", "MDE (banda 1, m)", "MDE (banda 1, m)"), self.dem)
        form.addRow(text("Drape raster (band 1)", "Ráster sobre el terreno (banda 1)", "Raster para sobreposição (banda 1)"), self.raster)
        form.addRow(text("Drape value units", "Unidades del ráster sobre el terreno", "Unidades do raster sobreposto"), self.units)
        self.status = QLabel()
        self.status.setWordWrap(True)
        form.addRow(self.status)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)
        self.set_fields()

    def set_fields(self):
        source = self.project.mapLayer(self.layer.currentData())
        self.field.clear()
        self.elevation.clear()
        self.field.addItem(text("Single colour", "Color único", "Cor única"), "")
        self.elevation.addItem(text("Geometry Z", "Z de la geometría", "Z da geometria"), "")
        if source is not None:
            for field in source.fields():
                # Imported delimited layers may store numeric columns as text.
                self.field.addItem(field.name(), field.name())
                self.elevation.addItem(field.name(), field.name())

    def refresh_vectors(self):
        self.layers.clear()
        for key, field, z in self.vectors:
            layer = self.project.mapLayer(key)
            self.layers.addItem(" · ".join(filter(None, (layer.name() if layer else key, field, z))))

    def detect_drillholes(self):
        from ..qgis_plugin.integrated_scene_project import drillhole_color_fields, drillhole_layers

        selected = {key for key, _, _ in self.vectors}
        proposals = [(layer.id(), next(iter(drillhole_color_fields(layer)), ""), "")
                     for layer in drillhole_layers(self.project) if layer.id() not in selected]
        self.vectors.extend(proposals[:8-len(self.vectors)])
        self.refresh_vectors()

    def add_vector(self):
        key = self.layer.currentData()
        source = self.project.mapLayer(key)
        elevation = self.elevation.currentData()
        if source is None:
            return
        if not (elevation or QgsWkbTypes.hasZ(source.wkbType())):
            self.status.setText(text("Select an elevation field for this 2D layer.",
                                     "La capa 2D requiere un campo de elevación.",
                                     "Selecione um campo de elevação para esta camada 2D."))
            return
        item = (key, self.field.currentData(), elevation)
        if item not in self.vectors:
            if len(self.vectors) >= 8:
                self.status.setText(text("Up to eight vector layers.", "Hasta ocho capas vectoriales.",
                                         "Até oito camadas vetoriais."))
                return
            self.vectors.append(item)
        self.status.clear()
        self.refresh_vectors()

    def remove_vector(self):
        index = self.layers.currentRow()
        if index >= 0:
            self.vectors.pop(index)
            self.refresh_vectors()
            self.status.clear()

    def accept(self):
        selection = ContextSelection(tuple(self.vectors), self.dem.currentData(), self.raster.currentData(),
                                     self.units.text().strip())
        try:
            self.snapshot = selection.snapshot(self.model)
        except ValueError as error:
            self.status.setText(str(error))
            return
        except Exception as error:
            self.status.setText(host_error(error))
            return
        self.selection = selection
        super().accept()


class ContextLegend(QWidget):
    def __init__(self):
        super().__init__()
        self.layout_ = QVBoxLayout(self)
        self.layout_.setContentsMargins(0, 0, 0, 0)

    def update_scales(self, record, visible_parts):
        from .inversion_review import ColorBar

        while self.layout_.count():
            item = self.layout_.takeAt(0)
            item.widget().hide()
            item.widget().deleteLater()
        for part, (name, field, _geometry, state) in record.get("context", {}).items():
            if part in visible_parts and field:
                label = QLabel(f"{name} · {field}")
                label.setTextFormat(Qt.PlainText)
                label.setWordWrap(True)
                bar = ColorBar()
                bar.set_state(state, "")
                self.layout_.addWidget(label)
                self.layout_.addWidget(bar)
