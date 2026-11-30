# Shared scientific core: current 1.2.0 and extraction history

## Current 1.2.0 contract

Distribution terraworkbench 1.2.0, import terraworkbench_core, stable facade terraworkbench_core.api and CLI terraworkbench. The stable facade is terraworkbench_core.api; compatible additions are allowed in 1.x. Removal or incompatible changes require a major version and at least one preceding minor release with DeprecationWarning. Runtime units, signed removed components and provenance are explicit. Profile editing creates versions; the table preview does not edit source cells.

The plugin declares QGIS 3.44–3.99; only QGIS 3.44.12 on Windows has been tested. GeoRamp is the declared QGIS plugin dependency. Installation from ZIP may require it separately. External scientific dependencies are diagnosed in the active QGIS profile, preserving host Python/Qt/GDAL packages. Installing the standalone package does not install the plugin or QGIS.

Profile editing publishes derived channel versions; the paginated table is a preview and does not overwrite source cells. Original channels remain immutable. Connected jobs cover magnetics and gravity, including gravity reduction, leveling, gridding and gravity filters. Radiometry uses individual tools. Version 1.3.0 is the announced target for a 3D view, connected 3D multiheight worms, connected radiometry workflows, out-of-core processing, QGIS 4 and Android; these are outside 1.2.0.

The [package guide](../manuals/en/25_api_workflows.md), [source inventory](../reference/api/core_inventory.json) and [QGIS catalogue](../reference/catalogues/qgis_en.md) describe the integrated state. Earlier extraction descriptions below are historical milestones; they do not override the 1.2.0 contract. Numerical tests are software evidence, not independent geological validation.

## Historical extraction milestones

The October 26 follow-up adds standalone acquisition/QC, IGRF, finite-DEM
terrain and horizontal coordinate APIs. See [acquisition APIs](standalone_acquisition.md)
for units, optional engines and the remaining host/scale boundaries.

Install the standalone distribution with python -m pip install . from this
repository, or install its wheel. Only terraworkbench_core is distributed;
the QGIS plugin, private data and validation datasets are not in the wheel.
NumPy and SciPy are required; pip install '.[prisms]' adds Harmonica for the
finite-prism isostatic model. The FFT implementation does not need that extra.

    from terraworkbench_core.gravity_corrections import normal_gravity_grs80
    print(normal_gravity_grs80([0., 45., 90.]))

The first extraction covers spectral filters, basic processing, gridding,
channel filters, magnetic pipelines/corrections, line leveling, gravity
reductions, isostasy and radiometry. Numerical implementations live in exactly one place.
Legacy root modules forward imports to the bundled core so existing QGIS
algorithm identifiers and recipes keep working. The QGIS ZIP includes its
own core and does not depend on a separately installed package.

The scientific package must not import QGIS, Qt or plugin adapters, directly
or indirectly. Tests enforce imports with QGIS and Qt blocked. The initial 0.1 extraction did not promise stable public APIs. For 1.2.0 the supported facade is terraworkbench_core.api; implementation modules retain their individual status.

The inversion engine is also available in the core; see [standalone inversion](standalone_inversion.md).

Source-depth interpretation now includes Euler, Werner and profile SPI; see [methods and limits](../reference/methods/source_depth.md).

SurveyStore, survey_text_import and database-to-grid orchestration now live in the
core. Historical root imports remain compatibility adapters, with the same
SQLite catalogue/Parquet format and channel version ancestry. The optional
storage extra declares pyarrow. Raster export still requires a compatible
native GDAL installation, loaded only when invoked, not bundled in the wheel.
Installed-wheel checks cover import, column selection, formulas, geometry/CRS
metadata and channel lineage without QGIS or checkout access; they do not
certify an independently installed GDAL export stack.
The historical terraworkbench_core.text_import table API remains unchanged;
its pandas reader uses the optional tables extra. The root text_import module
continues to expose the survey parser, not the different historical table API.

Not yet extracted: remaining GDAL/raster and CRS adapters, some other kernels,
and remaining scientific orchestration in Processing wrappers.
This is not a complete standalone replacement for every QGIS workflow.
Android/ARM compilation, mobile bridges and performance are not validated.
No proprietary numerical equivalence is implied.

## Radiometric profile processing

radiometry.live_time_correction accepts interval-normalized count rates and
measured live time in milliseconds. It is separate from the non-paralyzable
dead-time model. Zero, missing or over-interval live times produce NaN; raw
negative rates are rejected. Do not correct a live-time-normalized rate twice.

radiometry.accumulated_profile_ratios requires explicit K/U/Th sum thresholds,
minimum potassium and maximum radius per side. It grows centered windows until
all three thresholds are reached; insufficient support remains NaN. Edges use
available samples. Missing, negative and low-K samples break a segment. Profile
IDs must additionally distinguish acquisition time gaps. Outputs contain ratios,
sample counts and a serializable recipe. This policy is deliberately explicit,
not a recovered historical algorithm. Inputs are concentration channels, not
raw detector counts. It currently operates on arrays in memory.

