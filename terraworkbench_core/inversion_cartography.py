"""Survey-coordinate annotations and a scalar grid draped on recorded terrain."""

from dataclasses import dataclass

import numpy as np

from .inversion_viewer import display_ticks


@dataclass(frozen=True)
class AxisGraduation:
    name: str
    marks: np.ndarray
    values: tuple
    title_anchor: np.ndarray
    along: tuple
    outward: tuple
    decimals: int


def cage_graduations(bounds, vertical_axis="elevation"):
    """Graduations at world XYZ anchors, with physical Z-up or mesh-top depth labels."""
    if vertical_axis not in ("elevation", "depth"):
        raise ValueError("Unknown vertical axis")
    low, high = np.asarray(bounds, dtype=float)
    span = high - low
    tick = .018 * min(span[:2])
    corner = np.array([high[0], low[1], low[2]])
    axes = (
        ("Easting", (1, 0, 0), (0, -1, 0)),
        ("Northing", (0, 1, 0), (1, 0, 0)),
        ("Depth" if vertical_axis == "depth" else "Elevation", (0, 0, 1), (1, 0, 0)),
    )
    for axis, (name, along, outward) in enumerate(axes):
        depth = axis == 2 and vertical_axis == "depth"
        bottom, top = (0., span[2]) if depth else (low[axis], high[axis])
        counts = (5, 6, 4, 7) if axis == 2 else (5,)
        for count in counts:
            # Keep round spacing in world coordinates even when the frame
            # clips some ticks at the edges.
            values = tuple(display_ticks(bottom, top, count=count, match_count=False))
            if 4 <= len(values) <= 6:
                break
        minimum_step = min(np.diff(values), default=top - bottom)
        decimals = max(0, int(-np.floor(np.log10(minimum_step) + 1e-10)))
        if not np.isclose(minimum_step * 10**decimals, round(minimum_step * 10**decimals)):
            decimals += 1
        starts = np.repeat(corner[None, :], len(values), axis=0)
        starts[:, axis] = high[2] - np.asarray(values) if depth else values
        vector = np.asarray(outward) * tick
        center = corner.copy()
        center[axis] = low[axis] + (.84 if axis == 2 else .5) * span[axis]
        yield AxisGraduation(name, np.stack((starts, starts + vector), axis=1), values,
                             center + 4.6 * vector, along, outward, decimals)


def grid_north(bounds):
    """Return the shaft and head at base elevation, oriented in projected +Y."""
    low, high = np.asarray(bounds, dtype=float)
    span = high - low
    length = .19 * min(span[:2])
    base = low + [-.11 * span[0], .15 * span[1], 0.]
    tip = base + [0., length, 0.]
    wings = [tip + [sign * .17 * length, -.28 * length, 0.] for sign in (-1, 1)]
    return np.array([[base, tip], [wings[0], tip], [tip, wings[1]]])


@dataclass(frozen=True)
class DrapeGrid:
    """Rectilinear node values indexed [northing, easting] in the model CRS.

    X/Y must increase. NaN nodes mark gaps. Contours are explicit physical levels.
    The caller supplies the grid in the model CRS, with no automatic reprojection.
    """

    x: np.ndarray
    y: np.ndarray
    values: np.ndarray
    name: str
    units: str
    contour_levels: tuple = ()


@dataclass(frozen=True)
class DrapedSurface:
    vertices: np.ndarray
    faces: np.ndarray
    values: np.ndarray
    contours: tuple
    name: str
    units: str


def _clip_triangle(polygon, triangle):
    """Clip one XYZ polygon against a counterclockwise XY triangle."""
    for a, b in zip(triangle, np.roll(triangle, -1, axis=0)):
        if not len(polygon):
            break
        dx, dy = b - a
        offsets = polygon[:, :2] - a
        side = dx * offsets[:, 1] - dy * offsets[:, 0]
        clipped = []
        for index, point in enumerate(polygon):
            previous = index - 1
            if (side[index] >= 0) != (side[previous] >= 0):
                weight = side[previous] / (side[previous] - side[index])
                clipped.append(polygon[previous] + weight * (point - polygon[previous]))
            if side[index] >= 0:
                clipped.append(point)
        polygon = np.asarray(clipped)
    return polygon


