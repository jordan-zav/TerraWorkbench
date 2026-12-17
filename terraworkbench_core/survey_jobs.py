"""Replayable row-aligned survey jobs; numerical execution never imports Qt/QGIS."""

from datetime import datetime, timezone
import hashlib
import json
import re

import numpy as np

from .field_units import potential_field_unit
from .survey_job_gravity import (
    BOUGUER_STEPS, GRAVITY_FILTERS, GRAVITY_MAIN, GRAVITY_STEPS, NETWORK_OUTPUTS,
    gravity_bouguer_roles, gravity_record_roles,
)
from .survey_job_radiometry import (
    PRODUCT_NAMES, RADIOMETRY_STEPS, SOURCE_NAMES, STAGE_SUFFIXES,
    radiometry_outputs, required_radiometry_bindings,
)

OPERATIONS = (
    "despike",
    "compensation",
    "sensor_gradient",
    "formula",
    "clock",
    "segments",
    "qc",
    "magnetic",
    "igrf",
    "gravity_record",
    "gravity_normal",
    "gravity_free_air",
    "gravity_bouguer",
    "gravity_density",
    "gravity_complete",
    *RADIOMETRY_STEPS,
    "level",
    "grid",
    "microlevel",
    "filter",
    "inversion",
)
OUTPUT_CHANNELS = {
    "despike": ("value", "removed", "flags"),
    "compensation": ("value", "removed"),
    "sensor_gradient": ("value", "baseline"),
    "formula": ("value",),
    "clock": ("seconds",),
    "segments": ("line",),
    "qc": ("flags", "speed", "azimuth_grid"),
    "magnetic": (
        "corrected",
        "lag_delta",
        "despike_delta",
        "base_delta",
        "heading_delta",
        "total_delta",
    ),
    "igrf": ("value", "main_field"),
    **{op: outputs for op, (_, outputs) in GRAVITY_STEPS.items()},
    **{op: outputs for op, (_, _, outputs) in RADIOMETRY_STEPS.items()},
    "level": ("value", "correction"),
    "grid": ("value",),
    "microlevel": ("value", "removed"),
    "filter": ("value",),
    "inversion": ("predicted", "residual"),
}
REQUIRED_CHANNELS = {
    "despike": ("value", "time", "line"),
    "compensation": ("value", "bx", "by", "bz", "time"),
    "sensor_gradient": ("value", "sensor", "time", "x", "y", "height"),
    "clock": ("time",),
    "segments": ("x", "y", "time"),
    "qc": ("value", "x", "y", "time"),
    "magnetic": ("value", "time", "line"),
    "igrf": ("value", "x", "y", "height"),
    **{op: inputs for op, (inputs, _) in GRAVITY_STEPS.items()},
    **{op: inputs for op, (inputs, _, _) in RADIOMETRY_STEPS.items()},
    "level": ("value", "x", "y", "line", "control"),
    "grid": ("value", "x", "y"),
    "microlevel": ("value", "x", "y"),
    "filter": ("x", "y"),
    "inversion": ("value", "x", "y", "height"),
}


def _json(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, indent=2)


def survey_job_channel_defaults(rows, detected, metadata, previous, operation):
    """Prefer declared geometry and primary results for the requested field."""
    names = {row["name"].casefold(): row["name"] for row in rows}
    by_id = {row["id"]: row["name"] for row in rows}
    roles = {role: by_id.get(identifier) for role, identifier in metadata.get("channel_roles", {}).items()}
    magnetic_steps = {"despike": "value", "compensation": "value", "formula": "value", "magnetic": "corrected",
                      "igrf": "value", "level": "value", "microlevel": "value"}
    gravity = operation in GRAVITY_STEPS
    calculated, observed, gravity_products = [], [], {}
    gravity_records = []
    recognized = {
        "value": ("observed_gravity", "gravity_observed", "absolute_gravity", "gravity", "gravity_mgal", "g_obs"),
        "normal": ("normal_gravity", "gravity_normal", "grs80"),
        "height": ("height_sea_level_m", "height_msl", "orthometric_height", "observation_height", "height", "elevation"),
        "water_depth": ("water_depth", "water_depth_m", "bathymetric_depth"),
        "terrain_height": ("terrain_height", "ground_height", "height_sea_level_m", "height_msl", "orthometric_height", "height", "elevation"),
        "tide": ("tide_mgal", "gravity_tide", "tide"),
        "base_repeat": ("base_repeat", "base_mask", "gravity_base_mask", "is_base"),
        "station": ("station_id", "station"),
        "circuit": ("circuit_id", "circuit", "segment_id"),
        "reading_std": ("reading_std_mgal",),
    }
    aliases = {role: roles.get(role) or next(
        (names[name] for name in candidates if name in names), None
    ) for role, candidates in recognized.items()}
    aliases["height"] = roles.get("height_orthometric") or aliases["height"] or roles.get("height_ellipsoidal")
    aliases["terrain_height"] = aliases["terrain_height"] or roles.get("height_orthometric")
    for row in rows:
        name = row["name"]
        if name.casefold() in ("igrf", "base") or any(token in re.split(r"[ _.-]", name.casefold()) for token in (
            "correction", "mask", "flags", "delta", "main", "removed", "residual", "predicted", "grid",
        )):
            continue
        provenance = json.loads(row.get("provenance", "{}"))
        step = provenance.get("step", {}).get("operation")
        if step in GRAVITY_STEPS and provenance.get("job_outputs", {}).get("value") == name:
            gravity_products.setdefault(step, []).append((row.get("created", ""), name))
            if step in GRAVITY_MAIN:
                gravity_records.append((row.get("created", ""), name))
        if row["unit"].strip().casefold() == "nt":
            if step in magnetic_steps:
                calculated.append((row.get("created", ""), name))
            elif not step and provenance.get("operation") not in ("filter", "level", "magnetic_correction"):
                observed.append(name)
    height = roles.get("height_ellipsoidal")
    if not height or height.casefold().startswith(("altlas", "altrad")):
        height = next((names[key] for key in (
            "height_ellipsoidal", "ellipsoidal_height", "h_ell", "gps_height", "gps_altitude", "gpsz",
        ) if key in names), None)
    value = next((names[key] for key in ("ave_diu", "mag_rmi", "mag", "tmi") if key in names), None)
    if calculated:
        value = max(calculated)[1]
    elif observed and value not in observed:
        value = observed[0]
    defaults = {
        "x": detected.x, "y": detected.y, "line": detected.line,
        "date": roles.get("date") or names.get("date_iso") or detected.date,
        "time": names.get("time_gps_seconds") or detected.time,
        "group": roles.get("flight"), "sensor": roles.get("sensor"),
        "height": height,
        "value": value,
    }
    if gravity:
        defaults.update(aliases)
        predecessor = {
            "gravity_free_air": "gravity_record", "gravity_bouguer": "gravity_free_air",
            "gravity_density": "gravity_free_air", "gravity_complete": "gravity_free_air",
        }.get(operation)
        if predecessor:
            defaults["value"] = (
                max(gravity_products[predecessor])[1] if predecessor in gravity_products else
                aliases["value"] if predecessor == "gravity_record" else
                names.get("free_air_anomaly") or names.get("faa")
            )
        if "gravity_normal" in gravity_products:
            defaults["normal"] = max(gravity_products["gravity_normal"])[1]
        if operation == "gravity_record" and defaults["time"] is None:
            defaults["time"] = names.get("time_seconds") or names.get("time_s")
    elif not defaults["value"] and operation in ("level", "grid", "microlevel"):
        defaults["value"] = max(gravity_records)[1] if gravity_records else aliases["value"]
    for step in previous:
        previous_operation = step["operation"]
        if gravity and previous_operation == predecessor:
            defaults["value"] = f"@{step['id']}.value"
        elif gravity and previous_operation == "gravity_normal":
            defaults["normal"] = f"@{step['id']}.value"
        elif not gravity and previous_operation in GRAVITY_MAIN and operation in ("level", "grid", "microlevel"):
            defaults["value"] = f"@{step['id']}.value"
        elif not gravity and previous_operation == "rad_concentration" and operation in ("level", "grid"):
            defaults["value"] = f"@{step['id']}.k"
        elif not gravity and previous_operation in magnetic_steps:
            defaults["value"] = f"@{step['id']}.{magnetic_steps[previous_operation]}"
        elif previous_operation == "clock" and operation != "clock":
            defaults["time"] = f"@{step['id']}.seconds"
        elif previous_operation == "segments":
            defaults["line"] = f"@{step['id']}.line"
    if operation in RADIOMETRY_STEPS:
        required, optional, _ = RADIOMETRY_STEPS[operation]
        windows = {"k", "u", "th", "total", "cosmic", "upward", "live"}
        for role in required + optional:
            if role in SOURCE_NAMES and (operation in ("rad_qc", "rad_live") or role not in windows):
                defaults[role] = next((names[n] for n in SOURCE_NAMES[role] if n in names), None)
        if operation == "rad_height":
            defaults["clearance"] = names.get("ralt_stp") or names.get("clearance_stp_m")
        defaults["time"] = names.get("time_s") or names.get("time_seconds") or defaults["time"]
        predecessor = {
            "rad_live": "rad_qc", "rad_background": "rad_live", "rad_radon": "rad_background",
            "rad_stripping": "rad_radon", "rad_height": "rad_stripping",
            "rad_concentration": "rad_height", "rad_ratios": "rad_concentration",
        }.get(operation)
        for step in previous:
            op = step["operation"]
            outputs = (radiometry_outputs(op, step["channels"], step.get("parameters", {}))
                       if op in RADIOMETRY_STEPS else ())
            if op == predecessor:
                for role in windows.intersection(required + optional):
                    defaults[role] = f"@{step['id']}.{role}" if role in outputs else None
            if op in ("rad_qc", "rad_live") and operation in ("rad_live", "rad_radon") and "radon" in outputs:
                defaults["radon"] = f"@{step['id']}.radon"
    return defaults


