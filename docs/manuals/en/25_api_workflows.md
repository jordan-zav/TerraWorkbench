# 25. Python API, jobs and reproducible workflows

[English](../en/25_api_workflows.md) · [Español](../es/25_api_workflows.md) · [Português](../pt/25_api_fluxos.md)

## Three execution levels

| Entry point | Output | Use |
| --- | --- | --- |
| Module function | In-memory arrays/structures | Specialised integration |
| run_operation | Result and provenance envelope | Registered operations |
| run_core_job / run_core_workflow | Typed-artifact folder | Reproducible execution/reloading |

list_operations queries the catalogue without importing optional engines; operation_info returns an operation's contract/metadata. No REST server is needed. Scientific modules do not import Qt/QGIS; interface captures use a separate runtime.

Discovery example:

    from terraworkbench_core.api import list_operations
    catalogo = list_operations()
    for entrada in catalogo:
        print(entrada["id"], entrada["domain"])

Core registers 127 operations, including the three plot operations. The [generated reference](../../reference/api/en.md) links entries to functions and modules. Entry count is not independent-method count: some entries adapt kernels or related processes.

## Provenance and hash scope

run_operation records explicit parameters, implementation-module hash, versions, UTC times and status. Omitted defaults, callback state, external files and transitive dependencies are not automatically covered by that same hash. Content hashes detect differences; they are not digital signatures or scientific certificates.

run_core_job needs an existing output folder. A unique folder publishes manifest and arrays together; partials remain after failure/cancellation. load_core_job verifies/reconstructs typed structures without rerunning the method. A solver with success false remains not_converged.

## Chaining operations

A workflow has steps, each with id, operation and parameters. $array references an input-NPZ array. $result contains an earlier step and explicit keys/indices into its scientific result. JSON cannot reference future steps or execute Python source.

Arrays are copied between steps to protect prior results, potentially increasing memory. Execution is limited to 16 steps, a 1 MiB recipe and declared array budgets. Use batches/channels for large databases instead of putting the whole database into NPZ.

Cancellation is cooperative and only available at kernel-supported checkpoints. A long native call may not respond immediately. A chain stops on failure, cancellation or nonconvergence and retains partial evidence.

See [workflows](../../guides/technical/core_workflows.md), [artificial layer recipe](../../../sample_data/workflows/gravity_layer.json), [job runner](../../../terraworkbench_core/operation_jobs.py) and [workflow implementation](../../../terraworkbench_core/operation_workflows.py).

## Visual Core workflow builder

1. Add the bundled [synthetic magnetic anomaly](../../../sample_data/synthetic/synthetic_magnetic_anomaly.tif) to the QGIS project. Open **Raster → TerraWorkbench → Graph editor…**. The editor is also available from **Geophysical processes… → Run saved workflow…**. In Desktop, open **Survey → Core workflow graph…** for recipes with inline or NPZ arrays.
2. Select **magnetic_raster_phase** and click **Load template**. Select the pending **magnetic · values** node, click **Link raster layer…**, choose the synthetic layer and band **1**, and confirm the **values** component. The editor also links **magnetic · spacing**, which feeds both operations. The recipe applies a radial low-pass filter and computes monogenic phase attributes on its output.
3. For a new graph, **Add raster layer…** creates **values** and **spacing** nodes. Connect them to the corresponding ports. **Add channel…** uses an open survey workspace. Choose the database, channel and version, and optionally enter one exact line identifier. When geometry is available, **x** and **y** preserve the same rows as **values**.

   The raster reader uses a local GDAL source. For a provider it cannot read directly, save the layer as a local GeoTIFF before linking it.

![QGIS graph editor with the linked synthetic magnetic raster and the filter and phase steps](../assets/en/core-workflow-graph.png)

In the graph editor, open **Recipe JSON** and select **Export diagram…**. Choose SVG or PNG in the save dialog. The export uses the current valid recipe, including unsaved changes. Follow the arrow numbers to the list of connected ports. The cards show the operation and key settings.

