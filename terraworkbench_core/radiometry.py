"""Shared numerical core for gamma-ray spectrometry processing.

The functions in this module are QGIS-independent so their equations and edge
cases can be tested without a desktop session. Inputs are assumed to be
co-registered arrays. Calibration-dependent operations deliberately require
their coefficients instead of hiding survey-specific constants.
"""

from __future__ import annotations

import numpy as np


DEFAULT_DOSE_COEFFICIENTS = (13.078, 5.675, 2.494)
IAEA_STRIPPING_GRADIENTS = (0.00049, 0.00065, 0.00069)


def stp_clearance(height_m, temperature_c, pressure_kpa):
    """Equivalent terrain clearance in metres at 0 C and 101.325 kPa (IAEA 5.13)."""
    height, temperature, pressure = np.broadcast_arrays(
        *[np.asarray(value, float) for value in (height_m, temperature_c, pressure_kpa)]
    )
    if np.any(height < 0) or np.any(temperature <= -273.15) or np.any(pressure <= 0):
        raise ValueError("STP height requires nonnegative clearance, T > -273.15 C and P > 0 kPa.")
    return height * (273.15 / (273.15 + temperature)) * (pressure / 101.325)


def isa_pressure_kpa(pressure_altitude_m):
    """Convert ISA pressure altitude to kPa in the standard troposphere."""
    altitude = np.asarray(pressure_altitude_m, dtype=float)
    if np.any((altitude > 11000) | (altitude < -2000) | np.isinf(altitude)):
        raise ValueError("ISA pressure altitude must be between -2000 and 11000 m.")
    return 101.325 * (1 - 0.0065 * altitude / 288.15) ** 5.25588


def profile_hann(values, segments, points):
    """Smooth contiguous finite segments with a normalized Hann window and reflected edges."""
    return _profile_lowpass(values, segments, points, "hann")


def _profile_lowpass(values, segments, points, method, canceled=None):
    values = np.asarray(values, float)
    segments = np.asarray(segments)
    if values.ndim != 1 or segments.shape != values.shape:
        raise ValueError("Filtering requires one segment ID per sample.")
    if not np.isfinite(points) or not 1 <= points <= 1001 or points % 2 != 1:
        raise ValueError("Filter length must be an odd integer from 1 to 1001.")
    if points == 1 or not values.size:
        return values.copy()
    from scipy.ndimage import convolve1d

    points = int(points)
    if method == "hann":
        weights = np.hanning(points)
    elif method == "moving_average":
        weights = np.ones(points)
    elif method == "savitzky_golay":
        from scipy.signal import savgol_coeffs

        weights = savgol_coeffs(points, polyorder=2)
    else:
        raise ValueError("Unknown profile filter.")
    weights /= weights.sum()
    finite = np.isfinite(values)
    boundaries = np.r_[0, np.flatnonzero(
        (segments[1:] != segments[:-1]) | (finite[1:] != finite[:-1])
    ) + 1, values.size]
    filtered = values.copy()
    for start, stop in zip(boundaries[:-1], boundaries[1:]):
        if canceled and canceled():
            raise InterruptedError("Profile smoothing canceled.")
        if finite[start]:
            filtered[start:stop] = convolve1d(values[start:stop], weights, mode="reflect")
    return filtered


def live_time_correction(count_rate, live_time_ms, sample_interval_ms=1000.):
    """Correct interval-normalized cps using measured live time (milliseconds).

    Not a dead-time model. Missing/zero/over-interval live times produce NaN.
    Do not apply to rates already normalized to live time.
    """
    if not np.isfinite(sample_interval_ms) or sample_interval_ms <= 0:
        raise ValueError("Sample interval must be positive and finite.")
    rate, live = np.broadcast_arrays(np.asarray(count_rate, dtype=float),
                                     np.asarray(live_time_ms, dtype=float))
    if np.isinf(rate).any() or np.any(rate < 0):
        raise ValueError("Raw rates must be nonnegative, finite or NaN.")
    valid = np.isfinite(rate) & np.isfinite(live) & (live > 0) & (live <= sample_interval_ms)
    result = np.full(rate.shape, np.nan)
    np.divide(rate * sample_interval_ms, live, out=result, where=valid)
    if np.isinf(result).any():
        raise ValueError("Live-time correction overflow.")
    return result


