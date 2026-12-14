"""GeoRamp v1 recipes and NumPy colour mapping, independent of GUI hosts."""

import json
import math
from pathlib import Path
import re
from types import MappingProxyType

import numpy as np

from .geophysical_presets import get_geophysical_preset


_UNSET = object()

try:
    from georamp import recipes as _recipes
except ImportError:
    _recipes = None

try:
    from georamp import distributions as _distributions
except ImportError:
    _distributions = None

try:
    from georamp import curves as _curves
except ImportError:
    _curves = None


# Frozen GeoRamp v1 sRGB anchors, including palettes that overlap with Desktop.
_ANCHORS = {
    "classic_geophysics": (
        "0000ff 0055ff 007fff 00aaff 00d4ff 00e9ff 00ffff 00ffc8 00ff91 00ff3f 00ff31 "
        "00ff24 00ff00 48ff00 63ff00 6dff00 8eff00 b6ff00 c9ff00 f4ff00 ffec00 ffd500 "
        "ffcb00 ffbc00 ffaf00 ffaa00 ff9400 ff8700 ff7700 ff6a00 ff5500 ff3500 ff1500 "
        "ff0000 ff0037 ff006d ff00b6 ff0bda ff41ec ff79ff ff9fff"
    ),
    "intense_geophysics": "000000 0000a0 006cff 00ffff 00c800 ffff00 ff7800 d00000 ffffff",
    "full_spectrum": "6a00a8 0000ff 00bfff 00ff80 ffff00 ff8000 ff0000",
    "viridis": "440154 3b528b 21918c 5ec962 fde725",
    "terrain": "0033a0 18a6a6 4caf50 d8c477 8c5a32 ffffff",
    "blue_white_red": "053061 2166ac 67a9cf f7f7f7 ef8a62 b2182b 67001f",
    "grayscale": "000000 ffffff",
    "turbo": "30123b 4662d7 35abf8 1ae4b6 72fe5e c8ef34 faba39 f66b19 ca2a04 7a0403",
    "plasma": "0d0887 6a00a8 b12a90 e16462 fca636 f0f921",
    "inferno": "000004 320a5f 781c6d bb3754 ed6925 fbb61a fcffa4",
    "magma": "000004 2c115f 721f81 b73779 f1605d feb078 fcfdbf",
    "cividis": "00204c 31446b 666970 958f78 c8b866 ffea46",
    "cubehelix": "000000 1a2441 154e4b 5a6a3a a07963 c29abd c6d3f1 ffffff",
    "spectral": "9e0142 d53e4f f46d43 fee08b ffffbf e6f598 66c2a5 3288bd 5e4fa2",
    "coolwarm": "3b4cc0 7092f3 aac7fd dddddd f7b89c e7755b b40426",
    "seismic": "00004c 0000ff 00ffff ffffff ffff00 ff0000 4c0000",
    "jet": "00007f 0000ff 007fff 00ffff 7fff7f ffff00 ff7f00 ff0000 7f0000",
    "rainbow": "6e40aa 417de0 1ac7c2 6ee263 d5e21a ffb31a f75c2f d62f8c",
    "ocean": "00112b 003f5c 007f8b 29b6a8 a8e6cf f5ffff",
    "bathymetry": "081d58 253494 225ea8 1d91c0 41b6c4 7fcdbb c7e9b4 edf8b1",
    "elevation": "0b5d1e 4c9a2a b7c95b d9c28f 9b7653 6b4f3a ffffff",
    "hot": "000000 7f0000 ff0000 ff7f00 ffff00 ffffff",
    "copper": "000000 3d2618 7a4b2f b8734a e8a878 ffd8b1",
    "blue_green": "081d58 225ea8 1d91c0 41b6c4 7fcdbb c7e9b4 ffffcc",
    "green_magenta": "276419 7fbc41 d9f0d3 f7f7f7 fde0ef de77ae 8e0152",
    "ice_fire": "001f4d 0066cc 66ccff e8f8ff fff2d8 ff9933 cc2200 4d0000",
    "earth": "1b4332 52734d 9b8b5a c2a878 8d6e63 5d4037 eeeeee",
}
BUILTIN_RAMPS = (
    _recipes.BUILTIN_RAMPS
    if _recipes is not None
    else MappingProxyType(
        {
            name: tuple("#" + colour for colour in colours.split())
            for name, colours in _ANCHORS.items()
        }
    )
)
_METHODS = ("linear", "normal", "equal_area", "log_linear", "symlog", "gamma", "custom")
_REQUIRED = {
    "format",
    "version",
    "ramp",
    "invert",
    "band",
    "method",
    "render",
    "bins",
    "sigma",
    "shift_log",
    "compact_legend",
}
_EXTENSIONS = {"gamma": "gamma", "linthresh": "symlog"}
_OPTIONAL = {"percentiles", "manual_limits", "curve", *_EXTENSIONS}
_HEX = re.compile(r"#(?:[0-9a-fA-F]{6}|[0-9a-fA-F]{8})")


