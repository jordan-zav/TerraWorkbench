# 25. Python API, jobs and reproducible workflows

[English](../en/25_api_workflows.md) · [Español](../es/25_api_workflows.md) · [Português](../pt/25_api_workflows.md)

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

Entry count is not independent-method count: some entries adapt kernels or related processes. The [generated reference](../../reference/api/en.md) links entries to functions and modules.

## Provenance and hash scope

run_operation records explicit parameters, implementation-module hash, versions, UTC times and status. Omitted defaults, callback state, external files and transitive dependencies are not automatically covered by that same hash. Content hashes detect differences; they are not digital signatures or scientific certificates.

run_core_job needs an existing output folder. A unique folder publishes manifest and arrays together; partials remain after failure/cancellation. load_core_job verifies/reconstructs typed structures without rerunning the method. A solver with success false remains not_converged.

## Chaining operations

A workflow has steps, each with id, operation and parameters. $array references an input-NPZ array. $result contains an earlier step and explicit keys/indices into its scientific result. JSON cannot reference future steps or execute Python source.

Arrays are copied between steps to protect prior results, potentially increasing memory. Execution is limited to 16 steps, a 1 MiB recipe and declared array budgets. Use batches/channels for large databases instead of putting the whole database into NPZ.

Cancellation is cooperative and only available at kernel-supported checkpoints. A long native call may not respond immediately. A chain stops on failure, cancellation or nonconvergence and retains partial evidence.

See [workflows](../../guides/core_workflows.md), [artificial layer recipe](../../../sample_data/workflows/gravity_layer.json), [job runner](../../../terraworkbench_core/operation_jobs.py) and [workflow implementation](../../../terraworkbench_core/operation_workflows.py).

## Related implementation

[operations](../../../terraworkbench_core/operations.py), [operation_jobs](../../../terraworkbench_core/operation_jobs.py), [operation_workflows](../../../terraworkbench_core/operation_workflows.py)

<a id="package-api"></a>

## Installed package, stable API and command line

The distribution terraworkbench 1.2.0 installs the import terraworkbench_core and two equivalent command entries: terraworkbench and python -m terraworkbench_core. It does not install QGIS, Qt or the plugin. Install from PyPI in an isolated Python environment. From a source checkout, use python -m pip install . Base requirements are Python >=3.10, NumPy >=1.23,<3 and SciPy >=1.12,<2. SciPy 1.8 is unsupported. SimPEG and MIRAGE require Python >=3.11; on 3.10 the extra markers exclude those engines rather than making inversion available.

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

[Standalone scripts for the manual and guides](../../../examples/manual/api/README.md) use the bundled datasets with the installed package. For text files, inspect_text returns a dictionary of format suggestions. Build TextImportOptions with explicit ColumnSpec entries before passing the options to SurveyStore.import_file. A connected filter step with a QGIS catalog algorithm ID requires a host grid_filter_runner. Standalone recipes can use a Core grid product or call apply_proposals.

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

Success emits one JSON document on stdout and exit 0; --help emits text. Progress, warnings and diagnostics use stderr. Failure leaves stdout without result JSON and writes an error diagnostic containing error, message and exit_code to stderr, possibly after library warnings. The whole stderr stream need not be one JSON object. Codes are 2 invalid arguments/input, 3 optional dependency, 4 I/O, 5 execution, 130 cancellation. Non-finite grid cells are JSON null. The historical python -m terraworkbench_core.inversion entry remains. Inversion requires a new output folder; source data are not overwritten.

Jobs pin versions and permit references only to earlier steps. Connected jobs cover magnetics (including susceptibility and MVI), gravity (including reduction, leveling and gridding) and [gamma-ray spectrometry](../../guides/en/radiometry_workflow.md) (IAEA-TECDOC-1363). Output budgets are not a bound on total solver memory. Lower RMS is neither field calibration acceptance nor geological recovery.

For headless users installing terraworkbench from PyPI, use a release that includes the connected terrain, network and radiometry features with the all extra. Start with the [terrestrial gravity notebook](../../../notebooks/08_gravity_network_bouguer_inversion.ipynb) and its [gravity API script](../../../examples/manual/api/guide_gravity_workflow.py), or the [airborne radiometry notebook](../../../notebooks/09_radiometry_iaea_ternary.ipynb) and its [radiometry API script](../../../examples/manual/api/guide_radiometry_workflow.py). The scripts use the bundled synthetic data and write summary.json. The notebooks generate their own inputs and accept optional field data.

---

[Contents](README.md) · [Previous](24_gui_qgis.md) · [Next](26_recursos_desarrollo.md)

## Compatibility imports

- [Compatibility import paths](../../../compat/README.md)
