"""Reviewed parameters for immutable whole-database operations."""

import json

from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtWidgets import (
    QAbstractItemView, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox,
    QFormLayout, QLabel, QLineEdit, QListWidget, QMessageBox, QSpinBox, QVBoxLayout,
)
from qgis.core import (
    QgsCoordinateReferenceSystem, QgsCoordinateTransform, QgsGeometry,
    QgsMapLayerProxyModel, QgsProject,
)
from qgis.gui import QgsMapLayerComboBox

from ..qgis_plugin.qgis_compat import qt_enum
from ..terraworkbench_core.database_operations import number_text
from .database_tools_dialog import DatabaseToolDialog
from .survey_sheet import channel_label, tr

TITLES = {
    'format': ('Channel format and units…', 'Formato y unidades del canal…', 'Formato e unidades do canal…'),
    'renumber': ('Renumber lines…', 'Renumerar líneas…', 'Renumerar linhas…'),
    'reverse': ('Reverse line direction…', 'Invertir dirección de líneas…', 'Inverter direção das linhas…'),
    'clip': ('Clip database by polygon…', 'Recortar base por polígono…', 'Recortar banco por polígono…'),
    'resample': ('Resample whole database…', 'Remuestrear la base completa…', 'Reamostrar o banco completo…'),
    'kinematics': ('Line distance and speed…', 'Distancia y velocidad por línea…', 'Distância e velocidade por linha…'),
}


