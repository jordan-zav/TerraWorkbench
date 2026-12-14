"""Whole-database contracts against independently calculated small surveys."""

import hashlib
import json

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from terraworkbench_core.database_operations import (
    execute_database_operation, format_value, line_kinematics, projected_factors,
    renumber, resample_table, reverse_order, set_channel_format,
)
from terraworkbench_core.survey_store import SurveyStore
from terraworkbench_core.survey_text_import import inspect_text, preview


@pytest.fixture
def survey(tmp_path):
    source = tmp_path / "source.parquet"
    pq.write_table(pa.table(dict(line=['A']*3+['B']*3, x=[0., 3., 6., 0., 3., 6.],
        y=[0.]*6, clock=[0., 1., 2., 10., 11., 12.], signal=[0., 30., 60., 100., 130., 160.],
        category=['a', 'b', 'c', 'd', 'e', 'f'], code=[1, 2, 3, 4, 5, 6])), source)
    store = SurveyStore(tmp_path / 'workspace', create=True)
    database = store.import_file(source)
    store.configure_geometry(database, 'x', 'y', 'EPSG:32718', line='line')
    store.rename_channel(database, 'clock', 'clock', 's')
    store.set_line_type(database, 'A', 'traverse')
    store.set_line_type(database, 'B', 'tie')
    return store, database, source


def read(store, database):
    return pa.Table.from_batches(list(store._batches(store.channels(database, include_archived=True))))


def test_geosoft_sections_types_nulls_and_reopen(tmp_path):
    source = tmp_path / 'survey.xyz'
    source.write_text('/ a descriptive comment\n/ X Y Mag\nLine 001\n0 1 2.5\n1 1 *\n/ ignored comment\nTie 090\n2 1 -5.5\n', encoding='utf8')
    options, _, _ = inspect_text(source)
    assert options.mode == 'geosoft'
    assert preview(source, options) == [(4, [0, 1, 2.5, '001', 'traverse']),
        (5, [1, 1, None, '001', 'traverse']), (8, [2, 1, -5.5, '090', 'tie'])]
    store = SurveyStore(tmp_path / 'workspace', create=True)
    db = store.import_file(source, text_options=options)
    store = SurveyStore(store.root)
    assert read(store, db)['XYZ line'].to_pylist() == ['001', '001', '090']
    roles = json.loads(store.databases()[0]['metadata'])['channel_roles']
    assert roles['line'] != roles['line_type']


def test_xyz_existing_line_column_keeps_schema_unless_explicit_section_mode(tmp_path):
    from terraworkbench_core.survey_text_import import suggest_columns
    source = tmp_path / 'explicit-line.xyz'
    source.write_text('/ X Y LINE Mag\nTie 009\n0 1 009 2.5\n1 1 009 *\n', encoding='utf8')
    options, _, _ = inspect_text(source)
    assert options.mode == 'whitespace'
    assert [c.name for c in options.columns] == ['X', 'Y', 'LINE', 'Mag']
    options.mode = 'geosoft'
    options.columns = suggest_columns(source, options)
    assert preview(source, options)[0][1] == [0, 1, '009', 2.5, '009', 'tie']
    assert [c.name for c in options.columns if c.role == 'line'] == ['XYZ line']


@pytest.mark.parametrize('bad', ['0 1 2', 'Line', 'Line 1 extra', 'Line 1\n0 1 2\nTie 1\n1 2 3', 'Line 1\n0 1'])
def test_xyz_refuses_malformed_or_ambiguous_rows(tmp_path, bad):
    from terraworkbench_core.survey_text_import import TextImportOptions, ColumnSpec
    p = tmp_path / 'bad.xyz'
    p.write_text('/ X Y Z\n'+bad+'\n')
    options = TextImportOptions(mode='geosoft', columns=[ColumnSpec(n) for n in ['X','Y','Z','XYZ line','XYZ line type']])
    with pytest.raises(ValueError):
        preview(p, options)


def test_channel_format_units_persistent_and_no_value_change(survey):
    store, db, _ = survey
    before = read(store, db)
    versions = {c['name']: c['version_id'] for c in store.channels(db)}
    set_channel_format(store, db, 'signal', unit='nT', mode='fixed', decimals=3)
    store.rename_channel(db, 'signal', 'Magnetic signal')
    reopened = SurveyStore(store.root)
    channel = next(c for c in reopened.channels(db) if c['name'] == 'Magnetic signal')
    assert channel['unit'] == 'nT' and channel['display_format'] == dict(mode='fixed', decimals=3)
    assert channel['version_id'] == versions['signal']
    assert read(reopened, db)['Magnetic signal'].equals(before['signal'])
    assert format_value(1.2, channel['display_format']) == '1.200'
    assert format_value(None, channel['display_format']) == ''


