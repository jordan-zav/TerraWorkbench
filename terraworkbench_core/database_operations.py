"""Immutable, whole-database operations; no QGIS or Qt dependencies.

Budgets are deliberately bounded. Repeated line IDs in separate runs are never
joined across acquisition gaps. Every row-changing operation publishes a new
database with all current channels (including archived ones) aligned together.
"""

import copy
import json
import uuid

import numpy as np

from .line_operations import _check, _valid
from .survey_store import _name, _now, _verify_input_versions

MAX_ROWS = 3_000_000
MAX_BYTES = 256 * 1024**2


def number_text(value):
    """Render integral numerical IDs without a trailing decimal point."""
    return str(int(value)) if isinstance(value, (float, np.floating)) and value.is_integer() else str(value)


def format_value(value, settings=None):
    """Shared display contract; never round stored values or export payloads."""
    if value is None:
        return ""
    settings = settings or {}
    if isinstance(value, (float, int, np.number)) and not isinstance(value, (bool, np.bool_)):
        mode = settings.get("mode", "general")
        digits = settings.get("decimals", 6)
        return format(value, f".{digits}{ {'fixed': 'f', 'scientific': 'e', 'general': 'g'}[mode]}") if settings else str(value)
    return str(value)


def set_channel_format(store, database, channel, *, unit, mode="fixed", decimals=3):
    """Persist display settings and unit labels without changing observations."""
    if mode not in ("fixed", "scientific", "general") or type(decimals) is not int or not 0 <= decimals <= 15:
        raise ValueError("Choose fixed/scientific/general and 0–15 decimals")
    if not isinstance(unit, str) or len(unit) > 100 or "\x00" in unit:
        raise ValueError("Invalid channel units")
    with store._connection() as db:
        row = db.execute("SELECT id FROM channels WHERE database_id=? AND name=?", (database, channel)).fetchone()
        if row is None:
            raise ValueError("Unknown channel")
        metadata = json.loads(db.execute("SELECT metadata FROM databases WHERE id=?", (database,)).fetchone()[0])
        metadata.setdefault("channel_formats", {})[row[0]] = dict(mode=mode, decimals=decimals)
        db.execute("UPDATE channels SET unit=? WHERE id=?", (unit, row[0]))
        db.execute("UPDATE databases SET metadata=? WHERE id=?", (json.dumps(metadata), database))
        store._event(db, database, "channel_format", dict(channel=channel, unit=unit, mode=mode, decimals=decimals))
    return dict(name=channel, unit=unit, mode=mode, decimals=decimals)


def projected_factors(crs):
    """Metres per projected axis. GDAL first inside QGIS; pyproj standalone."""
    if not crs:
        raise ValueError("Declare the survey projected CRS before measuring distance")
    try:
        from osgeo import osr
    except ImportError:
        from pyproj import CRS
        system = CRS.from_user_input(crs.replace('\\"', '"'))
        if not system.is_projected:
            raise ValueError("Geographic CRS: reproject the survey before measuring distance")
        factors = [a.unit_conversion_factor for a in system.axis_info[:2]]
    else:
        system = osr.SpatialReference()
        if system.SetFromUserInput(crs.replace('\\"', '"')) != 0 or not system.IsProjected():
            raise ValueError("Geographic or invalid CRS: reproject the survey before measuring distance")
        factors = [system.GetLinearUnits()] * 2
    if len(factors) != 2 or not np.isfinite(factors).all() or min(factors) <= 0:
        raise ValueError("Projected CRS has invalid axis units")
    return factors


def runs(lines, valid=None):
    """Yield contiguous valid line runs without joining repeated separate IDs."""
    start = None
    for i, value in enumerate(lines):
        good = _valid(value) and (valid is None or valid[i])
        if start is not None and (not good or value != lines[i-1]):
            yield start, i
            start = None
        if good and start is None:
            start = i
    if start is not None:
        yield start, len(lines)


