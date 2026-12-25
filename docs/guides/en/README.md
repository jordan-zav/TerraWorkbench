# Step-by-step workflows

[English](../en/README.md) · [Español](../es/README.md) · [Português](../pt/README.md)

Scope: these are interface tutorials, not scientific or field validation. Review QC, support, residuals and assumptions for each dataset. Plugin controls are shown in the guide language; QGIS host buttons may remain English. The GRD workflow and group tree use reviewed English captures. Source records and image hashes are in [provenance](../images/provenance.json).

- [Low-latitude airborne magnetics in the Bolivian Altiplano](altiplano_low_latitude.md) · [Dataset record](../../datasets/en/noaa_bolivian_altiplano.md) · [Preparation script](../../../scripts/prepare_altiplano.py)
- [Import a survey and display lines](quick_start.md) — 10 screenshots
- [Databases, lines and channels](database_channels.md) — 18 screenshots
- [Magnetic processing with a saved recipe](magnetic_processing.md) · [Diagram](../images/en-workflow-magnetic.svg) — 7 screenshots
- [Grid a survey channel](gridding.md) — 8 screenshots
- [Source depth and inversion](depth_inversion.md) — Screenshots and defaults for a small QGIS run
- [Inversion transect, vertical A/B/B−A and support](inversion_transect.md)
- [Integrated 3D scene](integrated_3d_scene.md)
- [Survey DEM and Copernicus check](integrated_3d_scene.md#survey-dem-and-copernicus-check)
  - [Geophysical grids and a DEM for the area](integrated_3d_scene.md#geophysical-grids-and-a-dem-for-the-area)
  - [Share the scene as HTML or glTF](integrated_3d_scene.md#share-the-scene)
  - [Interpret the scene](integrated_3d_scene.md#interpret-the-scene)
- [Update notices](../../manuals/en/02_installation.md#update-notices)
- [Headless workflows with Python and the CLI](headless_python_cli.md)
- [Import and preserve a Geosoft GRD](geosoft_grd.md) — 5 screenshots

- [Process Search Phase III magnetics at Kemess](search_iii_kemess.md)

  [Geoscience BC download page](https://www.geosciencebc.com/projects/2017-sea02/) · [Which ZIP to download and how to prepare the Kemess CSV](../../datasets/en/search_phase_iii.md#download-and-prepare-kemess)

- [Connected airborne, ground and coastal gravity in QGIS](gravity_workflow.md) · [Diagram](../images/en-workflow-gravity.svg)
- [Carson Sink CG-5 ground gravity and 3D density inversion](carson_sink_gravity.md) · [Dataset](../../datasets/en/usgs_carson_sink.md) · [Preparer](../../../scripts/prepare_carson_sink.py)
- [Scalar and vector magnetic inversion at Lightning Creek](mvi_lightning_creek.md) · [Dataset record](../../datasets/en/lightning_creek.md) · [Preparer](../../../scripts/prepare_lightning_creek.py)
- [Connected airborne radiometry and ternary maps in QGIS](radiometry_workflow.md) · [Diagram](../images/en-workflow-radiometry.svg)
- [Airborne radiometry at Hydraulic and Tellus A9](hydraulic_radiometry.md) · [Hydraulic](../../datasets/en/nrcan_hydraulic.md#download-and-prepare-hydraulic-radiometry) · [Tellus A9](../../datasets/en/gsi_tellus_a9.md) · [Preparer](../../../scripts/prepare_hydraulic_radiometry.py)

![Nine TerraWorkbench stages with method-specific corrections and a microleveling loop back to gridding](../images/en-workflow-overview.svg)

[Manual](../../manuals/en/README.md) · [Core notebooks](../../../notebooks/README.md)

[Tool reference by workflow stage](tool_reference.md)

[Continuation worms and source-depth robustness](potential_structure.md).

- [Editable 2D GRAV–MAG profiles](potential_forward.md)
- [Technical guides](../technical/README.md)

## Troubleshooting

[Find by symptom](troubleshooting.md)
