# Connected gravity in QGIS

[English](../en/gravity_workflow.md) · [Español](../es/gravity_workflow.md) · [Português](../pt/gravity_workflow.md)

Download the bundled [synthetic CSV](../../../sample_data/synthetic/gravity_workflow.csv) and [DEM](../../../sample_data/synthetic/gravity_dem.tif). These CC0 examples use 56 simulated readings, a local projected CRS and a known base. Screenshots use QGIS 3.44.12. For a survey with absolute, already corrected gravity, start its reduction at normal gravity. The final section gives a small public example.

Open **Raster → TerraWorkbench → Survey databases**, create a survey project, and choose **Database → Import → Text, CSV, XYZ or TSV**. After import, open **Tools → Connected survey job**. Check the review box and click **OK** for each screen, then **Run reviewed chain**. The screenshots use named steps. In a new job, select the corresponding result in the previous-step list, which can show IDs such as step1. The job registers immutable channel versions and adds its grids as QGIS layers.

## 1. Import the CSV

![Import the CSV](../images/gravity-en-import.png)

| Field | Value |
| --- | --- |
| Delimited format; decimal point | Comma, header 1, first data row 2 |
| Geometry | x, y, line; EPSG:32631 |
| Units | gravity_mgal and tide_mgal in mGal; heights in m; time in s |

![Result · Import the CSV](../images/gravity-en-import-result.png)

**On track if** The table has 56 rows, including 54 moving samples and two stationary repeats.

**Check if you see this** If only one column appears, check the comma. If the map is displaced, check X/Y and the CRS.

## 2. Correct the meter, drift, tide and Eötvös

![Correct the meter, drift, tide and Eötvös](../images/gravity-en-record.png)

| Field | Value |
| --- | --- |
| Meter and tide | gravity_mgal; tide_mgal |
| Time and base repeat mask | time (s); base_repeat |
| Drift mode and base gravity | Repeated stationary base; 978020 mGal |
| Eötvös sign and geometry | Add term; x, y, line |

![Result · Correct the meter, drift, tide and Eötvös](../images/gravity-en-record-result.png)

**On track if** Both base readings correct to 978020 mGal. Drift runs from 0.0 to 1.2 mGal, tide from 0.10 to 0.16 mGal, and Eötvös reaches 374.37 mGal.

**Check if you see this** If rows are blank, check base coverage and ordered time within each line. Use the instrument's sign convention. Supply a tide channel to subtract and leave motion off for stationary surveys.

## 3. Calculate normal gravity

![Calculate normal gravity](../images/gravity-en-normal.png)

| Field | Value |
| --- | --- |
| Survey X/Y | x and y; EPSG:32631 |
| Reference | GRS80 at zero ellipsoidal height |

![Result · Calculate normal gravity](../images/gravity-en-normal-result.png)

**On track if** There are 56 values near 978033.97 mGal.

**Check if you see this** If values are missing or differ substantially, check the survey CRS and axis assignment.

## 4. Calculate the free-air anomaly

![Calculate the free-air anomaly](../images/gravity-en-faa.png)

| Field | Value |
| --- | --- |
| Absolute gravity and normal field | Corrected meter and GRS80 results |
| Height and datum | observation_height; mean sea level |
| Gradient | 0.3086 mGal/m |

![Result · Calculate the free-air anomaly](../images/gravity-en-faa-result.png)

**On track if** The anomaly spans 21.04–26.45 mGal. The height term spans 37.34–55.24 mGal.

**Check if you see this** If the step rejects the absolute gravity input, check if the input is relative. Bind it to an absolute base first. Use sensor elevation referenced to the declared datum.

## 5. Check a trial density

![Check a trial density](../images/gravity-en-density.png)

| Field | Value |
| --- | --- |
| Inputs | Free-air result; ground_height |
| Gravity uncertainty | 1 mGal |

![Result · Check a trial density](../images/gravity-en-density-result.png)

**On track if** The job shows 2011.8 ± 304.1 kg/m³, and publishes 56 residuals. The example uses 2450 kg/m³ for the reductions because that is the synthetic plate density.

**Check if you see this** If the estimate is unstable, use a wider height range and review offsets and geology correlated with relief. The Parasnis fit includes an intercept and reports conditional uncertainty.

![Job summary](../images/gravity-en-chain-result.png)

## 6. Calculate simple Bouguer

![Calculate simple Bouguer](../images/gravity-en-simple.png)

| Field | Value |
| --- | --- |
| Inputs | Free-air result; ground_height in m |
| Rock and water densities | 2450 and 1040 kg/m³ |
| Vertical datum | Mean sea level |

![Result · Calculate simple Bouguer](../images/gravity-en-simple-result.png)

**On track if** The plate term spans 12.33–16.85 mGal and the anomaly 6.56–11.05 mGal.

**Check if you see this** If the plate term is tiny, check density is entered in kg/m³. Use ground elevation for the slab.

## 7. Calculate complete land Bouguer with a DEM

![Calculate complete land Bouguer with a DEM](../images/gravity-en-complete.png)

| Field | Value |
| --- | --- |
| Inputs | Free-air result; ground_height; observation_height; x and y |
| DEM and vertical datum | gravity_dem.tif, band 1; mean sea level |
| Rock/water density | 2450 / 1040 kg/m³ |
| Height tolerance and minimum clearance | 10 m / 0.1 m |

