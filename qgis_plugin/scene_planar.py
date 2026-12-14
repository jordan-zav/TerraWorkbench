"""Bake bounded raster samples into a durable horizontal or vertical map."""

from dataclasses import asdict
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import numpy as np
from osgeo import gdal

from ..terraworkbench_core.inversion_viewer import ColorState
from ..terraworkbench_core.scene_drop_read import checkpoint
from ..terraworkbench_core.scene_raster_style import raster_cells_on_terrain, relief_nodes, sampled_drape
from .inversion_scene import write_scene
from .scene_drop_import import _transform
from .scene_map_drape import DRAPE_CELL_LIMIT, DrapeCellLimit, draped_cells, terrain_faces
from .scene_raster_kind import RGB, is_image
from .scene_raster_style import raster_ramp, style_samples


MAX_MAP_CELLS = 30_000
TEXTURE_CELL_THRESHOLD = MAX_MAP_CELLS
MAX_TEXTURE_SIDE = 2048


def raster_samples(dataset, nx, ny, *, texture=False):
    def sample(band):
        values = band.ReadAsArray(buf_xsize=nx, buf_ysize=ny).astype(float)
        valid = band.GetMaskBand().ReadAsArray(buf_xsize=nx, buf_ysize=ny) != 0
        return np.where(valid, values * (band.GetScale() or 1.) + (band.GetOffset() or 0.), np.nan)

    band = dataset.GetRasterBand(1)
    values = sample(band)
    bands = {dataset.GetRasterBand(i).GetColorInterpretation(): dataset.GetRasterBand(i)
             for i in range(1, dataset.RasterCount + 1)}
    if all(key in bands for key in RGB):
        colors = np.stack([sample(bands[key]) for key in RGB], axis=-1)
    elif (table := band.GetColorTable()) is not None:
        entries = np.array([table.GetColorEntry(i) for i in range(table.GetCount())])
        valid = np.isfinite(values) & (values >= 0) & (values < len(entries))
        rgba = entries[np.where(valid, values, 0).astype(int)]
        colors = np.where((valid & (rgba[..., 3] != 0))[..., None], rgba[..., :3], np.nan)
    elif is_image(dataset) and dataset.RasterCount >= 3:
        colors = np.stack([sample(dataset.GetRasterBand(i)) for i in (1, 2, 3)], axis=-1)
    elif is_image(dataset):
        colors = np.repeat(values[..., None], 3, axis=-1)
    elif texture:
        rgba = np.zeros((ny, nx, 4), dtype=np.uint8)
        rgba[..., 3] = np.isfinite(values) * 255
        return values, False, rgba
    else:
        return values, {}
    valid = np.isfinite(colors).all(axis=-1)
    if gdal.GCI_AlphaBand in bands:
        alpha = np.nan_to_num(sample(bands[gdal.GCI_AlphaBand])).clip(0, 255).astype(np.uint8)
        valid &= alpha > 0
    else:
        alpha = 255
    if texture:
        rgba = np.empty((ny, nx, 4), dtype=np.uint8)
        rgba[..., :3] = np.rint(np.nan_to_num(colors).clip(0, 255)).astype(np.uint8)
        rgba[..., 3] = np.where(valid, alpha, 0)
        return np.where(valid, values, np.nan), True, rgba
    colors = np.rint(np.nan_to_num(colors).clip(0, 255)).astype(np.int32)
    red, green, blue = np.moveaxis(colors, -1, 0)
    codes = red * 65536 + green * 256 + blue
    if np.unique(codes[valid]).size > 216:
        red, green, blue = np.moveaxis(np.rint(colors / 51).astype(np.int32) * 51, -1, 0)
        codes = red * 65536 + green * 256 + blue
    values = np.where(valid, codes, np.nan)
    palette = {str(code): f"#{code:06x}" for code in np.unique(codes[valid])}
    return values, palette


def _map_grid(ds, placement, crs, nx, ny):
    mask = {"dstAlpha": True} if is_image(ds) else {"outputType": gdal.GDT_Float32, "dstNodata": float("nan")}
    if ds.GetSpatialRef() is None:
        mask["srcSRS"] = crs
    grid = gdal.Warp("", ds, format="MEM", dstSRS=crs, outputBounds=placement["coordinates"][1:],
                     width=nx, height=ny, **mask)
    if grid is None:
        raise ValueError("Cannot reproject map raster")
    return grid


