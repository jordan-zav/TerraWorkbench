"""Horizontal coordinate operations for NOAA Altiplano 0530-004."""

from pyproj import Transformer

SOURCE_CRS = "EPSG:4248"
GEOGRAPHIC_CRS = "EPSG:4326"
GRID_CRS = "EPSG:32719"
DATUM_OPERATION = "EPSG:1202"


def geographic(lon, lat):
    # EPSG:1202 expects and returns latitude, longitude.
    wgs_lat, wgs_lon = Transformer.from_pipeline(DATUM_OPERATION).transform(lat, lon, errcheck=True)
    return wgs_lon, wgs_lat


def utm(lon, lat):
    return Transformer.from_crs(GEOGRAPHIC_CRS, GRID_CRS, always_xy=True).transform(
        lon, lat, errcheck=True)
