"""QGIS 3.44 offscreen checks of installed/absent MIRAGE and localized panel."""
# ruff: noqa: E402
import argparse
import importlib.abc
import importlib.util
import json
import os
from pathlib import Path
import sys
import time

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--root', type=Path, required=True)
parser.add_argument('--session', type=Path, required=True)
parser.add_argument('--profile-root', type=Path, help='Reuse an isolated QGIS configuration root')
parser.add_argument('--missing', action='store_true')
args = parser.parse_args()
args.session.mkdir(parents=True, exist_ok=False)
os.environ['QT_QPA_PLATFORM'] = 'offscreen'
profile = (args.profile_root or args.session/'profile').resolve()
os.environ['QGIS_CUSTOM_CONFIG_PATH'] = str(profile)
(profile/'auth').mkdir(parents=True, exist_ok=True)
os.environ['QGIS_AUTH_DB_DIR_PATH'] = str(profile/'auth')
os.environ['PYTHONDONTWRITEBYTECODE'] = '1'
extensions = os.environ.get('MIRAGE_QGIS_DEPENDENCIES')
if extensions:
    sys.path.append(extensions)
support = args.session.parent/'qgis-support'
numba_support = args.session.parent/'qgis-numba'
if numba_support.is_dir():
    sys.path.append(str(numba_support))
if support.is_dir():
    sys.path.append(str(support))
if args.missing:
    class BlockMirage(importlib.abc.MetaPathFinder):
        def find_spec(self, fullname, path=None, target=None):
            if fullname == 'mirage' or fullname.startswith('mirage.'):
                raise ModuleNotFoundError('MIRAGE intentionally absent in this process')
    sys.meta_path.insert(0, BlockMirage())
else:
    engine_directory = args.session.parent/'qgis-mirage-final'
    if not engine_directory.is_dir():
        engine_directory = args.session.parent/'qgis-mirage'
    sys.path.append(str(engine_directory))
    # Only optional extensions may fall back to this clean Python 3.12 venv;
    # QGIS' NumPy, GDAL and CRS libraries keep precedence.
    sys.path.append(str(args.session.parent/'py312/Lib/site-packages'))

import numpy as np
from osgeo import gdal, osr, ogr
from qgis.core import (QgsApplication, QgsProject, QgsRasterLayer, QgsProcessingContext,
                       QgsProcessingFeedback, Qgis, QgsProcessingException)
from qgis.PyQt.QtGui import QFont, QFontDatabase

app = QgsApplication([], True)
app.initQgis()
font_path = Path(os.environ.get('WINDIR', '')) / 'Fonts/arial.ttf'
font_id = QFontDatabase.addApplicationFont(str(font_path))
families = QFontDatabase.applicationFontFamilies(font_id)
assert families,'Offscreen captures require an explicit available font'
app.setFont(QFont(families[0], 10))
assert Qgis.QGIS_VERSION.startswith('3.44.12'), Qgis.QGIS_VERSION
active_profile = Path(QgsApplication.qgisSettingsDirPath()).resolve()
assert active_profile == profile or profile in active_profile.parents
spec = importlib.util.spec_from_file_location('TerraWorkbench',args.root/'__init__.py',
                                              submodule_search_locations=[str(args.root)])
module = importlib.util.module_from_spec(spec)
sys.modules['TerraWorkbench'] = module
spec.loader.exec_module(module)
from TerraWorkbench.embedded_qpip.manager import activate_dependency_path

activate_dependency_path()
sys.path.insert(0,str(Path(QgsApplication.prefixPath())/'python/plugins'))
from processing.core.Processing import Processing
Processing.initialize()
import processing
from TerraWorkbench.qgis_plugin.provider import TerraWorkbenchProvider
from TerraWorkbench.terraworkbench_core import lineaments
from TerraWorkbench.ui.i18n import set_language
from TerraWorkbench.ui.lineaments_dialog import LineamentsDialog
from TerraWorkbench.ui.full_manual import FullManualWidget
from TerraWorkbench.qgis_plugin.lineaments import read_input
from TerraWorkbench.terraworkbench_core import provenance as processing_history

