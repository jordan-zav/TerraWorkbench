"""Numerical helpers for survey preprocessing and quality control."""

from __future__ import annotations

import numpy as np


QC_INVALID = 1
QC_TIME_GAP = 2
QC_SPACING = 4
QC_SPEED = 8
QC_TURN = 16
QC_CLEARANCE = 32
QC_VALUE_RATE = 64

BASE_INVALID = 1
BASE_TIME_GAP = 2
BASE_SPIKE = 4
BASE_RATE = 8
BASE_DRIFT = 16


def unwrap_time_seconds(values, period=86400.0):
    """Unwrap a numeric time-of-day sequence across one or more rollovers."""
    time = np.asarray(values, dtype=np.float64)
    if time.ndim != 1:
        raise ValueError("time must be one-dimensional")
    result = time.copy()
    offset = 0.0
    previous = np.nan
    for index, value in enumerate(time):
        if not np.isfinite(value):
            continue
        candidate = value + offset
        if np.isfinite(previous) and candidate < previous - period / 2.0:
            offset += period
            candidate = value + offset
        result[index] = candidate
        previous = candidate
    return result


def _pearson(first, second):
    valid = np.isfinite(first) & np.isfinite(second)
    if np.count_nonzero(valid) < 3:
        return np.nan, int(np.count_nonzero(valid))
    x = np.asarray(first[valid], dtype=float)
    y = np.asarray(second[valid], dtype=float)
    x -= np.mean(x)
    y -= np.mean(y)
    denominator = np.sqrt(np.sum(x * x) * np.sum(y * y))
    if denominator <= 0.0:
        return np.nan, int(x.size)
    return float(np.sum(x * y) / denominator), int(x.size)


def estimate_time_lag(
    response_time,
    response_values,
    reference_time,
    reference_values,
    *,
    maximum_lag,
    lag_step,
    use_derivative=False,
):
    """Estimate response delay by correlation against an interpolated reference.

    Positive lag means the response channel occurs late and its timestamps should
    be shifted earlier by the returned number of seconds.
    """
    response_time = np.asarray(response_time, dtype=np.float64)
    response = np.asarray(response_values, dtype=np.float64)
    reference_time = np.asarray(reference_time, dtype=np.float64)
    reference = np.asarray(reference_values, dtype=np.float64)
    if response_time.shape != response.shape or reference_time.shape != reference.shape:
        raise ValueError("each time array must match its value array")
    if maximum_lag < 0.0 or lag_step <= 0.0:
        raise ValueError("maximum_lag and lag_step must define a positive search")
    response_order = np.argsort(response_time)
    reference_order = np.argsort(reference_time)
    response_time, response = response_time[response_order], response[response_order]
    reference_time, reference = (
        reference_time[reference_order],
        reference[reference_order],
    )
    valid_reference = np.isfinite(reference_time) & np.isfinite(reference)
    reference_time, reference = (
        reference_time[valid_reference],
        reference[valid_reference],
    )
    if reference_time.size < 3 or np.any(np.diff(reference_time) <= 0.0):
        raise ValueError(
            "reference time must contain at least three unique ordered samples"
        )
    lags = np.arange(-maximum_lag, maximum_lag + lag_step * 0.5, lag_step)
    correlations = np.full(lags.size, np.nan, dtype=float)
    counts = np.zeros(lags.size, dtype=int)
    for index, lag in enumerate(lags):
        # A delayed response recorded at t corresponds to the reference at t-lag.
        sample_time = response_time - lag
        inside = (
            np.isfinite(sample_time)
            & np.isfinite(response)
            & (sample_time >= reference_time[0])
            & (sample_time <= reference_time[-1])
        )
        interpolated = np.full(response.size, np.nan, dtype=float)
        interpolated[inside] = np.interp(sample_time[inside], reference_time, reference)
        comparison = response.copy()
        if use_derivative:
            comparison = np.gradient(comparison, response_time)
            interpolated = np.gradient(interpolated, response_time)
        correlations[index], counts[index] = _pearson(comparison, interpolated)
    if not np.any(np.isfinite(correlations)):
        raise ValueError(
            "no lag candidate has at least three overlapping finite samples"
        )
    best = int(np.nanargmax(np.abs(correlations)))
    return {
        "lag": float(lags[best]),
        "correlation": float(correlations[best]),
        "overlap": int(counts[best]),
        "lags": lags,
        "correlations": correlations,
        "counts": counts,
    }


