# Connected airborne radiometry in QGIS

![Radiometry workflow from raw windows or published concentrations to ternary maps](../images/en-workflow-radiometry.svg)

> **Validated with airborne surveys** · The connected IAEA-TECDOC-1363 window workflow was tested on Hydraulic. In-line K, eU and eTh gave r > 0.994 with the supplied radon proxy and the 110 m narrative recipe. The Tellus A9 comparison validates gridding from released concentrations against the official 50 m grids (K/eU/eTh r = 0.9903/0.9979/0.9924). Upward-detector radon requires aircraft-specific calibration. NASVD on 256/1024-channel spectra is a separate spectral workflow.

[English](../en/radiometry_workflow.md) · [Español](../es/radiometry_workflow.md) · [Português](../pt/radiometry_workflow.md)

[Visual walkthrough with Hydraulic and Tellus A9 data](hydraulic_radiometry.md)

Build a reviewed survey job from airborne gamma windows to concentrations, absorbed dose rate, ratios and a potassium grid. The job publishes aligned channel versions and records the inputs, parameters and processing history. The QGIS 3.44.12 forms use the CC0 teaching data and the labelled Tellus A9 examples.

Import the [synthetic CSV](../../../sample_data/synthetic/radiometry_workflow.csv) into a survey workspace. Assign X and Y in metres in WGS 84 / UTM 31N (EPSG:32631), line as text and time_s as the clock in seconds. Use control_mask as the accepted tie-line mask. The four raw windows and the cosmic and radon channels are in cps, live_ms in ms, clearance_m in m, temperature_c in °C and pressure_kpa in kPa. The true_* columns hold independent targets for checking the results.

Open the connected jobs dialog for the imported database. Add the stages in the following order and review the channel selectors in each form. K, eU and eTh preselect the available upstream outputs. Choose the matching total-count version when you want total rate and dose. Keep the detector calibration and reference clearance of the actual survey with its recipe.

## Use the guided chain

In the connected survey job, select **Radiometry** and click **Add guided chain…**. Choose raw count-rate windows or published concentrations. In the raw branch, use the acquisition calibration when reviewing the corrections. With accepted controls, each radioelement can be leveled separately before mapping and making the RGB ternary.

The checklist shows the order and purpose of each step. Steps with missing inputs or prerequisites stay unchecked and show what is needed. Click **Review selected steps** and verify the proposed channels and parameters. Each form shows the step number and requires confirmation before **Accept step**. **Skip** recalculates the proposals for the remaining steps. **Stop** lets you keep the accepted steps or discard the additions from this guide. Save and run the reviewed recipe from the connected job.

![Ordered checklist in the gravity example](../images/guided-en-list.png)

![Reviewing an individual step in the gravity example](../images/guided-en-step.png)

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

Choose one mode and enter the survey reference and positive attenuation magnitudes. For the teaching data, use measured pressure with clearance_m, temperature_c and pressure_kpa, reference clearance of 120 m STP and 0.009 / 0.008 / 0.007 / 0.006 m⁻¹ for K/eU/eTh/TC.

- **Precomputed STP** uses the effective clearance directly in metres, for example RALT_STP, E_HGT or H_STP.
- **Measured pressure** combines radar clearance in metres and air temperature in °C with one pressure channel in kPa or hPa. Select the correct slot for the declared unit.
- **ISA pressure altitude** uses radar clearance, air temperature and pressure altitude in metres, for example BARO in Tellus A9. The ISA troposphere model is P = 101.325 × (1 − 0.0065 × h / 288.15)^5.25588 kPa, for −2,000 to 11,000 m. Use pressure altitude for h. The STP reference is 0 °C and 101.325 kPa (IAEA equation 5.13). The same exponential attenuation applies after conversion in all three modes.

![STP height and attenuation](../images/radiometry-en-height.png)

The teaching form above uses measured pressure. The two Tellus A9 forms show the alternatives using the released altitude channels.

![STP from E_HGT and ISA from BARO at Tellus A9](../images/radiometry-en-stp-direct.png)

![STP from E_HGT and ISA from BARO at Tellus A9](../images/radiometry-en-stp-baro.png)

## Concentrations and absorbed dose rate

Enter sensitivities 60 cps/%, 8 cps/ppm, 4 cps/ppm and 20 cps/(nGy/h) for TC. The form starts with zero sensitivities and requires positive K/eU/eTh values. An empty total-count binding or a zero TC sensitivity skips TC-derived dose. The default natural-dose weights are 13.078, 5.675 and 2.494 (nGy/h) per respective concentration unit.

