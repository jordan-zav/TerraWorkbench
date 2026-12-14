"""IGRF on geodetic longitude/latitude and height in km, returning ENU nT.

ppigrf is optional and loaded at execution. Dates outside the packaged SHC
epochs are rejected, not silently extrapolated. No vertical datum is inferred.
"""

from datetime import date, datetime, timezone
import hashlib
import inspect
from importlib.metadata import version
from pathlib import Path

import numpy as np

from ._array_contract import as_array
from ._calibration import integer_budget
from .preprocessing import magnetic_elements


def igrf_field(
    longitude,
    latitude,
    altitude_km,
    date,
    *,
    chunk_size=2048,
    max_points=10_000_000,
    canceled=None,
):
    """One UTC survey date; finite aligned 1-D positions, east-positive degrees.

    Height is ppigrf's geodetic height convention in km, not orthometric/AGL
    automatically corrected. Longitude must lie in [-180,180], latitude in
    [-90,90]. Cancellation is checked between chunks; outputs are not files.
    Model coefficient hash and epochs describe the actual installed SHC file.
    """
    integer_budget(chunk_size, "Chunk size")
    integer_budget(max_points, "Maximum points")
    lon, lat, height = (
        as_array(value, float) for value in (longitude, latitude, altitude_km)
    )
    if (
        lon.ndim != 1
        or lat.shape != lon.shape
        or height.shape != lon.shape
        or not 0 < lon.size <= max_points
    ):
        raise ValueError(
            "IGRF requires aligned nonempty 1-D longitude, latitude and height within the point budget"
        )
    if (
        not all(np.isfinite(value).all() for value in (lon, lat, height))
        or np.any(abs(lon) > 180)
        or np.any(abs(lat) > 90)
    ):
        raise ValueError(
            "Finite geodetic coordinates in degrees and height in km are required"
        )
    if isinstance(date, str):
        date = datetime.fromisoformat(date.replace("Z", "+00:00"))
    if not isinstance(date, datetime):
        raise ValueError("A single ISO survey date or datetime is required")
    if date.tzinfo is not None:
        date = date.astimezone(timezone.utc).replace(tzinfo=None)
    if canceled is not None and canceled():
        raise RuntimeError("IGRF canceled")
    import ppigrf

    coefficients = Path(inspect.signature(ppigrf.igrf).parameters["coeff_fn"].default)
    with coefficients.open("rb") as stream:
        raw = stream.read(1024**2 + 1)
    if len(raw) > 1024**2:
        raise ValueError("IGRF coefficient file exceeds 1 MiB")
    header = next(
        line
        for line in raw.decode("utf-8-sig").splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ).split()
    if len(header) < 7:
        raise ValueError("SHC epoch metadata is unavailable")
    start, end = map(float, header[-2:])
    year_start = datetime(date.year, 1, 1)
    year_end = datetime(date.year + 1, 1, 1)
    decimal_year = (
        date.year
        + (date - year_start).total_seconds() / (year_end - year_start).total_seconds()
    )
    if not np.isfinite([start, end]).all() or not start <= decimal_year <= end:
        raise ValueError(
            f"Survey date is outside coefficient epochs {start:g} to {end:g}"
        )
    components = np.empty((3, lon.size))
    for first in range(0, lon.size, chunk_size):
        if canceled is not None and canceled():
            raise RuntimeError("IGRF canceled")
        last = min(first + chunk_size, lon.size)
        response = ppigrf.igrf(
            lon[first:last], lat[first:last], height[first:last], date
        )
        arrays = [as_array(value, float).reshape(-1) for value in response]
        if len(arrays) != 3 or any(
            value.size != last - first or not np.isfinite(value).all()
            for value in arrays
        ):
            raise ValueError("IGRF returned invalid or unsupported component shapes")
        components[:, first:last] = arrays
    if canceled is not None and canceled():
        raise RuntimeError("IGRF canceled")
    total, horizontal, declination, inclination = magnetic_elements(*components)
    return dict(
        engine="ppigrf",
        engine_version=version("ppigrf"),
        east_nt=components[0],
        north_nt=components[1],
        up_nt=components[2],
        total_nt=total,
        horizontal_nt=horizontal,
        declination_degrees=declination,
        inclination_degrees=inclination,
        recipe=dict(
            date_utc=date.isoformat(),
            coordinate_system="geodetic",
            height_units="km",
            field_units="nT",
            axes="east,north,up",
            coefficient_file=coefficients.name,
            coefficient_sha256=hashlib.sha256(raw).hexdigest(),
            epoch_range=[start, end],
            chunk_size=chunk_size,
            scope="No CRS or vertical-datum transformation; no extrapolation",
        ),
    )


