"""Headless publication figures for scalar grids and traverse profiles."""

from functools import wraps
from io import BytesIO
import math
from pathlib import Path
import re

import numpy as np

from .color_ramps import _UNSET, _color_scale, apply_color_ramp, load_georamp_recipe
from .geodesy_diagram import draw_north_diagram, north_directions, resolve_crs
from .geophysical_presets import geophysical_preset_title, infer_geophysical_preset, inferred_product_units


_SHEET_LABELS = {
    "Magnetogram": ("Magnetograma", "Magnetograma"),
    "Geophysical Map": ("Mapa geofísico", "Mapa geofísico"),
    "Scale": ("Escala", "Escala"),
    "Scale varies with latitude": ("La escala varía con la latitud", "A escala varia com a latitude"),
    "meters": ("metros", "metros"),
    "Unavailable (single cell on an axis)": ("Indisponible (una celda en un eje)",
                                            "Indisponível (eixo com uma única célula)"),
    "Variable spacing": ("Espaciado variable", "Espaçamento variável"),
    "CRS": ("CRS", "SRC"),
    "Local Cartesian (metres)": ("Cartesiano local (metros)", "Cartesiano local (metros)"),
    "Grid": ("Cuadrícula", "Grade"),
    "Min": ("Mín", "Mín"),
    "Max": ("Máx", "Máx"),
    "Source": ("Fuente", "Fonte"),
    "Longitude": ("Longitud", "Longitude"),
    "Latitude": ("Latitud", "Latitude"),
    "Easting": ("Este", "Leste"),
    "Northing": ("Norte", "Norte"),
    "sun-shaded": ("sombreado solar", "relevo sombreado"),
    "linear": ("lineal", "linear"),
    "normal": ("normal", "normal"),
    "equal_area": ("área igual", "equalização de área"),
    "log_linear": ("logarítmico lineal", "logarítmico linear"),
    "symlog": ("logarítmico simétrico", "logarítmico simétrico"),
    "gamma": ("gamma", "gama"),
    "custom": ("personalizado", "personalizado"),
}


def _sheet_labeler(language):
    if language not in ("en", "es", "pt"):
        raise ValueError("language must be en, es or pt")
    if language == "en":
        return lambda label: label.replace("_", " ")
    index = ("es", "pt").index(language)
    return lambda label: _SHEET_LABELS[label][index]


def _cartographic_font(render):
    @wraps(render)
    def render_with_font(*args, **kwargs):
        from matplotlib import rc_context

        with rc_context({
            "font.family": "sans-serif",
            "font.sans-serif": ["Arial", "Liberation Sans", "Segoe UI", "DejaVu Sans"],
            "axes.unicode_minus": False,
        }):
            return render(*args, **kwargs)

    return render_with_font


def _map_layout(aspect, orientation):
    """Choose the sheet that fits the largest undistorted map frame."""
    wide = aspect >= 1.6
    layouts = {
        "landscape": ((10.5, 7.2), (0.72, 1.86, 7.27, 4.39)),
        "portrait": ((7.2, 10.5), (0.70, 1.86, 4.37, 7.69)),
    }
    if wide:
        # Move the legend below the map and reclaim the side column.
        layouts = {
            key: (size, (left, 2.60, size[0] - 2 * left, bottom + height - 2.60))
            for key, (size, (left, bottom, _, height)) in layouts.items()
        }
    if orientation == "auto":
        orientation = max(layouts, key=lambda key: min(
            layouts[key][1][2], layouts[key][1][3] * aspect,
        ))
    size, (left, bottom, width, height) = layouts[orientation]
    page_width, page_height = size
    return size, (left / page_width, bottom / page_height,
                  width / page_width, height / page_height), wide


def _figure(dpi, *, sheet=None):
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure

    if not math.isfinite(dpi) or dpi <= 0:
        raise ValueError("dpi must be finite and positive")
    if sheet is not None:
        size, position, _ = sheet
        figure = Figure(figsize=size, dpi=dpi)
        FigureCanvasAgg(figure)
        return figure, figure.add_axes(position)
    figure = Figure(figsize=(8, 5), dpi=dpi, layout="constrained")
    FigureCanvasAgg(figure)
    axes = figure.add_subplot()
    axes.grid(color="#677785", linewidth=0.5, alpha=0.30)
    axes.set_axisbelow(False)
    return figure, axes


