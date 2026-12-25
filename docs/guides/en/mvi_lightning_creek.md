# Magnetic vector inversion at Lightning Creek

[English](mvi_lightning_creek.md) · [Español](../es/mvi_lightning_creek.md) · [Português](../pt/mvi_lightning_creek.md)

This QGIS exercise fits the same total-field anomaly with scalar susceptibility and with magnetic vector inversion (MVI). It uses the public Lightning Creek grid from Queensland. Download the NetCDF from the dataset record and enable the optional 3D inversion dependencies in TerraWorkbench. [Dataset record and attribution](../../datasets/en/lightning_creek.md) · [Inversion in QGIS](depth_inversion.md).

## 1. Convert and review the grid

Run the [preparer](../../../scripts/prepare_lightning_creek.py) with the QGIS Python from a terminal. Pass the NetCDF and an output folder, for example, **python prepare_lightning_creek.py lightning-creek-magnetic-grid.nc lightning**. Open **lightning_creek.tif** as a raster layer. Set the project to EPSG:32754. In the layer properties, check the CRS and apply a diverging ramp.

| Check | Value |
| --- | --- |
| Variable and unit | total_field_anomaly, nT. The preparer applies the 0.1 scale and the offset of about −1,785.3 nT to the packed values. |
| Grid and CRS | 346 columns × 370 rows, 50 m. WGS 84 / UTM 54S (EPSG:32754). |
| Receivers and range | Orthometric elevation of 500 m. Anomaly between −1,785.3 and +3,798.1 nT. |
| Ramp in the capture | Blue at −2,000, white at 0, red at +2,000 nT. |

![QGIS map of the anomaly with the sampling window](../images/lightning-grid.png)

**You are on track if…** the window shows a positive lobe to the north and a negative lobe to the south. Their asymmetry invites a test of whether a free direction improves the fit. Source geometry can also produce asymmetry, so a dipolar anomaly alone does not demonstrate remanence.

**If you see this, check…** if the layer appears in another area or every value is positive, check the assigned CRS and confirm that the raster is unpacked. The 500 m value is the elevation of the observation plane to which the grid was taken. The original survey was flown 80 m above the terrain.

## 2. Prepare the observations

Load **lightning_creek_points.csv** as a delimited text layer with point geometry. Use **easting_m** as X and **northing_m** as Y. The preparer takes pixel centres every five rows and columns. It keeps the input anomaly without removing another regional or applying reduction to the pole.

| Check | Value |
| --- | --- |
| Geometry CRS | EPSG:32754 |
| Samples | 17 × 17 = 289, 250 m apart |
| Fields in nT | **tmi_nt** and **sigma_nt**. The uniform σ of 50 nT is a teaching assumption. |
| Elevation fields | **receiver_m** = 500 m and **ground_m** = 250 m. The flat terrain is a teaching simplification. |

![Selected pixel centres over the crop](../images/lightning-points.png)

**You are on track if…** the points cover both lobes and their fields are numeric. They are samples of an interpolated grid and may be correlated.

**If you see this, check…** if the table loads without points or in the wrong place, check the delimiter, X/Y and the EPSG:32754 assignment.

## 3. Fit scalar susceptibility

In the Processing Toolbox, open **TerraWorkbench → 3D potential-field inversion → 3D magnetic susceptibility inversion (SimPEG)**. Use the values in the table and a folder named **scalar**. Nonnegative susceptibility restricts induced magnetisation to the field direction.

| Control | Value |
| --- | --- |
| Observation point layer · Observed data field | Point CSV · **tmi_nt** |
| Standard deviation field · Receiver elevation field · Ground/topographic elevation field | **sigma_nt** · **receiver_m** · **ground_m** |
| Mesh type · Horizontal cell size · Vertical cell size | **TensorMesh (uniform)** · 250 m · 200 m |
| Model depth · Horizontal padding cells · Safety limit: active cells | 1,000 m · 2 · 4,000 |
| Maximum inversion iterations · Lower/upper model bound | 20 · 0 to 1 SI |
| Regularization norm p · Maximum IRLS iterations · Scalar reference-model value | 2 · 0 · 0 |
| Inducing field intensity · inclination · declination | 51,874.5 nT · −52.97° · +6.68° |
| Store sensitivity matrix on disk | Off |

![Scalar susceptibility form](../images/lightning-scalar-setup-en.png)

