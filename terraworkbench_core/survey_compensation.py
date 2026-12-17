"""Sensor-scoped UAV models and diagnostics; delegates every fit to the solver.

TL coefficients contain structural gauge freedoms. Report the identifiable
subspace condition separately from the full design condition, never RMS alone.
"""

import hashlib
import json

import numpy as np

from . import magnetic_compensation as solver
from .geomagnetism import survey_calendar_day
from .survey_calibration import load_calibration


def normalize_sensor_layout(frame, mappings):
    """Expand an explicitly mapped wide table, retaining source row and channels.

    mappings: sensor ID -> {canonical output: input channel}; shared navigation
    channels are retained. Long tables already use the G04 sensor role.
    """
    import pandas as pd

    if not mappings or any(n in frame for n in ("sensor_id", "source_row")):
        raise ValueError("Provide sensor mappings and unused sensor_id/source_row names.")
    outputs = {tuple(sorted(m)) for m in mappings.values()}
    if len(outputs) != 1 or not all(mappings.values()):
        raise ValueError("Every sensor needs the same explicit output channel mapping.")
    parts = []
    for sensor, mapping in mappings.items():
        if not str(sensor).strip() or set(mapping.values()) - set(frame):
            raise ValueError("Missing sensor identity or mapped source channel.")
        part = frame.copy()
        for output, source in mapping.items():
            if output in frame and output != source:
                raise ValueError("Mapped output would overwrite a source channel: " + output)
            part[output] = frame[source]
        part["sensor_id"] = str(sensor)
        part["source_row"] = np.arange(len(frame), dtype=np.int64)
        parts.append(part)
    return pd.concat(parts, ignore_index=True)


