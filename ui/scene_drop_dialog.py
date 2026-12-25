"""A single import wizard for files dropped onto the integrated 3D view."""

from dataclasses import replace
from pathlib import Path

import numpy as np
from qgis.core import QgsApplication, QgsCoordinateReferenceSystem, QgsPointCloudLayer, QgsProject, QgsTask
from qgis.gui import QgsProjectionSelectionDialog
from qgis.PyQt.QtCore import QEvent, QTimer, Qt, QUrl
from qgis.PyQt.QtGui import QDesktopServices
from qgis.PyQt.QtWidgets import (
    QApplication, QComboBox, QDialog, QDialogButtonBox, QFileDialog,
    QFormLayout, QHeaderView, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPlainTextEdit, QProgressDialog,
    QPushButton, QScrollArea, QSplitter, QStackedWidget, QTabWidget, QTableWidget, QTableWidgetItem,
    QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget,
)

from ..qgis_plugin.scene_drop_import import SURFACES, VOLUMES, native_metadata, prepare_assets
from ..terraworkbench_core.inversion_scene import SceneCancelled
from ..terraworkbench_core.inversion_viewer import ColorState
from ..terraworkbench_core.scene_drop_detect import DRILL_TABLES, REQUIRED, detect_files, metadata_for, normalize
from .drillhole_plugins import _open_plugin_manager, add_update_notices, plugin_states
from .host_errors import host_error
from .i18n import text
from .numeric_widgets import CompactDoubleSpinBox
from .scene_map_dialog import MapPlacement, layer_ramp


def vertical_labels():
    return {
        "": text("Choose reference…", "Elegir referencia…", "Escolher referência…"),
        "unknown": text("Undocumented", "Sin documentar", "Sem documentação"),
        "orthometric": text("Orthometric height", "Ortométrica / nivel medio del mar",
                            "Ortométrica / nível médio do mar"),
        "ellipsoidal": text("Ellipsoidal height", "Elipsoidal (GPS)", "Elipsoidal (GPS)"),
        "surface_depth": text("Depth below surface", "Profundidad bajo la superficie", "Profundidade sob a superfície"),
        "collar_depth": text("Depth below collar", "Profundidad bajo la boca del sondaje", "Profundidade sob a boca do furo"),
    }


def kind_labels():
    return {
        "ubc": text("UBC mesh + model", "Malla y modelo UBC", "UBC (malha e modelo)"),
        "voxet": "GOCAD Voxet", "vtk": "VTK", "netcdf": "NetCDF 3D",
        "gx_voxel": "Geosoft Voxel · GX", "inversion": text("Inversion model", "Modelo de inversión", "Modelo de inversão"),
        "obj": "Wavefront OBJ", "tsurf": "GOCAD TSurf", "mesh": "PLY / STL",
        "grid": text("Grid", "Grilla", "Grade"), "raster": text("Raster / DEM", "Ráster / MDE", "Raster / MDE"),
        "planar_map": text("Colour map", "Mapa de color", "Mapa colorido"),
        "cloud": "LAS / LAZ", "vector": text("Vector with Z", "Vector con Z", "Vetor com Z"),
        "points": text("XYZ points", "Puntos XYZ", "Pontos XYZ"),
        "blocks": text("Block model", "Modelo de bloques", "Modelo de blocos"),
        "drillholes": text("Drillhole set", "Conjunto de sondajes", "Conjunto de sondagens"),
        "mapping": text("Unmapped table", "Tabla con campos sin asignar", "Tabela sem mapeamento"),
        "unknown": text("Unrecognized", "Sin reconocer", "Não reconhecido"),
        "skip": text("Skip", "Omitir", "Ignorar"),
    }


def _labels():
    return kind_labels() | {
        "collar": text("Collar", "Boca del sondaje", "Boca do furo"),
        "survey": text("Downhole survey", "Mediciones de desviación", "Desvio"),
        "intervals": text("Intervals", "Intervalos", "Intervalos"),
        "hole": "HOLEID", "depth": text("Measured depth", "Profundidad medida", "Profundidade medida"),
        "azimuth": text("Azimuth", "Azimut", "Azimute"), "dip": text("Dip", "Inclinación", "Inclinação"),
        "from": text("From", "Desde", "De"), "to": text("To", "Hasta", "Até"),
        "value": text("Colour attribute / value", "Atributo para el color o valor", "Atributo de cor / valor"),
    }


def _combo(items, current=None):
    widget = QComboBox()
    for key, name in items.items():
        widget.addItem(name, key)
    if current in items:
        widget.setCurrentIndex(widget.findData(current))
    return widget


