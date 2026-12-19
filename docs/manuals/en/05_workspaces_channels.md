# 5. Workspaces, channels, versions and lineage

[English](../en/05_workspaces_channels.md) · [Español](../es/05_bases_canales.md) · [Português](../pt/05_bancos_canais.md)

## Storage model

SurveyStore combines a SQLite catalogue and immutable Parquet files. The catalogue identifies databases, channels, versions and events. Parquet supports column and batch reads, so processing one variable need not load every channel. A workspace is a working unit, not a proprietary GDB file.

A database preserves row alignment. Column selection leaves that alignment intact. A mask or view filter restricts a query; it does not automatically reorder acquisition. Stored geometry identifies XY channels and CRS without transforming coordinates.

Survey maps treat tables without a line channel, and tables with station IDs or circuit headers, as station observations. The map retains circuit attributes, displays the Stations layer and outlines the convex envelope where the points enclose an area. The area spans gaps between stations. Station properties report observations and the envelope.

![Station observations and convex envelope](../assets/en/survey-station-properties.png)

## Your first database in the interface

Open **Databases…** in the TerraWorkbench Workflow or **Survey databases…** in QGIS's Raster menu. If the active layer belongs to a survey, the explorer selects that database. After importing text or a GDB, click **Open database** in the QGIS message bar to open the imported database at its first line. Create a new workspace in an empty folder and review the text import wizard before accepting.

Selecting a database opens a read-only sheet with every channel. Line, fiducial or time, X and Y come first. Remaining channels follow the database order. Headers show units and a tooltip with the source, type and version. The line search and arrows follow acquisition row order. An assigned line role takes precedence over name detection. Use the line channel button to override it. The line is read in small batches as you scroll. **All rows** uses paginated results and the existing view filters.

Use **Columns…** or the header context menu to change visible columns. The workspace remembers the visibility for each database. A table column or the sidebar selection can drive channel actions. **Profiles** follows the selected line and marked numeric channels. Clicking a row places a marker at its sample position. Keep the complete workspace folder when backing up products.

![Channel versions](../assets/en/linaje.svg)

Figure 2. Conceptual sources and derived channels. The input version, in addition to its name, determines the content processed.

## Append observations to an existing database

Select one database and choose **Database → Append to current database…**. Review the text import options or select a Parquet file. The full source schema must match the destination channels by name, type and unit. Parquet declares units in each field's unit metadata. The API option allow_missing_channels=True fills omitted destination channels with typed nulls. Rows retain file order and the catalogue publishes all new channel versions together. An append event records the source, row counts and version IDs.

## Add a survey to the QGIS map

In the text import assistant, review the X, Y and optional line roles and select the source CRS if it is missing. When coordinates and CRS are known, TerraWorkbench adds a survey group automatically. Select a database and choose **Add survey to map…** to rebuild it from a filtered selection or to assign missing coordinates and CRS in a single dialog.

The group contains Flight lines, Tie lines when present, Survey boundary and Samples. Endpoint labels appear as the map is zoomed in. Samples starts switched off and has its own scale limit. A database without a line channel receives only Samples and Survey boundary. The GeoPackage is saved under the workspace results directory. [Map geometry and classification rules](../../guides/technical/survey_map_layers.md).

Flight lines are dark gray and tie lines are dark orange. Both have a white halo and show arrows in acquisition direction at 1:150,000 or closer. Other lines are dotted. The boundary uses white and teal strokes with a subtle inward fade.


## Creating a derived variable

Name the quantity and unit first: mag_anomaly_nt, gravity_complete_bouguer_mgal or sensor_height_m. Add the distinguishing step when alternatives are needed, such as mag_anomaly_lowpass_nt. A label does not replace recorded parameters.

Formula expressions use a restricted arithmetic language. For example, c("field_nt") − c("main_field_nt") subtracts aligned channels. This is not a general Python interpreter and must not be used for imports or external instructions.

Derivation retains input versions. If content changed after recipe review, stop and review again. Duplicating a channel can alias the same immutable version without copying its full bytes; later versions evolve independently.

