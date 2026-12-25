# 29. Viewing inversion models

[English](../en/29_inversion_viewer.md) · [Español](../es/29_visor_inversiones.md) · [Português](../pt/29_visualizador_inversoes.md)

## Review the small gravity run in QGIS

1. **Raster → TerraWorkbench → Inversion viewer** opens the panel. **Choose inversion result** loads inversion_model.npz beside viewer_manifest.json. The offer after Processing completes opens the same result. **Model** displays density contrast in g/cm³.

   ![Saved density model in the viewer.](../assets/en/inv-model-en.png)

   *Saved density model in the viewer.*

2. **Slice** accepts depth below the mesh top or absolute elevation and adds the horizontal slice to the map. **Section** accepts Y and **XZ** for a perpendicular cut or a drawn line for a custom section. The vertical panel uses local distance and physical elevation. Display exaggeration does not change exported elevations.

   ![Horizontal slice controls and the map layer.](../assets/en/inv-slice-en.png)

   *Horizontal slice controls and the map layer.*

   ![Vertical section and cut controls.](../assets/en/inv-section-en.png)

   *Vertical section and cut controls.*

3. **Review inversion → Diagnostics** shows weighted RMS, χ²/N and its target, iteration count and recorded objective history. A completed task can reach its iteration limit before fitting the data to the stated uncertainty. The HTML export preserves the diagnostics and plots.

   ![Convergence and fit diagnostics from the completed run.](../assets/en/inv-review-en.png)

   *Convergence and fit diagnostics from the completed run.*

4. In **Data**, **Show observations and residuals (CSV)** publishes the station layers. With **Pick residual on map**, a station shows its observed value, prediction and residual in mGal. The residual is observed minus predicted.

   ![A station selected in the gravity residual layer.](../assets/en/inv-data-en.png)

   *A station selected in the gravity residual layer.*

