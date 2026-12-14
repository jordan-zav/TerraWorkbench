# Search III at Kemess · visual walkthrough

[Español](../es/search_iii_kemess.md) · [Português](../pt/search_iii_kemess.md) · [Workflow index](README.md)

## Download the data and start

1. [Download the original Geoscience BC magnetic ASCII ZIP (2.1 GB)](https://www.geosciencebc.com/i/pdf/SearchIII/GBCR2018-02-ASCII-Magnetics.zip). The [project download page](https://www.geosciencebc.com/projects/2017-sea02/) lists it under **Deliverables → Final Deliverables → Survey Data → Magnetic Database**.
2. Extract the three XYZ files and follow the [preparation commands](../../datasets/en/search_phase_iii.md) to create **Kemess_SearchIII_30km_5Hz.csv**.
3. In QGIS, create a TerraWorkbench survey project, choose **Database → Import → Text, CSV, XYZ or TSV**, and open that CSV in step 1.

This walkthrough takes the Kemess magnetic observations through to a grid, RTP and Tilt. The screenshots use QGIS 3.44.12 with an isolated profile. The comparisons use CGG products from Geoscience BC Search Phase III. [Survey data, report and download](../../datasets/en/search_phase_iii.md#download-and-prepare-kemess) · [CSV preparation](../../../scripts/prepare_kemess.py)

In a connected job, the operator checks the review box and clicks **OK** to add the configured step. The job runs from its main window. The QC, IGRF and leveling results are published before the next job starts. The support grid and directional microleveling run together in step 6.

The screenshots show the interface used for the example. Follow the control names and layer names in this text.

## 1. Import the CSV once

The survey project keeps the observations, channels and processing history. Under **Survey databases > Database > New project**, the operator creates a project, then uses **Database > Import > Text, CSV, XYZ or TSV** to open **Kemess_SearchIII_30km_5Hz.csv**.

![Kemess import with EPSG:26909](../images/kemess-visual-en-01-import.png)


| Field | Value |
| --- | --- |
| Format, separator, decimal | Delimited, comma, dot |
| Header / first data line | 1 / 2 |
| X, Y, line | **x_nad83_9n**, **y_nad83_9n**, **line** |
| Line type | **Integer** |
| Date, time | **date_iso**, **fiducial** in s |
| CRS and map | **EPSG:26909**, **Create survey map after import** |

![Survey map with flight and tie lines](../images/kemess-visual-en-01-survey.png)


**You are on track if…** The database shows **562,355 rows** and the map contains **162 flight lines** and **17 tie lines**. The turquoise outline marks the outer survey boundary.

**If you see this, check…** If the map places the data outside Kemess, check the projected CRS. A duplicate name means the existing Kemess database can be reopened, or a second import needs a name unused by active and archived databases.

## 2. Flight QC

In **Tools > Connected survey job**, the operator adds **Flight QC**. The output flags speed, terrain clearance and acquisition interruptions for review.

![Flight QC using fiducial seconds and radar clearance](../images/kemess-visual-en-02-qc.png)


| Field | Value |
| --- | --- |
| X, Y, line | **x_nad83_9n**, **y_nad83_9n**, **line** |
| Time, value, clearance | **fiducial**, **mag_ave_diu**, **altrad_heli** |
| Minimum speed, maximum clearance, maximum interval | **10 m/s**, **250 m**, **1 s** |
| Maximum turn | **35°** |
| Other thresholds | **0**, off |

![Published flight QC channels](../images/kemess-visual-en-02-qc-result.png)


QC channels appear and the database still has 562,355 rows. The QC result has a median of **26.5 m/s** and **37** radar observations above **250 m**. Check that the clock uses seconds if speed spikes dominate. A high radar reading can be checked against **altlas_heli** and **gpsz − dem**.

## 3. Calculate the diurnal correction

The operator corrects each sensor before averaging them. In **Channel > Calculate**, the three formulas run in this order.

| Output | Expression | Unit |
| --- | --- | --- |
| **port_diu** | **c('magport_lag') - c('diurnal_cor')** | nT |
| **star_diu** | **c('magstar_lag') - c('diurnal_cor')** | nT |
| **ave_diu** | **(c('port_diu') + c('star_diu')) / 2** | nT |

![Channel calculator for the port sensor](../images/kemess-visual-en-03-port_diu.png)

![Channel calculator for the starboard sensor](../images/kemess-visual-en-03-star_diu.png)

![Channel calculator for the sensor average](../images/kemess-visual-en-03-ave_diu.png)


![Calculated and CGG averages in the same table](../images/kemess-visual-en-03-diurnal-result.png)


**ave_diu** ranges from **55,605.33 to 62,336.74 nT** and matches **mag_ave_diu** within about **0.001 nT**. If **star_diu** or **ave_diu** is missing, review the three formulas and publish both channels before removing IGRF.

## 4. Remove IGRF by date

The operator adds **Remove IGRF by date** to a connected job. GPS height **gpsz** approximates ellipsoidal height in metres.

![IGRF configured with ave_diu, gpsz and date_iso](../images/kemess-visual-en-04-igrf.png)


| Field | Value |
| --- | --- |
| Value | **ave_diu** |
| X, Y | **x_nad83_9n**, **y_nad83_9n** |
| Height, date | **gpsz**, **date_iso** |
| Constant date | Blank |

![Published residual beside the date and observed field](../images/kemess-visual-en-04-igrf-result.png)


**ave_diu_igrf** ranges from **−971.84 to 5,767.29 nT**. The IGRF-14 field averages **17.81 nT** below the CGG **igrf** channel, which uses IGRF 2015. If the tool reports “Invalid survey calendar date”, select **date_iso**. The CSV **date** channel uses YYYYMMDD. If **altlas_heli** appears in either combo, the operator sets value and height separately.

## 5. Level accepted controls

The operator activates **Tie lines** in the QGIS Layers panel and selects all 17 features on that layer. Under **Tools > Controls, lag and heading**, the operator ticks the review box and clicks **Accept selected control lines**. This action uses the line channel and map selection. The lag and heading inputs can stay as displayed. The operator then adds **Level with accepted controls** in **Connected survey job** and runs the job.

![The 17 selected tie lines](../images/kemess-visual-en-05-select-controls.png)

![Confirmation of the surveyed control lines](../images/kemess-visual-en-05-accept-controls.png)


| Field in Level with accepted controls | Value |
| --- | --- |
| X, Y, line | **x_nad83_9n**, **y_nad83_9n**, **line** |
| Value and controls | **ave_diu_igrf** and the newly saved mask |
| Robust rejection sigma | **4.5** |
| Weight on offset differences between adjacent flight lines | **4** |

![Leveling with adjacent-line weight 4](../images/kemess-visual-en-05-level.png)

![Tie-line misties after leveling](../images/kemess-visual-en-05-misties.png)


**You are on track if…** **Tie-line misties** opens with **1,061 of 1,082** accepted crossovers and an RMS change from **17.62 to 12.88 nT**. This window marks the end of leveling. The historical zero-weight run gives **12.49 nT**, the **17.6 → 12.5 nT** checkpoint from the earlier guide. The **Accepted crossovers** summary counts accepted rows. Use the **Accepted** column to inspect rejected crossings.

**If you see this, check…** If the mask cannot be saved or the run differs, check that the selection comes from **Tie lines** and the value channel holds the IGRF residual.

![Before and after leveling against CGG RMI. The bottom row shows the SW window.](../images/kemess-comparison-level.png)


## 6. Build the support grid and microlevel

The operator adds **Grid the full survey** and **Directional microleveling** to the same connected job. The support grid estimates the component aligned with the flight direction.

![Traverse-only bidirectional PCHIP support](../images/kemess-visual-en-06-support.png)

![Initial wavelengths suggested from the measured spacing](../images/kemess-visual-en-06-micro-defaults.png)

On the full Kemess crop the form starts at **900 × 3,050 m**. Enter **55° / 750 / 2,500 m** to reproduce the comparison recipe.

![Directional microleveling with the support grid selected](../images/kemess-visual-en-06-micro.png)


| Field | Value |
| --- | --- |
| Observation in both steps | **ave_diu_igrf_lev**, the leveled field |
| Support | **Traverse-only bidirectional PCHIP**, **line**, reviewed mask |
| Cell size, blanking, line gap, sample gap | **50, 500, 500, 100 m** |
| Support grid | The preceding PCHIP step |
| Grid azimuth, across, along | **55°**, **750 m**, **2,500 m** |

![Leveled and microleveled observations and removed component on flight line 10403](../images/kemess-visual-en-06-micro-result.png)


The removed component shows narrow bands parallel to the flights. Its RMS is **13.25 nT** across the crop, with the middle 96 % between **−29.40 and +29.02 nT**. The SW RMS is **4.08 nT**. If **Support grid** is blank, add the support grid in the same job or select a published grid from the same database and CRS. The leveling correction channel stores line offsets. Both steps use the leveled field.

In a synthetic survey with 200 m line spacing and 25 m cells, the 750 × 2,500 m settings reduced stripe RMS by 90.0 % and retained 91.7 % to 98.4 % of the true peak of compact targets 300 to 1,200 m wide. The lineament at 4° to the flight direction retained 76.3 % of its peak. The former fixed 100 × 1,000 m values reduced stripes by only 0.2 % at that spacing. A 150 m target midway between flight lines reached the support grid with 34.2 % of its true peak, illustrating the effect of across-line sampling.

The connected job starts at 3.75 times the measured traverse spacing across the lines and 12.5 times along them, rounded to the nearest 50 m with a 50 m minimum. Without a measured spacing, it starts at 750 m across and 2,500 m along. Review these starting values against the survey geometry and the removed component.

![Before and after microleveling against CGG RMI](../images/kemess-comparison-micro.png)

![Removed component on a common scale. Crosses mark the contrast sites.](../images/kemess-comparison-removed.png)


## 7. Grid the full survey

The operator selects **ave_diu_igrf_lev_mlev** in the database and opens **Tools > Create grid from selected channel**. The measured transverse gradient contributes to cross-line interpolation.

![Final gridding form](../images/kemess-visual-en-07-grid.png)


| Field | Value |
| --- | --- |
| Method | **Bidirectional flight-line gridding** |
| Cross-line method, gradient source | **Measured transverse gradient, 25 % blend**, **transgrad** |
| CRS, cell size | **EPSG:26909**, **50 m** |
| Blanking / line gap / sample gap | **500 / 500 / 100 m** |
| Output file | **Kemess RMI.tif** |
| Exclude control-line IDs | **19130, 19144, 19150, 19153, 19160, 19163, 19170, 19173, 19180, 19183, 19190, 19200, 19210, 19220, 19231, 19242, 19252** |

![Final 50 m RMI](../images/kemess-visual-en-07-grid-result.png)


**You are on track if…** The raster shows **50 m** cells and field values in **nT**, with NoData gaps where flights provide no support.

**If you see this, check…** If the form proposes automatic values, check the cell size and blanking distance. An extract without **transgrad** can use PCHIP, with the resulting departure from this exercise recorded.

![PCHIP, the 25 % gradient blend and CGG MAGge_RMI](../images/kemess-comparison-grid.png)


## 8. Apply RTP and Tilt as separate filters

Select **Kemess RMI** in the **TerraWorkbench Workflow**. The catalogue lists each operator once. Add **RTP — Reduction to the pole (IGRF-14 / manual, stabilized)**, then **TDR — Tilt**. Open **Parameters** for each filter.

![Filter stack with RTP followed by Tilt](../images/kemess-visual-en-08-stack.png)

![Manual RTP in the filter stack](../images/kemess-visual-en-08-rtp.png)

![Tilt with central differences and the CGG sign](../images/kemess-visual-en-08-tilt.png)


| Field | Value |
| --- | --- |
| RTP · field mode, inclination, true-north declination | **Manual (0)**, **75.15°**, **19.11°** |
| RTP · detrend, reflected padding, taper, restore trend | **Mean (0)**, **25 %**, **100 %**, **0** |
| RTP · magnetization angles, gain, preserve mean | Blank angles, **100**, **1** |
| Tilt · X/Y derivatives, sign, Butterworth | **Central differences**, **positive downward (matches CGG)**, **0 m** |
| Spectral final extent | Blank for the full crop |
| Output | Choose a folder and **Save every intermediate raster** |

To deliver the SW alone, the operator enters **633620,642620,6307977,6316977** in **Spectral final extent** in EPSG:26909. The stack uses up to **10 km** of available data around the bounds before cropping the products. Both filters run together in the same stack when the operator clicks **Apply**.

The CGG report (GBCR2018-02, page 17) states an RTP with declination **18° E** and inclination **75°**, assuming induced magnetization only. The **19.11°** and **75.15°** used in this guide come from IGRF-14 at the survey date and location. To compare with the CGG RTP and Tilt under the same assumptions, the operator repeats the RTP in manual mode with **75°** and **18°**. The same report describes tie-line levelling, microlevelling and the gradient-enhanced grid without publishing their parameters, so the comparison with CGG measures closeness, not cell-by-cell identity.

![SW bounds in the spectral final extent](../images/kemess-visual-en-08-stack-sw.png)


![RTP in nT](../images/kemess-visual-en-08-rtp-result.png)

![Tilt in degrees with its own color scale](../images/kemess-visual-en-08-tilt-result.png)

Open the intermediate RTP GeoTIFF from the run folder, select the layer and turn on **Hillshade**. Zoom in to inspect the transitions with smooth shading.

![Zoom into the RTP with visual hillshade](../images/kemess-visual-en-08-rtp-zoom.png)


RTP spans **−889.39 to 6,562.54 nT** and Tilt spans **−89.97° to +89.80°**, with visible transitions. If Tilt looks binary, calculate the symbology limits from the Tilt raster or use a fixed **−90° to +90°** scale. An inverted pattern relative to CGG calls for **Positive downward**. The former combined Processing algorithm is deprecated and remains available to saved models.

![Input RMI, RTP and CGG RTP](../images/kemess-comparison-rtp.png)

![Historical Tilt, walkthrough Tilt and CGG Tilt on the same scale](../images/kemess-comparison-tilt.png)


The stack keeps the grid name and appends every operator in execution order. The outputs in this exercise are **Kemess RMI > RTP** and **Kemess RMI > RTP > TDR**. Renaming an intermediate grid makes its new name the base for later filters.

## 9. Compare with CGG

The operator opens each original GRD via **Import > Survey grid file**. [Import and preserve GRD](geosoft_grd.md)

| Product | CGG grid |
| --- | --- |
| Residual | **MAG_RMI** |
| Enhanced residual | **MAGge_RMI** |
| RTP and Tilt | **MAGge_RMI_RTP**, **MAGge_RMI_RTP_TILT** |
| CRS, cell size and coverage | **EPSG:26909**, **50 m**, aligned centres and a common mask |

![Import chooser with the CGG enhanced residual selected](../images/kemess-visual-en-09-cgg-import.png)

![CGG MAGge_RMI over the Kemess footprint](../images/kemess-visual-en-09-cgg-result.png)

![TerraWorkbench Tilt minus CGG Tilt for the three tested windows](../images/kemess-comparison-difference.png)


Compare the anomalies at the same extent and scale. If a strip follows the overlap boundary, check the CRS, cell centres and NoData. The **9 × 9 km** SW window starts at **E 633620, N 6307977**.

| Tilt, common mask | SW stripe RMS | SW RMS vs CGG | Full RMS vs CGG |
| --- | ---: | ---: | ---: |
| Historical IDW | 9.40° | 17.99° | 11.98° |
| **750 × 2,500 m** | **3.82°** | **16.07°** | **12.83°** |
| 850 × 2,000 m | 3.08° | 15.89° | 13.39° |
| 900 × 2,500 m | 3.12° | 15.90° | 13.33° |
| CGG | 2.85° | — | — |

The **750 × 2,500 m** settings retain the SW improvement and produce a smaller full-crop discrepancy than the two stronger variants. The RMS of the removed component smoothed at σ = 500 m is **0.50 nT**. The marked anomalies remain visible and their contrasts change. The SW high goes from **637 to 630 nT**, against **644 nT** in CGG. The low at **K** goes from **−176 to −190 nT**, against **−182 nT** in CGG. The largest increases over the historical Tilt are in parts of the north and east. Geological signal can contribute to the directional band.

## 10. Invert and register model (MVI)

This optional exercise compares the observed residual with the prediction of a flat-reference magnetic vector inversion. The operator creates a **4 × 4 km** EPSG:26909 polygon centred at **E 636772.638, N 6322926.723**, then uses **Database > Clip database by polygon** to create a new database. In the calculator, the operator creates **rmi_flights** from **ave_diu_igrf_lev_mlev** with **where(c('mask') == 0, c('ave_diu_igrf_lev_mlev'), null)** and replaces **mask** with the accepted control mask from step 5. In **Connected survey job**, the operator adds **Invert and register model**.

![MVI form with the clipped flight residual](../images/kemess-visual-en-10-mvi.png)

| Field | Value |
| --- | --- |
| Model, value, elevation | **MVI**, **rmi_flights**, **gpsz** positive upward |
| X, Y | **x_nad83_9n**, **y_nad83_9n** |
| Cell, depth, padding | **500 × 500 × 400 m**, **1,600 m**, **2** cells |
| Uncertainty, iterations, active-cell limit | **10 nT**, **2**, **8,000** |
| Field, inclination, grid declination | **56,562 nT**, **75.15°**, **17.15°** |
| Constant regional | Leave median removal unchecked |

![Observed and predicted values and residual in the clipped database](../images/kemess-visual-en-10-mvi-result.png)

The window contains **14,993 rows** and the run uses **13,947 finite flight observations**. The residual RMS is **211.47 nT** after two iterations, above the target misfit. Use microleveled flight points and absolute elevation. The connected form uses a flat reference surface. The Search III notebook's DEM example uses 96 observations and has a residual RMS of **199.8 nT**.

For TGA, the operator starts a separate stack from the matching RMI or RTP grid. **MAGge_RMI_ASIG** is TGA on the enhanced RMI, in nT/m.

## 11. Open the Tilt processing history

Select **Kemess RMI > RTP > TDR** in the TerraWorkbench Workflow and click **View processing history**. The same action is available from **TerraWorkbench** in the raster layer menu.

![Tilt processing history with the filter parameters selected](../images/kemess-visual-en-11-history.png)

**You are on track if…** The list includes the CSV, the survey database, gridding, RTP and Tilt. Select Tilt to see its parameters.

**If you see this, check…** If the list has fewer steps, check the selected raster name and whether it was generated in step 8.
