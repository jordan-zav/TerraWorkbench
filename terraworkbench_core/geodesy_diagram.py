"""North directions at the centre of a projected map sheet."""

from dataclasses import dataclass
from datetime import datetime, timedelta
import math
import re


def resolve_crs(crs):
    """Resolve standard CRS definitions and labels prefixed by an authority code."""
    if crs is None:
        return None
    try:
        from pyproj import CRS
        from pyproj.exceptions import CRSError
    except ImportError:
        return None
    authority = re.match(r"^(?:EPSG:\d+|OGC:CRS84)\b", str(crs).strip(), re.IGNORECASE)
    try:
        return CRS.from_user_input(authority[0].upper() if authority else crs)
    except CRSError:
        return None


def _signed_angle(angle):
    return (angle + 180) % 360 - 180


@dataclass(frozen=True)
class NorthDirections:
    """Convergence and declination clockwise from true north, in degrees."""

    convergence_deg: float
    declination_deg: float | None = None
    annual_change_deg: float | None = None
    model_date: str | None = None

    @property
    def grid_to_magnetic_deg(self):
        if self.declination_deg is not None:
            return _signed_angle(self.declination_deg - self.convergence_deg)
        return None


def north_directions(crs, x, y, *, survey_date=None, declination_deg=None, annual_change_deg=None):
    """Evaluate directions at a projected map centre, with optional IGRF at h=0 km."""
    if crs is None or not crs.is_projected:
        return None
    from pyproj import Proj, Transformer
    from pyproj.exceptions import ProjError

    try:
        geodetic = crs.geodetic_crs
        lon, lat = Transformer.from_crs(
            crs, geodetic, always_xy=True,
        ).transform(x, y, errcheck=True)
        # PROJ factors take degrees relative to the native prime meridian.
        lon_axis, lat_axis = sorted(
            geodetic.axis_info[:2], key=lambda axis: axis.direction not in ("east", "west"),
        )
        lon = math.degrees(lon * lon_axis.unit_conversion_factor)
        lat = math.degrees(lat * lat_axis.unit_conversion_factor)
        convergence = Proj(crs).get_factors(lon, lat, errcheck=True).meridian_convergence
    except ProjError:
        return None
    if not math.isfinite(convergence):
        return None
    if declination_deg is not None:
        declination_deg = float(declination_deg)
        annual_change_deg = None if annual_change_deg is None else float(annual_change_deg)
        if not math.isfinite(declination_deg) or (
            annual_change_deg is not None and not math.isfinite(annual_change_deg)
        ):
            raise ValueError("Declination and annual change must be finite")
        return NorthDirections(convergence, _signed_angle(declination_deg), annual_change_deg)
    if survey_date is not None:
        try:
            lon, lat = Transformer.from_crs(
                crs, "EPSG:4326", always_xy=True, allow_ballpark=False,
            ).transform(x, y, errcheck=True)
            return _igrf_directions(convergence, lon, lat, survey_date)
        except Exception:
            # Invalid dates and optional model/transform failures retain both geodetic rays.
            return NorthDirections(convergence)
    return NorthDirections(convergence)


def _igrf_directions(convergence, lon, lat, survey_date):
    from .geomagnetism import igrf_field

    if hasattr(survey_date, "isoformat"):
        survey_date = survey_date.isoformat()
    field = igrf_field([lon], [lat], [0.0], survey_date)
    date = datetime.fromisoformat(field["recipe"]["date_utc"])
    end_year = int(field["recipe"]["epoch_range"][1])
    year = timedelta(days=365.2425)
    # Near the last epoch, measure the change over the preceding year.
    direction = 1 if date + year <= datetime(end_year, 1, 1) else -1
    comparison = igrf_field([lon], [lat], [0.0], date + direction * year)
    declination = float(field["declination_degrees"][0])
    change = direction * _signed_angle(float(comparison["declination_degrees"][0]) - declination)
    if not math.isfinite(declination) or not math.isfinite(change):
        raise ValueError("IGRF did not return finite directions")
    return NorthDirections(convergence, declination, change, date.date().isoformat())


_NORTH_LABELS = {
    "en": ("GN", "MN", "W", "yr", "Grid convergence", "Magnetic declination",
           "Annual change", "Map centre", "Grid az. = True az. − γ",
           "Grid az. = Mag. az. + (D − γ)", "Angles not to scale"),
    "es": ("NC", "NM", "O", "año", "Convergencia de cuadrícula", "Declinación magnética",
           "Variación anual", "Centro del mapa", "Az. cuad. = Az. verd. − γ",
           "Az. cuad. = Az. mag. + (D − γ)", "Ángulos fuera de escala"),
    "pt": ("NQ", "NM", "O", "ano", "Convergência meridiana", "Declinação magnética",
           "Variação anual", "Centro do mapa", "Az. quad. = Az. verd. − γ",
           "Az. quad. = Az. mag. + (D − γ)", "Diagrama esquemático"),
}