def _save(figure, output_path, fmt):
    path = Path(output_path).absolute()
    fmt = (path.suffix[1:] if fmt is None else fmt).lower()
    if fmt not in {"png", "svg", "pdf"}:
        raise ValueError("Output format must be png, svg or pdf")
    width, height = figure.canvas.get_width_height() if fmt == "png" else (None, None)
    with BytesIO() as image:
        figure.savefig(
            image, format=fmt, dpi=figure.dpi, bbox_inches=figure.bbox_inches
        )
        with path.open("xb") as destination:
            destination.write(image.getbuffer())
    return str(path), fmt, width, height


def _axis_edges(centres, size, name):
    if centres.shape != (size,) or not size or not np.isfinite(centres).all():
        raise ValueError(f"{name} must contain one finite coordinate per grid cell")
    steps = np.diff(centres)
    if not (np.all(steps > 0) or np.all(steps < 0)):
        raise ValueError(f"{name} must be strictly monotonic")
    if size == 1:
        return centres[0] + np.array([-0.5, 0.5])
    return np.r_[
        centres[0] - steps[0] / 2,
        centres[:-1] + steps / 2,
        centres[-1] + steps[-1] / 2,
    ]


def _colorbar(figure, axes, values, colour, recipe, units, *, cax=None, horizontal=False):
    from matplotlib.cm import ScalarMappable
    from matplotlib.colors import ListedColormap, Normalize

    lo, hi = colour["vmin"], colour["vmax"]
    constant = lo == hi
    sample_count = 16384 if colour["method"] == "equal_area" else 1024
    samples = np.array([lo]) if constant else np.linspace(lo, hi, sample_count)
    distribution = (
        values[np.isfinite(values)]
        if colour["method"] in {"normal", "equal_area"}
        else np.empty(0)
    )
    colorize, _ = _color_scale(
        distribution,
        ramp=colour["stops"],
        recipe=recipe,
        stretch=colour["method"],
        vmin=lo,
        vmax=hi,
        percentiles=None,
        invert=False,
        alpha=255,
    )
    norm = Normalize(0, 1) if constant else Normalize(lo, hi)
    bar = figure.colorbar(
        ScalarMappable(norm=norm, cmap=ListedColormap(colorize(samples) / 255)),
        ax=axes,
        cax=cax,
        orientation="horizontal" if horizontal else "vertical",
    )
    if constant:
        bar.set_ticks([0.5], labels=[f"{lo:.6g}"])
    if cax is None:
        bar.set_label(units)
    else:
        from matplotlib.ticker import MaxNLocator

        if not constant:
            bar.locator = MaxNLocator(nbins=6)
            bar.update_ticks()
        bar.outline.set(linewidth=0.8, edgecolor="black")
        cax.tick_params(labelsize=8, width=0.6, length=3, pad=4, colors="#1e293b")
        cax.set_xlabel(units, fontsize=9, weight="bold", parse_math=False)
        cax.xaxis.label.set_horizontalalignment("left")
        if bar.orientation == "horizontal":
            cax.xaxis.label.set_verticalalignment("bottom")
            cax.xaxis.set_label_coords(0, 1.25)
            _fit_text(cax.xaxis.label, cax.bbox.width)
        else:
            cax.xaxis.set_label_coords(0, -0.035)
            _fit_text(cax.xaxis.label, figure.bbox.xmax * 0.97 - cax.bbox.xmin)


def _shade(rgba, data, x, y, azimuth_deg, altitude_deg, *, latitudes_rad=None):
    if not math.isfinite(azimuth_deg) or not 0 <= altitude_deg <= 90:
        raise ValueError("Hillshade requires a finite azimuth and altitude in [0, 90]")
    surface = np.where(np.isfinite(data), data, np.nan)
    dx, dy = (
        np.gradient(surface, axis_values, axis=axis)
        if axis_values.size > 1
        else np.zeros_like(surface)
        for axis, axis_values in ((1, x), (0, y))
    )
    if latitudes_rad is not None:
        parallel = np.cos(latitudes_rad)[:, None]
        dx = np.divide(dx, parallel, out=np.full_like(dx, np.nan), where=parallel > 1e-12)
    azimuth, altitude = np.deg2rad([azimuth_deg, altitude_deg])
    light = (
        np.sin(altitude)
        - np.cos(altitude) * (np.sin(azimuth) * dx + np.cos(azimuth) * dy)
    ) / np.hypot(1, np.hypot(dx, dy))
    light = np.where(np.isfinite(light), light, np.sin(altitude))
    rgba[..., :3] = np.rint(
        rgba[..., :3] * (0.35 + 0.65 * np.clip(light, 0, 1))[..., None]
    )