def accumulated_profile_ratios(k, u, th, profile, *, thresholds,
                               minimum_potassium, max_radius, canceled=None):
    """Ratios of accumulated concentrations in contiguous profile segments.

    Grow centered windows until ALL K/U/Th sums reach explicit thresholds.
    max_radius means samples per side; edges use available neighbors. Invalid,
    negative or low-K samples break segments. No sorting or gap interpolation.
    Callers must additionally split profile IDs at acquisition time gaps.
    This declared policy is not certified proprietary-processing equivalence.
    """
    data = np.asarray([k, u, th], dtype=float)
    groups = np.asarray(profile)
    limits = np.asarray(thresholds, dtype=float)
    if data.ndim != 2 or data.shape[0] != 3 or groups.shape != (data.shape[1],):
        raise ValueError("Three aligned 1D channels and profile IDs are required.")
    if limits.shape != (3,) or not np.isfinite(limits).all() or np.any(limits <= 0):
        raise ValueError("Three positive finite K/U/Th thresholds are required.")
    if not np.isfinite(minimum_potassium) or minimum_potassium < 0:
        raise ValueError("Minimum potassium must be nonnegative and finite.")
    if type(max_radius) is not int or not 0 <= max_radius <= 1000:
        raise ValueError("Radius must be an integer from 0 to 1000.")
    if any(v is None or (isinstance(v, (float, np.floating)) and not np.isfinite(v)) for v in groups):
        raise ValueError("Profile IDs must not be missing.")
    n = data.shape[1]
    ratios = np.full((3, n), np.nan)
    used = np.zeros(n, dtype=np.int32)
    valid = np.isfinite(data).all(axis=0) & (data >= 0).all(axis=0) & (data[0] >= minimum_potassium)
    if n:
        breaks = (groups[1:] != groups[:-1]) | ~valid[1:] | ~valid[:-1]
        bounds = np.r_[0, np.flatnonzero(breaks) + 1, n]
        for start, stop in zip(bounds[:-1], bounds[1:]):
            if canceled and canceled():
                raise InterruptedError("Radiometric ratios canceled.")
            if not valid[start]:
                continue
            prefix = np.pad(np.cumsum(data[:, start:stop], axis=1), ((0, 0), (1, 0)))
            pending = np.arange(stop - start)
            for radius in range(max_radius + 1):
                if canceled and canceled():
                    raise InterruptedError("Radiometric ratios canceled.")
                left = np.maximum(0, pending - radius)
                right = np.minimum(stop - start, pending + radius + 1)
                sums = prefix[:, right] - prefix[:, left]
                reached = (sums >= limits[:, None]).all(axis=0)
                selected = pending[reached] + start
                sk, su, st = sums[:, reached]
                ratios[:, selected] = np.array([su / st, su / sk, st / sk])
                used[selected] = (right - left)[reached]
                pending = pending[~reached]
                if not pending.size:
                    break
    recipe = {"operation": "accumulated_profile_ratios", "version": 1,
              "thresholds_k_u_th": limits.tolist(), "minimum_potassium": float(minimum_potassium),
              "max_radius_per_side": max_radius, "threshold_policy": "all_three",
              "edge_policy": "available_neighbors", "invalid_policy": "split_segment",
              "units": ["K percent", "eU ppm", "eTh ppm"], "numpy": np.__version__,
              "valid_outputs": int((used > 0).sum()), "rows": n}
    return {"u_th": ratios[0], "u_k": ratios[1], "th_k": ratios[2], "sample_count": used}, recipe


