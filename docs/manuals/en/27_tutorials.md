# 27. Reproducible tutorials from scratch

[English](../en/27_tutorials.md) · [Español](../es/27_tutoriales.md) · [Português](../pt/27_tutoriais.md)

## What these examples contain

The [installed API examples](../../../examples/manual/api/README.md) use the bundled data and accept --output. They also cover source depth, inversion, gridding and the Kemess CSV route. Follow Tutorial D for QGIS captures.

The [visual Search III / Kemess walkthrough](../../guides/en/search_iii_kemess.md) follows the real magnetic observations in QGIS, with checkpoints, separate RTP and Tilt angle filters, and comparisons with the published dataset grids.

Programs in examples/manual use artificial data for controlled numerical checks. They create new outputs under a chosen folder without survey downloads or credentials. Their numbers teach contracts, not recommended survey parameters. The public manual captures use the bundled CC0 synthetic survey and record source, rows and locale separately from scientific benchmarks.

From the repository, with Core and required extras installed:

    python examples/manual/workspace.py --output CARPETA_NUEVA
    python examples/manual/fft.py --output OTRA_CARPETA_NUEVA
    python examples/manual/workflow.py --output TERCERA_CARPETA_NUEVA

Each destination must be new to preserve previous runs. Choose resource paths suitable for your machine. Do not copy another user's literal folder name or overwrite their existing workspace.

The [visual gravity tutorial](../../guides/en/gravity_workflow.md) walks through the connected job from calibrated CSV readings to a filtered grid and includes numerical checkpoints.

The [Carson Sink CG-5 walkthrough](../../guides/en/carson_sink_gravity.md) uses field occupations, a multibase network and published station reductions, then inverts a local Airy residual for 3D density contrast.

The [Lightning Creek walkthrough](../../guides/en/mvi_lightning_creek.md) fits one public magnetic anomaly with scalar susceptibility and with MVI, then compares residuals, sections, direction and two regularizations.

The [Hydraulic and Tellus A9 walkthrough](../../guides/en/hydraulic_radiometry.md) follows real airborne radiometry from survey import and quality checks through radioelement maps and a ternary composite.

## Tutorial A. A database and channels

The [workspace example](../../../examples/manual/workspace.py) creates artificial lines with projected coordinates, signal and known offset. It imports CSV, assigns geometry, subtracts channels, publishes an evaluation selection and exports CSV/lineage.

Review row count, corrected values against the known expression and original-file hash. Opening the workspace in the GUI checks pagination/channel selection. The CRS describes artificial demonstration coordinates, not a field site.

## Tutorial B. FFT with a known response

The [FFT example](../../../examples/manual/fft.py) creates two periodic wavelengths, upward-continues them and compares attenuation with exp(−kh). It exports arrays/metrics. It needs neither IGRF nor QGIS because it is already a synthetic level-grid signal.

Complete periodic support separates operator demonstration from edge filling. Real-data preparation/masks need separate review. Trying heights does not validate variable-terrain processing.

## Tutorial C. Registered operations and a workflow

The [workflow example](../../../examples/manual/workflow.py) queries the registry, computes an MT half-space with a known response and executes the public gravity-layer recipe. It reloads jobs and verifies saved results, separating scientific calculation from publication.

Property recovery with exact geometry and no noise is a small control, not free 3D inversion or geological survey resolution.

## Tutorial D. GUI captures

With QGIS Python, the [visual-evidence tool](../../../scripts/capture_manual_ui.py) supports --synthetic, isolates profile/preferences and calls the offscreen API. The public capture imports sample_data/synthetic without downloading surveys or running inversions. It never controls the user's keyboard, mouse or windows; retain input hashes, row counts and language.

## Final checks

Examples emit readable summaries and metric JSON. The [execution record](../_meta/examples.json) identifies environment, source and observed criteria. Rerun relevant examples when kernels or environments change; a historical date is not a fresh execution.

<a id="bas-workflow"></a>

## Continuous BAS magnetic survey and independent UAV branch

