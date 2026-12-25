# Integrated 3D scene in QGIS

[English](integrated_3d_scene.md) · [Español](../es/integrated_3d_scene.md) · [Português](../pt/integrated_3d_scene.md)

QGIS displays the scene live in its native 3D view. Figures identified as previews were exported by TerraWorkbench using the active camera and layers.

1. **Open the panel.** Set a projected CRS in metres in QGIS and save the project to establish where the scene data will be stored. Choose **Raster → TerraWorkbench → Add to 3D scene…** and select a DEM. Confirm the wizard to open the panel. To return to the empty state, select the only dataset by name in the tree and click **Remove**. Files can then be dropped onto the tree or selected with **Add to scene**.

   ![Panel after the first import](../assets/integrated_3d/panel-first-en.png)

   *Figure 1. Panel after the first import.*

   ![Empty panel showing the drop target](../assets/integrated_3d/panel-empty-en.png)

   *Figure 2. Empty panel showing the drop target.*

2. **Import several files.** Drop a Surfer or Geosoft grid (.grd), a GeoTIFF DEM (.tif), an RGB raster, a Wavefront mesh (.obj), a UBC mesh and model (.msh and .sus), and a CSV with XYZ points onto the tree. The wizard groups paired files and displays the detected formats and its confidence. Select each source to verify its action and complete its fields. Geophysical grids and RGB rasters open the map placement controls. DEMs supply scene elevations.

   ![Wizard with a UBC model and volume controls](../assets/integrated_3d/wizard-model-en.png)

   *Figure 3. Wizard with a UBC model and volume controls.*

   ![Placement of an RGB GeoTIFF from the import wizard](../assets/integrated_3d/wizard-map-rgb-en.png)

   *Figure 4. Placement of an RGB GeoTIFF from the import wizard.*

   ![Field mapping for XYZ points](../assets/integrated_3d/wizard-samples-en.png)

   *Figure 5. Field mapping for XYZ points.*

   ![Surfer grid detection](../assets/integrated_3d/wizard-anomaly-en.png)

   *Figure 6. Surfer grid detection.*

   ![Wavefront mesh detection](../assets/integrated_3d/wizard-surface-en.png)

   *Figure 7. Wavefront mesh detection.*

3. **Verify coordinates and units.** Confirm the file CRS, the project CRS or an explicitly selected horizontal CRS. Declare each source's vertical reference and choose m or ft for Z. Scene elevations use metres with positive Z upwards. Check that orthometric heights, ellipsoidal heights and depths are compatible since declaring a reference alone does not convert a datum. Supported points and surfaces can use a compound or 3D target CRS and a local PROJ geoid. Record colour attribute units and, where applicable, the density type separately. For a volume, choose isosurfaces or cell centres. Set the initial vertical exaggeration when starting the scene to control the display. Click **Import all** and check the panel for warnings about mixed vertical references.

   ![Vertical reference, Z units and initial exaggeration](../assets/integrated_3d/wizard-first-en.png)

   *Figure 8. Vertical reference, Z units and initial exaggeration.*

4. **Use the tree and menus.** Expand a dataset and check the box beside the element to display it. The arrows reorder the list passed to QGIS. Objects retain their depth positions. **Add** contains commands for files, maps and fault ribbons. **View** controls the camera, lighting and clipping. **Style** contains element settings, layer elevation and axis labels. **Export** contains preview, animation and diagnostics commands. Some commands become available after loading the scene or selecting a suitable element.

   ![Tree with surfaces, volume, points and a map](../assets/integrated_3d/panel-tree-en.png)

   *Figure 9. Tree with surfaces, volume, points and a map.*

   ![Add menu](../assets/integrated_3d/menu-add-en.png)

   *Figure 10. Add menu.*

   ![View menu](../assets/integrated_3d/menu-view-en.png)

   *Figure 11. View menu.*

   ![Style menu](../assets/integrated_3d/menu-style-en.png)

   *Figure 12. Style menu.*

   ![Export menu](../assets/integrated_3d/menu-export-en.png)

   *Figure 13. Export menu.*

   ![TerraWorkbench preview with the imported files](../assets/integrated_3d/preview-mixed-en.png)

   *Figure 14. TerraWorkbench preview with the imported files.*