def _north_arrow(panel):
    from matplotlib.lines import Line2D
    from matplotlib.patches import Polygon

    x, ink = 0.91, "#0f172a"
    for xs, ys in (
        ((x, x), (0.13, 0.43)),
        ((x, x), (0.63, 0.85)),
        ((x - 0.007, x + 0.007), (0.13, 0.13)),
    ):
        panel.add_line(Line2D(xs, ys, color=ink, linewidth=0.8))
    panel.add_patch(Polygon(
        [(x, 0.95), (x - 0.009, 0.73), (x + 0.009, 0.73)],
        color=ink, linewidth=0.8, gid="north-arrow",
    ))
    panel.text(x, 0.53, "- N -", ha="center", va="center",
               fontsize=10, weight="bold", color=ink)


def _scale_bar(panel, axes, width, label_text):
    from matplotlib.patches import Rectangle

    figure = axes.figure
    axes_width_in = axes.bbox.transformed(figure.dpi_scale_trans.inverted()).width
    panel_width_in = panel.bbox.transformed(figure.dpi_scale_trans.inverted()).width
    metres_per_panel = width * panel_width_in / axes_width_in
    ratio = round(width / (axes_width_in * 0.0254))

    # Reserve room for the end labels, then choose a round main interval.
    portrait = figure.get_figheight() > figure.get_figwidth()
    available = (0.185 if portrait else 0.265) * metres_per_panel
    target = available / 4
    decade = 10.0 ** math.floor(math.log10(target))
    interval = max(decade * n for n in (1, 2, 2.5, 5, 10) if decade * n <= target)
    count = 4 if 5 * interval <= available else 3
    segment = interval / metres_per_panel
    divisor, unit = (1000, "km") if count * interval >= 1000 else (1, label_text("meters"))

    x, y, height = (0.05 if portrait else 0.026), 0.43, 0.19
    ink = "#0f172a"
    scale_title = panel.text(x, 0.96, f"{label_text('Scale')} 1:{ratio}", va="top",
                             fontsize=10, weight="bold", color=ink)
    _fit_text(scale_title, panel.bbox.width * (0.18 if portrait else 0.28))
    for left, step, columns in ((x, segment / 5, 5), (x + segment, segment, count)):
        for column in range(columns):
            for row in range(2):
                panel.add_patch(Rectangle(
                    (left + column * step, y + row * height / 2), step, height / 2,
                    facecolor="black" if (column + row) % 2 == 0 else "white",
                    edgecolor="none", antialiased=False,
                ))
    total = (count + 1) * segment
    panel.add_patch(Rectangle(
        (x, y), total, height, fill=False, edgecolor=ink, linewidth=0.7, gid="scale-bar",
    ))
    for i in range(-1, count + 1):
        label = panel.text(x + (i + 1) * segment, y - 0.05, f"{i * interval / divisor:g}",
                           va="top", ha="center", fontsize=8, color=ink)
        # Keep clearance after the renderer rounds glyph widths at the fitted size.
        _fit_text(label, panel.bbox.width * segment * 0.80)
    panel.text(x + total / 2, 0.14, f"({unit})",
               va="top", ha="center", fontsize=8, color=ink)


def _cartographic_frame(axes):
    from matplotlib.ticker import FixedLocator, MaxNLocator, ScalarFormatter

    ink = "#0f172a"
    axes.apply_aspect()
    position = axes.get_position()
    for axis, inches in (
        (axes.xaxis, position.width * axes.figure.get_figwidth()),
        (axes.yaxis, position.height * axes.figure.get_figheight()),
    ):
        formatter = ScalarFormatter(useOffset=False, useMathText=False)
        formatter.set_scientific(False)
        axis.set_major_formatter(formatter)
        lo, hi = axis.get_view_interval()
        margin = (hi - lo) * max(0.035, 0.25 / inches)
        locator = MaxNLocator(nbins=max(1, min(6, int(inches / 0.7))),
                              steps=[1, 2, 2.5, 5, 10], integer=True)
        ticks = locator.tick_values(lo, hi)
        axis.set_major_locator(FixedLocator(ticks[(ticks > lo + margin) & (ticks < hi - margin)]))
    axes.tick_params(direction="out", top=True, bottom=True, left=True, right=True,
                     labeltop=True, labelbottom=True, labelleft=True, labelright=True,
                     length=4, width=0.7, pad=4, labelsize=8, colors=ink)
    axes.tick_params(axis="y", labelrotation=90)
    for label in axes.get_yticklabels(which="both"):
        label.set_verticalalignment("center")
    renderer = axes.figure.canvas.get_renderer()
    padding = renderer.points_to_pixels(3)
    for axis, dimension in ((axes.xaxis, 0), (axes.yaxis, 1)):
        # Short map frames may still receive several ticks from MaxNLocator.
        # Keep the same ticks on either side, with clearance for the labels.
        axis.get_majorticklabels()
        kept, last_edge = [], -math.inf
        for tick in axis.get_major_ticks():
            bounds = tick.label1.get_window_extent(renderer)
            if bounds.min[dimension] >= last_edge + padding:
                kept.append(tick.get_loc())
                last_edge = bounds.max[dimension]
        axis.set_major_locator(FixedLocator(kept))
    for spine in axes.spines.values():
        spine.set(color=ink, linewidth=0.8)
    axes.grid(False)


