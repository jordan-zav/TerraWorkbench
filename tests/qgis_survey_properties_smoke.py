"""Isolated QGIS Desktop entry; BAS import, menus, safe exports and captures.

Launch with --code after setting TW_CHECKOUT and TW_PROPERTIES_SESSION.
Only this process's Qt widgets are used; no desktop input is synthesized.
"""

import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import time
import traceback
from datetime import datetime
from unittest.mock import patch

from qgis.core import QgsApplication, QgsProject
from qgis.PyQt.QtCore import QTimer, QThreadPool
from qgis.utils import iface
from qgis_smoke_fixtures import bas_properties_csv, wait_in_boundary_worker

SESSION = Path(os.environ['TW_PROPERTIES_SESSION'])


def main():
    import site
    for path in os.environ.get('TERRAWORKBENCH_TEST_DEPENDENCY_PATH', '').split(os.pathsep):
        if path:
            site.addsitedir(path)
    root = Path(os.environ['TW_CHECKOUT'])
    sys.path.insert(0, str(root))
    spec = importlib.util.spec_from_file_location('TerraWorkbench', root / '__init__.py', submodule_search_locations=[str(root)])
    package = importlib.util.module_from_spec(spec)
    sys.modules['TerraWorkbench'] = package
    spec.loader.exec_module(package)
    assert Path(package.__file__).resolve() == root / '__init__.py'

    import numpy as np
    import pandas as pd
    from qgis.core import Qgis, QgsCoordinateReferenceSystem, QgsFeature, QgsGeometry, QgsPointXY, QgsVectorLayer
    from qgis.PyQt.QtWidgets import QDialog, QFileDialog, QDockWidget, QMenu, QApplication, QMessageBox, QLabel, QInputDialog, QPushButton
    from qgis.PyQt.QtGui import QPixmap, QPainter, QColor
    from TerraWorkbench.ui.survey_workspace_dialog import SurveyWorkspaceDialog
    from TerraWorkbench.ui.survey_properties_dialog import SurveyPropertiesDialog, local_import_text
    from TerraWorkbench.ui.text_import_dialog import TextImportDialog
    from TerraWorkbench.ui.i18n import set_language
    from TerraWorkbench.terraworkbench_core.survey_properties import survey_properties
    from TerraWorkbench.qgis_plugin.plugin import TerraWorkbenchPlugin
    from TerraWorkbench.scripts.capture_workflow_stages import export_registry

    assert Qgis.QGIS_VERSION.startswith('3.44.12')
    assert Path(QgsApplication.qgisSettingsDirPath()).resolve().is_relative_to(SESSION)
    checks = []

    from TerraWorkbench.terraworkbench_core import survey_properties as properties
    from TerraWorkbench.terraworkbench_core.survey_map import BoundaryPlan
    from importlib import import_module

    worker_root = SESSION / 'boundary-cancel'
    worker_root.mkdir()
    worker_started = worker_root / 'boundary.started'
    before = time.monotonic()
    with patch.object(import_module('terraworkbench_core.survey_properties'),
                      '_boundary_process_entry', wait_in_boundary_worker):
        try:
            properties._interruptible_boundary(
                worker_root, BoundaryPlan(None, (), 0, 0, 0, 1, 5), 1, [], worker_started.exists,
            )
        except InterruptedError:
            assert time.monotonic() - before < 15
        else:
            raise AssertionError('Expected to cancel the active boundary worker')
    child = json.loads(worker_started.read_text(encoding='utf8'))
    assert Path(child['executable']).resolve() == properties._boundary_python().resolve(), child
    assert Path(child['executable']).resolve() != Path(sys.executable).resolve(), child
    assert not child['console'], child
    assert not (worker_root / 'boundary.wkb').exists()
    checks.append(f"Active boundary worker cancelled in QGIS Desktop: {child['executable']}")

    def watchdog():
        widgets = [{'class': type(w).__name__, 'title': w.windowTitle(),
                    'text': w.text() if isinstance(w, QMessageBox) else ''}
                   for w in QApplication.topLevelWidgets() if w.isVisible()]
        (SESSION / 'qt-state.json').write_text(json.dumps(widgets, ensure_ascii=False), encoding='utf8')
        for widget in QApplication.topLevelWidgets():
            if isinstance(widget, QMessageBox) and widget.isVisible():
                (SESSION / 'qt-messages.log').open('a', encoding='utf8').write(widget.text()+'\n')
                widget.accept()

    timer = QTimer(iface.mainWindow())
    timer.timeout.connect(watchdog)
    timer.start(1000)

    def check(value, label):
        assert value, label
        checks.append(label)
        print('PASS ' + label, flush=True)
        (SESSION / 'qgis-progress.json').write_text(json.dumps(checks, ensure_ascii=False), encoding='utf8')

    def pump(until=lambda: True, timeout=120):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            QgsApplication.processEvents()
            if until():
                return
            time.sleep(.01)
        raise AssertionError('Qt worker timeout')

    real_source = os.environ.get('TW_BAS_SOURCE')
    source = Path(real_source) if real_source else bas_properties_csv(SESSION / 'BAS.csv')
    source_hash = hashlib.sha256(source.read_bytes()).hexdigest()
    dataset = 'public BAS survey' if real_source else 'generated BAS-format survey'
    frame = pd.read_csv(source)
    main_window = iface.mainWindow()
    main_window.resize(1200, 1050)
    main_window.setWindowTitle('TerraWorkbench — QGIS')
    for dock in main_window.findChildren(QDockWidget):
        dock.hide()
    iface.messageBar().clearWidgets()
    workspace = SurveyWorkspaceDialog(main_window, iface=iface)
    workspace.set_project(SESSION / ('workspace-' + str(os.getpid())), create=True)

    def accept_import(wizard):
        columns = wizard.configuration().columns
        for column in columns:
            column.role = {'x': 'x', 'y': 'y', 'line': 'line', 't': 'time', 'line_type': 'line_type',
                           'Date': 'date', 'FlightID': 'flight', 'Height_WGS1984': 'height_ellipsoidal',
                           'Lat': 'latitude', 'Lon': 'longitude',
                           'MagR': 'magnetic', 'RefField': 'igrf', 'Bcorr': 'diurnal'}.get(column.name, '')
            column.unit = 's' if column.name == 't' else 'm' if column.name in ('x', 'y') else 'nT' if column.name.startswith('Mag') else ''
        wizard.set_columns(columns)
        wizard.crs.setCrs(QgsCoordinateReferenceSystem('EPSG:3031'))
        wizard.create_map.setChecked(False)
        wizard.refresh_preview()
        wizard.accept()
        return wizard.result()

    with patch.object(QFileDialog, 'getOpenFileNames', return_value=([str(source)], '')), patch.object(TextImportDialog, 'exec', accept_import):
        workspace.import_files()
    pump(lambda: workspace.worker is None)
    store = workspace.store
    check(len(store.databases()) == 1, 'BAS imported through workspace import action')
    database = store.databases()[0]['id']
    check(workspace.import_properties_button.isVisibleTo(workspace), 'nonmodal View properties offered after import')
    check(not any(isinstance(w, SurveyPropertiesDialog) for w in main_window.findChildren(QDialog)), 'import did not open a blocking properties dialog')
    workspace.select_database(store.root, database)
    pump()
    before = {c['name']: c['version_id'] for c in store.channels(database)}

    # Native BAS tracks in the complete QGIS host, with neutral public labels.
    tracks = QgsVectorLayer('LineString?crs=EPSG:3031', 'BAS flight and control lines', 'memory')
    features = []
    for _, group in frame.groupby('line', sort=False):
        if len(group) > 1:
            feature = QgsFeature()
            feature.setGeometry(QgsGeometry.fromPolylineXY([QgsPointXY(float(x), float(y)) for x, y in zip(group.x, group.y)]))
            features.append(feature)
    tracks.dataProvider().addFeatures(features)
    QgsProject.instance().addMapLayer(tracks)
    canvas = iface.mapCanvas()
    canvas.setDestinationCrs(tracks.crs())
    canvas.setLayers([tracks])
    canvas.setExtent(tracks.extent())
    canvas.refresh()
    workspace.hide()
    plugin = TerraWorkbenchPlugin(iface)
    # Dependency setup is tested separately; this host supplies fixed SDKs.
    with patch('TerraWorkbench.qgis_plugin.plugin.show_dependency_dialog'):
        plugin.initGui()
    plugin.filter_stack_dock.hide()
    export_registry(plugin, SESSION / 'tool_registry.json')
    main_window.setWindowTitle('TerraWorkbench — QGIS')
    records = []
    images = SESSION / 'images'
    images.mkdir()
    for locale in ('en', 'es', 'pt'):
        set_language(locale)
        workspace.retranslate()
        plugin.retranslate()
        notice = iface.messageBar().currentItem()
        expected_notice = {'en': 'View properties', 'es': 'Ver propiedades', 'pt': 'Ver propriedades'}[locale]
        check(notice.findChild(__import__('qgis.PyQt.QtWidgets', fromlist=['QPushButton']).QPushButton,
                               'noticeViewPropertiesButton').text() == expected_notice,
              locale + ': post-import notice translated')
        action = workspace.findChild(__import__('qgis.PyQt.QtWidgets', fromlist=['QAction']).QAction, 'surveyAction_survey_properties')
        check(action is not None, locale + ': database menu action exists')
        started = time.monotonic()
        action.trigger()
        pump(lambda: workspace.worker is None and getattr(workspace, '_properties_dialog', None) is not None)
        dialog = workspace._properties_dialog
        summary = dialog.summary
        expected_roles = {'x': 'x', 'y': 'y', 'line': 'line', 't': 'time', 'line_type': 'line_type',
                          'Date': 'date', 'FlightID': 'flight', 'Height_WGS1984': 'height_ellipsoidal',
                          'Lat': 'latitude', 'Lon': 'longitude',
                          'MagR': 'magnetic', 'RefField': 'igrf', 'Bcorr': 'diurnal'}
        roles = {c['name']: c['role'] for c in summary['channels']}
        check(all(roles[name] == role for name, role in expected_roles.items()), locale + ': declared BAS roles preserved')
        check(all(dialog.table.item(i, 1).text() for i, c in enumerate(summary['channels']) if c['name'] in expected_roles),
              locale + ': Role column renders assigned values')
        check(roles['sigma'] == '', locale + ': unassigned channels stay blank')
        expected_geographic = {'en': ('Latitude', 'Longitude'), 'es': ('Latitud', 'Longitud'),
                               'pt': ('Latitude', 'Longitude')}[locale]
        for name, label in zip(('Lat', 'Lon'), expected_geographic):
            row = next(i for i, c in enumerate(summary['channels']) if c['name'] == name)
            check(dialog.table.item(row, 1).text() == label, locale + ': geographic role ' + name)
        pattern = '%Y-%m-%d %H:%M' if locale == 'en' else '%d/%m/%Y %H:%M'
        expected_local = datetime.fromisoformat(summary['general']['imported']).astimezone().strftime(pattern)
        check(dialog.findChild(QLabel, 'property_imported').text() == expected_local, locale + ': import date is local')
        check(summary['general']['imported'].endswith('+00:00'), locale + ': JSON date remains UTC')
        check(local_import_text('2026-11-23T03:15:56+00:00') == datetime.fromisoformat(
            '2026-11-23T03:15:56+00:00').astimezone().strftime(pattern), locale + ': UTC conversion crosses date boundary')
        check(summary['content']['samples'] == len(frame), locale + ': sample count matches imported BAS rows')
        expected_counts = frame[['line', 'line_type']].drop_duplicates().line_type.value_counts()
        check(summary['content']['traverse'] == int(expected_counts['traverse']), locale + ': flight count matches BAS')
        check(summary['content']['tie'] == int(expected_counts['tie']), locale + ': control count matches BAS')
        check(summary['general']['crs'] == 'EPSG:3031', locale + ': survey CRS')
        check(np.isclose(summary['extent']['xmin'], frame.x.min()), locale + ': extent in survey CRS')
        check(summary['content']['total_km'] is None and summary['extent']['boundary_km2'] is None,
              locale + ': inventory does not calculate geometry')
        captions = {
            'en': ('Calculate flight metrics', 'Estimate area', 'Calculate detailed area'),
            'es': ('Calcular métricas de vuelo', 'Estimar área', 'Calcular área detallada'),
            'pt': ('Calcular métricas de voo', 'Estimar área', 'Calcular área detalhada'),
        }[locale]
        for stage, caption in zip(('metrics', 'estimate', 'detailed'), captions):
            button = dialog.findChild(QPushButton, 'survey_properties_' + stage)
            check(button.text() == caption, locale + ': ' + stage + ' translated')
            answer = QMessageBox.StandardButton.Yes
            with patch.object(QMessageBox, 'question', return_value=answer) as question:
                button.click()
                if stage == 'detailed':
                    check('9 min 26 s' in question.call_args.args[2], locale + ': detailed time warning')
            pump(lambda: workspace.worker is None)
            check(workspace._properties_dialog is dialog, locale + ': ' + stage + ' updates in place')
            if stage != 'detailed':
                check(dialog.summary['extent']['boundary_km2'] is None, locale + ': detailed area remains pending')
        summary = dialog.summary
        check(summary['content']['total_km'] > 0 and summary['extent']['boundary_km2'] > 0,
              locale + ': metric geometry and detailed area')
        check(summary['estimated_area']['area_km2'] > 0, locale + ': estimate survives detailed area')

        check(summary['general']['source'] == source.name, locale + ': filename only')
        check(summary['content']['sample_time_s'] is not None, locale + ': seconds clock interval')
        check(all(c['nulls'] == int(frame[c['name']].isna().sum()) for c in summary['channels']), locale + ': null inventory matches BAS')
        dialog.copy()
        clipboard = __import__('qgis.PyQt.QtWidgets', fromlist=['QApplication']).QApplication.clipboard().text()
        check(json.loads(clipboard) == summary and str(source.parent) not in clipboard, locale + ': clipboard safe JSON')
        for extension in ('json', 'csv'):
            destination = SESSION / ('BAS-properties-' + locale + '.' + extension)
            with patch.object(QFileDialog, 'getSaveFileName', return_value=(str(destination), '')):
                dialog.export(extension)
            check(destination.exists(), locale + ': export ' + extension)
        (SESSION / ('summary-' + locale + '.json')).write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf8')
        dialog.resize(1170, 1050)
        dialog.show()
        pump()
        deadline = time.monotonic() + .6
        while time.monotonic() < deadline:
            QgsApplication.processEvents()
            time.sleep(.01)
        host, panel = main_window.grab(), dialog.grab()
        pixmap = QPixmap(host.width()+panel.width()+12, max(host.height(), panel.height()))
        pixmap.fill(QColor('#f0f0f0'))
        painter = QPainter(pixmap)
        painter.drawPixmap(0, 0, host)
        painter.drawPixmap(host.width()+12, 0, panel)
        painter.end()
        name = 'survey-properties-' + locale + '.png'
        destination = images / name
        assert pixmap.save(str(destination))
        records.append(dict(asset=name, locale=locale, generator='tests/qgis_survey_properties_smoke.py',
            method='Isolated QGIS Desktop Qt; complete main window and real survey properties dialog side by side',
            qgis=Qgis.QGIS_VERSION, sha256=hashlib.sha256(destination.read_bytes()).hexdigest(),
            size=[pixmap.width(), pixmap.height()], bytes=destination.stat().st_size,
            privacy=f'Filename only; isolated profile; Browser dock hidden; {dataset}',
            opening_seconds=time.monotonic()-started))
        dialog.close()
        pump()
        workspace._properties_dialog = None
    # Exercise both secondary entry points through their Qt callbacks.
    workspace.properties_button.click()
    pump(lambda: workspace.worker is None)
    check(workspace._properties_dialog.isVisible(), 'visible channel-sheet properties button')
    workspace._properties_dialog.close()
    pump()
    workspace._properties_dialog = None
    def choose_context(menu, *_args):
        menu.actions()[0].trigger()
    with patch.object(QMenu, 'exec', choose_context):
        workspace._database_menu(workspace.databases_list.visualItemRect(workspace.databases_list.item(0)).center())
    pump(lambda: workspace.worker is None)
    check(workspace._properties_dialog.isVisible(), 'database context menu opens properties')
    workspace._properties_dialog.close()
    pump()
    workspace._properties_dialog = None
    workspace.import_properties_button.click()
    pump(lambda: workspace.worker is None)
    check(workspace._properties_dialog.isVisible(), 'post-import View properties opens inventory')
    workspace._properties_dialog.close()
    check(before == {c['name']: c['version_id'] for c in store.channels(database)}, 'all original BAS versions preserved')
    check(survey_properties(store, database)['content']['samples'] == len(frame), 'cached snapshot stable')
    # The line selected through the sheet is stored separately from import roles.
    with patch.object(QInputDialog, 'getItem', return_value=('FlightID', True)):
        workspace._choose_line_channel()
    pump(lambda: workspace.worker is None)
    workspace.survey_properties(database=database)
    pump(lambda: workspace.worker is None)
    selected_roles = {c['name']: c['role'] for c in workspace._properties_dialog.summary['channels']}
    check(selected_roles['FlightID'] == 'line' and selected_roles['line'] == '', 'sheet line choice overrides imported line role')
    workspace._properties_dialog.close()
    pump()
    # Raw/automated import: geometry is the authority, with no invented roles.
    raw = store.import_file(source, name='BAS without declared roles')
    store.configure_geometry(raw, 'x', 'y', 'EPSG:3031', line='line')
    summary_raw = survey_properties(store, raw)
    raw_roles = {c['name']: c['role'] for c in summary_raw['channels']}
    check(raw_roles['x'] == 'x' and raw_roles['y'] == 'y' and raw_roles['line'] == 'line',
          'BAS without declared roles uses assigned geometry')
    check(raw_roles['MagR'] == raw_roles['Bcorr'] == '', 'no magnetic roles invented for raw import')
    check(raw_roles['Lat'] == raw_roles['Lon'] == '', 'no geographic roles invented from raw column names')
    (SESSION / 'summary-undeclared.json').write_text(json.dumps(summary_raw, ensure_ascii=False, indent=2), encoding='utf8')
    manifest_path = images / 'provenance.json'
    manifest_path.write_text(json.dumps(records, ensure_ascii=False, indent=2)+'\n', encoding='utf8')
    plugin.unload()
    workspace.dispose()
    pump(lambda: QThreadPool.globalInstance().activeThreadCount() == 0)
    check(hashlib.sha256(source.read_bytes()).hexdigest() == source_hash, 'BAS source SHA-256 unchanged')
    return dict(success=True, checks=checks, count=len(checks), rows=len(frame), captures=records,
                input_sha256=source_hash, qgis=Qgis.QGIS_VERSION)


def guarded():
    try:
        result = main()
    except BaseException:
        result = dict(success=False, error=traceback.format_exc())
    (SESSION / 'qgis-checks.json').write_text(json.dumps(result, ensure_ascii=False, indent=2)+'\n', encoding='utf8')
    QgsProject.instance().clear()
    QgsProject.instance().setDirty(False)
    QTimer.singleShot(200, iface.mainWindow().close)


QTimer.singleShot(2500, guarded)
