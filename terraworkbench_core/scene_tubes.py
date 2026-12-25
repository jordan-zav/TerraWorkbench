"""Closed tube meshes around 3D polylines, in the units of their coordinates."""

import numpy as np


SIDES = (16, 12, 8, 6)


def clean_line(points):
    """Drop repeated vertices, which have no direction."""
    points = np.asarray(points, dtype=float)
    keep = np.r_[True, np.linalg.norm(np.diff(points, axis=0), axis=1) > 1e-9]
    return points[keep]


def tube_faces(points, radius, sides=12):
    """Return side quads and two end caps for one polyline.

    Rings are carried from one segment to the next without twist and lie on the
    bisecting plane of each bend, so consecutive segments share their edges.
    """
    if not np.isfinite(radius) or radius <= 0:
        raise ValueError("Tube radius must be positive")
    points = clean_line(points)
    if len(points) < 2:
        return []
    steps = np.diff(points, axis=0)
    steps /= np.linalg.norm(steps, axis=1)[:, None]
    normal = np.cross(steps[0], [0., 1., 0.] if abs(steps[0, 1]) < .9 else [1., 0., 0.])
    normal /= np.linalg.norm(normal)
    angles = np.arange(sides) * 2 * np.pi / sides
    rings = []
    for index, point in enumerate(points):
        before, after = steps[max(0, index - 1)], steps[min(index, len(steps) - 1)]
        # Remove the component along the new direction and keep the rest.
        normal = normal - (normal @ before) * before
        normal /= np.linalg.norm(normal)
        ring = radius * (np.cos(angles)[:, None] * normal + np.sin(angles)[:, None] * np.cross(before, normal))
        bisector = before + after
        length = np.linalg.norm(bisector)
        if length > .5:
            # Slide the ring along the incoming segment to the bend plane.
            bisector /= length
            ring -= (ring @ bisector / (before @ bisector))[:, None] * before
        rings.append(point + ring)
        projected = normal - (normal @ after) * after
        if np.linalg.norm(projected) > 1e-6:
            normal = projected / np.linalg.norm(projected)
        else:
            normal = np.cross(after, np.cross(before, normal))
    faces = [rings[0][::-1], rings[-1]]
    for first, second in zip(rings[:-1], rings[1:]):
        for side in range(sides):
            following = (side + 1) % sides
            faces.append(np.array([first[side], first[following], second[following], second[side]]))
    return faces


def tube_sides(segments, tubes, limit):
    """Choose the roundest section whose face count stays within the scene limit."""
    return next((sides for sides in SIDES if segments * sides + 2 * tubes <= limit), None)