![Diagram exported from the magnetic filtering and phase example](../assets/en/core-workflow-recipe-diagram.png)

4. Choose an existing **Output folder** and click **Run workflow**. The linked inputs are saved in a separate subfolder as **inputs.npz** and **provenance.json**, with SHA-256 hashes. For a raster, rows and columns increase northward and eastward in the Core, with positive spacing in that order. NoData cells count toward the input size and stay NaN. Operations that require complete grids can reject them. The filter and phase steps require a projected CRS in metres.
5. Select **phase**, then **phase_symmetry** in **Execution & Outputs**. Click **Load as layer**. The new GeoTIFF appears in the QGIS project with the source CRS, geotransform and raster row order. The action gives a reason when the selected step has no eligible output shape. **Export HTML report…** saves a report of the recorded run.

![Completed phase step with phase_symmetry selected and confirmation that the layer was added](../assets/en/core-workflow-outputs.png)

**Save recipe…** stores array references such as **{"$array": "magnetic · values"}**. Reopening the JSON leaves the sources pending until they are linked again or supplied in **Input NPZ (optional)**. For an existing NPZ, use **Add $array…** with the exact key and wire the node to the input port. Manual and linked arrays can be used together when their keys are unique. Keep the snapshot with the recipe to reuse the same inputs.

## Related implementation

[operations](../../../terraworkbench_core/operations.py), [operation_jobs](../../../terraworkbench_core/operation_jobs.py), [operation_workflows](../../../terraworkbench_core/operation_workflows.py)

<a id="package-api"></a>

## Installed package, stable API and command line

The distribution terraworkbench installs the import terraworkbench_core and two equivalent command entries: terraworkbench and python -m terraworkbench_core. It does not install QGIS, Qt or the plugin. Install from PyPI in an isolated Python environment. From a source checkout, use python -m pip install . Base requirements are Python >=3.10, NumPy >=1.23,<3 and SciPy >=1.12,<2. SciPy 1.8 is unsupported. SimPEG and MIRAGE require Python >=3.11; on 3.10 the extra markers exclude those engines rather than making inversion available.

    python -m pip install terraworkbench
    python -m pip install "terraworkbench[storage,tables,coordinates,kml,export,inversion,lineaments]"
    python -m pip install "terraworkbench[all]"

## Extras by capability

| Extra | Capability / dependencies |
| --- | --- |
| storage | Arrow/Parquet — pyarrow |
| tables | DataFrame — pandas |
| coordinates | CRS — pyproj |
| survey-map | pyarrow, pyproj, shapely |
| kml | defusedxml, shapely, pyproj, pandas |
| vectors | Fiona + kml |
| multisensor | rasterio, geopandas, pyogrio, pyproj, shapely, Fiona, defusedxml, affine |
| wavelets | PyWavelets |
| archaeology | scikit-image, PyWavelets, rasterio, pyproj |
| inversion | SimPEG 0.25.x, discretize 0.12.x, choclo 0.3.x, pymatsolver; Python >=3.11 |
| em, electrical | inversion |
| harmonica, prisms | Harmonica 0.7.x, numba, xarray |
| borehole | lasio / LAS |
| geomagnetism | ppigrf / IGRF |
| structure | scikit-image |
| export | rasterio, Fiona, affine |
| native-export | GDAL >=3.6,<4 |
| lineaments | mirage-geo >=1.3,<2; import mirage; Python >=3.11 |
| documentation | matplotlib |
| validation | psutil |
| all | All portable extras; excludes native-export |

all contains portable extras and excludes native-export; native GDAL must already have a compatible system library. MIRAGE raises NumPy to >=1.26. The lineaments extra does not include neural weights. MIRAGE wavelets and the Core DWT are separate capabilities. Discovery does not install packages.

## Public facade and errors

The supported facade is terraworkbench_core.api, including names in api.__all__ and exported types' public methods. Additions remain compatible in 1.x; removal or incompatible changes require a major version and DeprecationWarning for at least one preceding minor release. Private names and implementation modules have no such guarantee. py.typed and api.pyi describe the typed facade, without promising unit-aware types or exhaustive result dictionaries. Alias identities and signatures match their implementations. help(api.Symbol) provides exact parameters; NumPy array-like data and Path/str follow each signature.