def safe_ratio(numerator, denominator, minimum_denominator=0.0):
    """Divide arrays, returning NaN where values are invalid or unstable."""
    numerator = np.asarray(numerator, dtype=np.float64)
    denominator = np.asarray(denominator, dtype=np.float64)
    valid = (
        np.isfinite(numerator)
        & np.isfinite(denominator)
        & (np.abs(denominator) > float(minimum_denominator))
    )
    result = np.full(np.broadcast_shapes(numerator.shape, denominator.shape), np.nan)
    np.divide(numerator, denominator, out=result, where=valid)
    return result


def terrestrial_dose_rate(
    potassium_percent,
    equivalent_uranium_ppm,
    equivalent_thorium_ppm,
    coefficients=DEFAULT_DOSE_COEFFICIENTS,
):
    """Return terrestrial absorbed dose rate in nGy/h from calibrated grids."""
    k, u, th = np.broadcast_arrays(
        np.asarray(potassium_percent, dtype=np.float64),
        np.asarray(equivalent_uranium_ppm, dtype=np.float64),
        np.asarray(equivalent_thorium_ppm, dtype=np.float64),
    )
    ck, cu, cth = (float(value) for value in coefficients)
    return ck * k + cu * u + cth * th


def alteration_f_parameter(
    potassium_percent, equivalent_uranium_ppm, equivalent_thorium_ppm, minimum_thorium=0.0
):
    """Compute the interpretive F parameter K*eU/eTh."""
    return safe_ratio(
        np.asarray(potassium_percent, dtype=np.float64)
        * np.asarray(equivalent_uranium_ppm, dtype=np.float64),
        equivalent_thorium_ppm,
        minimum_thorium,
    )


def robust_stretch(values, lower_percentile=2.0, upper_percentile=98.0):
    """Scale finite values to [0, 1] using configurable percentile clipping."""
    values = np.asarray(values, dtype=np.float64)
    result = np.full(values.shape, np.nan)
    finite = np.isfinite(values)
    if not finite.any():
        return result
    lower, upper = np.nanpercentile(
        values[finite], [float(lower_percentile), float(upper_percentile)]
    )
    if not np.isfinite(lower) or not np.isfinite(upper) or upper <= lower:
        result[finite] = 0.0
        return result
    result[finite] = np.clip((values[finite] - lower) / (upper - lower), 0.0, 1.0)
    return result


def ternary_rgb(
    potassium_percent,
    equivalent_uranium_ppm,
    equivalent_thorium_ppm,
    lower_percentile=2.0,
    upper_percentile=98.0,
    normalize=False,
    *,
    stretch="percentile",
    limits=None,
):
    """Render K-red, eTh-green, eU-blue on the joint finite support."""
    values = np.stack([np.asarray(v, dtype=float) for v in (
        potassium_percent, equivalent_thorium_ppm, equivalent_uranium_ppm,
    )])
    valid = np.isfinite(values).all(axis=0)
    if stretch not in ("percentile", "equalized", "physical"):
        raise ValueError("Choose a percentile, equalized or physical ternary stretch.")
    if stretch != "physical" and not 0 <= lower_percentile < upper_percentile <= 100:
        raise ValueError("Ternary percentiles must satisfy 0 <= lower < upper <= 100.")
    if stretch == "physical":
        limits = np.asarray(limits, dtype=float)
        if limits.shape != (3, 2) or not np.isfinite(limits).all() or np.any(limits[:, 1] <= limits[:, 0]):
            raise ValueError("Enter finite increasing physical limits for each of K, eTh and eU.")
    channels = np.full_like(values, np.nan)
    if not valid.any():
        return channels
    for i, band in enumerate(values):
        samples = band[valid]
        lo, hi = limits[i] if stretch == "physical" else np.percentile(
            samples, (lower_percentile, upper_percentile),
        )
        scaled = np.zeros(samples.shape)
        if hi > lo and stretch == "equalized":
            # CDF on the percentile-trimmed population; clipped tails map to 0/1.
            levels, counts = np.unique(np.clip(samples, lo, hi), return_counts=True)
            cdf = counts.cumsum() - counts[0]
            if cdf[-1]:
                scaled = np.interp(samples, levels, cdf / cdf[-1])
        elif hi > lo:
            scaled = np.clip((samples - lo) / (hi - lo), 0, 1)
        channels[i, valid] = scaled
    if normalize:
        total = channels.sum(axis=0)
        np.divide(channels, total, out=channels, where=total > 0)
    return np.rint(channels * 255.0)


