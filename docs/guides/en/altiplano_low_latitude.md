# Low-latitude Andean airborne magnetics

[English](altiplano_low_latitude.md) · [Español](../es/altiplano_low_latitude.md) · [Português](../pt/altiplano_low_latitude.md)

From NOAA NCEI G01285 block 0530-004 to a QGIS map sheet. The corrected channel MAG_TOTCOR contains 132,682 observations from 12 and 15 July 1991.

The lineage for this walkthrough is exported in QGIS with **Export diagram…**. The figure shows the processing steps.

![Altiplano lineage from MAG_TOTCOR through gridding, RTE and derivatives](../images/en-lineage-altiplano.svg)

## 1. Prepare and import

Obtain the ZIP from the [survey dataset entry](../../datasets/en/noaa_bolivian_altiplano.md). Run **python scripts/prepare_altiplano.py --archive bolivian_altiplano.zip --output 0530-004.csv**. In **Survey databases → Import text / Parquet…**, assign LON to Longitude, LAT to Latitude, LINEID to Line and DATE to Date. Keep TIME as HHMMSS with the time zone unspecified, ALT_BAROM / ALT_RADAR in m and both magnetic fields in nT.

![QGIS import settings](../images/altiplano-en-import.png)

Set **geographic PSAD56 (EPSG:4248)** for LON and LAT. In **Project Properties → CRS**, set WGS 84 / UTM 19S (EPSG:32719) and select **PSAD56 to WGS 84 (2) + UTM zone 19S**, with fallback disabled. EPSG:1202 first transforms to WGS 84 (EPSG:4326). The gridding dialog inherits the project operation. The check point (−69.34°, −17.27°) gives E 463675.82 m, N 8090144.47 m. [QGIS configuration](https://docs.qgis.org/3.44/en/docs/user_manual/working_with_projections/working_with_projections.html)

NOAA leaves the datum unspecified. Subtracting radar clearance from barometric altitude and comparing with GLO-30 reduces centered robust spread from 44.4 m under direct WGS 84 to 30.2 m under PSAD56. The free fit gives E −200 m and N −420 m. The heading fits give N −480 and −300 m, consistent with possible radar lag. The test supports PSAD56 and leaves its operations indistinguishable. EPSG:1202 covers Bolivia and has a nominal accuracy of 19 m.

![Robust spread and horizontal fit from radar and GLO-30](../images/altiplano-en-datum.png)

Produced using Copernicus WorldDEM-30 © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved. [Copernicus DEM GLO-30](https://doi.org/10.5270/ESA-c5d3d65)

## 2. Check leveling, heading and lag

The FMT describes a residual with IGRF removed. MAG_TOTCOR − MAG_TOTOBS matches −F from IGRF-14 plus 24,828.25 nT, with an RMS of 0.48 nT. At 298 crossovers, RMS drops from 0.32 nT in the observed channel to 0.20 nT in the corrected channel. Keep the delivered channel without further corrections. [Check profile](../images/altiplano-channel.png)

| Production-line check | Result |
| --- | --- |
| Line-to-line step | Standard deviation of the line medians is 0.49 nT relative to interpolation between neighbors |
| Heading bias | Median +0.02 nT for both 30° and 210° |
| Along-line shift by heading | −12.5 ± 14.3 m toward 30° and +12.5 ± 19.7 m toward 210°, 31 alternating triplets per heading |

The median 24.5 m along-line step limits the diagnostic resolution.

## 3. Grid in QGIS and validate

Open **Create channel grid** for MAG_TOTCOR and select **Bidirectional flight-line interpolation** with **Natural cubic spline**. The 86 production lines have a 30° grid azimuth and two central spacings, 504 and 998 m.

| Parameter | Value |
| --- | --- |
| CRS and extent, E min, E max, N min, N max | EPSG:32719 · 431000, 495250, 8066250, 8114250 m |
| Cell size and working subdivisions | 125 m and 4, equivalent to 31.25 m during interpolation |
| Azimuth and trend during gridding | 30°, remove and restore trend disabled |
| Blanking and maximum gaps | 1100 m to data, 100 m along lines and 2300 m across lines |
| Exclude control lines | 7010,7020,7030,7040,7050,7060,7070,7080 |

![Natural cubic grid settings](../images/altiplano-en-grid.png)

NoData preserves unsupported gaps. A 125 m cell does not fix cross-line resolution. The table compares RMS in nT on common support, split at 700 m. PCHIP uses estimated azimuth and one subdivision.

| Interpolator | Controls 500 m | Controls 1000 m | Synthetic 500 m | Synthetic 1000 m |
| --- | ---: | ---: | ---: | ---: |
| Minimum curvature, zero tension | 1.33 | 5.68 | 0.30 | 6.53 |
| PCHIP | 1.22 | 6.02 | 0.55 | 8.20 |
| Natural cubic | 1.06 | 4.94 | 0.19 | 5.42 |

## 4. What the line spacing supports

| Zone | Median radar height | Median spacing/height | ≤ 1 | > 2 | Derivative energy below 2 × spacing |
| --- | ---: | ---: | ---: | ---: | ---: |
| 500 m · east | 1178 m | 0.43 | 99% | 0.04% | 9.8% |
| 1000 m · west | 1006 m | 1.00 | 50% | 3.6% | 29.9% |

The original TXT supplies 132,682 valid heights. ALT_RADAR is empty in MAG88T. Each line uses its larger neighboring gap. Median height in the magnetic corridor is 760 m and 87% of its western samples exceed 1. Along-line energy is relative to wavelengths below 8 km. Extending the result across lines assumes similar spectra.

[Reid (1980, Table 2)](https://doi.org/10.1190/1.1441102) suggests spacings up to twice the height above the sources for total field and one height for gradients. Radar clearance measures height above ground and serves as a proxy for shallow sources. Apply the more restrictive test.

![Spacing-to-height ratio along flight lines and outlined magnetic corridor](../images/altiplano-en-spacing.png)

Within the 500 m zone, a part of the corridor over high ground (approximately E 459–464 km, N 8078–8084 km) also exceeds 1 and coincides with the remaining beads. Read the derivatives, TGA and Tilt angle there with the same caution as in the west.

With alternate lines removed from the 500 m zone, cubic and PCHIP are effectively tied. On 85,706 common samples, field RMS errors for cubic, PCHIP and minimum curvature are 4.66, 4.67 and 4.70 nT (about 12% of signal). Along-line gradient errors are 46.9%, 45.9% and 47.5%.

Repeating the test in the 1000 m zone, first vertical derivative RMS error against the full grid falls from 50–51% at the survey level to 23–24% after 500 m of upward continuation and 12–13% after 1000 m. The continuations retain 43% and 25% of the original derivative RMS. The criteria were at most 20% error in both splits and at least half the original RMS retained. No tested height meets both. The western zone omits derivatives and shows field and RTE at survey level. The eastern zone also shows the first vertical derivative, Total gradient amplitude (TGA), and masked Tilt angle.

## 5. Where the beads come from

Where spacing is large relative to the width of an oblique feature, lines cross it at isolated points. Gridding those points produces beads. Minimum curvature amplifies them and cubic reduces them. The decimation tie limits the improvement attributable to the interpolator. The synthetic field reproduces the beads with no leveling errors. Microleveling and directional filters cannot recover between-line detail.

![Synthetic first vertical derivative above and real data shaded at 120° below, with disagreements in orange](../images/altiplano-en-origin.png)

At 30° the anomaly corridors are visible. At 120° the chains of maxima in the south-central area stand out (E 455–464 km, N 8079–8087 km). In orange, 3045 cells differ from minimum curvature by more than the cubic control RMS for their zone (1.06 or 4.94 nT). Exclude them from detailed interpretation.

![Minimum curvature and cubic illuminated at 30° and 120°](../images/altiplano-en-qc.png)

## 6. Compute and review the maps

Branch from MAG_TOTCOR in **TerraWorkbench Workflow**. For **RTE** and the **first vertical derivative**, use a planar trend (1), 75% reflected padding, 100% taper and trend restoration off. For RTE use a manual field, I −7.96°, geographic D −2.10° and induced magnetization. For the derivative select order 1 and the upward-positive sign. Changing padding from 50% to 75% gives an interior P95 change of 8.94 nT for RTE. RTP with gain 8 changes by 54.72 nT and is excluded from interpretation.

On MAG_TOTCOR, open **Total gradient amplitude, TGA** and **Tilt angle** as independent branches. For both, select **Nearest extension with transition**, planar trend (1), 75% padding per side and a 6000 m transition. Set edge exclusion to 4500 m to reproduce the map interiors. QGIS preserves NoData and records coverage. For Tilt angle, use central differences in X/Y, downward-positive vertical and Butterworth 0. In this block, FFT derivatives double the column texture in the west (2.9° versus 1.4°).

![Tilt angle with nearest extension, central differences and edge exclusion](../images/altiplano-en-tilt-rte-settings.png)

To reproduce the figure, retain only the 500 m flight-line zone in TGA, Tilt angle and the first vertical derivative. Rasterize the zone polygon on the MAG_TOTCOR lattice and apply the mask in the raster calculator. For the first vertical derivative, also use the TGA valid coverage to reproduce the edge exclusion. When reviewing another survey, record the zone and coverage used.

Mask Tilt angle where TGA ≤ 0.00157 nT/m (0.196 nT crossover RMS divided by 125 m). The noise scale has no probabilistic meaning. Fine texture persists where the gradient is weak.

![Field and RTE in both zones. First vertical derivative, TGA and Tilt angle in the 500 m zone](../images/altiplano-en-filters.png)

For the induced dipole at 1 km, the angle above the source is −74.4° on the residual and −90.0° on RTE. In the real data, sign and zero crossings require corroboration. [Dipole profile](../images/altiplano-en-dipole.png)

## 7. Export the map sheet

In **Export geophysical map sheet**, select residual-interior.tif, band 1, and the title **Altiplano 0530-004 · Residual field**. The file holds MAG_TOTCOR without its plane and without the 4500 m edge. Create it with **python scripts/capture_altiplano.py --prepare-grid MAG_TOTCOR.tif --rte-grid rte.tif --survey-csv 0530-004.csv --work work --output fft** in QGIS Python. The sheet uses UTM 19S, grid north and nT.

![QGIS export form](../images/altiplano-en-export.png)

![Final residual-field sheet with grid north and scale](../images/altiplano-en-sheet.png)

[Metrics](../images/altiplano-metrics.json) · [Provenance](../images/altiplano-provenance.json)
