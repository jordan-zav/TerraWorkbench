"""Independent expectations for calculator, line editing and line reports."""

import hashlib

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from terraworkbench_core.survey_store import Formula, SurveyStore
from terraworkbench_core.line_operations import split_lines, join_lines, line_statistics, publish_line_operation
from terraworkbench_core.survey_recipes import prepare_channel_step


@pytest.mark.parametrize("expression, expected", [
    ("where(c('a') > 0, c('a') - c('b'), null)", [np.nan, 1, np.nan, 3]),
    ("where(isnull(c('a')), c('b'), c('a'))", [-2, 2, 1, 4]),
    ("where(c('a') != 0, 1, 0)", [1, 1, 0, 1]),
    ("minimum(abs(c('a')), maximum(c('b'), 1))", [1, 1, np.nan, 1]),
    ("sqrt(c('a'))", [np.nan, np.sqrt(2), np.nan, 2]),
    ("log(exp(c('b'))) + sin(c('b')) - cos(c('b'))", [1 + np.sin(1) - np.cos(1)] * 4),
    ("c('b') / (c('b') - 1)", [np.nan] * 4),
])
def test_formula_conditions_nulls_functions(expression, expected):
    result = Formula(expression).calculate({"a": np.array([-2, 2, np.nan, 4]), "b": np.ones(4)})
    np.testing.assert_allclose(result, expected, equal_nan=True)


@pytest.mark.parametrize("expression", [
    "__import__('os')", "c('a').__class__", "where(c('a'), 1)",
    "isnull(c('a'), 1)", "c('a') < 1 < 3", "c('a') ** c('b')",
    "where(c('a'), lambda: 1, 0)", "c('a')[0]", "where(c('a'), x=1)",
])
def test_extended_formula_rejects_code_and_wrong_arity(expression):
    with pytest.raises(ValueError):
        Formula(expression)


def test_split_distance_turn_nulls_and_source_boundaries():
    np.testing.assert_allclose(split_lines(['A']*5+['B']*2, [0, 4, 8, 12, 16, 20, 24], [0]*7, distance=8),
                               [1, 1, 2, 2, 3, 4, 4])
    np.testing.assert_allclose(split_lines(['A']*6, [0, 1, 1, 1, np.nan, 2], [0, 0, 1, 2, 2, 2], distance=100, turn=45),
                               [1, 1, 2, 2, np.nan, 3], equal_nan=True)
    np.testing.assert_allclose(split_lines(['A', None, 'A', 'B', 'A'], [0]*5, [0]*5),
                               [1, np.nan, 2, 3, 4], equal_nan=True)


@pytest.mark.parametrize("parameters", [{"distance": 0}, {"distance": np.inf}, {"turn": 0}, {"turn": 181}])
def test_split_invalid_thresholds(parameters):
    with pytest.raises(ValueError):
        split_lines(['A'], [0], [0], **parameters)


def test_join_preserves_rows_all_channels_and_missing_ids():
    assert join_lines(['A', 'A', 'B', 'B', 'C', None], ['A', 'B'], 'AB') == ['AB']*4+['C', None]
    assert join_lines([1., 1., 2.], ['1.0', '2.0'], '12') == ['12']*3


@pytest.mark.parametrize("lines, selected, target", [
    (['A', 'B', 'C'], ['A', 'C'], 'AC'),
    (['A', 'B', 'A'], ['A', 'B'], 'AB'),
    (['A', 'B', 'C'], ['A', 'B'], 'C'),
    (['A', None, 'B'], ['A', 'B'], 'AB'),
    (['A', 'B'], ['A', 'C'], 'AC'),
    (['A', 'B'], ['A'], 'A'),
])
def test_join_rejects_disjoint_repeated_unknown_or_colliding_lines(lines, selected, target):
    with pytest.raises(ValueError):
        join_lines(lines, selected, target)


@pytest.fixture
def survey(tmp_path):
    source = tmp_path / 'source.parquet'
    pq.write_table(pa.table({'line': ['A', 'A', 'B', 'B', 'C', None],
                            'signal': [1e12+1, 1e12+3, None, None, 7., 9.],
                            'x': [0., 10., 20., 30., 40., 50.], 'y': [0.]*6}), source)
    store = SurveyStore(tmp_path / 'workspace', create=True)
    database = store.import_file(source)
    return store, database, source


