"""Clip map pixels against a DEM or one scene surface in scene coordinates."""

from pathlib import Path

import numpy as np
from osgeo import ogr

from ..terraworkbench_core.inversion_cartography import _clip_triangle
from ..terraworkbench_core.inversion_scene import checkpoint
from .scene_drop_import import _raster_surface


DRAPE_CELL_LIMIT = 30000


class DrapeCellLimit(ValueError):
    """The exact terrain and raster mesh intersection exceeded its budget."""


def terrain_faces(terrain, crs, cancel, *, resolution=64):
    if terrain["kind"] == "dem":
        points, faces = _raster_surface(Path(terrain["path"]), {
            "crs": terrain["crs"], "scene_crs": crs, "vertical": "unknown", "raster_limit": resolution,
        }, cancel)
        return points[faces]
    dataset = ogr.Open(terrain["path"])
    layer = dataset.GetLayerByName(terrain["part"]) if dataset else None
    if layer is None:
        raise ValueError("The selected scene surface is unavailable")
    triangles = []
    for feature in layer:
        checkpoint(cancel)
        points = np.asarray(feature.GetGeometryRef().GetGeometryRef(0).GetPoints()[:-1])
        points[:, 2] += terrain.get("offset", 0.)
        triangles.extend(points[[0, i, i+1]] for i in range(1, len(points)-1))
    return np.asarray(triangles)


def draped_cells(nodes, values, triangles, *, offset=0., anchors=None, cancel=None):
    x, y = nodes[0, :, 0], nodes[::-1, 0, 1]
    values = values[::-1]
    records = []
    for triangle in triangles:
        checkpoint(cancel)
        polygon = np.array(triangle, dtype=float, copy=True)
        local = polygon[1:, :2] - polygon[0, :2]
        if abs(np.linalg.det(local)) <= 1e-12:
            continue
        polygon[:, 2] += offset
        low, high = polygon[:, :2].min(axis=0), polygon[:, :2].max(axis=0)
        starts = [max(0, np.searchsorted(axis, v, side="right") - 1) for axis, v in zip((x, y), low)]
        stops = [min(len(axis)-1, np.searchsorted(axis, v)) for axis, v in zip((x, y), high)]
        for row in range(starts[1], stops[1]):
            for col in range(starts[0], stops[0]):
                if not np.isfinite(values[row, col]):
                    continue
                square = np.array([[x[col], y[row]], [x[col+1], y[row]],
                                   [x[col+1], y[row+1]], [x[col], y[row+1]]])
                clipped = _clip_triangle(polygon, square)
                if len(clipped) < 3:
                    continue
                xy = clipped[:, :2] - clipped[0, :2]
                area2 = abs(xy[:, 0] @ np.roll(xy[:, 1], -1) - xy[:, 1] @ np.roll(xy[:, 0], -1))
                if area2 > 1e-12:
                    if anchors is not None:
                        # The preview's terrain polygon includes its closing vertex.
                        anchors[len(records)] = {"terrain_anchor": ((triangle.sum(axis=0) + triangle[0]) / 4).tolist()}
                    records.append((clipped, values[row, col], len(records)))
                if len(records) > DRAPE_CELL_LIMIT:
                    raise DrapeCellLimit("Drape limit exceeded. Reduce resolution or extent.")
    return records
