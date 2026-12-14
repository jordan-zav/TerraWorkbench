"""Sampling and clipping in projected model coordinates, with physical Z up."""

from dataclasses import dataclass
from itertools import product

import numpy as np

from .inversion_viewer import section_coordinates


PLANES = ("yz", "xz", "xy")
_CORNERS = np.array(list(product((0, 1), repeat=3)))


def interpolate_volume(model, key, points):
    """Trilinear interpolation where the eight local centres form a valid stencil.

    Inside active cells, use the containing value where a stencil meets the mesh
    boundary, an inactive cell or a change in cell size. Outside active support
    and at undefined angles the result is NaN. Angles retain their cell values.
    """
    points = np.asarray(points, dtype=float)
    containing = model.locate(points)
    values = model.properties[key]
    valid = containing >= 0
    result = np.full(len(points), np.nan)
    cells = containing[valid]
    result[valid] = values[cells]
    if not len(cells) or key in ("inclination", "declination"):
        return result
    centers, widths = model.centers[cells], model.widths[cells]
    delta = (points[valid] - centers) / widths
    fraction = delta + (delta < 0)
    offsets = _CORNERS[None, :, :] - (delta < 0)[:, None, :]
    stencil = centers[:, None, :] + offsets * widths[:, None, :]
    neighbors = model.locate(stencil.reshape(-1, 3)).reshape(-1, 8)
    safe = np.maximum(neighbors, 0)
    weights = np.prod(np.where(_CORNERS, fraction[:, None, :], 1 - fraction[:, None, :]), axis=2)
    matches = ((neighbors >= 0) & np.isfinite(values[safe])
               & np.all(np.isclose(model.centers[safe], stencil, atol=1e-8, rtol=0), axis=2)
               & np.all(model.widths[safe] == widths[:, None, :], axis=2))
    complete = np.all(matches | (weights == 0), axis=1)
    result[np.flatnonzero(valid)[complete]] = (
        np.where(matches[complete], values[safe[complete]], 0) * weights[complete]
    ).sum(axis=1)
    return result


@dataclass(frozen=True)
class VolumeSection:
    """Tile edges and sampled centres shared by exports and the live 3D scene."""

    plane: str
    u: np.ndarray
    v: np.ndarray
    values: np.ndarray
    coordinate: float = None
    trace: np.ndarray = None
    vertices: np.ndarray = None
    azimuths: np.ndarray = None

    def coordinates(self, u, v):
        return section_coordinates(self.plane, u, v, self.coordinate, polyline=self.trace)

    def tiles(self):
        row, col = np.where(np.isfinite(self.values))
        points = np.stack([self.coordinates(self.u[col + du], self.v[row + dv])
                           for du, dv in ((0, 0), (1, 0), (1, 1), (0, 1))], axis=1)
        return points, self.values[row, col]

    def table(self):
        u, v = _tile_centres(self.u, self.v)
        return np.column_stack([u.ravel(), self.coordinates(u, v).reshape(-1, 3),
                                self.values.ravel()])


def _tile_centres(u, v):
    return np.meshgrid((u[:-1] + u[1:]) / 2, (v[:-1] + v[1:]) / 2)


def volume_section(model, key, plane, coordinate=None, *, trace=None, resolution=None,
                   max_tiles=10000):
    """Sample a plane or curtain, preserving every polyline bend as a tile edge."""
    lo, hi = model.bounds
    if plane == "line":
        trace = np.asarray(trace, dtype=float)
        if trace.ndim != 2 or trace.shape[1] != 2 or not np.isfinite(trace).all():
            raise ValueError("Invalid section polyline")
        trace = trace[np.r_[True, np.any(np.diff(trace, axis=0) != 0, axis=1)]] if len(trace) else trace
        if len(trace) < 2:
            raise ValueError("Invalid section polyline")
        segments = np.diff(trace, axis=0)
        lengths = np.linalg.norm(segments, axis=1)
        vertices = np.r_[0., np.cumsum(lengths)]
        azimuths = np.degrees(np.arctan2(segments[:, 0], segments[:, 1])) % 360
        lower, upper = lo[2], hi[2]
    else:
        if plane not in PLANES or coordinate is None or not np.isfinite(coordinate):
            raise ValueError("Invalid section plane or coordinate")
        a, b = tuple(axis for axis in range(3) if axis != PLANES.index(plane))
        vertices = np.array([lo[a], hi[a]])
        lengths = np.diff(vertices)
        azimuths = None
        lower, upper = lo[b], hi[b]
    height = upper - lower
    if not np.isfinite(vertices).all() or len(lengths) > max_tiles:
        raise ValueError("Section exceeds tile limit")
    spacing = (max(model.widths.min() / 2, max(lengths.sum(), height) / 80)
               if resolution is None else resolution)
    if not np.isfinite(spacing) or spacing <= 0:
        raise ValueError("Resolution must be finite and positive")
    # Guard the divisions and allocations even for vanishingly small requests.
    spacing = max(spacing, max(lengths.sum(), height) / max_tiles)
    counts = np.ceil(lengths / spacing).astype(int)
    rows = int(np.ceil(height / spacing))
    while int(counts.sum()) * rows > max_tiles:
        spacing *= 1.25
        counts = np.ceil(lengths / spacing).astype(int)
        rows = int(np.ceil(height / spacing))
    u = np.concatenate([vertices[:1], *(np.linspace(a, b, n + 1)[1:]
                       for a, b, n in zip(vertices[:-1], vertices[1:], counts))])
    v = np.linspace(lower, upper, rows + 1)
    uu, vv = _tile_centres(u, v)
    points = section_coordinates(plane, uu, vv, coordinate, polyline=trace)
    values = interpolate_volume(model, key, points.reshape(-1, 3)).reshape(uu.shape)
    return VolumeSection(plane, u, v, values, coordinate, trace, vertices, azimuths)


def display_elevation(z, pivot, exaggeration):
    """Scale display geometry about the supplied physical vertical pivot."""
    return pivot + (z - pivot) * exaggeration


def clip_face(points, axis, coordinate, side, *, closed=False):
    """Clip one point, line segment or convex polygon to a half-space."""
    return clip_half_space(points, side * (points[:, axis] - coordinate), closed=closed)


def clip_half_space(points, distance, *, closed=False):
    """Clip using signed distances evaluated at the original vertices."""
    inside = distance >= 0
    if inside.all():
        return points
    if not inside.any() or len(points) == 1:
        return points[:0]
    output = [points[0]] if not closed and inside[0] else []
    start = 0 if closed else 1
    for i in range(start, len(points)):
        j = i - 1
        if inside[j] != inside[i] and distance[j] != 0 and distance[i] != 0:
            point = points[j] + (points[i] - points[j]) * (distance[j] / (distance[j] - distance[i]))
            output.append(point)
        if inside[i]:
            output.append(points[i])
    return np.asarray(output) if len(output) >= (3 if closed else 2) else points[:0]
