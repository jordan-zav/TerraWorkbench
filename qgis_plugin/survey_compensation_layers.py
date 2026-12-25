"""QGIS comparison adapter; identical colour ranges before/after per sensor."""

import numpy as np
import uuid
from qgis.core import (
    QgsFeature, QgsField, QgsGeometry, QgsPointXY, QgsProject, QgsVectorLayer,
    QgsMarkerSymbol, QgsGraduatedSymbolRenderer, QgsRendererRange,
    QgsVectorFileWriter, QgsCoordinateTransformContext,
)
from qgis.PyQt.QtCore import QVariant
from qgis.PyQt.QtGui import QColor

from ..terraworkbench_core.survey_jobs import read_channels
from ..terraworkbench_core.host_helpers import compensation_comparison
from ..terraworkbench_core.survey_acquisition import survey_calendar_day
import json
from ..terraworkbench_core.survey_map import survey_map_channels
from ..ui.survey_sheet import tr


def comparison_layers(store, database, plan, step, record, project=None):
    """Add sensor-isolated raw/corrected maps with condition/excitation metadata."""
    project = project or QgsProject.instance()
    specification = next(s for s in plan["steps"] if s["id"] == step["id"])
    bindings = dict(specification["channels"])
    for key, value in bindings.items():
        if value.startswith("@"):
            parent, output = value[1:].split(".")
            bindings[key] = next(s for s in record["steps"] if s["id"] == parent)["channels"][output]
    geometry, _ = survey_map_channels(store, database)
    if not geometry.crs or not geometry.x or not geometry.y:
        raise ValueError(tr("Configure survey geometry to compare compensation maps.", "Configura la geometría para comparar mapas de compensación.", "Configure a geometria para comparar mapas de compensação."))
    xname, yname = geometry.x, geometry.y
    channels = [xname, yname, bindings["value"], step["channels"]["value"], step["channels"]["removed"]]
    channels += [bindings[k] for k in ("sensor", "date", "flight") if k in bindings]
    header = next(row for row in store.databases() if row["id"] == database)
    roles = json.loads(header["metadata"]).get("channel_roles", {})
    by_id = {row["id"]: row["name"] for row in store.channels(database)}
    flight_name = bindings.get("flight") or by_id.get(roles.get("flight"))
    if not flight_name:
        candidates = [row["name"] for row in store.channels(database) if row["name"].lower() in ("flight", "flight_id")]
        flight_name = candidates[0] if len(candidates) == 1 else None
    if flight_name:
        channels.append(flight_name)
    data = read_channels(store, database, list(dict.fromkeys(channels)))
    n = len(data[xname])
    sensors = data[bindings["sensor"]] if "sensor" in bindings else np.full(n, specification["parameters"]["sensor"])
    before, after, removed_values = compensation_comparison(data[bindings["value"]], data[step["channels"]["value"]], data[step["channels"]["removed"]])
    dates = data[bindings["date"]] if "date" in bindings else np.full(n, specification["parameters"].get("date", ""))
    dates = [survey_calendar_day(day).isoformat() for day in dates]
    flights = data[flight_name] if flight_name else np.full(n, "unspecified-flight")
    keys = [(str(sensor), str(day), str(flight)) for sensor, day, flight in zip(sensors, dates, flights)]
    x, y = np.asarray(data[xname], float), np.asarray(data[yname], float)
    layers = []
    for sensor, day, flight in dict.fromkeys(keys):
        select = np.asarray([key == (sensor, day, flight) for key in keys]) & np.isfinite(x) & np.isfinite(y) & np.isfinite(before) & np.isfinite(after)
        combined = np.r_[before[select], after[select]]
        combined = combined[np.isfinite(combined)]
        if not combined.size:
            continue
        low, high = float(combined.min()), float(combined.max())
        if high <= low:
            high = low+1
        breaks = np.linspace(low, high, 6)
        for label, values in ((tr("Before", "Antes", "Antes"), before), (tr("After", "Después", "Depois"), after)):
            layer = QgsVectorLayer("Point?crs=" + geometry.crs, f"{sensor} · {day} · {flight} · {label} · {step['id']}", "memory")
            provider = layer.dataProvider()
            provider.addAttributes([QgsField("source_row", QVariant.LongLong), QgsField("field_nt", QVariant.Double), QgsField("removed_nt", QVariant.Double)])
            layer.updateFields()
            features = []
            for i in np.flatnonzero(select & np.isfinite(values)):
                f = QgsFeature(layer.fields())
                f.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(float(x[i]), float(y[i]))))
                removed = removed_values[i]
                f.setAttributes([int(i), float(values[i]), float(removed) if np.isfinite(removed) else None])
                features.append(f)
                if len(features) >= 10000:
                    provider.addFeatures(features)
                    features = []
            if features:
                provider.addFeatures(features)
            layer.updateExtents()
            # Persist points so the comparison survives project reopening and
            # relocation together with the workspace. Never overwrite a map.
            destination = store.root / "results" / ("survey_job_" + record["id"]) / step["id"] / ("comparison_"+uuid.uuid4().hex+".gpkg")
            options = QgsVectorFileWriter.SaveVectorOptions()
            options.driverName = "GPKG"
            options.layerName = "samples"
            written = QgsVectorFileWriter.writeAsVectorFormatV3(layer, str(destination), QgsCoordinateTransformContext(), options)
            if written[0] != QgsVectorFileWriter.WriterError.NoError:
                raise OSError("Could not preserve compensation comparison points: " + str(written))
            layer = QgsVectorLayer(str(destination)+"|layername=samples", layer.name(), "ogr")
            if not layer.isValid():
                raise OSError("Saved compensation comparison layer is invalid.")
            ranges = []
            for j in range(5):
                color = QColor.fromHsvF((1-j/4)*.66, .85, .9)
                symbol = QgsMarkerSymbol.createSimple({"name": "circle", "size": "1.1", "color": color.name(), "outline_style": "no"})
                ranges.append(QgsRendererRange(float(breaks[j]), float(breaks[j+1]), symbol, f"{breaks[j]:.5g}–{breaks[j+1]:.5g} nT"))
            layer.setRenderer(QgsGraduatedSymbolRenderer("field_nt", ranges))
            layer.setCustomProperty("terraworkbench/comparison_sensor", sensor)
            layer.setCustomProperty("terraworkbench/comparison_date", day)
            layer.setCustomProperty("terraworkbench/comparison_flight", flight)
            layer.setCustomProperty("terraworkbench/comparison_range_nt", [low, high])
            layer.setAbstract(tr("Before/after share the same sensor colour scale. Review calibration condition, excitation and reference; RMS reduction is not validation.", "Antes/después comparten escala por sensor. Revisa condición, excitación y referencia; bajar RMS no es validación.", "Antes/depois compartilham escala por sensor. Revise condição, excitação e referência; reduzir RMS não é validação.") + "\n" + str([g for g in step["details"]["groups"] if g["sensor"] == sensor]))
            project.addMapLayer(layer)
            layers.append(layer)
    return layers
