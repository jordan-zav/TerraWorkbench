"""Reviewed acquisition calibrations, separate from exploratory scenarios.

No host imports. Lag is seconds in input(t + lag); headings are degrees
clockwise from true north and the fitted additive correction is c*cos + s*sin.
"""

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import uuid

import numpy as np

from .preprocessing import estimate_time_lag


def validate_base_clock(
    survey_time, base_time, *, survey_clock, base_clock, maximum_gap_seconds=None
):
    """Reject incompatible clocks, uncovered endpoints and interior base gaps."""
    if survey_clock != base_clock or survey_clock != "GPS_SECONDS_1980":
        raise ValueError(
            "Base and survey require the same normalized GPS_SECONDS_1980 clock; normalize both clocks first."
        )
    survey = np.asarray(survey_time, dtype=float)
    base = np.asarray(base_time, dtype=float)
    survey = survey[np.isfinite(survey)]
    if (
        not survey.size
        or base.ndim != 1
        or len(base) < 2
        or not np.isfinite(base).all()
        or np.any(np.diff(base) <= 0)
    ):
        raise ValueError(
            "Base timestamps must be finite, unique and strictly increasing."
        )
    if survey.min() < base[0] or survey.max() > base[-1]:
        raise ValueError(
            f"Base lacks temporal coverage: survey [{survey.min()}, {survey.max()}], base [{base[0]}, {base[-1]}]. No extrapolation or automatic clock offset is allowed."
        )
    if maximum_gap_seconds is not None:
        if not np.isfinite(maximum_gap_seconds) or maximum_gap_seconds <= 0:
            raise ValueError("Maximum base gap must be positive seconds.")
        intervals = np.searchsorted(base, survey, side="right") - 1
        intervals = np.clip(intervals, 0, len(base) - 2)
        exact = np.isin(survey, base)
        if np.any((np.diff(base)[intervals] > maximum_gap_seconds) & ~exact):
            raise ValueError(
                "Base has an interior temporal gap covering survey observations."
            )
    return {
        "clock": survey_clock,
        "survey_start": float(survey.min()),
        "survey_stop": float(survey.max()),
        "base_start": float(base[0]),
        "base_stop": float(base[-1]),
        "maximum_gap_seconds": maximum_gap_seconds,
    }


def fit_heading(observed, reference, azimuth_degrees):
    """Fit additive first harmonics, retaining a separate nuisance DC offset."""
    observed, reference, azimuth = map(
        lambda a: np.asarray(a, dtype=float), (observed, reference, azimuth_degrees)
    )
    if (
        observed.ndim != 1
        or observed.shape != reference.shape
        or observed.shape != azimuth.shape
    ):
        raise ValueError("Heading calibration channels must be row aligned.")
    valid = np.isfinite(observed) & np.isfinite(reference) & np.isfinite(azimuth)
    if valid.sum() < 6:
        raise ValueError(
            "Heading needs at least six finite reviewed calibration samples."
        )
    angle = np.deg2rad(azimuth[valid])
    design = np.column_stack((np.ones(len(angle)), np.cos(angle), np.sin(angle)))
    coefficients, _, rank, _ = np.linalg.lstsq(
        design, reference[valid] - observed[valid], rcond=None
    )
    condition = float(np.linalg.cond(design))
    if rank != 3 or not np.isfinite(condition) or condition > 100:
        raise ValueError(
            "Heading directions do not constrain both harmonics; select calibration passes with adequate directional coverage."
        )
    correction = coefficients[1] * np.cos(angle) + coefficients[2] * np.sin(angle)
    before = observed[valid] - reference[valid]
    after = before + correction
    return {
        "kind": "heading",
        "heading_cosine": float(coefficients[1]),
        "heading_sine": float(coefficients[2]),
        "nuisance_offset": float(coefficients[0]),
        "condition": condition,
        "samples": int(valid.sum()),
        "rms_before": float(np.sqrt(np.mean(before**2))),
        "rms_after": float(np.sqrt(np.mean(after**2))),
        "convention": "add c*cos(azimuth)+s*sin(azimuth); clockwise degrees from true north; DC not applied",
    }


