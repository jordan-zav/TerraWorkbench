"""Directional illumination and first vertical derivative on a common footprint."""

import numpy as np

from .grid_lattice import explicit_axes, grid_crs
from .microlevel import directional_stripe_ratio
from .spectral import finish_fft_grid, frequency_grid, nearest_fill_workspace, prepare_fft_grid
from .survey_spacing_advice import traverse_profiles


def raster_hillshade(values, dx, dy, azimuth_deg, altitude_deg):
    """Illuminate a north-up raster whose rows increase southward."""
    if not np.isfinite((dx, dy)).all() or dx <= 0 or dy <= 0:
        raise ValueError("Cell sizes must be finite and positive")
    gx, gy = [
        np.gradient(values, spacing, axis=axis) if values.shape[axis] > 1 else np.zeros_like(values)
        for axis, spacing in ((1, dx), (0, dy))
    ]
    azimuth, altitude = np.deg2rad([azimuth_deg, altitude_deg])
    # Scalar math matches the existing Desktop display calculation.
    from math import cos, sin

    light = gx * (-sin(azimuth) * cos(altitude))
    light += gy * (cos(azimuth) * cos(altitude))
    light += sin(altitude)
    np.square(gx, out=gx)
    np.square(gy, out=gy)
    gx += gy
    gx += 1
    np.sqrt(gx, out=gx)
    light /= gx
    np.copyto(light, sin(altitude), where=np.isnan(light))
    return np.clip(light, 0, 1, out=light)


def review_grid(values, x_axis, y_axis, *, crs, unit, xy, tracks, azimuth=None, traces=False,
                height_scale=None, relief_percentile=50., wavelengths=None, taper_distance=None,
                detrend_order=1, padding_percent=25., taper_percent=100., hillshade=raster_hillshade, crs_backend=None):
    """Return along-flight and cross-flight lighting plus upward-positive 1VD.

    Relief exaggeration converts field units to metres for display. By default
    the median horizontal gradient becomes a 45 degree slope, which keeps the
    texture of quiet areas visible beside strong anomalies. A lower relief
    percentile favours quiet areas and a higher one favours strong anomalies.
    Both illuminations share the exaggeration so their textures are comparable.
    """
    crs = grid_crs(crs, crs_backend)
    if not crs.is_projected or not crs.metres:
        raise ValueError("Grid review requires a projected metre CRS.")
    gx, gy = explicit_axes(x_axis, y_axis)
    values = np.asarray(values, float)
    valid = np.isfinite(values)
    if values.shape != (len(gy), len(gx)) or not valid.any():
        raise ValueError("The raster must match its axes and contain valid cells.")
    if height_scale is not None and (not np.isfinite(height_scale) or height_scale <= 0):
        raise ValueError("Relief exaggeration must be positive.")
    if not 0 < relief_percentile <= 100:
        raise ValueError("The relief percentile must lie between 0 and 100.")
    xy = np.asarray(xy, float)
    tracks = [np.asarray(track, int) for track in tracks]
    if xy.ndim != 2 or xy.shape[1] != 2 or any((t < 0).any() or (t >= len(xy)).any() for t in tracks):
        raise ValueError("Review traces must index the survey coordinates.")
    profiles = traverse_profiles(xy, tracks, azimuth)
    if not profiles:
        raise ValueError("At least one finite production traverse is required.")
    if azimuth is None:
        axis = np.sum([xy[rows[-1]] - xy[rows[0]] for rows, *_ in profiles], axis=0)
        azimuth = np.degrees(np.arctan2(axis[0], axis[1])) % 180.
    if not np.isfinite(azimuth):
        raise ValueError("The flight azimuth must be finite.")
    dx, dy = gx[1] - gx[0], gy[1] - gy[0]
    azimuth = float(azimuth % 360.)
    along, across = azimuth, (azimuth + 90.) % 360.
    filled = nearest_fill_workspace(values)
    if height_scale is None:
        slope = np.percentile(np.hypot(*np.gradient(filled, dy, dx))[valid], relief_percentile)
        height_scale = 1. / slope if slope > 0 else 1.
    filled = filled * height_scale
    prepared, state = prepare_fft_grid(values, detrend_order, padding_percent, taper_percent)
    _, _, radial = frequency_grid(prepared.shape, dy, dx)
    derivative = finish_fft_grid(np.fft.ifft2(np.fft.fft2(prepared) * radial).real, state, False)
    ratio = None
    if wavelengths is not None:
        if taper_distance is None:
            raise ValueError("Specify the spectral taper distance for the stripe ratio.")
        ratio = directional_stripe_ratio(values, dx, dy, azimuth, wavelengths=wavelengths,
                                         taper_distance=taper_distance)
    plotted = [xy[track] for track in tracks] if traces else []
    return dict(
        x_axis=gx, y_axis=gy, crs=crs.to_string(), unit=unit, azimuth=azimuth, height_scale=float(height_scale),
        along_azimuth=along, across_azimuth=across,
        along=np.where(valid, hillshade(filled[::-1], dx, dy, along, 45.)[::-1], np.nan),
        across=np.where(valid, hillshade(filled[::-1], dx, dy, across, 45.)[::-1], np.nan),
        vertical=derivative, traces=plotted, stripe_ratio=ratio, wavelengths=wavelengths,
        cells_used=int(valid.sum()), cells_available=values.size, profiles_used=len(profiles),
        profiles_available=len(tracks),
        azimuth_samples_used=sum(len(rows) for rows, *_ in profiles),
        azimuth_samples_available=sum(map(len, tracks)),
    )