def base_station_quality(
    time_seconds,
    values,
    *,
    maximum_time_gap=0.0,
    spike_window=5,
    spike_sigma=0.0,
    maximum_rate=0.0,
    maximum_drift_rate=0.0,
):
    """Return transparent base-station QC metrics and bit flags."""
    time = np.asarray(time_seconds, dtype=np.float64)
    channel = np.asarray(values, dtype=np.float64)
    if time.shape != channel.shape or time.ndim != 1:
        raise ValueError("time and values must be matching one-dimensional arrays")
    size = time.size
    interval = np.full(size, np.nan)
    rate = np.full(size, np.nan)
    if size > 1:
        interval[1:] = np.diff(time)
        valid = np.isfinite(interval[1:]) & (interval[1:] > 0.0)
        rate[1:] = np.divide(
            np.abs(np.diff(channel)),
            interval[1:],
            out=np.full(size - 1, np.nan),
            where=valid,
        )
    window = max(1, int(spike_window))
    local_median = np.full(size, np.nan)
    local_sigma = np.full(size, np.nan)
    for index in range(size):
        start, stop = max(0, index - window), min(size, index + window + 1)
        neighborhood = channel[start:stop]
        neighborhood = neighborhood[np.isfinite(neighborhood)]
        if neighborhood.size:
            median = float(np.median(neighborhood))
            local_median[index] = median
            local_sigma[index] = 1.4826 * float(
                np.median(np.abs(neighborhood - median))
            )
    residual = channel - local_median
    finite = np.isfinite(time) & np.isfinite(channel)
    drift_rate = np.nan
    if np.count_nonzero(finite) >= 2:
        centered_time = time[finite] - np.mean(time[finite])
        denominator = float(np.sum(centered_time**2))
        if denominator > 0.0:
            drift_rate = float(
                np.sum(centered_time * (channel[finite] - np.mean(channel[finite])))
                / denominator
            )
    flags = np.zeros(size, dtype=np.int64)
    flags[~finite] |= BASE_INVALID
    invalid_step = (np.arange(size) > 0) & (
        (~np.isfinite(interval)) | (interval <= 0.0)
    )
    flags[invalid_step] |= BASE_INVALID
    if maximum_time_gap > 0.0:
        flags[np.isfinite(interval) & (interval > maximum_time_gap)] |= BASE_TIME_GAP
    if spike_sigma > 0.0:
        scale = local_sigma.copy()
        global_scale = 1.4826 * np.nanmedian(np.abs(channel - np.nanmedian(channel)))
        scale[(~np.isfinite(scale)) | (scale <= 0.0)] = global_scale
        flags[
            np.isfinite(residual)
            & (scale > 0.0)
            & (np.abs(residual) > spike_sigma * scale)
        ] |= BASE_SPIKE
    if maximum_rate > 0.0:
        flags[np.isfinite(rate) & (rate > maximum_rate)] |= BASE_RATE
    if (
        maximum_drift_rate > 0.0
        and np.isfinite(drift_rate)
        and abs(drift_rate) > maximum_drift_rate
    ):
        flags[finite] |= BASE_DRIFT
    return {
        "interval": interval,
        "rate": rate,
        "local_median": local_median,
        "residual": residual,
        "drift_rate": drift_rate,
        "flags": flags,
    }


