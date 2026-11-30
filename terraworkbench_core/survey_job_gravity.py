"""Row-aligned gravity steps for the connected survey recipe."""

from pathlib import Path

import numpy as np

GRAVITY_STEPS = {
    "gravity_record": (("value",), ("value", "drift", "tide", "eotvos")),
    "gravity_normal": (("x", "y"), ("value",)),
    "gravity_free_air": (("value", "normal", "height"), ("value", "free_air")),
    "gravity_bouguer": (("value", "terrain_height"), ("value", "slab")),
    "gravity_density": (("value", "terrain_height"), ("residual",)),
    "gravity_complete": (
        ("value", "terrain_height", "x", "y", "height"),
        ("value", "slab", "terrain", "curvature"),
    ),
}
GRAVITY_FILTERS = {
    "grav_regional": 0, "grav_residual": 0, "grav_upward_continuation": 0,
    "grav_dx": 1, "grav_dy": 1, "grav_dz": 1, "grav_dz2": 2,
    "grav_thdr": 1, "grav_tga": 1, "grav_tilt": None,
}
GRAVITY_MAIN = {op: "value" for op in GRAVITY_STEPS if op not in (
    "gravity_normal", "gravity_density",
)}


def check_gravity_units(units):
    """Reject conflicting declared units. Blank legacy metadata remain reviewable."""
    expected = {
        "value": ("mgal",), "normal": ("mgal",), "tide": ("mgal",),
        "height": ("m",), "terrain_height": ("m",), "time": ("s",),
    }
    for role, choices in expected.items():
        unit = units.get(role, "").strip().casefold()
        if unit and unit not in choices:
            raise ValueError(f"Gravity input {role} requires {choices[0]}; channel declares {unit}.")


def dem_source(parameters, *, pin=False):
    """Pin a local DEM at review time and verify it on replay."""
    from .gdb_archive import file_sha256

    if not parameters.get("dem"):
        raise ValueError("Select a local DEM raster.")
    path = Path(parameters["dem"]).resolve()
    if not path.is_file():
        raise ValueError("Select a local DEM raster.")
    digest = file_sha256(path)
    if pin and not parameters.get("dem_sha256"):
        parameters.update(dem=str(path), dem_sha256=digest)
    elif digest != parameters.get("dem_sha256"):
        raise ValueError("The reviewed DEM changed; review the step again.")
    return path


def _geodetic(a, parameters, *, metric=False):
    from pyproj import CRS, Transformer

    crs = CRS.from_user_input(parameters.get("crs"))
    if metric and (not crs.is_projected or any(
        axis.unit_conversion_factor != 1 for axis in crs.axis_info[:2]
    )):
        raise ValueError("Use a projected survey CRS in metres.")
    lon, lat = Transformer.from_crs(crs, "EPSG:4326", always_xy=True).transform(
        a["x"], a["y"]
    )
    return crs, np.where(np.isfinite(lon), lon, np.nan), np.where(np.isfinite(lat), lat, np.nan)