def list_color_ramps() -> list[str]:
    """Return the sorted names of the built-in GeoRamp palettes."""
    return sorted(BUILTIN_RAMPS)


def _number(value, field):
    if type(value) in (float, int):
        try:
            if math.isfinite(value):
                return float(value)
        except OverflowError:
            pass
    raise ValueError(f"{field}: expected a finite number")


def _pair(value, field):
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        raise ValueError(f"{field}: expected two values")
    return value


def _bounds(value, field):
    lo, hi = (_number(item, field) for item in _pair(value, field))
    if not lo < hi or not math.isfinite(hi - lo):
        raise ValueError(f"{field}: expected increasing bounds with a finite span")
    return [lo, hi]


def _percentiles(value):
    lo, hi = _bounds(value, "percentiles")
    if not 0 <= lo < hi <= 100:
        raise ValueError("percentiles: expected bounds between 0 and 100")
    return [lo, hi]


def _stops(ramp):
    if isinstance(ramp, str):
        if ramp not in BUILTIN_RAMPS:
            raise ValueError(f"ramp: unknown built-in ramp {ramp!r}")
        colours = BUILTIN_RAMPS[ramp]
        return [[i / (len(colours) - 1), colour] for i, colour in enumerate(colours)]
    if not isinstance(ramp, (list, tuple)) or len(ramp) < 2:
        raise ValueError("ramp: expected a built-in name or at least two stops")
    stops = []
    for stop in ramp:
        position, colour = _pair(stop, "ramp stop")
        if not isinstance(colour, str) or not _HEX.fullmatch(colour):
            raise ValueError("ramp stop: expected a #RRGGBB or #AARRGGBB colour")
        stops.append([_number(position, "ramp position"), colour.lower()])
    if (
        stops[0][0] != 0
        or stops[-1][0] != 1
        or any(a[0] >= b[0] for a, b in zip(stops, stops[1:]))
    ):
        raise ValueError("ramp: stop positions must increase strictly from 0 to 1")
    return stops


def _validate_curve(curve):
    if not isinstance(curve, (list, tuple)):
        raise ValueError("curve: expected a list of control points")
    points = [[_number(v, "curve") for v in _pair(point, "curve")] for point in curve]
    if _curves is not None:
        return [list(point) for point in _curves.validate_curve(points)]
    if (
        not 2 <= len(points) <= 64
        or points[0] != [0, 0]
        or points[-1] != [1, 1]
        or any(a[0] >= b[0] or a[1] > b[1] for a, b in zip(points, points[1:]))
    ):
        raise ValueError(
            "curve: expected 2 to 64 monotone points from (0, 0) to (1, 1)"
        )
    return points


def _validate_fallback(recipe):
    stops = _stops(recipe["ramp"])
    if not isinstance(recipe["ramp"], str):
        recipe["ramp"] = stops
    for field in ("invert", "shift_log", "compact_legend"):
        if type(recipe[field]) is not bool:
            raise ValueError(f"{field}: expected true or false")
    if type(recipe["band"]) is not int or recipe["band"] < 1:
        raise ValueError("band: expected a positive integer")
    if type(recipe["bins"]) is not int or not 2 <= recipe["bins"] <= 255:
        raise ValueError("bins: expected an integer from 2 to 255")
    if recipe["render"] not in ("continuous", "discrete"):
        raise ValueError("render: expected continuous or discrete")
    recipe["sigma"] = _number(recipe["sigma"], "sigma")
    if not 0.5 <= recipe["sigma"] <= 6:
        raise ValueError("sigma: expected a value from 0.5 to 6")
    percentiles = recipe.get("percentiles")
    manual = recipe.get("manual_limits")
    if percentiles is not None and manual is not None:
        raise ValueError("manual_limits: choose either manual limits or percentiles")
    curve = recipe.get("curve")
    if curve is None and recipe["method"] == "custom":
        raise ValueError("curve: required for the custom method")
    recipe.update(
        percentiles=None if percentiles is None else _percentiles(percentiles),
        manual_limits=None if manual is None else _bounds(manual, "manual_limits"),
        curve=None if curve is None else _validate_curve(curve),
    )
    return recipe


def _json_object(pairs):
    data = {}
    for key, value in pairs:
        if key in data:
            raise ValueError(f"recipe: duplicate field {key!r}")
        data[key] = value
    return data


