"""Adapt the scalar map transfer to the scene's bounded material palette."""

import numpy as np

from ..terraworkbench_core.color_ramps import BUILTIN_RAMPS
from ..terraworkbench_core.geophysical_presets import get_geophysical_preset
from ..terraworkbench_core.inversion_viewer import ColorState
from ..terraworkbench_core.scene_raster_style import hillshade, sample_terrain, stretch


def raster_ramp(product):
    name = get_geophysical_preset(product).ramp if product not in {None, "scalar"} else "viridis"
    colors = BUILTIN_RAMPS[name]
    return list(zip(np.linspace(0, 1, len(colors)).tolist(), colors))


def style_samples(values, palette, nodes, style, triangles, cancel, *, texture=None):
    valid = np.isfinite(values)
    state = None
    if not palette:
        ramp = ColorState("context", (0., 1.), "custom", stops=tuple(style["ramp"]))
        scaled, physical, fractions = stretch(values, style["stretch"])
        rgb = ramp.rgba(scaled if texture is not None else np.round(scaled * 31) / 31)[..., :3]
        low, high = physical[0], physical[-1]
        if low == high:
            state = ColorState.from_values("context", physical)
            stops = [(v, _hex(ramp.rgba(.5)[:3])) for v in state.limits]
        else:
            ticks = np.linspace(0, 1, 32)
            stops = list(zip(np.interp(ticks, fractions, physical).tolist(), map(_hex, ramp.rgba(ticks)[:, :3])))
        state = ColorState("context", (stops[0][0], stops[-1][0]), "custom", stops=tuple(stops))
    elif texture is not None:
        rgb = texture[..., :3]
    else:
        codes = np.where(valid, values, 0).astype(int)
        rgb = np.stack(((codes >> 16) & 255, (codes >> 8) & 255, codes & 255), axis=-1)
    source = style["shade"]
    if source != "none":
        x, y = nodes if texture is not None else (nodes[0, :, 0], nodes[::-1, 0, 1])
        if source == "terrain":
            elevation = sample_terrain((x[1:] + x[:-1]) / 2, (y[1:] + y[:-1]) / 2, triangles, cancel)
        else:
            elevation = values
        light = hillshade(elevation, abs(np.diff(x).mean()), abs(np.diff(y).mean()),
                          style["azimuth"], style["altitude"], style["intensity"])
        # Quantize the multiplier to keep renderer materials bounded while
        # lifting the dark floor and retaining physically neutral flat areas.
        light = 1. + .8 * (light - 1.)
        if texture is None:
            light = np.round(light, 1)
        rgb = (rgb * light[..., None]).clip(0, 255)
        if palette and texture is None:
            rgb = np.round(rgb / 51) * 51
    if texture is not None:
        texture[..., :3] = np.rint(rgb).astype(np.uint8)
        return texture, state
    r, g, b = np.moveaxis(np.rint(rgb).astype(int), -1, 0)
    packed = (r << 16) | (g << 8) | b
    return np.where(valid, packed, np.nan), {str(code): f"#{code:06x}" for code in np.unique(packed[valid])}, state


def _hex(rgb):
    return "#" + "".join(f"{value:02x}" for value in rgb)
