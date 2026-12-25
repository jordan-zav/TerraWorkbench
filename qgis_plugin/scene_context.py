"""Take bounded snapshots of QGIS vector and raster context for a scene worker."""

from dataclasses import dataclass
from pathlib import Path

import numpy as np
from qgis.core import (
    QgsCoordinateTransform, QgsFeatureRequest, QgsPointXY, QgsProject, QgsProviderRegistry, QgsRasterLayer, QgsRectangle,
    QgsVariantUtils, QgsWkbTypes,
)
from qgis.PyQt.QtCore import QTemporaryDir

from ..terraworkbench_core.inversion_cartography import DrapeGrid
from ..terraworkbench_core.inversion_scene import Surface
from ..terraworkbench_core.inversion_viewer import ColorState, default_color_limits
from ..ui.i18n import text


@dataclass(frozen=True)
class VectorContext:
    title: str
    field: str
    geometry: str
    records: list
    attributes: dict
    state: ColorState
    category: str = "flight"


def vector_context(layer, target_crs, *, field="", elevation="", fixed_z=None, limit=20000, category="flight",
                   attribute_fields=None, allow_missing_z=False):
    """Copy points or lines. Transform XY only and keep explicit metre elevations."""
    kind = layer.geometryType()
    has_z = QgsWkbTypes.hasZ(layer.wkbType())
    if kind not in (QgsWkbTypes.GeometryType.PointGeometry, QgsWkbTypes.GeometryType.LineGeometry) or not (elevation or has_z or fixed_z is not None):
        raise ValueError(text("Select points or lines with Z or an elevation field.",
                              "Se requiere una capa de puntos o líneas con Z o con un campo de elevación.",
                              "Selecione pontos ou linhas com Z ou um campo de elevação."))
    transform = _transform(layer.crs(), target_crs)
    records, attributes = [], {}
    vertex_count = 0
    fields = layer.fields()
    request = QgsFeatureRequest()
    if attribute_fields is not None:
        request.setSubsetOfAttributes([name for name in {*attribute_fields, field, elevation} if name], fields)
    for feature in layer.getFeatures(request):
        if not feature.hasGeometry():
            continue
        geometry = feature.geometry()
        geometry.convertToStraightSegment()
        value = _number(feature[field]) if field else 0.
        altitude = _number(feature[elevation]) if elevation else fixed_z
        for part in geometry.constParts():
            points = []
            for vertex in part.vertices():
                xy = transform.transform(QgsPointXY(vertex.x(), vertex.y()))
                points.append((xy.x(), xy.y(), vertex.z() if altitude is None else altitude))
                vertex_count += 1
                if vertex_count > limit * 5:
                    raise ValueError(_limit_message(limit))
            minimum = 1 if kind == QgsWkbTypes.GeometryType.PointGeometry else 2
            if (len(points) >= minimum and np.isfinite(np.asarray(points)[:, :2]).all()
                    and (allow_missing_z or np.isfinite(points).all())):
                records.append((points, value, feature.id()))
                if len(records) > limit:
                    raise ValueError(_limit_message(limit))
                attributes[feature.id()] = {
                    f.name(): _attribute(v) for f, v in zip(fields, feature.attributes())
                    if attribute_fields is None or f.name() in attribute_fields
                }
    if not records:
        raise ValueError(text("The layer has no geometry with usable elevations.",
                              "La capa no contiene geometrías con elevaciones válidas.",
                              "A camada não contém geometrias com elevações válidas."))
    values = np.asarray([record[1] for record in records])
    finite = values[np.isfinite(values)]
    if field and not len(finite):
        raise ValueError(text("The colour field has no numeric values.",
                              "El campo de color no contiene valores numéricos.",
                              "O campo de cor não contém valores numéricos."))
    colors = ("#43c8ff", "#7775ff", "#ef64bf", "#ffd166") if field else ("#27a9bc",) * 4
    limits = default_color_limits("context", finite)
    state = ColorState("context", limits, "custom", stops=tuple(zip(np.linspace(*limits, len(colors)), colors)))
    return VectorContext(layer.name(), field, "point" if kind == QgsWkbTypes.GeometryType.PointGeometry else "line",
                         records, attributes, state, category)


def _limit_message(limit):
    return text("Context layer exceeds {n} parts or {v} vertices. Filter the source layer.",
                "La capa de contexto supera {n} partes o {v} vértices. Se requiere filtrar la capa de origen.",
                "A camada de contexto excede {n} partes ou {v} vértices. Filtre a camada de origem."
                ).format(n=limit, v=limit * 5)


def _number(value):
    try:
        return float(value)
    except (TypeError, ValueError, OverflowError):
        return np.nan


def _attribute(value):
    if QgsVariantUtils.isNull(value):
        return None
    if isinstance(value, float) and not np.isfinite(value):
        return None
    return value if isinstance(value, (str, int, float, bool)) else str(value)


def _transform(source, target):
    if not source.isValid() or not target.isValid():
        raise ValueError(text("An explicit CRS is required for the context layer.",
                              "La capa de contexto requiere un CRS explícito.",
                              "A camada de contexto requer um SRC explícito."))
    return QgsCoordinateTransform(source, target, QgsProject.instance())


