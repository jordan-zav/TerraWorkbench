"""Display-oriented GeoTIFF I/O with pixel-aligned bounds and history."""

import json
from math import isfinite
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

import numpy as np

from ..contracts import RasterLayer
from .core_bridge import ensure_core


class _RasterioMetadata:
    """Adapt Rasterio namespaces to the Core's GDAL metadata interface."""

    def __init__(self, dataset) -> None:
        self.dataset = dataset

    def GetMetadata(self, domain: str) -> dict:
        tags = self.dataset.tags(ns=domain)
        return self.dataset.tags() | tags


def _history(path: Path, dataset, tags: dict) -> dict | None:
    ensure_core()
    from terraworkbench_core.provenance import read_raster_history

    history = read_raster_history(path, dataset)
    if history is not None:
        return history
    # Older producers used free-form JSON instead of the Core schema.
    for key in ("TW_PROVENANCE", "PROVENANCE", "HISTORY", "TERNARY_RECIPE", "RECIPE"):
        try:
            value = json.loads(tags[key])
        except (KeyError, ValueError, TypeError, RecursionError):
            continue
        if isinstance(value, dict):
            return value
    for suffix in (".provenance.json", ".history.json"):
        names = (path.with_name(path.name + suffix), path.with_suffix(suffix))
        for companion in names:
            try:
                value = json.loads(companion.read_text(encoding="utf-8-sig"))
            except (OSError, ValueError, RecursionError):
                continue
            if isinstance(value, dict):
                return value
    return None


def _shape(height: int, width: int, max_dim: int) -> tuple[int, int]:
    ratio = min(1.0, max_dim / max(height, width))
    return max(1, round(height * ratio)), max(1, round(width * ratio))


def _scalar_grid(data: np.ndarray, mask: np.ndarray) -> np.ndarray:
    if mask.all():
        return data
    data = data.astype(np.result_type(data.dtype, np.float32), copy=False)
    data[~mask] = np.nan
    return data


def _decode_scalar(data, nodata, scale, offset):
    if scale == 1 and offset == 0:
        return data, nodata
    data = data.astype(np.float64, copy=False)
    # The reader already masked the packed sentinel. Keep it out of the
    # decoded value domain, where the same number may be a valid sample.
    return data * scale + offset, np.nan if nodata is not None else None


def _unit_tag(tags):
    tags = {key.casefold(): value for key, value in tags.items()}
    return tags.get("unittype") or tags.get("units", "")


def _color_grid(data: np.ndarray, mask: np.ndarray) -> np.ndarray:
    data = np.moveaxis(data, 0, -1)
    if not mask.all():
        if data.shape[2] == 3:
            rgba = np.empty((*mask.shape, 4), dtype=data.dtype)
            rgba[..., :3], rgba[..., 3] = data, 255
            data = rgba
        data[..., 3][~mask] = 0
    return np.ascontiguousarray(data)


def _rasterio_read(path: Path, max_dim: int) -> tuple:
    import rasterio
    from rasterio.vrt import WarpedVRT

    def read(src):
        height, width = _shape(src.height, src.width, max_dim)
        colored = src.count in (3, 4)
        if colored:
            names = tuple(item.name for item in src.colorinterp)
            if all(name in names for name in ("red", "green", "blue")):
                bands = [names.index(name) + 1 for name in ("red", "green", "blue")]
                if "alpha" in names:
                    bands.append(names.index("alpha") + 1)
                elif src.count == 4:
                    bands.append(next(band for band in range(1, 5) if band not in bands))
            else:
                bands = list(range(1, src.count + 1))
            data = src.read(bands, out_shape=(len(bands), height, width))
            mask = src.dataset_mask(out_shape=(height, width)) != 0
            return _color_grid(data, mask), True, tuple(src.bounds)
        data = src.read(1, out_shape=(height, width))
        mask = src.read_masks(1, out_shape=(height, width)) != 0
        return _scalar_grid(data, mask), False, tuple(src.bounds)

    with rasterio.open(path) as src:
        band_tags = src.tags(1)
        tags = src.tags()
        unit = band_tags.get("UNITTYPE") or src.units[0] or _unit_tag(band_tags) or _unit_tag(tags)
        crs = src.crs.to_string() if src.crs else ""
        history = _history(path, _RasterioMetadata(src), tags)
        transform = src.transform
        if transform.b or transform.d or transform.a <= 0 or transform.e >= 0:
            if not src.crs:
                # A plain unreferenced image has +y row order and no map CRS.
                if transform.is_identity or (not transform.b and not transform.d
                                              and transform.a > 0):
                    data, colored, _ = read(src)
                    left, bottom, right, top = src.bounds
                    if bottom > top and not transform.is_identity:
                        data = np.ascontiguousarray(data[::-1])
                    bounds = left, min(bottom, top), right, max(bottom, top)
                else:
                    raise ValueError("A rotated or mirrored raster needs a CRS for rendering")
            else:
                with WarpedVRT(src) as aligned:
                    data, colored, bounds = read(aligned)
        else:
            data, colored, bounds = read(src)
        nodata = src.nodata
        if not colored:
            data, nodata = _decode_scalar(data, nodata, src.scales[0], src.offsets[0])
        return data, bounds, crs, unit, nodata, colored, history