**You are on track if…** **inversion_model.npz** and **viewer_manifest.json** are saved together and there are 2,205 active cells. The field values were computed at the centre of the crop with IGRF-14 for 1 July 1990 as a representative date. Declination is entered relative to true north. Processing applies the grid-north correction, which gives +6.59° here. [IGRF model](https://www.ncei.noaa.gov/products/international-geomagnetic-reference-field).

**If you see this, check…** if observations are missing, check elevation, anomaly and a positive σ. If the engines are missing, review the optional installation before trying again.

## 4. Fit a vector

Open **3D magnetic vector inversion — MVI (SimPEG)** in the same group. Repeat the fields, mesh and inducing field. Use a folder named **mvi**. MVI lets the effective direction vary and admits a contribution that is not aligned with the field, such as remanence. The inversion estimates the total effective vector.

| Control | Value |
| --- | --- |
| Observations, σ, geometry and field | Same as step 3 |
| MVI regularization | **By vector component** |
| Lower model bound · Upper model bound | −1 · +1 SI per component |

![MVI form by vector component](../images/lightning-mvi-setup-en.png)

**You are on track if…** both summaries report 289 observations and 2,205 active cells.

**If you see this, check…** if the models have different meshes, check cell size, depth, padding, terrain and the point filter. Keep both output folders.

## 5. Review fit and residuals

In **Raster → TerraWorkbench → Inversion viewer**, press **Choose inversion result** and open each NPZ in turn. In **Review inversion → Diagnostics**, check the fit and the iterations. In **Data fit**, compare observed, predicted and residual (observed minus predicted). To identify a station, use **Data → Show observations and residuals (CSV) → Pick residual on map**.

| Run | RMS (nT) | Weighted RMS | Iterations | Time (s) | Peak RSS (MiB) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Scalar | 42.7 | 0.853 | 5 | 4.41 | 364 |
| MVI by component | 32.7 | 0.653 | 4 | 3.25 | 378 |

![Fit and residuals of the scalar model](../images/lightning-scalar-fit-en.png)

![Fit and residuals of the MVI model](../images/lightning-mvi-fit-en.png)

**You are on track if…** both runs reach the fit target (weighted RMS ≤ 1). MVI lowers the overall RMS but keeps clustered residuals near the centre of the anomaly. Times include Processing and result writing. Memory is the peak resident memory of the QGIS process sampled every 20 ms, with the engines already imported and one thread per numerical library. [Run record](../images/lightning-provenance.json).

**If you see this, check…** if one model seems to leave a smaller residual because of its colours, read the bars. The diverging limits differ, about ±152 nT for the scalar model and ±194 nT for MVI.

## 6. Compare sections and read the direction

Open each model in turn. In **Model → Model property**, select **Susceptibility (SI)** or **MVI amplitude (SI)**. In **Section**, enter the same **Y (m)** and press **XZ**. In **Color**, clear **Automatic color limits**, set the common range and press **Apply color limits**. For MVI, then switch to **MVI inclination** and **MVI declination** and restore automatic limits for the angles. Read the indicated cell by moving the cursor over the section.

| Check | Value |
| --- | --- |
| XZ section and common SI scale | Y = 7,588,493.82 m · 0 to 0.55 SI |
| Cell to read | X = 476,358.318 m · Z = 150 m |
| Values in that cell | 0.515 SI scalar · 0.242 SI MVI amplitude · I = −22.5° · D = +0.46° from grid north |

![XZ section of susceptibility](../images/lightning-scalar-section-en.png)

![XZ section of vector amplitude](../images/lightning-mvi-section-en.png)

![MVI inclination on the section and cell reading](../images/lightning-inclination-en.png)

![MVI declination on the section and cell reading](../images/lightning-declination-en.png)

**You are on track if…** the sections share position and SI scale. The scalar model has a stronger intense zone on the section. In the cell shown, the MVI direction departs from the entered field. Inclination is positive downwards and declination is measured clockwise from grid north.

**If you see this, check…** if declination seems to jump across north, consider the circular closure at 0° and 360°. Read directions where the amplitude is appreciable. MVI amplitude is an equivalent susceptibility, the modulus of the vector in SI. Rock susceptibility is measured on samples. [Viewer reference](../../manuals/en/29_inversion_viewer.md).

## 7. Change only the regularization and close the reading

Repeat step 4 in a folder named **amplitude**, with **MVI regularization → By amplitude**. In the **mvi** result, select **MVI amplitude (SI)** and choose **Elevation (m)** in **Slice**. Set the common scale in **Color** and press **Compare variants**. Open the **amplitude** NPZ. To compare direction, open each NPZ and read the cell from step 6 again.

| Check | Value |
| --- | --- |
| Elevation and common scale | 150 m · 0 to 0.26 SI |
| By amplitude, run measurements | RMS 35.3 nT · weighted RMS 0.705 · 4 iterations · 3.36 s · 375 MiB peak RSS |
| Same cell, by amplitude | 0.224 SI · I = −29.1° · D = +0.14° from grid north |
| Neighbouring cell to the north, Y = 7,588,743.82 m | By component, 0.223 SI and I = −77.7°. By amplitude, 0.256 SI and I = −81.1°. |

![Comparison of the two MVI regularizations at the same elevation](../images/lightning-regularization-en.png)

**You are on track if…** both regularizations reach the target but change the amplitude and direction of the same cell. Inclination also changes by about 50° between two neighbouring cells of similar amplitude. Direction is read as the trend of a zone and checked against other data, such as remanence measurements on samples. The data admit several regularized models. In this exercise, MVI lowers the RMS with the chosen values and admits a different effective direction. The fit does not separate induced and remanent contributions or uniquely determine the geometry, depth or direction of a geological unit.

**If you see this, check…** if the viewer rejects the comparison, check property, CRS and elevation. **Compare variants** requires the same property, which is why it is used here for two MVI results.