def drillhole_mapping(detection):
    names = _labels()
    blocks = []
    for path, table in zip(detection.paths, detection.tables):
        spatial = detection.metadata.get("drillhole_spatial", {}).get(str(path), {})
        reference = vertical_labels().get(spatial.get("vertical"), "")
        details = " · ".join(filter(None, (spatial.get("crs_label"), reference)))
        fields = "\n".join(f"  {names.get(key, key.upper())} → {column}" for key, column in table.mapping.items())
        blocks.append("\n".join(filter(None, (f"{names[table.role]} · {path.name}", str(path), details, fields))))
    return "\n\n".join(blocks)


def openlog_action(iface, api=None, *, role="collar"):
    """Discover an enabled OpenLog importer via the public QGIS menu API."""
    if plugin_states(api)["OpenLog"] != "active":
        return None
    def walk(menu, within=False):
        if menu is None:
            return
        for action in menu.actions():
            label = normalize(action.objectName() + action.text())
            if action.menu() is not None:
                yield from walk(action.menu(), within or "openlog" in label)
            elif (within or "openlog" in label) and "import" in label and action.isEnabled():
                yield action
    keywords = {"collar": ("collar",), "survey": ("survey", "desviacion", "desvio"),
                "intervals": ("downhole", "interval", "assay")}
    candidates = list(walk(iface.mainWindow().menuBar()))
    return next((action for action in candidates if any(
        name in normalize(action.objectName() + action.text()) for name in keywords[role])), None)


class SpatialFields(QWidget):
    def __init__(self, metadata, project_crs):
        super().__init__()
        form = QFormLayout(self)
        form.setContentsMargins(0, 0, 0, 0)
        self.file_crs = metadata.get("crs") or ""
        self.project_crs = project_crs
        modes = {}
        if QgsCoordinateReferenceSystem(self.file_crs).isValid():
            modes["file"] = text("From file", "Desde el archivo", "Do arquivo")
        if project_crs.isValid():
            modes["project"] = text("Project CRS", "CRS del proyecto", "SRC do projeto")
        modes["manual"] = text("Choose CRS", "Elegir CRS", "Escolher SRC")
        self.mode = _combo(modes)
        self.crs = QLineEdit()
        self.crs.setPlaceholderText("EPSG:… / WKT")
        chooser = QPushButton("…")
        chooser.setToolTip(modes["manual"])
        chooser.clicked.connect(self.choose_crs)
        row = QHBoxLayout()
        row.addWidget(self.crs, 1)
        row.addWidget(chooser)
        form.addRow(text("Horizontal CRS", "CRS horizontal", "SRC horizontal"), self.mode)
        form.addRow(row)
        self.mode.currentIndexChanged.connect(self.update_crs)
        self.update_crs()
        raw = metadata.get("vertical_reference") or metadata.get("vertical_datum") or ""
        reference = {"msl": "orthometric", "msnm": "orthometric", "orthometric": "orthometric",
                     "ellipsoidal": "ellipsoidal", "surfacedepth": "surface_depth",
                     "collardepth": "collar_depth"}.get(normalize(str(raw)), "")
        self.vertical = _combo({k: v for k, v in vertical_labels().items() if k != "unknown"}, reference)
        form.addRow(text("Vertical reference", "Referencia vertical", "Referência vertical"), self.vertical)

    def choose_crs(self):
        dialog = QgsProjectionSelectionDialog(self)
        current = QgsCoordinateReferenceSystem(self.crs.text())
        if current.isValid():
            dialog.setCrs(current)
        if dialog.exec() and dialog.crs().isValid():
            self.mode.setCurrentIndex(self.mode.findData("manual"))
            self.crs.setText(dialog.crs().authid() or dialog.crs().toWkt())

    def update_crs(self):
        mode = self.mode.currentData()
        self.crs.setReadOnly(mode != "manual")
        value = self.project_crs if mode == "project" else QgsCoordinateReferenceSystem(self.file_crs)
        self.crs.setText((value.authid() or value.description()) if mode != "manual" else "")

    def options(self):
        mode = self.mode.currentData()
        definition = self.file_crs if mode == "file" else self.crs.text().strip()
        crs = self.project_crs if mode == "project" else QgsCoordinateReferenceSystem(definition)
        if not crs.isValid():
            raise ValueError("Choose a valid CRS.")
        reference = self.vertical.currentData()
        if not reference:
            raise ValueError("Choose the vertical reference.")
        return {"crs": crs.toWkt(), "crs_label": crs.authid() or crs.description(), "vertical": reference}


