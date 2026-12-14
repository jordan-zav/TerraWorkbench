# Changelog

## 1.4.2 — 2026-12-14

- Documentation and code no longer carry internal project references. Internal research notes are no longer published; the Core implementation scope moves to the methods reference. Magnetic product provenance now records the terra-magnetic-2 and terra-filters-4 revisions. A new check keeps internal names and folders out of the public export.

[Full 1.4.2 release notes](https://github.com/jordan-zav/TerraWorkbench/blob/v1.4.2/docs/releases/en/1.4.2.md)

## 1.4.1 — 2026-12-13

- The plugin passes the QGIS plugin repository security scan. PDAL point export and the Geosoft voxel reader run their helper programs through QProcess, keep cancellation and report the helper output on failure. The geodetic north diagram keeps both geodetic rays when the survey date or transform is invalid.

[Full 1.4.1 release notes](https://github.com/jordan-zav/TerraWorkbench/blob/v1.4.1/docs/releases/en/1.4.1.md)

## 1.4.0 — 2026-12-13

- Headless magnetograms and geophysical maps gain cartographic frames, four-sided coordinates, a north arrow, a scale bar and GeoRamp metadata.
- The report and sweep commands export interactive standalone HTML and save independent workflow runs across parameter values.
- QGIS improves plot guidance, workflow report export and publication exports from the profile viewer.
- Product styles follow filter priority. Bouguer and residual isostatic anomalies use blue_white_red. The isobouguer alias selects the residual isostatic anomaly preset.
- Geophysical sheets and magnetograms share English, Spanish and Portuguese labels, automatic page orientation and a geodetic north diagram with grid convergence and optional magnetic declination. Wide sheets centre the map and its horizontal colour bar as a group.
- The QGIS 3D inversion viewer adds a graduated cage, a grid-north arrow and a publication-white background. Its API accepts a raster for draping over recorded terrain.
- QGIS and TerraWorkbench Desktop build, validate and run Core workflow DAGs. Command-line graph tools inspect operation ports, recipes and saved runs or compile a graph into a recipe. Workspace lineage follows recorded channel versions, processing steps and products.
- **TerraWorkbench Workflow** includes **Quick Plot**. It exports a regular single-band raster as a PNG sheet or grids survey points and line vertices by multilevel minimum curvature, adds the styled GeoTIFF to QGIS and opens the sheet.
- The 3D inversion viewer adds independent Easting, Northing and Elevation or Depth planes, volume clipping and a curtain drawn on the QGIS map. It exports a section sheet and sampled section data, model blocks as CSV and isosurfaces as OBJ. Context can include drillhole traces, flight lines, a DEM and draped rasters. The viewer reports the availability of the optional OpenLog and Geoscience QGIS plugins and links to their resources.
- The integrated QGIS 3D scene combines multiple results and imported geometry, with project persistence and native QGIS 3D layers. Scene controls include preset and named camera views, a model-coordinate clip box, directional lighting, individually offset surfaces, raster maps on planes, attribute-scaled points and fault ribbons. Orbits and saved-view tours export PNG frames and can use FFmpeg to encode MP4.
- The 3D file import wizard identifies volume, surface, point, point-cloud and drillhole inputs. It supports per-file field mapping and spatial references, flags mixed vertical references and offers a local PROJ geoid conversion for supported inputs. For drillhole tables, it prepares field assignments for the external OpenLog importer.
- Queued scene updates, bounded display geometry, safe-mode recovery and a diagnostic report support repeated scene changes and recovery after an unexpected exit.
- The English, Spanish and Portuguese manuals, guides, dataset notes, handbooks and release notes use language-specific paths. The QGIS manual reader resolves previous paths, and documentation distinguishes bundled figures from figures fetched from the public source.
- The integrated scene adds feature identification, distance and depth measurements, sensor-height flight lines, stacked profiles, terrain sections and a scale bar.
- The scene exports a glTF binary (GLB) and a standalone interactive HTML viewer with localized layer names and readable axis ticks. Point export writes LAS or LAZ with the scene CRS and original elevations, including flight stations and active model-cell centres.
- RGB rasters and geophysical grids appear as terrain drapes, fixed or floating planes, or 2.5D surfaces. QGIS 2D layers can use native elevation and draping. Histogram equalization and hillshade improve contrast, and the draped texture is sampled independently of the terrain mesh.
- The scene downloads Copernicus GLO-30 for the area. The survey DEM subtracts radar height from GPS elevation, checks the result against Copernicus and reports sensor clearance. A local PROJ grid converts WGS 84 ellipsoidal heights to EGM2008. A known local geoid undulation can also be entered.
- Joint inversion transects carry a declared CRS and recover older profiles. The coupling weight uses scientific notation, and the inversion review separates the gravity fit from the joint summary.
- The scene saves and reopens without repeated growth of the QGIS project XML and releases replaced 3D dialogs when reloaded. A simplified interface uses QGIS theme colours and improves contrast in dark themes.
- TerraWorkbench can check for updates when QGIS starts and shows release notes. Drillhole tools report available OpenLog and Geoscience updates through the QGIS catalogue.
- The English, Spanish and Portuguese manuals include verified screenshots for inversion, joint transects and the integrated 3D viewer.

[Full 1.4.0 release notes](https://github.com/jordan-zav/TerraWorkbench/blob/v1.4.0/docs/releases/en/1.4.0.md)

## 1.3.3 — 2026-12-08

- Added queued drag-and-drop import in QGIS and Desktop for Geosoft .grd, .gdb (detecting existing verified .twarchive copies without launching GX) and .twarchive. The QGIS queue also accepts .gxf, line .xyz and viewer_manifest.json.
- Added survey layer context shortcuts to jump straight to the database or profiles, and the interactive database/channel Workflow graph with updated EN/ES/PT documentation.

## 1.3.2 — 2026-12-03

- Removed obsolete manual pages and retained redirects for older links inside the QGIS manual reader. The English, Spanish and Portuguese manuals use their canonical chapter paths.

## 1.3.1 — 2026-12-03

Manual chapter paths now match the language. The QGIS reader follows the new routes and resolves previous local links. Field tutorials put the download, exact input and first operation at the beginning. Hydraulic and Toodoggone use the NRCan/Seequent viewer.

## 1.3.0 — 2026-12-03

See the [1.3.0 release notes](docs/releases/en/1.3.0.md).

## 1.2.0 — 2026-12-01

- Connected gamma-ray spectrometry workflow (QC, live time, aircraft/cosmic/radon backgrounds, stripping, height, concentrations and dose, ratios, levelling and gridding) following IAEA-TECDOC-1363.
- Gravity: computed Earth tide (Longman 1959, within 4.6 µGal of ETERNA/HW95), multi-base network adjustment with residuals, and coastal/marine complete Bouguer.
- Portable processing history embedded in every GeoTIFF, inherited from the source table to the last filter, with a localized viewer, logs per run and recipe reload.
- Magnetic vector inversion now regularizes components separately by default; direction recovery matches SimPEG.
- Microleveling wavelengths follow the measured line spacing; layer names keep the user's name and list every applied filter; smoother close-up hillshade.
- Validated from line data against public NRCan surveys (Hydraulic, Toodoggone River); fixes to GDB line channels, coordinates and crossover rejection.

- Updated the optional MIRAGE engine to 1.4.1.
- Added read-only survey properties with import metadata, coverage, channel inventory and JSON/CSV export (EN/ES/PT).

- Inversion viewer and linked map profiles: Model/Slice/Section/Color/Data tabs, XYZ/property probes, depth playback, variant comparison and GeoTIFF/PNG/SVG/CSV exports. Recorded-fit review includes observed/predicted/residual maps, normalized residuals, parity plots and portable HTML reports.
- Native QGIS 3D inversion scenes: bounded isosurfaces, sampled voxel centres, MVI arrows, mesh bounds, terrain and movable sections. Persistent GeoPackage scenes, cancellable tasks and explicit display exaggeration preserve canonical model values and coordinates.
- 69 filters, including apparent susceptibility, flight-line decorrugation and a matched filter for shallow/deep source separation, with documented assumptions and limits. Directional DWT and live previews complement the filter stack.
- Oasis-style survey databases with 45 reviewed tools: Geosoft XYZ section import, immutable channel versions, persistent formats/units, channel operations, line renumbering/reversal/clipping/resampling, projected distance/speed and channel-labelled CSV reports. Proprietary GDB access remains optional and separately licensed.
- Reference for 142 tools in English, Spanish and Portuguese, updated guides and runnable notebooks. The standalone terraworkbench 1.2.0 distribution retains the terraworkbench_core import, stable API facade and CLI.
- Perceptual color ramps, shared physical color state across 2D/3D and GeoRamp, P2–P98 defaults and signed MVI limits, editable histogram limits, compact units and independent terrain opacity. Display changes preserve original arrays; 3D lifecycle and cancellation have been hardened.

- Prefer TGA / AS — Total gradient amplitude (analytic signal) for the magnetic amplitude filter; retain saved algorithm and recipe keys.

### Added

Professional inversion exploration controls: Model/Slice/Section/Color/Data tabs,
resizable section viewport, linked XYZ/property probes, depth playback, lossless
horizontal GeoTIFF publication and PNG/SVG/CSV section exports. Integrated ramps,
positive logarithmic display, opacity and cell histograms with 2–98 % limits.
Recorded-fit review adds shared-scale observed/predicted/residual maps, normalized
residual histogram, parity plot and a portable HTML report. Native 3D companion
controls update representation, threshold, opacity, display exaggeration, layer
visibility and movable X/Y/Z sections without replacing the camera/canvas; preset
views and Qt3D image capture include physical color and perspective scale legends.

The inversion profile now has a matching trace on the map. MIRAGE lineaments use light strokes with dark casing for readability over raster backgrounds. The viewer includes integrated color ramps and access to GeoRamp.

The 1.2.0 release connects acquisition roles, clocks and heights, map-based QC flags, chained magnetic corrections, accepted lag/heading calibrations, leveling and versioned result channels. It adds multisensor UAV compensation, inversion sections with guided fit review, Euler/Werner/SPI from layers, campaign map templates, optional external MIRAGE lineaments, directional DWT and functional dependency diagnostics. The independent distribution is terraworkbench 1.2.0, imported as terraworkbench_core, with the stable terraworkbench_core.api facade and the terraworkbench command.

The **RTP + Tilt** shortcut computes both rasters with up to 10 km of available
survey data around the requested extent. Central differences are optional for
horizontal derivatives. The independent Tilt filter offers both sign conventions.
Crossover leveling can weight adjacent lines from different flights. Bidirectional
gridding accepts a measured transverse gradient channel in nT/m with a fixed 25 %
blend and falls back to PCHIP where measurements are missing.

Survey Properties opens with the inventory and calculates flight metrics, an
estimated area and a cancelable detailed area on demand. The Search Phase III
tutorial covers the Kemess workflow in English, Spanish and Portuguese.

### Changed

The stable facade is terraworkbench_core.api; compatible additions are allowed in 1.x. Removal or incompatible changes require a major version and at least one preceding minor release with DeprecationWarning. Runtime units, signed removed components and provenance are explicit. Profile editing creates versions; the table preview does not edit source cells.

Batch GDB imports report progress and support cancellation. The GX reader limits
its wait and provides a sign-in prompt when needed. Gridding reads directly from
the survey store. Text import detects numeric time and suggests channel units.
Flight QC prepares map points faster, includes time and reports counts by check.
Profile comparison supports channels with undeclared units and a difference mode.
Filtered layers show the input grid and filter chain in their names. Gridding
suggests a masking distance and automatic IGRF RTP uses the survey date when available.

### Fixed

Viewer Cancel follows active tasks. Section axes and compact color labels fit
their viewport. Fit NPZ arrays also feed residual inspection. Explicit 3D release
disconnects destruction callbacks before Qt host teardown. Canonical inversion
arrays and scene XYZ are preserved by presentation changes.

Historical standalone fit arrays retain their recorded coordinate frame unless
an explicit fit_frame.json declares a metre translation and CRS tied to the
source SHA-256. Undeclared standalone coordinates are not published as survey
point layers. Recorded predictions and source arrays are never modified.

Queued load cancellation uses the host task wrapper completion hook, avoiding
a dangling termination-signal closure after rapid load/cancel/model changes.

3D shutdown cancels pending scene work, stops map synchronization callbacks and releases native views on the GUI thread before host teardown.

Dependency installation resolves against the active host/profile and installs only missing resolved distributions, avoiding replacement of loaded Windows DLLs when adding inversion after the base stack.

Improved QC flag legends and per-line/sensor summaries, dependency diagnostics and host-binary protection, viewer ticks and numeric precision, and consistent unit aliases/sidecars. MIRAGE outputs use staging and a complete/failed/cancelled journal; cooperative cancellation preserves diagnostics. Journal completion marks a valid output set, not filesystem-wide atomicity.

### Compatibility

The plugin declares QGIS 3.44–3.99; only QGIS 3.44.12 on Windows has been tested. GeoRamp is an optional QGIS colour editor; built-in ramps work without it. External scientific dependencies are diagnosed in the active QGIS profile, preserving host Python/Qt/GDAL packages. Installing the standalone package does not install the plugin or QGIS.

 Python >=3.10, NumPy >=1.23,<3 and SciPy >=1.12,<2. Inversion and lineaments require Python >=3.11; their markers exclude the engines on 3.10. MIRAGE additionally needs NumPy >=1.26. The all extra includes portable engines and excludes native-export: GDAL needs a separately installed compatible native library. The [package, extras, API and CLI guide](docs/manuals/en/25_api_workflows.md) documents capabilities, errors and examples.

### Migration

The old internal distribution name terraworkbench-core/0.1.0 is replaced by terraworkbench/1.2.0; the import terraworkbench_core remains. New integrations use the api facade. Existing workspace formats and original channels are preserved; recipes pin input versions and accepted calibration hashes. Old inversion NPZ files need original mesh geometry and a declared CRS before conversion. Manifests remain with models. No version DOI has been assigned; the concept DOI remains unchanged.

### Limits

Profile editing publishes derived channel versions; the paginated table is a preview and does not overwrite source cells. Original channels remain immutable. Connected jobs cover magnetics and gravity, including gravity reduction, leveling, gridding and gravity filters. Radiometry uses individual tools. Version 1.3.0 is the announced target for connected 3D multiheight worms, connected radiometry workflows, out-of-core processing, QGIS 4 and Android; these are outside 1.2.0.

Version 1.2.0 is prepared for publication with release date 22 November 2026; both plugin and standalone distribution use 1.2.0. Experimental methods retain their documented limits. The 1.2.0 version DOI is unassigned; [CITATION.cff](CITATION.cff) keeps the concept DOI. Software tests and screenshots do not certify geological recovery. Independent scientific review of the new workflows remains necessary.

## 1.1.0

Adds axis tick marks to the profile viewer. Improves gridding robustness and warns when the requested grid scale is unsuitable for minimum curvature. Corrects IGRF and tilt processing. Preserves the mean by default in reduction to the pole (RTP), including the live filter preview. Adds live previews for the filter stack and recommends GeoRamp for color ramps.

API change: the optional smooth_least_squares_9x9 entry point now always raises NotImplementedError with EN/ES/PT migration guidance. The GX example coefficient table and its source/coefficient constants have been removed from the distributed Core. Callers must explicitly choose TerraWorkbench smooth_nine_point (binomial smoothing) or circular_median (nonlinear median); these alternatives do not claim numerical equivalence.

The README includes the real QGIS hero capture. Tellus A9 benchmark metadata and its download adapter retain the confirmed CC BY 4.0 attribution. Historical public validation records use the renamed classic_style.py provenance key while preserving all original source digest values and documenting the original record hashes.