def load_georamp_recipe(recipe: str | Path | dict) -> dict:
    """Validate a v1 recipe dict, JSON document or UTF-8 JSON file."""
    if isinstance(recipe, (str, Path)):
        content = (
            recipe
            if isinstance(recipe, str) and recipe.lstrip().startswith(("{", "["))
            else Path(recipe).read_text(encoding="utf-8-sig")
        )
        recipe = json.loads(content, object_pairs_hook=_json_object)
    if not isinstance(recipe, dict):
        raise ValueError("recipe: expected a JSON object")
    if recipe.get("format") != "georamp-recipe":
        raise ValueError("format: expected 'georamp-recipe'")
    if type(recipe.get("version")) is not int or recipe["version"] != 1:
        raise ValueError("version: expected recipe version 1")
    missing = _REQUIRED - recipe.keys()
    unknown = recipe.keys() - _REQUIRED - _OPTIONAL
    if missing or unknown:
        raise ValueError(
            f"recipe: missing fields {sorted(missing)}, unknown fields {sorted(map(repr, unknown))}"
        )
    method = recipe["method"]
    if method not in _METHODS:
        raise ValueError(f"method: expected one of {', '.join(_METHODS)}")

    data = dict(recipe)
    extensions = {}
    for field, allowed_method in _EXTENSIONS.items():
        if field in data:
            extensions[field] = _number(data.pop(field), field)
            if extensions[field] <= 0 or method != allowed_method:
                raise ValueError(
                    f"{field}: expected a positive value for {allowed_method}"
                )
    if _recipes is None:
        data = _validate_fallback(data)
    else:
        # Older GeoRamp releases validate the original v1 methods only.
        if method not in _recipes.METHODS:
            data["method"] = "linear"
        data = _recipes.validate_recipe(data)
    return dict(data, method=method, **extensions)


def _limits(values, vmin, vmax, percentiles, manual, symmetric_zero=False):
    if vmin is not None and vmax is not None:
        lo, hi = vmin, vmax
    elif manual is not None:
        lo, hi = manual
    elif not values.size:
        lo = 0.0 if vmax is None else min(0.0, vmax)
        hi = 1.0 if vmin is None else max(1.0, vmin)
    elif percentiles is None:
        lo, hi = values.min(), values.max()
    else:
        lo, hi = np.percentile(values, percentiles)
    lo = float(lo if vmin is None else vmin)
    hi = float(hi if vmax is None else vmax)
    if symmetric_zero and manual is None and (vmin is None or vmax is None):
        radius = max(abs(lo), abs(hi))
        lo, hi = -radius, radius
    if not math.isfinite(hi - lo) or lo > hi:
        raise ValueError("Colour limits must be finite and ordered")
    pivot_bounds = getattr(_distributions, "pivot_bounds", None)
    if lo < hi and pivot_bounds is not None:
        lo, hi, _ = pivot_bounds(lo, hi)
    return lo, hi


def _transfer(method, values, lo, hi, recipe):
    """Build a vectorized data-to-palette transfer over the effective bounds."""
    span = hi - lo
    if not span:
        return np.zeros_like

    def linear(v):
        return (v - lo) / span

    if method == "gamma":
        exponent = 1 / recipe.get("gamma", 1.0)
        return lambda v: linear(v) ** exponent
    if method == "custom":
        x, y = np.asarray(recipe["curve"]).T
        return lambda v: np.interp(linear(v), x, y)
    if method == "log_linear":
        if lo > 0:
            transform = np.log
        elif recipe.get("shift_log", True):

            def transform(v):
                return np.log1p(v - lo)
        else:
            raise ValueError("log_linear requires positive bounds or shift_log=true")
    elif method == "symlog":
        radius = max(abs(lo), abs(hi))
        threshold = recipe.get("linthresh", radius * 0.01 or radius)
        scale = getattr(_distributions, "SYMLOG_LINEAR_SCALE", 1 / 0.9)

        def transform(v):
            magnitude = np.abs(v)
            linear_part = np.minimum(magnitude, threshold) / threshold * scale
            log_part = np.log10(np.maximum(magnitude, threshold)) - math.log10(
                threshold
            )
            return np.copysign(linear_part + log_part, v)
    elif method == "normal" and values.size:
        from scipy.special import ndtr

        clipped = linear(np.clip(values, lo, hi))
        mean, std = clipped.mean(), clipped.std()
        if std == 0:
            return linear
        sigma = recipe.get("sigma", 2.0)
        lower, upper = ndtr(-sigma), ndtr(sigma)

        def transform(v):
            return np.clip(ndtr((linear(v) - mean) / std), lower, upper)
    elif method == "equal_area" and values.size:
        inside = values[(values >= lo) & (values <= hi)]
        if not inside.size:
            return linear
        counts, edges = np.histogram(linear(inside), bins=256, range=(0.0, 1.0))
        cdf = np.r_[0, counts.cumsum()] / inside.size
        return lambda v: np.interp(linear(v), edges, cdf)
    else:
        return linear

    bottom, top = transform(lo), transform(hi)
    if top <= bottom:
        return linear
    return lambda v: (transform(v) - bottom) / (top - bottom)


