"""Compare opposite flight directions in named quiet sectors."""

import numpy as np

from .survey_spacing_advice import profile_interpolate, traverse_profiles


def flight_direction_advice(xy, tracks, stages, sectors, *, minimum_overlap, sample_step,
                            gradient_channel=None, maximum_gradient=None, azimuth=None, spacing_range=None):
    """Measure positive minus negative direction using distance-weighted neighbours.

    Sectors map names to (west, east, south, north) in projected metres. Stages
    and the gradient channel are row-aligned magnetic observations in nT.
    Positive flight is toward the azimuth (clockwise from grid north).
    The optional gradient limit in nT/m discards steep samples. It can also
    discard a real offset on a smooth regional slope, so each stage reports the
    lines used and the opposing lines available before the limit.
    """
    xy = np.asarray(xy, float)
    limits = [minimum_overlap, sample_step] + ([] if maximum_gradient is None else [maximum_gradient])
    if not np.isfinite(limits).all() or min(limits) <= 0:
        raise ValueError("Supply positive gradient, overlapping distance and sampling limits.")
    if maximum_gradient is not None and gradient_channel is None:
        raise ValueError("A gradient limit needs a reference channel.")
    reference = None if maximum_gradient is None else np.asarray(gradient_channel, float)
    stages = {name: np.asarray(values, float) for name, values in stages.items()}
    if any(v.shape != (len(xy),) for v in (*stages.values(), *(() if reference is None else (reference,)))):
        raise ValueError("The reference and stage channels must align with station rows.")
    profiles = traverse_profiles(xy, tracks, azimuth)
    reports = {}
    for name, (west, east, south, north) in sectors.items():
        x, y = xy.T
        sector = (west <= x) & (x <= east) & (south <= y) & (y <= north)
        inside = []
        for rows, along, across, direction in profiles:
            include = sector[rows]
            if include.sum() >= 2:
                inside.append((rows[include], along[include], across[include], direction))
        inside.sort(key=lambda p: np.median(p[2]))
        results = {stage: [] for stage in stages}
        available = dict.fromkeys(stages, 0)
        for left, middle, right in zip(inside, inside[1:], inside[2:]):
            if left[3] != right[3] or left[3] == middle[3]:
                continue
            triple = left, middle, right
            low = max(p[1][0] for p in triple)
            high = min(p[1][-1] for p in triple)
            if high-low < minimum_overlap:
                continue
            along = np.arange(low, high+sample_step*.01, sample_step)
            if len(along) < 3:
                continue
            before, center, after = (profile_interpolate(along, p[1], p[2]) for p in triple)
            gaps = np.stack((center-before, after-center))
            valid = np.all(gaps > 0, axis=0)
            if spacing_range is not None:
                valid &= np.all((gaps >= spacing_range[0]) & (gaps <= spacing_range[1]), axis=0)
            weight = np.divide(gaps[0], after-before, out=np.full(len(along), np.nan), where=valid)
            quiet = valid
            if reference is not None:
                gradient = [profile_interpolate(along, p[1], reference[p[0]]) for p in triple]
                longitudinal = np.max(np.abs(np.gradient(np.stack(gradient), sample_step, axis=1)), axis=0)
                across = np.divide(np.abs(gradient[2]-gradient[0]), after-before,
                                   out=np.full(len(along), np.nan), where=valid)
                quiet = valid & (np.hypot(longitudinal, across) <= maximum_gradient)
            for stage, field in stages.items():
                a, b, c = (profile_interpolate(along, p[1], field[p[0]]) for p in triple)
                differences = b - ((1.-weight)*a + weight*c)
                available[stage] += np.isfinite(differences[valid]).sum() * sample_step >= minimum_overlap
                differences = differences[quiet]
                differences = differences[np.isfinite(differences)]
                if len(differences) * sample_step >= minimum_overlap:
                    results[stage].append((middle[3], float(np.median(differences))*middle[3]))
        reports[name] = {stage: dict(_direction_summary(measures), available_lines=int(available[stage]))
                         for stage, measures in results.items()}
    return dict(sectors=reports, maximum_gradient_nT_m=maximum_gradient,
                minimum_overlap_m=minimum_overlap, sample_step_m=sample_step,
                source="Orientative: median of neighbouring line triplets; 1.25 × normal 95% half-width")


def _direction_summary(measures):
    count = len(measures)
    signs = {sign for sign, _ in measures}
    if count < 4 or len(signs) < 2:
        return dict(lines=count, status="inconclusive", missing=["four_triplets_in_both_directions"],
                    difference_nT=None, uncertainty_nT=None)
    values = np.array([value for _, value in measures])
    difference = float(np.median(values))
    uncertainty = float(1.25 * 1.96 * np.std(values, ddof=1) / np.sqrt(count))
    return dict(lines=count, status="measured", difference_nT=difference, uncertainty_nT=uncertainty,
                review=abs(difference) > uncertainty, missing=[])
