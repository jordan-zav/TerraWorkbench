"""Measure gridding error on withheld lines using a common prediction support."""

from itertools import combinations

import numpy as np

from .grid_check_stats import PARAMETER_REUSE, point_sectors, residual_stats
from .survey_spacing_advice import profile_interpolate, traverse_profiles


HOLDOUT_SUPPORT = 2.


def _line_rows(line, order):
    groups = {}
    for row, label in enumerate(line):
        if label not in ("", "None", "nan"):
            groups.setdefault(label, []).append(row)
    return {label: np.asarray(rows)[np.argsort(order[rows], kind="stable")]
            for label, rows in groups.items()}


def _folds(xy, groups, eligible, controls, every, azimuth):
    production = {label: rows[eligible[rows]] for label, rows in groups.items() if label not in controls}
    if every is None:
        return [np.concatenate([groups[label] for label in groups if label in controls])]
    profiles = traverse_profiles(xy, production.values(), azimuth)
    row_labels = {row: label for label, rows in production.items() for row in rows}
    labels = [row_labels[rows[0]] for rows, *_ in profiles]
    if type(every) is not int or not 2 <= every < len(labels):
        raise ValueError("Holdout interval must be at least two and smaller than the traverse count.")
    return [np.concatenate([groups[label] for label in labels[offset::every]]) for offset in range(every)]


def _holdout_settings(settings, xy, line):
    """Double the support limits: withholding one line doubles the local spacing."""
    from .gridding_methods import suggest_flight_cell_size

    settings = dict(settings)
    method = settings.get("method", "idw")
    if method in ("traverse_pchip", "traverse_cubic"):
        defaults = dict(blanking_distance=500., max_line_gap=500.)
        if method == "traverse_cubic" and not defaults.keys() <= settings.keys():
            spacing = 4 * suggest_flight_cell_size(xy, line)
            defaults = dict(blanking_distance=2 * spacing, max_line_gap=2.5 * spacing)
        for key, value in defaults.items():
            settings[key] = HOLDOUT_SUPPORT * float(settings.get(key, value))
    for key in ("search_radius",) if method == "idw" else ("blanking_distance",) if method == "minimum_curvature" else ():
        if settings.get(key):
            settings[key] = HOLDOUT_SUPPORT * float(settings[key])
    return settings


def _gradients(xy, groups, rows, available, prediction, field, step):
    if not np.isfinite(step) or step <= 0:
        raise ValueError("Gradient sample step must be positive metres.")
    positions, observed, predicted = [], [], []
    for track in groups.values():
        track = track[available[track]]
        if len(track) < 2 or not np.isin(track[0], rows):
            continue
        distance = np.r_[0., np.cumsum(np.linalg.norm(np.diff(xy[track], axis=0), axis=1))]
        distance, indices = np.unique(distance, return_index=True)
        if len(distance) < 2:
            continue
        track = track[indices]
        if distance[-1] / step > 1_000_000:
            raise ValueError("Gradient sample step exceeds the per-line sample budget.")
        nodes = np.arange(0., distance[-1] + step * 1e-8, step)
        actual = profile_interpolate(nodes, distance, field[track])
        estimate = profile_interpolate(nodes, distance, prediction[track])
        # A midpoint in a large gap invalidates the derivative even with finite endpoints.
        middle = (nodes[1:] + nodes[:-1]) / 2
        in_gap = ~np.isfinite(profile_interpolate(middle, distance, field[track]))
        delta = np.diff(estimate) / step
        delta[in_gap] = np.nan
        positions.extend(np.column_stack([np.interp(middle, distance, col) for col in xy[track].T]))
        observed.extend(np.diff(actual) / step)
        predicted.extend(delta)
    return np.asarray(positions).reshape(-1, 2), np.asarray(observed), np.asarray(predicted)


def _comparison(results):
    pairs = []
    for first, second in combinations(results, 2):
        a, b = results[first]["partitions"], results[second]["partitions"]
        differences = np.array([x - y for x, y in zip(a, b) if x is not None and y is not None])
        variation = float(differences.std(ddof=1)) if len(differences) > 1 else None
        mean = float(differences.mean()) if len(differences) else None
        status = "insufficient_partitions" if variation is None else (
            "tie" if abs(mean) <= variation else "difference"
        )
        pairs.append(dict(methods=[first, second], mean_rms_difference=mean,
                          partition_variation=variation, status=status))
    return pairs


