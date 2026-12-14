"""Small display LUTs and contiguous buffers for Qt's RGBA8888 format."""

from functools import lru_cache
from math import cos, radians, sin
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np

from terraworkbench_core.color_ramps import (
    apply_color_ramp,
    list_color_ramps,
    load_georamp_recipe,
)

from ..contracts import ColormapSpec

if TYPE_CHECKING:
    from PySide6.QtGui import QImage

# Sampled palette anchors in sRGB. Interpolation creates 256 opaque entries.
_NODES = {
    "viridis": "440154 472d7b 3b528b 2c728e 21918c 28ae80 5ec962 addc30 fde725",
    "magma": "000004 1c1044 51127c 832681 b73779 e75263 fc8961 fec287 fcfdbf",
    "inferno": "000004 1f0c48 550f6d 88226a bc3754 e65d2f fb9b06 f8cd37 fcffa4",
    "cividis": "00224e 1a386f 434e6c 61656f 7d7c78 9b9477 bbaf71 ddcb65 fee838",
    "rdbu_r": "053061 2166ac 4393c3 92c5de d1e5f0 f7f7f7 fddbc7 f4a582 d6604d b2182b 67001f",
    "spectral_r": "5e4fa2 3288bd 66c2a5 abdda4 e6f598 ffffbf fee08b fdae61 f46d43 d53e4f 9e0142",
    "terrain": "333399 1875e4 00a7bc 00cc66 80e599 ffff99 996633 ccb399 ffffff",
    "greys": "ffffff f0f0f0 d9d9d9 bdbdbd 969696 737373 525252 252525 000000",
}


_GEORAMP_NAMES = frozenset(list_color_ramps())


def georamp_lut(name_or_recipe: str | Path | dict) -> np.ndarray:
    """Preview a GeoRamp palette or recipe as an immutable 256-entry RGBA LUT."""
    if isinstance(name_or_recipe, str) and name_or_recipe in _GEORAMP_NAMES:
        result = apply_color_ramp(
            np.linspace(0, 1, 256)[None, :], ramp=name_or_recipe, vmin=0, vmax=1
        )
    else:
        recipe = load_georamp_recipe(name_or_recipe)
        domain = recipe["manual_limits"]
        if domain is None:
            domain = (1, 2) if recipe["method"] == "log_linear" else (0, 1)
        result = apply_color_ramp(np.linspace(*domain, num=256)[None, :], recipe=recipe)
    lut = result["rgba"][0]
    lut.flags.writeable = False
    return lut


def _is_recipe_path(name):
    return isinstance(name, Path) or name.lower().endswith(".json")


def get_lut(name: str | Path) -> np.ndarray:
    """Return an immutable 256-entry RGBA LUT, preferring historical palettes."""
    return georamp_lut(name) if _is_recipe_path(name) else _named_lut(name)


@lru_cache(maxsize=len(_NODES.keys() | _GEORAMP_NAMES))
def _named_lut(name: str) -> np.ndarray:
    if name not in _NODES and name in _GEORAMP_NAMES:
        return georamp_lut(name)
    anchors = np.array([tuple(bytes.fromhex(color)) for color in _NODES[name].split()])
    positions = np.linspace(0, 255, len(anchors))
    lut = np.full((256, 4), 255, dtype=np.uint8)
    for channel in range(3):
        lut[:, channel] = np.rint(np.interp(np.arange(256), positions, anchors[:, channel]))
    lut.flags.writeable = False
    return lut


def _valid(data: np.ndarray, nodata: float | None) -> np.ndarray:
    good = np.isfinite(data)
    if nodata is not None and np.isfinite(nodata):
        good &= data != nodata
    return good