class SourceForm(QWidget):
    def __init__(self, detection, project_crs, scene=None):
        super().__init__()
        self.detection = detection
        metadata = detection.metadata
        self.metadata = metadata
        form = QFormLayout(self)
        kind = _display_kind(detection)
        label = QLabel("\n".join(path.name for path in detection.paths))
        label.setWordWrap(True)
        label.setToolTip("\n".join(map(str, detection.paths)))
        form.addRow(label)
        choices = [kind]
        if kind in {"points", "blocks", "mapping"}:
            choices = ["points", "blocks"]
        if kind == "unknown" or detection.issue:
            choices = []
        self.kind = _combo({key: kind_labels()[key] for key in (*choices, "skip")}, kind)
        form.addRow(text("Action", "Acción", "Ação"), self.kind)
        if kind == "planar_map":
            crs = scene.canvas.mapSettings().crs() if scene else project_crs
            if not crs.isValid() or crs.isGeographic():
                crs = QgsCoordinateReferenceSystem(metadata.get("crs", ""))
            layer = next((layer for layer in QgsProject.instance().mapLayers().values()
                          if layer.source().split("|", 1)[0] == str(detection.path)), None)
            ramp = layer_ramp(layer)
            from ..terraworkbench_core.geophysical_presets import inferred_product_units

            product = metadata.get("raster_product")
            units = metadata.get("value_units") or (inferred_product_units(detection.path.stem, product)
                                                     if product and product != "scalar" else "")
            self.map_placement = MapPlacement(scene, crs, layer or detection.path,
                                              product=product, raster=True, ramp=ramp, units=units,
                                              allow_vertical=not product)
            form.addRow(self.map_placement)
            return
        if kind == "drillholes":
            self.drill_tabs = QTabWidget()
            self.drill_fields = []
            for path, table in zip(detection.paths, detection.tables):
                page = QWidget()
                layout = QVBoxLayout(page)
                spatial = SpatialFields(metadata_for(path), project_crs)
                layout.addWidget(spatial)
                grid = QTableWidget(len(table.columns), 2)
                grid.setHorizontalHeaderLabels([text("File column", "Columna del archivo", "Coluna do arquivo"),
                                                text("Field", "Campo", "Campo")])
                grid.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
                grid.verticalHeader().hide()
                roles = dict.fromkeys((*DRILL_TABLES[table.role], *table.mapping))
                if table.role == "intervals":
                    roles["value"] = None
                fields = {"": "—", **{key: _labels().get(key, key.upper()) for key in roles}}
                by_column = {column: key for key, column in table.mapping.items()}
                combos = {}
                for row, column in enumerate(table.columns):
                    item = QTableWidgetItem(column)
                    item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                    grid.setItem(row, 0, item)
                    combos[column] = _combo(fields, by_column.get(column))
                    grid.setCellWidget(row, 1, combos[column])
                layout.addWidget(grid)
                self.drill_tabs.addTab(page, _labels()[table.role])
                self.drill_tabs.setTabToolTip(self.drill_tabs.count()-1, str(path))
                self.drill_fields.append((path, table, spatial, combos))
            form.addRow(self.drill_tabs)
            return
        if detection.issue:
            issues = {
                "ambiguous_pair": text("Select a unique, matching UBC mesh and model.",
                                       "Se requiere un par inequívoco de malla y modelo UBC.",
                                       "Selecione uma malha e um modelo UBC com nomes inequívocos."),
                "missing_binary": text("Voxet binary companion missing.", "Falta el binario del Voxet.",
                                       "Falta o binário do Voxet."),
                "unreadable": text("The file could not be inspected.", "No se pudo inspeccionar el archivo.",
                                   "Não foi possível inspecionar o arquivo."),
            }
            warning = QLabel(issues[detection.issue])
            warning.setWordWrap(True)
            form.addRow(warning)
        self.spatial = SpatialFields(metadata, project_crs)
        self.crs_mode, self.crs, self.vertical = self.spatial.mode, self.spatial.crs, self.spatial.vertical
        form.addRow(self.spatial)
        self.z_units = _combo({"m": "m", "ft": "ft"}, "ft" if metadata.get("coordinate_units") == "ft" else "m")
        form.addRow(text("Z units", "Unidades Z", "Unidades Z"), self.z_units)
        self.target_crs = QLineEdit()
        self.target_crs.setPlaceholderText(text("Optional compound or 3D CRS", "CRS compuesto o 3D opcional",
                                               "SRC composto ou 3D opcional"))
        if kind in SURFACES | {"points", "mapping", "vector"}:
            form.addRow(text("Convert Z with local geoid", "Convertir Z con geoide local",
                             "Converter Z com geoide local"), self.target_crs)
        self.attribute = QLineEdit(str(metadata.get("property") or
                                       {".den": "density", ".sus": "susceptibility"}.get(detection.path.suffix.lower(), "")))
        self.units = QLineEdit(str(metadata.get("value_units") or ""))
        self.units.setPlaceholderText("1, %, SI, cgs, g/cm³, kg/m³…")
        self.density = _combo({"": "—", "contrast": text("Contrast", "Contraste", "Contraste"),
                               "absolute": text("Absolute", "Absoluta", "Absoluta")},
                              metadata.get("density_kind"))
        self.variable = QLineEdit()
        if kind in VOLUMES or kind in {"points", "mapping"}:
            form.addRow(text("Property (optional)", "Propiedad (opcional)", "Propriedade (opcional)"), self.attribute)
            form.addRow(text("Value units", "Unidades del valor", "Unidades do valor"), self.units)
            form.addRow(text("Density type", "Tipo de densidad", "Tipo de densidade"), self.density)
        if kind in {"voxet", "vtk", "netcdf"}:
            form.addRow(text("Variable / property ID", "Variable / ID de propiedad", "Variável / ID da propriedade"),
                        self.variable)
        volume_modes = {
            "surfaces": text("Isosurfaces (bounded detail)", "Isosuperficies (detalle adaptado)",
                             "Isossuperfícies (detalhe adaptado)"),
            "voxels": text("Cell centres", "Centros de celdas", "Centros de células"),
        }
        if kind in {"blocks", "mapping"}:
            volume_modes = {"blocks": text("Cell boxes (when within limit)", "Cajas de celdas (según el límite)",
                                          "Caixas de células (dentro do limite)"), "voxels": volume_modes["voxels"]}
        self.representation = _combo(volume_modes)
        if kind in VOLUMES or kind == "mapping":
            form.addRow(text("Volume display", "Visualización del volumen", "Visualização do volume"), self.representation)
        self.mapping = {}
        if kind in {"points", "blocks", "mapping"}:
            table = detection.tables[0]
            for key in REQUIRED["blocks"]:
                combo = _combo({"": "—", **dict(zip(table.columns, table.columns))}, table.mapping.get(key))
                self.mapping[key] = combo
                form.addRow(_labels().get(key, key.upper()), combo)
        if detection.cells:
            cells = detection.cells
            estimate = QLabel(text(
                "{n:,} cells · up to {t:,} candidate triangles · about {m:.0f} MiB before detail reduction",
                "{n:,} celdas · hasta {t:,} triángulos candidatos · ~{m:.0f} MiB antes de reducir el detalle",
                "{n:,} células · até {t:,} triângulos candidatos · ~{m:.0f} MiB antes de reduzir o detalhe",
            ).format(n=cells, t=5 * cells, m=cells * 160 / 2**20))
            estimate.setWordWrap(True)
            form.addRow(estimate)

    def drillhole_plan(self):
        tables, spatial = [], {}
        for index, (path, table, fields, combos) in enumerate(self.drill_fields):
            self.drill_tabs.setCurrentIndex(index)
            selected = [(combo.currentData(), column) for column, combo in combos.items() if combo.currentData()]
            mapping = dict(selected)
            if len(mapping) != len(selected) or not set(DRILL_TABLES[table.role]) <= mapping.keys():
                message = text("Assign each required field once.", "Asigna una vez cada campo obligatorio.",
                               "Atribua cada campo obrigatório uma única vez.")
                raise ValueError(f"{path.name} · {message}")
            spatial[str(path)] = fields.options()
            tables.append(replace(table, mapping=mapping))
        return replace(self.detection, tables=tuple(tables),
                       metadata={**self.metadata, "drillhole_spatial": spatial})

    def options(self):
        kind = self.kind.currentData()
        if kind in {"skip", "drillholes"}:
            return {"kind": kind}
        if kind == "planar_map":
            owner = getattr(self.map_placement.scene, "frame_owner", None)
            vertical = getattr(owner, "asset", {}).get("vertical", "unknown")
            return dict(kind=kind, placement=self.map_placement.options(), vertical=vertical,
                        crs=self.map_placement.crs.toWkt())
        spatial = self.spatial.options()
        mapping = {key: combo.currentData() for key, combo in self.mapping.items()}
        required = [mapping[key] for key in REQUIRED.get(kind, ())]
        if required and (not all(required) or len(set(required)) != len(required)):
            raise ValueError(text("Map the required fields to distinct columns.",
                                  "Asigna los campos obligatorios a columnas distintas.",
                                  "Associe os campos obrigatórios a colunas distintas."))
        if kind == "points" and mapping.get("value") in required:
            raise ValueError(text("Choose a separate colour field.", "Elige un campo de color distinto.",
                                  "Escolha um campo de cor separado."))
        values = {"kind": kind, "crs": spatial["crs"], "vertical": spatial["vertical"], "mapping": mapping,
                  "z_factor": .3048 if self.z_units.currentData() == "ft" else 1.,
                  "attribute": self.attribute.text().strip() or mapping.get("value") or "",
                  "units": self.units.text().strip(), "density": self.density.currentData(),
                  "variable": self.variable.text().strip(), "representation": self.representation.currentData()}
        if self.target_crs.text().strip():
            if self.z_units.currentData() != "m":
                raise ValueError(text("Use metre-based Z coordinates for a geoid conversion.",
                                      "Usa coordenadas Z en metros para la conversión con geoide.",
                                      "Use coordenadas Z em metros para a conversão com geoide."))
            values.update(geoid_operation(spatial["crs"], self.target_crs.text().strip(), spatial["vertical"]))
        return values


