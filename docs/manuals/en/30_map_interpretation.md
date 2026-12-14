# 30. Source depth and campaign layouts

[English](../en/30_map_interpretation.md) · [Español](../es/30_interpretacion_mapas.md) · [Português](../pt/30_interpretacao_mapas.md)

## Estimate source depth

Open Processing → TerraWorkbench → Source depth interpretation. Choose **Euler source depth**, **Werner source depth** or **SPI profile source depth**. Select a local raster band or a numeric field from a complete, uniformly spaced point lattice. For scattered points, specify a positive IDW cell size and search radius in metres. The recipe records unsupported cells. Use **Grid survey points to GeoTIFF** to inspect coverage before interpretation when needed. Crop to supported data before running FFT-based Euler or SPI. Enter the level observation elevation in metres in the survey vertical datum.

Euler uses a structural index and a square moving window. Werner uses a profile window and a thin-sheet model. Select the direction across strike for Werner and SPI. SPI uses the selected contact, thin-sheet or cylinder model. Inspect the vector catalogue and the Processing log for thresholds and rejection counts. Depth is positive below the observation plane. Z is positive upward. Model assumptions, interpolation and the FFT boundary can bias estimates.

![Euler Processing form](../assets/en/release120-euler.png)

## Build an editable layout

Open Processing → TerraWorkbench → Campaign layouts → Create campaign layout. Choose a template, list overlays before the layer that defines the extent, and enter the credits, licence and processing history. For quality control, use styled QC flags or residual layers. For interpretation, overlay the depth catalogue on the anomaly grid. For an inversion report, select inversion_summary.json and show a horizontal section or diagnostic map. Compare normalized RMS, completed iterations and misfit. A fit diagnostic does not establish geological recovery.

Review the legend, grid north, coordinates and labels in Project → Layouts. Edit them there and save the QGIS project. Use Export campaign layout package only when you want a PNG or PDF and its checksum manifest. Choose a new destination folder. The package contains the rendered document and manifest. Keep the project and source layers for further editing.

![Grid map](../assets/en/campaign_grid.png)

![Quality control map](../assets/en/campaign_qc.png)

The QC image is the actual flag layer and legend from the supplied acquisition review. BAS / UK Polar Data Centre source attribution remains in chapter 04. It replaces the earlier anomaly-only illustration; a saved campaign composition may use this styled layer as an overlay.

![Interpretation map](../assets/en/campaign_interpretation.png)

![Inversion report](../assets/en/campaign_inversion.png)

[Contents](README.md) · [Previous](29_inversion_viewer.md)
