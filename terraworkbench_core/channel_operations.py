"""Row-aligned, line-local channel operations, independent of Qt and QGIS.

Decimation retains the first source row in each occupied bin. Other rows are
null, so source coordinates and observations never change. Distance bins have
the requested width; retained coordinates are source positions, not a new grid.
"""

from dataclasses import asdict, dataclass
import numpy as np


@dataclass(frozen=True)
class ChannelOperation:
    """Explicit line, axis, interpolation and decimation parameters."""
    operation: str = "fill_gaps"
    line: str = ""
    domain: str = "samples"
    axis: str = ""
    method: str = "linear"
    max_gap: float = 5.0
    interval: float = 2.0
    average: bool = False

    def validate(self):
        """Reject unsupported domains, missing roles and invalid intervals."""
        if self.operation not in ("fill_gaps", "decimate", "derivative"):
            raise ValueError("Unknown channel operation")
        if not self.line or self.domain not in ("samples", "distance", "time"):
            raise ValueError("Choose a line channel and axis domain")
        if self.domain != "samples" and not self.axis:
            raise ValueError("Choose an axis channel in metres or seconds")
        if self.operation == "derivative" and self.domain == "samples":
            raise ValueError("Derivative requires distance or time")
        if self.operation == "decimate" and self.domain == "time":
            raise ValueError("Decimation requires samples or distance")
        if self.method not in ("linear", "cubic"):
            raise ValueError("Choose linear or cubic interpolation")
        for value in (self.max_gap, self.interval):
            if not np.isfinite(value) or value <= 0:
                raise ValueError("Gap limit and interval must be positive and finite")
        if self.domain == "samples" and self.operation == "decimate" and self.interval != int(self.interval):
            raise ValueError("Sample interval must be an integer")


def _check(cancel):
    if cancel and cancel():
        raise InterruptedError("Channel operation cancelled; originals unchanged")


def _runs(lines, axis, cancel):
    """Split at null line/axis, line changes and repeated/reversed axis values."""
    start = None
    previous = None
    for i, (line, x) in enumerate(zip(lines, axis)):
        if i % 4096 == 0:
            _check(cancel)
        valid = line is not None and not (isinstance(line, float) and not np.isfinite(line)) and np.isfinite(x)
        same = start is not None and valid and line == previous and x > axis[i - 1]
        if start is not None and not same:
            yield start, i
            start = None
        if valid and start is None:
            start = i
        previous = line
    if start is not None:
        yield start, len(axis)


def operate_channel(values, lines, options, *, axis=None, cancel=None, progress=None):
    """Return aligned values and counts; never interpolate across run boundaries.

    A sample gap limit counts missing rows; a physical gap limit measures the
    complete bracket span in m/s. Derivatives use contiguous finite segments,
    central differences inside and one-sided differences at segment ends.
    """
    options.validate()
    try:
        y = np.asarray(values, dtype=float)
        x = np.arange(len(y), dtype=float) if options.domain == "samples" else np.asarray(axis, dtype=float)
    except (ValueError, TypeError) as error:
        raise ValueError("Choose numeric signal and axis channels") from error
    groups = np.asarray(lines, dtype=object)
    if y.ndim != 1 or groups.shape != y.shape or x.shape != y.shape:
        raise ValueError("Channel, line and axis must be aligned one-dimensional arrays")
    if np.isinf(y).any():
        raise ValueError("Signal contains infinite values")
    out = y.copy() if options.operation == "fill_gaps" else np.full(y.shape, np.nan)
    filled = retained = runs = 0
    for first, stop in _runs(groups, x, cancel):
        _check(cancel)
        runs += 1
        a, b = x[first:stop], y[first:stop]
        if options.operation == "fill_gaps":
            valid = np.flatnonzero(np.isfinite(b))
            spline = None
            for left, right in zip(valid[:-1], valid[1:]):
                _check(cancel)
                length = right - left - 1 if options.domain == "samples" else a[right] - a[left]
                if right <= left + 1 or length > options.max_gap:
                    continue
                target = slice(first + left + 1, first + right)
                if options.method == "cubic":
                    from scipy.interpolate import CubicSpline
                    if spline is None:
                        spline = CubicSpline(a[valid], b[valid], bc_type="natural", extrapolate=False)
                    out[target] = spline(a[left + 1:right])
                else:
                    out[target] = np.interp(a[left + 1:right], a[[left, right]], b[[left, right]])
                filled += int(right - left - 1)
        elif options.operation == "decimate":
            bins = np.floor((a - a[0]) / options.interval).astype(np.int64)
            edges = np.r_[0, np.flatnonzero(np.diff(bins)) + 1, len(b)]
            for left, right in zip(edges[:-1], edges[1:]):
                _check(cancel)
                finite = b[left:right][np.isfinite(b[left:right])]
                out[first + left] = float(np.mean(finite)) if options.average and len(finite) else b[left]
                retained += int(np.isfinite(out[first + left]))
        else:
            edges = np.flatnonzero(np.diff(np.r_[False, np.isfinite(b), False]))
            for left, right in zip(edges[::2], edges[1::2]):
                _check(cancel)
                if right - left >= 2:
                    out[first + left:first + right] = np.gradient(b[left:right], a[left:right])
        if progress:
            progress(stop)
    _check(cancel)
    return out, {"filled_values": filled, "retained_values": retained, "runs": runs,
                 "valid_values": int(np.isfinite(out).sum())}