def geoid_operation(source, target, reference):
    """Offer only a locally available, identifiable vertical grid operation."""
    from pyproj import CRS
    from ..terraworkbench_core.survey_dem import local_geoid_operation

    src, dst = CRS(source), CRS(target)
    if reference not in {"orthometric", "ellipsoidal"} or not (src.is_compound or dst.is_compound):
        raise ValueError("A geoid operation requires explicit vertical CRS definitions")
    transform = local_geoid_operation(src, dst)
    if transform is not None:
        return {"vertical_pipeline": transform.definition, "pipeline_crs": dst.to_wkt(),
                "target_vertical": "orthometric" if dst.is_compound else "ellipsoidal"}
    raise ValueError("No suitable local PROJ geoid grid.")


def _matching_product(detection, metadata, project):
    if detection.kind not in {"grid", "raster"} or metadata.get("image"):
        return
    from ..terraworkbench_core.scene_raster_style import raster_product
    from ..terraworkbench_core.geophysical_presets import get_geophysical_preset
    from ..qgis_plugin.georamp import DISPLAY_UNITS_PROPERTY, PRESET_PROPERTY

    metadata.setdefault("raster_product", raster_product(detection.path.stem, metadata.get("value_units", "")))
    for layer in project.mapLayers().values():
        if layer.source().split("|", 1)[0] == str(detection.path):
            units = layer.customProperty(DISPLAY_UNITS_PROPERTY, "") or layer.customProperty("TerraWorkbench/units", "")
            if units:
                metadata.setdefault("value_units", units)
            if preset := layer.customProperty(PRESET_PROPERTY, ""):
                try:
                    get_geophysical_preset(preset)
                except ValueError:
                    pass
                else:
                    metadata["raster_product"] = preset
                    break
            product = raster_product(layer.name(), metadata.get("value_units", ""))
            if product != "scalar" or metadata.get("raster_product") in {None, "scalar"}:
                metadata["raster_product"] = product
            break


