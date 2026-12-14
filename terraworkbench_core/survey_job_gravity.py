"""Row-aligned gravity steps for the connected survey recipe."""

from pathlib import Path
import json
import re

import numpy as np

from .gravity_corrections import (
    CoastalBouguerError,
    INVALID_BATHYMETRIC_COVERAGE, INVALID_BATHYMETRIC_SIGN, INVALID_COASTAL_CELL,
    INVALID_MARINE_HEIGHT, MARINE_DATUM_REQUIRED, MARINE_WATER_DENSITY, MISMATCHED_BATHYMETRY, MISSING_MARINE_GROUND,
)
from .gravity_tide import DEFAULT_TIDE_FACTOR, longman_earth_tide

NETWORK_OUTPUTS = ("residual", "residual_sigma", "station_std", "outlier", "leverage", "station_readings")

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


BOUGUER_STEPS = ("gravity_bouguer", "gravity_complete")


def _gravity_height_reference(channel):
    """Infer a height reference from an unambiguous channel name for UI review."""
    tokens = set(re.findall(r"[a-z0-9]+", channel.casefold()))
    if tokens.intersection(("gps", "ell", "ellip", "ellipsoid", "ellipsoidal", "wgs84")) or any(
        key.startswith("gpsz") for key in tokens
    ):
        return "ellipsoid"
    if tokens.intersection(("msl", "mslz", "orthometric", "navd88")):
        return "MSL"
    return None


def _gravity_channel_defaults(rows, operation, defaults):
    """Suggest gravity channels without treating derived corrections as observations."""
    def select(aliases, unit="", *, numeric=True):
        candidates = {}
        for row in rows:
            declared = row.get("unit", "").strip().casefold()
            if (unit and declared and declared != unit) or (numeric and row.get("data_type") in ("text", "string")):
                continue
            for label in (row["name"], row.get("display_name") or row["name"]):
                key = re.sub(r"[^a-z0-9]+", "_", label.casefold()).strip("_")
                candidates.setdefault(key, row["name"])
        return next((candidates[key] for key in aliases if key in candidates), None)

    absolute = ("observed_gravity", "gravity_observed", "absolute_gravity", "g_obs",
                "observed_gravity_mgal", "gravity_field", "gravity_mgal", "gravity", "grav", "published_gravity_mgal")
    reading = ("meter_at_mark_mgal", "reading_mgal", "reading", "meter_reading", "grav_reading", "raw_gravity")
    faa = ("free_air_anomaly", "free_air_anomaly_mgal", "faa", "faa_mgal", "published_faa_mgal", "grvfral100",
           "grvfra100", "grvfra", "grvfa")
    cba = ("complete_bouguer_anomaly", "complete_bouguer", "cba", "cba_mgal", "published_cba_mgal",
           "grvbgl100", "grvbg")
    orthometric = ("mslz", "ground_m", "height_sea_level_m", "height_msl", "orthometric_height",
                   "height_orthometric", "elevation_msl", "navd88")
    ellipsoid = ("gpsz", "gpsznad83", "ellipsoid_m", "height_ellipsoidal", "ellipsoidal_height",
                 "height_geometric_m", "gps_height", "h_ell")
    observation = ("observation_height", "sensor_height", "height", "elevation")
    ground = ("terrain_height", "ground_height", "ground_m", "land_height")

    if operation in GRAVITY_STEPS:
        value = {
            "gravity_record": reading + absolute,
            "gravity_free_air": absolute,
            "gravity_bouguer": faa, "gravity_complete": faa, "gravity_density": faa,
        }.get(operation, ())
        current = defaults.get("value")
        published = any(row["name"] == current and json.loads(row.get("provenance") or "{}")
                        .get("step", {}).get("operation") in GRAVITY_STEPS for row in rows)
        if not str(current or "").startswith("@") and not published:
            defaults["value"] = select(value, "mgal") or defaults.get("value")
        defaults.update({
            "height": select(("observation_height", "sensor_height") + orthometric + observation, "m")
            or (defaults.get("height") if _gravity_height_reference(defaults.get("height") or "") != "ellipsoid" else None),
            "terrain_height": select(ground + orthometric + ("elevation", "height"), "m"),
            "flight_height": select(ellipsoid + orthometric + ("flight_height",), "m"),
            "geoid_height": select(("geoid_height", "geoid_undulation", "geoid_m"), "m"),
            "water_depth": select(("water_depth", "water_depth_m", "bathymetric_depth", "bathymetry"), "m"),
            "tide": select(("tide_mgal", "gravity_tide", "tide", "tide_correction", "earth_tide_mgal",
                            "published_tide_down_mgal"), "mgal"),
            "station": select(("station_id", "station", "station_number", "station_no"), numeric=False),
            "circuit": select(("circuit_id", "circuit", "drift_circuit", "segment_id"), numeric=False),
            "base_repeat": select(("base_repeat", "base_mask", "gravity_base_mask", "is_base")),
            "reading_std": select(("reading_std_mgal", "weight_error_mgal", "reading_std", "reading_error_mgal"), "mgal"),
        })
        if operation == "gravity_record" and not str(defaults.get("time") or "").startswith("@"):
            clock = select(("time_s", "time_seconds", "time_gps_seconds", "second", "seconds", "time"), "s")
            defaults["time"] = clock or defaults.get("time")
    elif operation in ("grid", "level"):
        current = defaults.get("value")
        if not current or current == select(absolute, "mgal"):
            defaults["value"] = select(cba + faa + absolute, "mgal")
        selected = defaults.get("value")
        if selected and (selected == select(cba + faa + absolute, "mgal") or any(
            row["name"] == selected and row.get("unit", "").casefold() == "mgal" for row in rows
        )):
            defaults["control"] = select(("control_mask", "tie_mask", "is_control", "is_tie"))
    return defaults


