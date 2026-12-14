# Headless workflows with Python and the CLI

[English](../en/headless_python_cli.md) · [Español](../es/headless_python_cli.md) · [Português](../pt/headless_python_cli.md)

Workflow reports produced by the HTML exporter use English labels. CLI help and default profile titles are also in English. The CLI language option localizes generated labels on maps and magnetograms.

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
| **documentation** | Matplotlib for headless figure export |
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

## 6. Inspect workflow DAGs and workspace lineage without a GUI

Core registers 127 operations, including plot.magnetogram, plot.stacked_profiles and plot.map. Use info --operation for the operation metadata and graph ports for the required inputs, defaults and known result keys.

Download the [gravity layer recipe](../../../sample_data/workflows/gravity_layer.json) as **gravity_layer.json** in your working folder. It models a layer response and passes the predicted grid to a second step. The recipe and graph can be inspected without executing either operation.

    terraworkbench info --operation potential.layer_response
    terraworkbench graph ports potential.layer_response
    terraworkbench graph inspect-recipe gravity_layer.json > gravity-graph.json
    terraworkbench graph compile gravity-graph.json --output gravity-compiled.json
    terraworkbench run gravity-compiled.json --output .
    terraworkbench graph inspect-run WORKFLOW_FOLDER

**inspect-recipe** emits nodes, edges and execution order. A result edge records the upstream key and the downstream parameter that consumes it. **compile** validates the connections and writes a new recipe in dependency order. **run** creates a unique subfolder in the existing output directory. Replace **WORKFLOW_FOLDER** with the exact folder returned by run. **inspect-run** reports step status, manifest hashes and result array shapes.

For lineage, replace **DATABASE_ID** with the ID in **import-result.json** from step 2. The first command shows the workspace history for that database. The second keeps the ancestry and descendants of the bouguer channel. Omit the filter to see other channels and branches.

    terraworkbench lineage --workspace workspace --database DATABASE_ID
    terraworkbench lineage --workspace workspace --database DATABASE_ID --channel bouguer

The same API calls work in a notebook or script. This example uses the gravity layer recipe and the workspace from step 2. The workflow DAG describes planned computation. Workspace lineage follows recorded channel versions, processing steps and registered products.

    from pathlib import Path
    import json
    from terraworkbench_core import api

    plan = json.loads(Path("gravity_layer.json").read_text(encoding="utf-8"))
    ports = api.operation_signature_ports("potential.layer_response")
    print(ports["inputs"], ports["known_outputs"])
    graph = api.recipe_to_workflow_graph(plan)
    print(graph["order"], graph["edges"])
    compiled = api.workflow_graph_to_recipe(graph["nodes"], graph["edges"])
    run = api.run_core_workflow(json.dumps(compiled), ".")
    print(api.inspect_workflow_run(run["folder"])["status"])

    catalogue_id = json.loads(Path("import-result.json").read_text(
        encoding="utf-8-sig"))["database_id"]
    store = api.SurveyStore("workspace")
    lineage = api.build_workspace_lineage_graph(store, catalogue_id)
    print(api.filter_workspace_lineage_graph(lineage, "bouguer")["edges"])

### Report saved runs and sweep a parameter

Export the saved run as a self-contained HTML file. The report links graph nodes to their steps, provides copy buttons for SHA-256 hashes and embeds available PNG figures. Use **--no-figures** to omit previews.

    terraworkbench report WORKFLOW_FOLDER --output gravity-report.html

The sweep reuses the recipe and runs it once per supplied value. This example changes the response step's top depth in metres and records each result and status in sweep.json. Pass **--input ARRAYS.npz** for recipes with external arrays.

    terraworkbench sweep gravity_layer.json --step response --parameter top_depth_m --values "[5,10,20]" --output .

## 7. Export magnetograms, stacked profiles and maps

Install the **documentation** extra for Matplotlib. Use PNG for raster figures with a specified resolution and SVG or PDF for scalable text and lines. A scalar grid drawn in a vector file can still contain raster imagery. The default is 300 dpi.

    python -m pip install "terraworkbench[documentation]"

Save the following as **make_figures.py** and run **python make_figures.py** in your working folder. It writes a small synthetic magnetic grid, two profiles on a shared distance axis and a GeoRamp recipe. It also produces one figure of each type through the public Python API.

    from pathlib import Path
    import json
    import numpy as np
    from terraworkbench_core import api

    x = [500000, 500025, 500050]
    y = [5100000, 5100025, 5100050]
    values = [[-8, -2, 3], [-4, 5, 8], [0, 3, 10]]
    distance = [0, 25, 50]
    series = [[-8, -2, 3], [-4, 5, 8]]
    grid = {"values": values, "x_axis": x, "y_axis": y}
    recipe = {
        "format": "georamp-recipe", "version": 1, "ramp": "blue_white_red",
        "method": "linear", "render": "continuous", "invert": False,
        "band": 1, "bins": 39, "sigma": 2, "shift_log": False,
        "compact_legend": False, "manual_limits": [-10, 10]
    }

    Path("magnetic-grid.json").write_text(json.dumps(grid), encoding="utf-8")
    Path("signed-colors.json").write_text(json.dumps(recipe), encoding="utf-8")
    np.savez("survey-figures.npz", **grid, distance=distance, series=series)

    print(api.render_magnetogram(values, x, y, "magnetogram-python.png",
                                 contours=True, dpi=300))
    print(api.render_stacked_profiles(distance, series, "profiles-python.svg",
                                      labels=["L1", "L2"], ylabel="Amplitude (nT)"))
    print(api.render_map(values, x, y, "map-python.pdf", units="nT",
                         georamp_recipe="signed-colors.json", hillshade=True))

