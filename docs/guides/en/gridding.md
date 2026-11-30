# Grid a survey channel

[English](../en/gridding.md) · [Español](../es/gridding.md) · [Português](../pt/gridding.md)

Start with reviewed observations in a projected metric CRS. Steps 2–4 compare alternative methods; run the one appropriate to the survey.

1. Select one numeric channel and click Grid selected channel…. Check the selected database and channel units before opening the form.

   ![1. Grid a survey channel](../images/en-workspace.png)

2. Choose Inverse distance weighting (IDW) in Interpolation method. Check Projected output CRS, Cell size (0 = automatic), neighbours, power and a finite search radius.

   ![2. Grid a survey channel](../images/en-grid-idw.png)

3. For a minimum-curvature alternative, select Minimum curvature (multilevel solver). Set Tolerance (channel units) and Maximum iterations; check the log for convergence after Run.

   ![3. Grid a survey channel](../images/en-grid-curvature.png)

4. For roughly parallel flight lines, choose Bidirectional flight-line gridding. Check Flight-line ID field and exclude control lines before setting line/sample gap limits.

   ![4. Grid a survey channel](../images/en-grid-bidirectional.png)

5. Choose a durable Output GeoTIFF and click Run for the selected method. Check the new layer in Layers and compare it with profiles, survey boundaries and unsupported areas.

   ![5. Grid a survey channel](../images/grid-result-en.png)

The image shows magnetic_nt from synthetic_survey_points.csv in EPSG:32718. It uses IDW with a 100 m cell and a search radius of 450 m.

[← Workflow index](README.md) · [Manual](../../manuals/en/README.md)
