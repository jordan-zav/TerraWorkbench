"""Compact, read-only inventory of a survey snapshot."""

import json
from datetime import datetime
from pathlib import Path

from qgis.PyQt.QtCore import QTimer, Qt
from qgis.PyQt.QtWidgets import (
    QApplication, QAbstractItemView, QDialog, QFormLayout, QGroupBox,
    QHBoxLayout, QHeaderView, QLabel, QPushButton, QTableWidget,
    QTableWidgetItem, QVBoxLayout, QFileDialog, QMessageBox,
)

from .survey_sheet import tr
from ..qgis_plugin.qgis_compat import qt_enum
from ..terraworkbench_core.survey_map import _station_mode
from ..terraworkbench_core.survey_properties import channels_csv

TITLE = ('Survey properties', 'Propiedades del levantamiento', 'Propriedades do levantamento')
ACTION = tuple(t + '…' for t in TITLE)
LABELS = {
    'name': ('Database', 'Base de datos', 'Banco de dados'),
    'source': ('Source file', 'Archivo de origen', 'Arquivo de origem'),
    'format': ('Format / dialect', 'Formato / dialecto', 'Formato / dialeto'),
    'imported': ('Imported on', 'Fecha de importación', 'Data de importação'),
    'version': ('Imported with version', 'Versión de importación', 'Versão de importação'),
    'crs': ('CRS', 'CRS', 'SRC'),
    'crs_name': ('CRS name', 'Nombre del CRS', 'Nome do SRC'),
    'samples': ('Total samples', 'Muestras totales', 'Total de amostras'),
    'traverse': ('Flight lines', 'Líneas de vuelo', 'Linhas de voo'),
    'tie': ('Control lines', 'Líneas de control', 'Linhas de controle'),
    'other': ('Other lines', 'Otras líneas', 'Outras linhas'),
    'total_km': ('Total length (km)', 'Longitud total (km)', 'Comprimento total (km)'),
    'sample_distance_m': ('Mean sample interval (m)', 'Intervalo medio de muestras (m)', 'Intervalo médio de amostras (m)'),
    'sample_time_s': ('Mean time interval (s)', 'Intervalo medio de tiempo (s)', 'Intervalo médio de tempo (s)'),
    'traverse_spacing_m': ('Estimated flight spacing (m)', 'Espaciado de vuelo estimado (m)', 'Espaçamento de voo estimado (m)'),
    'tie_spacing_m': ('Estimated control spacing (m)', 'Espaciado de control estimado (m)', 'Espaçamento de controle estimado (m)'),
    'heading_deg': ('Mean flight heading (°)', 'Rumbo medio de vuelo (°)', 'Rumo médio de voo (°)'),
    'boundary_km2': ('Detailed area (km²)', 'Área detallada (km²)', 'Área detalhada (km²)'),
    'xmin': ('X minimum', 'X mínimo', 'X mínimo'), 'xmax': ('X maximum', 'X máximo', 'X máximo'),
    'ymin': ('Y minimum', 'Y mínimo', 'Y mínimo'), 'ymax': ('Y maximum', 'Y máximo', 'Y máximo'),
}
_STATION_FIELDS = {
    "traverse", "tie", "other", "total_km", "sample_distance_m", "sample_time_s",
    "traverse_spacing_m", "tie_spacing_m", "heading_deg",
}