5. **Style and stack surfaces.** Select an element row and adjust **Opacity (%)**. Under **Style → Selected element…**, review the colour and material controls available for that element. To stack surfaces, import each surface separately, select its row and choose **View → Surface Z offset…**. A positive value raises the displayed copy. Adjust each surface's opacity to distinguish overlapping surfaces.

   ![Opacity of the selected element](../assets/integrated_3d/panel-opacity-en.png)

   *Figure 15. Opacity of the selected element.*

   ![Element style dialog](../assets/integrated_3d/element-style-en.png)

   *Figure 16. Element style dialog.*

   ![Surface offset in metres](../assets/integrated_3d/surface-offset-en.png)

   *Figure 17. Surface offset in metres.*

   ![TerraWorkbench preview with stacked surfaces](../assets/integrated_3d/preview-stacked-en.png)

   *Figure 18. TerraWorkbench preview with stacked surfaces.*

6. **Place a map on a plane.** Choose **Add → Place map on a plane…** and select **From file…** or a project layer. For a horizontal plane, verify the extent and set the elevation. For a vertical plane, enter the two XY endpoints of the trace and the lower and upper elevations. A georeferenced file supplies the initial extent. Draping over a DEM or scene surface is also available. RGB maps retain the sampled colours and scalar grids use a numerical colour ramp.

   ![RGB file placed on a horizontal plane](../assets/integrated_3d/map-file-en.png)

   *Figure 19. RGB file placed on a horizontal plane.*

   ![Project layer placed on a vertical plane](../assets/integrated_3d/map-layer-en.png)

   *Figure 20. Project layer placed on a vertical plane.*

   ![TerraWorkbench preview with a horizontal and a vertical map](../assets/integrated_3d/preview-planes-en.png)

   *Figure 21. TerraWorkbench preview with a horizontal and a vertical map.*

7. **Elevate 2D layers.** Choose **Style → Layer elevation…** and select a project layer. For a raster, set a fixed elevation with an offset, offset a DEM's elevation samples or drape a map over a separate DEM with overlapping coverage. In offset mode, the DEM becomes the project terrain. For a 2D vector, choose **Absolute**, **Relative to terrain** or **Clamp to terrain**. Set a Z field or expression when features need individual elevations and verify the derived 3D layer in the project. The terrain modes allow selection of a project DEM.

   ![Fixed raster elevation](../assets/integrated_3d/elevation-fixed-en.png)

   *Figure 22. Fixed raster elevation.*

   ![Offset applied to DEM samples](../assets/integrated_3d/elevation-offset-en.png)

   *Figure 23. Offset applied to DEM samples.*

   ![Vector elevation from a field](../assets/integrated_3d/elevation-field-en.png)

   *Figure 24. Vector elevation from a field.*

   ![Raster draped over a DEM](../assets/integrated_3d/elevation-drape-en.png)

   *Figure 25. Raster draped over a DEM.*

   ![TerraWorkbench preview of the elevated raster copies](../assets/integrated_3d/preview-elevation-en.png)

   *Figure 26. TerraWorkbench preview of the elevated raster copies.*

8. **Orient, clip and light the scene.** Under **View**, choose **Plan**, **N–S profile**, **E–W profile** or **Oblique**. **Save or replace named view…** stores the framing under a name. Under **Clip box extents…**, set the minimum and maximum model coordinates for X, Y and Z before vertical exaggeration. The box can be combined with inversion clipping planes. Under **Main light…**, set the azimuth clockwise from north, the angular altitude and the intensity. The light shades the terrain, the drillhole tubes and the images exported with relief. In the 3D window the model bodies keep the exact legend colour.

   ![Plan view in the TerraWorkbench preview](../assets/integrated_3d/view-plan-en.png)

   *Figure 27. Plan view in the TerraWorkbench preview.*

   ![N–S profile in the TerraWorkbench preview](../assets/integrated_3d/view-ns-en.png)

   *Figure 28. N–S profile in the TerraWorkbench preview.*

   ![E–W profile in the TerraWorkbench preview](../assets/integrated_3d/view-ew-en.png)

   *Figure 29. E–W profile in the TerraWorkbench preview.*

   ![Oblique TerraWorkbench preview](../assets/integrated_3d/view-oblique-en.png)

   *Figure 30. Oblique TerraWorkbench preview.*

   ![Name for a saved view](../assets/integrated_3d/view-save-en.png)

   *Figure 31. Name for a saved view.*

   ![Clip box limits in model coordinates](../assets/integrated_3d/clip-box-en.png)

   *Figure 32. Clip box limits in model coordinates.*

   ![TerraWorkbench preview with the western limit applied](../assets/integrated_3d/preview-clip-en.png)

   *Figure 33. TerraWorkbench preview with the western limit applied.*

   ![Main light settings](../assets/integrated_3d/main-light-en.png)

   *Figure 34. Main light settings.*

