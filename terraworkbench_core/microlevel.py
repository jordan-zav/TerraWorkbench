"""Directional frequency-domain microleveling helpers."""

from __future__ import annotations

import numpy as np


ACROSS_SPACING_FACTOR = 3.75
ALONG_SPACING_FACTOR = 12.5
FALLBACK_WAVELENGTHS_M = (750.0, 2500.0)


def suggest_microlevel_wavelengths(line_spacing_m):
    """Starting across/along wavelengths in metres scaled by the traverse spacing.

    The factors reproduce the 750 x 2500 m setting that removed 90 % of the
    line stripes on the 200 m synthetic survey while keeping 92-98 % of the peak
    of 300-1200 m anomalies. Values are rounded to 50 m; an unknown spacing
    falls back to that setting. They are starting points to review, not a fit.
    """
    try:
        spacing = float(line_spacing_m)
    except (TypeError, ValueError):
        return FALLBACK_WAVELENGTHS_M
    if not np.isfinite(spacing) or spacing <= 0:
        return FALLBACK_WAVELENGTHS_M

    def rounded(value):
        return max(50.0, round(value / 50.0) * 50.0)

    return rounded(ACROSS_SPACING_FACTOR * spacing), rounded(ALONG_SPACING_FACTOR * spacing)


def microlevel_grid(values, dx, dy, line_azimuth, across_wavelength, along_wavelength):
    """Return corrected grid and estimated line-corrugation component.

    Pixel sizes and wavelengths are in metres.
    Azimuth is in degrees clockwise from north. The correction isolates wavelengths shorter
    than ``across_wavelength`` across flight lines while retaining wavelengths
    longer than ``along_wavelength`` along them.
    """
    data = np.asarray(values, dtype=float)
    if data.ndim != 2 or min(data.shape) < 2:
        raise ValueError("Microleveling requires a two-dimensional grid.")
    if not np.isfinite(data).all():
        raise ValueError("Microleveling requires a complete finite grid.")
    if min(abs(dx), abs(dy), across_wavelength, along_wavelength) <= 0.0:
        raise ValueError("Pixel sizes and wavelengths must be positive.")
    ky = np.fft.fftfreq(data.shape[0], d=abs(dy))
    kx = np.fft.fftfreq(data.shape[1], d=abs(dx))
    grid_kx, grid_ky = np.meshgrid(kx, ky)
    azimuth = np.deg2rad(float(line_azimuth))
    # Unit vectors: along line (sin az, cos az), across (cos az, -sin az).
    k_along = grid_kx * np.sin(azimuth) + grid_ky * np.cos(azimuth)
    k_across = grid_kx * np.cos(azimuth) - grid_ky * np.sin(azimuth)
    across_cutoff = 1.0 / float(across_wavelength)
    along_cutoff = 1.0 / float(along_wavelength)
    high_across = 1.0 - np.exp(-0.5 * (np.abs(k_across) / across_cutoff) ** 4)
    low_along = np.exp(-0.5 * (np.abs(k_along) / along_cutoff) ** 2)
    transfer = high_across * low_along
    correction = np.fft.ifft2(np.fft.fft2(data - np.mean(data)) * transfer).real
    return data - correction, correction


def correction_rms(correction):
    """Return RMS of the corrugation grid in the original field units."""
    return float(np.sqrt(np.mean(correction**2)))


