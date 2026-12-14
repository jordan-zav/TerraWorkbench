"""QGIS adapter for the host-independent continuation connection API."""
import json

from qgis.core import (QgsProcessingAlgorithm, QgsProcessingException,
                       QgsProcessingParameterFeatureSource, QgsProcessingParameterField,
                       QgsProcessingParameterNumber, QgsProcessingParameterString,
                       QgsProcessingParameterEnum, QgsProcessingParameterFileDestination,
                       QgsProcessing, QgsProcessingOutputString)
from qgis.core import QgsVariantUtils

from ..qgis_plugin.crs_utils import require_metre_projected_crs
from ..qgis_plugin.output_transaction import publish_outputs
from ..terraworkbench_core.worms import connect_worms
from ..ui.survey_workspace_dialog import tr


class ConnectWormsAlgorithm(QgsProcessingAlgorithm):
    def name(self):
        return 'connect_continuation_worms'

    def displayName(self):
        return tr('Connect GRAV/MAG continuation worms', 'Conectar worms GRAV/MAG por altura',
                  'Conectar worms GRAV/MAG por altura')

    def group(self):
        return tr('Potential structure', 'Estructura de potenciales', 'Estrutura de potenciais')

    def groupId(self):
        return 'potential_structure'

    def createInstance(self):
        return type(self)()

    def shortHelpString(self):
        return tr('Use MIRAGE 1.4.1 lineaments with height. Split at NoData. Z is continuation height, not source depth. Ambiguous links remain candidates. Inspect lines and candidates in a 3D view using absolute Z.',
                  'Usa lineamientos MIRAGE 1.4.1 con altura. Divide en NoData. Z es altura de continuación, no profundidad. Los vínculos ambiguos quedan como candidatos. Inspecciona líneas y candidatos en vista 3D con Z absoluta.',
                  'Use lineamentos MIRAGE 1.4.1 com altura. Divida em NoData. Z é altura de continuação, não profundidade. Ligações ambíguas permanecem candidatas. Inspecione linhas e candidatos em vista 3D com Z absoluto.')

    def initAlgorithm(self, config=None):
        self.addParameter(QgsProcessingParameterFeatureSource('INPUT', tr('Lineaments by height', 'Lineamientos por altura', 'Lineamentos por altura'), [QgsProcessing.TypeVectorLine]))
        self.addParameter(QgsProcessingParameterField('HEIGHT', tr('Continuation height (m)', 'Altura de continuación (m)', 'Altura de continuação (m)'), defaultValue='height', parentLayerParameterName='INPUT', type=QgsProcessingParameterField.Numeric))
        self.addParameter(QgsProcessingParameterField('SUPPORTED', tr('Support flag (0 excludes; optional)', 'Soporte (0 excluye; opcional)', 'Suporte (0 exclui; opcional)'), parentLayerParameterName='INPUT', optional=True))
        self.addParameter(QgsProcessingParameterString('FRAME', tr('Height reference frame', 'Marco de referencia de altura', 'Referencial de altura'), defaultValue='relative_to_input_observation_plane'))
        self.addParameter(QgsProcessingParameterString('LEVELS', tr('All continuation heights (m; comma separated)', 'Todas las alturas de continuación (m; separadas por comas)', 'Todas as alturas de continuação (m; separadas por vírgulas)'), defaultValue='0,50,100'))
        self.addParameter(QgsProcessingParameterEnum('KIND', tr('Field', 'Campo', 'Campo'), ['GRAV', 'MAG'], defaultValue=0))
        for key, title, default, minimum, maximum in (
                ('DISTANCE', tr('Distance tolerance (m)', 'Tolerancia de distancia (m)', 'Tolerância de distância (m)'), 100., 0.001, 1e6),
                ('STEP', tr('Sampling step (m; <= distance/2)', 'Paso de muestreo (m; <= distancia/2)', 'Passo de amostragem (m; <= distância/2)'), 25., 0.001, 1e6),
                ('OVERLAP', tr('Minimum reciprocal overlap', 'Solape recíproco mínimo', 'Sobreposição recíproca mínima'), .5, .001, 1.),
                ('ANGLE', tr('Maximum direction difference (degrees)', 'Diferencia de dirección máxima (grados)', 'Diferença máxima de direção (graus)'), 30., 0., 89.9)):
            self.addParameter(QgsProcessingParameterNumber(key, title, QgsProcessingParameterNumber.Double, defaultValue=default, minValue=minimum, maxValue=maximum))
        self.addParameter(QgsProcessingParameterFileDestination('OUTPUT', tr('3D worms GeoPackage', 'Worms 3D GeoPackage', 'Worms 3D GeoPackage'), fileFilter='GeoPackage (*.gpkg)'))
        self.addOutput(QgsProcessingOutputString('SUMMARY', tr('Connection summary', 'Resumen de conexión', 'Resumo de conexão')))

    def processAlgorithm(self, parameters, context, feedback):
        try:
            source = self.parameterAsSource(parameters, 'INPUT', context)
            if source is None:
                raise ValueError('Missing line input')
            crs = source.sourceCrs()
            require_metre_projected_crs(crs.toWkt(), 'Continuation worms')
            height = self.parameterAsString(parameters, 'HEIGHT', context)
            support = self.parameterAsString(parameters, 'SUPPORTED', context)
            if source.fields().indexFromName(height) < 0 or (support and source.fields().indexFromName(support) < 0):
                raise ValueError('Missing height/support field')
            lines = []
            for feature in source.getFeatures():
                if feedback.isCanceled():
                    raise InterruptedError('Worm connection canceled')
                geometry = feature.geometry()
                parts = geometry.asMultiPolyline() if geometry.isMultipart() else [geometry.asPolyline()]
                if geometry.isEmpty() or not parts:
                    raise ValueError('Empty line geometry')
                supported = True
                if support:
                    flag = feature[support]
                    if flag not in (0, 1):
                        raise ValueError('Support flags must be 0 or 1, without NULL')
                    supported = bool(flag)
                for index, part in enumerate(parts):
                    attributes = {}
                    for key in ('route', 'method', 'scale', 'strength', 'length', 'azimuth'):
                        if source.fields().indexFromName(key) >= 0:
                            value = feature[key]
                            attributes[key] = None if QgsVariantUtils.isNull(value) else value
                    lines.append(dict(id=f'{feature.id()}:{index}', height=float(feature[height]),
                                      coordinates=[[p.x(), p.y()] for p in part], supported=supported,
                                      attributes=attributes))
            if not lines:
                raise ValueError('Declare at least one line at each level, including unsupported levels')
            result = connect_worms(lines, crs=crs.authid() or crs.toWkt(),
                height_frame=self.parameterAsString(parameters, 'FRAME', context),
                field_kind=('GRAV', 'MAG')[self.parameterAsEnum(parameters, 'KIND', context)],
                continuation_heights=[float(v) for v in self.parameterAsString(parameters, 'LEVELS', context).split(',')],
                distance_tolerance=self.parameterAsDouble(parameters, 'DISTANCE', context),
                sampling_step=self.parameterAsDouble(parameters, 'STEP', context),
                minimum_overlap=self.parameterAsDouble(parameters, 'OVERLAP', context),
                maximum_angle=self.parameterAsDouble(parameters, 'ANGLE', context), canceled=feedback.isCanceled)
            destination = self.parameterAsFileOutput(parameters, 'OUTPUT', context)
            result['recipe']['input_layer'] = source.sourceName()
            result['recipe']['input_feature_id'] = 'provider_fid:multipart_index'
            from pathlib import Path
            if Path(destination).exists():
                raise FileExistsError(destination)
            publish_outputs([destination], lambda paths: write_worms_gpkg(paths[0], result, crs.toWkt()),
                            cancelled=feedback.isCanceled)
            encoded = json.dumps(dict(recipe=result['recipe'], **result['summary']), allow_nan=False)
            feedback.pushInfo(encoded)
            self._output = destination
            return dict(OUTPUT=destination, SUMMARY=encoded)
        except (ValueError, TypeError, RuntimeError, OSError) as error:
            raise QgsProcessingException(str(error)) from error

    def postProcessAlgorithm(self, context, feedback):
        from qgis.core import QgsVectorLayer
        destination = getattr(self, '_output', None)
        if destination and context.project():
            for name in ('lines', 'candidates'):
                layer = QgsVectorLayer(destination+'|layername='+name,
                    tr('Continuation height · ', 'Altura de continuación · ', 'Altura de continuação · ')+name, 'ogr')
                if layer.isValid():
                    style_worms_layer(layer, name == 'candidates')
                    context.project().addMapLayer(layer)
        return {}