9. **Create fault ribbons and scale points.** Load a line layer in QGIS. Choose **Add → Create fault ribbon…**, select the trace and enter dip, dip direction clockwise from north and vertical depth. Supply an initial elevation for a 2D trace. Then select a point element and choose **View → Scale points by attribute…**. Select a numeric field and two sizes in metres. The scene assigns five classes between the two sizes. Missing values and constant fields use the smaller size.

   ![Fault trace selection](../assets/integrated_3d/fault-source-en.png)

   *Figure 35. Fault trace selection.*

   ![Fault ribbon geometry](../assets/integrated_3d/fault-geometry-en.png)

   *Figure 36. Fault ribbon geometry.*

   ![Size attribute](../assets/integrated_3d/point-attribute-en.png)

   *Figure 37. Size attribute.*

   ![Minimum and maximum point sizes](../assets/integrated_3d/point-sizes-en.png)

   *Figure 38. Minimum and maximum point sizes.*

   ![TerraWorkbench preview with a ribbon and scaled points](../assets/integrated_3d/preview-structures-en.png)

   *Figure 39. TerraWorkbench preview with a ribbon and scaled points.*

   **Show drillholes as tubes.** Select a drillhole layer with lines in the tree and open **Style → Selected element…**. Enter the radius under **Tube radius (m)**. Zero brings the lines back. **Colour tubes by** lists the numeric attributes of the layer, and **Drillhole label** writes the name next to each collar in the preview and in the images. Intervals without data are grey. The radius is measured horizontally, and the section stays circular when Z is exaggerated. The stored coordinates and values are preserved.

   ![Drillhole tube options](../assets/integrated_3d/tube-options-en.png)

   *Figure 40. Radius, colour attribute and label of the drillholes.*

   **Show several thresholds in the model.** Select the model element in the tree and open **Style → Selected element… → Thresholds, colours and opacity…**. Each row holds a threshold, its colour and its opacity, up to eight. In **Cell boxes** and **Voxels** a row covers the values from its threshold up to the next one. In **Isosurfaces** it is one surface. **Colour from the scale** takes the colour of the bar. A threshold below the one used to create the scene rebuilds the geometry and keeps the styles. The model values stay the same.

   ![Thresholds with their own colour and opacity](../assets/integrated_3d/levels-options-en.png)

   *Figure 41. Thresholds with their own colour and opacity.*

10. **Open an inversion result and draw sections.** Open a saved result in the **Inversion viewer**. In **View in 3D**, choose the property, representation and thresholds and click **Add to integrated 3D scene**. The model must use the scene's projected CRS and a compatible vertical reference. Select the inversion and enable easting, northing or elevation sections. Use the sliders to move the planes. Keep the full volume or clip one side. Under **Draw curtain on QGIS map**, mark vertices on the map and right-click to finish. Open the section sheet or export the section as CSV or PNG.

   [Depth inversion guide](depth_inversion.md) · [Inversion transect guide](inversion_transect.md) · [Inversion viewer chapter](../../manuals/en/29_inversion_viewer.md) · [Potential-field inversion](../../manuals/en/15_potential_field_inversion.md) · [Joint MVI inversion](../../manuals/en/16_mvi_joint_inversion.md)

   ![Volume section and curtain controls](../assets/integrated_3d/sections-en.png)

   *Figure 42. Volume section and curtain controls.*

   ![TerraWorkbench preview with inversion sections](../assets/integrated_3d/preview-sections-en.png)

   *Figure 43. TerraWorkbench preview with inversion sections.*

