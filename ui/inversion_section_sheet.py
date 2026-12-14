"""Localized section sheet and exports from a live volume curtain."""

import json

import numpy as np
from matplotlib.cm import ScalarMappable
from matplotlib.colors import BoundaryNorm, ListedColormap, LogNorm, Normalize
from matplotlib.patches import Rectangle
from matplotlib.ticker import MaxNLocator

from .i18n import inversion_property_label, language
from .inversion_review import coordinate_frame_label


_LABELS = {
    "title": ("Inversion section", "Sección de inversión", "Seção de inversão"),
    "distance": ("Distance along trace (m)", "Distancia a lo largo de la traza (m)",
                 "Distância ao longo do traçado (m)"),
    "elevation": ("Elevation (m)", "Elevación (m)", "Elevação (m)"),
    "ve": ("Vertical exaggeration", "Exageración vertical", "Exagero vertical"),
    "location": ("Trace location", "Ubicación de la traza", "Localização do traçado"),
    "azimuth": ("Grid azimuth", "Azimut de cuadrícula", "Azimute de quadrícula"),
    "nodata": ("No data", "Sin datos", "Sem dados"),
}


def draw_section_sheet(figure, section, model, state, exaggeration, *, language_code):
    """Draw physical elevation ticks at an explicit display aspect ratio."""
    index = {"en": 0, "es": 1, "pt": 2}[language_code]

    def label(key):
        return _LABELS[key][index]

    title = label("title")
    frame = f'{coordinate_frame_label(model.crs)}  ·  {label("ve")} {exaggeration:g}×  ·  {label("nodata")} ▧'
    # The UI uses the plug-in language, also passed explicitly for the sheet.
    property_title = inversion_property_label(state.property, language_code)
    units = model.units.get(state.property, "")
    figure.clear()
    figure.set_facecolor("white")
    figure.text(.09, .935, title, fontsize=22, weight="bold", color="#172638")
    figure.text(.09, .882, frame, fontsize=10, color="#445367")
    axis = figure.add_axes((.09, .23, .61, .60))
    axis.patch.set_facecolor("#f0f2f5")
    axis.patch.set_hatch("///")
    axis.patch.set_edgecolor("#d5dce4")
    mesh = axis.pcolormesh(section.u, section.v, section.values, shading="flat")
    mesh.set_array(None)
    mesh.set_facecolor(state.rgba(section.values).reshape(-1, 4) / 255)
    axis.set(xlim=(section.u[0], section.u[-1]), ylim=(section.v[0], section.v[-1]),
             xlabel=label("distance"), ylabel=label("elevation"))
    axis.set_aspect(exaggeration)
    axis.yaxis.set_major_locator(MaxNLocator(6))
    axis.ticklabel_format(style="plain", useOffset=False)

    mini = figure.add_axes((.755, .46, .205, .34))
    lo, hi = model.bounds
    mini.add_patch(Rectangle(lo[:2], *(hi[:2] - lo[:2]), facecolor="#eef2f6",
                             edgecolor="#7e8c9e", lw=.9))
    mini.plot(*section.trace.T, ".-", color="#b64c20", markersize=6)
    mini.autoscale_view()
    mini.set_aspect("equal")
    figure.text(.8575, .81, label("location"), ha="center", fontsize=11, weight="bold")
    mini.set_xticks([])
    mini.set_yticks([])
    mini.annotate("N", xy=(.88, .87), xytext=(.88, .65), ha="center",
                  xycoords="axes fraction", arrowprops={"arrowstyle": "->"})
    segments = []
    count = len(section.vertices)
    for i, (point, distance) in enumerate(zip(section.trace, section.vertices), 1):
        if count <= 12 or i in (1, count):
            mini.annotate(str(i), point, xytext=(4, 4), textcoords="offset points", fontsize=8)
            axis.annotate(str(i), (distance, 1), xycoords=("data", "axes fraction"),
                          xytext=(0, 4), textcoords="offset points", ha="center", fontsize=8)
        if i not in (1, count):
            axis.axvline(distance, ls=":", lw=.6, color="#58708a")
        if i < count:
            segments.append(f"{i} → {i+1}   {section.azimuths[i-1]:.1f}°")
    figure.text(.755, .415, label("azimuth"), weight="bold", fontsize=10)
    figure.text(.755, .385, "\n".join(segments[:9] + (["…"] if len(segments) > 9 else [])),
                va="top", fontsize=8)

    low, high = state.limits
    if state.discrete:
        edges = state.positions
        samples = (edges[:-1] + edges[1:]) / 2
        norm = BoundaryNorm(edges, len(samples))
    else:
        norm = (LogNorm if state.logarithmic else Normalize)(low, high)
        samples = norm.inverse(np.linspace(0, 1, 256))
    cmap = ListedColormap(state.rgba(samples)[:, :3] / 255)
    bar = figure.colorbar(ScalarMappable(norm=norm, cmap=cmap),
                          cax=figure.add_axes((.09, .11, .61, .025)),
                          orientation="horizontal", spacing="proportional")
    bar.set_label(f"{property_title} ({units})" if units else property_title)
    bar.set_ticks((np.geomspace if state.logarithmic else np.linspace)(low, high, 5))
    return title, frame


def section_metadata(section, model, state, exaggeration):
    return dict(crs=model.crs, z="elevation_m_positive_up", distance="projected_m",
                vertical_exaggeration=exaggeration, property=state.property,
                units=model.units.get(state.property, ""), nodata="blank",
                vertices=section.trace.tolist(), vertex_distances_m=section.vertices.tolist(),
                grid_azimuth_deg=section.azimuths.tolist())


def save_section_csv(path, section, metadata):
    """Write the five physical columns and a companion display metadata file."""
    import csv

    companion = path.with_suffix(path.suffix + ".json")
    for target in (path, companion):
        if target.exists():
            raise FileExistsError(target)
    with path.open("x", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(("distance", "x", "y", "z", "value"))
        writer.writerows(tuple(float(v) for v in row[:4]) +
                         (float(row[4]) if np.isfinite(row[4]) else "",)
                         for row in section.table())
    with companion.open("x", encoding="utf-8") as stream:
        json.dump(metadata, stream, indent=2, ensure_ascii=False)


def save_section_png(path, figure, section, model, state, exaggeration, *, language_code=None):
    title, frame = draw_section_sheet(figure, section, model, state, exaggeration,
                                      language_code=language_code or language())
    description = json.dumps(section_metadata(section, model, state, exaggeration))
    with path.open("xb") as stream:
        figure.savefig(stream, format="png", dpi=160,
                       metadata={"Title": title, "Description": frame + "\n" + description})
