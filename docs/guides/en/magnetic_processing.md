# Magnetic processing with a saved recipe

[English](../en/magnetic_processing.md) · [Español](../es/magnetic_processing.md) · [Português](../pt/magnetic_processing.md)

Start with reviewed geometry, clock, calibration and accepted control lines. The pictured values illustrate the form, rather than recommended survey parameters.

The bundled synthetic point CSV has no acquisition clock, survey date or accepted tie controls. Use a survey with those inputs to run the complete chain.

The screenshots show the interface used for the example. Follow the control names and layer names in this text.

1. Choose Tools > Connected survey job… and enter a recipe name. Use Add step… to build the chain, checking input channels and previous-step references.

   ![1. Magnetic processing with a saved recipe](../images/en-recipe.png)

2. Choose Flight QC in the operation list and click Add step…. Check Clock channel, Navigation line channel and Maximum interval (s) before accepting the reviewed parameters.

   ![2. Magnetic processing with a saved recipe](../images/en-step-qc.png)

3. Add Remove IGRF by date. Check Acquisition date channel (optional) and Absolute elevation (m); use ellipsoidal height and avoid subtracting an already removed reference.

   ![3. Magnetic processing with a saved recipe](../images/en-step-igrf.png)

4. Add Level accepted controls after accepting control lines on the map. Check Reviewed control mask and review crossover residuals after running.

   ![4. Magnetic processing with a saved recipe](../images/en-step-level.png)

5. Add **Grid the full survey**, then **Directional microleveling**. Select its **Support grid** and review the flight-line azimuth. The connected job starts at 3.75 times the measured traverse spacing across the lines and 12.5 times along them, rounded to the nearest 50 m with a 50 m minimum. Without a measured spacing, it starts at 750 m across and 2,500 m along. Review these starting values against the survey geometry and the removed component.

   ![5. Magnetic processing with a saved recipe](../images/en-step-microlevel.png)

6. Add **Grid filter (magnetics or gravity)** and select **RTP — Reduction to the pole (IGRF-14 / manual, stabilized)** from **Grid product**. For manual RTP, set the field mode to 0 and enter the inclination (positive down) and declination (clockwise from geographic north). Review signal and edge effects.

   ![6. Magnetic processing with a saved recipe](../images/en-step-filter.png)

7. Click Save recipe, then Run reviewed chain. In Layers, check the channel-based names and the distinct group suffix when repeating the same recipe.

   ![7. Magnetic processing with a saved recipe](../images/en-chain-groups.png)

   *Historical screenshot of two runs of the same BAS magnetic recipe. The second group shows the suffix (2). Layer names reflect the earlier recipe.*

The TerraWorkbench Workflow names products **base > filter > filter**, using short operator names in execution order. For example, a grid named RMI produces **RMI > RTP > TDR**. Renaming an intermediate grid makes that name the base for the next filters. Open **TerraWorkbench → View processing history** from the raster layer menu to check inputs, parameters and warnings.

[← Workflow index](README.md) · [Manual](../../manuals/en/README.md)


## Apparent magnetic susceptibility (SI)

Induced finite-layer model: chi(k)=2 exp(k h) T_RTP(k)/[F (1-exp(-k t))], k in rad/m, F in nT, t=1 m by default. Input RTP: inclination 90, declination 0; TMI: supply grid-north field angles for internal RTP. Output is SI contrast with zero mean. Use for a known flat source layer; remanence, unknown thickness and low inclinations bias results. Downward and RTP gains are capped separately. Blakely (1995), Potential Theory in Gravity and Magnetic Applications.

## Decorrugation (flight-line stripes)

H=1-B_HP(k) C(delta), where C=cos(pi delta/(2 w))^2 inside angular half-width w about the flight-line normal and zero outside. Azimuth is clockwise from grid north. Use to suppress short-wavelength acquisition stripes parallel to flight lines. Inspect the removed component: parallel geological features may also be lost.

## Matched filter (shallow / deep layer)

P_j=A_j exp(-2 k h_j); H_j=P_j/(P_shallow+P_deep). Positive layer powers are fitted to the radial spectrum. Zero depths request linear log-power fits to its high/low thirds; inspect those statistical depths before interpretation. Use for regional/residual separation of independent source ensembles. Overlapping spectra and correlated geology prevent exact separation. Spector and Grant (1970), doi:10.1190/1.1440092; Syberg (1972), doi:10.1111/j.1365-2478.1972.tb00619.x.
