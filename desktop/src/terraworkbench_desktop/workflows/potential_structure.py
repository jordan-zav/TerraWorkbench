"""Dedicated potential structure review; retains complete Core diagnostics."""
import json
from pathlib import Path

import numpy as np
from PySide6.QtWidgets import (QComboBox, QFileDialog, QFormLayout, QHBoxLayout,
    QLabel, QLineEdit, QPlainTextEdit, QPushButton, QTableWidget, QVBoxLayout)

from terraworkbench_core.source_depth import interpret_grid
from terraworkbench_core.worms import connect_worms, write_worms_geojson
from ..engine.i18n import translate_labels as tr, translator
from ._bridge import TaskDialog, WorkTask, fill_table


def _mirage_lines(layer):
    for feature in layer:
        geometry = feature.geometry
        if geometry is None or geometry.type not in ('LineString', 'MultiLineString'):
            raise ValueError(f'Expected a line geometry for MIRAGE feature {feature.id}')
        attributes = dict(feature.properties)
        height = attributes['height']
        if height is None:
            raise ValueError(f'Missing continuation height for MIRAGE feature {feature.id}')
        parts = [geometry.coordinates] if geometry.type == 'LineString' else geometry.coordinates
        if not parts:
            raise ValueError(f'Empty geometry for MIRAGE feature {feature.id}')
        for index, part in enumerate(parts):
            yield dict(id=f'{feature.id}:{index}', height=height, coordinates=part,
                       attributes=attributes)


def _connect_mirage_geopackage(path, options, canceled):
    try:
        import fiona
    except ImportError as error:
        raise RuntimeError('GeoPackage import requires the Desktop physics extra (Fiona)') from error
    from pyproj import CRS

    controls = dict(options)
    declared_crs = controls.pop('crs', None)
    with fiona.open(path, layer='lineaments', enabled_drivers=['GPKG']) as layer:
        if not layer.crs_wkt:
            raise ValueError('The MIRAGE lineaments layer requires a projected metre CRS')
        source_crs = CRS.from_wkt(layer.crs_wkt)
        if declared_crs and not source_crs.equals(CRS.from_user_input(declared_crs)):
            raise ValueError('Declared CRS differs from the MIRAGE lineaments layer CRS')
        if 'height' not in layer.schema['properties']:
            raise ValueError('The MIRAGE lineaments layer requires a height field in metres')
        result = connect_worms(_mirage_lines(layer), crs=source_crs, canceled=canceled, **controls)
        result['recipe'].update(source_crs_wkt=layer.crs_wkt, input_layer='lineaments',
                                input_feature_id='provider_fid:multipart_index')
        return result


def execute_structure(mode, path, options, canceled=None):
    """Same callable used by the Qt task and reproducible offscreen checks."""
    if mode == 'worms':
        if Path(path).suffix.lower() == '.gpkg':
            return _connect_mirage_geopackage(path, options, canceled)
        payload = json.loads(Path(path).read_text(encoding='utf-8'))
        lines = payload['lines'] if isinstance(payload, dict) else payload
        return connect_worms(lines, canceled=canceled, **options)
    import rasterio
    from pyproj import CRS
    with rasterio.open(path) as source:
        crs = CRS(source.crs)
        if not crs.is_projected or any(axis.unit_conversion_factor != 1 for axis in crs.axis_info):
            raise ValueError('Projected metre CRS required')
        affine = source.transform
        if affine.b or affine.d or not affine.a or not affine.e:
            raise ValueError('Unrotated grid required')
        x = affine.c + affine.a*(np.arange(source.width)+.5)
        y = affine.f + affine.e*(np.arange(source.height)+.5)
        field = source.read(1, masked=True).astype(float).filled(np.nan)
    xs = slice(None, None, 1 if affine.a > 0 else -1)
    ys = slice(None, None, 1 if affine.e > 0 else -1)
    settings = dict(options)
    elevation = settings.pop('elevation')
    if not settings.get('robustness_runs'):
        raise ValueError('Declare robustness_runs for depth review')
    result = interpret_grid(mode, x[xs], y[ys], elevation, field[ys, xs], canceled=canceled, **settings)
    result['recipe']['crs'] = crs.to_string()
    return result


