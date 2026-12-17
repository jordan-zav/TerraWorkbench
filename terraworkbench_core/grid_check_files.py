"""Raster interchange for survey quality checks."""

from pathlib import Path

import numpy as np


def _rasterio(backend):
    if backend == "gdal":
        return None
    try:
        import rasterio
    except ImportError:
        return None
    return rasterio


def read_grid(path, unit=None, *, backend=None):
    """Load an unrotated north-up single-band GeoTIFF as a south-to-north grid."""
    path = Path(path)
    if path.suffix.lower() not in {".tif", ".tiff"} or not path.is_file():
        raise ValueError("Select a local GeoTIFF.")
    rasterio = _rasterio(backend)
    if rasterio is None:
        from osgeo import gdal

        ds = gdal.Open(str(path))
        if ds is None or ds.RasterCount != 1:
            raise ValueError("A single-band GeoTIFF is required.")
        band = ds.GetRasterBand(1)
        values = band.ReadAsArray().astype(float)
        values[band.GetMaskBand().ReadAsArray() == 0] = np.nan
        if band.GetNoDataValue() is not None:
            values[values == band.GetNoDataValue()] = np.nan
        transform, crs, declared = ds.GetGeoTransform(), ds.GetProjection(), band.GetUnitType()
    else:
        with rasterio.open(path) as ds:
            if ds.count != 1:
                raise ValueError("A single-band GeoTIFF is required.")
            values = ds.read(1, masked=True).astype(float).filled(np.nan)
            transform, crs, declared = ds.transform.to_gdal(), ds.crs, ds.units[0]
    west, dx, rx, north, ry, dy = transform
    if rx or ry or dx <= 0 or dy >= 0:
        raise ValueError("The GeoTIFF must be unrotated and north-up.")
    if declared and unit and declared != unit:
        raise ValueError("The explicit field unit conflicts with GeoTIFF metadata.")
    ny, nx = values.shape
    return dict(values=values[::-1], crs=crs, unit=declared or unit,
                x_axis=west + (np.arange(nx) + .5) * dx,
                y_axis=(north + (np.arange(ny) + .5) * dy)[::-1])


def write_check_raster(path, values, x_axis, y_axis, crs, unit, *, backend=None):
    """Write a diagnostic raster with its own unit and explicit NaN NoData."""
    dx, dy = x_axis[1] - x_axis[0], y_axis[1] - y_axis[0]
    west, north = x_axis[0] - dx / 2, y_axis[-1] + dy / 2
    values = np.asarray(values, dtype=np.float32)[::-1]
    rasterio = _rasterio(backend)
    if rasterio is None:
        from osgeo import gdal
        from .grid_lattice import grid_crs

        ds = gdal.GetDriverByName("GTiff").Create(str(path), len(x_axis), len(y_axis), 1,
                                                  gdal.GDT_Float32, ["COMPRESS=DEFLATE"])
        ds.SetGeoTransform((west, dx, 0, north, 0, -dy))
        ds.SetProjection(grid_crs(crs, "gdal").reference.ExportToWkt())
        band = ds.GetRasterBand(1)
        band.SetUnitType(unit)
        band.SetNoDataValue(float("nan"))
        band.WriteArray(values)
        ds.FlushCache()
    else:
        from rasterio.transform import from_origin

        with rasterio.open(path, "w", driver="GTiff", width=len(x_axis), height=len(y_axis), count=1,
                           dtype="float32", crs=crs, nodata=np.nan, compress="deflate",
                           transform=from_origin(west, north, dx, dy)) as ds:
            ds.set_band_unit(1, unit)
            ds.write(values, 1)