def microlevel_crossover_rms(rows_by_name, source):
    """Follow the selected field to its own accepted crossover residuals."""
    seen = set()
    while source in rows_by_name and source not in seen:
        seen.add(source)
        provenance = json.loads(rows_by_name[source].get("provenance") or "{}")
        if provenance.get("job_outputs", {}).get("value") != source:
            break
        operation = provenance.get("step", {}).get("operation")
        if operation == "level":
            return provenance.get("details", {}).get("statistics", {}).get("rms_after")
        if operation not in ("grid", "microlevel"):
            break
        source = provenance.get("bindings", {}).get("value")
    return None


def published_survey_grids(store, database, crs):
    """Find registered workspace grids with matching survey identity and CRS."""
    from pyproj import CRS
    from pyproj.exceptions import CRSError

    if not crs:
        return []
    try:
        target = CRS.from_user_input(crs)
    except CRSError:
        return []
    if not target.is_projected:
        return []
    grids = []
    for event in reversed(store.history(database)):
        if event["action"] != "processing_result":
            continue
        provenance = json.loads(event["details"])
        recipe, outputs = provenance["recipe"], provenance["outputs"]
        try:
            if recipe["algorithm"] == "terraworkbench:survey_job":
                manifest = outputs["JOB"]
                record = json.loads(store._path(manifest).read_text(encoding="utf-8"))
                if record["state"] != "complete" or record["recipe"]["database_id"] != database:
                    continue
                steps = {step["id"]: step for step in record["recipe"]["steps"]}
                entries = {entry["id"]: entry for entry in record["steps"]}
                for entry in reversed(record["steps"]):
                    details = entry["details"]
                    if entry["operation"] != "grid" or not details.get("grid"):
                        continue
                    if not target.equals(CRS.from_user_input(details["crs"])) or not store._path(details["grid"]).is_file():
                        continue
                    observed = steps[entry["id"]]["channels"]["value"]
                    if observed.startswith("@"):
                        parent, output = observed[1:].split(".")
                        observed = entries[parent]["channels"][output]
                    grids.append(dict(
                        database_id=database, name=entry["channels"]["value"], observation=observed,
                        path=details["grid"], crs=details["crs"], sha256=details["grid_sha256"],
                        format="npz", job=record["id"], step=entry["id"], manifest=manifest,
                    ))
            elif recipe["algorithm"] == "terraworkbench:grid_survey_points":
                source = recipe["input"]
                if not isinstance(source, dict) or source.get("database") != database:
                    continue
                path = outputs["OUTPUT"]
                if target.equals(CRS.from_user_input(source["crs"])) and store._path(path).is_file():
                    grids.append(dict(database_id=database, name=f'{source["value"]} · {path}',
                                      observation=source["value"], path=path, crs=source["crs"],
                                      format="raster", event=event["id"]))
        except (KeyError, OSError, TypeError, ValueError, CRSError):
            continue
    return grids


def survey_job_outputs(step):
    """List the outputs actually available from a reviewed step."""
    operation = step["operation"]
    outputs = OUTPUT_CHANNELS[operation]
    if operation == "gravity_record" and step.get("parameters", {}).get("drift_mode") == "network":
        outputs += NETWORK_OUTPUTS
    if operation in RADIOMETRY_STEPS:
        available = radiometry_outputs(operation, step["channels"], step.get("parameters", {}))
        outputs = tuple(key for key in outputs if key in available)
    return outputs