def publish_channel_operation(store, database, source, output, options, *,
                              cancel=None, progress=None, expected_versions=None,
                              max_rows=3_000_000):
    """Pin all inputs, bound memory, compute and atomically publish a new version."""
    import pyarrow as pa

    options.validate()
    names = list(dict.fromkeys([source, options.line] + ([options.axis] if options.domain != "samples" else [])))
    rows = next(d["rows"] for d in store.databases() if d["id"] == database)
    if rows > max_rows:
        raise ValueError("Channel operation exceeds the 3,000,000 row memory budget")
    metadata = {c["name"]: c for c in store.channels(database)}
    inputs = {n: metadata[n]["version_id"] for n in names} if expected_versions is None else dict(expected_versions)
    if set(inputs) != set(names):
        raise ValueError("Pin every signal, line and axis input version")
    if output in metadata:
        raise ValueError("Choose a new output channel name")
    batches = store.batches(database, names, canceled=cancel, expected_versions=inputs)
    try:
        table = pa.Table.from_batches(list(batches))
    finally:
        batches.close()
    values, stats = operate_channel(
        table[source].to_numpy(), table[options.line].to_pylist(), options,
        axis=table[options.axis].to_numpy() if options.domain != "samples" else None,
        cancel=cancel, progress=progress,
    )
    unit = metadata[source]["unit"] or ""
    if options.operation == "derivative":
        unit = (unit or "1") + ("/m" if options.domain == "distance" else "/s")
    result = store.publish_channels(database, {output: values}, units={output: unit}, inputs=inputs,
        provenance={"operation": options.operation, "parameters": asdict(options), "statistics": stats,
                    "axis_unit": {"samples": "sample", "distance": "m", "time": "s"}[options.domain],
                    "sampling_contract": "source-row anchors; null elsewhere" if options.operation == "decimate" else "row-aligned",
                    "boundary_contract": "contiguous line; finite increasing axis; no extrapolation"}, canceled=cancel)
    return {"name": output, "version": 1, "rows": rows, **stats, "publication": result}


def channel_histogram(store, database, channel, *, filters=None, bins=30, cancel=None, progress=None):
    """Two bounded-memory passes over exact versions; all active-view samples."""
    if type(bins) is not int or not 1 <= bins <= 500:
        raise ValueError("Choose between 1 and 500 bins")
    names = list(dict.fromkeys([channel, *(filters or {})]))
    metadata = {c["name"]: c for c in store.channels(database)}
    inputs = {name: metadata[name]["version_id"] for name in names}
    lo, hi, valid, rows = np.inf, -np.inf, 0, 0

    def chunks():
        batches = store.batches(database, [channel], filters=filters, canceled=cancel, expected_versions=inputs)
        try:
            for batch in batches:
                _check(cancel)
                try:
                    y = np.asarray(batch.column(channel).to_numpy(zero_copy_only=False), dtype=float)
                except (ValueError, TypeError) as error:
                    raise ValueError("Choose numeric signal and axis channels") from error
                yield y, y[np.isfinite(y)]
        finally:
            batches.close()

    for all_values, finite in chunks():
        rows += len(all_values)
        valid += len(finite)
        if len(finite):
            lo, hi = min(lo, float(finite.min())), max(hi, float(finite.max()))
        if progress:
            progress(rows)
    edges = np.histogram_bin_edges([lo, hi] if valid else [], bins=bins)
    counts = np.zeros(bins, dtype=np.int64)
    for _, finite in chunks():
        counts += np.histogram(finite, bins=edges)[0]
    _check(cancel)
    return {"name": channel, "counts": counts, "edges": edges, "rows": rows,
            "valid_rows": valid, "excluded_rows": rows - valid, "inputs": inputs,
            "unit": metadata[channel]["unit"] or ""}
