"""Scalar raster classification and colour calculations for scene maps."""

import re

import numpy as np

from .geophysical_presets import infer_geophysical_preset
from .inversion_cartography import _clip_triangle


def raster_product(name, units=""):
    """Classify a grid from product tokens and band units without reading its values."""
    unit = str(units or "").casefold().replace("µ", "u").replace("μ", "u").strip()
    tokens = set(re.findall(r"[^\W_]+", name.casefold()))
    angle = "degrees" if unit in {"°", "deg", "degree", "degrees", "grado", "grados", "grau", "graus"} else unit
    product = infer_geophysical_preset(f"{name} {angle.split('/')[0]}")
    if product and product != "dem":
        return product
    if re.match(r"^(nt|mgal|ugal|rad(?:ian[es]?)?|deg(?:rees?)?|gra[du]os?|si)(?:\b|/)", unit) or unit == "°":
        if unit.startswith("nt"):
            return "tmi"
        return "bouguer" if unit.startswith(("mgal", "ugal")) else "scalar"
    if product == "dem" or unit in {"m", "meter", "meters", "metre", "metres", "metros"} or tokens & {
        "dem", "mde", "dsm", "srtm", "elev", "elevation", "elevacion", "elevación", "elevação", "altura", "dtm",
    }:
        return "dem"
    return "scalar"


def stretch(values, mode):
    """Return normalized cells and a piecewise linear transfer in physical units."""
    values = np.asarray(values, dtype=float)
    valid = np.isfinite(values)
    finite = values[valid]
    if not finite.size:
        raise ValueError("The map has no finite cells")
    if mode == "equalized":
        levels, counts = np.unique(finite, return_counts=True)
        fractions = counts.cumsum() - counts / 2
        fractions = (fractions - fractions[0]) / (fractions[-1] - fractions[0]) if len(levels) > 1 else [.5]
    elif mode in {"linear", "percentile"}:
        levels = np.percentile(finite, [2, 98]) if mode == "percentile" else [finite.min(), finite.max()]
        if levels[0] == levels[-1] and finite.min() != finite.max():
            levels = [finite.min(), finite.max()]
        fractions = [0., 1.] if levels[0] != levels[-1] else [.5, .5]
    else:
        raise ValueError(f"Unknown raster stretch: {mode}")
    scaled = np.full(values.shape, np.nan)
    scaled[valid] = np.interp(finite, levels, fractions)
    return scaled, np.asarray(levels), np.asarray(fractions)


def hillshade(values, dx, dy, azimuth=315., altitude=45., intensity=.55):
    """Return a colour multiplier on north-up cells, with neutral NoData.

    dx and dy are positive scene distances. The flat-surface illumination
    is the neutral point so a uniform surface keeps the underlying colours.
    """
    values = np.asarray(values, dtype=float)
    finite = np.isfinite(values)
    slopes = []
    for axis, spacing in ((1, dx), (0, -dy)):
        previous = np.roll(values, 1, axis)
        following = np.roll(values, -1, axis)
        if axis == 1:
            previous[:, 0], following[:, -1] = np.nan, np.nan
        else:
            previous[0, :], following[-1, :] = np.nan, np.nan
        has_previous, has_following = np.isfinite(previous), np.isfinite(following)
        delta = np.where(has_following, following, values) - np.where(has_previous, previous, values)
        count = np.maximum(has_previous.astype(int) + has_following, 1)
        slopes.append(np.where(finite, delta / (count * spacing), 0.))
    east, north = slopes
    azimuth, altitude = np.deg2rad([azimuth, altitude])
    vertical = np.sin(altitude)
    light = (vertical - np.cos(altitude) * (east * np.sin(azimuth) + north * np.cos(azimuth)))
    light = (light / np.sqrt(1. + east**2 + north**2)).clip(0., 1.)
    return np.where(finite, 1. + intensity * (light - vertical), 1.)


def relief_nodes(values, base, exaggeration):
    """Interpolate valid cell centres to shared corners for continuous relief."""
    values = np.asarray(values, dtype=float)
    centered = (values - np.nanmedian(values)) * exaggeration
    valid = np.isfinite(centered)
    total = np.zeros(np.asarray(values.shape) + 1)
    count = np.zeros_like(total)
    for row in (0, 1):
        for col in (0, 1):
            target = np.s_[row:row + values.shape[0], col:col + values.shape[1]]
            total[target] += np.where(valid, centered, 0.)
            count[target] += valid
    return base + total / np.maximum(count, 1)