def validate_survey_job(plan):
    """Validate version pins, typed backward outputs and ordered artifact inputs."""
    if (
        not isinstance(plan, dict)
        or plan.get("schema") != "terraworkbench-survey-job"
        or plan.get("version") != 1
        or not isinstance(plan.get("database_id"), str)
        or not isinstance(plan.get("inputs"), dict)
        or not plan["inputs"]
        or not isinstance(plan.get("steps"), list)
        or not plan["steps"]
    ):
        raise ValueError(
            "A versioned survey job, database and exact input versions are required."
        )
    ids = {}
    for step in plan["steps"]:
        key = step.get("id", "")
        if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,39}", key) or key in ids:
            raise ValueError("Job step identifiers must be unique safe names.")
        if (
            step.get("operation") not in OPERATIONS
            or not isinstance(step.get("channels"), dict)
            or not isinstance(step.get("parameters", {}), dict)
        ):
            raise ValueError("Unknown survey operation or invalid step parameters.")
        required = set(REQUIRED_CHANNELS.get(step["operation"], ()))
        if step["operation"] == "gravity_record":
            required, _ = gravity_record_roles(step.get("parameters", {}))
        if step["operation"] in BOUGUER_STEPS:
            required, _ = gravity_bouguer_roles(step["operation"], step.get("parameters", {}))
        if step["operation"] in RADIOMETRY_STEPS:
            required = required_radiometry_bindings(step["operation"], step.get("parameters", {}))
        missing = required - step["channels"].keys()
        if (step["operation"] == "grid"
                and step.get("parameters", {}).get("method") in ("traverse_pchip", "traverse_cubic")):
            missing |= {"line", "control"} - step["channels"].keys()
        if step["operation"] == "level" and step.get("parameters", {}).get("method") == "variable":
            missing |= {"height"} - step["channels"].keys()
        if step["operation"] == "grid" and step.get("parameters", {}).get("pre_grid_smooth", "none") != "none":
            missing |= {"line", "time"} - step["channels"].keys()
        if step["operation"] == "microlevel" and {"maximum_correction", "along_smoothing"} & step.get("parameters", {}).keys():
            missing |= {"line"} - step["channels"].keys()
        if missing:
            raise ValueError("Missing step channel bindings: " + str(sorted(missing)))
        for channel in step["channels"].values():
            if not isinstance(channel, str):
                raise ValueError(
                    "Channel bindings must be names or previous-step references."
                )
            if channel.startswith("@"):
                parts = channel[1:].split(".")
                if (
                    len(parts) != 2
                    or parts[0] not in ids
                    or parts[1] not in survey_job_outputs(ids[parts[0]])
                ):
                    raise ValueError(
                        "Only explicit backward channel references are supported."
                    )
            elif channel not in plan["inputs"]:
                raise ValueError("Every source channel must pin its reviewed version.")
        parameters = step.get("parameters", {})
        grid_step = parameters.get("grid_step")
        published_grid = parameters.get("published_grid")
        if grid_step is not None and (
            grid_step not in ids
            or ids[grid_step]["operation"] not in ("grid", "microlevel", "filter")
        ):
            raise ValueError("Grid inputs must reference an earlier job step.")
        if published_grid is not None and (
            step["operation"] != "microlevel" or grid_step is not None
            or not isinstance(published_grid, dict)
            or published_grid.get("database_id") != plan["database_id"]
            or published_grid.get("format") not in ("npz", "raster")
            or not isinstance(published_grid.get("path"), str)
            or not re.fullmatch(r"[a-f0-9]{64}", published_grid.get("sha256", ""))
        ):
            raise ValueError("Choose a registered grid from the same survey database.")
        if step["operation"] in ("microlevel", "filter") and not (grid_step or published_grid):
            raise ValueError("No support grid is available. Add a grid step first.")
        ids[key] = step
    _json(plan)
    return plan


def create_survey_job(store, database, steps):
    """Snapshot input channel versions, units, calibration hashes and base sources.

    An optional magnetic level step with method=variable binds observation height
    in metres on a common vertical datum and supplies a projected metre CRS.
    Its outputs include the applied correction and nested holdout diagnostics.
    """
    import copy

    steps = copy.deepcopy(steps)
    rows = {c["name"]: c for c in store.channels(database)}
    channels = {n: c["version_id"] for n, c in rows.items()}
    inputs = {}
    for step in steps:
        for name in step["channels"].values():
            if not name.startswith("@"):
                if name not in channels:
                    raise ValueError("A bound survey channel is unavailable: " + name)
                inputs[name] = channels[name]
        parameters = step.get("parameters", {})
        if step["operation"] == "gravity_complete":
            from .survey_job_gravity import dem_source

            dem_source(parameters, pin=True)
        if selected := parameters.get("published_grid"):
            from .gdb_archive import file_sha256

            grids = published_survey_grids(store, database, parameters.get("crs"))
            registered = next((grid for grid in grids if grid["path"] == selected.get("path")), None)
            if registered is None:
                raise ValueError("Choose a registered grid from the same survey database.")
            digest = file_sha256(store._path(registered["path"]))
            if (selected.get("sha256") or registered.get("sha256") or digest) != digest:
                raise ValueError("The published support grid changed; review it again.")
            parameters["published_grid"] = dict(registered, sha256=digest)
        if parameters.get("calibrations"):
            parameters["calibration_hashes"] = {
                relative: hashlib.sha256(store._path(relative).read_bytes()).hexdigest()
                for relative in parameters["calibrations"]
            }
        for station in parameters.get("base", {}).get("stations", []):
            source = {
                c["name"]: c["version_id"]
                for c in store.channels(station["database_id"])
            }
            names = [station["time"]] + (
                station["vector"] if station.get("vector") else [station["value"]]
            )
            station["inputs"] = {n: source[n] for n in names}
    return validate_survey_job(
        {
            "schema": "terraworkbench-survey-job",
            "version": 1,
            "database_id": database,
            "inputs": inputs,
            "input_metadata": {
                n: {"unit": rows[n]["unit"], "data_type": rows[n]["data_type"]}
                for n in inputs
            },
            "steps": steps,
        }
    )


def read_channels(store, database, names):
    """Read named workspace channels in original row order without host imports."""
    return _read_channels(store, database, names)