def evaluate_igrf(longitude, latitude, altitude_km, date, **options):
    """Compatibility ENU component API for the existing QGIS adapters."""
    result = igrf_field(longitude, latitude, altitude_km, date, **options)
    return [result[key] for key in ("east_nt", "north_nt", "up_nt")]


class SurveyCalendarDateError(ValueError):
    """Unparseable survey date with its original value and channel name."""

    def __init__(self, value, channel=None):
        """Describe the invalid value and the supported calendar formats."""
        self.value, self.channel = value, channel
        context = f" in date channel {channel!r}" if channel else ""
        super().__init__(
            f"Invalid survey calendar date{context}: {value!r}. "
            "Expected YYYY-MM-DD or YYYYMMDD (YYYY/MM/DD also accepted)."
        )


def survey_calendar_day(value, *, channel=None):
    """Parse a real calendar day, including compact dates in survey tables."""
    if isinstance(value, datetime):
        value = value.astimezone(timezone.utc) if value.tzinfo is not None else value
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, np.datetime64) and not np.isnat(value):
        value = np.datetime_as_string(value, unit="D")
    if isinstance(value, (float, np.floating)) and float(value).is_integer():
        value = int(value)
    if isinstance(value, (int, np.integer)):
        value = str(value)
    if isinstance(value, str):
        text = value.strip()
        if len(text) == 8 and text.isascii() and text.isdecimal():
            text = f"{text[:4]}-{text[4:6]}-{text[6:]}"
        if len(text) == 10 and text[4] == text[7] and text[4] in "-/":
            try:
                return date.fromisoformat(text.replace("/", "-"))
            except ValueError:
                pass
    raise SurveyCalendarDateError(value, channel)


def evaluate_igrf_by_date(longitude, latitude, altitude_km, dates, *, canceled=None, date_channel=None):
    """Evaluate a calendar-day field without changing the observation order."""
    lon, lat, height = (as_array(value, float) for value in (longitude, latitude, altitude_km))
    if lon.ndim != 1 or not lon.size or lat.shape != lon.shape or height.shape != lon.shape:
        raise ValueError("IGRF requires aligned nonempty coordinate channels")
    if len(dates) != len(lon):
        raise ValueError("IGRF date and coordinate channels must be aligned")
    groups = {}
    for index, value in enumerate(dates):
        groups.setdefault(survey_calendar_day(value, channel=date_channel), []).append(index)
    result = np.empty((3, len(lon)))
    for day, indices in groups.items():
        result[:, indices] = evaluate_igrf(
            lon[indices], lat[indices], height[indices], day.isoformat(), canceled=canceled
        )
    return result


def igrf_direction_elements(longitude, latitude, altitude_km, date, **options):
    """IGRF at one geodetic location: total/horizontal nT, declination/inclination degrees.

    Longitude is east positive, height is geodetic km, inclination is down
    positive. Shares IGRF epoch/budget validation and magnetic_elements;
    retains the scalar math rounding historically used by Processing RTP/RTE.
    """
    east, north, up = evaluate_igrf([longitude], [latitude], [altitude_km], date, **options)
    return magnetic_elements(east[0], north[0], up[0], scalar=True)
