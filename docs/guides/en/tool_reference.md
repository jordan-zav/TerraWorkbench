# Tool reference by workflow stage

Follow the numbered stages. Quality checks may require returning to acquisition or corrections. Microleveling acts on a preliminary grid: grid first, inspect the stripes, then return to stage 4 if needed. Source-depth estimates guide the assumptions for inversion. In generic grid entries, U denotes the input field unit (for example nT or mGal); k is radial angular wavenumber. Heights and wavelengths must use the grid-axis length unit.

[Guides](README.md) · [EN](../en/tool_reference.md) · [ES](../es/tool_reference.md) · [PT](../pt/tool_reference.md)

![Tool reference by workflow stage](../images/en-workflow-overview.svg)

152 registered tools; 55 are also available in TerraWorkbench Workflow. Each filter has one entry with both access paths.

## 1. Import and organize

![Import and organize](../images/en-stage-01.png)

### Build navigation segments

Assigns navigation-run identifiers from positions, time gaps, turns and declared acquisition grouping.

| Field | Details |
|---|---|
| Location | Tools > Connected survey job… > Build navigation segments |
| Inputs | Versioned x/y (m), time (s), group, maximum time gap (s) and turn threshold (degrees). |
| Outputs | New navigation-segment identifier channel and segmentation provenance. |
| When to use | After clock/coordinate validation, split interrupted tracks before QC and line-based corrections. |
| Risk or common error | Navigation segments describe continuity only; they must not be promoted automatically to accepted tie/control lines. |

### Channel calculator…

Evaluates a restricted mathematical expression on channel arrays across the whole database and publishes a new versioned channel.

| Field | Details |
|---|---|
| Location | Survey databases > Channel > Calculate… |
| Inputs | Database, named channel versions and expression; output unit declared for the computed quantity. |
| Outputs | New calculated channel in the declared units, with formula and input-version provenance. |
| When to use | After checking source-channel units, calculate a derived quantity before binding it to a recipe. |
| Risk or common error | View filters do not limit the calculation; division by small values and incompatible units need explicit handling. |

### Clip database by polygon…

Publishes a derived database containing rows inside or on the boundary of a valid polygon, keeping all channels aligned.

| Field | Details |
|---|---|
| Location | Survey databases > Database > Clip database by polygon… |
| Inputs | Database, coordinate channels/CRS and valid clipping polygon. |
| Outputs | New clipped database with retained rows and all channel units preserved. |
| When to use | After defining the area of interest and CRS, clip the database before regional QC or gridding. |
| Risk or common error | A polygon in the wrong CRS selects the wrong observations; clipping the database changes coverage, not just the view. |

### Combine channels

Combines explicitly bound channel versions with a restricted formula inside the connected job. Subtracting a base channel warns about a relocated station and offers one reference per station.

| Field | Details |
|---|---|
| Location | Tools > Connected survey job… > Combine channels |
| Inputs | Bound channel aliases, mathematical expression and declared output unit. |
| Outputs | New row-aligned formula channel with expression and binding provenance. |
| When to use | After choosing compatible input versions or earlier-step outputs, compute the combination before downstream corrections. |
| Risk or common error | Formula aliases must bind the intended versions; subtracting channels with different physical units yields meaningless values. |

### Connected survey workspace job

Executes a reviewed workspace recipe with pinned channel versions and explicit references to earlier steps, preserving prior runs.

| Field | Details |
|---|---|
| Location | Processing > TerraWorkbench > Survey data preparation > Connected survey workspace job |
| Inputs | Survey workspace folder and saved reviewed recipe with versioned channel bindings. |
| Outputs | Recorded job, provenance, new channel versions and any grid/model artifacts requested by the recipe. |
| When to use | After reviewing roles, parameters and input versions in the workspace editor, run the chain before accepting its derived channels. |
| Risk or common error | A recipe reproduces its declared inputs; it cannot repair incorrect roles, units or calibration choices made during review. |

### Graph editor…

Opens the visual editor for connecting Core operations and running portable JSON recipes.

| Field | Details |
|---|---|
| Location | Raster > TerraWorkbench > Graph editor… |
| Inputs | Linked QGIS raster bands, survey channel versions, optional NPZ arrays and operation parameters. |
| Outputs | Workflow manifests and results, a snapshot of linked inputs, and optional GeoTIFF layers. |
| When to use | Use to chain Core operations and inspect their intermediate outputs. |
| Risk or common error | Check input units and NoData, and verify the spatial meaning of grids before loading them as map layers. |

### Join adjacent lines…

Relabels selected complete adjacent acquisition runs as one line without reordering observations.

| Field | Details |
|---|---|
| Location | Survey databases > Line > Join adjacent lines… |
| Inputs | Database line channel, selected adjacent runs and target line identifier. |
| Outputs | New versioned line-identifier channel; field channels remain row-aligned. |
| When to use | After reviewing navigation continuity, join adjacent runs before line statistics or leveling. |
| Risk or common error | Shared identifiers do not prove continuity; joining physically unrelated runs makes later line corrections misleading. |

### Line distance and speed…

Computes cumulative distance separately within each contiguous run and optionally speed and grid azimuth from projected coordinates and time.

| Field | Details |
|---|---|
| Location | Survey databases > Line > Line distance and speed… |
| Inputs | Line IDs, projected x/y with CRS length conversion, optional continuous time (s). |
| Outputs | Versioned distance (m), optional speed (m/s) and grid azimuth (degrees) channels. |
| When to use | After coordinate/time QC, derive along-line geometry before resampling or selecting speed thresholds. |
| Risk or common error | Repeated line IDs across gaps do not form one continuous track; nonmonotonic time invalidates speed estimates. |

### Normalize acquisition clock

Normalizes the declared acquisition clock scale and unit to a continuous seconds channel in a version-pinned recipe.

| Field | Details |
|---|---|
| Location | Tools > Connected survey job… > Normalize acquisition clock |
| Inputs | Versioned time channel, declared scale/unit and date channel when required. |
| Outputs | New normalized seconds channel (s), with clock settings recorded. |
| When to use | Before synchronization or time-based corrections, declare clock scale/date and normalize it for subsequent steps. |
| Risk or common error | Seconds of day, UTC and GPS time are not interchangeable; normalization cannot infer a missing date or time scale. |

### Renumber lines…

Assigns sequential line identifiers using the chosen prefix, start and increment, retaining line-type metadata.

| Field | Details |
|---|---|
| Location | Survey databases > Line > Renumber lines… |
| Inputs | Database line channel, prefix, initial number and increment. |
| Outputs | Derived database with renumbered lines and preserved field units and line-type metadata. |
| When to use | After importing inconsistent line labels, renumber before selecting traverse and control lines for a recipe. |
| Risk or common error | Renumbering changes labels rather than navigation geometry; review downstream selections that refer to old identifiers. |

### Resample whole database…

Resamples all database channels onto a regular distance or time axis within contiguous acquisition runs.

| Field | Details |
|---|---|
| Location | Survey databases > Database > Resample whole database… |
| Inputs | Database, lines, projected x/y, optional time, distance step (m) or time step (s), gap settings. |
| Outputs | New resampled database with aligned channels and declared sampling axis. |
| When to use | After resolving gaps and coordinate/time units, regularize sampling before profile comparison or filtering. |
| Risk or common error | Interpolation creates derived samples, not new measurements; oversized steps lose detail and gaps must remain separate. |

### Reverse line direction…

Reverses selected contiguous runs in a derived database, moving times and every channel with their original rows.

| Field | Details |
|---|---|
| Location | Survey databases > Line > Reverse line direction… |
| Inputs | Database, line identifiers and selected runs to reverse. |
| Outputs | New database with reversed selected runs and all channel values/units preserved. |
| When to use | After confirming the intended profile direction, reverse selected lines before consistent profile display. |
| Risk or common error | Reversal changes row order, not measurement timestamps; algorithms requiring increasing time need a separate review. |

### Split lines…

Creates sequential line IDs when accumulated distance or heading change reaches the selected split threshold, preserving rows.

| Field | Details |
|---|---|
| Location | Survey databases > Line > Split lines… |
| Inputs | Database line channel, projected x/y, distance threshold (m) and turn threshold (degrees). |
| Outputs | New versioned line channel identifying split runs; original measurements unchanged. |
| When to use | After navigation review, separate turns or long traverses before per-line QC and leveling. |
| Risk or common error | Distance splits use projected geometry; too small a distance or turn threshold fragments genuine continuous profiles. |

### Survey properties

Inspect the imported survey snapshot: source filename, CRS, line counts, metric coverage and current channel null counts.

| Field | Details |
|---|---|
| Location | Database > Survey properties… |
| Inputs | One survey database; assigned X/Y/line roles and CRS for metric geometry; a seconds clock for temporal intervals. |
| Outputs | Read-only summary, clipboard JSON, JSON file and channel CSV; no channel is published. |
| When to use | Immediately after importing, check the coordinate system, flight/control counts, coverage and missing observations before corrections. |
| Risk or common error | Spacing and boundary are map estimates; geographic coordinates use a local metric projection. Unknown clocks remain unavailable; view filters do not restrict this inventory. |

### TerraWorkbench Dependencies…

Checks optional Python package availability in the active QGIS environment and exposes dependency management.

| Field | Details |
|---|---|
| Location | Raster > TerraWorkbench > TerraWorkbench Dependencies… |
| Inputs | Active QGIS Python environment and the selected optional dependency group. |
| Outputs | Dependency status/diagnostic display and the requested installation-management outcome. |
| When to use | Before selecting an optional backend, inspect its availability here and then return to the corresponding tool. |
| Risk or common error | A package installed in another Python environment may still be unavailable to QGIS; availability does not validate numerical results. |

### TerraWorkbench Knowledge Base

Opens searchable method explanations, equations, parameter notes and references in the knowledge base.

| Field | Details |
|---|---|
| Location | Raster > TerraWorkbench > TerraWorkbench Knowledge Base |
| Inputs | Search terms or a selected scientific-method topic; no field grid required. |
| Outputs | Knowledge-base text, equations and source-reference views; no numerical data product. |
| When to use | Before configuring an unfamiliar method, inspect its assumptions here and return to the processing tool with explicit units. |
| Risk or common error | A handbook explanation does not check the loaded dataset or select valid calibration parameters automatically. |

### TerraWorkbench — Geophysical processes…

Opens the geophysical process centre to choose and configure a registered Core operation.

| Field | Details |
|---|---|
| Location | Raster > TerraWorkbench > TerraWorkbench — Geophysical processes… |
| Inputs | Chosen Core process, input files/channels and that process’s declared parameters. |
| Outputs | Process-specific outputs and execution information shown by the process centre. |
| When to use | After identifying the data type and physical question, inspect the process contract before running the selected operation. |
| Risk or common error | Similar process names may require different geometry and units; parameter acceptance alone does not establish scientific suitability. |

### TerraWorkbench — Survey databases…

Opens the survey workspace to import observations, assign channel roles and manage immutable derived versions.

| Field | Details |
|---|---|
| Location | Raster > TerraWorkbench > TerraWorkbench — Survey databases… |
| Inputs | Survey files or an existing workspace with channel metadata and versions. |
| Outputs | Workspace databases, assigned roles, version selections and saved recipe definitions. |
| When to use | At project start, organize databases and declare coordinates/time/field roles before building a connected recipe. |
| Risk or common error | Role assignment does not convert unknown units or resolve ambiguous clocks; review import metadata before processing. |

## 2. Quality control

![Quality control](../images/en-stage-02.png)

### 05 Radiometric channel quality report

Summarizes finite, missing and below-minimum values plus distribution statistics for one radiometric raster channel.

| Field | Details |
|---|---|
| Location | Processing > TerraWorkbench > Gamma-ray spectrometry > 05 Radiometric channel quality report |
| Inputs | Radiometric raster band in declared channel units and expected physical minimum. |
| Outputs | JSON: channel-quality counts and statistics in input units. |
| When to use | After import or calibration, identify invalid radiometric ranges before ratio and ternary products. |
| Risk or common error | A statistical QC report does not verify detector calibration or secular equilibrium of uranium/thorium chains. |

### Automatic channel-lag estimation

Searches a configurable time-lag range and maximizes absolute Pearson correlation between a delayed response channel and a reference channel. Positive lag means the response occurs late; tw_timecor equals original time minus lag.

| Field | Details |
|---|---|
| Location | Processing > TerraWorkbench > Survey data preparation > Automatic channel-lag estimation |
| Inputs | Ordered points, time (s), delayed and reference channels, maximum lag and search step (s). |
| Outputs | Points with estimated lag and corrected time (s); lag–correlation curve. |
| When to use | After synchronizing continuous clocks, estimate response delay before applying the signed lag correction to survey lines. |
| Risk or common error | Absolute correlation can select an anticorrelated or repetitive match; inspect the lag curve and the time-minus-lag convention. |

### Drape and terrain-clearance QC against DEM

Samples a terrain DEM at every survey point, computes platform altitude minus terrain elevation, and reports target-clearance residuals plus configurable minimum/maximum flags. Horizontal CRS transformation is automatic.

| Field | Details |
|---|---|
| Location | Processing > TerraWorkbench > Survey data preparation > Drape and terrain-clearance QC against DEM |
| Inputs | Survey points with platform altitude (m), DEM (m), target clearance, tolerance and minimum/maximum limits (m). |
| Outputs | Points with DEM clearance, target residual (m) and QC flags; drape summary. |
| When to use | After importing platform altitude, compare terrain clearance with the flight target before height-dependent corrections. |
| Risk or common error | Horizontal CRS conversion does not reconcile vertical datums; mismatched platform and DEM heights create false clearance failures. |

### Flight QC

Computes row-aligned navigation speed, grid azimuth and quality flags within the connected recipe without discarding observations.

| Field | Details |
|---|---|
| Location | Tools > Connected survey job… > Flight QC |
| Inputs | Versioned field, x/y (m), normalized time (s), segment/group and configured QC limits. |
| Outputs | Flags (dimensionless), speed (m/s) and grid azimuth (degrees) channels. |
| When to use | After clock normalization and segmentation, inspect recipe QC before choosing correction inputs. |
| Risk or common error | The recipe reports grid azimuth whereas Processing flight QC reports true-north azimuth; they differ by meridian convergence. |

### Flight-line QC — navigation, clearance and channel rate

Audits ordered flight-line points without deleting observations. It appends time interval, spacing, speed, true-north azimuth, heading change, channel change rate, a bit-mask and pass flag, plus a per-line summary table.

| Field | Details |
|---|---|
| Location | Processing > TerraWorkbench > Survey data preparation > Flight-line QC — navigation, clearance and channel rate |
| Inputs | Ordered points, continuous time (s), lines, value (U), optional clearance (m), speed/spacing/turn/rate thresholds. |
| Outputs | Points with intervals, spacing (m), speed (m/s), true-north azimuth, value rate and flags; per-line summary. |
| When to use | After assigning time and line roles, locate navigation gaps, turns and channel-rate excursions before correction and leveling. |
| Risk or common error | QC flags follow configured limits and do not delete bad samples; unsorted rows can produce false speed or heading failures. |

### Flight-line spacing and missing-line QC

Compares neighbouring traverse-line spacing with the declared expected separation and flags possible missing lines.

| Field | Details |
|---|---|
| Location | Processing > TerraWorkbench > Survey data preparation > Flight-line spacing and missing-line QC |
| Inputs | Survey point layer, line identifiers, expected spacing (m) and spacing tolerance. |
| Outputs | Line-spacing QC table with measured separations (m) and missing-line indicators. |
| When to use | After flight-line QC, check coverage gaps before selecting gridding cell size and interpolation limits. |
| Risk or common error | Tie lines, curved tracks or incorrect line labels can mimic a missing traverse; inspect flagged gaps on the map. |