provider = TerraWorkbenchProvider()
QgsApplication.processingRegistry().addProvider(provider)
expected = {'mirage_extract','mirage_worming','mirage_wavelets','mirage_anisotropy'}
assert expected <= {algorithm.name() for algorithm in provider.algorithms()}
reference = osr.SpatialReference()
reference.ImportFromEPSG(32618)
input_path = args.session/'input.tif'
image = np.tile(np.tanh((np.arange(64)-32)/3),(64,1))
dataset = gdal.GetDriverByName('GTiff').Create(str(input_path),64,64,1,gdal.GDT_Float32)
dataset.SetGeoTransform((500000,25,0,8000000,0,-25))
dataset.SetProjection(reference.ExportToWkt())
dataset.GetRasterBand(1).WriteArray(image)
parent_history = processing_history.document(
    {"kind": "raster", "name": input_path.name},
    [processing_history.step("grid", "Synthetic contact")],
)
processing_history.write_gdal_history(dataset, input_path, parent_history)
dataset = None
layer = QgsRasterLayer(str(input_path),'Synthetic contact')
assert layer.isValid()
QgsProject.instance().addMapLayer(layer)
context = QgsProcessingContext()
context.setProject(QgsProject.instance())
feedback = QgsProcessingFeedback()
record = {'qgis':Qgis.QGIS_VERSION,'numpy':np.__version__,'python':sys.version,'font_family':families[0],
          'missing_engine':args.missing,'checks':[]}

if args.missing:
    try:
        lineaments.engine()
    except lineaments.MirageUnavailable:
        record['checks'].append('missing engine diagnosed')
    else:
        raise AssertionError('Engine unexpectedly present')
    try:
        processing.run('terraworkbench:mirage_extract',{'INPUT':layer,'OUTPUT':str(args.session/'missing.gpkg')},context=context,feedback=feedback)
    except QgsProcessingException as error:
        assert 'mirage' in str(error).lower()
        record['checks'].append('Processing gives dependency diagnostic')
    else:
        raise AssertionError('Missing engine did not fail')
    assert not (args.session/'missing.gpkg').exists()
else:
    record['provenance'] = lineaments.provenance()
    for algorithm in sorted(expected):
        output = args.session/(algorithm+'.gpkg')
        result = processing.run('terraworkbench:'+algorithm,{'INPUT':layer,'OUTPUT':str(output),
                                 'HEIGHTS':'0,50,100','SCALES':'25,50,100',
                                 'RASTER':str(output.with_suffix('.tif'))},context=context,feedback=feedback)
        assert output.exists(),result
        dataset = ogr.Open(str(output))
        lines = dataset.GetLayerByName('lineaments')
        assert lines is not None
        assert {'route','method','length','azimuth','strength','scale','height'} <= {
            lines.GetLayerDefn().GetFieldDefn(index).GetName() for index in range(lines.GetLayerDefn().GetFieldCount())}
        if algorithm == 'mirage_worming':
            assert dataset.GetLayerByName('worms').GetFeatureCount() > 0
        dataset = None
        assert output.with_suffix('.provenance.json').is_file()
        raster = Path(result['RASTER'])
        dataset = gdal.Open(str(raster))
        history = processing_history.read_raster_history(raster, dataset)
        assert [item['kind'] for item in history['steps']] == ['grid', 'filter']
        assert history['parents'] == [parent_history['id']]
        assert history['steps'][-1]['tool'] == 'terraworkbench:' + algorithm
        assert processing_history.loads(processing_history.sidecar(raster).read_text(encoding='utf-8')) == history
        assert (raster.parent / history['steps'][-1]['log']).is_file()
        assert str(args.session) not in output.with_suffix('.provenance.json').read_text(encoding='utf-8')
        dataset = None
        record['checks'].append(algorithm)
    # Preparation remains in the TerraWorkbench core, including real RTP.
    for preparation in ('rtp','tilt','thdr','dx','dy','dz'):
        prepared = lineaments.prepare(image,25,preparation)
        assert prepared.shape == image.shape and np.isfinite(prepared).all()
    record['checks'].append('six Core preparations')
    processing.run('terraworkbench:mirage_extract',{'INPUT':layer,'METHOD':0,
                   'OUTPUT':str(args.session/'legacy.gpkg'),'THRESHOLD':.1},context=context,feedback=feedback)
    record['checks'].append('legacy route through public array API')
    neural_output = args.session/'neural.gpkg'
    processing.run('terraworkbench:mirage_extract',{'INPUT':layer,'OUTPUT':str(neural_output),
                   'ROUTE':1,'METHOD':5,'MODEL':os.environ.get('MIRAGE_TEST_MODEL', str(args.session.parent/'models/teed-finetuned.json'))},
                   context=context,feedback=feedback)
    assert neural_output.exists()
    neural_dataset = ogr.Open(str(neural_output))
    assert neural_dataset.GetLayerByName('lineaments').GetFeatureCount() > 0
    neural_dataset = None
    assert 'torch' not in sys.modules
    record['checks'].append('ONNX CPU neural route without torch')
    grid = read_input(layer)
    cancelled = False
    try:
        lineaments.extract(grid.values,pixel_size=25.,cancelled=lambda:True)
    except InterruptedError:
        cancelled = True
    assert cancelled
    record['checks'].append('cooperative cancellation')

