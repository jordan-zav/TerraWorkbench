"""Solid-Earth gravity tide from the lunisolar series of Longman (1959).

I. M. Longman, JGR 64(12), 2351–2355, doi:10.1029/JZ064i012p02351.
"""

from datetime import datetime, timezone

import numpy as np

DEFAULT_TIDE_FACTOR = 1.16
_LONGMAN_EPOCH = datetime(1899, 12, 31, 12, tzinfo=timezone.utc)


class TideClockError(ValueError):
    """The clock used for tide synthesis must have an explicit UTC offset."""


def tide_epoch_utc(value):
    """Parse an explicitly zoned datetime or ISO 8601 timestamp as UTC."""
    try:
        stamp = value if isinstance(value, datetime) else datetime.fromisoformat(
            str(value).strip().replace("Z", "+00:00")
        )
        if stamp.utcoffset() is not None:
            return stamp.astimezone(timezone.utc)
    except (ValueError, OverflowError):
        pass
    raise TideClockError("Earth tide requires an ISO 8601 time with Z or an explicit UTC offset.")


def _zenith_cosine(latitude, tilt, longitude, meridian):
    return (
        np.sin(latitude) * np.sin(tilt) * np.sin(longitude)
        + np.cos(latitude) * (
            np.cos(tilt / 2)**2 * np.cos(longitude - meridian)
            + np.sin(tilt / 2)**2 * np.cos(longitude + meridian)
        )
    )


def longman_earth_tide(
    latitude_deg, longitude_deg, height_m, epoch, *, elapsed_seconds=0, amplitude_factor=DEFAULT_TIDE_FACTOR,
):
    """Return the tide contribution to observed downward gravity in mGal.

    Inputs broadcast as NumPy arrays. Latitude is geodetic, longitude is east
    positive, and height is in metres above sea level. Epoch is a timezone-aware
    datetime or an ISO 8601 string with an explicit offset. Elapsed seconds use a
    continuous clock relative to that epoch (UTC treated as UT1, without leap
    seconds). NaNs propagate. Subtract the result from observed gravity.
    Longman's positive-upward acceleration has the opposite sign. A single
    gravimetric amplitude factor scales both bodies (1 for a rigid Earth).
    """
    stamp = tide_epoch_utc(epoch)
    lat, lon, height, elapsed = np.broadcast_arrays(
        *[np.asarray(value, dtype=float) for value in (
            latitude_deg, longitude_deg, height_m, elapsed_seconds,
        )]
    )
    if (
        any(np.isinf(values).any() for values in (lat, lon, height, elapsed))
        or np.any(np.abs(lat) > 90) or np.any(np.abs(lon) > 180)
    ):
        raise ValueError("Earth tide needs latitude within ±90°, longitude within ±180° and finite coordinates/time.")
    factor = float(amplitude_factor)
    if not np.isfinite(factor) or factor <= 0:
        raise ValueError("Earth tide amplitude factor must be finite and positive.")

    # Longman eqs. 20–25, mean longitudes in radians and Julian centuries.
    seconds = (stamp - _LONGMAN_EPOCH).total_seconds() + elapsed
    century = seconds / (36525 * 86400)
    moon_mean = np.polynomial.polynomial.polyval(
        century, (4.72000889397, 8399.70927456, 3.45575191895e-5, 3.49065850399e-8)
    )
    moon_perigee = np.polynomial.polynomial.polyval(
        century, (5.83515162814, 71.0180412089, 1.80108282532e-4, 1.74532925199e-7)
    )
    sun_mean = np.polynomial.polynomial.polyval(century, (4.88162798259, 628.331950894, 5.23598775598e-6))
    node = np.polynomial.polynomial.polyval(
        century, (4.52360161181, -33.757146295, 3.6264063347e-5, 3.39369576777e-8)
    )
    sun_perigee = np.polynomial.polynomial.polyval(
        century, (4.90822941839, 0.0300025492114, 7.85398163397e-6, 5.3329504922e-8)
    )
    sun_e = np.polynomial.polynomial.polyval(century, (0.01675104, -0.00004180, -0.000000126))
    moon_e, motion_ratio = 0.05490, 0.074804

    # Orbital inclinations and local meridian, eqs. 7–19.
    obliquity = np.radians(23.452)
    inclination = 0.08979719
    tilt = np.arccos(
        np.cos(obliquity) * np.cos(inclination) - np.sin(obliquity) * np.sin(inclination) * np.cos(node)
    )
    right_ascension = np.arcsin(np.sin(inclination) * np.sin(node) / np.sin(tilt))
    nodal_angle = np.arctan2(
        np.sin(obliquity) * np.sin(node) / np.sin(tilt),
        np.cos(node) * np.cos(right_ascension) + np.sin(node) * np.sin(right_ascension) * np.cos(obliquity),
    )
    meridian = 2 * np.pi * (np.remainder(seconds + 43200, 86400) / 86400 - 0.5) + np.radians(lon) + sun_mean
    moon_anomaly = moon_mean - moon_perigee
    sun_anomaly = sun_mean - sun_perigee
    evection = moon_mean - 2 * sun_mean + moon_perigee
    elongation = 2 * (moon_mean - sun_mean)
    moon_longitude = (
        moon_mean - node + nodal_angle + 2 * moon_e * np.sin(moon_anomaly)
        + 1.25 * moon_e**2 * np.sin(2 * moon_anomaly)
        + 3.75 * motion_ratio * moon_e * np.sin(evection) + 1.375 * motion_ratio**2 * np.sin(elongation)
    )
    sun_longitude = sun_mean + 2 * sun_e * np.sin(sun_anomaly)
    lat = np.radians(lat)
    moon_cos = _zenith_cosine(lat, tilt, moon_longitude, meridian - right_ascension)
    sun_cos = _zenith_cosine(lat, obliquity, sun_longitude, meridian)

    # Inverse distances and station radius, eqs. 29–35, in SI units.
    moon_inverse = (1 + (
        moon_e * np.cos(moon_anomaly) + moon_e**2 * np.cos(2 * moon_anomaly)
        + 1.875 * motion_ratio * moon_e * np.cos(evection) + motion_ratio**2 * np.cos(elongation)
    ) / (1 - moon_e**2)) / 3.84402e8
    sun_inverse = (1 + sun_e * np.cos(sun_anomaly) / (1 - sun_e**2)) / 1.495e11
    radius = 6.378270e6 / np.sqrt(1 + 0.006738 * np.sin(lat)**2) + height

    # Longman eqs. 1, 3 and 5, upward m/s². Convert to downward mGal.
    lunar = 6.673e-11 * 7.3537e22 * radius * moon_inverse**3 * (
        3 * moon_cos**2 - 1 + 1.5 * radius * moon_inverse * (5 * moon_cos**3 - 3 * moon_cos)
    )
    solar = 6.673e-11 * 1.993e30 * radius * sun_inverse**3 * (3 * sun_cos**2 - 1)
    return -1e5 * factor * (lunar + solar)
