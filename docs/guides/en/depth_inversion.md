# Source depth and inversion

[English](../en/depth_inversion.md) · [Español](../es/depth_inversion.md) · [Português](../pt/depth_inversion.md)

In QGIS with Python 3.11 or newer, open TerraWorkbench’s dependency manager, install the missing core packages and then choose **Install optional 3D inversion**. Restart QGIS and check that SimPEG, discretize and choclo are ready before running the connected job.

Start with supported observations or a grid in a projected metric CRS. Euler, SPI and Werner are alternative estimators; inversion is a separate modelling route.

For a check with the bundled synthetic_magnetic_anomaly.tif, set the observation elevation to 0 m. Keep the depth limits at 0 and 5,000 m and the other defaults. Each estimator produces a separate point layer with depth in metres.

1. Open Euler source depth under TerraWorkbench > Source depth interpretation in the Processing Toolbox. Select Input raster and set Observation elevation (m), depth limits, window and structural index; check the projected metre CRS.

   ![1. Source depth and inversion](../../manuals/assets/en/release120-euler.png)

2. To compare a local 2D source model, open SPI profile source depth. Check Profile direction and SPI source model, then compare stable solution clusters with Euler.

   ![2. Source depth and inversion](../images/en-depth-spi.png)

3. For ordered profiles, open Werner source depth. Check Window size (samples), Window stride (samples) and Profile direction. Review Maximum relative residual and Maximum condition number. Run each method and review its rejection counts in Log.

   ![3. Source depth and inversion](../images/en-depth-werner.png)

4. For a regularized 3D model, open Tools > Connected survey job…. Select Invert and register model in the operation list and click Add step…. Check Model, cell sizes, observation uncertainty and maximum active cells before running the reviewed chain.

   ![4. Source depth and inversion](../images/en-step-inversion.png)

5. Load the reviewed result in Inversion viewer and click View in 3D. In Representation, choose Voxel centers. Click View in 3D again to open the scene. Adjust Threshold percentile in the scene controls. Check units, colour limits and the section position.

   ![5. Source depth and inversion](../images/viewer.png)

[← Workflow index](README.md) · [Manual](../../manuals/en/README.md)
