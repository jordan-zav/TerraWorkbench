# 31. Lineaments with the installed MIRAGE engine

[← README](README.md)

[English](../en/31_lineaments.md) · [Español](../es/31_lineamientos.md) · [Português](../pt/31_lineamentos.md)

## Purpose and limits

TerraWorkbench prepares a metric input grid and calls the public API of an independently installed MIRAGE 1.3. The engine remains in its own repository. Neither route identifies the geological origin of a feature. Detected curves can reflect acquisition, processing, surface or subsurface contrasts; interpretation requires independent evidence.

## Installation

Open the dependency manager and select MIRAGE dependency. It installs the fixed MIRAGE 1.4.1 release from PyPI (mirage-geo==1.4.1), as declared in requirements/lineaments.txt. A missing or incompatible engine gives a translated diagnostic; other TerraWorkbench tools remain usable. Wavelets and neural inference require the optional MIRAGE wavelets and nn extras. Models are external, explicitly selected and SHA-256 verified. No download occurs when importing the plugin or opening this panel.

The dependency manager also provides Install optional ONNX Runtime (CPU). This installs only the inference library from requirements/lineaments-nn.txt, never weights; select an external verified model manifest separately.

Geomatics starts with the installed MIRAGE synthetic calibration, which supplies the method, response threshold and physical scales recorded in provenance. The neural route starts at 0.5. Use the threshold validated for the selected model. If the optional Processing threshold is blank, Processing uses the selected method or profile default.

## Workflow

Open MIRAGE lineaments from the Raster menu. Select a finite raster in a projected CRS measured in metres, with north-up square pixels. Choose an optional preparation from original, reduction to pole, Tilt angle, THDR or derivatives; these operations belong to the TerraWorkbench core. For RTP enter the field inclination and declination using the survey convention; remanence is not inferred. Choose Geomatic or Neural network, then a method. Review recommended physical scales, the response threshold and minimum curve length. Recommendations do not choose a geological interpretation or substitute for parameter sensitivity testing.

## Preview and execution

Preview in a window computes the central window of up to 192 by 192 native cells. It preserves pixel size and updates the window origin; it is not a regional result or a downsampled full-grid prediction. Curves appear in red over the normalized response. Extract and load runs in the QGIS task manager, writes a new GeoPackage and response GeoTIFF, then loads them into QGIS. Cancel is cooperative; existing destinations are refused. Full-grid processing is limited to 16 million cells and is not out of core. Processing exposes mirage_extract, mirage_worming, mirage_wavelets and mirage_anisotropy in the TerraWorkbench provider.

## Methods and outputs

The geomatic route offers legacy MIRAGE tilt angle ridges, horizontal-gradient ridges, worming at user-selected continuation heights, multiscale Gaussian derivative wavelets and local structure-tensor anisotropy. Worming height is not inferred source depth. A GeoPackage lineaments layer contains route, method, length, azimuth, strength, scale and height, with null for inapplicable values. Worming adds a worms point layer with height and original gradient amplitude per vertex. Anisotropy produces two raster bands: tangent azimuth and coherence; its line layer is empty by design. The neural route requires an external ONNX manifest and runs only in ONNX Runtime on CPU; its curves use the same linking/vectorization functions as the geomatic route. Neural outputs remain experimental until benchmark and external validation support them.

## Provenance and evidence

The adjacent provenance JSON records the MIRAGE version, build commit, dirty-source marker, numerical source hashes, preparation and parameters. A dirty marker requires checking the source hashes rather than treating the commit alone as an exact build identity. The physical benchmark uses disjoint synthetic prism scenes, positional tolerance in cells, precision, recall, mean position error, azimuth error, continuity and time. Training and validation curves are separate from held-out test metrics. Natural-image pretrained weights do not establish geophysical accuracy. A synthetic comparison does not establish field validity.

## Implementation

The thin adapter is terraworkbench_core/lineaments.py. It delegates all extraction, recommendations and previews to MIRAGE. Processing parameters and task orchestration belong to the host. No MIRAGE code or model weights are included in the TerraWorkbench plugin ZIP. Source and license information: https://github.com/jordan-zav/MIRAGE and https://github.com/xavysp/TEED .

![MIRAGE](../assets/en/lineamientos.png)

## Scientific profiles and expanded evidence

Select Validated synthetic profile to use the installed calibration. Continuation heights and wavelet scales are derived from cell size for this profile; the separate scale fields apply to explicitly chosen methods. Previous array defaults restores THDR at 0.2. The historical Tilt angle method remains a separate option. Neither array option claims v1.2 file parity: MIRAGE itself exposes the unchanged legacy-v120 profile through its file API, CLI and own QGIS plugin.

Wavelets now reflect the full filter support before cropping and normalizing; ridge suppression also requires negative curvature. This avoids artificial zero-padding borders and convex flanks without changing map coordinates. Scientific comparison uses 3000 disjoint physical scenes and three TEED seeds, validation-only selection, and paired confidence intervals with a position-error margin. The public benchmark measures coverage of mapped faults at 250/500/1000 m, unmatched detection density and axial azimuth agreement. These are cartographic concordance measures, not geological precision or proof that every mapped fault has a magnetic edge. The three Australian regions share a national compilation and are not independent data providers.

## 1.2.0 operating contract

MIRAGE requires Python >=3.11. The plugin fixes mirage-geo==1.4.1 (import mirage); pip install mirage is a different name. Its base requirements are NumPy >=1.26,<3, SciPy >=1.11,<2, scikit-image >=0.22,<0.27, Shapely >=2,<3 and PyProj >=3.6,<4. TerraWorkbench itself raises SciPy to >=1.12. Optional io/gui need Rasterio >=1.3,<2, GeoPandas >=0.14,<2 and Fiona >=1.9,<2; gui also Pillow >=10,<14. The wavelets extra uses PyWavelets >=1.6,<2; nn uses ONNX Runtime >=1.18,<2, CPU in this plugin. No model weights are installed. A clean-profile installation must pass functional diagnostics after restart; incompatible host binaries are not replaced.

The native-cell preview is limited to a window; the full run rejects more than 16 million cells. Staging plus the complete/failed/cancelled journal governs output validity. After an abrupt close, explicit recovery requires the retained journal and a state review before outputs can be treated as a complete set. A multifile transaction is not filesystem atomicity. Worms are XY features with height attributes per level, without connected LineStringZ chains or inferred geological depth.