11. **Prepare drillholes.** Drop the collar, survey and assay or interval CSV files together. Check the three tabs, required fields and references for collar elevations and downhole depths. After **Import all**, the OpenLog dialog offers the mapping and links to the plugin or its importer when active. **Drillholes and context**, in **View in 3D**, also shows OpenLog and Geoscience availability and gives access to the plugin manager. Geoscience can calculate drillhole trajectories. Once the resulting layers are in the project, add them as context with geometry Z or an absolute elevation field for 2D lines and points.

   ![Drillhole collar fields](../assets/integrated_3d/wizard-collar-en.png)

   *Figure 44. Drillhole collar fields.*

   ![Downhole survey fields](../assets/integrated_3d/wizard-survey-en.png)

   *Figure 45. Downhole survey fields.*

   ![Interval fields](../assets/integrated_3d/wizard-intervals-en.png)

   *Figure 46. Interval fields.*

   ![Field mapping and installation option for OpenLog](../assets/integrated_3d/openlog-offer-en.png)

   *Figure 47. Field mapping and installation option for OpenLog.*

   ![OpenLog and Geoscience availability](../assets/integrated_3d/drillhole-plugins-en.png)

   *Figure 48. OpenLog and Geoscience availability.*

12. **Publish, save and recover.** Click **Add to 3D project** to use persistent layers in native QGIS views. When the view uses a fixed map theme, include the **Integrated 3D scene layers** group in that theme. Choose **View → Use project Z scale** to adopt the custom scale of another 3D view. Files imported with a different scale must be reimported with the new factor. Saving the project preserves scene settings. Keep the project, its GeoPackages and result files together. After an interruption, accept recovery in safe mode to reduce detail and disable terrain draping and point clouds. **Export → Copy 3D diagnostics** copies the log to the clipboard.

   ![Custom Z scale from a QGIS view](../assets/integrated_3d/project-scale-en.png)

   *Figure 49. Custom Z scale from a QGIS view.*

   ![Confirmation after adding the layers to the project](../assets/integrated_3d/project-published-en.png)

   *Figure 50. Confirmation after adding the layers to the project.*

   ![Interrupted session recovery prompt](../assets/integrated_3d/safe-mode-en.png)

   *Figure 51. Interrupted session recovery prompt.*

   ![Panel restored in safe mode](../assets/integrated_3d/safe-restored-en.png)

   *Figure 52. Panel restored in safe mode.*

   ![Confirmation that diagnostics were copied](../assets/integrated_3d/diagnostics-confirmation-en.png)

   *Figure 53. Confirmation that diagnostics were copied.*

13. **Export an image and an animation.** Choose **Export → Export image (PNG)…** and enter the width and height in centimetres or inches and the resolution in DPI. The dialog calculates the pixels and the height of the smallest text in points, and warns when it will be hard to read. **Text and line size** enlarges or reduces them without changing the image size. The background can match the scene, be white or be transparent. The check boxes show or hide the title, the legends and the box with the axes and north arrow.

   The QGIS 3D engine draws the image at the requested resolution, with the camera, clipping, opacities and light of the scene. **Relief from the main light** gives the bodies volume and changes their tone. When it is off, the colour matches the legend. **Cast shadows** and **Ambient occlusion** are optional. A computer without OpenGL uses a simplified drawing, which sorts the pieces by their distance to the camera and can fail where translucent surfaces cross.

   ![Image options](../assets/integrated_3d/image-options-en.png)

   *Figure 54. Size, resolution and content of the image.*

   ![Exported image of the Lightning Creek model with synthetic drillholes](../assets/integrated_3d/export-scene-en.png)

   *Figure 55. Exported image of the Lightning Creek MVI amplitude model with five synthetic drillholes.*

   **Compare thresholds or models.** In **Export → Export comparison (PNG)…** choose two to four thresholds of one model, or two to four visible models with the same units. All views use the current camera, the clipping and a single colour scale. Then set the size and resolution as for a single image. For an imported model the thresholds must lie within the values stored in the scene.

   ![Three thresholds with the same camera and colour scale](../assets/integrated_3d/compare-scene-en.png)

   *Figure 56. Three thresholds of the Lightning Creek model with synthetic drillholes.*

   **Create images from a script.** The functions scene_image and comparison_image create the same figures from the QGIS Python console, without opening the 3D window. They take the NPZ of an inversion and only read the input data. The camera, thresholds, clipping and size are written in the script, so the figure can be repeated.

   ~~~python
   from pathlib import Path
   from qgis.core import QgsProject
   from TerraWorkbench.qgis_plugin.scene_script import comparison_image, scene_image

   folder = Path(QgsProject.instance().homePath())
   model = folder / "inversion_model.npz"
   camera = {"heading": 32, "pitch": 66, "distance": 4000}
   scene_image(folder / "figure.png", model, property="amplitude", representation="blocks",
               thresholds=[{"threshold": 0.12, "color": "#2a9d8f", "opacity": 0.12},
                           {"threshold": 0.19, "color": "#d7263d"}],
               drillholes=folder / "drillholes.gpkg", hole_radius=20, hole_label="hole_id",
               depth_threshold=0.19, camera=camera, size=(16, 10.5), dpi=300)
   comparison_image(folder / "comparison.png", model, property="amplitude", representation="blocks",
                    thresholds=[0.12, 0.15, 0.19], camera=camera)
   ~~~

   pitch is measured in degrees from the vertical, with zero for the plan view. distance is in metres. The Python help of scene_image describes every option, including clip_box, exaggeration, terrain and the image options. Existing files are kept unless overwrite=True is given.

   Under **Export animation…**, select an orbit or a tour through named views in save order. The tour requires at least two saved views and uses up to eight. Select a destination and the scene creates a subfolder with PNG frames. If FFmpeg is detected, the export also offers MP4 at 12 frames per second.

   ![Tour selected in the animation exporter](../assets/integrated_3d/animation-dialog-en.png)

   *Figure 57. Tour selected in the animation exporter.*

   ![PNG frame exported by TerraWorkbench](../assets/integrated_3d/animation-frame-en.png)

   *Figure 58. PNG frame exported by TerraWorkbench.*

