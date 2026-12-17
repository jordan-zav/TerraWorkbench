"""Raster conversion helpers shared by TerraWorkbench algorithms."""

from dataclasses import dataclass, replace
import os
from typing import Optional

import numpy as np
from osgeo import gdal
from qgis.core import QgsProcessingException

from .dependencies import import_xarray
from .processing_history import attach, layer_history, read_raster_history
from ..terraworkbench_core.spectral import nearest_fill_workspace
from ..ui.i18n import text


@dataclass
class RasterGrid:
    """Raster values and georeferencing read from a QGIS layer."""

    values: np.ndarray
    geotransform: tuple
    projection: str
    nodata: Optional[float]
    metadata: dict
    source_path: str
    unit: str = ""
    provenance: Optional[dict] = None


@dataclass
class OrientedGrid:
    """An xarray grid plus the flips needed to restore raster row order."""

    data: object
    flip_vertical: bool
    flip_horizontal: bool
    missing: Optional[np.ndarray] = None


def _physical_source(layer):
    return _physical_source_path(layer.source())


def _physical_source_path(uri):
    source = uri.split("|", 1)[0]
    if not source or not (os.path.exists(source) or (source.startswith('/vsimem/tw-') and gdal.VSIStatL(source))):
        raise QgsProcessingException(
            "The input raster must be backed by a local file. Save temporary or "
            "remote layers to GeoTIFF before running this algorithm."
        )
    return source


def read_raster(layer, band_number):
    """Read one raster band as float64 using the GDAL bundled with QGIS."""
    grid = read_raster_source(_physical_source(layer), band_number)
    if grid.provenance is None and layer.customProperty("TerraWorkbench/filterLineage", ""):
        grid.provenance = layer_history(layer)
    return grid


def read_raster_source(source, band_number):
    """Read a GDAL source without accessing a QGIS layer from a worker."""
    dataset = gdal.Open(source, gdal.GA_ReadOnly)
    if dataset is None:
        raise QgsProcessingException("GDAL could not open the input raster.")
    return _read_raster_band(source, dataset, band_number)


def _read_raster_band(source, dataset, band_number):
    """Read values and metadata from an already opened GDAL dataset."""
    if band_number < 1 or band_number > dataset.RasterCount:
        raise QgsProcessingException("The selected raster band does not exist.")

    band = dataset.GetRasterBand(band_number)
    values = band.ReadAsArray()
    if values is None:
        raise QgsProcessingException("GDAL could not read the selected raster band.")

    grid = RasterGrid(
        values=np.asarray(values, dtype=np.float64),
        geotransform=tuple(dataset.GetGeoTransform()),
        projection=dataset.GetProjection(),
        nodata=band.GetNoDataValue(),
        metadata=dataset.GetMetadata() or {},
        source_path=source,
        unit=band.GetUnitType() or dataset.GetMetadataItem("TW_UNIT") or "",
        provenance=read_raster_history(source, dataset),
    )
    return grid


def nodata_mask(grid):
    """Return invalid and declared NoData cells."""
    mask = ~np.isfinite(grid.values)
    if grid.nodata is not None:
        if np.isnan(grid.nodata):
            mask |= np.isnan(grid.values)
        else:
            mask |= np.isclose(grid.values, grid.nodata)
    return mask


def raster_window(grid, rows, columns):
    """Slice a regular raster in storage order and move its georeference."""
    x, dx, rx, y, ry, dy = grid.geotransform
    return replace(grid, values=grid.values[rows, columns],
                   geotransform=(x + columns.start * dx, dx, rx, y + rows.start * dy, ry, dy))