### Magnetic base-station QC

Audits magnetic base-station samples for invalid/reversed time, gaps, robust local spikes, field-change rate and whole-record linear drift. It can unwrap seconds-of-day across midnight.

| Field | Details |
|---|---|
| Location | Processing > TerraWorkbench > Survey data preparation > Magnetic base-station QC |
| Inputs | Base observations: time (s), magnetic field (nT), gap/rate/drift thresholds and robust spike window. |
| Outputs | Base points with QC flags and a summary of gaps, spikes and drift. |
| When to use | Before diurnal correction, check whether the magnetic base record covers flight times without spikes or gaps. |
| Risk or common error | Unwrapping midnight cannot repair an incorrect date or clock scale; whole-record drift is not a local activity measure. |

### Open survey profiles

Opens the Profiles panel. Use Pick on map inside the panel to inspect a line at a map position.

| Field | Details |
|---|---|
| Location | Raster > TerraWorkbench > Open survey profiles |
| Inputs | Active survey database, last used database or first available database. |
| Outputs | Profile view for the selected survey line, with channel values in stored units and linked map position. |
| When to use | After publishing workspace survey layers, select a line or a nearby observation to inspect channel changes before line QC decisions. |
| Risk or common error | Only layers linked to a survey workspace supply the required database context; this action does not sample an arbitrary drawn raster transect. |

### Radiometry channel QC

Flags invalid spectral windows, live time and auxiliary observations.

| Field | Details |
|---|---|
| Location | Tools > Connected survey job… > Radiometry channel QC |
| Inputs | Raw K, U and Th rates, optional cosmic, upward, total and radon channels, and live time in ms. |
| Outputs | Aligned windows and QC bitmask. |
| When to use | Review airborne gamma inputs before applying corrections. |
| Risk or common error | Bind only channels that apply to the acquisition. Inapplicable blanks can remove valid rows. |

### Repeat-line QC and median offset correction

Compares repeated survey lines by nearest-reference matches inside a user-defined distance. The line with most valid samples in each repeat group is the reference.

| Field | Details |
|---|---|
| Location | Processing > TerraWorkbench > Survey data preparation > Repeat-line QC and median offset correction |
| Inputs | Points with field (U), line IDs and repeat groups, maximum match distance (m), optional offset correction. |
| Outputs | Repeat comparison points (U) and per-group QC summary with median offsets. |
| When to use | After initial corrections, compare repeated traverses for reproducibility before accepting line offsets or gridding. |
| Risk or common error | Nearest spatial matches may compare different parts of an anomaly; a median offset cannot correct time-varying errors. |

### Statistics by line…

Computes exact per-line counts, missing values, extrema, mean and population standard deviation over the whole database.

| Field | Details |
|---|---|
| Location | Survey databases > Line > Statistics by line… |
| Inputs | Database, numeric channel (declared units) and line-identifier channel. |
| Outputs | Per-line statistics table; extrema/mean/deviation in channel units and counts dimensionless. |
| When to use | After import or correction, compare line distributions before choosing outlier or leveling thresholds. |
| Risk or common error | Grouping follows exact line ID rather than contiguous runs; population standard deviation is not uncertainty of the mean. |

### Survey QC

Measures spacing relative to clearance, terrain alignment by direction and opposite-direction differences by sector. Also evaluates withheld lines, differences on a common grid and a flight-aligned review.

| Field | Details |
|---|---|
| Location | Connected survey job or guided chain > Survey QC. Survey DEM and Copernicus check. |
| Inputs | Ordered traverses in a projected metre CRS, confirmed radar/laser or declared elevation model as applicable, and selected magnetic channels in nT. Grid checks use declared JSON settings and optionally NPZ arrays or local GeoTIFFs. |
| Outputs | Inline and saved diagnostics with measured scales and missing inputs, plus an optional station ratio map. Grid checks add shared-support residuals, difference and disagreement maps, and three aligned review panels. |
| When to use | Review acquisition and compare stages before choosing a processing action. |
| Risk or common error | Confirm that radar/laser measures ground clearance. Terrain fitting can be inconclusive. |

## 3. Corrections: diurnal, IGRF, lag and height

![Corrections: diurnal, IGRF, lag and height](../images/en-stage-03.png)

### 01 Normal gravity — GRS80 latitude field

Evaluates the Somigliana GRS80 normal-gravity formula at each raster-cell latitude on the reference ellipsoid.

| Field | Details |
|---|---|
| Numerical domain | PHYSICAL MODEL / SPATIAL GRID |
| Location | Processing > TerraWorkbench > Gravity corrections and anomalies > 01 Normal gravity — GRS80 latitude field. TerraWorkbench Workflow > 01 Normal gravity — GRS80 latitude field |
| Inputs | Georeferenced input raster defining the output lattice and geographic latitudes. |
| Outputs | GeoTIFF: GRS80 normal gravity (mGal). |
| When to use | After validating the raster CRS, create the latitude field before reducing observed gravity. |
| Risk or common error | GRS80 surface gravity is not a height-corrected normal field; treating it as sensor-height gravity double-counts or omits height terms. |

### 02 Latitude reduction — Gravity minus ellipsoidal GRS80

Subtracts GRS80 normal gravity evaluated on the reference ellipsoid at each cell latitude. The operation applies no height reduction.

| Field | Details |
|---|---|
| Numerical domain | PHYSICAL MODEL / SPATIAL GRID |
| Location | Processing > TerraWorkbench > Gravity corrections and anomalies > 02 Latitude reduction — Gravity minus ellipsoidal GRS80. TerraWorkbench Workflow > 02 Latitude reduction — Gravity minus ellipsoidal GRS80 |
| Inputs | Observed-gravity grid (mGal), georeferencing convertible to geographic latitude. |
| Outputs | GeoTIFF: observed gravity minus ellipsoidal normal gravity (mGal). |
| When to use | After checking geographic positions, remove latitude variation before applying height and mass reductions. |
| Risk or common error | Normal gravity is evaluated on the reference ellipsoid, not at sensor height; this result still needs height treatment. This difference lacks the normal-gravity evaluation at observation height required for a gravity disturbance at that height. |

### 03 Free-air correction

Calculates FAC = vertical_gradient × geometric height. Input height is metres and output is mGal; the default gradient is 0.3086 mGal/m.

| Field | Details |
|---|---|
| Numerical domain | PHYSICAL MODEL / SPATIAL GRID |
| Location | Processing > TerraWorkbench > Gravity corrections and anomalies > 03 Free-air correction. TerraWorkbench Workflow > 03 Free-air correction |
| Inputs | Geometric height grid (m), vertical gradient (default 0.3086 mGal/m). |
| Outputs | GeoTIFF: additive free-air correction (mGal). |
| When to use | After fixing the height datum, calculate the free-air term before adding it to latitude-reduced gravity. |
| Risk or common error | Using height in kilometres or mixing geometric and orthometric heights biases this linear term. |

### 03 Terrestrial absorbed dose rate

Forms terrestrial absorbed dose rate as a weighted sum of calibrated K, eU and eTh concentrations.

| Field | Details |
|---|---|
| Location | Processing > TerraWorkbench > Gamma-ray spectrometry > 03 Terrestrial absorbed dose rate |
| Inputs | Aligned K (%), eU (ppm), eTh (ppm) grids and dose coefficients. |
| Outputs | GeoTIFF: terrestrial absorbed dose rate (nGy/h). |
| When to use | After concentration calibration and unit checks, estimate terrestrial dose before mapping its spatial variation. |
| Risk or common error | The result is terrestrial absorbed dose, not personal effective dose; incompatible concentration units invalidate coefficients. |

### 04 Free-air anomaly — observed gravity + elevation

Subtracts GRS80 normal gravity from observed gravity and adds the linear free-air height term.

| Field | Details |
|---|---|
| Location | Processing > TerraWorkbench > Gravity corrections and anomalies > 04 Free-air anomaly — observed gravity + elevation |
| Inputs | Observed-gravity raster (mGal), geometric height raster (m), free-air gradient (mGal/m). |
| Outputs | GeoTIFF: free-air anomaly (mGal). |
| When to use | After latitude and height QC, form free-air anomaly before subtracting Bouguer mass attraction. |
| Risk or common error | The linear height approximation does not remove topographic mass and must use the declared geometric height reference. |

### 05 Earth curvature correction — Bullard B

Lambert/Bullard-B spherical-cap correction for non-negative land elevation. The polynomial is density-scaled from 2670 kg/m³.

| Field | Details |
|---|---|
| Numerical domain | PHYSICAL MODEL / SPATIAL GRID |
| Location | Processing > TerraWorkbench > Gravity corrections and anomalies > 05 Earth curvature correction — Bullard B. TerraWorkbench Workflow > 05 Earth curvature correction — Bullard B |
| Inputs | Land elevation grid (m), crust density (kg/m³). |
| Outputs | GeoTIFF: Bullard B curvature term (mGal). |
| When to use | After defining land elevations and density, compute Bullard B before assembling complete Bouguer. |
| Risk or common error | This Lambert polynomial uses nonnegative land elevation; applying it offshore violates the implemented convention. |

### 06 Simple Bouguer anomaly

Forms simple Bouguer anomaly as observed minus normal gravity plus free-air correction minus infinite-slab attraction.

| Field | Details |
|---|---|
| Location | Processing > TerraWorkbench > Gravity corrections and anomalies > 06 Simple Bouguer anomaly |
| Inputs | Observed-gravity grid (mGal), aligned elevation (m), density and free-air gradient. |
| Outputs | GeoTIFF: simple Bouguer anomaly (mGal). |
| When to use | After checking elevation and density, calculate simple Bouguer before adding terrain and curvature effects. |
| Risk or common error | Simple Bouguer still contains relief effects; it must not be labelled complete Bouguer in rugged terrain. |

### 07 Raw counts — dead-time correction

Applies the non-paralyzable detector correction n / (1 - n tau) to count rate n.

| Field | Details |
|---|---|
| Numerical domain | SPATIAL / CELLWISE GRID |
| Location | Processing > TerraWorkbench > Gamma-ray spectrometry > 07 Raw counts — dead-time correction. TerraWorkbench Workflow > 07 Raw counts — dead-time correction |
| Inputs | Raw count-rate grid n (cps), detector dead time tau (s). |
| Outputs | GeoTIFF: dead-time-corrected count rate (cps). |
| When to use | At the start of raw-count reduction, correct dead time before subtracting backgrounds. |
| Risk or common error | Near n tau = 1 the correction is unstable; the detector dead time is in seconds, not microseconds. |

### 07 Terrain correction — DEM prisms

Computes the difference between the infinite Bouguer plate and the exact rectangular-prism attraction of the supplied projected DEM, evaluated just above each cell. Output is the terrain term added to the simple Bouguer anomaly.

| Field | Details |
|---|---|
| Numerical domain | PHYSICAL MODEL / SPATIAL GRID |
| Location | Processing > TerraWorkbench > Gravity corrections and anomalies > 07 Terrain correction — DEM prisms. TerraWorkbench Workflow > 07 Terrain correction — DEM prisms |
| Inputs | Projected DEM and observation geometry (m), crust/water densities and clearance. |
| Outputs | GeoTIFF: terrain correction to add to simple Bouguer (mGal). |
| When to use | After preparing a projected DEM and density, calculate the terrain term before assembling complete Bouguer. |
| Risk or common error | Finite DEM extent, receiver clearance and prism discretization affect the terrain term; a truncated DEM omits distant relief. |

### 08 Complete Bouguer anomaly — land

Forms the land complete Bouguer anomaly as observed - GRS80 normal + free-air - Bouguer plate + terrain - Bullard B. Inputs must be aligned rasters.

| Field | Details |
|---|---|
| Location | Processing > TerraWorkbench > Gravity corrections and anomalies > 08 Complete Bouguer anomaly — land |
| Inputs | Aligned observed-gravity grid (mGal), elevations/DEM (m), density and terrain/curvature settings. |
| Outputs | GeoTIFF: complete land Bouguer anomaly (mGal). |
| When to use | After checking normal, free-air, slab, terrain and curvature terms, assemble the land anomaly before regional analysis. |
| Risk or common error | A sign error in terrain or Bullard B changes complete Bouguer systematically; incomplete DEM coverage remains a limitation. |

### 08 Raw counts — aircraft, cosmic and radon background

Subtracts explicit aircraft, cosmic and atmospheric/radon backgrounds from raw count rates.

| Field | Details |
|---|---|
| Numerical domain | SPATIAL / CELLWISE GRID |
| Location | Processing > TerraWorkbench > Gamma-ray spectrometry > 08 Raw counts — aircraft, cosmic and radon background. TerraWorkbench Workflow > 08 Raw counts — aircraft, cosmic and radon background |
| Inputs | Raw-window grid (cps), aircraft background and cosmic/radon terms (cps). |
| Outputs | GeoTIFF: background-subtracted window rate (cps). |
| When to use | After dead-time correction, remove non-terrestrial counts before spectral stripping and sensitivity calibration. |
| Risk or common error | Background coefficients must come from survey calibration; over-subtraction creates negative terrestrial rates. |

### 09 Airy isostatic Moho depth

Predicts depth-positive Moho as reference depth plus elevation multiplied by crust density divided by the mantle–crust density contrast. This local Airy model uses a single signed elevation grid.

| Field | Details |
|---|---|
| Numerical domain | PHYSICAL MODEL / SPATIAL GRID |
| Location | Processing > TerraWorkbench > Gravity corrections and anomalies > 09 Airy isostatic Moho depth. TerraWorkbench Workflow > 09 Airy isostatic Moho depth |
| Inputs | Topographic/basement grid (m), reference Moho depth (m), crust and mantle densities (kg/m³). |
| Outputs | GeoTIFF: Airy Moho depth (m). |
| When to use | After defining densities and regional loading, construct the Airy interface before calculating root gravity. |
| Risk or common error | Supply metres and a positive mantle–crust density contrast. This entry applies no separate water-load or flexural model. Treat the output as a local-compensation estimate. |

### 09 Raw counts — height attenuation correction

Normalizes count rate to a reference terrain clearance using exponential attenuation with the supplied channel coefficient.

| Field | Details |
|---|---|
| Location | Processing > TerraWorkbench > Gamma-ray spectrometry > 09 Raw counts — height attenuation correction |
| Inputs | Count-rate grid (cps), aligned clearance grid (m), reference clearance (m), attenuation coefficient (1/m). |
| Outputs | GeoTIFF: count rate normalized to reference clearance (cps). |
| When to use | After background/stripping corrections, compensate clearance changes before converting count rates to concentrations. |
| Risk or common error | Clearance is height above terrain, not ellipsoidal altitude; an incorrect attenuation coefficient amplifies height artifacts. |

### 10 Airy isostatic residual anomaly

Subtracts finite Cartesian Airy root gravity from Bouguer. Observation heights must align with Bouguer; the independent regional basement may be larger and coarser in the same metric CRS.

| Field | Details |
|---|---|
| Location | Processing > TerraWorkbench > Gravity corrections and anomalies > 10 Airy isostatic residual anomaly |
| Inputs | Bouguer grid (mGal), observation heights and regional basement/water grids (m), crust/mantle/water densities. |
| Outputs | GeoTIFF: finite-root Airy isostatic residual (mGal). |
| When to use | After complete Bouguer reduction and an Airy model, inspect finite-root regional support before interpreting isostatic residuals. |
| Risk or common error | Finite regional extent omits external root attraction; Bouguer and observation heights must share the same vertical reference. |

### 10 Corrected counts — sensitivity calibration