def write_ternary_geotiff(path, rgb, transform, crs, attach_history):
    """Write byte RGBA with real alpha, preserving valid zero intensities."""
    from . import provenance

    valid = np.isfinite(rgb).all(axis=0)
    if not valid.any():
        raise ValueError("The ternary requires common finite K, eTh and eU cells.")
    bands = np.empty((4, *valid.shape), dtype=np.uint8)
    bands[:3] = np.where(valid, rgb, 0)
    bands[3] = valid * 255
    names = ("K (red)", "eTh (green)", "eU (blue)", "Survey support (alpha)")
    rows, columns = valid.shape
    try:
        from osgeo import gdal, osr
    except ImportError:
        import rasterio
        from affine import Affine
        from rasterio.enums import ColorInterp

        with rasterio.open(
            path, "w", driver="GTiff", width=columns, height=rows, count=4,
            dtype="uint8", crs=crs, transform=Affine.from_gdal(*transform),
            photometric="RGB", alpha="YES", compress="deflate", tiled=True,
        ) as dataset:
            dataset.write(bands)
            dataset.colorinterp = (ColorInterp.red, ColorInterp.green, ColorInterp.blue, ColorInterp.alpha)
            dataset.descriptions = names
            history = attach_history(None, bands)
            dataset.update_tags(ns=provenance.DOMAIN, **provenance.metadata(history))
        provenance.write_sidecar(path, history)
    else:
        dataset = gdal.GetDriverByName("GTiff").Create(
            str(path), columns, rows, 4, gdal.GDT_Byte,
            options=["PHOTOMETRIC=RGB", "ALPHA=YES", "COMPRESS=DEFLATE", "TILED=YES"],
        )
        if dataset is None:
            raise OSError("Could not create the ternary GeoTIFF.")
        if crs:
            reference = osr.SpatialReference()
            reference.SetFromUserInput(crs)
            dataset.SetProjection(reference.ExportToWkt())
        dataset.SetGeoTransform(transform)
        for index, (name, values, color) in enumerate(zip(
            names, bands, (gdal.GCI_RedBand, gdal.GCI_GreenBand, gdal.GCI_BlueBand, gdal.GCI_AlphaBand),
        ), 1):
            band = dataset.GetRasterBand(index)
            band.SetColorInterpretation(color)
            band.SetDescription(name)
            band.WriteArray(values)
        band = None
        history = attach_history(dataset, bands)
        if history is not None:
            provenance.write_gdal_history(dataset, path, history)
        dataset.FlushCache()
        dataset = None
    return int(valid.sum())


def dead_time_correction(count_rate, dead_time_seconds):
    """Apply the non-paralyzable detector dead-time correction."""
    observed = np.asarray(count_rate, dtype=np.float64)
    return observed * dead_time_factor(observed, dead_time_seconds)


def dead_time_factor(total_rate, dead_time_seconds):
    """Correction factor shared by all windows of the same detector."""
    observed = np.asarray(total_rate, dtype=np.float64)
    dead_time = float(dead_time_seconds)
    if not np.isfinite(dead_time) or dead_time < 0:
        raise ValueError("Dead time must be finite and nonnegative in seconds.")
    if np.isinf(observed).any() or np.any(observed < 0):
        raise ValueError("Detector total rate must be nonnegative, finite or NaN.")
    denominator = 1.0 - dead_time * observed
    if np.any(np.isfinite(observed) & (denominator <= 0.0)):
        raise ValueError("dead time and count rate produce a non-positive denominator")
    return 1.0 / denominator


def background_correction(count_rate, aircraft=0.0, cosmic=0.0, radon=0.0):
    """Subtract explicitly supplied aircraft, cosmic and atmospheric backgrounds."""
    from ._array_contract import as_array

    observed, instrument, space, atmosphere = np.broadcast_arrays(
        *[as_array(v, float) for v in (count_rate, aircraft, cosmic, radon)]
    )
    if any(np.isinf(v).any() for v in (observed, instrument, space, atmosphere)):
        raise ValueError("Background channels must be finite or explicit NaN")
    return observed - instrument - space - atmosphere


