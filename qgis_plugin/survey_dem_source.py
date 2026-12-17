"""Read survey heights from QGIS geometry and immutable SurveyStore channels."""

from collections import defaultdict
from dataclasses import dataclass

import numpy as np

from ..terraworkbench_core.survey_map import survey_map_channels
from ..terraworkbench_core.survey_text_import import _header_key, _role
from .scene_context import vector_context


MAX_STATIONS = 100_000


@dataclass
class SurveyHeights:
    """Row-aligned XY, selected heights, and ordered track indices."""

    xy: np.ndarray
    height: np.ndarray
    altimeter: np.ndarray | None
    lines: dict
    tracks: list
    source_rows: np.ndarray
    database: tuple | None = None


def height_fields(names):
    """Suggest explicit height aliases for manual verification in the wizard."""
    names = list(names)
    keys = {_header_key(name): name for name in names}

    def pick(aliases):
        return next((keys[key] for alias in aliases if (key := _header_key(alias)) in keys), None)

    gps = pick(("gps_height", "gps_altitude", "gpsz", "gpsz_nad83", "height_ellipsoidal", "h_ell",
                "sensor_height", "observation_height", "flight_height", "altgps", "altgps_heli"))
    if gps is None:
        gps = next((name for name in names if _role(name) == "height_ellipsoidal"
                    and not _header_key(name).startswith(("altlas", "altrad"))), None)
    return dict(
        sensor=gps,
        altimeter=pick(("radar_altitude", "altrad_heli", "altrad", "ralt", "radar", "laser_altitude",
                        "altlas_heli", "altlas", "clearance_m", "gclear", "clearance")),
        dtm=pick(("dtm", "terrain_height", "ground_height", "ground_m", "land_height", "dem")),
        station=pick(("station_elevation", "station_height", "cota_estacion", "height_orthometric",
                      "height_msl", "mslz", "elevation", "elevacion", "cota", "z")),
        line=next((name for name in names if _role(name) == "line"), None),
        order=pick(("fiducial", "fid", "fiducial_number", "sample_order", "time_gps_seconds"))
        or next((name for name in names if _role(name) in ("fiducial", "time")), None),
    )


def _ordering(xy, height, altitude, groups, order, rows, *, connect=True, database=None, separate=None):
    usable = np.isfinite(xy).all(axis=1)
    if not usable.any():
        raise ValueError("The survey has no valid positions.")
    lines = defaultdict(list)
    for i, name in enumerate(np.asarray(groups, dtype=object)[usable]):
        lines["" if name is None else str(name)].append(i)
    xy, height, rows = xy[usable], height[usable], rows[usable]
    altitude = altitude[usable] if altitude is not None else None
    order = np.asarray(order, dtype=object)[usable]
    parts = np.asarray(separate, dtype=object)[usable] if separate is not None else None
    tracks = []
    for name, indices in lines.items():
        if not name or not connect:
            continue
        if parts is None:
            indices.sort(key=lambda i: _order_key(order[i]))
            tracks.extend(_split_track(xy, indices))
        else:
            for part in dict.fromkeys(parts[indices]):
                tracks.extend(_split_track(xy, [i for i in indices if parts[i] == part]))
    return SurveyHeights(xy, height, altitude, dict(lines), tracks, rows, database)


def _order_key(value):
    if value is None:
        return 2, 0
    try:
        number = float(value)
    except (TypeError, ValueError):
        return 1, str(value)
    return (0, number) if np.isfinite(number) else (2, 0)


def _split_track(xy, indices):
    steps = np.linalg.norm(np.diff(xy[indices], axis=0), axis=1)
    positive = steps[steps > 0]
    gaps = np.flatnonzero(steps > 10 * np.median(positive)) + 1 if len(positive) else ()
    return np.split(np.asarray(indices), gaps)


def _numbers(values):
    result = np.full(len(values), np.nan)
    for i, value in enumerate(values):
        try:
            result[i] = float(value)
        except (TypeError, ValueError, OverflowError):
            continue
    return result


