"""Run the survey elevation job and reuse existing scene flight publication."""

import csv
from pathlib import Path
from uuid import uuid4

import numpy as np

from ..terraworkbench_core.inversion_scene import checkpoint
from ..terraworkbench_core.inversion_viewer import ColorState, default_color_limits
from ..terraworkbench_core.scene_drop_detect import Detection
from ..terraworkbench_core.survey_dem import (
    GeoidUnavailable, blend_terrain, clearance_statistics, egm2008_height, grid_terrain, isolated_spikes,
    residual_statistics, terrain_observations,
)
from ..terraworkbench_core.survey_store import available_name
from .scene_context import VectorContext
from .scene_drop_import import build_asset
from .scene_flight import flight_asset
from .survey_dem_raster import (
    copernicus_at_points, copernicus_on_grid, open_copernicus, write_grid,
)
from .survey_dem_source import database_heights


def survey_dem_job(source, reference_path, destination, scene, options, *, cancel=None):
    """Create a new run directory and produce referenced terrain or flight clearance."""
    crs = scene["crs"]
    if isinstance(source, tuple):
        store, database, fields = source
        source = database_heights(store, database, crs, fields, connect=options["mode"] != "station", canceled=cancel)
    checkpoint(cancel)
    reference = open_copernicus(reference_path)
    mode = options["mode"]
    heights = terrain_observations(source.height, source.altimeter if mode == "radar" else None)
    if not np.isfinite(heights).any():
        raise ValueError("The selected channels contain no usable heights.")
    z, conversion = egm2008_height(source.xy, heights, crs, options["reference"], options["undulation"])
    directory = Path(destination) / f"survey-dem-{uuid4().hex[:12]}"
    common = dict(directory=directory, conversion=conversion, reference_path=str(reference_path), mode=mode)
    if mode == "clearance":
        return dict(common, **_clearance_job(source, reference, z, directory, scene, options, cancel))
    return dict(common, **_terrain_job(source, reference, z, directory, scene, options, cancel))


def _terrain_job(source, reference, terrain, directory, scene, options, cancel):
    xy, tracks = source.xy, source.tracks
    spikes = isolated_spikes(xy, terrain, tracks, options["spike"])
    terrain[spikes] = np.nan
    usable = np.isfinite(terrain)
    # Keep interrupted tracks interrupted when an observation was rejected.
    index = np.cumsum(usable) - 1
    groups = []
    for track in tracks:
        for run in np.split(track, np.flatnonzero(~usable[track])):
            valid_run = run[usable[run]]
            if len(valid_run) > 1:
                groups.append(index[valid_run])
    cell, radius = options["cell"], options["radius"]
    x, y, surface, distance = grid_terrain(xy[usable], terrain[usable], groups, cell, radius, cancel=cancel)
    comparison = copernicus_on_grid(reference, x, y, cell, scene["crs"])
    difference = surface - comparison
    stats = residual_statistics(difference)
    finite = np.isfinite(surface)
    coverage = stats["count"] / int(finite.sum()) if finite.any() else 0.
    acceptable = (coverage >= .8 and stats["count"] >= 10 and not stats.get("possible_datum_offset")
                  and max(abs(stats["p05"]), abs(stats["p95"])) <= options["fusion_tolerance"])
    grids = {"survey_terrain": surface}
    if stats["count"]:
        grids["difference"] = difference
    if options["fusion"] and acceptable:
        grids["derived_fusion"] = blend_terrain(surface, comparison, distance, radius)
    directory.mkdir()
    paths = {}
    for product, data in grids.items():
        checkpoint(cancel)
        path = directory / f"{product}.tif"
        write_grid(path, x, y, cell, data, scene["crs"], product)
        paths[product] = path
    surface_asset, display_grid_missing = None, False
    if scene.get("attach"):
        datum, vertical = scene.get("vertical_datum"), scene["vertical"]
        path = paths["survey_terrain"] if datum == "EGM2008" else None
        if vertical == "ellipsoidal":
            positions = np.column_stack((np.tile(x, len(y)), np.repeat(y, len(x))))[finite.ravel()]
            try:
                correction, _ = egm2008_height(positions, np.zeros(len(positions)), scene["crs"],
                                               "ellipsoidal", options["undulation"])
            except GeoidUnavailable:
                display_grid_missing = True
            else:
                visual = surface.copy()
                visual[finite] -= correction
                datum = "WGS 84 ellipsoid"
                path = directory / "survey_terrain_ellipsoidal.tif"
                write_grid(path, x, y, cell, visual, scene["crs"], "survey_terrain", datum=datum)
                paths["survey_terrain_ellipsoidal"] = path
        if path is not None:
            detection = Detection("raster", (path,), metadata={"vertical_datum": datum, "title": options["terrain_title"]})
            surface_asset = build_asset(detection, dict(kind="raster", crs=scene["crs"], scene_crs=scene["crs"],
                                        vertical=vertical, ve=scene["ve"], pivot=scene["pivot"]), directory,
                                        cancel=cancel)
    return dict(paths=paths, surface_asset=surface_asset, statistics=stats, rejected=int(spikes.sum()),
                display_grid_missing=display_grid_missing, missing=int((~usable & ~spikes).sum()),
                coverage=coverage, fusion_requested=options["fusion"],
                fusion_tolerance=options["fusion_tolerance"], cell=cell, radius=radius)