def _display_kind(detection):
    data = detection.metadata
    product = data.get("raster_product")
    return "planar_map" if data.get("image") or product and product != "dem" else detection.kind


class SceneImportDialog(QDialog):
    def __init__(self, iface, paths, scene=None):
        super().__init__(scene or iface.mainWindow())
        self.iface, self.scene = iface, scene
        self.setWindowTitle(text("Import into 3D scene", "Importar a la escena 3D", "Importar para a cena 3D"))
        self.resize(1030, 565)
        layout = QVBoxLayout(self)
        splitter = QSplitter()
        layout.addWidget(splitter, 1)
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels([text("File", "Archivo", "Arquivo"), text("Detected", "Detectado", "Detectado"),
                                   text("Confidence", "Confianza", "Confiança")])
        splitter.addWidget(self.tree)
        self.stack = QStackedWidget()
        splitter.addWidget(self.stack)
        splitter.setSizes([460, 570])
        self.forms = []
        includes_drillholes = False
        confidence = {"low": text("Low", "Baja", "Baixa"), "medium": text("Medium", "Media", "Média"),
                      "high": text("High", "Alta", "Alta")}
        project = QgsProject.instance()
        for detection in detect_files(paths):
            if detection.kind == "cloud":
                layer = _point_cloud(detection.path)
                metadata = dict(detection.metadata)
                if layer.isValid() and layer.crs().isValid():
                    metadata.setdefault("crs", layer.crs().toWkt())
            else:
                try:
                    metadata = native_metadata(detection)
                except (OSError, ValueError, RuntimeError, AttributeError):
                    metadata = detection.metadata
            _matching_product(detection, metadata, project)
            detection = replace(detection, metadata=metadata, cells=metadata.get("cells", detection.cells))
            title = (text("Drillholes", "Sondajes", "Sondagens") if detection.kind == "drillholes"
                     else detection.path.name)
            kind = _display_kind(detection)
            node = QTreeWidgetItem(self.tree, [title, kind_labels()[kind],
                                              confidence[detection.confidence]])
            for i, column in enumerate(node.text(c) for c in range(3)):
                node.setToolTip(i, column)
            if detection.kind == "drillholes":
                includes_drillholes = True
                for index, (path, table) in enumerate(zip(detection.paths, detection.tables)):
                    child = QTreeWidgetItem(node, [path.name, _labels()[table.role], ""])
                    child.setToolTip(0, str(path))
                    child.setData(0, Qt.ItemDataRole.UserRole, index)
                node.setExpanded(True)
            form = SourceForm(detection, project.crs(), scene)
            self.forms.append(form)
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setWidget(form)
            self.stack.addWidget(scroll)
        if includes_drillholes:
            notices = QWidget(self)
            notice_layout = QVBoxLayout(notices)
            notice_layout.setContentsMargins(0, 0, 0, 0)
            add_update_notices(notice_layout, notices, iface)
            if notice_layout.count():
                layout.insertWidget(0, notices)
            else:
                notices.deleteLater()
        self.tree.currentItemChanged.connect(self.select_source)
        self.tree.setCurrentItem(self.tree.topLevelItem(0))
        header = self.tree.header()
        header.setStretchLastSection(False)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        footer = QFormLayout()
        self.ve = CompactDoubleSpinBox()
        self.ve.setRange(.1, 20.)
        populated = scene is not None and bool(scene.entries)
        self.ve.setValue(scene.entries[0].record["exaggeration"] if populated else 1.)
        self.ve.setEnabled(not populated)
        self.ve.setToolTip(text(
            "This scene already has a vertical scale. Change it from the View menu.",
            "La escena ya tiene una escala vertical. Cámbiala desde el menú Vista.",
            "A cena já tem uma escala vertical. Altere-a pelo menu Vista.",
        ) if populated else text(
            "1× uses the original vertical scale of the data.",
            "1× usa la escala vertical original de los datos.",
            "1× usa a escala vertical original dos dados.",
        ))
        self.ve.setSuffix(" ×")
        footer.addRow(text("Vertical exaggeration", "Exageración vertical", "Exagero vertical"), self.ve)
        layout.addLayout(footer)
        self.message = QLabel()
        self.message.setWordWrap(True)
        layout.addWidget(self.message)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText(text("Cancel", "Cancelar", "Cancelar"))
        self.import_button = buttons.addButton(text("Import all", "Importar todo", "Importar tudo"),
                                               QDialogButtonBox.ButtonRole.AcceptRole)
        buttons.rejected.connect(self.reject)
        self.import_button.setDefault(True)
        self.import_button.clicked.connect(self.submit)
        layout.addWidget(buttons)

    def select_source(self, node, _previous):
        if node is None:
            return
        parent = node.parent()
        index = self.tree.indexOfTopLevelItem(parent or node)
        self.stack.setCurrentIndex(index)
        if parent is not None:
            self.forms[index].drill_tabs.setCurrentIndex(node.data(0, Qt.ItemDataRole.UserRole))

    def submit(self):
        self.plans, self.drills = [], []
        for index, form in enumerate(self.forms):
            try:
                options = form.options()
                kind = options["kind"]
                if kind == "drillholes":
                    self.drills.append(form.drillhole_plan())
                elif kind != "skip":
                    self.plans.append((form.detection, options))
            except (ValueError, ImportError, RuntimeError) as error:
                self.tree.setCurrentItem(self.tree.topLevelItem(index))
                self.message.setText(f"{form.detection.path.name} · {host_error(error)}")
                return
        if not self.plans and not self.drills:
            self.message.setText(text(
                "Select an import action for at least one file.",
                "Selecciona una acción de importación para al menos un archivo.",
                "Selecione uma ação de importação para pelo menos um arquivo.",
            ))
            return
        large = [d for d, _ in self.plans if (d.cells or 0) >= 1_000_000 or d.path.stat().st_size > 64 * 2**20]
        if large and QMessageBox.question(self, self.windowTitle(), text(
            "Import these large datasets with reduced display detail?\n",
            "¿Importar estos conjuntos grandes con nivel de detalle reducido?\n",
            "Importar estes conjuntos grandes com nível de detalhe reduzido?\n",
        ) + "\n".join(f"{d.path.name} · " + (
            text("{n:,} cells · ≤{t:,} triangles · ~{m:.0f} MiB",
                 "{n:,} celdas · ≤{t:,} triángulos · ~{m:.0f} MiB",
                 "{n:,} células · ≤{t:,} triângulos · ~{m:.0f} MiB"
                 ).format(n=d.cells, t=5 * d.cells, m=160 * d.cells / 2**20)
            if d.cells else f"{d.path.stat().st_size / 2**20:.1f} MiB")
                      for d in large)) != QMessageBox.StandardButton.Yes:
            return
        self.accept()


