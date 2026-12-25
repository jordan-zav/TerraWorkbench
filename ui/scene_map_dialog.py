"""Shared placement controls for project maps and dropped colour rasters."""

from pathlib import Path

from osgeo import gdal
from qgis.core import (
    Qgis, QgsCoordinateTransform, QgsProject, QgsRasterLayer, QgsRectangle, QgsSingleBandPseudoColorRenderer,
    QgsVectorLayer,
)
from qgis.gui import QgsProjectionSelectionWidget
from qgis.PyQt.QtWidgets import (
    QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout, QHBoxLayout, QLabel,
    QLineEdit, QProgressDialog, QPushButton, QSpinBox, QVBoxLayout, QWidget,
)

from ..qgis_plugin.georamp import DISPLAY_UNITS_PROPERTY
from ..qgis_plugin.scene_map_render import render_map_layer
from ..qgis_plugin.scene_raster_kind import is_image
from ..terraworkbench_core.scene_raster_style import raster_product
from .host_errors import host_error
from .i18n import text
from .numeric_widgets import CompactDoubleSpinBox
from .scene_map_style import MapStyle


def map_title():
    return text("Place map on a plane…", "Colocar mapa en un plano…", "Colocar mapa em um plano…")


def dem_layers():
    for layer in QgsProject.instance().mapLayers().values():
        if not isinstance(layer, QgsRasterLayer) or layer.providerType() != "gdal" or not layer.crs().isValid():
            continue
        dataset = gdal.OpenEx(layer.source(), gdal.OF_RASTER | gdal.OF_READONLY)
        if not dataset or not dataset.RasterCount or is_image(dataset):
            continue
        units = dataset.GetRasterBand(1).GetUnitType() or dataset.GetMetadataItem("TW_UNIT")
        if dataset.GetMetadataItem("VERTICAL_REFERENCE") or raster_product(layer.name(), units) == "dem":
            yield layer


def scene_terrain(scene):
    if scene is not None:
        for entry in scene.entries:
            record = entry.record
            for layer in entry.layers:
                part = layer.customProperty("TerraWorkbench/scenePart")
                if (part == "terrain" or part == "drape" and record.get("import_kind") in {"grid", "raster"}
                        or part == "isosurfaces" and record.get("import_kind") in {"obj", "tsurf", "mesh"}):
                    key = scene.element_key(entry, part)
                    offset = scene.options.get(key, {}).get("z_offset", 0.)
                    span = entry.model.bounds[1] - entry.model.bounds[0]
                    yield layer.name(), dict(kind="surface", path=record["path"], part=f"{part}_xyz", offset=offset,
                                             dem=part != "isosurfaces", display_lift=.0005 * min(span[:2]) if part == "drape" else 0.)
    for layer in dem_layers():
        yield layer.name(), dict(kind="dem", path=layer.source(), crs=layer.crs().toWkt(), id=layer.id())


def transformed_extent(extent, source, target):
    if source.isValid() and target.isValid() and source != target:
        extent = QgsCoordinateTransform(source, target, QgsProject.instance()).transformBoundingBox(extent)
    return extent


def layer_ramp(layer):
    renderer = layer.renderer() if isinstance(layer, QgsRasterLayer) else None
    if isinstance(renderer, QgsSingleBandPseudoColorRenderer) and renderer.shader():
        shader = renderer.shader().rasterShaderFunction()
        ramp = shader.sourceColorRamp() if shader else None
        if ramp:
            return [(i / 64, ramp.color(i / 64).name()) for i in range(65)]
        if shader and hasattr(shader, "colorRampItemList"):
            entries = [item for item in shader.colorRampItemList() if abs(item.value) < float("inf")]
            if len(entries) >= 2 and entries[-1].value > entries[0].value:
                lo, hi = entries[0].value, entries[-1].value
                return sorted({(item.value - lo) / (hi - lo): item.color.name() for item in entries}.items())
    return None


def render_project_map(parent, layer, extent, crs, options, destination):
    progress = QProgressDialog(text("Rendering map…", "Renderizando mapa…", "Renderizando mapa…"),
                               text("Cancel", "Cancelar", "Cancelar"), 0, 0, parent)
    progress.setWindowModality(parent.windowModality())
    progress.show()
    try:
        resolution = options["resolution"] or (256 if options["mode"] in {"drape", "floating"} else 64)
        if isinstance(layer, QgsRasterLayer) and options["mode"] in {"drape", "floating"}:
            from ..qgis_plugin.scene_planar import MAX_TEXTURE_SIDE

            resolution = min(MAX_TEXTURE_SIDE, max(2, layer.width(), layer.height()))
        path = render_map_layer(layer, extent, crs, resolution, destination, progress=progress)
    finally:
        progress.close()
    options.update(title=layer.name(), use_extent=True, rendered=True)
    return path


