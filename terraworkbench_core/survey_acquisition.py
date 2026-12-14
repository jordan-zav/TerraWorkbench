"""Acquisition preparation independent of QGIS."""

from bisect import bisect_right
from datetime import datetime, timedelta, timezone
import math
import os
from pathlib import Path
import re

import numpy as np

from .geomagnetism import survey_calendar_day

# IERS leap-seconds.list. Effective UTC midnights after the GPS epoch.
_NTP_TO_POSIX = 2208988800
_LEAPS = tuple(
    value - _NTP_TO_POSIX
    for value in (
        2571782400,
        2603318400,
        2634854400,
        2698012800,
        2776982400,
        2840140800,
        2871676800,
        2918937600,
        2950473600,
        2982009600,
        3029443200,
        3076704000,
        3124137600,
        3345062400,
        3439756800,
        3550089600,
        3644697600,
        3692217600,
    )
)
_GPS_EPOCH = 315964800
_VALID_UNTIL = 1798761600  # 2027-01-01 00:00 UTC, exclusive.
_LEAP_LABEL = re.compile(r"(T23:59:)60(\.\d+)?(?:Z|\+00:00)?$")


def normalize_survey_clock(values, scale, *, unit="s", dates=None):
    """Return continuous seconds since the GPS epoch, retaining leap labels and nulls."""
    if scale not in ("GPS", "UTC", "POSIX") or unit not in ("s", "ms"):
        raise ValueError("Choose GPS, UTC or POSIX and seconds or milliseconds.")
    if dates is not None and len(dates) != len(values):
        raise ValueError("Date and clock channels must be aligned.")
    output = np.full(len(values), np.nan)
    factor = 0.001 if unit == "ms" else 1.0
    for index, value in enumerate(values):
        if value is None:
            continue
        try:
            try:
                seconds = float(value) * factor
            except (ValueError, TypeError):
                seconds = None
            if seconds is not None and math.isnan(seconds):
                continue
            if seconds is not None and not math.isfinite(seconds):
                raise ValueError("Clock value is not finite.")
            if seconds is not None and scale == "GPS":
                gps = seconds
            else:
                leap_second = False
                if seconds is None:
                    if scale == "POSIX":
                        raise ValueError("POSIX requires numerical epoch seconds.")
                    label = str(value).strip().replace("/", "-").replace(" ", "T", 1)
                    day_carry = 0
                    if re.match(r"^\d\d:", label) and dates is not None:
                        if dates[index] is None:
                            continue
                        if scale == "GPS":
                            day_carry, hour = divmod(int(label[:2]), 24)
                            label = f"{hour:02d}{label[2:]}"
                        label = (
                            f"{survey_calendar_day(dates[index]).isoformat()}T{label}"
                        )
                    if len(label) < 16 or label[10] != "T":
                        raise ValueError(
                            "A calendar timestamp or date with time of day is required."
                        )
                    leap_second = bool(_LEAP_LABEL.search(label))
                    if leap_second:
                        label = _LEAP_LABEL.sub(r"\g<1>59\2+00:00", label)
                    instant = datetime.fromisoformat(label.replace("Z", "+00:00"))
                    instant += timedelta(days=day_carry)
                    if scale == "GPS" and (
                        leap_second
                        or instant.utcoffset()
                        not in (None, timezone.utc.utcoffset(None))
                    ):
                        raise ValueError(
                            "GPS calendar labels require the GPS clock without an offset."
                        )
                    if instant.tzinfo is None:
                        instant = instant.replace(tzinfo=timezone.utc)
                    seconds = instant.timestamp()
                elif scale == "UTC":
                    raise ValueError(
                        "UTC requires a calendar timestamp; use POSIX for epoch values."
                    )
                if leap_second and int(seconds) + 1 not in _LEAPS:
                    raise ValueError("The UTC label is not a known leap second.")
                offset = 0 if scale == "GPS" else bisect_right(_LEAPS, seconds)
                gps = seconds - _GPS_EPOCH + offset + int(leap_second)
            if not 0 <= gps < _VALID_UNTIL - _GPS_EPOCH + len(_LEAPS):
                raise ValueError(
                    "Clock falls outside the validated GPS epoch and leap table range."
                )
            output[index] = gps
        except (OverflowError, ValueError) as error:
            raise ValueError(f"Clock row {index + 1}: {error}") from error
    return output