def height_attenuation_correction(
    count_rate, survey_height, reference_height, attenuation_coefficient
):
    """Normalize count rate to a reference clearance using exponential attenuation."""
    count_rate, survey_height = np.broadcast_arrays(
        np.asarray(count_rate, dtype=np.float64),
        np.asarray(survey_height, dtype=np.float64),
    )
    return count_rate * np.exp(
        float(attenuation_coefficient)
        * (survey_height - float(reference_height))
    )


def sensitivity_calibration(corrected_count_rate, sensitivity, offset=0.0):
    """Convert corrected count rate to concentration with survey calibration."""
    sensitivity = float(sensitivity)
    if not np.isfinite(sensitivity) or sensitivity <= 0.0:
        raise ValueError("sensitivity must be positive")
    return (np.asarray(corrected_count_rate, dtype=np.float64) - float(offset)) / sensitivity


def spectral_unmix(observed_k, observed_u, observed_th, cross_talk):
    """Solve a user-supplied 3x3 window-response system for true channel rates."""
    matrix = np.asarray(cross_talk, dtype=np.float64)
    if matrix.shape[-2:] != (3, 3) or not np.all(np.isfinite(matrix)):
        raise ValueError("window response matrix must be finite and 3x3")
    if np.any(np.linalg.cond(matrix) > 1e10):
        raise ValueError("window response matrix is singular or ill-conditioned")
    k, u, th = np.broadcast_arrays(
        np.asarray(observed_k, dtype=np.float64),
        np.asarray(observed_u, dtype=np.float64),
        np.asarray(observed_th, dtype=np.float64),
    )
    flat = np.stack((k.ravel(), u.ravel(), th.ravel()))
    result = np.full_like(flat, np.nan)
    valid = np.all(np.isfinite(flat), axis=0)
    if matrix.ndim == 2:
        result[:, valid] = np.linalg.solve(matrix, flat[:, valid])
    else:
        matrices = np.broadcast_to(matrix, k.shape + (3, 3)).reshape(-1, 3, 3)
        result[:, valid] = np.linalg.solve(matrices[valid], flat[:, valid].T[..., None])[..., 0].T
    return result.reshape((3,) + k.shape)


def strip_airborne_windows(k, u, th, *, alpha, beta, gamma, a=0, b=0, g=0,
                           height_m=0, gradients=IAEA_STRIPPING_GRADIENTS):
    """Solve the airborne response in K/U/Th order (IAEA 5.11).

    Alpha is Th into U, beta Th into K, gamma U into K. Reverse
    terms a, b and g are U into Th, K into Th and K into U.
    """
    height = np.asarray(height_m, float)
    if np.any(height < 0) or np.isinf(height).any():
        raise ValueError("Stripping height must be nonnegative in metres.")
    slope_a, slope_b, slope_g = gradients
    matrix = np.zeros(height.shape + (3, 3))
    h = np.where(np.isfinite(height), height, 0)
    matrix[..., 0, :] = np.stack((np.ones_like(h), gamma + h * slope_g, beta + h * slope_b), axis=-1)
    matrix[..., 1, 0], matrix[..., 1, 1], matrix[..., 1, 2] = g, 1, alpha + h * slope_a
    matrix[..., 2, :] = (b, a, 1)
    return spectral_unmix(np.where(np.isfinite(height), k, np.nan), u, th, matrix)


def upward_radon_proxy(upward_u, downward_u, downward_th, *, a1, a2, au, ath, bu=0, bth=0):
    """Return radon contribution in downward U cps from filtered windows.

    Terms follow the upward-detector balance in DB413TR section 5.2.
    Inputs have already been corrected for aircraft and cosmic background.
    """
    determinant = au - a1 - a2 * ath
    if not np.isfinite(determinant) or abs(determinant) <= 1e-8 * max(1, abs(au)):
        raise ValueError("Upward detector calibration cannot distinguish radon.")
    return (upward_u - a1 * downward_u - a2 * (downward_th - bth) - bu) / determinant


