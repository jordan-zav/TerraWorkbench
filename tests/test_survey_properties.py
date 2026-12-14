"""Inventory values against independently specified straight flight lines."""

import json

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from terraworkbench_core import __version__
from terraworkbench_core.survey_properties import survey_properties, channels_csv
from terraworkbench_core.survey_store import SurveyStore


def make_survey(tmp_path, geographic=False, time=True):
    source = tmp_path / 'survey.parquet'
    x = [0., 10., 20.] * 3
    y = [0.]*3 + [100.]*3 + [200.]*3
    if geographic:
        x = [-75 + v/111000 for v in x]
        y = [-12 + v/111000 for v in y]
    data = dict(x=x, y=y, line=['L1']*3 + ['L2']*3 + ['T1']*3,
                magnetic=[1., None, float('nan')]*3)
    if time:
        data['time'] = [0., 2., 4., 100., 102., 104., 200., 202., 204.]
    pq.write_table(pa.table(data), source)
    store = SurveyStore(tmp_path / 'workspace', create=True)
    db = store.import_file(source)
    store.configure_geometry(db, 'x', 'y', 'EPSG:4326' if geographic else 'EPSG:32718', line='line')
    store.set_line_type(db, 'L1', 'traverse')
    store.set_line_type(db, 'L2', 'traverse')
    store.set_line_type(db, 'T1', 'tie')
    if time:
        store.rename_channel(db, 'time', 'time', 's')
    return store, db


def test_inventory_counts_nulls_metrics_and_safe_exports(tmp_path):
    store, db = make_survey(tmp_path)
    result = survey_properties(store, db)
    content = result['content']
    assert content['samples'] == 9
    assert (content['traverse'], content['tie']) == (2, 1)
    assert content['total_km'] == pytest.approx(.06)
    assert content['sample_distance_m'] == pytest.approx(10)
    assert content['sample_time_s'] == pytest.approx(2)
    assert content['traverse_spacing_m'] == pytest.approx(100)
    assert content['heading_deg'] == pytest.approx(90)
    assert result['extent']['boundary_km2'] > 0
    assert result['extent']['ymax'] == 200
    assert result['general']['source'] == 'survey.parquet'
    assert result['general']['version'] == __version__
    assert next(c for c in result['channels'] if c['name'] == 'magnetic')['nulls'] == 6
    assert str(tmp_path) not in json.dumps(result)
    assert 'magnetic' in channels_csv(result)


@pytest.mark.parametrize('threshold', (0, 500_000))
def test_inventory_flight_metrics_and_area_are_independent(tmp_path, monkeypatch, threshold):
    from terraworkbench_core import survey_properties as properties
    from terraworkbench_core import survey_map

    store, db = make_survey(tmp_path)
    baseline = survey_properties(store, db)
    monkeypatch.setattr(properties, '_DETAIL_THRESHOLD', threshold)

    def forbidden(*args):
        pytest.fail('Inventory and flight metrics must not calculate a contour')

    with monkeypatch.context() as patch:
        patch.setattr(properties, '_shapely_boundary', forbidden)
        patch.setattr(survey_map, '_shapely_boundary', forbidden)
        inventory = survey_properties(store, db, stage='inventory')
        metrics = survey_properties(store, db, stage='metrics')
    estimate = properties.estimate_survey_area(store, db)

    assert inventory['content']['samples'] == baseline['content']['samples']
    assert inventory['content']['total_km'] is None
    assert inventory['extent']['boundary_km2'] is None
    assert inventory['channels'] == baseline['channels']
    assert metrics['content'] == baseline['content']
    assert metrics['extent']['boundary_km2'] is None
    assert estimate['area_km2'] > 0
    assert estimate['method'] == 'sampled_flight_strips'
    assert len(estimate['snapshot_sha256']) == 64
    detailed = survey_properties(store, db, stage='detailed', canceled=lambda: False)
    assert detailed['content'] == baseline['content']
    assert detailed['extent']['boundary_km2'] == baseline['extent']['boundary_km2']
    assert survey_properties(store, db, stage='inventory')['extent']['boundary_km2'] is None


