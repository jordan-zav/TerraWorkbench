"""Data loading and command-line conventions for the installed API examples."""

import argparse
import hashlib
import json
import os
from pathlib import Path

import numpy as np
from terraworkbench_core import api

DATA = Path(os.environ.get("TW_SAMPLE_DATA", Path(__file__).resolve().parents[3] / "sample_data"))
SYNTHETIC = DATA / "synthetic"
POINTS = SYNTHETIC / "synthetic_survey_points.csv"


def operation(name, **parameters):
    return api.run_operation(name, **parameters)["result"]


def raster(quantity):
    import rasterio

    with rasterio.open(SYNTHETIC / f"synthetic_{quantity}.tif") as source:
        assert source.crs.to_epsg() == 32718
        assert source.res == (100, 100)
        assert source.shape == (96, 96)
        values = source.read(1, masked=True).astype(float).filled(np.nan)[::-1]
        x, y = source.xy(0, 0)
    return values, x + 100 * np.arange(96), y + 100 * np.arange(-95, 1)


def workspace(output, source=POINTS, *, x="easting", y="northing", line="line_id",
              crs="EPSG:32718", units=None, types=None):
    import csv

    with source.open(encoding="utf-8-sig", newline="") as file:
        names = next(csv.reader(file))
    units = units or {}
    types = types or {line: "text"}
    options = api.TextImportOptions(
        columns=[api.ColumnSpec(name, types.get(name, "float"), unit=units.get(name, ""))
                 for name in names]
    )
    store = api.SurveyStore(output / "workspace", create=True)
    database = store.import_file(source, text_options=options)
    store.configure_geometry(database, x, y, crs, line=line)
    return store, database


def stats(values):
    valid = np.asarray(values)[np.isfinite(values)]
    return {"finite": int(valid.size), "min": float(valid.min()), "max": float(valid.max())}


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for block in iter(lambda: file.read(65536), b""):
            digest.update(block)
    return digest.hexdigest()


def main(run):
    parser = argparse.ArgumentParser(description=run.__doc__)
    parser.add_argument("--output", type=Path, required=True)
    output = parser.parse_args().output
    output.mkdir(parents=True, exist_ok=False)
    result = run(output)
    summary = json.dumps(result, ensure_ascii=True, indent=2, allow_nan=False)
    (output / "summary.json").write_text(summary + "\n", encoding="utf-8")
    print(summary)