def _gdal_read(path: Path, max_dim: int) -> tuple:
    from osgeo import gdal

    src = gdal.Open(str(path))
    if src is None:
        raise ValueError(f"Could not open raster: {path}")
    band = src.GetRasterBand(1)
    tags = src.GetMetadata() or {}
    unit = band.GetUnitType() or _unit_tag(band.GetMetadata() or {}) or _unit_tag(tags)
    nodata = band.GetNoDataValue()
    scale, offset = band.GetScale(), band.GetOffset()
    history = _history(path, src, tags)
    crs = src.GetProjection() or ""
    srs = src.GetSpatialRef()
    if srs is not None and srs.GetAuthorityName(None) and srs.GetAuthorityCode(None):
        crs = f"{srs.GetAuthorityName(None)}:{srs.GetAuthorityCode(None)}"
    x, dx, rx, y, ry, dy = src.GetGeoTransform()
    if rx or ry or dx <= 0:
        if not crs:
            raise ValueError("A rotated or mirrored raster needs a CRS for rendering")
        src = gdal.Warp("", src, format="VRT")
        x, dx, _, y, _, dy = src.GetGeoTransform()
        band = src.GetRasterBand(1)
    width, height = src.RasterXSize, src.RasterYSize
    h, w = _shape(height, width, max_dim)
    bounds = x, min(y, y + height * dy), x + width * dx, max(y, y + height * dy)
    colored = src.RasterCount in (3, 4)
    if colored:
        data = src.ReadAsArray(buf_xsize=w, buf_ysize=h)
        mask = band.GetMaskBand().ReadAsArray(buf_xsize=w, buf_ysize=h) != 0
        # In an RGB dataset with a nodata value, a single missing component
        # does not imply that the entire pixel is missing.
        if nodata is not None and band.GetMaskFlags() == gdal.GMF_NODATA:
            mask = ~np.all(data[:3] == nodata, axis=0)
        data = _color_grid(data, mask)
    else:
        mask = band.GetMaskBand().ReadAsArray(buf_xsize=w, buf_ysize=h) != 0
        data = _scalar_grid(band.ReadAsArray(buf_xsize=w, buf_ysize=h), mask)
        data, nodata = _decode_scalar(
            data, nodata, 1 if scale is None else scale, 0 if offset is None else offset,
        )
    if dy > 0:
        data = np.ascontiguousarray(data[::-1])
    return data, bounds, crs, unit, nodata, colored, history


def load_raster_layer(path: str | Path, max_dim: int = 4096) -> RasterLayer:
    """Open a bounded-size preview, preserving its footprint, CRS and units."""
    if max_dim < 1:
        raise ValueError("max_dim must be positive")
    source = Path(path).expanduser().resolve()
    try:
        data, bounds, crs, unit, nodata, colored, history = _rasterio_read(source, max_dim)
    except ImportError:
        try:
            data, bounds, crs, unit, nodata, colored, history = _gdal_read(source, max_dim)
        except ImportError as exc:
            raise ImportError("Install terraworkbench-desktop[io] or GDAL to open rasters") from exc
    return RasterLayer(
        uuid5(NAMESPACE_URL, source.as_uri()).hex, source.stem, str(source),
        data, bounds, crs, unit, nodata, colored, provenance=history,
    )


def save_scalar_geotiff(
    path: str | Path, data: np.ndarray, bounds: tuple[float, float, float, float],
    crs: str = "", unit: str = "", nodata: float | None = None,
    provenance: dict | None = None,
) -> Path:
    """Write a north-up scalar grid with optional Core-format history."""
    import rasterio
    from rasterio.transform import from_bounds

    if data.ndim != 2 or not data.size:
        raise ValueError("Expected a nonempty two-dimensional scalar grid")
    xmin, ymin, xmax, ymax = bounds
    if not np.isfinite(bounds).all() or xmin >= xmax or ymin >= ymax:
        raise ValueError("Bounds must have finite, positive width and height")
    tags = None
    if provenance is not None:
        ensure_core()
        from terraworkbench_core.provenance import DOMAIN, metadata, validate

        tags = metadata(validate(provenance))
    output = Path(path)
    height, width = data.shape
    if np.issubdtype(data.dtype, np.floating):
        nodata = np.nan if nodata is None else nodata
        if not np.isfinite(data).all():
            data = np.where(np.isfinite(data), data, nodata)
    with rasterio.open(
        output, "w", driver="GTiff", height=height, width=width, count=1,
        dtype=data.dtype, transform=from_bounds(*bounds, width, height),
        crs=crs or None, nodata=nodata, compress="deflate",
    ) as dst:
        dst.write(data, 1)
        if unit:
            dst.set_band_unit(1, unit)
            dst.update_tags(1, UNITTYPE=unit)
        if tags is not None:
            dst.update_tags(ns=DOMAIN, **tags)
    return output


def sample_raster_value(
    layer: RasterLayer, x: float, y: float,
) -> float | tuple[int, ...] | None:
    """Sample the loaded preview in its CRS, with edge pixels included."""
    xmin, ymin, xmax, ymax = layer.bounds
    height, width = layer.data.shape[:2]
    if not width or not height or not (
        xmin <= x <= xmax and ymin <= y <= ymax and xmin < xmax and ymin < ymax
    ):
        return None
    col = min(width - 1, int((x - xmin) * width / (xmax - xmin)))
    row = min(height - 1, int((ymax - y) * height / (ymax - ymin)))
    value = layer.data[row, col]
    if layer.data.ndim == 3:
        if (not np.isfinite(value).all() or (len(value) == 4 and not value[3])
                or (layer.nodata is not None and np.all(value[:3] == layer.nodata))):
            return None
        return tuple(int(component) for component in value)
    return float(value) if isfinite(value) and value != layer.nodata else None