**Download and start.** From the [British Antarctic Survey record](https://data.bas.ac.uk/full-record.php?id=GB%2FNERC%2FBAS%2FPDC%2F01320), choose **Access Data → Get Data**, download **Thwaites_mag_final_2019.csv**, then open it with **Survey databases → Import text / Parquet**. Assign X/Y and the GPS clock using the source metadata.

This procedure follows one workspace from reviewed acquisition input to delivery, using only existing plugin forms. BAS / UK Polar Data Centre Thwaites information by Jordan and Robinson (2021), version 1.0, is described in [import and attribution](04_importing.md). Source terms and the original DOI apply; the data are not relicensed CC0. Public calibrated channels are not raw acquisition truth. Missing controls, base clocks or maneuver references must remain explicit limitations; the available data do not justify invented offsets or a new correction merely to complete a diagram.

1. **Source and workspace.** A new empty workspace is created through Survey databases. Original BAS files, citation, license and hashes are retained. Review text import sets delimiter, header, first row, null markers and types from the parsed preview. X/Y or longitude/latitude, line/line type, flight, sensor and date are assigned to separate roles. Coordinate, time and magnetic units are explicitly reviewed before approval. A derived data column is not automatically accepted as a raw sensor reading.
2. **Clock and height.** Analyze channel normalizes the declared GPS/UTC/POSIX clock to continuous GPS seconds since 1980-01-06. The source clock and normalization remain recorded. A separate flight date handles midnight rollover; no GPS/UTC offset is guessed. Sensor elevation is declared ellipsoidal or orthometric; an AGL conversion needs terrain in the matching datum. Missing PROJ vertical grids stop conversion. Original timestamps and heights remain unchanged.
3. **Track and QC.** A Connected survey job selects the normalized clock and segments acquisition-order tracks with explicit flight/line channels, gap and turn limits. Flight QC receives speed, spacing, height and channel-rate thresholds justified by the survey report, with their units. The QC map shows bit combinations, failed checks and unlocated rows. Selection and per-line/sensor summary are inspected before accepting a usable mask. The tutorial image illustrates the actual QC layer; it does not certify its thresholds for every BAS flight.
4. **Base and calibration gates.** A supplied base station is imported as a separate workspace database. Its clock must cover all finite flight times, including internal gaps, with an explicit maximum gap and repeated-time policy. Already corrected BAS field channels are not corrected again. Without a physical base, that step is omitted with a stated reason. Controls, lag and heading uses actually selected control features and original rows. A perpendicular transit is not an accepted tie line. An independent reference over a contiguous pass is required for lag; positive lag samples input(t + lag), leaving unsupported edges null. Heading uses true-north angles or an explicit convergence conversion. Sensor/date, source versions, residuals and reference quality are reviewed before coefficients are accepted. Saving a scenario does not accept calibration. Missing calibration evidence ends that calibration branch and is recorded; processing may continue only with an explicitly reviewed, already calibrated input.
5. **Connected corrections.** The magnetic job binds the reviewed input channel, compatible base where available and accepted lag/heading calibration for that sensor/date. Each output is selected directly as the next step's input; temporary CSV interchange is unnecessary. The physical subtraction, correction sign, time support and nulls are reviewed. IGRF removal is applied only when warranted by the actual input definition and survey date/position/height; an anomaly channel is not stripped of a main field twice. The JSON recipe fixes input versions and calibration hashes.
6. **Leveling and full-extent grid.** Explicit accepted tie controls define measured intersections. Constant leveling has a zero-mean gauge; unconstrained lines stay null. Before/after crossover residuals are inspected. Survey gridding uses the reviewed corrected point channel, projected metre CRS and a recorded cell size/search radius, retaining full finite extent and support mask. Minimum curvature stopping diagnostics or the chosen alternative are checked; a finer cell does not create observations. Microleveling retains the removed component and publishes corrected point/channel products. DWT is optional and reviewed against the original under a common scale.
7. **Inversion.** Susceptibility or MVI takes all finite original point observations from the selected versioned channel, not implicit decimation of the grid. Elevation, CRS, uncertainty model, inducing field, mesh, active cells, bounds, depth and compute budgets are entered explicitly. If the complete survey exceeds the budget, the run is stopped or an explicitly justified separate input is prepared; no hidden ROI or regional out-of-core claim is made. Gravity and radiometry do not inherit this connected job. Output artifacts and complete stopping history are retained.
8. **Guided review.** The completion message opens the inversion viewer and Review inversion. WRMS, its squared displayed χ, uncertainty ranges, misfit/regularization history, iteration cap and fit target are checked separately from geological recovery. XY uses absolute elevation or model-top depth; XZ/YZ and drawn sections use local distance/elevation. A comparison uses the same property, CRS, elevation and color range. Residuals are observed minus predicted. Model, mesh/active mask, viewer_manifest.json, CSV and viewer-sections remain together and reopening the QGIS project is checked. View in 3D opens the native QGIS scene for models with a projected metre CRS.
9. **Interpretation and delivery.** Euler/Werner/SPI receives supported data, declared observation plane and model/direction assumptions. MIRAGE is optional, independently installed and does not prove geological origin. Campaign layouts add QC flags, interpretation vectors or a model section with units, grid north, source attribution, scale and processing history. Exported layouts contain a document and checksum manifest, not a project with portable sources. Delivery includes the whole workspace, frozen recipe, accepted calibrations, model artifacts, journals, input/output hashes and a limitations note. The software suite is not a geological acceptance gate.

The BAS route is continuous for inputs actually supported by their metadata. A missing base/calibration/terrain is a documented stop for that operation, not a synthetic substitute presented as a field result. A complete acquisition demonstration requires those independently supported inputs.

<a id="uav-workflow"></a>

## Independent UAV acquisition branch

The UAV branch uses a separate workspace and its own acquisition evidence. A public already calibrated flight, such as the Kulüke CC0 example described in chapter 05, is a processing demonstration and does not provide true original interference coefficients.

1. Review long input (one sensor per row) or use Prepare wide sensors with explicit scalar, body X/Y/Z, time and actual sensor positions for every sensor. Lexical IDs and source_row are preserved. Flight/date groups and common projected metre/height references are declared; identical GNSS antenna positions are not an intersensor baseline.
2. In UAV sensor compensation, one sensor/date/flight and an independent low-gradient calibration maneuver are selected. Scalar/body vectors, normalized unique time, maximum gap and independent reference/evidence are supplied. Earth-reoriented vectors do not replace body-frame vectors. Static norm calibration cannot recover absolute orientation. A held-out maneuver or pass is reserved before fitting.
3. Rank, condition, singular values, term excitation, ranges, coefficients and held-out residuals are reviewed. Save scenario preserves exploratory choices; Save accepted model is a separate reviewed action. Lower calibration RMS alone is insufficient. Every sensor/date needs its own accepted model; missing/mismatched/stale models stop execution.
4. Apply UAV sensor models in a Connected survey job publishes corrected and removed channels from the Core, grouped by sensor/date/flight. Before/after maps use the same physical limits; calibration residual RMS and survey dispersion are distinct. Each sensor is gridded separately through Only this sensor ID. The outputs then join the magnetic base/IGRF/leveling/grid/inversion/review steps above only when their own prerequisites hold.
5. Synchronized sensor gradient requires matched normalized date/time pairs, actual nonzero sensor separation and a common vertical datum. It stores (field_B − field_A)/distance from A to B in nT/m on A rows; unmatched rows are null. This signed finite difference is not a full gradient vector. Delivery keeps models, independent validation split, source versions, recipe and the same review artifacts as the magnetic route.

![UAV QC map](../assets/en/qc_uav.png)

![UAV QC summary](../assets/en/qc_uav_summary.png)

---

[Contents](README.md) · [Previous](26_development_resources.md) · [Next](28_publication_evidence.md)


New chain rasters use the published channel or result name and are grouped under the recipe label, or database name when no label is set. Repeated chains keep collision counters at the end of each complete result name. Existing catalogue names and files are preserved. Illustrated operational guides are available in [the workflow index](../../guides/en/README.md), with [Core notebooks](../../../notebooks/README.md) for Python-only execution.


New execution groups use the recipe label or database name. If that name already exists, the new group receives a suffix such as (2); existing groups and layer names are preserved.