SurveyStore, ColumnSpec, TextImportOptions, inspect_text and read_channels cover import/storage. magnetic_line_corrections, fit_heading and fit_lag provide magnetic correction/calibration; save_calibration/load_calibration retain acceptance artifacts. normalize_sensor_layout, fit_compensation and sensor_gradient serve UAV data. clean_crosshatch_levels and microlevel_grid handle leveling. MinimumCurvatureGridder, DistanceGridder, BidirectionalGridder and SincGridder perform their documented interpolation. apply_proposals and prepare_channel_step support recipes. euler_profile, werner_profile and spi_profile interpret profiles. run_inversion_workflow, InversionModel, Section, load_inversion_result and inversion_review support inversion/review. extract_lineaments delegates to MIRAGE.

ValueError/TypeError describe invalid inputs; ImportError indicates missing/incompatible engines, including MirageUnavailable; OSError covers I/O; InterruptedError is cancellation; RuntimeError covers execution/solver failure, including partial workflows. External subclasses remain visible. Callers catch categories rather than message strings. There is no universal exception wrapper or rollback: state and manifests must be inspected after failure.

## Self-contained API example

[Standalone scripts for the manual and guides](../../../examples/manual/api/README.md) use the bundled datasets with the installed package. For text files, inspect_text returns a dictionary of format suggestions. Build TextImportOptions with explicit ColumnSpec entries before passing the options to SurveyStore.import_file. A connected filter step with a QGIS catalogue algorithm ID requires a host grid_filter_runner. Standalone recipes can use a Core grid product or call apply_proposals.

With storage installed, the following complete block runs in a new folder without QGIS or external data. It imports 30 artificial samples, publishes raw minus reference as a versioned nT channel, checks values 98–127, writes a full-axis grid request and executes a small registered workflow. This arithmetic reference is synthetic, not a physical base-station calibration. The real BAS procedure follows in chapter 27.

    from pathlib import Path
    import json
    import numpy as np
    from terraworkbench_core import api

    output = Path("package-example-new")
    output.mkdir(exist_ok=False)
    source = output / "survey.csv"
    source.write_text("time,raw,reference\n" + "".join(
        f"{i},{100+i},2\n" for i in range(30)), encoding="utf-8")
    store = api.SurveyStore(output / "workspace", create=True)
    options = api.TextImportOptions(columns=[
        api.ColumnSpec("time", "float", unit="s"),
        api.ColumnSpec("raw", "float", unit="nT"),
        api.ColumnSpec("reference", "float", unit="nT")])
    database = store.import_file(source, text_options=options)
    plan = api.create_survey_job(store, database, [{
        "id": "base", "operation": "formula",
        "channels": {"value": "raw", "reference": "reference"},
        "parameters": {"expression": "c('value')-c('reference')", "unit": "nT"}}])
    (output / "job.json").write_text(json.dumps(plan), encoding="utf-8")
    record, manifest = api.run_survey_job(store, plan)
    channel = record["steps"][0]["channels"]["value"]
    values = api.read_channels(store, database, [channel])[channel]
    np.testing.assert_array_equal(values, np.arange(30)+98)
    grid = dict(coordinates=[[0,0],[1,0],[0,1],[1,1]],
                values=[5,5,5,5], cell_size=1, x_axis=[0,1], y_axis=[0,1])
    (output / "grid.json").write_text(json.dumps(grid), encoding="utf-8")
    workflow = {"steps": [{"id": "response", "operation": "potential.layer_response",
        "parameters": {"values": [[1.]*4]*4, "spacing": [1.,1.], "kind": "density",
                       "top_depth_m": 0., "thickness_m": 2.}}]}
    api.validate_core_workflow(workflow)
    (output / "workflow.json").write_text(json.dumps(workflow), encoding="utf-8")
    result = api.run_core_workflow(json.dumps(workflow), output)
    print(database, channel, manifest, result["folder"])