def _degrees_minutes(angle, west, year, *, rate=False):
    minutes = round(abs(angle) * 60)
    degrees, minutes_in_degree = divmod(minutes, 60)
    value = f"{degrees}° {minutes_in_degree:02d}′"
    if rate:
        sign = ("−" if angle < 0 else "+") if minutes else ""
        return f"{sign}{value}/{year}"
    return f"{value} {west if angle < 0 else 'E'}" if minutes else value


def draw_north_diagram(figure, directions, position, *, language="en"):
    """Draw a schematic vector diagram in the reserved right-hand footer."""
    from matplotlib.patches import FancyArrowPatch

    (grid, magnetic_north, west, year, convergence_label, declination_label, change_label,
     centre, true_conversion, magnetic_conversion, schematic) = _NORTH_LABELS[language]
    diagram = figure.add_axes(position, frameon=False)
    diagram.set_gid("geodetic-norths")
    diagram.set_axis_off()
    diagram.set_xlim(0, diagram.bbox.width / figure.dpi)
    diagram.set_ylim(0, diagram.bbox.height / figure.dpi)
    renderer = figure.canvas.get_renderer()

    convergence = directions.convergence_deg
    grid_to_mag = directions.grid_to_magnetic_deg
    ink, magnetic = "#0f172a", "#28536e"
    rays = [(-convergence, "★", ink), (0.0, grid, ink)]
    if grid_to_mag is not None:
        rays.append((grid_to_mag, magnetic_north, magnetic))
    # Preserve the order of the rays. Open small angles so all tips and labels
    # remain distinct, and keep very large angles within the schematic fan.
    rays.sort(key=lambda ray: ray[0])
    grid_index = next(i for i, (_, label, _) in enumerate(rays) if label == grid)
    for i, (offset, label, colour) in enumerate(rays):
        step = i - grid_index
        if step:
            outer_steps = i if step < 0 else len(rays) - 1 - i
            limit = 38 - 19 * outer_steps
            offset = math.copysign(max(19 * abs(step), min(limit, abs(offset))), step)
        angle = math.radians(offset)
        dx, dy = math.sin(angle), math.cos(angle)
        origin_x, origin_y = 0.54, 0.36
        diagram.add_patch(FancyArrowPatch(
            (origin_x, origin_y), (origin_x + 0.61 * dx, origin_y + 0.61 * dy),
            arrowstyle="-|>", mutation_scale=7, shrinkA=0, shrinkB=0,
            color=colour, linewidth=0.9, linestyle="--" if label == magnetic_north else "-",
        ))
        tip_label = diagram.text(
            origin_x + 0.74 * dx, origin_y + 0.74 * dy, label,
            ha="center", va="center", fontsize=8, weight="bold", color=colour,
            fontfamily="DejaVu Sans" if label == "★" else None,
        )
        margin = tip_label.get_window_extent(renderer).width / (2 * figure.dpi) + 0.015
        tip_label.set_x(min(1.10 - margin, max(margin, tip_label.get_position()[0])))

    def angle(value, *, rate=False):
        return _degrees_minutes(value, west, year, rate=rate)

    rows = [f"γ   {convergence_label} {angle(convergence)}"]
    if grid_to_mag is not None:
        rows.extend([
            f"D   {declination_label} {angle(directions.declination_deg)}",
            f"{grid}–{magnetic_north}   {angle(grid_to_mag)}",
        ])
        if directions.annual_change_deg is not None:
            rows.append(f"{change_label}   {angle(directions.annual_change_deg, rate=True)}")
    caption = f"IGRF {directions.model_date} · h = 0 km" if directions.model_date else centre
    rows.insert(0, caption)
    max_width = diagram.bbox.width - 1.14 * figure.dpi
    for i, row in enumerate(rows):
        label = diagram.text(1.10, 1.12 - i * 0.158, row, va="top", fontsize=7.4,
                             color=ink, parse_math=False)
        width = label.get_window_extent(renderer).width
        if width > max_width:
            label.set_fontsize(label.get_fontsize() * max_width / width)
    conversion = magnetic_conversion if grid_to_mag is not None else true_conversion
    diagram.text(0.07, 0.23, conversion, va="top", fontsize=7.4, color=ink)
    diagram.text(0.07, 0.015, schematic, va="bottom", fontsize=6.8, color="#334155")
    return diagram