def test_line_statistics_full_population_nulls_and_stable_offsets(survey):
    store, db, _ = survey
    result = line_statistics(store, db, 'signal', 'line')
    assert result[0] == dict(line='A', rows=2, valid=2, nulls=0, minimum=1e12+1, maximum=1e12+3, mean=1e12+2, std=1.)
    assert result[1] == dict(line='B', rows=2, valid=0, nulls=2, minimum=None, maximum=None, mean=None, std=None)
    assert result[2]['std'] == 0
    with pytest.raises(ValueError, match='Too many lines'):
        line_statistics(store, db, 'signal', 'line', max_lines=1)


@pytest.mark.parametrize("operation, kwargs, expected", [
    ('split', dict(x='x', y='y', distance=10), [1, 2, 3, 4, 5, None]),
    ('join', dict(selected=['A', 'B'], target='AB'), ['AB']*4+['C', None]),
])
def test_line_publication_immutable_originals_versions_and_provenance(survey, operation, kwargs, expected):
    store, db, source = survey
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    initial = {c['name']: c['version_id'] for c in store.channels(db)}
    publish_line_operation(store, db, 'Line_result', operation=operation, line='line', **kwargs)
    assert hashlib.sha256(source.read_bytes()).hexdigest() == digest
    assert {c['name']: c['version_id'] for c in store.channels(db) if c['name'] != 'Line_result'} == initial
    batches = list(store.batches(db, ['Line_result']))
    assert pa.Table.from_batches(batches)['Line_result'].to_pylist() == expected
    channel = next(c for c in store.channels(db) if c['name'] == 'Line_result')
    graph = store.channel_pipeline(db, channel['name'])
    node = graph['nodes'][graph['root']]
    provenance = node['provenance']
    assert provenance['operation'] == 'line_' + operation
    assert provenance['inputs']['line'] == initial['line']
    with pytest.raises(ValueError, match='new output'):
        publish_line_operation(store, db, 'line', operation=operation, line='line', **kwargs)


def test_formula_saved_step_conditions_and_nulls_survive_channel_rename(survey):
    store, db, _ = survey
    expression = "where(isnull(c('signal')), null, c('signal') / 2)"
    store.derive(db, 'Half', expression)
    graph = store.channel_pipeline(db, 'Half')
    node = graph['nodes'][graph['root']]
    store.rename_channel(db, 'signal', 'Magnetic')
    plan = prepare_channel_step(store, db, node)
    assert "Magnetic" in plan['expression'] and "where" in plan['expression']
    store.derive(db, 'Half_replayed', plan['expression'], expected_versions=plan['expected_versions'])
    table = pa.Table.from_batches(list(store.batches(db, ['Half', 'Half_replayed'])))
    assert table['Half'].to_pylist() == table['Half_replayed'].to_pylist()


def test_cancellation_never_publishes(survey):
    store, db, _ = survey
    with pytest.raises(InterruptedError):
        publish_line_operation(store, db, 'Cancelled', operation='split', line='line', x='x', y='y', cancel=lambda: True)
    assert 'Cancelled' not in {c['name'] for c in store.channels(db)}
    with pytest.raises(InterruptedError):
        line_statistics(store, db, 'signal', 'line', cancel=lambda: True)
    with pytest.raises(InterruptedError):
        join_lines(['A', 'B'], ['A', 'B'], 'AB', cancel=lambda: True)


def test_text_channel_publication_budgets_rollback_and_current_versions(survey, monkeypatch):
    store, db, _ = survey
    inputs = {c['name']: c['version_id'] for c in store.channels(db) if c['name'] == 'line'}
    values = pa.array(['Línea unida'] * 5 + [None], type=pa.string())
    arguments = dict(units={'Text': ''}, inputs=inputs, provenance={'operation': 'line_join'})
    with pytest.raises(ValueError, match='byte budget'):
        store.publish_channels(db, {'Text': values}, max_bytes=48, **arguments)
    with pytest.raises(ValueError, match='aligned rows'):
        store.publish_channels(db, {'Text': values.slice(0, 2)}, **arguments)
    with monkeypatch.context() as context:
        def fail(*args):
            raise RuntimeError('injected catalogue failure')
        context.setattr(store, '_event', fail)
        with pytest.raises(RuntimeError, match='injected'):
            store.publish_channels(db, {'Text': values}, **arguments)
    assert 'Text' not in {c['name'] for c in store.channels(db)}
    store.publish_channels(db, {'Text': values}, **arguments)
    channel = next(c for c in store.channels(db) if c['name'] == 'Text')
    assert channel['data_type'] == 'string'
    graph = store.channel_pipeline(db, 'Text')
    assert graph['nodes'][graph['root']]['provenance']['invalid_rows'] == 1