## Inspect the database workflow graph

1. Select one database and choose **Database → Workflow graph…**. The same action is available under **Channel**. Start with **All channels** to see the database, channel versions and the operations that produced or consumed them.
2. Follow the arrows from input channels through corrections and derived columns to published grids, filters and inversions. TerraWorkbench Workflow exports and hillshades loaded in the QGIS project also appear when their recorded history points to a registered product. An inversion that consumes point observations branches from its channel.
3. Click a box to inspect its timestamp, parameters, units, metadata, outputs and warnings. Open **Log** to read the associated file when available. Use **Fit graph**, zoom and drag the background to navigate.
4. Choose a channel to keep its upstream path and the operations downstream of its versions. Switch channels to compare parameters and outputs across workflows. For editing or reusing a channel recipe, use **Channel pipeline…**.

**Export diagram…** saves the displayed graph as SVG or PNG. The export follows the active channel filter.

In TerraWorkbench Desktop, select a database and open **Workflow graph…** from the Survey menu. Use the channel selector to filter the recorded lineage and select a node to inspect its parameters, outputs and available log.

## Publishing external calculations

publish_channels receives arrays matching database row count, a unit per output, exact versions of the channels used and provenance naming the operation. Output names must be new. Outputs publish together transactionally; NaN becomes null, while infinity or incompatible lengths are rejected.

Recording parameters, libraries and engine makes them visible in the lineage inspector. Include topography, inducing-field and selection channels if they contributed, even when they do not appear directly in the final formula.

## Capacity and safe work

Total database capacity differs from a filter's per-run limit. Channel filtering supports up to three million samples per continuous run, subject to other budgets. A multi-line database can contain more rows. Do not concatenate lines to bypass continuity controls.

The published-array budget bounds their combined float64 size; it is not a process RAM limit and excludes engine buffers. Keep originals separate from derived files and back up catalogue and Parquet coherently.

See [workspaces](../../guides/technical/survey_workspaces.md), [explorer](../../guides/technical/survey_explorer.md) and [evidence contracts](../../guides/technical/api_evidence.md).

## Related implementation

[survey_store](../../../terraworkbench_core/survey_store.py), [survey_explorer](../../../terraworkbench_core/survey_explorer.py), [survey_recipes](../../../terraworkbench_core/survey_recipes.py)

## Line profiles

Choose a line in the survey sheet and click **Profiles**. The QGIS toolbar action **Open survey profiles** opens the panel at the active, last used or first available line. Use **Pick on map** inside the panel to click a survey line, or select a line or sample feature. The dock marks the closest sample to the map position. Hover over a profile to mark the original sample on the map.

Check the channels to display. Each track has its own vertical scale. Choose fiducial or cumulative distance in meters according to the database fields and CRS. Use the wheel to zoom, right drag to pan, and press the left and right arrow keys over the plot to move between lines.

Click to select one sample or left drag to select an interval. Edit the active track with **Dummy**, **Undo**, and **Redo**. **Interpolate** fills bounded gaps on the current axis using linear or Akima interpolation. Without a selection it considers the entire line. Akima requires five distinct valid positions. Statistics use every sample in the interval.

Use **Tools** to preview spikes with a five-sample window and either a MAD multiplier or an absolute threshold in channel units. Apply the preview to mark those samples dummy. The centred fourth difference highlights rapid changes in acquisition order. **Save channel** publishes edits across the visited lines of the active channel under a new name and records the source, versions and operations in the catalogue. Other samples retain their source values.

## Connected jobs and acquisition calibration

In the workspace actions choose **Connected survey job**. Add reviewed steps with channel selectors: normalize clocks, segment the original track, QC, arithmetic combinations, magnetic corrections, IGRF, leveling, full-survey gridding, microleveling, magnetic filters and inversion. Select previous outputs directly; intermediate files stay inside the workspace. Original channels remain immutable, and every numerical output has exactly the original row count. Missing or unconstrained observations remain null. Raster and model artifacts are linked to the job, and completed models open in the inversion viewer.

