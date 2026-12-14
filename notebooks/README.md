# Core Python notebooks

[English](README.md) · [Español](README.es.md) · [Português](README.pt.md)

Use Jupyter with TerraWorkbench Core, independent of QGIS. The synthetic routes need no data downloads. Notebook 07 uses optional Search Phase III field data, and notebooks 08 and 09 add optional field comparisons to their synthetic routes. Run from the checkout with the test Python, or install the Core package with storage, coordinates, survey-map, geomagnetism and inversion extras (survey-map provides Shapely for leveling). Execution also requires nbformat, nbclient and ipykernel. The repository runner uses the same interpreter for every kernel.

1. [Import and explore a survey database](01_import_explore.ipynb)
2. [QC and IGRF](02_qc_igrf.ipynb)
3. [Leveling and microleveling](03_level_microlevel.ipynb)
4. [Gridding and grid filters](04_gridding_filters.ipynb)
5. [Depth methods and a brief inversion](05_depth_inversion.ipynb)
6. [Complete workflow tour, with database tools and spectral filters](06_workflow_tour.ipynb)
7. [Search Phase III / Kemess magnetic survey](07_search_iii_kemess.ipynb) — corrections, contractor comparisons, 50 m grid, RTP, Tilt, TGA and a small MVI.
8. [Terrestrial station network, Bouguer anomaly and density inversion](08_gravity_network_bouguer_inversion.ipynb)
9. [Airborne radiometry, IAEA reductions and replayable ternary map](09_radiometry_iaea_ternary.ipynb)

For notebook 07, prepare the CSV as described in the [dataset card](../docs/datasets/en/search_phase_iii.md). Set TW_KEMESS_CSV to its location or use the filename shown in the notebook when opening it directly in Jupyter. To run the notebook suite with the field data, set TW_KEMESS_CSV to the absolute CSV path before running the command below. The runner gives each kernel its own working directory. Without it, notebook 07 explains how to get the CSV and skips the field calculations. The checked-in results contain aggregate diagnostics only.

For notebooks 08 and 09 use Python 3.11+ and a Core build with the connected terrain, network and radiometry features, installed with the terraworkbench[all] extras. The PyPI release 1.2.0.post1 predates these features. Use the first command for a published version with these features or the second from the checkout. With a compatible Core package installed in the kernel environment, you can open the two notebooks directly in Jupyter. Both generate their synthetic inputs.

    pip install "terraworkbench[all]" nbformat nbclient ipykernel

    python -m pip install ".[all]" nbformat nbclient ipykernel

Set TW_CARSON_OCCUPATIONS_CSV and TW_CARSON_DEM_TIF together for the [Carson Sink](../docs/datasets/en/usgs_carson_sink.md) field comparison. Set TW_HYDRAULIC_RAD_CSV for [Hydraulic](../docs/datasets/en/nrcan_hydraulic.md). Use absolute paths for all three. The notebooks describe the prepared inputs and calibration.

From the repository root, run the [notebook runner](../scripts/run_notebooks.py).

    python scripts/run_notebooks.py --output /path/to/executed

The runner uses a fresh temporary workspace per notebook and records run times and source hashes. Opened directly in Jupyter, notebooks 08 and 09 write to a fresh subdirectory under work/. Checked-in outputs are compact text from the standard run. The short teaching inversions illustrate the API and data fit.

[Illustrated QGIS guides](../docs/guides/en/README.md)