![Result · Calculate complete land Bouguer with a DEM](../images/gravity-en-complete-result.png)

**On track if** Terrain contributes 3.40–6.05 mGal, Bullard B 0.16–0.21 mGal, and complete Bouguer spans 10.29–15.77 mGal.

**Check if you see this** If coverage is missing, check a north-up DEM in the same metre CRS and vertical datum, without NoData. Use at most 10000 cells and review how much surrounding terrain the finite raster represents.

## 8. Level against reviewed controls

![Level against reviewed controls](../images/gravity-en-level.png)

| Field | Value |
| --- | --- |
| Observation | Complete Bouguer result |
| Geometry and controls | x, y, line; control_mask |
| Outlier sigma and neighbor weight | 4.5 and 0 |

![Result · Level against reviewed controls](../images/gravity-en-level-result.png)

**On track if** Nine crossovers reduce RMS from about 2.00 mGal to below 0.01 mGal. The 54 moving rows receive relative corrections.

**Check if you see this** If the job reports no crossovers, review the tie-line mask and actual intersections. Isolated base rows have blank leveled values.

## 9. Grid the leveled anomaly

![Grid the leveled anomaly](../images/gravity-en-grid.png)

| Field | Value |
| --- | --- |
| Observation and geometry | Leveled result; x, y |
| Method | IDW, 8 neighbors |
| Cell and search radius | 25 m / 60 m |

![Result · Grid the leveled anomaly](../images/gravity-en-grid-result.png)

**On track if** The grid uses 54 observations in mGal, with 25 m pixels and blank areas beyond support.

**Check if you see this** If almost everything is blank or overfilled, inspect the valid input rows, cell size and radius against line spacing.

## 10. Microlevel directional striping

![Microlevel directional striping](../images/gravity-en-micro.png)

| Field | Value |
| --- | --- |
| Observation and support | Leveled observations and IDW grid |
| Grid azimuth | 90° |
| Across / along wavelengths | 75 m / 250 m |

![Result · Microlevel directional striping](../images/gravity-en-micro-result.png)

**On track if** The removed component is below 0.06 mGal in absolute value at the survey rows.

**Check if you see this** If coherent anomalies appear in the removed component, check line azimuth and wavelengths. Review removed values before using this optional step on airborne or marine lines.

## 11. Extract a Gaussian regional field

![Extract a Gaussian regional field](../images/gravity-en-filter.png)

| Field | Value |
| --- | --- |
| Support grid | Microleveled grid |
| Product / cutoff wavelength | Regional — Gaussian low-pass / 200 m |

![Result · Extract a Gaussian regional field](../images/gravity-en-filter-result.png)

**On track if** The regional values sampled at the survey rows span about 11.44–13.72 mGal.

**Check if you see this** If the grid loses almost all spatial variation, check the wavelength against the extent and resolution.

## 12. Extract the gravity residual

![Extract the gravity residual](../images/gravity-en-residual.png)

| Field | Value |
| --- | --- |
| Support grid | Microleveled grid |
| Product and height | Residual — Field minus upward continuation / 50 m |

![Result · Extract the gravity residual](../images/gravity-en-residual-result.png)

**On track if** The sampled residual spans approximately −0.79 to 1.65 mGal.

**Check if you see this** If you expect reconstruction from two outputs, use the continuation grid at the same height. This residual subtracts the upward continuation.

## 13. Continue upward

![Continue upward](../images/gravity-en-continuation.png)

| Field | Value |
| --- | --- |
| Support grid | Microleveled grid |
| Product and height | UC — Upward continuation / 50 m |

![Result · Continue upward](../images/gravity-en-continuation-result.png)

**On track if** The sampled continued field spans about 12.04–13.22 mGal.

**Check if you see this** If the result hardly changes, compare height against the 25 m cell size and the anomaly wavelength.

## 14. Calculate the first vertical derivative

![Calculate the first vertical derivative](../images/gravity-en-derivative.png)

| Field | Value |
| --- | --- |
| Support grid | Microleveled grid |
| Product | 1VD — First vertical derivative |

![Result · Calculate the first vertical derivative](../images/gravity-en-derivative-result.png)

**On track if** The sampled derivative spans about −0.111 to 0.069 mGal/m, with the same grid geometry.

**Check if you see this** If the edges dominate, review support, gaps and short-wavelength noise before interpreting the derivative.

## Continue in the Filter Stack

Select the published anomaly grid as the raster input to **Filter Stack**. Choose a gravity filter, review its wavelength or height in metres and inspect the result before saving. To make regional, residual, continuation and derivative products from the same grid in one recipe, explicitly select the same support grid for each product.

## Public example with absolute gravity

Use [Southern Africa ground-based gravity v1](../../datasets/southern_africa_gravity.md). The source supplies longitude, latitude, sea-level height and absolute gravity. Assign the source coordinate interpretation explicitly and reproject to a suitable metre CRS before gridding. For the documented 620-row subset the recipe uses EPSG:32735, then normal gravity, free air, simple Bouguer and a 5000 m IDW grid. The published CSV has no meter-clock, tide or base series. Apply only the reductions supported by the input metadata.