These APIs are not all exposed as specialised QGIS forms or SurveyStore
operations. Registered operations are also available through the advanced
JSON/NPZ Core console; this does not imply a discipline-specific workflow.
Raw-spectrum NASVD and covariance-aware processing
are now implemented separately in radiometric_spectra. radiometric_radon adds
a calibrated paired-detector temporal proxy with conditional uncertainty;
full atmospheric-radon reconstruction remains pending. Existing QGIS radiometry
retains its behavior.

## Standalone expansion

The new operation catalog provides spectral interpretation, equivalent sources,
gravity tensors/network adjustment, raw-spectrum radiometry, electrical/IP
primitives, layered DC/FDEM/TEM/MT and linear inversion diagnostics. See
[implementation and limitations](../research/core_expansion_implementation.md). The 128-item
research backlog is not a list of completed methods. New operations remain
experimental and require independent field validation.

## Processing extraction for the 1.1 series

Preprocessing now exposes repeat_line_quality, line_spacing_from_points and
drape_quality. Supply projected metre coordinates and a common vertical datum
for platform and DEM heights. QGIS obtains layer geometries and DEM samples.

DistanceGridder evaluates IDW or nearest-neighbour values in batches.
line_processing samples and corrects crossovers after the host computes
intersections and along-line distances. isostasy assembles Airy residuals
from downward root gravity, in mGal.

spectral contains derivative, complement and pseudogravity transfers.
Install the harmonica extra for harmonica_grid_filter, shared magnetic and
gravity gradient products, or equivalent-source continuation with holdout.
Gradient azimuth is clockwise from grid north. microlevel_grid exposes the
directional correction on a complete grid with metre pixel sizes.
radiometry.correct_survey_record applies the calibrated K/eU/eTh sequence.

Processing identifiers, parameter names and output fields remain stable.
Host responsibilities include CRS, raster orientation, NoData, attributes and
feedback. The extraction covers these named capabilities.

## Second Processing extraction round

inversion.estimate_standard_deviations exposes the historical uniform 5% of
population standard deviation, floored at 1e-6 in data units. Pass retained
finite observations. Explicit uncertainty fields remain authoritative.
inversion.normalized_rms returns the dimensionless RMS of normalized residuals;
the single and joint solvers and Processing summaries use this same function.
default_observation_sigma preserves the preliminary per-record screening default.

spectral.nearest_fill_workspace fills only the FFT working array, using SciPy
EDT pixel-distance tie ordering. A boolean mask can include finite NoData values.
The host restores the source mask and orientation after processing; the filled
workspace is not an interpolated survey product.

gravity_corrections.bouguer_plate_correction owns the optional Harmonica plate
call for positive land and negative bathymetric heights in metres and densities
in kg/m3, returning mGal. The host initializes managed dependency discovery.
geomagnetism.igrf_direction_elements returns scalar total/horizontal intensity
in nT and declination/down-positive inclination in degrees at a geodetic point
and height in km. It shares IGRF validation and magnetic_elements; the scalar
math mode preserves historical RTP/RTE rounding, while the default array path
retains point-survey rounding.

preprocessing.igrf_residual_records composes ENDown elements and observed minus
IGRF total intensity. flight_record_quality, flight_quality_summary and
base_station_summary own QC flag composition and finite-only statistics.
survey_corrections.magnetic_line_corrections owns lag, Hampel, base subtraction
and heading addition in their original order. gravity_line_terms and
gravity_record_correction own drift/Eotvos terms and record composition;
survey_drift_reference supplies one survey-wide time origin. Drift rate is
mGal/hour, time is seconds, and velocities use projected metre coordinates
rotated by the supplied grid convergence. Missing tide values retain the
historical error; use zero when the correction is unused.

gridding_methods.suggest_survey_cell_size selects bidirectional line spacing,
existing flight-line spacing estimation, or square-root bounding-box area per
observation. No CRS conversion is performed. Processing identifiers, recipes,
field names, units and EN/ES/PT strings remain unchanged.

Delimited-grid axis checks and XYZ-to-cell assignment remain I/O: they reject
duplicates, incomplete or irregular grids and preserve every finite input
value without averaging or interpolation. Hillshade statistics select only
the display range. The local development document PROCESSING_CORE_OWNERSHIP.md
records the ownership boundaries; it is excluded from the public documentation.

The expanded host inventory also records two remaining elementary calculations
outside these requested kernels: inversion CSV residual subtraction and
automatic-lag timestamp correction. These are pending extraction; this round
does not establish that every Processing adapter is pure I/O.