<a id="package-cli"></a>

## CLI contracts and outputs

The example creates package-example-new/job.json, workflow.json and grid.json. Output folder package-example-new already exists. These commands reuse the persisted inputs; each execution creates a new run identity. A changed source version requires a new reviewed plan.

    terraworkbench info
    terraworkbench validate package-example-new/workflow.json
    terraworkbench grid package-example-new/grid.json
    terraworkbench run package-example-new/workflow.json --output package-example-new
    terraworkbench run package-example-new/job.json --workspace package-example-new/workspace

Import options use columns as a list of ColumnSpec objects, for example [{"name":"time","data_type":"float"},{"name":"raw","data_type":"float","unit":"nT"},{"name":"reference","data_type":"float","unit":"nT"}]. The JSON object has a columns key, not a column-name dictionary. The grid request supplies full x_axis and y_axis; it never silently chooses a reduced ROI.

| Command | Contract |
| --- | --- |
| import INPUT --workspace PATH --options OPTIONS.json | TextImportOptions JSON; returns database_id |
| validate RECIPE.json | Checks workflow or survey-job without executing solvers |
| validate PARAMS.json --operation ID --input ARRAYS.npz | Resolves arrays and checks registered operation signature |
| run RECIPE.json --output FOLDER | Existing workflow steps and $result references; destination must exist |
| run JOB.json --workspace PATH | Survey-job with exact pinned channel versions |
| run PARAMS.json --operation ID --output FOLDER --input ARRAYS.npz | Registered operation through run_core_job |
| grid GRID.json | coordinates, values, cell_size, x_axis, y_axis, optional options |
| invert --kind susceptibility/gravity/mvi --input INPUT.npz --recipe RECIPE.json --output PATH | xyz, observed, standard_deviation arrays; optional --mesh-ubc |
| info --operation ID | Operation metadata and ports |
| graph ports / inspect-recipe [--svg PATH --language CODE] / compile / inspect-run | Inspect ports, convert recipes to graphs, compile graphs and inspect saved runs |
| lineage --workspace PATH --database ID [--channel NAME] | Database and channel lineage as JSON |
| report WORKFLOW_FOLDER --output REPORT.html [--no-figures] | Self-contained HTML with a linked graph, hashes and optional PNG previews |
| sweep RECIPE.json --step ID --parameter NAME --values LIST --output FOLDER | One saved run per value with a sweep manifest |
| ramps | Catalogue of 27 named palettes |
| render magnetogram INPUT --output FIGURE [--contours] [--hillshade] [--azimuth DEG] [--altitude DEG] | Scalar magnetic grid, optional contours |
| render profiles INPUT --output FIGURE [--xlabel LABEL] [--ylabel LABEL] | One or more profiles on shared distance and amplitude axes |
| render map INPUT --output FIGURE [--hillshade] [--azimuth DEG] [--altitude DEG] | Scalar geophysical grid, optional hillshade |

Success emits one JSON document on stdout and exit 0; --help emits text. Progress, warnings and diagnostics use stderr. Failure leaves stdout without result JSON and writes an error diagnostic containing error, message and exit_code to stderr, possibly after library warnings. The whole stderr stream need not be one JSON object. Codes are 2 invalid arguments/input, 3 optional dependency, 4 I/O, 5 execution, 130 cancellation. Non-finite grid cells are JSON null. The historical python -m terraworkbench_core.inversion entry remains. Inversion requires a new output folder; source data are not overwritten.

Jobs pin versions and permit references only to earlier steps. Connected jobs cover magnetics (including susceptibility and MVI), gravity (including reduction, leveling and gridding) and [gamma-ray spectrometry](../../guides/en/radiometry_workflow.md) (IAEA-TECDOC-1363). Output budgets are not a bound on total solver memory. Lower RMS is neither field calibration acceptance nor geological recovery.

