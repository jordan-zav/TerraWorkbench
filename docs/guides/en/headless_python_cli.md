# Headless workflows with Python and the CLI

[English](../en/headless_python_cli.md) · [Español](../es/headless_python_cli.md) · [Português](../pt/headless_python_cli.md)

Run versioned surveys in a terminal, server or notebook with the [TerraWorkbench distribution on PyPI](https://pypi.org/project/terraworkbench/). The distribution is **terraworkbench**, and the Python import is **terraworkbench_core**.

## 1. Install and check the engines

Use an isolated environment. The base needs Python 3.10 or later. Use Python 3.11 or later for inversion and lineaments.

    python -m pip install terraworkbench

For this walkthrough, install the workspace, coordinate, export and inversion extras.

    python -m pip install "terraworkbench[storage,tables,coordinates,export,inversion]"

For a broader installation, choose the all extra.

    python -m pip install "terraworkbench[all]"

| Extra | Capability |
| --- | --- |
| **storage** | PyArrow and Parquet for versioned survey channels |
| **tables** | pandas for tabular processing |
| **coordinates** | pyproj for coordinate systems and transformations |
| **harmonica** | Harmonica for potential-field modelling and corrections |
| **inversion** | SimPEG, discretize and choclo for 3D modelling |
| **lineaments** | MIRAGE lineament extraction |
| **all** | All extras except the separately installed **native-export** |
| **export** | Rasterio and Fiona for portable raster and vector output |

Run **terraworkbench** for the version, commands and engine status. **ok** means the modules were found, and **-** means they are absent. A full calculation checks that an engine can load and run. **terraworkbench info** emits JSON with the API and operation catalogue. The recipe check is **terraworkbench validate** in place of a **check** subcommand.

The complete example below uses the TerraWorkbench 1.3 source tree. The 1.2.0.post1 wheel supports the banner, import, validation and standalone inversion. For connected minimum curvature, ternary replay and append, use a checkout containing the 1.3 implementation. Keep the dependencies installed above. Run from a writable folder with the checkout on the Python module search path, then replace each **terraworkbench** invocation below with **python -m terraworkbench_core**. Verify the imported location with **python -c "import terraworkbench_core; print(terraworkbench_core.__file__)"**.

For a PyPI-only gravity run with 1.2.0.post1, use steps 2–4 and pin only the gravity recipe. In **gravity-steps.json**, change **method** to **idw**, replace **blanking_distance** with **search_radius** set to 125, and add **neighbours** set to 8. In **pin_recipes.py**, use **("gravity",)** as the list of recipes and run only the gravity commands in step 3. The banner reports the core version. Use **python -m pip show terraworkbench** to see the distribution version.

For example, set **PYTHONPATH** in the shell. Replace the path with the location of your checkout.

    export PYTHONPATH=/path/to/TerraWorkbench

In PowerShell, set the same variable with this syntax.

    $env:PYTHONPATH = 'path/to/TerraWorkbench'

## 2. Import a CSV into a versioned workspace

Save the following as **make_inputs.py** and run **python make_inputs.py** in a new working folder. The script creates two synthetic days and **import.json**, which declares types, roles and units. The coordinates and elevations are in metres, the CRS is EPSG:32631, and the gravity observations and standard deviations are in mGal. The synthetic count rates stand in for windows already corrected before the concentration conversion.

    import csv
    import json
    import math
    from pathlib import Path

    columns = [
        ("x", "float", "x", "m"), ("y", "float", "y", "m"),
        ("z", "float", "height_orthometric", "m"), ("line", "text", "line", ""),
        ("seconds", "float", "time", "s"), ("bouguer", "float", "", "mGal"),
        ("regional", "float", "", "mGal"), ("sigma", "float", "", "mGal"),
        ("k_cps", "float", "", "cps"), ("th_cps", "float", "", "cps"),
        ("u_cps", "float", "", "cps"),
    ]
    options = {"columns": [dict(name=n, data_type=t, role=r, unit=u)
                           for n, t, r, u in columns]}
    Path("import.json").write_text(json.dumps(options, indent=2), encoding="utf-8")
    rows = []
    for j in range(4):
        for i in range(11):
            x, y = 500000 + 50*i, 5100000 + 100*j
            anomaly = 1.4 * math.exp(-((i-5)**2 + (2*j-3)**2) / 12)
            rows.append([x, y, 100, f"L{j+1}", i, 8 + anomaly, 8, 0.15,
                         90 + 8*math.sin(i/3), 35+j+i, 19+j+i/3])
    for name, block in (("survey.csv", rows), ("day2.csv", [
        [x, y+400, z, "D2-"+line, seconds+86400, *data]
        for x, y, z, line, seconds, *data in rows
    ])):
        with Path(name).open("w", newline="", encoding="utf-8") as file:
            writer = csv.writer(file)
            writer.writerow([item[0] for item in columns])
            writer.writerows(block)

Use a shell that redirects stdout as UTF-8, such as Bash or PowerShell 7. In Windows PowerShell 5.1, use **| Out-File -Encoding utf8** instead of **>**.

    terraworkbench import survey.csv --workspace workspace --options import.json > import-result.json

Keep the JSON with the database ID. The import declares coordinate roles, and the jobs below explicitly declare the projected CRS.

## 3. Validate and run connected recipes

Save the gravity steps as **gravity-steps.json**. The first step subtracts the regional channel. The second binds **@local.value** to that result and writes a masked minimum-curvature GeoTIFF in mGal.

    [
      {
        "id": "local",
        "operation": "formula",
        "channels": {"value": "bouguer", "reference": "regional"},
        "parameters": {"expression": "c('value') - c('reference')", "unit": "mGal"}
      },
      {
        "id": "grid",
        "operation": "grid",
        "channels": {"value": "@local.value", "x": "x", "y": "y"},
        "parameters": {"crs": "EPSG:32631", "method": "minimum_curvature",
                       "cell_size": 50, "blanking_distance": 125, "unit": "mGal"}
      }
    ]

Save the radiometry steps as **radiometry-steps.json**. Replace the illustrative sensitivities with your instrument calibration for field data. The grid step uses the three upstream concentrations, a Hann window and fixed K/eTh/eU display bounds.

    [
      {
        "id": "calibrate",
        "operation": "rad_concentration",
        "channels": {"k": "k_cps", "th": "th_cps", "u": "u_cps"},
        "parameters": {"sensitivity_k": 45, "sensitivity_th": 8, "sensitivity_u": 10}
      },
      {
        "id": "ternary",
        "operation": "grid",
        "channels": {"value": "@calibrate.k", "th": "@calibrate.th",
                     "u": "@calibrate.u", "x": "x", "y": "y",
                     "line": "line", "time": "seconds"},
        "parameters": {"crs": "EPSG:32631", "method": "idw",
                       "cell_size": 50, "search_radius": 125, "neighbours": 8,
                       "pre_grid_smooth": "hann", "smooth_samples": 5,
                       "smooth_gap_seconds": 2, "smooth_gap_m": 100,
                       "unit": "%", "ternary_stretch": "physical",
                       "ternary_limits": [[0, 3], [0, 10], [0, 6]]}
      }
    ]

Save the following as **pin_recipes.py** and run **python pin_recipes.py**. This writes complete JSON recipes with the database ID and source channel versions. Keep the recipes and workspace together to repeat the run.

    import json
    from pathlib import Path
    from terraworkbench_core import api

    database = json.loads(Path("import-result.json").read_text(encoding="utf-8-sig"))["database_id"]
    store = api.SurveyStore("workspace")
    for name in ("gravity", "radiometry"):
        steps = json.loads(Path(name + "-steps.json").read_text(encoding="utf-8"))
        plan = api.create_survey_job(store, database, steps)
        Path(name + "-job.json").write_text(json.dumps(plan, indent=2), encoding="utf-8")

Validate each pinned recipe before running it.

    terraworkbench validate gravity-job.json
    terraworkbench run gravity-job.json --workspace workspace > gravity-result.json
    terraworkbench validate radiometry-job.json
    terraworkbench run radiometry-job.json --workspace workspace > radiometry-result.json

The results report records the output paths relative to the workspace. For gravity the path is **details.raster** and for RGBA it is **details.ternary_raster** on the corresponding step. The standalone **terraworkbench grid** command evaluates minimum curvature on explicit metric axes and returns JSON values. The connected **Grid** step used here writes the GeoTIFF with portable history.

## 4. Invert the original gravity points

Save this as **prepare_invert.py** and run **python prepare_invert.py**. The NPZ declares receiver coordinates with positive-up elevations, observed mGal, positive standard deviations and the regional prediction. The solver subtracts that prediction from the original observations. The recipe sets the projected CRS and the positive-down gravity convention.

    import json
    from pathlib import Path
    import numpy as np

    data = np.genfromtxt(
        "survey.csv", delimiter=",", names=True, usecols=(0, 1, 2, 5, 6, 7)
    )
    xyz = np.column_stack([data[name] for name in ("x", "y", "z")])
    np.savez("gravity-data.npz", xyz=xyz, observed=data["bouguer"],
             standard_deviation=data["sigma"], regional_prediction=data["regional"])
    options = {"crs": "EPSG:32631", "cell_xy": 100, "cell_z": 50, "depth": 250,
               "padding": 2, "iterations": 8, "max_cells": 5000,
               "gravity_component": "down"}
    Path("invert.json").write_text(json.dumps(options, indent=2), encoding="utf-8")

Pass the NPZ and numerical recipe to the inversion in a new output directory.

    terraworkbench invert --kind gravity --input gravity-data.npz --recipe invert.json --output inversion > inversion-result.json

Check **run.json** for the fit and **data.csv** for observed, predicted and residual values. Keep **model.npz** for the QGIS viewer and **model.vtk** for a compatible external viewer. Interpret the result with the assumptions in [source depth and inversion](depth_inversion.md).

## 5. Read portable history, replay RGBA and append a day from Python

Run this from the same folder with the 1.3 core. It reads the GeoTIFF metadata with Rasterio, extracts the original connected recipe, runs **run_survey_job** against the same source versions and checks all four bands for pixel equality. Append the new day after replay. The daily CSV contains all original channels. Here **allow_missing_channels=True** pads the already derived channels with nulls in the new rows. **append_file** validates the existing channel schema and returns the added row count and new versions. Pin a new recipe to use the appended observations.

    import json
    from pathlib import Path

    import numpy as np
    import rasterio
    from terraworkbench_core import api, provenance
    from terraworkbench_core.survey_job_radiometry import ternary_recipe_from_history

    def read_history(path):
        with rasterio.open(path) as raster:
            tags = raster.tags(ns=provenance.DOMAIN)
        return provenance.decode(tags["TW_PROVENANCE"], tags["TW_PROVENANCE_ENCODING"])

    def product(report, step_id, key):
        entries = report["record"]["steps"]
        return next(step["details"][key] for step in entries if step["id"] == step_id)

    store = api.SurveyStore("workspace")
    gravity = json.loads(Path("gravity-result.json").read_text(encoding="utf-8-sig"))
    scalar = store.root / product(gravity, "grid", "raster")
    with rasterio.open(scalar) as raster:
        print(raster.crs, raster.units)
    print(len(read_history(scalar)["steps"]))

    radiometry = json.loads(Path("radiometry-result.json").read_text(encoding="utf-8-sig"))
    original = store.root / product(radiometry, "ternary", "ternary_raster")
    recipe = ternary_recipe_from_history(read_history(original))
    repeated, manifest = api.run_survey_job(store, recipe)
    assert repeated["state"] == "complete"
    copy = store.root / product({"record": repeated}, "ternary", "ternary_raster")
    with rasterio.open(original) as a, rasterio.open(copy) as b:
        assert (a.crs, a.transform, a.shape, a.colorinterp) == (
            b.crs, b.transform, b.shape, b.colorinterp
        )
        np.testing.assert_array_equal(a.read(), b.read())

    raw = json.loads(Path("import.json").read_text(encoding="utf-8"))
    raw["columns"] = [api.ColumnSpec(**column) for column in raw["columns"]]
    added = store.append_file(recipe["database_id"], "day2.csv",
                              text_options=api.TextImportOptions(**raw),
                              allow_missing_channels=True)
    print(added["rows_added"], manifest)

## Continue with examples and notebooks

Python scripts

- [guide_gravity_workflow.py](../../../examples/manual/api/guide_gravity_workflow.py)
- [guide_radiometry_workflow.py](../../../examples/manual/api/guide_radiometry_workflow.py)
- [guide_magnetic_processing.py](../../../examples/manual/api/guide_magnetic_processing.py)
- [guide_search_iii_kemess.py](../../../examples/manual/api/guide_search_iii_kemess.py)

Jupyter notebooks

- [01. Import and explore](../../../notebooks/01_import_explore.ipynb)
- [02. Quality control and IGRF](../../../notebooks/02_qc_igrf.ipynb)
- [03. Levelling and microlevelling](../../../notebooks/03_level_microlevel.ipynb)
- [04. Gridding and filters](../../../notebooks/04_gridding_filters.ipynb)
- [05. Source depth and inversion](../../../notebooks/05_depth_inversion.ipynb)
- [06. Workflow tour](../../../notebooks/06_workflow_tour.ipynb)
- [07. Search III at Kemess](../../../notebooks/07_search_iii_kemess.ipynb)
- [08. Gravity network, Bouguer and inversion](../../../notebooks/08_gravity_network_bouguer_inversion.ipynb)
- [09. Radiometry and ternary maps](../../../notebooks/09_radiometry_iaea_ternary.ipynb)

[Chapter 25 and its API reference](../../manuals/en/25_api_workflows.md) · [← Workflow index](README.md)
