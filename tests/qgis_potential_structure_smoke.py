"""Run the extracted plugin in real QGIS, using only Qt offscreen and APIs."""
# ruff: noqa: E402
import argparse
import importlib.util
import json
import os
from pathlib import Path
import sys
from zipfile import ZipFile

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--root', type=Path, required=True)
parser.add_argument('--output', type=Path, required=True)
parser.add_argument('--mirage-wheel', type=Path, required=True)
parser.add_argument('--dependencies', type=Path, required=True)
args = parser.parse_args()
args.output.mkdir(parents=True, exist_ok=False)
os.environ['QT_QPA_PLATFORM'] = 'offscreen'
os.environ['QGIS_CUSTOM_CONFIG_PATH'] = str(args.output/'profile')
os.environ['QGIS_AUTH_DB_DIR_PATH'] = str(args.output/'profile'/'auth')
Path(os.environ['QGIS_AUTH_DB_DIR_PATH']).mkdir(parents=True)
engine_path = args.output/'mirage-engine'
ZipFile(args.mirage_wheel).extractall(engine_path)
sys.path.append(str(engine_path))
sys.path.append(str(args.dependencies))
import numpy as np
from osgeo import gdal, ogr, osr
from qgis.core import (QgsApplication, QgsProject, QgsProcessingContext, QgsProcessingFeedback,
                       QgsRasterLayer, QgsVectorLayer, Qgis, QgsProcessingException,
                       QgsFeature, QgsGeometry)
from qgis.PyQt.QtGui import QFont, QFontDatabase

app = QgsApplication([], True)
app.initQgis()
font_id = QFontDatabase.addApplicationFont(str(Path(os.environ['WINDIR'])/'Fonts'/'arial.ttf'))
families = QFontDatabase.applicationFontFamilies(font_id)
assert families, 'Offscreen captures require an explicit usable font'
app.setFont(QFont(families[0], 10))
sys.path.insert(0, str(Path(QgsApplication.prefixPath())/'python'/'plugins'))
import processing
spec = importlib.util.spec_from_file_location('TerraWorkbench', args.root/'__init__.py',
                                             submodule_search_locations=[str(args.root)])
module = importlib.util.module_from_spec(spec)
sys.modules['TerraWorkbench'] = module
spec.loader.exec_module(module)
from TerraWorkbench.qgis_plugin.provider import TerraWorkbenchProvider
from TerraWorkbench.terraworkbench_core import lineaments
from TerraWorkbench.ui.i18n import set_language

provider = TerraWorkbenchProvider()
assert QgsApplication.processingRegistry().addProvider(provider)
assert lineaments.engine().__version__ == '1.4.1'
context = QgsProcessingContext()
context.setProject(QgsProject.instance())
feedback = QgsProcessingFeedback()
reference = osr.SpatialReference()
reference.ImportFromEPSG(32718)


def raster(name, values, pixel=25):
    path = args.output/(name+'.tif')
    ds = gdal.GetDriverByName('GTiff').Create(str(path), values.shape[1], values.shape[0], 1, gdal.GDT_Float64)
    ds.SetGeoTransform((500000, pixel, 0, 8000000, 0, -pixel))
    ds.SetProjection(reference.ExportToWkt())
    ds.GetRasterBand(1).WriteArray(values)
    ds = None
    layer = QgsRasterLayer(str(path), name)
    assert layer.isValid()
    return layer


image = np.tile(np.tanh((np.arange(64)-32)/3), (64, 1))
source = raster('synthetic_contact', image)
worming = processing.run('terraworkbench:mirage_worming', dict(INPUT=source,
    OUTPUT=str(args.output/'mirage_2d.gpkg'), HEIGHTS='0,50,100', THRESHOLD=.2),
    context=context, feedback=feedback)
lines = QgsVectorLayer(worming['OUTPUT']+'|layername=lineaments', 'MIRAGE 1.4.1', 'ogr')
assert lines.isValid() and lines.featureCount() > 0
QgsProject.instance().addMapLayer(lines)
heights = sorted({float(f['height']) for f in lines.getFeatures()})
assert heights == [0, 50, 100], heights
parameters = dict(INPUT=lines, HEIGHT='height', LEVELS='0,50,100', FRAME='relative_observation_plane',
                  DISTANCE=100, STEP=25, OVERLAP=.5, ANGLE=30, KIND=1,
                  OUTPUT=str(args.output/'connected.gpkg'))
connected = processing.run('terraworkbench:connect_continuation_worms', parameters,
                           context=context, feedback=feedback)