For headless users installing terraworkbench from PyPI, use a release that includes the connected terrain, network and radiometry features with the all extra. Start with the [terrestrial gravity notebook](../../../notebooks/08_gravity_network_bouguer_inversion.ipynb) and its [gravity API script](../../../examples/manual/api/guide_gravity_workflow.py), or the [airborne radiometry notebook](../../../notebooks/09_radiometry_iaea_ternary.ipynb) and its [radiometry API script](../../../examples/manual/api/guide_radiometry_workflow.py). The scripts use the bundled synthetic data and write summary.json. The notebooks generate their own inputs and accept optional field data.

## Workflow graphs and workspace lineage

Use **api.operation_signature_ports** to inspect a registered operation. Convert a Core recipe to nodes and edges with **api.recipe_to_workflow_graph(plan)**. Compile the edited graph with **api.workflow_graph_to_recipe(graph["nodes"], graph["edges"])**. The compiler validates the directed connections and orders steps by dependency. After a run, **api.inspect_workflow_run(result["folder"])** reads step states, manifests and array descriptions from disk.

In the example above, **store**, **database** and **channel** already identify the workspace and its new nT channel. The lineage graph contains channel versions, processing steps and associated products. The filter retains paths leading to or from the chosen channel.

    lineage = api.build_workspace_lineage_graph(store, database)
    selected = api.filter_workspace_lineage_graph(lineage, channel)
    print(selected["nodes"], selected["edges"])

## Workflow report and parameter sweeps

Export the saved run as a self-contained HTML file. The report links graph nodes to their steps, provides copy buttons for SHA-256 hashes and embeds available PNG figures. Use **--no-figures** to omit previews.

    terraworkbench report WORKFLOW_FOLDER --output gravity-report.html

The sweep reuses the recipe and runs it once per supplied value. This example changes the response step's top depth in metres and records each result and status in sweep.json. Pass **--input ARRAYS.npz** for recipes with external arrays.

    terraworkbench sweep gravity_layer.json --step response --parameter top_depth_m --values "[5,10,20]" --output .

    from pathlib import Path

    recipe_json = Path("gravity_layer.json").read_text(encoding="utf-8")
    api.export_workflow_report("WORKFLOW_FOLDER", "gravity-report.html")
    api.run_workflow_sweep(recipe_json, ".", step_id="response",
                           parameter="top_depth_m", values=[5, 10, 20])

## Export publication figures and reuse GeoRamp recipes

Choose PNG, SVG or PDF by output extension. Install the **documentation** extra for Matplotlib. Grid inputs use **values**, **x_axis** and **y_axis**, with rows indexed by y and columns by x. Supply projected cell centres in metres. Profiles use **distance** and **series**. Both JSON and NPZ are accepted. The output path must be new, and its parent directory must exist.

The public Python functions **api.render_magnetogram**, **api.render_stacked_profiles** and **api.render_map** return the same metadata as the CLI, including format, limits and palette. In Core workflow recipes, use **plot.magnetogram**, **plot.stacked_profiles** or **plot.map** with an explicit output_path. A **$result** reference can feed the plot from an earlier calculation.

Both map commands frame the grid by default. A projected grid has coordinate ticks on all four sides, rotated northings, a north diagram when the CRS resolves and a metric scale bar. **--crs** identifies the existing grid coordinates and is included in the JSON metadata. Without a CRS label, the footer identifies a local Cartesian grid in metres. **--subtitle** adds map context, and **--source** credits the data. **--no-frame** selects simple plot axes. The corresponding Python options are **crs**, **subtitle**, **source**, **map_frame**, **north_arrow** and **scale_bar**.

The **georamp-recipe v1** JSON format stores colour stops or a named palette, stretch and display limits. Set **--georamp-recipe** on magnetogram or map, or pass **georamp_recipe** from Python. The recipe palette takes priority over the named ramp. Python scripts can validate settings with **api.load_georamp_recipe** and generate RGBA with **api.apply_color_ramp**. Core works with the companion georamp package when importable and includes a compatible NumPy implementation.

