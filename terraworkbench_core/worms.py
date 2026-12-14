"""Conservative, deterministic links between existing continuation lineaments.

Coordinates and continuation heights use metres in a declared projected CRS.
No interpolation across NoData, continuation or source-depth inversion occurs.
"""
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np


def _samples(points, spacing, budget):
    lengths = np.linalg.norm(np.diff(points, axis=0), axis=1)
    count = np.maximum(1, np.ceil(lengths / spacing).astype(int))
    if count.sum() + 1 > budget:
        raise ValueError("Line sampling budget exceeded")
    return np.concatenate([a + (b-a)*np.arange(n)[:, None]/n
                           for a, b, n in zip(points[:-1], points[1:], count)] + [points[-1:]])


def _near_fraction(samples, points, distance):
    # Segment distances, rather than vertex distances, avoid sampling artefacts.
    best = np.full(len(samples), np.inf)
    for a, b in zip(points[:-1], points[1:]):
        vector = b-a
        squared = float(vector @ vector)
        t = np.clip((samples-a) @ vector / squared, 0, 1) if squared else 0
        delta = samples-(a + np.asarray(t)[..., None]*vector)
        best = np.minimum(best, np.linalg.norm(delta, axis=1))
    return float(np.mean(best <= distance)), float(np.median(best))


