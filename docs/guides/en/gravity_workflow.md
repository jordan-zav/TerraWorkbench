# Connected gravity in QGIS

The Bouguer and residual isostatic anomaly presets use **blue_white_red** and mGal. Bouguer uses the 2nd and 98th percentiles as its automatic limits. The residual isostatic anomaly preset expands its percentile limits symmetrically about zero. These defaults apply without an overriding GeoRamp recipe or explicit limits. **isobouguer** is an alias of **isostasy**. The gravity preset titles are **Bouguer anomaly** and **Residual isostatic anomaly**. The **free_air** preset shares the Bouguer ramp and limits and uses the title **Free-air anomaly**.

## Download the data and start

For the **public absolute gravity exercise**, [download southern-africa-gravity.csv.xz](https://github.com/fatiando-data/southern-africa-gravity/releases/download/v1/southern-africa-gravity.csv.xz), decompress it, and open the CSV in **Survey databases → Import → Text, CSV, XYZ or TSV**. Check the [coordinates and fields](../../datasets/en/southern_africa_gravity.md) before starting the normal gravity step. For raw CG-5 occupations, use the [separate Carson Sink walkthrough](carson_sink_gravity.md).

> **Land gravity validated with field data** · Carson Sink CG-5 was replayed from meter readings through a 19-day multibase network and complete Bouguer anomaly. Station CBA RMSE was 0.44 mGal against the published reduction. Bushveld tested regional reduction from absolute gravity. The coastal and marine reduction was tested from published free-air anomaly to complete Bouguer and a minimum-curvature grid at Monterey Bay, using 254 land and water samples from the IGPP v33 and SRTM15+ products. A separate controlled boat example covers motion correction. [IGPP v33](https://www.generic-mapping-tools.org/remote-datasets/earth-faa.html).
>
> **Raw airborne reduction in development** · The Harlan (1968) Eötvös term is available and was checked against the delivered QUEST motion correction (0.205 mGal RMSE). Full reduction from raw AIRGrav accelerations remains in development.

For real CG-5 occupations, follow [Carson Sink from field readings to 3D inversion](carson_sink_gravity.md).

[English](../en/gravity_workflow.md) · [Español](../es/gravity_workflow.md) · [Português](../pt/gravity_workflow.md)

Download the bundled [synthetic CSV](../../../sample_data/synthetic/gravity_workflow.csv) and [DEM](../../../sample_data/synthetic/gravity_dem.tif). These CC0 examples use 56 simulated readings, a local projected CRS and a known base. Screenshots use QGIS 3.44.12. For a survey with absolute, already corrected gravity, start its reduction at normal gravity. The final section gives a small public example.

Open **Raster → TerraWorkbench → Survey databases**, create a survey project, and choose **Database → Import → Text, CSV, XYZ or TSV**. After import, open **Tools → Connected survey job**. Check the review box and click **OK** for each screen, then **Run reviewed chain**. The screenshots use named steps. In a new job, select the corresponding result in the previous-step list, which can show IDs such as step1. The job registers immutable channel versions and adds its grids as QGIS layers.

The screenshots show the interface used for the example. Follow the control names and layer names in this text.

## 1. Import the CSV

![Import the CSV](../images/gravity-en-import.png)

| Field | Value |
| --- | --- |
| Delimited format; decimal point | Comma, header 1, first data row 2 |
| Geometry | x, y, line; EPSG:32631 |
| Units | gravity_mgal and tide_mgal in mGal; heights in m; time in s |

![Result · Import the CSV](../images/gravity-en-import-result.png)

The table has 56 rows, including 54 moving samples and two stationary repeats.

If only one column appears, check the comma. If the map is displaced, check X/Y and the CRS.

## 2. Gravity meter, drift, tide and Eötvös

![Correct the meter, drift, tide and Eötvös](../images/gravity-en-record.png)

| Field | Value |
| --- | --- |
| Meter and tide | gravity_mgal; tide_mgal |
| Time and base repeat mask | time (s); base_repeat |
| Drift mode and base gravity | Repeated stationary base; 978020 mGal |
| Eötvös sign and geometry | Add term; x, y, line |

![Result · Correct the meter, drift, tide and Eötvös](../images/gravity-en-record-result.png)

Both base readings correct to 978020 mGal. Drift runs from 0.0 to 1.2 mGal, tide from 0.10 to 0.16 mGal, and Eötvös reaches 374.37 mGal.

If rows are blank, check base coverage and ordered time within each line. Use the instrument's sign convention. Supply a tide channel to subtract and leave motion off for stationary surveys.

### Synthesize the solid-Earth tide

Import the [10-reading example without a tide channel](../../../sample_data/synthetic/gravity_tide.csv) in EPSG:32631. Choose **Solid Earth · Longman 1959** in the same meter step. Set the time channel to **time** (seconds), the time at 0 s to **2026-01-01T12:00:00Z**, and the height to **observation_height** (metres above mean sea level). The clock origin requires Z or a numeric UTC offset. Keep the gravimetric factor at 1.16. Choose **Repeated stationary base**, select **base_repeat**, enter 978020 mGal and turn off Eötvös.

![Longman settings](../images/gravity-en-tide-form.png)

The tide channel holds the contribution to downward gravity in mGal. The step subtracts it from each reading before estimating drift. Both base repeats return 978020 mGal and the eight other rows range from 978020.05 to 978020.40 mGal. In Processing, **Moving gravity correction** provides the same tide source and fields. For this example use 0.12 mGal/h and turn off Eötvös. Longman models the solid-Earth lunisolar tide.

An hourly comparison at 0°, 30°, 50° and 70° N over 30 days in January 2024 gave a maximum absolute difference of 4.59 µGal and site RMS differences of 1.03–1.38 µGal against ETERNA PREDICT 3.4 with HW95. Both predictions used the same factor of 1.16 for the solid-Earth lunisolar tide. Longman is suitable as a default for typical exploration precision of 10–50 µGal. For a correction budget of only a few µGal, use a supplied tide channel from a site-appropriate model and account for ocean loading where relevant. [Wenzel (1996), ETERNA](https://publikationen.bibliothek.kit.edu/188396).

### Adjust two circuits with fixed bases

Import the [17-reading network](../../../sample_data/synthetic/gravity_multibase.csv) in EPSG:32631. Import **station_id** and **circuit_id** as text. In the meter step, turn tide off for these data and choose **Multibase network · linear by circuit**. Bind **time**, **station_id**, **circuit_id** and **reading_std_mgal**. Enter **{"A": 978020, "B": 978022}** for the fixed bases. Weights are 1/σ². A constant reading error of 0.01 mGal applies when no error channel is selected. The default flag threshold is 3 leverage-adjusted residual standard errors.

![Multibase settings](../images/gravity-en-network-form.png)

The sparse adjustment scales past the historical dense solver limit. Inspect the number of circuits and fixed bases, degrees of freedom and inverse-variance-weighted residual RMS in mGal. A reading with leverage near 1 has no independent residual check. The workspace publishes leverage, valid station reading counts, standardised residuals and flags. A possible outlier has |r/σ| above the chosen threshold; untestable residuals have an empty flag.

The adjusted values at R1 and R2 are 978021.25 and 978019.75 mGal. Drifts are +0.36 and −0.18 mGal/h. The table puts reading 11 first with a +0.16 mGal residual. Flags preserve observations in the fit for review. The workspace retains all residuals, flags, and formal station errors. Select the adjusted gravity channel for free-air reduction.

![Multibase residual preview](../images/gravity-en-network-result.png)

With field data, check the enriched network summary and table side by side. This Carson run displays 19 circuits, four fixed bases, degrees of freedom, and readings without redundancy.

![Carson network QC overview, leverage, and station reading counts](../images/gravity-en-qc.png)

### Airborne Eötvös

For moving sensors, choose the Eötvös sign and model in the meter step. **Spherical** preserves the saved-recipe default and uses projected velocities. **Airborne ellipsoidal · Harlan (1968)** uses a WGS84 or GRS80 ellipsoid, flight height in metres and either geodesic chords or projected velocities corrected for convergence and scale in a conformal CRS. If the flight height is relative to mean sea level, bind geoid undulation for h = H + N. Leaving undulation blank approximates ellipsoidal height by H. The job records this choice. For a stationary multibase network, heights for tide synthesis are independent of the Eötvös inputs.

## 3. Normal gravity (GRS80)

![Calculate normal gravity](../images/gravity-en-normal.png)

| Field | Value |
| --- | --- |
| Survey X/Y | x and y; EPSG:32631 |
| Reference | GRS80 at zero ellipsoidal height |

![Result · Calculate normal gravity](../images/gravity-en-normal-result.png)

There are 56 values near 978033.97 mGal.

If values are missing or differ substantially, check the survey CRS and axis assignment.

## 4. Free-air gravity anomaly

Classical free-air reduction uses orthometric observation height H in metres, such as MSLZ or a surveyed NAVD88 elevation. A gravity disturbance uses normal gravity at the geometric height h above the ellipsoid, as in Bushveld. Confirm the datum of any GPS height; h = H + N, where N is the geoid undulation. Substituting GPSZ for MSLZ in QUEST shifts the linear free-air term by about 3.7 mGal. The connected form flags likely channel–datum mismatches and leaves the selection under your control.

![Calculate the free-air anomaly](../images/gravity-en-faa.png)

The Carson example below shows the warning generated by selecting its GPS elevation with an orthometric datum.

![Vertical datum warning for an ellipsoidal GPS channel](../images/gravity-en-datum.png)

| Field | Value |
| --- | --- |
| Absolute gravity and normal field | Corrected meter and GRS80 results |
| Height and datum | observation_height; mean sea level |
| Gradient | 0.3086 mGal/m |

![Result · Calculate the free-air anomaly](../images/gravity-en-faa-result.png)

The anomaly spans 21.04–26.45 mGal. The height term spans 37.34–55.24 mGal.

If the step rejects the absolute gravity input, check if the input is relative. Bind it to an absolute base first. Use sensor elevation referenced to the declared datum.

## 5. Estimate Bouguer density

![Check a trial density](../images/gravity-en-density.png)

| Field | Value |
| --- | --- |
| Inputs | Free-air result; ground_height |
| Gravity uncertainty | 1 mGal |

![Result · Check a trial density](../images/gravity-en-density-result.png)

The job shows 2011.8 ± 304.1 kg/m³, and publishes 56 residuals. The example uses 2450 kg/m³ for the reductions because that is the synthetic plate density.

If the estimate is unstable, use a wider height range and review offsets and geology correlated with relief. The Parasnis fit includes an intercept and reports conditional uncertainty.

![Job summary](../images/gravity-en-chain-result.png)

## 6. Simple Bouguer anomaly

![Calculate simple Bouguer](../images/gravity-en-simple.png)

| Field | Value |
| --- | --- |
| Inputs | Free-air result; ground_height in m |
| Rock and water densities | 2450 and 1040 kg/m³ |
| Vertical datum | Mean sea level |

![Result · Calculate simple Bouguer](../images/gravity-en-simple-result.png)

The plate term spans 12.33–16.85 mGal and the anomaly 6.56–11.05 mGal.

If the plate term is tiny, check density is entered in kg/m³. Use ground elevation for the slab.

## 7. Complete Bouguer from DEM

![Calculate complete land Bouguer with a DEM](../images/gravity-en-complete.png)

| Field | Value |
| --- | --- |
| Inputs | Free-air result; ground_height; observation_height; x and y |
| DEM and vertical datum | gravity_dem.tif, band 1; mean sea level |
| Rock/water density | 2450 / 1040 kg/m³ |
| Height tolerance and minimum clearance | 10 m / 0.1 m |

![Result · Calculate complete land Bouguer with a DEM](../images/gravity-en-complete-result.png)

With **Datum plane · legacy**, terrain contributes 3.40–6.05 mGal, Bullard B 0.16–0.21 mGal, and complete Bouguer spans 10.29–15.77 mGal.

If coverage is missing, check a north-up DEM in the same metre CRS and vertical datum, without NoData. Review how much surrounding terrain the finite raster represents.

For a new land job, select **Station plane** to compute the attraction of the finite flat reference minus that of the DEM over the same footprint. A DEM flat at station height gives zero terrain correction. Complete Bouguer is free air minus the infinite slab, plus this terrain term, minus Bullard B. The **Datum plane · legacy** mode preserves the previous finite-mass reduction and applies to marine and coastal jobs. The connected step accepts up to 250,000 cells and 250 million station–cell interactions.

## Marine and coastal Bouguer

Import the [coastal basin CSV](../../../sample_data/synthetic/gravity_coastal.csv) in EPSG:32631 with x, y and line as geometry roles. Open the [combined land and seabed DEM](../../../sample_data/synthetic/gravity_coastal_dem.tif) in QGIS. The two files are CC0. The example has eight boat readings and two repeat readings on land.

| Step | Settings |
| --- | --- |
| Meter | gravity_mgal, time in seconds, x/y and line. Add Eötvös. Use the default drift and tide settings with these channels. |
| Normal gravity, then free air | Derive GRS80 from the station CRS. Use the corrected meter channel and observation_height above mean sea level with 0.3086 mGal/m. |
| Simple Bouguer and complete Bouguer | Select **Marine and coastal (water + land)** and use the same free-air output in both steps. Bind water_depth and ground_height. Set rock density to 2670 kg/m³ and water density to 1030 kg/m³. |
| Complete Bouguer | Also bind observation_height and x/y. Select gravity_coastal_dem.tif, band 1. Use the default 10 m DEM/station tolerance and 0.1 m clearance. |

![Connected complete coastal Bouguer form](../images/gravity-en-coastal-complete.png)

Depth is positive down in metres, with zero on land. Use ground_height in metres above MSL on land and leave it blank offshore. A survey entirely over water can omit that field. Use sensor elevation above MSL for free air and the prism calculation, including on the boat. Enter negative elevations for the bed in the raster. Use a complete north-up DEM in the station CRS in metres, up to 250,000 cells. Fill coverage over the sea with bed elevations and check the extent beyond the stations. Set water density for the local salinity where appropriate.

Eötvös is about +73.30 mGal eastbound and −72.52 mGal westbound at 5 m/s, with zero for the repeated land point. The complete anomaly recovers 7.25 mGal at every station. The negative slab effect offshore increases the simple anomaly when subtracted. The terrain term can have either sign. The example uses a local Bullard B correction and the supplied finite DEM.

Choose **Marine and coastal Bouguer anomaly** in Processing to reduce a point layer with an existing free-air field. For the example select **free_air_anomaly**. Complete mode also takes **observation_height** and the combined DEM. Temporary results use the layer name followed by SBA or CBA. To repeat all instrument and reduction steps from the workspace, save the reviewed recipe and run **Connected survey workspace job** in Processing.

![Marine and coastal Bouguer in Processing](../images/gravity-en-coastal-processing.png)

## 8. Level accepted controls

![Level against reviewed controls](../images/gravity-en-level.png)

| Field | Value |
| --- | --- |
| Observation | Complete Bouguer result |
| Geometry and controls | x, y, line; control_mask |
| Outlier sigma and neighbor weight | 4.5 and 0 |

![Result · Level against reviewed controls](../images/gravity-en-level-result.png)

Nine crossovers reduce RMS from about 2.00 mGal to below 0.01 mGal. The 54 moving rows receive relative corrections.

If the job reports no crossovers, review the tie-line mask and actual intersections. Isolated base rows have blank leveled values.

## 9. Grid the full survey

![Grid the leveled anomaly](../images/gravity-en-grid.png)

| Field | Value |
| --- | --- |
| Observation and geometry | Leveled result; x, y |
| Method | IDW, 8 neighbors |
| Cell and search radius | 25 m / 60 m |

![Result · Grid the leveled anomaly](../images/gravity-en-grid-result.png)

This Carson configuration connects complete Bouguer to minimum curvature at 500 m with a 3000 m distance mask.

![Connected minimum curvature settings using the Carson Sink CBA channel](../images/gravity-en-connected-mc.png)

The grid uses 54 observations in mGal, with 25 m pixels and blank areas beyond support.

If almost everything is blank or overfilled, inspect the valid input rows, cell size and radius against line spacing.

Select **Minimum curvature** to use the multilevel solver. Set cell size, tension (0 to 1), maximum iterations and blanking distance. A zero distance disables distance blanking. The convex-hull option limits the grid to the sampled footprint. The GeoTIFF embeds the selected settings. Recipes without a method still use IDW.

## 10. Directional microleveling

The connected job starts at 3.75 times the measured traverse spacing across the lines and 12.5 times along them, rounded to the nearest 50 m with a 50 m minimum. Without a measured spacing, it starts at 750 m across and 2,500 m along. Review these starting values against the survey geometry and the removed component.

The table gives the explicit wavelengths used for this 56-reading example.

![Microlevel directional striping](../images/gravity-en-micro.png)

| Field | Value |
| --- | --- |
| Observation channel and Support grid | Leveled observations and IDW grid |
| Grid azimuth | 90° |
| Across / along wavelengths | 75 m / 250 m |

![Result · Microlevel directional striping](../images/gravity-en-micro-result.png)

The removed component is below 0.06 mGal in absolute value at the survey rows.

If coherent anomalies appear in the removed component, check line azimuth and wavelengths. Review removed values before using this optional step on airborne or marine lines.

## 11. Regional — Gaussian low-pass

Use **Grid filter (magnetics or gravity)** for each connected filter below and select the named operator under **Grid product**.

![Extract a Gaussian regional field](../images/gravity-en-filter.png)

| Field | Value |
| --- | --- |
| Support grid | Microleveled grid |
| Product / cutoff wavelength | Regional — Gaussian low-pass / 200 m |

![Result · Extract a Gaussian regional field](../images/gravity-en-filter-result.png)

The regional values sampled at the survey rows span about 11.44–13.72 mGal.

If the grid loses almost all spatial variation, check the wavelength against the extent and resolution.

## 12. Residual — Field minus upward continuation

![Extract the gravity residual](../images/gravity-en-residual.png)

| Field | Value |
| --- | --- |
| Support grid | Microleveled grid |
| Product and height | Residual — Field minus upward continuation / 50 m |

![Result · Extract the gravity residual](../images/gravity-en-residual-result.png)

The sampled residual spans approximately −0.79 to 1.65 mGal.

If you expect reconstruction from two outputs, use the continuation grid at the same height. This residual subtracts the upward continuation.

## 13. UC — Upward continuation

![Continue upward](../images/gravity-en-continuation.png)

| Field | Value |
| --- | --- |
| Support grid | Microleveled grid |
| Product and height | UC — Upward continuation / 50 m |

![Result · Continue upward](../images/gravity-en-continuation-result.png)

The sampled continued field spans about 12.04–13.22 mGal.

If the result hardly changes, compare height against the 25 m cell size and the anomaly wavelength.

## 14. 1VD — First vertical derivative

![Calculate the first vertical derivative](../images/gravity-en-derivative.png)

| Field | Value |
| --- | --- |
| Support grid | Microleveled grid |
| Product | 1VD — First vertical derivative |

![Result · Calculate the first vertical derivative](../images/gravity-en-derivative-result.png)

The sampled derivative spans about −0.111 to 0.069 mGal/m, with the same grid geometry.

If the edges dominate, review support, gaps and short-wavelength noise before interpreting the derivative.

## Continue in the TerraWorkbench Workflow

Select the published anomaly as the input raster in **TerraWorkbench Workflow**. The stack applies successive filters to the preceding result. To obtain four independent products, run each filter from the same input raster in a separate stack execution. In a connected job, set each filter's support to the same microleveled grid step.

The TerraWorkbench Workflow names products **base > filter > filter**, using short operator names in execution order. For example, a grid named RMI produces **RMI > RTP > TDR**. Renaming an intermediate grid makes that name the base for the next filters. Open **TerraWorkbench → View processing history** from the raster layer menu to check inputs, parameters and warnings.

## Public example with absolute gravity

Use [Southern Africa ground-based gravity v1](../../datasets/en/southern_africa_gravity.md). The source supplies longitude, latitude, sea-level height and absolute gravity. Assign the source coordinate interpretation explicitly and reproject to a suitable metre CRS before gridding. For the documented 620-row subset the recipe uses EPSG:32735, then normal gravity, free air, simple Bouguer and a 5000 m IDW grid. The published CSV has no meter-clock, tide or base series. Apply only the reductions supported by the input metadata.
