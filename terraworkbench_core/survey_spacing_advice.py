"""Sampling advice for ordered traverses in projected metre coordinates."""

import numpy as np

REID = "Reid (1980), Table 2, doi:10.1190/1.1441102"


def traverse_profiles(xy, tracks, azimuth=None):
    """Project ordered tracks onto along-line and cross-line axes."""
    xy = np.asarray(xy, float)
    tracks = [np.asarray(track, int) for track in tracks if len(track) >= 2]
    ends = np.array([xy[t[-1]] - xy[t[0]] for t in tracks]).reshape(-1, 2)
    lengths = np.linalg.norm(ends, axis=1)
    good = np.isfinite(lengths) & (lengths > 0)
    if not good.any():
        return []
    if azimuth is None:
        directions = ends[good] / lengths[good, None]
        _, vectors = np.linalg.eigh((directions.T * lengths[good]) @ directions)
        axis = vectors[:, -1]
        if axis[1] < 0:
            axis = -axis
    else:
        bearing = np.deg2rad(azimuth)
        axis = np.array([np.sin(bearing), np.cos(bearing)])
    offset = xy - xy[tracks[np.flatnonzero(good)[0]][0]]
    along, across = offset @ axis, offset @ [axis[1], -axis[0]]
    profiles = []
    for track, end, length in zip(tracks, ends, lengths):
        if not length > 0 or abs(end @ axis) < .866 * length:
            continue
        rows = track[np.isfinite(xy[track]).all(axis=1)]
        _, unique = np.unique(along[rows], return_index=True)
        if len(unique) >= 2:
            profiles.append((rows[unique], along[rows[unique]], across[rows[unique]],
                             int(np.sign(end @ axis))))
    return sorted(profiles, key=lambda p: np.median(p[2]))


def profile_interpolate(query, distance, values):
    """Interpolate in observed overlap without bridging large internal gaps."""
    result = np.interp(query, distance, values, left=np.nan, right=np.nan)
    intervals = np.diff(distance)
    index = np.clip(np.searchsorted(distance, query) - 1, 0, len(intervals)-1)
    gap = (intervals[index] > 10 * np.median(intervals)) & (
        query > distance[index]) & (query < distance[index+1])
    result[gap] = np.nan
    return result


def spacing_advice(xy, tracks, *, clearance=None, altitude=None, elevation=None,
                   model_type=None, gradient=False, zone_breaks=(), azimuth=None):
    """Return aligned ratios, coverage and summaries by supplied spacing bands.

    Pass confirmed radar/laser clearance in metres or altitude and sampled
    elevations in the same vertical reference. Declare DTM or DSM for estimates.
    Coordinates are in projected metres; tracks are ordered traverse row indices.
    """
    size = len(xy)
    source = "radar_or_laser"
    if clearance is None and altitude is not None and elevation is not None:
        if model_type not in ("DTM", "DSM"):
            raise ValueError("Declare whether the elevation model is a DTM or DSM.")
        clearance = np.asarray(altitude, float) - np.asarray(elevation, float)
        source = "estimated_" + model_type
    height = np.full(size, np.nan) if clearance is None else np.asarray(clearance, float)
    if height.shape != (size,):
        raise ValueError("Clearance must be aligned with survey stations.")
    spacing = np.full(size, np.nan)
    profiles = traverse_profiles(xy, tracks, azimuth)
    for i, (rows, along, across, _) in enumerate(profiles):
        gaps = []
        for j in (i-1, i+1):
            if 0 <= j < len(profiles):
                _, other_along, other_across, _ = profiles[j]
                gap = (profile_interpolate(along, other_along, other_across) - across) * np.sign(j-i)
                gaps.append(np.where(gap > 0, gap, np.nan))
        if gaps:
            spacing[rows] = gaps[0] if len(gaps) == 1 else np.fmax(*gaps)
    valid_height = np.isfinite(height) & (height > 0)
    ratio = np.divide(spacing, height, out=np.full(size, np.nan), where=valid_height)
    limit = 1. if gradient else 2.
    breaks = np.asarray(zone_breaks, float)
    if not np.isfinite(breaks).all() or np.any(np.diff(np.r_[0., breaks]) <= 0):
        raise ValueError("Spacing zone boundaries must increase in metres.")
    bands = np.searchsorted(breaks, spacing, side="right")
    bounds = np.r_[0., breaks, np.inf]
    zones = []
    for i in range(len(bounds)-1):
        mask = (bands == i) & np.isfinite(ratio)
        if mask.any():
            values = ratio[mask]
            zones.append(dict(minimum_m=float(bounds[i]),
                              maximum_m=float(bounds[i+1]) if np.isfinite(bounds[i+1]) else None,
                              stations=int(mask.sum()), median_spacing_m=float(np.median(spacing[mask])),
                              median=float(np.median(values)), p95=float(np.percentile(values, 95)),
                              above=int((values > limit).sum())))
    missing = []
    if not valid_height.any():
        missing.append("ground_clearance_or_altitude_and_elevation")
    if not np.isfinite(spacing).any():
        missing.append("overlapping_traverses")
    if not zones and not missing:
        missing.append("overlap_with_valid_ground_clearance")
    return dict(spacing_m=spacing, clearance_m=height, ratio=ratio, zones=zones, limit=limit,
                source=source if clearance is not None else None, reference=REID, missing=missing,
                review=any(zone["above"] for zone in zones),
                unmeasured=int((~np.isfinite(ratio)).sum()))
