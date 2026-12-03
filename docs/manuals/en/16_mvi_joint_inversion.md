# 16. MVI, joint inversion and structural assumptions

[English](../en/16_mvi_joint_inversion.md) · [Español](../es/16_mvi_conjunta.md) · [Português](../pt/16_mvi_conjunta.md)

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

---

[Contents](README.md) · [Previous](15_potential_field_inversion.md) · [Next](17_resolution_uncertainty.md)