def channel_qc(values, expected_minimum=0.0):
    """Return JSON-serializable quality indicators for one radiometric channel."""
    values = np.asarray(values, dtype=np.float64)
    finite = np.isfinite(values)
    finite_values = values[finite]
    result = {
        "cells": int(values.size),
        "finite_cells": int(finite.sum()),
        "missing_cells": int((~finite).sum()),
        "negative_cells": int(np.sum(finite_values < float(expected_minimum))),
    }
    if finite_values.size:
        result.update(
            minimum=float(np.min(finite_values)),
            maximum=float(np.max(finite_values)),
            mean=float(np.mean(finite_values)),
            standard_deviation=float(np.std(finite_values)),
            p02=float(np.percentile(finite_values, 2.0)),
            median=float(np.median(finite_values)),
            p98=float(np.percentile(finite_values, 98.0)),
        )
    return result


def median_mad_despike(values, radius=1, threshold=5.0):
    """Replace isolated local outliers using a median/MAD decision rule."""
    from scipy.ndimage import median_filter

    values = np.asarray(values, dtype=np.float64)
    radius = int(radius)
    threshold = float(threshold)
    if radius < 1:
        raise ValueError("despike radius must be at least one cell")
    if threshold <= 0.0:
        raise ValueError("despike threshold must be positive")
    finite = np.isfinite(values)
    if not finite.any():
        return values.copy(), np.zeros(values.shape, dtype=bool)
    filled = values.copy()
    filled[~finite] = float(np.nanmedian(values))
    size = 2 * radius + 1
    local_median = median_filter(filled, size=size, mode="reflect")
    deviation = np.abs(filled - local_median)
    local_mad = median_filter(deviation, size=size, mode="reflect")
    robust_scale = 1.4826 * local_mad
    positive_scale = robust_scale[finite & (robust_scale > 0.0)]
    fallback = float(np.median(positive_scale)) if positive_scale.size else 0.0
    numerical_floor = np.finfo(np.float64).eps * np.maximum(np.abs(local_median), 1.0)
    effective_scale = np.where(
        robust_scale > 0.0,
        robust_scale,
        max(fallback, 0.0) + numerical_floor,
    )
    spikes = finite & (deviation > threshold * effective_scale)
    result = values.copy()
    result[spikes] = local_median[spikes]
    return result, spikes


def correct_survey_record(
    raw, total_count, dead_time, backgrounds, response,
    height, reference_height, attenuation, sensitivities,
):
    """Reduce one K/U/Th record from cps to concentrations and dose rate.

    Dead time is in seconds, heights in metres and attenuation in inverse
    metres. Output is three corrected count rates, K in percent, eU/eTh in
    ppm and terrestrial dose rate in nGy/h. None for height disables height
    correction. Return the record and a flag for finite outputs.
    """
    if dead_time > 0.0:
        counts = np.asarray(raw) * dead_time_factor(total_count, dead_time)
    else:
        counts = np.asarray(raw, dtype=np.float64)
    counts = np.asarray(
        [background_correction([value], background)[0] for value, background in zip(counts, backgrounds)]
    )
    counts = spectral_unmix(
        [counts[0]], [counts[1]], [counts[2]], response
    )[:, 0]
    if height is not None:
        counts = np.asarray(
            [height_attenuation_correction([value], [height], reference_height, coefficient)[0] for value, coefficient in zip(counts, attenuation)]
        )
    concentrations = np.asarray(
        [sensitivity_calibration([value], sensitivity)[0] for value, sensitivity in zip(counts, sensitivities)]
    )
    dose = terrestrial_dose_rate(
        [concentrations[0]], [concentrations[1]], [concentrations[2]]
    )[0]
    values = [*counts.tolist(), *concentrations.tolist(), float(dose)]
    valid = bool(np.all(np.isfinite(values)))
    return values, valid