class MapPlacement(QWidget):
    def __init__(self, scene, crs, source=None, *, product=None, raster=False, ramp=None, units="", allow_vertical=True):
        super().__init__()
        self.scene, self.crs, self.source = scene, crs, source
        self.raster = raster
        self.level_error = None
        self.form = QFormLayout(self)
        if scene is None:
            self.target = QgsProjectionSelectionWidget()
            self.target.setCrs(crs)
            self.form.addRow(text("Scene CRS", "CRS de la escena", "SRC da cena"), self.target)
            self.target.crsChanged.connect(self.change_crs)
        self.mode = QComboBox()
        for key, label in (
            ("horizontal", text("Fixed elevation", "Cota fija", "Cota fixa") if product else
             text("Horizontal plane", "Plano horizontal", "Plano horizontal")),
            ("drape", text("Drape over terrain", "Drapear sobre terreno", "Drapear sobre o terreno")),
            ("floating", text("Float above terrain", "Flotar sobre el terreno", "Flutuar acima do terreno")),
            ("vertical", text("Vertical plane", "Plano vertical", "Plano vertical")),
        ):
            self.mode.addItem(label, key)
        if not allow_vertical:
            self.mode.removeItem(self.mode.findData("vertical"))
        if product:
            self.mode.addItem(text("2.5D relief", "Relieve 2.5D", "Relevo 2.5D"), "relief")
        self.form.addRow(text("Orientation", "Orientación", "Orientação"), self.mode)
        self.terrain = QComboBox()
        self.form.addRow(text("DEM or scene surface", "MDE o superficie de la escena", "MDE ou superfície da cena"),
                         self.terrain)
        self.refresh_terrain()
        self.level = QComboBox()
        for key, label in (
            ("top", text("Scene top", "Techo de la escena", "Topo da cena")),
            ("base", text("Scene base", "Base de la escena", "Base da cena")),
            ("mean", text("Mean terrain elevation", "Cota media del terreno", "Cota média do terreno")),
            ("manual", text("Manual value", "Valor manual", "Valor manual")),
        ):
            self.level.addItem(label, key)
        self.form.addRow(text("Elevation preset", "Referencia de cota", "Referência de cota"), self.level)
        self.z = self.number()
        self.form.addRow(text("Elevation (m)", "Cota (m)", "Cota (m)"), self.z)
        self.offset = self.number()
        self.offset.setValue(.05)
        self.form.addRow(text("Vertical offset (m)", "Desplazamiento vertical (m)", "Deslocamento vertical (m)"),
                         self.offset)
        self.flight_height = self.number()
        self.flight_height.setMinimum(0.)
        self.flight_height.setValue(100.)
        self.form.addRow(text("Height above terrain (m)", "Altura sobre el terreno (m)",
                              "Altura acima do terreno (m)"), self.flight_height)
        self.relief_scale = self.number()
        self.relief_scale.setMinimum(.001)
        self.relief_scale.setValue(1.)
        self.form.addRow(text("Relief exaggeration", "Exageración del relieve", "Exagero do relevo"), self.relief_scale)
        self.relief_notice = QLabel(text("Z shows scaled grid values around the reference level. Z is not elevation.",
                                        "Z representa valores de la grilla escalados desde la cota de referencia. No es elevación.",
                                        "Z representa valores da grade escalados a partir da cota de referência. Não é elevação."))
        self.relief_notice.setWordWrap(True)
        self.form.addRow(self.relief_notice)
        self.download = None
        self.style = MapStyle(product, ramp=ramp, units=units) if raster else None
        if self.style:
            self.form.addRow(self.style)
            self.style.shade.currentIndexChanged.connect(self.update_mode)
            from .scene_dem_dialog import dem_title

            self.download = QPushButton(dem_title())
            self.form.addRow(self.download)
            self.download.clicked.connect(self.get_dem)
        self.extent = tuple(self.number() for _ in range(4))
        self.vertical = tuple(self.number() for _ in range(6))
        for control, label in zip((*self.extent, *self.vertical),
                                  ("X min", "Y min", "X max", "Y max", "X₁", "Y₁", "X₂", "Y₂", "Z min", "Z max")):
            self.form.addRow(label, control)
        self.resolution = QSpinBox()
        self.resolution.setRange(0, 256)
        self.resolution.setSpecialValueText(text("Automatic", "Automática", "Automática"))
        self.resolution.setValue(0)
        self.form.addRow(text("Resolution (cells on longest side)", "Resolución (celdas en el lado mayor)",
                              "Resolução (células no lado maior)"), self.resolution)
        self.mode.setToolTip(text(
            "Choose a horizontal or vertical plane, or follow a terrain surface.",
            "Elige un plano horizontal o vertical, o sigue la superficie del terreno.",
            "Escolha um plano horizontal ou vertical, ou acompanhe a superfície do terreno.",
        ))
        self.resolution.setToolTip(text(
            "Higher resolution preserves more detail and takes longer to render.",
            "Una mayor resolución conserva más detalle y tarda más en dibujarse.",
            "Uma resolução maior preserva mais detalhes e leva mais tempo para renderizar.",
        ))
        self.mode.currentIndexChanged.connect(self.update_mode)
        self.level.currentIndexChanged.connect(self.update_level)
        self.terrain.currentIndexChanged.connect(self.update_level)
        self.z.valueChanged.connect(self.manual_level)
        self.set_source(source)
        if product and self.has_dem():
            self.mode.setCurrentIndex(self.mode.findData("drape"))
        self.update_mode()

    def refresh_terrain(self):
        previous = self.terrain.currentData()
        self.terrain.clear()
        for name, item in scene_terrain(self.scene):
            if not self.raster or item.get("dem") or item["kind"] == "dem":
                self.terrain.addItem(name, item)
        index = self.terrain.findData(previous)
        if index >= 0:
            self.terrain.setCurrentIndex(index)

    def has_dem(self):
        return any(item.get("dem") or item["kind"] == "dem" for item in
                   (self.terrain.itemData(index) for index in range(self.terrain.count())))

    def get_dem(self):
        from .scene_dem_dialog import obtain_dem

        extent = QgsRectangle(*(control.value() for control in self.extent))
        obtain_dem(self.window(), self.scene, self.crs, extent, finished=self.dem_ready)

    def dem_ready(self, scene):
        self.scene = scene
        self.refresh_terrain()
        self.mode.setCurrentIndex(self.mode.findData("drape"))
        self.update_mode()

    def restore(self, settings):
        mode, coordinates = settings["mode"], settings["coordinates"]
        self.mode.setCurrentIndex(self.mode.findData(mode))
        self.resolution.setValue(settings["resolution"])
        self.relief_scale.setValue(settings.get("relief_scale", 1.))
        terrain = self.terrain.findData(settings.get("terrain"))
        if terrain >= 0:
            self.terrain.setCurrentIndex(terrain)
        if settings.get("raster_style") and self.style:
            self.style.restore(settings["raster_style"])
        if mode == "vertical":
            for field, value in zip(self.vertical, coordinates):
                field.setValue(value)
        else:
            for field, value in zip(self.extent, coordinates[1:]):
                field.setValue(value)
            if mode == "drape":
                self.offset.setValue(coordinates[0])
            elif mode == "floating":
                self.flight_height.setValue(coordinates[0])
            else:
                self.level.setCurrentIndex(self.level.findData("manual"))
                self.z.setValue(coordinates[0])

    @staticmethod
    def number():
        widget = CompactDoubleSpinBox()
        widget.setDecimals(3)
        widget.setRange(-1e12, 1e12)
        return widget

    def set_source(self, source):
        self.source = source
        extent = None
        if isinstance(source, (QgsRasterLayer, QgsVectorLayer)):
            extent = transformed_extent(source.extent(), source.crs(), self.crs)
        elif source:
            layer = QgsRasterLayer(str(source), Path(source).stem)
            if layer.isValid():
                extent = transformed_extent(layer.extent(), layer.crs(), self.crs)
        self.has_source_extent = extent is not None and not extent.isEmpty()
        low, high = self.scene.bounds() if self.scene else ((0, 0, 0), (1, 1, 0))
        if extent is None or extent.isNull():
            extent = QgsRectangle(*low[:2], *high[:2])
        if extent.isEmpty():
            extent.grow(1.)
        self.default_extent = (extent.xMinimum(), extent.yMinimum(), extent.xMaximum(), extent.yMaximum())
        for field, value in zip(self.extent, self.default_extent):
            field.setValue(value)
        bottom = low[2] if low[2] < high[2] else high[2]-1.
        for field, value in zip(self.vertical, (*self.default_extent, bottom, high[2])):
            field.setValue(value)
        self.update_level()

    def change_crs(self, crs):
        self.crs = crs
        try:
            self.set_source(self.source)
        except (ValueError, RuntimeError) as error:
            self.level_error = error

    def manual_level(self):
        if self.mode.currentData() in {"horizontal", "relief"}:
            self.level.setCurrentIndex(self.level.findData("manual"))

    def update_mode(self):
        mode = self.mode.currentData()
        for ctrl in (*self.extent, *self.vertical, self.level, self.z, self.offset, self.flight_height, self.relief_scale):
            visible = (ctrl in self.vertical if mode == "vertical" else ctrl in self.extent or ctrl is self.z
                       and mode in {"horizontal", "relief"} or ctrl is self.level and mode in {"horizontal", "relief"}
                       or ctrl is self.offset and mode == "drape" or ctrl is self.flight_height and mode == "floating"
                       or ctrl is self.relief_scale and mode == "relief")
            ctrl.setVisible(visible)
            self.form.labelForField(ctrl).setVisible(visible)
        self.relief_notice.setVisible(mode == "relief")
        if self.style:
            self.style.setVisible(mode != "vertical")
            self.download.setVisible(mode != "vertical" and not self.has_dem())
        self.update_level()

    def update_level(self):
        self.level_error = None
        mode, preset = self.mode.currentData(), self.level.currentData()
        terrain = self.terrain.currentData()
        terrain_shade = self.style and mode != "vertical" and self.style.shade.currentData() == "terrain"
        self.terrain.setVisible(mode in {"drape", "floating"} or mode in {"horizontal", "relief"}
                                and (preset == "mean" or terrain_shade))
        self.form.labelForField(self.terrain).setVisible(self.terrain.isVisibleTo(self))
        if mode not in {"horizontal", "relief"} or preset == "manual":
            return
        low, high = self.scene.bounds() if self.scene else ((0, 0, 0), (1, 1, 0))
        value = low[2] if preset == "base" else high[2]
        if preset == "mean" and terrain:
            from ..qgis_plugin.scene_map_drape import terrain_faces

            try:
                triangles = terrain_faces(terrain, self.crs.toWkt(), None)
                if triangles.size:
                    value = float(triangles[:, :, 2].mean())
            except (ValueError, RuntimeError) as error:
                self.level_error = error
        blocked = self.z.blockSignals(True)
        self.z.setValue(value)
        self.z.blockSignals(blocked)

    def options(self):
        if self.level_error is not None:
            raise self.level_error
        if not self.crs.isValid() or self.crs.isGeographic() or self.crs.mapUnits() != Qgis.DistanceUnit.Meters:
            raise ValueError(text("Choose a projected CRS in metres.", "Elige un CRS proyectado en metros.",
                                  "Escolha um SRC projetado em metros."))
        mode = self.mode.currentData()
        extent = tuple(ctrl.value() for ctrl in self.extent)
        z = {"drape": self.offset.value(), "floating": self.flight_height.value()}.get(mode, self.z.value())
        coordinates = tuple(ctrl.value() for ctrl in self.vertical) if mode == "vertical" else (z, *extent)
        if mode == "vertical":
            valid = coordinates[:2] != coordinates[2:4] and coordinates[4] < coordinates[5]
        else:
            valid = extent[0] < extent[2] and extent[1] < extent[3]
        if not valid:
            raise ValueError(text("Check the map extent and elevations.", "Revisa la extensión y las cotas del mapa.",
                                  "Confira a extensão e as cotas do mapa."))
        terrain = self.terrain.currentData()
        style = self.style.options() if self.style and mode != "vertical" else None
        if (mode in {"drape", "floating"} or mode in {"horizontal", "relief"} and self.level.currentData() == "mean"
                or style and style["shade"] == "terrain") and not terrain:
            raise ValueError(text("Choose a DEM or scene surface.", "Elige un MDE o una superficie de la escena.",
                                  "Escolha um MDE ou uma superfície da cena."))
        if mode == "floating" and not (terrain.get("dem") or terrain["kind"] == "dem"):
            raise ValueError(text("Floating placement requires a DEM.", "La colocación flotante requiere un DEM.",
                                  "O posicionamento flutuante requer um MDE."))
        changed = any(abs(a-b) > .0005 for a, b in zip(extent, self.default_extent))
        options = dict(mode=mode, coordinates=coordinates, terrain=terrain, resolution=self.resolution.value(),
                       use_extent=changed or mode in {"drape", "floating"})
        if self.style:
            options.update(raster_style=style, product=self.style.product, units=self.style.units,
                           relief_scale=self.relief_scale.value(), source_extent=not self.has_source_extent and not changed)
        return options