5. **Transect** displays the fit along a trace above the section. The [transect exercise](../../guides/en/inversion_transect.md#transect-and-section-sheet-from-the-small-gravity-run) gives the coordinates, tolerance and section-sheet export.

6. In **Model → View in 3D**, **Isosurfaces** accepts the proposed thresholds or custom values. **View in 3D** opens the native view. **Volume sections** controls easting, northing and elevation planes. The live QGIS view supports rotating the model. The figure uses TerraWorkbench’s scene image export from the same geometry and camera because the native Qt3D framebuffer is blank in a headless capture.

   ![Isosurface selection and thresholds.](../assets/en/inv-3d-en.png)

   *Isosurface selection and thresholds.*

   ![TerraWorkbench’s rendering of the isosurfaces and two orthogonal planes. The native view is available live in QGIS.](../assets/en/inv-isosurfaces-en.png)

   *TerraWorkbench’s rendering of the isosurfaces and two orthogonal planes. The native view is available live in QGIS.*

7. **Add to integrated 3D scene** in the same dialog sends the selected representation and displays a confirmation. The model must share the projected metric CRS of the open scene. See the [integrated 3D scene guide](../../guides/en/integrated_3d_scene.md).

   ![The same dialog confirms that the model was added to the integrated scene.](../assets/en/inv-send-en.png)

   *The same dialog confirms that the model was added to the integrated scene.*

## Open a result

Open Raster → TerraWorkbench → Inversion viewer. Choose the inversion NPZ. New gravity, scalar magnetic, MVI and joint Processing exports include cell geometry, the active mask and a viewer_manifest.json beside the NPZ. Keep these files together. The completion message also offers Open in inversion viewer. This opens the saved model without rerunning an inversion or changing its source files.

An old NPZ containing only model and active cannot reconstruct its mesh or coordinate system reliably. The viewer rejects missing geometry. Export it again, or explicitly convert it using its original saved mesh and a declared CRS. Never infer a CRS from coordinate magnitudes. Missing CRS remains unspecified and disables map picking; it is not a location on Earth.

## Review fit and compare variants

After a run, the completion message reports the fit target and whether the iteration cap was reached. Open the result and choose **Review inversion** for the full record. WRMS is the RMS of the residuals divided individually by their standard deviations. The displayed χ is WRMS squared, or mean squared standardised residual, and is compared with the displayed target. Joint results report gravity and magnetics separately and also show the solver's separate joint convergence status. A run can reach the iteration cap and still meet the fit target.

Check the standard deviations used (minimum, median and maximum), input handling for a regional or median, terrain, active-cell sizes, requested depth, vertical mesh span and property bounds. Processing fits the values supplied by the selected input field. If a regional or median was removed upstream, consult the input's provenance. Core exports can record supplied regional predictions. Historical results may have missing metadata.

The Data fit tab shows observed and predicted maps on one common physical scale. The residual map has its own symmetric diverging scale and color bar. Coordinates use kilometres and the recorded CRS is shown. Normalized residuals (observed − predicted) / σ include a zero line, the N(0,1) reference curve and mean, population standard deviation and χ²/N. The observed-versus-predicted plot labels both numeric axes, the 1:1 reference, RMS and R². Missing uncertainty remains unknown; missing fit arrays are reported explicitly. Diagnostics retains separate linear axes for φd and φm by iteration. Export HTML report includes the same plots and statistics. Data fit alone does not establish model recovery or spatial resolution.

Choose **Compare variants** and select another run of the same survey. The viewer uses the selected property and absolute elevation, the same map extent and a shared color scale. Both results must have the same property, units and survey CRS, and the elevation must lie inside both meshes. The Diagnostics tab compares uncertainty, depth and other recorded facts in a complete shared table; the Convergence tab shows the iteration plots. WRMS values from different uncertainties use different denominators.

The review recovers saved metadata and facts that can be derived from the result. A rectangular grid inferred from cell geometry does not identify the original solver mesh class. Unavailable values appear as a dash with an explanatory tooltip; the requested depth remains distinct from the mesh vertical span.

![Inversion acceptance review with fit and convergence](../assets/en/inversion_review.png)

## Choose a physical property

Gravity displays density contrast in g/cm3. Scalar magnetics displays effective susceptibility in SI. Joint results offer both properties independently. MVI offers equivalent susceptibility amplitude and Cartesian X, Y and Z components in SI, plus inclination and declination in degrees. These are effective model properties under the inversion assumptions.

X is grid easting, Y grid northing and Z upward. Inclination is positive downward; declination is clockwise from grid north in [0, 360). A zero vector has undefined angles (NoData); a purely vertical vector also has undefined declination. These directions are relative to the survey grid and do not add a true-north convergence correction.

## Horizontal sections

Choose a property and move the depth slider, or enter a numeric depth. Depth is measured below the mesh top, not below variable ground elevation. Switch to Elevation to enter absolute positive-up Z. The slider covers cell-centre interior limits, avoiding the empty outer top face. Each refresh replaces the current horizontal layer in the result group; reopening the viewer or 3D view reuses the existing result group. Coordinates and distances are metres.

Horizontal GeoTIFFs retain the survey CRS. Values are sampled at regular pixel centres from the containing cell, without interpolation or averaging. Inactive cells and points outside the model are NoData. The default spacing is the smallest cell width along each section axis. Adaptive meshes can therefore display repeated values across several pixels; this adds no model resolution.

## Vertical and drawn sections

Enter Y and press XZ for an easting/elevation section. Enter X and press YZ for a northing/elevation section. Pick map point fills both coordinates after transforming from the map CRS to the survey CRS. Press Draw section line, click successive vertices and right-click to finish. Esc cancels and restores the previous map tool. Repeated identical vertices are rejected.

The drawn section follows cumulative distance along every segment, not the straight chord between endpoints. Vertical GeoTIFFs deliberately have no geographic CRS. They are hidden on the geographic map and shown in the dock's separate local distance/elevation canvas. Their axes are metres; they cannot be overlaid geographically as ordinary map rasters.

XZ, YZ and drawn sections update a persistent profile trace in the map, with a dark line, white casing and endpoint labels A and A'. The GeoPackage and its style are saved beside the section outputs and included when you save the QGIS project. Keep these files with the project.

Display magnification uses bilinear resampling only; exported cells retain their exact values. GeoRamp opens the optional editor for the shared color state. Renderer edits propagate to the map, section, live 3D parts and all their legends.

## Colors and data checks

Automatic color limits use percentiles 2–98 % of the complete finite property model, preserving one range across depths. Signed MVI X/Y/Z use ±P98 of absolute values; the sign population does not bias the bound. Outliers remain visible with saturated endpoint colours. The 2–98 % button restores this default. Comparison uses pooled complete models for a common robust range. Map, vertical section, 3D voxels, 3D section and legends share one ramp, physical range, log setting and opacity. The default is perceptually sequential for susceptibility and amplitude; signed MVI components use a zero-centred diverging RdBu ramp. Density uses a symmetric diverging default. The geophysical rainbow remains an option. Clear Automatic color limits to enter minimum and maximum, or use 2–98 % or drag the orange histogram limits. The compact Color tab keeps the main controls and histogram visible at the default dock size. Equal-valued models receive a tiny display-only interval. Labels use three significant digits and round interior ticks; saved values and CSV exports retain full precision. QML styles remain beside the GeoTIFFs.

The map and vertical section each display a color bar using the same transfer function. Signed MVI limits remain symmetric even when edited. XZ and YZ show distance from the start of the section and absolute elevation in metres; drawn sections use cumulative distance. Fit section to panel fits the model bounds by default and displays the resulting vertical exaggeration. Edit the exaggeration to use a fixed value; reactivate automatic fitting to follow panel resizing. The private display grid stretches only visual Z. Probes and exported GeoTIFF/CSV retain physical elevation.

**Show observations and residuals (CSV)** reads sibling tables, displays signed residuals on the map and makes the observed points available in the layer tree. Choose **Pick residual on map**, click a point and read its observed value, prediction and residual (observed minus predicted) in the dock. For joint results, make the relevant residual layer active before picking. Escape restores the previous map tool. Archived tables without predictions display that value as missing.

![Saved Cottonwood 50 m scalar model in the inversion viewer](../assets/en/inversion_viewer.png)

Figure 7. Saved Cottonwood scalar 50 m model in QGIS Desktop 3.44.12 Windows, isolated profile. The inversion was not rerun. The horizontal map uses survey coordinates; the vertical canvas uses local distance and physical elevation. Captures use widget and native Qt3D APIs without desktop input.

## Processing and saved products

Processing → TerraWorkbench → 3D potential-field inversion → Load inversion result creates XY, XZ and YZ Float64 GeoTIFFs and their QML styles in the chosen folder, then adds a result group. PROPERTY accepts density, susceptibility, amplitude, x, y, z, inclination or declination; leave it empty for the first available property. DEPTH is mesh-top depth in metres. Existing output names are refused; choose a fresh folder. Vertical layers remain hidden on the geographic map.

A section is limited to two million pixels before allocation; increase Pixel spacing in the dock or RESOLUTION in Processing when that limit is exceeded. The Core API also accepts an explicit resolution. Coarser sampling is still containing-cell selection, not interpolation.

## Contracts and limits

Cell boxes use half-open bounds: the lower face belongs to the cell, the upper face belongs to the next cell; the outer upper boundary is outside. Raster pixels retain the exact selected stored Float64 value. Derived MVI amplitude and angles use the stated formulas and floating-point arithmetic. Synthetic tests cover inactive cells, boundaries, adaptive widths and bent lines. Offscreen QGIS checks compare frozen G/M/V sections with independent cell binning and verify GeoTIFF round trips. These checks establish software behavior, not geological recovery or measured usability.

Implementation: [inversion_viewer](../../../terraworkbench_core/inversion_viewer.py). See [inversion conventions](15_potential_field_inversion.md) and [MVI and joint models](16_mvi_joint_inversion.md).

## Operating contract

Loading, variant comparison and sections run as cancellable tasks in the plugin; cancellation is cooperative between operations and does not interrupt an active NumPy/GDAL call. Axis ticks and adaptive precision support numeric review; the controls allow full value editing. The historical synchronous open_result remains available for scripts; plugin controls use open_result_async. Sections are saved under viewer-sections and restored when the project is reopened. Rasters, styles, result manifest and source NPZ remain together; paths require verification after moving a project. A project is not a self-contained portable source archive.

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

## Native QGIS 3D view

Choose **View in 3D** after loading a result. Select a property, representation and threshold, then press **View in 3D** in the dialog. The native QGIS camera supports orbit, zoom and pan. Its companion dock provides a threshold percentile slider, opacity, vertical exaggeration, representation selection and visibility switches for the available scene layers. Changes retain the native canvas and camera; isosurface topology is recomputed asynchronously when the threshold changes. Signed properties use a diverging scale; other properties use a sequential scale. The colour legend shows the physical limits.

Isosurfaces accept one to eight comma-separated thresholds. Marching cubes interpolates a regular containing-cell sampling in real survey XYZ, positive-up Z. Only cubes with eight finite active samples contribute; surfaces may remain open at inactive cells or mesh boundaries. Adaptive meshes are sampled at the chosen spacing. Cubes intersecting recorded inactive cell boxes are excluded even with coarse spacing. This does not add inversion resolution or guarantee topology at subcell scales. Thresholds outside the sampled range produce no surface.

Voxel centres show active cells with value greater than or equal to the first threshold, as cubes of the chosen display size. Cell stride is deterministic in stored cell order; if still above Maximum cells, evenly spaced indices enforce the explicit cap. The dialog reports eligible and shown counts. MVI arrows use the amplitude threshold and amplitude colours; segment direction follows stored X/Y/Z, and length is amplitude times Vector scale in m/SI. Arrowheads indicate the positive vector direction. These are effective susceptibility vectors, not measured field vectors.

Vertical exaggeration scales display Z about the mesh midpoint. Each persistent GeoPackage contains canonical layers ending in _xyz with unchanged survey elevations, plus separately labelled _display layers for the scene. The display layers record the scale, pivot and canonical source as custom properties; do not interpret their exaggerated Z as ground elevation. Opacity controls surfaces and voxel size controls cube size. The wire box shows the mesh bounds. Recorded topography is triangulated when present; historical exports without ground XYZ do not invent terrain from receivers. Include active horizontal section adds a sampled colour plane at the current elevation (up to 100 samples per longest horizontal axis).

Calculation and GeoPackage writing run in a cancellable task. Cancellation is cooperative between bounded native calls. Limits are two million regular samples, 100000 surface triangles, 20000 displayed cells and 20000 terrain points. Increase spacing or stride for large meshes. Scene sources and QML remain under viewer-sections beside the result and are restored with the project layers. The native 3D window is rebuilt from **Inversion viewer → View in 3D** after reopening. Keep GeoPackage, project and source result together when moving them. A projected CRS in metres must be declared explicitly.

![Native QGIS 3D inversion scene](../assets/en/inversion_3d.png)

Native QGIS 3D scene rendered by API with an isolated profile. This software check does not establish geological recovery or manual usability.

The 3D cage shows projected eastings and northings in metres, vertical elevation or depth below the mesh top, and a grid-north arrow. **Background** defaults to **Dark** and offers **Publication white**. The capture uses the active camera pose, physical colour scales and display exaggeration.

Through the 3D viewer API, a colocated scalar raster in the model CRS can be draped over the recorded terrain with an independent color scale and optional contours. The drape uses the terrain where the valid cells and terrain overlap, preserving gaps. The drape and the vertical exaggeration change the display. The underlying coordinates and inversion values retain their original scale.

Source modules · [inversion_cartography](../../../terraworkbench_core/inversion_cartography.py).

The [scene raster styling module](../../../terraworkbench_core/scene_raster_style.py) calculates colour stretch and shading for the [integrated 3D scene](../../guides/en/integrated_3d_scene.md). The [tube module](../../../terraworkbench_core/scene_tubes.py) builds the mesh around the drillhole traces. The [threshold module](../../../terraworkbench_core/scene_levels.py) sorts the cells by threshold and the [depth module](../../../terraworkbench_core/scene_depth.py) finds the first contact of each drillhole with the model.

## Interactive exploration and exports

Standalone historical fit.npz files can store local coordinates independently of the model CRS. The diagnostics table declares the observation frame; an undeclared frame is kept as recorded and is not published as survey point layers. To use a documented translation, keep fit_frame.json beside the fit with schema_version 1, source_file, source_sha256, units "m", translation_m [X, Y, Z] and an explicit crs. The source hash is checked before translating a private coordinate copy. Never infer an offset from coordinate magnitudes. Cottonwood captures use the translation documented with the original demonstration; neither model nor prediction arrays were edited.

The viewer groups controls in Model, Slice, Section, Color and Data tabs. Drag the divider to resize the section panel. Cancel is visible only during model loading, section generation or comparison. The depth control shows its mode, value and metres. Previous depth, Next depth and Animate traverse the model at the smallest vertical cell spacing; playback waits for each slice to finish and stops when the dock is closed.

Move the cursor over the map or section to read survey X, Y, Z and the stored property in its units. Linked crosses project map positions onto the active section; a bent line uses its nearest segment. Outside or inactive cells report NoData. XZ, YZ and line sections keep a visible A–A' trace on the map. The section axes and legends are included in PNG or SVG exports. CSV exports retain u, v, survey XYZ, cell ID and full-precision values; inactive cells retain NaN and cell ID −1. Export horizontal GeoTIFF saves a lossless Float64 raster with its survey CRS and adds it to the project.

Color offers integrated geophysical, sequential and diverging ramps, opacity, a cell-count histogram and 2–98 % limits. Log scale displays positive values; zero and negative values are outside its display range. Histogram counts refer to cells rather than cell volume. Signed MVI components keep symmetric limits. These controls change presentation only; they do not change saved inversion values.

In 3D, choose X, Y or Z for the moving coloured section plane. Its position is shown immediately in metres, including before the first movement. Legends are shown only for visible model/section layers. The shaded terrain has more contrast on the dark background. Plan, north, east and isometric views and Reset camera restore known viewpoints. Scale is evaluated at the camera target and is approximate in perspective. **Capture 3D image** exports a PNG by drawing the visible scene layers with the active QGIS camera projection and colour transfer functions. It includes visible colour bars and an approximate scale at the camera target. Canonical _xyz geometry remains unchanged. The moving plane is transient. Display updates retain old providers until native loaders settle, so moving cuts and representation changes can be closed safely.


![Color controls and property histogram](../assets/en/inversion_color.png)

![Recorded solver diagnostics](../assets/en/inversion_diagnostics.png)

Screenshots use the saved Cottonwood 50 m demonstration result. Source: [Government of Canada airborne geophysical data](https://open.canada.ca/data/en/dataset/1ea0ac61-86a7-5a0c-a3ea-c3967ffde147), Open Government Licence – Canada, according to its retained provenance. The assumed uncertainty is a demonstration input. The inversion was not rerun for these captures.

---

[Contents](README.md) · [Previous](28_publication_evidence.md)

[Source depth and campaign layouts](30_map_interpretation.md)


Terrain opacity starts at 45 % and has its own control, independent of model opacity. It remains unchanged when switching between isosurfaces, voxels and MVI arrows. With no recorded terrain, the disabled control explains why. Disabled palette, logarithm and vector controls also explain their property or representation requirements. Color-bar units sit above the ramp; only round, separated ticks appear below it, including zero for signed ranges. Exact limits remain available in the controls and tooltip.

Comparison retains the selected palette, external GeoRamp classes, opacity and logarithmic scale. Automatic limits pool both complete models; manual limits remain fixed. Changing the common range preserves relative custom class positions.

![Comparison of the same preserved result to inspect the dialog and common scale](../assets/en/inversion_compare.png)

![Voxel centres below semitransparent terrain](../assets/en/inversion_voxels.png)

![MVI arrows colored by amplitude](../assets/en/inversion_vectors.png)

![Moving 3D section with physical coordinate and units](../assets/en/inversion_section3d.png)


QGIS projects preserve the model, exported scene layers and 2D sections. Native TerraWorkbench 3D windows are session-local and are omitted when saving: after reopening, open Inversion viewer and choose View in 3D to rebuild a native view on demand. This avoids unsafe native vector-source restoration in QGIS 3.44.12. Existing projects with serialized TerraWorkbench views should be saved as a new revision with those views closed before reopening the viewer; keep the original project.

[View and send the model](../../guides/en/integrated_3d_scene.md). The [volume section guide](../../guides/en/inversion_transect.md#planes-and-curtains-in-the-3d-viewer) covers independent planes, clipping and export of a curtain as a section sheet and CSV.

## Drillholes, surveys, and terrain

**View in 3D → Drillholes and context** displays each external plugin’s status and links to its website or QGIS listing. The secondary button opens the QGIS Plugin Manager.

- **OpenLog** is an optional QGIS plugin for managing and displaying drillhole data. Its QGIS trace and interval layers can be selected in TerraWorkbench if their geometries include Z. A GeoPackage with Z geometries can also be loaded into QGIS and selected. [OpenLog website](https://apeiron.technology/openlog/) · [Licence](https://gitlab.com/geolandia/openlog/openlog-qgis-plugin/-/blob/main/LICENSE)
- **Geoscience** is an optional QGIS plugin that calculates drillhole trajectories from collar and downhole survey data. Its trace, interval or point layers can be used as context when they contain Z coordinates. The QGIS listing identifies releases compatible with each QGIS version. [Geoscience listing](https://plugins.qgis.org/plugins/geoscience/) · [Geoscience manual](https://spatialintegration.com/help/geoscience/)

**Project layer** accepts curve, line and point layers, including multipart geometries. **Add layer** adds the selection. A **Numeric colour field** supplies a separate colour bar, with missing values using its lower endpoint. **Single colour** applies a fixed colour. For survey stations or flight lines, the viewer reads geometry Z or an **Elevation field (m)** containing absolute elevations. For a 2D line, the field assigns one elevation to the entire feature. The selector supports up to eight vector layers, with 20,000 parts and 100,000 vertices per layer.

An elevation raster is selected under **DEM (band 1, m)**. Up to 48 × 48 nodes are sampled in the model footprint. Cells with missing samples are omitted. An optional **Drape raster (band 1)** and its units can be specified. The drape uses the selected DEM or terrain recorded with the result. XY is reprojected to the model CRS and the supplied elevations are preserved. Sources and model require compatible vertical references, with Z up and elevations in metres.

![Synthetic drillholes, a flight line and a DEM with density contrast isosurfaces](../../guides/images/contexto-3d-sintetico-en.png)

## Block and isosurface export

**Export blocks (CSV)** saves every active cell with a finite value for the current property in model order. The seven columns are **x, y, z, dx, dy, dz, valor**, where **valor** is the property value. XYZ gives the block centre and the dimensions are full widths. **Export isosurfaces (OBJ)** writes one group of computed triangles per level. OBJ export requires a generated isosurface representation.

Each export produces a **.csv.json** or **.obj.json** sidecar with the CRS, units, property, declared vertical reference, and format metadata. Both exports use original coordinates with 1× vertical exaggeration. The JSON also records the viewer exaggeration. A PNG capture shows the exaggeration applied to the scene.