def _clearance_job(source, reference, z, directory, scene, options, cancel):
    sampled = copernicus_at_points(reference, source.xy, scene["crs"])
    values, lines = clearance_statistics(z, sampled, source.lines, options["threshold"], tracks=source.tracks)
    if not np.isfinite(values).any():
        raise ValueError("No usable sensor readings overlap valid Copernicus cells.")
    directory.mkdir()
    rows = directory / "clearance.csv"
    names = {i: name for name, indices in source.lines.items() for i in indices}
    with rows.open("x", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(("source_row", "line", "x", "y", "sensor_egm2008_m", "copernicus_m", "clearance_m", "below_threshold"))
        for i, (x, y) in enumerate(source.xy):
            checkpoint(cancel)
            writer.writerow((source.source_rows[i], names[i], x, y, *[
                float(item) if np.isfinite(item) else "" for item in (z[i], sampled[i], values[i])
            ], int(values[i] < options["threshold"]) if np.isfinite(values[i]) else ""))
    packed = None
    if options["add_flight"]:
        display_z, display_vertical = z, "orthometric"
        if scene["vertical"] == "ellipsoidal":
            if options["reference"] == "ellipsoidal":
                display_z = source.height
            else:
                correction, _ = egm2008_height(source.xy, np.zeros_like(z), scene["crs"],
                                               "ellipsoidal", options["undulation"])
                display_z = z - correction
            display_vertical = "ellipsoidal"
        packed = _clearance_flight(source, display_z, values, directory, scene, options, display_vertical, cancel)
    channel = None
    if source.database is not None:
        store, database, versions, length = source.database
        channel = available_name("clearance_m", {row["name"] for row in store.channels(database, include_archived=True)})
        aligned = np.full(length, np.nan)
        aligned[source.source_rows] = values
        store.publish_channels(database, {channel: aligned}, units={channel: "m"}, inputs=versions,
                               provenance=dict(operation="copernicus_clearance", reference="EGM2008",
                                               copernicus_file=reference.GetDescription(),
                                               vertical_input=options["reference"], geoid_undulation=options["undulation"]),
                               canceled=cancel)
    return dict(paths={}, flight=packed, rows=rows, lines=lines, threshold=options["threshold"], channel=channel)


def _clearance_flight(source, z, values, folder, scene, options, vertical, cancel):
    xyz = np.column_stack((source.xy, z))
    records, attrs = [], {}
    names = {i: line for line, indices in source.lines.items() for i in indices}
    for track in source.tracks:
        for a, b in zip(track[:-1], track[1:]):
            if np.isfinite(values[[a, b]]).all():
                fid = len(records)
                minimum = float(min(values[a], values[b]))
                attrs[fid] = {"line": names[a], "clearance_m": minimum}
                records.append((xyz[[a, b]], minimum, fid))
    kind = "line" if records else "point"
    if not records:
        for index in np.flatnonzero(np.isfinite(values)):
            fid = len(records)
            attrs[fid] = {"line": names[index], "clearance_m": float(values[index])}
            records.append((xyz[[index]], values[index], fid))
    threshold = options["threshold"]
    lo, hi = default_color_limits("context", values[np.isfinite(values)])
    lo, hi = min(lo, threshold-1), max(hi, threshold+1)
    state = ColorState("context", (lo, hi), "custom", stops=((lo, "#c12736"), (threshold, "#f3b238"), (hi, "#168fb0")))
    context = VectorContext(options["clearance_title"], "clearance_m", kind, records, attrs, state)
    settings = dict(dem=None, terrain=(), radar=False, posts=False, profile="", units="m", vertical=vertical)
    packed = flight_asset(context, folder, settings, scene, cancel=cancel)
    packed["vertical_datum"] = "EGM2008" if vertical == "orthometric" else "WGS 84 ellipsoid"
    return packed