def _record(a, p, canceled):
    from pyproj import Proj
    from .survey_corrections import (
        gravity_line_terms, gravity_record_correction, interpolate_base_variation,
        linear_drift, survey_drift_reference,
    )

    raw = a["value"]
    tide = a.get("tide", np.zeros_like(raw))
    sign = p.get("eotvos_sign", 0)
    if sign not in (-1, 0, 1):
        raise ValueError("Choose an explicit Eotvos sign.")
    mode = p.get("drift_mode", "none")
    drift, motion = np.zeros_like(raw), np.zeros_like(raw)
    stationary = np.zeros(raw.shape, dtype=bool)
    details = {"drift_mode": mode, "eotvos_sign": sign, "tide": "subtract supplied mGal"}
    if mode != "none" or sign:
        if "time" not in a or not np.isfinite(a["time"]).any():
            raise ValueError("Select acquisition time in seconds for drift or Eotvos.")
        time = a["time"]
        reference = survey_drift_reference(time[np.isfinite(time)])
        details["reference_seconds"] = reference
    if mode == "rate":
        rate = float(p.get("drift_rate", 0))
        if not np.isfinite(rate):
            raise ValueError("Enter a finite drift rate in mGal/h.")
        drift = linear_drift(time, rate, reference)
        details["rate_mgal_per_hour"] = rate
    elif mode == "repeat":
        mask = a.get("base_repeat")
        if mask is None or not np.isin(mask[np.isfinite(mask)], [0, 1]).all():
            raise ValueError("Select a 0/1 repeat mask for one stationary gravity base.")
        stationary = mask == 1
        base = stationary & np.isfinite(time) & np.isfinite(raw) & np.isfinite(tide)
        if np.unique(time[base]).size < 2:
            raise ValueError("Two distinct times at the same stationary base are required.")
        anchor = float(p.get("base_gravity", 0))
        readings = raw[base] - tide[base]
        if not np.isfinite(anchor) or anchor < 0:
            raise ValueError("Enter a finite positive base gravity in mGal, or zero to preserve the datum.")
        first = time[base].min()
        datum = anchor or float(np.mean(readings[time[base] == first]))
        drift = interpolate_base_variation(time, time[base], readings, reference=datum)
        details.update(base_repeats=int(base.sum()), base_reference_mgal=datum,
                       absolute_base_supplied=bool(anchor), coverage="between base repeats only")
    elif mode != "none":
        raise ValueError("Unknown instrument drift model.")
    if sign:
        if not {"x", "y", "line", "time"} <= a.keys():
            raise ValueError("Select projected coordinates and ordered lines for Eotvos.")
        crs, lon, lat = _geodetic(a, p, metric=True)
        # PROJ reports the geodetic azimuth of grid north. The velocity
        # helper takes the inverse rotation angle.
        convergence = -Proj(crs).get_factors(lon, lat).meridian_convergence
        motion[:] = np.nan
        line = np.asarray(a["line"], object)
        valid = np.isfinite(time) & np.isfinite(convergence) & ~stationary
        motion[stationary] = 0
        valid &= np.array([v is not None and str(v) not in ("", "nan") for v in line])
        # Break at invalid rows, line boundaries and non-increasing time.
        boundaries = np.r_[0, np.flatnonzero(
            (line[1:] != line[:-1]) | ~valid[1:] | ~valid[:-1] | (np.diff(time) <= 0)
        ) + 1, len(time)]
        for start, stop in zip(boundaries[:-1], boundaries[1:]):
            if canceled and canceled():
                raise InterruptedError("Gravity correction canceled")
            if stop - start >= 2 and valid[start]:
                rows = slice(start, stop)
                motion[rows], _ = gravity_line_terms(
                    time[rows], a["x"][rows], a["y"][rows], lat[rows],
                    0, reference, convergence[rows],
                )
        details["velocity_frame"] = "true east/north directions from convergence; speeds from projected metres"
    _, _, _, corrected, _ = gravity_record_correction(raw, drift, tide, motion, sign)
    return dict(value=corrected, drift=drift, tide=tide, eotvos=motion), details


def execute_gravity(operation, a, p, canceled):
    """Apply a reviewed gravity step and describe its row-aligned mGal outputs."""
    from .gravity_corrections import (
        bouguer_plate_correction, complete_bouguer_anomaly_from_free_air,
        curvature_correction, free_air_anomaly, free_air_correction, normal_gravity_grs80,
    )

    a = {k: np.asarray(v, dtype=float) if k != "line" else v for k, v in a.items()}
    if any(np.isinf(v).any() for k, v in a.items() if k != "line"):
        raise ValueError("Gravity channels can contain blanks but must not contain infinities.")
    details = {}
    if operation == "gravity_record":
        out, details = _record(a, p, canceled)
    elif operation == "gravity_normal":
        _, _, latitude = _geodetic(a, p)
        out = {"value": normal_gravity_grs80(latitude)}
        details["normal_gravity_model"] = "GRS80 Somigliana at zero ellipsoidal height"
    elif operation == "gravity_free_air":
        observed = a["value"][np.isfinite(a["value"])]
        if np.any((observed < 900000) | (observed > 1100000)):
            raise ValueError("Free-air reduction requires absolute terrestrial gravity in mGal. Check the base datum.")
        gradient = float(p.get("vertical_gradient", 0.3086))
        if not np.isfinite(gradient) or gradient <= 0:
            raise ValueError("The free-air gradient must be positive in mGal/m.")
        out = {
            "value": free_air_anomaly(a["value"], a["normal"], a["height"], gradient),
            "free_air": free_air_correction(a["height"], gradient),
        }
        details.update(height_reference=_height_reference(p), gradient_mgal_per_m=gradient)
    else:
        height = a["terrain_height"]
        if operation == "gravity_density":
            from .gravity_network import fit_bouguer_density

            if np.any(height < 0):
                raise ValueError("The land density fit requires nonnegative terrain heights.")
            valid = np.isfinite(height) & np.isfinite(a["value"])
            std = float(p.get("gravity_std", 1))
            effect = bouguer_plate_correction(height[valid], 1, 0)
            fit = fit_bouguer_density(a["value"][valid], effect, gravity_std_mgal=np.full(valid.sum(), std))
            residual = np.full_like(height, np.nan)
            residual[valid] = fit.pop("residual_mgal")
            fit["nuisance_coefficients"] = fit["nuisance_coefficients"].tolist()
            out = {"residual": residual}
            details = dict(fit, method="Parasnis slab regression with intercept", samples=int(valid.sum()))
        else:
            density, water = float(p.get("density", 2670)), float(p.get("water_density", 1040))
            if not np.isfinite([density, water]).all() or not density > water >= 0:
                raise ValueError("Require crust > water >= 0 kg/m3.")
            slab = bouguer_plate_correction(height, density, water)
            out = {"value": a["value"] - slab, "slab": slab}
            details.update(density_kg_m3=density, water_density_kg_m3=water,
                           height_reference=_height_reference(p))
            if operation == "gravity_complete":
                terrain, result = _station_terrain(a, p, density, water, canceled)
                curvature = curvature_correction(height, density)
                out.update(
                    value=complete_bouguer_anomaly_from_free_air(
                        a["value"], slab, terrain, curvature
                    ),
                    terrain=terrain, curvature=curvature,
                )
                details["terrain_model"] = result
    primary = out.get("value", out.get("residual"))
    from .gdb_archive import file_sha256

    modules = {
        "gravity_record": ("survey_corrections",),
        "gravity_density": ("gravity_network", "gravity_corrections"),
        "gravity_complete": ("gravity_corrections", "terrain_gravity"),
    }
    details["core_sha256"] = {
        name: file_sha256(Path(__file__).with_name(name + ".py"))
        for name in ("survey_job_gravity", *modules.get(operation, ("gravity_corrections",)))
    }
    details["finite_rows"] = int(np.isfinite(primary).sum())
    details["missing_rows"] = int(primary.size - details["finite_rows"])
    if not details["finite_rows"]:
        raise ValueError("This gravity step produced no finite rows; check input coverage and units.")
    return out, dict.fromkeys(out, "mGal"), details