def _outer_map_frame(figure, axes):
    from matplotlib.patches import Rectangle
    from matplotlib.transforms import Bbox

    figure.canvas.draw()
    renderer = figure.canvas.get_renderer()
    tick_labels = axes.get_xticklabels(which="both") + axes.get_yticklabels(which="both")
    label_bounds = [label.get_window_extent(renderer) for label in tick_labels if label.get_text()]
    bounds = Bbox.union([axes.bbox, *label_bounds])
    # Four points give about five pixels of clearance at 96 dpi.
    bounds = bounds.padded(renderer.points_to_pixels(4)).transformed(
        figure.transFigure.inverted()
    )
    figure.add_artist(Rectangle(
        bounds.min, bounds.width, bounds.height, transform=figure.transFigure,
        fill=False, linewidth=1.1, edgecolor="#0f172a", gid="map-outer-frame", zorder=4,
    ))
    axes.xaxis.set_label_coords(axes.get_position().x0 + axes.get_position().width / 2,
                                bounds.ymin - 0.009, transform=figure.transFigure)
    axes.yaxis.set_label_coords(bounds.xmin - 0.007,
                                axes.get_position().y0 + axes.get_position().height / 2,
                                transform=figure.transFigure)
    return bounds


def _technical_block(panel, title, subtitle, data, x, y, units, crs, source, axis_unit,
                     label_text, *, geodetic=False):
    dx, dy = np.diff(x), np.diff(y)
    if dx.size and dy.size and np.allclose(dx, dx[0]) and np.allclose(dy, dy[0]):
        spacing = f"{dx[0]:g} × {dy[0]:g} {axis_unit}"
    elif not dx.size or not dy.size:
        spacing = label_text("Unavailable (single cell on an axis)")
    else:
        spacing = label_text("Variable spacing")
    valid = data[np.isfinite(data)]
    unit = f" {units}" if units else ""
    minimum = f"{valid.min():.6g}{unit}" if valid.size else "—"
    maximum = f"{valid.max():.6g}{unit}" if valid.size else "—"
    limits = f"{label_text('Min')} {minimum} / {label_text('Max')} {maximum}"
    crs = crs if crs is not None else label_text("Local Cartesian (metres)")
    rows = [(title, 11, "bold", "#0f172a")]
    if subtitle:
        rows.append((subtitle, 8, "normal", "#334155"))
    rows.extend([
        (f"{label_text('CRS')}  {crs}", 8, "normal", "#334155"),
        (f"{label_text('Grid')}  {spacing} · {limits}", 8, "normal", "#334155"),
    ])
    if source:
        rows.append((f"{label_text('Source')}  {source}", 8, "normal", "#334155"))
    if geodetic:
        portrait = panel.figure.get_figheight() > panel.figure.get_figwidth()
        center, width = (0.405, 0.32) if portrait else (0.50, 0.34)
    else:
        center, width = 0.57, 0.48
    for i, (label, size, weight, color) in enumerate(rows):
        text = panel.text(center, 0.95 - i * 0.185, label, ha="center", va="top",
                          fontsize=size, weight=weight, color=color, parse_math=False)
        _fit_text(text, panel.bbox.width * width)


def _fit_text(text, max_width):
    renderer = text.figure.canvas.get_renderer()
    width = text.get_window_extent(renderer).width
    if width > max_width:
        text.set_fontsize(text.get_fontsize() * max_width / width)


