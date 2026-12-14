"""Convert an existing rectangular point lattice to a regular field grid."""

import numpy as np


def sample_lattice(x, y, field):
    """Return increasing axes and a field, rejecting duplicates and irregular axes."""
    x, y, field = (np.asarray(values, dtype=float) for values in (x, y, field))
    if x.ndim != 1 or x.shape != y.shape or x.shape != field.shape:
        raise ValueError("Expected matching one-dimensional point columns.")
    if not np.isfinite(x).all() or not np.isfinite(y).all():
        raise ValueError("Point coordinates must be finite.")
    east, ix = np.unique(x, return_inverse=True)
    north, iy = np.unique(y, return_inverse=True)
    if min(east.size, north.size) < 2 or east.size * north.size != x.size:
        raise ValueError("Points must form a complete rectangular lattice.")
    for axis in (east, north):
        steps = np.diff(axis)
        if not np.allclose(steps, steps[0], rtol=1e-8, atol=0):
            raise ValueError("Point spacing must be uniform on each axis.")
    if np.unique(iy * east.size + ix).size != x.size:
        raise ValueError("Point lattice contains duplicate cells.")
    grid = np.empty((north.size, east.size))
    grid[iy, ix] = field
    return east, north, grid


def interpolate_depth_samples(x, y, field, cell_size, radius, canceled=None):
    """IDW with bounded work and a finite, user-supplied search radius."""
    from .gridding_methods import DistanceGridder

    if not (np.isfinite([cell_size, radius]).all() and cell_size > 0 and radius > 0):
        raise ValueError("IDW requires positive cell size and search radius.")
    coordinates = np.column_stack((x, y))
    values = np.asarray(field, dtype=float)
    valid = np.isfinite(values) & np.isfinite(coordinates).all(axis=1)
    coordinates, values = coordinates[valid], values[valid]
    if values.size < 3:
        raise ValueError("IDW requires at least three finite observations.")
    unique, inverse = np.unique(coordinates, axis=0, return_inverse=True)
    values = np.bincount(inverse, weights=values) / np.bincount(inverse)
    if unique.shape[0] < 3:
        raise ValueError("IDW requires at least three distinct observation locations.")
    low, high = unique.min(axis=0), unique.max(axis=0)
    steps = np.floor((high - low) / cell_size) + 1
    if not np.isfinite(steps).all() or np.prod(steps) > 1000000 or min(steps) < 2:
        raise ValueError(
            "IDW grid must have at least two cells per axis and at most one million cells."
        )
    columns, rows = map(int, steps)
    east, north = (
        low[0] + np.arange(columns) * cell_size,
        low[1] + np.arange(rows) * cell_size,
    )
    gridder = DistanceGridder(unique, values)
    grid = np.empty((rows, columns))
    for start in range(0, rows, max(1, 32768 // columns)):
        if canceled is not None and canceled():
            raise InterruptedError("Source depth estimation cancelled.")
        stop = min(rows, start + max(1, 32768 // columns))
        xx, yy = np.meshgrid(east, north[start:stop])
        query = np.column_stack((xx.ravel(), yy.ravel()))
        grid[start:stop] = gridder.evaluate(
            query, min(8, len(unique)), radius, 2.0, np.nan
        ).reshape(xx.shape)
    return east, north, grid
