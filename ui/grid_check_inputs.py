"""Resolve QGIS selections before handing numerical inputs to a task."""

import json
from pathlib import Path

import numpy as np
from osgeo import gdal
from qgis.core import (
    Qgis, QgsCoordinateTransform, QgsGeometry, QgsProcessingException, QgsVariantUtils,
)
from qgis.PyQt.QtWidgets import QInputDialog

from ..qgis_plugin.georamp import DISPLAY_UNITS_PROPERTY
from ..qgis_plugin.survey_dem_source import database_heights, layer_heights
from ..terraworkbench_core.survey_spacing_advice import traverse_profiles
from .i18n import text


def raster_selection(layer, parent=None, *, ask_unit=True):
    if layer is None:
        raise ValueError(text("Select a raster layer.", "Seleccione una capa ráster.", "Selecione uma camada raster."))
    path = layer.source()
    try:
        dataset = gdal.OpenEx(path, gdal.OF_RASTER | gdal.OF_READONLY)
    except RuntimeError:
        dataset = None
    if dataset is None or dataset.RasterCount != 1:
        raise ValueError(text("Select a single-band GDAL raster.", "Seleccione un ráster GDAL de una banda.",
                              "Selecione um raster GDAL de banda única."))
    west, dx, rx, north, ry, dy = dataset.GetGeoTransform()
    if rx or ry or dx <= 0 or dy >= 0 or min(dataset.RasterXSize, dataset.RasterYSize) < 2:
        raise ValueError(text("Use a north-up raster with at least two cells per axis.",
                              "Use un ráster orientado al norte con al menos dos celdas por eje.",
                              "Use um raster orientado ao norte com pelo menos duas células por eixo."))
    crs = layer.crs()
    if not crs.isValid() or crs.isGeographic() or crs.mapUnits() != Qgis.DistanceUnit.Meters:
        raise ValueError(text("Select a raster with a projected CRS in metres.",
                              "Seleccione un ráster con SRC proyectado en metros.",
                              "Selecione um raster com SRC projetado em metros."))
    declared = (dataset.GetRasterBand(1).GetUnitType() or dataset.GetMetadataItem("TW_UNIT")
                or layer.customProperty("TerraWorkbench/units", "")
                or layer.customProperty(DISPLAY_UNITS_PROPERTY, ""))
    unit = str(declared or "").strip()
    if ask_unit and not unit:
        unit = ask_field_unit(parent, layer.name())
        layer.setCustomProperty("TerraWorkbench/units", unit)
    x_axis = west + (np.arange(dataset.RasterXSize) + .5) * dx
    y_axis = (north + (np.arange(dataset.RasterYSize) + .5) * dy)[::-1]
    return dict(path=path, x_axis=x_axis, y_axis=y_axis, crs=crs.toWkt(), unit=unit)


def ask_field_unit(parent, name):
    unit, ok = QInputDialog.getText(
        parent, text("Field unit", "Unidad del campo", "Unidade do campo"),
        text("Enter the field unit of {name}.", "Indique la unidad del campo de {name}.",
             "Informe a unidade do campo de {name}.").format(name=name),
    )
    if not ok or not unit.strip():
        raise ValueError(text("The field unit is required.", "Se requiere la unidad del campo.",
                              "A unidade do campo é obrigatória."))
    return unit.strip()


def read_raster(selection):
    grid = dict(selection)
    path = grid.pop("path")
    dataset = gdal.OpenEx(path, gdal.OF_RASTER | gdal.OF_READONLY)
    if dataset is None:
        raise QgsProcessingException(Path(path).name)
    band = dataset.GetRasterBand(1)
    values = band.ReadAsArray().astype(float)
    values[band.GetMaskBand().ReadAsArray() == 0] = np.nan
    missing = band.GetNoDataValue()
    if missing is not None:
        values[values == missing] = np.nan
    return dict(grid, values=values[::-1])


def review_source(dialog, crs):
    database, layer = dialog.database.currentData(), dialog.layer()
    line = dialog.line.currentData()
    if not (database or layer) or not line and (database or layer.geometryType() != Qgis.GeometryType.Line):
        raise ValueError(text("Select a survey and its line channel.", "Seleccione un levantamiento y su canal de línea.",
                              "Selecione um levantamento e seu canal de linha."))
    fields = dict(height=None, altimeter=None, line=line, order=dialog.order.currentData())
    if database:
        store, wkt = dialog.store, crs.toWkt()
        return lambda canceled: database_heights(
            store, database, wkt, fields, canceled=canceled, limit=None, traverses_only=True, host_transform=True,
        )
    snapshot = layer_heights(layer, crs, fields)
    return lambda canceled: snapshot


