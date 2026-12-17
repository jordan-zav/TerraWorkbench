"""Robust traverse leveling with exponential along-track covariance."""

from dataclasses import dataclass

import numpy as np
from scipy.sparse import bmat, coo_matrix, diags
from scipy.sparse.linalg import spsolve


CANDIDATES = tuple((amplitude, reach) for amplitude in (3., 6., 10.)
                   for reach in (3000., 8000.))
_CONSTANT = (0., 0.)
_TAPER_M = 1000.


def _kernel(distance, reach):
    """Exponential correlation with an e-folding distance of reach metres."""
    return np.exp(-np.abs(distance) / reach)


def _support(position, sites):
    if len(sites) < 2:
        return np.zeros_like(position)
    outside = np.maximum(sites[0] - position, position - sites[-1])
    return np.clip(1. - outside / _TAPER_M, 0., 1.)


def _groups(labels):
    order = np.argsort(labels, kind="stable")
    return {labels[idx[0]]: idx for idx in
            np.split(order, np.flatnonzero(np.diff(labels[order])) + 1) if len(idx)}


@dataclass
class _Profile:
    position: np.ndarray
    weights: np.ndarray
    sites: np.ndarray

    def evaluate(self, position, reach):
        return (_kernel(position[:, None] - self.position, reach) @ self.weights
                * _support(position, self.sites))


@dataclass
class LevelSolution:
    """Correction model in nT, evaluated at knots for dense observation tracks."""

    constants: np.ndarray
    profiles: dict
    reach: float

    def predict(self, line, position, *, interpolate=False):
        """Return nT corrections at the requested along-track distances in metres."""
        position = np.asarray(position, dtype=float)
        out = np.full_like(position, self.constants[line])
        profile = self.profiles.get(line)
        if profile is None:
            return out
        if interpolate:
            start, end = profile.sites[[0, -1]]
            limits = (start - _TAPER_M, start, end, end + _TAPER_M)
            step = self.reach / 24.
            segments = [np.linspace(lo, hi, 1 + int(np.ceil((hi - lo) / step)))
                        for lo, hi in zip(limits, limits[1:])]
            knots = np.unique(np.concatenate([profile.position, *segments]))
            values = profile.evaluate(knots, self.reach)
            return out + np.interp(position, knots, values, left=0., right=0.)
        return out + profile.evaluate(position, self.reach)


def _fit(traverse, control, position, before, sigma, reliable, line_count, candidate):
    amplitude, reach = candidate
    count = len(before)
    rows = np.arange(count)
    # The weak zero-centred prior supplies the datum in disconnected components.
    design = coo_matrix((np.tile([1., -1.], count),
                         (rows.repeat(2), np.column_stack((traverse, control)).ravel())),
                        shape=(count, line_count)).tocsc()
    regularization = -diags(np.full(line_count, 1. / 30.**2))
    groups = _groups(traverse)
    blocks = {}
    entries, rr, cc = [], [], []
    if amplitude:
        for name, group in groups.items():
            good = group[reliable[group]]
            if np.unique(control[good]).size < 2:
                continue
            sites = np.unique(position[good])
            support = _support(position[group], sites)
            block = amplitude**2 * _kernel(np.subtract.outer(
                position[group], position[group]), reach) * np.outer(support, support)
            row, col = np.nonzero(block)
            entries.extend(block[row, col])
            rr.extend(group[row])
            cc.extend(group[col])
            blocks[name] = (group, support, sites)
    covariance = coo_matrix((entries, (rr, cc)), shape=(count, count)).tocsc()
    target = np.r_[-before, np.zeros(line_count)]
    robust_weight = np.ones(count)
    for _ in range(12):
        variance = sigma**2 / robust_weight
        system = bmat([[covariance + diags(variance), design],
                       [design.T, regularization]], format="csc")
        fitted = spsolve(system, target)
        scaled = variance * fitted[:count] / sigma
        updated = 1. / np.maximum(1., np.abs(scaled) / 1.345)
        if np.max(abs(updated - robust_weight)) < 0.002:
            break
        robust_weight = updated
    constants = fitted[count:]
    constants[np.bincount(np.r_[traverse, control], minlength=line_count) == 0] = np.nan
    profiles = {name: _Profile(position[group], amplitude**2 * support * fitted[group], sites)
                for name, (group, support, sites) in blocks.items()}
    return LevelSolution(constants, profiles, reach)