Grids have one row per y coordinate and one column per x coordinate. Supply projected cell centres in metres in strictly increasing or decreasing order. Project or transform your coordinates before plotting. For profiles, supply one series or several rows with one value per distance, or use a JSON object mapping legend labels to series. JSON null and NPZ NaN mark gaps. Optional JSON metadata is descriptive. Use figure options to set titles, units and axis labels.

Either input format works for any of the three render actions. These commands reuse the files created by the script. Choose an unused output path in an existing folder.

    terraworkbench render magnetogram magnetic-grid.json --output magnetogram.png --ramp classic_geophysics --title "Magnetic anomaly" --units nT --contours --hillshade --azimuth 45 --altitude 35 --dpi 300 --subtitle "Residual field" --source "Synthetic grid"
    terraworkbench render profiles survey-figures.npz --output profiles.svg --title "Traverse profiles" --xlabel "Distance (m)" --ylabel "Amplitude (nT)" --dpi 300
    terraworkbench render map magnetic-grid.json --output magnetic-map.pdf --georamp-recipe signed-colors.json --hillshade --title "Magnetic map" --units nT --dpi 300

For magnetograms and maps, --hillshade enables shading. Set --azimuth and --altitude in degrees to control the light direction. The defaults are 315° and 45°, respectively.

Both map commands frame the grid by default. A projected grid has coordinate ticks on all four sides, rotated northings, a north diagram when the CRS resolves and a metric scale bar. **--crs** identifies the existing grid coordinates and is included in the JSON metadata. Without a CRS label, the footer identifies a local Cartesian grid in metres. **--subtitle** adds map context, and **--source** credits the data. **--no-frame** selects simple plot axes. The corresponding Python options are **crs**, **subtitle**, **source**, **map_frame**, **north_arrow** and **scale_bar**.

Pass **--georamp-recipe** to reuse the palette and stretch from a GeoRamp v1 JSON file.

Magnetogram defaults are classic_geophysics and nT. Profiles share the same axes and use tab10 for line colours. Map defaults are viridis and an empty unit label. Hillshade emphasizes gradients of the supplied grid and changes its display colours. For a gravity map, set units to mGal and use the corresponding gravity grid.

The JSON result gives the output path, format, colour or amplitude limits and palette. Pixel dimensions are reported for PNG. Reusing an existing figure filename returns an I/O error. Review axis values, units and colour limits before a figure goes into a report.

### Export from a chained Core recipe

Save this block as **figures-workflow.json**. It uses the NPZ created above. The map step receives the predicted gravity response from the earlier modelling step. The magnetogram and profile steps use measured-style synthetic inputs from the NPZ. Figure paths are relative to the current directory. Keep them distinct from the job folder and from earlier exports.

    {
      "steps": [
        {
          "id": "response",
          "operation": "potential.layer_response",
          "parameters": {"values": [[-50, 100, -50], [-50, 100, -50], [-50, 100, -50]],
                         "spacing": [25, 25], "kind": "density",
                         "top_depth_m": 10, "thickness_m": 50}
        },
        {
          "id": "map",
          "operation": "plot.map",
          "parameters": {"values": {"$result": ["response", "predicted"]},
                         "x_axis": {"$array": "x_axis"}, "y_axis": {"$array": "y_axis"},
                         "output_path": "gravity-workflow.pdf", "units": "mGal"}
        },
        {
          "id": "magnetogram",
          "operation": "plot.magnetogram",
          "parameters": {"values": {"$array": "values"}, "x_axis": {"$array": "x_axis"},
                         "y_axis": {"$array": "y_axis"}, "output_path": "mag-workflow.png",
                         "georamp_recipe": "signed-colors.json", "contours": true}
        },
        {
          "id": "profiles",
          "operation": "plot.stacked_profiles",
          "parameters": {"distance": {"$array": "distance"}, "series": {"$array": "series"},
                         "output_path": "profiles-workflow.svg", "ylabel": "Amplitude (nT)"}
        }
      ]
    }

Run the saved recipe from the folder containing the NPZ and the colour recipe.

    terraworkbench run figures-workflow.json --input survey-figures.npz --output .

### Geodetic norths and sheet options

