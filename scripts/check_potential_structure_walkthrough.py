"""Reproduce the Desktop worms and depth walkthroughs and capture Qt widgets."""
import argparse
import json
import os
from pathlib import Path
import time

import numpy as np
import rasterio
from rasterio.transform import from_origin
from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtWidgets import QApplication

from terraworkbench_core.source_depth import interpret_grid
from terraworkbench_desktop.engine.i18n import translator
from terraworkbench_desktop.workflows.potential_structure import PotentialStructureDialog


def write_json(path, values):
    with path.open('x', encoding='utf-8') as stream:
        json.dump(values, stream, indent=2, allow_nan=False)


def make_inputs(output):
    lines_path = output / 'walkthrough-lines.json'
    layout = [('A0', 0, 0), ('A100', 100, 2), ('B0', 0, 200),
              ('B100a', 100, 198), ('B100b', 100, 204)]
    write_json(lines_path, [dict(id=name, height=height,
        coordinates=[[500000 + offset, 9000000], [500000 + offset, 9000100]])
        for name, height, offset in layout])

    # The same analytic thin-sheet profile used in test_potential_structure.py.
    x = np.linspace(-500, 500, 101)
    field = np.tile(20000 * 125 / ((x - 35)**2 + 125**2) + 45000, (3, 1))
    grid_path = output / 'walkthrough-werner.tif'
    with rasterio.open(grid_path, 'w', driver='GTiff', width=101, height=3, count=1,
                       dtype='float64', crs='EPSG:32718',
                       transform=from_origin(499495, 9000025, 10, 10)) as grid:
        grid.write(field, 1)
    return lines_path, grid_path, x, field


def run(app, dialog, path, controls, capture):
    dialog.path.setText(str(path))
    dialog.options.setPlainText(json.dumps(controls))
    dialog.run_button.click()
    deadline = time.monotonic() + 30
    while dialog.task.busy and time.monotonic() < deadline:
        app.processEvents()
        time.sleep(.01)
    assert not dialog.task.busy and dialog.result is not None, dialog.log.toPlainText()
    dialog.path.setText(path.name)
    app.processEvents()
    assert dialog.grab().save(str(capture))
    return dialog.result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    output = parser.parse_args().output
    output.mkdir()
    lines_path, grid_path, x, field = make_inputs(output)
    app = QApplication([])
    font = Path(os.environ.get('WINDIR', '')) / 'Fonts' / 'segoeui.ttf'
    if font.is_file():
        assert QFontDatabase.addApplicationFont(str(font)) >= 0
        app.setFont(QFont('Segoe UI', 10))
    base = dict(crs='EPSG:32718', height_frame='relative_observation_plane', field_kind='MAG',
                distance_tolerance=10, sampling_step=2, minimum_overlap=.5, maximum_angle=30)
    depth_controls = dict(elevation=0, stride=10, horizontal_tolerance=1,
                          vertical_tolerance=1, minimum_runs=2,
                          robustness_runs=[dict(window_size=21), dict(window_size=31)])
    for locale in ('en', 'es', 'pt'):
        translator.set_language(locale)
        dialog = PotentialStructureDialog()
        dialog.resize(940, 620)
        dialog.show()
        linked = run(app, dialog, lines_path, dict(base, continuation_heights=[0, 100]),
                     output / f'walkthrough-links-{locale}.png')
        assert {(c['lower'], c['upper']) for c in linked['candidates'] if c['accepted']} == {('A0', 'A100')}
        assert sum(c['ambiguous'] for c in linked['candidates']) == 2
        dialog.export_review(output / f'links-{locale}.geojson')
        empty = run(app, dialog, lines_path, dict(base, continuation_heights=[0, 50, 100]),
                    output / f'walkthrough-empty-{locale}.png')
        assert empty['summary']['tested_pairs'] == 0
        assert not empty['candidates'] and all(r['persistence_levels'] == 1 for r in empty['lines'])
        dialog.export_review(output / f'empty-{locale}.geojson')

        dialog.mode.setCurrentIndex(dialog.mode.findData('werner'))
        result = run(app, dialog, grid_path, depth_controls,
                     output / f'walkthrough-depth-{locale}.png')
        group = result['groups'][0]
        assert group['stable'] and group['run_ids'] == [0, 1]
        assert len(result['groups']) == 3
        selected = [r for r in result['individuals'] if r['solution_id'] in group['members']]
        assert len(selected) == len(group['members'])
        np.testing.assert_allclose([r['solution']['depth'] for r in selected], 125, atol=1e-6)
        for run_id, window in enumerate((21, 31)):
            single = interpret_grid('werner', x + 500000, np.arange(3.) * 10 + 9000000,
                                    0, field, window_size=window, stride=10)
            assert [r['solution'] for r in result['individuals'] if r['run_id'] == run_id] == single['solutions']
        dialog.export_review(output / f'depth-{locale}.json')
        write_json(output / f'group-0-{locale}.json', dict(group=group, originals=selected))
        dialog.close()
    print(f'PASS Qt {app.platformName()}: links, empty level, and depth originals in EN/ES/PT')


if __name__ == '__main__':
    main()