def line_spacing_quality(
    line_centers, line_azimuths, expected_spacing=0.0, tolerance=0.25
):
    """Measure cross-line spacing from line centers and axial azimuths."""
    centers = np.asarray(line_centers, dtype=np.float64)
    azimuths = np.asarray(line_azimuths, dtype=np.float64)
    if centers.ndim != 2 or centers.shape[1] != 2 or centers.shape[0] != azimuths.size:
        raise ValueError("line centers must be N x 2 and match azimuths")
    valid_azimuth = np.isfinite(azimuths)
    if np.count_nonzero(valid_azimuth) == 0:
        raise ValueError("at least one finite line azimuth is required")
    doubled = np.deg2rad(2.0 * azimuths[valid_azimuth])
    survey_azimuth = (
        0.5
        * np.rad2deg(np.arctan2(np.mean(np.sin(doubled)), np.mean(np.cos(doubled))))
        % 180.0
    )
    normal = np.array(
        [np.cos(np.deg2rad(survey_azimuth)), -np.sin(np.deg2rad(survey_azimuth))]
    )
    offsets = centers @ normal
    order = np.argsort(offsets)
    spacing = np.full(offsets.size, np.nan)
    if offsets.size > 1:
        spacing[order[1:]] = np.diff(offsets[order])
    finite_spacing = spacing[np.isfinite(spacing) & (spacing > 0.0)]
    nominal = (
        float(expected_spacing)
        if expected_spacing > 0.0
        else (float(np.median(finite_spacing)) if finite_spacing.size else np.nan)
    )
    flags = np.zeros(offsets.size, dtype=bool)
    if np.isfinite(nominal) and nominal > 0.0:
        flags[np.isfinite(spacing)] = (
            np.abs(spacing[np.isfinite(spacing)] - nominal) > tolerance * nominal
        )
    return {
        "survey_azimuth": float(survey_azimuth),
        "offset": offsets,
        "spacing": spacing,
        "nominal": nominal,
        "flag": flags,
        "order": order,
    }


def magnetic_elements(east, north, up, *, scalar=False):
    """Return total, horizontal, declination and down-positive inclination.

    scalar=True preserves Python math rounding for historical raster-centre
    RTP/RTE evaluation. The default NumPy path preserves point-array results.
    """
    if scalar:
        import math

        east, north, up = float(east), float(north), float(up)
        horizontal = math.hypot(east, north)
        return (
            math.sqrt(east * east + north * north + up * up), horizontal,
            math.degrees(math.atan2(east, north)),
            math.degrees(math.atan2(-up, horizontal)),
        )
    east, north, up = np.broadcast_arrays(
        np.asarray(east, dtype=np.float64),
        np.asarray(north, dtype=np.float64),
        np.asarray(up, dtype=np.float64),
    )
    horizontal = np.hypot(east, north)
    total = np.sqrt(east**2 + north**2 + up**2)
    declination = np.rad2deg(np.arctan2(east, north))
    inclination = np.rad2deg(np.arctan2(-up, horizontal))
    return total, horizontal, declination, inclination


def angular_difference(first, second):
    """Return the smallest signed angular difference in degrees."""
    first, second = np.broadcast_arrays(
        np.asarray(first, dtype=np.float64), np.asarray(second, dtype=np.float64)
    )
    return (first - second + 180.0) % 360.0 - 180.0


def flight_line_metrics(easting, northing, time_seconds, values=None, clearance=None):
    """Calculate ordered per-sample navigation and channel-change metrics."""
    east = np.asarray(easting, dtype=np.float64)
    north = np.asarray(northing, dtype=np.float64)
    time = np.asarray(time_seconds, dtype=np.float64)
    if not (east.shape == north.shape == time.shape):
        raise ValueError("coordinates and time must have the same shape")
    size = time.size
    interval = np.full(size, np.nan, dtype=np.float64)
    spacing = np.full(size, np.nan, dtype=np.float64)
    speed = np.full(size, np.nan, dtype=np.float64)
    azimuth = np.full(size, np.nan, dtype=np.float64)
    turn = np.full(size, np.nan, dtype=np.float64)
    value_rate = np.full(size, np.nan, dtype=np.float64)
    if size > 1:
        interval[1:] = np.diff(time)
        delta_east = np.diff(east)
        delta_north = np.diff(north)
        spacing[1:] = np.hypot(delta_east, delta_north)
        valid_step = np.isfinite(interval[1:]) & (interval[1:] > 0.0)
        speed[1:] = np.divide(
            spacing[1:],
            interval[1:],
            out=np.full(size - 1, np.nan),
            where=valid_step,
        )
        azimuth[1:] = np.mod(np.rad2deg(np.arctan2(delta_east, delta_north)), 360.0)
        if size > 2:
            turn[2:] = np.abs(angular_difference(azimuth[2:], azimuth[1:-1]))
        if values is not None:
            channel = np.asarray(values, dtype=np.float64)
            if channel.shape != time.shape:
                raise ValueError("values and time must have the same shape")
            value_rate[1:] = np.divide(
                np.abs(np.diff(channel)),
                interval[1:],
                out=np.full(size - 1, np.nan),
                where=valid_step,
            )
    if clearance is None:
        clearance_values = np.full(size, np.nan, dtype=np.float64)
    else:
        clearance_values = np.asarray(clearance, dtype=np.float64)
        if clearance_values.shape != time.shape:
            raise ValueError("clearance and time must have the same shape")
    return {
        "interval": interval,
        "spacing": spacing,
        "speed": speed,
        "azimuth": azimuth,
        "turn": turn,
        "value_rate": value_rate,
        "clearance": clearance_values,
    }


