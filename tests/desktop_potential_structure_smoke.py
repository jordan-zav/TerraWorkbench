"""Installed Desktop offscreen workflow with task completion and full export."""
import argparse
import json
import os
from pathlib import Path
import time

os.environ['QT_QPA_PLATFORM'] = 'offscreen'
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QFont, QFontDatabase
from terraworkbench_desktop.engine.i18n import translator
from terraworkbench_desktop.workflows.potential_structure import PotentialStructureDialog

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--output', type=Path, required=True)
parser.add_argument('--data', type=Path, required=True)
args = parser.parse_args()
args.output.mkdir(parents=True, exist_ok=False)
app = QApplication([])
font_id = QFontDatabase.addApplicationFont(str(Path(os.environ['WINDIR'])/'Fonts'/'arial.ttf'))
families = QFontDatabase.applicationFontFamilies(font_id)
assert families, 'Offscreen captures require an explicit usable font'
app.setFont(QFont(families[0], 10))
report = {}
for locale in ('en', 'es', 'pt'):
    translator.set_language(locale)
    dialog = PotentialStructureDialog()
    dialog.path.setText(str(args.data/'MAG-lines.json'))
    options = dict(crs='EPSG:32630', height_frame='relative_interpolated_map_approximation',
        field_kind='MAG', distance_tolerance=5000, sampling_step=1000,
        minimum_overlap=.5, maximum_angle=30)
    dialog.options.setPlainText(json.dumps(options))
    errors = []
    dialog.task.failed.connect(errors.append)
    dialog.run()
    deadline = time.monotonic()+60
    while dialog.task.busy and time.monotonic() < deadline:
        app.processEvents()
        time.sleep(.01)
    assert not dialog.task.busy and not errors, errors
    assert dialog.result is not None
    dialog.export_review(args.output/(locale+'-worms.geojson'))
    dialog.path.setText('MAG-lines.json')
    dialog.show()
    app.processEvents()
    assert dialog.grab().save(str(args.output/(locale+'-worms.png')))
    report[locale] = dict(title=dialog.windowTitle(), worms=dialog.result['summary'])
    dialog.mode.setCurrentIndex(dialog.mode.findData('werner'))
    dialog.path.setText(str(args.data/'MAG-grid.tif'))
    dialog.options.setPlainText(json.dumps(dict(elevation=0,
        robustness_runs=[dict(window_size=9), dict(window_size=15)], stride=8,
        horizontal_tolerance=10000, vertical_tolerance=10000, minimum_runs=2)))
    dialog.run()
    deadline = time.monotonic()+60
    while dialog.task.busy and time.monotonic() < deadline:
        app.processEvents()
        time.sleep(.01)
    assert not dialog.task.busy and not errors and dialog.result is not None, errors
    dialog.export_review(args.output/(locale+'-depth.json'))
    dialog.path.setText('MAG-grid.tif')
    assert 'runs' in json.loads((args.output/(locale+'-depth.json')).read_text())
    app.processEvents()
    assert dialog.grab().save(str(args.output/(locale+'-depth.png')))
    report[locale]['depth_accepted'] = len(dialog.result['solutions'])
    report[locale]['depth_groups'] = len(dialog.result['groups'])
    dialog.close()
(args.output/'desktop-results.json').write_text(json.dumps(report, indent=2, ensure_ascii=False))
print(json.dumps(dict(status='PASS', languages=list(report))))
