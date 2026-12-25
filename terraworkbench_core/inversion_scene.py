"""Bounded, host-independent geometry for inversion scenes (metres, Z up).

Surfaces interpolate a containing-cell regular sampling, not a new inversion.
Only cubes with eight finite active samples contribute. Boundaries remain open.
"""

from dataclasses import dataclass
from itertools import product

import numpy as np
from scipy.spatial import Delaunay

from .inversion_cartography import cage_graduations, drape_on_terrain, grid_north


class SceneCancelled(Exception):
    """Cooperative cancellation between bounded native operations."""


def checkpoint(cancel):
    """Raise SceneCancelled if the caller's cooperative flag is set."""
    if cancel and cancel():
        raise SceneCancelled()


@dataclass
class Surface:
    """Survey-space triangle vertices, indices and constant physical isovalue."""
    vertices: np.ndarray
    faces: np.ndarray
    level: float


def selected_cells(model, property, threshold, *, stride=1, limit=20000, cancel=None):
    """Deterministic cell-order stride, then explicit evenly spaced cap."""
    if stride < 1 or limit < 1 or int(stride) != stride or int(limit) != limit:
        raise ValueError("Stride and limit must be positive integers")
    if not np.isfinite(threshold):
        raise ValueError("Threshold must be finite")
    checkpoint(cancel)
    values = model.properties[property]
    ids = np.flatnonzero(model.active & np.isfinite(values) & (values >= threshold))
    eligible = len(ids)
    ids = ids[::int(stride)]
    if len(ids) > limit:
        ids = ids[np.linspace(0, len(ids)-1, int(limit), dtype=int)]
    checkpoint(cancel)
    return ids, {"eligible": eligible, "shown": len(ids), "stride": int(stride), "limit": int(limit)}


def voxels(model, property, threshold, **kwargs):
    """Return selected active centers, physical attributes and sampling counts."""
    ids, sampling = selected_cells(model, property, threshold, **kwargs)
    return {"points": model.centers[ids].copy(), "values": model.properties[property][ids].copy(),
            "indices": ids, "sampling": sampling}


def block_faces(model, property, threshold, *, limit, cancel=None):
    """Triangulate the physical dimensions of selected axis-aligned cells."""
    ids, sampling = selected_cells(model, property, threshold, limit=limit, cancel=cancel)
    if sampling["eligible"] > len(ids):
        raise ValueError(f"3D cell limit exceeded: {sampling['eligible']} cells reach the threshold "
                         f"and the limit is {limit}. Raise the threshold or the limit.")
    corners = np.array(list(product((-0.5, 0.5), repeat=3)))
    faces = np.array(((0, 1, 3), (0, 3, 2), (4, 6, 7), (4, 7, 5), (0, 4, 5), (0, 5, 1),
                      (2, 3, 7), (2, 7, 6), (0, 2, 6), (0, 6, 4), (1, 5, 7), (1, 7, 3)))
    vertices = model.centers[ids, None, :] + corners * model.widths[ids, None, :]
    return [(points[faces], model.properties[property][i], i) for points, i in zip(vertices, ids)]


def vector_glyphs(model, threshold, *, scale=1., **kwargs):
    """Segments preserve Cartesian direction; length = amplitude * scale metres/SI."""
    if not np.isfinite(scale) or scale <= 0:
        raise ValueError("Vector scale must be finite and positive")
    ids, sampling = selected_cells(model, "amplitude", threshold, **kwargs)
    vectors = np.column_stack([model.properties[k][ids] for k in ("x", "y", "z")])
    starts = model.centers[ids]
    return {"segments": np.stack([starts, starts + scale*vectors], axis=1),
            "values": model.properties["amplitude"][ids], "indices": ids, "sampling": sampling}