ROLES = {
    'latitude': ('Latitude', 'Latitud', 'Latitude'),
    'longitude': ('Longitude', 'Longitud', 'Longitude'),
    'x': ('X', 'X', 'X'), 'y': ('Y', 'Y', 'Y'),
    'line': ('Line', 'Línea', 'Linha'), 'time': ('Time', 'Tiempo', 'Tempo'),
    'line_type': ('Line type', 'Tipo de línea', 'Tipo de linha'),
    'date': ('Date', 'Fecha', 'Data'), 'fiducial': ('Fiducial', 'Fiducial', 'Fiducial'),
    'magnetic': ('Magnetic', 'Magnético', 'Magnético'), 'igrf': ('IGRF', 'IGRF', 'IGRF'),
    'diurnal': ('Diurnal', 'Diurna', 'Diurna'),
    'sensor': ('Sensor', 'Sensor', 'Sensor'), 'flight': ('Flight', 'Vuelo', 'Voo'),
    'height_agl': ('Height AGL', 'Altura AGL', 'Altura AGL'),
    'height_ellipsoidal': ('Ellipsoidal height', 'Altura elipsoidal', 'Altura elipsoidal'),
    'height_orthometric': ('Orthometric height', 'Altura ortométrica', 'Altura ortométrica'),
}
DIALECTS = {
    'delimited': ('Delimited text', 'Texto delimitado', 'Texto delimitado'),
    'whitespace': ('Whitespace text', 'Texto por espacios', 'Texto por espaços'),
    'fixed': ('Fixed-width text', 'Texto de ancho fijo', 'Texto de largura fixa'),
    'geosoft': ('Geosoft XYZ sections', 'Secciones XYZ de Geosoft', 'Seções XYZ Geosoft'),
}
OPERATIONS = {
    'formula': ('Formula', 'Fórmula', 'Fórmula'),
    'duplicate': ('Duplicate', 'Duplicación', 'Duplicação'),
    'channel_filter': ('Channel filter', 'Filtro de canal', 'Filtro de canal'),
    'line_leveling': ('Line leveling', 'Nivelación de líneas', 'Nivelamento de linhas'),
    'reproject': ('Reprojection', 'Reproyección', 'Reprojeção'),
    'fill_gaps': ('Fill gaps', 'Rellenar huecos', 'Preencher lacunas'),
    'decimate': ('Decimation', 'Diezmado', 'Decimação'),
    'derivative': ('Derivative', 'Derivada', 'Derivada'),
    'magnetic_corrections': ('Magnetic corrections', 'Correcciones magnéticas', 'Correções magnéticas'),
    'renumber': ('Renumber lines', 'Renumerar líneas', 'Renumerar linhas'),
    'reverse': ('Reverse lines', 'Invertir líneas', 'Inverter linhas'),
    'clip': ('Polygon clip', 'Recorte por polígono', 'Recorte por polígono'),
    'resample': ('Resampling', 'Remuestreo', 'Reamostragem'),
}


def value_text(value):
    if value is None or value == '':
        return tr('Unavailable', 'No disponible', 'Indisponível')
    if isinstance(value, float):
        return f'{value:,.3f}'
    return str(value)


def local_import_text(value):
    """Render UTC catalogue time in the host timezone; keep the JSON unchanged."""
    try:
        instant = datetime.fromisoformat(value)
        return instant.astimezone().strftime(tr('%Y-%m-%d %H:%M', '%d/%m/%Y %H:%M', '%d/%m/%Y %H:%M'))
    except (TypeError, ValueError, OverflowError):
        return value