Processing exports the selected raster band with **Export geophysical map sheet** or **Export magnetogram** under **Campaign layouts**. Generated labels follow the TerraWorkbench language setting, which follows the QGIS locale in automatic mode. Python uses **language="en"**, **"es"** or **"pt"**. The CLI uses **--language**. The default for Python and CLI is English. Explicit titles, subtitles and source credits are preserved.

The default orientation fits the largest map frame at the grid's original aspect ratio. **page_orientation** in Python and **--page-orientation** in the CLI accept **auto**, **landscape** and **portrait**. Wide sheets centre the map and its horizontal colour bar as a group between the heading and footer.

A resolved projected CRS gives grid convergence γ (true north to grid north) at the map centre. With IGRF coefficients available and a complete survey date (**survey_date** in Python or **--survey-date** in the CLI, in YYYY-MM-DD), the diagram adds magnetic declination D (true north to magnetic north) at zero ellipsoidal height and shows its modelled annual change. In Processing, **auto** uses a documented acquisition or survey start date from raster metadata or accompanying XML. The Processing and QGIS Graph builder date fields also accept DD/MM/YYYY. Conflicting acquisition dates or blank input leave the Processing sheet without a modelled declination. Manual declination (**declination_deg** or **--declination-deg**) takes precedence. Clockwise angles are positive. **annual_change_deg** or **--annual-change-deg** records the signed annual change for a manual declination. The grid-to-magnetic angle is D − γ, wrapped to [−180°, 180°). The rays are schematic. Geographic sheets show longitude and latitude and label the latitude-dependent scale. An unresolved CRS leaves the local grid arrow and omits the geodetic diagram.

Python **preset="auto"** and CLI **--preset auto** enable the same style inference used in Processing. The data source name is tried first, followed by the supplied title. Within a name, tilt angle takes precedence over other derivative products, such as total gradient amplitude (analytic signal), total horizontal derivative and vertical derivatives. Residuals and the underlying field follow. Continuation keeps the style of the underlying product. A recognised gravity field name gives gravity units at the corresponding derivative order. Explicit units take precedence. When using the CLI, the input filename supplies the product name for inference. **--source** supplies the credit on the sheet.

The Bouguer and residual isostatic anomaly presets use **blue_white_red** and mGal. Bouguer uses the 2nd and 98th percentiles as its automatic limits. The residual isostatic anomaly preset expands its percentile limits symmetrically about zero. These defaults apply without an overriding GeoRamp recipe or explicit limits. **isobouguer** is an alias of **isostasy**. The preset titles are **Bouguer anomaly**, **Residual isostatic anomaly** and, for RMI, **Residual magnetic intensity**. The **free_air** preset uses the Bouguer colour ramp and limits and defaults to the title **Free-air anomaly**.

## 8. Share GeoRamp palettes and portable recipes

[GeoRamp](https://github.com/jordan-zav/GeoRamp) is the companion project for scientific colour mapping. The Core catalogue includes 27 palettes such as classic_geophysics and intense_geophysics for magnetic imagery, blue_white_red for signed anomalies, viridis for sequential fields and terrain for elevation. Run **terraworkbench ramps** or call **api.list_color_ramps()** to inspect the names available in your environment.

A **georamp-recipe v1** JSON file saves a palette name or custom colour stops, the stretch, inversion and continuous or discrete display settings. The example uses fixed bounds of −10 and 10. Use the same physical units and fixed bounds when comparing surveys. Without a recipe or a preset-specific override, grid renderers use the 2nd and 98th percentiles by default. The recipe palette takes precedence over --ramp.

CLI and Python Core use the installed **georamp** Python modules for palette definitions, recipe validation and supported helpers when they are importable. Core includes a compatible NumPy engine for standalone use. Load the recipe with **api.load_georamp_recipe** and map a 2D array with **api.apply_color_ramp** to get uint8 RGBA, with transparent cells for missing data.

    from terraworkbench_core import api

    recipe = api.load_georamp_recipe("signed-colors.json")
    colors = api.apply_color_ramp([[-8, 0, 8]], recipe=recipe)
    print(colors["rgba"].shape, colors["vmin"], colors["vmax"])

Install GeoRamp independently to edit and export recipes. In an environment with the GeoRamp Python package installed, you can also validate the saved settings directly.

    from pathlib import Path
    import json
    from georamp import recipes

    print(recipes.validate_recipe(json.loads(Path("signed-colors.json").read_text(
        encoding="utf-8")))

In TerraWorkbench Desktop, the display engine accepts built-in palette names and GeoRamp recipe paths through **ColormapSpec**. Some established Desktop names retain their historical lookup tables. To apply a portable recipe in QGIS, enable the companion plugin, open **Adjust colours (GeoRamp)** for the raster and load the JSON in the GeoRamp dialog. If GeoRamp is absent, TerraWorkbench can still style single-band products with its default QGIS renderer. Keep the recipe with your data and figure for reuse.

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
