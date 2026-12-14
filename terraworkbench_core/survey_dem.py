"""Terrain, residuals and clearance from survey observations in metres."""


import os
from pathlib import Path
import warnings

import numpy as np

from .gridding_methods import DistanceGridder
from .inversion_scene import checkpoint

GEOID_GRID = "us_nga_egm08_25.tif"
EGM2008_CRS = "EPSG:4326+3855"


class GeoidUnavailable(ValueError):
    """The required local EGM2008 operation is unavailable."""


def local_geoid_operation(source, target, *, names=None):
    """Find a strict PROJ operation backed by identifiable local grid files."""
    from pyproj import datadir
    from pyproj.transformer import TransformerGroup

    paths = [*datadir.get_data_dir().split(os.pathsep), datadir.get_user_data_dir()]
    for key in ("PROJ_DATA", "PROJ_LIB", "PROJ_USER_WRITABLE_DIRECTORY"):
        if os.environ.get(key):
            paths.extend(os.environ[key].split(os.pathsep))
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", message="Best transformation is not available.*")
        group = TransformerGroup(source, target, always_xy=True, allow_ballpark=False)
    for operation in group.transformers:
        grids = [grid for step in operation.operations for grid in step.grids]
        if "vgridshift" not in operation.definition or not grids:
            continue
        if names and not any(grid.short_name in names for grid in grids):
            continue
        if all(grid.available and (
            Path(grid.full_name).is_file() or any((Path(directory) / grid.short_name).is_file() for directory in paths)
        ) for grid in grids):
            return operation
    return None


def egm2008_operation():
    """Select the local WGS 84 ellipsoid to EGM2008 height operation."""
    return local_geoid_operation("EPSG:4979", EGM2008_CRS, names={GEOID_GRID, "egm08_25.gtx"})


def egm2008_height(xy, z, crs, reference, undulation=None):
    """Use the declared height reference and preserve missing input heights."""
    z = np.asarray(z, dtype=float)
    if reference == "egm2008":
        return z.copy(), "EGM2008"
    if reference != "ellipsoidal":
        raise ValueError("Declare EGM2008 or WGS 84 ellipsoidal heights.")
    if undulation is not None:
        if not np.isfinite(undulation):
            raise ValueError("Geoid undulation must be finite.")
        return orthometric_height(z, undulation), f"H = h − N; N = {undulation:g} m"
    from pyproj import CRS, Transformer

    vertical = egm2008_operation()
    if vertical is None:
        raise GeoidUnavailable(GEOID_GRID)
    finite = np.isfinite(z)
    result = np.full(z.shape, np.nan)
    if not finite.any():
        return result, f"EPSG:4979 → {EGM2008_CRS} ({vertical.definition})"
    horizontal = Transformer.from_crs(CRS(crs).to_2d(), "EPSG:4326", always_xy=True, allow_ballpark=False)
    x, y = np.asarray(xy)[finite].T
    h = z[finite]
    if len(h) == 1:
        x, y, h = map(lambda value: value.item(), (x, y, h))
    lon, lat = horizontal.transform(x, y, errcheck=True)
    result[finite] = vertical.transform(lon, lat, h, errcheck=True)[2]
    if not np.isfinite(result[finite]).all():
        raise ValueError("The PROJ geoid grid does not cover all finite survey positions.")
    return result, f"EPSG:4979 → {EGM2008_CRS} ({vertical.definition})"


def orthometric_height(height, undulation):
    """Convert ellipsoidal h to EGM2008 height H using H = h − N."""
    return np.asarray(height, dtype=float) - np.asarray(undulation, dtype=float)


def terrain_observations(height, altimeter=None):
    """Use a terrain channel directly, or subtract a nonnegative range from sensor Z."""
    height = np.asarray(height, dtype=float)
    if altimeter is None:
        return height.copy()
    ranges = np.asarray(altimeter, dtype=float)
    if ranges.shape != height.shape:
        raise ValueError("Sensor and altimeter readings must align.")
    return np.where(np.isfinite(ranges) & (ranges >= 0), height - ranges, np.nan)


def isolated_spikes(xy, terrain, groups, floor):
    """Flag isolated residuals against adjacent stations on the same ordered line."""
    result = np.zeros(len(terrain), dtype=bool)
    if floor <= 0:
        return result
    if not groups:
        from scipy.spatial import cKDTree

        ids = np.flatnonzero(np.isfinite(terrain))
        if len(ids) >= 7:
            _, neighbours = cKDTree(xy[ids]).query(xy[ids], k=7)
            near = np.where(neighbours == np.arange(len(ids))[:, None], np.nan, terrain[ids[neighbours]])
            center = np.nanmedian(near, axis=1)
            spread = np.nanmedian(np.abs(near - center[:, None]), axis=1)
            result[ids] = np.abs(terrain[ids] - center) > np.maximum(floor, 5 * 1.4826 * spread)
        return result
    for indices in groups:
        points, values = xy[indices], terrain[indices]
        if len(indices) < 5:
            continue
        step = np.linalg.norm(np.diff(points, axis=0), axis=1)
        span = step[:-1] + step[1:]
        ratio = np.divide(step[:-1], span, out=np.full_like(span, .5), where=span > 0)
        residuals = values[1:-1] - (values[:-2] * (1 - ratio) + values[2:] * ratio)
        finite = residuals[np.isfinite(residuals)]
        if not len(finite):
            continue
        center = np.median(finite)
        sigma = 1.4826 * np.median(np.abs(finite - center))
        candidates = np.abs(residuals - center) > max(floor, 5 * sigma)
        # A spike imposes about half its residual on each adjacent station.
        magnitude = np.nan_to_num(np.abs(residuals - center), nan=0.)
        stronger = magnitude > np.maximum(np.r_[0., magnitude[:-1]], np.r_[magnitude[1:], 0.])
        result[np.asarray(indices)[1:-1]] = candidates & stronger
    return result