def stripe_rms(values, dx, dy, azimuth, *, across_wavelengths=(150., 750.),
               minimum_along_wavelength=2500., taper_distance=750.):
    """RMS in a directional frequency band, in the input grid's units.

    Rows increase northward. A cosine taper at the external boundary and
    around NoData limits leakage. Normalize by squared taper weights so
    a full-coverage sinusoid is measured in physical units.
    """
    from scipy.ndimage import distance_transform_edt

    data = np.asarray(values, dtype=float)
    shortest, longest = across_wavelengths
    if (data.ndim != 2 or min(data.shape) < 2
            or not np.isfinite([dx, dy, azimuth, shortest, longest,
                                minimum_along_wavelength, taper_distance]).all()
            or min(dx, dy, shortest, minimum_along_wavelength, taper_distance) <= 0
            or longest <= shortest):
        raise ValueError("Invalid grid or directional band for stripe RMS.")
    valid = np.isfinite(data)
    if not valid.any():
        raise ValueError("Stripe RMS requires finite grid cells.")
    distance = distance_transform_edt(np.pad(valid, 1), sampling=(dy, dx))[1:-1, 1:-1]
    taper = np.sin(np.pi / 2 * np.minimum(distance / taper_distance, 1)) ** 2
    mean = np.average(data[valid], weights=taper[valid])
    east = np.fft.rfftfreq(data.shape[1], d=dx)[None, :]
    north = np.fft.fftfreq(data.shape[0], d=dy)[:, None]
    angle = np.deg2rad(azimuth)
    along = east * np.sin(angle) + north * np.cos(angle)
    across = np.abs(east * np.cos(angle) - north * np.sin(angle))
    band = ((across >= 1 / longest) & (across <= 1 / shortest)
            & (np.abs(along) <= 1 / minimum_along_wavelength))
    spectrum = np.fft.rfft2(np.where(valid, data - mean, 0) * taper)
    filtered = np.fft.irfft2(spectrum * band, s=data.shape)
    return float(np.sqrt(np.sum(filtered**2) / np.sum(taper**2)))


def suggest_microlevel_controls(correction, line_spacing_m=None, crossover_rms=None, *, line_ids=None):
    """Propose a maximum correction and longitudinal FWHM in survey units and metres.

    Use the 75th percentile of absolute per-line median corrugations when
    line IDs are available, or absolute raster corrugation otherwise. Limit
    it to the post-leveling crossover RMS when available. Use twice the
    median traverse spacing for smoothing, or 500 m if it is unknown.
    """
    candidate = np.asarray(correction, dtype=float)
    if line_ids is not None:
        from .gridding_methods import _line_groups
        if candidate.ndim != 1 or np.shape(line_ids) != candidate.shape:
            raise ValueError("Line IDs must match the correction samples.")
        medians = []
        for indices in _line_groups(line_ids):
            profile = candidate[indices]
            valid = np.isfinite(profile)
            if valid.any():
                medians.append(np.median(profile[valid]))
        candidate = np.asarray(medians)
    finite = candidate[np.isfinite(candidate)]
    limit = float(np.percentile(abs(finite), 75)) if len(finite) else 0.
    if crossover_rms is not None and np.isfinite(crossover_rms) and crossover_rms >= 0:
        limit = min(limit, float(crossover_rms))
    width = 500.
    if line_spacing_m is not None and np.isfinite(line_spacing_m) and line_spacing_m > 0:
        width = 2. * line_spacing_m
    return limit, width


def _correction_details(raw, applied, cap, crossover_rms):
    valid = np.isfinite(raw) & np.isfinite(applied)
    energy = float(np.mean(applied[valid]**2)) if valid.any() else 0.
    peak = float(np.max(abs(applied[valid]))) if valid.any() else 0.
    return {
        "maximum_correction": cap,
        "capped_percent": float(100 * np.mean(abs(raw[valid]) > cap)) if valid.any() else 0.,
        "correction_mean_square": energy,
        "correction_rms": float(np.sqrt(energy)),
        "correction_peak": peak,
        "crossover_rms": crossover_rms,
        "exceeds_crossover_rms": bool(crossover_rms is not None and peak > crossover_rms),
    }