Subtracts the calibration offset from corrected count rate and divides by survey sensitivity to obtain concentration.

| Field | Details |
|---|---|
| Numerical domain | SPATIAL / CELLWISE GRID |
| Location | Processing > TerraWorkbench > Gamma-ray spectrometry > 10 Corrected counts — sensitivity calibration. TerraWorkbench Workflow > 10 Corrected counts — sensitivity calibration |
| Inputs | Corrected channel grid (cps), offset (cps), sensitivity (cps per % K or per ppm eU/eTh). |
| Outputs | GeoTIFF: calibrated concentration (% K or ppm eU/eTh). |
| When to use | After dead-time, background, stripping and height corrections, convert cps before quantitative K/eU/eTh products. |
| Risk or common error | Sensitivity belongs to a detector, channel and calibration geometry; the default value does not certify concentration units. |

### 11 Airy isostatic residual (periodic FFT)

Parker-series Airy root gravity on a constant observation plane. The complete regional load grid repeats periodically, including its mean; no fitted offset or gap filling is used.

| Field | Details |
|---|---|
| Location | Processing > TerraWorkbench > Gravity corrections and anomalies > 11 Airy isostatic residual (periodic FFT) |
| Inputs | Bouguer grid (mGal), complete regional basement/water grids (m), constant observation plane and Airy densities. |
| Outputs | GeoTIFF: periodic Airy isostatic residual (mGal). |
| When to use | After preparing a complete regional Airy grid, compare periodic-root gravity with Bouguer before choosing an isostatic residual model. |
| Risk or common error | Periodic repetition, including the mean load, differs from finite roots; the Parker series requires its convergence checks. |

### 11 Raw windows — calibrated spectral stripping

Solves the supplied 3×3 window-response system to remove K/U/Th spectral cross-talk.

| Field | Details |
|---|---|
| Location | Processing > TerraWorkbench > Gamma-ray spectrometry > 11 Raw windows — calibrated spectral stripping |
| Inputs | Three aligned K/U/Th window-rate grids (cps), six cross-response coefficients. |
| Outputs | One three-band GeoTIFF: stripped K/U/Th window rates (cps). |
| When to use | After dead-time and background correction, strip overlapping windows before height and sensitivity conversion. |
| Risk or common error | An ill-conditioned or wrongly ordered response matrix amplifies noise and mixes elemental channels. |

### Aircraft and cosmic background

Subtracts the calibrated aircraft intercept and cosmic-window response.

| Field | Details |
|---|---|
| Location | Tools > Connected survey job… > Aircraft and cosmic background |
| Inputs | Live-time-corrected windows, cosmic monitor and each detector offset and slope. |
| Outputs | Elemental and selected total and upward rates after background removal. |
| When to use | Run before isolating the atmospheric radon response. |
| Risk or common error | Keep lines in acquisition order and set an appropriate clock gap for the Hann filter. |

### Apply UAV sensor models

Applies accepted immutable UAV compensation models separately to each sensor/date group and records the removed platform contribution.

| Field | Details |
|---|---|
| Location | Tools > Connected survey job… > Apply UAV sensor models |
| Inputs | Versioned total/vector magnetic channels, time, sensor/date assignments and accepted compensation model references. |
| Outputs | Compensated field and removed-interference channels (nT), with model provenance. |
| When to use | After mapping sensor and date and fitting a model from a calibration flight, or from production lines when no such flight exists, compensate aircraft interference before gradients or leveling. |
| Risk or common error | A model calibrated for one sensor/date is not transferable by name alone; unsupported groups must not inherit another sensor’s coefficients. |

### Atmospheric radon

Removes the atmospheric radon contribution estimated in the downward U window.

| Field | Details |
|---|---|
| Location | Tools > Connected survey job… > Atmospheric radon |
| Inputs | Background-corrected rates and a supplied proxy or a calibrated upward U window with ground leakage terms. |
| Outputs | Radon-subtracted rates and the downward U radon proxy in cps. |
| When to use | Apply before solving Compton overlap between windows. |
| Risk or common error | Choose filter lengths and constants for the detector and review output residuals. |

### Base, lag and heading

Applies the recipe’s reviewed base, signed-lag, heading and Hampel corrections with row-aligned component diagnostics.

| Field | Details |
|---|---|
| Location | Tools > Connected survey job… > Base, lag and heading |
| Inputs | Field (nT), time (s), line IDs, base/reference channels, a known lag with its supporting test, and reviewed calibration settings. |
| Outputs | Corrected field and lag/despike/base/heading/total correction channels (nT). |
| When to use | After normalized-clock and calibration review, correct the magnetic channel before IGRF removal or leveling as configured. |
| Risk or common error | A known lag applies to every row of the step. Nonzero heading requires a reviewed calibration. A visually improved result does not validate those coefficients. A base that moved by less than 100 nT raises no warning. |

### Bouguer slab correction (Bullard A)

Calculates the gravitational effect of topography using the infinite Bouguer plate approximation implemented by Harmonica. Input heights must be geometric heights in metres; output units are mGal.

| Field | Details |
|---|---|
| Numerical domain | PHYSICAL MODEL / SPATIAL GRID |
| Location | Processing > TerraWorkbench > Gravity corrections and anomalies > Bouguer slab correction (Bullard A). TerraWorkbench Workflow > Bouguer slab correction (Bullard A) |
| Inputs | Geometric height raster (m), crust and water densities (kg/m³). |
| Outputs | GeoTIFF: Bouguer slab attraction (mGal). |
| When to use | After free-air reduction, compute the slab term before simple Bouguer subtraction. |
| Risk or common error | The infinite-slab approximation ignores local relief; density and land/water height convention control the sign and magnitude. |

### Complete Bouguer from DEM

Combines the signed slab, finite-prism terrain term and Bullard B at land and coastal stations.

| Field | Details |
|---|---|
| Location | Tools > Connected survey job… > Complete Bouguer from DEM |
| Inputs | Free-air channel, projected stations and heights, local north-up DEM, density in kg/m³. Coastal mode uses positive-down depth and includes seabed elevations in the DEM. |
| Outputs | Complete anomaly, slab, terrain and curvature in mGal, with DEM SHA-256. |
| When to use | Reduce marine and dry stations in a coastal survey. |
| Risk or common error | Finite DEM extent and a vertical datum mismatch can bias the result. |

### Compton stripping

Solves the calibrated K/U/Th response matrix with optional height gradients.

| Field | Details |
|---|---|
| Location | Tools > Connected survey job… > Compton stripping |
| Inputs | Background-corrected windows, pad coefficients and optional terrain clearance. |
| Outputs | Separated K, U and Th rates in cps. |
| When to use | Run before exponential attenuation and concentration conversion. |
| Risk or common error | Check coefficient direction and conditioning. Height gradients use units per metre. |

### Concentrations and absorbed dose rate

Converts corrected counts to apparent concentrations and absorbed dose rates.

| Field | Details |
|---|---|
| Location | Tools > Connected survey job… > Concentrations and absorbed dose rate |
| Inputs | Corrected window rates at the calibration reference and detector sensitivities. |
| Outputs | K in %, eU and eTh in ppm and absorbed dose rates in nGy/h. |
| When to use | Reduce corrected cps before ratio or grid construction. |
| Risk or common error | Enter sensitivities for the detector at the same reference height. |

### Estimate Bouguer density

Fits an intercept and a Parasnis slab-density coefficient using weighted least squares.

| Field | Details |
|---|---|
| Location | Tools > Connected survey job… > Estimate Bouguer density |
| Inputs | Free-air anomaly, nonnegative ground height and gravity uncertainty. |
| Outputs | Density and conditional standard deviation (kg/m³), and residual in mGal. |
| When to use | Compare a trial reduction density using multiple elevations. |
| Risk or common error | Geology correlated with relief can bias the density. |

### Free-air gravity anomaly

Subtracts normal gravity and adds the linear height correction referenced to the declared datum.

| Field | Details |
|---|---|
| Location | Tools > Connected survey job… > Free-air gravity anomaly |
| Inputs | Absolute and normal gravity in mGal, observation height in m and vertical gradient in mGal/m. |
| Outputs | Free-air anomaly and the height term in mGal. |
| When to use | Obtain an anomaly for Bouguer reduction or map the free-air field. |
| Risk or common error | An incorrect height datum or relative input introduces a bias. |

### Gravity meter, drift, tide and Eötvös

Subtracts supplied or Longman 1959 tide and corrects instrument drift. Fits an anchored multibase network for stationary circuits or applies signed Eötvös on moving lines.

| Field | Details |
|---|---|
| Location | Tools > Connected survey job… > Gravity meter, drift, tide and Eötvös |
| Inputs | Calibrated readings and seconds. Select the tide source and drift mode. A network uses stations, circuits, fixed base values and reading errors. |
| Outputs | Corrected gravity and correction channels, plus residuals, outlier flags and station standard errors for a network. |
| When to use | Prepare the meter observations before free-air reduction. |
| Risk or common error | Single-base repeats bracket the survey. A multibase solution requires enough repeated stations and times to determine all slopes. |

### Live time / dead time

Normalizes all selected rates to live acquisition time.

| Field | Details |
|---|---|
| Location | Tools > Connected survey job… > Live time / dead time |
| Inputs | Interval-normalized window rates and measured live time, or detector total rate and dead time in seconds. |
| Outputs | Live-time-corrected rates in cps. |
| When to use | Run before estimating instrumental and atmospheric backgrounds. |
| Risk or common error | Use one correction model and check the detector total-rate convention. |

### Magnetic anomaly — remove IGRF-14 main field

Evaluates IGRF-14 independently at every valid survey point and subtracts its total intensity from the observed total magnetic field. Output components are east, north and positive-down in nT, with declination, inclination, total intensity and anomaly.

| Field | Details |
|---|---|
| Location | Processing > TerraWorkbench > Survey data preparation > Magnetic anomaly — remove IGRF-14 main field |
| Inputs | Survey points with total field (nT), ellipsoidal altitude (m), calendar date field or fixed date. |
| Outputs | Points with anomaly and IGRF east/north/down/total fields (nT), inclination and declination (degrees). |
| When to use | After confirming survey date and ellipsoidal altitude, remove the main magnetic field before leveling and magnetic transforms. |
| Risk or common error | IGRF models the main field, not diurnal variation or remanence; a wrong date or height datum biases the anomaly. |

### Magnetic line correction — base, lag, heading and despike

Corrects ordered magnetic lines before crossover leveling and gridding. A signed lag samples the input at time + lag; base-station variation is interpolated only inside its time coverage; heading uses explicit cosine/sine coefficients; Hampel despiking preserves the raw field.

| Field | Details |
|---|---|
| Location | Processing > TerraWorkbench > Survey data preparation > Magnetic line correction — base, lag, heading and despike |
| Inputs | Ordered line points with field (nT), time (s), base time/field, signed lag, heading coefficients and Hampel settings. |
| Outputs | Survey points with raw field, corrected magnetic channel and component diagnostics (nT). |
| When to use | After flight/base QC and lag estimation, correct magnetic acquisition effects before crossover leveling. |
| Risk or common error | Signed lag samples time plus lag, whereas the lag estimator reports corrected time as time minus lag; base correction requires overlapping clocks. |

### Marine and coastal Bouguer anomaly

Reduces station free-air anomaly to simple or complete coastal Bouguer.

| Field | Details |
|---|---|
| Location | Processing > TerraWorkbench > Survey data preparation > Marine and coastal Bouguer anomaly |
| Inputs | Free-air anomaly, water depth positive down, dry ground height and densities. Complete mode adds sensor height and a combined DEM. |
| Outputs | Station points with anomaly and signed corrections in mGal. |
| When to use | Reduce marine and dry stations in a coastal survey. |
| Risk or common error | Check mean sea level, bathymetry sign and coverage of the finite DEM. |

### Moving gravity correction — drift, tide field and Eötvös

Subtracts linear instrument drift and the supplied or Longman 1959 solid-Earth tide, then applies the selected Eötvös term.

| Field | Details |
|---|---|
| Location | Processing > TerraWorkbench > Survey data preparation > Moving gravity correction — drift, tide field and Eötvös |
| Inputs | Ordered points (mGal and seconds), line IDs, tide source, drift rate and Eötvös sign. Longman uses a zoned ISO 8601 clock origin, observation height and amplitude factor. |
| Outputs | Points with corrected mobile gravity and correction diagnostics (mGal). |
| When to use | After position and time checks, correct instrumental and tidal terms before gravity reduction and gridding. |
| Risk or common error | The tide contribution has the same downward sign as observed gravity. Review the time offset and Eötvös convention. |

### Normal gravity (GRS80)

Calculates the Somigliana normal field on the GRS80 ellipsoid using geodetic latitude.

| Field | Details |
|---|---|
| Location | Tools > Connected survey job… > Normal gravity (GRS80) |
| Inputs | Survey X and Y with the declared CRS. |
| Outputs | Normal gravity channel in mGal. |
| When to use | Prepare the reference field before reducing absolute gravity. |
| Risk or common error | A wrong CRS produces a latitude-dependent bias. |

### Radioelement ratios

Computes eU/eTh, eU/K and eTh/K using local denominators or accumulated samples.

| Field | Details |
|---|---|
| Location | Tools > Connected survey job… > Radioelement ratios |
| Inputs | Calibrated K, eU and eTh, thresholds and line identifiers for accumulation. Set sample thresholds per element in either mode. |
| Outputs | Three ratio channels and an optional window sample count. |
| When to use | Compare radioelement proportions where concentration support is sufficient. |
| Risk or common error | Low denominators or gaps reduce support. Review which ratio thresholds passed. |

### Radiometric despike — local median/MAD

Replaces outliers by the local median using a median absolute deviation rule on a square, reflected-edge window. Missing cells are temporarily filled with the global median for window statistics and masked in the result.

| Field | Details |
|---|---|
| Numerical domain | SPATIAL / LOCAL WINDOW |
| Location | Processing > TerraWorkbench > Gamma-ray spectrometry > Radiometric despike — local median/MAD. TerraWorkbench Workflow > Radiometric despike — local median/MAD |
| Inputs | Radiometric grid (channel units), neighbourhood radius (cells), MAD-sigma threshold. |
| Outputs | GeoTIFF: despiked radiometric channel in input units. |
| When to use | After radiometric QC flags spikes, test despiking before ratios and derivative-like enhancements. |
| Risk or common error | A real compact radiometric target can satisfy the outlier rule; compare the replaced cells with the original. |

### Radiometric survey correction — raw windows to K/eU/eTh

Applies total-count dead-time correction, explicit per-window background subtraction, calibrated 3x3 spectral stripping, optional terrain-clearance normalization and sensitivity conversion before gridding. Original fields are preserved and corrected cps, K (%), eU (ppm), eTh (ppm), dose and a validity flag are appended.

| Field | Details |
|---|---|
| Location | Processing > TerraWorkbench > Gamma-ray spectrometry > Radiometric survey correction — raw windows to K/eU/eTh |
| Inputs | Point K/U/Th and total rates (cps), clearance (m), dead time (s), backgrounds, response matrix, attenuation and sensitivities. |
| Outputs | Points with corrected cps, K (%), eU/eTh (ppm), dose (nGy/h) and validity flag; raw fields preserved. |
| When to use | After raw-window and clearance QC, execute the calibrated correction chain before gridding concentrations. |
| Risk or common error | Using per-window counts for total-count dead time, or reapplying corrections to calibrated concentrations, biases every channel. |

### Remove IGRF by date

Evaluates IGRF by survey date at each valid row position/height and subtracts main-field intensity in the connected recipe.