class DatabaseStructureDialog(QDialog):
    # Reuse bounded asynchronous discovery, cancellation and numeric ordering.
    _load_lines = DatabaseToolDialog._load_lines
    _lines_ready = DatabaseToolDialog._lines_ready

    def done(self, result):
        self.discovery_cancel.set()
        super().done(result)

    def __init__(self, store, database, operation, selected='', line='', parent=None):
        super().__init__(parent)
        from threading import Event
        self.store, self.database, self.operation = store, database, operation
        self.rows = store.channels(database)
        self.discovery_cancel, self.discovery_generation = Event(), 0
        self.request = None
        self.metadata = json.loads(next(d['metadata'] for d in store.databases() if d['id'] == database))
        geometry = self.metadata.get('geometry', {})
        by_id = {c['id']: c['name'] for c in self.rows}
        self.crs = geometry.get('crs') or self.metadata.get('crs', '')
        self.setWindowTitle(tr(*TITLES[operation]))
        self.resize(760, 360)
        layout = QVBoxLayout(self)
        layout.setAlignment(qt_enum(Qt, 'AlignmentFlag', 'AlignTop'))
        form = QFormLayout()
        form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        layout.addLayout(form)

        def combo(labels, value='', numeric=False):
            widget = QComboBox()
            for row in self.rows:
                if not numeric or row['data_type'] not in ('string', 'large_string', 'bool'):
                    widget.addItem(channel_label(row), row['name'])
            widget.setCurrentIndex(max(0, widget.findData(value)))
            form.addRow(tr(*labels), widget)
            return widget

        def text(labels, value):
            widget = QLineEdit(value)
            form.addRow(tr(*labels), widget)
            return widget

        if operation == 'format':
            self.channel = combo(('Channel', 'Canal', 'Canal'), selected)
            self.unit = text(('Units (metadata only)', 'Unidades (solo metadatos)', 'Unidades (apenas metadados)'), '')
            self.mode = QComboBox()
            for labels, key in [(('Fixed decimals', 'Decimales fijos', 'Decimais fixos'), 'fixed'),
                                (('Scientific', 'Científico', 'Científico'), 'scientific'),
                                (('Significant digits', 'Cifras significativas', 'Algarismos significativos'), 'general')]:
                self.mode.addItem(tr(*labels), key)
            form.addRow(tr('Display', 'Presentación', 'Apresentação'), self.mode)
            self.decimals = QSpinBox()
            self.decimals.setRange(0, 15)
            self.decimals.setValue(3)
            form.addRow(tr('Decimals / digits', 'Decimales / cifras', 'Decimais / algarismos'), self.decimals)

            def load_format():
                row = next(c for c in self.rows if c['name'] == self.channel.currentData())
                self.unit.setText(row['unit'])
                settings = row.get('display_format', {})
                self.mode.setCurrentIndex(max(0, self.mode.findData(settings.get('mode', 'fixed'))))
                self.decimals.setValue(settings.get('decimals', 3))
            self.channel.currentIndexChanged.connect(load_format)
            load_format()
            note = tr('Persistent display metadata shared by sheet, profiles and line reports. Units label values; no numerical conversion. Stored precision is preserved.',
                      'Metadatos de presentación persistentes para hoja, perfiles e informes por línea. Las unidades etiquetan valores; no hay conversión numérica. Se conserva la precisión almacenada.',
                      'Metadados de apresentação persistentes para planilha, perfis e relatórios por linha. As unidades rotulam valores; não há conversão numérica. A precisão armazenada é preservada.')
        else:
            self.line = combo(('Line channel', 'Canal de línea', 'Canal de linha'), line or by_id.get(geometry.get('line_channel_id'), ''))
            if operation in ('clip', 'resample', 'kinematics', 'reverse'):
                self.x = combo(('Survey X', 'X del levantamiento', 'X do levantamento'), by_id.get(geometry.get('x_channel_id'), ''), True)
                self.y = combo(('Survey Y', 'Y del levantamiento', 'Y do levantamento'), by_id.get(geometry.get('y_channel_id'), ''), True)
                # Geometry coordinates and CRS are a reviewed pair, never inferred from labels.
                self.x.setEnabled(False)
                self.y.setEnabled(False)
            if operation == 'renumber':
                self.prefix = text(('Prefix', 'Prefijo', 'Prefixo'), 'L')
                self.first, self.increment = QSpinBox(), QSpinBox()
                self.first.setRange(-1_000_000_000, 1_000_000_000)
                self.first.setValue(1)
                self.increment.setRange(1, 1_000_000_000)
                form.addRow(tr('First number', 'Primer número', 'Primeiro número'), self.first)
                form.addRow(tr('Increment', 'Incremento', 'Incremento'), self.increment)
            if operation == 'reverse':
                self.selection_mode = QComboBox()
                self.selection_mode.addItem(tr('Selected IDs', 'IDs seleccionados', 'IDs selecionados'), 'selected')
                self.selection_mode.addItem(tr('Orient toward heading', 'Orientar hacia el rumbo', 'Orientar para o rumo'), 'heading')
                form.addRow(tr('Rule', 'Regla', 'Regra'), self.selection_mode)
                self.selected = QListWidget()
                self.selected.setMaximumHeight(140)
                self.selected.setSelectionMode(qt_enum(QAbstractItemView, 'SelectionMode', 'ExtendedSelection'))
                form.addRow(tr('Lines (Ctrl / Shift)', 'Líneas (Ctrl / Mayús)', 'Linhas (Ctrl / Shift)'), self.selected)
                self.heading = QDoubleSpinBox()
                self.heading.setRange(0, 359.999)
                form.addRow(tr('Target grid azimuth (° from north)', 'Azimut objetivo de grilla (° desde el norte)', 'Azimute alvo da grade (° do norte)'), self.heading)
                self.line.currentIndexChanged.connect(self._load_lines)
                self._load_lines()
                self.selection_mode.currentIndexChanged.connect(lambda: self.heading.setEnabled(self.selection_mode.currentData() == 'heading'))
                self.heading.setEnabled(False)
            if operation == 'clip':
                self.polygon = QgsMapLayerComboBox(self)
                self.polygon.setFilters(QgsMapLayerProxyModel.PolygonLayer)
                form.addRow(tr('QGIS polygon layer (all features)', 'Capa poligonal QGIS (todas las entidades)', 'Camada poligonal QGIS (todas as feições)'), self.polygon)
            if operation in ('resample', 'kinematics'):
                roles = self.metadata.get('channel_roles', {})
                seconds = next((c['name'] for c in self.rows if c['unit'] == 's' and c['data_type'] in ('double', 'float', 'int64')), '')
                preferred = by_id.get(roles.get('time'), '')
                if next((c['data_type'] for c in self.rows if c['name'] == preferred), '') not in ('string', 'large_string'):
                    seconds = preferred or seconds
                self.time = combo(('Numeric clock (seconds)', 'Reloj numérico (segundos)', 'Relógio numérico (segundos)'), seconds, True)
            if operation == 'resample':
                self.domain = QComboBox()
                self.domain.addItem(tr('Distance (m)', 'Distancia (m)', 'Distância (m)'), 'distance')
                self.domain.addItem(tr('Time (s)', 'Tiempo (s)', 'Tempo (s)'), 'time')
                form.addRow(tr('Station axis', 'Eje de estaciones', 'Eixo de estações'), self.domain)
                self.step = QDoubleSpinBox()
                self.step.setDecimals(6)
                self.step.setRange(.000001, 1e10)
                self.step.setValue(100)
                form.addRow(tr('Station interval', 'Intervalo de estaciones', 'Intervalo de estações'), self.step)
                self.method = QComboBox()
                self.method.addItem(tr('Regular interpolation', 'Interpolación regular', 'Interpolação regular'), 'linear')
                self.method.addItem(tr('Decimate original rows', 'Diezmar filas originales', 'Decimar registros originais'), 'decimate')
                form.addRow(tr('Method', 'Método', 'Método'), self.method)
                self.categorical = QListWidget()
                self.categorical.setMaximumHeight(90)
                self.categorical.setSelectionMode(qt_enum(QAbstractItemView, 'SelectionMode', 'ExtendedSelection'))
                for row in self.rows:
                    self.categorical.addItem(row['name'])
                form.addRow(tr('Additional categorical channels', 'Canales categóricos adicionales', 'Canais categóricos adicionais'), self.categorical)
            source = next(d['name'] for d in store.databases() if d['id'] == database)
            label = source + '_' + operation
            if operation == 'kinematics':
                label = 'Track'
                existing = {c['name'] for c in self.rows}
                while label+'_distance' in existing or label+'_speed' in existing:
                    label += '_2'
            else:
                existing = {d['name'] for d in store.databases(include_archived=True)}
                while label in existing:
                    label += '_2'
            self.output = text(('New channel prefix' if operation == 'kinematics' else 'New database',
                                'Prefijo de canales nuevos' if operation == 'kinematics' else 'Base nueva',
                                'Prefixo de canais novos' if operation == 'kinematics' else 'Banco novo'), label[:180])
            notes = {
                'renumber': ('New IDs in first-appearance order. Repeated IDs keep one number. Line type channels and traverse/tie metadata are retained.', 'IDs nuevos por orden de aparición. Un ID repetido conserva su número. Se conservan los canales de tipo y los metadatos de vuelo/control.', 'Novos IDs por ordem de aparição. Um ID repetido mantém seu número. Canais de tipo e metadados de voo/controle são preservados.'),
                'reverse': ('All channels, clocks and fiducials travel together. Clocks may then decrease; they are not rebased. Heading mode reverses runs more than 90° from the target.', 'Todos los canales, relojes y fiduciales se reordenan juntos. Los relojes pueden quedar decrecientes; no se recalculan. Por rumbo se invierten tramos a más de 90° del objetivo.', 'Todos os canais, relógios e fiduciais são reordenados juntos. Relógios podem ficar decrescentes; não são recalculados. Por rumo, inverte trechos a mais de 90° do alvo.'),
                'clip': ('Uses all polygon features, transformed to survey CRS. Includes boundaries and excludes holes/null XY. Every channel is subset together.', 'Usa todas las entidades poligonales, transformadas al CRS del levantamiento. Incluye bordes y excluye huecos/XY nulos. Todos los canales se recortan juntos.', 'Usa todas as feições poligonais, transformadas ao SRC do levantamento. Inclui bordas e exclui buracos/XY nulos. Todos os canais são recortados juntos.'),
                'resample': ('Float channels: linear interpolation without bridging nulls. Integers, text, line IDs and categories: nearest (ties choose earlier). No extrapolation or anti-alias filter. Invalid XY/axis split runs; repeated/decreasing stations are rejected.', 'Canales continuos: interpolación lineal sin cruzar nulos. Enteros, texto, IDs y categorías: vecino más cercano (empates al anterior). Sin extrapolación ni filtro antialias. XY/eje nulos separan tramos; se rechazan estaciones repetidas o decrecientes.', 'Canais contínuos: interpolação linear sem cruzar nulos. Inteiros, texto, IDs e categorias: vizinho mais próximo (empates no anterior). Sem extrapolação ou filtro antialias. XY/eixo nulos separam trechos; estações repetidas ou decrescentes são rejeitadas.'),
                'kinematics': ('Projected survey CRS required. Distance resets per line run/null gap; speed uses the incoming edge and positive time differences. First speed is null. Outputs: _distance (m), _speed (m/s).', 'Requiere CRS proyectado del levantamiento. Distancia reiniciada por tramo/hueco; velocidad de la arista entrante con tiempo positivo. Primera velocidad nula. Salidas: _distance (m), _speed (m/s).', 'Requer SRC projetado do levantamento. Distância reinicia por trecho/lacuna; velocidade da aresta de entrada com tempo positivo. Primeira velocidade nula. Saídas: _distance (m), _speed (m/s).'),
            }
            note = tr(*notes[operation])
            note += '\n' + tr('Original database preserved. Whole database; view filters do not apply. Limit: 3 million rows / 256 MiB.', 'Base original conservada. Base completa; no aplica filtros de vista. Límite: 3 millones de filas / 256 MiB.', 'Banco original preservado. Banco completo; filtros de visualização não se aplicam. Limite: 3 milhões de registros / 256 MiB.')
        label = QLabel(note)
        label.setWordWrap(True)
        layout.addWidget(label)
        buttons = QDialogButtonBox(qt_enum(QDialogButtonBox, 'StandardButton', 'Ok') | qt_enum(QDialogButtonBox, 'StandardButton', 'Cancel'))
        buttons.button(qt_enum(QDialogButtonBox, 'StandardButton', 'Ok')).setText(tr('Run', 'Ejecutar', 'Executar'))
        buttons.button(qt_enum(QDialogButtonBox, 'StandardButton', 'Cancel')).setText(tr('Cancel', 'Cancelar', 'Cancelar'))
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def accept(self):
        try:
            if self.operation == 'format':
                request = dict(channel=self.channel.currentData(), unit=self.unit.text(),
                               mode=self.mode.currentData(), decimals=self.decimals.value())
            else:
                request = dict(operation=self.operation, output=self.output.text().strip(), line=self.line.currentData())
                if not request['output'] or len(request['output']) > 180:
                    raise ValueError(tr('Enter a new output name.', 'Introduce un nombre nuevo de salida.', 'Informe um novo nome de saída.'))
                if self.operation == 'renumber':
                    request.update(prefix=self.prefix.text(), start=self.first.value(), increment=self.increment.value())
                if self.operation in ('reverse', 'clip', 'resample', 'kinematics'):
                    geometry = self.metadata.get('geometry', {})
                    by_id = {c['id']: c['name'] for c in self.rows}
                    if any(geometry.get(k) not in by_id for k in ('x_channel_id', 'y_channel_id')) or not self.crs:
                        raise ValueError(tr('Configure survey geometry and CRS first.', 'Configura primero la geometría y el CRS del levantamiento.', 'Configure primeiro a geometria e o SRC do levantamento.'))
                    request.update(x=self.x.currentData(), y=self.y.currentData())
                if self.operation == 'reverse':
                    if self.selection_mode.currentData() == 'heading':
                        request['heading'] = self.heading.value()
                    else:
                        values = [item.data(qt_enum(Qt, 'ItemDataRole', 'UserRole')) for item in self.selected.selectedItems()]
                        numeric = next(c['data_type'] for c in self.rows if c['name'] == request['line']) not in ('string', 'large_string')
                        request['selected'] = [number_text(float(v)) if numeric else v for v in values]
                        if not values or not self.selected.isEnabled():
                            raise ValueError(tr('Select lines.', 'Selecciona líneas.', 'Selecione linhas.'))
                if self.operation in ('kinematics', 'resample'):
                    request['time'] = self.time.currentData()
                if self.operation == 'resample':
                    request.update(domain=self.domain.currentData(), step=self.step.value(), method=self.method.currentData(),
                                   categorical=[i.text() for i in self.categorical.selectedItems()])
                metric = self.operation == 'kinematics' or request.get('domain') == 'distance' or request.get('heading') is not None
                if metric:
                    crs = QgsCoordinateReferenceSystem(self.crs.replace('\\"', '"'))
                    if not crs.isValid() or crs.isGeographic():
                        raise ValueError(tr('Geographic or invalid CRS: reproject the survey first.', 'CRS geográfico o inválido: reproyecta primero el levantamiento.', 'SRC geográfico ou inválido: reprojete primeiro o levantamento.'))
                if self.operation == 'clip':
                    layer = self.polygon.currentLayer()
                    crs = QgsCoordinateReferenceSystem(self.crs.replace('\\"', '"'))
                    if layer is None or not layer.crs().isValid() or not crs.isValid():
                        raise ValueError(tr('Choose a polygon layer with a declared CRS.', 'Elige una capa poligonal con CRS declarado.', 'Escolha uma camada poligonal com SRC declarado.'))
                    transform = QgsCoordinateTransform(layer.crs(), crs, QgsProject.instance())
                    geometries, vertices = [], 0
                    for feature in layer.getFeatures():
                        geom = QgsGeometry(feature.geometry())
                        if geom.isEmpty() or not geom.isGeosValid():
                            raise ValueError(tr('Invalid polygon geometry.', 'Geometría poligonal inválida.', 'Geometria poligonal inválida.'))
                        vertices += sum(1 for _ in geom.vertices())
                        if vertices > 1_000_000 or len(geometries) >= 100_000:
                            raise ValueError(tr('Polygon layer exceeds geometry budget.', 'La capa excede el límite de geometrías.', 'A camada excede o limite de geometrias.'))
                        if geom.transform(transform) != 0:
                            raise ValueError(tr('Polygon CRS transformation failed.', 'Falló la transformación del CRS del polígono.', 'Falha na transformação do SRC do polígono.'))
                        geometries.append(geom)
                    polygon = QgsGeometry.unaryUnion(geometries)
                    if polygon.isEmpty() or not polygon.isGeosValid():
                        raise ValueError(tr('No valid polygon coverage.', 'No hay cobertura poligonal válida.', 'Não há cobertura poligonal válida.'))
                    request['polygon_wkb'] = bytes(polygon.asWkb())
        except Exception as error:
            QMessageBox.warning(self, tr('Check parameters', 'Revisa los parámetros', 'Revise os parâmetros'), str(error))
            return
        self.request = request
        super().accept()