![Concentrations and dose](../images/radiometry-en-concentration.png)

## Radioelement ratios

Choose per sample with K above 0.15 % for K denominators and eTh above 0 ppm for eU/eTh. In accumulated mode, bind line and preferably time_s. The defaults are summed thresholds of 1 % K, 5 ppm eU and 5 ppm eTh, a radius of 20 samples per side, and a 2 s maximum gap. All thresholds must be reached to emit a ratio. The output sample count records the actual window size.

Optional sample thresholds use K ≥ minimum, eU > minimum and eTh > minimum. In per-sample mode each ratio checks its own elements. In accumulated mode any rejected sample breaks the window. The recipe keys are min_k_pct, min_eu_ppm and min_eth_ppm. Invalid ratios are blank by default. A recipe may set invalid_value to a finite sentinel for archival comparisons.

![Ratios](../images/radiometry-en-ratios.png)

## Level accepted controls

Select the calibrated K output and review the tie-line mask. The connected levelling step estimates a robust offset for each traverse from crossings with accepted control lines. Compare before and after misties and repeat the step for eU and eTh if warranted by their controls.

![Crossover levelling](../images/radiometry-en-level.png)

## Grid the full survey

Choose the levelled K channel and IDW with a 50 m cell, 120 m search radius and eight neighbours for this example. Inspect the footprint and unit %. Repeat with the appropriate channel to map additional products.

Before interpolating radiometry, you can choose Hann, moving average or degree-2 Savitzky–Golay. Set an odd width in samples and bind the line ID and acquisition clock in seconds. The filter uses acquisition order and splits at line changes, clock resets, time or distance gaps, and missing observations. The GeoTIFF history records the filter and its settings. Leave the filter at None to interpolate the original values.

![Grid](../images/radiometry-en-grid.png)

![Pre-gridding Hann filter and gap controls for the ternary](../images/radiometry-en-smoothing.png)

## Connected radioelement ternary RGB

In **Grid the full survey**, enable **Radioelement ternary RGB** and bind K (%), eTh (ppm) and eU (ppm) from the database or earlier calibrated or levelled outputs. The step grids all three on the same axes with joint observation support. For the illustrated example, level K, eTh and eU separately with **control_mask** and use all three levelled outputs. Set a 50 m cell, 120 m IDW radius and eight neighbours. Choose Hann with five samples, **line**, **time_s**, 2 s and 150 m gap limits. Before gridding, review profile filtering as in IAEA §7.3 and along-line antialiasing in §7.5. Hann, moving average and Savitzky–Golay are available. Choose IDW, bidirectional PCHIP or minimum curvature for the ternary. For minimum curvature, set a positive blanking distance in metres to limit extrapolation away from observations. For three existing aligned rasters, run **Ternary image — K/eTh/eU**.

![Connected RGB ternary form with the Hann settings](../images/radiometry-en-ternary-form.png)

Set the default P2–P98 stretch, CDF equalization within those percentiles, or explicit physical min,max pairs in K, eTh, eU order. Reuse physical limits when comparing maps on a shared scale. The RGBA GeoTIFF opens as a multiband colour layer with K red, eTh green and eU blue. The fourth band makes cells outside common support transparent. Open **View processing history** for the three input branches. Use **Load ternary GeoTIFF recipe** in the connected job dialog to replay the embedded branch with its reviewed input versions in the original survey workspace. The detached GeoTIFF carries the recipe and its history.

Select the ternary and open **Inputs and outputs**. Its three levelled inputs are listed there and their steps share one timeline.

![RGBA loaded in QGIS with the three levelled inputs in the history](../images/radiometry-en-ternary-result.png)

Run the job and inspect its outputs, flags, units and crossover report. For the 84 samples, K, eU, eTh and TC recover the independent CSV values within 2 × 10⁻¹¹ in their respective units. Save the reviewed recipe in the workspace and run the Processing tool Connected survey job using that workspace and recipe. The replay uses the same pinned input versions and publishes new results with their history.

Open **TerraWorkbench → View processing history** from the K raster layer menu to review the channel versions, settings and warnings that led to the grid.

![Connected airborne radiometry in QGIS](../images/radiometry-en-result.png)

[IAEA-TECDOC-1363, chapter 5](https://www-pub.iaea.org/MTCD/Publications/PDF/te_1363_web.pdf) · [Grasty and Minty, AGSO Record 1995/60, §4](https://www.ga.gov.au/image_cache/GA7667.pdf)

[Troubleshooting · The grid has many gaps or looks too smooth](troubleshooting.md#the-grid-has-many-gaps-or-looks-too-smooth)