def fit_variable_level(traverse, control, position, before, sigma, reliable, line_count, *,
                       canceled=None):
    """Compare continuous exponential profiles and constants by nested control holdout.

    Line IDs are integer indices into one shared line index. Position and reach
    are in metres, and displacements, sigma and candidate amplitudes are in nT.
    Reliability is a fixed physical mask established before fitting. The local
    term tapers to zero within 1 km beyond the first and last reliable crossings.
    """
    control_groups = _groups(control)
    eligible = [key for key, rows in control_groups.items() if reliable[rows].sum() >= 3]
    eligible.sort(key=lambda key: np.median(position[control_groups[key]]))

    def fit(rows, candidate):
        if canceled and canceled():
            raise InterruptedError("Survey job canceled.")
        return _fit(traverse[rows], control[rows], position[rows], before[rows],
                    sigma[rows], reliable[rows], line_count, candidate)

    def score(solution, training, key):
        rows = control_groups[key]
        rows = rows[reliable[rows] & np.isin(traverse[rows], traverse[training])]
        if len(rows) < 3:
            return None, 0
        residual = before[rows].copy()
        for line, idx in _groups(traverse[rows]).items():
            residual[idx] += solution.predict(line, position[rows[idx]])
        # The held-out control contributes only a nuisance datum for scoring.
        return float(np.median(abs(residual - np.median(residual)))), len(rows)

    def choose(pool, training_pool):
        scores = {candidate: [] for candidate in CANDIDATES}
        for held in [pool[i::4] for i in range(min(4, len(pool)))]:
            train = training_pool & ~np.isin(control, held)
            if not train.any():
                continue
            for candidate in CANDIDATES:
                solution = fit(train, candidate)
                for key in held:
                    error, _ = score(solution, train, key)
                    if error is not None:
                        scores[candidate].append(error)
        if not scores[CANDIDATES[0]]:
            return None
        return min(CANDIDATES, key=lambda candidate: np.median(scores[candidate]))

    all_rows = np.ones(len(before), dtype=bool)
    folds = []
    if len(eligible) >= 4:
        for key in eligible:
            train = control != key
            candidate = choose([other for other in eligible if other != key], train)
            if candidate is None:
                continue
            fixed, count = score(fit(train, _CONSTANT), train, key)
            if count:
                variable, _ = score(fit(train, candidate), train, key)
                folds.append(dict(control=int(key), count=count, constant=fixed, variable=variable,
                                  amplitude=candidate[0], reach_m=candidate[1]))
    candidate = _CONSTANT
    candidate_full = None
    gain = variation = None
    reason = "insufficient_controls"
    if len(folds) >= 4:
        gains = np.array([row["constant"] - row["variable"] for row in folds])
        gain = float(np.median(gains))
        variation = float(1.4826 * np.median(abs(gains - gain)) / np.sqrt(len(gains)))
        reason = "within_fold_variation"
        candidate_full = choose(eligible, all_rows)
        if candidate_full is not None and gain > max(variation, 0.05):
            candidate = candidate_full
            reason = "validated"
    return fit(all_rows, candidate), dict(
        applied="variable" if candidate[0] else "weighted_constant", reason=reason,
        amplitude=candidate[0], reach_m=candidate[1], median_gain=gain,
        fold_variation=variation, minimum_gain=0.05, folds=folds,
        improved_controls=sum(row["variable"] < row["constant"] for row in folds),
        evaluated_controls=len(folds),
        candidate_amplitude=candidate_full[0] if candidate_full else None,
        candidate_reach_m=candidate_full[1] if candidate_full else None,
    )