def open_drillholes(iface, detection, parent, api=None):
    roles = dict.fromkeys(table.role for table in detection.tables)
    actions = {role: action for role in roles if (action := openlog_action(iface, api, role=role)) is not None}
    dialog = QDialog(parent)
    dialog.setWindowTitle("OpenLog")
    dialog.resize(660, 540)
    layout = QVBoxLayout(dialog)
    label = QLabel(text(
        "These file paths and field assignments are ready to enter in the OpenLog importer.",
        "En el importador de OpenLog se usan estos archivos y asignaciones de campos.",
        "Arquivos e campos sugeridos para o importador do OpenLog.",
    ))
    label.setWordWrap(True)
    layout.addWidget(label)
    mapping = QPlainTextEdit(drillhole_mapping(detection))
    mapping.setReadOnly(True)
    layout.addWidget(mapping)
    add_update_notices(layout, dialog, iface)
    copy = QPushButton(text("Copy mapping", "Copiar mapeo", "Copiar mapeamento"))
    copy.clicked.connect(lambda: QApplication.clipboard().setText(mapping.toPlainText()))
    layout.addWidget(copy)
    for role, action in actions.items():
        launch = QPushButton(text("Open OpenLog importer", "Abrir importador de OpenLog", "Abrir importador do OpenLog")
                             + f" · {_labels()[role]}")
        launch.clicked.connect(lambda checked=False, command=action: QTimer.singleShot(0, command.trigger))
        layout.addWidget(launch)
    if not actions and plugin_states(api)["OpenLog"] == "active":
        help_label = QLabel(text("OpenLog → Import → Tabular data",
                                 "OpenLog → Importar → Datos tabulares",
                                 "OpenLog → Importar → Dados tabulares"))
        layout.addWidget(help_label)
    elif not actions:
        website = QPushButton(text("OpenLog website", "Sitio web de OpenLog", "Site do OpenLog"))
        website.clicked.connect(lambda: QDesktopServices.openUrl(QUrl("https://apeiron.technology/openlog/")))
        layout.addWidget(website)
        manager = QPushButton(text("Plugin Manager", "Administrador de complementos", "Gerenciador de complementos"))
        manager.clicked.connect(lambda: _open_plugin_manager(iface, "OpenLog"))
        layout.addWidget(manager)
    dialog.show()
    parent.tw_drillhole_import = dialog
    return dialog


