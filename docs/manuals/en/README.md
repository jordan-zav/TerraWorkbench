# TerraWorkbench: complete chapter manual

[English](../en/README.md) · [Español](../es/README.md) · [Português](../pt/README.md)

## Download the data and start

1. [Download the CC0 test CSV](../../../sample_data/synthetic/synthetic_survey_points.csv) using **Download raw file** on GitHub, or open the bundled copy.
2. In QGIS choose **Raster → TerraWorkbench → Survey databases**, create a workspace and open the CSV with **Import text / Parquet**. Follow the [import exercise](../../guides/en/quick_start.md) for the controls. Use the CSV's own CRS and metadata from the [sample data README](../../../sample_data/README.md). Assign easting and northing to X/Y, line_id to Line and EPSG:32718 as the survey CRS. Run the import to draw the survey lines.
3. For a real survey, choose [Kemess](../../guides/en/search_iii_kemess.md), [Carson Sink](../../guides/en/carson_sink_gravity.md) or [Hydraulic/Tellus A9](../../guides/en/hydraulic_radiometry.md). Each guide starts with its download and first operation.

Updated 16 December 2026 · chapters 07 and 10. General review, 16 November 2026.

This manual develops the available modules from first principles through procedures, contracts and limits. It complements the interface EN/ES/PT practical handbook and existing scientific campaigns. Documentation is not a new field campaign or a declaration that all geophysics is solved.

## How to use it

Read chapters in order to learn the environment, or start with a discipline and return to shared conventions. Chapters 15–17 distinguish model, fit, convergence and recovery. Experimental APIs and specialised integration still pending are identified in context.

Exhaustive signatures are derived from code. Original docstrings retain their technical language; editorial notes, headings and navigation have ES/EN/PT editions. IDs, channel names, keys and equations do not change with translation.

## Chapters

| # | Topic |
| ---: | --- |
| 01 | [What TerraWorkbench is and where to start](01_getting_started.md) |
| 02 | [Installation, dependencies and environment](02_installation.md) · [Update notices](02_installation.md#update-notices) |
| 03 | [Coordinates, units, heights and conventions](03_coordinates.md) |
| 04 | [Importing text, GRD and geospatial data](04_importing.md) |
| 05 | [Workspaces, channels, versions and lineage](05_workspaces_channels.md) |
| 06 | [QC, trajectory, timing and acquisition corrections](06_profiles_qc.md) |
| 07 | [Crossovers, levelling and interpolation](07_leveling_gridding.md) |
| 08 | [Spatial filters, masks and mosaics](08_spatial_filters.md) |
| 09 | [FFT, continuation, derivatives and spectral analysis](09_fft_spectra.md) |
| 10 | [Magnetometry, the main field and compact sources](10_magnetometry.md) |
| 11 | [Land gravity, networks and 2D models](11_gravimetry.md) |
| 12 | [Terrain, isostasy, flexure and tensors](12_terrain_isostasy.md) |
| 13 | [Gamma radiometry, spectra and radon](13_radiometry.md) |
| 14 | [Structural attributes and source depth](14_structure_depth.md) |
| 15 | [Gravity and susceptibility modelling and inversion](15_potential_field_inversion.md) |
| 16 | [MVI, joint inversion and structural assumptions](16_mvi_joint_inversion.md) |
| 17 | [Convergence, resolution, uncertainty and validation](17_resolution_uncertainty.md) |
| 18 | [DC resistivity, ABMN geometry and PDE](18_dc_resistivity.md) |
| 19 | [IP, SIP, Cole–Cole and current history](19_ip_sip.md) |
| 20 | [FDEM, TEM, transients and magnetotellurics](20_em_mt.md) |
| 21 | [Self-potential and reference networks](21_self_potential.md) |
| 22 | [GPR, seismic traces and boreholes](22_waves_soundings.md) |
| 23 | [Multisource integration and experimental methods](23_integration_experiments.md) |
| 24 | [QGIS interface, forms, languages and captures](24_qgis_gui.md) |
| 25 | [Python API, jobs and reproducible workflows](25_api_workflows.md) |
| 26 | [Resources, tests, packaging and maintenance](26_development_resources.md) |
| 27 | [Reproducible tutorials from scratch](27_tutorials.md) |
| 28 | [Scientific evidence, results chapters and publication](28_publication_evidence.md) |
| 29 | [Viewing inversion models](29_inversion_viewer.md) · [Interpret the scene](../../guides/en/integrated_3d_scene.md#interpret-the-scene) · [Share the scene](../../guides/en/integrated_3d_scene.md#share-the-scene) · [Geophysical grids and Copernicus DEM](../../guides/en/integrated_3d_scene.md#geophysical-grids-and-a-dem-for-the-area) · [Survey DEM and Copernicus check](../../guides/en/integrated_3d_scene.md#survey-dem-and-copernicus-check) |
| 30 | [Source depth and campaign layouts](30_map_interpretation.md) |
| 31 | [Lineaments with the installed MIRAGE engine](31_lineaments.md) |

## References and supporting material

- [API reference](../../reference/api/en.md)
- [Structured inventory](../../reference/api/core_inventory.json)
- [Editorial API notes](../../reference/api/notes/en.json)
- [QGIS catalogue](../../reference/catalogues/en/qgis.md)
- [Sources and citation policy](sources.md)
- [Executed examples](../_meta/examples.json)
- [Capture provenance](../_meta/captures.json)
- [General documentation index](../../README.md)
- [Practical handbook](../../handbook/en/handbook.md)

## Project resources

- [Project overview](../../../README.md)
- [Release history](../../../CHANGELOG.md)
- [Bundled sample data](../../../sample_data/README.md)

## Images and reproducibility

The visual inventory includes conceptual diagrams, controlled numerical figures, workspace and chapter-reader captures, acquisition preview, multisensor compensation, QC flags and summaries, DWT, inversion/review, source-depth forms, four campaign layouts and MIRAGE. The capture record distinguishes the supplied 16 November interface evidence from historical images. Hashes establish file identity; structural locale checks and offscreen renders do not certify usability, narrow-window/DPI acceptance or geological validity.

Reading needs only the documentation tree; source links require the full checkout. No PDFs are generated. Historical reports remain in their original language with metrics and dates intact.

## What complete means

Every terraworkbench_core Python module has an assigned chapter in shared coverage. All three editions have the same 31 IDs, sections, tables and technical links checked by a parity manifest. This verifies documentation coverage and structural correspondence, not universal scientific validation or stability of every function.

Evaluate each area using contracts, references, tests and results. Historical dates and counts do not certify later revisions.

[31. Lineaments with the installed MIRAGE engine](31_lineaments.md)


[API](25_api_workflows.md#package-api) · [CLI](25_api_workflows.md#package-cli) · [BAS](27_tutorials.md#bas-workflow) · [UAV](27_tutorials.md#uav-workflow)

[Tool reference by workflow stage](../../guides/en/tool_reference.md)
