# NRCan · BC 2004 – G – Hydraulic

[English](nrcan_hydraulic.md) · [Español](../es/nrcan_hydraulic.md) · [Português](../pt/nrcan_hydraulic.md)

| Record | Value |
| --- | --- |
| Publisher | Natural Resources Canada, Geological Survey of Canada, Canadian Airborne Geophysical Data Base |
| Survey | Magnetic and radiometric, helicopter, 19–20 July 2005, 419 line-km, 500 m traverse spacing, 4,000 m control spacing, nominal directions 90°/0° (azimuth reference unspecified), average sensor height 120 m (CAGDB sidecar) |
| Catalogue | [Open Government dataset](https://open.canada.ca/data/en/dataset/adb83480-3044-51b4-9b88-dfe3113a644b) · [Catalogue API](https://open.canada.ca/data/api/3/action/package_show?id=adb83480-3044-51b4-9b88-dfe3113a644b) |
| Get survey files | [NRCan / Seequent DAP](https://geophysical-data.canada.ca/Portal/Search) · Hydraulic, 413 / 6 |
| Licence | [Open Government Licence – Canada](https://open.canada.ca/en/open-government-licence-canada), as identified in the dataset catalogue. See the [NRCan Geophysical Data Portal terms and attribution](https://geophysical-data.canada.ca/Portal/Search). |
| Official maps | [GSC Open File 5290](https://doi.org/10.4095/222418) · [Archive download](https://ostr-backend-prod.azure.cloud.nrcan-rncan.gc.ca/server/api/core/bitstreams/34d4a6f3-7b47-4606-a51a-691a448dda91/content), 53,661,302 bytes, SHA-256 cba37d30466764d364be801adbd301968fc8aff39a2b20e4e57ce80e83dd12e0 |
| Bundled RMI | Geosoft GRD and sidecar, NAD83 / UTM zone 10N, 125 m, 45,307 bytes, SHA-256 155659a5d76ecd030ae3c814cfcfc0369daf83e6b3c7e0db7059d20ad42ab625. |

Sheet 9 of Open File 5290 describes acquisition by Fugro Airborne Surveys, with GSC supervision and quality control. It records aircraft compensation, diurnal monitoring at a base station and a levelling network based on manually reviewed traverse and control crossings. IGRF removal used 20 July 2005 and the differentially corrected GPS height at each sample. The sheet specifies minimum-curvature gridding at 50 m for the map and a frequency-domain first vertical derivative. The separate CAGDB sample supplies the 125 m numeric RMI for the infill between the 1993 and 2003 Mount Polley surveys. Its centre-to-centre extent is 37.125 km by 5.250 km. The Open File 5290 ZIP contains PDF maps, a readme and a historical end-user agreement. The current [OSTR record](https://ostrnrcan-dostrncan.canada.ca/handle/1845/180393) lists the OGL. Keep the original notice with the archive.

The validation used files previously downloaded by the user from NRCan after the GDR returned HTTP 503 on 1 December 2026. The SHA-256 values below identify the local copies. A comparison with files served directly by GDR is pending. The DOI and OSTR archive identify the map edition. GDR identifies the numerical data and technical report.

| Input | Bytes | SHA-256 |
| --- | ---: | --- |
| BC_2004_G_Hydraulic - GDB Point Data - Final.gdb | 62,284,800 | dc9db69f68dfdfc3a9c6a5f0ee569a2c66b3c22c608678cb64619dab26fe7a9d |
| DB413TR_BC_2004_v3.pdf | 4,003,017 | c91b3cdb2edc168f2e2da4b0868c82005adcea5b810a24b946df74381f930531 |
| Technical report ZIP | 2,959,227 | 558326508ee1fdd49c14b659cf9d87ef405341a420f4852e1c28b73853752892 |
| 125 m residual total field ZIP | 64,826 | 27d023d132f4279a8115b861817e1407739ce7a04e4a4efbad6b785bbee5d126 |
| BC_2004_G_Hydraulic_mag_vd1.GRD | 46,149 | 5d7e4b96f63889d6495bda3c90c72934f37a24bb7124a39dae9ccbeebf5b79a6 |
| 125 m first vertical derivative ZIP | 65,699 | 5f0d439cbfca513cb7e5b5764a2c7ab0b7c9ac0e955d7ac649d82e5406835353 |

DB413TR, pp. 2-14 and 5-1 to 5-2, describes magnetic compensation, correction of cooling-fan offsets, lag measured by a flight test, long-wavelength diurnal correction, pointwise IGRF removal, and manual adjustment of lines and segments at reviewed crossings. The report specifies a 50 m minimum-curvature map and a 2-D FFT vertical derivative. The published processing applied no microlevelling. The GDR data used here provide 125 m RMI and 1VD. No official RTP was available in the copies.


## Download and prepare Hydraulic radiometry

Open the [NRCan viewer (Seequent DAP)](https://geophysical-data.canada.ca/Portal/Search), search **Hydraulic** (project **413**, part **6**), and obtain **GDB Point Data – Final** and **DB413TR** there. The guide uses the original Geosoft database and the official 125 m radiometric grids. The projected coordinates are **NAD83 / UTM zone 10N (EPSG:26910)**. The survey has **125 467** rows at 10 Hz, of which **12 548** have gamma observations at 1 Hz. The source groups include **13 traverse lines** and **10 tie lines**.

Export all channels from the GDB with the Geosoft bridge in a Python environment with GX Developer bindings. Then run the standard-library [Hydraulic preparer](../../../scripts/prepare_hydraulic_radiometry.py) on the bridge CSV. Use new output paths.

    python qgis_plugin/geosoft_bridge.py --input "BC_2004_G_Hydraulic - GDB Point Data - Final.gdb" --output bridge --extract-all
    python scripts/prepare_hydraulic_radiometry.py "bridge/BC_2004_G_Hydraulic - GDB Point Data - Final_all_channels.csv" Hydraulic.csv --summary Hydraulic.json
    python scripts/prepare_hydraulic_radiometry.py "bridge/BC_2004_G_Hydraulic - GDB Point Data - Final_all_channels.csv" Hydraulic-1Hz.csv --gamma-only --summary Hydraulic-1Hz.json

The preparer keeps source order and writes **source_row** as a one-based source data row. It converts the **L** and **T** prefixes to **traverse** and **tie**, writes the numeric line ID as **line**, and sets **control** to 0 and 1 respectively. Empty cells, textual nulls, nonfinite numbers and large negative GX floating-point dummies become blank. Archived ratio zeros are preserved. In the full CSV, rows without a gamma reading retain their navigation and blank radiometric cells. The 1 Hz extract selects rows with all four finite windows and positive live time. The JSON reports total, retained and valid gamma rows, acquisition classes, the count for L70040 and both file hashes.

| Channel family | Input or reference |
| --- | --- |
| Position and acquisition | **EASTING**, **NORTHING**, **TIME**, **FIDUCIAL**, **FLIGHT**, **DATE** |
| Instrument windows | **R_POT**, **R_URA**, **R_THO**, **R_TOT**, **R_COS**, **R_UPU** in cps and **R_LIVE** in ms |
| Supplied radon | **R_RDN**, downward-U radon in cps, already live-time corrected |
| Altimetry | **RALT** radar clearance and **RALT_STP** effective clearance, in m. **TEMP** in °C. **BALT** is altitude in m. |
| Corrected counts | **C_POT**, **C_URA**, **C_THO** in cps |
| Delivered products | **F_POT** (%), **F_URA** and **F_THO** (ppm), **F_TOT** (cps), **F_NADR** and **F_TADR** (nGy/h), **F_RUT**, **F_RUK**, **F_RTK** |

| File | SHA-256 |
| --- | --- |
| All-channel bridge CSV used in the tutorial | 90964fb596e8af6ab1a659f6374842ae0473f0843a8fa7612ddcb95b982dd2cd |
| Hydraulic.csv | d67947ea79ed38b3fd68facfedb24dc9be25825449691eb23c6e92e3b833bf3c |
| Hydraulic-1Hz.csv | 9e525575431b93d070ee464c5761d7be07ef0d9ee6065c413a61d73d9de1ad99 |
| Official K GRD | 2e4e61dab1590e000dfca1bd1bb7b5c3f826d11640eeb8795063e59b2eb3bb0e |
| Official eU GRD | 98aa661435752b6ae6bfc4cd233f114bb800d70ced9c059cefcf9810aa4dca5f |
| Official eTh GRD | c33601a3a3473da261ba70fca16de5e8b0318821a1d40cdab49c8d6ee9f394d3 |

Bridge versions may vary in CSV formatting. The GDB hash above identifies the source file. Cite Natural Resources Canada (2024), Canadian Airborne Geophysical Data Base, Airborne Geophysics Section, Geological Survey of Canada, Lands and Minerals Sector, Natural Resources Canada. The tutorial uses the narrative **110 m** radiometric calibration in DB413TR §5.2, including height gradients for stripping. The Appendix B C-FGSC control instead uses **120 m** and zero gradients. [English](../../guides/en/hydraulic_radiometry.md) · [Español](../../guides/es/hydraulic_radiometry.md) · [Português](../../guides/pt/hydraulic_radiometry.md)