def _map_sheet(figure, title, subtitle):
    from matplotlib.patches import Rectangle

    figure.add_artist(Rectangle(
        (0.015, 0.015), 0.97, 0.97, transform=figure.transFigure,
        fill=False, linewidth=1.2, edgecolor="#0f172a", gid="sheet-frame",
    ))
    heading_y = 1 - 0.24 / figure.get_figheight()
    heading = figure.text(0.055, heading_y, title, va="top", fontsize=16, weight="bold",
                          color="#0f172a", parse_math=False)
    _fit_text(heading, figure.bbox.width * 0.89)
    if subtitle:
        subheading = figure.text(0.055, heading_y - 0.29 / figure.get_figheight(),
                                 subtitle, va="top", fontsize=9,
                                 color="#334155", parse_math=False)
        _fit_text(subheading, figure.bbox.width * 0.89)


def _legend_panel(figure, map_bounds, colour, shade_note, label_text, *, horizontal):
    width, height = figure.get_size_inches()
    label = f"GeoRamp: {colour['ramp']}\n({label_text(colour['method'])}){shade_note}"
    if horizontal:
        bottom = map_bounds.ymin - 0.90 / height
        cax = figure.add_axes((0.10, bottom, 0.52, 0.15 / height))
        note_x, note_y = 0.68, bottom + 0.15 / height
    else:
        bar_height = 3.168 / height
        left = map_bounds.xmax + 0.027
        bottom = max(2.56 / height, (map_bounds.ymin + map_bounds.ymax - bar_height) / 2)
        bar_width = 3.168 / (22 * width)
        cax = figure.add_axes((left, bottom, bar_width, bar_height))
        note_x, note_y = left, bottom - 0.47 / height
    note = figure.text(note_x, note_y, label, va="top", fontsize=7.5,
                       color="#334155", parse_math=False)
    _fit_text(note, figure.bbox.width * (0.97 - note_x))
    return cax


def _center_horizontal_map(figure, axes, cax, panel, diagram):
    """Center the decorated map and horizontal legend between heading and footer."""
    figure.canvas.draw()
    renderer = figure.canvas.get_renderer()
    height = figure.bbox.height
    frame = next(artist for artist in figure.artists if artist.get_gid() == "map-outer-frame")
    note = figure.texts[-1]
    top = frame.get_window_extent(renderer).ymax
    bottom = min(cax.get_tightbbox(renderer).ymin, note.get_window_extent(renderer).ymin)
    header_bottom = min(text.get_window_extent(renderer).ymin for text in figure.texts[:-1])
    footer_top = max(panel.bbox.ymax, diagram.bbox.ymax if diagram is not None else 0)
    offset = (header_bottom + footer_top - top - bottom) / (2 * height)
    for axis in (axes, cax):
        bounds = axis.get_position(original=True)
        axis.set_position(bounds.translated(0, offset))
    frame.set_y(frame.get_y() + offset)
    note.set_y(note.get_position()[1] + offset)
    for label in (axes.xaxis.label, axes.yaxis.label):
        label.set_y(label.get_position()[1] + offset)


def _map_coordinates(crs, system):
    """Return the horizontal unit, its SI factor and whether it is angular."""
    if crs is None:
        return "m", 1.0, False
    label = str(crs).strip().casefold()
    if label.startswith("longitude/latitude") or re.match(r"^(epsg:4326|ogc:crs84)\b", label):
        return "°", math.pi / 180, True
    if system is not None and system.axis_info and (system.is_geographic or system.is_projected):
        axis = system.axis_info[0]
        unit = {"degree": "°", "metre": "m", "foot": "ft", "US survey foot": "US ft"}.get(
            axis.unit_name, axis.unit_name,
        )
        return unit, axis.unit_conversion_factor, system.is_geographic
    return "m", 1.0, False