class PotentialStructureDialog(TaskDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.captions = []
        self.caption(self.setWindowTitle, 'Potential structure and depth robustness',
                     'Estructura de potenciales y robustez de profundidad', 'Estrutura de potenciais e robustez de profundidade')
        self.resize(850, 650)
        layout = QVBoxLayout(self)
        self.editor = QFormLayout()
        layout.addLayout(self.editor)
        self.mode = QComboBox()
        for key, title in [('worms', tr('Continuation worms', 'Worms por continuación', 'Worms por continuação')),
                           ('euler', 'Euler'), ('werner', 'Werner'), ('spi', 'SPI')]:
            self.mode.addItem(title, key)
        self.add_field(self.mode, 'Method', 'Método', 'Método')
        self.caption(lambda title: self.mode.setItemText(0, title),
                     'Continuation worms', 'Worms por continuación', 'Worms por continuação')
        self.path = QLineEdit()
        browse = QPushButton()
        self.caption(browse.setText, 'Open input', 'Abrir entrada', 'Abrir entrada')
        browse.clicked.connect(self._browse)
        row = QHBoxLayout()
        row.addWidget(self.path)
        row.addWidget(browse)
        self.add_field(row, 'Input', 'Entrada', 'Entrada')
        self.options = QPlainTextEdit()
        self.options.setTabChangesFocus(True)
        self.options.setMaximumHeight(180)
        self.add_field(self.options, 'Explicit controls (JSON)', 'Controles explícitos (JSON)', 'Controles explícitos (JSON)')
        self.warning = QLabel()
        self.caption(self.warning.setText, 'Z in worms is continuation height. Source-depth groups are hypotheses, not basement observations.',
            'Z en worms es altura de continuación. Los grupos de profundidad son hipótesis, no observaciones de basamento.',
            'Z nos worms é altura de continuação. Grupos de profundidade são hipóteses, não observações do embasamento.')
        self.warning.setWordWrap(True)
        layout.addWidget(self.warning)
        self.table = QTableWidget()
        layout.addWidget(self.table, 1)
        self.log = QPlainTextEdit(readOnly=True)
        self.log.setMaximumHeight(100)
        layout.addWidget(self.log)
        controls = QHBoxLayout()
        layout.addLayout(controls)
        self.run_button = QPushButton()
        self.caption(self.run_button.setText, 'Run', 'Ejecutar', 'Executar')
        self.export_button = QPushButton()
        self.caption(self.export_button.setText, 'Export complete review', 'Exportar revisión completa', 'Exportar revisão completa')
        cancel = QPushButton()
        self.caption(cancel.setText, 'Cancel / Close', 'Cancelar / Cerrar', 'Cancelar / Fechar')
        for widget in (self.run_button, self.export_button, cancel):
            controls.addWidget(widget)
        self.run_button.clicked.connect(self.run)
        self.export_button.clicked.connect(self._export)
        cancel.clicked.connect(self.reject)
        self.task = WorkTask(self)
        self.task.completed.connect(self._completed)
        self.task.failed.connect(self.log.appendPlainText)
        self.task.busy_changed.connect(self._busy)
        self.mode.currentIndexChanged.connect(self._defaults)
        self.result = None
        self.result_mode = None
        self.export_button.setEnabled(False)
        translator.language_changed.connect(self.retranslate)
        self._defaults()

    def caption(self, setter, *labels):
        self.captions.append((setter, labels))
        setter(tr(*labels))

    def add_field(self, field, *labels):
        label = QLabel()
        self.caption(label.setText, *labels)
        self.editor.addRow(label, field)
        if isinstance(field, (QComboBox, QPlainTextEdit)):
            label.setBuddy(field)

    def retranslate(self, _language):
        for setter, labels in self.captions:
            setter(tr(*labels))

    def _defaults(self):
        mode = self.mode.currentData()
        if mode == 'worms':
            options = dict(crs='EPSG:32718', height_frame='relative_to_input_observation_plane',
                field_kind='MAG', distance_tolerance=100, sampling_step=25,
                minimum_overlap=.5, maximum_angle=30, continuation_heights=[0, 50, 100])
        else:
            runs = ([dict(edge_exclusion=2), dict(edge_exclusion=4)] if mode == 'spi'
                    else [dict(window_size=15), dict(window_size=21)])
            options = dict(elevation=0, robustness_runs=runs, horizontal_tolerance=100,
                           vertical_tolerance=100, minimum_runs=2)
            if mode == 'euler':
                options['structural_index'] = 1
        self.options.setPlainText(json.dumps(options, indent=2))

    def _busy(self, busy):
        self.run_button.setEnabled(not busy)
        self.export_button.setEnabled(not busy and self.result is not None)
        self.mode.setEnabled(not busy)
        self.path.setEnabled(not busy)
        self.options.setEnabled(not busy)

    def _browse(self):
        filters = ('JSON / GeoPackage (*.json *.gpkg)' if self.mode.currentData() == 'worms'
                   else 'GeoTIFF (*.tif *.tiff)')
        path, _ = QFileDialog.getOpenFileName(self, self.windowTitle(), '', filters)
        if path:
            self.path.setText(path)

    def run(self):
        try:
            mode, path = self.mode.currentData(), self.path.text()
            options = json.loads(self.options.toPlainText())
        except json.JSONDecodeError as error:
            message = tr('Invalid JSON at line {line}, column {column}.',
                         'JSON no válido en la línea {line}, columna {column}.',
                         'JSON inválido na linha {line}, coluna {column}.')
            if error.msg == 'Expecting property name enclosed in double quotes':
                message += ' ' + tr('Use double quotes around property names.',
                                    'Usa comillas dobles en los nombres de propiedad.',
                                    'Use aspas duplas nos nomes de propriedade.')
            self.log.appendPlainText(message.format(line=error.lineno, column=error.colno))
            return
        self.result_mode = mode
        self.result = None
        self.task.start(lambda canceled, progress: execute_structure(mode, path, options, canceled))

    def _completed(self, result):
        self.result = result
        self.export_button.setEnabled(True)
        if 'candidates' in result:
            keys = ('lower', 'upper', 'overlap', 'distance', 'angle', 'accepted', 'ambiguous')
            records = result['candidates']
            summary = result['summary']
        else:
            keys = ('group_id', 'supported_runs', 'compatible_runs', 'run_fraction', 'stable', 'depth_median', 'depth_span')
            records = result['groups']
            summary = result['runs']
        fill_table(self.table, keys, [[row.get(k) for k in keys] for row in records[:5000]])
        self.log.setPlainText(json.dumps(summary, ensure_ascii=False))

    def export_review(self, path):
        if self.result is None:
            raise ValueError('Run a review first')
        if 'candidates' in self.result:
            write_worms_geojson(path, self.result)
        else:
            with Path(path).open('x', encoding='utf-8') as stream:
                json.dump(self.result, stream, allow_nan=False, ensure_ascii=False, indent=2)

    def _export(self):
        if self.result is None:
            return
        path, _ = QFileDialog.getSaveFileName(self, self.windowTitle(), '', 'JSON (*.json)')
        if path:
            try:
                self.export_review(path)
            except (ValueError, OSError) as error:
                self.log.appendPlainText(str(error))