## Geophysical grids and a DEM for the area

1. **Check detection.** Drop a TMI, RTP, Bouguer or Tilt angle grid, or a single-band GeoTIFF. The wizard uses the layer or file name and available units to identify elevation data. Confirm **Colour map**. If a DEM is available, the wizard suggests **Drape over terrain**. Otherwise it suggests **Fixed elevation** and offers **Get DEM for the area…**.

   ![TMI grid detected as a colour map](../assets/integrated_3d/grid-wizard-en.png)

   *Figure 59. Synthetic TMI detected as a map in the QGIS wizard.*

2. **Set the colour and shading.** Select the DEM and choose **Linear**, **Percentiles 2–98** or **Histogram equalization**. Equalization is the default for magnetic grids. The map keeps the layer’s ramp when available. Choose terrain elevation or the grid values as the shading source and adjust azimuth, light elevation and intensity. Grid shading highlights variations in its values. Shading is also available at a fixed elevation. The legend shows the units and stretch. PNG, HTML and GLB exports retain the colours and shading.

   ![Histogram equalization and shading controls](../assets/integrated_3d/grid-shading-en.png)

   *Figure 60. Histogram equalization and light from the northwest configured in the wizard.*

   ![Draped TMI grid with shading](../assets/integrated_3d/grid-draped-en.png)

   *Figure 61. TerraWorkbench preview of TMI draped over the synthetic DEM.*

   Drapes with more than 256 cells (normal survey grids) use a texture with the selected stretch and shading. It preserves the grid resolution up to 2,048 pixels on the longest side. The mesh resolution setting controls the terrain geometry. The native view clips NoData areas with a mask of up to 256 pixels on the longest side. The preview, GLB and HTML preserve PNG transparency. Keep the PNG next to the GeoPackage to reopen the scene.

   ![Comparison of cell colours and raster texture](../assets/integrated_3d/drape-comparison-en.png)

   *Figure 62. TerraWorkbench previews of the same 1000 × 1000 grid. The top uses cell colours. The bottom uses a texture over the mesh. The native 3D view is displayed live in QGIS.*

3. **Show a flight height.** Select the map in the scene tree and open **Style → Selected element…**. Choose **Float above terrain** and enter the height in metres above the DEM, such as 140 m. The separation follows the terrain. RGB maps support the same placement.

   ![Grid 140 m above terrain](../assets/integrated_3d/grid-floating-en.png)

   *Figure 63. TerraWorkbench preview of the grid at 140 m above the DEM.*

