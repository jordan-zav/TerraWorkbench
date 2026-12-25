"""Consolidated map, selection and report from immutable core QC channels."""

import json
import uuid

import numpy as np
from qgis.core import (
    QgsCategorizedSymbolRenderer, QgsRendererCategory, QgsMarkerSymbol,
    QgsVectorLayer, QgsFeature, QgsField, QgsGeometry, QgsPointXY,
    QgsVectorFileWriter, QgsCoordinateTransformContext, QgsProject,
)
from qgis.PyQt.QtCore import QVariant
from qgis.PyQt.QtWidgets import QDialog, QVBoxLayout, QLabel, QPushButton, QTableWidget, QTableWidgetItem

from ..terraworkbench_core.survey_jobs import read_channels
from ..terraworkbench_core.survey_map import survey_map_channels
from ..ui.i18n import text
from ..ui.quantities import quantity


def bit_labels():
    return {
        1: text("Invalid sample", "Muestra inválida", "Amostra inválida"),
        2: text("Time gap", "Brecha temporal", "Lacuna temporal"),
        4: text("Spacing", "Espaciado", "Espaçamento"),
        8: text("Speed", "Velocidad", "Velocidade"),
        16: text("Turn", "Giro", "Curva"),
        32: text("Clearance", "Altura sobre terreno", "Altura sobre terreno"),
        64: text("Field change rate", "Tasa de cambio del campo", "Taxa de variação do campo"),
    }


def decode_flags(mask):
    if mask == 0:
        return text("Passed", "Aprobado", "Aprovado")
    labels = [f"{bit}: {label}" for bit, label in bit_labels().items() if mask & bit]
    if mask & ~127:
        labels.append(f"? {mask & ~127}")
    return "; ".join(labels)


def qc_map(store, database, plan, step, record, project=None, *, publish=True,
           canceled=None, progress=None):
    """Reuse flags and thresholds from the same job; never recompute QC in UI."""
    specification = next(s for s in plan["steps"] if s["id"] == step["id"])
    bindings = dict(specification["channels"])
    for key, value in bindings.items():
        if value.startswith("@"):
            parent, output = value[1:].split(".")
            bindings[key] = next(s for s in record["steps"] if s["id"] == parent)["channels"][output]
    geometry, _ = survey_map_channels(store, database)
    if not geometry.crs or not geometry.x or not geometry.y:
        raise ValueError(text("Configure survey geometry first.", "Configure primero la geometría.", "Configure primeiro a geometria."))
    names = [geometry.x, geometry.y, step["channels"]["flags"]]
    # Sensor can be a declared role even when QC itself does not consume it.
    header = next(row for row in store.databases() if row["id"] == database)
    roles = json.loads(header["metadata"]).get("channel_roles", {})
    by_id = {row["id"]: row["name"] for row in store.channels(database)}
    sensor_name = bindings.get("sensor") or by_id.get(roles.get("sensor"))
    line_name = bindings.get("line")
    clock_name = bindings.get("time")
    names += [name for name in (line_name, sensor_name, clock_name) if name]
    arrays = read_channels(store, database, list(dict.fromkeys(names)))
    n = len(arrays[names[0]])
    flags = np.asarray(arrays[names[2]], float)
    flags = np.where(np.isfinite(flags), flags, 1).astype(np.int64)
    lines = arrays[line_name] if line_name else np.full(n, "survey")
    sensors = arrays[sensor_name] if sensor_name else np.full(n, "unspecified")
    clocks = np.asarray(arrays[clock_name], float) if clock_name else np.full(n, np.nan)
    xy = np.column_stack((arrays[geometry.x], arrays[geometry.y])).astype(float)
    located = np.isfinite(xy).all(axis=1)
    layer = QgsVectorLayer("Point?crs=" + geometry.crs, "QC · " + step["id"], "memory")
    provider = layer.dataProvider()
    provider.addAttributes([QgsField("source_row", QVariant.LongLong), QgsField("flags", QVariant.Int),
                            QgsField("line", QVariant.String), QgsField("sensor", QVariant.String),
                            QgsField("time", QVariant.Double)])
    layer.updateFields()
    fields = layer.fields()
    features = []
    summary = {}
    bits = tuple(bit_labels())
    for i in range(n):
        if i % 4096 == 0:
            if canceled and canceled():
                raise InterruptedError("QC map cancelled.")
            if progress:
                progress(f"{i * 90 // n}%")
        key = str(lines[i]), str(sensors[i])
        if key not in summary:
            summary[key] = {"samples": 0, "failed": 0, "bits": {str(b): 0 for b in bits}}
        group = summary[key]
        group["samples"] += 1
        group["failed"] += int(flags[i] != 0)
        for bit in bits:
            group["bits"][str(bit)] += int(bool(flags[i] & bit))
        if not located[i]:
            continue
        x, y = xy[i]
        feature = QgsFeature(fields)
        feature.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(float(x), float(y))))
        feature.setAttributes([i, int(flags[i]), *key, float(clocks[i]) if np.isfinite(clocks[i]) else None])
        features.append(feature)
        if len(features) >= 4096:
            provider.addFeatures(features)
            features.clear()
    provider.addFeatures(features)
    layer.updateExtents()
    if canceled and canceled():
        raise InterruptedError()
    folder = store.root / "results" / ("survey_job_" + record["id"]) / step["id"]
    folder.mkdir(parents=True, exist_ok=True)
    stem = "qc_" + uuid.uuid4().hex
    destination = folder / (stem + ".gpkg")
    options = QgsVectorFileWriter.SaveVectorOptions()
    options.driverName, options.layerName = "GPKG", "samples"
    written = QgsVectorFileWriter.writeAsVectorFormatV3(layer, str(destination), QgsCoordinateTransformContext(), options)
    if written[0] != QgsVectorFileWriter.WriterError.NoError:
        raise OSError(str(written))
    layer = QgsVectorLayer(str(destination) + "|layername=samples", layer.name(), "ogr")
    categories = []
    for mask in sorted(set(flags.tolist())):
        color = "#2e7d32" if mask == 0 else "#b71c1c" if mask & 1 else "#ef6c00"
        symbol = QgsMarkerSymbol.createSimple({"color": color, "size": "1.8", "outline_style": "no"})
        categories.append(QgsRendererCategory(mask, symbol, f"{mask} · {decode_flags(mask)}"))
    layer.setRenderer(QgsCategorizedSymbolRenderer("flags", categories))
    report = {"job": record["id"], "step": step["id"], "thresholds": specification["parameters"],
              "flag_channel": step["channels"]["flags"], "time_channel": clock_name,
              "unlocated_samples": int(np.count_nonzero(~located)),
              "counts_by_test": {str(bit): int(np.count_nonzero(flags & bit)) for bit in bits},
              "groups": [{"line": key[0], "sensor": key[1], **value} for key, value in summary.items()]}
    path = folder / (stem + ".json")
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    layer.setCustomProperty("TerraWorkbench/qcReport", str(path))
    layer.setCustomProperty("TerraWorkbench/qcThresholds", json.dumps(report["thresholds"], sort_keys=True))
    layer.setFieldAlias(1, " · ".join(quantity("flags")))
    layer.setAbstract(json.dumps(report, ensure_ascii=False, indent=2))
    layer.saveNamedStyle(str(destination.with_suffix(".qml")))
    if publish:
        (project or QgsProject.instance()).addMapLayer(layer)
    if progress:
        progress("100%")
    return layer, report


