# Standalone manual examples

[English](README.md) · [Español](README.es.md) · [Português](README.pt.md)

Use Python 3.11 or later. Install terraworkbench[all] in a virtual environment to run the full set with the portable engines. Each script accepts --output followed by a new directory and writes summary.json. Run scripts by path from any directory.

    python examples/manual/api/guide_quick_start.py --output survey-example
    python examples/manual/api/ch25_api_workflows.py --output api-example
    python examples/manual/api/guide_gravity_workflow.py --output gravity-example
    python examples/manual/api/guide_radiometry_workflow.py --output radiometry-example

The scripts resolve sample_data relative to the source tree. Set TW_SAMPLE_DATA to the absolute path of a separate copy of that folder if needed. The Kemess guide alone accepts external data through TW_KEMESS_CSV. Its summary records a clean skip when the variable or file is missing.

The gravity and radiometry guides use the committed synthetic CSVs and gravity DEM. They require a Core build with the connected terrain and ternary features. From this checkout, install it with python -m pip install ".[all]". Each summary lists output paths relative to the run and SHA-256 hashes of the GeoTIFFs. The gravity recipe names the pinned DEM copied beside it. Resolve this path from the run directory when replaying the recipe.

The public source export omits NRCan data. The GRD example needs the Hydraulic DEM in sample_data/nrcan/Hydraulic. See the [sample data notes](../../../sample_data/README.md).

The examples use the stable Core facade for numerical operations wherever it provides them, with dedicated readers for format support. The Geosoft GRD example uses Harmonica and Rasterio. The source-depth and inversion-viewer examples export arrays or tables suitable for inspection. QGIS project persistence, layer symbology, interactive map selection, final layouts and the native 3D scene are covered in the [manual](../../../docs/manuals/README.md).

| Workflow | Examples | Extras |
| --- | --- | --- |
| Import and survey channels | [guide_quick_start.py](guide_quick_start.py), [guide_database_channels.py](guide_database_channels.py) | storage |
| Coordinate round trip | [ch03_coordenadas.py](ch03_coordenadas.py) | coordinates |
| Geosoft GRD | [guide_geosoft_grd.py](guide_geosoft_grd.py) | harmonica, export |
| Gridding and microleveling | [guide_gridding.py](guide_gridding.py), [guide_magnetic_processing.py](guide_magnetic_processing.py) | storage, coordinates, export |
| Depth and inversion | [guide_depth_inversion.py](guide_depth_inversion.py), [ch29_visor_inversiones.py](ch29_visor_inversiones.py) | inversion, export |
| Lineaments | [ch31_lineamientos.py](ch31_lineamientos.py) | lineaments, export |
| Complete Bouguer, minimum curvature, 1VD and Airy | [guide_gravity_workflow.py](guide_gravity_workflow.py) | storage, coordinates, survey-map, harmonica, export |
| IAEA gamma reduction, STP and Hann ternary replay | [guide_radiometry_workflow.py](guide_radiometry_workflow.py) | storage, tables, coordinates, export |
| Reference Kemess crop | [guide_search_iii_kemess.py](guide_search_iii_kemess.py) | all |

The results establish reproducibility for the example inputs and version. The dataset guides document field validation.