| Field | Details |
|---|---|
| Location | Tools > Connected survey job… > Remove IGRF by date |
| Inputs | Total field (nT), x/y with CRS, ellipsoidal height (m), survey date bindings/settings. |
| Outputs | Anomaly and removed main-field intensity channels (nT), with date/model provenance. |
| When to use | After clock/date and altitude review, form the magnetic anomaly before recipe leveling and gridding. |
| Risk or common error | A fixed date can misrepresent multi-date surveys; the recipe’s height reference must match IGRF input assumptions. |

### Remove sensor spikes

Detects short instrument spikes with the fourth difference. A second sensor on the same platform cancels most geology and guides the repair.

| Field | Details |
|---|---|
| Location | Tools > Connected survey job… > Remove sensor spikes |
| Inputs | Raw field (nT), optional second sensor (nT), time (s), line IDs, smallest fourth difference (nT), ratio to the local level, longest event (samples) and clock gap (s). |
| Outputs | Cleaned field and removed component (nT), and flags: 1 repaired, 2 review. |
| When to use | After flight QC and before compensation, once per sensor on the raw channel. |
| Risk or common error | With a single sensor, sharp shallow anomalies resemble spikes. Level shifts, long events and line ends keep their values and need review in the profile. |

### STP height and attenuation

Uses equivalent STP clearance for exponential normalization to the calibration reference.

| Field | Details |
|---|---|
| Location | Tools > Connected survey job… > STP height and attenuation |
| Inputs | Separated rates, terrain clearance, optional °C and kPa, and per-window attenuation magnitudes. |
| Outputs | Standardized rates and the STP clearance in metres. |
| When to use | Apply before sensitivity calibration. |
| Risk or common error | Use terrain clearance and respect the height range and terrain assumptions of the calibration. |

### Simple Bouguer anomaly

Subtracts the infinite-plate attraction from the free-air anomaly.

| Field | Details |
|---|---|
| Location | Tools > Connected survey job… > Simple Bouguer anomaly |
| Inputs | Free-air anomaly, ground height in m, and rock/water densities in kg/m³. Coastal mode also uses positive-down water depth in metres. |
| Outputs | Simple Bouguer anomaly and plate term in mGal. |
| When to use | Review the density-dependent reduction before optional terrain modelling. |
| Risk or common error | Strong local relief can dominate an infinite-plate reduction. |

### Synchronized sensor gradient

Computes the signed finite difference (B - A) divided by sensor separation along A→B, placing synchronized results on A rows without pairing across dates.

| Field | Details |
|---|---|
| Location | Tools > Connected survey job… > Synchronized sensor gradient |
| Inputs | Sensor field (nT), sensor IDs, synchronized time (s), x/y/height (m), metric CRS and minimum baseline. |
| Outputs | Gradient channel (nT/m) and baseline channel (m), aligned to sensor A rows. |
| When to use | After sensor clock alignment and platform compensation, derive the measured baseline gradient before interpreting small-scale magnetic changes. |
| Risk or common error | Reversing sensor order reverses gradient sign; a short or poorly known baseline magnifies position and field errors. |

## 4. Leveling and microleveling

![Leveling and microleveling](../images/en-stage-04.png)

### Crossover QC and tie-line leveling

Finds traverse/tie intersections, interpolates observations at each crossover, rejects robust MAD outliers, and solves zero-mean constant, linear or damped quadratic corrections for every connected line. Polynomial positions are normalized independently along each line; damping limits unsupported end-of-line swings.

| Field | Details |
|---|---|
| Location | Processing > TerraWorkbench > Survey data preparation > Crossover QC and tie-line leveling |
| Inputs | Ordered survey points, field channel (U), line/type identifiers, tie-line labels, MAD threshold and correction order 0–2. |
| Outputs | Leveled points (U), crossover QC points and per-line correction table. |
| When to use | After physical corrections, use traverse/tie intersections to reduce line offsets before gridding and any residual microleveling. |
| Risk or common error | Disconnected crossover networks lack a common datum; high-order fits can bend poorly constrained line ends despite damping. |

### Directional microleveling

In a connected survey job, review maximum correction in field units and the Gaussian smoothing width at half maximum along each flight line. The automatic cap uses the 75th percentile of absolute per-line median corrugations, bounded by the accepted crossover RMS when available. The proposed smoothing width is twice the traverse spacing, with 500 m as a fallback. The standalone raster tool uses the 75th percentile of absolute raster corrugation and takes an optional crossover RMS. Review the percentage clipped before smoothing, the mean-square energy removed in squared field units and any warning that peak correction exceeds the crossover RMS.

| Field | Details |
|---|---|
| Location | Processing > TerraWorkbench > Survey data preparation > Directional microleveling |
| Inputs | Preliminary field grid (U), flight azimuth, maximum cross-line and minimum along-line wavelengths. |
| Outputs | GeoTIFFs: microleveled field and estimated corrugation (U). |
| When to use | After crossover leveling and preliminary gridding, remove residual acquisition stripes before final derivative maps. |
| Risk or common error | Microleveling may erase geology parallel to flight lines; inspect the saved correction grid against independent controls. |

### Directional microleveling

Removes directional corrugation from an upstream recipe grid and subtracts the sampled correction from original point values. In a connected survey job, review maximum correction in field units and the Gaussian smoothing width at half maximum along each flight line. The automatic cap uses the 75th percentile of absolute per-line median corrugations, bounded by the accepted crossover RMS when available. The proposed smoothing width is twice the traverse spacing, with 500 m as a fallback. The standalone raster tool uses the 75th percentile of absolute raster corrugation and takes an optional crossover RMS. Review the percentage clipped before smoothing, the mean-square energy removed in squared field units and any warning that peak correction exceeds the crossover RMS.

| Field | Details |
|---|---|
| Location | Tools > Connected survey job… > Directional microleveling |
| Inputs | Upstream magnetic grid (nT), x/y (m), flight azimuth and directional wavelength settings. |
| Outputs | Microleveled grid artifact; aligned value and removed-component channels (nT). Compare correction RMS with crossover RMS and P95–P05 field amplitude. |
| When to use | After accepted-control leveling and preliminary recipe gridding, remove residual stripes before final magnetic filters. |
| Risk or common error | A small row residual does not prove safe microleveling; inspect the removed grid for flight-parallel geology. |

### Level accepted controls

Robust constant offsets, with optional variable magnetic leveling weighted by crossover uncertainty and validated on whole controls.

| Field | Details |
|---|---|
| Location | Tools > Connected survey job… > Level accepted controls |
| Inputs | Corrected field in nT, projected coordinates in metres, flight IDs and accepted-control mask. Variable mode also needs common-datum observation elevation in metres. |
| Outputs | Leveled field and point correction, reliable crossings, uncertainty, maximum correction and validation decision. The crossover table includes local gradient, height difference and survey-relative review criteria. |
| When to use | After magnetic corrections and explicit control acceptance, reduce crossover misties before connected gridding. |
| Risk or common error | Unconstrained rows are null rather than implicitly zero; inferred navigation segments do not constitute accepted control lines. |

## 5. Gridding

![Gridding](../images/en-stage-05.png)

### Grid survey points to GeoTIFF

Bidirectional gridding interpolates linearly along each flight profile. Natural cubic is the default across profiles for new bidirectional runs, with four working intervals per output cell and cubic resampling to the projected axes. It joins nearly collinear flight segments, while the gap limits and the coverage mask still govern support. Choose linear or PCHIP and one subdivision when replaying the corresponding historical settings. Leave the flight azimuth estimated or enter a surveyed grid azimuth. Optional detrending fits a plane, interpolates residuals and restores the plane.

| Field | Details |
|---|---|
| Location | Processing > TerraWorkbench > Survey data preparation > Grid survey points to GeoTIFF |
| Inputs | Survey points with numeric channel (U), projected CRS, cell size, interpolation method and coverage/gap settings. |
| Outputs | GeoTIFF: interpolated survey field (U), with declared coverage mask. |
| When to use | After corrections and leveling, choose a cell size supported by line/sample spacing before filtering the grid. |
| Risk or common error | Fine cells do not increase measured resolution; unlimited interpolation may fill unsurveyed gaps that later appear as valid FFT input. |

### Grid the full survey

Interpolates the selected survey channel on a regular metric lattice and publishes both grid artifacts and sampled row values. New bidirectional runs use a natural-cubic spline with four working subdivisions per cell.

| Field | Details |
|---|---|
| Location | Tools > Connected survey job… > Grid the full survey |
| Inputs | Versioned field (U), x/y (m), metric CRS, cell spacing and interpolation/coverage settings. The optional along-line filter requires line IDs, acquisition time in seconds and an odd sample width. |
| Outputs | GeoTIFF grid, internal grid artifact and row-aligned interpolated field (U). |
| When to use | After the recipe’s correction and leveling steps, grid the accepted field before microleveling or grid filtering. |
| Risk or common error | The recipe uses its declared coverage and optional sensor selection; fine spacing cannot recover unsampled geology. |

### Windowed sinc grid interpolation (Lanczos)

Resamples a regular grid with a windowed sin(x)/x interpolation kernel.

| Field | Details |
|---|---|
| Numerical domain | SPATIAL / INTERPOLATION |
| Location | Processing > TerraWorkbench > Survey data preparation > Windowed sinc grid interpolation (Lanczos). TerraWorkbench Workflow > Windowed sinc grid interpolation (Lanczos) |
| Inputs | Regular north-up projected raster (U), independent integer expansion factors X/Y and Lanczos support in lobes. |
| Outputs | GeoTIFF on a finer lattice with the same sample-centre endpoints and field unit U. Each output spacing is the corresponding input spacing divided by its expansion factor. |
| When to use | After choosing a common comparison lattice, resample a gridded product before overlay or grid arithmetic. |
| Risk or common error | Sinc interpolation can ring near abrupt steps and does not add independent spatial information. |

## 6. Filtering and enhancement

![Filtering and enhancement](../images/en-stage-06.png)

### 1VD — First vertical derivative

Differentiates the potential field along positive upward height by Fourier multiplication, with derivative order 1.

| Field | Details |
|---|---|
| Numerical domain | FREQUENCY / FOURIER |
| Location | Processing > TerraWorkbench > Derivatives and edge enhancement > 1VD — First vertical derivative. TerraWorkbench Workflow > 1VD — First vertical derivative |
| Inputs | Regular projected potential-field grid (U); spacing in metres. |
| Outputs | GeoTIFF in input units per CRS length unit (for example nT/m or mGal/m). |
| When to use | After gridding the potential field, examine changes along positive upward height before combining gradients or tracing contacts. |
| Risk or common error | Order 1 amplifies short wavelengths in the potential field; positive upward height is a grid coordinate, and edge derivatives require inspection. |

### 2VD — Second vertical derivative

Differentiates the potential field along positive upward height by Fourier multiplication, with derivative order 2.

| Field | Details |
|---|---|
| Numerical domain | FREQUENCY / FOURIER |
| Location | Processing > TerraWorkbench > Derivatives and edge enhancement > 2VD — Second vertical derivative. TerraWorkbench Workflow > 2VD — Second vertical derivative |
| Inputs | Regular projected potential-field grid (U); spacing in metres. |
| Outputs | GeoTIFF in input units per squared CRS length unit (for example nT/m² or mGal/m²). |
| When to use | After gridding the potential field, examine changes along positive upward height before combining gradients or tracing contacts. |
| Risk or common error | Order 2 amplifies short wavelengths in the potential field; positive upward height is a grid coordinate, and edge derivatives require inspection. |

### AGC — Automatic gain control (local RMS)

Rescales each cell by global RMS divided by local RMS, with an RMS floor and maximum gain; the mean is not removed.

| Field | Details |
|---|---|
| Numerical domain | SPATIAL / LOCAL WINDOW |
| Location | Processing > TerraWorkbench > Local statistics and gain > AGC — Automatic gain control (local RMS). TerraWorkbench Workflow > AGC — Automatic gain control (local RMS) |
| Inputs | Field grid (U), square window in pixels, RMS floor and gain limit. |
| Outputs | GeoTIFF: locally gain-controlled field (nominal U, amplitudes rescaled). |
| When to use | After preserving a quantitative field grid, enhance weak local anomalies for visual tracing before comparison with unscaled data. |
| Risk or common error | AGC destroys relative amplitudes between regions; its output must not be used as calibrated inversion data. |

### Apparent magnetic susceptibility (SI)

Inverts the induced finite-layer magnetic response as chi(k) = 2 exp(k h) T_RTP(k) / [F (1-exp(-k t))], with separate gain limits.

| Field | Details |
|---|---|
| Numerical domain | FREQUENCY / FOURIER |
| Location | Processing > TerraWorkbench > Magnetic field transformations > Apparent magnetic susceptibility (SI). TerraWorkbench Workflow > Apparent magnetic susceptibility (SI) |
| Inputs | Magnetic anomaly grid (nT), field F (nT), layer top h and thickness t (m), field angles and gain limits. |
| Outputs | GeoTIFF: zero-mean apparent susceptibility contrast (SI). |
| When to use | After anomaly correction and defining a flat layer depth and thickness, map apparent susceptibility before full 3D inversion. |
| Risk or common error | Unknown thickness, remanence and low inclination bias susceptibility; the zero-mean contrast is not absolute rock susceptibility. |

### Butterworth band-pass

Multiplies Butterworth high- and low-pass responses to retain wavelengths between two cutoffs, with order n controlling transition steepness.

| Field | Details |
|---|---|
| Numerical domain | FREQUENCY / FOURIER |
| Location | Processing > TerraWorkbench > Wavelength filters > Butterworth band-pass. TerraWorkbench Workflow > Butterworth band-pass |
| Inputs | Complete regular projected field grid (U); cutoff wavelengths in grid length units and order n. |
| Outputs | GeoTIFF: Butterworth bandpass field, same units U. |
| When to use | Isolate an intermediate anomaly scale after gridding, before comparing contact maps. |
| Risk or common error | Reversed wavelength cutoffs or excessive order distort the intended passband. |

### Butterworth high-pass

Attenuates wavelengths longer than the cutoff with a radial Butterworth response of order n.

| Field | Details |
|---|---|
| Numerical domain | FREQUENCY / FOURIER |
| Location | Processing > TerraWorkbench > Wavelength filters > Butterworth high-pass. TerraWorkbench Workflow > Butterworth high-pass |
| Inputs | Complete regular projected field grid (U); cutoff wavelengths in grid length units and order n. |
| Outputs | GeoTIFF: Butterworth high-pass field, same units U. |
| When to use | Remove broad regional variation after gridding, before inspecting shallow anomalies. |
| Risk or common error | The retained short wavelengths include acquisition noise; a sharper transition does not distinguish noise from geology. |

### Butterworth low-pass

Attenuates wavelengths shorter than the cutoff using a smooth radial Butterworth roll-off of order n.

| Field | Details |
|---|---|
| Numerical domain | FREQUENCY / FOURIER |
| Location | Processing > TerraWorkbench > Wavelength filters > Butterworth low-pass. TerraWorkbench Workflow > Butterworth low-pass |
| Inputs | Complete regular projected field grid (U); cutoff wavelengths in grid length units and order n. |
| Outputs | GeoTIFF: Butterworth low-pass field, same units U. |
| When to use | Estimate a smoothed regional field after gridding, before subtracting a residual. |
| Risk or common error | Smoothing also removes narrow real anomalies; the cutoff is a spatial wavelength, not a source depth. |

### Butterworth notch (band reject)

Complements the Butterworth bandpass response to suppress an annulus of spatial frequencies.