@pytest.mark.parametrize('settings', [dict(mode='invalid'), dict(decimals=-1), dict(decimals=16), dict(decimals=2.5)])
def test_invalid_format_is_atomic(survey, settings):
    store, db, _ = survey
    before = store.databases()[0]['metadata']
    with pytest.raises(ValueError):
        set_channel_format(store, db, 'signal', unit='nT', **settings)
    assert store.databases()[0]['metadata'] == before


@pytest.mark.parametrize('operation,kwargs,expected', [
    ('renumber', dict(prefix='L', start=10, increment=5), ['L10']*3+['L15']*3),
    ('reverse', dict(selected=['A']), ['A']*3+['B']*3),
])
def test_derived_database_all_channels_immutable_and_metadata(survey, operation, kwargs, expected):
    store, db, source = survey
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    original = read(store, db)
    initial = {c['name']: c['version_id'] for c in store.channels(db)}
    set_channel_format(store, db, 'signal', unit='nT', decimals=2)
    result = execute_database_operation(store, db, operation=operation, output=operation, line='line', **kwargs)
    derived = read(store, result['database'])
    assert derived['line'].to_pylist() == expected
    if operation == 'reverse':
        assert derived['code'].to_pylist() == [3, 2, 1, 4, 5, 6]
        assert derived['clock'].to_pylist() == [2., 1., 0., 10., 11., 12.]
    metadata = json.loads(next(d['metadata'] for d in store.databases() if d['id'] == result['database']))
    assert metadata['line_metadata']['L15' if operation == 'renumber' else 'B']['kind'] == 'tie'
    ids = {c['id'] for c in store.channels(result['database'])}
    assert metadata['geometry']['line_channel_id'] in ids
    assert set(metadata['channel_formats']) <= ids
    assert original.equals(read(store, db))
    assert initial == {c['name']: c['version_id'] for c in store.channels(db)}
    assert digest == hashlib.sha256(source.read_bytes()).hexdigest()


def test_renumber_zeroes_repeated_ids_and_nulls():
    assert renumber(['001', None, '002', '001'], prefix='T', start=0, increment=10) == (
        ['T0', None, 'T10', 'T0'], {'001': 'T0', '002': 'T10'})


def test_renumber_float_ids_preserves_control_metadata(survey):
    store, db, _ = survey
    store.publish_channels(db, {'numeric_line': [1., 1., 1., 2., 2., 2.]},
                           units={'numeric_line': ''},
                           inputs={'x': next(c['version_id'] for c in store.channels(db) if c['name'] == 'x')},
                           provenance={'operation': 'fixture'})
    store.set_line_type(db, 2., 'tie')
    result = execute_database_operation(store, db, operation='renumber', output='numeric',
                                       line='numeric_line', prefix='T')
    metadata = json.loads(next(d['metadata'] for d in store.databases() if d['id'] == result['database']))
    assert metadata['line_metadata']['T2']['kind'] == 'tie'
    assert '2.0' not in metadata['line_metadata']


def test_reverse_heading_and_all_runs():
    lines = ['A', 'A', None, 'A', 'A', 'B', 'B']
    assert reverse_order(lines, selected=['A']).tolist() == [1, 0, 2, 4, 3, 5, 6]
    assert reverse_order(['A','A','B','B'], x=[0, 0, 0, 0], y=[0, -1, 0, 1], heading=0).tolist() == [1,0,2,3]
    with pytest.raises(ValueError):
        reverse_order(lines, selected=['missing'])


def test_clip_boundary_hole_multichannel_and_empty_is_atomic(survey):
    from shapely.geometry import Polygon
    store, db, _ = survey
    polygon = Polygon([(0,-1),(3,-1),(3,1),(0,1)])
    result = execute_database_operation(store, db, operation='clip', output='clipped', line='line',
        x='x', y='y', polygon_wkb=polygon.wkb)
    assert read(store, result['database'])['code'].to_pylist() == [1,2,4,5]
    before = len(store.databases())
    with pytest.raises(ValueError, match='empty'):
        execute_database_operation(store, db, operation='clip', output='empty', line='line', x='x', y='y',
            polygon_wkb=Polygon([(20,20),(21,20),(21,21),(20,21)]).wkb)
    assert len(store.databases()) == before