def _grid_figure(
    values,
    x_axis,
    y_axis,
    *,
    title,
    units,
    ramp,
    recipe,
    stretch,
    vmin,
    vmax,
    percentiles,
    symmetric_zero,
    preset,
    contours,
    hillshade,
    azimuth_deg,
    altitude_deg,
    dpi,
    crs,
    subtitle,
    source,
    north_arrow,
    survey_date,
    declination_deg,
    annual_change_deg,
    scale_bar,
    map_frame,
    page_orientation,
    language,
    label_text,
):
    if page_orientation not in ("auto", "landscape", "portrait"):
        raise ValueError("page_orientation must be auto, landscape or portrait")
    data = np.ma.asarray(values, dtype=float).filled(np.nan)
    if data.ndim != 2:
        raise ValueError("Expected a two-dimensional scalar grid")
    x, y = np.asarray(x_axis, dtype=float), np.asarray(y_axis, dtype=float)
    rows, columns = data.shape
    x_edges = _axis_edges(x, columns, "x_axis")
    y_edges = _axis_edges(y, rows, "y_axis")
    if x_edges[0] > x_edges[-1]:
        x, x_edges, data = x[::-1], x_edges[::-1], data[:, ::-1]
    if y_edges[0] > y_edges[-1]:
        y, y_edges, data = y[::-1], y_edges[::-1], data[::-1, :]

    system = resolve_crs(crs)
    axis_unit, coordinate_factor, geographic = _map_coordinates(crs, system)
    if recipe is not None:
        recipe = load_georamp_recipe(recipe)
    colour = apply_color_ramp(
        data, ramp=ramp, recipe=recipe, stretch=stretch, vmin=vmin, vmax=vmax,
        percentiles=percentiles, symmetric_zero=symmetric_zero, preset=preset, units=units,
    )
    units = colour["units"]
    rgba = colour["rgba"]
    shade_note = f" ({label_text('sun-shaded')})" if hillshade else ""
    if hillshade:
        if geographic:
            # Convert angular derivatives to local distances on a mean-radius sphere.
            radius = 6_371_008.8
            _shade(rgba, data, x * coordinate_factor * radius, y * coordinate_factor * radius,
                   azimuth_deg, altitude_deg, latitudes_rad=y * coordinate_factor)
        else:
            _shade(rgba, data, x * coordinate_factor, y * coordinate_factor,
                   azimuth_deg, altitude_deg)
    sheet = None
    if map_frame:
        aspect = (x_edges[-1] - x_edges[0]) / (y_edges[-1] - y_edges[0])
        sheet = _map_layout(aspect, page_orientation)
    figure, axes = _figure(dpi, sheet=sheet)
    if not map_frame:
        axes.set_title(title)
    axes.pcolorfast(x_edges, y_edges, rgba)
    axes.set_aspect("equal")
    x_name, y_name = ("Longitude", "Latitude") if geographic else ("Easting", "Northing")
    xlabel, ylabel = f"{label_text(x_name)} ({axis_unit})", f"{label_text(y_name)} ({axis_unit})"
    if map_frame:
        axes.set_xlabel(xlabel, fontsize=8, color="#334155")
        axes.set_ylabel(ylabel, fontsize=8, color="#334155")
    else:
        axes.set(xlabel=xlabel, ylabel=ylabel)
    if contours and min(data.shape) >= 2 and colour["vmin"] < colour["vmax"]:
        levels = np.unique(np.linspace(colour["vmin"], colour["vmax"], 9)[1:-1])
        if np.isfinite(data).any():
            axes.contour(
                x,
                y,
                np.ma.masked_invalid(data),
                levels=levels,
                colors="#202932",
                linewidths=0.55,
                alpha=0.65,
            )
    cax = diagram = panel = None
    horizontal = False
    if map_frame:
        horizontal = sheet[2]
        _cartographic_frame(axes)
        _map_sheet(figure, title, subtitle)
        map_bounds = _outer_map_frame(figure, axes)
        directions = None
        if north_arrow and not geographic:
            directions = north_directions(
                system, (x_edges[0] + x_edges[-1]) / 2, (y_edges[0] + y_edges[-1]) / 2,
                survey_date=survey_date, declination_deg=declination_deg,
                annual_change_deg=annual_change_deg,
            )
        width, height = figure.get_size_inches()
        portrait = height > width
        panel = figure.add_axes((0.04, 0.274 / height, 0.92, 1.08 / height), frameon=False)
        panel.set_axis_off()
        if scale_bar and geographic:
            panel.text(0.026, 0.96, label_text("Scale varies with latitude"), va="top",
                       fontsize=10, weight="bold", color="#0f172a")
        elif scale_bar:
            _scale_bar(panel, axes, (x_edges[-1] - x_edges[0]) * coordinate_factor, label_text)
        _technical_block(panel, title, subtitle, data, x, y, units, crs, source, axis_unit,
                         label_text, geodetic=directions is not None)
        if north_arrow and not geographic and directions is None:
            _north_arrow(panel)
        cax = _legend_panel(figure, map_bounds, colour, shade_note, label_text, horizontal=horizontal)
        if directions is not None:
            left = 4.26 if portrait else 0.687 * width
            diagram = draw_north_diagram(figure, directions, (
                left / width, 0.252 / height, (0.971 * width - left) / width, 1.188 / height,
            ), language=language)
    elif hillshade:
        units = f"{units}{shade_note}".strip()
    _colorbar(figure, axes, data, colour, recipe, units, cax=cax, horizontal=horizontal)
    if horizontal:
        _center_horizontal_map(figure, axes, cax, panel, diagram)
    return figure, colour