def isosurfaces(model, property, levels, *, resolution=None, max_samples=2_000_000,
                max_faces=100_000, cancel=None):
    """Marching cubes on real XYZ samples; reject oversized grids before allocation.

    Adaptive meshes use an explicit regular spacing. No inactive/undefined sample
    participates in a triangle, including around terrain and holes.
    """
    levels = np.asarray(levels, dtype=float)
    if levels.ndim != 1 or not 1 <= len(levels) <= 8 or not np.isfinite(levels).all():
        raise ValueError("Provide one to eight finite isovalues")
    step = np.broadcast_to(model.widths.min(axis=0) if resolution is None else resolution, (3,)).copy()
    if not np.isfinite(step).all() or np.any(step <= 0):
        raise ValueError("Resolution must be finite and positive")
    shape = np.ceil(np.diff(model.bounds, axis=0)[0] / step)
    if np.any(shape < 2) or np.prod(shape.astype(object)) > max_samples:
        raise ValueError("3D sample limit exceeded; increase sampling spacing")
    shape = shape.astype(int)
    step = (model.bounds[1]-model.bounds[0]) / shape
    origin = model.bounds[0] + step/2
    grid = np.empty(tuple(shape), dtype=np.float32)
    yy, zz = np.meshgrid(np.arange(shape[1]), np.arange(shape[2]), indexing="ij")
    for x in range(shape[0]):
        checkpoint(cancel)
        points = origin + np.column_stack([np.full(yy.size, x), yy.ravel(), zz.ravel()])*step
        grid[x] = model.sample(points, property).reshape(yy.shape)
    valid = np.isfinite(grid)
    cubes = np.ones(tuple(shape-1), bool)
    for dx, dy, dz in product((0, 1), repeat=3):
        cubes &= valid[dx:shape[0]-1+dx, dy:shape[1]-1+dy, dz:shape[2]-1+dz]
    # Coarse sampling must not bridge a smaller inactive cell between samples.
    # Rasterize inactive cell boxes into cube support with a 3D difference grid.
    inactive = np.flatnonzero(~model.active)
    if len(inactive):
        blocked = np.zeros(tuple(shape), dtype=np.int32)
        for start in range(0, len(inactive), 65536):
            checkpoint(cancel)
            ids = inactive[start:start+65536]
            low = np.maximum(np.floor((model.lower[ids]-origin)/step), 0).astype(int)
            high = np.minimum(np.ceil((model.upper[ids]-origin)/step), shape-1).astype(int)
            inside = np.all(high > low, axis=1)
            low, high = low[inside], high[inside]
            for corner in product((0, 1), repeat=3):
                indices = np.where(corner, high, low)
                np.add.at(blocked, tuple(indices.T), (-1)**sum(corner))
        for axis in range(3):
            blocked.cumsum(axis=axis, dtype=np.int32, out=blocked)
        cubes &= blocked[:-1, :-1, :-1] == 0
    if not cubes.any():
        return []
    finite = grid[valid]
    grid[~valid] = float(finite.min())
    from skimage.measure import marching_cubes

    surfaces, total = [], 0
    for level in levels:
        checkpoint(cancel)
        if not finite.min() < level < finite.max():
            continue
        vertices, faces, _, _ = marching_cubes(grid, float(level), allow_degenerate=False)
        cell = np.minimum(np.floor(vertices[faces].mean(axis=1)).astype(int), shape-2)
        faces = faces[cubes[tuple(cell.T)]]
        total += len(faces)
        if total > max_faces:
            raise ValueError("3D triangle limit exceeded; increase sampling spacing")
        if len(faces):
            surfaces.append(Surface(origin + vertices*step, faces, float(level)))
    checkpoint(cancel)
    return surfaces


def mesh_box(model):
    """Return the twelve real-coordinate edges of the full cell mesh bounds."""
    vertices = np.array(list(product(*model.bounds.T)))
    return np.array([[a, b] for i, a in enumerate(vertices) for b in vertices[i+1:]
                     if np.count_nonzero(a != b) == 1])


def terrain_surface(points, *, limit=20000, cancel=None):
    """Triangulate recorded terrain XYZ only, never infer ground from receivers."""
    points = np.asarray(points, dtype=float)
    if points.ndim != 2 or points.shape[1] != 3 or not np.isfinite(points).all():
        raise ValueError("Terrain must be finite Nx3")
    if len(points) > limit:
        raise ValueError("Terrain point limit exceeded")
    checkpoint(cancel)
    faces = Delaunay(points[:, :2]).simplices
    checkpoint(cancel)
    return Surface(points.copy(), faces, 0.)


def build_scene(model, property, representation, levels, *, resolution=None, stride=1,
                limit=20000, vector_scale=1., vertical_axis="elevation", drape=None,
                terrain_override=None, cancel=None):
    """Build plain arrays only; callers create host layers after task completion."""
    levels = list(levels)
    if not levels:
        raise ValueError("At least one threshold is required")
    scene = {"box": mesh_box(model), "property": property, "units": model.units[property],
             "surfaces": [], "voxels": None, "vectors": None, "terrain": None, "drape": None,
             "graduations": tuple(cage_graduations(model.bounds, vertical_axis)),
             "north": grid_north(model.bounds), "vertical_axis": vertical_axis}
    if representation == "surfaces":
        scene["surfaces"] = isosurfaces(model, property, levels, resolution=resolution, cancel=cancel)
    elif representation == "voxels":
        scene["voxels"] = voxels(model, property, min(levels), stride=stride, limit=limit, cancel=cancel)
    elif representation == "blocks":
        scene["blocks"] = block_faces(model, property, min(levels), limit=limit, cancel=cancel)
    elif representation == "vectors":
        scene["vectors"] = vector_glyphs(model, min(levels), scale=vector_scale, stride=stride, limit=limit, cancel=cancel)
        scene["property"], scene["units"] = "amplitude", model.units["amplitude"]
    else:
        raise ValueError("Unknown representation")
    terrain = getattr(model, "terrain", None)
    if terrain_override is not None:
        scene["terrain"] = terrain_override
    elif terrain is not None:
        scene["terrain"] = terrain_surface(terrain, cancel=cancel)
    checkpoint(cancel)
    if drape is not None:
        scene["drape"] = drape_on_terrain(drape, scene["terrain"], cancel=cancel)
    return scene