def spectral_context(grid, extent, feedback, margin=10_000):
    """Return the data around an optional final extent and its relative crop."""
    x, dx, rx, y, ry, dy = grid.geotransform
    if not np.isclose(rx, 0.) or not np.isclose(ry, 0.) or not (dx and dy):
        raise QgsProcessingException(text(
            "Use a regular raster without rotation.", "Usa un ráster regular sin rotación.",
            "Use um raster regular sem rotação."))

    def axis(origin, step, size, limits):
        if limits is None:
            return slice(0, size), slice(0, size)
        low, high = sorted((value - origin) / step for value in limits)
        start, stop = max(0, int(np.floor(low))), min(size, int(np.ceil(high)))
        if start >= stop:
            raise QgsProcessingException(text(
                "The final extent does not intersect the input raster.",
                "La extensión final no coincide con el ráster de entrada.",
                "A extensão final não intersecta o raster de entrada."))
        cells = int(np.ceil(margin / abs(step)))
        first, last = max(0, start - cells), min(size, stop + cells)
        return slice(first, last), slice(start - first, stop - first)

    columns, out_columns = axis(x, dx, grid.values.shape[1], None if extent is None else
                                (extent.xMinimum(), extent.xMaximum()))
    rows, out_rows = axis(y, dy, grid.values.shape[0], None if extent is None else
                          (extent.yMinimum(), extent.yMaximum()))
    working = raster_window(grid, rows, columns)
    valid = ~nodata_mask(working)
    crop = (out_rows, out_columns)
    if not valid[crop].any():
        raise QgsProcessingException(text(
            "The final extent contains no valid samples.",
            "La extensión final no contiene muestras válidas.",
            "A extensão final não contém amostras válidas."))
    margins = (valid[:out_rows.start].any(), valid[out_rows.stop:].any(),
               valid[:, :out_columns.start].any(), valid[:, out_columns.stop:].any())
    if extent is not None and not all(margins):
        feedback.pushWarning(text(
            "Available data do not surround the final extent on all four sides. Edge effects may remain.",
            "Los datos disponibles no rodean la extensión final por los cuatro lados. Pueden quedar efectos de borde.",
            "Os dados disponíveis não cercam a extensão final nos quatro lados. Podem restar efeitos de borda."))
    working.metadata = dict(grid.metadata, TW_RTP_CONTEXT_METRES=str(margin),
                            TW_RTP_DATA_AROUND=",".join(str(int(value)) for value in margins))
    return working, crop


def to_regular_data_array(grid, fill_missing=False, *, allow_missing=False):
    """Convert a north-up projected raster into Harmonica grid convention."""
    transform = grid.geotransform
    if not np.isclose(transform[2], 0.0) or not np.isclose(transform[4], 0.0):
        raise QgsProcessingException(
            "Rotated rasters are not supported. Warp the raster to a north-up grid first."
        )
    if np.isclose(transform[1], 0.0) or np.isclose(transform[5], 0.0):
        raise QgsProcessingException("The raster has an invalid pixel size.")
    missing = nodata_mask(grid)
    if missing.any() and not (fill_missing or allow_missing):
        raise QgsProcessingException(
            "FFT transformations require a complete regular grid without NoData or "
            "non-finite cells. Fill or crop gaps before running this algorithm."
        )

    rows, columns = grid.values.shape
    easting = transform[0] + (np.arange(columns) + 0.5) * transform[1]
    northing = transform[3] + (np.arange(rows) + 0.5) * transform[5]
    values = grid.values
    if missing.any() and fill_missing:
        try:
            values = nearest_fill_workspace(values, missing)
        except ValueError as error:
            raise QgsProcessingException(str(error)) from error
        grid.metadata = dict(grid.metadata, TW_NODATA="Nearest-filled FFT workspace only; original mask restored")
    elif missing.any():
        values = np.where(missing, np.nan, values)

    flip_vertical = rows > 1 and northing[1] < northing[0]
    flip_horizontal = columns > 1 and easting[1] < easting[0]
    if flip_vertical:
        northing = northing[::-1]
        values = np.flipud(values)
    if flip_horizontal:
        easting = easting[::-1]
        values = np.fliplr(values)

    xarray = import_xarray()
    data = xarray.DataArray(
        values,
        coords={"northing": northing, "easting": easting},
        dims=("northing", "easting"),
        name="field",
    )
    return OrientedGrid(data, flip_vertical, flip_horizontal, missing)