def style_worms_layer(layer, candidates=False):
    """Native QGIS 2-D and absolute-Z 3-D styling, without inversion services."""
    from qgis.core import (Qgis, QgsLineSymbol, QgsRendererCategory, QgsCategorizedSymbolRenderer,
                           QgsSingleSymbolRenderer)
    from qgis.PyQt.QtGui import QColor
    categories = [(1, '#1b9e77', tr('Accepted', 'Aceptado', 'Aceito')),
                  (0, '#d95f02', tr('Ambiguous candidate', 'Candidato ambiguo', 'Candidato ambíguo'))]
    if candidates:
        layer.setRenderer(QgsCategorizedSymbolRenderer('accepted', [
            QgsRendererCategory(value, QgsLineSymbol.createSimple({'line_color': color, 'line_width': '0.6'}), label)
            for value, color, label in categories]))
    else:
        layer.setRenderer(QgsSingleSymbolRenderer(QgsLineSymbol.createSimple({'line_color': '#377eb8'})))
    metadata = layer.metadata()
    metadata.setAbstract(tr('Z = continuation height (m), relative to audit height_frame; not source depth.',
        'Z = altura de continuación (m), relativa a height_frame de auditoría; no es profundidad.',
        'Z = altura de continuação (m), relativa a height_frame de auditoria; não é profundidade.'))
    layer.setMetadata(metadata)
    try:
        from qgis._3d import QgsLine3DSymbol, QgsSimpleLineMaterialSettings, QgsRuleBased3DRenderer
    except ImportError:
        return False
    root = QgsRuleBased3DRenderer.Rule(None)
    for value, color, label in categories if candidates else [(None, '#377eb8', tr('Continuation lines', 'Líneas de continuación', 'Linhas de continuação'))]:
        symbol = QgsLine3DSymbol()
        symbol.setRenderAsSimpleLines(True)
        symbol.setWidth(2.)
        symbol.setAltitudeClamping(Qgis.AltitudeClamping.Absolute)
        material = QgsSimpleLineMaterialSettings()
        material.setAmbient(QColor(color))
        symbol.setMaterialSettings(material)
        rule = QgsRuleBased3DRenderer.Rule(symbol)
        if value is not None:
            rule.setFilterExpression(f'"accepted" = {value}')
        rule.setDescription(label)
        root.appendChild(rule)
    renderer = QgsRuleBased3DRenderer(root)
    renderer.setLayer(layer)
    layer.setRenderer3D(renderer)
    return True


