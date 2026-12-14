"""Build piecewise planar fault ribbons from traces and a down-dip vector."""

from pathlib import Path
from uuid import uuid4

import numpy as np

from ..terraworkbench_core.inversion_viewer import ColorState
from ..terraworkbench_core.scene_drop_read import checkpoint
from .scene_planar import polygon_asset


def fault_asset(trace_name, destination, traces, dip, azimuth, depth, scene, *, cancel=None):
    if not (1 <= dip <= 90 and 0 <= azimuth <= 360 and depth > 0):
        raise ValueError("Fault ribbon requires a dip of 1–90°, azimuth of 0–360° and positive depth")
    radians = np.deg2rad(azimuth)
    run = depth / np.tan(np.deg2rad(dip)) if dip < 90 else 0.
    offset = np.array([run * np.sin(radians), run * np.cos(radians), -depth])
    records = []
    for trace in traces:
        checkpoint(cancel)
        for a, b in zip(trace[:-1], trace[1:]):
            if np.linalg.norm(np.cross(b - a, offset)) > 1e-10:
                records.extend(((np.stack((a, b, b + offset)), 0., len(records)),
                                (np.stack((a, b + offset, a + offset)), 0., len(records) + 1)))
    if not records:
        raise ValueError("The fault traces did not form usable faces")
    path = Path(destination) / f"scene-fault-{uuid4().hex}.gpkg"
    packed = polygon_asset(path, path, records, ColorState.from_values("context", [0.]), scene,
                           palette={"0": "#e99054"}, kind="fault_ribbon", cancel=cancel)
    packed["record"]["context"]["context_0"][0] = trace_name
    packed["record"]["fault"] = dict(trace=trace_name, dip=dip, azimuth=azimuth, depth=depth)
    return packed
