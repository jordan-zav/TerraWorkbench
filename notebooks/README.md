# Core Python notebooks

Use Jupyter with TerraWorkbench Core, independent of QGIS. The six synthetic examples need no downloads. The seventh notebook uses optional Search Phase III field data. Run from the checkout with the test Python, or install the Core package with storage, coordinates, survey-map, geomagnetism and inversion extras (survey-map provides Shapely for leveling). Execution also requires nbformat, nbclient and ipykernel. The repository runner uses the same interpreter for every kernel.

1. [Import and explore a survey database](01_import_explore.ipynb)
2. [QC and IGRF](02_qc_igrf.ipynb)
3. [Leveling and microleveling](03_level_microlevel.ipynb)
4. [Gridding and grid filters](04_gridding_filters.ipynb)
5. [Depth methods and a brief inversion](05_depth_inversion.ipynb)
6. [Complete workflow tour, with database tools and spectral filters](06_workflow_tour.ipynb)

7. [Search Phase III / Kemess magnetic survey](07_search_iii_kemess.ipynb) — corrections, contractor comparisons, 50 m grid, RTP, Tilt, TGA and a small MVI.

For notebook 07, prepare the CSV as described in the [dataset card](../docs/datasets/search_phase_iii.md). Set TW_KEMESS_CSV to its location or use the filename shown in the notebook when opening it directly in Jupyter. To run the notebook suite with the field data, set TW_KEMESS_CSV to the absolute CSV path before running the command below. The runner gives each kernel its own working directory. Without it, notebook 07 explains how to get the CSV and skips the field calculations. The checked-in results contain aggregate diagnostics only.

Run: python scripts/run_notebooks.py --output /path/to/executed

Temporary workspaces are removed by each notebook; the runner records per-notebook times and source hashes. Outputs contain only compact text diagnostics. Synthetic checks demonstrate numerical/API behavior, not field validation. The inversion uses two iterations and is not certified converged.

[Illustrated QGIS guides](../docs/guides/en/README.md)