def test_geographic_extent_and_metric_distance(tmp_path):
    store, db = make_survey(tmp_path, geographic=True)
    result = survey_properties(store, db)
    assert result['extent']['xmin'] == -75
    assert .058 < result['content']['total_km'] < .061
    assert result['extent']['boundary_km2'] > 0


def test_no_time_and_cache_invalidates_and_copies(tmp_path):
    store, db = make_survey(tmp_path, time=False)
    first = survey_properties(store, db)
    assert first['content']['sample_time_s'] is None
    first['general']['name'] = 'mutated'
    assert survey_properties(store, db)['general']['name'] == 'survey'
    store.rename_database(db, 'renamed')
    assert survey_properties(store, db)['general']['name'] == 'renamed'
    store.set_line_type(db, 'T1', 'traverse')
    assert survey_properties(store, db)['content']['tie'] == 0


def test_missing_geometry_still_lists_channels(tmp_path):
    store, db = make_survey(tmp_path)
    with store._connection() as conn:
        conn.execute('UPDATE databases SET metadata=? WHERE id=?', ('{}', db))
    result = survey_properties(store, db)
    assert result['content']['total_km'] is None
    assert len(result['channels']) == 5


def test_cancellation(tmp_path):
    store, db = make_survey(tmp_path)
    with pytest.raises(InterruptedError):
        survey_properties(store, db, canceled=lambda: True)


def _wait_in_boundary_worker(paths, request_path, error_log_path):
    import time
    from pathlib import Path

    Path(request_path).with_suffix('.started').touch()
    time.sleep(30)


def test_cancel_terminates_the_active_boundary_worker(tmp_path, monkeypatch):
    import time
    from terraworkbench_core import survey_properties as properties
    from terraworkbench_core.survey_map import BoundaryPlan

    monkeypatch.setattr(properties, '_boundary_process_entry', _wait_in_boundary_worker)
    started = tmp_path / 'boundary.started'
    plan = BoundaryPlan(None, (), 0, 0, 0, 1, 5)
    before = time.monotonic()
    with pytest.raises(InterruptedError):
        properties._interruptible_boundary(tmp_path, plan, 1, [], started.exists)
    assert started.exists()
    assert time.monotonic() - before < 15
    assert not (tmp_path / 'boundary.wkb').exists()


@pytest.mark.parametrize('geographic', [False, True])
def test_large_inventory_defers_geometry_then_matches_full_map(tmp_path, monkeypatch, geographic):
    from terraworkbench_core import survey_properties as properties

    store, db = make_survey(tmp_path, geographic=geographic)
    expected = survey_properties(store, db)
    monkeypatch.setattr(properties, '_DETAIL_THRESHOLD', 0)
    properties._CACHE.clear()
    partial = survey_properties(store, db, complete=False)
    assert partial['geometry_mode'] == 'pending'
    assert partial['extent']['boundary_km2'] is None
    assert partial['content']['total_km'] is None
    progress = []
    with pytest.raises(InterruptedError):
        survey_properties(store, db, progress=progress.append,
                          canceled=lambda: bool(progress and progress[-1] >= 80))
    progress.clear()
    result = survey_properties(store, db, progress=progress.append)
    assert progress == sorted(progress) and (progress[0], progress[-1]) == (0, 100)
    assert result['extent'] == pytest.approx(expected['extent'])
    assert result['content'] == expected['content'] or result['content'] == pytest.approx(expected['content'])
    assert result['channels'] == expected['channels']
    properties._CACHE.clear()
    assert survey_properties(store, db, canceled=lambda: False) == result


