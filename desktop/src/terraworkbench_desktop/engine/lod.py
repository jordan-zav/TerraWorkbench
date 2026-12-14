"""Vectorized viewport selection. Returned row keys refer to original samples."""

from threading import Lock

import numpy as np
from scipy.spatial import cKDTree

from ..contracts import ProfileEnvelope

Bounds = tuple[float, float, float, float]


def _pixel(
    values: np.ndarray, low: float, high: float, width: int, *, copy: bool = True,
) -> np.ndarray:
    if high == low:
        return np.zeros(values.size, dtype=np.intp)
    scaled = values.astype(np.result_type(values.dtype, np.float64), copy=copy)
    scaled -= low
    scaled *= width / (high - low)
    pixels = scaled.astype(np.intp)
    return np.minimum(pixels, width - 1, out=pixels)


def _minmax_indices(
    y: np.ndarray, change: np.ndarray, finite: np.ndarray, sparse: bool,
) -> np.ndarray:
    starts = np.r_[0, np.flatnonzero(change) + 1]
    ends = np.r_[starts[1:] - 1, y.size - 1]
    valid = np.flatnonzero(finite[starts])
    # Broadcast each bin's extrema back to the bin and pick the first tie.
    # A single NaN separator is enough to break each real gap.
    lengths = ends - starts + 1
    sample = np.arange(y.size)
    keep = np.zeros(y.size, dtype=bool)
    if not sparse:
        keep[starts] = True
        keep[ends[valid]] = True
    for reduce in (np.minimum.reduceat, np.maximum.reduceat):
        bounds = reduce(y, starts)
        needed = valid if sparse else valid[
            (bounds[valid] != y[starts[valid]]) & (bounds[valid] != y[ends[valid]])
        ]
        if needed.size:
            extrema = np.repeat(bounds, lengths)
            candidates = np.where(y == extrema, sample, y.size)
            keep[np.minimum.reduceat(candidates, starts)[needed]] = True
    return np.flatnonzero(keep)


def decimate_profile_minmax(
    x: np.ndarray,
    y: np.ndarray,
    row_idx: np.ndarray,
    pixel_width: int,
    x_min: float | None = None,
    x_max: float | None = None,
) -> ProfileEnvelope:
    """Select first/min/max/last in acquisition order for a monotonic profile.

    Sparse series are marked for point rendering. For dense series, finite
    runs get independent bins, even when a gap occupies less than one pixel.
    A nonmonotonic profile keeps its traversal order, including pixel revisits.
    """
    if pixel_width <= 0:
        raise ValueError("pixel_width must be positive")
    finite_x = np.isfinite(x)
    finite = np.isfinite(y) & finite_x
    count = np.count_nonzero(finite)
    # Periodic isolated readings in a higher-rate stream indicate stations.
    sparse = 0 < count < 0.35 * y.size and (
        count <= 1 or np.count_nonzero(finite[1:] & finite[:-1]) < 0.1 * count
    )

    if not x.size:
        return ProfileEnvelope(x, y, row_idx, False)
    if x_min is not None or x_max is not None or not finite_x.all():
        visible = finite_x
        if x_min is not None:
            visible &= x >= x_min
        if x_max is not None:
            visible &= x <= x_max
        take = np.flatnonzero(visible)
        x, y, row_idx, finite = x[take], y[take], row_idx[take], finite[take]
        # Missing x values cannot be drawn. Mark the first sample after a jump
        # separately below, so removing them cannot join two original runs.
        jumps = np.diff(take) > 1
    else:
        jumps = None

    if sparse:
        x, y, row_idx = x[finite], y[finite], row_idx[finite]
        finite = np.ones(x.size, dtype=bool)
        jumps = None
    elif np.isinf(y).any():
        y = np.where(finite, y, np.nan)

    if x.size > 2 * pixel_width:
        low = float(x.min()) if x_min is None else x_min
        high = float(x.max()) if x_max is None else x_max
        pixels = _pixel(x, low, high, pixel_width)
        change = finite[1:] != finite[:-1]
        change |= (pixels[1:] != pixels[:-1]) & finite[1:]
        if jumps is not None:
            change |= jumps
        take = _minmax_indices(y, change, finite, sparse)
    else:
        take = slice(None)

    if jumps is not None and jumps.any():
        selected = np.arange(x.size)[take] if isinstance(take, slice) else take
        segment = np.r_[0, np.cumsum(jumps)][selected]
        gap = np.flatnonzero(
            (segment[1:] != segment[:-1]) & finite[selected[1:]] & finite[selected[:-1]]
        ) + 1
        if gap.size:
            return ProfileEnvelope(
                np.insert(x[take].astype(float), gap, np.nan),
                np.insert(y[take].astype(float), gap, np.nan),
                np.insert(row_idx[take], gap, row_idx[selected[gap]]),
                False,
            )
    return ProfileEnvelope(x[take], y[take], row_idx[take], sparse)


