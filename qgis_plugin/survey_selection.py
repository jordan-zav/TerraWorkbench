"""Resolve deliberate map selections to immutable workspace row identities."""

import json
from pathlib import Path

import numpy as np
from qgis.core import QgsProject

from .survey_map_layers import survey_layer_database
from ..terraworkbench_core.survey_jobs import read_channels


def selected_survey_rows(iface, store, database, *, line_channel=None, controls=False):
    layer = iface.activeLayer() if iface is not None else None
    identity = survey_layer_database(QgsProject.instance(), layer)
    if (
        not identity
        or Path(identity[0]).resolve() != store.root.resolve()
        or identity[1] != database
    ):
        raise ValueError(
            "Select features on a map layer belonging to this survey workspace."
        )
    features = list(layer.getSelectedFeatures())
    if not features:
        raise ValueError(
            "Select calibration samples or control lines on the map first."
        )
    current = {c["name"]: c["version_id"] for c in store.channels(database)}
    expected = json.loads(layer.customProperty("TerraWorkbench/sourceVersions", "{}"))
    if not expected or any(current.get(n) != v for n, v in expected.items()):
        raise ValueError(
            "The map has no current row/version identity; rebuild the survey map before calibrating."
        )
    source_field = layer.customProperty("TerraWorkbench/sourceRowField", "")
    count = next(d["rows"] for d in store.databases() if d["id"] == database)
    if source_field and source_field in layer.fields().names() and not controls:
        raw = [f[source_field] for f in features]
        if any(v is None or float(v) != int(v) for v in raw):
            raise ValueError(
                "Map sample identities are not original integer row indices."
            )
        rows = np.unique(np.asarray(raw, dtype=np.int64))
        if rows.min() < 0 or rows.max() >= count:
            raise ValueError("Map row identities fall outside the survey database.")
        return rows, {
            "kind": "sample_selection",
            "rows": len(rows),
            "input_versions": expected,
        }
    if "line_id" not in layer.fields().names() or not line_channel:
        raise ValueError(
            "Select line features to accept controls; sample FIDs are never interpreted as line or row indices."
        )
    if layer.customProperty("TerraWorkbench/lineChannel", "") != line_channel:
        raise ValueError(
            "The selected map uses another line channel; rebuild it with the reviewed navigation lines."
        )
    lines = sorted({str(f["line_id"]) for f in features})
    values = read_channels(store, database, [line_channel])[line_channel]
    rows = np.flatnonzero(np.isin(values.astype(str), lines))
    if not len(rows):
        raise ValueError(
            "Selected map lines do not match the current workspace line channel."
        )
    return rows, {
        "kind": "explicit_control_selection" if controls else "line_selection",
        "lines": lines,
        "input_versions": expected,
        "automatic_promotion": False,
    }