def layer_heights(layer, crs, fields, *, connect=True):
    """Snapshot an existing point or line layer, preserving feature identity."""
    z, radar, group, sequence = (fields[name] for name in ("height", "altimeter", "line", "order"))
    snapshot = vector_context(layer, crs, elevation=z, limit=MAX_STATIONS,
                              attribute_fields={name for name in (radar, group, sequence) if name},
                              allow_missing_z=True, fixed_z=np.nan if z is None else None)
    xy, heights, ranges, names, orders, ids, parts = [], [], [], [], [], [], []
    line_geometry = snapshot.geometry == "line"
    for part, (vertices, _, fid) in enumerate(snapshot.records):
        attrs = snapshot.attributes[fid]
        name = attrs.get(group) if group else (fid if line_geometry else None)
        for x, y, height in vertices:
            xy.append((x, y))
            heights.append(height)
            ranges.append(attrs.get(radar))
            names.append(name)
            orders.append(attrs.get(sequence))
            ids.append(fid)
            parts.append(part)
            if len(ids) > MAX_STATIONS:
                raise ValueError("The survey exceeds 100,000 stations or vertices. Filter the input.")
    return _ordering(np.asarray(xy), _numbers(heights), _numbers(ranges) if radar else None,
                     names, orders, np.asarray(ids), connect=connect, separate=parts if line_geometry else None)


def database_heights(store, database_id, crs, fields, *, connect=True, canceled=None,
                     limit=MAX_STATIONS, traverses_only=False, host_transform=False):
    """Read only selected database channels, retaining exact versions and source rows."""

    geometry, _ = survey_map_channels(store, database_id)
    database = next(row for row in store.databases() if row["id"] == database_id)
    if not geometry.x or not geometry.y or not geometry.crs:
        raise ValueError("Configure the database X, Y and CRS before building a survey DEM.")
    if limit is not None and database["rows"] > limit:
        raise ValueError("The survey exceeds 100,000 stations. Filter the input.")
    line_type = geometry.line_type if traverses_only else None
    keys = (geometry.x, geometry.y, line_type, *fields.values())
    names = list(dict.fromkeys(name for name in keys if name))
    versions = {row["name"]: row["version_id"] for row in store.channels(database_id) if row["name"] in names}
    columns = {name: [] for name in names}
    for batch in store.batches(database_id, names, canceled=canceled, expected_versions=versions):
        for name in names:
            columns[name].extend(batch.column(batch.schema.get_field_index(name)).to_pylist())
    x, y = (_numbers(columns[name]) for name in (geometry.x, geometry.y))
    if host_transform:
        xy = transform_with_osr(x, y, geometry.crs, crs)
    else:
        from pyproj import Transformer

        transform = Transformer.from_crs(geometry.crs, crs, always_xy=True)
        xy = np.column_stack(transform.transform(x, y))
    z, radar, group, sequence = (fields[name] for name in ("height", "altimeter", "line", "order"))
    height = _numbers(columns[z]) if z else np.full(len(x), np.nan)
    names = np.asarray(columns.get(group, [None] * len(x)), dtype=object)
    if line_type:
        from ..terraworkbench_core.survey_map import _line_kind

        names[np.array([_line_kind(value) in {"tie", "other"} for value in columns[line_type]])] = None
    return _ordering(xy, height, _numbers(columns[radar]) if radar else None,
                     names, columns.get(sequence, [None] * len(x)), np.arange(len(x)),
                     connect=connect, database=(store, database_id, versions, len(x)))


def transform_with_osr(x, y, source, target):
    """Use the host PROJ library with traditional XY ordering in QGIS tasks."""
    from osgeo import osr

    references = []
    for definition in (source, target):
        reference = osr.SpatialReference()
        if reference.SetFromUserInput(definition) != 0:
            raise ValueError("Invalid survey CRS.")
        reference.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
        references.append(reference)
    xy = np.column_stack((x, y))
    if not references[0].IsSame(references[1]):
        transform = osr.CoordinateTransformation(*references)
        finite = np.isfinite(xy).all(axis=1)
        if finite.any():
            xy[finite] = np.asarray(transform.TransformPoints(xy[finite]))[:, :2]
    return xy