| Field | Details |
|---|---|
| Numerical domain | FREQUENCY / FOURIER |
| Location | Processing > TerraWorkbench > Wavelength filters > Butterworth notch (band reject). TerraWorkbench Workflow > Butterworth notch (band reject) |
| Inputs | Complete regular projected field grid (U); cutoff wavelengths in grid length units and order n. |
| Outputs | GeoTIFF: Butterworth notch field, same units U. |
| When to use | After inspecting the spectrum, reject a known wavelength band before interpreting the remaining anomalies. |
| Risk or common error | Radial rejection removes geological signal at the same wavelengths in every orientation. |

### Circular median (2D disk)

Replaces each valid cell by the median within a disk of pixel-radius r; radius one uses four axial neighbours and the centre.

| Field | Details |
|---|---|
| Numerical domain | SPATIAL / LOCAL WINDOW |
| Location | Processing > TerraWorkbench > Spatial smoothing > Circular median (2D disk). TerraWorkbench Workflow > Circular median (2D disk) |
| Inputs | Field grid (U), disk radius in pixels. |
| Outputs | GeoTIFF: circular-median field (U), original NoData preserved. |
| When to use | After locating isolated grid spikes, suppress them before derivative calculation while comparing narrow targets with the original. |
| Risk or common error | A circular median can remove real isolated targets; pixel radius is not a physical cutoff wavelength. |

### Connect GRAV/MAG continuation worms

Links lineaments at adjacent declared continuation heights and flags multiple or crossing candidates.

| Field | Details |
|---|---|
| Location | Processing > TerraWorkbench > Potential structure > Connect GRAV/MAG continuation worms |
| Inputs | Line layer in a projected metre CRS, height field, reference frame, complete height list and link tolerances. |
| Outputs | GeoPackage with lines, candidate links and audit records. Geometry Z stores continuation height. |
| When to use | Review multiscale GRAV or MAG edges from MIRAGE and check which associations persist. |
| Risk or common error | Declare empty levels explicitly so connections cannot cross unobserved scales. |

### Cosine roll-off high-pass

Complements a cosine low-pass ramp between the long and short wavelength limits.

| Field | Details |
|---|---|
| Numerical domain | FREQUENCY / FOURIER |
| Location | Processing > TerraWorkbench > Wavelength filters > Cosine roll-off high-pass. TerraWorkbench Workflow > Cosine roll-off high-pass |
| Inputs | Complete regular projected field grid (U); cutoff wavelengths in grid length units and transition limits. |
| Outputs | GeoTIFF: cosine high-pass field, same units U. |
| When to use | Suppress broad trends after gridding when a bounded smooth transition is preferred before residual mapping. |
| Risk or common error | A narrow cosine transition approaches a sharp cutoff and can produce ringing around strong anomalies. |

### Cosine roll-off low-pass

Retains long wavelengths and rolls smoothly to zero across a cosine transition between two limits.

| Field | Details |
|---|---|
| Numerical domain | FREQUENCY / FOURIER |
| Location | Processing > TerraWorkbench > Wavelength filters > Cosine roll-off low-pass. TerraWorkbench Workflow > Cosine roll-off low-pass |
| Inputs | Complete regular projected field grid (U); cutoff wavelengths in grid length units and transition limits. |
| Outputs | GeoTIFF: cosine low-pass field, same units U. |
| When to use | Smooth a gridded regional field with explicit transition limits before comparison with residual products. |
| Risk or common error | Features within the cosine transition are partly attenuated; they cannot be treated as fully retained amplitudes. |

### DX — Easting derivative (finite differences)

Differentiates the potential field along easting by finite differences, with derivative order n.

| Field | Details |
|---|---|
| Numerical domain | SPATIAL / FINITE DIFFERENCE |
| Location | Processing > TerraWorkbench > Derivatives and edge enhancement > DX — Easting derivative (finite differences). TerraWorkbench Workflow > DX — Easting derivative (finite differences) |
| Inputs | Regular projected potential field grid (U); spacing in metres; derivative order n. |
| Outputs | GeoTIFF in input units divided by the CRS length unit raised to ORDER (first order: nT/m or mGal/m). |
| When to use | After gridding the potential field, examine changes along easting before combining gradients or tracing contacts. |
| Risk or common error | Order n amplifies short wavelengths in the potential field; easting is a grid coordinate, and edge derivatives require inspection. |

### DY — Northing derivative (finite differences)

Differentiates the potential field along northing by finite differences, with derivative order n.

| Field | Details |
|---|---|
| Numerical domain | SPATIAL / FINITE DIFFERENCE |
| Location | Processing > TerraWorkbench > Derivatives and edge enhancement > DY — Northing derivative (finite differences). TerraWorkbench Workflow > DY — Northing derivative (finite differences) |
| Inputs | Regular projected potential field grid (U); spacing in metres; derivative order n. |
| Outputs | GeoTIFF in input units divided by the CRS length unit raised to ORDER (first order: nT/m or mGal/m). |
| When to use | After gridding the potential field, examine changes along northing before combining gradients or tracing contacts. |
| Risk or common error | Order n amplifies short wavelengths in the potential field; northing is a grid coordinate, and edge derivatives require inspection. |

### Decorrugation (flight-line stripes)

Combines a Butterworth high-pass and an angular cosine notch around the flight-line normal to suppress short cross-line wavelengths.

| Field | Details |
|---|---|
| Numerical domain | FREQUENCY / FOURIER |
| Location | Processing > TerraWorkbench > Directional filters > Decorrugation (flight-line stripes). TerraWorkbench Workflow > Decorrugation (flight-line stripes) |
| Inputs | Complete field grid (U), flight azimuth, cutoff wavelength, Butterworth order and angular half-width. |
| Outputs | GeoTIFF: decorrugated field (U). |
| When to use | After line leveling and preliminary gridding, attenuate flight-parallel corrugation before contact mapping. |
| Risk or common error | Decorrugation can remove geology parallel to flight lines; compare the removed component and check grid-north azimuth. |

### Derivative — easting (FFT)

Differentiates the potential field along easting by Fourier multiplication, with derivative order n.

| Field | Details |
|---|---|
| Numerical domain | FREQUENCY / FOURIER |
| Location | Processing > TerraWorkbench > Derivatives and edge enhancement > Derivative — easting (FFT). TerraWorkbench Workflow > Derivative — easting (FFT) |
| Inputs | Regular projected potential field grid (U); spacing in metres; derivative order n. |
| Outputs | GeoTIFF: potential field derivative along easting, U/m^n. If the CRS axes use another length unit, substitute that unit for metres in the derivative or integral. |
| When to use | After gridding the potential field, examine changes along easting before combining gradients or tracing contacts. |
| Risk or common error | Order n amplifies short wavelengths in the potential field; easting is a grid coordinate, and edge derivatives require inspection. |

### Derivative — northing (FFT)

Differentiates the potential field along northing by Fourier multiplication, with derivative order n.

| Field | Details |
|---|---|
| Numerical domain | FREQUENCY / FOURIER |
| Location | Processing > TerraWorkbench > Derivatives and edge enhancement > Derivative — northing (FFT). TerraWorkbench Workflow > Derivative — northing (FFT) |
| Inputs | Regular projected potential field grid (U); spacing in metres; derivative order n. |
| Outputs | GeoTIFF: potential field derivative along northing, U/m^n. If the CRS axes use another length unit, substitute that unit for metres in the derivative or integral. |
| When to use | After gridding the potential field, examine changes along northing before combining gradients or tracing contacts. |
| Risk or common error | Order n amplifies short wavelengths in the potential field; northing is a grid coordinate, and edge derivatives require inspection. |

### Directional DWT filter

Attenuates selected directional detail coefficients of a discrete wavelet decomposition along grid axes, then reconstructs the grid.

| Field | Details |
|---|---|
| Location | Processing > TerraWorkbench > Gravity and magnetics > Directional DWT filter |
| Inputs | Field grid (U), wavelet family, levels and directional attenuation settings. |
| Outputs | GeoTIFF: DWT-filtered field (U), original NoData restored. |
| When to use | After identifying axis-aligned striping, test DWT detail attenuation before comparing the corrected grid with an FFT alternative. |
| Risk or common error | Wavelet axes follow the grid, not arbitrary flight azimuths; genuine aligned detail can be removed. |

### Directional cosine — pass

Passes structures along the chosen geological strike using a powered cosine around the normal Fourier direction.

| Field | Details |
|---|---|
| Numerical domain | FREQUENCY / FOURIER |
| Location | Processing > TerraWorkbench > Directional filters > Directional cosine — pass. TerraWorkbench Workflow > Directional cosine — pass |
| Inputs | Complete projected field grid (U), azimuth in degrees and cosine power. |
| Outputs | GeoTIFF: directional pass field (U). |
| When to use | After gridding and checking the spectrum, enhance a selected orientation before lineament comparison. |
| Risk or common error | Fourier direction is normal to spatial stripes; a directional pass can hide crossing structures. |

### Directional cosine — reject

Rejects structures along the chosen geological strike using the complement of a powered cosine around the normal Fourier direction.

| Field | Details |
|---|---|
| Numerical domain | FREQUENCY / FOURIER |
| Location | Processing > TerraWorkbench > Directional filters > Directional cosine — reject. TerraWorkbench Workflow > Directional cosine — reject |
| Inputs | Complete projected field grid (U), azimuth in degrees and cosine power. |
| Outputs | GeoTIFF: directional reject field (U). |
| When to use | After gridding and checking the spectrum, suppress a known directional artifact before reviewing residual structures. |
| Risk or common error | Fourier direction is normal to spatial stripes; directional rejection can erase genuine structures of the rejected orientation. |

### Directional horizontal derivative

Projects horizontal derivatives onto azimuth a as dx sin(a) + dy cos(a).

| Field | Details |
|---|---|
| Numerical domain | SPATIAL / FINITE DIFFERENCE |
| Location | Processing > TerraWorkbench > Derivatives and edge enhancement > Directional horizontal derivative. TerraWorkbench Workflow > Directional horizontal derivative |
| Inputs | Potential-field grid (U), metric spacing and azimuth (degrees). |
| Outputs | GeoTIFF in input units per CRS length unit (for example nT/m or mGal/m). |
| When to use | After gridding, test changes across a chosen structural trend before mapping lineaments. |
| Risk or common error | The azimuth is clockwise from grid north; a parallel gradient direction can suppress the target boundary. |

### Downward continuation — stabilized

Continues a potential field downward using capped exponential spectral gain multiplied by a Butterworth low-pass stabilizer.

| Field | Details |
|---|---|
| Numerical domain | FREQUENCY / FOURIER |
| Location | Processing > TerraWorkbench > Field continuation > Downward continuation — stabilized. TerraWorkbench Workflow > Downward continuation — stabilized |
| Inputs | Complete projected field grid (U); downward distance, low-pass wavelength, order and maximum gain. |
| Outputs | GeoTIFF: stabilized downward-continued field (U). |
| When to use | After noise assessment and gridding, test a small downward displacement before comparing shallow-source edges. |
| Risk or common error | Downward continuation amplifies noise exponentially; the gain cap and low-pass alter the ideal solution and cannot recover missing signal. |

### Equivalent sources — fit and continue regular grid

Fits buried equivalent point sources to a complete regular field grid and predicts on the same horizontal lattice at a relative height.

| Field | Details |
|---|---|
| Numerical domain | PHYSICAL MODEL / EQUIVALENT SOURCES |
| Location | Processing > TerraWorkbench > Field continuation > Equivalent sources — fit and continue regular grid. TerraWorkbench Workflow > Equivalent sources — fit and continue regular grid |
| Inputs | Complete projected field grid (U), relative prediction height, source depth, damping and grouping. |
| Outputs | GeoTIFF: equivalent-source predicted field (U). |
| When to use | After validating grid coverage, test regularized continuation before interpreting variations with height. |
| Risk or common error | Equivalent sources are a fitted representation, not recovered geological bodies; damping, source depth and grouping affect predictions. |

### Gaussian high-pass filter

Subtracts Gaussian smoothing from the potential field to retain its short-wavelength component.

| Field | Details |
|---|---|
| Numerical domain | FREQUENCY / FOURIER |
| Location | Processing > TerraWorkbench > Wavelength filters > Gaussian high-pass filter. TerraWorkbench Workflow > Gaussian high-pass filter |
| Inputs | Regular projected potential field grid (U); cutoff wavelength in grid length units. |
| Outputs | GeoTIFF: high component of potential field (U). |
| When to use | After gridding the potential field, inspect small anomalies before derivative mapping. |
| Risk or common error | Gaussian high-pass also retains noise in the potential field; it is not equivalent to a sharp cutoff. |

### Grid filter (magnetics or gravity)

Runs a registered magnetic or gravity grid filter on an upstream grid artifact and samples the result back onto observation rows.

| Field | Details |
|---|---|
| Location | Tools > Connected survey job… > Grid filter (magnetics or gravity) |
| Inputs | Earlier recipe grid, observation x/y (m), registered filter and numeric parameters. |
| Outputs | Filtered grid artifact and row-aligned sampled channel in the operator’s output units. |
| When to use | After a connected gridding step, filter the pinned grid before comparing derived channels and maps. |
| Risk or common error | The declared output unit must match the filter operator; the recipe does not infer derivative units from magnetic input. |

### Horizontal integration — easting

Integrates along easting by dividing Fourier coefficients by the corresponding imaginary wavenumber, suppressing the singular axis.

| Field | Details |
|---|---|
| Numerical domain | FREQUENCY / FOURIER |
| Location | Processing > TerraWorkbench > Field integration > Horizontal integration — easting. TerraWorkbench Workflow > Horizontal integration — easting |
| Inputs | Regular projected derivative grid (U/m), metric axes. |
| Outputs | GeoTIFF: field integrated along easting (U), with unresolved constant. If the CRS axes use another length unit, substitute that unit for metres in the derivative or integral. |
| When to use | After preparing a easting derivative grid, reconstruct its spatial variation before comparing with the original field. |
| Risk or common error | The zero-easting-wavenumber content is unrecoverable; integration cannot restore the field constant. |

### Horizontal integration — northing

Integrates along northing by dividing Fourier coefficients by the corresponding imaginary wavenumber, suppressing the singular axis.

| Field | Details |
|---|---|
| Numerical domain | FREQUENCY / FOURIER |
| Location | Processing > TerraWorkbench > Field integration > Horizontal integration — northing. TerraWorkbench Workflow > Horizontal integration — northing |
| Inputs | Regular projected derivative grid (U/m), metric axes. |
| Outputs | GeoTIFF: field integrated along northing (U), with unresolved constant. If the CRS axes use another length unit, substitute that unit for metres in the derivative or integral. |
| When to use | After preparing a northing derivative grid, reconstruct its spatial variation before comparing with the original field. |
| Risk or common error | The zero-northing-wavenumber content is unrecoverable; integration cannot restore the field constant. |

### Ideal band reject

Sets Fourier coefficients inside a radial wavelength band to zero and retains those outside.

| Field | Details |
|---|---|
| Numerical domain | FREQUENCY / FOURIER |
| Location | Processing > TerraWorkbench > Wavelength filters > Ideal band reject. TerraWorkbench Workflow > Ideal band reject |
| Inputs | Regular projected field grid (U) and short and long cutoff wavelengths in CRS length units. |
| Outputs | GeoTIFF: ideal band reject field, same units U. |
| When to use | Test removal of a sharply bounded spectral band after spectrum inspection, before choosing a smoother rejection. |
| Risk or common error | The discontinuous rejection edges produce ringing that can resemble parallel anomalies. |

### Ideal band-pass

Retains Fourier coefficients only inside the selected radial wavelength band, with abrupt cutoffs.

