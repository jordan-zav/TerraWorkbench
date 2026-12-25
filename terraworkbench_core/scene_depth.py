"""Depth where a drillhole first enters cells that reach a threshold."""

from dataclasses import dataclass

import numpy as np

GAP = 1e-6


@dataclass
class Hole:
    """Trajectory from the collar down, with the measured depth of each vertex."""
    name: str
    points: np.ndarray
    depths: np.ndarray


@dataclass
class Entry:
    """First contact with a cell at or above the threshold. All lengths in metres."""
    point: np.ndarray
    depth: float
    vertical_depth: float
    cell_height: float
    value: float


def build_holes(segments):
    """Join (name, points, from_depth or None) segments into one trajectory per hole.

    With recorded depths the segments follow them. Otherwise the collar is the
    highest end and the depth is the length along the trajectory. Intervals
    without geometry are crossed in a straight line.
    """
    groups = {}
    for name, points, start in segments:
        points = np.asarray(points, dtype=float)
        if len(points) > 1 and np.isfinite(points).all():
            groups.setdefault(str(name), []).append((points, start))
    holes = []
    for name, parts in groups.items():
        recorded = all(start is not None and np.isfinite(start) for _, start in parts)
        parts = [(points if recorded or points[0, 2] >= points[-1, 2] else points[::-1], start)
                 for points, start in parts]
        parts.sort(key=lambda part: part[1] if recorded else -part[0][0, 2])
        vertices, depths = [], []
        for points, start in parts:
            lengths = np.concatenate(([0.], np.linalg.norm(np.diff(points, axis=0), axis=1).cumsum()))
            if recorded:
                origin = float(start)
            elif vertices:
                origin = depths[-1][-1] + float(np.linalg.norm(points[0] - vertices[-1][-1]))
            else:
                origin = 0.
            vertices.append(points)
            depths.append(origin + lengths)
        holes.append(Hole(name, np.concatenate(vertices), np.concatenate(depths)))
    return holes


def first_entry(hole, lower, upper, values):
    """Find the first of the given cell boxes along the hole, or None.

    The boxes must already be limited to active cells that reach the threshold.
    Contacts are computed on the cell faces, without sampling the trajectory.
    """
    lower, upper = np.asarray(lower, dtype=float), np.asarray(upper, dtype=float)
    if not len(lower):
        return None
    for index in range(len(hole.points) - 1):
        start, step = hole.points[index], hole.points[index + 1] - hole.points[index]
        if np.linalg.norm(step) <= GAP:
            continue
        near, far = np.zeros(len(lower)), np.ones(len(lower))
        for axis in range(3):
            if step[axis] == 0:
                far[(start[axis] < lower[:, axis]) | (start[axis] > upper[:, axis])] = -1.
                continue
            sides = np.stack((lower[:, axis] - start[axis], upper[:, axis] - start[axis])) / step[axis]
            near, far = np.maximum(near, sides.min(axis=0)), np.minimum(far, sides.max(axis=0))
        # Touching an edge or a corner is not entering the cell.
        inside = np.flatnonzero((far - near) * np.linalg.norm(step) > GAP)
        if len(inside):
            cell = inside[near[inside].argmin()]
            fraction = float(near[cell])
            point = start + fraction * step
            depth = hole.depths[index] + fraction * (hole.depths[index + 1] - hole.depths[index])
            return Entry(point, float(depth), float(hole.points[0, 2] - point[2]),
                         float(upper[cell, 2] - lower[cell, 2]), float(values[cell]))
    return None


def threshold_entries(holes, lower, upper, values, threshold):
    """Return (hole, Entry or None) for every hole."""
    values = np.asarray(values, dtype=float)
    reached = np.flatnonzero(np.isfinite(values) & (values >= threshold))
    lower, upper = np.asarray(lower)[reached], np.asarray(upper)[reached]
    return [(hole, first_entry(hole, lower, upper, values[reached])) for hole in holes]
