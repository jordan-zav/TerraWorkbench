# Search III at Kemess · visual walkthrough

[Español](../es/search_iii_kemess.md) · [Português](../pt/search_iii_kemess.md) · [Workflow index](README.md)

The lineage for this walkthrough is exported in QGIS with **Export diagram…**. The figure shows the processing steps. [Geoscience BC](../../datasets/en/search_phase_iii.md)

![Search III lineage from flight QC and diurnal correction to RTP, Tilt angle, TGA and 1VD](../images/en-lineage-kemess.svg)

## Download the data and start

1. [Download the original Geoscience BC magnetic ASCII ZIP (2.1 GB)](https://www.geosciencebc.com/i/pdf/SearchIII/GBCR2018-02-ASCII-Magnetics.zip). The [project download page](https://www.geosciencebc.com/projects/2017-sea02/) lists it under **Deliverables → Final Deliverables → Survey Data → Magnetic Database**.
2. Extract the three XYZ files and follow the [preparation commands](../../datasets/en/search_phase_iii.md) to create **Kemess_SearchIII_30km_5Hz.csv**.
3. In QGIS, create a TerraWorkbench survey project, choose **Database → Import → Text, CSV, XYZ or TSV**, and open that CSV in step 1.

This walkthrough takes the Kemess magnetic observations through to a grid, RTP and Tilt angle. The screenshots use QGIS 3.44.12 with an isolated profile. [Survey data, report and download](../../datasets/en/search_phase_iii.md#download-and-prepare-kemess) · [CSV preparation](../../../scripts/prepare_kemess.py)

In a connected job, the operator checks the review box and clicks **OK** to add the configured step. The job runs from its main window. The QC, IGRF and leveling results are published before the next job starts. The support grid and directional microleveling run together in step 6.

The screenshots show the interface used for the example. Follow the control names and layer names in this text.

The CSV also keeps the raw channels of both sensors. To start from them, follow [Magnetics from raw channels](../../manuals/en/06_profiles_qc.md#magnetics-from-raw-channels).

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


![Calculated and published averages in the same table](../images/kemess-visual-en-03-diurnal-result.png)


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


**ave_diu_igrf** ranges from **−971.84 to 5,767.29 nT**. The IGRF-14 field averages **17.81 nT** below the published **igrf** channel, which uses IGRF 2015. If the tool reports “Invalid survey calendar date”, select **date_iso**. The CSV **date** channel uses YYYYMMDD. If **altlas_heli** appears in either combo, the operator sets value and height separately.

## 5. Level accepted controls

The operator activates **Tie lines** in the QGIS Layers panel and selects all 17 features on that layer. Under **Tools > Controls, lag and heading**, the operator ticks the review box and clicks **Accept selected control lines**. This action uses the line channel and map selection. The lag and heading inputs can stay as displayed. The operator then adds **Level with accepted controls** in **Connected survey job** and runs the job.

![The 17 selected tie lines](../images/kemess-visual-en-05-select-controls.png)

![Confirmation of the surveyed control lines](../images/kemess-visual-en-05-accept-controls.png)


| Field in Level with accepted controls | Value |
| --- | --- |
| X, Y, line | **x_nad83_9n**, **y_nad83_9n**, **line** |
| Value and controls | **ave_diu_igrf** and the newly saved mask |
| Method and elevation | **Variable along the line** and **gpsz** |

![Variable leveling with accepted controls](../images/kemess-visual-en-05-level.png)

![Tie-line misties after leveling](../images/kemess-visual-en-05-misties.png)

The **Variable along the line** option retains a robust constant per traverse and control, weighted by crossover uncertainty, and records the correction at each point. This is the same fit used by the notebook and the interface. In the southwest diagnostic with the supplied IGRF, **9 of 16** held-out controls improved. The median gain of **0.091 nT** was within the **0.214 nT** variation between folds, so the variable correction was discarded.

In the quiet southwest, continuous bands parallel to the 55° flight lines alternate with flight direction. The signed difference was **−23 nT** in raw port data, **−10 nT** after compensation and **−6 nT** after lag correction. Controls 19144 and 19150 register the difference. A heading constant and crossover weighting left the bands. Residual compensation is a plausible cause and remains unproven.

## 6. Build the support grid and apply microleveling

Add **Grid the full survey** with the leveled residual and reviewed mask. Use natural cubic on traverses only, with four working subdivisions, 50 m cells, 55° azimuth, 500 m blanking, and maximum gaps of 500 m between lines and 100 m between samples.

![Natural cubic support](../images/kemess-visual-en-06-support.png)

In **Directional microleveling**, select that support grid and the same channel. Apply the **950 × 3,100 m** proposal with **500 m** FWHM smoothing and a **6 nT** cap. It reduces the elongated 55° bands left by the line constants. Their cause remains to be established and addressed.

The value **−1** proposes the automatic cap, **3.92 nT** for these data. That limit is reached by 69% of the samples and weak bands remain in the Tilt angle. The 6 nT cap was chosen for this survey after reviewing the maps. On another survey, start from the automatic value, review the removed component and raise the cap in steps. Beading from sparse line coverage calls for checking the interpolator and sampling, as in [Altiplano](altiplano_low_latitude.md).

![Microleveling with a 6 nT cap and along-line smoothing](../images/kemess-visual-en-06-micro.png)

The gridded correction is **4.03 nT RMS** and peaks at **9.99 nT**. Relative to local amplitude in a 1.5 km window, the median is **0.43%** and the 95th percentile **1.72%**. It removes **5.30 nT** over the **511 nT** high (1.04%). The 400–600 m directional ratio drops from **0.498 to 0.362** across the block and from **7.96 to 0.25** in the notebook window.

![Gridded correction, with a southwest detail](../images/kemess-removed-en.png)

For strong features within 15° of the flight direction, the median change in the across-feature gradient is **−0.9%**. The cost falls on thin, weak bodies parallel to the flights. The test adds synthetic bodies with a Gaussian profile to the leveled channel and compares the signal kept.

| Synthetic body | Automatic cap | 6 nT cap |
| --- | --- | --- |
| 2.5 km long, 300 m half-width, any strike | 99–100% | 96–100% |
| 8 km long, 150 m half-width, 20° or more from the flights | 95–100% | 93–100% |
| 8 km long, 150 m half-width, 10° from the flights | 90–91% | 85–89% |
| 8 km long, 150 m half-width, parallel to the flights, 5 nT | 91% | 74% |

Check a weak flight-aligned feature against the channel before microleveling, then decide whether to interpret or discard it.

![Southwest before and after, illuminated at 145°](../images/kemess-suroeste-145-en.png)

## 7. Grid the full survey

In **Tools > Grid selected channel**, select the microleveled residual **ave_diu_igrf_lev_mlev**. Use bidirectional natural cubic gridding on traverses with the limits above. The cell is 50 m in EPSG:26909 and the working mesh is 12.5 m. Exclude the 17 control lines from step 5. Match the notebook centers by setting the outer extent to E 622875–651825 m, N 6307875–6337975 m.

![Natural cubic gridding form](../images/kemess-visual-en-07-grid.png)

The cubic gradient mode mixes in 25% of the estimate using **transgrad** in nT/m.

![Measured transverse gradient option](../images/kemess-visual-en-07-grid-gradient.png)

![50 m residual grid](../images/kemess-visual-en-07-grid-result.png)

## 8. Apply RTP, Tilt angle and derivatives

In **TerraWorkbench Workflow**, add RTP on the new grid and follow it with **Tilt angle**. For RTP, use a manual field with 75.15° inclination and 19.11° true declination, mean removal, 25% reflected padding and 100% taper. For Tilt angle, use central differences, positive downward and a **500 m** Butterworth cutoff, twice the line spacing.

![RTP and Tilt angle stack](../images/kemess-visual-en-08-stack.png)

The residual grid and the RTP keep all their wavelengths. The filter smooths the derived products, which amplify short wavelengths that the flights do not resolve between lines. It keeps 71% of the amplitude at 500 m, 91% at 750 m and 97% at 1 km. A longer cutoff gives a cleaner map and erases detail that the flights do resolve. For narrow targets along a line, also inspect the Tilt angle with the cutoff at **0**.

Recalculate the first vertical derivative and **Total gradient amplitude (TGA)** from RTP, in nT/m. To apply the same cutoff to them, add **Butterworth low-pass** first with 500 m and order **2**. Interpret the Tilt angle where the gradient exceeds noise. The Tilt angle is dense throughout the block, with flight clearance around 94 m and lines spaced 250 m apart. This texture is also present in the published grid.

![RTP in nT](../images/kemess-visual-en-08-rtp-result.png)

![Tilt angle in degrees](../images/kemess-visual-en-08-tilt-result.png)

## 9. Invert and register model (MVI)

This optional exercise compares the observed residual with the prediction of a flat-reference magnetic vector inversion. The operator creates a **4 × 4 km** EPSG:26909 polygon centred at **E 636772.638, N 6322926.723**, then uses **Database > Clip database by polygon** to create a new database. In the calculator, the operator creates **rmi_flights** from **ave_diu_igrf_lev** with **where(c('mask') == 0, c('ave_diu_igrf_lev_mlev'), null)** and replaces **mask** with the accepted control mask from step 5. In **Connected survey job**, the operator adds **Invert and register model**.

![MVI form with the clipped flight residual](../images/kemess-visual-en-10-mvi.png)

| Field | Value |
| --- | --- |
| Model, value, elevation | **MVI**, **rmi_flights**, **gpsz** positive upward |
| X, Y | **x_nad83_9n**, **y_nad83_9n** |
| Cell, depth, padding | **500 × 500 × 400 m**, **1,600 m**, **2** cells |
| Uncertainty, iterations, active-cell limit | **10 nT**, **2**, **8,000** |
| Field, inclination, grid declination | **56,562 nT**, **75.15°**, **17.15°** |
| Constant regional | Leave median removal unchecked |

The notebook variant uses the DEM and 96 observations with absolute GPS elevation. The **204.27 nT** RMS exceeds the target fit.

## 10. Open the Tilt angle processing history

Select **Kemess RMI > RTP > Tilt angle** in the TerraWorkbench Workflow and click **View processing history**. The same action is available from **TerraWorkbench** in the raster layer menu.

![Tilt angle processing history with the filter parameters selected](../images/kemess-visual-en-11-history.png)

The history includes the CSV, database, microleveling, gridding, RTP and Tilt angle.

## 11. Compare with the published dataset grids

Open each GRD under **Import > Survey grid file**. Compare the cubic grid without gradient with **MAG_RMI** and the measured-gradient variant with **MAGge_RMI**, using aligned centers and a common mask. The published grids use different leveling decisions. The difference alone does not measure error. Biases (local minus published) are **+12.36 nT** and **+12.38 nT**. Standard deviations are **11.21 nT** and **14.81 nT**, respectively.

[View the Tilt angle recalculated on both grids with the same filter](../images/kemess-tilt-publicada-en.png) · [Geoscience BC](../../datasets/en/search_phase_iii.md#source-citation-and-use)

Data source: Geoscience BC. CGG Canada Services Ltd. (2018). *Search Project Phase III: MIDAS High Resolution Magnetic and Radiometric Survey, project 701503*. Geoscience BC Report 2018-02, 72 pp.

[Troubleshooting · The residual shifts after IGRF removal](troubleshooting.md#the-residual-shifts-after-igrf-removal)