def _height_reference(parameters):
    datum = parameters.get("height_reference", "MSL")
    if datum not in ("MSL", "ellipsoid"):
        raise ValueError("Declare MSL or ellipsoid height reference explicitly.")
    return datum


def _station_terrain(a, p, density, water, canceled):
    from pyproj import CRS
    from .survey_job_products import _read_support_raster, _sample
    from .terrain_gravity import terrain_correction_at_stations

    if np.any(a["terrain_height"] < 0):
        raise ValueError("Complete land Bouguer requires nonnegative terrain heights.")
    path = dem_source(p)
    crs = CRS.from_user_input(p["crs"])
    if not crs.is_projected or any(axis.unit_conversion_factor != 1 for axis in crs.axis_info[:2]):
        raise ValueError("Use a projected survey CRS in metres.")
    x, y, dem, raster_crs, valid = _read_support_raster(path, a, max_cells=10_000)
    dem_source(p)
    if not crs.equals(CRS.from_user_input(raster_crs)):
        raise ValueError("DEM and survey CRS must match; reproject the DEM first.")
    surface = _sample(x, y, dem, a["x"], a["y"])
    valid &= np.isfinite(surface) & np.isfinite(a["height"]) & np.isfinite(a["terrain_height"])
    if not valid.any():
        raise ValueError("No gravity stations fall inside the DEM with valid heights.")
    tolerance = float(p.get("dem_height_tolerance", 10))
    if not np.isfinite(tolerance) or tolerance < 0:
        raise ValueError("DEM height tolerance must be nonnegative in metres.")
    if np.any(np.abs(surface[valid] - a["terrain_height"][valid]) > tolerance):
        raise ValueError("Station ground heights disagree with the DEM; check the vertical datum.")
    clearance = float(p.get("minimum_clearance", 0.1))
    if not np.isfinite(clearance) or clearance <= 0:
        raise ValueError("Minimum terrain clearance must be positive in metres.")
    if np.any(a["height"][valid] < np.maximum(surface[valid], a["terrain_height"][valid]) - tolerance):
        raise ValueError("Observation heights fall below the DEM; check the vertical datum.")
    upward = np.maximum(a["height"][valid], np.maximum(surface[valid], a["terrain_height"][valid]) + clearance)
    result = terrain_correction_at_stations(
        x, y, dem, density_crust=density, density_water=water, clearance_m=clearance,
        stations=(a["x"][valid], a["y"][valid], upward, a["terrain_height"][valid]),
        canceled=canceled,
    )
    terrain = np.full_like(a["height"], np.nan)
    terrain[valid] = result["terrain_mgal"]
    return terrain, {**result["recipe"], "engine": result["engine"],
                     "engine_version": result["engine_version"], "dem_sha256": p["dem_sha256"],
                     "lifted_observations": int(np.count_nonzero(upward > a["height"][valid]))}