def _read_channels(store, database, names, group_channels=()):
    import pyarrow as pa

    names = list(dict.fromkeys(names))
    table = pa.Table.from_batches(list(store.batches(database, names)))
    # Arrow's NumPy conversion coerces integer channels with nulls to float.
    # Keep exact group IDs when a value could exceed float64 integer precision.
    return {
        name: np.asarray(column.to_pylist(), dtype=object)
        if name in group_channels and column.null_count and pa.types.is_integer(column.type)
        else column.to_numpy(zero_copy_only=False)
        for name, column in zip(names, table.columns)
    }


def prepare_job_base(store, specification):
    """Read declared station clocks/components; explicit duplicate-time averaging."""
    from .base_station_levels import base_station_levels
    from .survey_acquisition import normalize_survey_clock

    time_parts, values, sources = [], [], []
    for station in specification["stations"]:
        current = {
            c["name"]: c["version_id"] for c in store.channels(station["database_id"])
        }
        if any(current.get(n) != v for n, v in station["inputs"].items()):
            raise ValueError("Base input versions changed; review the station again.")
        data = read_channels(store, station["database_id"], station["inputs"])
        time_parts.append(
            normalize_survey_clock(data[station["time"]], station["scale"])
        )
        values.append(
            np.linalg.norm(
                np.column_stack(
                    [np.asarray(data[n], float) for n in station["vector"]]
                ),
                axis=1,
            )
            if station.get("vector")
            else np.asarray(data[station["value"]], float)
        )
        sources.append(station)
    if not time_parts:
        raise ValueError("Select at least one base-station database.")
    time, value = np.concatenate(time_parts), np.concatenate(values)
    station = np.repeat(np.arange(len(time_parts)), [len(part) for part in time_parts])
    valid = np.isfinite(time) & np.isfinite(value)
    time, value, station = time[valid], value[valid], station[valid]
    order = np.lexsort((time, station))
    time, value, station = time[order], value[order], station[order]
    variation, _, levels = base_station_levels(value, groups=station)
    if specification.get("reference_mode") == "per_station":
        value = variation
    order = np.argsort(time, kind="stable")
    time, value = time[order], value[order]
    unique, inverse, counts = np.unique(time, return_inverse=True, return_counts=True)
    if np.any(counts > 1) and specification.get("duplicate_policy") != "mean":
        raise ValueError(
            "Base has repeated timestamps; explicitly review and select mean aggregation."
        )
    value = np.bincount(inverse, weights=value) / counts
    return (
        unique,
        value,
        {
            "sources": sources,
            "source_rows": len(valid),
            "nonfinite_rows": int((~valid).sum()),
            "unique_timestamps": len(unique),
            "duplicate_policy": specification.get("duplicate_policy", "reject"),
            "base_levels": levels,
            "observations_sha256": hashlib.sha256(
                np.column_stack((unique, value)).astype("<f8").tobytes()
            ).hexdigest(),
        },
    )


def _calibrated_magnetic(a, p, context):
    """Dispatch reviewed coefficients per sensor/date without crossing run gaps."""
    from .geomagnetism import survey_calendar_day
    from .survey_calibration import load_calibration

    store = context["store"]
    coefficients, evidence = {}, []
    for relative in p["calibrations"]:
        path = store._path(relative)
        checksum = hashlib.sha256(path.read_bytes()).hexdigest()
        if p.get("calibration_hashes", {}).get(relative) != checksum:
            raise ValueError(
                "Calibration changed since recipe review; review the coefficients again."
            )
        header = json.loads(path.read_text(encoding="utf-8"))
        record = load_calibration(
            path, sensor=header["sensor"], date=header["date"], unit=p.get("unit", "nT")
        )
        if record["result"]["kind"] not in ("lag", "heading"):
            raise ValueError("Use compensation models in a compensation step, not lag/heading corrections.")
        key = (record["sensor"], record["date"])
        options = coefficients.setdefault(key, {})
        for name in ("lag_seconds", "heading_cosine", "heading_sine"):
            if name in record["result"]:
                if name in options:
                    raise ValueError(
                        "Two calibrations define the same sensor/date correction component."
                    )
                if name in p.get("corrections", {}):
                    raise ValueError(
                        "Do not combine scenario coefficients with accepted calibrations."
                    )
                options[name] = record["result"][name]
        evidence.append(
            {"path": relative, "sha256": checksum, "sensor": key[0], "date": key[1]}
        )
    n = len(a["value"])
    sensors = a.get("sensor", np.full(n, p.get("sensor", ""), dtype=object))
    dates = a.get("date", np.full(n, p.get("date"), dtype=object))
    unique_dates = {
        str(v): v for v in dates if v is not None and str(v) not in ("", "None", "nan")
    }
    date_map = {
        key: survey_calendar_day(v).isoformat() for key, v in unique_dates.items()
    }
    groups = {}
    for i, (sensor, day) in enumerate(zip(sensors, dates)):
        if (
            day is None
            or str(day) not in date_map
            or sensor is None
            or str(sensor) in ("", "nan")
        ):
            continue
        groups.setdefault((str(sensor), date_map[str(day)]), []).append(i)
    if not groups:
        raise ValueError(
            "No survey rows have the sensor/date context required by these calibrations."
        )
    if set(groups) - set(coefficients):
        raise ValueError(
            "Accepted calibration missing for survey sensor/date: "
            + str(sorted(set(groups) - set(coefficients)))
        )
    output = {
        key: np.full(n, np.nan)
        for key in (
            "lag_delta",
            "despike_delta",
            "base_delta",
            "heading_delta",
            "total_delta",
            "corrected",
        )
    }
    details = {
        "calibrations": evidence,
        "scope": "accepted sensor/date calibrations",
        "groups": [],
    }
    for (sensor, day), ids in groups.items():
        ids = np.asarray(ids, dtype=int)
        subset = {key: value[ids] for key, value in a.items()}
        # Removing another sensor/date must create a new contiguous run.
        breaks = np.r_[True, np.diff(ids) != 1]
        runs = np.cumsum(breaks)
        subset["line"] = np.array(
            [
                None if line is None or str(line) == "nan" else f"{line}:{run}"
                for line, run in zip(subset["line"], runs)
            ],
            dtype=object,
        )
        parameters = {
            **p,
            "calibrations": [],
            "sensor": sensor,
            "date": day,
            "corrections": {**p.get("corrections", {}), **coefficients[(sensor, day)]},
            "allow_scenario": True,
        }
        values, _, recipe = _execute("magnetic", subset, parameters, **context)
        recipe["scope"] = "accepted sensor/date calibration"
        for name in output:
            output[name][ids] = values[name]
        details["groups"].append(
            {"sensor": sensor, "date": day, "rows": len(ids), "recipe": recipe}
        )
    return output, {key: "nT" for key in output}, details