Choose **Save recipe** and a name. Recipes pin source versions, units/types, base inputs and accepted calibration hashes. Loading and extending a saved recipe retains these pins. A changed source stops execution and requires a new review. Repeating creates distinct channel versions and a new job record; completed steps survive cancellation or failure. Jobs also run through Processing terraworkbench:survey_job. Preserve the entire workspace for portability, including recipes, calibrations, scenarios and results.

Open **Controls, lag and heading** while using the survey map. Select actual control line features to publish an explicit control mask, or original sample features/a navigation pass for calibration. A transit or a perpendicular navigation segment is never automatically accepted as a control. The map records original row identities and source versions; stale layers must be rebuilt. Leveling uses measured intersections with explicitly accepted controls; unconstrained lines are null, and the constant solver uses a zero-mean gauge rather than treating control values as an absolute datum.

Lag uses an independent physical reference over one contiguous pass: positive delay samples input(t + lag), negative delay samples earlier; edges are null and gaps are not bridged. Heading angles increase clockwise from true north. Grid headings require explicit CRS convergence conversion. The fitted additive correction is c·cos(azimuth) + s·sin(azimuth); the nuisance DC offset is reported separately and is not applied. Review the before/after RMS and sample table, identify sensor and acquisition date, and document the physical reference. Saving a scenario does not accept a calibration. After reviewing, accept coefficients to reuse by matching sensor, date and field unit in magnetic job steps; original selected rows, timestamps and source versions are retained.

Base stations are workspace databases with declared clocks and either total field or three vector components. Normalize survey and base to continuous GPS seconds since 1980. Repeated station times require an explicit mean policy; there is no guessed clock offset or extrapolation. Coverage must include every finite survey timestamp, including observations inside a base gap; an incompatible clock, uncovered endpoint or excessive interior gap stops the job with a cause.

Declare projected metre CRS, ellipsoidal sensor heights, grid cell/radius and inversion mesh/budgets explicitly. Grids cover the full finite survey extent; increasing cell size is an explicit resolution choice, not an ROI. Microleveling subtracts sampled corrugation from original points. Inversion takes all finite original point observations of the selected channel, never implicit grid decimation. Check QC, support masks, stopping diagnostics and data limitations: numerical completion alone is not geological acceptance. Missing certified controls, acquisition references, station clocks or terrain are limitations of a dataset, and must not be replaced with invented calibration.

Implementation: [survey_jobs](../../../terraworkbench_core/survey_jobs.py), [survey_job_products](../../../terraworkbench_core/survey_job_products.py), [survey_calibration](../../../terraworkbench_core/survey_calibration.py).


## UAV compensation by sensor and date

Import the original through **Review text import**, declaring nulls, field units in nT, clock scale, sensor/date roles and sensor positions. Long format has one sensor per row. For wide format choose **Prepare wide sensors**, add one row per sensor and select its scalar, body X/Y/Z, time and positions. A new long database retains all original columns and source_row; sensor_id keeps lexical IDs. Outputs use the sensor_ prefix to avoid replacing original columns. Navigation is shared only when explicitly omitted. Declare a common height datum and a projected metre CRS. Different mapped units are rejected.

Open the calibration database and choose **UAV sensor compensation**. Select one sensor ID and calibration/acquisition date, its own observed and body-vector channels, its independent reference channel or declared constant in nT, and evidence for the reference. Normalize clocks to ordered unique seconds; specify the maximum gap. TL derivatives split at invalid vectors and temporal gaps. Static vector norm calibration does not identify absolute orientation. Earth-reoriented vectors do not replace body-frame acquisition vectors. Confirm a genuinely independent low-gradient maneuver before estimation. Repeat separately for every sensor/date.