def flight_quality_flags(
    metrics,
    *,
    maximum_time_gap=0.0,
    maximum_spacing=0.0,
    minimum_speed=0.0,
    maximum_speed=0.0,
    maximum_turn=0.0,
    minimum_clearance=0.0,
    maximum_clearance=0.0,
    maximum_value_rate=0.0,
):
    """Encode configurable QC failures in a stable integer bit mask."""
    size = np.asarray(metrics["interval"]).size
    flags = np.zeros(size, dtype=np.int64)
    interval = np.asarray(metrics["interval"], dtype=float)
    spacing = np.asarray(metrics["spacing"], dtype=float)
    speed = np.asarray(metrics["speed"], dtype=float)
    turn = np.asarray(metrics["turn"], dtype=float)
    clearance = np.asarray(metrics["clearance"], dtype=float)
    value_rate = np.asarray(metrics["value_rate"], dtype=float)

    invalid_step = np.arange(size) > 0
    invalid_step &= (~np.isfinite(interval)) | (interval <= 0.0)
    flags[invalid_step] |= QC_INVALID
    if maximum_time_gap > 0.0:
        flags[np.isfinite(interval) & (interval > maximum_time_gap)] |= QC_TIME_GAP
    if maximum_spacing > 0.0:
        flags[np.isfinite(spacing) & (spacing > maximum_spacing)] |= QC_SPACING
    if minimum_speed > 0.0:
        flags[np.isfinite(speed) & (speed < minimum_speed)] |= QC_SPEED
    if maximum_speed > 0.0:
        flags[np.isfinite(speed) & (speed > maximum_speed)] |= QC_SPEED
    if maximum_turn > 0.0:
        flags[np.isfinite(turn) & (turn > maximum_turn)] |= QC_TURN
    if minimum_clearance != 0.0:
        flags[np.isfinite(clearance) & (clearance < minimum_clearance)] |= QC_CLEARANCE
    if maximum_clearance > 0.0:
        flags[np.isfinite(clearance) & (clearance > maximum_clearance)] |= QC_CLEARANCE
    if maximum_value_rate > 0.0:
        flags[np.isfinite(value_rate) & (value_rate > maximum_value_rate)] |= (
            QC_VALUE_RATE
        )
    return flags


