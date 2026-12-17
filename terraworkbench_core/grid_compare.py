"""Align potential-field rasters onto explicit cell centres and compare them."""

import numpy as np

from .grid_check_stats import PARAMETER_REUSE, point_sectors, residual_stats
from .grid_lattice import explicit_axes, grid_crs, sample_grid


COMPARISON_NOTE = "The difference does not say which of the two grids is correct."


def compare_grids(first, second, x_axis, y_axis, *, crs, threshold=None,
                  line_check=None, method=None, sectors=None, crs_backend=None):
    """Measure first minus second on a caller-declared lattice, with strict NoData support.

    Each source provides values, cell-centre axes, CRS and field unit. Units and
    CRS must match. A line-check threshold uses the named method's field RMS.
    """
    crs = grid_crs(crs, crs_backend)
    if not crs.is_projected:
        raise ValueError("Grid comparison requires a projected CRS.")
    gx, gy = explicit_axes(x_axis, y_axis)
    if len(gx) * len(gy) > 4_000_000:
        raise ValueError("The common lattice exceeds four million cells.")
    xx, yy = np.meshgrid(gx, gy)
    xy = np.column_stack((xx.ravel(), yy.ravel()))
    unit = str(first.get("unit") or "").strip()
    if not unit or str(second.get("unit") or "").strip() != unit:
        raise ValueError("Both grids need the same declared field unit.")
    aligned = []
    for source in (first, second):
        if not crs.equals(grid_crs(source["crs"], crs_backend)):
            raise ValueError("Grid CRS differ. Reproject explicitly before comparing.")
        sx, sy = explicit_axes(source["x_axis"], source["y_axis"])
        aligned.append(sample_grid(sx, sy, source["values"], xy))
    if line_check is not None:
        if threshold is not None or not method:
            raise ValueError("Provide either a threshold or a named line-check method.")
        if line_check["unit"] != unit or not crs.equals(grid_crs(line_check["crs"], crs_backend)):
            raise ValueError("The line-check threshold needs the same CRS and unit as the grids.")
        threshold = line_check["results"][method]["field"]["rms"]
    if threshold is None or not np.isfinite(threshold) or threshold < 0:
        raise ValueError("A finite nonnegative threshold is required.")
    a, b = aligned
    common = np.isfinite(a) & np.isfinite(b)
    residual = a - b

    def summarize(selection):
        available = int(selection.sum())
        chosen = common & selection
        stats = residual_stats(residual[chosen], available)
        stats.update(first_used=int((selection & np.isfinite(a)).sum()),
                     second_used=int((selection & np.isfinite(b)).sum()),
                     above_threshold=int((np.abs(residual[chosen]) > threshold).sum()))
        if stats["used"]:
            stats["centered_median_absolute"] = float(np.median(np.abs(residual[chosen] - stats["bias"])))
        return stats

    return dict(
        crs=crs.to_string(), unit=unit, threshold=float(threshold), threshold_method=method,
        x_axis=gx, y_axis=gy, total=summarize(np.ones(len(xy), bool)),
        sectors={name: summarize(mask) for name, mask in point_sectors(xy, sectors)},
        difference=residual.reshape(xx.shape),
        disagreement=np.where(common, np.abs(residual) > threshold, np.nan).reshape(xx.shape),
        parameter_note=PARAMETER_REUSE, interpretation=COMPARISON_NOTE,
    )