class SurveyPropertiesDialog(QDialog):
    def __init__(self, summary, parent=None, *, run_properties=None):
        super().__init__(parent)
        self.summary = summary
        self._fields = {}
        channels = summary["channels"]
        line = next((row["name"] for row in channels if row["role"] == "line"), None)
        self._stations = _station_mode(line, (row["name"] for row in channels))
        self.setObjectName('surveyPropertiesDialog')
        self.setWindowTitle(tr(*TITLE))
        self.resize(1150, 650)
        layout = QVBoxLayout(self)
        heading = QLabel(tr(*TITLE))
        font = heading.font()
        font.setBold(True)
        font.setPointSize(font.pointSize() + 2)
        heading.setFont(font)
        layout.addWidget(heading)
        groups = QHBoxLayout()
        layout.addLayout(groups)
        for key, titles in (
            ('general', ('General', 'General', 'Geral')),
            ('content', ('Content', 'Contenido', 'Conteúdo')),
            ('extent', ('Extent', 'Extensión', 'Extensão')),
        ):
            group = QGroupBox(tr(*titles))
            form = QFormLayout(group)
            form.setVerticalSpacing(4)
            groups.addWidget(group, 1)
            for field, value in summary[key].items():
                if key == 'general' and field == 'format' and value in DIALECTS:
                    value = tr(*DIALECTS[value])
                if field == 'imported' and value:
                    value = local_import_text(value)
                if field == 'boundary_km2' or (self._stations and field in _STATION_FIELDS):
                    continue
                label = QLabel(value_text(value))
                label.setWordWrap(True)
                label.setTextInteractionFlags(qt_enum(Qt, 'TextInteractionFlag', 'TextSelectableByMouse'))
                label.setObjectName('property_' + field)
                self._fields[field] = label
                titles = LABELS[field]
                if self._stations and field == "samples":
                    titles = ("Station observations", "Observaciones de estación", "Observações de estação")
                form.addRow(tr(*titles), label)
        if not self._stations and summary.get('geometry_mode') == 'pending':
            note = QLabel(tr(
                'Initial line counts use the available line labels and types. Flight metrics refine the classification.',
                'Los conteos iniciales usan los identificadores y tipos de línea disponibles. Las métricas de vuelo afinan la clasificación.',
                'As contagens iniciais usam os identificadores e tipos de linha disponíveis. As métricas de voo refinam a classificação.'))
            note.setWordWrap(True)
            layout.addWidget(note)
        coverage = QGroupBox(tr('Coverage area', 'Área de cobertura', 'Área de cobertura'))
        form = QFormLayout(coverage)
        for field, titles in (
            ('estimated_area', ('Station envelope (km²)', 'Envolvente de estaciones (km²)', 'Envoltória das estações (km²)')
             if self._stations else ('Estimated area (km²)', 'Área estimada (km²)', 'Área estimada (km²)')),
            ('boundary_km2', LABELS['boundary_km2']),
        ):
            if self._stations and field == "boundary_km2":
                continue
            label = QLabel()
            label.setObjectName('property_' + field)
            label.setTextInteractionFlags(qt_enum(Qt, 'TextInteractionFlag', 'TextSelectableByMouse'))
            self._fields[field] = label
            form.addRow(tr(*titles), label)
        self._estimate_note = QLabel()
        self._estimate_note.setWordWrap(True)
        form.addRow(self._estimate_note)
        area_actions = QHBoxLayout()
        form.addRow(area_actions)
        layout.addWidget(coverage)
        layout.addWidget(QLabel(tr('Channels', 'Canales', 'Canais')))
        headers = [('Name', 'Nombre', 'Nome'), ('Role', 'Rol', 'Papel'), ('Type', 'Tipo', 'Tipo'),
                   ('Units', 'Unidades', 'Unidades'), ('Format', 'Formato', 'Formato'),
                   ('Origin / operation', 'Origen / operación', 'Origem / operação'), ('Nulls', 'Nulos', 'Nulos')]
        self.table = QTableWidget(len(summary['channels']), len(headers))
        self.table.setHorizontalHeaderLabels([tr(*h) for h in headers])
        self.table.setEditTriggers(qt_enum(QAbstractItemView, 'EditTrigger', 'NoEditTriggers'))
        self.table.verticalHeader().hide()
        for row, channel in enumerate(summary['channels']):
            settings = channel['format']
            modes = {'fixed': ('Fixed', 'Fijo', 'Fixo'), 'scientific': ('Scientific', 'Científico', 'Científico'),
                     'general': ('Significant digits', 'Cifras significativas', 'Algarismos significativos')}
            fmt = (tr(*modes.get(settings.get('mode'), modes['general'])) + ': ' + str(settings.get('decimals', 6))) if settings else tr('Automatic', 'Automático', 'Automático')
            origin = tr('Imported', 'Importado', 'Importado') if channel['origin'] == 'imported' else tr('Derived', 'Derivado', 'Derivado')
            if channel['operation']:
                operation = channel['operation']
                origin += ' · ' + (tr(*OPERATIONS[operation]) if operation in OPERATIONS else operation.replace('_', ' '))
            values = [channel['name'], tr(*ROLES[channel['role']]) if channel['role'] in ROLES else channel['role'],
                      channel['type'], channel['units'], fmt, origin, channel['nulls']]
            for column, value in enumerate(values):
                self.table.setItem(row, column, QTableWidgetItem(str(value)))
        self.table.resizeColumnsToContents()
        self.table.resizeRowsToContents()
        self.table.horizontalHeader().setStretchLastSection(False)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.table, 1)
        buttons = QHBoxLayout()
        layout.addLayout(buttons)
        if run_properties:
            for stage, titles in (
                ('metrics', ('Calculate flight metrics', 'Calcular métricas de vuelo', 'Calcular métricas de voo')),
                ('estimate', ('Estimate area', 'Estimar área', 'Estimar área')),
                ('detailed', ('Calculate detailed area', 'Calcular área detallada', 'Calcular área detalhada')),
            ):
                if self._stations and stage != "estimate":
                    continue
                if self._stations:
                    titles = ("Calculate envelope", "Calcular envolvente", "Calcular envoltória")
                action = QPushButton(tr(*titles))
                action.setObjectName('survey_properties_' + stage)
                action.setEnabled(summary.get('geometry_mode') == 'pending'
                                  or summary['extent']['boundary_km2'] is not None)
                action.clicked.connect(lambda checked=False, stage=stage: run_properties(stage))
                (buttons if stage == 'metrics' else area_actions).addWidget(action)
        self.update_summary(summary)
        if self._stations and run_properties and summary.get("geometry_mode") == "pending":
            QTimer.singleShot(0, lambda: run_properties("estimate"))
        for titles, callback in (
            (('Copy to clipboard', 'Copiar al portapapeles', 'Copiar para a área de transferência'), self.copy),
            (('Export JSON…', 'Exportar JSON…', 'Exportar JSON…'), lambda: self.export('json')),
            (('Export channel CSV…', 'Exportar CSV de canales…', 'Exportar CSV de canais…'), lambda: self.export('csv')),
            (('Close', 'Cerrar', 'Fechar'), self.close),
        ):
            button = QPushButton(tr(*titles))
            button.clicked.connect(callback)
            buttons.addWidget(button)

    def update_summary(self, summary):
        self.summary = summary
        pending = tr('Pending', 'Pendiente', 'Pendente')
        has_geometry = (summary.get('geometry_mode') == 'pending'
                        or summary.get('geometry_mode') == 'metrics'
                        or summary['extent']['boundary_km2'] is not None)
        metric_fields = ('total_km', 'sample_distance_m', 'traverse_spacing_m',
                         'tie_spacing_m', 'heading_deg')
        for field in ('traverse', 'tie', 'other', 'sample_time_s', *metric_fields):
            if field in self._fields:
                value = summary['content'][field]
                awaiting = summary.get('geometry_mode') == 'pending' and field in metric_fields
                self._fields[field].setText(pending if awaiting else value_text(value))
        value = summary['extent']['boundary_km2']
        if 'boundary_km2' in self._fields:
            self._fields['boundary_km2'].setText(pending if value is None and has_geometry else value_text(value))
        estimate = summary.get('estimated_area')
        area = summary["extent"]["boundary_km2"]
        value = value_text(estimate['area_km2']) if estimate else (
            pending if 'estimated_area' not in summary and has_geometry else value_text(None))
        if self._stations and not estimate and area is not None:
            value = value_text(area)
        self._fields['estimated_area'].setText(value)
        if self._stations:
            note = tr(
                "Convex envelope of mapped station observations. It spans gaps between stations.",
                "Envolvente convexa de las observaciones localizadas. Abarca los espacios entre estaciones.",
                "Envoltória convexa das observações localizadas. Abrange os espaços entre estações.")
            if estimate and estimate.get("vertices") is not None:
                note += " " + tr("{n:,} positions used.", "{n:,} posiciones utilizadas.",
                                  "{n:,} posições utilizadas.").format(n=estimate["vertices"])
        elif estimate and estimate['method'] == 'sampled_flight_strips':
            note = tr(
                'Method: sum of sampled flight strips. Gaps between strips remain open; overlaps can be counted twice.',
                'Método: suma de franjas de vuelo muestreadas. Los huecos entre franjas quedan abiertos y los solapes pueden contarse dos veces.',
                'Método: soma de faixas de voo amostradas. Lacunas entre faixas permanecem abertas e sobreposições podem ser contadas duas vezes.')
        elif estimate:
            note = tr(
                'Method: convex envelope of sampled positions. It fills holes and spans gaps between blocks.',
                'Método: envolvente convexa de posiciones muestreadas. Rellena huecos y une bloques separados.',
                'Método: envoltória convexa das posições amostradas. Preenche lacunas e une blocos separados.')
        else:
            note = tr(
                'Estimate uses sampled flight lines. The detailed calculation uses the original contour method.',
                'La estimación usa líneas de vuelo muestreadas. El cálculo detallado usa el método original del contorno.',
                'A estimativa usa linhas de voo amostradas. O cálculo detalhado usa o método original do contorno.')
        self._estimate_note.setText(note)


    def copy(self):
        QApplication.clipboard().setText(json.dumps(self.summary, ensure_ascii=False, indent=2))

    def export(self, extension):
        path, _ = QFileDialog.getSaveFileName(self, tr('Export', 'Exportar', 'Exportar'),
                                             'survey-properties.' + extension, f'{extension.upper()} (*.{extension})')
        if path:
            try:
                Path(path).write_text(channels_csv(self.summary) if extension == 'csv' else json.dumps(self.summary, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
            except OSError as error:
                QMessageBox.warning(self, tr(*TITLE), str(error))