def segment_survey_track(x, y, seconds, groups, *, max_gap_s, max_turn_deg):
    """Number segments in acquisition order, splitting before the outgoing leg."""
    x, y, seconds = (np.asarray(values, dtype=float) for values in (x, y, seconds))
    if (
        x.ndim != 1
        or y.shape != x.shape
        or seconds.shape != x.shape
        or len(groups) != len(x)
    ):
        raise ValueError("Segment inputs must be aligned one-dimensional channels.")
    if not math.isfinite(max_gap_s) or max_gap_s <= 0 or not 0 < max_turn_deg <= 180:
        raise ValueError(
            "Provide a positive time gap and a turn threshold in (0, 180]."
        )
    output = np.full(x.size, np.nan)
    prior_point = None
    prior_vector = None
    segment = 0
    for i, group in enumerate(groups):
        if not all(math.isfinite(value) for value in (x[i], y[i], seconds[i])):
            prior_point = prior_vector = None
            continue
        split = prior_point is None
        vector = None
        if prior_point is not None:
            gap = seconds[i] - seconds[prior_point]
            split = group != groups[prior_point] or not 0 <= gap <= max_gap_s
            dx, dy = x[i] - x[prior_point], y[i] - y[prior_point]
            if not split and (dx or dy):
                vector = math.degrees(math.atan2(dy, dx))
                if prior_vector is not None:
                    turn = abs((vector - prior_vector + 180) % 360 - 180)
                    split = turn > max_turn_deg
        if split:
            segment += 1
            prior_vector = None
        elif vector is not None:
            prior_vector = vector
        output[i] = segment
        prior_point = i
    return output


def convert_survey_heights(
    height,
    source,
    target,
    *,
    surface=None,
    surface_datum=None,
    x=None,
    y=None,
    horizontal_crs=None,
    orthometric_epsg=None,
):
    """Convert aligned metre heights, requiring a compatible surface or PROJ grid."""
    supported = {"agl", "ellipsoidal", "orthometric"}
    if source not in supported or target not in supported or source == target:
        raise ValueError("Choose two different supported height references.")
    height = np.asarray(height, dtype=float)
    if height.ndim != 1 or np.isinf(height).any():
        raise ValueError("Height must be an aligned one-dimensional metre channel.")
    if "agl" in (source, target):
        absolute = target if source == "agl" else source
        if surface is None or surface_datum != absolute:
            raise ValueError(
                "AGL requires a terrain surface in the absolute height datum."
            )
        surface = np.asarray(surface, dtype=float)
        if surface.shape != height.shape or np.isinf(surface).any():
            raise ValueError(
                "Terrain values must be aligned finite metre heights or nulls."
            )
        result = height + surface if source == "agl" else height - surface
        return result, {"surface_datum": surface_datum}

    from pyproj import CRS, Transformer, datadir
    from pyproj.transformer import TransformerGroup

    if not horizontal_crs or not orthometric_epsg:
        raise ValueError(
            "Specify the horizontal CRS and the orthometric vertical EPSG code."
        )
    vertical = CRS.from_epsg(orthometric_epsg)
    if not vertical.is_vertical or vertical.axis_info[0].unit_conversion_factor != 1.0:
        raise ValueError("The orthometric CRS must be a vertical EPSG datum in metres.")
    x, y = (np.asarray(value, dtype=float) for value in (x, y))
    if x.shape != height.shape or y.shape != height.shape:
        raise ValueError("Heights and horizontal coordinates must be aligned.")
    valid = np.isfinite(height) & np.isfinite(x) & np.isfinite(y)
    if not valid.any():
        raise ValueError("Provide finite paired positions and heights.")
    horizontal = Transformer.from_crs(
        horizontal_crs, "EPSG:4326", always_xy=True, allow_ballpark=False
    )
    lon, lat = horizontal.transform(x[valid], y[valid], errcheck=True)
    compound = f"EPSG:4326+{orthometric_epsg}"
    pair = (
        ("EPSG:4979", compound) if source == "ellipsoidal" else (compound, "EPSG:4979")
    )
    group = TransformerGroup(*pair, always_xy=True, allow_ballpark=False)
    missing = sorted(
        {
            grid.short_name
            for operation in group.unavailable_operations
            for grid in operation.grids
            if not grid.available
        }
    )
    if not group.best_available or not group.transformers:
        raise ValueError(
            "Required PROJ geoid grid is unavailable: "
            + (", ".join(missing) or compound)
        )
    operation = group.transformers[0]
    grids = [grid for step in operation.operations for grid in step.grids]
    if not grids or any(not grid.available for grid in grids):
        raise ValueError("The selected PROJ operation lacks an available geoid grid.")
    directories = [
        *datadir.get_data_dir().split(os.pathsep),
        datadir.get_user_data_dir(),
    ]
    absent = [
        grid.short_name
        for grid in grids
        if not any(
            (Path(directory) / grid.short_name).is_file() for directory in directories
        )
    ]
    if absent:
        raise ValueError(
            "Required local PROJ geoid grid is unavailable: " + ", ".join(absent)
        )
    result = np.full(height.shape, np.nan)
    result[valid] = operation.transform(lon, lat, height[valid], errcheck=True)[2]
    if not np.isfinite(result[valid]).all():
        raise ValueError(
            "The PROJ geoid grid does not cover all finite survey positions."
        )
    return result, {
        "vertical_crs": vertical.to_string(),
        "pipeline": operation.definition,
        "grids": [grid.short_name for grid in grids],
    }