def connect_worms(lines, *, crs, height_frame, field_kind, distance_tolerance,
                  sampling_step, minimum_overlap=0.5, maximum_angle=30.,
                  height_unit="m", continuation_heights=None,
                  max_pairs=100000, max_samples=10000, max_lines=5000, canceled=None):
    """Link only unique candidates at adjacent *declared* heights.

    Each record has id, height, coordinates (Nx2), optional supported Boolean.
    Declare empty heights using supported=False records (coordinates still
    required). Unsupported lines never link; no skipping missing levels.
    Direction is the undirected principal axis; overlap is the minimum of both
    length-sampled fractions within the distance tolerance. All passing pairs
    survive, with ambiguity if either endpoint has multiple candidates.
    """
    distance, step, angle, overlap = map(float, (distance_tolerance, sampling_step,
                                               maximum_angle, minimum_overlap))
    if (not crs or not str(height_frame).strip() or height_unit != "m"
            or field_kind not in ("GRAV", "MAG")
            or not np.isfinite([distance, step, angle, overlap]).all()
            or distance <= 0 or step <= 0 or step > distance/2
            or not 0 <= angle < 90 or not 0 < overlap <= 1):
        raise ValueError("Declare CRS, height frame, GRAV/MAG, metres and valid tolerances; sampling <= distance/2")
    if any(isinstance(v, bool) or int(v) != v or v <= 0 for v in (max_pairs, max_samples, max_lines)):
        raise ValueError("Positive integer budgets required")
    from pyproj import CRS
    reference = CRS.from_user_input(crs)
    if not reference.is_projected or any(a.unit_conversion_factor != 1 for a in reference.axis_info):
        raise ValueError('Worm connections require a projected metre CRS')
    records, geometry, seen = [], {}, set()
    for item in lines:
        if len(records) >= max_lines:
            raise ValueError('Line budget exceeded')
        if canceled and canceled():
            raise InterruptedError('Worm connection canceled')
        identifier = str(item['id'])
        points = np.asarray(item['coordinates'], float)
        height = float(item['height'])
        if (identifier in seen or not identifier or not np.isfinite(height) or height < 0
                or points.ndim != 2 or points.shape[1] != 2 or len(points) < 2
                or not np.isfinite(points).all() or np.linalg.norm(np.diff(points, axis=0)) == 0):
            raise ValueError("Unique IDs, nonnegative heights and finite nondegenerate Nx2 lines required")
        supported = item.get('supported', True)
        if not isinstance(supported, (bool, np.bool_)):
            raise ValueError("supported must be Boolean; split lines at NoData before linking")
        seen.add(identifier)
        samples = _samples(points, step, max_samples)
        _, _, vectors = np.linalg.svd(samples-samples.mean(axis=0), full_matrices=False)
        geometry[identifier] = (points, samples, vectors[0])
        records.append(dict(id=identifier, height=height, coordinates=points.tolist(), supported=bool(supported),
                            attributes=item.get('attributes', {})))
    records.sort(key=lambda r: (r['height'], r['id']))
    heights = sorted({r['height'] for r in records})
    if continuation_heights is not None:
        declared = list(map(float, continuation_heights))
        if (len(set(declared)) != len(declared) or not np.isfinite(declared).all()
                or any(v < 0 for v in declared) or not set(heights) <= set(declared)):
            raise ValueError('Declare unique nonnegative continuation heights covering every line')
        heights = sorted(declared)
    candidates, tested = [], 0
    for lower, upper in zip(heights[:-1], heights[1:]):
        bottom = [r for r in records if r['height'] == lower and r['supported']]
        top = [r for r in records if r['height'] == upper and r['supported']]
        tested += len(bottom)*len(top)
        if tested > max_pairs:
            raise ValueError("Candidate pair budget exceeded")
        for a in bottom:
            if canceled and canceled():
                raise InterruptedError("Worm connection canceled")
            for b in top:
                pa, sa, va = geometry[a['id']]
                pb, sb, vb = geometry[b['id']]
                direction = float(np.degrees(np.arccos(np.clip(abs(va @ vb), 0, 1))))
                if direction > angle:
                    continue
                fa, da = _near_fraction(sa, pb, distance)
                fb, db = _near_fraction(sb, pa, distance)
                if min(fa, fb) < overlap:
                    continue
                candidates.append(dict(lower=a['id'], upper=b['id'], overlap=min(fa, fb),
                                       distance=max(da, db), angle=direction,
                                       coordinates=[[*sa.mean(axis=0).tolist(), lower],
                                                    [*sb.mean(axis=0).tolist(), upper]]))
        pair = [c for c in candidates if c['coordinates'][0][2] == lower]
        lower_counts = Counter(c['lower'] for c in pair)
        upper_counts = Counter(c['upper'] for c in pair)
        for c in pair:
            c['ambiguous'] = lower_counts[c['lower']] > 1 or upper_counts[c['upper']] > 1
            c['accepted'] = not c['ambiguous']
        # Crossing centroid connectors are a warning, never a forced topology.
        unique = [c for c in pair if c['accepted']]
        if len(unique)*(len(unique)-1)//2 > max_pairs:
            raise ValueError('Crossing check budget exceeded')
        for i, c in enumerate(unique):
            for d in unique[i+1:]:
                a, b = np.asarray(c['coordinates'])[:, :2]
                p, q = np.asarray(d['coordinates'])[:, :2]
                matrix = np.column_stack((b-a, p-q))
                if abs(np.linalg.det(matrix)) > np.finfo(float).eps:
                    t, u = np.linalg.solve(matrix, p-a)
                    if 0 < t < 1 and 0 < u < 1:
                        for link in (c, d):
                            link.update(ambiguous=True, accepted=False, crossing=True)
    parent = {r['id']: r['id'] for r in records}

    def root(key):
        while parent[key] != key:
            key = parent[key]
        return key

    for c in candidates:
        if c['accepted']:
            parent[root(c['upper'])] = root(c['lower'])
    components = defaultdict(list)
    for r in records:
        components[root(r['id'])].append(r)
    for r in records:
        component = components[root(r['id'])]
        r.update(track_id=root(r['id']), persistence_levels=len({s['height'] for s in component}),
                 height_span=max(s['height'] for s in component)-min(s['height'] for s in component))
    recipe = dict(crs=reference.to_string(), height_frame=str(height_frame), height_unit=height_unit,
                  field_kind=field_kind, vertical_axis='continuation_height_positive_up_not_source_depth',
                  distance_tolerance=distance, sampling_step=step, minimum_overlap=overlap,
                  maximum_angle=angle, max_pairs=max_pairs, max_samples=max_samples,
                  max_lines=max_lines,
                  continuation_heights=heights,
                  input_sha256=hashlib.sha256(json.dumps(records, sort_keys=True, allow_nan=False).encode()).hexdigest(),
                  core_source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    return dict(lines=records, candidates=candidates, recipe=recipe,
                summary=dict(tested_pairs=tested, accepted=sum(c['accepted'] for c in candidates),
                             ambiguous=sum(c['ambiguous'] for c in candidates),
                             unsupported=sum(not r['supported'] for r in records)))


def write_worms_geojson(path, result):
    """Export 3-D candidate connectors; Z is continuation height, not depth."""
    features = [dict(type='Feature', geometry=dict(type='LineString', coordinates=c['coordinates']),
                     properties={k: v for k, v in c.items() if k != 'coordinates'})
                for c in result['candidates']]
    with Path(path).open('x', encoding='utf-8') as stream:
        json.dump(dict(type='FeatureCollection', features=features, recipe=result['recipe'],
                       lines=result['lines'], summary=result['summary']), stream, allow_nan=False, indent=2)