def crossover_uncertainty(distance, positions, coords, values, heights):
    """Combine base noise, local position error and vertical mismatch in nT."""
    gradients, directions, altitude = [], [], []
    for dist, s, xy, field, height in zip(distance, positions, coords, values, heights):
        lo, hi = np.clip([s - 35., s + 35.], 0., dist[-1])
        gradients.append(np.diff(np.interp([lo, hi], dist, field))[0] / (hi - lo))
        direction = np.array([np.diff(np.interp([lo, hi], dist, axis))[0] for axis in xy.T])
        directions.append(direction / max(np.linalg.norm(direction), 1e-12))
        altitude.append(float(np.interp(s, dist, height)))
    ux, uy = directions[0]
    vx, vy = directions[1]
    a, b = gradients
    sine = abs(ux * vy - uy * vx)
    gradient = np.hypot(vy * a - uy * b, ux * b - vx * a) / max(sine, 0.05)
    delta_height = abs(altitude[1] - altitude[0])
    if not np.isfinite(delta_height) or sine < 0.1:
        return np.nan, gradient, delta_height
    return np.hypot(np.hypot(2., 3. * gradient), 0.5 * delta_height), gradient, delta_height



def survey_variable_solution(arrays, keys, groups, controls, distances, crossovers, locations,
                             measurements, *, canceled=None):
    """Fit and report a variable leveling step on aligned survey rows."""
    left, right, pos_l, pos_r, sigma, gradient, height_gap = np.asarray(measurements).T
    left, right = left.astype(int), right.astype(int)
    swap = np.isin(left, [i for i, key in enumerate(keys) if key in controls])
    traverse = np.where(swap, right, left)
    control = np.where(swap, left, right)
    position = np.where(swap, pos_r, pos_l)
    before = np.array([row[2] for row in crossovers])
    accepted = np.isfinite(sigma)
    if not accepted.any():
        raise ValueError("No crossover has both usable geometry and observation heights.")
    reliable = accepted & (sigma <= 6.)
    oriented = np.where(swap, -before, before)
    solution, result = fit_variable_level(
        traverse[accepted], control[accepted], position[accepted], oriented[accepted],
        sigma[accepted], reliable[accepted], len(keys), canceled=canceled,
    )
    result["uncertainty_model"] = {
        "noise_nT": 2., "position_m": 3., "height_sensitivity_nT_per_m": 0.5,
        "reliable_sigma_nT": 6., "minimum_crossing_angle_sine": 0.1,
    }
    result["reliable_crossovers"] = int(reliable.sum())
    result["median_sigma"] = float(np.median(sigma[accepted]))
    for fold in result["folds"]:
        fold["control"] = keys[fold["control"]]

    correction = np.full(len(arrays["value"]), np.nan)
    local_max = 0.0
    for i, key in enumerate(keys):
        track = solution.predict(i, distances[i], interpolate=True)
        correction[groups[key]] = track
        if i in solution.profiles:
            local_max = max(local_max, float(np.max(abs(track - solution.constants[i]))))
    result["maximum_correction"] = float(np.nanmax(abs(correction)))
    result["maximum_local_correction"] = local_max

    after = np.full(len(before), np.nan)
    for i, rows in _groups(traverse).items():
        estimate = solution.predict(i, position[rows], interpolate=True)
        after[rows] = np.where(swap[rows], -1., 1.) * (
            oriented[rows] + estimate - solution.constants[control[rows]]
        )

    def number(value):
        return float(value) if np.isfinite(value) else None

    details = {
        "crossovers": len(crossovers), "controls": sorted(controls),
        "variable_leveling": result,
        "statistics": {
            "count": int(reliable.sum()),
            "rms_before": number(np.sqrt(np.mean(before[reliable]**2))) if reliable.any() else None,
            "rms_after": number(np.sqrt(np.mean(after[reliable]**2))) if reliable.any() else None,
            "median_after": number(np.median(after[reliable])) if reliable.any() else None,
        },
        "misties": [
            dict(line_a=first, line_b=second, x=xy[0], y=xy[1], before=residual,
                 after=number(after[i]), accepted=bool(accepted[i]), reliable=bool(reliable[i]),
                 sigma=number(sigma[i]), gradient=number(gradient[i]),
                 height_difference=number(height_gap[i]))
            for i, ((first, second, residual), xy) in enumerate(zip(crossovers, locations))
        ],
        "unconstrained_rows": int(np.count_nonzero(~np.isfinite(correction))),
        "unconstrained_policy": "null, never implicit zero",
    }
    from .crossover_advice import add_crossover_advice

    add_crossover_advice(details, measurements)
    return {"value": arrays["value"] + correction, "correction": correction}, details