def proposed_azimuth(observations):
    xy, tracks = observations.xy, observations.tracks
    profiles = traverse_profiles(xy, tracks)
    if not profiles:
        return None
    dx, dy = np.sum([xy[rows[-1]] - xy[rows[0]] for rows, *_ in profiles], axis=0)
    return float(np.degrees(np.arctan2(dx, dy)) % 180.)


def comparison_sources(first, second, parent, *, ask_unit):
    selections = [raster_selection(layer, ask_unit=False) for layer in (first, second)]
    if first.crs() != second.crs():
        raise ValueError(text(
            "Raster CRS differ ({first} / {second}). Reproject before comparing.",
            "Los SRC de los rásteres difieren ({first} / {second}). Reproyecte antes de comparar.",
            "Os SRC dos rasters diferem ({first} / {second}). Reprojete antes de comparar.",
        ).format(first=first.crs().description(), second=second.crs().description()))
    missing = [(layer, item) for layer, item in zip((first, second), selections) if not item["unit"]]
    if ask_unit and missing:
        unit = ask_field_unit(parent, " / ".join(dict.fromkeys(layer.name() for layer, _ in missing)))
        for layer, item in missing:
            layer.setCustomProperty("TerraWorkbench/units", unit)
            item["unit"] = unit
    a, b = (item["unit"] for item in selections)
    if a and b and a != b:
        raise ValueError(text("Raster field units differ ({a} / {b}).",
                              "Las unidades del campo de los rásteres difieren ({a} / {b}).",
                              "As unidades do campo dos rasters diferem ({a} / {b}).").format(a=a, b=b))
    return selections


def common_footprint(sources):
    axes = [[item[key] for item in sources] for key in ("x_axis", "y_axis")]
    low = [max(axis[0] for axis in pair) for pair in axes]
    high = [min(axis[-1] for axis in pair) for pair in axes]
    cell = max(float(axis[1] - axis[0]) for pair in axes for axis in pair)
    if any(end - start < cell * (1. - 1e-8) for start, end in zip(low, high)):
        raise ValueError(text("The intersection is too small for the coarser cell size.",
                              "La intersección es demasiado pequeña para la celda mayor.",
                              "A interseção é pequena demais para a célula maior."))
    return (*low, *high), cell


def validation_axes(bounds, cell, *, node_limit=4_000_000):
    west, south, east, north = bounds
    size = np.floor((np.array([east - west, north - south]) / cell) + 1e-8) + 1
    if min(size) < 2 or np.prod(size) > node_limit:
        raise ValueError(text(
            "The extent and cell size must yield at least two centres per axis and at most {limit:,} cells.",
            "La extensión y la celda deben producir al menos dos centros por eje y como máximo {limit:,} celdas.",
            "A extensão e a célula devem produzir pelo menos dois centros por eixo e no máximo {limit:,} células.",
        ).format(limit=node_limit))
    return tuple(start + np.arange(int(count)) * cell for start, count in zip((west, south), size))


def polygon_sectors(layer, field, crs, project):
    if layer is None:
        return {}
    if not field:
        raise ValueError(text("Select the sector name field.", "Seleccione el campo de nombre del sector.",
                              "Selecione o campo com o nome do setor."))
    transform = QgsCoordinateTransform(layer.crs(), crs, project)
    groups = {}
    for feature in layer.getFeatures():
        name = feature[field]
        if QgsVariantUtils.isNull(name) or not str(name).strip():
            raise ValueError(text("Each sector polygon needs a name.", "Cada polígono de sector necesita un nombre.",
                                  "Cada polígono de setor precisa de um nome."))
        geometry = feature.geometry()
        if geometry.isEmpty() or not geometry.isGeosValid():
            raise ValueError(text("Invalid sector polygon: ", "Polígono de sector no válido: ",
                                  "Polígono de setor inválido: ") + str(name))
        geometry.transform(transform)
        groups.setdefault(str(name), []).append(geometry)
    return {name: json.loads(QgsGeometry.unaryUnion(parts).asJson()) for name, parts in groups.items()}