Review the sample table, before/after RMS, vector ranges, rank and identifiable condition; the tooltip retains singular values, excitation by term and full diagnostics. TL may have gauge freedoms and regularization bias: matching the scalar field does not prove recovery of every coefficient. Retaining the calibration mean does not estimate a DC correction. A poor maneuver can reduce RMS while leaving coefficients poorly constrained. No fit is automatically validated. **Save scenario** preserves exploration separately; **Save accepted model** requires a new explicit review. Models retain coefficients, date, exact used source rows, input versions, field/time/vector ranges, condition and excitation.

In **Connected survey job**, add **Apply UAV sensor models** and select exactly one accepted model for every sensor/date. Bind the appropriate vectors and normalized time. Missing, mismatched, scenario or changed models stop execution; there is no fallback to another sensor. Corrected and removed channels are versioned and can feed base corrections, IGRF and subsequent products. Before/after point maps are created separately for each sensor with identical colour ranges; their metadata retains fit diagnostics. Statistics distinguish calibration residual RMS from survey dispersion. When gridding long data, select the sensor channel and **Only this sensor ID** to create independent sensor grids. Never mix sensor observations silently.

Add **Synchronized sensor gradient** only with actual sensor positions, common height datum, projected metre CRS and exact normalized time/date pairs. The signed finite difference is (field_B − field_A) / distance along A to B, in nT/m, recorded on A rows. It is not a complete gradient vector and is not inferred from duplicated GNSS antenna positions. The baseline is saved in metres; unmatched rows remain null. Ambiguous repeated sensor/date/time keys and zero separation are rejected. Select one flight when timestamps repeat across flights.

![UAV compensation assistant, synthetic observations](../assets/en/uav_compensation.png)

The capture is a real QGIS 3.44.12 offscreen widget with known synthetic coefficients; it is not field validation. The Kulüke CC0 public flight already contains calibrated scalar/body channels and reoriented vectors. A further TL fit with a stationary reference and an assumed low-gradient maneuver is an experimental processing demonstration, not recovery of true acquisition interference. Field acceptance needs independent reference quality, maneuver coverage and held-out checks. A lower RMS alone never supplies those facts.

Implementation: [survey_compensation](../../../terraworkbench_core/survey_compensation.py), [solver](../../../terraworkbench_core/magnetic_compensation.py).

## Shared units and frames

| Quantity | Unit and frame |
| --- | --- |
| X/Y, cell size, baseline | m; explicitly declared projected CRS |
| Z and height | m; absolute positive-up elevation, with declared vertical datum; AGL needs matching terrain |
| Time | s; declared GPS/UTC/POSIX reference and explicit normalization; no guessed offset |
| Magnetic field / gradient | nT / nT/m |
| Gravity / inversion density contrast | mGal / g/cm3; explicitly named kg/m3 fields retain kg/m3 |
| Susceptibility / MVI | SI effective susceptibility; explicit _a_m fields are A/m and are not interchangeable |
| Direction | degrees unless explicitly radians; grid azimuth clockwise from grid north; geographic field/heading uses true north and explicit convergence conversion |
| Residual / lag | observed minus predicted; positive lag samples input(t + lag); missing support remains null |

Historical column names are preserved; display aliases and column sidecars carry units. No CRS, time offset or vertical datum is inferred from plausible magnitudes. Model depth is relative to the model top, not variable terrain.

## Menus and along-line operations

The Database / Line / Channel / Tools menu bar gathers existing database, line selection and type, channel and processing actions; the common buttons and Channel actions remain available.

Channel > Fill gaps creates a versioned channel using linear or natural cubic spline interpolation within each line segment, with a missing-sample or bracketing distance/time limit, without end extrapolation or filling larger gaps, and reports the number of values filled.

Channel > Resample / decimate creates a versioned channel in sample or metre intervals with optional averaging of finite values: it retains the result at the first source row of each occupied interval and leaves other rows null, without creating new coordinates.

Channel > Along-line derivative creates the first derivative with respect to distance in metres or time in seconds, using central differences inside and one-sided differences at the ends of each finite segment, with units such as nT/m or nT/s.

Channel > Histogram, beside Statistics, counts every finite sample under the active line and view filters, without restricting counts to the plotted profile points.

