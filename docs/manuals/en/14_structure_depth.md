# 14. Structural attributes and source depth

[English](../en/14_structure_depth.md) · [Español](../es/14_estructura_profundidad.md) · [Português](../pt/14_estrutura_profundidade.md)

## Mathematical products and interpretation

Gradients, phase, texture and orientations support contrast exploration. A computed edge is not automatically a fault, lithological contact or mineralised body. Recording scale, prior filtering and mask distinguishes an interpretation from the numerical product behind it.

structural_attributes contains multiscale monogenic phase, local texture and orientation entropy. Wavelengths, bandwidth, noise threshold, value range and bin origin affect results. Axial entropy recognises that directions separated by 180° may describe one axis. Sampling or flight texture can also create a dominant orientation.

lineament_geometry converts boolean skeletons into paths. Mask, metric spacing and first-pixel origin are explicit. Branches, cycles and endpoints must not be smoothed or joined without recording another operation. Length depends on pixel representation and connectivity.

## Euler

The homogeneity equation relates field derivatives to source position, background and structural index. A common form is:

    (x − x0) Tx + (y − y0) Ty + (z − z0) Tz = N (B − T)

Index N, window size, derivatives, coordinates and background must agree. A solution cloud can reflect noise, mixed sources or poor conditioning. euler_window, euler_grid and euler_profile do not justify accepting every solution merely because a linear fit completed.

## Werner and SPI

werner_profile and spi_profile rely on source and profile-geometry assumptions. Review source model, window length, sampling, height and edges. A depth from a contact approximation differs in interpretation from one for a cylindrical source. Grid and profile APIs do not automatically share all assumptions.

## Interpretation procedure

1. Define the geological question and a plausible source model.
2. Prepare a field with known corrections and units.
3. Compare scales/windows without selecting only the most attractive result.
4. Reject insufficient support, range or conditioning using predeclared criteria.
5. Compare independent data, terrain, mapping and trajectories.
6. Export solution catalogue and parameters, as well as the chosen figure.

See [source depth](../../reference/methods/source_depth.md), [structural attributes](../../reference/methods/structural_attributes.md) and their method-specific references. Depth catalogues are model solutions, not direct basement observations.

## Related implementation

[source_depth](../../../terraworkbench_core/source_depth.py), [structural_attributes](../../../terraworkbench_core/structural_attributes.py), [lineament_geometry](../../../terraworkbench_core/lineament_geometry.py)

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

![Euler source-depth form with the synthetic magnetic raster, structural index and window controls.](../assets/en/release120-euler.png)

![Accepted Euler solution locations over the synthetic magnetic anomaly in QGIS.](../assets/en/release120-euler-map.png)

---

[Contents](README.md) · [Previous](13_radiometry.md) · [Next](15_potential_field_inversion.md)