| Field | Details |
|---|---|
| Numerical domain | FREQUENCY / FOURIER |
| Location | Processing > TerraWorkbench > Wavelength filters > Ideal band-pass. TerraWorkbench Workflow > Ideal band-pass |
| Inputs | Regular projected field grid (U) and short and long cutoff wavelengths in CRS length units. |
| Outputs | GeoTIFF: ideal bandpass field, same units U. |
| When to use | Inspect a precisely bounded wavelength range after gridding, before testing sensitivity to smoother bandpass filters. |
| Risk or common error | Sharp passband limits create sidelobes; apparent extra contacts may be spectral ringing. |

### Magnetic pseudogravity — Vertical integration after phase correction

Integrates a phase-corrected magnetic grid with the radial 1/k operator and an explicit scale factor to form pseudogravity.

| Field | Details |
|---|---|
| Numerical domain | FREQUENCY / FOURIER |
| Location | Processing > TerraWorkbench > Magnetic field transformations > Magnetic pseudogravity — Vertical integration after phase correction. TerraWorkbench Workflow > Magnetic pseudogravity — Vertical integration after phase correction |
| Inputs | Regular projected magnetic anomaly after RTP or an equivalent transform to vertical field and magnetization (nT). Supply a scale factor in the desired units per nT·L, where L is the CRS length unit. |
| Outputs | GeoTIFF: scaled pseudogravity, nT·L times the supplied scale factor. |
| When to use | After RTP, compare regional magnetic patterns with gravity under an assumed density-to-magnetization relationship. |
| Risk or common error | RTE leaves horizontal directions. Use a vertically reduced anomaly for conventional pseudogravity. The result requires independent calibration before interpreting its values in mGal. |

### Matched filter (shallow / deep layer)

Fits positive shallow/deep power spectra Pj = Aj exp(-2 k hj) and weights the chosen component by Pj / sum(P).

| Field | Details |
|---|---|
| Numerical domain | FREQUENCY / FOURIER |
| Location | Processing > TerraWorkbench > Regional–residual separation > Matched filter (shallow / deep layer). TerraWorkbench Workflow > Matched filter (shallow / deep layer) |
| Inputs | Complete projected field grid (U), shallow/deep depths in metres and selected component. |
| Outputs | GeoTIFF: matched shallow or deep component (U). |
| When to use | After spectral QC, separate statistical shallow and deep ensembles before comparing regional and residual maps. |
| Risk or common error | Overlapping or correlated source spectra prevent exact separation; zero input depths request estimates from spectral thirds, not measured interfaces. |

### Nine-point binomial smoothing

Repeatedly convolves the grid with the normalized nine-point binomial kernel to reduce local variation.

| Field | Details |
|---|---|
| Numerical domain | SPATIAL / CONVOLUTION |
| Location | Processing > TerraWorkbench > Spatial smoothing > Nine-point binomial smoothing. TerraWorkbench Workflow > Nine-point binomial smoothing |
| Inputs | Field grid (U), number of smoothing iterations. |
| Outputs | GeoTIFF: nine-point smoothed field (U). |
| When to use | After inspecting cell-scale roughness, apply modest smoothing before deriving gradients. |
| Risk or common error | Repeated nine-point smoothing broadens anomalies; iteration count changes the effective resolution. |

### RTE — Reduction to the equator (IGRF-14 / manual, stabilized)

Reduces a magnetic anomaly to horizontal inducing field and magnetization, retaining the field declination, using a capped Fourier direction transform.

| Field | Details |
|---|---|
| Numerical domain | FREQUENCY / FOURIER |
| Location | Processing > TerraWorkbench > Magnetic field transformations > RTE — Reduction to the equator (IGRF-14 / manual, stabilized). TerraWorkbench Workflow > RTE — Reduction to the equator (IGRF-14 / manual, stabilized) |
| Inputs | Magnetic anomaly grid (nT); field and magnetization angles (degrees), manual or IGRF date/altitude settings; maximum gain. |
| Outputs | GeoTIFF: magnetic anomaly reduced to the equator (nT). |
| When to use | After main-field removal and gridding, test equatorial reduction at low inclination before contact interpretation. |
| Risk or common error | RTE does not remove remanence automatically; directional spectral nulls and gain limits still affect the result. |

### RTP + Tilt angle

Deprecated compatibility algorithm. For new work, add RTP and Tilt as separate filters.

| Field | Details |
|---|---|
| Location | Saved Processing models and recipes |
| Inputs | Projected magnetic RMI raster, field direction or survey date, and optional final extent and Butterworth cutoff and horizontal derivative method. |
| Outputs | RTP and Tilt GeoTIFFs on the source cell grid. Tilt is in degrees. |
| When to use | Open a saved model that already references the combined algorithm. |
| Risk or common error | An already cropped raster limits the usable margin. A Butterworth cutoff attenuates short features. |

### RTP — Reduction to the pole (IGRF-14 / manual, stabilized)

Repositions magnetic anomaly lobes toward their sources as if the inducing field and magnetization were vertical, using a gain-capped Fourier transform with manual or IGRF directions.

| Field | Details |
|---|---|
| Numerical domain | FREQUENCY / FOURIER |
| Location | Processing > TerraWorkbench > Magnetic field transformations > RTP — Reduction to the pole (IGRF-14 / manual, stabilized). TerraWorkbench Workflow > RTP — Reduction to the pole (IGRF-14 / manual, stabilized) |
| Inputs | Magnetic anomaly grid (nT); field and magnetization angles (degrees), manual or IGRF date/altitude settings; maximum gain. |
| Outputs | GeoTIFF: magnetic anomaly reduced to the pole (nT). |
| When to use | After anomaly gridding, use survey-date IGRF or manual directions to form a vertical-field comparison before source interpretation. |
| Risk or common error | The gain cap limits low-inclination RTP amplification but cannot recover missing spectral directions; IGRF does not determine remanent magnetization. |

### RTP — Reduction to the pole (manual Harmonica)

Repositions magnetic anomaly lobes toward their sources as if the inducing field and magnetization were vertical, using manual Harmonica reduction.

| Field | Details |
|---|---|
| Numerical domain | FREQUENCY / FOURIER |
| Location | Processing > TerraWorkbench > Magnetic field transformations > RTP — Reduction to the pole (manual Harmonica). TerraWorkbench Workflow > RTP — Reduction to the pole (manual Harmonica) |
| Inputs | Magnetic anomaly grid (nT); field and magnetization angles (degrees), manual only. |
| Outputs | GeoTIFF: magnetic anomaly reduced to the pole (nT). |
| When to use | After magnetic anomaly gridding and choosing manual directions, reposition anomaly lobes toward their sources before gradient analysis. |
| Risk or common error | Manual RTP becomes unstable at low inclination; compare RTE or a stabilized direction transform and inspect remanence assumptions. |

### Regional — Gaussian low-pass

Estimates the regional field by a Gaussian low-pass. The editable cutoff wavelength defaults to 1000 CRS units.

| Field | Details |
|---|---|
| Numerical domain | FREQUENCY / FOURIER |
| Location | Processing > TerraWorkbench > Regional–residual separation > Regional — Gaussian low-pass. TerraWorkbench Workflow > Regional — Gaussian low-pass |
| Inputs | Regular projected potential field grid (U); cutoff wavelength in grid length units. |
| Outputs | GeoTIFF in the input unit (for example nT or mGal). |
| When to use | After gridding the potential field, estimate a broad regional component before residual subtraction. |
| Risk or common error | Gaussian attenuation can merge nearby potential field anomalies; the wavelength is not a direct depth estimate. |

### Residual — Field minus upward continuation

Subtracts the upward-continued field from the original. The transfer is 1 − exp(−kh). The editable height defaults to 500 CRS units.

| Field | Details |
|---|---|
| Numerical domain | FREQUENCY / FOURIER |
| Location | Processing > TerraWorkbench > Regional–residual separation > Residual — Field minus upward continuation. TerraWorkbench Workflow > Residual — Field minus upward continuation |
| Inputs | Regular projected potential-field grid (U); height displacement h in grid length units. |
| Outputs | GeoTIFF in the input unit (for example nT or mGal). |
| When to use | After leveling the potential field and choosing a continuation height, map shallow contrasts before edge detection. |
| Risk or common error | The potential field residual depends on h; subtraction does not isolate one geological depth interval. |

### TDX — Horizontal tilt angle

Computes horizontal tilt as atan2(THDR, abs(dz)), in degrees.

| Field | Details |
|---|---|
| Numerical domain | MIXED / SPATIAL + FREQUENCY |
| Location | Processing > TerraWorkbench > Derivatives and edge enhancement > TDX — Horizontal tilt angle. TerraWorkbench Workflow > TDX — Horizontal tilt angle |
| Inputs | Potential-field grid (U), projected metric axes. |
| Outputs | GeoTIFF: TDX angle (degrees). |
| When to use | After checking gradients, compare TDX highs with tilt contacts before outlining source edges. |
| Risk or common error | Taking abs(dz) removes vertical-derivative polarity; TDX cannot identify the sign of magnetization. |

### TGA — Total gradient amplitude

Combines three derivatives as sqrt(dx² + dy² + dz²). Supports historical processing or explicit FFT trend, margin, taper and NoData exclusion.

| Field | Details |
|---|---|
| Numerical domain | MIXED / SPATIAL + FREQUENCY |
| Location | Processing > TerraWorkbench > Derivatives and edge enhancement > TGA — Total gradient amplitude. TerraWorkbench Workflow > TGA — Total gradient amplitude |
| Inputs | Regular projected potential-field grid (U), spacing in metres. |
| Outputs | GeoTIFF in input units per CRS length unit (for example nT/m or mGal/m). |
| When to use | After derivative QC, compare total gradient amplitude maxima with source edges before building a contact interpretation. |
| Risk or common error | Total gradient amplitude amplifies derivative noise and is not universally independent of magnetization in 3D sources. Start each derivative product from the source field or the same RTP result. Applying TGA after TGA differentiates the amplitude again and amplifies noise. |

### THDR — Total horizontal derivative

Computes horizontal gradient magnitude sqrt(dx² + dy²) of the potential field, emphasizing lateral changes.

| Field | Details |
|---|---|
| Numerical domain | SPATIAL / FINITE DIFFERENCE |
| Location | Processing > TerraWorkbench > Derivatives and edge enhancement > THDR — Total horizontal derivative. TerraWorkbench Workflow > THDR — Total horizontal derivative |
| Inputs | Regular projected potential-field grid (U), spacing in metres. |
| Outputs | GeoTIFF in input units per CRS length unit (for example nT/m or mGal/m). |
| When to use | After leveling and gridding, compare THDR maxima with steep contacts before tracing source boundaries. |
| Risk or common error | THDR peaks can shift with remanence, dipping contacts and source interference; a ridge is not an exact contact trace. |

### TerraWorkbench Workflow

Builds an ordered sequence of registered grid filters and can retain intermediate products for comparison.

| Field | Details |
|---|---|
| Location | Raster > TerraWorkbench > TerraWorkbench Workflow |
| Inputs | Input raster with declared units; ordered filter list and per-step parameters. |
| Outputs | Final filtered raster and requested intermediate rasters with operator-dependent units. |
| When to use | After accepting a gridded field, arrange transforms and enhancements before exporting the chosen branch. |
| Risk or common error | Filter order matters: AGC before quantitative transforms loses amplitudes, and repeated derivatives amplify noise. |

### Theta map — Theta angle

Computes theta as acos(THDR / total gradient amplitude), in degrees; zero amplitude is assigned zero.

| Field | Details |
|---|---|
| Numerical domain | MIXED / SPATIAL + FREQUENCY |
| Location | Processing > TerraWorkbench > Derivatives and edge enhancement > Theta map — Theta angle. TerraWorkbench Workflow > Theta map — Theta angle |
| Inputs | Potential-field grid (U), regular projected axes. |
| Outputs | GeoTIFF: theta angle (degrees). |
| When to use | After derivative QC, use theta to compare horizontal and vertical gradient dominance before tracing boundaries. |
| Risk or common error | Theta is an angle here, not the cosine ratio; zero-gradient cells assigned zero are not evidence of contacts. |

### Tilt angle

Computes signed atan2(DZ, THDR) in degrees. Uses the historical Harmonica X/Y derivatives, upward-positive sign and Butterworth off by default. Choose FFT or central differences for X/Y, set the sign convention and enable the optional order-2 Butterworth cutoff as needed. Supports historical processing or explicit FFT trend, margin, taper and NoData exclusion.

| Field | Details |
|---|---|
| Numerical domain | MIXED OR FREQUENCY / CONFIGURABLE |
| Location | Processing > TerraWorkbench > Derivatives and edge enhancement > Tilt angle. TerraWorkbench Workflow > Tilt angle |
| Inputs | Regular projected potential-field grid (U), spacing in metres. |
| Outputs | GeoTIFF: signed tilt angle, degrees. An optional raster marks cells where total gradient amplitude (TGA) is at or below the selected noise scale. |
| When to use | After checking gradients, compare tilt zero contours with candidate contacts before depth modelling. |
| Risk or common error | Near-zero gradients make tilt noise-sensitive. Use the same sign convention in all compared grids. |

### Transform magnetic field direction

Transforms a magnetic anomaly to specified target field angles using explicit source field and magnetization directions, with capped spectral gain.

| Field | Details |
|---|---|
| Numerical domain | FREQUENCY / FOURIER |
| Location | Processing > TerraWorkbench > Magnetic field transformations > Transform magnetic field direction. TerraWorkbench Workflow > Transform magnetic field direction |
| Inputs | Magnetic anomaly grid (nT); source field angles (manual or survey-date IGRF), source magnetization angles, target field angles (degrees) and maximum gain. |
| Outputs | GeoTIFF: magnetic anomaly transformed to specified field and magnetization directions (nT). |
| When to use | After anomaly preparation, test direction hypotheses, including remanence, before deciding whether a pole reduction is defensible. |
| Risk or common error | Confusing source magnetization with the inducing field gives a plausible but wrongly phased transformed anomaly. |

### UC — Upward continuation

Continues the field upward by applying exp(−kh). The editable height defaults to 100 CRS units.

| Field | Details |
|---|---|
| Numerical domain | FREQUENCY / FOURIER |
| Location | Processing > TerraWorkbench > Field continuation > UC — Upward continuation. TerraWorkbench Workflow > UC — Upward continuation |
| Inputs | Regular projected potential field grid (U); height displacement h in grid length units. |
| Outputs | GeoTIFF in the input unit (for example nT or mGal). |
| When to use | After gridding the potential field, compare several heights to assess broad source continuity before regional interpretation. |
| Risk or common error | Large heights erase narrow potential field anomalies; continuation assumes a source-free space between planes. |

### Vertical derivative, upward positive (configurable FFT)

Multiplies the potential-field spectrum by (-k)^n to compute the upward-positive vertical derivative explicitly.

| Field | Details |
|---|---|
| Numerical domain | FREQUENCY / FOURIER |
| Location | Processing > TerraWorkbench > Derivatives and edge enhancement > Vertical derivative, upward positive (configurable FFT). TerraWorkbench Workflow > Vertical derivative, upward positive (configurable FFT) |
| Inputs | Regular projected potential field grid (U); spacing in metres; derivative order n. |
| Outputs | GeoTIFF: potential field derivative along positive upward height, U/m^n. If the CRS axes use another length unit, substitute that unit for metres in the derivative or integral. |
| When to use | After gridding the potential field, examine changes along positive upward height before combining gradients or tracing contacts. |
| Risk or common error | Order n amplifies short wavelengths in the potential field; positive upward height is a grid coordinate, and edge derivatives require inspection. |

### Vertical integration (downward-positive convention)

Applies radial 1/k spectral weighting, with the zero mode suppressed, to form the implemented vertical integral.

