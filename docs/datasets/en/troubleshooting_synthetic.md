# Synthetic data for Troubleshooting

[English](../en/troubleshooting_synthetic.md) · [Español](../es/troubleshooting_synthetic.md) · [Português](../pt/troubleshooting_synthetic.md)

## Suggested citation

TerraWorkbench, Synthetic data for the Troubleshooting guide.

## Source and URL

Reproducible local generation. The versioned generator is the data source and its relative link opens the code from the guide.

Run from the repository root with QGIS 3.44.12 Python. Use a new output directory and a separate directory for ppigrf, Harmonica and the inversion stack. The record identifies the versions used.

<code>python-qgis-ltr.bat scripts/build_troubleshooting_evidence.py --output OUTPUT --packages PACKAGES</code>

[Generator](../../../scripts/build_troubleshooting_evidence.py)

## License

The data created for these trials are dedicated under CC0 1.0 Universal. IGRF coefficients are read from ppigrf and are not redistributed with the dataset.

[CC0 1.0 Universal](https://creativecommons.org/publicdomain/zero/1.0/)

## CRS and datum

The coordinate control and synthetic grid use WGS 84 / UTM zone 18S (EPSG:32718). To reproduce the offset, the generator produces PSAD56 / UTM zone 18S (EPSG:24878) coordinates and tests wrong WGS 84 / UTM zone 18S and 19S (EPSG:32719) labels. IGRF uses WGS 84 geodetic longitude and latitude, with ellipsoidal height in km. The other profiles use local metres. The vertical trial uses a constant created as synthetic input, with no actual geoid applied.

## SHA-256

The input CSV is generated in UTF-8 with LF line endings. The record includes SHA-256 hashes for the images and the generator normalized to LF.

- synthetic-troubleshooting.csv · 2bf7d02cef14a4eb9a0b0bf08ff4aed8290a2c316a1860937d0ba625369e1105
- build_troubleshooting_evidence.py · d15d4b31c8e9ea2032bbc362037e31db477ab948fd935fc8b370263d09593a59
- [Execution record and SHA-256](../../guides/images/troubleshooting/troubleshooting-provenance.json)