def _drape_texture(source, path, placement, crs, style, triangles, cancel):
    limit = min(1., MAX_TEXTURE_SIDE / max(source.RasterXSize, source.RasterYSize))
    nx, ny = max(1, round(source.RasterXSize * limit)), max(1, round(source.RasterYSize * limit))
    bounds = placement["coordinates"][1:]
    west, south, east, north = bounds
    dataset = (source if placement.get("rendered") or source.GetGeoTransform(can_return_null=True) is None else
               _map_grid(source, placement, crs, nx, ny))
    values, image, rgba = raster_samples(dataset, nx, ny, texture=True)
    checkpoint(cancel)
    if not rgba[..., 3].any():
        raise ValueError("The map has no finite cells or coordinates")
    state = None
    if style or not image:
        options = style or {"ramp": raster_ramp("scalar"), "stretch": "linear", "shade": "none"}
        axes = np.linspace(west, east, nx + 1), np.linspace(south, north, ny + 1)
        rgba, state = style_samples(values, image, axes, options, triangles, lambda: checkpoint(cancel), texture=rgba)
    output = gdal.GetDriverByName("MEM").Create("", nx, ny, 4, gdal.GDT_Byte)
    for i, (band, interpretation) in enumerate(zip(np.moveaxis(rgba, -1, 0), (*RGB, gdal.GCI_AlphaBand)), 1):
        checkpoint(cancel)
        target = output.GetRasterBand(i)
        target.SetColorInterpretation(interpretation)
        target.WriteArray(band)
    result = gdal.GetDriverByName("PNG").CreateCopy(str(path.with_suffix(".png")), output, options=["ZLEVEL=3"])
    if result is None:
        raise OSError("Cannot write drape texture")
    result = None
    return {"extent": list(bounds), "size": [nx, ny]}, state


def map_nodes(dataset, nx, ny, placement, crs):
    u, v = np.meshgrid(np.linspace(0., 1., nx + 1), np.linspace(0., 1., ny + 1))
    coords = placement["coordinates"]
    if placement["mode"] == "vertical":
        x1, y1, x2, y2, bottom, top = coords
        if (x1, y1) == (x2, y2) or bottom >= top:
            raise ValueError("A vertical map requires distinct endpoints and bottom < top")
        return np.stack((x1 + u * (x2 - x1), y1 + u * (y2 - y1), top - v * (top - bottom)), axis=-1)
    z, xmin, ymin, xmax, ymax = coords
    affine, srs = dataset.GetGeoTransform(can_return_null=True), dataset.GetSpatialRef()
    if affine is not None and srs is not None and not placement.get("use_extent"):
        x, y = u * dataset.RasterXSize, v * dataset.RasterYSize
        nodes = np.stack((affine[0] + affine[1] * x + affine[2] * y,
                          affine[3] + affine[4] * x + affine[5] * y, np.full_like(u, z)), axis=-1)
        return _transform(nodes.reshape(-1, 3), {"crs": srs.ExportToWkt(), "scene_crs": crs}).reshape(nodes.shape)
    if xmin >= xmax or ymin >= ymax:
        raise ValueError("A horizontal map requires increasing X and Y extents")
    return np.stack((xmin + u * (xmax - xmin), ymax - v * (ymax - ymin), np.full_like(u, z)), axis=-1)


