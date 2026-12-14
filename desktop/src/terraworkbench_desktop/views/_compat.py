"""Adapters for the desktop engine and standalone view development."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field, replace
from functools import lru_cache
from pathlib import Path

import numpy as np
from PySide6.QtCore import QObject, Qt, Signal, Slot

from ..engine.i18n import tr

try:
    from ..contracts import ColormapSpec, CursorSyncState, RasterLayer, SurveyOverlay
except ImportError:

    @dataclass
    class ColormapSpec:
        name: str = "viridis"
        stretch: str = "p2_p98"
        vmin: float | None = None
        vmax: float | None = None
        hillshade: bool = False
        azimuth_deg: float = 315.0
        altitude_deg: float = 45.0
        hillshade_strength: float = 0.35
        opacity: float = 1.0
        reverse: bool = False

    @dataclass
    class RasterLayer:
        id: str
        name: str
        path: object
        data: np.ndarray
        bounds: tuple
        crs: str = ""
        unit: str = ""
        nodata: float | None = None
        is_rgba: bool = False
        visible: bool = True
        provenance: object = None
        colormap: ColormapSpec = field(default_factory=ColormapSpec)

    @dataclass
    class SurveyOverlay:
        survey_id: str
        name: str
        x: np.ndarray
        y: np.ndarray
        row_index: np.ndarray
        line: np.ndarray | None = None
        line_type: np.ndarray | None = None
        station: np.ndarray | None = None
        values: np.ndarray | None = None
        value_channel: str = ""
        crs: str = ""
        vertical_datum: str = ""
        is_station_survey: bool = False
        hull_xy: np.ndarray | None = None
        visible: bool = True
        unit: str = ""
        colormap: ColormapSpec = field(default_factory=ColormapSpec)

    @dataclass
    class CursorSyncState:
        survey_id: str
        row: int
        x: float
        y: float
        line_label: str = ""
        station_label: str = ""
        value_a: float | None = None
        unit_a: str = ""
        value_b: float | None = None
        unit_b: str = ""


try:
    from ..engine.lod import decimate_points_viewport
except ImportError:

    def decimate_points_viewport(x, y, values, row_idx, bbox, width_px, height_px):
        xmin, ymin, xmax, ymax = bbox
        rows = np.flatnonzero((x >= xmin) & (x <= xmax) & (y >= ymin) & (y <= ymax))
        if len(rows) > width_px * height_px // 2:
            px = ((x[rows] - xmin) / (xmax - xmin) * width_px).astype(int)
            py = ((y[rows] - ymin) / (ymax - ymin) * height_px).astype(int)
            cells = np.minimum(px, width_px - 1) + width_px * np.minimum(
                py, height_px - 1
            )
            rows = rows[np.sort(np.unique(cells, return_index=True)[1])]
        return x[rows], y[rows], None if values is None else values[rows], row_idx[rows]


try:
    from ..engine.colormaps import get_lut, render_rgba_buffer, rgba_to_qimage
except ImportError:
    render_rgba_buffer = None

    @lru_cache(maxsize=16)
    def get_lut(name):
        anchors = {
            "viridis": "440154 472d7b 3b528b 2c728e 21918c 28ae80 5ec962 addc30 fde725",
            "magma": "000004 1c1044 51127c 832681 b73779 e75263 fc8961 fec287 fcfdbf",
            "inferno": "000004 1f0c48 550f6d 88226a bc3754 e65d2f fb9b06 f8cd37 fcffa4",
            "cividis": "00224e 1a386f 434e6c 61656f 7d7c78 9b9477 bbaf71 ddcb65 fee838",
            "rdbu_r": "053061 2166ac 4393c3 92c5de d1e5f0 f7f7f7 fddbc7 f4a582 d6604d b2182b 67001f",
            "spectral_r": "5e4fa2 3288bd 66c2a5 abdda4 e6f598 ffffbf fee08b fdae61 f46d43 9e0142",
            "terrain": "333399 1875e4 00a7bc 00cc66 80e599 ffff99 996633 ccb399 ffffff",
            "greys": "ffffff f0f0f0 d9d9d9 bdbdbd 969696 737373 525252 252525 000000",
        }
        rgb = np.array([list(bytes.fromhex(node)) for node in anchors[name].split()])
        ramp = np.full((256, 4), 255, dtype=np.uint8)
        for channel in range(3):
            ramp[:, channel] = np.rint(
                np.interp(
                    np.arange(256), np.linspace(0, 255, len(rgb)), rgb[:, channel]
                )
            )
        return ramp

    def rgba_to_qimage(buf):
        from PySide6.QtGui import QImage

        height, width = buf.shape[:2]
        return QImage(
            buf.data, width, height, width * 4, QImage.Format.Format_RGBA8888
        ).copy()


try:
    from ..engine.raster_io import load_raster_layer, sample_raster_value
except ImportError:

    def load_raster_layer(path, max_dim=4096):
        import rasterio
        from rasterio.vrt import WarpedVRT

        path = Path(path).resolve()
        with rasterio.open(path) as source, WarpedVRT(source) as raster:
            bands = raster.count
            scale = min(1.0, max_dim / max(raster.width, raster.height))
            width = max(1, round(raster.width * scale))
            height = max(1, round(raster.height * scale))
            if bands in (3, 4):
                values = raster.read(out_shape=(bands, height, width), masked=True)
                data = np.moveaxis(values.astype(float).filled(np.nan), 0, -1)
            else:
                values = raster.read(1, out_shape=(height, width), masked=True)
                data = values.astype(float).filled(np.nan)
            return RasterLayer(
                str(path),
                path.name,
                str(path),
                data,
                tuple(raster.bounds),
                raster.crs.to_string() if raster.crs else "",
                raster.units[0] or raster.tags(1).get("UNITTYPE", ""),
                raster.nodata,
                bands in (3, 4),
            )

    def sample_raster_value(layer, x, y):
        xmin, ymin, xmax, ymax = layer.bounds
        height, width = layer.data.shape[:2]
        if (
            not height
            or not width
            or not (
                xmin <= x <= xmax and ymin <= y <= ymax and xmin < xmax and ymin < ymax
            )
        ):
            return None
        col = min(width - 1, int((x - xmin) / (xmax - xmin) * width))
        row = min(height - 1, int((ymax - y) / (ymax - ymin) * height))
        value = layer.data[row, col]
        if np.ndim(value):
            if not np.isfinite(value).all() or (len(value) == 4 and not value[3]):
                return None
            if layer.nodata is not None and (value[:3] == layer.nodata).all():
                return None
            return tuple(map(int, value))
        return float(value) if np.isfinite(value) and value != layer.nodata else None


try:
    from ..engine.core_bridge import CoreBridge, open_store
except ImportError:

    def open_store(path, *, create=False):
        from terraworkbench_core.survey_store import SurveyStore

        return SurveyStore(path, create=create)

    class CoreBridge:
        def __init__(self, store):
            self.store = store

        def read_channels(self, survey_id, names):
            blocks = {name: [] for name in names}
            for batch in self.store.batches(survey_id, names):
                for name, column in zip(names, batch.columns):
                    blocks[name].append(column.to_numpy(zero_copy_only=False))
            result = {
                name: np.concatenate(parts) if parts else np.array([])
                for name, parts in blocks.items()
            }
            return np.arange(len(next(iter(result.values())))), result


try:
    from ..engine.i18n import tr as _translate
except ImportError:
    _translate = None


def translate(key, spanish):
    return _translate(key) if _translate is not None else spanish


@lru_cache(maxsize=64)
def crs_info(crs):
    """Return the horizontal coordinate kind and conversion to metres."""
    if not crs:
        return "missing", None
    try:
        from pyproj import CRS
        from pyproj.exceptions import CRSError
    except ImportError:
        return "invalid", None

    try:
        reference = CRS.from_user_input(crs)
    except CRSError:
        return "invalid", None
    if reference.is_geographic:
        return "geographic", None
    if reference.is_projected and reference.axis_info:
        return "projected", reference.axis_info[0].unit_conversion_factor
    return "invalid", None


def palette(name, reverse=False):
    lut = get_lut(name)
    return lut[::-1] if reverse else lut


def color_index(values, spec):
    values = np.asarray(values, dtype=float)
    valid = np.isfinite(values)
    sample = values.ravel()[:: max(1, values.size // 65536)]
    sample = sample[np.isfinite(sample)]
    if not len(sample) and valid.any():
        sample = values[valid]
    if not len(sample):
        return np.zeros(values.shape, np.uint8), valid, (0.0, 1.0)
    if spec.stretch != "p2_p98":
        lo, hi = (
            np.nanmin(np.where(valid, values, np.nan)),
            np.nanmax(np.where(valid, values, np.nan)),
        )
    else:
        lo, hi = np.percentile(sample, (2, 98))
    lo = spec.vmin if spec.vmin is not None else lo
    hi = spec.vmax if spec.vmax is not None else hi
    if spec.stretch in ("equalized", "equalize", "histogram"):
        quantiles = np.percentile(sample, np.linspace(0, 100, 256))
        scaled = np.interp(
            np.where(valid, values, quantiles[0]), quantiles, np.arange(256)
        )
        lo, hi = quantiles[0], quantiles[-1]
    elif lo < hi:
        scaled = np.clip((np.where(valid, values, lo) - lo) / (hi - lo), 0, 1) * 255
    else:
        scaled = np.full(values.shape, 127)
    return scaled.astype(np.uint8), valid, (float(lo), float(hi))


def rgba_pixels(layer):
    data = np.asarray(layer.data)
    if layer.is_rgba:
        if data.ndim != 3:
            raise ValueError(tr("La grilla ternaria requiere cuatro bandas"))
        if data.shape[-1] not in (3, 4) and data.shape[0] in (3, 4):
            data = np.moveaxis(data, 0, -1)
        if data.shape[-1] not in (3, 4):
            raise ValueError(tr("La grilla de color requiere tres o cuatro bandas"))
        if np.issubdtype(data.dtype, np.floating) and np.nanmax(data, initial=0) <= 1:
            data = data * 255
    stretches = {"equalized": "equalize", "min_max": "minmax"}
    spec = replace(
        layer.colormap,
        opacity=1.0,
        stretch=stretches.get(layer.colormap.stretch, layer.colormap.stretch),
    )
    if render_rgba_buffer is not None:
        xmin, ymin, xmax, ymax = layer.bounds
        height, width = data.shape[:2]
        dx, dy = max((xmax - xmin) / width, 1e-12), max((ymax - ymin) / height, 1e-12)
        pixels, lo, hi = render_rgba_buffer(data, spec, layer.nodata, dx, dy)
        return pixels, None if layer.is_rgba else (lo, hi)
    if layer.is_rgba:
        valid = np.isfinite(data).all(axis=2)
        if layer.nodata is not None:
            valid &= ~np.all(data[..., :3] == layer.nodata, axis=2)
        pixels = np.ascontiguousarray(
            np.clip(np.where(np.isfinite(data), data, 0), 0, 255), dtype=np.uint8
        )
        if pixels.shape[-1] == 3:
            pixels = np.dstack((pixels, np.full(pixels.shape[:2], 255, np.uint8)))
        pixels[..., 3] = np.where(valid, pixels[..., 3], 0)
        return pixels, None
    values = np.asarray(data, dtype=float)
    if layer.nodata is not None:
        values = np.where(values == layer.nodata, np.nan, values)
    indices, valid, limits = color_index(values, spec)
    pixels = palette(spec.name, spec.reverse)[indices]
    pixels[..., 3] = valid * 255
    if spec.hillshade and min(values.shape) > 1 and valid.any():
        xmin, ymin, xmax, ymax = layer.bounds
        dy, dx = np.gradient(
            np.where(valid, values, np.median(values[valid])),
            max((ymax - ymin) / values.shape[0], 1e-12),
            max((xmax - xmin) / values.shape[1], 1e-12),
        )
        azimuth, altitude = np.deg2rad([spec.azimuth_deg, spec.altitude_deg])
        shade = (
            np.sin(altitude)
            - (dx * np.sin(azimuth) - dy * np.cos(azimuth)) * np.cos(altitude)
        ) / np.sqrt(1 + dx**2 + dy**2)
        gain = 1 - spec.hillshade_strength * (1 - np.clip(shade, 0, 1))
        pixels[..., :3] = pixels[..., :3] * gain[..., None]
    return pixels, limits


class _Replies(QObject):
    completed = Signal(int, object, object)


_executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="survey-view")


class BackgroundJobs(QObject):
    """Run data work off the GUI thread and return results on it."""

    def __init__(self, parent):
        super().__init__(parent)
        self._serial = 0
        self._callbacks = {}
        self._replies = _Replies()
        self._replies.completed.connect(
            self._complete, Qt.ConnectionType.QueuedConnection
        )

    def submit(self, operation, callback):
        self._serial += 1
        ticket, replies = self._serial, self._replies
        self._callbacks[ticket] = callback

        def done(future):
            try:
                result = future.result()
            except Exception as error:
                replies.completed.emit(ticket, None, error)
            else:
                replies.completed.emit(ticket, result, None)

        _executor.submit(operation).add_done_callback(done)

    @Slot(int, object, object)
    def _complete(self, ticket, value, error):
        callback = self._callbacks.pop(ticket)
        callback(value, error)