def line_kinematics(lines, x, y, time=None, *, factors=(1., 1.), cancel=None):
    """Distance resets at run/null boundaries; speed is incoming-edge m/s.

    First speed is null. Nonpositive/null time differences produce null speed,
    without fabricating a velocity or changing distance. Coordinates are already
    projected; the publisher validates the declared CRS and converts its units.
    """
    x, y = np.asarray(x, float), np.asarray(y, float)
    if x.ndim != 1 or y.shape != x.shape or len(lines) != len(x):
        raise ValueError("Aligned line and coordinate vectors required")
    if time is not None and np.asarray(time).shape != x.shape:
        raise ValueError("Aligned time vector required")
    distance, speed = np.full(len(x), np.nan), np.full(len(x), np.nan)
    for start, end in runs(lines, np.isfinite(x) & np.isfinite(y)):
        _check(cancel)
        steps = np.hypot(np.diff(x[start:end]) * factors[0], np.diff(y[start:end]) * factors[1])
        distance[start:end] = np.r_[0., np.cumsum(steps)]
        if time is not None:
            dt = np.diff(np.asarray(time[start:end], float))
            with np.errstate(divide="ignore", invalid="ignore"):
                speed[start+1:end] = np.where(np.isfinite(dt) & (dt > 0), steps / dt, np.nan)
    _check(cancel)
    return distance, speed


def read_database(store, database, cancel=None):
    """Read every current channel, including archived ones, within fixed budgets."""
    import pyarrow as pa
    row = next(d for d in store.databases() if d["id"] == database)
    metadata = json.loads(row["metadata"])
    channels = store.channels(database, include_archived=True)
    if row["rows"] > MAX_ROWS or row["rows"] * len(channels) * 8 > MAX_BYTES:
        raise ValueError("Whole-database operation exceeds the 3,000,000 row / 256 MiB budget")
    snapshot = channels
    batches, size = [], 0
    for batch in store._batches(snapshot, canceled=cancel):
        _check(cancel)
        size += batch.nbytes
        if size > MAX_BYTES:
            raise ValueError("Whole-database operation exceeds 256 MiB")
        batches.append(batch)
    return pa.Table.from_batches(batches), channels, metadata


def publish_database(store, source, name, table, channels, metadata, parameters, *, cancel=None):
    """Atomic catalogue publication; remap every metadata channel ID together."""
    import pyarrow.parquet as pq
    name = _name(name)
    if not 0 < len(table) <= MAX_ROWS or table.nbytes > MAX_BYTES:
        raise ValueError("Output is empty or exceeds the whole-database budget")
    if table.column_names != [c["name"] for c in channels]:
        raise ValueError("All channels must remain aligned in a derived database")
    identifier = uuid.uuid4().hex
    folder = store._path("databases/" + identifier)
    folder.mkdir()
    staging, target = folder / "derived.partial", folder / "derived.parquet"
    versions = {c["name"]: c["version_id"] for c in channels}
    remap = {c["id"]: uuid.uuid4().hex for c in channels}

    def translate(value):
        if isinstance(value, dict):
            return {remap.get(k, k): translate(v) for k, v in value.items()}
        if isinstance(value, list):
            return [translate(v) for v in value]
        return remap.get(value, value) if isinstance(value, str) else value

    provenance = dict(operation="database_" + parameters["operation"], source_database=source,
                      source_versions=versions, parameters=parameters,
                      contract="All current channels aligned; original database immutable")
    result_metadata = translate(copy.deepcopy(metadata))
    result_metadata.pop("archived", None)
    result_metadata["database_operation"] = provenance
    try:
        _check(cancel)
        pq.write_table(table, staging, compression="zstd", row_group_size=65536)
        _check(cancel)
        staging.replace(target)
        with store._connection() as db:
            # Metadata can change independently of observation versions.
            current = json.loads(db.execute("SELECT metadata FROM databases WHERE id=?", (source,)).fetchone()[0])
            expected_metadata = parameters.get("source_metadata", metadata)
            if current != expected_metadata:
                raise ValueError("Source metadata changed; review parameters again")
            _verify_input_versions(store.channels(source, include_archived=True), versions)
            _check(cancel)
            db.execute("INSERT INTO databases VALUES(?,?,?,?,?,?)", (
                identifier, name, len(table), "derived:" + source, json.dumps(result_metadata), _now()))
            for channel, field in zip(channels, table.schema):
                channel_id = remap[channel["id"]]
                db.execute("INSERT INTO channels VALUES(?,?,?,?)", (channel_id, identifier, field.name, channel["unit"]))
                db.execute("INSERT INTO versions VALUES(?,?,?,?,?,?,?,?)", (
                    uuid.uuid4().hex, channel_id, 1, target.relative_to(store.root).as_posix(),
                    field.name, str(field.type), json.dumps(provenance), _now()))
            store._event(db, identifier, "database_operation", provenance)
        return dict(database=identifier, name=name, rows=len(table))
    except BaseException:
        staging.unlink(missing_ok=True)
        target.unlink(missing_ok=True)
        folder.rmdir()
        raise