def grid_line_check(channels, methods, x_axis, y_axis, *, crs, unit, every=None,
                    control_lines=(), azimuth=None, gradient_step, sectors=None,
                    outer_lines=(), canceled=None, crs_backend=None):
    """Regrid each split and score predictions minus observations.

    Methods map labels to connected-job gridding settings. Explicit axes are
    cell centres in projected metres. Order is an optional acquisition channel.
    Withholding production lines doubles the blanking, line-gap and search limits,
    since each withheld line doubles the local spacing.
    Outer lines stay untouched during inner comparison. A separate call with a
    single frozen method and those control lines measures the outer result.
    """
    from .grid_lattice import explicit_axes, grid_crs, sample_grid
    from .survey_job_products import survey_grid

    crs = grid_crs(crs, crs_backend)
    if not crs.is_projected or not crs.metres:
        raise ValueError("Line validation requires a projected CRS in metres.")
    if not isinstance(unit, str) or not unit.strip() or not isinstance(methods, dict) or not methods:
        raise ValueError("A field unit and at least one method are required.")
    gx, gy = explicit_axes(x_axis, y_axis)
    xy = np.column_stack((channels["x"], channels["y"])).astype(float)
    field, line = np.asarray(channels["value"], float), np.asarray(channels["line"], str)
    order = np.asarray(channels.get("order", np.arange(len(xy))), float)
    if any(np.asarray(values).shape != (len(xy),) for values in channels.values()):
        raise ValueError("Survey channels must be aligned one-dimensional arrays.")
    groups = _line_rows(line, order)
    finite = np.isfinite(xy).all(axis=1) & np.isfinite(field)
    controls = set(map(str, control_lines))
    if "control" in channels:
        controls.update(line[np.asarray(channels["control"], float) == 1])
    outer = set(map(str, outer_lines))
    if (controls | outer) - groups.keys() or (every is None and not controls - outer):
        raise ValueError("Specify valid complete control lines or a production holdout interval.")
    groups = {label: rows for label, rows in groups.items() if label not in outer}
    base = finite & np.isin(line, list(groups.keys() - controls))
    folds = _folds(xy, groups, finite, controls, every, azimuth)
    if every is not None:
        methods = {name: _holdout_settings(settings, xy[base], line[base]) for name, settings in methods.items()}
    predictions = {name: np.full(len(xy), np.nan) for name in methods}
    tested_sensor = {}
    for name, settings in methods.items():
        sensor = settings.get("sensor_filter")
        if sensor and "sensor" not in channels:
            raise ValueError("Bind a sensor channel for the declared sensor filter.")
        tested_sensor[name] = np.asarray(channels["sensor"], str) == str(sensor) if sensor else finite
    test = np.zeros(len(xy), bool)
    memberships = list(point_sectors(xy, sectors))
    results = {name: dict(partitions=[], training=[]) for name in methods}
    for rows in folds:
        if canceled and canceled():
            raise InterruptedError("Line validation canceled.")
        test[rows] = True
        train = base.copy()
        train[rows] = False
        common = finite.copy()
        for name, settings in methods.items():
            selected = rows[finite[rows] & tested_sensor[name][rows]]
            subset = {key: np.asarray(array)[train] for key, array in channels.items()}
            subset["control"] = np.zeros(int(train.sum()))
            _, _, grid, valid, *_ = survey_grid(subset, settings, canceled, axes=(gx, gy))
            predictions[name][selected] = sample_grid(gx, gy, grid, xy[selected])
            common &= np.isfinite(predictions[name])
            results[name]["training"].append(dict(used=int(valid.sum()), available=int(train.sum())))
        rows_common = rows[common[rows]]
        for name, prediction in predictions.items():
            results[name]["partitions"].append(residual_stats(
                prediction[rows_common] - field[rows_common], len(rows),
            )["rms"])
    common = test & finite
    for pred in predictions.values():
        common &= np.isfinite(pred)
    gradients = {name: _gradients(xy, groups, np.flatnonzero(test), finite,
                                  np.where(common, pred, np.nan), field, gradient_step)
                 for name, pred in predictions.items()}
    gradient_common = np.logical_and.reduce([np.isfinite(a) & np.isfinite(b) for _, a, b in gradients.values()])
    available = int(test.sum())
    for name, prediction in predictions.items():
        residual = np.where(common, prediction - field, np.nan)
        pos, actual, estimate = gradients[name]
        grad = estimate - actual
        results[name].update(
            field=residual_stats(residual[common], available, field[common]),
            gradient=residual_stats(grad[gradient_common], len(grad), actual[gradient_common]),
            sectors={}, residual=residual[test],
        )
        gradient_membership = dict(point_sectors(pos, sectors))
        for sector, mask in memberships:
            eligible = common & mask
            gm = gradient_membership[sector]
            results[name]["sectors"][sector] = dict(
                field=residual_stats(residual[eligible], (test & mask).sum(), field[eligible]),
                gradient=residual_stats(grad[gradient_common & gm], gm.sum(), actual[gradient_common & gm]),
            )
    return dict(
        crs=crs.to_string(), unit=unit, gradient_unit=f"{unit}/m", xy=xy[test], line=line[test],
        source_rows=np.flatnonzero(test), results=results, comparisons=_comparison(results),
        input_rows=len(xy), production_rows=int(base.sum()), outer_rows=int(np.isin(line, list(outer)).sum()),
        holdout="controls" if every is None else "production",
        support_factor=1. if every is None else HOLDOUT_SUPPORT,
        sampling_note=None if every is None else "Withholding production lines tests wider spacing than the original survey.",
        parameter_note=PARAMETER_REUSE,
    )
