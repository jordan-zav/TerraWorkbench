# Shared scientific implementation; independent of the QGIS host.
"""Numerical corrections for ordered moving-platform geophysical surveys."""

from __future__ import annotations

import numpy as np


EARTH_ANGULAR_SPEED = 7.2921150e-5  # rad/s
MEAN_EARTH_RADIUS = 6_371_008.8  # m


def interpolate_base_variation(survey_time, base_time, base_value, reference=None):
    """Interpolate base-station variation at survey times without extrapolation."""
    survey_time = np.asarray(survey_time, dtype=np.float64)
    base_time = np.asarray(base_time, dtype=np.float64)
    base_value = np.asarray(base_value, dtype=np.float64)
    valid = np.isfinite(base_time) & np.isfinite(base_value)
    base_time = base_time[valid]
    base_value = base_value[valid]
    if base_time.size < 2:
        raise ValueError("at least two finite base-station observations are required")
    order = np.argsort(base_time)
    base_time = base_time[order]
    base_value = base_value[order]
    unique_time, inverse = np.unique(base_time, return_inverse=True)
    if unique_time.size != base_time.size:
        totals = np.bincount(inverse, weights=base_value)
        counts = np.bincount(inverse)
        base_value = totals / counts
        base_time = unique_time
    if reference is None:
        reference = float(np.median(base_value))
    variation = np.full(survey_time.shape, np.nan)
    inside = (
        np.isfinite(survey_time)
        & (survey_time >= base_time[0])
        & (survey_time <= base_time[-1])
    )
    variation[inside] = np.interp(survey_time[inside], base_time, base_value) - float(reference)
    return variation


def lag_shift(time, values, lag_seconds):
    """Sample an ordered channel at ``time + signed lag`` without extrapolation."""
    time = np.asarray(time, dtype=np.float64)
    values = np.asarray(values, dtype=np.float64)
    result = np.full(values.shape, np.nan)
    valid = np.isfinite(time) & np.isfinite(values)
    if valid.sum() < 2:
        return result
    valid_indices = np.flatnonzero(valid)
    order = np.argsort(time[valid])
    t = time[valid][order]
    v = values[valid][order]
    query = t + float(lag_seconds)
    inside = (query >= t[0]) & (query <= t[-1])
    shifted = np.full(t.shape, np.nan)
    shifted[inside] = np.interp(query[inside], t, v)
    result[valid_indices[order]] = shifted
    return result


def hampel_filter_1d(values, radius=3, threshold=4.5):
    """Replace isolated samples using a sliding median and normalized MAD."""
    values = np.asarray(values, dtype=np.float64)
    radius = int(radius)
    if radius < 1 or float(threshold) <= 0.0:
        raise ValueError("Hampel radius and threshold must be positive")
    result = values.copy()
    replaced = np.zeros(values.shape, dtype=bool)
    for index, value in enumerate(values):
        if not np.isfinite(value):
            continue
        start = max(0, index - radius)
        stop = min(values.size, index + radius + 1)
        window = values[start:stop]
        window = window[np.isfinite(window)]
        if window.size < 3:
            continue
        median = float(np.median(window))
        scale = 1.4826 * float(np.median(np.abs(window - median)))
        floor = np.finfo(float).eps * max(abs(median), 1.0)
        if abs(value - median) > float(threshold) * max(scale, floor):
            result[index] = median
            replaced[index] = True
    return result, replaced


def heading_correction(azimuth_degrees, cosine_coefficient=0.0, sine_coefficient=0.0):
    """Return a first-harmonic heading correction in channel units."""
    azimuth = np.deg2rad(np.asarray(azimuth_degrees, dtype=np.float64))
    return float(cosine_coefficient) * np.cos(azimuth) + float(sine_coefficient) * np.sin(azimuth)


def segment_velocity(easting, northing, time_seconds):
    """Estimate centered east/north velocity components from an ordered line."""
    easting = np.asarray(easting, dtype=np.float64)
    northing = np.asarray(northing, dtype=np.float64)
    time_seconds = np.asarray(time_seconds, dtype=np.float64)
    if not (easting.shape == northing.shape == time_seconds.shape):
        raise ValueError("coordinate and time arrays must have the same shape")
    if easting.size < 2:
        return np.full(easting.shape, np.nan), np.full(easting.shape, np.nan)
    with np.errstate(divide="ignore", invalid="ignore"):
        east_velocity = np.gradient(easting) / np.gradient(time_seconds)
        north_velocity = np.gradient(northing) / np.gradient(time_seconds)
    invalid = ~np.isfinite(east_velocity) | ~np.isfinite(north_velocity)
    east_velocity[invalid] = np.nan
    north_velocity[invalid] = np.nan
    return east_velocity, north_velocity