def open_cloud(packed, group):
    from qgis._3d import QgsPointCloudLayer3DRenderer

    layer = _point_cloud(packed["source"], index=True)
    if not layer.isValid():
        raise ValueError("QGIS could not open the LAS/LAZ dataset")
    layer.setCrs(QgsCoordinateReferenceSystem(packed["crs"]))
    layer.elevationProperties().setZScale(packed["z_scale"])
    layer.elevationProperties().setZOffset(packed["z_offset"])
    if layer.renderer3D() is None:
        renderer = QgsPointCloudLayer3DRenderer()
        renderer.setLayer(layer)
        renderer.convertFrom2DRenderer(layer.renderer())
        layer.setRenderer3D(renderer)
    layer.setCustomProperty("TerraWorkbench/scenePart", "cloud")
    QgsProject.instance().addMapLayer(layer, False)
    group.addLayer(layer)
    return layer


def cloud_asset(detection, options):
    source = str(detection.path)
    layer = _point_cloud(source)
    if not layer.isValid() or QgsCoordinateReferenceSystem(options["crs"]) != QgsCoordinateReferenceSystem(options["scene_crs"]):
        raise ValueError("Point clouds require the QGIS PDAL provider and the scene CRS")
    extent = layer.extent()
    sign = -1 if options["vertical"].endswith("_depth") else 1
    factor = options["z_factor"] * sign
    z = sorted(value * factor for value in detection.metadata["las_z_bounds"])
    if not np.isfinite(z).all() or max(abs(v) for v in z) > 1e20:
        raise ValueError("QGIS could not establish the Z range of the point cloud")
    bounds = [[extent.xMinimum(), extent.yMinimum(), z[0]], [extent.xMaximum(), extent.yMaximum(), z[1]]]
    from dataclasses import asdict

    ve = options["ve"]
    return {"source": source, "bounds": bounds, "crs": options["scene_crs"], "category": "points",
            "vertical": options["vertical"], "cloud": True, "z_scale": factor * ve,
            "z_offset": (1 - ve) * options["pivot"],
            "record": {"path": source, "property": "elevation", "units": "m", "exaggeration": ve,
                       "pivot": options["pivot"], "layers": [], "context": {}, "drape_state": None,
                       "color_state": asdict(ColorState.from_values("elevation", z))}}


def _point_cloud(path, *, index=False):
    options = QgsPointCloudLayer.LayerOptions()
    options.skipCrsValidation = True
    options.skipIndexGeneration = not index
    return QgsPointCloudLayer(str(path), Path(path).stem, "pdal", options)