def fit_compensation(frame, *, method, magnetic_column, vector_columns,
                     time_column, reference_field_nt, low_gradient_confirmed,
                     max_gap_seconds, ridge=1e-6, canceled=None):
    """Fit one explicitly selected sensor/date with an independent reference."""
    time = np.asarray(frame[time_column], float)
    finite_time = time[np.isfinite(time)]
    if (not len(finite_time) or np.any(np.diff(finite_time) <= 0)
            or not np.isfinite(max_gap_seconds) or max_gap_seconds <= 0):
        raise ValueError("Normalize the sensor clock to ordered unique seconds and declare a positive gap.")
    common = dict(vector_columns=vector_columns, reference_field_nt=reference_field_nt,
                  low_gradient_confirmed=low_gradient_confirmed, canceled=canceled)
    if method == "tolles_lawson":
        model = solver.calibrate_tolles_lawson(
            frame, magnetic_column=magnetic_column, time_column=time_column,
            max_gap_seconds=max_gap_seconds, ridge=ridge, **common)
        design = solver.tolles_lawson_design(
            frame, vector_columns=vector_columns, time_column=time_column,
            max_gap_seconds=max_gap_seconds, canceled=canceled)
        valid = np.isfinite(design).all(axis=1) & np.isfinite(np.asarray(frame[magnetic_column], float))
        centered = design[valid] - design[valid].mean(axis=0)
        scale = np.std(centered, axis=0)
        scale[scale < 1e-12] = 1
        singular = np.linalg.svd(centered / scale, compute_uv=False)
        tolerance = singular[0] * max(centered.shape) * np.finfo(float).eps
        nonzero = singular[singular > tolerance]
        condition = float(nonzero[0] / nonzero[-1])
        diagnostics = {"rank": len(nonzero), "terms": 18,
                       "identifiable_condition": condition,
                       "full_condition": float(singular[0] / singular[-1]) if singular[-1] > 0 else None,
                       "singular_values": singular.tolist(),
                       "term_std": np.std(centered, axis=0).tolist(),
                       "gauge": "Only identifiable coefficient combinations are constrained; retained mean is not a fitted DC."}
        after, _ = solver.apply_tolles_lawson(
            frame, model, magnetic_column=magnetic_column, vector_columns=vector_columns,
            time_column=time_column, max_gap_seconds=max_gap_seconds, canceled=canceled)
    elif method == "vector_norm":
        calibration = frame.copy()
        calibration.loc[~np.isfinite(np.asarray(frame[magnetic_column], float)), list(vector_columns)] = np.nan
        model = solver.calibrate_vector(calibration, **common)
        b = calibration[list(vector_columns)].to_numpy(dtype=float)
        valid = np.isfinite(b).all(axis=1)
        eig = np.linalg.eigvalsh(np.cov(b[valid].T))
        condition = float(eig[-1] / eig[0])
        diagnostics = {"orientation_eigenvalues": eig.tolist(),
                       "identifiable_condition": condition,
                       "orientation_identified": False}
        after, _ = solver.apply_vector_calibration(
            frame, model, magnetic_column=magnetic_column, vector_columns=vector_columns, canceled=canceled)
    else:
        raise ValueError("Select tolles_lawson or vector_norm.")
    reference = solver._reference(reference_field_nt, len(frame))
    before = np.asarray(frame[magnetic_column], float)
    corrected = after[magnetic_column].to_numpy(dtype=float)
    comparable = valid & np.isfinite(before) & np.isfinite(corrected)
    if not comparable.any():
        raise ValueError("No comparable calibration observations.")
    diagnostics.update(
        review_required=True, validated=False,
        warning="RMS reduction does not validate a calibration; review excitation, reference and geometry.",
        time_range_seconds=[float(finite_time.min()), float(finite_time.max())],
        field_range_nt=[float(np.nanmin(before[comparable])), float(np.nanmax(before[comparable]))],
        vector_range_nt=[[float(frame[c].min()), float(frame[c].max())] for c in vector_columns],
        rms_before=float(np.sqrt(np.mean((before[comparable]-reference[comparable])**2))),
        rms_after=float(np.sqrt(np.mean((corrected[comparable]-reference[comparable])**2))),
        mean_before=float(np.mean(before[comparable])), mean_after=float(np.mean(corrected[comparable])),
        std_before=float(np.std(before[comparable])), std_after=float(np.std(corrected[comparable])),
        maximum_gap_seconds=float(max_gap_seconds),
        gaps=int(np.sum(np.diff(finite_time) > max_gap_seconds)),
    )
    result = {"kind": "compensation", "model": model, "samples": int(comparable.sum()),
              "diagnostics": diagnostics, "used_positions": np.flatnonzero(comparable).tolist()}
    return result, corrected


def apply_compensation(arrays, parameters, store, canceled=None):
    """Apply immutable accepted models independently to every sensor/date group."""
    import pandas as pd

    n = len(arrays["value"])
    sensors = arrays.get("sensor", np.full(n, parameters.get("sensor", "")))
    dates = arrays.get("date", np.full(n, parameters.get("date", "")))
    groups = {}
    for i, (sensor, day) in enumerate(zip(sensors, dates)):
        if sensor is None or not str(sensor).strip() or str(sensor) == "nan":
            raise ValueError("Every observation needs an explicit sensor identity.")
        groups.setdefault((str(sensor), survey_calendar_day(day).isoformat()), []).append(i)
    records = {}
    for relative in parameters.get("calibrations", []):
        path = store._path(relative)
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if parameters.get("calibration_hashes", {}).get(relative) != digest:
            raise ValueError("Calibration changed since recipe review.")
        header = json.loads(path.read_text(encoding="utf-8"))
        record = load_calibration(path, sensor=header["sensor"], date=header["date"])
        key = record["sensor"], record["date"]
        if record["result"]["kind"] != "compensation" or key in records:
            raise ValueError("Select exactly one compensation model per sensor/date.")
        records[key] = record
    missing = set(groups) - set(records)
    if missing:
        raise ValueError("Accepted compensation calibration missing for sensor/date: " + str(sorted(missing)))
    out = np.full(n, np.nan)
    reports = []
    for key, ids in groups.items():
        solver._check(canceled)
        ids = np.asarray(ids)
        frame = pd.DataFrame({k: np.asarray(v)[ids] for k, v in arrays.items()})
        # Databases are often stored by line. Restore acquisition order first.
        order = np.argsort(frame["time"].to_numpy(dtype=float), kind="stable")
        ids, frame = ids[order], frame.iloc[order].reset_index(drop=True)
        t = frame["time"].to_numpy(dtype=float)
        if not np.isfinite(t).all() or np.any(np.diff(t) <= 0):
            raise ValueError("Normalize each sensor/date clock to unique increasing seconds first.")
        model = records[key]["result"]["model"]
        common = dict(magnetic_column="value", vector_columns=["bx", "by", "bz"], canceled=canceled)
        if model["method"] == "tolles_lawson":
            corrected, report = solver.apply_tolles_lawson(
                frame, model, time_column="time", max_gap_seconds=parameters["max_gap_seconds"], **common)
        else:
            corrected, report = solver.apply_vector_calibration(frame, model, **common)
        values = corrected["value"].to_numpy(dtype=float)
        out[ids] = values
        valid = np.isfinite(values) & np.isfinite(frame["value"].to_numpy(dtype=float))
        reports.append({"sensor": key[0], "date": key[1], "record": records[key]["id"],
                        "diagnostics": records[key]["result"]["diagnostics"],
                        "std_before": float(np.std(frame["value"].to_numpy()[valid])) if valid.any() else None,
                        "std_after": float(np.std(values[valid])) if valid.any() else None,
                        **report})
    return {"value": out, "removed": np.asarray(arrays["value"], float)-out}, {"value": "nT", "removed": "nT"}, {"groups": reports}