def _execute(operation, a, p, *, store, database, folder, completed, canceled,
             grid_filter_runner=None, date_channel=None):
    """Return numerical outputs, units and auditable metadata for one step."""
    from .survey_acquisition import normalize_survey_clock, segment_survey_track
    from .survey_correction_pipeline import (
        MagneticCorrectionOptions,
        correct_magnetic_arrays,
    )
    from .survey_calibration import validate_base_clock, true_heading

    details = {}
    if operation in RADIOMETRY_STEPS:
        from .survey_job_radiometry import execute_radiometry

        return execute_radiometry(operation, a, p, canceled)
    if operation in GRAVITY_STEPS:
        from .survey_job_gravity import execute_gravity

        return execute_gravity(operation, a, p, canceled)
    if operation == "despike":
        from .sensor_despike import despike_sensor

        cleaned, removed, flags, details = despike_sensor(
            a["value"], a["time"], a["line"], companion=a.get("companion"), canceled=canceled, **p)
        return ({"value": cleaned, "removed": removed, "flags": flags},
                {"value": "nT", "removed": "nT", "flags": "1"}, details)
    if operation == "compensation":
        from .survey_compensation import apply_compensation

        return apply_compensation(a, p, store, canceled=canceled)
    if operation == "sensor_gradient":
        from .survey_compensation import sensor_gradient

        return sensor_gradient(a, **p)
    numeric = {"value", "reference", "base", "x", "y", "height", "control", "azimuth"}
    if operation != "clock":
        numeric.add("time")
    a = {
        key: np.asarray(value, dtype=float) if key in numeric else value
        for key, value in a.items()
    }
    if operation == "magnetic" and p.get("calibrations"):
        return _calibrated_magnetic(
            a,
            p,
            dict(
                store=store,
                database=database,
                folder=folder,
                completed=completed,
                canceled=canceled,
                grid_filter_runner=grid_filter_runner,
            ),
        )
    if operation == "formula":
        from .survey_store import Formula

        expression = Formula(p["expression"])
        if set(expression.channels) - set(a):
            raise ValueError("Formula uses an unbound channel alias.")
        if p.get("base_levels"):
            from .base_station_levels import base_station_levels

            a = dict(a)
            a["reference"], _, details["base_levels"] = base_station_levels(
                a["reference"], minimum_nt=p["base_levels"]["minimum_nt"])
        out = {
            "value": expression.calculate(
                {key: np.asarray(a[key], dtype=float) for key in expression.channels}
            )
        }
    elif operation == "clock":
        out = {
            "seconds": normalize_survey_clock(
                a["time"], p["scale"], unit=p.get("unit", "s"), dates=a.get("date")
            )
        }
    elif operation == "segments":
        out = {
            "line": segment_survey_track(
                a["x"],
                a["y"],
                a["time"],
                a.get("group", np.full(len(a["x"]), p.get("group", "survey"))),
                max_gap_s=p["max_gap_seconds"],
                max_turn_deg=p["maximum_turn"],
            )
        }
        details["line_role"] = (
            "navigation segments only; no inferred control acceptance"
        )
    elif operation == "qc":
        from .preprocessing import (
            flight_line_metrics,
            flight_record_quality,
            QC_INVALID,
        )

        size = len(a["value"])
        out = {key: np.full(size, np.nan) for key in ("flags", "speed", "azimuth_grid")}
        clearance = a.get("clearance")
        group = a.get("line", np.zeros(size))
        boundaries = np.r_[0, np.flatnonzero(group[1:] != group[:-1]) + 1, size]
        for start, stop in zip(boundaries[:-1], boundaries[1:]):
            selected_clearance = clearance[start:stop] if clearance is not None else None
            metrics = flight_line_metrics(
                a["x"][start:stop],
                a["y"][start:stop],
                a["time"][start:stop],
                a["value"][start:stop],
                selected_clearance,
            )
            out["flags"][start:stop] = flight_record_quality(
                metrics, a["value"][start:stop], selected_clearance, **p
            )
            out["speed"][start:stop] = metrics["speed"]
            out["azimuth_grid"][start:stop] = metrics["azimuth"]
        details["azimuth_frame"] = (
            "grid north; do not use as true heading without convergence conversion"
        )
        invalid = ~np.isfinite(a["x"]) | ~np.isfinite(a["y"]) | ~np.isfinite(a["time"])
        out["flags"][invalid] = out["flags"][invalid].astype(np.int64) | QC_INVALID
    elif operation == "magnetic":
        options = dict(p.get("corrections", {}))
        nonzero = any(
            options.get(k) not in (None, 0)
            for k in ("lag_seconds", "heading_cosine", "heading_sine")
        )
        if nonzero and not p.get("allow_scenario", False):
            raise ValueError(
                "Nonzero acquisition coefficients require accepted calibrations or an explicitly labelled scenario."
            )
        details["scope"] = (
            "scenario"
            if nonzero
            else "disabled corrections / explicit zero; no calibration claim"
        )
        if known := p.get("known_lag"):
            seconds, evidence = float(known["seconds"]), str(known.get("evidence", "")).strip()
            if not np.isfinite(seconds) or not evidence:
                raise ValueError("A known lag needs finite seconds and the test that supports it.")
            if options.get("lag_seconds") is not None:
                raise ValueError("Use either a known lag or an accepted lag calibration for the same rows.")
            options["lag_seconds"] = seconds
            details["known_lag"] = {"seconds": seconds, "evidence": evidence}
            if not nonzero:
                details["scope"] = "known lag declared by the operator"
        base_time = base_value = None
        if p.get("base"):
            base = p["base"]
            if "stations" in base:
                per_station = p.get("base_reference_mode") == "per_station"
                base_time, base_value, source = prepare_job_base(
                    store, {**base, "reference_mode": "per_station"} if per_station else base)
                details["base"] = {
                    **validate_base_clock(
                        a["time"],
                        base_time,
                        survey_clock=p["clock"],
                        base_clock="GPS_SECONDS_1980",
                        maximum_gap_seconds=base.get("maximum_gap_seconds"),
                    ),
                    **source,
                }
            else:
                raise ValueError(
                    "Select reviewed workspace base stations with explicit clocks."
                )
        azimuth = a.get("azimuth")
        if azimuth is not None and p.get("heading_frame") == "grid":
            azimuth = true_heading(azimuth, a["x"], a["y"], p["crs"])
        tracks = np.asarray(a["line"], dtype=object).copy()
        sensors = np.asarray(
            a.get("sensor", np.full(len(a["value"]), p.get("sensor") or "single")),
            dtype=object,
        ).copy()
        invalid = np.array([v is None or str(v) in ("nan", "") for v in tracks])
        invalid |= np.array([v is None or str(v) in ("nan", "") for v in sensors])
        raw = a["value"].copy()
        raw[invalid] = np.nan
        for i in np.flatnonzero(invalid):
            tracks[i] = sensors[i] = f"missing_{i}"
        base_reference = p.get("base_reference")
        if base_time is not None and p.get("base_reference_mode") == "median":
            base_reference = float(np.median(base_value))
        elif base_time is not None and p.get("base_reference_mode") == "per_station":
            base_reference = 0.
        out, correction = correct_magnetic_arrays(
            raw,
            a["time"],
            tracks,
            sensors,
            MagneticCorrectionOptions(**options),
            base_time,
            base_value,
            base_reference,
            azimuth,
            canceled,
        )
        details.update(correction)
    elif operation == "igrf":
        from pyproj import Transformer
        from .geomagnetism import evaluate_igrf_by_date

        value, x, y, z = (
            np.asarray(a[k], float) for k in ("value", "x", "y", "height")
        )
        valid = np.isfinite(value) & np.isfinite(x) & np.isfinite(y) & np.isfinite(z)
        dates = a.get("date", np.full(len(value), p.get("date"), dtype=object))
        valid &= np.array(
            [v is not None and str(v) not in ("nan", "None", "") for v in dates]
        )
        field = np.full(len(value), np.nan)
        if valid.any():
            lon, lat = Transformer.from_crs(
                p["crs"], "EPSG:4326", always_xy=True
            ).transform(x[valid], y[valid])
            components = evaluate_igrf_by_date(
                lon, lat, z[valid] / 1000, dates[valid], canceled=canceled, date_channel=date_channel,
            )
            field[valid] = np.linalg.norm(components, axis=0)
        out = {"main_field": field, "value": value - field}
        details["height_reference"] = (
            "ellipsoidal metres; no automatic AGL substitution"
        )
    else:
        from .survey_job_products import execute_product

        return execute_product(
            operation,
            a,
            p,
            folder=folder,
            completed=completed,
            canceled=canceled,
            workspace=store.root,
            grid_filter_runner=grid_filter_runner,
        )
    units = {key: p.get("unit", "nT") for key in out}
    if operation == "clock":
        units = {"seconds": "s"}
    if operation == "segments":
        units = {"line": "1"}
    if operation == "qc":
        units = {"flags": "1", "speed": "m/s", "azimuth_grid": "degrees"}
    return out, units, details


