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