4. **Explore 2.5D relief.** Choose **2.5D relief** in the same dialog and set its exaggeration. Z represents grid values scaled around the reference elevation. Use draped, floating or fixed-elevation placement to interpret physical elevations.

   ![2.5D relief exaggeration control](../assets/integrated_3d/grid-relief-dialog-en.png)

   *Figure 64. Relief exaggeration control and notice about the meaning of Z.*

   ![2.5D relief of magnetic values](../assets/integrated_3d/grid-relief-en.png)

   *Figure 65. TerraWorkbench preview of relief derived from TMI values.*

5. **Get a DEM for the area.** Open **Add → Get DEM for the area…** and review the extent including its margin. The map wizard also offers this action. QGIS downloads the Copernicus GLO-30 crop via HTTPS, saves it in the working directory or profile cache, and adds it to the scene. Cancel from the progress dialog if needed. The surface model has a nominal resolution of 30 m and orthometric heights relative to the EGM2008 geoid, close to mean sea level. GPS ellipsoidal heights require a compatible vertical reference before comparison with the DEM. Check the result and its attribution. [Copernicus license and attribution](../../legal/THIRD_PARTY_LICENSES.md#copernicus-dem-glo-30-public).

   ![DEM extent and attribution confirmation](../assets/integrated_3d/dem-area-dialog-en.png)

   *Figure 66. Extent with margin and vertical reference before download.*

   ![Copernicus DEM added to the scene](../assets/integrated_3d/dem-area-result-en.png)

   *Figure 67. TerraWorkbench preview of the Copernicus DEM cropped to an area under 10 km².*

## Share the scene

1. **Prepare the visible elements.** Check the layers to share in the tree and review their clipping, elevations and colours. The export uses the geometry drawn by the scene. GLB and HTML embed the drape PNG and its texture coordinates.

   ![TerraWorkbench preview before sharing](../assets/integrated_3d/web-export-preview-en.png)

   *Figure 68. TerraWorkbench preview before sharing. The native scene is displayed live in QGIS.*

2. **Save a web viewer.** Choose **Export → Export web scene (HTML)…** and save the file. The task shows progress and can be cancelled from the QGIS task manager. When the size requires it, the exporter samples triangles, segments and points and displays a notice. The file size limit is 50 MB. The panel also reports any native LAS/LAZ point cloud it omits.

   ![Export menu with HTML and glTF actions](../assets/integrated_3d/web-export-menu-en.png)

   *Figure 69. HTML and glTF actions in the Export menu.*

3. **Open the HTML.** Share the single file and open it locally in a browser with WebGL 2. Drag to rotate and use the wheel to zoom. Shift-drag or right-drag to pan. Use the checkboxes to control layers and their legends. The axes show CRS coordinates and the arrow points to grid north. The vertical exaggeration control changes the display scale of elevations.

   ![Local viewer with the 3D model, axes, north arrow and legends](../assets/integrated_3d/web-export-browser-en.png)

   *Figure 70. Standalone HTML opened from disk with 1.5× vertical exaggeration.*

4. **Exchange the model.** Choose **Export → Export glTF (.glb)…** to open the geometry in a glTF 2.0 application. The scene metadata in extras records the horizontal CRS, the units in metres, the easting/northing/elevation origin and the exaggeration. Each layer records its available legend and its vertical pivot. Local vertices before the node transform use east, up and south. To recover scene positions in metres, add glTF X and Y to the origin easting and elevation, and subtract Z from the origin northing. The node scale preserves the visible exaggeration.

   ![Save dialog for the glTF scene](../assets/integrated_3d/web-export-save-en.png)

   *Figure 71. Selecting the binary glTF file.*

5. **Save a point cloud.** Show the relevant points, samples, flight stations or models in the scene tree. Choose **Export → Export points (LAS/LAZ)…** and set the destination. The LAS 1.4 header records the scene CRS and the points retain their original elevations. Each model contributes one point per active cell centre. The extra field Value stores the value and HasValue indicates its presence. SourceId identifies the layer within the file and SourceType identifies points (1), flight stations (2) or cells (3). PDAL is required. If PDAL lacks LAZ compression, the export uses LAS.

   ![Point export action in the scene](../assets/integrated_3d/point-export-en.png)

   *Figure 72. LAS/LAZ action in the Export menu.*

## Interpret the scene

1. **Identify features.** Choose **Interpret → Identify** and click a visible feature in the QGIS 3D window. For the painted view, choose **Interpret → Open preview…** and select **Identify**. The result panel copies X, Y and Z in the scene CRS, with unexaggerated Z in metres. It shows the available value and units. For an isosurface it queries the active cell containing the hit when one exists. Drillhole intervals show original fields, including hole ID and start and end depths when present. Press Esc or **Finish picking** to exit picking in the native window.

   ![Identification of a flight station](../assets/integrated_3d/interpret-identify-en.png)

   *Figure 73. TMI identification in the TerraWorkbench preview. The native 3D view is visible live in QGIS.*

2. **Measure distance and depth.** Choose **Measure distance** and click two features to get spatial distance, horizontal distance and elevation change. Elevation change is positive when the second point is higher. With **Depth below terrain**, click a point to calculate terrain elevation minus point elevation. The panel displays height above terrain or depth below it. The measurement needs terrain coverage. The original terrain remains available for measurement after cutting. Choose **Refresh view** to use the current camera in the preview. The preview and PNG scale bars are evaluated at the centre of the view. The HTML scale bar updates with zoom. Both export formats show legends for visible features.

   ![3D distance measurement](../assets/integrated_3d/interpret-measure-en.png)

   *Figure 74. Distance, horizontal projection and elevation change in the TerraWorkbench preview. The native 3D view is visible live in QGIS.*

   ![Measurement of depth below terrain](../assets/integrated_3d/interpret-depth-en.png)

   *Figure 75. Elevation difference from terrain in the TerraWorkbench preview. The native 3D view is visible live in QGIS.*

3. **Measure the depth to a threshold.** In **Interpret → Depth to a threshold…** choose the drillholes, the model and the threshold, and press **Calculate**. For each drillhole the table shows the first point below the collar where the trace enters a cell that reaches the threshold. It gives the depth along the hole, the vertical depth, the elevation and the height of that cell. Drillholes without contact are listed as **Not reached**. **Add to scene** places a labelled marker at each contact and a grey one at the end of the drillholes that do not reach the threshold. The contact lies on a cell face, so the depth cannot be more precise than the cell height. The label stays when the body hides the marker.

   ![Blocks by threshold and depth to the first contact](../assets/integrated_3d/levels-scene-en.png)

   *Figure 76. Lightning Creek MVI amplitude with three thresholds and depth to 0.19 SI in five synthetic drillholes.*

4. **Set up the flight survey.** In **Interpret → Flight data and profiles…**, choose a project point or line layer. Choose absolute elevation from a field or geometry Z, or add the radar altitude in metres to the DEM. Set the vertical reference for the absolute elevation field or external DEM. With scene terrain and radar altitude, the flight layer inherits the terrain reference. The panel flags a mix of ellipsoidal and orthometric references. Choose the colour field and enable posts to the terrain where coverage exists if required.

   ![Flight height and profile settings](../assets/integrated_3d/interpret-flight-settings-en.png)

   *Figure 77. Sensor height, posts and TMI profile settings.*

5. **Draw stacked profiles.** In the same dialog choose **Vertical curtain** or **Offset curve**. For points, select the flight line ID and station order. For lines, the profile uses vertex order and each feature's value. The baseline follows the sensor height. Vertical displacement is the value minus the reference, divided by field units per metre. Set the sampling interval and maximum number of profiles. **Add to scene** starts a task that can be cancelled from the QGIS task manager. The sensor, posts, profiles and baseline can be shown separately in the tree.

   ![Stacked TMI curtains and posts](../assets/integrated_3d/interpret-flight-profiles-en.png)

   *Figure 78. TMI profiles and posts in the TerraWorkbench preview. The native 3D view is visible live in QGIS.*

6. **Cut terrain.** In **Interpret → Terrain cut…**, choose a terrain-only box or a north–south, east–west or two-point vertical plane. The plane keeps the left side when looking from the first XY point towards the second. **Reverse terrain cut** switches the retained side. **Restore terrain** clears the cut. The inversion geometry, general clip box settings and layer opacity are preserved.

   ![Terrain cut exposing the inversion](../assets/integrated_3d/interpret-terrain-cut-en.png)

   *Figure 79. Terrain cut in the TerraWorkbench preview. The native 3D view is visible live in QGIS.*

## Survey DEM and Copernicus check

1. Under **Add → Survey DEM and Copernicus check…**, select a point or line layer or a survey database. Confirm the metre-based fields for GPS minus radar or laser range, a contractor DTM, or ground station elevation. A line attribute applies to all of its vertices. For varying station heights, select a point layer with a line ID and sample order.

2. Declare the vertical reference. Copernicus GLO-30 uses EGM2008. When **WGS 84 ellipsoid** is selected, the wizard checks whether PROJ finds the local grid. With the grid available, PROJ transforms EPSG:4979 to the compound CRS EPSG:4326 + EPSG:3855. If the grid is missing, confirm the cancellable 80.6 MB download to the PROJ user directory. Offline, enter a known local undulation N using H = h − N. The conversion requires one of these two sources.

   ![Wizard with a local EGM2008 grid detected](../assets/integrated_3d/grid-detected-en.png)

   *Figure 80. Local EGM2008 grid detected for declared ellipsoidal heights.*

   ![EGM2008 grid download confirmation](../assets/integrated_3d/grid-offer-en.png)

   *Figure 81. File size and destination before download.*

   Use **Get DEM for area…** to retrieve the reference. Set cell size, the distance mask and the local spike filter. IDW interpolates valid heights.

   ![Synthetic radar and a known 28 m geoid undulation.](../assets/integrated_3d/survey-dem-wizard-en.png)

   *Figure 82. Synthetic radar and a known 28 m geoid undulation.*

3. The map shows survey DEM minus Copernicus. The report saved with the GeoTIFFs gives the mean, median, standard deviation, P5, P95, overlap and rejected spikes. A nearly constant shift warrants checking the datum and calibration. Positive local differences over forest may reflect the canopy. Check vegetation and flight records. Water and steep slopes may cause radar noise. Optional fusion requires at least 80 percent coverage, ten overlapping cells, and both percentiles within tolerance. The derived DEM blends survey terrain near lines with Copernicus between lines.

   ![Difference map in QGIS. Red marks higher elevations in the survey DEM.](../assets/integrated_3d/survey-dem-difference-en.png)

   *Figure 83. Difference map in QGIS. Red marks higher elevations in the survey DEM.*

   ![Report with synthetic comparison statistics, a rejected spike and the canopy signal.](../assets/integrated_3d/survey-dem-report-en.png)

   *Figure 84. Report with synthetic comparison statistics, a rejected spike and the canopy signal.*

4. Under **Sensor only: clearance**, subtract the Copernicus surface from GPS height converted to EGM2008. The CSV includes clearance_m. For a survey database the tool publishes a row-aligned channel. Each segment uses the lower endpoint clearance for colouring. The report identifies minima and sampled sections below the threshold. Clearance refers to the Copernicus surface at observed stations and does not substitute for operational flight safety checks.

   ![Clearance report with a section below 50 m.](../assets/integrated_3d/survey-dem-clearance-en.png)

   *Figure 85. Clearance report with a section below 50 m.*

## Formats and display limits

- The wizard also accepts GOCAD Voxet, 3D NetCDF and inversion NPZ volumes. VTK requires a compatible reader. Geosoft Voxel uses the Seequent GX runtime. Keep a Voxet header with its binary. Supported meshes include TSurf and, with meshio, PLY and STL.
- The wizard supports vector points and lines with Z, LAS/LAZ point clouds through PDAL, and block CSV/TXT tables with X, Y, Z, DX, DY, DZ and a value. Clipping a point cloud requires a provider that supports coordinate filters.
- Susceptibility in cgs is multiplied by 4π to convert to SI. Absolute density and density contrast are recorded separately.
- The regular scene limits are 32 layers and 60,000 triangles per layer. **View → Advanced limits** can double them. Safe mode allows 12 layers and 12,000 triangles per layer. When the wizard warns about a large volume, accept reduced display detail or cancel the import.
- Session logs are stored in the terraworkbench/scene3d folder of the QGIS profile. Close the QGIS 3D views before opening a Qgis2threejs preview.

[Troubleshooting · 3D layers are missing](troubleshooting.md#3d-layers-are-missing)