def restore_raster_order(values, orientation):
    """Restore top-to-bottom and left-to-right order of the source raster."""
    restored = np.asarray(values, dtype=np.float64).copy()
    if orientation.flip_horizontal:
        restored = np.fliplr(restored)
    if orientation.flip_vertical:
        restored = np.flipud(restored)
    if orientation.missing is not None:
        restored[orientation.missing] = np.nan
    return restored


def write_geotiff(output_path, values, grid, description, output_nodata=None, *, float32=False, unit=None,
                  history_operation=None, history_parents=(), history_steps=(), product_name=None):
    """Write a georeferenced floating-point GeoTIFF.

    TW_PREVIEW metadata selects uncompressed Float32 temporary storage to avoid
    compression latency. Native outputs retain their existing precision/options.
    """
    preview = grid.metadata.get("TW_PREVIEW") == "1"
    float32 = float32 or preview
    rows, columns = values.shape
    driver = gdal.GetDriverByName("GTiff")
    dataset = driver.Create(
        output_path,
        columns,
        rows,
        1,
        gdal.GDT_Float32 if float32 else gdal.GDT_Float64,
        options=["TILED=YES"] if preview else ["TILED=YES", "COMPRESS=DEFLATE", "PREDICTOR=3"],
    )
    if dataset is None:
        raise QgsProcessingException(
            "Could not create the output GeoTIFF. Check the destination and file locks."
        )

    dataset.SetGeoTransform(grid.geotransform)
    dataset.SetProjection(grid.projection)
    dataset.SetMetadata(grid.metadata)
    band = dataset.GetRasterBand(1)
    stored = np.asarray(values, dtype=np.float32 if float32 else np.float64)
    band.WriteArray(stored)
    band.SetDescription(description)
    if unit is not None:
        band.SetUnitType(unit)
    if output_nodata is not None:
        band.SetNoDataValue(float(output_nodata))
    attach(dataset, output_path, [stored], grid=grid, operation=history_operation,
           parents=history_parents, steps=history_steps, name=product_name)
    band.FlushCache()
    dataset.FlushCache()
    dataset = None
    return output_path


def write_multiband_geotiff(
    output_path, bands, grid, descriptions, output_nodata=None, byte=False
):
    """Write co-registered arrays as a compressed multiband GeoTIFF."""
    arrays = np.asarray(bands)
    if arrays.ndim != 3 or arrays.shape[1:] != grid.values.shape:
        raise QgsProcessingException("Output bands do not match the reference raster grid.")
    if len(descriptions) != arrays.shape[0]:
        raise QgsProcessingException("Every output band requires a description.")
    rows, columns = grid.values.shape
    data_type = gdal.GDT_Byte if byte else gdal.GDT_Float64
    dataset = gdal.GetDriverByName("GTiff").Create(
        output_path,
        columns,
        rows,
        arrays.shape[0],
        data_type,
        options=["TILED=YES", "COMPRESS=DEFLATE", "PREDICTOR=2" if byte else "PREDICTOR=3"],
    )
    if dataset is None:
        raise QgsProcessingException("Could not create the output multiband GeoTIFF.")
    dataset.SetGeoTransform(grid.geotransform)
    dataset.SetProjection(grid.projection)
    dataset.SetMetadata(grid.metadata)
    stored = []
    for index, (values, description) in enumerate(zip(arrays, descriptions), start=1):
        band = dataset.GetRasterBand(index)
        output_values = np.asarray(values).copy()
        if output_nodata is not None:
            output_values[~np.isfinite(output_values)] = output_nodata
        stored.append(np.asarray(output_values, dtype=np.uint8 if byte else np.float64))
        band.WriteArray(stored[-1])
        band.SetDescription(str(description))
        if output_nodata is not None:
            band.SetNoDataValue(float(output_nodata))
        band.FlushCache()
    attach(dataset, output_path, stored, grid=grid)
    dataset.FlushCache()
    dataset = None
    return output_path