def _auto_preset(preset, values, source, title, units):
    if preset != "auto":
        return preset, units
    for name in (source, title):
        inferred = infer_geophysical_preset(name, data=values)
        if inferred is not None:
            return inferred, units if units is not None else inferred_product_units(name, inferred)
    return None, units


def _map_title(title, preset, fallback, language):
    if title is not None:
        return title
    if preset is not None:
        return geophysical_preset_title(preset, language=language) or fallback
    return fallback


@_cartographic_font
def render_magnetogram(
    values,
    x_axis,
    y_axis,
    output_path,
    *,
    title=None,
    units=None,
    ramp=None,
    georamp_recipe=None,
    stretch=None,
    vmin=_UNSET,
    vmax=_UNSET,
    percentiles=_UNSET,
    symmetric_zero: bool | None = None,
    preset: str | None = None,
    contours=False,
    hillshade: bool = False,
    azimuth_deg: float = 315.0,
    altitude_deg: float = 45.0,
    dpi=300,
    fmt=None,
    crs=None,
    subtitle=None,
    source=None,
    product_name=None,
    north_arrow=True,
    survey_date=None,
    declination_deg=None,
    annual_change_deg=None,
    scale_bar=True,
    map_frame=True,
    page_orientation="auto",
    language="en",
) -> dict:
    """Render a magnetic grid with optional contours and directional hillshade.

    Without a GeoRamp recipe, stretch defaults to "equal_area".
    With preset="auto", infer from product_name (or source if omitted), then title, and values.
    If title is omitted, use the preset title when available.
    Language selects generated labels (en, es, pt). Supplied titles, subtitles
    and source names are used verbatim.
    Axes keep their input coordinates. Geographic sheets omit a single metric
    scale. Use a geographic CRS or "Longitude/latitude" for degrees without a
    known datum. Local coordinates and unrecognized CRS labels assume metres.
    A verified projected CRS shows grid convergence. Supply an ISO survey date
    for IGRF at zero ellipsoidal height, or pass an east-positive declination and
    optional signed annual change in degrees per year.
    With map_frame enabled, page_orientation can be "auto", "landscape", or
    "portrait". Automatic sheets fit the largest map at its original aspect.
    """
    label_text = _sheet_labeler(language)
    preset, units = _auto_preset(preset, values, product_name or source, title, units)
    figure, colour = _grid_figure(
        values,
        x_axis,
        y_axis,
        title=_map_title(title, preset, label_text("Magnetogram"), language),
        units="nT" if units is None and preset is None else units,
        ramp="classic_geophysics" if ramp is None and preset is None else ramp,
        recipe=georamp_recipe,
        stretch="equal_area" if stretch is None and preset is None else stretch,
        vmin=vmin,
        vmax=vmax,
        percentiles=percentiles,
        symmetric_zero=symmetric_zero,
        preset=preset,
        contours=contours,
        hillshade=hillshade,
        azimuth_deg=azimuth_deg,
        altitude_deg=altitude_deg,
        dpi=dpi,
        crs=crs,
        subtitle=subtitle,
        source=source,
        north_arrow=north_arrow,
        survey_date=survey_date,
        declination_deg=declination_deg,
        annual_change_deg=annual_change_deg,
        scale_bar=scale_bar,
        map_frame=map_frame,
        page_orientation=page_orientation,
        language=language,
        label_text=label_text,
    )
    path, fmt, width, height = _save(figure, output_path, fmt)
    return dict(
        path=path,
        format=fmt,
        width_px=width,
        height_px=height,
        vmin=colour["vmin"],
        vmax=colour["vmax"],
        ramp=colour["ramp"],
        method=colour["method"],
        units=colour["units"],
        preset=preset,
        crs=crs,
        hillshade=bool(hillshade),
    )


