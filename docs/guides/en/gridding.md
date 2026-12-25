# Grid a survey channel

[English](../en/gridding.md) · [Español](../es/gridding.md) · [Português](../pt/gridding.md)

## First grid

Start with reviewed observations in a projected metric CRS. Steps 2–4 compare alternative methods; run the one appropriate to the survey.

1. Select one numeric channel and click Grid selected channel…. Check the selected database and channel units before opening the form.

   ![1. Grid a survey channel](../images/en-workspace.png)

2. Choose Inverse distance weighting (IDW) in Interpolation method. Check Projected output CRS, Cell size (0 = automatic), neighbours, power and a finite search radius.

   ![2. Grid a survey channel](../images/en-grid-idw.png)

3. For a minimum-curvature alternative, select Minimum curvature (multilevel solver). Set Tolerance (channel units) and Maximum iterations; check the log for convergence after Run.

   ![3. Grid a survey channel](../images/en-grid-curvature.png)

4. For roughly parallel flight lines, choose **Bidirectional flight-line gridding** under **Interpolation method**. The example uses **Samples [EPSG:3031]**, **Channel** MagRTC and **Flight-line ID field** line_2. Set **Cross-line interpolation** to **Natural cubic spline** and **Working subdivisions per output cell** to **4**. Leave **Remove and restore a planar trend** unchecked and set **blanking distance** to **−1** (twice the line spacing). Use **Exclude control lines** to omit control lines if the survey includes them.

   ![4. Grid a survey channel](../images/en-grid-bidirectional.png)

5. Choose a durable Output GeoTIFF and click Run for the selected method. Check the new layer in Layers and compare it with profiles, survey boundaries and unsupported areas.

   ![5. Grid a survey channel](../images/grid-result-en.png)

The image shows magnetic_nt from synthetic_survey_points.csv in EPSG:32718. It uses IDW with a 100 m cell and a search radius of 450 m.

## Choose an interpolator based on survey support

Open **Create grid from channel** for a versioned channel, or **Grid survey points** in Processing for a point layer. Set the projected output CRS explicitly. Compare along-line sampling with line spacing or station separation before selecting a cell size. A smaller cell makes the image finer without adding resolved detail.

| Method | Where it fits | Parameters and checks |
| --- | --- | --- |
| **IDW** | Dense, well-distributed points or stations with a defined local support. | Set a finite search radius in metres and a neighbour limit. Check for bullseyes near isolated samples and for NoData beyond the radius. |
| **Bidirectional PCHIP** | Roughly parallel, regularly spaced flight lines with much denser sampling along line. | Set the line field, exclude tie lines and set both along-line and cross-line gap limits. PCHIP preserves shape along each interpolation direction. Inspect stripes and outer edges. |
| **Minimum curvature** | Smooth potential-field surfaces such as complete Bouguer or magnetic anomalies. | Tune tension to limit overshoot, set tolerance in channel units and set the iteration cap. Check convergence in the log. Set a finite masking distance in metres to leave unsupported voids as NoData. |

![Minimum-curvature form in Create grid from channel](../images/gridding-130-en-curvature.png)

## Filter noise along flight lines before gridding

In **Connected survey job**, add a **Grid** step and bind the line and numeric time channels. Choose **Hann** for a tapered low-pass filter, **Moving average** for a simple local mean or **Savitzky–Golay** to retain gradual peak shape with a quadratic fit. Choose the window in samples at the rate of the channel being gridded. TerraWorkbench splits runs at line changes and at configured time or distance gaps. Compare the original and filtered profiles, particularly near turns, gaps and narrow anomalies. Along-line low-pass filtering mitigates aliasing when the grid interval exceeds the measurement interval. [IAEA-TECDOC-1363 §§ 7.3–7.5](https://www-pub.iaea.org/mtcd/publications/pdf/te_1363_web.pdf#page=90)

## Build a K–eTh–eU ternary map

1. Enable **Radioelement ternary RGB** and bind **Potassium** to K (%), **Thorium** to eTh (ppm) and **Uranium** to eU (ppm) in the same **Grid** step. Use calibrated concentrations. The job interpolates all three channels on a common grid from jointly valid observations.
2. Choose IDW, bidirectional PCHIP or minimum curvature and review the gap or mask settings. RGB maps K to red, eTh to green and eU to blue. The alpha band makes unsupported cells transparent.
3. Use **P2–P98** for a robust stretch, **equalization** to redistribute contrast in one product or **fixed physical bounds** to compare multiple campaigns on the same scales. RGB values encode display intensities. Keep the numerical concentrations for quantitative analysis.
4. Open **View processing history** on the GeoTIFF. Check the source channel versions, units, CRS, interpolation, smoothing and stretch. The scalar raster carries its band unit, and the RGBA history records the input concentration units and processing lineage.

![Connected grid step with three concentration channels and a Hann filter](../images/gridding-130-en-ternary.png)

![Ternary K–eTh–eU result for the Hydraulic field survey](../images/hydraulic-visual-en-ternary-result.png)

Follow the full [radiometry workflow](radiometry_workflow.md) or [repeat the recipes from the terminal](headless_python_cli.md).

[← Workflow index](README.md) · [Manual](../../manuals/en/README.md)

[Troubleshooting · The grid has many gaps or looks too smooth](troubleshooting.md#the-grid-has-many-gaps-or-looks-too-smooth)
