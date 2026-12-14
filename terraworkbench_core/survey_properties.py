"""Read-only survey inventory, cached by catalogue snapshot; no Qt imports."""

from collections import OrderedDict
from dataclasses import asdict, replace
import copy
import csv
from hashlib import sha256
from importlib import import_module
import io
import json
import multiprocessing
from multiprocessing import spawn
from pathlib import Path, PureWindowsPath
import sys
from tempfile import TemporaryDirectory
from threading import RLock
import traceback
from types import SimpleNamespace

import numpy as np

from .survey_map import (
    build_survey_map, survey_map_channels, _number, _line_kind, _line_label,
    BoundaryPlan, _axial, _boundary_plan, _classify, _positive_metadata, _shapely_boundary,
    _spacing_records, _time_order, _working_coordinates,
)

_CACHE = OrderedDict()
_LOCK = RLock()
_BOUNDARY_SPAWN_LOCK = RLock()
_DETAIL_THRESHOLD = 500_000


def _boundary_worker(request_path):
    path = Path(request_path)
    request = json.loads(path.read_text(encoding='utf8'))
    root = path.parent
    plan = BoundaryPlan(**request['plan'])

    def geometries():
        with (root / 'segments.xy').open('rb') as stream:
            for count in request['counts']:
                yield np.fromfile(stream, dtype='float64', count=count * 2).reshape(-1, 2)

    def samples():
        return np.memmap(root / 'projected.xy', dtype='float64', mode='r').reshape(-1, 2)

    boundary = _shapely_boundary(geometries() if request['counts'] else (),
                                 samples, plan, request['factor'])
    (root / 'boundary.wkb').write_bytes(boundary.wkb)


def _boundary_process_entry(paths, request_path, error_log_path):
    sys.path[:0] = paths
    try:
        _boundary_worker(request_path)
    except Exception:
        Path(error_log_path).write_text(traceback.format_exc(), encoding='utf8')
        raise SystemExit(1)


def _boundary_python():
    python = Path(sys.executable)
    if not python.name.lower().startswith('python'):
        prefix = Path(sys.base_prefix)
        # The windowless CPython launcher keeps a QGIS Desktop task in the background.
        candidates = (prefix / 'pythonw.exe', prefix / 'python.exe',
                      prefix / 'bin' / f'python{sys.version_info.major}.{sys.version_info.minor}')
        python = next((path for path in candidates if path.is_file()), None)
        if python is None:
            raise RuntimeError('Could not locate a Python interpreter for cancellable survey geometry.')
    return python


def _interruptible_boundary(root, plan, factor, counts, canceled):
    """Keep the indivisible GEOS calls in a child owned by this task."""
    request = root / 'boundary.json'
    error_log = root / 'boundary-error.log'
    request.write_text(json.dumps(dict(plan=asdict(plan), factor=factor, counts=counts)), encoding='utf8')
    context = multiprocessing.get_context('spawn')
    python = _boundary_python()
    package_root = str(Path(__file__).resolve().parents[1])
    # Spawn must import the target before calling it. The host can load the
    # plugin under a dynamic package name from an arbitrary folder.
    with _BOUNDARY_SPAWN_LOCK:
        previous_executable = spawn.get_executable()
        sys.path.insert(0, package_root)
        try:
            if python != Path(sys.executable):
                context.set_executable(str(python))
            entry = import_module('terraworkbench_core.survey_properties')._boundary_process_entry
            paths = [p for p in sys.path if isinstance(p, str) and p]
            worker = context.Process(target=entry, args=(paths, str(request), str(error_log)))
            worker.start()
        finally:
            context.set_executable(previous_executable)
            sys.path.remove(package_root)
    try:
        while True:
            if canceled():
                raise InterruptedError('Survey properties cancelled')
            worker.join(timeout=.15)
            status = worker.exitcode
            if status is not None:
                break
    finally:
        if worker.is_alive():
            worker.kill()
            worker.join()
        worker.close()
    if status:
        detail = error_log.read_text(encoding='utf8').strip().splitlines() if error_log.exists() else []
        raise RuntimeError(detail[-1] if detail else f'Survey boundary process exited with status {status}.')
    return (root / 'boundary.wkb').read_bytes()


