"""Offscreen BAS menu verification; run only in an isolated QGIS process."""
import importlib.util
import json
import os
from pathlib import Path
import sys
import time
from unittest.mock import patch

from qgis_smoke_fixtures import bas_workspace


def main():
    root = Path(__file__).resolve().parents[1]
    session = Path(os.environ['TW_DB_SESSION'])
    run_id = time.strftime('%H%M%S')
    evidence = session / ('qgis-evidence-' + run_id)
    evidence.mkdir(exist_ok=True)
    profile = session / 'qgis-profile'
    os.environ['QGIS_CUSTOM_CONFIG_PATH'] = str(profile)
    os.environ['QT_QPA_PLATFORM'] = 'offscreen'
    spec = importlib.util.spec_from_file_location('TerraWorkbench', root / '__init__.py', submodule_search_locations=[str(root)])
    package = importlib.util.module_from_spec(spec)
    sys.modules['TerraWorkbench'] = package
    spec.loader.exec_module(package)
    from qgis.core import QgsApplication, Qgis
    from qgis.PyQt.QtCore import QSettings, QCoreApplication, QThreadPool
    from qgis.PyQt.QtGui import QFont, QFontDatabase
    from TerraWorkbench.ui.survey_workspace_dialog import SurveyWorkspaceDialog
    from TerraWorkbench.ui.database_tools_dialog import DatabaseToolDialog, LineStatisticsDialog
    from TerraWorkbench.ui.i18n import set_language
    from TerraWorkbench.terraworkbench_core.line_operations import split_lines
    import numpy as np
    import pyarrow as pa

    QSettings.setDefaultFormat(QSettings.Format.IniFormat)
    QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope, str(profile / 'settings'))
    QCoreApplication.setOrganizationName('TWDatabaseAudit')
    QCoreApplication.setApplicationName('Isolated')
    QgsApplication.setPrefixPath(os.environ['QGIS_PREFIX_PATH'], True)
    app = QgsApplication([], False, str(profile))
    app.initQgis()
    QFontDatabase.addApplicationFont(str(Path(os.environ['WINDIR']) / 'Fonts/arial.ttf'))
    app.setFont(QFont('Arial', 10))
    assert Qgis.QGIS_VERSION.startswith('3.44.12')
    assert os.path.normcase(os.path.realpath(QgsApplication.qgisSettingsDirPath())).startswith(os.path.normcase(os.path.realpath(profile)))
    from TerraWorkbench.ui import database_tools_dialog
    assert Path(database_tools_dialog.__file__).resolve().is_relative_to(root)
    workspace = session / ('BAS-workspace-' + run_id)
    store, database, source_line, _, expected_rows = bas_workspace(
        workspace, os.environ.get('TW_BAS_WORKSPACE'),
    )
    assert next(d['rows'] for d in store.databases() if d['id'] == database) == expected_rows
    checks = []
    errors = []
    d = SurveyWorkspaceDialog()
    d.fail = errors.append
    d.set_project(store.root)

    def pump():
        deadline = time.monotonic() + 90
        while time.monotonic() < deadline:
            app.processEvents()
            if d.worker is None and not QThreadPool.globalInstance().activeThreadCount():
                app.processEvents()
                return
            time.sleep(.01)
        raise AssertionError('Worker timeout')

    def check(value, label):
        assert value, label
        checks.append(label)
        print('PASS ' + label, flush=True)

    def table(names):
        return pa.Table.from_batches(list(store.batches(database, names)))

    def capture(widget, name):
        widget.show()
        app.processEvents()
        assert widget.grab().save(str(evidence / (name + '.png')))
        widget.hide()

    pump()
    d.select_database(store.root, database)
    pump()
    d.show()
    pump()
    original = {c['name']: c['version_id'] for c in store.channels(database)}
    source = table(['MagR', source_line, 'x', 'y'])
    values = source['MagR'].to_numpy()
    lines = source[source_line].to_pylist()
    for language in ('en', 'es', 'pt'):
        set_language(language)
        d.retranslate()
        for operation in ('calculator', 'split', 'join', 'statistics'):
            dialog = DatabaseToolDialog(store, database, operation, 'MagR', source_line, d)
            if operation == 'calculator':
                dialog.expression.setText("where(isnull(c('MagR')), null, c('MagR') - 50000)")
            if operation == 'join':
                pump()
                check(dialog.selected.isEnabled(), 'line discovery ' + language)
                for index in range(min(2, dialog.selected.count())):
                    dialog.selected.item(index).setSelected(True)
            capture(dialog, operation + '-' + language)
            dialog.reject()
            dialog.deleteLater()
    set_language('es')
    d.retranslate()
    d._sheet_channel = 'MagR'
    for operation in ('calculator', 'split', 'join', 'statistics'):
        def accept(dialog):
            if operation == 'calculator':
                dialog.output.setText('MagR_conditional17B')
                dialog.expression.setText("where(isnull(c('MagR')), null, c('MagR') - 50000)")
                dialog.unit.setText('nT')
            elif operation == 'split':
                dialog.line.setCurrentIndex(dialog.line.findData(source_line))
                dialog.x.setCurrentIndex(dialog.x.findData('x'))
                dialog.y.setCurrentIndex(dialog.y.findData('y'))
                dialog.distance.setValue(10000)
                dialog.output.setText('BAS_split17B')
            elif operation == 'join':
                dialog.line.setCurrentIndex(dialog.line.findData('BAS_split17B'))
                pump()
                for index in range(2):
                    dialog.selected.item(index).setSelected(True)
                dialog.target.setText('BAS_joined')
                dialog.output.setText('BAS_joined17B')
            else:
                dialog.line.setCurrentIndex(dialog.line.findData(source_line))
                dialog.channel.setCurrentIndex(dialog.channel.findData('MagR'))
            dialog.accept()
            assert dialog.request is not None
            return dialog.result()
        menu = d.workspace_menus['channel' if operation == 'calculator' else 'line']
        if operation == 'calculator':
            action = d._channel_actions['calculate']
        else:
            action = next(a for a in menu.actions() if a.objectName() == 'surveyAction_db_' + operation)
        check(action in menu.actions(), operation + ' real menu action')
        with patch.object(DatabaseToolDialog, 'exec', accept):
            action.trigger()
        check(d.worker is not None, operation + ' background worker')
        pump()
        check(not errors, operation + ' completed ' + '; '.join(errors))
        if operation == 'calculator':
            np.testing.assert_allclose(table(['MagR_conditional17B'])['MagR_conditional17B'].to_numpy(), values-50000, equal_nan=True)
        elif operation == 'split':
            result = table(['BAS_split17B'])['BAS_split17B'].to_numpy()
            expected = split_lines(lines, source['x'].to_numpy(), source['y'].to_numpy(), distance=10000)
            np.testing.assert_allclose(result, expected, equal_nan=True)
            check(len(np.unique(result[np.isfinite(result)])) > 2, 'BAS split created multiple real segments')
        elif operation == 'join':
            split = table(['BAS_split17B'])['BAS_split17B'].to_pylist()
            labels = sorted({str(v) for v in split if v is not None}, key=float)[:2]
            expected = ['BAS_joined' if str(v) in labels else str(v) if v is not None else None for v in split]
            check(table(['BAS_joined17B'])['BAS_joined17B'].to_pylist() == expected, 'BAS joined exactly selected IDs in source order')
        else:
            reports = [w for w in app.topLevelWidgets() if isinstance(w, LineStatisticsDialog) and w.isVisible()]
            check(len(reports) == 1, 'line report shown')
            report = reports[0]
            check(report.table.rowCount() == len({v for v in lines if v is not None and np.isfinite(v)}), 'report contains all BAS line IDs')
            first_id = float(report.table.item(0, 0).text())
            selected = values[np.asarray(lines, dtype=float) == first_id]
            valid = selected[np.isfinite(selected)]
            check(float(report.table.item(0, 6).text()) == float(f'{np.mean(valid):.3f}'), 'line mean independently matches numpy')
            check(float(report.table.item(0, 7).text()) == float(f'{np.std(valid):.3f}'), 'line population SD independently matches numpy')
            capture(report, 'statistics-result-es')
            report.close()
        check(True, operation + ' numerical result verified')
    check({c['name']: c['version_id'] for c in store.channels(database) if c['name'] in original} == original, 'all original versions unchanged')
    d.close()
    d.dispose()
    pump()
    check(not any(w.isVisible() and w.isModal() for w in app.topLevelWidgets()), 'no modal dialogs remain')
    (evidence / 'checks.json').write_text(json.dumps(dict(checks=checks, count=len(checks), qgis=Qgis.QGIS_VERSION, checkout=str(root), rows=len(source)), indent=2), encoding='utf8')
    app.exitQgis()


if __name__ == '__main__':
    main()
