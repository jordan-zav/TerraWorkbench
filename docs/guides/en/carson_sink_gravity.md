# Carson Sink CG-5 · ground gravity and 3D density inversion

![Carson Sink lineage from CG-5 occupations to the complete Bouguer grid, 1VD, and Airy residual](../images/en-lineage-carson.svg)

[Español](../es/carson_sink_gravity.md) · [Português](../pt/carson_sink_gravity.md) · [Guide index](README.md)

## Download the data and start

1. [Download the Carson Sink 2013 gravity archive (750 MB)](https://gdr.openei.org/files/361/CarsonSink_Gravity_Study_2013.zip). Extract the 19 daily CG-5 databases from **New_2013_Survey/Data/Daily_gravity_readings**.
2. Follow the [preparation commands and USGS 3DEP downloads](../../datasets/en/usgs_carson_sink.md) to produce **CarsonSink_CG5_occupations.csv** and **CarsonSink_3DEP_NAVD88.tif**. Get the separate 1200 m DEM for the Airy step. GDB extraction requires Seequent GX.
3. In QGIS, create a survey workspace and open **CarsonSink_CG5_occupations.csv** with **Import text** in step 1.

Reduce real CG-5 occupations to complete Bouguer anomaly in TerraWorkbench 1.3.0, check the result against published station values, and use a local Airy residual for a 3D density-contrast example. The screenshots use QGIS 3.44.12. The inversion uses SimPEG 0.25.2.

Prepare the CSVs and the 400 m DEM using the [dataset card](../../datasets/en/usgs_carson_sink.md). Keep the separate 1200 m DEM for the Airy step. In the **Survey Workspace**, create a workspace and copy the prepared 400 m GeoTIFF into its root so the job can use a relative filename.

## 1. Import the occupations and inspect the station map

Open **Import text** and choose **CarsonSink_CG5_occupations.csv**. Confirm the comma delimiter, header on row 1 and data from row 2. On **Channels**, keep station and circuit IDs as text, assign X and Y, and review the proposed units. Set the CRS and enable **Create survey map**. For the displayed coverage, leave the Line role unassigned. The circuit identifier is available as a channel for the drift model.

| Field | Value |
| --- | --- |
| X / Y | **x** / **y**, m |
| Survey CRS | NAD83 / UTM zone 11N, **EPSG:26911** |
| IDs | **station_id**, **circuit_id**, text |
| Clock | **time_s**, s since **2013-05-01T00:00:00Z** |
| Calibrated reading / error | **meter_at_mark_mgal** / **weight_error_mgal**, mGal |
| Height | **ground_m** (NAVD88), **ellipsoid_m** (GPS), m |

![Import review with roles and unit cells for the Carson CSV](../images/carson-visual-en-01-import.png)
![Carson Sink station map with convex hull and projected area](../images/carson-visual-en-01-stations.png)

From the workspace, open the **Profile Viewer**. Compare the reading and **ground_m** on **Dual axis** to keep mGal and m legible. Switch A/B to two channels in mGal, such as **reading_mgal** and **meter_at_mark_mgal**, before using **Centered** to inspect deviations around each mean. Use sample order as the X axis. The survey consists of discrete stations, and sample order is acquisition order.

![Profile Viewer with calibrated reading and orthometric height on two axes](../images/carson-visual-en-01-profiles.png)

The centred profile shows deviations from each mGal channel’s mean.

![Centred A/B profile for sensor reading and reading transferred to the station mark](../images/carson-visual-en-01-profiles-centered.png)

**You are on track if…** The workspace has **883 occupations**, and the map has **667 station IDs** and a **3,532.19 km²** convex hull in EPSG:26911. The hull includes the eligible control positions and describes the map footprint.

**If you see this, check…** If the map links successive points into tracks, clear the Line role for this station map. If coordinate, clock or meter units are blank, supply **m**, **s** and **mGal** explicitly. Unit suggestions follow channel names.

## 2. Model solid-Earth tide and adjust a sparse multibase network

Open **Connected survey job** and add the gravity meter, drift and tide step. Name its output step **record** if you are giving the recipe explicit IDs. Select the fixed-base network with one linear drift term per circuit. The input is already calibrated and transferred to the station mark. The Longman term is subtracted in downward-positive convention.

| Field | Value |
| --- | --- |
| Reading / standard error | **meter_at_mark_mgal** / **weight_error_mgal** |
| Coordinates / tide height | **x**, **y** / **ellipsoid_m**, as used in the reference run |
| Tide | **Solid Earth · Longman 1959**, factor **1.16** |
| Clock / epoch | **time_s** / **2013-05-01T00:00:00Z** |
| Drift | **Multibase network · linear by circuit** |
| IDs / flag threshold | **station_id**, **circuit_id** / **3** standard errors |
| Eötvös | **Off / stationary** |

Enter the fixed-base values in mGal in the JSON field.

    {"9": 979730.770, "9000": 979731.801, "9003": 979746.656, "9203": 979703.400}

![Longman epoch, circuit channels and fixed-base network in the connected form](../images/carson-visual-en-02-longman.png)
![Carson network summary and residual table with leverage and reading counts](../images/gravity-en-qc.png)

**You are on track if…** The QC reports **19 circuits**, **4 fixed bases**, **182 degrees of freedom**, and **0.00478 mGal** weighted RMS. Station **2490** is row **828** in the prepared CSV's data order and has one reading with leverage near **1**. The table previews up to 200 prioritized rows. Find row 828 in the workspace channels if the preview omits it.

**If you see this, check…** Blank standardised residuals at high leverage indicate a reading without an independent residual check. This applies to 624 single-reading stations. The example reports zero possible outliers at the chosen threshold. Use the circuit IDs and check repeated ties and anchors before changing the threshold.

## 3. Calculate GRS80 normal gravity and verify the height reference

Add **Normal gravity (GRS80)** with **x** and **y**. The step derives geodetic latitude from EPSG:26911 and computes normal gravity on the ellipsoid. Add **Free-air anomaly**, link the two preceding outputs and enter the station mark height as orthometric. In the table, **@** identifies a connected output. In the form, choose the equivalent output from the selector.

| Field | Value |
| --- | --- |
| Observed / normal | **@record.value** / **@normal.value** |
| Height field | **ground_m**, equivalent to **MSLZ** |
| Vertical datum | **Orthometric · MSL / NAVD88** |
| Free-air gradient | **0.3086 mGal/m** |

    FAA = observed − normal_GRS80 + 0.3086 × H

![Datum warning triggered by selecting the GPS ellipsoidal height in the classical free-air form](../images/gravity-en-datum.png)

**You are on track if…** The vertical datum remains orthometric and the height is **ground_m**. The screenshot deliberately selects **ellipsoid_m** to show the warning.

**If you see this, check…** Switch back to **ground_m** when the datum guard appears. For Carson field occupations, inserting the GPS height into this classical formula shifts the result by **−7.63 to −7.13 mGal**. An ellipsoidal gravity disturbance uses normal gravity evaluated at geometric height and is a different observable. The [dataset card](../../datasets/en/usgs_carson_sink.md#reference-frames-and-channels) records the GPS source reference.

## 4. Complete Bouguer with TC_Omega and compare against the publication

Add **Complete Bouguer** and connect the free-air output. Use the station-relative terrain mode and select the 400 m NAVD88 DEM. It covers **240 × 270** cells, including the terrain around the stations.

| Field | Value |
| --- | --- |
| Input / coordinates | **@faa.value** / **x**, **y** |
| Sensor and ground at the mark | **ground_m** for both |
| Setting / density | Land / **2670 kg/m³**, equivalent to **2.67 g/cm³** |
| Terrain / DEM | **TC_Omega**, station plane / **CarsonSink_3DEP_NAVD88.tif** |
| DEM disagreement tolerance / prism clearance | **37 m** / **0.1 m** |

![Complete Bouguer form with station-relative terrain and the 400 m 3DEP extract](../images/carson-visual-en-04-terrain.png)

The job publishes the complete anomaly and its slab, terrain and curvature terms. For a station check, keep rows with finite **grid_x**, calculated CBA and **published_cba_mgal**, group by **station_id**, then average both anomaly columns within each group. Compute the root mean square of the station-mean differences. The preparer also writes the matched published station averages as **CarsonSink_CG5_published.csv**.

![Computed versus published station anomalies and a histogram of paired errors](../images/carson-comparison-stations.png)

**You are on track if…** **655** pairs give **0.44 mGal RMSE** (0.4361 mGal) and a computed-minus-published mean of **−0.157 mGal**. The comparison is against the GDR station reductions using the same nominal density.

**If you see this, check…** If stations fall outside the DEM or exceed the height tolerance, confirm CRS, NAVD88, coverage and cell size. The 400 m 3DEP terrain model and the published terrain corrections use different sampling and support, so retain the paired differences with the result.

## 5. Grid the anomalies, derive 1VD and remove the Airy regional field

Add **Grid** to the same connected job. Use **grid_x** and **grid_y** so the control and base coordinates stay out of the interpolation. Connect the complete Bouguer output from step 4.

| Field | Value |
| --- | --- |
| Method / output CRS | **Minimum curvature**, **EPSG:26911** |
| Cell size / blanking | **500 m** / **3000 m** |
| Convex hull / maximum iterations | On / **200** |
| Input anomaly | Complete Bouguer, **2.67 g/cm³** |

![Minimum curvature of the complete Bouguer anomaly with the stage and density in the layer title](../images/carson-visual-en-05-bouguer.png)
![View processing history with connected gravity stages](../images/carson-visual-en-05-history.png)

Open **View processing history** on the grid and inspect input dependencies and convergence. From Processing, apply **First vertical derivative (1VD)** to the CBA grid. For **Airy isostatic residual anomaly**, use CBA as input, align the 400 m DEM to the CBA grid with bilinear interpolation as the observation-height raster, and select the 1200 m 3DEP extract as the regional model. Both are orthometric. Use **25 000 m** reference Moho depth, **2670 kg/m³** crust and **3070 kg/m³** mantle. To inspect the Moho model separately, apply **Airy isostatic Moho depth** to the regional DEM with the same parameters.

![First vertical derivative from the connected complete Bouguer grid](../images/carson-visual-en-05-1vd.png)
![Spatial Airy residual over the Carson Sink grid](../images/carson-visual-en-05-airy.png)

**You are on track if…** The CBA layer title identifies the physical stage and density. The GeoTIFF band and portable history report **mGal** for CBA and Airy residual, **mGal/m** for 1VD and **m** for Moho depth.

**If you see this, check…** Confirm convergence and blanking before interpreting boundary features or the short-wavelength 1VD. For Airy, **observation height** is aligned to the gravity grid and **regional** is the broader terrain support. Review both extents and vertical references.

## 6. Center a local Airy residual and invert for 3D density

Load the station comparison CSV as points in EPSG:26911. Use the station-mean coordinates in numeric station ID order. Center a 13 km square on their coordinate-wise median (363,110.83 E and 4,388,396.65 N in the reference, in metres), sample the spatial Airy residual at the stations inside it, and keep finite samples. Apply the reproducible selection below to the finite rows, still sorted by numeric **station_id**.

    step = max(1, number_of_finite_rows // 30)
    inversion_rows = finite_rows[::step][:40]

The reference produces **38 stations**. Subtract the local median Airy residual of approximately **−89.920 mGal** from those samples. Use **ground_m** for absolute observation elevation and topography at the stations, and create a numeric **sigma_mgal** field set to **2.0**.

| Field | Value |
| --- | --- |
| Processing tool | **3D Gravity Density Inversion** |
| Data / elevation / topography / uncertainty | Centered local Airy residual / **ground_m** / **ground_m** / **sigma_mgal** |
| Horizontal / vertical cell | **2000 m** / **500 m** |
| Depth / padding / cell limit | **2000 m** / **1** / **1500** |
| Density-contrast bounds / iterations | **−0.6 to +0.6 g/cm³** / **4** requested |
| Numerical reference | **500** cells, **400** active, normalized RMS **0.322** |

Open **inversion_model.npz** in **Inversion Viewer**. Inspect the depth slices and the contrast ramp under **Color**, then **Data** for observed, predicted and residual values. The residual is observed minus predicted in mGal. On **Model**, choose **View in 3D → Voxel centers**. Enter **-0.6** as the threshold to include all active cells, set stride to **1**, then choose **View in 3D** again to open the native QGIS scene with voxel centres, mesh bounds and terrain.

![Inversion Viewer inspecting the signed density-contrast color scale](../images/carson-visual-en-06-density.png)
![Inversion Viewer Data tab with observed, predicted and residual gravity](../images/carson-visual-en-06-data.png)

The offscreen run opened the native view and checked its three layers. The preview below renders the same geometry independently of the native OpenGL frame.

![3D preview of voxel centres, mesh bounds and terrain from the same model](../images/carson-visual-en-06-scene.png)
![The same 38 station positions with observed, predicted and residual fields on a common mGal scale](../images/carson-comparison-inversion.png)

**You are on track if…** The model uses **g/cm³**, and Data and the fit CSV use **mGal**. The three native scene layers share EPSG:26911. The inversion fits the chosen locally centred signal given its grid, bounds and uncertainty.

**If you see this, check…** If all local values remain near −90 mGal, confirm that you subtracted the median after sampling and used the spatial Airy residual. A low normalized RMS measures fit to this subset. Interpreting density or depth requires testing sensitivity to regional removal, regularization, resolution and independent geological constraints.

[Connected gravity tutorial](gravity_workflow.md) · [Inversion Viewer manual](../../manuals/en/29_inversion_viewer.md)

[Troubleshooting · GNSS height does not match the terrain](troubleshooting.md#gnss-height-does-not-match-the-terrain)