def _cancellable_map_boundary(lines, samples, plan, factor, *, canceled, progress):
    """Run the small-survey map contour with the original inputs in the worker."""
    with TemporaryDirectory(prefix='tw-properties-') as folder:
        root = Path(folder)
        counts = []
        with (root / 'segments.xy').open('wb') as stream:
            for line in lines:
                if canceled():
                    raise InterruptedError('Survey properties cancelled')
                np.asarray(line, dtype='float64').tofile(stream)
                counts.append(len(line))
        if not counts or not plan.spacing_m:
            np.asarray(samples, dtype='float64').tofile(root / 'projected.xy')
        if progress:
            progress(95)
        return SimpleNamespace(wkb=_interruptible_boundary(root, plan, factor, counts, canceled))


def _numeric(values):
    import pyarrow as pa

    if pa.types.is_integer(values.type) or pa.types.is_floating(values.type):
        return values.to_numpy(zero_copy_only=False).astype(float, copy=False)
    return _number(values.to_pylist())


def _complete_geometry(store, database, nav, metadata, rows, canceled, progress, *, calculate_boundary=True):
    """Spool navigation in source order and reuse the map's full-resolution rules."""
    from pyproj import CRS, Transformer

    def check():
        if canceled and canceled():
            raise InterruptedError('Survey properties cancelled')

    source = CRS.from_user_input(nav.crs)
    geographic = source.is_geographic
    names = list(dict.fromkeys(n for n in (nav.x, nav.y, nav.line, nav.line_type,
                                          nav.fiducial, nav.time) if n))
    with TemporaryDirectory(prefix='tw-properties-') as folder:
        root = Path(folder)
        lines = {}
        clock_is_numeric = True
        center_sum = 0j
        latitude_count = 0
        scanned = 0
        raw_path, lat_path = root / 'source.xy', root / 'latitude.bin'
        with raw_path.open('wb') as raw, lat_path.open('wb') as lat:
            for batch in store.batches(database, names, canceled=canceled):
                check()
                xy = np.column_stack((_numeric(batch.column(nav.x)), _numeric(batch.column(nav.y))))
                valid = np.isfinite(xy).all(axis=1)
                if geographic:
                    valid &= (np.abs(xy) <= [180, 90]).all(axis=1)
                    center_sum += np.exp(1j * np.deg2rad(xy[valid, 0])).sum()
                    latitude_count += int(valid.sum())
                    xy[valid, 1].tofile(lat)
                xy[valid].tofile(raw)
                if nav.line:
                    fid = _numeric(batch.column(nav.fiducial)) if nav.fiducial else np.full(len(batch), np.nan)
                    clock = _numeric(batch.column(nav.time)) if nav.time else np.full(len(batch), np.nan)
                    date_clock = np.full(len(batch), np.nan)
                    if nav.time:
                        values = batch.column(nav.time)
                        clock_is_numeric &= bool(np.isfinite(clock).all())
                        if not np.isfinite(clock).all() or not (str(values.type).startswith(('int', 'uint', 'float', 'double'))):
                            date_clock = _time_order([None, *values.to_pylist()])[1:]
                    encoded = batch.column(nav.line).dictionary_encode()
                    codes = encoded.indices.fill_null(-1).to_numpy(zero_copy_only=False)
                    labels = [_line_label(value) for value in encoded.dictionary.to_pylist()]
                    normalized = list(dict.fromkeys(label for label in labels if label is not None))
                    label_codes = {label: i for i, label in enumerate(normalized)}
                    lookup = np.asarray([label_codes.get(label, -1) for label in labels] + [-1])
                    codes = lookup[codes]
                    order = np.argsort(codes, kind='stable')
                    breaks = np.flatnonzero(np.diff(codes[order])) + 1
                    groups = sorted(np.split(order, breaks), key=lambda indexes: indexes[0])
                    for indexes in groups:
                        code = codes[indexes[0]]
                        if code < 0:
                            continue
                        label = normalized[code]
                        if label not in lines:
                            lines[label] = (root / f'line-{len(lines)}.bin', set())
                        path, types = lines[label]
                        with path.open('ab') as output:
                            np.column_stack((xy[indexes], fid[indexes], clock[indexes], date_clock[indexes])).tofile(output)
                        if nav.line_type:
                            types.update(_line_kind(value) for value in batch.column(nav.line_type).take(indexes).unique().to_pylist())
                scanned += len(batch)
                if progress:
                    progress(50 + 30 * scanned // rows)
        check()
        if geographic:
            if not latitude_count:
                raise ValueError('The survey has no valid longitude/latitude samples.')
            latitude = np.memmap(lat_path, dtype='float64', mode='r+', shape=(latitude_count,))
            middle = latitude_count // 2
            latitude.partition((middle - 1, middle) if latitude_count % 2 == 0 else middle)
            lat0 = float(latitude[middle] if latitude_count % 2 else (latitude[middle-1] + latitude[middle]) / 2)
            del latitude
            lon0 = np.degrees(np.angle(center_sum))
            metric = CRS.from_proj4(f'+proj=aeqd +lon_0={lon0} +lat_0={lat0} +datum=WGS84 +units=m')
            transform = Transformer.from_crs(source, metric, always_xy=True)
            factor = 1.0

            def project(xy):
                valid = np.isfinite(xy).all(axis=1) & (np.abs(xy) <= [180, 90]).all(axis=1)
                output = np.full_like(xy, np.nan)
                if valid.any():
                    output[valid] = np.column_stack(transform.transform(*xy[valid].T))
                return output
        else:
            _, _, factor = _working_coordinates(nav.crs, np.empty((0, 2)))

            def project(xy):
                return xy * factor

        nominal_steps, ordered = [], {}
        for i, (label, (path, types)) in enumerate(lines.items()):
            check()
            values = np.fromfile(path, dtype='float64').reshape(-1, 5)
            clock_column = 3 if clock_is_numeric else 4
            xy = project(values[:, :2])
            for column in (2, clock_column):
                key = values[:, column]
                if np.isfinite(key).all() and np.ptp(key) > 0:
                    xy = xy[np.argsort(key, kind='stable')]
                    break
            distances = np.linalg.norm(np.diff(xy, axis=0), axis=1)
            positive = distances[np.isfinite(distances) & (distances > 0)]
            step = float(np.median(positive)) if positive.size else None
            if step is not None:
                nominal_steps.append(step)
            with path.open('wb') as output:
                xy.tofile(output)
            ordered[label] = (path, types, step if positive.size >= 3 else None)
            if progress:
                progress(80 + 7 * (i + 1) // len(lines))

        nominal = float(np.median(nominal_steps)) if nominal_steps else 100.0
        descriptors, segments, records = {}, [], []
        parts_path = root / 'segments.xy'
        with parts_path.open('wb') as parts_file:
            for i, (label, (path, types, step)) in enumerate(ordered.items()):
                check()
                xy = np.fromfile(path, dtype='float64').reshape(-1, 2)
                valid = np.isfinite(xy).all(axis=1)
                if not valid.any():
                    continue
                distances = np.linalg.norm(np.diff(xy, axis=0), axis=1)
                distances_gap = ~np.isfinite(distances) | (distances > 10 * (step or nominal))
                parts = [part for part in np.split(xy, np.flatnonzero(distances_gap) + 1)
                         if len(part) > 1 and np.isfinite(part).all() and np.any(np.diff(part, axis=0))]
                vectors = []
                for part in parts:
                    differences = np.diff(part, axis=0)
                    vectors.append(differences)
                    length = float(np.linalg.norm(differences, axis=1).sum())
                    segments.append(SimpleNamespace(line=label, length_m=length, count=len(part)))
                    if calculate_boundary:
                        part.tofile(parts_file)
                    if np.linalg.norm(part[-1] - part[0]) > 1:
                        records.append((label, part[0].copy(), part[-1].copy(), length))
                all_vectors = np.concatenate(vectors) if vectors else np.empty((0, 2))
                descriptors[label] = dict(types=types - {None}, azimuth=_axial(all_vectors, np.linalg.norm(all_vectors, axis=1)))
                if progress:
                    progress(87 + 7 * (i + 1) // len(ordered))

        classes = _classify(descriptors, metadata.get('line_metadata', {}), _positive_metadata(metadata, 'LINE_DIRECTION'))
        kinds = {segment.line: classes.get(segment.line, ('other',))[0] for segment in segments}
        measured = {kind: _spacing_records([record for record in records if kinds.get(record[0]) == kind])
                    for kind in ('traverse', 'tie')}
        steps = sum(segment.count - 1 for segment in segments)
        km = sum(segment.length_m for segment in segments) / 1000
        metrics = dict(total_km=km, sample_distance_m=km * 1000 / steps if steps else None,
                       traverse_spacing_m=measured['traverse'][0], tie_spacing_m=measured['tie'][0],
                       heading_deg=measured['traverse'][1])
        if not calculate_boundary:
            return metrics, kinds, None

        from shapely import wkb

        plan = _boundary_plan(segments, measured, _positive_metadata(metadata, 'LINE_SPACING'), nominal)

        def geometries():
            with parts_path.open('rb') as parts_file:
                for segment in segments:
                    check()
                    yield np.fromfile(parts_file, dtype='float64', count=segment.count * 2).reshape(-1, 2)

        def samples():
            # GEOS's exact concave hull requires a single input geometry.
            projected = root / 'projected.xy'
            with raw_path.open('rb') as raw, projected.open('wb') as output:
                while (xy := np.fromfile(raw, dtype='float64', count=131072)).size:
                    check()
                    projected_xy = project(xy.reshape(-1, 2))
                    projected_xy[np.isfinite(projected_xy).all(axis=1)].tofile(output)
            return np.memmap(projected, dtype='float64', mode='r').reshape(-1, 2)

        check()
        if progress:
            progress(95)
        if canceled is not None:
            if not plan.spacing_m:
                samples()
            boundary_wkb = _interruptible_boundary(root, plan, factor,
                                                   [segment.count for segment in segments], canceled)
        else:
            boundary_wkb = _shapely_boundary(geometries(), samples, plan, factor).wkb
        check()
        return metrics, kinds, wkb.loads(boundary_wkb).area * factor**2 / 1e6


def survey_properties(store, database, *, line_channel_id=None, canceled=None, progress=None,
                      complete=True, stage=None):
    """Summarize current visible channels and full survey, ignoring view filters.

    Metric geometry follows the map's gap, ordering and coverage conventions.
    Missing geometry leaves numerical metrics unavailable, never in degrees.
    Only safe scalar provenance is exposed; paths and input IDs are excluded.
    """
    import pyarrow as pa
    import pyarrow.compute as pc

    if canceled and canceled():
        raise InterruptedError('Survey properties cancelled')
    row = next(d for d in store.databases() if d['id'] == database)
    channels = store.channels(database)
    if stage not in (None, 'inventory', 'metrics', 'detailed'):
        raise ValueError('Unknown survey properties stage.')
    detailed = ((complete or row['rows'] <= _DETAIL_THRESHOLD) if stage is None
                else stage != 'inventory')
    include_boundary = stage != 'metrics'
    key = (str(store.root), json.dumps(row, sort_keys=True),
           json.dumps(channels, sort_keys=True), line_channel_id, stage if stage is not None else detailed)
    with _LOCK:
        cached = None
        for candidate in ((key[:-1] + (True,), key) if stage is None else (key,)):
            if candidate in _CACHE:
                _CACHE.move_to_end(candidate)
                cached = copy.deepcopy(_CACHE[candidate])
                break
    if cached is not None:
        if progress:
            progress(100)
        return cached
    callback, last_progress = progress, -1

    def emit_progress(percent):
        nonlocal last_progress
        if percent > last_progress:
            last_progress = percent
            callback(percent)

    progress = emit_progress if callback else None
    nav, metadata = survey_map_channels(store, database)
    if line_channel_id:
        selected = next((c['name'] for c in channels if c['id'] == line_channel_id), None)
        if selected:
            nav = replace(nav, line=selected)
    has_geometry = bool(nav.x and nav.y and nav.crs)
    scan_limit = 50 if has_geometry and detailed else 99
    scanned = 0
    time_unit = next((c['unit'] for c in channels if c['name'] == nav.time), '')
    seconds = time_unit.casefold() in ('s', 'sec', 'second', 'seconds') or (
        metadata.get('text_import', {}).get('time_scale') in ('GPS', 'POSIX')
    )
    line_metadata = metadata.get('line_metadata', {})
    # Navigation resolves geometry first, then declared roles, then the same
    # unambiguous aliases used by the map. Do not retain superseded XY/line roles.
    navigation_roles = ('x', 'y', 'line', 'time', 'date', 'line_type', 'fiducial')
    roles = {v: k for k, v in metadata.get('channel_roles', {}).items()
             if k not in navigation_roles}
    for role in ('x', 'y', 'line', 'time', 'date', 'line_type', 'fiducial'):
        name = getattr(nav, role)
        if name:
            roles[next(c['id'] for c in channels if c['name'] == name)] = role
    nulls = {c['name']: 0 for c in channels}
    line_types = {}
    bounds = [np.inf, -np.inf, np.inf, -np.inf]
    paired_coordinates = 0
    time_sum, time_count, previous = 0., 0, None
    if progress:
        progress(0)
    for batch in store._batches(channels, canceled=canceled) if channels else ():
        lines = batch.column(nav.line) if nav.line else None
        same = None
        if nav.line:
            left, right = lines.slice(0, len(batch) - 1), lines.slice(1)
            equal = pc.equal(left, right)
            same = pc.fill_null(equal, False)
            # Updates only need the beginning of each run of identical labels/types.
            unchanged = pc.coalesce(equal, pc.and_(pc.is_null(left), pc.is_null(right)))
            kinds = batch.column(nav.line_type) if nav.line_type else None
            if kinds is not None:
                left, right = kinds.slice(0, len(batch) - 1), kinds.slice(1)
                unchanged = pc.and_(unchanged, pc.coalesce(
                    pc.equal(left, right), pc.and_(pc.is_null(left), pc.is_null(right))))
            starts = pa.array(np.r_[True, ~unchanged.to_numpy(zero_copy_only=False)])
            labels = lines.filter(starts).to_pylist()
            kinds = kinds.filter(starts).to_pylist() if kinds is not None else [None] * len(labels)
            for label, kind in zip(labels, kinds):
                label = _line_label(label)
                if label is not None:
                    detail = line_metadata.get(label, {})
                    declared = _line_kind(detail.get('kind') or detail.get('type')) or _line_kind(kind)
                    line_types[label] = declared or line_types.get(label, 'other')
        for name in nulls:
            values = batch.column(name)
            if pa.types.is_floating(values.type):
                nulls[name] += pc.sum(pc.is_nan(values)).as_py() or 0
            nulls[name] += values.null_count
        if nav.x and nav.y:
            coordinates = []
            for i, name in enumerate((nav.x, nav.y)):
                values = _numeric(batch.column(name))
                coordinates.append(values)
                finite = values[np.isfinite(values)]
                if finite.size:
                    bounds[2*i] = min(bounds[2*i], float(finite.min()))
                    bounds[2*i+1] = max(bounds[2*i+1], float(finite.max()))
            paired_coordinates += int((np.isfinite(coordinates[0]) & np.isfinite(coordinates[1])).sum())
        if nav.time:
            # Time is only reported for declared seconds or Arrow timestamps.
            values = batch.column(nav.time)
            clock = None
            if pa.types.is_timestamp(values.type):
                clock = _numeric(pc.cast(values, pa.timestamp('ns')).cast(pa.int64())) / 1e9
            elif seconds:
                clock = _numeric(values)
            if clock is not None:
                dt = np.diff(clock)
                good = np.isfinite(dt) & (dt > 0)
                if same is not None:
                    good &= same.to_numpy(zero_copy_only=False)
                time_sum += float(dt[good].sum())
                time_count += int(good.sum())
                first = lines[0].as_py() if lines is not None else 'survey'
                if previous is not None and first is not None and first == previous[1]:
                    gap = clock[0] - previous[0]
                    if np.isfinite(gap) and gap > 0:
                        time_sum += float(gap)
                        time_count += 1
                previous = (clock[-1], lines[-1].as_py() if lines is not None else 'survey')
        scanned += len(batch)
        if progress and row['rows']:
            progress(scanned * scan_limit // row['rows'])
    result = dict(general=dict(name=row['name'], source=PureWindowsPath(row['source']).name if not row['source'].startswith('derived:') else '',
        format=metadata.get('text_import', {}).get('mode') or PureWindowsPath(row['source']).suffix.lstrip('.'),
        imported=metadata.get('imported_at', row['created']), version=metadata.get('terraworkbench_version'), crs=nav.crs, crs_name=None),
        content=dict(samples=row['rows'], traverse=None, tie=None, other=None, total_km=None,
                     sample_distance_m=None, sample_time_s=time_sum/time_count if time_count else None,
                     traverse_spacing_m=None, tie_spacing_m=None, heading_deg=None),
        extent=dict(zip(('xmin', 'xmax', 'ymin', 'ymax'), [v if np.isfinite(v) else None for v in bounds])), channels=[])
    result['extent']['boundary_km2'] = None
    if nav.line:
        result['content'].update({kind: list(line_types.values()).count(kind) for kind in ('traverse', 'tie', 'other')})
    if nav.crs:
        from pyproj import CRS
        crs = CRS.from_user_input(nav.crs)
        authority = crs.to_authority()
        result['general']['crs'] = ':'.join(authority) if authority else None
        result['general']['crs_name'] = crs.name
    if has_geometry and paired_coordinates and nav.x == nav.y:
        raise ValueError('Choose distinct X and Y channels and a valid CRS.')
    if has_geometry and paired_coordinates and not detailed:
        result['geometry_mode'] = 'pending'
        if stage is None:
            for kind in ('traverse', 'tie', 'other'):
                result['content'][kind] = None
    elif has_geometry and paired_coordinates and row['rows'] > _DETAIL_THRESHOLD:
        metrics, kinds, area = _complete_geometry(
            store, database, nav, metadata, row['rows'], canceled, progress,
            calculate_boundary=include_boundary)
        for label, kind in kinds.items():
            if line_types.get(label) == 'other':
                line_types[label] = kind
        result['content'].update(metrics)
        result['extent']['boundary_km2'] = area
        if nav.line:
            result['content'].update({kind: list(line_types.values()).count(kind) for kind in ('traverse', 'tie', 'other')})
    elif has_geometry and paired_coordinates:
        if not include_boundary:
            def boundary_builder(*_):
                return None
        elif stage == 'detailed' and canceled is not None:
            from functools import partial
            boundary_builder = partial(_cancellable_map_boundary, canceled=canceled, progress=progress)
        else:
            boundary_builder = None
        survey = build_survey_map(
            store, database, channels=nav, canceled=canceled,
            boundary_builder=boundary_builder,
            scanned=(lambda count: progress(scan_limit + count * 35 // row['rows'])) if progress else None,
        )
        summary = survey.summary
        for segment in survey.segments:
            if line_types.get(segment.line) == 'other':
                line_types[segment.line] = segment.kind
        if nav.line:
            result['content'].update({kind: list(line_types.values()).count(kind) for kind in ('traverse', 'tie', 'other')})
        for name in ('total_km', 'traverse_spacing_m', 'tie_spacing_m'):
            result['content'][name] = summary[name]
        steps = sum(len(s.xy)-1 for s in survey.segments)
        result['content']['sample_distance_m'] = summary['total_km']*1000/steps if steps else None
        result['content']['heading_deg'] = summary['traverse_azimuth_deg']
        if include_boundary:
            result['extent']['boundary_km2'] = _boundary_area(survey)
    if stage == 'metrics' and has_geometry and paired_coordinates:
        result['geometry_mode'] = 'metrics'
    for c in channels:
        provenance = json.loads(c['provenance'])
        operation = provenance.get('operation', '')
        role = roles.get(c['id'], provenance.get('output_role', ''))
        result['channels'].append(dict(name=c.get('display_name', c['name']), role=role,
            type=c['data_type'], units=c['unit'], format=c.get('display_format', {}),
            origin='imported' if operation == 'import' else 'derived', operation=operation if operation != 'import' else '',
            nulls=int(nulls[c['name']])))
    if canceled and canceled():
        raise InterruptedError('Survey properties cancelled')
    # Fail closed if a background calculation raced a catalogue edit.
    if row != next(d for d in store.databases() if d['id'] == database) or channels != store.channels(database):
        raise ValueError('Survey changed; reopen properties')
    with _LOCK:
        _CACHE[key] = copy.deepcopy(result)
        while len(_CACHE) > 4:
            _CACHE.popitem(last=False)
    if progress:
        progress(100)
    return result


def _boundary_area(survey):
    from pyproj import CRS
    from shapely import wkb

    factor = CRS.from_wkt(survey.crs_wkt).axis_info[0].unit_conversion_factor
    return wkb.loads(survey.boundary.wkb).area * factor**2 / 1e6


def estimate_survey_area(store, database, *, line_channel_id=None, canceled=None):
    """Sum approximate flight strips without the expensive polygon dissolve."""

    def approximate(lines, samples, plan, _factor):
        from shapely.geometry import LineString, MultiPoint

        if lines and plan.spacing_m:
            area = 0.0
            for points, radius in zip(lines, plan.line_buffer_m):
                if canceled and canceled():
                    raise InterruptedError('Survey properties cancelled')
                line = LineString(points).simplify(plan.simplify_m, preserve_topology=False)
                area += line.buffer(radius, quad_segs=4).area
            return SimpleNamespace(area_km2=area / 1e6, method='sampled_flight_strips')
        # Without a defensible strip width, report the sampled convex envelope
        # explicitly. Collinear samples alone do not establish a coverage area.
        hull = MultiPoint(samples).convex_hull
        return SimpleNamespace(area_km2=hull.area / 1e6 if hull.area else None,
                               method='convex_hull_overview')

    nav, _ = survey_map_channels(store, database)
    if line_channel_id:
        selected = next((c['name'] for c in store.channels(database)
                         if c['id'] == line_channel_id), None)
        if selected:
            nav = replace(nav, line=selected)
    if not (nav.x and nav.y and nav.crs):
        return None
    survey = build_survey_map(store, database, channels=nav, canceled=canceled,
                              overview_budget=60_000, overview_spacing=True,
                              boundary_builder=approximate)
    provenance = json.dumps(dict(navigation=asdict(nav),
                                 versions=survey.summary['input_versions']), sort_keys=True)
    return dict(area_km2=survey.boundary.area_km2, method=survey.boundary.method,
                crs_wkt=survey.crs_wkt, vertices=survey.summary['overview_vertices'],
                snapshot_sha256=sha256(provenance.encode('utf8')).hexdigest())


def channels_csv(summary):
    """Portable UTF-8 CSV payload with JSON display-format settings."""
    output = io.StringIO(newline='')
    writer = csv.DictWriter(output, fieldnames=('name', 'role', 'type', 'units', 'format', 'origin', 'operation', 'nulls'))
    writer.writeheader()
    for channel in summary['channels']:
        writer.writerow({**channel, 'format': json.dumps(channel['format'], ensure_ascii=False)})
    return output.getvalue()