def _rgba_stop(colour):
    channels = tuple(bytes.fromhex(colour[1:]))
    return (*channels, 255) if len(channels) == 3 else (*channels[1:], channels[0])


def _color_scale(
    values, *, ramp, recipe, stretch, vmin, vmax, percentiles, invert, alpha,
    symmetric_zero=False,
):
    settings = load_georamp_recipe(recipe) if recipe is not None else {}
    ramp = settings.get("ramp", ramp)
    method = settings.get("method", stretch)
    if method not in _METHODS or (method == "custom" and not settings):
        raise ValueError(f"Unsupported stretch: {method!r}")
    ends = settings.get("percentiles", percentiles)
    ends = None if ends is None else _percentiles(ends)
    lo, hi = _limits(values, vmin, vmax, ends, settings.get("manual_limits"), symmetric_zero)
    stops = _stops(ramp)
    if invert or settings.get("invert", False):
        stops = [[1 - position, colour] for position, colour in reversed(stops)]
    positions = [position for position, _ in stops]
    anchors = np.array([_rgba_stop(colour) for _, colour in stops])
    transfer = _transfer(method, values, lo, hi, settings)
    bins = settings["bins"] if settings.get("render") == "discrete" else None

    def colorize(samples):
        normalized = np.clip(transfer(np.clip(samples, lo, hi)), 0.0, 1.0)
        if bins is not None:
            normalized = np.maximum(0, np.ceil(normalized * bins) - 1) / (bins - 1)
        rgba = np.stack(
            [np.interp(normalized, positions, channel) for channel in anchors.T],
            axis=-1,
        )
        rgba[..., 3] *= alpha / 255
        return np.rint(rgba).astype(np.uint8)

    return colorize, {
        "vmin": lo,
        "vmax": hi,
        "ramp": ramp if isinstance(ramp, str) else "custom",
        "stops": stops,
        "method": method,
    }


def apply_color_ramp(
    values,
    *,
    ramp=None,
    recipe=None,
    georamp_recipe=None,
    stretch=None,
    vmin=_UNSET,
    vmax=_UNSET,
    percentiles=_UNSET,
    symmetric_zero: bool | None = None,
    preset: str | None = None,
    units: str | None = None,
    invert=False,
    nodata=None,
    alpha=255,
) -> dict:
    """Map a 2D grid to uint8 RGBA, with transparent invalid cells.

    Explicit arguments override preset defaults, including None for automatic
    bounds or a full-range percentile calculation. GeoRamp recipes retain
    their palette, method and limits precedence over ordinary colour options.
    When omitted, symmetric_zero follows the preset unless a bound is explicit.
    Set it to True to expand automatic limits about zero.
    """
    if georamp_recipe is not None:
        if recipe is not None:
            raise ValueError("Pass either recipe or georamp_recipe")
        recipe = georamp_recipe
    defaults = get_geophysical_preset(preset) if preset is not None else None
    colour_defaults = defaults if recipe is None else None
    has_explicit_bound = any(value is not _UNSET and value is not None for value in (vmin, vmax))
    if symmetric_zero is None:
        symmetric_zero = bool(
            colour_defaults and colour_defaults.symmetric_zero and not has_explicit_bound
        )
    if ramp is None:
        ramp = colour_defaults.ramp if colour_defaults else "classic_geophysics"
    if stretch is None:
        stretch = colour_defaults.stretch if colour_defaults else "linear"
    if vmin is _UNSET:
        vmin = colour_defaults.vmin if colour_defaults else None
    if vmax is _UNSET:
        vmax = colour_defaults.vmax if colour_defaults else None
    if percentiles is _UNSET:
        percentiles = colour_defaults.percentiles if colour_defaults else (2.0, 98.0)
    if units is None:
        units = defaults.units if defaults else ""
    data = np.asarray(values, dtype=float)
    if data.ndim != 2:
        raise ValueError("Expected a two-dimensional scalar grid")
    if not isinstance(alpha, (int, np.integer)) or not 0 <= alpha <= 255:
        raise ValueError("alpha must be an integer from 0 to 255")
    valid = np.isfinite(data)
    if nodata is not None:
        valid &= data != nodata
    finite = data[valid]
    colorize, metadata = _color_scale(
        finite,
        ramp=ramp,
        recipe=recipe,
        stretch=stretch,
        vmin=vmin,
        vmax=vmax,
        percentiles=percentiles,
        invert=invert,
        alpha=alpha,
        symmetric_zero=symmetric_zero,
    )
    rgba = np.zeros((*data.shape, 4), dtype=np.uint8)
    rgba[valid] = colorize(finite)
    return {"rgba": rgba, "units": units, **metadata}
