"""Fetch the clipped Copernicus surface model via anonymous HTTPS COG reads."""

from hashlib import sha256
import json
from math import ceil, floor
from pathlib import Path
from uuid import uuid4

from osgeo import gdal, osr

from ..terraworkbench_core.inversion_scene import checkpoint


BUCKET = "https://copernicus-dem-30m.s3.eu-central-1.amazonaws.com"
ATTRIBUTION = ("Produced using the Copernicus WorldDEM™-30 © DLR e.V. 2010-2014 and © Airbus Defence and "
               "Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved.")


class DemUnavailable(OSError):
    """The requested public tiles could not be read."""


def tile_names(bounds):
    west, south, east, north = bounds
    if not (-180 <= west < east <= 180 and -90 <= south < north <= 90):
        raise ValueError("Invalid WGS84 bounds")
    return tuple(f"Copernicus_DSM_COG_10_{'N' if y >= 0 else 'S'}{abs(y):02}_00_"
                 f"{'E' if x >= 0 else 'W'}{abs(x):03}_00_DEM"
                 for y in range(floor(south), ceil(north)) for x in range(floor(west), ceil(east)))


def tile_path(name):
    return f"/vsicurl/{BUCKET}/{name}/{name}.tif"


def fetch_dem(bounds, crs, geographic_bounds, cache, *, locate=tile_path, cancel=None, progress=lambda value: None):
    """Read COG windows, build a virtual mosaic, and cache the projected crop."""
    checkpoint(cancel)
    west, south, east, north = bounds
    width, height = max(2, ceil((east - west) / 30)), max(2, ceil((north - south) / 30))
    tiles = tile_names(geographic_bounds)
    if width * height > 8_000_000 or len(tiles) > 32:
        raise ValueError("The requested area exceeds the DEM size limit")
    key = sha256(json.dumps([1, bounds, crs, tiles]).encode()).hexdigest()[:20]
    path = Path(cache) / f"Copernicus-GLO30-{key}.tif"
    if path.is_file():
        progress(100)
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    staging = path.with_name(f"{path.stem}-{uuid4().hex}.tmp.tif")
    config = {"GDAL_HTTP_CONNECTTIMEOUT": "5", "GDAL_HTTP_TIMEOUT": "15", "GDAL_HTTP_MAX_RETRY": "0",
              "GDAL_DISABLE_READDIR_ON_OPEN": "EMPTY_DIR", "VSI_CACHE": "FALSE"}
    previous = {key: gdal.GetThreadLocalConfigOption(key) for key in config}
    try:
        for option, value in config.items():
            gdal.SetThreadLocalConfigOption(option, value)
        sources = []
        for i, name in enumerate(tiles):
            checkpoint(cancel)
            try:
                source = gdal.OpenEx(str(locate(name)), gdal.OF_RASTER | gdal.OF_READONLY)
            except RuntimeError as error:
                raise DemUnavailable(name) from error
            if source is None:
                raise DemUnavailable(name)
            sources.append(source)
            progress(35 * (i + 1) / len(tiles))
        wgs84 = osr.SpatialReference()
        wgs84.ImportFromEPSG(4326)
        # Deliberately strip any vertical CRS from the horizontal warp.
        try:
            mosaic = gdal.BuildVRT("", sources)
            if mosaic is None:
                raise DemUnavailable("Cannot mosaic the requested tiles")
            result = gdal.Warp("", mosaic, format="MEM", srcSRS=wgs84.ExportToWkt(), dstSRS=crs,
                               outputBounds=bounds, width=width, height=height, resampleAlg="bilinear",
                               outputType=gdal.GDT_Float32, dstNodata=float("nan"),
                               warpOptions=["NUM_THREADS=1"],
                               callback=lambda fraction, *_: _warp_progress(fraction, cancel, progress))
        except RuntimeError as error:
            checkpoint(cancel)
            raise DemUnavailable("Cannot read or warp the requested tiles") from error
        checkpoint(cancel)
        if result is None:
            raise DemUnavailable("Cannot read or warp the requested tiles")
        result.SetMetadataItem("VERTICAL_REFERENCE", "orthometric")
        result.SetMetadataItem("VERTICAL_DATUM", "EGM2008")
        result.SetMetadataItem("ATTRIBUTION", ATTRIBUTION)
        result.GetRasterBand(1).SetUnitType("m")
        output = gdal.Translate(str(staging), result, creationOptions=["COMPRESS=DEFLATE", "PREDICTOR=3", "TILED=YES"])
        if output is None:
            raise OSError("Cannot save the cropped DEM")
        output = None
        checkpoint(cancel)
        staging.replace(path)
        progress(100)
        return path
    finally:
        for option, value in previous.items():
            gdal.SetThreadLocalConfigOption(option, value)


def _warp_progress(fraction, cancel, progress):
    if cancel is not None and cancel():
        return 0
    progress(35 + 60 * fraction)
    return 1