| Field | Details |
|---|---|
| Numerical domain | FREQUENCY / FOURIER |
| Location | Processing > TerraWorkbench > Field integration > Vertical integration (downward-positive convention). TerraWorkbench Workflow > Vertical integration (downward-positive convention) |
| Inputs | Regular projected grid of the downward-positive vertical derivative (U/L), where L is the CRS length unit. |
| Outputs | GeoTIFF: vertically integrated field (U). |
| When to use | After derivative QC, integrate a vertical-gradient grid before checking consistency with the measured field. |
| Risk or common error | The 1/k convention reverses the sign of an upward-positive derivative. Negate that derivative before integrating if the original polarity is required. The zero mode is unrecoverable. |

### View processing history

Opens the product timeline with inherited steps, parameters, input and output references, and local log messages.

| Field | Details |
|---|---|
| Location | Raster layer context menu > TerraWorkbench > View processing history |
| Inputs | A raster layer with embedded history, a companion JSON file or a recorded filter chain. |
| Outputs | On-screen timeline and optional JSON, Markdown or text export. |
| When to use | Before sharing a derived raster, inspect its ancestry and export the processing summary. |
| Risk or common error | The local log can include full paths. Export the portable history when sharing processing details. |

## 7. Interpretation: lineaments, signal and source depth

![Interpretation: lineaments, signal and source depth](../images/en-stage-07.png)

### 01 Radiometric ratio — configurable channels

Divides a chosen numerator raster by a denominator raster, masking nonfinite or unstable denominators.

| Field | Details |
|---|---|
| Location | Processing > TerraWorkbench > Gamma-ray spectrometry > 01 Radiometric ratio — configurable channels |
| Inputs | Aligned numerator and denominator grids, minimum absolute denominator in denominator units. |
| Outputs | GeoTIFF: channel ratio, numerator units divided by denominator units. |
| When to use | After radiometric calibration and co-registration, compare elemental proportions before ternary or alteration interpretation. |
| Risk or common error | A near-zero denominator produces extreme ratios; ratio units follow the two selected channels and may not be dimensionless. |

### 04 Interpretive F parameter — K × eU / eTh

Computes the interpretive F parameter K × eU / eTh with a minimum-denominator safeguard.

| Field | Details |
|---|---|
| Location | Processing > TerraWorkbench > Gamma-ray spectrometry > 04 Interpretive F parameter — K × eU / eTh |
| Inputs | Aligned K (%), eU/eTh (ppm) grids and minimum eTh denominator. |
| Outputs | GeoTIFF: F parameter, in the adopted K-percent convention. |
| When to use | After calibrating and checking K/U/Th, compare F highs with lithology before proposing alteration targets. |
| Risk or common error | Low eTh inflates F; high F alone cannot distinguish alteration from primary lithology or disequilibrium. |

### Euler source depth

Solves Euler homogeneity in moving windows for source position/depth at a chosen structural index, screening residual and conditioning.

| Field | Details |
|---|---|
| Location | Processing > TerraWorkbench > Source depth interpretation > Euler source depth |
| Inputs | Level projected field grid or points (field units), observation elevation (m), index, windows and rejection thresholds. |
| Outputs | Source-depth point catalogue and JSON run summary; position/elevation/depth in metres. |
| When to use | After leveling and derivative QC, compare Euler clusters across window sizes and indices before selecting inversion geometry. |
| Risk or common error | A wrong structural index or interfering sources biases Euler depth; index zero estimates a contact offset rather than a background term. |

### Local anisotropy

Estimates local preferred orientation and coherence from grid anisotropy through MIRAGE.

| Field | Details |
|---|---|
| Location | Processing > TerraWorkbench > MIRAGE lineaments > Local anisotropy |
| Inputs | Complete metric north-up square-cell grid (U); azimuth/coherence settings. |
| Outputs | GeoPackage: candidate lineaments; optional response GeoTIFF with azimuth/coherence bands. |
| When to use | After grid conditioning, compare coherent directions before choosing lineament orientations to review. |
| Risk or common error | High coherence may follow flight stripes or interpolation texture rather than structure. |

### MIRAGE lineaments

Extracts candidate lineaments from a grid with the selected MIRAGE geomatic or neural route.

| Field | Details |
|---|---|
| Location | Processing > TerraWorkbench > MIRAGE lineaments > MIRAGE lineaments |
| Inputs | Complete metric north-up square-cell grid (U); route, method, threshold and minimum length. |
| Outputs | GeoPackage: candidate lineaments; optional response GeoTIFF. |
| When to use | After checking source-grid artifacts, generate candidates before geological review against independent mapping. |
| Risk or common error | Detected edges can be cultural or acquisition features; a neural route requires the declared compatible model. |

### MIRAGE lineaments

Opens the MIRAGE lineament dialog to select a grid, extraction route and parameters interactively.

| Field | Details |
|---|---|
| Location | Raster > TerraWorkbench > MIRAGE lineaments |
| Inputs | Selected field raster, extraction route/method and supported method parameters. |
| Outputs | Configured extraction producing candidate GeoPackage and optional response raster. |
| When to use | After preparing an interpretation grid, configure candidates here before reviewing the resulting lineament layer. |
| Risk or common error | The menu only opens the extractor; choosing an unreviewed input or threshold can turn acquisition artifacts into candidates. |

### Multiscale wavelets (optional)

Extracts multiscale wavelet responses through the MIRAGE wavelets method.

| Field | Details |
|---|---|
| Location | Processing > TerraWorkbench > MIRAGE lineaments > Multiscale wavelets (optional) |
| Inputs | Complete metric north-up square-cell grid (U); wavelet scales (m), threshold and minimum length. |
| Outputs | GeoPackage: candidate lineaments; optional response GeoTIFF. |
| When to use | After choosing scales supported by grid resolution, compare persistent responses before accepting lineament candidates. |
| Risk or common error | Wavelet scales are spatial lengths, not source depths; scale selection can omit narrow or broad structures. |

### SPI profile source depth

Estimates SPI depth from local-wavenumber peaks along level profiles as (index + 1) / K for the selected 2D source model.

| Field | Details |
|---|---|
| Location | Processing > TerraWorkbench > Source depth interpretation > SPI profile source depth |
| Inputs | Projected grid or points, observation elevation (m), profile direction, source model, amplitude and peak-prominence thresholds. |
| Outputs | SPI source-depth catalogue (m) at accepted peaks and JSON summary. |
| When to use | After preparing complete level profiles, compare SPI peak depths with Euler or Werner before proposing source geometry. |
| Risk or common error | SPI is a profile-based 2D estimate here; non-peak cells and oblique or interfering sources do not provide equivalent depth constraints. |

### Werner source depth

Fits local thin-sheet Werner solutions along level profiles, screening window residuals and conditioning.

| Field | Details |
|---|---|
| Location | Processing > TerraWorkbench > Source depth interpretation > Werner source depth |
| Inputs | Projected grid or points, observation elevation (m), profile direction, window/stride and residual/condition limits. |
| Outputs | Werner source-depth catalogue (m) and JSON summary of accepted/rejected solutions. |
| When to use | After selecting profiles across a presumed 2D source, compare stable Werner solutions before building a depth interpretation. |
| Risk or common error | Werner assumes a local thin sheet; oblique strike, changing elevation and overlapping anomalies can generate false solutions. |

### Worming at continuation heights

Tracks MIRAGE edge responses across a sequence of upward-continuation heights.

| Field | Details |
|---|---|
| Location | Processing > TerraWorkbench > MIRAGE lineaments > Worming at continuation heights |
| Inputs | Complete metric north-up square-cell grid (U); continuation heights (m), threshold and minimum length. |
| Outputs | GeoPackage: candidate lineaments; optional response GeoTIFF. |
| When to use | After preparing a potential-field grid, compare edge persistence with height before selecting regional structural candidates. |
| Risk or common error | Worm trajectories can merge responses from neighbouring sources; continuation height is not a direct depth solution. |

## 8. Depth and inversion

![Depth and inversion](../images/en-stage-08.png)

### 2D GRAV–MAG profile model…

Edits a polygon cross-section and compares modelled gravity and magnetic curves with profile observations.

| Field | Details |
|---|---|
| Location | Raster > TerraWorkbench > 2D GRAV–MAG profile model… |
| Inputs | Metric receiver profile, body vertices and contrasts, section azimuth and inducing magnetic field. |
| Outputs | Preview and export of predicted and observed curves, residuals, bodies and a reloadable recipe. |
| When to use | Explore the effect of changing 2D bodies while holding the profile observations fixed. |
| Risk or common error | The magnetic response assumes induction and bodies extend indefinitely perpendicular to the section. |

### 3D gravity density inversion (SimPEG)

Fits a bounded 3D density contrast model to gravity observations with SimPEG integral kernels on a TensorMesh or adaptive TreeMesh.

| Field | Details |
|---|---|
| Location | Processing > TerraWorkbench > 3D potential-field inversion > 3D gravity density inversion (SimPEG) |
| Inputs | Observation points: field and standard deviation (mGal), receiver/topographic elevations (m); mesh cells/depth (m), bounds and density regularization. |
| Outputs | Directory: density-contrast model (g/cm³, plus explicit kg/m³ export), VTK/NPZ, JSON QC and observed/predicted/residual CSV (mGal). |
| When to use | After correction and source-depth assessment, test a density contrast model against observed data before inspecting sections and residuals. |
| Risk or common error | The density contrast solution trades off depth, geometry and regularization; a good fit does not establish unique geology. |

### 3D magnetic susceptibility inversion (SimPEG)

Fits a bounded 3D susceptibility model to induced magnetic observations with SimPEG integral kernels on a TensorMesh or adaptive TreeMesh.

| Field | Details |
|---|---|
| Location | Processing > TerraWorkbench > 3D potential-field inversion > 3D magnetic susceptibility inversion (SimPEG) |
| Inputs | Observation points: field and standard deviation (nT), receiver/topographic elevations (m); mesh cells/depth (m), bounds and inducing field intensity (nT), directions (degrees) and inversion settings. |
| Outputs | Directory: susceptibility model (SI), VTK/NPZ, JSON QC and observed/predicted/residual CSV (nT). |
| When to use | After correction and source-depth assessment, test a susceptibility model against observed data before inspecting sections and residuals. |
| Risk or common error | The susceptibility solution trades off depth, geometry and regularization; a good fit does not establish unique geology. |

### 3D magnetic vector inversion — MVI (SimPEG)

Fits a bounded 3D total magnetization vector model to total-field magnetic anomalies with SimPEG integral kernels on a TensorMesh or adaptive TreeMesh. Component regularization is the default. Select amplitude regularization to reproduce the previous Processing recipe.

| Field | Details |
|---|---|
| Location | Processing > TerraWorkbench > 3D potential-field inversion > 3D magnetic vector inversion — MVI (SimPEG) |
| Inputs | Observation points: field and standard deviation (nT), receiver/topographic elevations (m); mesh cells/depth (m), bounds and inducing field intensity (nT), directions (degrees) and inversion settings. |
| Outputs | Directory: vector model in effective susceptibility SI and explicitly labelled magnetization fields (A/m), VTK/NPZ, QC and residual CSV (nT). |
| When to use | After correction and source-depth assessment, test a magnetization vector model against observed data before inspecting sections and residuals. |
| Risk or common error | The magnetization vector solution trades off depth, geometry and regularization; a good fit does not establish unique geology. |

### Invert and register model

Runs a susceptibility or magnetic-vector inversion from finite survey observations and records model artifacts with aligned predictions/residuals.

| Field | Details |
|---|---|
| Location | Tools > Connected survey job… > Invert and register model |
| Inputs | Magnetic values and sigma (nT), x/y/absolute elevation (m), metric CRS and susceptibility/MVI mesh settings. |
| Outputs | Saved inversion model and diagnostics; row-aligned predicted and residual channels (nT). |
| When to use | After accepting corrected magnetic observations and uncertainties, fit the recipe model before viewing sections and residual channels. |
| Risk or common error | This connected step accepts magnetic susceptibility or MVI, not gravity; wrong absolute elevations or sigma bias fit diagnostics. |

### Joint 3D gravity–magnetics inversion (cross-gradient)

Jointly fits gravity and magnetic scalar models on one mesh, using a cross-gradient penalty to encourage structural similarity.

| Field | Details |
|---|---|
| Location | Processing > TerraWorkbench > 3D potential-field inversion > Joint 3D gravity–magnetics inversion (cross-gradient) |
| Inputs | Gravity (mGal) and magnetic (nT) points with uncertainties, common mesh/topography, field directions and coupling settings. |
| Outputs | Directory: density contrast (g/cm³) and susceptibility (SI), predicted gravity (mGal)/magnetics (nT), residuals and joint QC. |
| When to use | After independent gravity/magnetic QC, test shared boundaries before comparing with separately inverted models. |
| Risk or common error | Cross-gradient coupling can transfer artifacts between datasets; it does not impose or prove a fixed density–susceptibility ratio. |

## 9. Output and maps

![Output and maps](../images/en-stage-09.png)

### 02 Ternary image — K/eTh/eU

Builds a radiometric RGB composite with K red, eTh green and eU blue, using percentile stretch and optional proportion normalization.

| Field | Details |
|---|---|
| Location | Processing > TerraWorkbench > Gamma-ray spectrometry > 02 Ternary image — K/eTh/eU |
| Inputs | Aligned K (%), eTh/eU (ppm), lower/upper stretch percentiles and normalization option. |
| Outputs | Three-band GeoTIFF: K/eTh/eU RGB display values. |
| When to use | After concentration QC and co-registration, compare ternary colour domains before outlining lithological units. |
| Risk or common error | Percentile clipping and proportion normalization change colour meaning; a bright colour is not an absolute concentration measurement. |

### Add to 3D scene…

Opens the import wizard for the integrated 3D scene.

| Field | Details |
|---|---|
| Location | Raster > TerraWorkbench > Add to 3D scene… |
| Inputs | Local volumes, meshes, rasters, vector layers or tables with coordinates, units and a vertical reference. |
| Outputs | Scene entries and their display layers, stored alongside the QGIS project. |
| When to use | To assemble 3D datasets in a common projected CRS. |
| Risk or common error | Check the CRS and vertical reference for every file before comparing depths or elevations. |

### Create campaign layout

Creates an editable campaign layout from a template, map layers, credits and processing history.

| Field | Details |
|---|---|
| Location | Processing > TerraWorkbench > Campaign layouts > Create campaign layout |
| Inputs | Layout template, ordered map layers, title, credits/licence, processing chain and optional inversion summary. |
| Outputs | Named editable campaign layout saved in the QGIS project. |
| When to use | After accepting interpretation layers and their order, compose the map before exporting a deliverable. |
| Risk or common error | The last selected layer defines extent; incorrect order or missing credits produces a misleading composition. |

### Export campaign layout package

Exports a selected campaign layout as PNG or PDF into a new package folder with JSON manifest and document checksum.

| Field | Details |
|---|---|
| Location | Processing > TerraWorkbench > Campaign layouts > Export campaign layout package |
| Inputs | Existing TerraWorkbench campaign layout, chosen PNG/PDF format and new destination folder. |
| Outputs | Map document, JSON package manifest and recorded checksum in the new folder. |
| When to use | After reviewing map extent, legend and credits in the editable layout, export the final map package. |
| Risk or common error | Export records the current layout state; the manifest checksum proves file identity, not cartographic correctness. |

### Export geophysical map sheet

Exports the selected band of a regular, unrotated raster as a geophysical map sheet. Labels follow the TerraWorkbench language. The source filename or optional title supplies the name used to infer a product style.

