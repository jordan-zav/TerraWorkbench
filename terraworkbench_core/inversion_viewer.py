"""Read inversion cell models and sample exact containing-cell sections.

Coordinates are projected metres with positive-up elevation. Cells use half-open
bounds [lower, upper); the outer upper boundary is outside. No interpolation is
performed. MVI inclination is positive down, declination clockwise from grid
north, and Cartesian z is positive up. Zero vectors have undefined directions.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
import json
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree


@dataclass
class Section:
    """North-up raster values and GDAL transform; vertical axes are local metres."""

    values: np.ndarray
    transform: tuple
    property: str
    units: str
    crs: str
    plane: str
    cell_indices: np.ndarray


class InversionModel:
    """Validated axis-aligned cell geometry and full-cell physical properties."""

    def __init__(self, centers, widths, active, properties, units, crs="", metadata=None):
        """Copy finite cell boxes and mask inactive values before building an index."""
        self.centers = np.array(centers, dtype=float, copy=True)
        self.widths = np.array(widths, dtype=float, copy=True)
        raw_active = np.asarray(active)
        n = len(self.centers)
        if (self.centers.shape != (n, 3) or self.widths.shape != (n, 3)
                or raw_active.shape != (n,) or not n
                or not np.isfinite(self.centers).all()
                or not np.isfinite(self.widths).all() or np.any(self.widths <= 0)
                or not np.isin(raw_active, [0, 1]).all()):
            raise ValueError("Invalid mesh geometry or active-cell mask")
        self.active = raw_active.astype(bool)
        if not self.active.any():
            raise ValueError("The model has no active cells")
        self.lower = self.centers - self.widths / 2
        self.upper = self.centers + self.widths / 2
        self.bounds = np.array([self.lower.min(axis=0), self.upper.max(axis=0)])
        self.properties = {}
        for name, value in properties.items():
            value = np.array(value, dtype=float, copy=True)
            if value.shape != (n,) or not np.isfinite(value[self.active]).all():
                # Undefined vector angles are allowed at zero amplitude.
                if name not in ("inclination", "declination") or value.shape != (n,):
                    raise ValueError("Invalid property: " + name)
            value[~self.active] = np.nan
            self.properties[name] = value
        if not self.properties:
            raise ValueError("No supported model properties")
        self.units = dict(units)
        self.crs = str(crs)
        self.metadata = metadata or {}
        self._groups = []
        # Equal-width groups cover TensorMesh and OcTree. Within a group,
        # nearest normalized centre is the only possible containing box.
        for width in np.unique(self.widths, axis=0):
            indices = np.flatnonzero(np.all(self.widths == width, axis=1))
            self._groups.append((width, indices, cKDTree((self.centers[indices] - self.bounds[0]) / width)))

    def locate(self, points):
        """Return full-cell indices, or -1 outside/inactive; never nearest-fill gaps."""
        points = np.asarray(points, dtype=float)
        if points.ndim != 2 or points.shape[1] != 3 or not np.isfinite(points).all():
            raise ValueError("Points must be finite N x 3 coordinates")
        found = np.full(len(points), -1, dtype=np.int64)
        for width, indices, tree in self._groups:
            # p=infinity matches axis-aligned containing cells, including thin cells.
            normalized = (points - self.bounds[0]) / width
            distance, local = tree.query(normalized, p=np.inf)
            candidate = indices[local]
            inside = np.all((points >= self.lower[candidate]) & (points < self.upper[candidate]), axis=1)
            found[inside] = candidate[inside]
            # At shared faces a nearest-centre query can choose the cell whose
            # upper face excludes the point. Check tied boxes explicitly.
            radius = .5 + np.maximum(1e-12, 8 * np.spacing(np.max(np.abs(normalized), axis=1)))
            for row in np.flatnonzero(~inside & (distance <= radius)):
                neighbors = tree.query_ball_point(normalized[row], radius[row], p=np.inf)
                candidates = indices[neighbors]
                contains = np.all((points[row] >= self.lower[candidates]) & (points[row] < self.upper[candidates]), axis=1)
                if contains.any():
                    found[row] = candidates[contains][0]
        good = found >= 0
        found[good & ~self.active[np.maximum(found, 0)]] = -1
        return found

    def sample(self, points, property):
        """Return stored values at containing active cells; NaN elsewhere."""
        indices = self.locate(points)
        values = np.full(len(indices), np.nan)
        valid = indices >= 0
        values[valid] = self.properties[property][indices[valid]]
        return values

    def section(self, property, plane="xy", coordinate=None, *, depth=None,
                polyline=None, resolution=None, max_pixels=2_000_000):
        """Sample XY, XZ, YZ or distance-Z at regular pixel centres.

        Depth is below the mesh top, not below variable terrain. Elevation is
        absolute positive-up z. Resolution defaults to the smallest cell width;
        coarser spacing samples cells without averaging. Size is bounded before
        allocation. Polyline distances follow each segment in survey coordinates.
        """
        if property not in self.properties or plane not in ("xy", "xz", "yz", "line"):
            raise ValueError("Unknown property or section plane")
        if depth is not None:
            if plane != "xy" or coordinate is not None or not np.isfinite(depth) or depth < 0:
                raise ValueError("Depth requires XY and no elevation coordinate")
            coordinate = self.bounds[1, 2] - depth
        axes = {"xy": (0, 1), "xz": (0, 2), "yz": (1, 2)}
        line = None
        if plane == "line":
            line = np.asarray(polyline, dtype=float)
            if line.ndim != 2 or line.shape[1] != 2 or len(line) < 2 or not np.isfinite(line).all():
                raise ValueError("Polyline requires at least two finite XY vertices")
            lengths = np.linalg.norm(np.diff(line, axis=0), axis=1)
            if np.any(lengths <= 0):
                raise ValueError("Polyline segments must have positive length")
            distances = np.r_[0., np.cumsum(lengths)]
            low = np.array([0., self.bounds[0, 2]])
            high = np.array([distances[-1], self.bounds[1, 2]])
            step = np.array([self.widths[:, :2].min(), self.widths[:, 2].min()])
        else:
            a, b = axes[plane]
            low, high = self.bounds[:, [a, b]]
            step = self.widths[:, [a, b]].min(axis=0)
            if coordinate is None:
                coordinate = self.centers[self.active][0, {"xy": 2, "xz": 1, "yz": 0}[plane]]
            if not np.isfinite(coordinate):
                raise ValueError("Section coordinate must be finite")
        if resolution is not None:
            step = np.broadcast_to(np.asarray(resolution, dtype=float), (2,)).copy()
        if not np.isfinite(step).all() or np.any(step <= 0):
            raise ValueError("Resolution must be finite and positive")
        size = np.ceil((high - low) / step).astype(np.int64)
        if np.any(size <= 0) or int(size[0]) * int(size[1]) > max_pixels:
            raise ValueError("Section exceeds pixel limit; choose a coarser resolution")
        # Preserve exact extent and regular pixels, including non-divisible widths.
        step = (high - low) / size
        u = low[0] + (np.arange(size[0]) + .5) * step[0]
        v = high[1] - (np.arange(size[1]) + .5) * step[1]
        uu, vv = np.meshgrid(u, v)
        points = np.zeros((uu.size, 3))
        if line is not None:
            d = uu.ravel()
            segment = np.minimum(np.searchsorted(distances, d, side="right") - 1, len(line) - 2)
            fraction = (d - distances[segment]) / lengths[segment]
            points[:, :2] = line[segment] + fraction[:, None] * (line[segment + 1] - line[segment])
            points[:, 2] = vv.ravel()
        else:
            points[:, a], points[:, b] = uu.ravel(), vv.ravel()
            points[:, {"xy": 2, "xz": 1, "yz": 0}[plane]] = coordinate
        indices = self.locate(points)
        values = np.full(uu.size, np.nan)
        valid = indices >= 0
        values[valid] = self.properties[property][indices[valid]]
        return Section(values.reshape(uu.shape),
                       (low[0], step[0], 0., high[1], 0., -step[1]),
                       property, self.units.get(property, ""),
                       self.crs if plane == "xy" else "", plane, indices.reshape(uu.shape))


def load_inversion_result(path, manifest=None):
    """Read NPZ plus JSON without pickle or importing QGIS/SimPEG.

    Accepts self-contained Processing exports and Core full-cell exports.
    Historical NPZ lacking cell geometry/CRS must be converted explicitly;
    geometry and coordinate systems are never guessed from observations.
    """
    path = Path(path)
    if path.is_dir():
        candidates = [path / name for name in ("inversion_model.npz", "joint_inversion_model.npz", "model.npz") if (path / name).is_file()]
        if len(candidates) != 1:
            raise ValueError("Choose one inversion NPZ file")
        path = candidates[0]
    if manifest is None:
        candidates = [path.with_suffix(".json"), path.parent / "viewer_manifest.json", path.parent / "run.json"]
        manifest = next((p for p in candidates if p.is_file()), None)
    metadata = json.loads(Path(manifest).read_text(encoding="utf-8-sig")) if manifest else {}
    with np.load(path, allow_pickle=False) as archive:
        arrays = {key: archive[key] for key in archive.files}
    if not all(key in arrays for key in ("cell_centers", "cell_widths", "active")):
        raise ValueError("Result lacks cell geometry; export again or supply a converted NPZ")
    crs = metadata.get("crs", "")
    if not isinstance(crs, str):
        raise ValueError("CRS must be a WKT or authority string")
    n = len(arrays["cell_centers"])
    active = np.asarray(arrays["active"], dtype=bool)
    if active.shape != (n,):
        raise ValueError("Invalid active-cell mask")
    properties, units = {}, {}

    def add(name, value, unit):
        value = np.asarray(value, dtype=float)
        if value.shape == (int(active.sum()),):
            full = np.full(n, np.nan)
            full[active] = value
            value = full
        properties[name], units[name] = value, unit

    for name, keys, unit in (
        ("density", ("density_contrast_g_cm3", "density", "density_active", "gravity"), "g/cm3"),
        ("susceptibility", ("susceptibility_si", "susceptibility", "susceptibility_active"), "SI"),
        ("resistivity", ("resistivity_ohm_m", "resistivity"), "ohm·m"),
        ("conductivity", ("conductivity_s_m", "conductivity"), "S/m"),
    ):
        key = next((key for key in keys if key in arrays), None)
        if key:
            add(name, arrays[key], unit)
    kind = metadata.get("kind", metadata.get("inversion", ""))
    if "model" in arrays:
        model = arrays["model"]
        if kind in ("gravity", "susceptibility"):
            add("density" if kind == "gravity" else "susceptibility", model, "g/cm3" if kind == "gravity" else "SI")
        elif kind == "mvi":
            count = int(active.sum())
            if model.shape == (3 * count,):
                model = model.reshape((count, 3), order="F")
            if model.shape != (count, 3):
                raise ValueError("MVI model must be active Nx3 or component-major 3N")
            for i, name in enumerate(("x", "y", "z")):
                add(name, model[:, i], "SI")
    for name, key in zip(("x", "y", "z"), ("effective_susceptibility_x_si", "effective_susceptibility_y_si", "effective_susceptibility_z_si")):
        if key in arrays:
            add(name, arrays[key], "SI")
    if all(name in properties for name in ("x", "y", "z")):
        x, y, z = (properties[name] for name in ("x", "y", "z"))
        amplitude = np.sqrt(x*x + y*y + z*z)
        add("amplitude", amplitude, "SI")
        inclination = np.degrees(np.arctan2(-z, np.hypot(x, y)))
        declination = np.degrees(np.arctan2(x, y)) % 360
        inclination[amplitude == 0] = np.nan
        declination[(amplitude == 0) | (np.hypot(x, y) == 0)] = np.nan
        add("inclination", inclination, "°")
        add("declination", declination, "°")
    declared_units = metadata.get("model_field_units", metadata.get("units", {}))
    for name in properties:
        if name in declared_units and declared_units[name] != units[name]:
            raise ValueError("Unsupported property units: " + name)
    result = InversionModel(arrays["cell_centers"], arrays["cell_widths"], arrays["active"], properties, units, crs, metadata)
    terrain = arrays.get("topography")
    if terrain is not None and terrain.size:
        if terrain.ndim != 2 or terrain.shape[1] != 3 or not np.isfinite(terrain).all():
            raise ValueError("Invalid recorded topography")
        result.terrain = terrain
    return result


def read_processing_review(folder, *, joint=False):
    """Read the optional Processing diagnostics sidecar for one result."""
    name = "joint_inversion_summary.json" if joint else "inversion_summary.json"
    path = Path(folder) / name
    return json.loads(path.read_text(encoding="utf-8-sig")) if path.is_file() else {}


def inversion_review(model, folder):
    """Read inspection metadata from the viewer, Processing or Core exports.

    A fit threshold and the solver's termination criteria are separate facts.
    Missing facts in historical exports remain unknown.
    """
    metadata = {**model.metadata, **read_processing_review(folder, joint=model.metadata.get("kind") == "joint")}
    solver = metadata.get("solver_diagnostics", metadata.get("diagnostics", {}))
    options = metadata.get("options") or {}
    data = load_fit_diagnostics(folder, model_crs=model.crs)
    history = metadata.get("convergence_history", metadata.get("history", []))
    target = solver.get("target_chi")
    fits = []
    for name, fallback in (
        ("", "normalized_rms"),
        ("gravity", "gravity_normalized_rms"),
        ("magnetics", "magnetic_normalized_rms"),
    ):
        wrms = solver.get("weighted_rms" + ("_" + name if name else ""),
                          metadata.get(fallback, metadata.get("weighted_rms") if not name else None))
        if isinstance(wrms, (int, float)) and np.isfinite(wrms):
            fits.append((name, wrms, wrms**2, 1.0 if name else target))
    if not fits and data is not None and data["wrms"] is not None:
        # Joint reports already identify each survey. The first fit file cannot
        # supply an aggregate residual for those surveys.
        wrms = data["wrms"]
        if np.isfinite(wrms):
            fits.append(("", wrms, wrms**2, target))
    target_met = solver.get("target_reached", solver.get("unit_weighted_rms_met"))
    if target_met is None and fits and all(row[3] is not None for row in fits):
        target_met = all(chi <= goal for _, _, chi, goal in fits)
    uncertainties = dict(metadata.get("uncertainties") or {})
    if not uncertainties and data is not None and data["sigma"] is not None:
        sigma = data["sigma"]
        uncertainties[""] = [float(np.min(sigma)), float(np.median(sigma)), float(np.max(sigma))]
    terrain = metadata.get("terrain")
    if terrain is None:
        if options.get("mesh") is not None:
            terrain = "mesh"
        elif "topography" in options:
            terrain = "survey" if options["topography"] is not None else "flat"
        elif getattr(model, "terrain", None) is not None:
            terrain = "recorded"
    mesh = metadata.get("mesh_type") or options.get("mesh_type")
    if not mesh:
        # Geometry establishes a grid layout, never the original solver class.
        axes = [np.unique(np.column_stack((model.centers[:, i], model.widths[:, i])), axis=0)
                for i in range(3)]
        rectangular = np.prod([len(axis) for axis in axes]) == len(model.centers)
        rectangular = rectangular and all(
            np.allclose(axis[:-1, 0]+axis[:-1, 1]/2, axis[1:, 0]-axis[1:, 1]/2,
                        rtol=0, atol=max(float(np.max(axis[:, 1]))*1e-9, 1e-8))
            for axis in axes)
        rectangular = rectangular and len(np.unique(model.centers, axis=0)) == len(model.centers)
        mesh = "Rectangular cell grid (from geometry)" if rectangular else "Axis-aligned cells (from geometry)"
    return {
        "data": data,
        "fits": fits,
        "target_met": target_met,
        "iteration_limit": solver.get("iteration_limit_reached"),
        "outer_convergence": solver.get("outer_convergence_met"),
        "iterations": metadata.get("iterations_completed", solver.get("iterations", len(history) if history else None)),
        "iterations_requested": metadata.get("iterations_requested", solver.get("iterations_requested", options.get("iterations"))),
        "history": history,
        "mesh": mesh,
        "active_cells": int(model.active.sum()),
        "mesh_cells": int(model.active.size),
        "minimum_cell": model.widths[model.active].min(axis=0),
        "maximum_cell": model.widths[model.active].max(axis=0),
        "mesh_depth": float(np.ptp(model.bounds[:, 2])),
        "requested_depth": metadata.get("model_depth", options.get("depth")),
        "bounds": metadata.get("bounds", solver.get("model_bounds")),
        "terrain": terrain,
        "terrain_field": metadata.get("terrain_field"),
        "regional_treatment": metadata.get("regional_treatment",
                                           "supplied" if metadata.get("regional_removed") else
                                           "input" if "regional_removed" in metadata else None),
        "regional_channels": metadata.get("regional_channels", []),
        "uncertainties": uncertainties,
    }


def property_color_limits(property_key, *values, limits=None):
    """Resolve a shared range; signed MVI components always center on zero."""
    if limits is None:
        ranges = [(float(finite.min()), float(finite.max())) for array in values
                  if (finite := array[np.isfinite(array)]).size]
        low = min((pair[0] for pair in ranges), default=0.)
        high = max((pair[1] for pair in ranges), default=1.)
    else:
        low, high = map(float, limits)
    if not np.isfinite([low, high]).all() or low > high:
        raise ValueError("Invalid color limits")
    if property_key in ("x", "y", "z"):
        bound = max(abs(low), abs(high)) or 1e-12
        return -bound, bound
    if low == high:
        high += max(abs(low) * 1e-6, 1e-12)
    return low, high


def format_display(value, *, significant=3, trailing=True):
    """Physical display labels only; stored/model values retain their precision."""
    value = float(value)
    if not np.isfinite(value):
        return "—"
    if value == 0:
        return "0"
    if not trailing:
        text = format(value, f".{significant}g")
        return f"{float(text):.0f}" if 1e3 <= abs(float(text)) < 1e6 else text
    decimals = significant - 1 - int(np.floor(np.log10(abs(value))))
    if -3 <= decimals <= 8:
        return format(round(value, decimals), f".{max(0, decimals)}f")
    return format(value, f".{significant-1}e")


def default_color_limits(key, values, *, logarithmic=False):
    """Robust display range only; outliers keep their saturated endpoint color.

    Signed MVI uses P98(abs(value)), independently of the sign population.
    Empty and constant inputs retain a finite, nonzero transfer interval.
    """
    finite = np.asarray(values, float).ravel()
    finite = finite[np.isfinite(finite) & ((finite > 0) if logarithmic else True)]
    if logarithmic and not finite.size:
        raise ValueError("Log scale requires positive amplitudes")
    if not finite.size:
        return property_color_limits(key)
    if key in ("x", "y", "z"):
        bound = float(np.percentile(np.abs(finite), 98)) or 1e-12
        return -bound, bound
    return property_color_limits(key, limits=np.percentile(finite, [2, 98]))


def display_ticks(low, high, count=5, *, match_count=True):
    """Round physical ticks to convenient steps within the requested range."""
    if not np.isfinite([low, high]).all() or high <= low or count < 2:
        raise ValueError("Invalid tick range")
    step = (high-low)/(count-1)
    power = 10.**np.floor(np.log10(step))
    def tick_indices(interval):
        return int(np.ceil(low / interval - 1e-12)), int(np.floor(high / interval + 1e-12))

    def score(interval):
        first, last = tick_indices(interval)
        count_error = abs(last - first + 1 - count) if match_count else 0
        return count_error, abs(np.log(interval / step))

    interval = min((v * power for v in (1., 2., 2.5, 4., 5., 10.)), key=score)
    first, last = tick_indices(interval)
    return [index * float(interval) for index in range(first, last + 1)]


SEQUENTIAL_COLORS = ("#440154", "#3b528b", "#21918c", "#5ec962", "#fde725")
DIVERGING_COLORS = ("#2166ac", "#67a9cf", "#f7f7f7", "#ef8a62", "#b2182b")
ELECTRICAL_COLORS = ("#311047", "#642881", "#a556b2", "#d886d6", "#ffdae9")
DEFAULT_RAMPS = {"density": "diverging", "x": "diverging", "y": "diverging", "z": "diverging",
                 "resistivity": "electrical", "conductivity": "electrical"}
# An optional rainbow, never the initial model presentation.
RAINBOW_COLORS = (
    "#0000ff", "#0055ff", "#007fff", "#00aaff", "#00d4ff", "#00e9ff", "#00ffff",
    "#00ffc8", "#00ff91", "#00ff3f", "#00ff31", "#00ff24", "#00ff00", "#48ff00",
    "#63ff00", "#6dff00", "#8eff00", "#b6ff00", "#c9ff00", "#f4ff00", "#ffec00",
    "#ffd500", "#ffcb00", "#ffbc00", "#ffaf00", "#ffaa00", "#ff9400", "#ff8700",
    "#ff7700", "#ff6a00", "#ff5500", "#ff3500", "#ff1500", "#ff0000", "#ff0037",
    "#ff006d", "#ff00b6", "#ff0bda", "#ff41ec", "#ff79ff", "#ff9fff",
)


@dataclass(frozen=True)
class ColorState:
    """One immutable transfer function for every 2D/3D layer of a property.

    Positions are physical values, colors are hex strings. Explicit stops also
    support external ramp editors without introducing a Qt dependency.
    """

    property: str
    limits: tuple
    ramp: str = "sequential"
    logarithmic: bool = False
    opacity: float = 1.
    stops: tuple = ()
    discrete: bool = False

    def __post_init__(self):
        low, high = property_color_limits(self.property, limits=self.limits)
        if self.property == "density" and self.ramp == "diverging":
            low, high = property_color_limits("x", limits=(low, high))
        object.__setattr__(self, "limits", (low, high))
        if self.ramp not in ("sequential", "diverging", "electrical", "classic", "custom"):
            raise ValueError("Invalid color ramp")
        if not np.isfinite(self.opacity) or not 0 <= self.opacity <= 1:
            raise ValueError("Invalid opacity")
        if self.logarithmic and (low <= 0 or self.property in ("x", "y", "z")):
            raise ValueError("Log scale requires positive amplitudes")
        if self.property in ("x", "y", "z"):
            object.__setattr__(self, "ramp", "diverging")
        if self.stops:
            positions = np.asarray([s[0] for s in self.stops], float)
            if (len(positions) < 2 or not np.isfinite(positions).all() or
                    np.any(np.diff(positions) <= 0) or positions[0] != low or positions[-1] != high):
                raise ValueError("Invalid color stops")

    @classmethod
    def from_values(cls, key, values, *, limits=None, ramp=None, logarithmic=False, opacity=1.):
        """Resolve one property-wide range and its perceptual default transfer."""
        values = np.asarray(values, float)
        finite = values[np.isfinite(values) & ((values > 0) if logarithmic else True)]
        if logarithmic and not finite.size:
            raise ValueError("Log scale requires positive amplitudes")
        resolved = default_color_limits(key, finite, logarithmic=logarithmic) if limits is None else limits
        return cls(key, property_color_limits(key, limits=resolved),
                   ramp or DEFAULT_RAMPS.get(key, "sequential"),
                   logarithmic, opacity)

    def with_limits(self, limits):
        """Rebase the transfer range, retaining palette, classes, log and opacity.

        Custom class edges retain their relative positions in linear or log
        space. This changes presentation only, without touching model values.
        """
        state = replace(self, limits=limits, stops=())
        if not self.stops:
            return state
        low, high = self.limits
        new_low, new_high = state.limits
        positions = self.positions
        if self.logarithmic:
            fractions = (np.log(positions)-np.log(low))/(np.log(high)-np.log(low))
            positions = np.exp(np.log(new_low)+fractions*(np.log(new_high)-np.log(new_low)))
        else:
            fractions = (positions-low)/(high-low)
            positions = new_low+fractions*(new_high-new_low)
        positions[0], positions[-1] = new_low, new_high
        return replace(state, stops=tuple((float(p), c) for p, c in zip(positions, self.colors)))

    @property
    def colors(self):
        """Hex colors for the common palette or externally supplied stops."""
        return tuple(s[1] for s in self.stops) if self.stops else {
            "sequential": SEQUENTIAL_COLORS, "diverging": DIVERGING_COLORS,
            "electrical": ELECTRICAL_COLORS, "classic": RAINBOW_COLORS, "custom": SEQUENTIAL_COLORS}[self.ramp]

    @classmethod
    def from_shader(cls, key, limits, stops, *, discrete=False, logarithmic=False, opacity=1.):
        """Normalize an external ramp, including a discrete infinity sentinel.

        Classification limits define the finite physical range. Discrete stops
        are upper class bounds; the common state stores lower class edges and
        a final finite endpoint. No host objects enter this contract.
        """
        low, high = property_color_limits(key, limits=limits)
        stops = sorted((float(v), c) for v, c in stops if not np.isnan(v))
        if not stops:
            raise ValueError("Invalid color stops")
        if discrete:
            def color_at(value):
                return next((c for v, c in stops if v >= value), stops[-1][1])
            points = [(low, color_at(low))]
            for i, (upper, _) in enumerate(stops[:-1]):
                if low < upper < high:
                    points.append((upper, stops[i+1][1]))
            points.append((high, color_at(high)))
        else:
            finite = {v: c for v, c in stops if np.isfinite(v)}
            if not finite:
                raise ValueError("Invalid color stops")
            positions = np.array(sorted(finite))
            colors = [finite[v] for v in positions]
            channels = np.array([[int(c[i:i+2], 16) for i in (1, 3, 5)] for c in colors])
            def color_at(value):
                return "#"+"".join(f"{round(np.interp(value, positions, channels[:, i])):02x}" for i in range(3))
            points = [(low, color_at(low)), *((v, finite[v]) for v in positions if low < v < high), (high, color_at(high))]
        points = tuple(sorted(dict(points).items()))
        return cls(key, (low, high), "custom", logarithmic, opacity, points, discrete)

    @property
    def positions(self):
        """Palette stops in physical units, including logarithmic spacing."""
        if self.stops:
            return np.array([s[0] for s in self.stops])
        return (np.geomspace if self.logarithmic else np.linspace)(*self.limits, len(self.colors))

    def rgba(self, values):
        """Identical interpolated color and opacity, including log/custom ramps."""
        values = np.asarray(values, float)
        positions = self.positions
        channel = np.array([[int(c[i:i+2], 16) for i in (1, 3, 5)] for c in self.colors])
        if self.logarithmic:
            valid = np.isfinite(values) & (values > 0)
            values = np.log(np.where(valid, values, positions[0]))
            positions = np.log(positions)
        else:
            valid = np.isfinite(values)
        if self.discrete:
            rgb = channel[np.clip(np.searchsorted(positions, values, side="left")-1, 0, len(channel)-1)]
        else:
            rgb = np.stack([np.interp(values, positions, channel[:, i]) for i in range(3)], axis=-1)
        alpha = np.where(valid, round(255*self.opacity), 0)
        return np.concatenate([np.rint(np.nan_to_num(rgb)), alpha[..., None]], axis=-1).astype(np.uint8)


def section_exaggeration(width, height, panel_width, panel_height):
    """Fit model bounds to a panel without white margins, preserving physical XYZ."""
    if not np.isfinite([width, height, panel_width, panel_height]).all() or min(width, height, panel_width, panel_height) <= 0:
        raise ValueError("Invalid section extent")
    return float(width*panel_height/(height*panel_width))


def display_statistics(values, *, percentiles=(2., 98.), bins=48, logarithmic=False):
    """Finite-cell histogram and robust limits, without changing model values.

    Logarithmic display accepts positive finite values only. Histogram edges and
    limits remain in physical units. Counts refer to cells, not cell volumes.
    """
    low, high = map(float, percentiles)
    if not 0 <= low < high <= 100 or not isinstance(bins, (int, np.integer)) or not 1 <= bins <= 4096:
        raise ValueError("Invalid histogram settings")
    finite = np.asarray(values, dtype=float).ravel()
    finite = finite[np.isfinite(finite)]
    if logarithmic:
        finite = finite[finite > 0]
    if not finite.size:
        raise ValueError("No finite values for this display scale")
    limits = np.percentile(finite, [low, high])
    minimum, maximum = property_color_limits("", finite)
    edges = np.geomspace(minimum, maximum, bins+1) if logarithmic else np.linspace(minimum, maximum, bins+1)
    counts, edges = np.histogram(finite, bins=edges)
    return {"counts": counts, "edges": edges, "limits": tuple(map(float, limits)),
            "count": int(finite.size), "minimum": float(finite.min()), "maximum": float(finite.max())}


def default_thresholds(values, key, *, surfaces=True):
    """Readable two-significant-digit display defaults, independent of Qt."""
    finite = np.asarray(values)[np.isfinite(values)]
    if not finite.size:
        return []
    magnitudes = np.percentile(np.abs(finite), [90,97] if surfaces else [90])
    levels = []
    for magnitude in magnitudes:
        rounded = float(f"{magnitude:.2g}")
        for sign in ((-1,1) if key in ("density","x","y","z") and surfaces else (1,)):
            level = sign*rounded
            if finite.min() < level < finite.max() and level not in levels:
                levels.append(level)
    return sorted(levels) if levels else [float(f"{np.median(finite):.2g}")]


def display_thresholds(values, percentile, *, surfaces=False):
    """Physical display thresholds at a cell percentile; surfaces retain both signs."""
    if not np.isfinite(percentile) or not 0 <= percentile <= 100:
        raise ValueError("Invalid threshold percentile")
    finite = np.asarray(values,dtype=float)
    finite = finite[np.isfinite(finite)]
    if not finite.size:
        raise ValueError("No finite values for this display scale")
    value = float(np.percentile(np.abs(finite) if surfaces else finite,percentile))
    return sorted({-value,value}) if surfaces and finite.min() < -value else [value]


def section_coordinates(plane, u, v, coordinate=None, *, polyline=None):
    """Convert section axes (survey horizontal ordinate or line distance, Z) to XYZ."""
    u, v = np.broadcast_arrays(np.asarray(u, float), np.asarray(v, float))
    if not np.isfinite(u).all() or not np.isfinite(v).all():
        raise ValueError("Section coordinates must be finite")
    if plane == "line":
        line = np.asarray(polyline, float)
        if line.ndim != 2 or line.shape[1] != 2 or len(line) < 2 or not np.isfinite(line).all():
            raise ValueError("Invalid section polyline")
        lengths = np.linalg.norm(np.diff(line, axis=0), axis=1)
        if np.any(lengths <= 0):
            raise ValueError("Invalid section polyline")
        distances = np.r_[0., np.cumsum(lengths)]
        if np.any((u < 0) | (u > distances[-1])):
            raise ValueError("Distance outside section")
        segment = np.clip(np.searchsorted(distances, u, side="right")-1, 0, len(lengths)-1)
        xy = line[segment] + ((u-distances[segment])/lengths[segment])[..., None]*np.diff(line, axis=0)[segment]
        return np.concatenate([xy, v[..., None]], axis=-1)
    if plane not in ("xy", "xz", "yz") or coordinate is None or not np.isfinite(coordinate):
        raise ValueError("Invalid section plane or coordinate")
    fixed = np.full(u.shape, coordinate)
    return np.stack({"xy": (u,v,fixed), "xz": (u,fixed,v), "yz": (fixed,u,v)}[plane], axis=-1)


def section_distance(xy, plane, *, polyline=None):
    """Project map points onto section axes; polylines use the nearest segment."""
    xy = np.asarray(xy, float)
    if xy.shape[-1:] != (2,) or not np.isfinite(xy).all():
        raise ValueError("Invalid XY coordinates")
    if plane in ("xz", "yz"):
        return xy[..., 0 if plane == "xz" else 1]
    if plane != "line":
        raise ValueError("Invalid vertical plane")
    line = np.asarray(polyline, float)
    # Validate using the same contract as the forward mapping.
    section_coordinates("line", 0., 0., polyline=line)
    segments = np.diff(line, axis=0)
    lengths = np.linalg.norm(segments, axis=1)
    delta = xy[..., None, :] - line[:-1]
    fraction = np.clip(np.sum(delta*segments, axis=-1)/lengths**2, 0., 1.)
    projected = line[:-1]+fraction[..., None]*segments
    best = np.argmin(np.sum((xy[..., None, :]-projected)**2, axis=-1), axis=-1)
    distance = np.r_[0., np.cumsum(lengths)][:-1]+fraction*lengths
    return np.take_along_axis(distance, np.asarray(best)[..., None], axis=-1)[..., 0]


def section_table(section, coordinate=None, *, polyline=None):
    """Return lossless section rows: u, v, X, Y, Z, cell_id, value (including NoData)."""
    rows, cols = np.indices(section.values.shape)
    t = section.transform
    u, v = t[0]+(cols+.5)*t[1], t[3]+(rows+.5)*t[5]
    xyz = section_coordinates(section.plane, u, v, coordinate, polyline=polyline)
    return np.column_stack([u.ravel(), v.ravel(), xyz.reshape(-1,3),
                            section.cell_indices.ravel(), section.values.ravel()])


def fit_diagnostics(xyz, observed, predicted, sigma=None):
    """Validate recorded fit arrays; residual is observed minus total prediction.

    Unknown uncertainty stays unknown: normalized residuals and WRMS are None.
    Predictions must have the same datum/regional treatment as observed values.
    """
    xyz, observed, predicted = (np.array(v, dtype=float, copy=True) for v in (xyz, observed, predicted))
    if observed.ndim != 1 or not observed.size or predicted.shape != observed.shape or xyz.shape != (observed.size,3):
        raise ValueError("Invalid fit array shapes")
    if not all(np.isfinite(v).all() for v in (xyz,observed,predicted)):
        raise ValueError("Fit arrays must be finite")
    residual = observed-predicted
    normalized = None
    if sigma is not None:
        sigma = np.array(sigma, dtype=float, copy=True)
        if sigma.shape != observed.shape or not np.isfinite(sigma).all() or np.any(sigma <= 0):
            raise ValueError("Uncertainty must be finite and positive")
        normalized = residual/sigma
    limits = property_color_limits("", observed, predicted)
    bound = float(np.max(np.abs(residual))) or 1e-12
    variance = float(np.sum((observed-observed.mean())**2))
    return dict(xyz=xyz, observed=observed, predicted=predicted, residual=residual, sigma=sigma,
                observation_id=np.arange(len(observed)).astype(str),
                normalized=normalized, limits=limits, residual_limits=(-bound, bound),
                rms=float(np.sqrt(np.mean(residual**2))),
                r2=None if variance == 0 else float(1-np.sum(residual**2)/variance),
                normalized_mean=None if normalized is None else float(normalized.mean()),
                normalized_std=None if normalized is None else float(normalized.std()),
                chi2_per_sample=None if normalized is None else float(np.mean(normalized**2)),
                residual_histogram=None if normalized is None else np.histogram(normalized,bins=24),
                wrms=None if normalized is None else float(np.sqrt(np.mean(normalized**2))))


def _recorded_fit(path, xyz, observed, predicted, sigma, crs=""):
    """Apply only explicit, hash-bound frame metadata to a private coordinate copy."""
    import hashlib
    xyz = np.array(xyz, dtype=float, copy=True)
    frame = path.parent / "fit_frame.json"
    if frame.is_file():
        metadata = json.loads(frame.read_text(encoding="utf-8"))
        if (metadata.get("schema_version") != 1 or metadata.get("source_file") != path.name
                or metadata.get("source_sha256") != hashlib.sha256(path.read_bytes()).hexdigest()):
            raise ValueError("Fit coordinate frame does not match its source file")
        translation = np.asarray(metadata.get("translation_m"), dtype=float)
        if metadata.get("units") != "m" or translation.shape != (3,) or not np.isfinite(translation).all():
            raise ValueError("Invalid fit coordinate translation")
        crs = metadata.get("crs")
        if not isinstance(crs, str) or not crs.strip():
            raise ValueError("Fit coordinate frame requires an explicit CRS")
        xyz += translation
    result = fit_diagnostics(xyz, observed, predicted, sigma)
    result.update(crs=crs, frame_declared=bool(crs), source_file=path.name)
    return result


_JOINT_FIT_COLUMNS = {"gravity": "gravity_predicted", "magnetics": "magnetic_predicted"}
_PROJECTED_POSITIVE_UP = "projected metres; positive-up z"


def _legacy_joint_fit_crs(path, result, run):
    """Recognize a Processing fit using its run format, predictions and mesh footprint."""
    survey = path.name.removesuffix("_observed_predicted_residual.csv")
    prediction_key = _JOINT_FIT_COLUMNS.get(survey)
    model = path.parent / "joint_inversion_model.npz"
    crs = run.get("crs", "")
    if (prediction_key is None or not model.is_file() or not isinstance(crs, str) or not crs
            or run.get("schema") != "terraworkbench-inversion-viewer-1"
            or run.get("kind") != "joint" or run.get("coordinates") != _PROJECTED_POSITIVE_UP):
        return ""
    with np.load(model, allow_pickle=False) as archive:
        if not {prediction_key, "cell_centers", "cell_widths"} <= set(archive.files):
            return ""
        prediction = archive[prediction_key]
        # NumPy wrote the CSV values with enough digits to recover their source dtype.
        csv_prediction = result["predicted"]
        if np.issubdtype(prediction.dtype, np.floating):
            csv_prediction = csv_prediction.astype(prediction.dtype)
        if not np.array_equal(prediction, csv_prediction):
            return ""
        centers, widths = archive["cell_centers"], archive["cell_widths"]
        if centers.ndim != 2 or centers.shape[1] != 3 or widths.shape != centers.shape or not len(centers):
            return ""
        centers, widths = centers[:, :2], widths[:, :2]
        lower, upper = (centers - widths/2).min(axis=0), (centers + widths/2).max(axis=0)
    xy = result["xyz"][:, :2]
    return crs if np.all((xy >= lower) & (xy <= upper)) else ""


def load_fit_diagnostics(folder, *, model_crs="", survey=None):
    """Read saved fit.npz, self-contained model NPZ or CSV; never run a solver.

    Prefer predicted_total; predicted_residual requires the recorded regional.
    Missing fit data returns None, while malformed recorded arrays raise errors.
    Select "gravity" or "magnetics" to read only that joint Processing fit.
    """
    import csv
    folder = Path(folder)
    if survey is not None and survey not in _JOINT_FIT_COLUMNS:
        raise ValueError("Joint fit survey must be gravity or magnetics")
    manifest = next((folder / name for name in ("viewer_manifest.json", "run.json")
                     if (folder / name).is_file()), None)
    run = json.loads(manifest.read_text(encoding="utf-8-sig")) if manifest is not None else {}
    model_crs = model_crs or run.get("crs", "")
    npz_names = () if survey is not None else ("fit.npz", "inversion_model.npz", "joint_inversion_model.npz", "model.npz")
    for name in npz_names:
        path = folder / name
        if not path.is_file():
            continue
        with np.load(path, allow_pickle=False) as archive:
            if not {"xyz", "observed"} <= set(archive.files):
                continue
            predicted = next((archive[key] for key in ("predicted_total", "predicted") if key in archive), None)
            if predicted is None and {"predicted_residual", "regional"} <= set(archive.files):
                predicted = archive["predicted_residual"]+archive["regional"]
            if predicted is not None:
                sigma = next((archive[key] for key in ("standard_deviation", "sigma") if key in archive), None)
                legacy_csv = folder / "observed_predicted_residual.csv"
                if sigma is None and path.name == "inversion_model.npz" and legacy_csv.is_file():
                    with legacy_csv.open(encoding="utf-8-sig", newline="") as stream:
                        reader = csv.DictReader(stream)
                        columns = ("x", "y", "z", "observed", "predicted", "standard_deviation")
                        if set(columns) <= set(reader.fieldnames or ()):
                            try:
                                fit_rows = np.array([[row[key] for key in columns] for row in reader], dtype=float)
                            except (TypeError, ValueError):
                                fit_rows = np.empty((0, len(columns)))
                            samples = np.column_stack((archive["xyz"], archive["observed"], predicted))
                            if fit_rows.ndim == 2 and np.array_equal(fit_rows[:, :-1], samples):
                                sigma = fit_rows[:, -1]
                # Standalone historical fits can use local coordinates even when the
                # model is georeferenced. Never infer a translation from magnitudes.
                crs = model_crs if {"cell_centers", "cell_widths", "active"} <= set(archive.files) else ""
                if "crs" in archive:
                    crs = str(archive["crs"].item())
                result = _recorded_fit(path, archive["xyz"], archive["observed"], predicted, sigma, crs)
                result["crs_declared"] = result["frame_declared"]
                for key in ("observation_id", "line"):
                    if key in archive:
                        result[key] = np.array(archive[key], copy=True).astype(str)
                return result
    csv_paths = (sorted(folder.glob("*.csv")) if survey is None else
                 [folder / f"{survey}_observed_predicted_residual.csv"])
    for path in csv_paths:
        if not path.is_file():
            continue
        with path.open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream)
            fields = set(reader.fieldnames or ())
            prediction = "predicted_total" if "predicted_total" in fields else "predicted"
            if not {"x", "y", "z", "observed", prediction} <= fields:
                continue
            records = list(reader)
        declared_crs = {r["crs"] for r in records} if "crs" in fields else set()
        if len(declared_crs) > 1:
            raise ValueError("Recorded fit CSV has mixed CRS")
        csv_crs = next(iter(declared_crs), "") or ""
        columns = path.with_suffix(".columns.json")
        if columns.is_file():
            metadata = json.loads(columns.read_text(encoding="utf-8-sig"))
            sidecar_crs = metadata.get("crs", "")
            if not isinstance(sidecar_crs, str):
                raise ValueError("Invalid fit CRS in column metadata")
            if csv_crs and sidecar_crs and csv_crs != sidecar_crs:
                require_metric_crs(csv_crs, sidecar_crs)
            csv_crs = csv_crs or sidecar_crs
        sigma_key = next((key for key in ("standard_deviation", "sigma") if key in fields), None)
        result = _recorded_fit(path, [[r[k] for k in ("x","y","z")] for r in records],
                               [r["observed"] for r in records], [r[prediction] for r in records],
                               [r[sigma_key] for r in records] if sigma_key else None,
                               csv_crs)
        for key in ("observation_id", "line"):
            if key in fields:
                result[key] = np.asarray([r[key] for r in records])
        result["crs_declared"] = result["frame_declared"]
        if not result["crs_declared"]:
            inferred = _legacy_joint_fit_crs(path, result, run)
            result.update(crs=inferred or model_crs, crs_inferred=bool(inferred))
        return result
    return None


def require_metric_crs(left, right):
    """Require explicit equivalent projected metre CRSs, including their datum.

    No coordinate transformation is implicit. Install the coordinates extra to
    validate CRS definitions; vertical reference metadata is checked separately.
    """
    from pyproj import CRS
    if not left or not right:
        raise ValueError("Explicit model and observation CRS required")
    a, b = CRS.from_user_input(left), CRS.from_user_input(right)
    if (not a.equals(b) or not a.is_projected
            or any(abs(axis.unit_conversion_factor - 1) > 1e-12 for axis in a.axis_info[:2])):
        raise ValueError("Matching projected metre CRS and datum required")


def transect_fit(model, fit, polyline, tolerance, *, line=None):
    """Project original rows to the closest finite segment, never interpolate data.

    End caps are bounded by tolerance too. At a bend/self crossing the first
    closest segment wins deterministically. IDs are source IDs or zero-based
    source-row strings; sorting/filtering never changes them.
    """
    if fit is None:
        raise ValueError("Data fit unavailable")
    if fit.get("crs_declared") is False and not fit.get("crs_inferred"):
        source = fit.get("source_file", "Fit CSV")
        raise ValueError(f"{source}: Recorded fit coordinate CRS/frame required for transect. "
                         "Specify the survey CRS in the CSV crs column or its .columns.json metadata.")
    require_metric_crs(model.crs, fit.get("crs", ""))
    vertices = np.asarray(polyline, dtype=float)
    if (vertices.ndim != 2 or vertices.shape[1] != 2 or len(vertices) < 2
            or not np.isfinite(vertices).all()):
        raise ValueError("Polyline requires finite XY vertices")
    delta = np.diff(vertices, axis=0)
    lengths = np.linalg.norm(delta, axis=1)
    if np.any(lengths <= 0) or not np.isfinite(tolerance) or tolerance < 0:
        raise ValueError("Positive segment lengths and nonnegative tolerance required")
    xyz = np.asarray(fit["xyz"])
    n = len(xyz)
    ids = np.asarray(fit.get("observation_id", np.arange(n))).astype(str)
    if ids.shape != (n,) or len(np.unique(ids)) != n:
        raise ValueError("Observation IDs must be unique and match source rows")
    offset = np.r_[0., np.cumsum(lengths)]
    cross = np.full(n, np.inf)
    distance = np.zeros(n)
    projected = np.zeros((n, 2))
    for start, vector, length, origin in zip(vertices[:-1], delta, lengths, offset):
        fraction = np.clip((xyz[:, :2] - start) @ vector / length**2, 0, 1)
        xy = start + fraction[:, None] * vector
        error = np.linalg.norm(xyz[:, :2] - xy, axis=1)
        better = error < cross
        cross[better] = error[better]
        distance[better] = origin + fraction[better] * length
        projected[better] = xy[better]
    selected = cross <= tolerance
    if line is not None:
        lines = np.asarray(fit.get("line", []))
        if lines.shape != (n,):
            raise ValueError("Recorded line IDs unavailable or invalid")
        selected &= lines.astype(str) == str(line)
    rows = np.flatnonzero(selected)
    rows = rows[np.argsort(distance[rows], kind="stable")]
    result = dict(row=rows, observation_id=ids[rows], distance=distance[rows],
                  cross_track=cross[rows], projected_xy=projected[rows],
                  tolerance=float(tolerance), length=float(offset[-1]))
    for key in ("xyz", "observed", "predicted", "residual", "sigma", "normalized"):
        value = fit.get(key)
        result[key] = None if value is None else np.asarray(value)[rows]
    return result


def compare_transect(a, b, property, polyline, *, resolution=None, max_pixels=2_000_000):
    """A/B/B-A on A's distance/elevation grid using containing cells in both.

    Display values are restricted to the finite common footprint. Resolution is
    explicit sample spacing, never an improvement of either native mesh.
    """
    require_metric_crs(a.crs, b.crs)
    if (property not in a.properties or property not in b.properties
            or not a.units.get(property) or a.units[property] != b.units.get(property)):
        raise ValueError("Comparison requires matching property and units")
    for key in ("vertical_datum", "vertical_reference"):
        if a.metadata.get(key) != b.metadata.get(key):
            raise ValueError("Comparison requires matching vertical datum/reference")
    if resolution is None:
        resolution = [max(m.widths[:, :2].min() for m in (a, b)),
                      max(m.widths[:, 2].min() for m in (a, b))]
    section = a.section(property, "line", polyline=polyline, resolution=resolution,
                        max_pixels=max_pixels)
    table = section_table(section, polyline=polyline)
    # section_table stores [distance, elevation, x, y, z, cell_id, value].
    points = table[:, 2:5]
    av = section.values.copy()
    bv = b.sample(points, property).reshape(av.shape)
    common = np.isfinite(av) & np.isfinite(bv)
    av[~common] = bv[~common] = np.nan
    if not common.any():
        raise ValueError("No common active finite footprint")
    return dict(a=replace(section, values=av), b=replace(section, values=bv),
                difference=replace(section, values=bv-av), common=common,
                resolution=(section.transform[1], -section.transform[5]),
                vertical_reference_declared=bool(a.metadata.get("vertical_datum")
                                                 or a.metadata.get("vertical_reference")))


def recorded_support(model, folder):
    """Read optional hash-bound fixed-linear matrix-free evidence, never solve.

    Producers must serialize the existing matrix_free_resolution result and
    bind it to the exact model NPZ. Unsupported/incomplete scope is unavailable.
    This quantity is model resolution support, not DOI or uncertainty.
    """
    import hashlib
    folder = Path(folder)
    path = folder / "transect_support.json"
    if not path.is_file():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    source = folder / data.get("model_file", "")
    if (source.parent != folder or not source.is_file()
            or data.get("model_sha256") != hashlib.sha256(source.read_bytes()).hexdigest()
            or data.get("schema_version") != 1
            or data.get("producer") != "matrix_free_resolution.stochastic_linear_resolution"
            or data.get("parameterization") not in ("density", "susceptibility")
            or data.get("parameterization") not in model.properties
            or data.get("fixed_unconstrained_linear") is not True
            or data.get("irls") is not False
            or any(key in model.properties for key in ("x", "y", "z"))):
        raise ValueError("Unsupported or unbound support evidence")
    history = data.get("cg_history", [])
    if not history or not all(np.isfinite(h.get("relative_residual", np.inf))
                              and h.get("relative_residual", np.inf) <= data.get("cg_rtol", 0)
                              for h in history):
        raise ValueError("Support lacks verified linear solves")
    values = np.asarray(data.get("resolution_diagonal_estimate"), dtype=float)
    error = np.asarray(data.get("probing_standard_error_resolution"), dtype=float)
    count = int(model.active.sum())
    if (values.shape != (count,) or error.shape != (count,)
            or not np.isfinite(values).all() or not np.isfinite(error).all() or np.any(error < 0)):
        raise ValueError("Support must match active scalar cells with probing error")
    full = np.full(len(model.active), np.nan)
    full[model.active] = values
    return dict(values=full, probing_error=error, evidence=data)


def save_transect_support(model_path, parameterization, result, *, cg_rtol,
                          fixed_unconstrained_linear):
    """Bind an existing matrix-free result to a scalar NPZ without overwriting.

    The caller must attest the fixed unconstrained linear regime and supply the
    unmodified stochastic_linear_resolution result. This helper never estimates
    support from a fitted model alone and never changes the inversion solver.
    """
    import hashlib
    path = Path(model_path)
    model = load_inversion_result(path)
    if (fixed_unconstrained_linear is not True or not np.isfinite(cg_rtol) or not 0 < cg_rtol < 1
            or parameterization not in ("density", "susceptibility")
            or parameterization not in model.properties
            or any(key in model.properties for key in ("x", "y", "z"))):
        raise ValueError("Fixed unconstrained scalar linear result required")
    values = np.asarray(result["resolution_diagonal_estimate"], dtype=float)
    error = np.asarray(result["probing_standard_error_resolution"], dtype=float)
    history = result.get("cg_history", [])
    if (values.shape != (int(model.active.sum()),) or error.shape != values.shape
            or not np.isfinite(values).all() or not np.isfinite(error).all() or np.any(error < 0)
            or not history or not all(np.isfinite(h.get("relative_residual", np.inf))
                                      and h.get("relative_residual", np.inf) <= cg_rtol for h in history)
            or not np.isfinite(result.get("operator_applications", np.nan))):
        raise ValueError("Incomplete matrix-free resolution result")
    data = dict(schema_version=1, model_file=path.name,
                model_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                producer="matrix_free_resolution.stochastic_linear_resolution",
                parameterization=parameterization, fixed_unconstrained_linear=True, irls=False,
                cg_rtol=float(cg_rtol),
                cg_history=result["cg_history"],
                method=result["method"], probe_count=int(result["probe_count"]),
                seed=int(result["seed"]), operator_applications=int(result["operator_applications"]),
                resolution_diagonal_estimate=values.tolist(),
                probing_standard_error_resolution=error.tolist())
    destination = path.parent / "transect_support.json"
    with destination.open("x", encoding="utf-8") as stream:
        json.dump(data, stream, allow_nan=False, indent=2)
        stream.write("\n")
    recorded_support(model, path.parent)
    return destination


def section_quads(model, property, axis, coordinate):
    """Bounded moving-plane tiles in canonical XYZ, preserving containing-cell values."""
    if axis not in (0,1,2):
        raise ValueError("Invalid section axis")
    plane = ("yz","xz","xy")[axis]
    spacing = max(float(model.widths.min()), float(np.ptp(model.bounds,axis=0).max())/80)
    section = model.section(property,plane,coordinate,resolution=spacing,max_pixels=20000)
    rows,cols = np.where(np.isfinite(section.values))
    t = section.transform
    u,v = t[0]+cols*t[1],t[3]+rows*t[5]
    corners = [section_coordinates(plane,u+du,v+dv,coordinate) for du,dv in
               ((0,0),(t[1],0),(t[1],t[5]),(0,t[5]))]
    return np.stack(corners,axis=1), section.values[rows,cols], section.cell_indices[rows,cols]
