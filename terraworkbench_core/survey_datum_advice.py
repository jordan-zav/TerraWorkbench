"""Fit a horizontal terrain alignment without assigning a CRS."""

import numpy as np

from .survey_spacing_advice import traverse_profiles

DATUM_GUIDANCE = "Orientative: robust centred residual, split by flight direction and alternating lines"


def _mad(values):
    return 1.4826 * np.median(np.abs(values - np.median(values, axis=-1, keepdims=True)), axis=-1)


def datum_advice(xy, tracks, barometric, radar, sample_elevation, *, radius=900., step=20.,
                 azimuth=None, crs=None, candidate_datum=None, canceled=None):
    """Estimate east/north shifts and empirical uncertainty in projected metres.

    The sampler accepts an N×2 array in the working frame and returns elevations
    aligned with those coordinates. An arbitrary constant vertical offset is
    removed from each direction. Tracks must be ordered in flight direction.
    """
    xy, barometric, radar = (np.asarray(a, float) for a in (xy, barometric, radar))
    if not np.isfinite([radius, step]).all() or step <= 0 or not step <= radius <= 100 * step:
        raise ValueError("Use a search radius between one and 100 search steps.")
    report = dict(status="inconclusive", source=DATUM_GUIDANCE, search_radius_m=radius,
                  search_step_m=step, directions=[], operations=[])
    if barometric.shape != (len(xy),) or radar.shape != (len(xy),):
        raise ValueError("Barometric and radar heights must be aligned with survey stations.")
    terrain = barometric - radar
    usable = np.isfinite(xy).all(axis=1) & np.isfinite(terrain) & (radar > 0)
    groups = {1: [], -1: []}
    for rows, _, _, direction in traverse_profiles(xy, tracks, azimuth):
        rows = rows[usable[rows]]
        if len(rows) >= 10:
            groups[direction].append(rows[np.linspace(0, len(rows)-1, min(len(rows), 80), dtype=int)])
    if any(len(group) < 2 for group in groups.values()):
        return dict(report, missing=["two_ordered_lines_per_direction"])
    indices = np.concatenate([rows for group in groups.values() for rows in group])
    n_forward = sum(map(len, groups[1]))
    line_numbers = np.repeat(np.arange(sum(map(len, groups.values()))),
                             [len(rows) for group in groups.values() for rows in group])
    forward = np.arange(len(indices)) < n_forward
    points, observed = xy[indices], terrain[indices]
    base = sample_elevation(points)
    covered = np.isfinite(base)
    for east in (-radius, 0., radius):
        for north in (-radius, 0., radius):
            covered &= np.isfinite(sample_elevation(points + [east, north]))
    if any(len(np.unique(line_numbers[covered & mask])) < 2 for mask in (forward, ~forward)):
        return dict(report, missing=["elevation_coverage_for_search"])
    points, observed, base, forward, line_numbers = (
        a[covered] for a in (points, observed, base, forward, line_numbers)
    )
    masks = [forward, ~forward, line_numbers % 2 == 0, line_numbers % 2 == 1]

    def scores(residual):
        by_group = [_mad(residual[mask]) for mask in masks]
        return np.array([np.mean(by_group[:2]), *by_group])

    before = scores(observed-base)
    if np.ptp(np.percentile(base, [5, 95])) < 2.:
        return dict(report, missing=["relief"], dispersion_before_m=float(before[0]))
    tested = {}

    def evaluate(east, north):
        key = float(east), float(north)
        if key not in tested:
            if canceled and canceled():
                raise InterruptedError("Datum review canceled.")
            sampled = sample_elevation(points + key)
            tested[key] = scores(observed-sampled) if np.isfinite(sampled).all() else np.full(5, np.inf)
        return tested[key]

    coarse = max(step, radius / 9)
    offsets = np.unique(np.r_[np.arange(-radius, radius, coarse), 0., radius])
    for east in offsets:
        for north in offsets:
            evaluate(east, north)

    def best():
        positions = np.array(list(tested))
        values = np.array(list(tested.values()))
        # Give the zero shift priority when its dispersion is equal.
        order = np.argsort(np.linalg.norm(positions, axis=1), kind="stable")
        winners = order[np.argmin(values[order], axis=0)]
        return positions[winners], values[winners, np.arange(values.shape[1])]

    seeds, _ = best()
    for position in seeds:
        offsets = np.arange(-np.ceil(coarse/step), np.ceil(coarse/step)+1) * step
        for east in np.unique(np.clip(position[0] + offsets, -radius, radius)):
            for north in np.unique(np.clip(position[1] + offsets, -radius, radius)):
                evaluate(east, north)
    shifts, after = best()
    shift = shifts[0]
    uncertainty = np.maximum(step, np.max(np.abs(shifts[1:] - shift), axis=0))
    positions, tested_scores = np.array(list(tested)), np.array(list(tested.values()))[:, 0]
    near = positions[tested_scores <= after[0] + max(.05, .05 * after[0])]
    uncertainty = np.maximum(uncertainty, np.max(np.abs(near - shift), axis=0))
    report.update(
        shift_m=shift.tolist(), uncertainty_m=uncertainty.tolist(), stations=len(points),
        dispersion_before_m=float(before[0]), dispersion_after_m=float(after[0]),
        directions=[dict(sign=sign, shift_m=shifts[i].tolist(),
                         dispersion_before_m=float(before[i]), dispersion_after_m=float(after[i]),
                         lines=len(np.unique(line_numbers[mask])))
                    for i, (sign, mask) in enumerate(zip((1, -1), masks), 1)],
    )
    reason = []
    if np.any(np.abs(shift) >= radius-step) or np.any(uncertainty >= radius/2):
        reason.append("poorly_constrained_shift")
    if before[0]-after[0] <= max(.05, .05 * before[0]):
        reason.append("no_measurable_improvement")
    if candidate_datum and crs:
        report["operations"] = _datum_operations(points, crs, candidate_datum, shift, uncertainty)
    return dict(report, status="inconclusive" if reason else "measured", missing=reason)


def _datum_operations(points, frame, proposal, shift, uncertainty):
    from pyproj import CRS, Transformer
    from pyproj.aoi import AreaOfInterest
    from pyproj.transformer import TransformerGroup

    frame, proposal = CRS.from_user_input(frame), CRS.from_user_input(proposal)
    geographic = frame.geodetic_crs
    to_geo = Transformer.from_crs(frame, geographic, always_xy=True)
    to_xy = Transformer.from_crs(geographic, frame, always_xy=True)
    longitude, latitude = to_geo.transform(*points.T)
    area = AreaOfInterest(min(longitude), min(latitude), max(longitude), max(latitude))
    group = TransformerGroup(proposal.geodetic_crs, geographic, always_xy=True, area_of_interest=area,
                             allow_ballpark=False)
    candidates = []
    for transform in group.transformers:
        x, y = to_xy.transform(*transform.transform(longitude, latitude))
        displacement = np.median(np.column_stack((x, y))-points, axis=0)
        if not np.isfinite(displacement).all():
            continue
        codes = [entry["id"]["code"] for entry in transform.to_json_dict().get("steps", ())
                 if entry.get("id", {}).get("authority") == "EPSG" and entry["type"] == "Transformation"]
        direct_id = transform.to_json_dict().get("id", {})
        if not codes and direct_id.get("authority") == "EPSG":
            codes = [direct_id["code"]]
        candidates.append(dict(name=transform.description, epsg=codes, shift_m=displacement.tolist(),
                               compatible=bool(np.all(np.abs(displacement-shift) <= uncertainty))))
    return candidates
