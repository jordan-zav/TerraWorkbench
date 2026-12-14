# GSI · Tellus 2022 A9, Cork

[English](gsi_tellus_a9.md) · [Español](../es/gsi_tellus_a9.md) · [Português](../pt/gsi_tellus_a9.md)

| Record | Value |
| --- | --- |
| Citation | Geological Survey Ireland. Tellus airborne geophysical survey, Block A9 (Cork), 2022 radiometric release. Survey flown 25 July–21 September 2021. |
| Technical reference | Sander Geophysics Limited, Tellus Block A9 technical report TR-904-000, March 2022, §9 and Tables 18–19. [Report](https://gsi.geodata.gov.ie/downloads/Geophysics/Reports/GSI_Tellus_TR_904_000.pdf) · [Release notes](https://gsi.ie/wp-content/uploads/2026/07/Tellus_Airborne_Block_A9_Data_Release.pdf) |
| Catalogue | [GSI A9 block](https://www.gsi.ie/data-and-maps/geophysics/#Tellus2022-A9blockCork) |
| Licence | Contains Irish Public Sector Data (Geological Survey Ireland) licensed under a [Creative Commons Attribution 4.0 International (CC BY 4.0) licence](https://creativecommons.org/licenses/by/4.0/). Attribute GSI and identify derived processing. |
| Geometry | **IRENET95 / Irish Transverse Mercator (EPSG:2157)**. **251 233** 1 Hz samples in **272** flight-line sections. Nominal flying height **60 m**, line spacing **200 m**. |
| Official products | Four numerical **50 m** grids for K, eU, eTh and TC. The grid archive also supplies a rendered ternary image. |

## Download and import Tellus A9

| File | SHA-256 |
| --- | --- |
| [GSI_Tellus_A9_RAD_DATA_2022.zip](https://gsi.geodata.gov.ie/downloads/Geophysics/Data/GSI_Tellus_A9_RAD_DATA_2022.zip) | dc67851b9b419cea5d79b1ffd709e05bfc931b73ed10ef6eeced187517d23394 |
| RAD_A9_2022_WEB.XYZ inside the lines ZIP | 87540acbe8bfcc41d5310c83abd779a257d35a8300ee614d43b793c526263fc6 |
| [GSI_Tellus_A9_RAD_GRIDS_2022.zip](https://gsi.geodata.gov.ie/downloads/Geophysics/Data/GSI_Tellus_A9_RAD_GRIDS_2022.zip) | d953baad7ed10c8e20e6940636e5efdd9ad286ff39628bbeba84f8f1e0cbf79a |
| TR-904-000 report PDF | 93c473280caea093663b65c894f5b79f1d5c2bf2a9dc8e5d9b50ad2f69947ff2 |

Extract the archives locally. Import **RAD_A9_2022_WEB.XYZ** as **Geosoft XYZ sections** with the **ITM_X** and **ITM_Y** coordinates in EPSG:2157 and the line from the section header. Keep the original **DATE** values. Import each official numerical GRD in the same CRS at its native 50 m spacing. [Import a Geosoft grid](../../guides/en/geosoft_grd.md)

| Channel family | Field and unit |
| --- | --- |
| Lag-corrected windows | **R_POT**, **R_URA**, **R_THO**, **R_TOT**, all cps |
| STP inputs | **E_HGT**, archived effective clearance in m STP. **GCLEAR**, ground clearance in m. **BARO**, pressure altitude in m. **TEMP**, °C. |
| Released concentrations | **C_POT_DLU** (%), **C_URA_DLU** (ppm), **C_THO_DLU** (ppm), **C_TOT_DLU** (cps) |

The public lines archive omits the live-time, cosmic, upward-U and full-spectrum inputs needed to reproduce the complete contractor reduction. **E_HGT** can be used directly. The ISA option derives pressure from **BARO** and uses **TEMP** with **GCLEAR**. The validated gridding comparison starts from the released concentrations and uses IDW (12 neighbours, power 2, 400 m radius) on the official centres after the report's height cuts (**E_HGT** below 450 m for K, eTh and TC, below 300 m for eU). On common cells, **r = 0.9903, 0.9979, 0.9924** for K, eU and eTh respectively.

[English tutorial](../../guides/en/hydraulic_radiometry.md) · [Tutorial en español](../../guides/es/hydraulic_radiometry.md) · [Tutorial em português](../../guides/pt/hydraulic_radiometry.md)
