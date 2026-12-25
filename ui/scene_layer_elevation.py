"""Edit the native QGIS elevation settings of 2D project layers."""

from pathlib import Path

from qgis.core import Qgis, QgsExpression, QgsProject, QgsRasterLayer, QgsRectangle, QgsVectorLayer, QgsWkbTypes
from qgis.gui import QgsFieldExpressionWidget
from qgis.PyQt.QtWidgets import QComboBox, QDialog, QDialogButtonBox, QFormLayout, QLabel

from ..qgis_plugin.scene_layer_elevation import CLAMPING, apply_layer_elevation, elevation_expression, update_native_3d
from ..qgis_plugin.scene_vector_z import SOURCE_ID, export_vector_z, publish_vector_z
from .host_errors import host_error
from .i18n import text
from .scene_map_dialog import MapPlacement, dem_layers, render_project_map, transformed_extent


def elevation_title():
    return text("Layer elevation…", "Elevación de la capa…", "Elevação da camada…")


class SceneLayerElevationDialog(QDialog):
    def __init__(self, scene):
        super().__init__(scene)
        self.scene = scene
        self.setWindowTitle(elevation_title())
        self.form = QFormLayout(self)
        self.layer = QComboBox()
        for layer in QgsProject.instance().mapLayers().values():
            if isinstance(layer, QgsRasterLayer) or (
                isinstance(layer, QgsVectorLayer) and layer.isSpatial() and not QgsWkbTypes.hasZ(layer.wkbType())
            ):
                self.layer.addItem(layer.name(), layer.id())
        self.form.addRow(text("Project layer", "Capa del proyecto", "Camada do projeto"), self.layer)
        self.mode = QComboBox()
        self.form.addRow(text("Elevation mode", "Modo de elevación", "Modo de elevação"), self.mode)
        self.elevation = MapPlacement.number()
        self.form.addRow(text("Fixed elevation (m)", "Cota fija (m)", "Cota fixa (m)"), self.elevation)
        self.offset = MapPlacement.number()
        self.offset.setToolTip(text(
            "Add this distance in metres to the selected layer’s elevation.",
            "Suma esta distancia en metros a la cota de la capa seleccionada.",
            "Some esta distância em metros à cota da camada selecionada.",
        ))
        self.form.addRow(text("Z offset (m)", "Desplazamiento Z (m)", "Deslocamento Z (m)"), self.offset)
        self.expression = QgsFieldExpressionWidget()
        self.form.addRow(text("Z field or expression", "Campo o expresión de Z", "Campo ou expressão de Z"),
                         self.expression)
        self.dem = QComboBox()
        terrain = QgsProject.instance().elevationProperties().terrainProvider()
        current = terrain.layer() if hasattr(terrain, "layer") else None
        self.dem.addItem(text("Keep project terrain", "Conservar terreno del proyecto",
                              "Manter o terreno do projeto"), None)
        for layer in dem_layers():
            self.dem.addItem(layer.name(), layer.id())
        if current is not None and self.dem.findData(current.id()) >= 0:
            self.dem.setCurrentIndex(self.dem.findData(current.id()))
        self.form.addRow(text("Terrain elevation model (DEM)", "Modelo digital de elevación (MDE)", "Modelo digital de elevação (MDE)"), self.dem)
        self.message = QLabel()
        self.message.setWordWrap(True)
        self.form.addRow(self.message)
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.buttons.button(QDialogButtonBox.StandardButton.Ok).setText(text("Apply", "Aplicar", "Aplicar"))
        self.buttons.button(QDialogButtonBox.StandardButton.Cancel).setText(text("Cancel", "Cancelar", "Cancelar"))
        self.form.addRow(self.buttons)
        self.buttons.accepted.connect(self.submit)
        self.buttons.rejected.connect(self.reject)
        self.layer.currentIndexChanged.connect(self.load_layer)
        self.mode.currentIndexChanged.connect(self.refresh_mode)
        self.load_layer()
        self.resize(520, self.sizeHint().height())

    def project_layer(self):
        return QgsProject.instance().mapLayer(self.layer.currentData() or "")

    def load_layer(self):
        layer = self.project_layer()
        self.buttons.button(QDialogButtonBox.StandardButton.Ok).setEnabled(layer is not None)
        self.mode.clear()
        if isinstance(layer, QgsVectorLayer):
            for key, label in (
                ("absolute", text("Absolute", "Absoluta", "Absoluta")),
                ("relative", text("Relative to terrain", "Relativa al terreno", "Relativa ao terreno")),
                ("terrain", text("Clamp to terrain", "Sobre el terreno", "Sobre o terreno")),
            ):
                self.mode.addItem(label, key)
            props = layer.elevationProperties()
            key = next(key for key, value in CLAMPING.items() if value == props.clamping())
            self.mode.setCurrentIndex(self.mode.findData(key))
            self.expression.setLayer(layer)
            self.expression.setField(layer.customProperty("TerraWorkbench/elevationExpression", ""))
            self.offset.setValue(props.zOffset())
        elif isinstance(layer, QgsRasterLayer):
            self.mode.addItem(text("Fixed elevation", "Cota fija", "Cota fixa"), "fixed")
            self.mode.addItem(text("Offset elevation samples", "Desplazar valores de elevación",
                                   "Deslocar valores de elevação"), "offset")
            self.mode.addItem(text("Drape over DEM", "Drapear sobre MDE", "Drapear sobre MDE"), "drape")
            props = layer.elevationProperties()
            default = "offset" if props.isEnabled() and props.mode() == Qgis.RasterElevationMode.RepresentsElevationSurface else "fixed"
            self.mode.setCurrentIndex(self.mode.findData(layer.customProperty("TerraWorkbench/rasterElevationMode", default)))
            self.offset.setValue(props.zOffset())
            fixed = props.fixedRange()
            value = fixed.lower() - props.zOffset() if props.isEnabled() and not fixed.isInfinite() else 0.
            self.elevation.setValue(value)
        self.refresh_mode()

    def refresh_mode(self):
        vector = isinstance(self.project_layer(), QgsVectorLayer)
        mode = self.mode.currentData()
        for widget, visible in ((self.expression, vector), (self.elevation, mode == "fixed"),
                                (self.dem, mode in {"relative", "terrain", "drape"})):
            widget.setVisible(visible)
            self.form.labelForField(widget).setVisible(visible)
        self.message.setText(text(
            "The selected DEM becomes the project terrain.",
            "El MDE seleccionado pasa a ser el terreno del proyecto.",
            "O MDE selecionado se torna o terreno do projeto.",
        ) if mode in {"relative", "terrain", "drape"} else "")
        if self.project_layer() is None:
            self.message.setText(text(
                "Add a raster or a 2D vector layer to the QGIS project to set its elevation.",
                "Agrega un ráster o una capa vectorial 2D al proyecto de QGIS para ajustar su elevación.",
                "Adicione um raster ou uma camada vetorial 2D ao projeto QGIS para ajustar a elevação.",
            ))
        if mode == "offset":
            self.message.setText(text(
                "This raster becomes the project terrain with the specified offset.",
                "Este ráster pasa a ser el terreno del proyecto con el desplazamiento indicado.",
                "Este raster se torna o terreno do projeto com o deslocamento informado.",
            ))

    def submit(self):
        layer, mode = self.project_layer(), self.mode.currentData()
        if layer is None:
            return
        dem = QgsProject.instance().mapLayer(self.dem.currentData() or "") if self.dem.isVisibleTo(self) else None
        expression = self.expression.asExpression() if isinstance(layer, QgsVectorLayer) else ""
        try:
            if expression and QgsExpression(expression).hasParserError():
                raise ValueError(QgsExpression(expression).parserErrorString())
            if mode == "drape" and (dem is None or dem is layer):
                raise ValueError(text("Choose a separate DEM.", "Elige un MDE distinto.", "Escolha um MDE diferente."))
            if mode == "offset" and layer not in list(dem_layers()):
                raise ValueError(text("Choose fixed elevation or draping for a colour map.",
                                      "Elige cota fija o drapeado para un mapa de color.",
                                      "Escolha cota fixa ou drapeamento para um mapa colorido."))
            offset = self.offset.value()
            if isinstance(layer, QgsRasterLayer) and mode in {"fixed", "drape"}:
                if not self.scene.entries or self.scene.import_task is not None:
                    raise ValueError(text("Finish the current scene import first.", "Termina primero la importación en curso.",
                                          "Conclua primeiro a importação em andamento."))
                if not self.place_raster(layer, mode, offset, dem):
                    return
            vector_path = None
            if expression:
                directory = Path(self.scene.frame_owner.record["path"]).parent
                vector_path = export_vector_z(layer, elevation_expression(expression, offset), offset, directory)
            if mode == "offset":
                dem = layer
            apply_layer_elevation(layer, mode, offset, elevation=self.elevation.value(), expression=expression, dem=dem)
            canvases = [canvas for canvas in self.scene.iface.mapCanvases3D() if canvas is not self.scene.canvas]
            if vector_path is not None:
                title = f"{layer.name()} · 3D"
                derived = publish_vector_z(layer, vector_path, title)
                apply_layer_elevation(derived, "absolute" if mode == "absolute" else "relative", 0.)
                update_native_3d(derived, canvases, dem=dem, replace=(layer,))
            elif isinstance(layer, QgsVectorLayer) or mode == "offset":
                previous = [item for item in QgsProject.instance().mapLayers().values()
                            if item.customProperty(SOURCE_ID) == layer.id()]
                update_native_3d(layer, canvases, dem=dem, terrain_offset=offset if mode == "offset" else 0.,
                                 replace=previous)
            self.accept()
        except (ValueError, OSError, RuntimeError) as error:
            self.message.setText(host_error(error))

    def place_raster(self, layer, mode, offset, dem):
        from ..qgis_plugin.scene_planar import planar_asset

        crs = self.scene.canvas.mapSettings().crs()
        extent = transformed_extent(layer.extent(), layer.crs(), crs)
        terrain = None
        if mode == "drape":
            terrain = dict(kind="dem", path=dem.source(), crs=dem.crs().toWkt())
            coverage = transformed_extent(dem.extent(), dem.crs(), crs)
            extent = extent.intersect(coverage)
        if extent.isEmpty():
            raise ValueError(text("There is no usable map overlap.", "No hay una extensión de mapa utilizable.",
                                  "Não há uma extensão de mapa utilizável."))
        z = offset if terrain else self.elevation.value() + offset
        coordinates = (z, extent.xMinimum(), extent.yMinimum(), extent.xMaximum(), extent.yMaximum())
        options = dict(mode="drape" if terrain else "horizontal", coordinates=coordinates, terrain=terrain,
                       resolution=64)
        destination = Path(self.scene.frame_owner.record["path"]).parent
        source = render_project_map(self, layer, QgsRectangle(extent), crs, options, destination)
        if source is None:
            return False
        self.scene.view_tools.start_asset_task(elevation_title(), planar_asset, source, destination, options,
                                               native_layer=layer)
        return True