def fit_lag(time, observed, reference, *, maximum_lag, lag_step, maximum_gap_seconds):
    """Calibrate a single contiguous reviewed pass; never interpolate a gap."""
    time, observed, reference = map(
        lambda a: np.asarray(a, dtype=float), (time, observed, reference)
    )
    if time.ndim != 1 or time.shape != observed.shape or time.shape != reference.shape:
        raise ValueError("Lag calibration channels must be row aligned.")
    if (
        not np.isfinite([maximum_lag, lag_step, maximum_gap_seconds]).all()
        or maximum_lag <= 0
        or lag_step <= 0
        or maximum_gap_seconds <= 0
        or 2 * maximum_lag / lag_step > 10000
    ):
        raise ValueError("Provide a finite bounded lag search and positive time gap.")
    if (
        len(time) < 6
        or not all(np.isfinite(v).all() for v in (time, observed, reference))
        or np.any(np.diff(time) <= 0)
        or np.any(np.diff(time) > maximum_gap_seconds)
    ):
        raise ValueError(
            "Select one ordered contiguous calibration pass without clock gaps."
        )
    result = estimate_time_lag(
        time, observed, time, reference, maximum_lag=maximum_lag, lag_step=lag_step
    )
    if abs(result["lag"]) >= maximum_lag - lag_step / 2:
        raise ValueError(
            "Lag optimum is at the search boundary; review reference and search extent."
        )
    if result["correlation"] <= 0:
        raise ValueError(
            "The lag reference has opposite polarity; review the declared reference."
        )
    shifted = np.interp(time + result["lag"], time, observed, left=np.nan, right=np.nan)
    valid = np.isfinite(shifted) & np.isfinite(observed) & np.isfinite(reference)
    if valid.sum() < 6:
        raise ValueError("Lag leaves fewer than six comparable samples.")
    return {
        "kind": "lag",
        "lag_seconds": result["lag"],
        "correlation": result["correlation"],
        "samples": int(valid.sum()),
        "rms_before": float(
            np.sqrt(np.mean((observed[valid] - reference[valid]) ** 2))
        ),
        "rms_after": float(np.sqrt(np.mean((shifted[valid] - reference[valid]) ** 2))),
        "maximum_lag": maximum_lag,
        "lag_step": lag_step,
        "maximum_gap_seconds": maximum_gap_seconds,
        "convention": "positive delay: response occurs late; corrected(t)=input(t+lag); no extrapolation",
    }


def true_heading(azimuth, x, y, crs):
    """Convert grid clockwise azimuth using the shared velocity-rotation rule."""
    from pyproj import CRS, Proj, Transformer
    from .survey_corrections import rotate_grid_velocity_to_true, azimuth_from_velocity

    source = CRS.from_user_input(crs)
    if not source.is_projected:
        raise ValueError("Grid headings require an explicitly projected CRS.")
    longitude, latitude = Transformer.from_crs(
        source, "EPSG:4326", always_xy=True
    ).transform(x, y)
    convergence = np.asarray(
        Proj(source).get_factors(longitude, latitude).meridian_convergence
    )
    angle = np.deg2rad(np.asarray(azimuth, dtype=float))
    east, north = rotate_grid_velocity_to_true(
        np.sin(angle), np.cos(angle), convergence
    )
    return azimuth_from_velocity(east, north)


def save_calibration(
    workspace,
    result,
    *,
    sensor,
    date,
    row_ids,
    inputs,
    reference,
    accepted=False,
    unit="nT",
):
    """Write an immutable reviewed record, or a separate unaccepted scenario."""
    from .geomagnetism import survey_calendar_day

    if (
        not sensor
        or not reference
        or not inputs
        or result.get("kind") not in ("lag", "heading", "compensation")
    ):
        raise ValueError(
            "Calibration needs sensor, date, reference and exact source versions."
        )
    if not isinstance(unit, str) or not unit.strip():
        raise ValueError("Calibration requires an explicitly declared field unit.")
    day = survey_calendar_day(date).isoformat()
    rows = np.asarray(row_ids)
    if (
        rows.ndim != 1
        or len(rows) < result["samples"]
        or not np.issubdtype(rows.dtype, np.integer)
        or np.any(rows < 0)
        or len(np.unique(rows)) != len(rows)
    ):
        raise ValueError("Record the unique original rows used in calibration.")
    record = {
        "schema": "terraworkbench-acquisition-calibration",
        "version": 1,
        "id": uuid.uuid4().hex,
        "created": datetime.now(timezone.utc).isoformat(),
        "status": "calibrated" if accepted else "scenario",
        "sensor": str(sensor),
        "date": day,
        "unit": unit,
        "reference": str(reference),
        "input_versions": dict(inputs),
        "row_ids": rows.tolist(),
        "row_ids_sha256": hashlib.sha256(rows.astype("<i8").tobytes()).hexdigest(),
        "result": result,
    }
    encoded = json.dumps(record, allow_nan=False, ensure_ascii=False, indent=2)
    folder = Path(workspace) / ("calibrations" if accepted else "scenarios")
    folder.mkdir(exist_ok=True)
    path = folder / (record["id"] + ".json")
    with path.open("x", encoding="utf-8") as stream:
        stream.write(encoded)
    return path


def load_calibration(path, *, sensor, date, unit="nT"):
    """Load accepted sensor/date coefficients, validating source-row identity."""
    from .geomagnetism import survey_calendar_day

    record = json.loads(Path(path).read_text(encoding="utf-8"))
    if (
        record.get("schema") != "terraworkbench-acquisition-calibration"
        or record.get("version") != 1
        or record.get("status") != "calibrated"
        or record.get("sensor") != str(sensor)
        or record.get("unit") != unit
        or record.get("date") != survey_calendar_day(date).isoformat()
    ):
        raise ValueError(
            "Use an accepted calibration for the same sensor and acquisition date; scenarios are not calibrations."
        )
    rows = np.asarray(record.get("row_ids", []))
    if (
        rows.ndim != 1
        or not np.issubdtype(rows.dtype, np.integer)
        or len(rows) < record.get("result", {}).get("samples", 6)
        or np.any(rows < 0)
        or len(np.unique(rows)) != len(rows)
        or hashlib.sha256(rows.astype("<i8").tobytes()).hexdigest()
        != record.get("row_ids_sha256")
        or record.get("result", {}).get("kind") not in ("lag", "heading", "compensation")
        or not record.get("input_versions")
    ):
        raise ValueError("Calibration source-row provenance is invalid.")
    return record