for locale in ('en','es','pt'):
    set_language(locale)
    catalog = {'qgis_version':Qgis.QGIS_VERSION,'locale':locale,
               'scope':'Actual provider inventory, not numerical or field validation',
               'algorithms':[{'id':algorithm.id(),'name':algorithm.displayName(),
                              'group':algorithm.group(),'parameters':[item.name() for item in algorithm.parameterDefinitions()]}
                             for algorithm in sorted(provider.algorithms(),key=lambda item:item.id())]}
    (args.session/f'qgis-{locale}.json').write_text(json.dumps(catalog,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    manual = FullManualWidget()
    manual.resize(1100,850)
    manual.retranslate(locale)
    manual.set_chapter_id('31')
    assert manual.chapter_combo.count() == 31
    assert manual.current_path.name == '31_lineamientos.md'
    manual.show()
    app.processEvents()
    manual.grab().save(str(args.session/f'manual-lineaments-{locale}.png'))
    manual.close()
    dialog = LineamentsDialog()
    dialog.input.setLayer(layer)
    dialog.route.setCurrentIndex(dialog.route.findData('neural'))
    assert dialog.threshold.value() == .5
    dialog.route.setCurrentIndex(dialog.route.findData('geomatic'))
    assert dialog.threshold.value() == (lineaments.profile_defaults()['threshold'] if not args.missing else .2)
    assert dialog.method.currentData() == 'calibrated'
    dialog.method.setCurrentIndex(dialog.method.findData('anisotropy'))
    assert not dialog.threshold.isEnabled() and not dialog.length.isEnabled()
    dialog.method.setCurrentIndex(dialog.method.findData('worming'))
    assert dialog.heights.isEnabled() and not dialog.scales.isEnabled()
    dialog.method.setCurrentIndex(dialog.method.findData('thdr'))
    assert not dialog.heights.isEnabled() and dialog.threshold.isEnabled()
    assert dialog.threshold.value() == .2
    dialog.method.setCurrentIndex(dialog.method.findData('calibrated'))
    dialog.threshold.setValue(.4)
    dialog.preparation.setCurrentIndex(dialog.preparation.findData('rtp'))
    assert dialog.threshold.value() == .4
    dialog.preparation.setCurrentIndex(dialog.preparation.findData('none'))
    dialog.threshold.setValue(lineaments.profile_defaults()['threshold'] if not args.missing else .2)
    dialog.show()
    app.processEvents()
    if not args.missing:
        dialog.start(True)
        deadline = time.monotonic()+30
        while dialog._task is not None and time.monotonic() < deadline:
            app.processEvents()
            time.sleep(.01)
        app.processEvents()
        assert dialog._task is None and dialog.preview_window is not None,dialog.status.text()
        dialog.preview_window.grab().save(str(args.session/f'preview-{locale}.png'))
        dialog.preview_window.close()
        if locale == 'en':
            dialog.output.setText(str(args.session/'panel-output.gpkg'))
            dialog.start(False)
            while dialog._task is not None and time.monotonic() < deadline:
                app.processEvents()
                time.sleep(.01)
            assert (args.session/'panel-output.gpkg').exists(),dialog.status.text()
            layer_names = {item.name() for item in QgsProject.instance().mapLayers().values()}
            assert {"panel-output", "panel-output.response"} <= layer_names, layer_names
            response = args.session / 'panel-output.response.tif'
            history = processing_history.read_raster_history(response)
            assert history['steps'][-1]['tool'] == 'terraworkbench:mirage_extract'
            assert history['parents'] == [parent_history['id']]
            record['checks'].append('panel uses output filenames as layer names')
    else:
        assert 'MIRAGE' in dialog.status.text()
    dialog.output.clear()
    dialog.grab().save(str(args.session/f'panel-{locale}.png'))
    dialog.dispose()
    app.processEvents()
    record['checks'].append(locale+' localized panel'+(' and preview' if not args.missing else ' without engine'))
    record['checks'].append(locale+' manual chapter 31')

# A running dialog can be disposed while its cooperative task is queued.
if not args.missing:
    dialog = LineamentsDialog()
    dialog.input.setLayer(layer)
    dialog.start(True)
    dialog.dispose()
    deadline = time.monotonic()+30
    while dialog._task is not None and time.monotonic() < deadline:
        app.processEvents()
        time.sleep(.01)
    assert dialog._task is None
    record['checks'].append('dispose while task active')

(args.session/'result.json').write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(record,ensure_ascii=True,indent=2),flush=True)
QgsProject.instance().clear()
QgsApplication.processingRegistry().removeProvider(provider)
app.processEvents()
app.exitQgis()
