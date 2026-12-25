"""Classes of cells between several display thresholds, independent of QGIS."""

import numpy as np

MAX_LEVELS = 8


def normalize_levels(levels):
    """Sort and validate display levels.

    Each level is a number or a mapping with threshold, color ("" keeps the
    colour ramp) and opacity from 0 to 1. A level holds the cells from its
    threshold up to the next one.
    """
    rows = []
    for level in levels:
        row = dict(level) if hasattr(level, "keys") else {"threshold": level}
        rows.append({"threshold": float(row["threshold"]), "color": str(row.get("color") or ""),
                     "opacity": float(row.get("opacity", 1.))})
    rows.sort(key=lambda row: row["threshold"])
    thresholds = [row["threshold"] for row in rows]
    if (not 1 <= len(rows) <= MAX_LEVELS or not np.isfinite(thresholds).all()
            or len(set(thresholds)) != len(rows) or any(not 0 <= row["opacity"] <= 1 for row in rows)):
        raise ValueError("Provide one to eight different finite thresholds with opacity from 0 to 1")
    return rows


def default_levels(thresholds):
    """Propose levels that show the highest class through the lower ones."""
    thresholds = sorted({float(value) for value in thresholds})
    opacities = np.linspace(.25, 1., len(thresholds)) if len(thresholds) > 1 else [1.]
    return normalize_levels({"threshold": value, "opacity": round(float(opacity), 2)}
                            for value, opacity in zip(thresholds, opacities))


def level_index(values, thresholds, *, exact=False):
    """Return the class of each value, or -1 below the first threshold.

    exact assigns the nearest threshold, for surfaces that carry their isovalue.
    """
    values, thresholds = np.asarray(values, dtype=float), np.asarray(thresholds, dtype=float)
    if exact:
        return np.abs(values[:, None] - thresholds).argmin(axis=1)
    index = np.searchsorted(thresholds, values, side="right") - 1
    return np.where(np.isfinite(values), index, -1)


def exposed_faces(triangles, classes, solid, *, tolerance=1e-3):
    """Mark the faces to draw where cells of several classes touch.

    A face shared with a higher class belongs to that class. A face between two
    cells of the same translucent class is internal and would darken the body.
    Opaque classes keep theirs, so a clipped body still looks filled.
    """
    triangles, classes = np.asarray(triangles, dtype=float), np.asarray(classes)
    if not len(triangles):
        return np.zeros(0, bool)
    grid = np.rint((triangles - triangles.min(axis=(0, 1))) / tolerance).astype(np.int64)
    order = np.lexsort((grid[..., 2], grid[..., 1], grid[..., 0]), axis=1)
    keys = np.take_along_axis(grid, order[..., None], axis=1).reshape(len(grid), 9)
    _, group = np.unique(keys, axis=0, return_inverse=True)
    group = group.ravel()
    highest = np.full(group.max() + 1, -1)
    np.maximum.at(highest, group, classes)
    leading = classes == highest[group]
    repeated = np.bincount(group, weights=leading)[group] > 1
    return leading & (~repeated | np.asarray(solid, bool)[classes])
