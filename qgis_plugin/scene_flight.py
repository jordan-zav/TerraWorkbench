"""Convert a bounded flight survey snapshot into separately styled scene layers."""

from collections import defaultdict
from dataclasses import asdict, replace
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import numpy as np

from ..terraworkbench_core.inversion_scene import checkpoint
from ..terraworkbench_core.scene_interpretation import curtain_faces, flight_posts, profile_segments, terrain_elevations
from ..terraworkbench_core.inversion_viewer import ColorState
from .inversion_scene import write_scene


def flight_asset(context, destination, settings, scene, *, cancel=None):
    """Build sensor geometry, posts and profiles in a cancellable worker."""
    if settings["dem"]:
        from .scene_map_drape import terrain_faces

        terrain = terrain_faces(settings["dem"], scene["crs"], cancel)
    else:
        terrain = settings["terrain"]
    needs_ground = settings["radar"] or settings["posts"]
    if needs_ground:
        xy = np.concatenate([np.asarray(vertices)[:, :2] for vertices, _, _ in context.records])
        elevations = terrain_elevations(xy, terrain, cancel=cancel)
    cursor = 0
    groups = defaultdict(list)
    sensors, posts = [], []
    for index, (vertices, value, fid) in enumerate(context.records):
        checkpoint(cancel)
        attrs = context.attributes[fid]
        points = np.asarray(vertices, dtype=float).copy()
        ground = elevations[cursor:cursor + len(points)] if needs_ground else ()
        cursor += len(points)
        if settings["radar"]:
            points[:, 2] = np.where(points[:, 2] >= 0, ground + points[:, 2], np.nan)
        valid = np.isfinite(points[:, 2])
        if valid.all():
            sensors.append((points, value, fid))
        elif context.geometry == "line":
            indices = np.flatnonzero(valid)
            for run in np.split(indices, np.flatnonzero(np.diff(indices) > 1) + 1):
                if len(run) > 1:
                    sensors.append((points[run], value, fid))
        if settings["posts"]:
            stride = settings["stride"]
            station_ids = np.arange(len(points))[::stride]
            station_ids = station_ids[valid[station_ids]]
            if context.geometry != "point" or index % stride == 0:
                posts.extend((segment, value, fid) for segment in flight_posts(points[station_ids], ground[station_ids]))
        if settings["profile"]:
            group = attrs[settings["group"]] if settings["group"] else index
            order = attrs[settings["order"]] if settings["order"] else index
            groups[group].append((order, points, value))
    if not sensors:
        raise ValueError(settings["no_coverage"])
    contexts = [replace(context, records=sensors)]
    if posts:
        state = ColorState.from_values("context", [0.])
        contexts.append(replace(context, title=settings["posts_title"], geometry="line", records=posts,
                                field="", state=replace(state, ramp="custom",
                                                        stops=tuple((v, "#7890a0") for v in state.limits))))
    if settings["profile"]:
        contexts.extend(profile_contexts(context, groups, settings, cancel))
    xyz = np.concatenate([points for item in contexts for points, _, _ in item.records])
    low, high = xyz.min(axis=0), xyz.max(axis=0)
    pad = np.maximum(1. - (high - low), 0.) / 2
    bounds = np.stack((low - pad, high + pad))
    model = SimpleNamespace(bounds=bounds, crs=scene["crs"])
    data = dict(box=(), context=contexts, surfaces=(), voxels=None, vectors=None, terrain=None,
                property="value", units=settings["units"] or "1")
    path = Path(destination) / f"scene-flight-{uuid4().hex}.gpkg"
    record = write_scene(data, model, path, exaggeration=scene["ve"], pivot=scene["pivot"], cancel=cancel)
    record.update(imported=True, import_kind="flight", title=context.title,
                  color_state=asdict(context.state),
                  context_units={f"context_{i}": settings["units"] for i, item in enumerate(contexts) if item.field})
    record["context"] = {name: [*value[:3], asdict(value[3])] for name, value in record["context"].items()}
    reference = settings["vertical"] if settings["vertical"] != "scene" else scene["vertical"]
    return dict(source=str(path), record=record, bounds=bounds.tolist(), crs=model.crs,
                category="flight", vertical=reference)


def survey_traces(groups, is_point):
    for rows in groups.values():
        if is_point:
            rows.sort(key=lambda row: (row[0] is None, row[0]))
            yield np.concatenate([row[1] for row in rows]), np.asarray([row[2] for row in rows])
        else:
            for _, points, value in rows:
                yield points, np.full(len(points), value)


def profile_contexts(context, groups, settings, cancel):
    traces = survey_traces(groups, context.geometry == "point")
    segments = profile_segments(traces, settings["baseline"], settings["scale"], stride=settings["stride"],
                                max_lines=settings["max_lines"], cancel=cancel)
    base_rows, profile_rows = [], []
    for base, curve, value in segments:
        checkpoint(cancel)
        base_rows.append((base, 0., len(base_rows)))
        pieces = curtain_faces(base, curve) if settings["profile"] == "curtain" else (curve,)
        for points in pieces:
            profile_rows.append((points, value, len(profile_rows)))
    if not base_rows:
        raise ValueError(settings["no_profile"])
    geometry = "polygon" if settings["profile"] == "curtain" else "line"
    # Retain the chosen reference even when every sample equals it.
    base = replace(context, title=settings["baseline_title"], field="", geometry="line",
                   records=base_rows, attributes=None, state=ColorState.from_values("context", [0.]))
    profile = replace(context, title=settings["profile_title"], geometry=geometry, records=profile_rows, attributes=None,
                      state=replace(context.state, opacity=.7 if geometry == "polygon" else 1.))
    return [item for item in (base, profile) if item.records]