def repeat_line_quality(comparable, maximum_distance, apply_correction):
    """Match repeat lines in projected metres and estimate field-unit offsets.

    Each group maps line names to rows (identifier, east_m, north_m, value).
    Preserve spatial bin traversal order when two candidates have equal distance.
    Return per-point results keyed by identifier and per-line summary tuples.
    """
    import math

    results = {}
    summaries = []
    for group, lines in comparable.items():
        reference_name = sorted(
            lines, key=lambda name: (-len(lines[name]), name)
        )[0]
        reference = np.asarray(lines[reference_name], dtype=float)
        reference_xy = reference[:, 1:3]
        cell_size = maximum_distance
        reference_bins = {}
        for reference_index, (east, north) in enumerate(reference_xy):
            key = (math.floor(east / cell_size), math.floor(north / cell_size))
            reference_bins.setdefault(key, []).append(reference_index)
        for feature_id, _east, _north, value in lines[reference_name]:
            results[int(feature_id)] = (
                reference_name,
                0.0,
                0.0,
                0.0,
                float(value),
                True,
            )
        summaries.append(
            (group, reference_name, reference_name, len(reference), 0.0, 0.0, 0.0)
        )
        for line_name, line_rows in sorted(lines.items()):
            if line_name == reference_name:
                continue
            residual_rows = []
            for feature_id, east, north, value in line_rows:
                east_bin = math.floor(east / cell_size)
                north_bin = math.floor(north / cell_size)
                candidates = [
                    index
                    for delta_east in (-1, 0, 1)
                    for delta_north in (-1, 0, 1)
                    for index in reference_bins.get(
                        (east_bin + delta_east, north_bin + delta_north), ()
                    )
                ]
                if not candidates:
                    distance = None
                    nearest = None
                else:
                    candidate_array = np.asarray(candidates, dtype=int)
                    distances = np.hypot(
                        reference_xy[candidate_array, 0] - east,
                        reference_xy[candidate_array, 1] - north,
                    )
                    nearest_offset = int(np.argmin(distances))
                    nearest = int(candidate_array[nearest_offset])
                    distance = float(distances[nearest_offset])
                if distance is None or distance > maximum_distance:
                    results[int(feature_id)] = (
                        reference_name,
                        distance,
                        None,
                        0.0,
                        float(value),
                        False,
                    )
                    continue
                residual = float(value - reference[nearest, 3])
                residual_rows.append((int(feature_id), distance, residual, float(value)))
            residuals = np.asarray(
                [row[2] for row in residual_rows], dtype=float
            )
            median = float(np.median(residuals)) if residuals.size else 0.0
            mad = (
                1.4826 * float(np.median(np.abs(residuals - median)))
                if residuals.size
                else 0.0
            )
            correction = -median if apply_correction else 0.0
            for feature_id, distance, residual, value in residual_rows:
                results[feature_id] = (
                    reference_name,
                    distance,
                    residual,
                    correction,
                    value + correction,
                    True,
                )
            rms = (
                float(np.sqrt(np.mean((residuals + correction) ** 2)))
                if residuals.size
                else None
            )
            summaries.append(
                (
                    group,
                    line_name,
                    reference_name,
                    int(residuals.size),
                    median if residuals.size else None,
                    mad if residuals.size else None,
                    rms,
                )
            )

    return results, summaries


def line_spacing_from_points(groups, expected, tolerance):
    """Compute principal directions and spacing from projected line samples.

    Group rows contain east/north in metres followed by the original CRS
    coordinates. Expected spacing is in metres and tolerance is fractional.
    Azimuth is axial, in degrees clockwise from north.
    """
    names, centers, display_centers, azimuths, counts = [], [], [], [], []
    for name, rows in sorted(groups.items()):
        array = np.asarray(rows, dtype=float)
        if len(array) < 2:
            continue
        centered = array[:, :2] - np.mean(array[:, :2], axis=0)
        _values, vectors = np.linalg.eigh(centered.T @ centered)
        vector = vectors[:, -1]
        names.append(name)
        centers.append(np.mean(array[:, :2], axis=0))
        display_centers.append(np.mean(array[:, 2:4], axis=0))
        azimuths.append(np.rad2deg(np.arctan2(vector[0], vector[1])) % 180.0)
        counts.append(len(array))
    if len(names) < 2:
        raise ValueError("At least two lines need two or more points each.")
    quality = line_spacing_quality(centers, azimuths, expected, tolerance)
    spacing = quality["spacing"]
    nominal = quality["nominal"]
    ratio = np.full_like(spacing, np.nan)
    if np.isfinite(nominal) and nominal > 0:
        valid = np.isfinite(spacing)
        ratio[valid] = spacing[valid] / nominal
    return names, display_centers, azimuths, counts, quality, ratio


