# 16. MVI, joint inversion and structural assumptions

[English](../en/16_mvi_joint_inversion.md) · [Español](../es/16_mvi_conjunta.md) · [Português](../pt/16_mvi_conjunta.md)

## Run MVI and joint inversion in QGIS

1. **3D magnetic vector inversion — MVI (SimPEG)** appears under **3D potential-field inversion**. The point layer supplies magnetic_nt, sigma_m and height_m. The exercise uses the small TensorMesh settings from [Chapter 15](15_potential_field_inversion.md). The Processing form solves Cartesian components, regularised **By vector component** by default, or **By amplitude**. Bounds default to −1 and +1 in effective susceptibility SI per component. This form has no spherical solver selector. After the task runs, the NPZ opens in the viewer for inspection of amplitude, components and directions.

   ![MVI form with Cartesian component regularisation.](../assets/en/inv-mvi-en.png)

   *MVI form with Cartesian component regularisation.*

   ![MVI component regularisation and bounds.](../assets/en/inv-mvi-controls-en.png)

   *MVI component regularisation and bounds.*

2. **Joint 3D gravity–magnetics inversion (cross-gradient)** takes gravity and magnetic points in the same projected CRS. The exercise uses the same layer twice, with separate anomaly, sigma and elevation fields. An optional terrain field comes from the gravity layer. The exercise uses the small mesh dimensions from [Chapter 15](15_potential_field_inversion.md), TreeMesh and a fresh output folder. The joint algorithm estimates density contrast and scalar susceptibility.

   ![Joint inversion with separate fields for both datasets.](../assets/en/inv-joint-en.png)

   *Joint inversion with separate fields for both datasets.*

   ![Joint mesh settings and the default cross-gradient weight.](../assets/en/inv-joint-controls-en.png)

   *Joint mesh settings and the default cross-gradient weight.*

3. The viewer lists both properties. The separate fits are recorded in joint_inversion_summary.json and the two residual CSV files. The accompanying .columns.json files record the survey CRS and units. The default is TreeMesh with two refinement levels, 250 m × 125 m cell sizes (horizontal × vertical), 3,000 m depth, two padding cells, 250,000 active cells and ten iterations. The cross-gradient weight defaults to 2 × 10¹². The density and susceptibility bounds, inducing field and disk sensitivity defaults match the scalar forms.

4. In **Transect**, the line is captured on the QGIS map or entered as XY vertices in the model CRS. The example uses vertices [453225, 8646150] and [453975, 8646150], a 50 m cross-track tolerance and 100 m sample spacing. After applying the line, **Observed survey** switches between gravity and magnetics along the same line. The model property is selected separately. Each fit shows the observed and predicted values and the residual divided by its recorded sigma. For older joint results, the viewer uses the recorded run CRS when the CSV predictions match the saved model output and the stations lie inside the model footprint. Otherwise, the survey CRS is specified in the CSV crs column or in its .columns.json file.

   ![Gravity fit and density section along the joint inversion transect.](../assets/en/joint-transect-gravity-en.png)

   *Gravity fit and density contrast section along the joint inversion transect.*

   ![Magnetic fit and susceptibility section along the same transect.](../assets/en/joint-transect-magnetics-en.png)

   *Magnetic fit and susceptibility section along the same transect.*

## Differences from scalar susceptibility

MVI allows effective magnetisation components instead of fixing direction to the inducing field. It increases parameter count and ambiguity. Improved fit may reflect flexibility, not a geologically correct recovered direction.

Cartesian representation uses axis components. Spherical representation separates amplitude and angles and introduces difficulties at zero amplitude and poles. When comparing/exporting, determine whether a field is effective SI susceptibility or A/m magnetisation; historical unsuffixed names retain documented compatibility conventions.

## Solver controls

For an isolated magnetic source with good survey coverage, MVI can locate the high-amplitude body while its voxel directions remain uncertain. MVI estimates total magnetisation, the sum of induced and remanent magnetisation. In the synthetic sphere, the amplitude-weighted direction of the recovered body was about 20° from the true vector with component regularisation and 33° with amplitude regularisation. Start with QGIS's component default, use measured data uncertainties, and compare cell sizes and mesh origins before interpreting directions. With independent geological constraints, test the spherical formulation or a model restricted to the source volume.

Vector, amplitude and component regularisation impose different priors. The spherical scheme has a Cartesian stage and chart rules for zero amplitude/poles. An undefined polar azimuth is not a determined direction.

Scaling SI amplitudes against radian angles affects the inner solve. Diagnostics distinguish raw and scaled CG residuals; satisfying one does not imply satisfying the other. Adaptive IRLS is the Core reference; frozen-weight strategies remain experimental diagnostics and may exhaust budgets.

## Joint inversion

run_joint_cross_gradient_inversion combines gravity and magnetics with a cross-gradient penalty. It favours structural relations under the chosen weight but does not enforce a unique petrophysical relationship. Regions without gradients also affect interpretation of coupling.

Each dataset needs its own sigma, regional, component and units. Examine misfits separately: a low sum can conceal a poorly explained dataset. Distinguish data objective, CG tolerance and outer model-change criterion. Gauss–Newton cross-gradient Hessian and the historical stabilised mode retain recipe differences.

## Communicating current status

Repository reports include synthetic tests, comparisons and failed recovery cases. Do not summarise them as solved MVI or closed 3D inversion. Known-geometry and free-voxel experiments answer different questions.

Before interpretation, compare starting models, references, structural weights, bounds and resolution under a predeclared design. Reserve observations/geometries for final evaluation. Residual, direction and amplitude maps should be accompanied by convergence states and physical limits.

See [spherical MVI](../../reference/methods/spherical_mvi.md), [stability](../../validation/reports/mvi_stability.md), [IRLS](../../validation/reports/lagged_irls.md), [outer sensitivity](../../validation/reports/mvi_outer_sensitivity.md), [acceptance](../../validation/reports/mvi_acceptance.md) and [causal diagnosis](../../validation/reports/mvi_causal_diagnosis.md).

## Related implementation

[spherical_mvi](../../../terraworkbench_core/spherical_mvi.py)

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

![Magnetic vector inversion form with the observed field, receiver elevation and model bounds.](../assets/en/release120-mvi.png)

![Horizontal slice of the synthetic MVI amplitude, 625 m below the mesh top, in QGIS.](../assets/shared/release120-mvi-map.png)

Example with public data: [scalar and vector inversion at Lightning Creek](../../guides/en/mvi_lightning_creek.md).

---

[Contents](README.md) · [Previous](15_potential_field_inversion.md) · [Next](17_resolution_uncertainty.md)