def sensor_gradient(arrays, *, sensor_a, sensor_b, crs, minimum_baseline=0.01, date=None):
    """Signed finite difference B-A along A->B, placed on A rows; no pairing across dates.

    Time is exact normalized seconds. Coordinates must be sensor positions, not
    the same GNSS antenna copied to both sensors. This is not a vector gradient.
    """
    from pyproj import CRS

    reference = CRS.from_user_input(crs)
    if (not reference.is_projected or any(a.unit_conversion_factor != 1 for a in reference.axis_info)
            or not np.isfinite(minimum_baseline) or minimum_baseline <= 0
            or not sensor_a or not sensor_b or sensor_a == sensor_b):
        raise ValueError("Gradient requires distinct sensors, projected metre coordinates and a positive baseline.")
    n = len(arrays["value"])
    values = np.asarray(arrays["value"], float)
    xyz = np.column_stack([np.asarray(arrays[k], float) for k in ("x", "y", "height")])
    time = np.asarray(arrays["time"], float)
    groups = {sensor_a: {}, sensor_b: {}}
    dates = arrays.get("date", np.full(n, date))
    for i, (sensor, day) in enumerate(zip(arrays["sensor"], dates)):
        if str(sensor) not in groups or not np.isfinite(time[i]):
            continue
        key = survey_calendar_day(day).isoformat(), float(time[i])
        if key in groups[str(sensor)]:
            raise ValueError("Ambiguous sensor/date/time pairing; select one flight with unique sensor timestamps.")
        groups[str(sensor)][key] = i
    gradient, baseline = np.full(n, np.nan), np.full(n, np.nan)
    pairs = 0
    for key in groups[sensor_a].keys() & groups[sensor_b].keys():
        i, j = groups[sensor_a][key], groups[sensor_b][key]
        length = np.linalg.norm(xyz[j] - xyz[i])
        if np.isfinite(length) and length >= minimum_baseline and np.isfinite(values[[i, j]]).all():
            gradient[i], baseline[i] = (values[j]-values[i])/length, length
            pairs += 1
    if not pairs:
        raise ValueError("No synchronized sensor pairs with a finite nonzero metric baseline.")
    return {"value": gradient, "baseline": baseline}, {"value": "nT/m", "baseline": "m"}, {
        "pairs": pairs, "sensor_a": sensor_a, "sensor_b": sensor_b,
        "convention": "(field_B-field_A)/distance along A to B; located on A rows; finite difference, not full gradient vector",
        "unpaired_policy": "null; no interpolation", "crs": crs}