def gravity_bouguer_roles(operation, parameters):
    """Return required and optional roles for the selected reduction setting."""
    roles = set(GRAVITY_STEPS[operation][0])
    mode = parameters.get("bouguer_mode", "land")
    if mode == "coastal":
        return (roles - {"terrain_height"}) | {"water_depth"}, {"terrain_height"}
    if mode != "land":
        raise ValueError("Choose land or coastal Bouguer.")
    return roles, set()


def check_gravity_units(units):
    """Reject conflicting declared units. Blank legacy metadata remain reviewable."""
    expected = {
        "value": ("mgal",), "normal": ("mgal",), "tide": ("mgal",),
        "height": ("m",), "terrain_height": ("m",), "water_depth": ("m",), "time": ("s",), "reading_std": ("mgal",),
        "flight_height": ("m",), "geoid_height": ("m",),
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


def gravity_record_roles(parameters):
    """Describe the required and optional inputs for the selected correction modes."""
    drift, tide = parameters.get("drift_mode", "none"), parameters.get("tide_mode", "field")
    motion = parameters.get("eotvos_sign", 0)
    required = {"value"}
    optional = {"tide"} if tide == "field" else set()
    if drift != "none" or motion or tide == "longman":
        required.add("time")
    if drift == "repeat":
        required.add("base_repeat")
    if drift == "network":
        required.update(("station", "circuit"))
        optional.add("reading_std")
        if motion:
            raise ValueError("Gravity network adjustment requires stationary readings with Eotvos off.")
    if motion:
        required.update(("x", "y", "line"))
        model = parameters.get("eotvos_model", "spherical")
        if model not in ("spherical", "harlan_airborne"):
            raise ValueError("Choose a spherical or Harlan airborne Eotvos model.")
        if model == "harlan_airborne":
            required.add("flight_height")
            datum = parameters.get("flight_height_reference", "ellipsoid")
            if datum not in ("ellipsoid", "MSL"):
                raise ValueError("Declare MSL or ellipsoid flight height.")
            if datum == "MSL":
                optional.add("geoid_height")
    if tide == "longman":
        required.update(("x", "y", "height"))
    return required, optional


def _network_ids(values):
    def identifier(value):
        if value is None or (isinstance(value, (float, np.floating)) and not np.isfinite(value)):
            return ""
        if isinstance(value, (float, np.floating)) and value.is_integer():
            return str(int(value))
        return str(value).strip()

    return np.asarray([identifier(value) for value in values], dtype=str)


def _adjust_record(a, p, tide):
    from .gravity_network import adjust_gravity_network

    raw, time = a["value"], a["time"]
    station, circuit = (_network_ids(a[role]) for role in ("station", "circuit"))
    std = a.get("reading_std")
    if std is None:
        std = np.full_like(raw, float(p.get("reading_error", 0.01)))
    valid = (station != "") & (circuit != "") & np.isfinite(raw - tide) & np.isfinite(time)
    if np.any(~np.isfinite(std[valid]) | (std[valid] <= 0)):
        raise ValueError("Gravity network requires positive finite reading errors in mGal.")
    anchors = p.get("anchors_mgal")
    if not isinstance(anchors, dict) or not anchors or any(
        not isinstance(key, str) or isinstance(value, bool)
        or not isinstance(value, (float, int)) or not np.isfinite(value) or value <= 0
        for key, value in anchors.items()
    ):
        raise ValueError("Gravity network requires station IDs and positive known base gravity in mGal.")
    threshold = float(p.get("outlier_sigma", 3))
    if not np.isfinite(threshold) or threshold <= 0:
        raise ValueError("Gravity network outlier threshold must be finite and positive.")
    fit = adjust_gravity_network(
        station[valid], circuit[valid], time[valid], (raw - tide)[valid],
        std[valid], anchors_mgal=anchors,
    )
    station_index = np.searchsorted(fit["station_ids"], station[valid])
    station_reads = np.bincount(station_index, minlength=len(fit["station_ids"]))
    circuit_index = np.searchsorted(fit["instrument_ids"], circuit[valid])
    normalized = (time[valid] - fit["time_origins_s"][circuit_index]) / fit["time_scales_s"][circuit_index]
    coefficients = fit["drift_coefficients_mgal"]
    offsets, slopes = coefficients[circuit_index].T
    sigma = fit["standardized_residual"]
    flagged = np.abs(sigma) > threshold
    out = {"tide": tide, "eotvos": np.zeros_like(raw)}
    for key, values in (
        ("value", fit["gravity_mgal"][station_index]),
        ("drift", offsets + slopes * normalized),
        ("residual", fit["residual_mgal"]),
        ("residual_sigma", sigma),
        ("station_std", fit["formal_std_mgal"][station_index]),
        ("outlier", np.where(np.isfinite(sigma), flagged, np.nan)),
        ("leverage", fit["leverage"]),
        ("station_readings", station_reads[station_index]),
    ):
        out[key] = np.full_like(raw, np.nan)
        out[key][valid] = values
    return out, {
        "anchors_mgal": anchors, "outlier_sigma": threshold, "flagged_rows": int(flagged.sum()),
        "rows_without_residual_redundancy": int(np.count_nonzero(~np.isfinite(sigma))),
        "circuits": len(fit["instrument_ids"]), "anchored_bases": len(fit["anchor_order"]),
        "single_reading_stations": fit["station_ids"][station_reads == 1].tolist(),
        "residual_rms_weighted_mgal": float(np.sqrt(np.average(
            fit["residual_mgal"] ** 2, weights=(std[valid].min() / std[valid]) ** 2,
        ))),
        "stations": len(fit["station_ids"]), "degrees_of_freedom": fit["degrees_of_freedom"],
        "solver": fit["solver"],
        "chi_squared": fit["chi_squared"], "condition": fit["condition"],
        "drift_mgal_per_hour": dict(zip(
            fit["instrument_ids"].tolist(),
            (3600 * coefficients[:, 1] / fit["time_scales_s"]).tolist(),
        )),
    }


def _record(a, p, canceled):
    from .survey_corrections import (
        gravity_record_correction, interpolate_base_variation,
        linear_drift, survey_drift_reference,
    )

    raw = a["value"]
    required, _ = gravity_record_roles(p)
    if missing := required - a.keys():
        raise ValueError("Missing gravity record inputs: " + ", ".join(sorted(missing)))
    tide_mode = p.get("tide_mode", "field")
    details = {"tide_mode": tide_mode, "tide_convention": "subtract observed downward contribution (mGal)"}
    if tide_mode == "longman":
        _, longitude, latitude = _geodetic(a, p)
        factor = float(p.get("tide_factor", DEFAULT_TIDE_FACTOR))
        tide = longman_earth_tide(
            latitude, longitude, a["height"], p.get("tide_epoch"),
            elapsed_seconds=a["time"], amplitude_factor=factor,
        )
        details.update(tide_model="Longman 1959", tide_factor=factor, tide_epoch=p["tide_epoch"])
    elif tide_mode == "field":
        tide = a.get("tide", np.zeros_like(raw))
    elif tide_mode == "none":
        tide = np.zeros_like(raw)
    else:
        raise ValueError("Unknown gravity tide mode.")
    sign = p.get("eotvos_sign", 0)
    if sign not in (-1, 0, 1):
        raise ValueError("Choose an explicit Eotvos sign.")
    mode = p.get("drift_mode", "none")
    drift, motion = np.zeros_like(raw), np.zeros_like(raw)
    stationary = np.zeros(raw.shape, dtype=bool)
    details.update(drift_mode=mode, eotvos_sign=sign)
    if mode == "network":
        out, network = _adjust_record(a, p, tide)
        return out, dict(details, network=network)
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
        motion, motion_details = _record_eotvos(a, p, stationary, canceled)
        details.update(motion_details)
    _, _, _, corrected, _ = gravity_record_correction(raw, drift, tide, motion, sign)
    return dict(value=corrected, drift=drift, tide=tide, eotvos=motion), details


def _record_eotvos(a, p, stationary, canceled):
    from pyproj import Proj, Transformer

    from .survey_corrections import (
        eotvos_correction, geodesic_line_velocity, rotate_grid_velocity_to_true, segment_velocity,
    )

    model = p.get("eotvos_model", "spherical")
    airborne = model == "harlan_airborne"
    ellipsoid = p.get("eotvos_ellipsoid", "WGS84")
    source = p.get("eotvos_velocity_source", "geographic") if airborne else "projected"
    if source not in ("geographic", "projected"):
        raise ValueError("Choose geographic chords or projected Eotvos velocities.")
    if airborne and ellipsoid not in ("WGS84", "GRS80"):
        raise ValueError("Choose WGS84 or GRS80 for airborne Eotvos.")
    projected = source == "projected"
    crs, lon, lat = _geodetic(a, p, metric=projected)
    details = {"eotvos_model": model, "eotvos_velocity_source": source}
    time, line = a["time"], np.asarray(a["line"], object)
    valid = np.isfinite(time) & np.isfinite(lon) & np.isfinite(lat) & ~stationary
    height, scale = np.zeros_like(time), np.ones_like(time)
    if airborne:
        datum = p.get("flight_height_reference", "ellipsoid")
        height = a["flight_height"]
        geoid = datum == "MSL" and "geoid_height" in a
        if geoid:
            height = height + a["geoid_height"]
        valid &= np.isfinite(height)
        details.update(
            eotvos_ellipsoid=ellipsoid, flight_height_reference=datum,
            geoid_height_applied=geoid, approximate_ellipsoidal_height=datum == "MSL" and not geoid,
        )
    if projected:
        proj_lon, proj_lat = (Transformer.from_crs(crs, crs.geodetic_crs, always_xy=True)
                              .transform(a["x"], a["y"])) if airborne else (lon, lat)
        factors = Proj(crs).get_factors(proj_lon, proj_lat)
        convergence = -factors.meridian_convergence
        valid &= np.isfinite(convergence)
        if airborne:
            scale = factors.meridional_scale
            valid &= np.isfinite(scale) & (scale > 0)
            if np.any(valid & (np.abs(factors.angular_distortion) > 1e-4)):
                raise ValueError("Use a conformal projected CRS or geographic velocities for airborne Eotvos.")
    details["velocity_frame"] = (
        "true east/north at flight height" if airborne else
        "true east/north directions from convergence; speeds from projected metres"
    )
    motion = np.full_like(time, np.nan)
    motion[stationary] = 0
    valid &= np.array([v is not None and str(v) not in ("", "nan") for v in line])
    boundaries = np.r_[0, np.flatnonzero(
        (line[1:] != line[:-1]) | ~valid[1:] | ~valid[:-1] | (np.diff(time) <= 0)
    ) + 1, len(time)]
    for start, stop in zip(boundaries[:-1], boundaries[1:]):
        if canceled and canceled():
            raise InterruptedError("Gravity correction canceled")
        if stop - start < 2 or not valid[start]:
            continue
        rows = slice(start, stop)
        if projected:
            u, v = segment_velocity(a["x"][rows], a["y"][rows], time[rows])
            east, north = rotate_grid_velocity_to_true(u / scale[rows], v / scale[rows], convergence[rows])
        else:
            east, north = geodesic_line_velocity(lon[rows], lat[rows], time[rows], ellipsoid=ellipsoid)
        motion[rows] = eotvos_correction(
            lat[rows], east, north, model=model, height_m=height[rows],
            ellipsoid=ellipsoid, velocity_at_height=False,
        )
    return motion, details


def execute_gravity(operation, a, p, canceled):
    """Apply a reviewed gravity step and describe its row-aligned mGal outputs."""
    from .gravity_corrections import (
        bouguer_plate_correction, complete_bouguer_anomaly_from_free_air,
        coastal_curvature_correction, coastal_surface_height, curvature_correction, free_air_anomaly, free_air_correction, normal_gravity_grs80,
    )

    identifiers = {"line", "station", "circuit"}
    a = {k: v if k in identifiers else np.asarray(v, dtype=float) for k, v in a.items()}
    if any(np.isinf(v).any() for k, v in a.items() if k not in identifiers):
        raise ValueError("Gravity channels can contain blanks but must not contain infinities.")
    details = {}
    if operation in BOUGUER_STEPS:
        required, _ = gravity_bouguer_roles(operation, p)
        missing = required - a.keys()
        if missing:
            raise ValueError("Missing step channel bindings: " + str(sorted(missing)))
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
        if operation == "gravity_density":
            from .gravity_network import fit_bouguer_density

            height = a["terrain_height"]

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
            coastal = p.get("bouguer_mode") == "coastal"
            datum = _height_reference(p)
            height = a.get("terrain_height")
            if coastal:
                if datum != "MSL":
                    raise CoastalBouguerError(MARINE_DATUM_REQUIRED)
                depth = a["water_depth"]
                if height is None and np.any((depth == 0) & np.isfinite(a["value"])):
                    raise CoastalBouguerError(MISSING_MARINE_GROUND)
                height = coastal_surface_height(np.full_like(depth, np.nan) if height is None else height, depth)
            density = float(p.get("density", 2670))
            water = float(p.get("water_density", MARINE_WATER_DENSITY if coastal else 1040))
            if not np.isfinite([density, water]).all() or not density > water >= 0:
                raise ValueError("Require crust > water >= 0 kg/m3.")
            slab = bouguer_plate_correction(height, density, water)
            out = {"value": a["value"] - slab, "slab": slab}
            details.update(density_kg_m3=density, water_density_kg_m3=water,
                           height_reference=datum, bouguer_mode="coastal" if coastal else "land")
            if coastal:
                details.update(water_depth_positive="down", rock_and_sensor_height_positive="up")
            if operation == "gravity_complete":
                terrain, result = _station_terrain(a, p, height, density, water, canceled, coastal=coastal)
                curvature = (coastal_curvature_correction(height, density, water) if coastal
                             else curvature_correction(height, density))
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
        "gravity_record": ("survey_corrections", "gravity_tide", "gravity_network"),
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
    units = {key: "1" if key in ("residual_sigma", "outlier", "leverage", "station_readings")
             else "mGal" for key in out}
    return out, units, details


def _height_reference(parameters):
    datum = parameters.get("height_reference", "MSL")
    if datum not in ("MSL", "ellipsoid"):
        raise ValueError("Declare MSL or ellipsoid height reference explicitly.")
    return datum


def _station_terrain(a, p, relief, density, water, canceled, *, coastal):
    from pyproj import CRS
    from .survey_job_products import _read_support_raster, _sample
    from .terrain_gravity import terrain_correction_at_stations

    if not coastal and np.any(relief < 0):
        raise ValueError("Complete land Bouguer requires nonnegative terrain heights.")
    path = dem_source(p)
    crs = CRS.from_user_input(p["crs"])
    if not crs.is_projected or any(axis.unit_conversion_factor != 1 for axis in crs.axis_info[:2]):
        raise ValueError("Use a projected survey CRS in metres.")
    mode = p.get("terrain_mode", "finite_mass")
    if coastal and mode != "finite_mass":
        raise ValueError("Coastal Bouguer requires the finite-mass terrain mode.")
    max_cells = 250_000
    x, y, dem, raster_crs, valid = _read_support_raster(path, a, max_cells=max_cells)
    dem_source(p)
    if not crs.equals(CRS.from_user_input(raster_crs)):
        raise ValueError("DEM and survey CRS must match; reproject the DEM first.")
    if coastal:
        eligible = np.isfinite(a["value"]) & np.isfinite(relief) & np.isfinite(a["height"])
        if np.any((relief < 0) & (a["height"] < 0)):
            raise CoastalBouguerError(INVALID_MARINE_HEIGHT)
        # The model is piecewise constant, so check the containing prism,
        # including the half-cell fringe outside the grid of cell centres.
        east, north = a["x"], a["y"]
        dx, dy = x[1] - x[0], y[1] - y[0]
        col = np.searchsorted(x + dx / 2, east, side="right")
        row = np.searchsorted(y + dy / 2, north, side="right")
        inside = valid & (east >= x[0] - dx / 2) & (north >= y[0] - dy / 2) & (col < x.size) & (row < y.size)
        if np.any(eligible & ~inside) or not np.isfinite(dem).all():
            raise CoastalBouguerError(INVALID_BATHYMETRIC_COVERAGE)
        surface = np.full_like(relief, np.nan)
        surface[inside] = dem[row[inside], col[inside]]
        if np.any(eligible & (relief < 0) & (surface >= 0)):
            raise CoastalBouguerError(INVALID_BATHYMETRIC_SIGN)
        if np.any(eligible & (relief >= 0) & (surface < 0)):
            raise CoastalBouguerError(INVALID_COASTAL_CELL)
        valid = eligible & inside
    else:
        surface = _sample(x, y, dem, a["x"], a["y"])
        valid &= np.isfinite(surface) & np.isfinite(a["height"]) & np.isfinite(relief)
    if not valid.any():
        raise ValueError("No gravity stations fall inside the DEM with valid heights.")
    tolerance = float(p.get("dem_height_tolerance", 10))
    if not np.isfinite(tolerance) or tolerance < 0:
        raise ValueError("DEM height tolerance must be nonnegative in metres.")
    if np.any(np.abs(surface[valid] - relief[valid]) > tolerance):
        if coastal:
            raise CoastalBouguerError(MISMATCHED_BATHYMETRY)
        raise ValueError("Station ground heights disagree with the DEM; check the vertical datum.")
    clearance = float(p.get("minimum_clearance", 0.1))
    if not np.isfinite(clearance) or clearance <= 0:
        raise ValueError("Minimum terrain clearance must be positive in metres.")
    local_surface = np.maximum(surface[valid], relief[valid])
    if coastal:
        local_surface = np.maximum(local_surface, 0)
    if np.any(a["height"][valid] < local_surface - tolerance):
        raise ValueError("Observation heights fall below the DEM; check the vertical datum.")
    upward = np.maximum(a["height"][valid], local_surface + clearance)
    result = terrain_correction_at_stations(
        x, y, dem, density_crust=density, density_water=water, clearance_m=clearance,
        stations=(a["x"][valid], a["y"][valid], upward, relief[valid]),
        canceled=canceled, terrain_mode=mode, max_cells=max_cells,
        max_interactions=250_000_000, block_size=min(256, 4_000_000 // dem.size),
    )
    terrain = np.full_like(a["height"], np.nan)
    terrain[valid] = result["terrain_mgal"]
    return terrain, {**result["recipe"], "engine": result["engine"],
                     "engine_version": result["engine_version"], "dem_sha256": p["dem_sha256"],
                     "lifted_observations": int(np.count_nonzero(upward > a["height"][valid]))}