def import_paths(iface, paths, scene=None):
    """Run the wizard and publish a serial batch on the GUI thread."""
    from .integrated_scene import IntegratedScene
    from ..qgis_plugin.data_import import import_working_directory

    window = iface.mainWindow()
    if getattr(window, "tw_scene_import", None) is not None:
        return
    dialog = SceneImportDialog(iface, paths, scene)
    window.tw_scene_import = dialog
    try:
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        for detection in dialog.drills:
            open_drillholes(iface, detection, window)
        if not dialog.plans:
            return
        project = QgsProject.instance()
        cache = import_working_directory(project) or (Path(project.absolutePath()) if project.absolutePath() else None)
        if cache is None:
            selected = QFileDialog.getExistingDirectory(window, text(
                "Choose a storage folder for the scene", "Elegir carpeta para los datos de la escena",
                "Escolha onde salvar os dados da cena",
            ))
            if not selected:
                return
            cache = Path(selected)
        cache /= "terraworkbench-scene"
        cache.mkdir(exist_ok=True, parents=True)
        target = (scene.canvas.mapSettings().crs() if scene else project.crs())
        if scene is None:
            map_targets = [QgsCoordinateReferenceSystem(options["crs"]) for _, options in dialog.plans
                           if options["kind"] == "planar_map"]
            if map_targets:
                target = map_targets[0]
                if any(item != target for item in map_targets):
                    raise ValueError(text("Use the same CRS for all maps in this import.",
                                          "Usa el mismo CRS para todos los mapas de esta importación.",
                                          "Use o mesmo SRC para todos os mapas desta importação."))
        if not target.isValid() or target.isGeographic():
            target = QgsCoordinateReferenceSystem(dialog.plans[0][1]["crs"])
        # The local scene's geometry, camera axes and Z are in metres.
        from qgis.core import Qgis

        target = target.horizontalCrs() if hasattr(target, "horizontalCrs") else target
        target = target if target.isValid() else QgsCoordinateReferenceSystem(dialog.plans[0][1]["crs"])
        if not target.isValid() or target.isGeographic() or target.mapUnits() != Qgis.DistanceUnit.Meters:
            raise ValueError(text("Select a projected scene CRS in metres.",
                                  "Elige un CRS proyectado en metros para la escena.",
                                  "Escolha um SRC projetado em metros para a cena."))
        plans, clouds = [], []
        for detection, options in dialog.plans:
            options.update(scene_crs=target.toWkt(), ve=dialog.ve.value(),
                           pivot=scene.entries[0].record["pivot"] if scene is not None and scene.entries else 0.)
            if detection.kind == "gx_voxel":
                from ..qgis_plugin.scene_drop_gx import voxel_runtime

                options["gx"] = voxel_runtime(window)
                if not options["gx"]:
                    continue
            if options["kind"] == "cloud":
                clouds.append(cloud_asset(detection, options))
            else:
                plans.append((detection, options))
        if not plans and not clouds:
            return
    except (OSError, ValueError, RuntimeError) as error:
        iface.messageBar().pushWarning("TerraWorkbench", host_error(error))
        return
    finally:
        window.tw_scene_import = None
        dialog.deleteLater()

    caption = text("Importing into 3D scene", "Importación a la escena 3D", "Importando dados para a cena 3D")
    progress = QProgressDialog(caption, text("Cancel", "Cancelar", "Cancelar"), 0, 100, window)
    progress.setAutoClose(False)

    def finished(error, result=None):
        project.aboutToBeCleared.disconnect(task.cancel)
        progress.close()
        progress.deleteLater()
        window.tw_scene_import = None
        if scene and scene.alive:
            scene.import_task = None
        if isinstance(error, SceneCancelled) or task.isCanceled():
            return
        if error is not None:
            iface.messageBar().pushWarning("TerraWorkbench", host_error(error))
            return
        assets, errors = result
        for packed in [*assets, *clouds]:
            try:
                IntegratedScene.add_asset(iface, packed)
            except (OSError, RuntimeError, TypeError, ValueError) as failure:
                errors.append((Path(packed["source"]).name, failure))
        for filename, details in errors:
            iface.messageBar().pushWarning("TerraWorkbench", f"{filename} · {host_error(details)}")

    task = QgsTask.fromFunction(caption, prepare_assets, plans, cache, on_finished=finished)
    task.progressChanged.connect(lambda value: progress.setValue(round(value)))
    progress.canceled.connect(task.cancel)
    project.aboutToBeCleared.connect(task.cancel)
    window.tw_scene_import = task
    if scene:
        scene.import_task = task
    QgsApplication.taskManager().addTask(task)


def scene_drop_event(iface, scene, event):
    mime = event.mimeData()
    paths = [url.toLocalFile() for url in mime.urls() if url.isLocalFile()] if mime.hasUrls() else []
    if not paths:
        return False
    event.acceptProposedAction()
    if event.type() == QEvent.Type.Drop:
        QTimer.singleShot(0, lambda: import_paths(iface, paths, scene) if scene.alive else None)
    return True


def choose_scene_files(iface, scene=None):
    paths, _ = QFileDialog.getOpenFileNames(
        scene or iface.mainWindow(), text("Add to scene", "Agregar a la escena", "Adicionar à cena"))
    if paths:
        import_paths(iface, paths, scene)