# Suffixes match the established connected gravity products. The same
# Processing IDs now accept any potential-field grid.
POTENTIAL_FIELD_PRODUCTS = {
    "gaussian_lowpass": ("regional", 0),
    "gaussian_highpass": ("residual", 0),
    "continuation_residual": ("residual", 0),
    "reduction_to_pole_igrf": ("rtp", 0),
    "reduction_to_equator": ("rte", 0),
    "upward_continuation": ("upward_continuation", 0),
    "derivative_easting": ("dx", 1),
    "derivative_northing": ("dy", 1),
    "first_vertical_derivative": ("dz", 1),
    "second_vertical_derivative": ("dz2", 2),
    "total_horizontal_derivative": ("thdr", 1),
    "total_gradient_amplitude": ("tga", 1),
    "directional_horizontal_gradient": ("directional", 1),
    "tilt": ("tilt", None),
    "horizontal_tilt": ("tdx", None),
    "theta_angle": ("theta", None),
}


LEGACY_MAG_PRODUCTS = {
    "mag_dx": "derivative_easting", "mag_dy": "derivative_northing",
    "mag_dz": "first_vertical_derivative", "mag_dz2": "second_vertical_derivative",
    "mag_thdr": "total_horizontal_derivative", "mag_as": "total_gradient_amplitude",
    "mag_rs": "continuation_residual", "mag_upward_continuation": "upward_continuation",
    "mag_tilt": "tilt", "mag_tdx": "horizontal_tilt", "mag_theta": "theta_angle",
    "mag_directional_horizontal_gradient": "directional_horizontal_gradient",
}


def _readable_output_name(operation, key, bindings, parameters=None):
    """Short public channel stem; job/step IDs belong only in provenance."""
    suffix = {"formula": "calc", "clock": "utc", "segments": "line",
              "magnetic": "corr", "level": "lev", "microlevel": "mlev",
              "sensor_gradient": "grad", "compensation": "comp", "despike": "desp",
              "gravity_record": "gcorr", "gravity_normal": "grs80",
              "gravity_free_air": "faa", "gravity_bouguer": "sba",
              "gravity_complete": "cba", "gravity_density": "rho"}.get(operation, operation)
    if operation == "filter":
        options = parameters or {}
        algorithm = options.get("algorithm_id", "").split(":")[-1]
        if algorithm in POTENTIAL_FIELD_PRODUCTS:
            product = POTENTIAL_FIELD_PRODUCTS[algorithm][0]
        elif algorithm in GRAVITY_FILTERS:
            product = algorithm.removeprefix("grav_")
        else:
            product = str(options.get("product", "filter"))
        suffix = "tga" if product == "AS" or (parameters or {}).get("algorithm_id") == "terraworkbench:mag_as" else product.lower()
    if operation in RADIOMETRY_STEPS:
        base_role = key if key in bindings else "u" if key.startswith("u_") else "k"
        source = bindings.get(base_role, "survey")
        suffix = STAGE_SUFFIXES[operation]
        if operation == "rad_ratios" or key not in bindings:
            suffix = PRODUCT_NAMES.get(key, key)
        return f"{source[:max(1, 59 - len(suffix))]}_{suffix}"
    if operation == "segments":
        return "line"
    source = bindings.get("value") or bindings.get("time") or "survey"
    if key not in ("value", "corrected", "seconds"):
        suffix += "_" + key
    return f"{source[:max(1, 59 - len(suffix))]}_{suffix}"


def _unique_channel_name(stem, used):
    name, number = stem, 2
    while name in used:
        name = f"{stem}_{number}"
        number += 1
    used.add(name)
    return name


def _channel_display_rows(rows):
    """Derive legacy job labels without changing catalogue names or Parquet."""
    by_name = {row["name"]: row for row in rows}
    used = {name for name in by_name if not name.startswith("job_")}
    labels, visiting = {}, set()

    def label(name):
        if name in labels:
            return labels[name]
        if not name.startswith("job_"):
            return name
        if name in visiting:
            return "channel"
        visiting.add(name)
        row = by_name.get(name, {})
        provenance = json.loads(row.get("provenance", "{}"))
        step = provenance.get("step", {})
        operation = step.get("operation", "derived")
        bindings = {}
        for alias, ref in step.get("channels", {}).items():
            if ref.startswith("@"):
                parent, key = ref[1:].split(".")
                ref = next((n for n in provenance.get("inputs", {})
                            if n.endswith(f"_{parent}_{key}")), "survey")
            bindings[alias] = label(ref)
        key = next((key for key in OUTPUT_CHANNELS.get(operation, ())
                    if name.endswith("_" + key)), "value")
        stem = _readable_output_name(operation, key, bindings, step.get("parameters"))
        labels[name] = _unique_channel_name(stem, used)
        visiting.remove(name)
        return labels[name]

    for row in rows:
        row["display_name"] = label(row["name"])
    return rows