def azimuth_from_velocity(east_velocity, north_velocity):
    """Return degrees clockwise from geographic/grid north."""
    return np.mod(
        np.rad2deg(
            np.arctan2(
                np.asarray(east_velocity, dtype=np.float64),
                np.asarray(north_velocity, dtype=np.float64),
            )
        ),
        360.0,
    )


def rotate_grid_velocity_to_true(east_velocity, north_velocity, convergence_degrees):
    """Resolve grid-axis velocity into true-east and true-north components."""
    east, north = np.broadcast_arrays(
        np.asarray(east_velocity, dtype=np.float64),
        np.asarray(north_velocity, dtype=np.float64),
    )
    angle = np.deg2rad(np.asarray(convergence_degrees, dtype=np.float64))
    true_east = east * np.cos(angle) - north * np.sin(angle)
    true_north = east * np.sin(angle) + north * np.cos(angle)
    return true_east, true_north


def eotvos_correction(
    latitude_degrees,
    east_velocity,
    north_velocity,
    earth_radius=MEAN_EARTH_RADIUS,
    *,
    model="spherical",
    height_m=0.0,
    ellipsoid="WGS84",
    velocity_at_height=True,
):
    """Return the moving-platform Eötvös acceleration in mGal.

    Positive east velocity produces the conventional positive correction term.
    A caller must choose whether its meter/reduction convention adds or subtracts it.
    For harlan_airborne, height_m is relative to the ellipsoid. Set
    velocity_at_height=False for EN velocities derived on the ellipsoid.
    """
    latitude, east, north = np.broadcast_arrays(
        np.asarray(latitude_degrees, dtype=np.float64),
        np.asarray(east_velocity, dtype=np.float64),
        np.asarray(north_velocity, dtype=np.float64),
    )
    if model == "harlan_airborne":
        prime, meridian = _eotvos_radii(latitude, ellipsoid)
        height = np.asarray(height_m, dtype=float)
        n, m = prime + height, meridian + height
        if np.any((n <= 0) | (m <= 0)):
            raise ValueError("Eotvos flight height must give positive radii of curvature.")
        if not velocity_at_height:
            east, north = east * (n / prime), north * (m / meridian)
        centrifugal = east**2 / n + north**2 / m
    elif model == "spherical":
        centrifugal = (east**2 + north**2) / float(earth_radius)
    else:
        raise ValueError("Choose a spherical or Harlan airborne Eotvos model.")
    coriolis = 2.0 * EARTH_ANGULAR_SPEED * east * np.cos(np.deg2rad(latitude))
    return (coriolis + centrifugal) * 1e5


def _eotvos_radii(latitude_degrees, ellipsoid):
    flattenings = {"WGS84": 298.257223563, "GRS80": 298.257222101}
    if ellipsoid not in flattenings:
        raise ValueError("Choose WGS84 or GRS80 for airborne Eotvos.")
    flattening = 1 / flattenings[ellipsoid]
    e2 = flattening * (2 - flattening)
    d = 1 - e2 * np.sin(np.deg2rad(latitude_degrees))**2
    return 6378137 / np.sqrt(d), 6378137 * (1 - e2) / d**1.5


def geodesic_line_velocity(longitude, latitude, time_seconds, *, ellipsoid="WGS84"):
    """True EN velocity on the ellipsoid with centered chords and one-sided ends."""
    from pyproj import Geod

    lon, lat, time = (np.asarray(v, float) for v in (longitude, latitude, time_seconds))
    if lon.ndim != 1 or lon.shape != lat.shape or lon.shape != time.shape or lon.size < 2:
        raise ValueError("Geodesic velocity requires matching tracks with at least two samples.")
    if not np.isfinite(time).all() or np.any(np.diff(time) <= 0):
        raise ValueError("Geodesic velocity requires strictly increasing finite times.")
    geod = Geod(ellps=ellipsoid)
    if lon.size == 2:
        forward, backward, distance = (np.atleast_1d(v) for v in geod.inv(*map(float, (lon[0], lat[0], lon[1], lat[1]))))
    else:
        forward, backward, distance = geod.inv(lon[:-1], lat[:-1], lon[1:], lat[1:])
    forward, backward = np.deg2rad(forward), np.deg2rad(backward)
    interval = np.r_[time[1] - time[0], time[2:] - time[:-2], time[-1] - time[-2]]
    velocity = []
    for component in (np.sin, np.cos):
        ahead, behind = distance * component(forward), -distance * component(backward)
        velocity.append(np.r_[ahead[0], ahead[1:] + behind[:-1], behind[-1]] / interval)
    return tuple(velocity)


