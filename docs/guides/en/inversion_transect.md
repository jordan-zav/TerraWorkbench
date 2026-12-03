# Inversion review by transect in QGIS and Desktop

[English](inversion_transect.md) · [Español](../es/inversion_transect.md) · [Português](../pt/inversion_transect.md)

## Guided exercise with two models

Copy folders A and B from the [synthetic example](../assets/transect/example/README.md) to a writable location. Keep each NPZ with its manifest and leave fit.npz in A. The exercise uses saved models and curves and requires no SimPEG execution.

1. In **QGIS**, open **Raster → TerraWorkbench → Inversion viewer** and load A/model.npz. In **Desktop**, use **Depth & 3D Inversion → Load model NPZ** and choose the same file. Open **Transect**. When space is limited, click **Expand plots** and scroll within the plot. **Show controls** restores the form.
2. In **Vertices XY (JSON)** paste [[500000, 8650050], [500800, 8650050]]. Set **Cross-track tolerance** and **Sample spacing** to 25 m. Keep all recorded lines selected and click **Apply**. Eight observations remain. L10 passes 8 m from the transect and L20 is 120 m away, beyond the tolerance.
3. Hover over the positive residual at 350 m, or focus the plot and use the left and right arrows. The viewer shows **L10-04**. The residual is +0.16 mGal and sigma is 0.08 mGal, so the plot shows +2. The orange line links the profile and section. The orange point marks the original station, 8 m from the transect.

![QGIS with residual L10-04 linked to the map and section](../assets/transect/qgis-linked-en.png)

4. Click **Choose B** and open B/model.npz. A and B share a density scale. B−A uses its own scale centred on zero. From 650 to 800 m all three panels are blank because B has no active cells there. The blank area is NoData. The upper profile continues to show the recorded fit for A.
5. Check the support message. This example has no saved resolution diagnostic. Cursor alignment and differences in density between A and B describe other aspects of the review.

![Desktop with A, B, B−A and the end without common coverage](../assets/transect/desktop-compare-en.png)

See also the [comparison in QGIS](../assets/transect/qgis-compare-en.png) and [linked cursor in Desktop](../assets/transect/desktop-linked-en.png). The captures come from QGIS 3.44.12 and Desktop 1.3.0 running offscreen.

## Transect controls and limits

Open a saved gravity or scalar magnetic inversion result and choose the Transect tab. The existing XY comparison remains available through Compare variants in QGIS. The transect tab works from the recorded model and fit; it does not rerun inversion. Use Capture transect on QGIS map and right-click to finish, or capture vertices on the Desktop map and then Apply. You can also enter a JSON array of projected XY vertices, such as [[0, 0], [100, 0]]. If the fit records line IDs, select a line to trace its original acquisition order.

Set the cross-track tolerance in metres. Only original observations within this distance of a finite polyline segment appear. The distance axis follows the polyline; a bend is not replaced with a straight chord. The view keeps original observation IDs, shows observed and predicted points, sigma bars only when sigma was recorded, and normalized residuals only when sigma exists. It does not connect observations across gaps or interpolate a remote line. Hover a point or section to link the cursor to the map and the source observation. The section below uses containing active cell values; inactive and outside cells are NoData.

Choose B to display A, B and B−A along the same distance and elevation grid. Property and units must match. Both models need equivalent projected metre CRS definitions, including datum, and matching declared vertical datum/reference metadata. If both omit the vertical reference, the view says so. Sample spacing is declared in metres; a finer display grid does not improve native mesh resolution. B is sampled at A's cell-centre display positions, and all three panels show only the finite common active footprint. NoData is never replaced with a value. The comparison uses absolute elevation and does not shift meshes to force agreement.

The support panel remains unavailable unless the run supplies a transect_support.json file bound by SHA-256 to the exact model NPZ. Its producer must be matrix_free_resolution.stochastic_linear_resolution for a fixed unconstrained linear scalar density or susceptibility parameterization, with converged precision solves and matching active-cell order. The displayed resolution diagonal and probing error are diagnostic evidence about support under that specific linear system. They are not depth of investigation or geological uncertainty. MVI, IRLS, nonlinear fits and absent records do not acquire this diagnostic by inference.

For a qualifying fixed linear run, pass the unchanged stochastic_linear_resolution result to save_transect_support with the actual CG tolerance and an explicit fixed_unconstrained_linear declaration. The helper creates the bound record once and refuses to overwrite an existing one. Keep the sensitivity operator, regularization, data standard deviations, beta and model parameter order in the run provenance so the calculation can be reproduced.

The sample screenshots and tests check software behavior. They do not establish geological recovery, field QC or vertical datum correctness of an external input.
