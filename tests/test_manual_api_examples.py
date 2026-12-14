"""Run each user-facing API tutorial as a standalone command."""

import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

EXAMPLES = Path(__file__).resolve().parents[1] / "examples/manual/api"
STORAGE = ("pyarrow",)
RASTER = ("rasterio",)
INVERSION = (*RASTER, "simpeg", "discretize", "choclo")
DEPENDENCIES = {
    "ch03": ("pyproj",),
    "ch04": (*STORAGE, *RASTER, "harmonica"),
    "ch05": STORAGE,
    "ch06": STORAGE,
    "ch07": RASTER,
    "ch08": RASTER,
    "ch09": RASTER,
    "ch10": RASTER,
    "ch11": RASTER,
    "ch12": (*RASTER, "harmonica"),
    "ch13": RASTER,
    "ch14": RASTER,
    "ch15": INVERSION,
    "ch16": INVERSION,
    "ch18": (*RASTER, "simpeg"),
    "ch23": RASTER,
    "ch27": (*STORAGE, *RASTER),
    "ch29": INVERSION,
    "ch30": RASTER,
    "ch31": (*RASTER, "mirage"),
    "guide_database_channels": STORAGE,
    "guide_depth_inversion": INVERSION,
    "guide_geosoft_grd": (*RASTER, "harmonica"),
    "guide_gridding": RASTER,
    "guide_magnetic_processing": (*STORAGE, *RASTER, "pyproj"),
    "guide_quick_start": STORAGE,
    "guide_search_iii_kemess": (*INVERSION, *STORAGE, "pandas", "pyproj", "ppigrf", "shapely"),
}


@pytest.mark.parametrize("example", sorted(EXAMPLES.glob("ch*.py")) + sorted(EXAMPLES.glob("guide_*.py")),
                         ids=lambda path: path.stem)
def test_manual_api_example(example, tmp_path):
    if example.stem == "guide_search_iii_kemess":
        survey = os.environ.get("TW_KEMESS_CSV")
        if not survey or not Path(survey).is_file():
            pytest.skip("TW_KEMESS_CSV does not point to a file")
    if example.stem == "guide_geosoft_grd":
        default = EXAMPLES.parents[2] / "sample_data"
        data = Path(os.environ.get("TW_SAMPLE_DATA", default))
        if not (data / "nrcan/Hydraulic/BC_2004_G_Hydraulic_dem.GRD").is_file():
            pytest.skip("The public source export omits the Hydraulic DEM")
    key = example.stem[:4] if example.stem.startswith("ch") else example.stem
    for dependency in DEPENDENCIES.get(key, ()):
        if importlib.util.find_spec(dependency) is None:
            pytest.skip(f"Install the optional engine {dependency} to run {example.stem}")
    output = tmp_path / "products"
    # Honor the runner's loaded dependency paths, including externally supplied engines.
    env = {**os.environ, "PYTHONPATH": os.pathsep.join(str(Path(p).resolve()) for p in sys.path)}
    run = subprocess.run([sys.executable, str(example), "--output", str(output)],
                         cwd=tmp_path, env=env, capture_output=True, text=True, timeout=600)
    assert run.returncode == 0, run.stdout + "\n" + run.stderr
    result = json.loads((output / "summary.json").read_text(encoding="utf-8"))
    assert result and result.get("status") != "skipped"