def _sample(data: np.ndarray, nodata: float | None, max_samples: int) -> np.ndarray:
    if max_samples < 1:
        raise ValueError("max_samples must be positive")
    step = max(1, data.size // max_samples)
    if data.flags.c_contiguous or data.flags.f_contiguous:
        values = data.ravel(order="K")[::step].copy()
    else:
        values = data.flat[np.arange(0, data.size, step)]
    good = _valid(values, nodata)
    return values if good.all() else values[good]


def _bounds(
    data: np.ndarray, stretch: str, vmin: float | None, vmax: float | None,
) -> tuple[float, float]:
    if stretch not in {"p2_p98", "equalize", "histogram", "linear", "minmax", "manual", "fixed"}:
        raise ValueError(f"Unknown raster stretch: {stretch}")
    lo, hi = 0.0, 1.0
    if data.size and (vmin is None or vmax is None):
        if stretch == "p2_p98":
            lo, hi = np.percentile(data, (2, 98), overwrite_input=True)
        else:
            lo, hi = data.min(), data.max()
    lo, hi = float(lo if vmin is None else vmin), float(hi if vmax is None else vmax)
    if not np.isfinite((lo, hi)).all() or lo > hi:
        if vmin is not None and vmax is None and np.isfinite(lo):
            hi = lo
        elif vmax is not None and vmin is None and np.isfinite(hi):
            lo = hi
        else:
            raise ValueError("Stretch bounds must be finite and ordered")
    return lo, hi


def compute_stretch_bounds(
    data: np.ndarray, stretch: str, vmin: float | None = None,
    vmax: float | None = None, nodata: float | None = None,
    max_samples: int = 262144,
) -> tuple[float, float]:
    """Estimate effective limits from a uniform sample of valid cells."""
    sample = _sample(data, nodata, max_samples) if vmin is None or vmax is None else data[:0]
    return _bounds(sample, stretch, vmin, vmax)


def _hillshade(
    z: np.ndarray, dx: float, dy: float, azimuth_deg: float, altitude_deg: float,
) -> np.ndarray:
    if not np.isfinite((dx, dy)).all() or dx <= 0 or dy <= 0:
        raise ValueError("Cell sizes must be finite and positive")
    slopes = []
    for axis, spacing in ((1, dx), (0, dy)):
        slopes.append(
            np.gradient(z, spacing, axis=axis)
            if z.shape[axis] > 1 else np.zeros_like(z)
        )
    gx, gy = slopes
    azimuth, altitude = radians(azimuth_deg), radians(altitude_deg)
    # x increases east and the raster's row index increases south.
    light = gx * (-sin(azimuth) * cos(altitude))
    light += gy * (cos(azimuth) * cos(altitude))
    light += sin(altitude)
    np.square(gx, out=gx)
    np.square(gy, out=gy)
    gx += gy
    gx += 1
    np.sqrt(gx, out=gx)
    light /= gx
    np.copyto(light, sin(altitude), where=np.isnan(light))
    np.clip(light, 0, 1, out=light)
    return light


def compute_hillshade_u8(
    z: np.ndarray, dx: float = 1.0, dy: float = 1.0,
    azimuth_deg: float = 315.0, altitude_deg: float = 45.0,
) -> np.ndarray:
    """Return illumination from central differences in raster row order."""
    shade = _hillshade(z.astype(np.float32, copy=False), dx, dy, azimuth_deg, altitude_deg)
    shade *= 255
    return np.rint(shade, out=shade).astype(np.uint8)


def _indices(data: np.ndarray, lo: float, hi: float) -> np.ndarray:
    if hi == lo:
        return np.zeros(data.shape, dtype=np.uint8)
    # Keep float64 precision if it is already available, e.g. for grids with
    # small anomalies on a large baseline.
    normalized = np.subtract(data, lo, dtype=np.result_type(data.dtype, np.float32))
    normalized *= 255 / (hi - lo)
    np.fmax(normalized, 0, out=normalized)
    np.minimum(normalized, 255, out=normalized)
    return normalized.astype(np.uint8)


def render_rgba_buffer(
    data: np.ndarray, spec: ColormapSpec, nodata: float | None = None,
    dx: float = 1.0, dy: float = 1.0,
) -> tuple[np.ndarray, float, float]:
    """Render a scalar grid or RGB(A) byte-valued colors into RGBA8888."""
    if data.ndim == 2 and _is_recipe_path(spec.name):
        good = _valid(data, nodata)
        recipe = load_georamp_recipe(spec.name)
        recipe["invert"] ^= spec.reverse
        result = apply_color_ramp(
            data, recipe=recipe, vmin=spec.vmin, vmax=spec.vmax, nodata=nodata
        )
        rgba, lo, hi = result["rgba"], result["vmin"], result["vmax"]
        z = data
    elif data.ndim == 2:
        good = _valid(data, nodata)
        equalize = spec.stretch in {"equalize", "histogram"}
        sample = (
            _sample(data, nodata, 262144)
            if equalize or spec.vmin is None or spec.vmax is None else data[:0]
        )
        lo, hi = _bounds(sample, spec.stretch, spec.vmin, spec.vmax)
        lut = get_lut(spec.name)
        if spec.reverse:
            lut = lut[::-1]
        if equalize and sample.size:
            cdf = np.bincount(_indices(sample, lo, hi), minlength=256).cumsum()
            first, last = cdf[cdf > 0][0], cdf[-1]
            if last > first:
                lut = lut[np.rint(np.maximum(cdf - first, 0) * (255 / (last - first))).astype(np.uint8)]
        # Gather one packed pixel per cell; bytes are viewed in native order
        # on both input and output, so channel order stays RGBA.
        packed = lut.view(np.uint32).reshape(256)[_indices(data, lo, hi)]
        rgba = np.ascontiguousarray(packed).view(np.uint8).reshape(*data.shape, 4)
        z = data
    elif data.ndim == 3 and data.shape[2] in (3, 4):
        rgb = data[..., :3]
        good = np.isfinite(data).all(axis=2)
        if nodata is not None and np.isfinite(nodata):
            good &= ~np.all(rgb == nodata, axis=2)
        rgba = np.full((*data.shape[:2], 4), 255, dtype=np.uint8)
        color = data if data.dtype == np.uint8 else np.where(
            np.isfinite(data), np.clip(data, 0, 255), 0
        )
        rgba[..., :data.shape[2]] = color
        lo, hi = 0.0, 255.0
        z = None
    else:
        raise ValueError("Expected a scalar, RGB or RGBA raster")

    opacity = float(np.clip(spec.opacity, 0, 1))
    if opacity != 1:
        rgba[..., 3] = np.rint(rgba[..., 3] * opacity)
    np.copyto(rgba[..., 3], 0, where=~good)
    if spec.hillshade and rgba.size:
        if z is None:
            z = rgba[..., 0] * np.float32(0.2126)
            z += rgba[..., 1] * np.float32(0.7152)
            z += rgba[..., 2] * np.float32(0.0722)
        z = np.where(good & (rgba[..., 3] > 0), z, np.nan).astype(np.float32, copy=False)
        shade = _hillshade(z, dx, dy, spec.azimuth_deg, spec.altitude_deg)
        strength = float(np.clip(spec.hillshade_strength, 0, 1))
        shade *= strength
        shade += 1 - strength
        for channel in range(3):
            component = rgba[..., channel]
            np.multiply(component, shade, out=component, casting="unsafe")
    return rgba, lo, hi


def rgba_to_qimage(buf: np.ndarray) -> "QImage":
    """Borrow a contiguous RGBA array. Keep the original image alive for aliases."""
    from PySide6.QtGui import QImage

    if buf.dtype != np.uint8 or buf.ndim != 3 or buf.shape[2] != 4 or not buf.flags.c_contiguous:
        raise ValueError("Expected a C-contiguous H × W × 4 uint8 array")
    height, width, _ = buf.shape
    image = QImage(buf.data, width, height, width * 4, QImage.Format.Format_RGBA8888)
    image._np_ref = buf
    return image