def test_null_line_labels_and_duplicate_channels_preserve_old_comparisons(tmp_path):
    source = tmp_path / 'nulls.parquet'
    labels = ['L1', 'L1', None, None, 'L1', 'L2', 'L2', None, 'L2', 'L2']
    left = [None, 1., 2., None, 4., 5., None, 7., 8., 9.]
    right = [0., None, 2., 3., None, 5., 6., None, 8., 9.]
    clock = list(range(len(labels)))
    pq.write_table(pa.table(dict(line=labels, time=clock, left=left, right=right)), source)
    store = SurveyStore(tmp_path / 'store', create=True)
    database = store.import_file(source)
    store.rename_channel(database, 'time', 'time', 's')
    store.duplicate_channel(database, 'left', 'duplicate')
    ref = [b-a for a, b, first, second in zip(clock, clock[1:], labels, labels[1:])
           if first is not None and first == second]
    result = survey_properties(store, database)
    assert result['content']['sample_time_s'] == sum(ref) / len(ref)
    columns = {entry['name']: entry for entry in result['channels']}
    assert columns['left']['nulls'] == columns['duplicate']['nulls'] == 3
    assert columns['right']['nulls'] == 3
    assert columns['duplicate']['operation'] == 'duplicate'
    batch = next(store.batches(database, ['left', 'duplicate', 'right']))
    assert batch.column('left').equals(batch.column('duplicate'))
    assert not batch.column('left').equals(batch.column('right'))


def test_complete_geometry_joins_interleaved_lines_between_batches(tmp_path, monkeypatch):
    from terraworkbench_core import survey_properties as properties

    source = tmp_path / 'interleaved.parquet'
    pq.write_table(pa.table(dict(
        x=[20., 0., 0., 20., 10., 10., 30., 30.],
        y=[0., 100., 0., 100., 100., 0., 100., 0.],
        line=[' L1', 'L2', 'L1', ' L2', 'L2', 'L1 ', 'L2', 'L1'],
        fiducial=[2., 0., 0., 2., 1., 1., 3., 3.],
    )), source)
    store = SurveyStore(tmp_path / 'store', create=True)
    database = store.import_file(source)
    store.configure_geometry(database, 'x', 'y', 'EPSG:26909', line='line')
    expected = survey_properties(store, database)
    make_batches = store._batches
    monkeypatch.setattr(store, '_batches', lambda snapshot, batch_size=65536, canceled=None:
                        make_batches(snapshot, min(3, batch_size), canceled))
    monkeypatch.setattr(properties, '_DETAIL_THRESHOLD', 0)
    properties._CACHE.clear()
    assert survey_properties(store, database) == expected


def test_declared_roles_survive_text_import_and_utc_export(tmp_path):
    from terraworkbench_core.survey_text_import import inspect_text
    source = tmp_path / 'roles.csv'
    source.write_text('east,north,track,clock,day,alt,flight,field,reference,base,unknown,Lat,Lon\n'
                      '1,2,L1,0,2026-11-22,100,F1,50000,49000,2,7,-12,-75\n'
                      '2,3,L1,1,2026-11-22,101,F1,50001,49000,3,8,-12.001,-75.001\n')
    options, _, _ = inspect_text(source)
    expected = dict(zip(['east', 'north', 'track', 'clock', 'day', 'alt', 'flight',
                         'field', 'reference', 'base', 'unknown', 'Lat', 'Lon'],
                        ['x', 'y', 'line', 'time', 'date', 'height_ellipsoidal', 'flight',
                         'magnetic', 'igrf', 'diurnal', '', 'latitude', 'longitude']))
    for column in options.columns:
        column.role = expected[column.name]
        column.unit = 's' if column.role == 'time' else ''
    store = SurveyStore(tmp_path / 'workspace', create=True)
    database = store.import_file(source, text_options=options, metadata={'crs': 'EPSG:32718'})
    summary = survey_properties(store, database)
    assert {c['name']: c['role'] for c in summary['channels']} == expected
    assert summary['general']['imported'].endswith('+00:00')
    assert json.loads(json.dumps(summary))['general']['imported'] == summary['general']['imported']