stored = ogr.Open(connected['OUTPUT'])
assert stored.GetLayerByName('lines').GetFeatureCount() == lines.featureCount()
audit = json.loads(stored.GetLayerByName('audit').GetNextFeature().GetField('json'))
assert audit['summary']['accepted'] > 0, audit
candidate_layer = stored.GetLayerByName('candidates')
assert ogr.GT_HasZ(candidate_layer.GetGeomType())
assert candidate_layer.GetFeatureCount() == audit['summary']['accepted']+audit['summary']['ambiguous']
feature = candidate_layer.GetNextFeature()
first = feature.GetGeometryRef().Clone()
assert first.GetZ(0) in heights and first.GetZ(1) in heights
stored = None
from TerraWorkbench.algorithms.potential_structure import style_worms_layer
view_layer = QgsVectorLayer(connected['OUTPUT']+'|layername=candidates', 'Continuation candidates', 'ogr')
assert style_worms_layer(view_layer, True)
assert view_layer.renderer3D() is not None
try:
    processing.run('terraworkbench:connect_continuation_worms', parameters, context=context, feedback=feedback)
except QgsProcessingException:
    pass
else:
    raise AssertionError('Existing output was overwritten')

report = dict(qgis=Qgis.QGIS_VERSION, mirage=lineaments.provenance(), worms=audit, depth={}, captions={})
fork = QgsVectorLayer('LineString?crs=EPSG:32718&field=height:double&field=supported:integer', 'Ambiguity and NoData', 'memory')
for offset, height, supported in ((0, 0, 1), (-2, 50, 1), (2, 50, 1), (0, 100, 0)):
    feature = QgsFeature(fork.fields())
    feature.setGeometry(QgsGeometry.fromWkt(f'LINESTRING ({offset} 0, {offset} 100)'))
    feature.setAttributes([height, supported])
    assert fork.dataProvider().addFeatures([feature])[0]
fork_result = processing.run('terraworkbench:connect_continuation_worms',
    {**parameters, 'INPUT': fork, 'SUPPORTED': 'supported', 'DISTANCE': 10, 'STEP': 2,
     'OUTPUT': str(args.output/'ambiguous.gpkg')}, context=context, feedback=feedback)
fork_summary = json.loads(fork_result['SUMMARY'])
assert fork_summary['accepted'] == 0 and fork_summary['ambiguous'] == 2 and fork_summary['unsupported'] == 1
fork_stored = ogr.Open(fork_result['OUTPUT'])
fork_layer = fork_stored.GetLayerByName('candidates')
assert fork_layer.GetFeatureCount() == 2
assert all(f.GetField('ambiguous') == 1 and f.GetField('accepted') == 0 for f in fork_layer)
fork_stored = None
report['ambiguity_nodata'] = fork_summary
x = np.linspace(-800, 800, 65)
u, h = x-35, 125.
sheet = 20000*h/(u*u+h*h)+45000
grid = raster('synthetic_sheet', np.tile(sheet, (25, 1)))
for method in ('euler', 'werner', 'spi'):
    controls = ([dict(edge_exclusion=2), dict(edge_exclusion=4)] if method == 'spi'
                else [dict(window_size=9), dict(window_size=15)])
    result = processing.run('terraworkbench:source_depth_'+method,
        dict(RASTER=grid, ELEVATION=0, INDEX=1, WINDOW=15, STRIDE=5, RESIDUAL=.5, ERROR=1,
             MIN_DEPTH=0, MAX_DEPTH=5000, ROBUSTNESS_RUNS=json.dumps(controls), GROUP_XY=100,
             GROUP_Z=100, MIN_RUNS=2, OUTPUT=str(args.output/(method+'.gpkg'))),
        context=context, feedback=feedback)
    summary = json.loads(result['SUMMARY'])
    assert len(summary['runs']) == 2
    layer = QgsVectorLayer(result['OUTPUT'], method, 'ogr')
    assert layer.isValid() and layer.featureCount() == summary['accepted']
    assert layer.fields().indexFromName('run_id') >= 0
    assert all(len(g['members']) >= g['supported_runs'] for g in summary['groups'])
    if method in ('werner', 'spi'):
        assert summary['accepted'] > 0
    report['depth'][method] = summary
    (args.output/(method+'-summary.json')).write_text(json.dumps(summary, indent=2), encoding='utf-8')

for locale in ('en', 'es', 'pt'):
    set_language(locale)
    algorithm = provider.algorithm('connect_continuation_worms').createInstance()
    algorithm.initAlgorithm()
    caption = algorithm.displayName()
    report['captions'][locale] = caption
    from processing.gui.AlgorithmDialog import AlgorithmDialog
    widget = AlgorithmDialog(algorithm)
    widget.setParameters({**parameters, 'INPUT': lines.id(), 'OUTPUT': 'continuation_worms_3d.gpkg'})
    widget.resize(1050, 900)
    widget.show()
    app.processEvents()
    assert widget.grab().save(str(args.output/('qgis-'+locale+'.png')))
    widget.close()
(args.output/'qgis-results.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
print(json.dumps(dict(status='PASS', qgis=Qgis.QGIS_VERSION, worms=audit['summary'],
                      depth={k: v['accepted'] for k, v in report['depth'].items()})))
QgsApplication.processingRegistry().removeProvider(provider)
QgsProject.instance().clear()
# Native GDAL/QGIS teardown ordering is owned by the host process.
