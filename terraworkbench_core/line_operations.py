"""Row-aligned line editing and exact per-line statistics, without Qt."""

import numpy as np


def _valid(value):
    return value is not None and not (isinstance(value, (float, np.floating)) and not np.isfinite(value))


def _check(cancel):
    if cancel and cancel():
        raise InterruptedError("Line operation cancelled; originals unchanged")


def split_lines(lines, x, y, *, distance=1000., turn=180., cancel=None):
    """New sequential IDs at accumulated distance or heading changes.

    Coordinates must already be projected metres. A null coordinate/line breaks
    continuity and produces a null output. Existing line/run boundaries stay.
    Threshold distance includes the incoming edge; its endpoint starts the new
    segment, with accumulated distance reset to zero. Zero length edges do not
    establish a heading. Exactly-threshold turns do not trigger a split.
    """
    x, y = np.asarray(x, dtype=float), np.asarray(y, dtype=float)
    if x.ndim != 1 or y.shape != x.shape or len(lines) != len(x):
        raise ValueError("Line and coordinates must be aligned vectors")
    if not np.isfinite(distance) or distance <= 0 or not np.isfinite(turn) or not 0 < turn <= 180:
        raise ValueError("Distance must be positive; turn must be in (0, 180]")
    out = np.full(len(x), np.nan)
    previous = None
    heading = None
    length = 0.
    number = 0
    for i, line in enumerate(lines):
        if i % 4096 == 0:
            _check(cancel)
        if not _valid(line) or not np.isfinite(x[i]) or not np.isfinite(y[i]):
            previous, heading = None, None
            continue
        fresh = previous is None or line != previous
        angle = None
        if not fresh:
            dx, dy = x[i] - x[i-1], y[i] - y[i-1]
            step = np.hypot(dx, dy)
            if step > 0:
                angle = np.degrees(np.arctan2(dy, dx))
            change = abs((angle - heading + 180) % 360 - 180) if angle is not None and heading is not None else 0
            fresh = length + step >= distance or change > turn
            length += step
        if fresh:
            number += 1
            length, heading = 0., None
        elif angle is not None:
            heading = angle
        out[i], previous = number, line
    _check(cancel)
    return out


def join_lines(lines, selected, target, *, cancel=None):
    """Join complete adjacent runs by relabelling; never reorder observations.

    Refuse disjoint/interleaved runs rather than falsely presenting a continuous
    joined line. Target cannot already label an unselected line.
    """
    selected = {str(value) for value in selected}
    target = str(target).strip()
    if len(selected) < 2 or not target:
        raise ValueError("Choose at least two adjacent lines and a target identifier")
    values = [str(v) if _valid(v) else None for v in lines]
    if not selected <= set(values) or (target in values and target not in selected):
        raise ValueError("Unknown line or target already belongs to another line")
    runs = []
    for i, value in enumerate(values):
        if i % 4096 == 0:
            _check(cancel)
        if i == 0 or value != values[i-1]:
            runs.append(value)
    positions = [i for i, value in enumerate(runs) if value in selected]
    if len(positions) != len(selected) or positions != list(range(positions[0], positions[-1]+1)):
        raise ValueError("Selected lines must occur once each in adjacent runs")
    _check(cancel)
    return [target if value in selected else value for value in values]


def _read(store, database, names, cancel, max_rows=3_000_000):
    import pyarrow as pa
    names = list(dict.fromkeys(names))
    count = next(d["rows"] for d in store.databases() if d["id"] == database)
    if count > max_rows:
        raise ValueError("Line operation exceeds the 3,000,000 row memory budget")
    metadata = {c["name"]: c for c in store.channels(database)}
    inputs = {n: metadata[n]["version_id"] for n in names}
    batches = store.batches(database, names, canceled=cancel, expected_versions=inputs)
    try:
        table = pa.Table.from_batches(list(batches))
    finally:
        batches.close()
    _check(cancel)
    return table, inputs


def publish_line_operation(store, database, output, *, operation, line, x="", y="",
                           distance=1000., turn=180., selected=(), target="", cancel=None):
    """Publish a new line identifier channel with pinned provenance.

    Geometry is deliberately not rebound: review the new IDs first, then choose
    Line > Line channel. Original coordinates, rows and line IDs stay immutable.
    """
    if operation not in ("split", "join"):
        raise ValueError("Unknown line operation")
    if output in {c["name"] for c in store.channels(database, include_archived=True)}:
        raise ValueError("Choose a new output channel")
    names = [line, x, y] if operation == "split" else [line]
    table, inputs = _read(store, database, names, cancel)
    lines = table[line].to_pylist()
    if operation == "split":
        values = split_lines(lines, table[x].to_numpy(), table[y].to_numpy(),
                             distance=distance, turn=turn, cancel=cancel)
    else:
        import pyarrow as pa
        values = pa.array(join_lines(lines, selected, target, cancel=cancel), type=pa.string())
    result = store.publish_channels(database, {output: values}, units={output: ""}, inputs=inputs,
        provenance={"operation": "line_" + operation, "line": line,
                    "parameters": {"x": x, "y": y, "distance_m": distance, "turn_degrees": turn,
                                   "selected": list(selected), "target": target},
                    "contract": "source row order; original line IDs unchanged"}, canceled=cancel)
    return {"name": output, "version": 1, "rows": len(table), "publication": result}


def line_statistics(store, database, channel, line, *, cancel=None, max_lines=100_000):
    """Streaming population moments over all rows, grouped by exact line ID.

    Missing line IDs are excluded. Repeated runs of an ID contribute to the same
    report row. Welford/Chan merging avoids cancellation for large offsets.
    """
    metadata = {c["name"]: c for c in store.channels(database)}
    names = list(dict.fromkeys([channel, line]))
    inputs = {n: metadata[n]["version_id"] for n in names}
    groups = {}
    batches = store.batches(database, names, canceled=cancel, expected_versions=inputs)
    try:
        for batch in batches:
            _check(cancel)
            values = np.asarray(batch.column(channel).to_numpy(zero_copy_only=False), dtype=float)
            for i, (key, value) in enumerate(zip(batch.column(line).to_pylist(), values)):
                if i % 4096 == 0:
                    _check(cancel)
                if not _valid(key):
                    continue
                if key not in groups:
                    if len(groups) >= max_lines:
                        raise ValueError("Too many lines for a statistics report")
                    groups[key] = [0, 0, 0., 0., np.inf, -np.inf]
                row = groups[key]
                row[0] += 1
                if np.isfinite(value):
                    row[1] += 1
                    delta = value - row[2]
                    row[2] += delta / row[1]
                    row[3] += delta * (value - row[2])
                    row[4], row[5] = min(row[4], value), max(row[5], value)
    finally:
        batches.close()
    _check(cancel)
    return [{"line": key, "rows": r[0], "valid": r[1], "nulls": r[0]-r[1],
             "minimum": r[4] if r[1] else None, "maximum": r[5] if r[1] else None,
             "mean": r[2] if r[1] else None, "std": float(np.sqrt(max(0., r[3]/r[1]))) if r[1] else None}
            for key, r in groups.items()]
