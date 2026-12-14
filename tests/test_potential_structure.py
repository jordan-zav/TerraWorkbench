"""Topology and robustness contracts, using independent analytic sources."""
import copy
import json

import numpy as np
import pytest

from terraworkbench_core.worms import connect_worms, write_worms_geojson
from terraworkbench_core.source_depth import interpret_grid
from terraworkbench_core.depth_robustness import robust_depth_grid


def line(identifier, height, offset=0, supported=True):
    return dict(id=identifier, height=height, coordinates=[[offset, 0], [offset, 100]], supported=supported)


def connect(lines, **kwargs):
    return connect_worms(lines, crs='EPSG:32718', height_frame='relative_observation_plane',
                         field_kind='GRAV', distance_tolerance=10, sampling_step=2, **kwargs)


def test_adjacent_deterministic_persistence_and_export(tmp_path):
    lines = [line('a', 0), line('b', 50, 2), line('c', 100, 4)]
    original = copy.deepcopy(lines)
    result = connect(lines)
    assert lines == original
    assert result == connect(lines[::-1])
    assert result['summary']['accepted'] == 2
    assert all(r['persistence_levels'] == 3 and r['height_span'] == 100 for r in result['lines'])
    assert {(c['lower'], c['upper']) for c in result['candidates']} == {('a', 'b'), ('b', 'c')}
    write_worms_geojson(tmp_path/'worms.json', result)
    stored = json.loads((tmp_path/'worms.json').read_text())
    assert stored['features'][0]['geometry']['coordinates'][1][2] == 50
    with pytest.raises(FileExistsError):
        write_worms_geojson(tmp_path/'worms.json', result)


def test_ambiguity_is_retained_and_no_skipping_nodata_level():
    result = connect([line('a', 0), line('b', 50, 2), line('c', 50, -2)])
    assert len(result['candidates']) == 2
    assert all(c['ambiguous'] and not c['accepted'] for c in result['candidates'])
    assert all(r['persistence_levels'] == 1 for r in result['lines'])
    missing = connect([line('a', 0), line('b', 50, supported=False), line('c', 100)])
    assert not missing['candidates'] and missing['summary']['unsupported'] == 1
    assert not connect([line('a', 0), line('c', 100)], continuation_heights=[0, 50, 100])['candidates']


def test_overlap_direction_and_budgets():
    assert not connect([line('a', 0), line('b', 50, 11)])['candidates']
    perpendicular = dict(id='b', height=50, coordinates=[[-50, 50], [50, 50]])
    assert not connect([line('a', 0), perpendicular])['candidates']
    short = dict(id='b', height=50, coordinates=[[0, 90], [0, 110]])
    assert not connect([line('a', 0), short])['candidates']
    with pytest.raises(ValueError, match='budget'):
        connect([line('a', 0), line('b', 50)], max_samples=5)
    with pytest.raises(ValueError, match='budget'):
        connect([line('a', 0), line('b', 50), line('c', 50)], max_pairs=1)
    with pytest.raises(InterruptedError):
        connect([line('a', 0), line('b', 50)], canceled=lambda: True)


@pytest.mark.parametrize('change', [dict(height=-1), dict(height=float('nan')),
    dict(coordinates=[[0, 0], [0, 0]]), dict(coordinates=[[0, 0], [float('nan'), 1]]),
    dict(supported='False')])
def test_invalid_geometry_and_support(change):
    item = line('a', 0)
    item.update(change)
    with pytest.raises(ValueError):
        connect([item])


def dipole_grid():
    x, y = np.linspace(-200, 200, 13), np.linspace(-200, 200, 13)
    xx, yy = np.meshgrid(x, y)
    u, v, w = xx-30, yy+20, 250.
    r2, q = u*u+v*v+w*w, 2*w*w-u*u-v*v
    f = 1e9*q/r2**2.5
    derivatives = dict(dx=1e9*(-2*u/r2**2.5-5*u*q/r2**3.5),
                       dy=1e9*(-2*v/r2**2.5-5*v*q/r2**3.5),
                       dz=1e9*(4*w/r2**2.5-5*w*q/r2**3.5))
    return x, y, f, derivatives


def test_euler_stability_preserves_raw_solutions_and_counts_runs():
    x, y, f, d = dipole_grid()
    result = interpret_grid('euler', x, y, 70, f, derivative_grids=d, structural_index=3,
        robustness_runs=[dict(window_size=5), dict(window_size=7)], stride=3,
        horizontal_tolerance=1, vertical_tolerance=1)
    assert len(result['groups']) == 1
    group = result['groups'][0]
    assert group['stable'] and group['supported_runs'] == 2 and group['run_fraction'] == 1
    np.testing.assert_allclose(group['z_median'], -180, atol=1e-7)
    for run, window in enumerate([5, 7]):
        single = interpret_grid('euler', x, y, 70, f, derivative_grids=d, structural_index=3,
                                window_size=window, stride=3)
        assert [r['solution'] for r in result['individuals'] if r['run_id'] == run] == single['solutions']
    assert result['runs'][0]['accepted_condition']['min'] >= 1
    json.dumps(result, allow_nan=False)


def test_euler_gravity_acceleration_point_mass():
    x, y = np.linspace(-200, 200, 13), np.linspace(-200, 200, 13)
    xx, yy = np.meshgrid(x, y)
    u, v, h = xx-30, yy+20, 250.
    r2 = u*u+v*v+h*h
    f = 1e8*h/r2**1.5
    d = dict(dx=-3e8*h*u/r2**2.5, dy=-3e8*h*v/r2**2.5,
             dz=1e8*(r2**-1.5-3*h*h/r2**2.5))
    result = interpret_grid('euler', x, y, 70, f, derivative_grids=d, structural_index=2,
        robustness_runs=[dict(window_size=5), dict(window_size=7)], stride=3,
        horizontal_tolerance=1, vertical_tolerance=1)
    assert len(result['groups']) == 1 and result['groups'][0]['stable']
    np.testing.assert_allclose([s['depth'] for s in result['solutions']], 250, atol=1e-7)