def _limited_correction(raw, maximum_correction, along_smoothing, spacing, crossover_rms, *, line_ids=None):
    if crossover_rms is not None and (not np.isfinite(crossover_rms) or crossover_rms < 0):
        raise ValueError("Crossover RMS must be finite and non-negative.")
    candidate = raw if maximum_correction is None else []
    proposed, width = suggest_microlevel_controls(
        candidate, spacing, crossover_rms, line_ids=line_ids if maximum_correction is None else None,
    )
    cap = proposed if maximum_correction is None else float(maximum_correction)
    smoothing = width if along_smoothing is None else float(along_smoothing)
    if not np.isfinite([cap, smoothing]).all() or min(cap, smoothing) < 0:
        raise ValueError("Maximum correction and along-line smoothing must be finite and non-negative.")
    return np.clip(raw, -cap, cap), cap, smoothing


def limit_profile_correction(correction, x, y, line_ids, *, maximum_correction=None,
                             along_smoothing=None, line_spacing_m=None, crossover_rms=None,
                             canceled=None):
    """Cap correction and smooth it along acquisition profiles, splitting gaps.

    Maximum correction is in field units. Smoothing is Gaussian FWHM in
    metres. None uses the data-based proposals. Return the applied correction
    and diagnostics over finite samples, including mean square in field units².
    """
    from scipy.ndimage import gaussian_filter1d
    from .gridding_methods import _line_groups

    raw, x, y = (np.asarray(array, dtype=float) for array in (correction, x, y))
    if raw.ndim != 1 or any(a.shape != raw.shape for a in (x, y, np.asarray(line_ids))):
        raise ValueError("Correction, coordinates and line IDs must have the same one-dimensional shape.")
    applied, cap, width = _limited_correction(raw, maximum_correction, along_smoothing,
                                             line_spacing_m, crossover_rms, line_ids=line_ids)
    if width:
        for group in _line_groups(line_ids):
            if canceled and canceled():
                raise InterruptedError("Processing canceled.")
            distance = np.hypot(np.diff(x[group]), np.diff(y[group]))
            positive = distance[np.isfinite(distance) & (distance > 0)]
            if not len(positive):
                continue
            step = np.median(positive)
            valid = np.isfinite(applied[group]) & np.isfinite(x[group]) & np.isfinite(y[group])
            breaks = np.flatnonzero(~valid[:-1] | ~valid[1:] | (distance > 5 * step)) + 1
            for segment in np.split(group, breaks):
                if len(segment) < 2:
                    continue
                length = np.r_[0., np.cumsum(np.hypot(np.diff(x[segment]), np.diff(y[segment])))]
                if length[-1] <= 0:
                    continue
                # At most 32 samples per FWHM, with bounded temporary arrays.
                count = max(2, int(np.ceil(length[-1] / max(step, width / 32))) + 1)
                axis = np.linspace(0., length[-1], count)
                sampled = np.interp(axis, length, applied[segment])
                sigma = width / (2.35482 * (axis[1] - axis[0]))
                # For windows much longer than a segment, the truncated kernel
                # reaches both boundaries. Cap its storage while preserving sigma.
                smoothed = gaussian_filter1d(sampled, sigma, mode="nearest",
                                             truncate=min(4., 4 * count / sigma))
                applied[segment] = np.interp(length, axis, smoothed)
    np.clip(applied, -cap, cap, out=applied)
    details = _correction_details(raw, applied, cap, crossover_rms)
    return applied, {**details, "along_smoothing": width}


