"""Execute headless gravity and radiometry tutorials through their public entry points."""

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

import numpy as np
import pytest

from scripts.run_notebooks import execute_notebooks
from terraworkbench_core import provenance


ROOT = Path(__file__).resolve().parents[1]
NOTEBOOKS = ("08_gravity_network_bouguer_inversion.ipynb", "09_radiometry_iaea_ternary.ipynb")


def run_guide(name, folder):
    script = ROOT / "examples/manual/api" / f"guide_{name}_workflow.py"
    paths = [str(ROOT)]
    if current := os.environ.get("PYTHONPATH"):
        paths.append(current)
    env = dict(os.environ, PYTHONPATH=os.pathsep.join(paths), TW_SAMPLE_DATA=str(ROOT / "sample_data"))
    process = subprocess.run([sys.executable, str(script), "--output", str(folder)], cwd=folder.parent,
                             env=env, capture_output=True, text=True, encoding="utf-8", timeout=180)
    assert process.returncode == 0, process.stderr
    summary = json.loads((folder / "summary.json").read_text(encoding="utf-8"))
    assert json.loads(process.stdout) == summary
    manifest = json.loads((folder / summary["job"]).read_text(encoding="utf-8"))
    assert manifest["state"] == "complete"
    assert json.loads((folder / summary["recipe"]).read_text(encoding="utf-8")) == manifest["recipe"]
    return summary


def open_product(folder, entry):
    import rasterio

    path = folder / entry["path"]
    assert hashlib.sha256(path.read_bytes()).hexdigest() == entry["sha256"]
    return rasterio.open(path)


def test_gravity_guide(tmp_path):
    pytest.importorskip("harmonica")
    pytest.importorskip("pyarrow")
    pytest.importorskip("pyproj")
    pytest.importorskip("rasterio")
    pytest.importorskip("shapely")
    output = tmp_path / "gravity"
    summary = run_guide("gravity", output)
    assert summary["height_reference"] == "MSL"
    assert summary["terrain_model"]["terrain_mode"] == "station_relative"
    assert hashlib.sha256((output / summary["dem"]).read_bytes()).hexdigest() == summary["terrain_model"]["dem_sha256"]
    assert "minimum curvature" in summary["interpolation"]
    assert summary["cba_mgal"]["finite"] == summary["terrain_mgal"]["finite"] == 56
    products = summary["products"]
    for key, unit in (("grid", "mGal"), ("vertical", "mGal/m"),
                      ("airy_moho", "m"), ("airy_residual", "mGal")):
        with open_product(output, products[key]) as raster:
            assert raster.crs.to_string() == summary["crs"] and raster.units == (unit,)
            assert np.isfinite(raster.read(1)).sum() == products[key]["finite"]
            tags = raster.tags(ns=provenance.DOMAIN)
            history = provenance.decode(tags["TW_PROVENANCE"], tags["TW_PROVENANCE_ENCODING"])
            titles = [step["title"] for step in history["steps"]]
            assert "gravity complete" in titles
            if key.startswith("airy"):
                assert titles[-1] == key


def test_radiometry_guide(tmp_path):
    pytest.importorskip("pandas")
    pytest.importorskip("pyarrow")
    pytest.importorskip("pyproj")
    pytest.importorskip("rasterio")
    output = tmp_path / "radiometry"
    summary = run_guide("radiometry", output)
    assert summary["units"] == dict(k="%", u="ppm", th="ppm", dose="nGy/h")
    assert max(summary["stp_max_difference_m"].values()) < 1e-10
    acquisition = summary["acquisition"]
    assert acquisition["navigation_rows"] == 840 and acquisition["gamma_rows"] == 84
    assert acquisition["appended_rows"] == 420
    ternary = summary["ternary"]
    assert ternary["exact_pixel_replay"] and ternary["smoothing"]["method"] == "hann"
    assert len(set(ternary["branches"].values())) == 3
    with open_product(output, ternary) as raster:
        assert raster.count == 4 and raster.crs.to_string() == summary["crs"]
        assert [band.name for band in raster.colorinterp] == ["red", "green", "blue", "alpha"]
        assert np.count_nonzero(raster.read(4)) == ternary["common_cells"]


def test_execute_headless_tutorial_notebooks(tmp_path, monkeypatch):
    nbformat = pytest.importorskip("nbformat")
    for module in ("nbclient", "ipykernel", "harmonica", "pandas", "pyarrow", "pyproj", "rasterio", "shapely"):
        pytest.importorskip(module)
    for key in ("TW_CARSON_OCCUPATIONS_CSV", "TW_CARSON_DEM_TIF", "TW_HYDRAULIC_RAD_CSV"):
        monkeypatch.setenv(key, "")
    records = execute_notebooks(tmp_path, names=NOTEBOOKS)
    assert [record["notebook"] for record in records] == list(NOTEBOOKS)
    assert all(record["status"] == "passed" for record in records)
    for name, title in zip(NOTEBOOKS, ("gravity", "radiometry")):
        path = tmp_path / name
        assert path.stat().st_size < 100_000
        notebook = nbformat.read(path, as_version=4)
        outputs = [item for cell in notebook.cells for item in cell.get("outputs", [])]
        assert outputs and all(item.output_type == "stream" and item.name == "stdout" for item in outputs)
        log = "".join(item.text for item in outputs)
        assert f"Synthetic {title} workflow complete." in log
        assert "optional: set TW_" in log