def renumber(lines, *, prefix="", start=1, increment=1):
    """Assign stable new text IDs in first-appearance order, retaining nulls."""
    if type(start) is not int or type(increment) is not int or increment <= 0:
        raise ValueError("Integer start and positive increment required")
    mapping = {}
    values = []
    for line in lines:
        if not _valid(line):
            values.append(None)
            continue
        key = number_text(line)
        if key not in mapping:
            mapping[key] = prefix + str(start + len(mapping) * increment)
        values.append(mapping[key])
    return values, mapping


def reverse_order(lines, *, selected=(), x=None, y=None, heading=None):
    """Reverse complete runs by selected exact IDs or opposing grid heading."""
    order = np.arange(len(lines))
    known = {number_text(v) for v in lines if _valid(v)}
    selected = set(selected)
    if heading is None and (not selected or not selected <= known):
        raise ValueError("Select known line IDs")
    if heading is not None and (not np.isfinite(heading) or x is None or y is None):
        raise ValueError("Heading and projected coordinates required")
    for start, end in runs(lines):
        flip = number_text(lines[start]) in selected
        if heading is not None:
            xy = np.column_stack((x[start:end], y[start:end])).astype(float)
            if not np.isfinite(xy).all():
                raise ValueError("Invalid coordinates in a heading-selected line")
            dx, dy = xy[-1] - xy[0]
            if dx == 0 and dy == 0:
                raise ValueError("Heading undefined for a closed or stationary line")
            azimuth = np.degrees(np.arctan2(dx, dy))
            flip = abs((azimuth - heading + 180) % 360 - 180) > 90
        if flip:
            order[start:end] = order[start:end][::-1]
    return order


def resample_table(table, line, x, y, *, domain="distance", time="", step=10.,
                   factors=(1., 1.), method="linear", categorical=(), max_rows=MAX_ROWS, cancel=None):
    """Regular stations anchored at each run start, without extrapolation.

    Null coordinates/axis rows split runs and are excluded from the new base.
    Repeated/decreasing stations are rejected. Integer/text/bool and declared
    categories use nearest neighbour (ties choose earlier). Float nulls are not
    interpolated across. Decimation retains original rows at/after each station.
    """
    import pyarrow as pa
    if domain not in ("distance", "time") or method not in ("linear", "decimate") or not np.isfinite(step) or step <= 0:
        raise ValueError("Choose distance/time, linear/decimate and a positive finite step")
    xx, yy = table[x].to_numpy(), table[y].to_numpy()
    lines = table[line].to_pylist()
    valid = np.isfinite(xx) & np.isfinite(yy)
    clock = table[time].to_numpy().astype(float) if domain == "time" else None
    if clock is not None:
        valid &= np.isfinite(clock)
    chunks, total = [], 0
    for start, end in runs(lines, valid):
        _check(cancel)
        axis = (clock[start:end] - clock[start]) if clock is not None else np.r_[0., np.cumsum(np.hypot(
            np.diff(xx[start:end]) * factors[0], np.diff(yy[start:end]) * factors[1]))]
        if np.any(np.diff(axis) <= 0):
            raise ValueError("Stations must increase strictly within each line run; review stationary points or clock resets")
        count = int(np.floor(axis[-1] / step)) + 1
        total += count
        if total > max_rows or total * len(table.schema) * 8 > MAX_BYTES:
            raise ValueError("Resampled output exceeds the row/byte budget")
        target = np.arange(count) * step
        right = np.searchsorted(axis, target, side="left")
        if method == "decimate":
            chunks.append(table.slice(start, end-start).take(pa.array(np.unique(right))))
            continue
        left = np.maximum(right-1, 0)
        nearest = np.where(target-axis[left] <= axis[right]-target, left, right)
        width = axis[right]-axis[left]
        alpha = np.divide(target-axis[left], width, out=np.zeros(count), where=width > 0)
        arrays = []
        for field in table.schema:
            source = table[field.name].slice(start, end-start)
            if pa.types.is_floating(field.type) and field.name not in {*categorical, line}:
                data = source.to_numpy()
                values = data[left] * (1-alpha) + data[right] * alpha
                exact = axis[right] == target
                values[exact] = data[right[exact]]
                arrays.append(pa.array(values, mask=~np.isfinite(values), type=field.type))
            else:
                arrays.append(source.take(pa.array(nearest)))
        chunk = pa.Table.from_arrays(arrays, schema=table.schema)
        if sum(c.nbytes for c in chunks) + chunk.nbytes > MAX_BYTES:
            raise ValueError("Resampled output exceeds 256 MiB")
        chunks.append(chunk)
    if not chunks:
        raise ValueError("No valid line runs to resample")
    _check(cancel)
    return pa.concat_tables(chunks)