def planar_asset(source, destination, placement, scene, *, cancel=None):
    source = Path(source)
    path = Path(destination) / f"scene-map-{uuid4().hex}.gpkg"
    raster = source
    if source.suffix.lower() == ".grd":
        from .data_import import import_survey_grid

        raster, _ = import_survey_grid(source, path.with_suffix(".tif"))
    ds = gdal.OpenEx(str(raster), gdal.OF_RASTER | gdal.OF_READONLY)
    if ds is None or not ds.RasterCount:
        raise ValueError("Cannot read map raster")
    mode = placement["mode"]
    style = placement.get("raster_style")
    on_terrain = mode in {"drape", "floating"}
    textured = on_terrain and ds.RasterXSize * ds.RasterYSize > TEXTURE_CELL_THRESHOLD
    source_ds = ds
    resolution = min(256, placement.get("resolution") or (256 if on_terrain else 64))
    reduction = min(1., resolution / max(ds.RasterXSize, ds.RasterYSize),
                    np.sqrt(MAX_MAP_CELLS / (ds.RasterXSize * ds.RasterYSize)))
    nx, ny = max(1, int(ds.RasterXSize * reduction)), max(1, int(ds.RasterYSize * reduction))
    affine = ds.GetGeoTransform(can_return_null=True)
    if placement.get("source_extent") and affine is not None and mode != "vertical":
        columns = np.array([0, ds.RasterXSize, 0, ds.RasterXSize])
        rows = np.array([0, 0, ds.RasterYSize, ds.RasterYSize])
        corners = np.stack((affine[0] + affine[1]*columns + affine[2]*rows,
                            affine[3] + affine[4]*columns + affine[5]*rows, np.zeros(4)), axis=-1)
        if ds.GetSpatialRef() is not None:
            corners = _transform(corners, {"crs": ds.GetProjection(), "scene_crs": scene["crs"]})
        low, high = corners[:, :2].min(axis=0), corners[:, :2].max(axis=0)
        placement = dict(placement, coordinates=(placement["coordinates"][0], *low.tolist(), *high.tolist()))
    if (on_terrain or style and mode != "vertical") and not placement.get("rendered") and affine is not None:
        ds = _map_grid(ds, placement, scene["crs"], nx, ny)
    values, palette = raster_samples(ds, nx, ny)
    nodes = map_nodes(ds, nx, ny, placement, scene["crs"])
    triangles = None
    checkpoint(cancel)
    rows, cols = np.where(np.isfinite(values))
    if (not len(rows) and not textured) or not np.isfinite(nodes).all():
        raise ValueError("The map has no finite cells or coordinates")
    if on_terrain or style and style["shade"] == "terrain":
        triangles = terrain_faces(placement["terrain"], scene["crs"], cancel,
                                  resolution=max(8, min(96 if textured else 128, resolution)))
    if mode == "relief":
        nodes[..., 2] = relief_nodes(values, placement["coordinates"][0], placement["relief_scale"])
    state = None
    if style and not textured:
        values, palette, state = style_samples(values, palette, nodes, style, triangles, lambda: checkpoint(cancel))
    anchors = None
    terrain_lift = 0.
    simplified = False
    texture_cells = False
    texture = None
    if on_terrain:
        terrain = placement["terrain"]
        if mode == "drape" and terrain["kind"] == "surface":
            anchors = {}
        terrain_lift = terrain.get("display_lift", 0.)
        offset = placement["coordinates"][0]
        if textured:
            records = sampled_drape(nodes, values, triangles, offset=offset, anchors=anchors,
                                    keep_nodata=True, checkpoint=lambda: checkpoint(cancel))
            if records:
                texture, state = _drape_texture(source_ds, path, placement, scene["crs"], style, triangles, cancel)
        else:
            records, simplified, texture_cells = _cell_records(nodes, values, triangles, offset, anchors, cancel)
        if not records:
            raise ValueError("The map and the selected terrain do not overlap")
    else:
        records = [(nodes[[r, r + 1, r + 1, r], [c, c, c + 1, c + 1]], values[r, c], i)
                   for i, (r, c) in enumerate(zip(rows, cols))]
    options = placement.get("color_state")
    transfer = state or (ColorState(**options) if options and not palette
                         else ColorState.from_values("context", values[rows, cols] if len(rows) else [0.]))
    used = {str(int(row[1])) for row in records if np.isfinite(row[1])} if palette else ()
    packed = polygon_asset(source, path, records, transfer, scene, palette={key: palette[key] for key in used},
                           title=placement.get("title"), attributes=anchors, display_lift=terrain_lift, cancel=cancel)
    packed["record"].update(map_placement=placement, map_scalar=state is not None, map_sampled=simplified,
                            map_texture_cells=texture_cells,
                            map_placement_mode=placement["mode"],
                            units=placement.get("units", "1"))
    if texture:
        packed["record"]["map_texture"] = texture
    return packed


def _cell_records(nodes, values, triangles, offset, anchors, cancel):
    try:
        if len(triangles) > DRAPE_CELL_LIMIT:
            raise DrapeCellLimit
        return draped_cells(nodes, values, triangles, offset=offset, anchors=anchors, cancel=cancel), False, False
    except DrapeCellLimit:
        if anchors is not None:
            anchors.clear()
        records = (raster_cells_on_terrain(nodes, values, triangles, offset=offset,
                   checkpoint=lambda: checkpoint(cancel)) if anchors is None and values.size >= 1024 else [])
        if records:
            return records, True, True
        return sampled_drape(nodes, values, triangles, offset=offset, anchors=anchors,
                             checkpoint=lambda: checkpoint(cancel)), True, False


def polygon_asset(source, path, records, state, scene, *, palette=None, kind="planar_map", title=None,
                  attributes=None, display_lift=0., cancel=None):
    points = np.concatenate([row[0] for row in records])
    low, high = points.min(axis=0), points.max(axis=0)
    pad = np.maximum(1. - (high - low), 0.) / 2
    bounds = np.stack((low - pad, high + pad))
    model = SimpleNamespace(bounds=bounds, crs=scene["crs"])
    field = "" if palette or kind != "planar_map" else "value"
    title = title or source.stem
    context = SimpleNamespace(title=title, field=field, geometry="polygon", records=records,
                              attributes=attributes, state=state, category="import")
    data = dict(box=(), context=[context], surfaces=(), voxels=None, vectors=None, terrain=None,
                property="value", units="1", context_lifts={"context_0": display_lift})
    record = write_scene(data, model, path, exaggeration=scene["ve"], pivot=scene["pivot"], cancel=cancel)
    record["imported"] = True
    record["import_kind"] = kind
    record["color_state"] = asdict(state)
    record["context"]["context_0"] = [title, field, "polygon", asdict(state)]
    record["title"] = title
    if attributes is not None:
        record["map_terrain_anchor"] = True
    if palette:
        record["map_palette"] = palette
    return dict(source=str(source), record=record, bounds=bounds.tolist(), crs=model.crs,
                category="surfaces", vertical=scene["vertical"])
