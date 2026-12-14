"""Write canonical scene points and active model centres using PDAL LAS 1.4."""

import csv
import json
import os
from pathlib import Path
from shutil import which
import subprocess
from tempfile import TemporaryDirectory

import numpy as np
from qgis.core import QgsApplication, QgsFeatureRequest, QgsVectorLayer, QgsVectorLayerFeatureSource, QgsWkbTypes

from ..terraworkbench_core.scene_drop_read import checkpoint


def pdal_executable():
    directory = Path(QgsApplication.applicationDirPath())
    return which("pdal") or next(
        (str(path) for path in (directory / "pdal.exe", directory.parent / "bin" / "pdal.exe") if path.is_file()), None)


def point_sources(scene):
    """Snapshot layer sources on the GUI thread; model arrays are read-only here."""
    visible = set(scene.canvas.tw_visible_layers)
    models = {}
    sources = []
    for key, (entry, source, display) in scene.elements().items():
        layer = scene.box_layers.get(key, display)
        if layer not in visible:
            continue
        part = source.customProperty("TerraWorkbench/scenePart")
        record = entry.record
        model = entry.model
        model_part = part in {"voxels", "blocks", "isosurfaces", "vectors", "section"} or (
            isinstance(key[1], str) and key[1].startswith("section/"))
        if model_part and hasattr(model, "active"):
            models[entry.scene_id] = (model, record["property"], None)
            continue
        if model_part and record.get("active_points"):
            models[entry.scene_id] = (None, None, Path(record["path"]).with_suffix(".points.npz"))
            continue
        flight = record.get("import_kind") == "flight" and part == "context_0"
        if not hasattr(layer, "geometryType") or not (
            layer.geometryType() == QgsWkbTypes.PointGeometry and part in record.get("context", {})
            or flight and layer.geometryType() == QgsWkbTypes.LineGeometry
        ):
            continue
        pivot = float(layer.customProperty("TerraWorkbench/zPivot", record["pivot"]))
        scale = float(layer.customProperty("TerraWorkbench/verticalExaggeration", record["exaggeration"]))
        lift = float(record.get("context_lifts", {}).get(part, 0.))
        if key not in scene.box_layers:
            canonical = QgsVectorLayer(source.customProperty("TerraWorkbench/canonicalXYZ", ""), "", "ogr")
            if canonical.isValid():
                layer, pivot, scale, lift = canonical, 0., 1., 0.
        sources.append((QgsVectorLayerFeatureSource(layer), layer.fields().indexFromName("value"),
                        pivot, scale, lift, flight))
    return sources, tuple(models.values())


def _rows(sources, models, cancel):
    for index, (source, field, pivot, scale, lift, flight) in enumerate(sources, 1):
        request = QgsFeatureRequest().setSubsetOfAttributes([field] if field >= 0 else [])
        for feature in source.getFeatures(request):
            checkpoint(cancel)
            value = feature[field] if field >= 0 else None
            has_value = isinstance(value, (float, int)) and np.isfinite(value)
            for point in feature.geometry().vertices():
                yield (point.x(), point.y(), pivot + (point.z() - pivot) / scale - lift,
                       value if has_value else 0., int(has_value), index, 2 if flight else 1)
    for index, (model, prop, path) in enumerate(models, len(sources) + 1):
        if path is not None:
            with np.load(path, allow_pickle=False) as stored:
                xyz, values = stored["xyz"], stored["values"]
            cells = zip(xyz, values)
        else:
            cells = ((model.centers[cell], model.properties[prop][cell]) for cell in np.flatnonzero(model.active))
        for xyz, value in cells:
            checkpoint(cancel)
            valid = np.isfinite(value)
            yield (*xyz, value if valid else 0., int(valid), index, 3)


def _run(pdal, pipeline, cancel):
    process = subprocess.Popen([pdal, "pipeline", str(pipeline)], stdout=subprocess.DEVNULL,
                               stderr=subprocess.PIPE, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    try:
        while True:
            checkpoint(cancel)
            try:
                _, stderr = process.communicate(timeout=.15)
                return process.returncode, stderr.decode(errors="replace").strip()
            except subprocess.TimeoutExpired:
                continue
    finally:
        if process.poll() is None:
            process.kill()
            process.communicate()


def export_scene_points(path, crs, sources, models, pdal, *, cancel=None):
    """Stream the source rows to PDAL and publish only a complete point cloud."""
    path = Path(path)
    if not crs or path.suffix.lower() not in {".las", ".laz"}:
        raise ValueError("A valid scene CRS and a LAS or LAZ destination are required.")
    with TemporaryDirectory(dir=path.parent, prefix=".tw-points-") as folder:
        folder = Path(folder)
        table = folder / "points.csv"
        low, high = [float("inf")] * 3, [float("-inf")] * 3
        count = 0
        with table.open("w", newline="", encoding="ascii") as stream:
            writer = csv.writer(stream)
            writer.writerow(("X", "Y", "Z", "Value", "HasValue", "SourceId", "SourceType"))
            for row in _rows(sources, models, cancel):
                if not all(np.isfinite(value) for value in row[:3]):
                    continue
                writer.writerow(row)
                for axis, value in enumerate(row[:3]):
                    low[axis] = min(low[axis], value)
                    high[axis] = max(high[axis], value)
                count += 1
        if not count:
            raise ValueError("The scene has no finite points to export.")
        scale = {f"scale_{axis}": max(.001, (end - start) / 2e9)
                 for axis, start, end in zip("xyz", low, high)}
        staging = folder / path.name
        pipeline = folder / "pipeline.json"
        spec = [
            {"type": "readers.text", "filename": str(table), "separator": ","},
            {"type": "writers.las", "filename": str(staging), "minor_version": 4, "dataformat_id": 6,
             "a_srs": crs, "offset_x": "auto", "offset_y": "auto", "offset_z": "auto", **scale,
             "extra_dims": "Value=double,HasValue=uint8,SourceId=uint32,SourceType=uint8"},
        ]
        pipeline.write_text(json.dumps(spec), encoding="utf-8")
        code, error = _run(pdal, pipeline, cancel)
        if code and path.suffix.lower() == ".laz" and any(
            hint in error.lower() for hint in ("compression", "laszip", "lazperf")
        ):
            path, staging = path.with_suffix(".las"), staging.with_suffix(".las")
            if path.exists():
                raise FileExistsError(str(path))
            spec[-1]["filename"] = str(staging)
            spec[-1]["compression"] = False
            pipeline.write_text(json.dumps(spec), encoding="utf-8")
            code, error = _run(pdal, pipeline, cancel)
        if code or not staging.is_file():
            raise ValueError(error or "PDAL did not produce a point cloud.")
        checkpoint(cancel)
        os.replace(staging, path)
    return path, count
