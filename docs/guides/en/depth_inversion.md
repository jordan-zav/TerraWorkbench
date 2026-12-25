# Source depth and inversion

[English](../en/depth_inversion.md) · [Español](../es/depth_inversion.md) · [Português](../pt/depth_inversion.md)

The [Processing walkthrough](../../manuals/en/15_potential_field_inversion.md) uses 64 stations and covers raster-to-points preparation, mesh defaults, background progress, cancellation and result files. The [MVI and joint walkthrough](../../manuals/en/16_mvi_joint_inversion.md) uses the same input. The [viewer walkthrough](../../manuals/en/29_inversion_viewer.md) follows the saved density result through slices, diagnostics and the handoff to the integrated scene.

## Estimate source depths from a grid

In QGIS with Python 3.11 or newer, open TerraWorkbench’s dependency manager, install the missing core packages and then choose **Install optional 3D inversion**. Restart QGIS and check that SimPEG, discretize and choclo are ready before running the connected job.

Start with supported observations or a grid in a projected metric CRS. Euler, SPI and Werner are alternative estimators; inversion is a separate modelling route.

For a check with the bundled synthetic_magnetic_anomaly.tif, set the observation elevation to 0 m. Keep the depth limits at 0 and 5,000 m and the other defaults. Each estimator produces a separate point layer with depth in metres.

1. Open Euler source depth under TerraWorkbench > Source depth interpretation in the Processing Toolbox. Select Input raster and set Observation elevation (m), depth limits, window and structural index; check the projected metre CRS.

   ![1. Source depth and inversion](../../manuals/assets/en/release120-euler.png)

2. To compare a local 2D source model, open SPI profile source depth. Check Profile direction and SPI source model, then compare stable solution clusters with Euler.

   ![2. Source depth and inversion](../images/en-depth-spi.png)

3. For ordered profiles, open Werner source depth. Check Window size (samples), Window stride (samples) and Profile direction. Review Maximum relative residual and Maximum condition number. Run each method and review its rejection counts in Log.

   ![3. Source depth and inversion](../images/en-depth-werner.png)

## Prepare point observations

Start from the versioned point channels for X, Y, observation elevation, anomaly and uncertainty. Use a projected metric CRS and a consistent positive-up vertical datum for the receiver coordinates and topography. Preserve the original channel, the regional estimate and the residual as separately named inputs.

| Field | Value to verify |
| --- | --- |
| Observed quantity | Corrected TMI anomaly in nT, or a gravity anomaly in mGal with its component and sign stated. |
| Regional and residual | For local density contrast, subtract a justified regional, for example a median for a synthetic constant offset or a regional derived from an Airy model. Check profiles to see which wavelengths were removed. Subtract the regional once. |
| Uncertainty | Use a positive standard deviation per observation or a justified uniform value in nT or mGal. Use repeats, base closure or other QC evidence to estimate it. |
| Mesh and bounds | Set horizontal and vertical cell sizes, depth, padding and active-cell limit from data spacing and target scale. Constrain susceptibility, magnetization or density contrast to physically defensible ranges. |

## Select a SimPEG model

In **Connected survey job**, add **Invert and register model**. Review the bound channels, topography, reference model and regularization before running. Test sensitivity to mesh, uncertainties and bounds with a small run first.

For a joint model, use **Joint 3D gravity–magnetics inversion (cross-gradient)** in Processing with both point layers.

![4. Source depth and inversion](../images/en-step-inversion.png)

| Model | What it estimates |
| --- | --- |
| **Scalar susceptibility** | Susceptibility in SI for an induced magnetization model. Check field inclination, declination and strength. |
| **Magnetization vector (MVI)** | A Cartesian vector in the Processing form. The spherical formulation in the Core API estimates amplitude and angles. |
| **Gravity density contrast** | Signed density contrast in g/cm³ relative to the background reference. State the gravity component and sign explicitly. |
| **Joint gravity–magnetic** | Density contrast and scalar susceptibility from their respective observations. Cross-gradients encourage shared structural boundaries while each dataset retains its own units and uncertainty. |

## Review the result in 2D and 3D

1. In **Model**, check the active property, units, mesh and convergence diagnostics. Compare weighted RMS (WRMS) with the uncertainty-normalized target, and check chi-square relative to the target and number of observations. A value of WRMS near 1 is consistent with the stated noise scale. Inspect spatial residuals and compare plausible models before drawing depth conclusions.
2. In **Slice**, select a horizontal level or depth. In **Section**, cut a vertical plane or a trace across the anomaly. Read the section in SI or g/cm³ as applicable. In **Color**, set comparable limits across depths or variants, for example symmetric limits around zero for signed density contrast.
3. In **Data**, enable **Show observations and residuals (CSV)** and choose **Pick residual on map**. Select a point and compare observed, predicted and residual values in nT or mGal. A residual is observed minus predicted. Look for coherent anomalies, line stripes or edge effects and review these against acquisition support.

![Vertical section of a synthetic density inversion in the QGIS viewer](../images/inversion-130-en-section.png)

![Data comparison for the same density inversion](../images/inversion-130-en-data.png)

Open **View in 3D**, select a representation and confirm **View in 3D** to open the native QGIS 3D scene. Adjust the threshold and inspect the model alongside the station locations or section trace. Thresholding changes the visible cells. Check important features against the unthresholded sections.

![Native QGIS 3D scene showing the Carson Sink density model](../images/carson-visual-en-06-scene.png)

Work through [scalar and vector inversion at Lightning Creek](mvi_lightning_creek.md), [Kemess magnetic vector inversion](search_iii_kemess.md) and [Carson Sink gravity and density inversion](carson_sink_gravity.md) for field examples. For batch execution, see [Python and CLI](headless_python_cli.md).

[← Workflow index](README.md) · [Manual](../../manuals/en/README.md)

[Troubleshooting · The inversion underfits or overfits](troubleshooting.md#the-inversion-underfits-or-overfits)