def run_survey_job(store, plan, *, canceled=None, progress=None, grid_filter_runner=None, full_paths=False):
    """Run a reviewed chain into new channels; preserve partial/failed job records."""
    from . import provenance as history

    validate_survey_job(plan)
    database = plan["database_id"]
    current_rows = {c["name"]: c for c in store.channels(database)}
    current = {n: c["version_id"] for n, c in current_rows.items()}
    if any(current.get(n) != v for n, v in plan["inputs"].items()):
        raise ValueError(
            "Job input versions changed; review rather than silently using newer channels."
        )
    for name, metadata in plan.get("input_metadata", {}).items():
        if any(current_rows[name][key] != value for key, value in metadata.items()):
            raise ValueError(
                "Job input units or types changed; review the recipe again."
            )
    run = history.Run("Survey job", store.root)
    run_id = run.id
    source_history = history.workspace_document(store, database, full_paths=full_paths)
    lineage = {}
    folder = store.root / "results" / ("survey_job_" + run_id)
    folder.mkdir(parents=True, exist_ok=False)
    record = {
        "schema": plan["schema"],
        "version": 1,
        "state": "running",
        "id": run_id,
        "created": datetime.now(timezone.utc).isoformat(),
        "recipe": plan,
        "steps": [],
    }
    completed = {}
    output_stems = {}

    def save():
        (folder / "job.json").write_text(_json(history.sanitize(record, full_paths=full_paths)), encoding="utf-8")

    save()
    try:
        for index, step in enumerate(plan["steps"]):
            if canceled and canceled():
                raise InterruptedError(
                    "Survey job canceled; completed channels and raw inputs remain available."
                )
            if progress:
                progress(index / len(plan["steps"]), step["id"])
            bindings = {}
            for alias, reference in step["channels"].items():
                if reference.startswith("@"):
                    parent, key = reference[1:].split(".")
                    bindings[alias] = completed[parent]["channels"][key]
                else:
                    bindings[alias] = reference
            rows_by_name = {c["name"]: c for c in store.channels(database)}
            expected = {name: rows_by_name[name]["version_id"] for name in bindings.values()}
            for name in set(expected).intersection(plan["inputs"]):
                if expected[name] != plan["inputs"][name]:
                    raise ValueError(
                        "A reviewed source version changed during this job."
                    )
            parameters = dict(step.get("parameters", {}))
            operation = step["operation"]
            groups = ()
            if operation == "grid" and parameters.get("pre_grid_smooth", "none") != "none":
                groups = {bindings[key] for key in ("line", "sensor", "flight") if key in bindings}
            arrays = _read_channels(store, database, bindings.values(), groups)
            arrays = {alias: arrays[name] for alias, name in bindings.items()}
            target = folder / step["id"]
            target.mkdir(exist_ok=False)
            if operation == "grid" and parameters.get("method") == "minimum_curvature":
                from .survey_job_products import MINIMUM_CURVATURE_DEFAULTS

                defaults = dict(MINIMUM_CURVATURE_DEFAULTS)
                if parameters.get("ternary_stretch"):
                    defaults["blanking_distance"] = 500.0
                parameters = {**defaults, **parameters}
            observation_unit = rows_by_name[bindings["value"]]["unit"] if "value" in bindings else ""
            if operation in ("grid", "level", "microlevel") and observation_unit:
                parameters.setdefault("unit", observation_unit)
            if operation == "level" and parameters.get("method") == "variable":
                height_unit = rows_by_name[bindings["height"]]["unit"]
                if height_unit and height_unit.strip().lower() not in ("m", "meter", "metre", "meters", "metres"):
                    raise ValueError("Variable leveling requires observation heights in metres.")
            if operation == "level" and parameters.get("method") != "variable":
                if "crs" not in parameters:
                    from .survey_map import survey_map_channels

                    geometry, _ = survey_map_channels(store, database)
                    if geometry.crs and (geometry.x, geometry.y) == (bindings["x"], bindings["y"]):
                        parameters["crs"] = geometry.crs
                if "height" in bindings:
                    height_unit = rows_by_name[bindings["height"]]["unit"].strip().lower()
                    parameters["advice_height_m"] = height_unit in ("", "m", "meter", "metre", "meters", "metres")
            if operation == "microlevel":
                crossover_rms = microlevel_crossover_rms(rows_by_name, bindings["value"])
                parameters["advice_crossover_rms"] = parameters.get("crossover_rms", crossover_rms)
                if {"maximum_correction", "along_smoothing"} & parameters.keys():
                    parameters.setdefault("crossover_rms", crossover_rms)
            if operation == "filter" and parameters.get("product") == "Tilt" and parameters.get("noise_review") == {}:
                support = completed.get(parameters.get("grid_step"), {}).get("channels", {}).get("value")
                if not support:
                    support = parameters.get("published_grid", {}).get("observation")
                rms = microlevel_crossover_rms(rows_by_name, support)
                parameters["noise_review"] = {"crossover_rms": rms}
            if operation == "grid" and parameters.get("pre_grid_smooth", "none") != "none":
                from .survey_job_radiometry import check_radiometry_units

                check_radiometry_units("grid", {"time": rows_by_name[bindings["time"]]["unit"]})
                parameters.setdefault("smooth_samples", 5)
                parameters.setdefault("smooth_gap_seconds", 2)
                parameters.setdefault("smooth_gap_m", 150)
                parameters["smooth_edge_mode"] = "reflect"
                if parameters["pre_grid_smooth"] == "savitzky_golay":
                    parameters["smooth_polynomial_order"] = 2
            if operation in GRAVITY_STEPS:
                from .survey_job_gravity import check_gravity_units

                check_gravity_units({
                    role: rows_by_name[name]["unit"] for role, name in bindings.items()
                })
            if operation in RADIOMETRY_STEPS:
                from .survey_job_radiometry import check_radiometry_units

                check_radiometry_units(operation, {
                    role: rows_by_name[name]["unit"] for role, name in bindings.items()
                })
            if operation == "filter":
                algorithm = parameters.get("algorithm_id", "").split(":")[-1]
                product_id = LEGACY_MAG_PRODUCTS.get(algorithm, algorithm)
                if product_id in POTENTIAL_FIELD_PRODUCTS:
                    upstream = completed[parameters["grid_step"]]["details"].get("unit")
                    order = POTENTIAL_FIELD_PRODUCTS[product_id][1]
                    if algorithm in {"derivative_easting", "derivative_northing"}:
                        order = int(parameters.get("filter_parameters", {}).get("ORDER") or order)
                    parameters["unit"] = potential_field_unit(upstream, order)
                elif algorithm in GRAVITY_FILTERS:
                    upstream = completed[parameters["grid_step"]]["details"].get("unit")
                    derivative = re.fullmatch(r"mgal/m(\d*)", (upstream or "").casefold())
                    if upstream and upstream.casefold() != "mgal" and not derivative:
                        raise ValueError("Gravity filters require an upstream grid in mGal or gravity derivative units.")
                    order = GRAVITY_FILTERS[algorithm]
                    if order is None:
                        parameters["unit"] = "degrees"
                    else:
                        previous_order = int(derivative[1] or 1) if derivative else 0
                        total_order = previous_order + order
                        parameters["unit"] = {0: "mGal", 1: "mGal/m"}.get(total_order, f"mGal/m{total_order}")
            run.write("INFO", f"{step['id']}: {operation}")
            dependencies = [ref[1:].split(".", 1)[0] for ref in step["channels"].values()
                            if ref.startswith("@")]
            if parameters.get("grid_step"):
                dependencies.append(parameters["grid_step"])
            ancestors = {item["id"]: item for parent in dependencies for item in lineage[parent]}
            kind = "grid" if operation == "grid" else "filter" if operation == "filter" else (
                "inversion" if operation.startswith("invert") else "job")
            timeline_step = history.step(
                kind, operation.replace("_", " "), parameters.get("algorithm_id", "terraworkbench:survey_job"),
                inputs=[{"name": name} for name in bindings.values()],
                parameters=parameters.get("filter_parameters", parameters), **run.fields(),
            )
            with history.job_scope(source_history, list(ancestors.values()), timeline_step, full_paths):
                outputs, units, details = _execute(
                    operation,
                    arrays,
                    parameters,
                    store=store,
                    database=database,
                    folder=target,
                    completed=completed,
                    canceled=canceled,
                    grid_filter_runner=grid_filter_runner,
                    date_channel=bindings.get("date"),
                )
            lineage[step["id"]] = [*ancestors.values(), timeline_step]
            if details.get("model"):
                model_path = store._path(details["model"])
                model_history = history.document({"name": model_path.name, "kind": "inversion"},
                                                 lineage[step["id"]], parents=[source_history],
                                                 full_paths=full_paths)
                history.write_sidecar(model_path, model_history)
            if "value" in units:
                details["unit"] = units["value"]
            for station in (
                step.get("parameters", {}).get("base", {}).get("stations", [])
            ):
                current_base = {
                    c["name"]: c["version_id"]
                    for c in store.channels(station["database_id"])
                }
                if any(current_base.get(n) != v for n, v in station["inputs"].items()):
                    raise ValueError(
                        "Base station changed during processing; no channels published."
                    )
            rows = store.channels(database, include_archived=True)
            used = {name for row in rows for name in (row["name"], row.get("display_name", row["name"]))}
            display = {row["name"]: row.get("display_name", row["name"]) for row in rows}
            public_bindings = {key: display.get(name, name) for key, name in bindings.items()}
            # Follow recipe lineage before collision counters; existing input names stay intact.
            for alias, reference in step["channels"].items():
                if reference.startswith("@"):
                    parent, key = reference[1:].split(".")
                    public_bindings[alias] = output_stems[parent][key]
            if "value" not in public_bindings and step.get("parameters", {}).get("grid_step"):
                parent = completed[step["parameters"]["grid_step"]]["channels"].get("value")
                public_bindings["value"] = output_stems[step["parameters"]["grid_step"]].get("value", display.get(parent, parent or "survey"))
            output_stems[step["id"]] = {
                key: _readable_output_name(step["operation"], key, public_bindings,
                                           step.get("parameters")) for key in outputs}
            names = {key: _unique_channel_name(stem, used)
                     for key, stem in output_stems[step["id"]].items()}
            reused = {}
            if step["operation"] == "segments":
                from .survey_map import survey_map_channels

                geometry, _ = survey_map_channels(store, database)
                candidates = list(dict.fromkeys([geometry.line, "line"] + [
                    row["name"] for row in rows
                    if json.loads(row["provenance"]).get("step", {}).get("operation") == "segments"]))
                for candidate in candidates:
                    if candidate not in display:
                        continue
                    original = read_channels(store, database, [candidate])[candidate]
                    if np.array_equal(original, outputs["line"]):
                        names["line"] = candidate
                        reused[candidate] = next(row["version_id"] for row in rows if row["name"] == candidate)
                        break
            new_outputs = {key: value for key, value in outputs.items() if names[key] not in reused}
            published = store.publish_channels(
                database,
                {names[k]: v for k, v in new_outputs.items()},
                units={names[k]: units[k] for k in new_outputs},
                inputs=expected,
                provenance={
                    "operation": "survey_job_step",
                    "job": run_id,
                    "run_id": run_id,
                    "log": run.relative,
                    "bindings": bindings,
                    "job_outputs": names,
                    "step": step,
                    "details": details,
                },
                canceled=canceled,
            ) if new_outputs else {"outputs": {}}
            published["outputs"].update(reused)
            if step["operation"] == "segments":
                from .survey_map import survey_map_channels

                geometry, _ = survey_map_channels(store, database)
                if geometry.x and geometry.y and geometry.crs:
                    store.configure_geometry(
                        database,
                        geometry.x,
                        geometry.y,
                        geometry.crs,
                        line=names["line"],
                    )
            entry = {
                "id": step["id"],
                "operation": step["operation"],
                "started": timeline_step["started"],
                "finished": history.now(),
                "channels": names,
                "versions": published,
                "details": details,
            }
            completed[step["id"]] = entry
            record["steps"].append(entry)
            save()
        record["state"] = "complete"
        save()
        store.record_processing_result(
            database,
            {"algorithm": "terraworkbench:survey_job", "plan": plan},
            {"JOB": (folder / "job.json").relative_to(store.root).as_posix()},
            run_id=run_id, log=run.relative,
        )
        if progress:
            progress(1.0, "complete")
        run.write("END", "Survey job")
        return record, folder / "job.json"
    except BaseException as error:
        record.update(
            state="canceled" if isinstance(error, InterruptedError) else "failed",
            error=str(error),
        )
        save()
        run.write("FAILED", str(error))
        raise