def prepare_qc_map(store, database, plan, step, record, canceled=None, progress=None):
    """Build files in a worker; never transfer QObject layers across threads."""
    layer, report = qc_map(store, database, plan, step, record, publish=False,
                           canceled=canceled, progress=progress)
    return layer.source(), layer.name(), report


def publish_qc_map(prepared):
    """Reopen the worker's persisted layer on the main thread."""
    source, name, report = prepared
    from pathlib import Path
    layer = QgsVectorLayer(source, name, "ogr")
    if not layer.isValid():
        raise OSError("Could not open the QC map.")
    path = Path(source.split("|", 1)[0])
    layer.loadNamedStyle(str(path.with_suffix(".qml")))
    layer.setCustomProperty("TerraWorkbench/qcReport", str(path.with_suffix(".json")))
    layer.setCustomProperty("TerraWorkbench/qcThresholds", json.dumps(report["thresholds"], sort_keys=True))
    layer.setFieldAlias(1, " · ".join(quantity("flags")))
    layer.setAbstract(json.dumps(report, ensure_ascii=False, indent=2))
    QgsProject.instance().addMapLayer(layer)
    return layer, report


def show_qc(layer, report, parent=None):
    """Standard map selection remains available; source_row links to the table."""
    dialog = QDialog(parent)
    dialog.setWindowTitle(text("QC map and summary", "Mapa y resumen QC", "Mapa e resumo QC"))
    layout = QVBoxLayout(dialog)
    notice = QLabel(json.dumps(report["thresholds"], ensure_ascii=False) + "\n" + text("Unlocated samples", "Muestras sin ubicación", "Amostras sem localização") + f": {report['unlocated_samples']}")
    notice.setWordWrap(True)
    layout.addWidget(notice)
    tests = bit_labels()
    from qgis.PyQt.QtCore import Qt
    from .qgis_compat import qt_enum

    table = QTableWidget(len(report["groups"]), 5 + len(tests))
    table.setHorizontalHeaderLabels([
        text("Group ID", "ID de grupo", "ID do grupo"),
        text("Line", "Línea", "Linha"), text("Sensor", "Sensor", "Sensor"),
        text("Samples", "Muestras", "Amostras"), text("Failed", "Fallidas", "Falhas"),
        *tests.values(),
    ])
    for row, group in enumerate(report["groups"]):
        values = [row + 1, *(group[key] for key in ("line", "sensor", "samples", "failed"))]
        values.extend(group["bits"][str(bit)] for bit in tests)
        for col, value in enumerate(values):
            item = QTableWidgetItem()
            item.setData(qt_enum(Qt, "ItemDataRole", "DisplayRole"), value)
            table.setItem(row, col, item)
    table.setEditTriggers(qt_enum(QTableWidget, "EditTrigger", "NoEditTriggers"))
    table.setSortingEnabled(True)
    table.sortItems(0, qt_enum(Qt, "SortOrder", "AscendingOrder"))
    layout.addWidget(table)
    button = QPushButton(text("Select failed samples on map", "Seleccionar muestras fallidas en el mapa", "Selecionar amostras com falha no mapa"))
    button.clicked.connect(lambda: layer.selectByExpression('"flags" <> 0'))
    layout.addWidget(button)
    dialog.resize(680, 450)
    dialog.show()
    return dialog
