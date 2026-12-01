# Connected airborne radiometry in QGIS

> **In development** · Full toolset available. Validation with a real survey is in progress.
>
> Comparison with published Hydraulic products gave K r = 0.95, eTh r = 0.84 and eU r = 0.66. End-to-end validation is pending, and the Hydraulic filtering recipe remains unpublished.

[English](../en/radiometry_workflow.md) · [Español](../es/radiometry_workflow.md) · [Português](../pt/radiometry_workflow.md)

Build a reviewed survey job from airborne gamma windows to concentrations, absorbed dose rate, ratios and a potassium grid. The job publishes aligned channel versions and records the inputs, parameters and processing history. Each form below was captured with the CC0 teaching data in QGIS 3.44.12.

Import the [synthetic CSV](../../../sample_data/synthetic/radiometry_workflow.csv) into a survey workspace. Assign X and Y in metres in WGS 84 / UTM 31N (EPSG:32631), line as text and time_s as the clock in seconds. Use control_mask as the accepted tie-line mask. The four raw windows and the cosmic and radon channels are in cps, live_ms in ms, clearance_m in m, temperature_c in °C and pressure_kpa in kPa. The true_* columns hold independent targets for checking the results.

Open the connected jobs dialog for the imported database. Add the stages in the following order and review the channel selectors in each form. K, eU and eTh preselect the available upstream outputs. Choose the matching total-count version when you want total rate and dose. Keep the detector calibration and reference clearance of the actual survey with its recipe.

## Radiometry channel QC

Bind raw_k, raw_u, raw_th, raw_total, cosmic, radon and live_ms. Set an acquisition interval of 1000 ms, the default. The flag bits 1, 2, 4 and 8 mark invalid elemental windows, live time, radon and auxiliary windows. Flagged rows stay aligned and fitted channels are blank at those rows.

![Channel quality control](../images/radiometry-en-qc.png)

## Live time / dead time

Choose measured live time and keep 1000 ms. Use the QC versions. The denominator is the recorded live time in milliseconds. The alternative non-paralyzable correction uses the detector total rate and a calibrated dead time in seconds. Its initial value is zero. The supplied radon proxy already represents cps after live-time correction.

![Live time](../images/radiometry-en-live.png)

## Aircraft and cosmic background

Use the live-time versions and bind line and time_s. Set cosmic Hann length to 5. For K/eU/eTh/TC enter aircraft offsets 9 / 6 / 4 / 85 cps and cosmic slopes 0.05 / 0.04 / 0.03 / 0.8 cps/cps. The Hann default of 1 preserves each sample. Filtering uses reflected edges and contiguous segments. The default maximum clock gap is 2 s. The intercepts and slopes start at zero.

![Aircraft and cosmic background](../images/radiometry-en-background.png)

## Atmospheric radon

Use supplied downward U radon and bind the radon proxy. Enter K/eTh/TC radon responses of 0.8 / 0.09 / 12 cps/cps. The U response is 1 by definition. The other responses and intercepts start at zero. The calibrated upward alternative uses the aircraft- and cosmic-corrected U, Th and upward U channels, coefficients a₁, a₂, aᵤ, aₜₕ, bᵤ and bₜₕ, and independent Hann lengths. Enter the measured calibration and use line and time to constrain smoothing.

![Atmospheric radon](../images/radiometry-en-radon.png)

## Compton stripping

Bind clearance_m for the stripping gradients. Use α = 0.22, β = 0.38, γ = 0.70, a = 0.05, b = −0.001 and g = 0.002. The response coefficients start at zero. The default altitude gradients for α, β and γ are 0.00049 / 0.00065 / 0.00069 per metre from IAEA Table 5.1. A site calibration can supply other gradients. With no clearance bound, stripping evaluates the coefficients at zero height.

![Compton stripping](../images/radiometry-en-stripping.png)

## STP height and attenuation

Choose computation from temperature and pressure. Bind clearance_m, temperature_c and pressure_kpa. Enter reference clearance 120 m STP and positive attenuation magnitudes 0.009 / 0.008 / 0.007 / 0.006 m⁻¹ for K/eU/eTh/TC. Reference and attenuation fields start at zero. The precomputed mode takes effective STP clearance in metres. Review the fit range when terrain clearance varies widely.

![STP height and attenuation](../images/radiometry-en-height.png)

## Concentrations and absorbed dose rate

Enter sensitivities 60 cps/%, 8 cps/ppm, 4 cps/ppm and 20 cps/(nGy/h) for TC. The form starts with zero sensitivities and requires positive K/eU/eTh values. An empty total-count binding or a zero TC sensitivity skips TC-derived dose. The default natural-dose weights are 13.078, 5.675 and 2.494 (nGy/h) per respective concentration unit.

![Concentrations and dose](../images/radiometry-en-concentration.png)

## Radioelement ratios

Choose per sample with K above 0.15 % for K denominators and eTh above 0 ppm for eU/eTh. In accumulated mode, bind line and preferably time_s. The defaults are summed thresholds of 1 % K, 5 ppm eU and 5 ppm eTh, a radius of 20 samples per side, and a 2 s maximum gap. All thresholds must be reached to emit a ratio. The output sample count records the actual window size.

![Ratios](../images/radiometry-en-ratios.png)

## Level accepted controls

Select the calibrated K output and review the tie-line mask. The connected levelling step estimates a robust offset for each traverse from crossings with accepted control lines. Compare before and after misties and repeat the step for eU and eTh if warranted by their controls.

![Crossover levelling](../images/radiometry-en-level.png)

## Grid the full survey

Choose the levelled K channel and IDW with a 50 m cell, 120 m search radius and eight neighbours for this example. Inspect the footprint and unit %. Repeat with the appropriate channel to map additional products.

![Grid](../images/radiometry-en-grid.png)

Run the job and inspect its outputs, flags, units and crossover report. For the 84 samples, K, eU, eTh and TC recover the independent CSV values within 2 × 10⁻¹¹ in their respective units. Save the reviewed recipe in the workspace and run the Processing tool Connected survey job using that workspace and recipe. The replay uses the same pinned input versions and publishes new results with their history.

Open **TerraWorkbench → View processing history** from the K raster layer menu to review the channel versions, settings and warnings that led to the grid.

![Connected airborne radiometry in QGIS](../images/radiometry-en-result.png)

[IAEA-TECDOC-1363, chapter 5](https://www-pub.iaea.org/MTCD/Publications/PDF/te_1363_web.pdf) · [Grasty and Minty, AGSO Record 1995/60, §4](https://www.ga.gov.au/image_cache/GA7667.pdf)
