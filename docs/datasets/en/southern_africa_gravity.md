# Southern Africa ground-based gravity v1

[English](southern_africa_gravity.md) · [Español](../es/southern_africa_gravity.md) · [Português](../pt/southern_africa_gravity.md)

The Southern Africa compilation provides absolute gravity in mGal, longitude and latitude in degrees, and sea-level height in metres. The original horizontal datum is unspecified. The example treats the coordinates as WGS 84 for teaching and explicitly projects the 26–28° E, 27–25° S subset to EPSG:32735. This yields 620 points. The projection assumption limits positional interpretation.

| Record | Value |
| --- | --- |
| Citation | Leonardo Uieda (2022). Fatiando a Terra Data: Southern Africa - Ground-based gravity, v1. Compiled from NOAA NCEI. |
| Persistent identifier | [DOI 10.5281/zenodo.5882430](https://doi.org/10.5281/zenodo.5882430) |
| Source and licence | [Release and provenance](https://github.com/fatiando-data/southern-africa-gravity), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) for the redistributed compilation. Original measurements are public domain. |
| Original download | [southern-africa-gravity.csv.xz](https://github.com/fatiando-data/southern-africa-gravity/releases/download/v1/southern-africa-gravity.csv.xz) |
| SHA-256 of download | f5f8e5eb6cd97f104fbb739cf389113cbf28ca8ee003043fab720a0fa7262cac |

The connected workflow uses the published absolute gravity directly. The file has no acquisition time, base repeats, or tide series. The [synthetic exercise](../../guides/en/gravity_workflow.md) includes those fields and a matched DEM. The public data smoke reads the compressed original, verifies its hash and records the projected example separately. The source file is downloaded separately from the plugin.

[English guide](../../guides/en/gravity_workflow.md) · [Guía en español](../../guides/es/gravity_workflow.md) · [Guia em português](../../guides/pt/gravity_workflow.md)