def decimate_points_viewport(
    x: np.ndarray,
    y: np.ndarray,
    values: np.ndarray | None,
    row_idx: np.ndarray,
    bbox: Bounds,
    width_px: int,
    height_px: int,
) -> tuple[np.ndarray, np.ndarray, np.ndarray | None, np.ndarray]:
    """Return visible points in source order, keeping the first in each pixel."""
    if width_px <= 0 or height_px <= 0:
        raise ValueError("viewport dimensions must be positive")
    xmin, ymin, xmax, ymax = bbox
    mask = (x >= xmin) & (x <= xmax) & (y >= ymin) & (y <= ymax)
    if not np.isfinite(bbox).all():
        mask &= np.isfinite(x) & np.isfinite(y)
    rows = np.flatnonzero(mask)
    n_cells = width_px * height_px
    if rows.size > n_cells // 2:
        rows = rows[::-1].copy()
        cell = _pixel(y[rows], ymin, ymax, height_px, copy=False)
        cell *= width_px
        cell += _pixel(x[rows], xmin, xmax, width_px, copy=False)
        # Flat writes run in index order. Write in reverse source order so
        # duplicates leave the first representative, as with np.unique.
        first = np.full(n_cells, -1, dtype=np.intp)
        np.put(first, cell, rows)
        mask.fill(False)
        mask[first[first >= 0]] = True
        rows = np.flatnonzero(mask)
    return x[rows], y[rows], None if values is None else values[rows], row_idx[rows]


def decimate_polylines_viewport(
    x: np.ndarray,
    y: np.ndarray,
    line_ids: np.ndarray,
    bbox: Bounds,
    pixel_tol: float,
) -> tuple[np.ndarray, np.ndarray]:
    """Keep intersecting finite runs, with NaN separators for the painter."""
    if not np.isfinite(pixel_tol) or pixel_tol <= 0:
        raise ValueError("pixel_tol must be finite and positive")
    if not x.size:
        return x, y
    finite = np.isfinite(x) & np.isfinite(y)
    starts = np.r_[0, np.flatnonzero(
        (line_ids[1:] != line_ids[:-1]) | (finite[1:] != finite[:-1])
    ) + 1]
    ends = np.r_[starts[1:] - 1, x.size - 1]
    xmin, ymin, xmax, ymax = bbox
    intersects = (
        finite[starts]
        & (np.minimum.reduceat(x, starts) <= xmax)
        & (np.maximum.reduceat(x, starts) >= xmin)
        & (np.minimum.reduceat(y, starts) <= ymax)
        & (np.maximum.reduceat(y, starts) >= ymin)
    )
    arc = np.empty(x.size, dtype=float)
    arc[0] = 0
    arc[1:] = np.hypot(np.diff(x.astype(float, copy=False)), np.diff(y.astype(float, copy=False)))
    arc[starts] = 0
    arc[~finite] = 0
    np.cumsum(arc, out=arc)
    lengths = ends - starts + 1
    arc -= np.repeat(arc[starts], lengths)
    # Mark the first observation past the start of each occupied arc bin.
    # In a run where adjacent firsts are closer than the requested step,
    # subsample the occupied bins in pairs to enforce the interior spacing.
    step = 0.75 * pixel_tol
    bins = np.floor(arc / step)
    occupied = np.r_[True, bins[1:] != bins[:-1]]
    occupied[starts] = True
    first = np.flatnonzero(occupied)
    run = np.repeat(np.arange(starts.size), lengths)
    same_run = run[first[1:]] == run[first[:-1]]
    too_close = same_run & (np.diff(arc[first]) < step)
    pair_bins = np.zeros(starts.size, dtype=bool)
    pair_bins[run[first[1:][too_close]]] = True
    run_starts = np.flatnonzero(np.r_[True, ~same_run])
    sequence = np.arange(first.size) - np.repeat(run_starts, np.diff(np.r_[run_starts, first.size]))
    first = first[~pair_bins[run[first]] | (sequence % 2 == 0)]
    keep = np.zeros(x.size, dtype=bool)
    keep[first] = keep[ends] = True
    keep &= np.repeat(intersects, lengths)
    # Insert separators at the first retained sample of each subsequent run.
    separators = np.cumsum(keep)[starts[intersects][1:]] - 1
    return (
        np.insert(x[keep].astype(float, copy=False), separators, np.nan),
        np.insert(y[keep].astype(float, copy=False), separators, np.nan),
    )


class SpatialSnapIndex:
    """Build a KD-tree on the first valid query; reuse it for cursor movement.

    Keep the input coordinates and row keys stable for the life of the index.
    """

    def __init__(self, x: np.ndarray, y: np.ndarray, row_idx: np.ndarray) -> None:
        self._x, self._y, self._row_idx = x, y, row_idx
        self._tree: cKDTree | None = None
        self._rows: np.ndarray | None = None
        self._lock = Lock()

    def build(self) -> None:
        """Optionally warm the index in a background task before cursor use."""
        if self._tree is None:
            with self._lock:
                if self._tree is None:
                    mask = np.isfinite(self._x) & np.isfinite(self._y)
                    xy = np.column_stack((self._x[mask], self._y[mask]))
                    self._rows = self._row_idx[mask]
                    self._tree = cKDTree(xy)

    def nearest(
        self, qx: float, qy: float, max_dist: float = np.inf,
    ) -> tuple[int, float, float, float] | None:
        if not np.isfinite((qx, qy)).all() or not max_dist >= 0:
            return None
        self.build()
        tree, rows = self._tree, self._rows
        assert tree is not None and rows is not None
        # cKDTree's upper bound is strict and squares internally. Use
        # a normal query at zero to include an exact coordinate match.
        limit = np.nextafter(max_dist, np.inf) if max_dist > 0 else np.inf
        dist, index = tree.query((qx, qy), distance_upper_bound=limit)
        if index == tree.n or dist > max_dist:
            return None
        x, y = tree.data[index]
        return int(rows[index]), float(x), float(y), float(dist)