class SceneMapDialog(QDialog):
    def __init__(self, scene):
        super().__init__(scene)
        self.setWindowTitle(map_title())
        self.scene = scene
        layout = QVBoxLayout(self)
        sources = QFormLayout()
        layout.addLayout(sources)
        self.layer = QComboBox()
        self.layer.addItem(text("From file…", "Desde archivo…", "De um arquivo…"), None)
        for layer in QgsProject.instance().mapLayers().values():
            if isinstance(layer, (QgsRasterLayer, QgsVectorLayer)) and layer.isValid() and layer.crs().isValid():
                self.layer.addItem(layer.name(), layer.id())
        sources.addRow(text("Map source", "Origen del mapa", "Origem do mapa"), self.layer)
        file_row = QHBoxLayout()
        self.file = QLineEdit()
        browse = QPushButton("…")
        browse.setToolTip(text("Browse for a raster", "Buscar un ráster", "Procurar um raster"))
        browse.clicked.connect(self.browse)
        file_row.addWidget(self.file)
        file_row.addWidget(browse)
        sources.addRow(text("File", "Archivo", "Arquivo"), file_row)
        self.placement = MapPlacement(scene, scene.canvas.mapSettings().crs())
        layout.addWidget(self.placement)
        self.message = QLabel()
        self.message.setWordWrap(True)
        layout.addWidget(self.message)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText(text("Place map", "Colocar mapa", "Posicionar mapa"))
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText(text("Cancel", "Cancelar", "Cancelar"))
        buttons.accepted.connect(self.submit)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.layer.currentIndexChanged.connect(self.refresh_source)
        self.file.editingFinished.connect(self.refresh_source)
        if self.layer.count() > 1:
            self.layer.setCurrentIndex(1)
        self.resize(520, self.sizeHint().height())

    def browse(self):
        path, _ = QFileDialog.getOpenFileName(self, map_title(), "", "Raster (*.grd *.png *.tif *.tiff *.vrt *.jpg *.jp2);;*")
        if path:
            self.file.setText(path)
            self.refresh_source()

    def refresh_source(self):
        layer = QgsProject.instance().mapLayer(self.layer.currentData() or "")
        self.file.setEnabled(layer is None)
        self.file.setToolTip(text(
            "Choose “From file” to use a raster outside the project.",
            "Elige «Desde archivo» para usar un ráster externo al proyecto.",
            "Escolha «De um arquivo» para usar um raster externo ao projeto.",
        ))
        try:
            source = layer or self.file.text().strip()
            uri = layer.source() if isinstance(layer, QgsRasterLayer) else source if isinstance(source, str) else None
            dataset = gdal.OpenEx(uri, gdal.OF_RASTER | gdal.OF_READONLY) if uri and Path(uri).is_file() else None
            product, units = None, ""
            if dataset and dataset.RasterCount and not is_image(dataset):
                units = (dataset.GetRasterBand(1).GetUnitType() or dataset.GetMetadataItem("TW_UNIT")
                         or (layer.customProperty(DISPLAY_UNITS_PROPERTY, "") if layer else ""))
                product = raster_product(layer.name() if layer else Path(uri).stem, units)
            previous = self.placement
            self.placement = MapPlacement(self.scene, previous.crs, source, product=product,
                                          raster=dataset is not None, ramp=layer_ramp(layer), units=units)
            self.layout().replaceWidget(previous, self.placement)
            previous.hide()
            previous.deleteLater()
            self.message.clear()
        except (ValueError, RuntimeError) as error:
            self.message.setText(host_error(error))

    def submit(self):
        try:
            options = self.placement.options()
            destination = Path(self.scene.frame_owner.record["path"]).parent
            layer = QgsProject.instance().mapLayer(self.layer.currentData() or "")
            source = self.file.text().strip()
            if (isinstance(layer, QgsRasterLayer) and self.placement.style and self.placement.style.product
                    and options["mode"] != "vertical"):
                source = layer.source()
                options["title"] = layer.name()
            elif layer is not None:
                extent = QgsRectangle(*(ctrl.value() for ctrl in self.placement.extent))
                source = render_project_map(self, layer, extent, self.placement.crs, options, destination)
                if source is None:
                    return
            if not source or not Path(source).is_file():
                raise ValueError(text("Choose a map file.", "Elige un archivo de mapa.", "Escolha um arquivo de mapa."))
            self.result_map = source, destination, options
            self.accept()
        except (ValueError, OSError, RuntimeError) as error:
            self.message.setText(host_error(error))
