"""Isolated round-17A catalog, preview, recipe-editor and replay checks.

Run with QGIS Python and TW_FILTER_TEST_SESSION pointing at a new session.
No system input, screenshots or existing user profile is used.
"""

from qgis_smoke_fixtures import qgis_smoke_application

from contextlib import ExitStack
import importlib.util
import json
import os
from pathlib import Path
import sys
import uuid
import site


def main():
    root = Path(__file__).resolve().parents[1]
    session_root = Path(os.environ['TW_FILTER_TEST_SESSION'])
    session = session_root / ('qgis-' + uuid.uuid4().hex[:8])
    session.mkdir()
    for extra in os.environ.get('TERRAWORKBENCH_TEST_DEPENDENCY_PATH', '').split(os.pathsep):
        if extra:
            site.addsitedir(extra)
    profile = session / 'qgis-profile'
    profile.mkdir(exist_ok=False)
    os.environ.update(QT_QPA_PLATFORM='offscreen', QGIS_CUSTOM_CONFIG_PATH=str(profile))
    sys.path.insert(0, str(root))
    sys.path.insert(0, str(Path(os.environ['QGIS_PREFIX_PATH']) / 'python/plugins'))
    spec = importlib.util.spec_from_file_location('TerraWorkbench', root/'__init__.py', submodule_search_locations=[str(root)])
    package = importlib.util.module_from_spec(spec)
    sys.modules['TerraWorkbench'] = package
    spec.loader.exec_module(package)
    assert Path(package.__file__).resolve() == root/'__init__.py'
    from qgis.core import QgsApplication, QgsRasterLayer
    from qgis.PyQt import sip
    from qgis.PyQt.QtCore import QSettings
    from qgis.PyQt.QtWidgets import QDialog
    QSettings.setDefaultFormat(QSettings.Format.IniFormat)
    QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope, str(profile/'settings'))
    QgsApplication.setPrefixPath(os.environ['QGIS_PREFIX_PATH'], True)
    app = QgsApplication([], False, str(profile))
    with qgis_smoke_application(app), ExitStack() as layer_cleanup:
        from processing.core.Processing import Processing
        Processing.initialize()
        import processing
        import numpy as np
        from TerraWorkbench.qgis_plugin.provider import TerraWorkbenchProvider
        from TerraWorkbench.ui.workflow_dock import (
            available_algorithms, algorithm_defaults, FilterInfoDialog, FilterStackDock, PipelineStep, run_filter_stack,
        )
        from TerraWorkbench.ui.survey_job_dialog import SurveyStepDialog, SurveyJobDialog
        from TerraWorkbench.ui.i18n import set_language
        from TerraWorkbench.terraworkbench_core.survey_store import SurveyStore
        from TerraWorkbench.terraworkbench_core.survey_text_import import TextImportOptions, ColumnSpec
        from TerraWorkbench.terraworkbench_core.survey_jobs import create_survey_job
        from TerraWorkbench.qgis_plugin.catalog_recipes import run_survey_job, run_catalog_grid
        from TerraWorkbench.qgis_plugin.raster_io import read_raster_source
        import runpy
        test_source = Path(os.environ.get('TW_TEST_SOURCE_ROOT', root))
        fixture = runpy.run_path(str(test_source/'tests/qgis_smoke_test.py'))['create_test_raster']
        provider = TerraWorkbenchProvider()
        QgsApplication.processingRegistry().addProvider(provider)
        ids = ['apparent_susceptibility', 'decorrugation', 'matched_filter']
        report = dict(checkout=str(root), catalog=len(available_algorithms()), filters={}, recipes={})
        assert report['catalog'] == 55
        dock = FilterStackDock()
        assert dock.algorithm_combo.count() == report['catalog']
        for short in ids:
            assert dock.algorithm_combo.findData('terraworkbench:'+short) >= 0
        dock.disconnect_project()
        dock.close()
        path = session/'layers.tif'
        fixture(path, matched=True)
        layer = QgsRasterLayer(str(path), 'Synthetic layers')
        # This Python-owned layer is outside the project. Destroy it before exitQgis().
        layer_cleanup.callback(sip.delete, layer)
        for short in ids:
            key = 'terraworkbench:'+short
            for lang in ('en', 'es', 'pt'):
                set_language(lang)
                algorithm = QgsApplication.processingRegistry().algorithmById(key).create()
                # create() initializes and owns fresh translated parameter definitions.
                info = FilterInfoDialog()
                info.set_algorithm(algorithm)
                assert len(info.browser.toPlainText()) > 500
                info.close()
                report['filters'].setdefault(short, {})[lang] = algorithm.displayName()
            values = algorithm_defaults(algorithm)
            result = processing.run(key, {**values, 'INPUT':layer, 'BAND':1,
                                          'OUTPUT':str(session/(short+'.tif'))})
            output = read_raster_source(result['OUTPUT'], 1)
            assert output.values.shape == (128, 128) and np.isfinite(output.values).all()
            # The same execution path used by the panel, including combined FFT eligibility.
            stack, _ = run_filter_stack(layer, 1, [PipelineStep(key, values)], output_directory=session/('stack-'+short))
            np.testing.assert_allclose(read_raster_source(stack, 1).values, output.values, rtol=1e-8, atol=1e-10)
            from TerraWorkbench.ui.live_preview import PreviewWorker
            from threading import Event
            extent = layer.extent()
            request = (str(path), 1, (extent.xMinimum(), extent.yMinimum(),
                       extent.xMaximum(), extent.yMaximum()), (256, 256),
                       [PipelineStep(key, values)], [algorithm])
            preview_results = []
            worker = PreviewWorker(1, Event(), request, None)
            worker.result.connect(lambda generation, result: preview_results.append(result))
            worker.run()
            assert len(preview_results) == 1 and not isinstance(preview_results[0], str), preview_results
            assert np.isfinite(preview_results[0][0].values).all()
            report['filters'][short]['preview'] = 'ok'
        source = session/'survey.csv'
        x, y = np.meshgrid(np.arange(16)*100., np.arange(16)*100.)
        raw = np.sin(x/200)+np.cos(y/700)
        source.write_text('x,y,raw,line,control_mask\n' + ''.join(
            f'{a},{b},{c},{int(a/100)},{int(a==0)}\n'
            for a,b,c in zip(x.ravel(), y.ravel(), raw.ravel())
        ))
        store = SurveyStore(session/'workspace', create=True)
        db = store.import_file(source, text_options=TextImportOptions(columns=[ColumnSpec(n, 'float') for n in ('x','y','raw','line','control_mask')]))
        store.configure_geometry(db, 'x', 'y', 'EPSG:32632', line='line')
        owner = QDialog()
        owner.store, owner.database = store, db
        grid = dict(id='grid', operation='grid', channels={'x':'x','y':'y','value':'raw'},
                    parameters=dict(crs='EPSG:32632',cell_size=100.,search_radius=200.,neighbours=4))
        support = SurveyStepDialog(owner, 'grid', [])
        support.confirm.setChecked(True)
        support.fields['value'].setCurrentIndex(support.fields['value'].findData('raw'))
        support.fields['line'].setCurrentIndex(support.fields['line'].findData('line'))
        old_support = support.step('idw')
        assert 'method' not in old_support['parameters']
        assert 'line' not in old_support['channels']
        method = support.parameters['method']
        method.setCurrentIndex(method.findData('traverse_pchip'))
        support.parameters['cell_size'].setValue(100.)
        pchip = support.step('pchip')
        assert pchip['channels']['control'] == 'control_mask'
        assert pchip['parameters']['method'] == 'traverse_pchip'
        assert 'search_radius' not in pchip['parameters']
        support.close()
        micro = SurveyStepDialog(owner, 'microlevel', [pchip])
        micro.fields['value'].setCurrentIndex(micro.fields['value'].findData('raw'))
        micro.confirm.setChecked(True)
        micro_step = micro.step('micro')
        assert micro_step['parameters']['across_wavelength'] == 400
        assert micro_step['parameters']['along_wavelength'] == 1250
        plan = create_survey_job(store, db, [pchip, micro_step])
        record, _ = run_survey_job(store, plan)
        assert record['state'] == 'complete'
        assert record['steps'][0]['details']['observations'] == 240
        report['recipes']['traverse_pchip'] = 'ok'
        micro.close()
        previous = [grid]
        editor = SurveyStepDialog(owner, 'filter', previous)
        assert editor.parameters['product'].count() == 8 + report['catalog']
        for name in ('butterworth_bandpass', 'decorrugation'):
            key = 'terraworkbench:'+name
            editor.parameters['product'].setCurrentIndex(editor.parameters['product'].findData(key))
            assert editor.filter_editors
            if name == 'decorrugation':
                editor.filter_editors['LINE_AZIMUTH'][0].setText('90')
            editor.confirm.setChecked(True)
            step = editor.step('f'+str(len(previous)))
            step['parameters']['grid_step'] = previous[-1]['id']
            previous.append(step)
        editor.close()
        # Save and reopen via the actual recipe dialog without a modal interaction.
        dialog = SurveyJobDialog(owner, db)
        dialog.steps = previous
        dialog.recipe_name.setText('Catalog round trip')
        dialog.save_recipe()
        assert dialog.recipes.count() == 1
        dialog.load_recipe()
        assert dialog.steps == previous
        record, _ = run_survey_job(store, dialog.plan)
        assert record['state'] == 'complete'
        report['recipes']['catalog'] = 'ok'
        old = dict(id='legacy', operation='filter', channels={'x':'x','y':'y'},
                   parameters=dict(crs='EPSG:32632',grid_step='grid',product='THDR',
                                   options={'inclination':60., 'declination':0.},unit='nT/m'))
        plan = create_survey_job(store, db, [grid, old])
        recipe = store.root/'recipes/survey_job_legacy.json'
        recipe.write_text(json.dumps(plan))
        dialog.refresh_recipes()
        dialog.recipes.setCurrentIndex(dialog.recipes.findData(str(recipe)))
        dialog.load_recipe()
        assert dialog.steps[1]['parameters']['product'] == 'THDR'
        record, _ = run_survey_job(store, dialog.plan)
        assert record['state'] == 'complete'
        report['recipes']['legacy'] = 'ok'
        # Fixed parameters and foreign provider IDs must never reach Processing.
        for key, params in [('gdal:slope', {}), ('terraworkbench:decorrugation', {'INPUT':1})]:
            try:
                run_catalog_grid(raw, x[0], y[:,0], 'EPSG:32632', key, params, session/'reject')
            except ValueError:
                pass
            else:
                raise AssertionError('Invalid catalog recipe accepted')
        dialog.close()
        owner.close()
        from qgis.core import Qgis
        for lang in ('en', 'es', 'pt'):
            set_language(lang)
            catalog = []
            for registered in sorted(provider.algorithms(), key=lambda a:a.id()):
                instance = registered.create()
                catalog.append(dict(id=registered.id(), name=instance.displayName(), group=instance.group(),
                                    parameters=[p.name() for p in instance.parameterDefinitions()]))
            inventory = dict(qgis_version=Qgis.QGIS_VERSION, locale=lang,
                             scope='Actual provider inventory, not numerical or field validation', algorithms=catalog)
            (session_root/('qgis_'+lang+'.json')).write_text(json.dumps(inventory, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
        (session_root/'qgis-result.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
        print(json.dumps(report, ensure_ascii=False), flush=True)
    print("PASS: qgis_magmap_smoke", flush=True)


if __name__ == '__main__':
    main()