All three operations require a line channel, process all lines independently and record exact signal, line and axis versions in provenance; null line/axis, a line change or a non-increasing axis separates segments, and derivatives also split at null signal values. Physical axes must already be in metres or seconds; units are not converted. The limit is three million rows per database; tasks can be cancelled before publication and originals remain immutable.


## Channel calculator and line tools

| Menu | Input | Output | Limits |
| --- | --- | --- | --- |
| Channel > Calculate | Expression and named input channels | Derived channel with traceable input versions | Exact channel names and angles in radians. Invalid arithmetic yields nulls. |
| Line > Statistics by line | Numeric channel and line IDs | Report and full-precision CSV, with channel and units | Repeated IDs are grouped. Null IDs are skipped. |
| Line > Split lines | Line IDs, distinct X/Y in metres, distance and turn thresholds | Sequential IDs in a new channel | Line boundaries and null coordinates break segments. A 180° threshold disables turn splitting. |
| Line > Join adjacent lines | Two or more adjacent IDs and an unused target ID | New line channel | Only contiguous, unrepeated runs. The selector lists up to 10,000 IDs. |

## Whole-database operations and persistent formatting

| Menu | Input | Output | Limits |
| --- | --- | --- | --- |
| Database > Import > Text, CSV, XYZ or TSV | Geosoft XYZ text with Line and Tie sections | Database with section IDs and types in explicit section mode | Rejects ambiguous sections and irregular rows. Existing LINE columns are preserved in automatic detection. |
| Channel > Channel format and units | Channel, display precision and units | Persistent display settings | Stored and exported values retain full precision. |
| Line > Renumber lines | Prefix, first number and positive increment | New database with IDs assigned in first-appearance order | Repeated IDs keep their assigned number. Nulls and line types are preserved. |
| Line > Reverse line direction | Selected IDs or a grid azimuth | New database with channels reordered together | Azimuth mode requires a projected CRS. Clocks and fiducials are retained as recorded. |
| Database > Clip database by polygon | QGIS polygon layer and survey geometry | New database of observations inside or on the boundary | Holes and null coordinates are excluded. Empty or invalid results are rejected. |
| Database > Resample whole database | Station spacing by distance or time | New database with interpolated or decimated stations | Distance requires a projected CRS. No extrapolation, interpolation across gaps or anti-alias filtering. |
| Line > Line distance and speed | Projected survey geometry and optional clock in seconds | Distance (m) and optional speed (m/s) channels | Distance restarts at gaps and line breaks. Speed requires a positive time increment. |

Split and join support up to three million rows. Renumbering, reversing, clipping and resampling share a limit of three million rows and 256 MiB per operation. They process the entire database and preserve channel alignment, metadata and the original database.

See the [illustrated database and channels guide](../../guides/en/database_channels.md#whole-database-operations-and-persistent-formatting) for the workflow.


---

[Contents](README.md) · [Previous](04_importing.md) · [Next](06_profiles_qc.md)

After import, open **View properties** or select **Database > Survey properties…**. The database context menu and channel sheet open the same read-only dialog.

The inventory shows the source filename, row and null counts, extent and channels. It covers the full survey and is cached until channels or metadata change. The coordinates are shown in the survey CRS. Length and area are measured in metric coordinates.

**Calculate flight metrics** refines the line classification and calculates total length, mean sample and time intervals, nominal spacings and axial heading. A time interval requires a recognized time channel and units. **Estimate area** reports the method used. Sampled strips leave gaps open and can count overlaps twice. A convex hull can be used when there is no reliable strip width. **Calculate detailed area** builds the coverage boundary and can be canceled. The JSON and channel CSV export the current view of the inventory.

![Survey Properties for the bundled synthetic survey, with calculated flight metrics and both coverage areas.](../assets/en/release120-properties.png)

The active geometry and selected line channel take precedence over roles declared at import. Undeclared roles are blank unless resolved from map navigation. Geographic latitude and longitude can coexist with projected X/Y. The interface shows local import time and JSON retains UTC.
