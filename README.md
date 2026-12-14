<div align="center">
<img src="assets/branding/terraworkbench-icon.png" alt="TerraWorkbench" width="160">

# TerraWorkbench

The TerraWorkbench Workflow includes Live preview: editing parameters or moving the map updates a single temporary layer through the selected filter. F6 toggles before/after. Apply runs the whole stack at native resolution and records provenance. Preview uses an expanded screen-resolution window; regional wavelength filters can differ from the full result.

TerraWorkbench supports optional GeoRamp for interactive scientific palettes, colours and histograms. Built-in ramps work without it. Adjust colours (GeoRamp) opens the preview or input layer. When unavailable, Install GeoRamp opens the plugin manager and processing remains available. ZIP installations may need GeoRamp installed separately.

[![Status: source checkout](https://img.shields.io/badge/status-source%20checkout-475569)](#project-status)
[![Version 1.4.0](https://img.shields.io/badge/version-1.4.0-2563eb)](metadata.txt)
[![QGIS 3.44–3.x](https://img.shields.io/badge/QGIS-3.44%E2%80%933.x-589632?logo=qgis&logoColor=white)](metadata.txt)
[![Python Core ≥3.10; inversion ≥3.11](https://img.shields.io/badge/Python-Core%203.10%2B%20%7C%20inversion%203.11%2B-3776ab)](pyproject.toml)
[![2D dependencies](https://img.shields.io/badge/2D-requirements%2Fbase.txt-3776ab)](requirements/base.txt)
[![License: GPL-3.0-or-later](https://img.shields.io/badge/license-GPL--3.0--or--later-0f766e)](LICENSE)
</div>

Version **1.4.0** is the local release candidate for QGIS, Core and Desktop. See the [release notes](docs/releases/en/1.4.0.md).

In QGIS, **Quick Plot** in **TerraWorkbench Workflow** exports the active raster or grids survey points and lines by minimum curvature to prepare a geophysical PNG sheet. The **Integrated 3D scene** combines inversion results and imported geometry in a common projected CRS. It supports volume sections and curtains, saved views, a clip box, surface offsets, maps on planes, scaled point symbols, fault ribbons and animation export. [Quick Plot](docs/manuals/en/24_qgis_gui.md#quick-plot-and-workflow-graphs) · [Integrated 3D scene and import wizard](docs/guides/en/integrated_3d_scene.md)

The **1.3.x** series builds on 1.2.0 (acquisition roles, clocks and heights, map-based QC flags, chained magnetic corrections, accepted lag/heading calibrations, leveling, versioned result channels, UAV compensation, Euler/Werner/SPI, MIRAGE 1.4.1 lineaments and directional DWT) and adds localized trilingual documentation, standalone Desktop packaging, queued drag-and-drop import for Geosoft <code>.grd</code>, <code>.gdb</code> and <code>.twarchive</code> in both QGIS and Desktop, with <code>.gxf</code>, line <code>.xyz</code> and inversion manifests also supported in QGIS, plus an interactive **Workflow graph** per survey database and channel. The standalone distribution is <code>terraworkbench</code> (imported as <code>terraworkbench_core</code>, with <code>terraworkbench_core.api</code> and the <code>terraworkbench</code> CLI).

- Inversion viewer and linked map profiles: Model/Slice/Section/Color/Data tabs, XYZ/property probes, depth playback, variant comparison and GeoTIFF/PNG/SVG/CSV exports. Recorded-fit review includes observed/predicted/residual maps, normalized residuals, parity plots and portable HTML reports.
- Native QGIS 3D inversion scenes: bounded isosurfaces, sampled voxel centres, MVI arrows, mesh bounds, terrain and movable sections. Persistent GeoPackage scenes, cancellable tasks and explicit display exaggeration preserve canonical model values and coordinates.
- The TerraWorkbench Workflow offers 55 catalogued tools, including apparent susceptibility, flight-line decorrugation and a matched filter for shallow/deep source separation, with documented assumptions and limits. Directional DWT and live previews complement the filter stack.
- Oasis-style survey databases with tools for Geosoft XYZ section import, immutable channel versions, persistent formats/units, channel operations, line renumbering/reversal/clipping/resampling, projected distance/speed and channel-labelled CSV reports. Proprietary GDB access remains optional and separately licensed.
- Reference for 149 tools in English, Spanish and Portuguese, updated guides and runnable notebooks. The standalone terraworkbench 1.4.0 distribution retains the terraworkbench_core import, stable API facade and CLI.
- Perceptual color ramps, shared physical color state across 2D/3D and GeoRamp, P2–P98 defaults and signed MVI limits, editable histogram limits, compact units and independent terrain opacity. Display changes preserve original arrays; 3D lifecycle and cancellation have been hardened.


GeoRamp is a QGIS plugin by the same author and is recommended for color ramps. [GeoRamp](https://plugins.qgis.org/plugins/georamp/) · [CHANGELOG.md](CHANGELOG.md)

<p align="center"><strong>English</strong> · <a href="README.es.md">Español</a> · <a href="README.pt.md">Português</a></p>

TerraWorkbench is an open-source QGIS environment for managing geophysical surveys, processing their data and running inversions. Its Python engine, <code>terraworkbench_core</code>, also runs without QGIS; some workflows still require QGIS/GDAL adapters or optional scientific dependencies.

[![Real QGIS window with the shaded magnetic anomaly map of Great Britain in the classic geophysical palette, automatic survey layers and TerraWorkbench Workflow with a work folder and the THDR — Total horizontal derivative filter](docs/assets/readme-hero.png)](docs/assets/readme-hero.png)

Great Britain, 1 km local thin-plate spline (TPS) grid → THDR — Total horizontal derivative (nT/m). Data from [Uieda (2022)](https://doi.org/10.5281/zenodo.5879260) ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)), including British Geological Survey materials © UKRI 2021 under the [Open Government Licence](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/). Coastline by [Natural Earth](https://www.naturalearthdata.com/downloads/10m-physical-vectors/10m-coastline/). [Map styled with GeoRamp](https://github.com/jordan-zav/GeoRamp). [Generator](docs/assets/generate_readme_hero.py) · [Parameters and hashes](docs/assets/readme-hero-record.json).

Product styles follow filter priority. Bouguer and residual isostatic anomalies use blue_white_red. The isobouguer alias selects the residual isostatic anomaly preset. Geophysical sheets and magnetograms share English, Spanish and Portuguese labels, automatic page orientation and a geodetic north diagram with grid convergence and optional magnetic declination. Wide sheets centre the map and its horizontal colour bar as a group. The QGIS 3D inversion viewer offers a graduated cage, a grid-north arrow and a publication-white background. Its API accepts a raster for draping over recorded terrain.

QGIS and TerraWorkbench Desktop build, validate and run Core workflow DAGs. The CLI inspects operation ports, recipes and saved runs and compiles graphs into recipes. The survey lineage graph displays recorded channel versions, processing steps and products. [Workflow graphs](docs/manuals/en/25_api_workflows.md#workflow-graphs-and-workspace-lineage) · [Geodetic norths and sheet options](docs/guides/en/headless_python_cli.md#geodetic-norths-and-sheet-options)

## Key features

### Survey databases

Surveys are organised through **Raster → TerraWorkbench → Survey databases…**: a SQLite catalogue, immutable Parquet channels, channel versions and exact input-version lineage. The workspace imports reviewed text or flat Parquet, reads selected channels, calculates derived channels, exports CSV and creates QGIS point layers. Original source files remain unchanged. Profile editing publishes derived channel versions; the paginated table is a preview and does not overwrite source cells. Original channels remain immutable. Connected jobs cover magnetics (including susceptibility and MVI), gravity (including reduction, leveling, gridding and filters) and gamma-ray spectrometry (IAEA-TECDOC-1363).

The importer suggests units conservatively. Survey maps support discrete stations and their convex hull, and right-clicking a survey layer jumps directly to its database or profiles. <code>SurveyStore.append_file</code> appends files transactionally. Profiles display interleaved channels at different sampling rates (for example, 1 Hz in a 10 Hz table) without interpolating gaps, and compare profiles A/B on shared, dual or centred scales. The **Workflow graph** inspects the full lineage from database and source channel through preprocessing, gridding, filters, hillshades and inversion—showing parameters, units and metadata on every node, with channel filtering to compare pipelines. Dragging Geosoft <code>.grd</code>, <code>.gdb</code> (offering existing verified <code>.twarchive</code> copies without launching GX), <code>.twarchive</code>/<code>archive.json</code>, <code>.gxf</code>, line <code>.xyz</code> or <code>viewer_manifest.json</code> onto QGIS routes the file into the corresponding workflow. Desktop accepts <code>.grd</code>, <code>.gdb</code> and <code>.twarchive</code> in its import queue.

### Processing

| Area | Included workflows |
| --- | --- |
| Magnetic enhancement | Horizontal/vertical derivatives, analytic signal, THDR, tilt, TDX, theta and directional gradients |
| Gravity enhancement | Derivatives, continuation, regional/residual separation and total gradient amplitude |
| Gravity reduction | GRS80, gravity disturbance, free-air, Bullard B, Bouguer, DEM terrain and Airy isostatic residual |
| Spectral processing | Butterworth, ideal, cosine roll-off, directional cosine, continuation and integration |
| Field corrections | RTP, RTE, source-to-target transform and IGRF-14 |
| Gamma-ray spectrometry | IAEA-TECDOC-1363 count correction, three STP height modes, element thresholds, along-line smoothing and ternary RGBA maps |
| Survey preparation | Import, flight/base/lag/heading QC, repeat lines, crossover leveling, gridding and microleveling |
| Physical interpolation | Harmonica equivalent sources and prediction at a declared relative height |
| Automation | Processing, batch jobs, Model Designer and reusable JSON TerraWorkbench Workflow recipes |

Basic processing also includes global TPS gridding for up to 2,000 unique points, an explicitly local TPS approximation for larger inputs, nine-point binomial smoothing and local-RMS automatic gain control. See [scope and limitations](docs/guides/technical/basic_processing_migration.md).

#### Supported survey inputs

| Input | Support and limits |
| --- | --- |
| Geosoft binary <code>.GRD</code> | Native reader; recovers CRS and available title/date/XML metadata |
| GeoTIFF, GXF, AAIGrid and regular XYZ | GDAL; converted to analysis-ready GeoTIFF |
| CSV/ASCII regular X-Y-value grid | Complete regular grid required; no silent interpolation of irregular points |
| Survey point layers | IDW, nearest neighbour, global/local TPS and experimental minimum curvature |
| Esri FileGDB | GDAL/OGR raster, feature-class and table support |
| Geosoft single-file <code>.gdb</code> | Optional Windows-only BSD GX Developer runtime for inventory/export to open CSV and QGIS layers |

A Geosoft channel database is not an Esri FileGDB. The optional bridge does not modify original surveys or bundle Geosoft code.

On Windows, GDB conversion requires Seequent Connect and a free Seequent ID account. The dependency manager asks for consent before downloading the full GX 2024.2 runtime (about 345 MiB). If .NET 6 is missing, install [Microsoft .NET 6 Desktop Runtime x64](https://dotnet.microsoft.com/en-us/download/dotnet/6.0), which includes the desktop and core frameworks. If an organization account prompts for checkout, select While app is running. The checkout ends when GX closes. To work without a Seequent account, import XYZ or CSV. [GDB conversion](docs/manuals/en/04_importing.md#open-archive-of-a-geosoft-gdb).

<details>
<summary><strong>Magnetic and gravity exploration filters</strong></summary>

### Magnetic filters

- DX and DY first horizontal derivatives
- DZ first and DZ2 second vertical derivatives
- Configurable upward continuation and residual enhancement
- THDR total horizontal derivative and tilt angle
- Directional horizontal gradient with configurable azimuth
- AS / ASA analytic signal amplitude
- TDX horizontal tilt angle and theta angle map

### Gravity filters

- DX and DY first horizontal derivatives
- DZ first and DZ2 second vertical derivatives
- Configurable upward continuation
- Gaussian regional field and residual field
- THDR total horizontal derivative
- Tilt angle and total gradient amplitude

### Gravity corrections and anomalies

- GRS80 normal gravity and classical free-air anomaly from calibrated observed gravity and orthometric height H (MSL or a documented datum such as NAVD88).
- Gravity disturbance at the observation point, with normal gravity evaluated at geometric ellipsoidal height h (for example, GPS/WGS84). Connected jobs check the declared vertical reference and block incompatible heights.
- Sparse multibase adjustment with drift by circuit, degrees of freedom (DOF), weighted residual RMS, reading <code>leverage</code> and QC for stations without redundancy.
- Airborne ellipsoidal Eötvös correction following Harlan (1968), with explicit drift and external tide corrections where applicable.
- Simple and complete land Bouguer anomalies, Bullard B and coastal/marine Bouguer reduction with bathymetry and rock–water density contrast.
- DEM terrain correction <code>TC_Omega</code> relative to the station plane, with a configurable computation limit.
- Connected minimum-curvature gridding, Airy Moho depth and [regional isostatic residuals](docs/reference/methods/isostasy.md) with finite prisms or an explicitly periodic FFT model.

The land Bouguer sign convention is
<code>observed - GRS80 + free-air - plate + terrain - Bullard B</code>.
Use calibrated, unreduced gravity as input to the applicable corrections.
Aligned rasters must share CRS, extent and pixel grid. Use a common documented
vertical reference for stations, DEM and Airy models. The station NoData mask
is preserved and gaps in the regional load are rejected. Direct modelling scales
with station–prism pairs. Check edge effects and sensitivity to density, depth and resolution.

Canonical Processing IDs describe configurable operations:
<code>mag_directional_horizontal_gradient</code>, <code>mag_upward_continuation</code> and
<code>grav_upward_continuation</code>. Gradient azimuth and continuation distance are
configurable parameters and are not encoded as fixed values in their IDs.

</details>

<details>
<summary><strong>Gamma-ray spectrometry and radiometric products</strong></summary>

The IAEA-TECDOC-1363 workflow covers calibrated concentrations and corrections to raw spectral-window count rates.

- Corrects non-paralyzable detector dead time and aircraft, cosmic and radon backgrounds. A calibrated three-window stripping matrix, exponential height normalization and sensitivity calibration produce corrected cps, K, eU, eTh, dose and validity while preserving raw channels.
- Effective height at standard temperature and pressure (STP) has three modes: direct <code>E_HGT</code> or <code>RALT_STP</code>, terrain clearance with measured pressure (kPa or hPa) and temperature T, or terrain clearance with T and pressure inferred from tropospheric ISA altitude <code>BARO</code>.
- Point ratios check the elements involved in each sample. Ratios of accumulated concentrations use a line window with separate summed thresholds for K, eU and eTh (defaults of 1% K, 5 ppm eU and 5 ppm eTh). Products include eTh/K, eU/K and eU/eTh. Other products include <code>F = K × eU / eTh</code>, terrestrial absorbed dose rate and JSON channel QC.
- Along-line smoothing before gridding (IAEA §7.3) offers Hann, moving average and Savitzky–Golay.
- The connected ternary RGBA map combines K (red), eTh (green) and eU (blue) with an alpha mask, percentile stretch, portable history of all three branches and pixel-for-pixel recipe reload when replayed with the original input versions.

Use the instrument calibration and processing report for raw corrections. Start
already corrected public grids at the product/QC steps. Raster products require
matching CRS, extent, dimensions and pixel alignment. Line leveling, gridding
and microleveling also apply to radiometric channels.

</details>

<details>
<summary><strong>RTP, RTE and IGRF-14 magnetic transforms</strong></summary>

- Reduction to the pole with automatic IGRF-14 or manual field direction
- Reduction to the equator
- General source-to-target magnetic field-direction transform
- Survey date recovered from imported metadata with manual override
- Optional remanent magnetization direction
- Explicit maximum-gain stabilization cap

Automatic mode evaluates IGRF-14 at the raster center, survey date and
observation altitude using <code>ppigrf</code>. Inclination is positive downward and
declination is clockwise from geographic North. RTP and RTE can be
ill-conditioned at low magnetic latitudes, so stabilization and result review
are required.

The TerraWorkbench Workflow groups RTP, RTE and the general field-direction transform under
**MAG field-direction transforms**. These operations use a two-dimensional FFT:
the raster is transformed from map space into spatial-frequency/wavenumber space,
the transfer function is applied there, and an inverse FFT returns a spatial
GeoTIFF. "FFT" describes the numerical domain, not a different kind of output.

</details>

<details>
<summary><strong>FFT spectral processing and TerraWorkbench Workflow</strong></summary>

TerraWorkbench exposes the numerical domain instead of treating every grid
operation as the same kind of filter. Algorithm labels use:

- **SPATIAL / FINITE DIFFERENCE** for cell-neighbour derivatives such as the
  default DX and DY exploration products
- **FREQUENCY / FOURIER** for transformations executed by a two-dimensional FFT
- **MIXED / SPATIAL + FREQUENCY** for products such as Tilt or analytic signal that combine
  spatial horizontal derivatives with an FFT vertical derivative
- **PHYSICAL MODEL / SPATIAL GRID** for Bouguer, terrain and gravity-reduction physics
- **SPATIAL / CELLWISE GRID** for independent transformations of aligned cells

The frequency-domain engine removes a mean or plane, reflect-pads the grid, applies a
cosine taper across only the padded margin, multiplies compatible transfer
operators on one forward 2D FFT, performs inverse transforms for requested
outputs, crops to the original footprint and optionally restores the trend.
Preprocessing parameters are stored with every stack recipe.

- Butterworth low-pass, high-pass, band-pass and notch
- FFT easting, northing and upward derivatives, orders 1–5
- Ideal band-pass and band-reject with an explicit ringing warning
- Cosine roll-off low-pass and high-pass
- Directional cosine pass and reject with configurable strike azimuth and degree
- Stabilized downward continuation with Butterworth taper and maximum-gain cap
- Horizontal integration in easting and northing, and vertical integration
- Magnetic pseudogravity from a phase-corrected RTP/RTE grid, with explicit interpretive scaling

The dockable TerraWorkbench Workflow feeds each output into the next filter. Steps can be
edited, reordered, duplicated and saved as JSON recipes. Results may remain
temporary or be written as a final GeoTIFF with every intermediate raster.

Wavelengths, continuation distances and pixel spacing use the raster CRS units.
FFT tools require an evenly spaced north-up raster in a projected CRS with no
NoData or non-finite cells.

</details>

<details>
<summary><strong>Line QC, gridding and microleveling</strong></summary>

**Crossover QC and tie-line leveling** operates on QGIS point layers. It builds
traverse and tie trajectories, interpolates measurements at crossings, rejects
robust MAD outliers and solves zero-mean constant, linear or damped quadratic
corrections for each connected line. Outputs preserve raw values and include corrected points,
crossover residuals, line corrections and RMS before/after.

**Magnetic preprocessing** can audit sample interval, spacing, speed, true-north
heading, turns, terrain clearance and channel rate without deleting data. It
removes IGRF-14 total intensity independently at every valid point after
base/lag/heading correction, and compares repeated lines by indexed spatial matches with
an optional robust median offset. Raw fields remain unchanged and every result
includes explicit correction, residual and validity fields.

Advanced acquisition QC estimates channel lag with a complete correlation curve,
audits magnetic base-station gaps/spikes/rate/drift (including midnight rollover),
detects anomalous inter-line spacing and likely missing lines, and samples a DEM
to verify drape/terrain clearance. Storm classification is deliberately excluded
unless an external geomagnetic index is supplied; DEM and platform heights must
share a vertical datum.

**Survey point gridding** supports a projected output CRS, density-based or
explicit cell size, IDW, nearest neighbor, global/local TPS and experimental
multilevel minimum curvature. Minimum curvature uses Briggs off-node constraints,
reports convergence and separates the initialization search radius from output
blanking. Its final domain does not inherit asymmetric coarse-grid rounding.
Windowed sinc interpolation requires a regular sample lattice and also supports
raster expansion; it does not directly grid irregular GPS points or increase
measured resolution. See [interpolation methods](docs/reference/methods/interpolation_methods.md)
for parameter semantics and limitations.

**Directional microleveling** estimates short across-line corrugation while
retaining longer along-line wavelengths. Both the corrected grid and removed
component are written for audit.

</details>

### 3D inversion

Bounded density-contrast, scalar-susceptibility and joint gravity–magnetics cross-gradient inversion are available through SimPEG. MVI supports Cartesian coordinates and staged spherical coordinates through the public <code>terraworkbench_core.inversion.run_potential_field_inversion</code> API with <code>kind="mvi"</code> and <code>mvi_parameterization="spherical"</code>; see the [spherical MVI contract](docs/reference/methods/spherical_mvi.md). A numerical implementation does not by itself establish geological recovery.

<details>
<summary><strong>Inversion inputs, outputs and limits</strong></summary>

Workflows accept projected observations, uncertainties, receiver elevation and optional topography. They support TensorMesh and observation/topography-refined TreeMesh, Choclo integral kernels, disk-backed sensitivities, active-cell limits and cancellation between iterations. Scalar density and susceptibility workflows expose Lp/IRLS controls and a bounded reference model. Spherical MVI has separate amplitude/angle controls and validation.

Coordinates must be projected in metres; geographic magnetic declination is converted to grid axes using meridian convergence. Outputs include VTK, NPZ, JSON QC and observed/predicted/residual CSV tables. Inversion is non-unique: test cell size, domain depth, uncertainties, bounds, topography, inducing field, regularization and coupling weights.

</details>

### Independent Core

The independent terraworkbench 1.4.0 distribution imports terraworkbench_core without QGIS or Qt. The supported facade is terraworkbench_core.api, with the terraworkbench CLI. The plugin bundles the same numerical implementation. Native export and host orchestration have separate dependencies. See [Core scope](docs/guides/technical/scientific_core.md) and the pip installation section below.

### Documentation and interface languages

Manuals and interface content are available in English, Spanish and Portuguese. **Settings / Configuración** switches the interface and Processing catalogue without restarting QGIS, and stores workflow defaults, result loading, scientific tooltips, the optional Geosoft path and access to dependencies/sample data. **Knowledge** opens the local chapter library.

## Installation

### QGIS plugin

Download TerraWorkbench-1.4.0.zip from the [1.4.0 GitHub release](https://github.com/jordan-zav/TerraWorkbench/releases/tag/v1.4.0). In QGIS, choose **Plugins → Manage and Install Plugins → Install from ZIP** and select the ZIP.

To package this source checkout, use the explicit allowlist packager:

~~~sh
python scripts/package_plugin.py
~~~

This validates source and metadata and creates <code>dist/TerraWorkbench-1.4.0.zip</code> for this checkout. The interactive Windows alternative is <code>scripts/build_dist.bat</code>. Keep the checkout version when only packaging.

The current Windows installer can check discovery, then install/update the active profile:

~~~bat
scripts/install_update_open_qgis.bat --check
scripts/install_update_open_qgis.bat
~~~

Use <code>--no-launch</code> to avoid opening QGIS. Set <code>QGIS_ROOT</code> only if discovery does not select the intended installation.

Plugin metadata declares QGIS 3.44–3.x. The 2D dependency contract is [requirements/base.txt](requirements/base.txt); it does not specify one global minimum Python version for every package combination. The independent Core declares Python ≥3.10. Inversion requires the QGIS/standalone Python runtime to be ≥3.11 and the optional [requirements/inversion.txt](requirements/inversion.txt) stack: SimPEG 0.25, discretize 0.12 and Choclo 0.3.

The embedded dependency manager reads those files, installs only with explicit approval into a TerraWorkbench-specific QGIS-profile directory and preserves host-package precedence. Optional 3D packages are separate from the 2D workflow. Restart QGIS after installing or repairing dependencies; compatible native libraries still depend on the host environment.

### Core with pip

Install the **1.4.0** Core from this source checkout in an isolated Python environment.

    python -m pip install .
    python -m pip install ".[all]"
    terraworkbench
    terraworkbench info
    terraworkbench import --help
    terraworkbench validate --help
    terraworkbench run --help
    terraworkbench grid --help
    terraworkbench invert --help

Run <code>terraworkbench</code> without arguments for the welcome banner and an instant optional-engine availability check. Use <code>terraworkbench info</code> for the JSON catalogue, <code>validate</code> to check recipes and <code>run</code> to execute jobs. For a survey job, pass its recipe and <code>--workspace</code> to either command. The CLI also provides <code>import</code>, <code>grid</code> and <code>invert</code>.

Base requirements: Python >=3.10, NumPy >=1.23,<3 and SciPy >=1.12,<2. Inversion and lineaments require Python >=3.11; their markers exclude the engines on 3.10. MIRAGE additionally needs NumPy >=1.26. The all extra includes portable engines and excludes native-export: GDAL needs a separately installed compatible native library. The [package, extras, API and CLI guide](docs/manuals/en/25_api_workflows.md#package-api) documents capabilities, errors and examples.

### Standalone Desktop

Follow the [Desktop installation guide](desktop/INSTALL.md) to install matching Core and Desktop packages from the same 1.4.0 revision in one isolated environment.

### Linux and macOS

The plugin has been tested on Windows. The complete plugin has not been tested on Linux or macOS; the [inversion validation](docs/validation/reports/inversion3d_extensions.md) records Linux CI at identified revisions.

The first dependency installation can take about 10 minutes, depending on connection speed and available caches.

## Quick start

### QGIS

1. In TerraWorkbench, choose **Import… → Bundled sample datasets** and load <code>synthetic_magnetic_anomaly.tif</code>.
2. Open **TerraWorkbench Workflow**, add a magnetic derivative such as DX, run it and inspect the raster; save the JSON recipe if needed.
3. Open **Raster → TerraWorkbench → Survey databases…**, create a workspace in a new empty folder and import <code>sample_data/synthetic/synthetic_survey_points.csv</code> through the review wizard. Confirm channels, units and CRS explicitly.

The included examples are small synthetic educational data in EPSG:32718, under CC0-1.0; they are not field observations or geological evidence. The existing [TerraWorkbench Workflow screenshot](docs/assets/filter-stack.png) illustrates the interface. Original local third-party survey files remain excluded from release packages unless redistribution rights are established.

### Python

From the checkout root, read one included synthetic flight line and apply a centred five-sample mean through the independent Core. Four edge samples remain undefined because the filter requires complete windows:

~~~python
from pathlib import Path
import numpy as np
from terraworkbench_core.channel_filters import ChannelFilterOptions, filter_segment

path = Path("sample_data/synthetic/synthetic_survey_points.csv")
data = np.genfromtxt(path, delimiter=",", names=True, dtype=None, encoding="utf-8")
line = data[data["line_id"] == data["line_id"][0]]
options = ChannelFilterOptions(method="mean", window=5)
filtered, diagnostics = filter_segment(np.arange(line.size), line["magnetic_nt"], options)
print("samples:", line.size, "finite filtered:", np.isfinite(filtered).sum())
~~~

## Reproduce the public benchmarks

Use the [processing benchmark guide](docs/validation/reports/public_processing_benchmark.md) and [inversion benchmark guide](docs/validation/reports/public_inversion_benchmark.md), with their pinned input catalogues and declared numerical criteria. Choose a cache and a new output folder explicitly; for example, <code>python scripts/benchmark_public_processing.py --cache CACHE_FOLDER --output NEW_OUTPUT_FOLDER</code>. Preserve failures and limitations. A familiar-data replay is not new blind validation or a guarantee of identical floating-point results across platforms. Editorial study materials remain in the development archive and are not needed by the public plugin.

## Documentation

- [English manual](docs/manuals/en/README.md), [Spanish manual](docs/manuals/es/README.md), [Portuguese manual](docs/manuals/pt/README.md) and [manual overview](docs/manuals/README.md).
- [Handbook and knowledge base](docs/handbook/en/README.md).
- [Documentation index](docs/README.md) and [repository structure](docs/guides/technical/repository_structure.md).

## Validation and limitations

Start at [validation evidence](docs/validation/README.md) and the [MVI reference/recovery report](docs/validation/reports/mvi_reference_validation.md). The separate [spherical MVI validation](docs/reference/methods/spherical_mvi.md) does not erase failures of the Cartesian benchmarks. Inversion is non-unique; recovery results, including failed gates, are documented. A good data fit does not establish a unique depth, volume or magnetization direction.

Filter prerequisites and scientific limits remain in the expandable processing sections: FFT needs a regular north-up projected raster without NoData/non-finite cells; RTP/RTE stabilization, instrument calibration, consistent vertical datums and sensitivity to correction boundaries require review. Independent reference agreement is limited to the recorded cases, not universal equivalence.

## How to cite

Use [CITATION.cff](CITATION.cff) for the software citation and record the exact source revision used. Archival software DOI for all versions: [10.5281/zenodo.24119093](https://doi.org/10.5281/zenodo.24119093); each release also has its own version DOI on Zenodo (1.0.0: [10.5281/zenodo.24119094](https://doi.org/10.5281/zenodo.24119094)). The citation file leaves still-unassigned identifiers, such as ORCID, as comments.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for issue reports, tests, Ruff and the Core/plugin boundary. Maintainer: Jordan Zavaleta (GisGeo Dev), [jordanzav@gisgeo.dev](mailto:jordanzav@gisgeo.dev).

## License and third-party software

TerraWorkbench is licensed under [GPL-3.0-or-later](LICENSE). Third-party libraries retain their own licences; see [third-party notices](docs/legal/THIRD_PARTY_LICENSES.md). TerraWorkbench is an independent community project, not an official QGIS, Fatiando a Terra or SimPEG product. Copyright © Jordan Zavaleta.

## Acknowledgements

Mark Jessell's QGIS plugins [GRD_Loader](https://github.com/Loop3D/grd_loader) (Oasis montaj GRD grids in QGIS, MIT) and [SGTool](https://github.com/swaxi/SGTool) (potential-field processing, MIT) are prior open work that brought Geosoft grids and potential-field processing into QGIS. TerraWorkbench reads Geosoft GRD files with the [Harmonica](https://github.com/fatiando/harmonica) reader and contains no code from either plugin.

<a id="project-status"></a>

## Project status

The [1.4.0 release notes](docs/releases/en/1.4.0.md) describe the changes. The [QGIS plugin catalogue](https://plugins.qgis.org/plugins/TerraWorkbench/) lists the versions approved for installation through QGIS.

The [1.2.0 version DOI](https://doi.org/10.5281/zenodo.24729233) remains part of the release history. [CITATION.cff](CITATION.cff) keeps the concept DOI.

Experimental methods retain their documented limits. Software tests and screenshots do not certify geological recovery. Independent scientific review of the new workflows remains necessary.

The [public processing campaign](docs/validation/reports/public_processing_benchmark.md) records pinned inputs and independent numerical references; the [inversion reports](docs/validation/README.md) distinguish execution, convergence and model recovery. Historical QGIS 3.44 smoke checks, Processing/TerraWorkbench Workflow runs and ZIP validation are evidence for their recorded revisions.

## Complete uninstallation

First open the TerraWorkbench dependency manager and select **Remove dependencies and preferences**. Review the exact active-profile folder, file count, total bytes and settings keys, then confirm. Restart QGIS as instructed; if the plugin remains installed it will ask to reinstall dependencies. To uninstall completely, remove TerraWorkbench through QGIS's **Manage and Install Plugins** after the cleanup.

Manual alternative: close QGIS and remove only <code>ACTIVE_PROFILE/python/dependencies/TerraWorkbench/PYTHON_MAJOR.MINOR</code>, using the active profile shown by QGIS (including a custom profiles root). Remove only keys under <code>TerraWorkbench/</code> from that profile's QSettings configuration: defaultOutputDirectory, keepIntermediate, defaultBand, openInspectorAfterAdd, confirmClearStack, addFinalResultToProject, showScientificTooltips, geosoftLocation, localTestDataDirectory, language, dependencyDialogVersion and surveyWorkspace. Review any additional keys in the same namespace. Preserve other profiles, Python versions and plugins. The automatic action refuses linked directories or junctions; it never deletes files during unload or simple deactivation. Loaded DLLs may prevent deletion on Windows; stop using the plugin, restart QGIS and use the manual alternative if needed.

Oasis montaj, Geosoft and Seequent are trademarks of their respective owners. TerraWorkbench is neither affiliated with nor endorsed by them.

## Operating contract

The plugin declares QGIS 3.44–3.99; only QGIS 3.44.12 on Windows has been tested. GeoRamp is an optional QGIS colour editor; built-in ramps work without it. External scientific dependencies are diagnosed in the active QGIS profile, preserving host Python/Qt/GDAL packages. Installing the standalone package does not install the plugin or QGIS.

Profile editing publishes derived channel versions; the paginated table is a preview and does not overwrite source cells. Original channels remain immutable. Connected jobs cover magnetics (including susceptibility and MVI), gravity (including reduction, leveling, gridding and filters) and gamma-ray spectrometry (IAEA-TECDOC-1363).

## Illustrated guides and reproducible tutorials

Three step-by-step QGIS workflows use field data.

- [Search Phase III / Kemess](docs/guides/en/search_iii_kemess.md) · Airborne magnetics, from survey preparation to magnetic vector inversion (MVI).
- [Carson Sink CG-5 / USGS 3DEP](docs/guides/en/carson_sink_gravity.md) · Ground gravity, from multibase CG-5 readings and USGS 3DEP terrain to 3D density inversion.
- [NRCan Hydraulic / GSI Tellus A9](docs/guides/en/hydraulic_radiometry.md) · Airborne gamma-ray spectrometry, from flight-line data to a ternary RGBA map.

See the [illustrated guide index](docs/guides/en/README.md), [field dataset catalogue](docs/datasets/en/README.md) and [Python notebook setup](notebooks/README.md). The nine Core notebooks below share the same Python sources across languages. Run 08 and 09 with a compatible Core build from this tree. See also [Python and CLI without QGIS](docs/guides/en/headless_python_cli.md).

- [01 · Import and explore](notebooks/01_import_explore.ipynb)
- [02 · QC and IGRF](notebooks/02_qc_igrf.ipynb)
- [03 · Level and microlevel](notebooks/03_level_microlevel.ipynb)
- [04 · Gridding and filters](notebooks/04_gridding_filters.ipynb)
- [05 · Depth and inversion](notebooks/05_depth_inversion.ipynb)
- [06 · Workflow tour](notebooks/06_workflow_tour.ipynb)
- [07 · Kemess field example](notebooks/07_search_iii_kemess.ipynb)
- [08 · Gravity network, Bouguer and 3D inversion](notebooks/08_gravity_network_bouguer_inversion.ipynb)
- [09 · IAEA radiometry and ternary map](notebooks/09_radiometry_iaea_ternary.ipynb)