@_cartographic_font
def render_stacked_profiles(
    distance,
    series,
    output_path,
    *,
    title="Stacked Profiles",
    xlabel="Distance (m)",
    ylabel="Amplitude",
    labels=None,
    zero_line=True,
    dpi=300,
    fmt=None,
) -> dict:
    """Overlay one or more profiles on a shared distance and amplitude scale."""
    from matplotlib import colormaps

    distance = np.asarray(distance, dtype=float)
    if distance.ndim != 1 or not distance.size or not np.isfinite(distance).all():
        raise ValueError("distance must be a non-empty vector of finite coordinates")
    names = None
    if isinstance(series, dict):
        names = list(series)
        series = list(series.values())
    profiles = np.atleast_2d(np.asarray(series, dtype=float))
    if profiles.ndim != 2 or not profiles.size or profiles.shape[1] != distance.size:
        raise ValueError("Expected one or more profiles with one value per distance")
    if labels is not None:
        names = [labels] if isinstance(labels, str) else list(labels)
    if names is None:
        names = [f"Profile {i + 1}" for i in range(len(profiles))]
    if len(names) != len(profiles):
        raise ValueError("Expected one label per profile")

    figure, axes = _figure(dpi)
    axes.set(title=title, xlabel=xlabel, ylabel=ylabel)
    if zero_line:
        axes.axhline(0, color="#51616e", linewidth=0.8, linestyle="--", zorder=1)
    palette = colormaps["tab10"].colors
    valid = np.isfinite(profiles)
    for i, (profile, good, name) in enumerate(zip(profiles, valid, names)):
        axes.plot(
            distance,
            np.where(good, profile, np.nan),
            color=palette[i % len(palette)],
            label=name,
            linewidth=1.35,
            marker="o" if distance.size == 1 else None,
        )
    axes.legend()
    finite = profiles[valid]
    lo, hi = (float(finite.min()), float(finite.max())) if finite.size else (0.0, 1.0)
    path, fmt, width, height = _save(figure, output_path, fmt)
    return dict(
        path=path,
        format=fmt,
        width_px=width,
        height_px=height,
        vmin=lo,
        vmax=hi,
        ramp="tab10",
    )


@_cartographic_font
def render_map(
    values,
    x_axis,
    y_axis,
    output_path,
    *,
    title=None,
    units=None,
    ramp=None,
    georamp_recipe=None,
    stretch=None,
    vmin=_UNSET,
    vmax=_UNSET,
    percentiles=_UNSET,
    symmetric_zero: bool | None = None,
    preset: str | None = None,
    hillshade=False,
    azimuth_deg=315.0,
    altitude_deg=45.0,
    dpi=300,
    fmt=None,
    crs=None,
    subtitle=None,
    source=None,
    product_name=None,
    north_arrow=True,
    survey_date=None,
    declination_deg=None,
    annual_change_deg=None,
    scale_bar=True,
    map_frame=True,
    page_orientation="auto",
    language="en",
) -> dict:
    """Render a geophysical grid, with optional illumination from compass azimuth.

    Without a GeoRamp recipe, stretch defaults to "linear".
    With preset="auto", infer from product_name (or source if omitted), then title, and values.
    If title is omitted, use the preset title when available.
    Language selects generated labels (en, es, pt). Supplied titles, subtitles
    and source names are used verbatim.
    Axes keep their input coordinates. Geographic sheets omit a single metric
    scale. Use a geographic CRS or "Longitude/latitude" for degrees without a
    known datum. Local coordinates and unrecognized CRS labels assume metres.
    A verified projected CRS shows grid convergence. Supply an ISO survey date
    for IGRF at zero ellipsoidal height, or pass an east-positive declination and
    optional signed annual change in degrees per year.
    With map_frame enabled, page_orientation can be "auto", "landscape", or
    "portrait". Automatic sheets fit the largest map at its original aspect.
    """
    label_text = _sheet_labeler(language)
    preset, units = _auto_preset(preset, values, product_name or source, title, units)
    figure, colour = _grid_figure(
        values,
        x_axis,
        y_axis,
        title=_map_title(title, preset, label_text("Geophysical Map"), language),
        units="" if units is None and preset is None else units,
        ramp="viridis" if ramp is None and preset is None else ramp,
        recipe=georamp_recipe,
        stretch="linear" if stretch is None and preset is None else stretch,
        vmin=vmin,
        vmax=vmax,
        percentiles=percentiles,
        symmetric_zero=symmetric_zero,
        preset=preset,
        contours=False,
        hillshade=hillshade,
        azimuth_deg=azimuth_deg,
        altitude_deg=altitude_deg,
        dpi=dpi,
        crs=crs,
        subtitle=subtitle,
        source=source,
        north_arrow=north_arrow,
        survey_date=survey_date,
        declination_deg=declination_deg,
        annual_change_deg=annual_change_deg,
        scale_bar=scale_bar,
        map_frame=map_frame,
        page_orientation=page_orientation,
        language=language,
        label_text=label_text,
    )
    path, fmt, width, height = _save(figure, output_path, fmt)
    return dict(
        path=path,
        format=fmt,
        width_px=width,
        height_px=height,
        vmin=colour["vmin"],
        vmax=colour["vmax"],
        ramp=colour["ramp"],
        method=colour["method"],
        units=colour["units"],
        preset=preset,
        crs=crs,
        hillshade=bool(hillshade),
    )