def line_mask_distance(query, xy, groups, radius, *, cancel=None):
    """Return exact distances within the search radius to survey tracks or stations."""
    from scipy.spatial import cKDTree

    tree = cKDTree(xy)
    distances, _ = tree.query(query, distance_upper_bound=radius)
    starts, ends = [], []
    for group in groups:
        points = xy[group]
        starts.extend(points[:-1])
        ends.extend(points[1:])
    if not starts:
        return distances
    starts, ends = np.asarray(starts), np.asarray(ends)
    edges = ends - starts
    lengths = np.linalg.norm(edges, axis=1)
    # Bucket by segment length so a single long leg does not inflate every search.
    bins = np.floor(np.log2(np.maximum(lengths / radius, 1))).astype(int)
    for bucket in np.unique(bins):
        checkpoint(cancel)
        select = (bins == bucket) & (lengths > 0)
        if not select.any():
            continue
        a, e, length = starts[select], edges[select], lengths[select]
        centers = cKDTree(a + e / 2)
        search = radius + length.max() / 2
        for offset in range(0, len(query), 128):
            checkpoint(cancel)
            points = query[offset:offset + 128]
            for i, ids in enumerate(centers.query_ball_point(points, search)):
                if not ids:
                    continue
                delta, edge = points[i] - a[ids], e[ids]
                fraction = np.clip(np.einsum("ij,ij->i", delta, edge) / length[ids]**2, 0, 1)
                distance = np.linalg.norm(delta - fraction[:, None] * edge, axis=1).min()
                if distance <= radius:
                    distances[offset + i] = min(distances[offset + i], distance)
    return distances


def grid_terrain(xy, values, groups, cell, radius, *, cancel=None):
    """Interpolate with TerraWorkbench IDW and blank cells beyond survey support."""
    xy, values = np.asarray(xy, dtype=float), np.asarray(values, dtype=float)
    valid = np.isfinite(values)
    if valid.sum() < 3 or not np.isfinite([cell, radius]).all() or min(cell, radius) <= 0:
        raise ValueError("Gridding requires three usable observations and positive cell size and mask distance.")
    origin = xy[valid].min(axis=0) - min(radius, cell)
    counts = np.ceil((xy[valid].max(axis=0) + min(radius, cell) - origin) / cell)
    if np.prod(counts) > 250_000:
        raise ValueError("The terrain grid exceeds 250,000 cells. Increase cell size.")
    nx, ny = counts.astype(int)
    x = origin[0] + (np.arange(nx) + .5) * cell
    y = origin[1] + (ny - np.arange(ny) - .5) * cell
    query = np.column_stack((np.tile(x, ny), np.repeat(y, nx)))
    distances = line_mask_distance(query, xy, groups, radius, cancel=cancel)
    supported = np.flatnonzero(np.isfinite(distances))
    interpolator = DistanceGridder(xy[valid], values[valid])
    grid = np.full(len(query), np.nan, dtype=np.float32)
    for start in range(0, len(supported), 8192):
        checkpoint(cancel)
        indices = supported[start:start + 8192]
        grid[indices] = interpolator.evaluate(query[indices], 8, np.inf, 2., np.nan)
    return x, y, grid.reshape(ny, nx), distances.reshape(ny, nx)


def residual_statistics(values):
    """Summarize finite signed differences and flag a possible near-constant offset."""
    values = np.asarray(values, dtype=float)
    values = values[np.isfinite(values)]
    if not len(values):
        return {"count": 0}
    p05, median, p95 = np.percentile(values, (5, 50, 95))
    return dict(count=len(values), mean=float(values.mean()), median=float(median), std=float(values.std()),
                p05=float(p05), p95=float(p95),
                possible_datum_offset=bool(len(values) >= 10 and abs(median) >= 5
                                           and p95 - p05 <= abs(median) * .5))


def clearance_statistics(sensor, reference, groups, threshold, *, tracks=None):
    """Compute signed clearance and contiguous below-threshold runs per ordered line."""
    clearance = np.asarray(sensor, dtype=float) - np.asarray(reference, dtype=float)
    successors = ({(a, b) for trace in tracks for a, b in zip(trace[:-1], trace[1:])}
                  if tracks is not None else None)
    lines = []
    for name, indices in groups.items():
        values = clearance[indices]
        low = np.flatnonzero(np.isfinite(values) & (values < threshold))
        breaks = [i for i, (a, b) in enumerate(zip(low[:-1], low[1:]), 1)
                  if b != a + 1 or successors is not None and (indices[a], indices[b]) not in successors]
        runs = np.split(low, breaks) if len(low) else ()
        statistics = residual_statistics(values)
        statistics.pop("possible_datum_offset", None)
        finite = values[np.isfinite(values)]
        lines.append(dict(line=str(name), **statistics, minimum=float(finite.min()) if len(finite) else None,
                          below=len(low), segments=[(int(run[0])+1, int(run[-1])+1) for run in runs]))
    return clearance, lines


def blend_terrain(survey, reference, distance, radius):
    """Feather supported terrain to the reference using a smooth distance weight."""
    weight = 1 - np.clip(distance / radius, 0., 1.)
    weight = weight**2 * (3 - 2 * weight)
    return np.where(np.isfinite(survey), np.where(np.isfinite(reference),
                    reference + weight * (survey - reference), survey), reference)