def raster_footprint(layer, target_crs, bounds):
    forward = _transform(layer.crs(), target_crs)
    if layer.extent().isEmpty() or not layer.extent().isFinite():
        raise ValueError(text("Invalid raster extent.", "Extensión de ráster inválida.", "Extensão de raster inválida."))
    coverage = forward.transformBoundingBox(layer.extent())
    footprint = QgsRectangle(*map(float, bounds[:, :2].ravel())).intersect(coverage)
    if footprint.isEmpty() or not footprint.isFinite():
        raise ValueError(text("The raster does not overlap the model.",
                              "El ráster no se superpone con el modelo.",
                              "O raster não se sobrepõe ao modelo."))
    return footprint


def raster_grid(layer, target_crs, bounds, *, band=1, nodes=48):
    """Sample a raster's first or selected band in the scene footprint."""
    footprint = raster_footprint(layer, target_crs, bounds)
    # Sample inside the boundary. Points exactly on the raster's right or
    # bottom edge are outside its pixel domain.
    x = np.linspace(footprint.xMinimum(), footprint.xMaximum(), 2 * nodes + 1)[1::2]
    y = np.linspace(footprint.yMinimum(), footprint.yMaximum(), 2 * nodes + 1)[1::2]
    transform = _transform(target_crs, layer.crs())
    provider = layer.dataProvider()
    nodata = provider.sourceNoDataValue(band) if provider.sourceHasNoDataValue(band) else None
    values = np.full((nodes, nodes), np.nan)
    for row, north in enumerate(y):
        for col, east in enumerate(x):
            value, valid = provider.sample(transform.transform(QgsPointXY(east, north)), band)
            if valid and np.isfinite(value) and value != nodata:
                values[row, col] = value
    if not np.isfinite(values).any():
        raise ValueError(text("No valid raster samples in the model footprint.",
                              "No hay muestras válidas del ráster en el área del modelo.",
                              "Não há amostras válidas do raster na área do modelo."))
    return DrapeGrid(x, y, values, layer.name(), "")


def terrain_grid(layer, target_crs, bounds, *, nodes=48):
    """Normalize a bounded DEM window before constructing independent terrain geometry."""
    from osgeo import gdal

    footprint = raster_footprint(layer, target_crs, bounds)
    uri = QgsProviderRegistry.instance().decodeUri(layer.providerType(), layer.source())
    path = uri.get("path") or layer.source()
    dataset = gdal.OpenEx(path, gdal.OF_RASTER)
    if dataset is None:
        raise ValueError(text("The DEM cannot be read by GDAL.", "GDAL no pudo leer el MDE.", "O GDAL não leu o MDE."))
    if dataset.GetDriver().ShortName == "GTiff":
        return raster_grid(layer, target_crs, bounds, nodes=nodes)
    temporary = QTemporaryDir()
    if not temporary.isValid():
        raise OSError(temporary.errorString())
    output = str(Path(temporary.path()) / "dem.tif")
    window = _transform(target_crs, layer.crs()).transformBoundingBox(footprint).intersect(layer.extent())
    converted = gdal.Translate(output, dataset, format="GTiff", bandList=[1],
                               projWin=[window.xMinimum(), window.yMaximum(), window.xMaximum(), window.yMinimum()],
                               width=256, height=256, resampleAlg="nearest")
    if converted is None:
        raise OSError(text("Cannot convert DEM to GeoTIFF.", "No se pudo convertir el MDE a GeoTIFF.",
                           "Não foi possível converter o MDE em GeoTIFF."))
    converted = None
    raster = QgsRasterLayer(output, layer.name(), "gdal")
    if not raster.isValid():
        raise ValueError(text("Invalid temporary GeoTIFF.", "GeoTIFF temporal inválido.", "GeoTIFF temporário inválido."))
    raster.setCrs(layer.crs())
    grid = raster_grid(raster, target_crs, bounds, nodes=nodes)
    del raster
    return grid


def dem_surface(grid):
    """Use only complete grid cells so the DEM surface preserves sampled gaps."""
    xx, yy = np.meshgrid(grid.x, grid.y)
    vertices = np.column_stack((xx.ravel(), yy.ravel(), grid.values.ravel()))
    ids = np.arange(xx.size).reshape(xx.shape)
    quads = np.stack((ids[:-1, :-1], ids[:-1, 1:], ids[1:, 1:], ids[1:, :-1]), axis=-1)
    valid = np.isfinite(vertices[:, 2])[quads].all(axis=-1)
    cells = quads[valid]
    if not len(cells):
        raise ValueError(text("The DEM has no complete cells in the model footprint.",
                              "El MDE no tiene celdas completas en el área del modelo.",
                              "O MDE não tem células completas na área do modelo."))
    faces = np.concatenate((cells[:, [0, 1, 2]], cells[:, [0, 2, 3]]))
    indices, inverse = np.unique(faces, return_inverse=True)
    return Surface(vertices[indices], inverse.reshape(faces.shape), 0.)