def limit_grid_correction(correction, dx, dy, azimuth, *, maximum_correction=None,
                          along_smoothing=None, crossover_rms=None, canceled=None):
    """Cap and Gaussian-smooth a correction raster along the traverse azimuth.

    Rows and columns follow the signs of dy and dx. Return the applied
    correction and the same diagnostics as limit_profile_correction.
    """
    from math import ceil
    from scipy.ndimage import map_coordinates

    raw = np.asarray(correction, dtype=float)
    if raw.ndim != 2 or not np.isfinite([dx, dy, azimuth]).all() or min(abs(dx), abs(dy)) <= 0:
        raise ValueError("Expected a two-dimensional correction and finite nonzero pixel sizes.")
    applied, cap, width = _limited_correction(raw, maximum_correction, along_smoothing,
                                             None, crossover_rms)
    if width:
        az = np.deg2rad(azimuth)
        sigma = width / 2.35482
        count = max(1, min(32, ceil(4 * sigma / min(abs(dx), abs(dy)))))
        shifts = np.linspace(-4, 4, 2 * count + 1)
        weights = np.exp(-.5 * shifts**2)
        weights /= weights.sum()
        filtered = np.empty_like(applied)
        for start in range(0, applied.size, 65536):
            if canceled and canceled():
                raise InterruptedError("Processing canceled.")
            indices = np.arange(start, min(start + 65536, applied.size))
            rows, cols = np.divmod(indices, applied.shape[1])
            block = np.zeros(len(indices))
            support = np.zeros(len(indices))
            for shift, weight in zip(shifts, weights):
                sampled = map_coordinates(
                    applied, [rows + shift * sigma * np.cos(az) / dy,
                              cols + shift * sigma * np.sin(az) / dx], order=1,
                    mode="nearest", prefilter=False,
                )
                valid = np.isfinite(sampled)
                block[valid] += weight * sampled[valid]
                support[valid] += weight
            filtered.flat[indices] = np.divide(block, support, out=np.full(len(block), np.nan),
                                               where=support > 0)
        applied = np.where(np.isfinite(raw), filtered, np.nan)
    np.clip(applied, -cap, cap, out=applied)
    details = _correction_details(raw, applied, cap, crossover_rms)
    return applied, {**details, "along_smoothing": width}


def directional_stripe_ratio(values, dx, dy, azimuth, *, wavelengths, taper_distance,
                             sector_half_width=4., adjacent=(12., 28.), derivative_order=1):
    """Compare mean spectral power across flight lines with neighboring sectors.

    Rows increase northward. Distances and wavelengths use the same units.
    The inner sector is perpendicular to the traverse azimuth. A ratio near
    one indicates comparable power per Fourier bin. Return NaN if either
    sector is unresolved or the reference power is zero.
    """
    from scipy.ndimage import distance_transform_edt

    z = np.asarray(values, dtype=float)
    lo, hi = wavelengths
    inner, outer = adjacent
    if (z.ndim != 2 or min(z.shape) < 2 or
            not np.isfinite([dx, dy, azimuth, lo, hi, taper_distance, sector_half_width,
                             inner, outer, derivative_order]).all() or
            min(dx, dy, lo, taper_distance) <= 0 or hi <= lo or
            not 0 < sector_half_width <= inner < outer <= 90 or derivative_order < 0):
        raise ValueError("Invalid grid or frequency sectors for directional striping.")
    valid = np.isfinite(z)
    if not valid.any():
        return np.nan
    distance = distance_transform_edt(np.pad(valid, 1), sampling=(dy, dx))[1:-1, 1:-1]
    taper = np.sin(.5 * np.pi * np.minimum(distance / taper_distance, 1))**2
    mean = np.average(z[valid], weights=taper[valid])
    power = abs(np.fft.fft2(np.where(valid, z - mean, 0.) * taper))**2
    east = np.fft.fftfreq(z.shape[1], dx)[None, :]
    north = np.fft.fftfreq(z.shape[0], dy)[:, None]
    k = np.hypot(east, north)
    bearing = np.rad2deg(np.arctan2(east, north))
    angle = abs((bearing - azimuth) % 180 - 90)
    band = (k > 1 / hi) & (k < 1 / lo)
    central = band & (angle < sector_half_width)
    neighbors = band & (angle > inner) & (angle < outer)
    if not central.any() or not neighbors.any():
        return np.nan
    power *= k**(2 * derivative_order)
    reference = power[neighbors].mean()
    return float(power[central].mean() / reference) if reference > 0 else np.nan