The following commands use the grid, profiles and colour recipe from the guide.

    terraworkbench ramps
    terraworkbench render magnetogram magnetic-grid.json --output magnetogram.png --units nT --contours --hillshade --azimuth 45 --altitude 35
    terraworkbench render profiles survey-figures.npz --output profiles.svg
    terraworkbench render map magnetic-grid.json --output magnetic-map.pdf --georamp-recipe signed-colors.json --units nT

For magnetograms and maps, --hillshade enables shading. Set --azimuth and --altitude in degrees to control the light direction. The defaults are 315° and 45°, respectively.

See the [headless Python and CLI guide](../../guides/en/headless_python_cli.md) for runnable JSON and NPZ examples, figure exports, and the use of portable recipes in Desktop and QGIS.

## Geodetic norths and sheet options

Processing exports the selected raster band with **Export geophysical map sheet** or **Export magnetogram** under **Campaign layouts**. Generated labels follow the TerraWorkbench language setting, which follows the QGIS locale in automatic mode. Python uses **language="en"**, **"es"** or **"pt"**. The CLI uses **--language**. The default for Python and CLI is English. Explicit titles, subtitles and source credits are preserved.

The default orientation fits the largest map frame at the grid's original aspect ratio. **page_orientation** in Python and **--page-orientation** in the CLI accept **auto**, **landscape** and **portrait**. Wide sheets centre the map and its horizontal colour bar as a group between the heading and footer.

A resolved projected CRS gives grid convergence γ (true north to grid north) at the map centre. With IGRF coefficients available and a complete survey date (**survey_date** in Python or **--survey-date** in the CLI, in YYYY-MM-DD), the diagram adds magnetic declination D (true north to magnetic north) at zero ellipsoidal height and shows its modelled annual change. In Processing, **auto** uses a documented acquisition or survey start date from raster metadata or accompanying XML. The Processing and QGIS Graph builder date fields also accept DD/MM/YYYY. Conflicting acquisition dates or blank input leave the Processing sheet without a modelled declination. Manual declination (**declination_deg** or **--declination-deg**) takes precedence. Clockwise angles are positive. **annual_change_deg** or **--annual-change-deg** records the signed annual change for a manual declination. The grid-to-magnetic angle is D − γ, wrapped to [−180°, 180°). The rays are schematic. Geographic sheets show longitude and latitude and label the latitude-dependent scale. An unresolved CRS leaves the local grid arrow and omits the geodetic diagram.

Python **preset="auto"** and CLI **--preset auto** enable the same style inference used in Processing. The data source name is tried first, followed by the supplied title. Within a name, tilt angle takes precedence over other derivative products, such as total gradient amplitude, total horizontal derivative and vertical derivatives. Residuals and the underlying field follow. Continuation keeps the style of the underlying product. A recognised gravity field name gives gravity units at the corresponding derivative order. Explicit units take precedence. When using the CLI, the input filename supplies the product name for inference. **--source** supplies the credit on the sheet.

The Bouguer and residual isostatic anomaly presets use **blue_white_red** and mGal. Bouguer uses the 2nd and 98th percentiles as its automatic limits. The residual isostatic anomaly preset expands its percentile limits symmetrically about zero. These defaults apply without an overriding GeoRamp recipe or explicit limits. **isobouguer** is an alias of **isostasy**. The preset titles are **Bouguer anomaly**, **Residual isostatic anomaly** and, for RMI, **Residual magnetic intensity**. The **free_air** preset uses the Bouguer colour ramp and limits and defaults to the title **Free-air anomaly**.

Source modules · [rendering](../../../terraworkbench_core/rendering.py), [geophysical_presets](../../../terraworkbench_core/geophysical_presets.py), [geodesy_diagram](../../../terraworkbench_core/geodesy_diagram.py), [survey_metadata_date](../../../terraworkbench_core/survey_metadata_date.py).

## Compatibility imports

- [Compatibility import paths](../../../compat/README.md)

---

[Contents](README.md) · [Previous](24_qgis_gui.md) · [Next](26_development_resources.md)
