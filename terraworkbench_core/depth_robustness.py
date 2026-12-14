"""Explicit repeat runs and complete-link solution grouping, without refitting."""
import hashlib
import inspect
import json
from pathlib import Path

import numpy as np


def robust_depth_grid(method, x, y, elevation, field, *, runs,
                      horizontal_tolerance, vertical_tolerance,
                      minimum_runs=2, derivative_grids=None, direction='x',
                      padding_cells=(16, 16), canceled=None, max_runs=32,
                      max_group_solutions=10000, **options):
    """Compare declared hypotheses; preserve every original accepted solution.

    Groups never mix Euler SI, Werner interference degree, SPI source model or
    profile direction. Greedy complete-link groups bound all pairwise XY/Z
    distances, preventing transitive chaining. Coverage counts distinct runs
    over ALL compatible runs including those yielding no solutions. Multiple
    windows from one run cannot inflate coverage. Spread is descriptive, not
    uncertainty, and repeated overlapping windows are not independent evidence.
    """
    from .source_depth import interpret_grid, euler_grid, _euler_window, werner_profile, spi_profile
    from ._calibration import integer_budget
    for value, name in ((max_runs, 'Maximum runs'), (minimum_runs, 'Minimum runs'),
                        (max_group_solutions, 'Maximum grouping solutions')):
        integer_budget(value, name)
    horizontal, vertical = float(horizontal_tolerance), float(vertical_tolerance)
    if not np.isfinite([horizontal, vertical]).all() or min(horizontal, vertical) <= 0:
        raise ValueError('Positive finite grouping tolerances required')
    if not isinstance(runs, (tuple, list)) or not 2 <= len(runs) <= max_runs:
        raise ValueError('Declare between 2 and max_runs distinct runs')
    allowed = {'euler': {'window_size', 'structural_index', 'stride', 'padding_cells'},
               'werner': {'window_size', 'background_degree', 'stride', 'direction'},
               'spi': {'source_model', 'edge_exclusion', 'peak_distance', 'prominence',
                       'min_amplitude', 'padding_cells', 'direction'}}
    if method not in allowed:
        raise ValueError('Method must be euler, werner or spi')
    if minimum_runs > len(runs):
        raise ValueError('Minimum runs exceeds declared runs')
    catalogs, individuals, signatures, compatibility = [], [], set(), {}
    # Canonicalize omitted defaults so duplicate effective runs cannot masquerade
    # as sensitivity checks merely by spelling an unchanged default explicitly.
    defaults = {}
    for function in {'euler': (euler_grid, _euler_window),
                     'werner': (werner_profile,), 'spi': (spi_profile,)}[method]:
        for name, parameter in inspect.signature(function).parameters.items():
            if parameter.default is not inspect.Parameter.empty and name in allowed[method]:
                defaults[name] = parameter.default
    for index, override in enumerate(runs):
        if not isinstance(override, dict) or set(override) - allowed[method]:
            raise ValueError('Unsupported run controls for ' + method)
        effective = dict(defaults, **options)
        effective.update(direction=direction, padding_cells=padding_cells)
        effective.update(override)
        signature = json.dumps(effective, sort_keys=True, allow_nan=False)
        if signature in signatures:
            raise ValueError('Duplicate effective runs would inflate robustness')
        signatures.add(signature)
        if derivative_grids is not None and 'padding_cells' in override:
            raise ValueError('Padding sensitivity requires recomputed FFT derivatives')
        hypothesis = dict(method=method)
        if method == 'euler':
            if 'structural_index' not in effective:
                raise ValueError('Euler structural_index must be explicit')
            hypothesis['structural_index'] = float(effective['structural_index'])
        elif method == 'werner':
            hypothesis.update(background_degree=effective.get('background_degree', 0),
                              direction=effective['direction'])
        else:
            hypothesis.update(source_model=effective.get('source_model', 'contact'),
                              direction=effective['direction'])
        key = json.dumps(hypothesis, sort_keys=True)
        compatibility.setdefault(key, []).append(index)
        result = interpret_grid(method, x, y, elevation, field,
                                derivative_grids=derivative_grids, canceled=canceled, **effective)
        catalogs.append(dict(run_id=index, hypothesis=hypothesis, recipe=result['recipe'],
                             accepted=len(result['solutions']), rejected=result['rejected']))
        conditions = [s['condition'] for s in result['solutions'] if 'condition' in s]
        catalogs[-1]['accepted_condition'] = (dict(min=min(conditions), median=float(np.median(conditions)),
                                                  max=max(conditions)) if conditions else None)
        for local, solution in enumerate(result['solutions']):
            individuals.append(dict(solution_id=f'{index}:{local}', run_id=index,
                                    compatibility=key, solution=solution))
            if len(individuals) > max_group_solutions:
                raise ValueError('Grouping budget exceeded; increase stride or tighten controls')
    groups = []
    for item in sorted(individuals, key=lambda r: (r['compatibility'], r['solution']['x'],
                      r['solution']['y'], r['solution']['z'], r['solution_id'])):
        if canceled and canceled():
            raise InterruptedError('Depth grouping canceled')
        solution = item['solution']
        point = np.array([solution['x'], solution['y'], solution['z']])
        matched = []
        for group in groups:
            if group['compatibility'] != item['compatibility']:
                continue
            delta = np.asarray(group['points'])-point
            if np.all(np.linalg.norm(delta[:, :2], axis=1) <= horizontal) and np.all(abs(delta[:, 2]) <= vertical):
                matched.append(group)
        if matched:
            group = matched[0]
            if len(matched) > 1:
                for alternative in matched:
                    alternative['ambiguous_assignment'] = True
        else:
            group = dict(group_id=len(groups), compatibility=item['compatibility'],
                         members=[], points=[], depths=[], run_ids=set(), ambiguous_assignment=False)
            groups.append(group)
        group['ambiguous_assignment'] |= len(matched) > 1
        group['members'].append(item['solution_id'])
        group['points'].append(point.tolist())
        group['depths'].append(solution['depth'])
        group['run_ids'].add(item['run_id'])
        item['group_id'] = group['group_id']
    for group in groups:
        points = np.asarray(group.pop('points'))
        depths = np.asarray(group.pop('depths'))
        run_ids = sorted(group['run_ids'])
        denominator = len(compatibility[group['compatibility']])
        group.update(run_ids=run_ids, supported_runs=len(run_ids), compatible_runs=denominator,
                     run_fraction=len(run_ids)/denominator,
                     stable=len(run_ids) >= minimum_runs and not group['ambiguous_assignment'],
                     x_median=float(np.median(points[:, 0])), y_median=float(np.median(points[:, 1])),
                     z_median=float(np.median(points[:, 2])), z_span=float(np.ptp(points[:, 2])))
        group.update(depth_median=float(np.median(depths)), depth_span=float(np.ptp(depths)))
    return dict(solutions=[item['solution'] for item in individuals], individuals=individuals,
                groups=groups, runs=catalogs,
                rejected={f'run_{r["run_id"]}': r['rejected'] for r in catalogs},
                recipe=dict(method=method+'_robustness', horizontal_tolerance=horizontal,
                            vertical_tolerance=vertical, minimum_runs=minimum_runs,
                            grouping='deterministic_greedy_complete_link',
                            condition_diagnostic='scaled_design_SVD_for_Euler_Werner; not_applicable_SPI',
                            rejection_units='Euler/Werner windows; SPI samples, segments and peaks (not additive trials)',
                            max_runs=max_runs, max_group_solutions=max_group_solutions,
                            core_source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()))
