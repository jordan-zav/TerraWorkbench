"""Read coordinates, dates and a projected CRS declared in channel names.

Names such as x_nad83_9n state a datum and a UTM zone. Nothing is inferred when
the name omits the datum, the zone or a hemisphere that the datum needs.
"""

from datetime import date
import re
import unicodedata

import numpy as np

AXES = {
    "x": {"x", "e", "east", "easting", "este", "utme", "utmx", "xutm"},
    "y": {"y", "n", "north", "northing", "norte", "utmn", "utmy", "yutm"},
    "longitude": {"lon", "long", "longitude", "longitud"},
    "latitude": {"lat", "latitude", "latitud"},
}
DATUMS = {"wgs84": "WGS84", "nad83": "NAD83", "nad27": "NAD27", "etrs89": "ETRS89", "ed50": "ED50",
          "sirgas2000": "SIRGAS 2000", "sirgas": "SIRGAS 2000", "psad56": "PSAD56"}
NORTHERN = {"NAD83", "NAD27", "ETRS89", "ED50"}
GEOGRAPHIC = {"WGS84": 4326, "NAD83": 4269, "NAD27": 4267, "ETRS89": 4258, "ED50": 4230,
              "SIRGAS 2000": 4674, "PSAD56": 4248}
# EPSG offset, first and last zone published for each datum and hemisphere.
UTM = {("WGS84", "N"): (32600, 1, 60), ("WGS84", "S"): (32700, 1, 60),
       ("NAD83", "N"): (26900, 1, 23), ("NAD27", "N"): (26700, 1, 22),
       ("ETRS89", "N"): (25800, 28, 37), ("ED50", "N"): (23000, 28, 38),
       ("SIRGAS 2000", "N"): (31954, 11, 22), ("SIRGAS 2000", "S"): (31960, 17, 25),
       ("PSAD56", "N"): (24800, 17, 21), ("PSAD56", "S"): (24860, 17, 22)}
MAXIMUM_OFFSET_M = 100.
NOT_ACQUISITION = ("proc", "export", "creat", "updat", "modif", "deliver")


def _tokens(name):
    plain = "".join(c for c in unicodedata.normalize("NFKD", name.casefold())
                    if not unicodedata.combining(c))
    plain = re.sub(r"\b(wgs|nad|etrs|ed|psad|sirgas)[ _-]+(\d{2,4})(?=$|[^0-9a-z])", r"\1\2",
                   plain.replace("_", " "))
    return [token for token in re.split(r"[^a-z0-9]+", plain) if token]


def coordinate_declaration(name):
    """Return axis, datum, zone and hemisphere declared by a name, or None."""
    tokens = _tokens(name)
    axis = next((axis for axis, names in AXES.items() if tokens and tokens[0] in names), None)
    if axis is None or len(tokens) < 2:
        return None
    datum = zone = hemisphere = None
    for token in tokens[1:]:
        match = re.fullmatch(r"(?:utm|zone|zona|z)?(\d{1,2})([ns]?)", token)
        if token in DATUMS and datum is None:
            datum = DATUMS[token]
        elif match and 1 <= int(match[1]) <= 60 and zone is None:
            zone, hemisphere = int(match[1]), match[2].upper() or None
        elif token not in ("utm", "m", "deg", "dd", "zone", "zona"):
            return None
    # A bare number, as in x_2, is usually a second receiver.
    if zone is not None and (axis in ("latitude", "longitude") or not (
            datum or any("utm" in token for token in tokens))):
        return None
    if zone is not None and hemisphere is None and datum in NORTHERN:
        hemisphere = "N"
    return axis, datum, zone, hemisphere


