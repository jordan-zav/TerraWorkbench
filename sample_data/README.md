# TerraWorkbench sample data

## Bundled synthetic examples

The synthetic directory contains educational magnetic, gravity, DEM and calibrated radiometric GeoTIFFs and survey-like CSV points in EPSG:32718. They were generated specifically for TerraWorkbench and released under [CC0-1.0](https://creativecommons.org/publicdomain/zero/1.0/). They are artificial values, not observations or geological evidence. Their provenance and units are in [the manifest](synthetic/manifest.json).

Regenerate explicitly using the QGIS Python interpreter: <code>python scripts/generate_sample_data.py</code>. Generation is separate from ordinary validation and should be performed on a working copy.

The connected gravity exercise uses [gravity_workflow.csv](synthetic/gravity_workflow.csv) and [gravity_dem.tif](synthetic/gravity_dem.tif) in EPSG:32631. Both are CC0-1.0 and independent of the older EPSG:32718 samples. See the [gravity guide](../docs/guides/en/gravity_workflow.md) for field mappings and numerical checkpoints.

The [coastal station CSV](synthetic/gravity_coastal.csv) and [combined land and seabed DEM](synthetic/gravity_coastal_dem.tif) are CC0-1.0 in EPSG:32631. The ten readings reproduce 7.25 mGal complete Bouguer with the [coastal example settings](../docs/guides/en/gravity_workflow.md#marine-and-coastal-bouguer).

The CC0-1.0 [airborne radiometry example](synthetic/radiometry_workflow.csv) has 84 interval-normalized observations in EPSG:32631 and independent concentration targets. Follow the [connected radiometry guide](../docs/guides/en/radiometry_workflow.md) to recover those targets.

## External surveys

No NRCan grids or other third-party source surveys are distributed in the public edition. Private development data remain in the development archive. The plugin hides unavailable NRCan example actions; generic GRD import continues to accept a legitimate file chosen by the user. User-selected external test directories are optional and never part of a release package.
