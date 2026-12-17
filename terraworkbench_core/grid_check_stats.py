"""Shared residual summaries and geographic sectors for grid checks."""

import numpy as np


def residual_stats(residual, available, reference=None):
    """Summarize signed residuals and the largest 1% contribution to RMS²."""
    residual = np.asarray(residual, float)
    n = len(residual)
    result = dict(used=n, available=int(available), rms=None, median_absolute=None,
                  bias=None, deviation=None, percentiles=None, worst_count=0,
                  worst_squared_percent=None)
    if n:
        squared = residual ** 2
        worst = max(1, int(np.ceil(n * .01)))
        energy = squared.sum()
        result.update(
            rms=float(np.sqrt(squared.mean())),
            median_absolute=float(np.median(np.abs(residual))),
            bias=float(residual.mean()), deviation=float(residual.std()),
            percentiles=dict(zip(("p05", "p50", "p95"), np.percentile(residual, [5, 50, 95]).tolist())),
            worst_count=worst,
            worst_squared_percent=float(100 * np.partition(squared, n-worst)[-worst:].sum() / energy)
            if energy else 0.,
        )
    if reference is not None:
        scale = float(np.std(reference)) if n else 0.
        result["reference_deviation"] = scale if n else None
        result["rms_percent"] = 100 * result["rms"] / scale if scale else None
    return result


def point_sectors(xy, sectors):
    """Return membership in named polygons (coordinate rings or GeoJSON geometry)."""
    from shapely import intersects_xy
    from shapely.geometry import Polygon, shape

    for name, polygon in (sectors or {}).items():
        geometry = shape(polygon) if isinstance(polygon, dict) else Polygon(polygon)
        if geometry.geom_type not in {"Polygon", "MultiPolygon"} or not geometry.is_valid or geometry.is_empty:
            raise ValueError(f"Invalid sector polygon: {name}")
        yield name, intersects_xy(geometry, xy[:, 0], xy[:, 1])


PARAMETER_REUSE = (
    "If these data are used to choose settings, they cannot assess that choice. "
    "Use nested validation with independent outer lines."
)