def test_hypotheses_never_mix_and_duplicate_runs_fail():
    x, y, f, d = dipole_grid()
    result = interpret_grid('euler', x, y, 70, f, derivative_grids=d,
        robustness_runs=[dict(window_size=7, structural_index=2), dict(window_size=7, structural_index=3)],
        stride=4, horizontal_tolerance=10000, vertical_tolerance=10000,
        max_relative_residual=10, max_relative_depth_error=10)
    assert all(g['compatible_runs'] == 1 and not g['stable'] for g in result['groups'])
    with pytest.raises(ValueError, match='Duplicate'):
        interpret_grid('euler', x, y, 70, f, derivative_grids=d, structural_index=3,
                        robustness_runs=[dict(window_size=7), dict(window_size=7)])
    with pytest.raises(ValueError, match='Padding'):
        interpret_grid('euler', x, y, 70, f, derivative_grids=d, structural_index=3,
                        robustness_runs=[dict(padding_cells=[0, 0]), dict(padding_cells=[8, 8])])


def test_werner_noisy_sensitivity_and_gap_rejections():
    x, y = np.linspace(-500, 500, 101), np.arange(3.)*10
    f = 20000*125/((x-35)**2+125**2)+45000
    field = np.tile(f, (3, 1))
    field[:, :5] = np.nan
    result = interpret_grid('werner', x, y, 0, field,
        robustness_runs=[dict(window_size=21), dict(window_size=31)], stride=10,
        horizontal_tolerance=1, vertical_tolerance=1)
    assert result['runs'][0]['rejected']['nodata'] > 0
    assert any(g['stable'] for g in result['groups'])
    np.testing.assert_allclose([s['depth'] for s in result['solutions']], 125, rtol=1e-6)
    noisy = field+np.random.default_rng(23).normal(0, 5, field.shape)
    strict = interpret_grid('werner', x, y, 0, noisy,
        robustness_runs=[dict(window_size=21), dict(window_size=31)], stride=10,
        max_relative_residual=1e-8)
    assert not strict['solutions'] and all(r['rejected'] for r in strict['runs'])


def test_spi_compatible_sensitivity_not_structural_model_agreement():
    x, y = np.linspace(-500, 500, 101), np.arange(3.)*10
    g = 1/(125+1j*(x-30))
    dg = -1j/(125+1j*(x-30))**2
    arrays = [np.tile(a, (3, 1)) for a in (g.real, g.imag, dg.real, dg.imag)]
    result = interpret_grid('spi', x, y, 0, arrays[0], derivative_grids=dict(zip(('dx', 'dz', 'dxx', 'dxz'), arrays)),
        robustness_runs=[dict(edge_exclusion=2), dict(edge_exclusion=4)],
        horizontal_tolerance=1, vertical_tolerance=1)
    assert len(result['groups']) == 3 and all(g['stable'] for g in result['groups'])
    assert all(r['accepted_condition'] is None for r in result['runs'])
    np.testing.assert_allclose([s['depth'] for s in result['solutions']], 125)


def test_empty_run_denominator_and_complete_link_never_chains(monkeypatch):
    def fake(*args, window_size, **kwargs):
        solutions = ([dict(x=x, y=0., z=-10., depth=10.) for x in (0., 1., 2.)]
                     if window_size == 5 else [])
        return dict(solutions=solutions, rejected={'condition': 4} if not solutions else {}, recipe={})
    monkeypatch.setattr('terraworkbench_core.source_depth.interpret_grid', fake)
    result = robust_depth_grid('euler', [], [], 0, [], structural_index=3,
        runs=[dict(window_size=5), dict(window_size=7)], horizontal_tolerance=1.1,
        vertical_tolerance=1, minimum_runs=2)
    assert len(result['groups']) == 2
    assert all(not g['stable'] and g['run_fraction'] == .5 for g in result['groups'])
    assert max(len(g['members']) for g in result['groups']) == 2


def test_ambiguous_group_assignment_flags_all_alternatives(monkeypatch):
    def fake(*args, window_size, **kwargs):
        points = [(0, 0), (0, 2)] if window_size == 5 else [(1, 1)]
        return dict(solutions=[dict(x=x, y=y, z=-10., depth=10.) for x, y in points], rejected={}, recipe={})
    monkeypatch.setattr('terraworkbench_core.source_depth.interpret_grid', fake)
    result = robust_depth_grid('euler', [], [], 0, [], structural_index=3,
        runs=[dict(window_size=5), dict(window_size=7)], horizontal_tolerance=1.5,
        vertical_tolerance=1)
    assert len(result['groups']) == 2
    assert all(g['ambiguous_assignment'] and not g['stable'] for g in result['groups'])


def test_semantically_duplicate_defaults_and_bad_crs_rejected():
    x, y, f, d = dipole_grid()
    with pytest.raises(ValueError, match='Duplicate'):
        interpret_grid('euler', x, y, 70, f, derivative_grids=d, structural_index=3,
            robustness_runs=[dict(window_size=5), dict(window_size=5, stride=1)])
    with pytest.raises(ValueError, match='projected metre'):
        connect_worms([line('a', 0)], crs='EPSG:4326', height_frame='relative', field_kind='MAG',
                      distance_tolerance=10, sampling_step=2)
