# Bolivian Altiplano aeromagnetics, 0530-004

[English](noaa_bolivian_altiplano.md) · [Español](../es/noaa_bolivian_altiplano.md) · [Português](../pt/noaa_bolivian_altiplano.md)

**Citation.** NOAA National Centers for Environmental Information (NCEI), *Aeromagnetic and Bouger Gravity Data from Bolivia*, G01285, survey 0530-004, 1991 BGM flight data contributed by the US Trade and Development Agency. Regional context in Cady, J. W. and Wise, R. A. (1992), *Gravity and magnetic studies*, USGS Bulletin 1975, pp. 56–62 and plates 4 and 5. The campaigns described for the plate 5 compilation and the 1991 BGM survey are separate releases. The chapter does not establish the datum of 0530-004. NOAA's reported 500 m **composite grid interval** also does not document this block's flight-line spacing. [Bulletin 1975](https://doi.org/10.3133/b1975) · [NOAA documentation for the compilation and BGM](https://www.ngdc.noaa.gov/mgg/gravity/1999/document/html/bolg_doc.html)

The ZIP inventory includes DAT, TXT, MAG88T, headers, format descriptions, brief block notes, conversion logs and location maps. It contains no grids or acquisition and processing report. Cady mentions ASCII grids of the 1991 BGM flight delivered to USTDA that could not be located online. He describes UTM coordinates in km for tape 1 of the regional compilation, with central meridian −69°, base latitude −23° and no false easting or northing. That description does not establish the 1991 flight CRS or datum.

**Access and reuse, verified on 15 December 2026.** The NOAA ISO record says Bolivia's Ministry of Mines and Metallurgy approved public release, with “Use Constraints: None” and “Access Constraints: None”. Data.gov lists CC0 and accessLevel “non-public”, which conflicts with NOAA's release statement and open download. The tutorial relies on the custodian's official record, credits the source and publishes derived maps. Prepare the ZIP and CSV locally. [NOAA ISO G01285](https://data.noaa.gov/waf/NOAA/NESDIS/NGDC/MGG/Geophysics/iso/xml/G01285.xml) · [Data.gov record](https://catalog.data.gov/dataset/aeromagnetic-and-bouger-gravity-data-from-bolivia) · [NOAA download](https://www.ngdc.noaa.gov/mgg/trk/aeromag/bolivian_altiplano/bolivian_altiplano.zip)

| Item | Value |
| --- | --- |
| Identification | 0530-004. DAT and DOC say Area 3 or BGM3. The H88T header says Area 4. Use the file identifier. |
| MAG88T | bolivian_altiplano/0530-004/data/mag88t/0530-004.m88t |
| Originals compared | data/original/0530-004.DAT and 0530-004.txt, Bolivian_Altiplano .FMT and docs/0530-004.DOC. |
| Measured coverage | 132,682 records from 12 and 15 July 1991. Latitude −17.4880° to −17.0562°, longitude −69.6483° to −69.0309°. |
| Estimated geometry | Median consecutive sample spacing of 24.5 m. Across a central transect, two gap groups have medians of 504 and 998 m. |
| CRS and horizontal datum | PSAD56 (EPSG:4248) inferred by comparing barometric altitude minus radar clearance with GLO-30. Bolivia operation EPSG:1202 transforms to WGS 84 (EPSG:4326), followed by UTM zone 19S (EPSG:32719). NOAA leaves the datum unspecified. |
| Heights | ALT_BAROM spans 5163 to 5254 m with no declared vertical reference. ALT_RADAR is recovered from 0530-004.txt by line and fiducial, with 132,682 values from 173 to 1459 m. The medians are 1178 m in the 500 m zone and 1006 m in the 1000 m zone. ALT_GPS and ALT_RADAR are empty in MAG88T. |

| SHA-256 | |
| --- | --- |
| ZIP | 29f7c693a8244b5bc07ff48ce5ad8e64c7f2c9c8be0282cb453b48ea37b20dd4 |
| MAG88T | 7f456f9a43a48b9912e45080e6300210bf0974fbad64ed81fc1d18535c994890 |
| 0530-004.txt | 8a0bb3eaca18caec7d581026f9367d58f231635a4c0f9e57f7e011f799108291 |
| CSV | ebbf2d9d1d34211e8f332d6fdf5a36b9e06eb0fa341b745a1746b5757833e2b7 |

Open the [tutorial](../../guides/en/altiplano_low_latitude.md) and follow the [preparation script](../../../scripts/prepare_altiplano.py).
