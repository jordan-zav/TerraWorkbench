"""Convert the Lightning Creek v1 grid and sample teaching observations."""

import argparse
import csv
import hashlib
import json
from pathlib import Path

import numpy as np
from osgeo import gdal, osr


SHA256 = "d83f5d89f82cee128227746e2edab4498d37a3904c4770752135b7972d64629f"
ROWS = slice(84, 165, 5)
COLS = slice(174, 255, 5)
SIGMA_NT = 50.0
GROUND_M = 250.0


def prepare(source, output):
    gdal.UseExceptions()
    checksum = hashlib.sha256(source.read_bytes()).hexdigest()
    if checksum != SHA256:
        raise ValueError("Expected the published Lightning Creek v1 NetCDF.")
    output.mkdir(parents=True, exist_ok=True)
    anomaly = gdal.Open(f'NETCDF:"{source}":total_field_anomaly')
    heights = gdal.Open(f'NETCDF:"{source}":height')
    band = anomaly.GetRasterBand(1)
    packed = band.ReadAsArray()
    valid = packed != band.GetNoDataValue()
    values = packed.astype(np.float64) * band.GetScale() + band.GetOffset()
    values[~valid] = np.nan
    transform = anomaly.GetGeoTransform()
    crs = osr.SpatialReference()
    crs.ImportFromEPSG(32754)
    raster = gdal.GetDriverByName("GTiff").Create(
        str(output / "lightning_creek.tif"), anomaly.RasterXSize, anomaly.RasterYSize,
        1, gdal.GDT_Float64, options=["COMPRESS=DEFLATE", "PREDICTOR=3"],
    )
    raster.SetGeoTransform(transform)
    raster.SetSpatialRef(crs)
    raster.SetMetadataItem("AREA_OR_POINT", "Point")
    raster.SetMetadataItem("SOURCE_DOI", "10.5281/zenodo.7079711")
    raster.SetMetadataItem("RECEIVER_ORTHOMETRIC_HEIGHT_M", "500")
    dst = raster.GetRasterBand(1)
    dst.SetNoDataValue(float("nan"))
    dst.SetUnitType("nT")
    dst.WriteArray(values)
    dst = None
    raster = None

    row, col = np.mgrid[ROWS, COLS]
    east, north = gdal.ApplyGeoTransform(transform, 0.5, 0.5)
    x = east + col * transform[1]
    y = north + row * transform[5]
    h = heights.ReadAsArray()
    sampled = values[ROWS, COLS]
    if not np.isfinite(sampled).all() or not np.all(h == 500):
        raise ValueError("Unexpected missing observations or receiver elevations.")
    with (output / "lightning_creek_points.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(("easting_m", "northing_m", "receiver_m", "tmi_nt", "sigma_nt", "ground_m"))
        writer.writerows(zip(x.flat, y.flat, h[ROWS, COLS].flat, sampled.flat,
                             np.full(sampled.size, SIGMA_NT), np.full(sampled.size, GROUND_M)))
    record = {
        "sha256": checksum,
        "crs": crs.GetAuthorityCode(None),
        "source_projection": anomaly.GetMetadataItem("total_field_anomaly#crs"),
        "source_license": anomaly.GetMetadataItem("total_field_anomaly#license"),
        "shape": list(values.shape),
        "geotransform": transform,
        "pack_scale": band.GetScale(),
        "pack_offset": band.GetOffset(),
        "nT_range": [float(np.nanmin(values)), float(np.nanmax(values))],
        "height_range_m": [float(h.min()), float(h.max())],
        "observations": sampled.size,
        "sample_easting_m": [float(x.min()), float(x.max())],
        "sample_northing_m": [float(y.min()), float(y.max())],
        "sample_nT_range": [float(sampled.min()), float(sampled.max())],
        "sigma_nT": SIGMA_NT,
        "ground_m": GROUND_M,
    }
    (output / "preparation.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    return record


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    print(json.dumps(prepare(args.source.resolve(), args.output.resolve()), indent=2))