def sample_terrain(x, y, triangles, checkpoint=lambda: None):
    """Interpolate triangular terrain on the raster cell centres."""
    result = np.full((len(y), len(x)), np.nan)
    for triangle in triangles:
        checkpoint()
        xy = triangle[:, :2]
        low, high = xy.min(axis=0), xy.max(axis=0)
        col_start = np.searchsorted(x, low[0], side="left")
        col_stop = np.searchsorted(x, high[0], side="right")
        row_start = np.searchsorted(y, low[1], side="left")
        row_stop = np.searchsorted(y, high[1], side="right")
        if col_start == col_stop or row_start == row_stop:
            continue
        transform = (xy[1:] - xy[0]).T
        if abs(np.linalg.det(transform)) < 1e-12:
            continue
        east, north = np.meshgrid(x[col_start:col_stop], y[row_start:row_stop])
        delta = np.stack((east, north), axis=-1) - xy[0]
        a, b = np.moveaxis(delta @ np.linalg.inv(transform).T, -1, 0)
        inside = (a >= -1e-9) & (b >= -1e-9) & (a + b <= 1. + 1e-9)
        z = triangle[:, 2]
        result[row_start:row_stop, col_start:col_stop][inside] = (z[0] + a * (z[1] - z[0]) + b * (z[2] - z[0]))[inside]
    return result[::-1]


def raster_cells_on_terrain(nodes, values, triangles, *, offset=0., checkpoint=lambda: None):
    """Preserve raster-cell colours while interpolating Z from a coarser DEM mesh."""
    x, y = nodes[0, :, 0], nodes[::-1, 0, 1]
    elevation = sample_terrain(x, y, triangles, checkpoint)
    nodes = nodes.copy()
    nodes[..., 2] = elevation + offset
    finite = np.isfinite(elevation)
    covered = finite[:-1, :-1] & finite[1:, :-1] & finite[1:, 1:] & finite[:-1, 1:]
    records = []
    for i, (row, col) in enumerate(zip(*np.where(covered & np.isfinite(values)))):
        if i % 256 == 0:
            checkpoint()
        records.append((nodes[[row, row + 1, row + 1, row], [col, col, col + 1, col + 1]], values[row, col], i))
    return records


def sampled_drape(nodes, values, triangles, *, offset=0., anchors=None, keep_nodata=False, checkpoint=lambda: None):
    """Use one colour sample per terrain face when cell clipping is too dense."""
    x, y = nodes[0, :, 0], nodes[::-1, 0, 1]
    west, east, south, north = x[0], x[-1], y[0], y[-1]
    footprint = np.array([[west, south], [east, south], [east, north], [west, north]])
    records = []
    for triangle in triangles:
        checkpoint()
        xy = triangle[:, :2]
        if (xy[:, 0].max() <= west or xy[:, 0].min() >= east or xy[:, 1].max() <= south or xy[:, 1].min() >= north
                or abs(np.linalg.det((xy[1:] - xy[0]).T)) <= 1e-12):
            continue
        polygon = _clip_triangle(np.asarray(triangle, dtype=float), footprint)
        if len(polygon) < 3:
            continue
        center_x, center_y = polygon[:, :2].mean(axis=0)
        col = np.searchsorted(x, center_x, side="left") - 1
        row = len(y) - 1 - np.searchsorted(y, center_y, side="left")
        if not (0 <= row < values.shape[0] and 0 <= col < values.shape[1]):
            continue
        if not keep_nodata and not np.isfinite(values[row, col]):
            continue
        index = len(records)
        if anchors is not None:
            anchors[index] = {"terrain_anchor": ((triangle.sum(axis=0) + triangle[0]) / 4).tolist()}
        polygon[:, 2] += offset
        records.append((polygon, values[row, col], index))
    return records


def texture_uv(xy, extent):
    """Map scene XY to raster UV with its origin at the upper-left pixel edge."""
    west, south, east, north = extent
    return (np.asarray(xy) - [west, north]) / [east - west, south - north]


def mask_drape_faces(triangles, valid, extent):
    """Clip triangles to valid texture cells while retaining planar terrain Z."""
    west, south, east, north = extent
    rows, columns = valid.shape
    x = np.linspace(west, east, columns + 1)
    y = np.linspace(north, south, rows + 1)
    if valid.all():
        yield from triangles
        return
    for triangle in triangles:
        uv = texture_uv(triangle[:, :2], extent) * [columns, rows]
        c0, r0 = np.maximum(0, np.floor(uv.min(axis=0)).astype(int))
        c1, r1 = np.minimum([columns, rows], np.ceil(uv.max(axis=0)).astype(int))
        cells = valid[r0:r1, c0:c1]
        if not cells.any():
            continue
        if cells.all():
            yield triangle
            continue
        padded = np.pad(cells, ((0, 0), (1, 1)))
        spans = [tuple(np.flatnonzero(row[1:] != row[:-1])) for row in padded]
        start = 0
        for end, next_spans in enumerate([*spans[1:], ()], 1):
            if next_spans == spans[start] and end < len(spans):
                continue
            top, bottom = y[r0 + start], y[r0 + end]
            for a, b in zip(spans[start][::2], spans[start][1::2]):
                left, right = x[c0 + a], x[c0 + b]
                rect = np.array([[left, bottom], [right, bottom], [right, top], [left, top]])
                clipped = _clip_triangle(triangle.copy(), rect)
                for i in range(1, len(clipped) - 1):
                    face = clipped[[0, i, i + 1]]
                    if abs(np.linalg.det(np.diff(face[:, :2], axis=0))) > 1.e-12:
                        yield face
            start = end