def declared_coordinates(names):
    """Find the only projected pair, or the only geographic pair, in the names."""
    found = {}
    for name in names:
        declaration = coordinate_declaration(name)
        if declaration:
            axis, *frame = declaration
            found.setdefault(tuple(frame), {}).setdefault(axis, []).append(name)
    for x, y in (("x", "y"), ("longitude", "latitude")):
        pairs = [(axes[x][0], axes[y][0], frame) for frame, axes in found.items()
                 if len(axes.get(x, ())) == len(axes.get(y, ())) == 1]
        if pairs:
            return pairs[0] if len(pairs) == 1 else None
    return None


def _calendar_day(value):
    match = re.fullmatch(r"(\d{4})([-/]?)(\d{2})\2(\d{2})(?:[T ]00:00(?::00(?:\.0+)?)?)?", value.strip())
    if not match:
        return False
    try:
        return 1900 <= date(int(match[1]), int(match[3]), int(match[4])).year <= 2100
    except ValueError:
        return False


def declared_date(names, samples):
    """Find the only name with a date word whose sampled values are calendar days."""
    candidates = [
        name for name, values in zip(names, samples)
        if {"date", "fecha", "data"} & set(_tokens(name)) and values
        and not any(token.startswith(NOT_ACQUISITION) for token in _tokens(name))
        and all(_calendar_day(str(value)) for value in values)
    ]
    return candidates[0] if len(candidates) == 1 else None


def suggest_declared_crs(x, y, names, rows):
    """Propose the UTM CRS stated by both coordinate names and test it.

    Rows are parsed records in the order of names. Geographic columns in the
    same file give an independent position. The result status is checked,
    unchecked or inconsistent, with the median offset in metres when available.
    """
    frames = [coordinate_declaration(name or "") for name in (x, y)]
    if None in frames or frames[0][0] != "x" or frames[1][0] != "y" or frames[0][1:] != frames[1][1:]:
        return None
    _, datum, zone, hemisphere = frames[0]
    offset, first, last = UTM.get((datum, hemisphere), (None, 0, 0))
    if zone is None or offset is None or not first <= zone <= last:
        return None
    result = {"crs": f"EPSG:{offset + zone}", "datum": datum, "zone": f"{zone}{hemisphere}",
              "status": "unchecked", "offset_m": None}
    geographic = {}
    for name in names:
        declaration = coordinate_declaration(name)
        axis = declaration[0] if declaration else next(
            (axis for axis in ("latitude", "longitude") if _tokens(name) and len(_tokens(name)) == 1
             and _tokens(name)[0] in AXES[axis]), None)
        if axis in ("latitude", "longitude"):
            geographic.setdefault(axis, []).append((name, declaration[1] if declaration else None))
    if any(len(geographic.get(axis, ())) != 1 for axis in ("latitude", "longitude")):
        return result
    (lat, lat_datum), (lon, lon_datum) = geographic["latitude"][0], geographic["longitude"][0]
    if lat_datum != lon_datum:
        return result
    index = [list(names).index(name) for name in (x, y, lon, lat)]
    try:
        data = np.array([[np.nan if row[i] is None else float(row[i]) for i in index] for row in rows], float)
    except (TypeError, ValueError):
        return result
    data = data[np.isfinite(data).all(axis=1)] if len(data) else data
    if not len(data) or np.abs(data[:, 2]).max() > 180 or np.abs(data[:, 3]).max() > 90:
        return result
    from pyproj import Geod, Transformer

    to_geographic = Transformer.from_crs(
        result["crs"], GEOGRAPHIC[lat_datum or "WGS84"], always_xy=True)
    longitude, latitude = to_geographic.transform(data[:, 0], data[:, 1])
    if not (np.isfinite(longitude) & np.isfinite(latitude)).all():
        return {**result, "status": "inconsistent"}
    _, _, distance = Geod(ellps="WGS84").inv(longitude, latitude, data[:, 2], data[:, 3])
    result["offset_m"] = float(np.median(distance))
    result["status"] = "checked" if result["offset_m"] <= MAXIMUM_OFFSET_M else "inconsistent"
    return result
