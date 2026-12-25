# Airborne radiometry at Hydraulic · visual walkthrough

![Hydraulic lineage from gamma windows to ratios and the ternary map](../images/en-lineage-hydraulic.svg)

[Español](../es/hydraulic_radiometry.md) · [Português](../pt/hydraulic_radiometry.md) · [Workflow index](README.md)

## Download the data and start

1. **Hydraulic.** Open the [NRCan Geophysical Data viewer (Seequent DAP)](https://geophysical-data.canada.ca/Portal/Search) and search for **Hydraulic**, project **413**, part **6**. In the viewer select **GDB Point Data – Final** to obtain **BC_2004_G_Hydraulic - GDB Point Data - Final.gdb**. The catalogue record identifies the survey; the viewer supplies the numerical files.
2. Follow the [GX export and CSV preparation](../../datasets/en/nrcan_hydraulic.md) to create **Hydraulic.csv** and **Hydraulic-1Hz.csv**. Create a TerraWorkbench survey project in QGIS, then import **Hydraulic.csv** in step 1.
3. **Tellus A9 comparison.** [Download the XYZ archive](https://gsi.geodata.gov.ie/downloads/Geophysics/Data/GSI_Tellus_A9_RAD_DATA_2022.zip) and [official grids](https://gsi.geodata.gov.ie/downloads/Geophysics/Data/GSI_Tellus_A9_RAD_GRIDS_2022.zip). Open **RAD_A9_2022_WEB.XYZ** as **Geosoft XYZ sections** in EPSG:2157, following [the Tellus import notes](../../datasets/en/gsi_tellus_a9.md); use the official grids in the comparison.

Follow the NRCan Hydraulic survey from instrument windows to a connected K–eTh–eU map. QGIS 3.44.12 captures use the actual survey. Download the original database and prepare both CSVs before starting. [Hydraulic data and preparation](../../datasets/en/nrcan_hydraulic.md#download-and-prepare-hydraulic-radiometry) · [Tellus A9 reference](../../datasets/en/gsi_tellus_a9.md)

## 1. Import the navigation and gamma observations

In **Survey databases > Database > New project**, create a survey workspace. In **Database > Import > Text, CSV, XYZ or TSV**, open **Hydraulic.csv**. Select **Delimited**, comma and decimal point. Set header row **1** and first data row **2**, then review **Channels**.

| Field | Value |
| --- | --- |
| X / Y | **EASTING / NORTHING**, m |
| Line ID / type | **line**, integer / **line_type**, text with the survey/control role |
| Clock / flight | **TIME**, s / **FLIGHT**, flight role |
| Clearance / atmosphere | **RALT**, **RALT_STP** and **BALT**, m. **TEMP**, °C. |
| Windows / acquisition | **R_POT**, **R_URA**, **R_THO**, **R_TOT**, **R_COS**, **R_RDN**, **R_UPU** in cps. **R_LIVE** in ms. |
| Published concentrations | **F_POT**, %. **F_URA** and **F_THO**, ppm. |
| CRS and display | **EPSG:26910**, NAD83 / UTM zone 10N. Enable **Create survey map on import**. |

![Hydraulic import, integer line ID and units](../images/hydraulic-visual-en-01-import.png)

![Traverses, orange tie lines and survey boundary](../images/hydraulic-visual-en-01-survey.png)

**You are on track if…** The database has **125 467 rows** and the map has **13 traverse entities and 10 tie entities**. **Suggest channels** fills common units. Confirm the STP clearance and live time units before importing.

**If you see this, check…** For generic column names review the delimiter and header before suggesting channels again. For a misplaced map check EPSG:26910 and the X/Y assignment. For undifferentiated lines assign the survey/control role to **line_type**.

## 2. Read the interleaved profile and compare A/B

Open the docked **Survey profiles** viewer for line **70040** (native name **L70040**). Select **R_POT** and use the sample axis to inspect the original spacing.

![Sparse R_POT profile and cursor](../images/hydraulic-visual-en-02-profile.png)

| Field | Value |
| --- | --- |
| Single profile | **R_POT**, cps, **Sample** axis |
| Compare A/B | **F_POT** as A and **F_URA** as B |
| Scale | **Dual axes**, K (%) on the left and eU (ppm) on the right |

![A/B with two scales and original values under the cursor](../images/hydraulic-visual-en-02-dual.png)

**You are on track if…** **L70040** has **1 149** finite gamma readings spaced exactly ten source rows apart. The profile shows the trace and snaps to an observed row. The readout uses the original values. The two units have separate scales.

**If you see this, check…** If every row has a gamma value, review which CSV you opened and how nulls were interpreted. If A/B has one scale, select **Dual axes**. A pointwise difference requires compatible units.

## 3. Build the IAEA-TECDOC-1363 window chain

Import **Hydraulic-1Hz.csv** as a separate database with the same CRS, roles and units. The extract keeps the acquisition clock and **source_row**. In **Tools > Connected survey job**, add the following steps in order. Review each form, tick the confirmation and click **OK**. Bind each step to the preceding outputs unless the table names an original channel. Coefficient sequences below are in **K / eU / eTh / TC** order.

| Field | Value |
| --- | --- |
| Window and live-time QC | **R_POT**, **R_URA**, **R_THO**, **R_TOT**, **R_COS**, **R_UPU**, **R_RDN**, **R_LIVE**. Interval **1 000 ms**. |
| Dead-time correction | **Measured live time**, interval **1 000 ms**. The supplied radon is already in corrected cps. |
| Aircraft background, cps | **12.3913 / 3.25725 / 6.55249 / 148.29**. Upward U **0.498797**. |
| Cosmic coefficients, cps/cps | **0.052280 / 0.045686 / 0.051165 / 0.950089**. Upward U **0.005280**. **Hann 9**, **line**, **TIME**, maximum gap **2 s**. |
| Supplied downward-U radon | **R_RDN** through the live-time step. Responses K / eTh / TC **0.93 / 0.08 / 14.18**. U response **1**. |
| Compton stripping | Altitude channel **RALT_STP**. α / β / γ **0.224 / 0.375 / 0.714**, a / b / g **0.053 / −0.001 / 0.000010**. Gradients α / β / γ **0.00049 / 0.00065 / 0.00069 m⁻¹**. |
| STP attenuation | **Precomputed STP**, **RALT_STP**, reference **110 m STP**. Positive μ **0.009297 / 0.008396 / 0.007610 / 0.007454 m⁻¹**. |
| Sensitivity | **56.9544 cps/%**, **8.37329 cps/ppm**, **3.67909 cps/ppm** and **20.6605 cps/(nGy/h)** for the TC-derived dose. |
| Natural dose weights | **13.08 / 5.43 / 2.69** in (nGy/h) per concentration unit, K / eU / eTh. |

![Hydraulic raw windows and live-time QC](../images/hydraulic-visual-en-03-qc.png)

![Aircraft offsets and cosmic Hann filter](../images/hydraulic-visual-en-03-background.png)

![Supplied radon](../images/hydraulic-visual-en-03-radon.png)

![Clearance-dependent Compton stripping](../images/hydraulic-visual-en-03-stripping.png)

| STP mode | Channels to bind |
| --- | --- |
| **Precomputed STP** | **RALT_STP** at Hydraulic or **E_HGT** at Tellus A9, directly in m STP |
| **Measured pressure** | Radar clearance (m), temperature (°C) and actual pressure, using the **kPa** or **hPa** slot |
| **ISA pressure altitude** | At Tellus A9 use **GCLEAR**, **TEMP** and **BARO** (m). The ISA model converts pressure altitude to pressure before the STP correction. |

![Hydraulic uses the archived RALT_STP clearance](../images/hydraulic-visual-en-03-stp.png)

![Tellus A9 uses GCLEAR, TEMP and BARO in ISA mode](../images/radiometry-en-stp-baro.png)

![Concentrations and dose-rate sensitivities](../images/hydraulic-visual-en-03-concentration.png)

**You are on track if…** Calibrated K/eU/eTh give **r = 0.9959 / 0.9965 / 0.9954** against **F_POT / F_URA / F_THO** on **12 548** paired samples. Use the dose outputs in nGy/h. The agreement uses supplied radon and the **110 m** narrative recipe. [DB413TR and Hydraulic data](../../datasets/en/nrcan_hydraulic.md#download-and-prepare-hydraulic-radiometry) · [IAEA-TECDOC-1363, chapter 5](https://www-pub.iaea.org/MTCD/Publications/PDF/te_1363_web.pdf)

**If you see this, check…** For very large corrections verify the m, ms and cps units and the **110 m** reference. **BALT** and **BARO** report altitude. For measured pressure use a pressure observation. For upward-detector radon use aircraft-specific calibration.

## 4. Compare individual and accumulated ratios

Add **Radioelement ratios** after concentrations and bind K, eU and eTh. In per-sample mode, eU/eTh, eU/K and eTh/K are divisions on individual rows. In accumulated mode, each ratio divides the sums over a contiguous line window. Include **line** and **TIME** to preserve the acquisition order and gaps.

| Field | Value |
| --- | --- |
| Per-sample thresholds for the exercise | K ≥ **0.15 %**, eU > **0 ppm**, eTh > **1 ppm** |
| Accumulated window | Radius **20** samples per side, maximum clock gap **2 s** |
| Accumulated minimum sums | **1 % K**, **5 ppm eU**, **5 ppm eTh** |
| Output review | **eU/eTh** dimensionless, **eU/K** and **eTh/K** in ppm/%, sample-count channel |

![Ratios accumulated along a line with element thresholds](../images/hydraulic-visual-en-04-ratios.png)

**You are on track if…** The denominator cutoff suppresses spikes and the accumulated result records how many observations contributed. On **3 712** traverse rows with both results in this exercise, the 99th percentile of eU/eTh falls from **1.330** per sample to **0.653** with accumulation. Separately, in the archived-control test, the point ratio had RMSE **21.68** against **F_RUT** before the eTh cutoff and **0.086** on the **8 695** traverse rows retained by **eTh > 1 ppm**.

**If you see this, check…** Inspect denominators close to zero and the effect of filtering on support. The archived product uses zero for rejected ratios. TerraWorkbench uses blanks by default. Compare like-for-like masks and keep separate records for the point and accumulated recipes.

## 5. Smooth in line and grid each element

Before interpolation, add **Grid the full survey** with one concentration as its value. Run **Hann** along line before gridding, as an antialiasing test following [IAEA §7.3](https://www-pub.iaea.org/MTCD/Publications/PDF/te_1363_web.pdf). Compare with the filter set to **None**. Repeat with K, eU and eTh as needed. **IDW** is a quick check with finite support. **Minimum curvature** needs a positive blanking distance for the comparison.

| Field | Value |
| --- | --- |
| Filter and grouping | **Hann**, **5** samples, **line**, **TIME**, **FLIGHT** |
| Segment limits | **2 s** and **150 m**. Line changes and missing reads also split segments. |
| Matched eU comparison | **F_URA**, traverses only. Minimum curvature at **50 m**, blanking **1 000 m**, up to **100** iterations. Sample bilinearly at official **125 m** centres. |

![Along-line controls and Hann filter](../images/hydraulic-visual-en-smoothing.png)

![Official eU grid and two interpolations on the same support](../images/hydraulic-comparison-eu.png)

**You are on track if…** On **12 088** common cells, eU RMSE drops from **0.278 to 0.202 ppm**, a **47.13% MSE reduction**. This comparison starts from released **F_URA**. The next step uses calibrated and levelled channels.

**If you see this, check…** If the filter has little effect, check that you are using the 1 Hz extract, the acquisition clock is in seconds and the gap limits permit a full window. Compare over the same cell centres and mask.

## 6. Create and reopen a connected ternary GeoTIFF

In the same job, add **Level with accepted controls** separately for each calibrated element. Use **line** and **control** (1 marks a tie line). Review the crossovers. Add **Grid the full survey**, enable **Radioelement ternary RGB** and choose the three levelled outputs. One connected step interpolates the elements on matching axes and publishes the GeoTIFF.

| Field | Value |
| --- | --- |
| K / eTh / eU | Levelled outputs of **K (%) / eTh (ppm) / eU (ppm)** |
| Grid | **EPSG:26910**, **125 m**, **Minimum curvature**, **375 m** blanking. Keep Hann and gaps from step 5. |
| Display stretch | **P2–P98** per band. **Equalization** spreads colours by the clipped CDF. **Physical limits** reuse K, eTh, eU min/max pairs across maps. |
| Four bands | **Red K**, **green eTh**, **blue eU**, **alpha** for common finite support |

![Connected ternary with levelled inputs, minimum curvature and Hann](../images/hydraulic-visual-en-ternary-form.png)

![RGBA in QGIS and the processing history with three levelled inputs](../images/hydraulic-visual-en-ternary-result.png)

**You are on track if…** The map has **12 466** opaque cells and transparent cells outside common support. In the layer menu, open **TerraWorkbench > View processing history**. Select the ternary and open **Inputs and outputs** to see the three levelled input branches, which share the correction chain and appear in one timeline. In the original 1 Hz database, choose **Load ternary GeoTIFF recipe** in the connected job dialog, review it and run it again. The four bands match pixel for pixel.

**If you see this, check…** If the map looks grey, review the multiband renderer and alpha band **4**. If recipe loading reports a database mismatch, reopen the original database with its input versions. If colours shift between maps, use common physical limits.

### Compare with Tellus A9

The A9 flight archive has **251 233** samples in **EPSG:2157**. Start from the released **C_POT_DLU**, **C_THO_DLU** and **C_URA_DLU** to check gridding independently of instrument corrections. IDW at the official **50 m** cell centres gives **r = 0.9903 / 0.9924 / 0.9979** for K / eTh / eU. The figure renders both sets of grids on their shared support with physical limits from P2–P98 of the official grids. In **Ternary image — K/eTh/eU**, enter limits of **0.585–2.018 %**, **2.558–10.733 ppm** and **0.328–1.472 ppm** in K, eTh, eU order to approximate that stretch. [Tellus A9 download, height cuts and licence](../../datasets/en/gsi_tellus_a9.md)

![Tellus ternaries from official 50 m grids and from IDW of final line concentrations](../images/tellus-ternary-comparison.png)

[Troubleshooting · The grid has many gaps or looks too smooth](troubleshooting.md#the-grid-has-many-gaps-or-looks-too-smooth)
