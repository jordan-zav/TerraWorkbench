# Lightning Creek total-field magnetic anomaly

[English](lightning_creek.md) · [Español](../es/lightning_creek.md) · [Português](../pt/lightning_creek.md)

Grid of the total-field magnetic anomaly over the Lightning Creek Sill Complex in Queensland, Australia. The Fatiando a Terra project derived it for documentation and tutorials from the Geoscience Australia P1029 survey.

## Source, citation and use

Cite the original survey and the derived grid.

- Geophysical Acquisition & Processing Section (2019). *MIM Data from Mt Isa Inlier, QLD (P1029), magnetic line data, AWAGS levelled*. Geoscience Australia, Canberra. [pid.geoscience.gov.au/dataset/ga/142419](https://pid.geoscience.gov.au/dataset/ga/142419)
- Uieda, L. & Gomez, M. (2022). *Fatiando a Terra Data: Lightning Creek Sill Complex, Australia - Airborne total-field magnetic anomaly grid*. Zenodo. [10.5281/zenodo.7079711](https://doi.org/10.5281/zenodo.7079711)

Both are released under [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/). TerraWorkbench publishes derived maps with this attribution. The NetCDF is downloaded from its provider.

## Record

| Item | Value |
| --- | --- |
| Original survey | P1029, 1990–1992, 200 m line spacing and 80 m terrain clearance, levelled to AWAGS |
| Processing by the grid authors | Crop, projection to UTM and interpolation to 50 m at a height of 500 m |
| Size | 346 columns × 370 rows |
| CRS | WGS 84 / UTM zone 54S (EPSG:32754). The survey record declares GDA94 (EPSG:4283). |
| Height | Orthometric, 500 m at every node |
| Range | −1,785.3 to +3,798.1 nT |

## Download and prepare

| File | SHA-256 |
| --- | --- |
| [lightning-creek-magnetic-grid.nc](https://zenodo.org/records/7079711/files/lightning-creek-magnetic-grid.nc), 183,298 bytes | d83f5d89f82cee128227746e2edab4498d37a3904c4770752135b7972d64629f |
| **lightning_creek_points.csv**, output of the preparer | 21b374685b0613eaee5c0aa1aeea5339d1cf75fe8b00c69e9bcfd715c70ca6c1 |

The [preparer](../../../scripts/prepare_lightning_creek.py) checks the hash, writes the unpacked GeoTIFF and samples 289 points. The 50 nT uncertainty and the 250 m terrain elevation in the CSV are teaching assumptions added by the preparer.

[Magnetic vector inversion tutorial](../../guides/en/mvi_lightning_creek.md)