def test_clip_hole_excludes_interior_and_preserves_archived_channels(survey):
    from shapely.geometry import Polygon
    store, db, _ = survey
    store.archive(db, 'code', archived=True)
    polygon = Polygon([(-1,-2),(7,-2),(7,2),(-1,2)],
                      holes=[[(2,-1),(4,-1),(4,1),(2,1)]])
    result = execute_database_operation(store, db, operation='clip', output='hole', line='line',
                                        x='x', y='y', polygon_wkb=polygon.wkb)
    assert read(store, result['database'])['code'].to_pylist() == [1,3,4,6]
    assert 'code' not in {c['name'] for c in store.channels(result['database'])}


@pytest.mark.parametrize('domain,step', [('distance',1.5), ('time',.5)])
def test_resample_all_channels_policy_and_no_line_bridging(survey, domain, step):
    store, db, _ = survey
    result = execute_database_operation(store, db, operation='resample', output=domain, line='line',
        x='x', y='y', time='clock', domain=domain, step=step)
    table = read(store, result['database'])
    assert table['signal'].to_pylist() == [0.,15.,30.,45.,60.,100.,115.,130.,145.,160.]
    assert table['code'].to_pylist() == [1,1,2,2,3,4,4,5,5,6]
    assert table['category'].to_pylist() == ['a','a','b','b','c','d','d','e','e','f']


def test_resample_nulls_categories_decimation_and_budget(survey):
    store, db, _ = survey
    table = read(store, db)
    result = resample_table(table, 'line','x','y', step=1.5, categorical=['signal'])
    assert result['signal'].to_pylist()[:5] == [0.,0.,30.,30.,60.]
    result = resample_table(table, 'line','x','y', step=4., method='decimate')
    assert result['code'].to_pylist() == [1,3,4,6]
    nulls = table.set_column(table.schema.get_field_index('signal'), 'signal', pa.array([0.,None,60.,100.,130.,160.]))
    result = resample_table(nulls, 'line','x','y',step=1.5)
    assert result['signal'].to_pylist()[:5] == [0.,None,None,None,60.]
    with pytest.raises(ValueError, match='budget'):
        resample_table(table,'line','x','y',step=.01,max_rows=10)
    with pytest.raises(ValueError, match='strictly'):
        resample_table(table,'line','x','y',domain='time',time='y')


def test_kinematics_resets_nulls_duplicate_time_and_feet():
    d, s = line_kinematics(['A']*4+['B']*2,[0,3,np.nan,9,0,3],[0]*6,[0,1,2,3,5,5], factors=(.3048,.3048))
    np.testing.assert_allclose(d,[0,.9144,np.nan,0,0,.9144],equal_nan=True)
    np.testing.assert_allclose(s,[np.nan,.9144,np.nan,np.nan,np.nan,np.nan],equal_nan=True)
    assert projected_factors('EPSG:32718') == [1,1]
    with pytest.raises(ValueError, match='Geographic'):
        projected_factors('EPSG:4326')


def test_kinematics_published_and_geographic_refused(survey):
    store, db, _ = survey
    execute_database_operation(store,db,operation='kinematics',output='Track',line='line',x='x',y='y',time='clock')
    table = read(store,db)
    assert table['Track_distance'].to_pylist() == [0,3,6,0,3,6]
    assert table['Track_speed'].to_pylist() == [None,3,3,None,3,3]
    store.configure_geometry(db,'x','y','EPSG:4326',line='line')
    with pytest.raises(ValueError, match='Geographic'):
        execute_database_operation(store,db,operation='kinematics',output='Bad',line='line',x='x',y='y')
    assert 'Bad_distance' not in {c['name'] for c in store.channels(db)}


def test_cancellation_and_name_collision_leave_no_database(survey):
    store,db,_ = survey
    before = len(store.databases())
    with pytest.raises(InterruptedError):
        execute_database_operation(store,db,operation='reverse',output='cancel',line='line',selected=['A'],cancel=lambda: True)
    with pytest.raises(Exception, match='UNIQUE'):
        execute_database_operation(store,db,operation='reverse',output='source',line='line',selected=['A'])
    assert len(store.databases()) == before
    assert len(list((store.root/'databases').iterdir())) == before
