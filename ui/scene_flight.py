"""Configure flight sensor heights and optional stacked profiles."""

from pathlib import Path

from qgis.core import QgsProject, QgsProviderRegistry, QgsVectorLayer, QgsWkbTypes
from qgis.PyQt.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QLabel, QLineEdit, QSpinBox,
)

from ..qgis_plugin.scene_context import vector_context
from ..qgis_plugin.scene_flight import flight_asset
from ..qgis_plugin.scene_identify import original_terrain, terrain_sources, vertical_reference
from .host_errors import host_error
from .i18n import text
from .numeric_widgets import CompactDoubleSpinBox
from .scene_drop_dialog import vertical_labels
from .scene_map_dialog import dem_layers


def flight_title():
    return text("Flight data and profiles…", "Datos de vuelo y perfiles…", "Dados de voo e perfis…")


def choose_flight(scene):
    dialog = SceneFlightDialog(scene)
    dialog.exec()
    dialog.deleteLater()


class SceneFlightDialog(QDialog):
    def __init__(self, scene):
        super().__init__(scene)
        self.scene = scene
        self.setWindowTitle(flight_title())
        self.form = QFormLayout(self)
        self.layer = self.combo(text("Survey layer", "Capa del levantamiento", "Camada do levantamento"))
        for layer in QgsProject.instance().mapLayers().values():
            if (isinstance(layer, QgsVectorLayer) and not layer.customProperty("TerraWorkbench/scenePart")
                    and layer.geometryType() in (QgsWkbTypes.GeometryType.PointGeometry, QgsWkbTypes.GeometryType.LineGeometry)):
                self.layer.addItem(layer.name(), layer.id())
        self.mode = self.combo(text("Sensor height", "Altura del sensor", "Altura do sensor"), [
            (text("Absolute elevation", "Cota absoluta", "Cota absoluta"), False),
            (text("DEM + radar altitude", "MDE + altímetro radar", "MDE + altímetro radar"), True),
        ])
        self.z = self.combo(text("Height field (m)", "Campo de altura (m)", "Campo de altura (m)"))
        self.reference = self.combo(text("Vertical reference", "Referencia vertical", "Referência vertical"),
                                    [(text("Scene terrain", "Terreno de la escena", "Terreno da cena"), "scene"),
                                     *((vertical_labels()[ref], ref) for ref in ("orthometric", "ellipsoidal", "unknown"))])
        self.reference.setCurrentIndex(self.reference.findData("unknown"))
        self.dem = self.combo(text("Terrain for radar or posts", "Terreno para radar o postes", "Terreno para radar ou postes"),
                              [(text("Scene terrain", "Terreno de la escena", "Terreno da cena"), None)])
        for dem in dem_layers():
            self.dem.addItem(dem.name(), dem.id())
        self.color = self.combo(text("Colour and profile field", "Campo de color y perfil", "Campo de cor e perfil"))
        self.units = QLineEdit()
        self.units.setMaxLength(24)
        self.form.addRow(text("Field units", "Unidades del campo", "Unidades do campo"), self.units)
        self.posts = QCheckBox(text("Draw posts to terrain", "Dibujar postes hasta el terreno", "Desenhar postes até o terreno"))
        self.form.addRow(self.posts)
        self.profile = self.combo(text("Stacked profile", "Perfil apilado", "Perfil empilhado"), [
            (text("None", "Ninguno", "Nenhum"), ""),
            (text("Vertical curtain", "Cortina vertical", "Cortina vertical"), "curtain"),
            (text("Offset curve", "Curva desplazada", "Curva deslocada"), "curve"),
        ])
        self.group = self.combo(text("Flight line ID", "ID de línea de vuelo", "ID da linha de voo"))
        self.order = self.combo(text("Station order", "Orden de las estaciones", "Ordem das estações"))
        self.baseline = self.double(text("Baseline (field units)", "Línea base (unidades del campo)",
                                         "Linha de base (unidades do campo)"), -1e10, 1e10, 0)
        self.scale = self.double(text("Field units per metre", "Unidades del campo por metro",
                                      "Unidades do campo por metro"), .000001, 1e10, 1)
        self.stride = self.integer(text("Sample every N stations", "Muestrear cada N estaciones",
                                        "Amostrar a cada N estações"), 1000, 2)
        self.maximum = self.integer(text("Maximum profiles", "Máximo de perfiles", "Máximo de perfis"), 200, 40)
        self.message = QLabel()
        self.message.setWordWrap(True)
        self.form.addRow(self.message)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText(text("Add to scene", "Agregar a la escena", "Adicionar à cena"))
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText(text("Cancel", "Cancelar", "Cancelar"))
        buttons.accepted.connect(self.submit)
        buttons.rejected.connect(self.reject)
        self.form.addRow(buttons)
        self.layer.currentIndexChanged.connect(self.load_fields)
        self.mode.currentIndexChanged.connect(self.load_fields)
        self.profile.currentIndexChanged.connect(self.update_options)
        self.posts.toggled.connect(self.update_options)
        self.dem.currentIndexChanged.connect(self.update_options)
        self.load_fields()

    def combo(self, label, items=()):
        control = QComboBox()
        for caption, value in items:
            control.addItem(caption, value)
        self.form.addRow(label, control)
        return control

    def double(self, label, low, high, value):
        control = CompactDoubleSpinBox()
        control.setDecimals(6)
        control.setRange(low, high)
        control.setValue(value)
        self.form.addRow(label, control)
        return control

    def integer(self, label, high, value):
        control = QSpinBox()
        control.setRange(1, high)
        control.setValue(value)
        self.form.addRow(label, control)
        return control

    def project_layer(self):
        return QgsProject.instance().mapLayer(self.layer.currentData() or "")

    def terrain_reference(self):
        refs = {vertical_reference(entry, source) for entry, source in terrain_sources(self.scene)}
        return refs.pop() if len(refs) == 1 else "unknown"

    def load_fields(self):
        layer = self.project_layer()
        for combo in (self.z, self.color, self.group, self.order):
            combo.clear()
        if layer is None:
            return
        if not self.mode.currentData() and QgsWkbTypes.hasZ(layer.wkbType()):
            self.z.addItem(text("Geometry Z", "Z de la geometría", "Z da geometria"), "")
        self.color.addItem(text("Fixed colour", "Color fijo", "Cor fixa"), "")
        self.group.addItem(text("Choose a field", "Elegir un campo", "Escolher um campo"), "")
        self.order.addItem(text("Source feature order", "Orden de los elementos de origen",
                                "Ordem das feições de origem"), "")
        for field in layer.fields():
            name = field.name()
            self.group.addItem(name, name)
            self.order.addItem(name, name)
            if field.isNumeric():
                self.z.addItem(name, name)
                self.color.addItem(name, name)
        self.update_options()

    def update_options(self):
        survey = self.project_layer()
        profile = bool(self.profile.currentData())
        radar = self.mode.currentData()
        points = survey is not None and survey.geometryType() == QgsWkbTypes.GeometryType.PointGeometry
        self.dem.setEnabled(radar or self.posts.isChecked())
        inherit = radar and not self.dem.currentData()
        self.reference.setEnabled(not inherit)
        if inherit:
            self.reference.setCurrentIndex(max(0, self.reference.findData(self.terrain_reference())))
        for widget in (self.baseline, self.scale, self.maximum):
            widget.setEnabled(profile)
        self.group.setEnabled(profile and points)
        self.order.setEnabled(profile and points)
        self.stride.setEnabled(profile or self.posts.isChecked())

    def submit(self):
        scene, layer = self.scene, self.project_layer()
        if layer is None or not self.z.count() or not scene.entries or scene.import_task is not None:
            self.message.setText(text("Choose a survey with usable heights and wait for active scene tasks.",
                                      "Se requiere un levantamiento con alturas válidas y que terminen las tareas activas.",
                                      "Selecione um levantamento com alturas válidas e aguarde as tarefas ativas."))
            return
        radar, posts, profile = self.mode.currentData(), self.posts.isChecked(), self.profile.currentData()
        field, group, order = self.color.currentData(), self.group.currentData(), self.order.currentData()
        if profile and (not field or (layer.geometryType() == QgsWkbTypes.GeometryType.PointGeometry and not group)):
            self.message.setText(text("Profiles need a numeric field and a line ID for point surveys.",
                                      "Los perfiles requieren un campo numérico y un ID de línea en levantamientos de puntos.",
                                      "Os perfis exigem um campo numérico e um ID de linha para levantamentos de pontos."))
            return
        crs = scene.canvas.mapSettings().crs()
        dem = QgsProject.instance().mapLayer(self.dem.currentData() or "") if radar or posts else None
        reference = self.reference.currentData()
        try:
            terrain = original_terrain(scene, reference=reference) if (radar or posts) and dem is None else ()
            if (radar or posts) and dem is None and not len(terrain):
                raise ValueError(text("Choose a DEM or add terrain to the scene.", "Se requiere un MDE o terreno en la escena.",
                                      "Selecione um MDE ou adicione terreno à cena."))
            if dem is not None:
                path = QgsProviderRegistry.instance().decodeUri(dem.providerType(), dem.source()).get("path")
                if not path or not Path(path).is_file():
                    raise ValueError(text("Choose a local DEM.", "Se requiere un MDE local.", "Selecione um MDE local."))
                dem_source = dict(kind="dem", path=path, crs=dem.crs().toWkt())
            else:
                dem_source = None
            if radar and dem is None:
                reference = self.terrain_reference()
            elif reference == "scene":
                owner = scene.frame_owner
                reference = getattr(owner, "asset", {}).get("vertical") or owner.model.metadata.get("vertical_reference", "unknown")
            context = vector_context(layer, crs, field=field, elevation=self.z.currentData(), limit=4000,
                                     attribute_fields={name for name in (group, order, field, self.z.currentData()) if name},
                                     allow_missing_z=True)
        except (ValueError, RuntimeError) as error:
            self.message.setText(host_error(error))
            return
        settings = dict(radar=radar, posts=posts, profile=profile, vertical=reference, terrain=terrain, dem=dem_source,
                        group=group, order=order, scale=self.scale.value(), baseline=self.baseline.value(),
                        stride=self.stride.value(), max_lines=self.maximum.value(), units=self.units.text().strip(),
                        posts_title=text("Sensor posts", "Postes del sensor", "Postes do sensor"),
                        profile_title=text("Stacked profiles", "Perfiles apilados", "Perfis empilhados"),
                        baseline_title=text("Profile baseline", "Línea base del perfil", "Linha de base do perfil"),
                        no_coverage=text("No usable sensor heights.", "No hay alturas válidas del sensor.",
                                         "Não há alturas válidas do sensor."),
                        no_profile=text("No profile has two valid stations.", "Ningún perfil tiene dos estaciones válidas.",
                                        "Nenhum perfil tem duas estações válidas."))
        scene.view_tools.start_asset_task(flight_title(), flight_asset, context,
                                          Path(scene.frame_owner.record["path"]).parent, settings)
        self.accept()
