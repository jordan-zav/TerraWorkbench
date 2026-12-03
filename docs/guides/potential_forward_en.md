# Editable 2D GRAV–MAG profiles

[Español](potential_forward_es.md) · [Português](potential_forward_pt.md)

## Purpose and assumptions

Build a cross-section with simple polygon bodies and compare independent gravity and magnetic responses with profile observations. This is forward modelling, with no automatic geological interpretation or inversion. Bodies have uniform density and susceptibility contrasts and infinite extent perpendicular to the section. Overlapping bodies add their contrasts. No remanence, demagnetization, finite strike or terrain correction is implemented.

## Open and edit

In QGIS use Raster → TerraWorkbench → 2D GRAV–MAG profile model. In Desktop use Survey → 2D GRAV–MAG profile model. Both use the same public editor source and the independent Core. The Profiles panel also has a 2D GRAV–MAG button: select the current line, map channels explicitly and confirm their units and elevation datum. The profile must approximate a straight section. Distance is cumulative along the profile; manually set the section azimuth to match its positive direction.

The channel mapping accepts declared m, mGal and nT units only. Choose receiver elevation, optional terrain elevation, gravity anomaly and magnetic anomaly separately. Flat z=0 is an explicit option. Magnetic observations must already be anomalies relative to an appropriate background; importing raw total field does not remove the main field.

Select a body in the upper table. Edit density in kg/m³ and susceptibility in SI. Edit its x/z vertices in the lower table; add or remove rows and bodies with the buttons. The preview refreshes after 250 ms. Crossing, touching nonadjacent edges, repeated vertices, zero area, adjacent overlap and receivers within/on bodies are rejected. An invalid edit clears the preview and disables export. Correct the cells to continue. Polygons may be concave and supplied in either winding order.

## Coordinates, field and units

- x follows profile azimuth, clockwise from true north; z is upward. Coordinates are local Cartesian metres with a common explicit vertical reference. No CRS transformation or datum conversion is inferred.
- Density contrast is kg/m³. Gravity is positive downward in mGal.
- D is magnetic declination, east-positive degrees. I is inclination, down-positive degrees, between −90° and +90°. B₀ is positive field magnitude in nT.
- Induced magnetization follows the field, M = Δχ B₀ / μ₀. For section azimuth A, the field direction projected into the section is f = [cos(I) cos(D−A), −sin(I)]. The strike component produces no external anomaly for an infinite uniform extrusion.
- Magnetic output is the first-order total-field anomaly f·B in nT, positive along the main field. It is a linear approximation, not the exact difference of vector magnitudes. Use sufficiently small contrasts/anomalies; self-demagnetization is omitted.

The operator integrates the infinite-line dipole kernel Δχ B₀/(2π) × [2 rrᵀ/r⁴ − identity/r²] over each body area and projects with f on both sides. The production algorithm evaluates exact logarithm and angle edge integrals. Gravity reuses polygon_gravity_2d. Independent adaptive area quadrature and an analytic infinite cylinder verify scales, signs and orientation. These validate software responses for idealized bodies, not geological uniqueness.

## Profile import and export

Import profile CSV requires x_m and z_up_m columns. Optional observed_gravity_mgal and observed_magnetic_nt must be finite and aligned. No missing-value interpolation or coordinate inference occurs. Recipes additionally support topography_xz_m as display context. Receiver elevations affect both operators; the terrain trace does not automatically add a terrain correction. Edit the bodies to represent relief if appropriate.

Each method has its own vertical axis and unit, with predicted blue, observed amber and observed-minus-predicted pink. The section uses equal metric scale; amber points are receivers and green is topography.

Export run requires a new directory and writes recipe.json, bodies.json, curves.csv and provenance.json with parameter and Core source hashes. Existing directories are refused. Reopen recipe.json to repeat the run. Headless equivalent:

~~~python
import json
from terraworkbench_core.api import forward_profile, export_forward_profile
recipe = json.load(open("recipe.json", encoding="utf-8"))
result = forward_profile(recipe)
export_forward_profile(recipe, "new-run")
~~~

CLI: save an operation parameter file containing a recipe key whose value is the complete recipe, then run:

~~~text
mkdir results
terraworkbench run parameters.json --operation potential.profile_forward --output results
~~~

## Walkthrough: edit one body and replay the run

1. In the editor, click **Open recipe** and select [walkthrough-profile.json](assets/potential_structure/walkthrough-profile.json). The synthetic profile has 101 receivers with variable elevations. Its observations were generated with fixed offsets of +0.05 mGal and −2 nT from the initial predictions. Note the small pink residuals and the overlapping blue and amber curves.

   ![Desktop before editing the synthetic body](images/potential-forward-desktop-en.png)

2. In the body table, change Δρ from 500 to 1000 kg/m³ and Δχ from 0.02 to 0.04 SI. Leave the vertices, magnetic field, receiver elevations and observations as loaded. After the preview refreshes, each blue prediction is twice its initial value at every receiver. The pink residuals change. The vertical axes rescale between views, so compare values at the same x in the exported curves.

   ![Desktop after editing density and susceptibility on the same profile](assets/potential_structure/walkthrough-forward-edited-en.png)

3. Click **Export run**, enter a new directory name and confirm. Open its recipe.json with **Open recipe** in a fresh editor. Verify that the two updated contrasts and the two predictions return with the same observations. In curves.csv, compare the observed columns from the edited run with a second export of the starting recipe. Compare the predicted columns before and after and check that observed minus predicted gives the residual.

## Validation and limits

The synthetic screenshot includes explicit variable receiver heights, topography and known observation offsets. Reproduce with scripts/check_potential_forward_ui.py using desktop or qgis and a new output directory, with QT_QPA_PLATFORM=offscreen. Tests are in tests/test_potential_forward.py and tests/test_2d_expansion.py. Limits: 128 bodies, 1024 vertices/body and two million receiver-edge interactions for magnetics. Preview evaluation is synchronous within this budget. No manual desktop interaction is claimed.

Measured gradiometry is not enabled by this feature. See the [evidence inventory](../validation/measured_gradiometry_inventory.md): public survey catalogues exist, but accessible metadata and samples did not establish a complete, reproducible measured-component contract during this task. Grid derivatives are never presented as measured tensors.