| Field | Details |
|---|---|
| Location | Processing Toolbox → TerraWorkbench → Campaign layouts |
| Inputs | Raster and band (band 1 by default), optional title and page orientation (Automatic by default). The survey date defaults to auto, which uses acquisition metadata if available. Manual declination and its annual change are optional. |
| Outputs | A PNG, SVG or PDF geophysical sheet. |
| When to use | To export gravity or other scalar grids with coordinate ticks, a colour bar and grid metadata. |
| Risk or common error | Grid convergence and magnetic north require a verifiable projected CRS. Geographic sheets label longitude and latitude and indicate that scale varies with latitude. |

### Export magnetogram

Exports the selected band of a regular, unrotated magnetic raster as a magnetogram. Labels follow the TerraWorkbench language. The source filename or optional title supplies the name used to infer a product style.

| Field | Details |
|---|---|
| Location | Processing Toolbox → TerraWorkbench → Campaign layouts |
| Inputs | Magnetic raster and band (band 1 by default), optional title and page orientation (Automatic by default). The survey date defaults to auto, which uses acquisition metadata if available. Manual declination and its annual change are optional. |
| Outputs | A PNG, SVG or PDF magnetogram. |
| When to use | To prepare a residual magnetic intensity or other magnetic grid for publication. |
| Risk or common error | A modelled magnetic north arrow requires a complete survey date, available IGRF coefficients and a resolvable projected CRS. A manual declination overrides the model. |

### Inversion viewer

Opens an inversion result for coordinated review of model sections, predictions, observed data and residuals.

| Field | Details |
|---|---|
| Location | Raster > TerraWorkbench > Inversion viewer |
| Inputs | Saved inversion result and manifest, model properties and observed/predicted records. |
| Outputs | Interactive model/section views and residual displays in saved physical units. |
| When to use | After loading a completed inversion, compare fit and model geometry before accepting an interpretation or making maps. |
| Risk or common error | A smooth model and small residuals do not establish source recovery or resolution; inspect uncertainty weighting and coverage. |

### Load inversion result

Loads a saved inversion cell model and creates horizontal/vertical sections without interpolating cell values.

| Field | Details |
|---|---|
| Location | Processing > TerraWorkbench > 3D potential-field inversion > Load inversion result |
| Inputs | Result NPZ, JSON manifest, property, depth below mesh top and section pixel spacing (m). |
| Outputs | Section folder: horizontal and vertical model slices in the saved property units. |
| When to use | After inversion has written its model and manifest, load sections before checking fit and model structure in the viewer. |
| Risk or common error | Vertical sections use local distance/elevation axes and must not be overlaid as geographic map rasters. |

## Filter search aliases

TerraWorkbench Workflow accepts names, aliases, abbreviations, groups and domains in the active language and English. Use the domain selector to narrow the results. QGIS Processing indexes the three alias lists.

| Filter | EN | ES | PT |
|---|---|---|---|
| 01 Normal gravity — GRS80 latitude field | normal gravity, GRS80, Somigliana, theoretical gravity | gravedad normal, gravedad teórica, fórmula de Somigliana | gravidade normal, gravidade teórica, fórmula de Somigliana |
| 02 Latitude reduction — Gravity minus ellipsoidal GRS80 | latitude correction, normal field subtraction, GRS80 latitude reduction | corrección por latitud, reducción al elipsoide, resta de gravedad normal | correção de latitude, redução ao elipsoide, subtração da gravidade normal |
| 03 Free-air correction | free-air correction, free air effect, FAC, elevation correction | corrección de aire libre, corrección de Faye, corrección por elevación | correção de ar livre, efeito ar-livre, correção de altitude |
| 05 Earth curvature correction — Bullard B | Bullard B, curvature correction, spherical cap | corrección de curvatura terrestre, casquete esférico | correção de curvatura terrestre, calota esférica |
| 07 Raw counts — dead-time correction | dead time, live time correction, detector dead time | tiempo muerto, corrección de tiempo vivo, tiempo muerto del detector | tempo morto, correção de tempo vivo, tempo morto do detector |
| 07 Terrain correction — DEM prisms | terrain correction, topographic correction, Bullard C, DEM prism correction | corrección de terreno, corrección topográfica, corrección con prismas | correção de terreno, correção topográfica, correção com prismas |
| 08 Raw counts — aircraft, cosmic and radon background | background subtraction, cosmic background, aircraft background, radon correction | sustracción de fondo, fondo cósmico, fondo de aeronave, corrección de radón | subtração de fundo, fundo cósmico, fundo da aeronave, correção de radônio |
| 09 Airy isostatic Moho depth | Airy isostasy, Airy-Heiskanen, crustal root, Moho depth | isostasia de Airy, raíz cortical, profundidad del Moho | isostasia de Airy, raiz crustal, profundidade do Moho |
| 10 Corrected counts — sensitivity calibration | sensitivity calibration, sensitivity coefficients, counts to concentration, cps | calibración de sensibilidad, coeficientes de sensibilidad, cuentas a concentración | calibração de sensibilidade, coeficientes de sensibilidade, contagens para concentração |
| 1VD — First vertical derivative | first vertical derivative, FVD, 1VD, DZ, vertical gradient, DRVXYZ, upward derivative, vertical derivative, Harmonica derivative upward | primera derivada vertical, gradiente vertical, derivada en Z, derivada vertical ascendente, derivada vertical positiva hacia arriba | primeira derivada vertical, gradiente vertical, derivada em Z, derivada vertical ascendente, derivada vertical positiva para cima |
| 2VD — Second vertical derivative | second vertical derivative, SVD, 2VD, DZ2, DRVXYZ | segunda derivada vertical, derivada vertical de segundo orden | segunda derivada vertical, derivada vertical de segunda ordem |
| AGC — Automatic gain control (local RMS) | AGC, automatic gain control, local RMS normalization | control automático de ganancia, normalización RMS local | controle automático de ganho, normalização RMS local |
| Apparent magnetic susceptibility (SI) | apparent susceptibility, SUSC, apparent susceptibility mapping | susceptibilidad magnética aparente, mapa de susceptibilidad aparente | suscetibilidade magnética aparente, mapa de suscetibilidade aparente |
| Bouguer slab correction (Bullard A) | Bouguer plate, Bouguer slab, Bullard A | lámina de Bouguer, placa de Bouguer, corrección de Bouguer | lâmina de Bouguer, placa de Bouguer, correção de Bouguer |
| Butterworth band-pass | Butterworth band-pass, Butterworth bandpass, BTWRB | Butterworth pasabanda, Butterworth de paso de banda | Butterworth passa-banda, Butterworth passa-faixa |
| Butterworth high-pass | Butterworth high-pass, Butterworth highpass, HPF, BTWR | Butterworth pasaaltos, Butterworth de paso alto | Butterworth passa-alta, Butterworth passa-altas |
| Butterworth low-pass | Butterworth low-pass, Butterworth lowpass, LPF, BTWR | Butterworth pasabajos, Butterworth de paso bajo | Butterworth passa-baixa, Butterworth passa-baixas |
| Butterworth notch (band reject) | Butterworth notch, Butterworth band-stop, band reject, BTWRN | Butterworth rechaza banda, rechazo de banda | Butterworth rejeita-faixa, rejeição de banda |
| Circular median (2D disk) | median filter, circular median, disk median, rank filter | filtro de mediana, mediana de disco, filtro de rango | filtro de mediana, mediana em disco, filtro de ordem |
| Cosine roll-off high-pass | cosine roll-off, cosine rolloff, raised cosine high-pass, COSN | transición cosenoidal, paso alto de coseno elevado | transição cossenoidal, passa-alta de cosseno elevado |
| Cosine roll-off low-pass | cosine roll-off, cosine rolloff, raised cosine low-pass, COSN | transición cosenoidal, paso bajo de coseno elevado | transição cossenoidal, passa-baixa de cosseno elevado |
| Decorrugation (flight-line stripes) | decorrugation, de-corrugation, destriping, flight line noise, microlevelling, microleveling | eliminación de estrías, ruido de líneas de vuelo, micronivelación | remoção de estrias, descorrugação, ruído de linhas de voo, micronivelamento |
| Derivative — easting (FFT) | DX, DRVXYZ, Fourier X derivative, FFT easting derivative | derivada espectral este-oeste, derivada Fourier en X | derivada espectral leste-oeste, derivada Fourier em X |
| Derivative — northing (FFT) | DY, DRVXYZ, Fourier Y derivative, FFT northing derivative | derivada espectral norte-sur, derivada Fourier en Y | derivada espectral norte-sul, derivada Fourier em Y |
| Directional cosine — pass | directional cosine, DCOS, directional pass, azimuth filter | coseno direccional, paso direccional, filtro azimutal | cosseno direcional, passagem direcional, filtro azimutal |
| Directional cosine — reject | directional cosine, DCOS, directional reject, azimuth filter | coseno direccional, rechazo direccional, filtro azimutal | cosseno direcional, rejeição direcional, filtro azimutal |
| Directional horizontal derivative | directional derivative, azimuthal gradient, directional horizontal gradient | derivada direccional, gradiente azimutal, gradiente horizontal direccional | derivada direcional, gradiente azimutal, gradiente horizontal direcional |
| Downward continuation — stabilized | downward continuation, DC, CNDN, stabilized downward continuation | continuación descendente, prolongación hacia abajo | continuação descendente, prolongamento para baixo |
| DX — Easting derivative (finite differences) | DX, gradient X, DRVXYZ, first horizontal derivative X, east-west derivative | derivada este-oeste, gradiente en X, primera derivada horizontal en X | derivada leste-oeste, gradiente em X, primeira derivada horizontal em X |
| DY — Northing derivative (finite differences) | DY, gradient Y, DRVXYZ, first horizontal derivative Y, north-south derivative | derivada norte-sur, gradiente en Y, primera derivada horizontal en Y | derivada norte-sul, gradiente em Y, primeira derivada horizontal em Y |
| Equivalent sources — fit and continue regular grid | equivalent sources, EQL, equivalent layer, upward continuation | fuentes equivalentes, capa equivalente, prolongación ascendente | fontes equivalentes, camada equivalente, continuação ascendente |
| Gaussian high-pass filter | Gaussian high-pass, Gaussian highpass, Gaussian residual, GAUS | gaussiano pasaaltos, residual gaussiano | Gaussiano passa-alta, residual gaussiano |
| Horizontal integration — easting | X integration, INTGX, horizontal integral X | integración en X, integración horizontal este-oeste | integração em X, integração horizontal leste-oeste |
| Horizontal integration — northing | Y integration, INTGY, horizontal integral Y | integración en Y, integración horizontal norte-sur | integração em Y, integração horizontal norte-sul |
| Ideal band reject | ideal notch, ideal band-stop, band reject, NOTCH | rechazo de banda ideal, supresor de banda | rejeita-faixa ideal, rejeição de banda |
| Ideal band-pass | band-pass, bandpass, BPAS, ideal band filter | pasabanda ideal, paso de banda, filtro de banda | passa-banda ideal, passa-faixa, filtro de banda |
| Magnetic pseudogravity — Vertical integration after phase correction | pseudogravity, pseudo-gravity, GPSD, magnetic to gravity transform | pseudogravedad, transformación magnética a gravedad | pseudogravidade, transformação magnética em gravidade |
| Matched filter (shallow / deep layer) | matched filtering, layered matched filter, depth separation, spectral matched filter | filtro adaptado, filtro casado, separación espectral por profundidad | filtro casado, filtro adaptado, separação espectral por profundidade |
| Nine-point binomial smoothing | Hanning, nine-point smoothing, 3x3 convolution, binomial filter, GRIDHANN | suavizado Hanning, suavizado de nueve puntos, filtro binomial | suavização Hanning, suavização de nove pontos, filtro binomial |
| Radiometric despike — local median/MAD | despike, spike removal, median absolute deviation, MAD, gamma ray spikes | despike, eliminación de picos, desviación absoluta mediana, picos radiométricos | despike, remoção de picos, desvio absoluto mediano, picos radiométricos |
| Regional — Gaussian low-pass | Gaussian low-pass, Gaussian lowpass, Gaussian regional, regional separation, GAUS | gaussiano pasabajos, regional gaussiano, separación regional | Gaussiano passa-baixa, regional gaussiano, separação regional |
| Residual — Field minus upward continuation | residual anomaly, regional residual separation, continuation residual | anomalía residual, separación regional residual, residual por continuación | anomalia residual, separação regional residual, residual por continuação |
| RTE — Reduction to the equator (IGRF-14 / manual, stabilized) | reduction to equator, reduction to the equator, reduced to equator, RTE, REDE | reducción al ecuador, reducido al ecuador, reducción al ecuador magnético | redução ao equador, reduzido ao equador, redução ao equador magnético |
| RTP — Reduction to the pole (IGRF-14 / manual, stabilized) | reduction to the pole, reduction to pole, reduced to pole, RTP, reduce to magnetic pole | reducción al polo, reducido al polo, reducción al polo magnético | redução ao polo, reduzido ao polo, redução ao polo magnético |
| RTP — Reduction to the pole (manual Harmonica) | reduction to the pole, reduction to pole, reduced to pole, RTP, reduce to magnetic pole | reducción al polo, reducido al polo, reducción al polo magnético | redução ao polo, reduzido ao polo, redução ao polo magnético |
| TDX — Horizontal tilt angle | TDX, horizontal tilt, horizontal tilt angle | inclinación horizontal, ángulo tilt horizontal | inclinação horizontal, ângulo tilt horizontal |
| TGA — Total gradient amplitude | analytic signal, analytical signal, ASIG, AS, TGA, total gradient, 3D analytic signal, GRIDASIG | señal analítica, amplitud de la señal analítica, gradiente total | sinal analítico, amplitude do sinal analítico, gradiente total |
| THDR — Total horizontal derivative | horizontal gradient magnitude, HGM, total horizontal derivative, THD, THDR, THG | gradiente horizontal total, magnitud del gradiente horizontal, derivada horizontal total | gradiente horizontal total, magnitude do gradiente horizontal, derivada horizontal total |
| Theta map — Theta angle | theta, theta map, theta angle, cosine theta | mapa theta, ángulo theta, coseno theta | mapa theta, ângulo theta, cosseno theta |
| Tilt angle | tilt derivative, tilt angle, TDR, TILT, theta, TILTDRV | inclinación, derivada tilt, ángulo tilt, inclinación del campo potencial | inclinação, derivada tilt, ângulo tilt, inclinação do campo potencial |
| Transform magnetic field direction | magnetic field direction transform, transform from magnetic pole, TRFP, phase transform | transformación de dirección magnética, transformación desde el polo, cambio de fase | transformação da direção magnética, transformação a partir do polo, mudança de fase |
| UC — Upward continuation | upward continuation, UC, CNUP, continuation to higher elevation | continuación ascendente, prolongación ascendente, prolongación hacia arriba | continuação ascendente, prolongamento ascendente, continuação para cima |
| Vertical derivative, upward positive (configurable FFT) | DRVXYZ, Fourier Z derivative, FFT vertical derivative, upward derivative | derivada vertical espectral, derivada Fourier en Z | derivada vertical espectral, derivada Fourier em Z |
| Vertical integration (downward-positive convention) | vertical integration, INTG, inverse vertical derivative, 1/k | integración vertical, antiderivada vertical, inversa de la derivada vertical | integração vertical, antiderivada vertical, inversa da derivada vertical |
| Windowed sinc grid interpolation (Lanczos) | sinc interpolation, Lanczos, band-limited resampling | interpolación sinc, remuestreo Lanczos, remuestreo de banda limitada | interpolação sinc, reamostragem Lanczos, reamostragem de banda limitada |
