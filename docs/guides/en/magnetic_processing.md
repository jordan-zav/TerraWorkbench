# Magnetic processing with a saved recipe

![Magnetic workflow with crossover leveling, regridding after microleveling, and inversion based on remanence](../images/en-workflow-magnetic.svg)

[English](../en/magnetic_processing.md) · [Español](../es/magnetic_processing.md) · [Português](../pt/magnetic_processing.md)

Start with reviewed geometry, clock, calibration and accepted control lines. The pictured values illustrate the form, rather than recommended survey parameters.

The bundled synthetic point CSV has no acquisition clock, survey date or accepted tie controls. Use a survey with those inputs to run the complete chain.

The screenshots show the interface used for the example. Follow the control names and layer names in this text.

## Use the guided chain

In the connected survey job, select **Magnetometry** and click **Add guided chain…**. Indicate whether the input field already has IGRF removed. Enter the reviewed field inclination to propose RTP, or RTE when its absolute value is below 20°. Select directional microleveling when needed to enable the second interpolation.

The checklist shows the order and purpose of each step. Steps with missing inputs or prerequisites stay unchecked and show what is needed. Click **Review selected steps** and verify the proposed channels and parameters. Each form shows the step number and requires confirmation before **Accept step**. **Skip** recalculates the proposals for the remaining steps. **Stop** lets you keep the accepted steps or discard the additions from this guide. Save and run the reviewed recipe from the connected job.

![Ordered checklist in the gravity example](../images/guided-en-list.png)

![Reviewing an individual step in the gravity example](../images/guided-en-step.png)

## Manual steps

1. Choose Tools > Connected survey job… and enter a recipe name. Use Add step… to build the chain, checking input channels and previous-step references.

   ![1. Magnetic processing with a saved recipe](../images/en-recipe.png)

2. Choose Flight QC in the operation list and click Add step…. Check Clock channel, Navigation line channel and Maximum interval (s) before accepting the reviewed parameters.

   ![2. Magnetic processing with a saved recipe](../images/en-step-qc.png)

3. Add Remove IGRF by date. Check Acquisition date channel (optional) and Absolute elevation (m); use ellipsoidal height and avoid subtracting an already removed reference.

   ![3. Magnetic processing with a saved recipe](../images/en-step-igrf.png)

4. Add Level accepted controls after accepting control lines on the map. Check Reviewed control mask and review crossover residuals after running.

   ![4. Magnetic processing with a saved recipe](../images/en-step-level.png)

5. Add **Grid the full survey**, then **Directional microleveling**. Select the **Support grid** and check the flight-line azimuth. The [microlevelling reference](../../manuals/en/07_leveling_gridding.md#microlevelling) explains how to choose starting cell sizes from the survey line spacing.

   ![5. Magnetic processing with a saved recipe](../images/en-step-microlevel.png)

6. Add **Grid filter (magnetics or gravity)** and select **RTP — Reduction to the pole (IGRF-14 / manual, stabilized)** from **Grid product**. For manual RTP, set the field mode to 0 and enter the inclination (positive down) and declination (clockwise from geographic north). Review signal and edge effects.

   ![6. Magnetic processing with a saved recipe](../images/en-step-filter.png)

7. Click Save recipe, then Run reviewed chain. In Layers, check the channel-based names and the distinct group suffix when repeating the same recipe.

   ![7. Magnetic processing with a saved recipe](../images/en-chain-groups.png)

   *Historical screenshot of two runs of the same BAS magnetic recipe. The second group shows the suffix (2). Layer names reflect the earlier recipe.*

The TerraWorkbench Workflow names products **base > filter > filter**, using short operator names in execution order. For example, a grid named RMI produces **RMI > RTP > Tilt angle**. Renaming an intermediate grid makes that name the base for the next filters. Open **TerraWorkbench → View processing history** from the raster layer menu to check inputs, parameters and warnings.

[← Workflow index](README.md) · [Manual](../../manuals/en/README.md)


## Apparent magnetic susceptibility (SI)

Use an RTP grid, or provide field angles for internal RTP from TMI. Set the source layer thickness and sensor height before running the [apparent susceptibility estimate](../../manuals/en/10_magnetometry.md#apparent-magnetic-susceptibility-si).

## Decorrugation (flight-line stripes)

Set the flight-line azimuth, run [decorrugation](../../manuals/en/10_magnetometry.md#decorrugation-flight-line-stripes) and check the removed component for geological features aligned with the lines.

## Matched filter (shallow / deep layer)

Run the [matched filter](../../manuals/en/10_magnetometry.md#matched-filter-shallow--deep-layer) on the magnetic grid, check the fitted depths and compare the shallow and deep outputs.

[Troubleshooting · RTP produces bands at low inclination](troubleshooting.md#rtp-produces-bands-at-low-inclination)