def execute_database_operation(store, database, *, operation, output, line, x="", y="", time="",
                               prefix="", start=1, increment=1, selected=(), heading=None,
                               polygon_wkb=None, domain="distance", step=10., method="linear",
                               categorical=(), cancel=None):
    """Publish a derived database or kinematic channels with exact provenance."""
    import pyarrow as pa
    table, channels, metadata = read_database(store, database, cancel)
    original_metadata = copy.deepcopy(metadata)
    lines = table[line].to_pylist()
    params = dict(operation=operation, line=line, x=x, y=y, time=time, prefix=prefix,
                  start=start, increment=increment, selected=list(selected), heading=heading,
                  domain=domain, step=step, method=method, categorical=list(categorical))
    crs = metadata.get("geometry", {}).get("crs") or metadata.get("crs")
    if operation == "renumber":
        values, mapping = renumber(lines, prefix=prefix, start=start, increment=increment)
        table = table.set_column(table.schema.get_field_index(line), line, pa.array(values, type=pa.string()))
        # Preserve traverse/tie metadata and control attributes using the same map.
        metadata_mapping = {str(value): mapping[number_text(value)] for value in lines if _valid(value)}
        metadata["line_metadata"] = {metadata_mapping.get(k, mapping.get(k, k)): v
                                     for k, v in metadata.get("line_metadata", {}).items()}
        params["mapping"] = mapping
    elif operation == "reverse":
        if heading is not None:
            projected_factors(crs)
        order = reverse_order(lines, selected=selected, x=table[x].to_numpy() if x else None,
                              y=table[y].to_numpy() if y else None, heading=heading)
        table = table.take(pa.array(order))
        params["clock_contract"] = "Acquisition clock/fiducials travel with rows; not rebased or sorted"
    elif operation == "clip":
        import shapely
        polygon = shapely.from_wkb(polygon_wkb)
        if polygon.is_empty or not polygon.is_valid or polygon.geom_type not in ("Polygon", "MultiPolygon"):
            raise ValueError("A valid polygon or multipolygon is required")
        xx, yy = table[x].to_numpy(), table[y].to_numpy()
        inside = shapely.intersects_xy(polygon, xx, yy) & np.isfinite(xx) & np.isfinite(yy)
        table = table.filter(pa.array(inside))
        params.update(polygon_wkb_hex=polygon_wkb.hex(), boundary="included", polygon_crs=crs)
    elif operation == "resample":
        factors = projected_factors(crs) if domain == "distance" else (1., 1.)
        if domain == "time" and next(c["unit"] for c in channels if c["name"] == time) != "s":
            raise ValueError("Choose a numeric clock in seconds")
        roles = metadata.get("channel_roles", {})
        categorical = set(categorical) | {c["name"] for c in channels if c["id"] in {
            roles.get(k) for k in ("line", "line_type", "flight", "sensor", "date")}}
        params["categorical"] = sorted(categorical)
        table = resample_table(table, line, x, y, domain=domain, time=time, step=step, factors=factors,
                               method=method, categorical=categorical, cancel=cancel)
    elif operation == "kinematics":
        factors = projected_factors(crs)
        if time and next(c["unit"] for c in channels if c["name"] == time) != "s":
            raise ValueError("Choose a numeric clock in seconds")
        distance, speed = line_kinematics(lines, table[x].to_numpy(), table[y].to_numpy(),
                                         table[time].to_numpy() if time else None, factors=factors, cancel=cancel)
        values = {output + "_distance": distance}
        units = {output + "_distance": "m"}
        if time:
            values[output + "_speed"] = speed
            units[output + "_speed"] = "m/s"
        inputs = {c["name"]: c["version_id"] for c in channels if c["name"] in {line, x, y, time}}
        store.publish_channels(database, values, units=units, inputs=inputs,
                               provenance=dict(operation="line_kinematics", parameters=params, crs=crs), canceled=cancel)
        return dict(name=output, rows=len(table))
    else:
        raise ValueError("Unknown whole-database operation")
    _check(cancel)
    # Keep the reviewed source metadata separate from transformed output metadata.
    params["source_metadata"] = original_metadata
    return publish_database(store, database, output, table, channels, metadata, params, cancel=cancel)
