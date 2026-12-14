"""GDAL/PROJ operations for survey elevation comparison in EGM2008."""

from pathlib import Path

import numpy as np
from osgeo import gdal

from .scene_dem import ATTRIBUTION


def open_copernicus(path):
    """Require a local raster with the vertical reference and source metadata."""
    if not Path(path).is_file():
        raise ValueError("Choose a local Copernicus GLO-30 raster.")
    dataset = gdal.OpenEx(str(path), gdal.OF_RASTER | gdal.OF_READONLY)
    if (dataset is None or dataset.RasterCount != 1 or dataset.GetSpatialRef() is None
            or dataset.GetMetadataItem("SURVEY_DEM_PRODUCT")
            or dataset.GetMetadataItem("VERTICAL_DATUM") != "EGM2008"
            or dataset.GetMetadataItem("ATTRIBUTION") != ATTRIBUTION):
        raise ValueError("Obtain Copernicus GLO-30 via TerraWorkbench to retain its EGM2008 metadata.")
    return dataset


def copernicus_at_points(dataset, xy, crs):
    """Sample the native raster cell under each station, retaining NoData."""
    from pyproj import Transformer

    transform = Transformer.from_crs(crs, dataset.GetProjection(), always_xy=True)
    x, y = transform.transform(*xy.T, errcheck=True)
    a, b, c, d, e, f = gdal.InvGeoTransform(dataset.GetGeoTransform())
    col = np.floor(a + b*x + c*y).astype(int)
    row = np.floor(d + e*x + f*y).astype(int)
    valid = np.flatnonzero((col >= 0) & (col < dataset.RasterXSize) & (row >= 0) & (row < dataset.RasterYSize))
    band = dataset.GetRasterBand(1)
    results = np.full(len(x), np.nan)
    # Read each occupied block only once, including the raster's validity mask.
    block_width, block_height = band.GetBlockSize()
    blocks = {}
    for index in valid:
        location = col[index] // block_width, row[index] // block_height
        blocks.setdefault(location, []).append(index)
    mask = band.GetMaskBand()
    for (block_x, block_y), ids in blocks.items():
        left, top = block_x * block_width, block_y * block_height
        width, height = min(block_width, dataset.RasterXSize-left), min(block_height, dataset.RasterYSize-top)
        if width * height > 2_000_000:
            raise ValueError("The reference raster block size exceeds the sampling limit.")
        data, valid_data = band.ReadAsArray(left, top, width, height), mask.ReadAsArray(left, top, width, height)
        r, c = row[ids]-top, col[ids]-left
        results[ids] = np.where(valid_data[r, c] != 0, data[r, c], np.nan)
    return results * (band.GetScale() or 1.) + (band.GetOffset() or 0.)


def copernicus_on_grid(dataset, x, y, cell, crs):
    """Align the reference to north-up survey cell centres without modifying Z datum."""
    bounds = (x[0]-cell/2, y[-1]-cell/2, x[-1]+cell/2, y[0]+cell/2)
    warped = gdal.Warp("", dataset, format="MEM", dstSRS=crs, outputBounds=bounds,
                       width=len(x), height=len(y), resampleAlg="bilinear", dstNodata=float("nan"),
                       outputType=gdal.GDT_Float32, warpOptions=["NUM_THREADS=1"])
    if warped is None:
        raise OSError("Cannot align Copernicus to the survey grid.")
    band = dataset.GetRasterBand(1)
    return warped.ReadAsArray() * (band.GetScale() or 1.) + (band.GetOffset() or 0.)


def write_grid(path, x, y, cell, values, crs, product, *, datum="EGM2008"):
    """Write a north-up metre GeoTIFF with explicit product lineage."""
    dataset = gdal.GetDriverByName("GTiff").Create(str(path), len(x), len(y), 1, gdal.GDT_Float32,
                                                   options=["COMPRESS=DEFLATE", "PREDICTOR=3"])
    if dataset is None:
        raise OSError("Cannot write the survey GeoTIFF.")
    dataset.SetProjection(crs)
    dataset.SetGeoTransform((x[0]-cell/2, cell, 0., y[0]+cell/2, 0., -cell))
    dataset.SetMetadataItem("SURVEY_DEM_PRODUCT", product)
    dataset.SetMetadataItem("VERTICAL_DATUM", datum)
    if product != "difference":
        dataset.SetMetadataItem("VERTICAL_REFERENCE", "orthometric" if datum == "EGM2008" else "ellipsoidal")
    if product in {"difference", "derived_fusion"}:
        dataset.SetMetadataItem("ATTRIBUTION", ATTRIBUTION)
    band = dataset.GetRasterBand(1)
    band.SetNoDataValue(float("nan"))
    band.SetUnitType("m")
    band.WriteArray(values)
    dataset.FlushCache()