def drape_quality(samples, target, tolerance, minimum, maximum):
    """Evaluate drape from altitude and sampled DEM in metres in one datum.

    Samples map identifiers to (altitude, elevation); missing pairs use None.
    Bits 1/2/4/8 mark invalid data, off-target, too low and too high.
    Thresholds of zero disable the corresponding target or bound.
    """
    results, clearances = {}, []
    for key, (altitude, elevation) in samples.items():
        if altitude is None or elevation is None:
            results[key] = (None, None, None, 1, False)
            continue
        clearance = altitude - float(elevation)
        residual = clearance - target if target > 0.0 else None
        flag = 0
        if target > 0.0 and abs(residual) > tolerance:
            flag |= 2
        if minimum > 0.0 and clearance < minimum:
            flag |= 4
        if maximum > 0.0 and clearance > maximum:
            flag |= 8
        clearances.append(clearance)
        results[key] = (float(elevation), float(clearance), residual, flag, flag == 0)
    values = np.asarray(clearances, dtype=float)
    flagged = sum(1 for row in results.values() if row[3] != 0)
    rmse = float(np.sqrt(np.mean((values - target) ** 2))) if values.size and target > 0.0 else None
    summary = [
        len(samples), len(values), flagged,
        float(np.mean(values)) if values.size else None,
        float(np.min(values)) if values.size else None,
        float(np.max(values)) if values.size else None,
        rmse,
    ]
    return results, summary


def igrf_residual_records(observed, east, north, up):
    """Point records: ENDown nT, total nT, declination/inclination degrees, residual, valid.

    Inputs are aligned 1-D observations and IGRF ENU components. Nonfinite
    components/total produce missing fields, preserving Processing behavior.
    """
    total, _horizontal, declination, inclination = magnetic_elements(
        east, north, up
    )
    results = []
    for index in range(len(observed)):
        finite = bool(
            np.all(
                np.isfinite(
                    [east[index], north[index], up[index], total[index]]
                )
            )
        )
        results.append((
            float(east[index]) if finite else None,
            float(north[index]) if finite else None,
            float(-up[index]) if finite else None,
            float(total[index]) if finite else None,
            float(declination[index]) if finite else None,
            float(inclination[index]) if finite else None,
            float(observed[index] - total[index]) if finite else None,
            finite,
        ))
    return results


def flight_record_quality(metrics, values=None, clearance=None, **thresholds):
    """Compose flight QC flags, including absent channels and singleton records."""
    flags = flight_quality_flags(metrics, **thresholds)
    if values is not None:
        flags[~np.isfinite(values)] |= QC_INVALID
    if clearance is not None and (
        thresholds.get("minimum_clearance", 0.0) != 0.0
        or thresholds.get("maximum_clearance", 0.0) > 0.0
    ):
        flags[~np.isfinite(clearance)] |= QC_INVALID
    if len(flags) < 2:
        flags[:] |= QC_INVALID
    return flags


def flight_quality_summary(metrics, flags):
    """Sample count, flagged count, good %, mean speed, max gap/spacing, clearance range.

    Finite-only reductions retain their historical order; empty ranges are None.
    """
    finite_speed = metrics["speed"][np.isfinite(metrics["speed"])]
    finite_interval = metrics["interval"][np.isfinite(metrics["interval"])]
    finite_spacing = metrics["spacing"][np.isfinite(metrics["spacing"])]
    finite_clearance = metrics["clearance"][np.isfinite(metrics["clearance"])]
    return (
            len(flags),
            int(np.count_nonzero(flags)),
            100.0 * float(np.count_nonzero(flags == 0)) / len(flags),
            float(np.mean(finite_speed)) if finite_speed.size else None,
            float(np.max(finite_interval)) if finite_interval.size else None,
            float(np.max(finite_spacing)) if finite_spacing.size else None,
            float(np.min(finite_clearance)) if finite_clearance.size else None,
            float(np.max(finite_clearance)) if finite_clearance.size else None,
    )


def base_station_summary(time, metrics):
    """Sample/flagged counts, coverage seconds, max interval seconds, linear drift nT/s.

    Supply the ordered time and metrics returned by base_station_quality.
    """
    finite_interval = metrics["interval"][np.isfinite(metrics["interval"])]
    drift = metrics["drift_rate"]
    return [len(time), int(np.count_nonzero(metrics["flags"])), float(time[-1] - time[0]),
            float(np.max(finite_interval)) if finite_interval.size else None,
            float(drift) if np.isfinite(drift) else None]