def _drape_triangles(x, y, values, terrain, limit, checkpoint):
    """Intersect grid and terrain triangles so every output face stays on the TIN."""
    triangles, samples = [], []
    candidates = 0
    for index, face in enumerate(terrain.faces):
        if index % 128 == 0:
            checkpoint()
        polygon = terrain.vertices[face]
        lower, upper = polygon[:, :2].min(axis=0), polygon[:, :2].max(axis=0)
        starts = [max(0, np.searchsorted(axis, low, side="right") - 1)
                  for axis, low in zip((x, y), lower)]
        ends = [min(len(axis) - 1, np.searchsorted(axis, high))
                for axis, high in zip((x, y), upper)]
        candidates += max(0, ends[0] - starts[0]) * max(0, ends[1] - starts[1])
        if candidates > 8 * limit:
            raise ValueError("Drape intersection limit exceeded")
        for row in range(starts[1], ends[1]):
            checkpoint()
            for col in range(starts[0], ends[0]):
                corners = np.array([[x[col], y[row]], [x[col+1], y[row]],
                                    [x[col+1], y[row+1]], [x[col], y[row+1]]])
                data = values[[row, row, row+1, row+1], [col, col+1, col+1, col]]
                for ids in ([0, 1, 2], [0, 2, 3]):
                    if not np.isfinite(data[ids]).all():
                        continue
                    clipped = _clip_triangle(polygon, corners[ids])
                    if len(clipped) < 3:
                        continue
                    u, v = ((clipped[:, :2] - corners[0]) / (corners[2] - corners[0])).T
                    weights = (1-u, u-v, v) if ids[1] == 1 else (1-v, u, v-u)
                    field = np.asarray(weights).T @ data[ids]
                    for i in range(1, len(clipped) - 1):
                        fan = [0, i, i+1]
                        a, b = clipped[fan[1:]] - clipped[0]
                        area2 = abs(a[0] * b[1] - a[1] * b[0])
                        if area2 > 1e-13 * np.prod(corners[2] - corners[0]):
                            triangles.append(clipped[fan])
                            samples.append(field[fan])
                            if len(triangles) > 2 * limit:
                                raise ValueError("Drape triangle limit exceeded")
    return np.asarray(triangles), np.asarray(samples)


def drape_on_terrain(grid, terrain, *, limit=50000, cancel=None):
    """Interpolate the scalar grid on its overlap with the recorded terrain TIN."""
    from .inversion_scene import checkpoint

    if terrain is None:
        raise ValueError("Draping requires recorded terrain")
    x, y, values = (np.asarray(array, dtype=float) for array in (grid.x, grid.y, grid.values))
    if (x.ndim != 1 or y.ndim != 1 or min(len(x), len(y)) < 2
            or values.shape != (len(y), len(x))
            or not all(np.isfinite(axis).all() and np.all(np.diff(axis) > 0) for axis in (x, y))
            or np.isinf(values).any()):
        raise ValueError("Invalid drape grid")
    if len(x) * len(y) > limit:
        raise ValueError("Drape grid node limit exceeded")
    levels = np.asarray(grid.contour_levels, dtype=float)
    if levels.ndim != 1 or len(levels) > 32 or not np.isfinite(levels).all():
        raise ValueError("Provide up to 32 finite contour levels")
    checkpoint(cancel)
    triangles, samples = _drape_triangles(x, y, values, terrain, limit, lambda: checkpoint(cancel))
    if not len(triangles):
        raise ValueError("No drape triangles overlap recorded terrain")
    contours = []
    segment_count = 0
    for level in np.unique(levels):
        checkpoint(cancel)
        # Half-open edges resolve exact-vertex hits without moving the contour.
        ends = np.roll(samples, -1, axis=1)
        crosses = ((samples < level) & (ends >= level)) | ((ends < level) & (samples >= level))
        rows = np.flatnonzero(crosses.sum(axis=1) == 2)
        edge = np.nonzero(crosses[rows])[1].reshape(-1, 2)
        row = rows[:, None]
        next_edge = (edge + 1) % 3
        fraction = (level - samples[row, edge]) / (samples[row, next_edge] - samples[row, edge])
        start, end = triangles[row, edge], triangles[row, next_edge]
        segments = start + fraction[..., None] * (end - start)
        segments = segments[np.any(segments[:, 0] != segments[:, 1], axis=1)]
        segment_count += len(segments)
        if segment_count > 2 * limit:
            raise ValueError("Drape contour segment limit exceeded")
        if len(segments):
            contours.append((float(level), segments))
    checkpoint(cancel)
    return DrapedSurface(triangles.reshape(-1, 3), np.arange(triangles.size // 3).reshape(-1, 3),
                         samples.ravel(), tuple(contours), grid.name, grid.units)
