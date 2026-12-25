# Troubleshooting

[English](troubleshooting.md) · [Español](../es/troubleshooting.md) · [Português](../pt/troubleshooting.md)

Find the symptom, confirm the cause and apply the fix. Every trial uses small synthetic data. Its numbers illustrate the effect. Choose processing values from the survey itself.

[CC0 synthetic data](../../datasets/en/troubleshooting_synthetic.md) · [Generator](../../../scripts/build_troubleshooting_evidence.py) · [Execution record and SHA-256](../images/troubleshooting/troubleshooting-provenance.json)

## Symptoms

- [The map is offset](#the-map-is-offset)
- [The import shows a single column](#the-import-shows-a-single-column)
- [Stripes run along the survey lines](#stripes-run-along-the-survey-lines)
- [The FFT produces a false edge and ringing](#the-fft-produces-a-false-edge-and-ringing)
- [RTP produces bands at low inclination](#rtp-produces-bands-at-low-inclination)
- [The residual shifts after IGRF removal](#the-residual-shifts-after-igrf-removal)
- [The grid has many gaps or looks too smooth](#the-grid-has-many-gaps-or-looks-too-smooth)
- [The Tilt angle looks binary](#the-tilt-angle-looks-binary)
- [Leveling finds no crossovers](#leveling-finds-no-crossovers)
- [The Bouguer correction barely changes the anomaly](#the-bouguer-correction-barely-changes-the-anomaly)
- [GNSS height does not match the terrain](#gnss-height-does-not-match-the-terrain)
- [The inversion underfits or overfits](#the-inversion-underfits-or-overfits)
- [The model sticks to the edge of the mesh](#the-model-sticks-to-the-edge-of-the-mesh)
- [A tool reports missing dependencies](#a-tool-reports-missing-dependencies)
- [3D layers are missing](#3d-layers-are-missing)

## The map is offset

**Cause**

The coordinates were interpreted with a different datum or UTM zone. This example uses PSAD56 / UTM zone 18S.

**How to confirm**

Compare the layer with independent control points. Check its datum, zone and hemisphere in the source metadata.

**Fix**

Define the confirmed source CRS to interpret the existing numbers. Then reproject a copy to the target CRS to compute new coordinates. Select a datum transformation appropriate for the survey area.

| Parameter or measure | Trial result |
| --- | --- |
| Confirmed source → target | EPSG:24878 → EPSG:32718 |
| RMS with wrong datum and wrong zone → fixed | 432 m / 653.5 km → 0.007 m |

Panel A shows the error and panel B the fix. The solid blue line is the control and the dashed orange line shows the interpreted coordinates.

![The map is offset · 1](../images/troubleshooting/datum.png)

![The map is offset · 2](../images/troubleshooting/zone.png)

**You are on track if**

The points match the control within the expected accuracy.

**If you see this, check**

If a nearly constant offset remains, check the datum operation. If the shift is large, check the zone and hemisphere too.

[Manual reference · Spatial contract](../../manuals/en/03_coordinates.md#spatial-contract)

## The import shows a single column

**Cause**

The selected separator differs from the file. The preview reads each row as one field.

**How to confirm**

Open Review text import and compare the numbered source with the preview. Check the decimal symbol too.

**Fix**

Under Separator, choose Semicolon (;). Click Suggest channels and Refresh preview. Check roles and types before importing.

| Parameter or measure | Trial result |
| --- | --- |
| Preview columns | 1 → 3 (E, N, MAG) |

Preview with Tab and corrected preview with Semicolon.

![The import shows a single column · Before](../images/troubleshooting/columns-en-bad.png)

![The import shows a single column · After](../images/troubleshooting/columns-en-fixed.png)

**You are on track if**

Three columns appear and MAG keeps its decimal part.

**If you see this, check**

If columns are missing or unexpected NULLs appear, check the header and first data lines and the decimal symbol.

[Manual reference · Text workflow](../../manuals/en/04_importing.md#text-workflow)

## Stripes run along the survey lines

**Cause**

Line offsets or residual corrugation remain after gridding.

**How to confirm**

Compare the stripe azimuth with the line tracks. Inspect crossover residuals and a profile across the lines.

**Fix**

Correct leveling errors first. For residual stripes, run **Directional microleveling** using the line direction. Compare the correction with the input and regrid if working on channels.

| Parameter or measure | Trial result |
| --- | --- |
| Azimuth, across and along wavelengths | 0° / 400 m / 1200 m |
| Error RMS against the synthetic signal | 0.2475 → 0.0019 |

A, corrugated grid. B, microleveled result. Both panels share one scale.

![Stripes run along the survey lines](../images/troubleshooting/stripes.png)

**You are on track if**

Stripe energy drops and the control anomaly retains its shape.

**If you see this, check**

If the correction contains the feature of interest, review the wavelengths and azimuth.

[Manual reference · Microlevelling](../../manuals/en/07_leveling_gridding.md#microlevelling)

## The FFT produces a false edge and ringing

**Cause**

Implicit periodic repetition joins incompatible edges. A sharp cutoff can also cause oscillations.

**How to confirm**

Compare opposite edges in the input and inspect profiles at the edge and in the interior.

**Fix**

In FFT preparation, remove the plane, extend by reflection and taper the extension. Crop back to the original domain. For ringing from a sharp band cutoff, test a smooth frequency transition.

| Parameter or measure | Trial result |
| --- | --- |
| Plane, padding and taper | no plane → first-order plane · 0 → 25% · 100% |
| Edge RMS | 0.03773 → 0.00019 |
| Cutoff and ringing RMS | 175 m · 0.00737 → 0.00004 |

First figure, vertical derivative without (A) and with (B) FFT preparation. Second figure, ideal (A) and Butterworth (B) filters applied to the same compact feature.

![The FFT produces a false edge and ringing · 1](../images/troubleshooting/fft.png)

![The FFT produces a false edge and ringing · 2](../images/troubleshooting/fft-ringing.png)

**You are on track if**

The artifact near the edge shrinks and the interior feature remains in the trial.

**If you see this, check**

If the edge still dominates, review data support and compare another padding width before interpreting.

[Manual reference · Sampling and preparation](../../manuals/en/09_fft_spectra.md#sampling-and-preparation)

## RTP produces bands at low inclination

**Cause**

Reduction to the pole amplifies poorly conditioned components when inclination is low.

**How to confirm**

Check inclination, declination and gain. Compare with the input anomaly and test both targets on the same scale.

**Fix**

Test **RTE — Reduction to the equator (IGRF-14 / manual, stabilized)** with the survey directions, keep gain control and compare with a product that is less sensitive to field direction. Consider remanence before interpreting.

| Parameter or measure | Trial result |
| --- | --- |
| Inclination, declination, maximum gain | 4° / 0° / 100 |
| RMS against each target response | 0.1729 → 0.0007 |

A, RTP. B, RTE. Both come from the same synthetic input. The expected shape changes with the target.

![RTP produces bands at low inclination](../images/troubleshooting/rtp.png)

**You are on track if**

In the trial, RTE preserves its reference response with less banding.

**If you see this, check**

If both reductions are sensitive to noise, review the directions and the induced magnetization assumption.

[Manual reference · RTP, RTE and components](../../manuals/en/10_magnetometry.md#rtp-rte-and-components)

## The residual shifts after IGRF removal

**Cause**

The main field was subtracted twice or evaluated at another date or observation height.

**How to confirm**

Trace the channel history, compare TMI with IGRF and check the acquisition date and vertical datum. Verify whether the tool expects metres or kilometres.

**Fix**

Return to the channel before subtraction. In **Remove IGRF by date**, check **Acquisition date channel (optional)** and **Absolute elevation (m)**. Use the acquisition date and ellipsoidal sensor height. This trial evaluates the field in km. Subtract the main field once and save a new channel.

| Parameter or measure | Trial result |
| --- | --- |
| Dates and heights, correct → wrong | 2024-06-01 → 2020-01-01 · 1.3 → 0.0 km |
| RMS for double subtraction, wrong date and wrong height → fixed | 24562.5 / 299.2 / 14.3 → 0.0 nT |

First figure, double subtraction (A) and its fix (B). Second figure, wrong date (A), wrong height (B) and the fix (C). The horizontal axis is the sample number. The two figures use different scales.

![The residual shifts after IGRF removal · 1](../images/troubleshooting/igrf-double.png)

![The residual shifts after IGRF removal · 2](../images/troubleshooting/igrf-reference.png)

**You are on track if**

The residual recovers the synthetic amplitude. Its history shows one explicit subtraction.

**If you see this, check**

If the bias persists, check date, longitude, latitude and height by line, and whether the supplier already removed IGRF.

[Manual reference · Identify the input quantity](../../manuals/en/10_magnetometry.md#identify-the-input-quantity)

## The grid has many gaps or looks too smooth

**Cause**

A short radius leaves cells without neighbors. A broad neighborhood with weakly differentiated weights flattens features between samples.

**How to confirm**

Compare the support mask with the observations. Inspect a profile across the lines.

**Fix**

For IDW, adjust radius, neighbor count and power to match spacing and support. Validate with held-out points or lines. Keep NoData outside the defensible range.

| Parameter or measure | Trial result |
| --- | --- |
| Neighbors / radius / power | 4 / 4 m / 2.0 → 32 / 50 m / 0.5 → 4 / 12 m / 2.0 |
| Empty cells and peaks between samples | 68.6% → 0.0% → 0.0% · 0.82 → 0.44 → 0.81 |

A, short radius. B, excessive smoothing. C, revised settings. White indicates NoData. All panels share one scale.

![The grid has many gaps or looks too smooth](../images/troubleshooting/grid.png)

**You are on track if**

Gaps between supported lines shrink and contrast between observations returns.

**If you see this, check**

If coverage extends outside the survey or peaks disappear, review the radius and mask.

[Manual reference · Choosing an interpolator](../../manuals/en/07_leveling_gridding.md#choosing-an-interpolator)

## The Tilt angle looks binary

**Cause**

The Tilt angle approaches its extrema when the horizontal gradient is small relative to the vertical derivative. High-frequency noise can cause this pattern.

**How to confirm**

Inspect the histogram and both gradients. Check that the color ramp is continuous and the cell size uses compatible units.

**Fix**

Start from a properly prepared grid. Test a smooth short-wavelength cutoff and compare the Tilt angle on a fixed angular scale. Check that the zero crossing of interest persists.

| Parameter or measure | Trial result |
| --- | --- |
| Short wavelength cutoff | 0 → 250 m |
| Cells with &#124;Tilt angle&#124; > 70° in the synthetic feature | 79.8% → 3.3% |

Tilt angle without a cutoff (A) and with low-pass filtering (B), on a fixed scale from −90° to 90°. White lies outside the common mask of the synthetic feature.

![The Tilt angle looks binary](../images/troubleshooting/tilt.png)

**You are on track if**

The share of extreme values drops with the output kept continuous.

**If you see this, check**

If crossings shift or features disappear, review the cutoff and input grid.

[Manual reference · Enhancement products](../../manuals/en/10_magnetometry.md#enhancement-products)

## Leveling finds no crossovers

**Cause**

The selected tie lines do not intersect the traverse lines. A selection, CRS or line ID error can also leave the crossover table empty.

**How to confirm**

Plot both line sets and inspect the crossover table before estimating corrections.

**Fix**

Correct the selection or source geometry and use measured tie lines. Recompute crossovers and leveling. When crossovers are unavailable, record that limit and use a method that can work with the available control.

| Parameter or measure | Trial result |
| --- | --- |
| Accepted crossovers | 0 → 4 |
| Corrected residual RMS | 0.00 |

Blue lines are traverses and the orange line is the tie line. A, selection without crossovers. B, measured line that intersects them.

![Leveling finds no crossovers](../images/troubleshooting/crossovers.png)

**You are on track if**

Accepted crossovers appear and their residual decreases after correction.

**If you see this, check**

If groups of lines remain isolated, review connectivity and overlap.

[Manual reference · Processing order](../../manuals/en/07_leveling_gridding.md#processing-order)

## The Bouguer correction barely changes the anomaly

**Cause**

The correction density was entered in g/cm³ where the tool expects kg/m³.

**How to confirm**

Check the parameter unit and compare the slab correction at a station with a known height.

**Fix**

Convert the trial density from 2.67 g/cm³ to 2670 kg/m³. Recompute from the channel before the correction and verify the sign.

| Parameter or measure | Trial result |
| --- | --- |
| Entered density → correct density | 2.67 → 2670 kg/m³ |
| Slab correction at 560 m | 0.063 → 62.703 mGal |

Slab correction in mGal against height in metres. A, density entered as 2.67. B, density entered as 2670 kg/m³. Both panels share one scale.

![The Bouguer correction barely changes the anomaly](../images/troubleshooting/bouguer.png)

**You are on track if**

The slab correction recovers the expected magnitude and varies with height.

**If you see this, check**

If it still differs, check the height and gravity units and other corrections in the workflow.

[Manual reference · Reduction scheme](../../manuals/en/11_gravimetry.md#reduction-scheme)

## GNSS height does not match the terrain

**Cause**

Ellipsoidal height h was compared with orthometric height H. Their difference depends on geoid undulation N.

**How to confirm**

Check the vertical datums for GNSS and the control DEM. Verify whether the height describes the sensor, terrain or a distance above ground.

**Fix**

Use the geoid model for the target datum and compute H = h − N. Verify the sign against control points. A constant reproduces this synthetic trial only.

| Parameter or measure | Trial result |
| --- | --- |
| Synthetic undulation | -23 m |
| RMS against control | 23.0 → 0.0 m |

The solid blue line is the control terrain and the dashed orange line is the height used in the calculation. A, uncorrected ellipsoidal height. B, orthometric height.

![GNSS height does not match the terrain](../images/troubleshooting/height.png)

**You are on track if**

The converted height matches the control profile within the expected accuracy.

**If you see this, check**

If the residual varies spatially, review the geoid, vertical reference and sensor offset.

[Manual reference · Heights that must remain distinct](../../manuals/en/03_coordinates.md#heights-that-must-remain-distinct)

## The inversion underfits or overfits

**Cause**

Too few iterations or strong regularization leave structure in the residuals. An uncertainty that is too small can force the solver to fit noise.

**How to confirm**

Compare observed and predicted data, inspect spatial residuals and check weighted RMS, uncertainty and the stopping reason.

**Fix**

Check units, component and the uncertainty estimate. Adjust regularization and the iteration limit. Compare variants with the same evaluation uncertainty and use held-out data where available.

| Parameter or measure | Trial result |
| --- | --- |
| Evaluation σ | 0.015 mGal |
| Common weighted RMS | 6.50 → 0.38 → 0.82 |
| RMS against the clean signal | 0.095 → 0.011 → 0.010 mGal |

A, underfit. B, overfit. C, revised fit. The solid blue line is observed, the dashed orange line is predicted and the dotted line is the clean synthetic signal.

![The inversion underfits or overfits](../images/troubleshooting/inversion.png)

**You are on track if**

The fit improves without transferring noise to the model.

**If you see this, check**

If RMS is low but the model changes greatly with different weights or mesh, check for overfitting and review resolution.

[Manual reference · Objective and constraints](../../manuals/en/15_potential_field_inversion.md#objective-and-constraints)

## The model sticks to the edge of the mesh

**Cause**

The domain clips the source response or the available geometry forces the optimum to the boundary.

**How to confirm**

Inspect slices with the boundary and observation footprint. Compare the location of the peak across two domains.

**Fix**

Pad the mesh laterally and rerun with the same core cell size, data and uncertainty. If the source remains outside coverage, limit interpretation or add observations.

| Parameter or measure | Trial result |
| --- | --- |
| Lateral padding cells | 0 → 3 |
| Fraction of the sum of contrasts in the eastern column | 59.9% → 7.5% |
| Common weighted RMS | 0.63 → 0.76 |

Density contrast section with the initial (A) and expanded (B) domain. The vertical line marks the eastern boundary and the shading shows the observation footprint.

![The model sticks to the edge of the mesh](../images/troubleshooting/mesh.png)

**You are on track if**

In the trial, the peak moves off the outer column after widening the domain.

**If you see this, check**

If it migrates with each expansion, review topography, constraints, coverage and resolution near the perimeter.

[Manual reference · Discretisation and memory](../../manuals/en/15_potential_field_inversion.md#discretisation-and-memory)

## A tool reports missing dependencies

**Cause**

QGIS Python is missing an optional package or has an incompatible version.

**How to confirm**

Open Dependency manager and check the reported package in the QGIS instance running the tool.

**Fix**

Install the indicated group in Dependency manager and restart QGIS. Check the status again and rerun the tool.

| Parameter or measure | Trial result |
| --- | --- |
| Inversion stack import | import failure → available · SimPEG / discretize |

Dependency manager status before and after enabling the isolated environment with the inversion stack.

![A tool reports missing dependencies · Before](../images/troubleshooting/dependencies-en-bad.png)

![A tool reports missing dependencies · After](../images/troubleshooting/dependencies-en-fixed.png)

**You are on track if**

The environment imports SimPEG and discretize and runs the small inversion.

**If you see this, check**

If the error remains, check the version diagnostic and the QGIS profile that received the installation.

If only **Dependencies…** appears in the TerraWorkbench menu, SciPy is missing. Install it from that window and the complete plugin starts in the same session.

If the package was installed in QGIS 3 and QGIS 4 still reports it missing, install it from QGIS 4 as well. Each major version keeps its own profile.

If survey databases fail with a message that PyArrow requires NumPy 2, the QGIS Python provides NumPy 1. Use PyArrow 25 or earlier in that environment.

[Manual reference · Minimum diagnostics](../../manuals/en/02_installation.md#minimum-diagnostics)

## 3D layers are missing

**Cause**

The threshold can exclude every active cell for the selected property.

**How to confirm**

Compare the threshold with the active cell range. Check layer visibility, extent, CRS and vertical conventions.

**Fix**

In **View in 3D**, select **Voxel centers** and lower the threshold into a useful range. Rebuild the geometry and frame the scene.

| Parameter or measure | Trial result |
| --- | --- |
| Density thresholds | 0.424 → 0.242 g/cm³ |
| Visible cells | 0 → 3 |

QGIS 3D scene exports with the threshold outside and inside the range. The box marks the domain.

![3D layers are missing · Before](../images/troubleshooting/scene-en-bad.png)

![3D layers are missing · After](../images/troubleshooting/scene-en-fixed.png)

**You are on track if**

The selection reports visible cells and geometry appears inside the box.

**If you see this, check**

If cells are selected and the view stays empty, check visibility, camera, extent, elevations and the 3D engine.

[Manual reference · Native QGIS 3D view](../../manuals/en/29_inversion_viewer.md#native-qgis-3d-view)