def linear_drift(time_seconds, rate_per_hour, reference_time=None):
    """Return linear instrument drift in field units from a stated rate."""
    time_seconds = np.asarray(time_seconds, dtype=np.float64)
    finite = time_seconds[np.isfinite(time_seconds)]
    if reference_time is None:
        reference_time = float(finite.min()) if finite.size else 0.0
    return float(rate_per_hour) * (time_seconds - float(reference_time)) / 3600.0


def magnetic_line_corrections(time, east, north, observed, *, lag=0.0, cosine=0.0,
                              sine=0.0, radius=3, threshold=4.5, convergence=0.0,
                              base_time=None, base_values=None):
    """Ordered projected line -> base, lagged, heading, heading term, corrected, spike, valid.

    Time/lag are seconds, coordinates metres, magnetic values nT, convergence
    degrees. Sequence: lag, optional Hampel, base subtraction, heading addition.
    No extrapolation; NaN edges are retained. Returns records and spike count.
    """
    time, east, north, observed = map(np.asarray, (time, east, north, observed))
    shifted = lag_shift(time.astype(float), observed.astype(float), lag)
    if radius > 0:
        shifted, spikes = hampel_filter_1d(shifted, radius, threshold)
    else:
        spikes = np.zeros(shifted.shape, dtype=bool)
    east_velocity, north_velocity = segment_velocity(
        east.astype(float), north.astype(float), time.astype(float)
    )
    true_east, true_north = rotate_grid_velocity_to_true(
        east_velocity, north_velocity, convergence
    )
    heading = azimuth_from_velocity(true_east, true_north)
    head_term = heading_correction(heading, cosine, sine)
    if base_time is not None:
        base_term = interpolate_base_variation(time.astype(float), base_time, base_values)
    else:
        base_term = np.zeros(time.shape, dtype=float)
    corrected = shifted - base_term + head_term
    records = []
    for index in range(len(time)):
        valid = bool(np.isfinite(corrected[index]))
        records.append((
            float(base_term[index]),
            float(shifted[index]),
            float(heading[index]),
            float(head_term[index]),
            float(corrected[index]),
            bool(spikes[index]),
            valid,
        ))
    return records, int(spikes.sum())


def gravity_record_correction(observed, drift, tide, eotvos, eotvos_sign=-1.0):
    """Compose mGal terms in historical subtraction/addition order.

    Returns drift, tide, Eotvos, corrected, valid. Tide must be a numeric
    supplied correction (zero when unused); None retains the legacy TypeError.
    eotvos_sign is -1 (subtract), +1 (add), or 0 (do not apply).
    """
    if any(np.ndim(term) for term in (observed, drift, tide, eotvos)):
        observed, drift, tide, eotvos = np.broadcast_arrays(
            *(np.asarray(term, dtype=float) for term in (observed, drift, tide, eotvos))
        )
        valid = np.isfinite(observed + drift + tide + eotvos)
        corrected = np.where(valid, observed - drift - tide + eotvos_sign * eotvos, np.nan)
        return drift, tide, eotvos, corrected, valid
    valid = tide is not None and np.isfinite(eotvos)
    corrected = (
        float(observed) - drift - float(tide)
        + eotvos_sign * eotvos
        if valid else None
    )
    return (
        float(drift),
        float(tide),
        float(eotvos),
        None if corrected is None else float(corrected),
        bool(valid),
    )


def gravity_line_terms(time, east, north, latitude, drift_rate, drift_reference, convergence=0.0):
    """Ordered metre coordinates/seconds -> Eotvos and drift mGal.

    Latitude/convergence are degrees; drift_rate is mGal/hour. The reference
    time must be shared across all lines of a survey, not reset per line.
    """
    time, east, north = map(np.asarray, (time, east, north))
    east_velocity, north_velocity = segment_velocity(east, north, time.astype(float))
    east_velocity, north_velocity = rotate_grid_velocity_to_true(
        east_velocity, north_velocity, convergence
    )
    eotvos = eotvos_correction(latitude, east_velocity, north_velocity)
    drift = linear_drift(
        time.astype(float), drift_rate, reference_time=drift_reference
    )
    return eotvos, drift


def survey_drift_reference(times):
    """Earliest retained survey time in seconds, shared by every line."""
    return float(np.min(times))
