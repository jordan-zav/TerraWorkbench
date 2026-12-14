# 8. Spatial filters, masks and mosaics

[English](../en/08_spatial_filters.md) · [Español](../es/08_filtros_espaciales.md) · [Português](../pt/08_filtros_espaciais.md)

## TerraWorkbench Workflow search

Open the filter selector and type a name, alias, abbreviation, group or domain. The selector matches words in the active language and in English, regardless of case or accents. ASIG finds the single TGA / AS filter for magnetic and gravity grids. The QGIS Processing Toolbox also indexes these terms. [Filter aliases in EN, ES and PT](../../guides/en/tool_reference.md#filter-search-aliases).

TerraWorkbench Workflow products read the unit of the selected band. For a projected grid in metres, field products retain nT or mGal, first derivatives use nT/m or mGal/m, and 2VD uses nT/m² or mGal/m². Tilt, TDX and theta are in degrees. Without a field unit, the export labels it input unit, with the appropriate length denominator for a derivative.

## Layer names

When you choose an output file, the layer uses the filename without its extension. A temporary grid shows the channel, cell size and unit, for example **Grid MAG 25 m**. Project layer selectors reflect added, removed and renamed layers.

The filter stack uses the current name when you apply it, for example **MAG_final > TDR**. When you chain results that still have their automatic names, the stack keeps the base name and lists every operator in order, for example **MAG_final > RTP > 1VD > TDR**. If you rename a result, that name becomes the new base. The layer and recipe store all operators and their parameters.

## Space versus frequency domain

A spatial filter works on raster neighbourhoods; an FFT filter applies a spectral transfer. Some linear filters have related representations in both domains, but a median is nonlinear and has no single Fourier transfer. The 2D circular median and a 1D channel median are distinct tools.

smooth_nine_point provides TerraWorkbench binomial smoothing. The optional smooth_least_squares_9x9 API was removed in 1.1.0 and always raises NotImplementedError; migrate explicitly to smooth_nine_point or circular_median. These alternatives are different filters, with no numerical equivalence claimed. circular_median uses circular support; its size follows the API or form contract. automatic_gain_control changes local contrast: an enhanced anomaly does not necessarily retain its original amplitude for physical-property estimation.

The picker groups nine-point binomial convolution and circular median under Spatial smoothing. AGC uses a square local RMS window under Local statistics and gain. Lanczos sinc interpolation is a spatial gridding tool. Radiometric despiking stays with gamma-ray spectrometry and uses a local median/MAD window.

## Recommended procedure

1. Review raster resolution, orientation and mask.
2. Choose a radius or window appropriate to sampling and purpose.
3. Save a new output and recipe rather than replacing the input.
4. Calculate input–output differences and compare statistics on common support.
5. Examine edges and narrow anomalies even when the result looks cleaner.

Missing-neighbour handling belongs to the particular operator. Do not replace NoData with zero before a median without documenting it. When comparing products, prevent different masks from silently changing which observations enter the RMS.

## Directional and wavelet filtering

grid_tools provides directional filters, mosaics and directional wavelet filtering. Record azimuth, scales, wavelet family, boundary extension and gains. Flight-texture filtering does not automatically identify noise: geology can share the same orientation.

A mosaic must explicitly resolve overlap, precedence, lattice, CRS and missing data. Do not combine products with incompatible amplitudes as equivalent observations. A smooth seam can conceal a datum difference.

## Reviewing an output

Measure range, mean, spread, finite fraction and removed amplitude. Compare profiles crossing features in several directions. If a filter changes units or normalises amplitudes, state it in channel metadata and legends. Separate exploration imagery from the signal used for modelling.

For exact parameters see the [API reference](../../reference/api/en.md), [provider catalogue](../../reference/catalogues/en/qgis.md) and [practical-handbook cautions](../../handbook/en/handbook.md).

## Related implementation

[basic_processing](../../../terraworkbench_core/basic_processing.py), [grid_tools](../../../terraworkbench_core/grid_tools.py)

![Nine-point binomial smoothing form with one pass on the synthetic magnetic anomaly.](../assets/en/release120-spatial.png)

![Smoothed synthetic magnetic anomaly in the QGIS canvas.](../assets/shared/release120-spatial-map.png)

---

[Contents](README.md) · [Previous](07_leveling_gridding.md) · [Next](09_fft_spectra.md)