def write_worms_gpkg(path, result, wkt):
    """Persist source lines, every candidate, and a nonspatial audit record."""
    from osgeo import ogr, osr
    reference = osr.SpatialReference()
    reference.ImportFromWkt(wkt)
    dataset = ogr.GetDriverByName('GPKG').CreateDataSource(str(path))
    if dataset is None:
        raise OSError('Cannot create worms GeoPackage')
    for name, rows in (('lines', result['lines']), ('candidates', result['candidates'])):
        layer = dataset.CreateLayer(name, reference, ogr.wkbLineString25D)
        layer.CreateField(ogr.FieldDefn('record', ogr.OFTString))
        layer.CreateField(ogr.FieldDefn('accepted', ogr.OFTInteger))
        layer.CreateField(ogr.FieldDefn('ambiguous', ogr.OFTInteger))
        layer.CreateField(ogr.FieldDefn('track_id', ogr.OFTString))
        layer.CreateField(ogr.FieldDefn('persistence', ogr.OFTInteger))
        for key in ('height', 'height_span', 'overlap', 'distance', 'angle'):
            layer.CreateField(ogr.FieldDefn(key, ogr.OFTReal))
        for key in ('node_id', 'lower_id', 'upper_id'):
            layer.CreateField(ogr.FieldDefn(key, ogr.OFTString))
        layer.CreateField(ogr.FieldDefn('supported', ogr.OFTInteger))
        for row in rows:
            geometry = ogr.Geometry(ogr.wkbLineString25D)
            for p in row['coordinates']:
                geometry.AddPoint(p[0], p[1], row['height'] if name == 'lines' else p[2])
            feature = ogr.Feature(layer.GetLayerDefn())
            feature.SetGeometry(geometry)
            feature.SetField('record', json.dumps({k: v for k, v in row.items() if k != 'coordinates'}, allow_nan=False))
            for field, value in (('accepted', row.get('accepted')), ('ambiguous', row.get('ambiguous')),
                                 ('track_id', row.get('track_id')), ('persistence', row.get('persistence_levels'))):
                if value is not None:
                    feature.SetField(field, int(value) if isinstance(value, bool) else value)
            for key in ('height', 'height_span', 'overlap', 'distance', 'angle', 'supported'):
                if key in row:
                    feature.SetField(key, int(row[key]) if isinstance(row[key], bool) else row[key])
            for column, key in (('node_id', 'id'), ('lower_id', 'lower'), ('upper_id', 'upper')):
                if key in row:
                    feature.SetField(column, row[key])
            if layer.CreateFeature(feature) != 0:
                raise OSError('Failed worms feature write')
    layer = dataset.CreateLayer('audit', geom_type=ogr.wkbNone)
    layer.CreateField(ogr.FieldDefn('json', ogr.OFTString))
    feature = ogr.Feature(layer.GetLayerDefn())
    feature.SetField('json', json.dumps(dict(recipe=result['recipe'], summary=result['summary']), allow_nan=False))
    if layer.CreateFeature(feature) != 0:
        raise OSError('Failed audit write')
    dataset.FlushCache()
    dataset = None
    check = ogr.Open(str(path))
    if check is None or check.GetLayerByName('candidates').GetFeatureCount() != len(result['candidates']):
        raise OSError('Incomplete worms GeoPackage')
