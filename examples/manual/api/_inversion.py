"""Small inversion and persisted result used by the corresponding tutorials."""

import json

import numpy as np
from terraworkbench_core import api

from _common import raster


def invert(output, kind):
    quantity = "gravity_anomaly" if kind == "gravity" else "magnetic_anomaly"
    field, x, y = raster(quantity)
    rows = slice(44, 53, 4)
    xx, yy = np.meshgrid(x[rows], y[rows])
    observed = field[rows, rows].ravel()
    xyz = np.column_stack((xx.ravel(), yy.ravel(), np.full(observed.size, 100.)))
    sigma = .1 if kind == "gravity" else 10.
    destination = output / kind
    result = api.run_inversion_workflow(
        kind, xyz, observed, np.full(observed.size, sigma), output_directory=destination,
        crs="EPSG:32718", cell_xy=400., cell_z=200., depth=600., padding=1,
        iterations=2, max_cells=2000, regional_prediction=np.full(observed.size, np.median(observed)),
    )
    assert result.predicted.shape == observed.shape and np.isfinite(result.predicted).all()
    files = ["model.npz", "model.vtk", "data.csv", "run.json"]
    assert all((destination / name).is_file() for name in files)
    manifest = json.loads((destination / "run.json").read_text(encoding="utf-8"))
    summary = {"kind": kind, "observations": int(observed.size), "files": files,
               "state": manifest["state"], "weighted_rms": float(result.diagnostics["weighted_rms"]),
               "target_reached": bool(result.diagnostics["target_reached"])}
    return destination, summary
