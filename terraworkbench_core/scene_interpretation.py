"""Geometry for interpreting a scene in Cartesian survey coordinates."""

import numpy as np

from .inversion_scene import checkpoint


def ray_triangles(origin, direction, triangles):
    """Return forward ray parameters, with infinity for misses."""
    triangles = np.asarray(triangles, dtype=float).reshape(-1, 3, 3)
    a, b, c = triangles.transpose(1, 0, 2)
    edge, other = b - a, c - a
    cross = np.cross(direction, other)
    det = np.einsum("ij,ij->i", edge, cross)
    tolerance = 1e-12 * np.linalg.norm(edge, axis=1) * np.linalg.norm(cross, axis=1)
    valid = np.abs(det) > tolerance
    inv = np.divide(1., det, out=np.zeros_like(det), where=valid)
    delta = np.asarray(origin) - a
    u = np.einsum("ij,ij->i", delta, cross) * inv
    q = np.cross(delta, edge)
    v = (q @ direction) * inv
    t = np.einsum("ij,ij->i", other, q) * inv
    return np.where(valid & (u >= -1e-10) & (v >= -1e-10) & (u + v <= 1 + 1e-10) & (t > 0), t, np.inf)


def terrain_elevations(xy, triangles, *, cancel=None):
    """Intersect vertical rays with the uppermost terrain face. Gaps are NaN."""
    triangles = np.asarray(triangles).reshape(-1, 3, 3)
    xy = np.asarray(xy).reshape(-1, 2)
    values = np.full(len(xy), np.nan)
    if not len(triangles):
        return values
    low, high = triangles[:, :, :2].min(axis=1), triangles[:, :, :2].max(axis=1)
    top = float(triangles[:, :, 2].max()) + 1.
    for i, point in enumerate(xy):
        if i % 64 == 0:
            checkpoint(cancel)
        candidates = (low <= point).all(axis=1) & (high >= point).all(axis=1)
        t = ray_triangles((*point, top), (0., 0., -1.), triangles[candidates]).min(initial=np.inf)
        if np.isfinite(t):
            values[i] = top - t
    return values


def distances(first, second):
    """Return spatial and horizontal distance, then signed elevation change."""
    delta = np.asarray(second) - first
    return float(np.linalg.norm(delta)), float(np.linalg.norm(delta[:2])), float(delta[2])


def flight_posts(points, ground):
    """Return posts at stations covered by terrain."""
    for point, z in zip(points, ground):
        if np.isfinite(z):
            yield np.array([point, [*point[:2], z]])


def profile_segments(traces, baseline, units_per_metre, *, stride=1, max_lines=40, cancel=None):
    """Yield both edges of each profile panel, splitting at missing samples."""
    if units_per_metre <= 0 or stride < 1 or max_lines < 1:
        raise ValueError("Invalid profile scale or sampling limits")
    for line, (points, values) in enumerate(traces):
        checkpoint(cancel)
        if line >= max_lines:
            break
        points, values = np.asarray(points), np.asarray(values)
        valid = np.isfinite(values) & np.isfinite(points).all(axis=1)
        indices = np.flatnonzero(valid)
        for run in np.split(indices, np.flatnonzero(np.diff(indices) > 1) + 1):
            if len(run) < 2:
                continue
            ids = np.unique(np.r_[run[::stride], run[-1]])
            base = points[ids]
            curve = base.copy()
            curve[:, 2] += (values[ids] - baseline) / units_per_metre
            for i in range(len(ids) - 1):
                yield base[i:i + 2], curve[i:i + 2], float(values[ids[i]])


def curtain_faces(base, curve):
    """Split a profile panel at baseline crossings, then triangulate it."""
    height = curve[:, 2] - base[:, 2]
    if height[0] * height[1] < 0:
        cross = base[0] + (base[1] - base[0]) * (height[0] / (height[0] - height[1]))
        yield from curtain_faces(np.array([base[0], cross]), np.array([curve[0], cross]))
        yield from curtain_faces(np.array([cross, base[1]]), np.array([cross, curve[1]]))
        return
    a, b = base
    c, d = curve
    if height[1] and np.any(a[:2] != b[:2]):
        yield np.array([a, b, d])
    if height[0] and np.any(a[:2] != b[:2]):
        yield np.array([a, d, c])


def plane_cut(first, second):
    """Keep the left side of an oriented XY line."""
    delta = np.asarray(second, dtype=float) - first
    length = np.linalg.norm(delta)
    if not np.isfinite(length) or length == 0:
        raise ValueError("The terrain cut requires two distinct points")
    normal = np.array([-delta[1], delta[0], 0.]) / length
    return normal


def scale_distance(units):
    """Round down to a readable 1, 2 or 5 interval."""
    power = 10. ** np.floor(np.log10(units))
    return max(n for n in (1, 2, 5) if n * power <= units) * power