def test_no_declared_roles_uses_active_geometry_and_line_override(tmp_path):
    store, database = make_survey(tmp_path)
    store.duplicate_channel(database, 'line', 'chosen_line')
    channels = {c['name']: c['id'] for c in store.channels(database)}
    default = survey_properties(store, database)
    assert {c['name']: c['role'] for c in default['channels']} == {
        'x': 'x', 'y': 'y', 'line': 'line', 'time': 'time', 'magnetic': '', 'chosen_line': ''}
    overridden = survey_properties(store, database, line_channel_id=channels['chosen_line'])
    roles = {c['name']: c['role'] for c in overridden['channels']}
    assert roles['chosen_line'] == 'line' and roles['line'] == ''
    assert overridden['content'] == default['content']
    assert survey_properties(store, database) == default
    store.configure_geometry(database, 'y', 'x', 'EPSG:32718', line='chosen_line')
    roles = {c['name']: c['role'] for c in survey_properties(store, database)['channels']}
    assert roles['x'] == 'y' and roles['y'] == 'x' and roles['chosen_line'] == 'line'


def test_automated_import_role_ids_and_geometry_precedence(tmp_path):
    store, database = make_survey(tmp_path)
    channels = {c['name']: c['id'] for c in store.channels(database)}
    with store._connection() as connection:
        row = connection.execute('SELECT metadata FROM databases WHERE id=?', (database,)).fetchone()
        metadata = json.loads(row[0])
        metadata['channel_roles'] = {'x': channels['y'], 'y': channels['x'],
                                     'magnetic': channels['magnetic']}
        connection.execute('UPDATE databases SET metadata=? WHERE id=?', (json.dumps(metadata), database))
    roles = {c['name']: c['role'] for c in survey_properties(store, database)['channels']}
    assert roles['x'] == 'x' and roles['y'] == 'y' and roles['magnetic'] == 'magnetic'


def test_geosoft_section_roles(tmp_path):
    from terraworkbench_core.survey_text_import import inspect_text
    source = tmp_path / 'survey.xyz'
    source.write_text('/ X Y Mag\nLine 100\n0 0 1\n10 0 2\nTie 200\n0 10 3\n10 10 4\n')
    options, _, _ = inspect_text(source)
    assert options.mode == 'geosoft'
    store = SurveyStore(tmp_path / 'workspace', create=True)
    database = store.import_file(source, text_options=options, metadata={'crs': 'EPSG:32718'})
    summary = survey_properties(store, database)
    roles = {c['name']: c['role'] for c in summary['channels']}
    assert roles['X'] == 'x' and roles['Y'] == 'y'
    assert roles['XYZ line'] == 'line' and roles['XYZ line type'] == 'line_type'
    assert roles['Mag'] == ''


def test_automated_geosoft_field_metadata_without_declared_roles(tmp_path):
    source = tmp_path / 'automated.parquet'
    pq.write_table(pa.table({'coord_a': [0., 10.], 'coord_b': [0., 0.],
                             'track_key': ['100', '100'], 'field': [50000., 50001.]}), source)
    store = SurveyStore(tmp_path / 'workspace', create=True)
    database = store.import_file(source, metadata={'x_field': 'coord_a', 'y_field': 'coord_b',
        'line_field': 'track_key', 'crs': 'EPSG:32718'})
    summary = survey_properties(store, database)
    assert {c['name']: c['role'] for c in summary['channels']} == {
        'coord_a': 'x', 'coord_b': 'y', 'track_key': 'line', 'field': ''}
    assert summary['content']['samples'] == 2 and summary['content']['total_km'] == pytest.approx(.01)


def test_derived_provenance_formats_and_cache_avoid_rescan(tmp_path, monkeypatch):
    from terraworkbench_core.database_operations import set_channel_format
    store, db = make_survey(tmp_path)
    survey_properties(store, db)
    store.derive(db, 'residual', "c('magnetic') - 1", unit='nT')
    set_channel_format(store, db, 'residual', unit='nT', mode='fixed', decimals=2)
    summary = survey_properties(store, db)
    derived = next(c for c in summary['channels'] if c['name'] == 'residual')
    assert derived['origin'] == 'derived' and derived['operation'] == 'formula'
    assert derived['units'] == 'nT' and derived['format'] == dict(mode='fixed', decimals=2)
    assert derived['nulls'] == 6

    def no_rescan(*args, **kwargs):
        raise AssertionError('Cached summary must not read survey batches')
    monkeypatch.setattr(store, '_batches', no_rescan)
    assert survey_properties(store, db) == summary
