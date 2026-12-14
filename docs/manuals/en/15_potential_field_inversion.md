# 15. Gravity and susceptibility modelling and inversion

[English](../en/15_potential_field_inversion.md) · [Español](../es/15_inversion_potencial.md) · [Português](../pt/15_inversao_potenciais.md)

## Run a small inversion in QGIS

1. **Optional 3D inversion** is installed through TerraWorkbench’s dependency manager if SimPEG, discretize or choclo is missing. After restarting QGIS, the tool group opens from the Processing Toolbox under **TerraWorkbench → 3D potential-field inversion**.

2. A point layer is loaded with a numeric anomaly, a positive standard deviation and receiver elevations. A grid is reprojected to a projected CRS in metres if needed and converted with QGIS **Raster pixels to points** on the anomaly band. Each point receives its pixel-centre coordinates and value. NoData is excluded. Receiver elevation and uncertainty are added from the survey. In the figure, an 8 × 8 window from zero-based column 32 and row 32 of the synthetic gravity raster yields 64 points in EPSG:32718.

   ![The QGIS raster-to-points tool with the 8 × 8 gravity window.](../assets/en/inv-grid-en.png)

   *The QGIS raster-to-points tool with the 8 × 8 gravity window.*

3. To reproduce the inversions with synthetic channels already in point form, the input is [synthetic_survey_points.csv](../../../sample_data/synthetic/synthetic_survey_points.csv) using easting and northing in EPSG:32718. The subset covers 453250 ≤ X ≤ 453950 and 8644950 ≤ Y ≤ 8647750 (64 points). The exercise uses height_m as the receiver elevation and leaves terrain unset. The exercise uses constant standard deviations sigma_g = 0.05 mGal and sigma_m = 2 nT. The 3D tools need at least five valid observations per dataset. An omitted sigma field triggers an automatic estimate. An omitted receiver elevation uses geometry Z or 0 for 2D points.

4. The method is **3D gravity density inversion (SimPEG)** with gravity_mgal and sigma_g, or **3D magnetic susceptibility inversion (SimPEG)** with magnetic_nt and sigma_m. The small run uses 200 m horizontal cells, 150 m vertical cells, 600 m depth, one padding cell, a 1,000 active-cell limit and four iterations. The exercise uses TensorMesh with sensitivity storage in memory and a fresh output folder per run. The exercise keeps the default inducing field settings for magnetics. Processing expects the upward gravity component in mGal in both gravity forms. Downward-positive data is converted before the field is loaded.

   ![Gravity inversion with the observation field and compact mesh.](../assets/en/inv-gravity-en.png)

   *Gravity inversion with the observation field and compact mesh.*

   ![Scalar magnetic inversion using the same geometry.](../assets/en/inv-magnetic-en.png)

   *Scalar magnetic inversion using the same geometry.*

5. **Run** starts the task. Processing displays its **Log** and progress bar. Progress advances at solver checkpoints. **Cancel** requests that the task stop after the next cancellation check. Cancellation is cooperative and may leave the output folder or intermediate files. A retry uses a fresh folder. If QGIS reports an unsuccessful run after a cancellation request, the cancellation message in the log confirms the cause.

   ![Processing log and progress during the gravity task.](../assets/en/inv-progress-en.png)

   *Processing log and progress during the gravity task.*

   ![Processing log after cancellation of the gravity task.](../assets/en/inv-cancelled-en.png)

   *Processing log after cancellation of the gravity task.*

6. After completion, the result opens in the [inversion viewer](29_inversion_viewer.md). The output folder contains a VTK volume, inversion_model.npz, viewer_manifest.json, the observation/prediction/residual CSV and inversion_summary.json with the convergence history. The NPZ and manifest are kept together. The viewer creates QGIS slice layers and can load the observation and residual layers.

   ![The Processing log after model and convergence products have been written.](../assets/en/inv-completed-en.png)

   *The Processing log after model and convergence products have been written.*

### Processing defaults

| Control | Default |
| --- | --- |
| Mesh and geometry | TensorMesh with horizontal cells of 250 m, vertical cells of 125 m, a depth of 3,000 m and two horizontal padding cells. TreeMesh refinement defaults to two levels. |
| Active-cell limit and iterations | 250,000 active cells and 20 iterations. |
| Scalar regularisation | p = 2, zero IRLS iterations, reference property 0. Sparse p < 2 requires IRLS. |
| Bounds | Density contrast −1.5 to +1.5 g/cm³ and susceptibility 0 to 1 SI. |
| Magnetic field | 50,000 nT, inclination 60°, declination 0°. The wrapper converts true-north declination to the survey grid at the survey centre. |
| Sensitivity matrices | Stored on disk by default. |

## Preparing the problem

Inversion needs observations, uncertainties, receiver coordinates, mesh, active mask and a physical property–response relationship. Potential-field mesh coordinates are metres with upward-positive elevations. Declare the gravity component: up or down. Susceptibility uses TMI in nT and SI properties; the integral gravity engine uses density in g/cm³.

Do not invert observed gravity or total magnetic field without defining regional and corrections appropriate to the model. regional_prediction is removed in data space; reference_model regularises properties. These are different terms, not substitutes.

## Objective and constraints

A reference formulation combines misfit and regularisation:

    φ(m) = ‖Wd (F(m) − d)‖² + β φm(m, mref)

Wd depends on standard deviations in data units. Choosing arbitrary sigma and then claiming weighted RMS ≈ 1 certifies instrument noise is incorrect. Regularisation, beta, norm and reference supply information or preferences about the model.

run_potential_field_inversion accepts built or supplied meshes, active cells, scalar/per-cell bounds, starting model and reference. spatial_property_constraints and build_cell_difference_prior add explicit hypotheses. Do not derive geological constraints from the same anomaly and subsequently treat them as independent evidence.

## Discretisation and memory

Define cell size, depth, padding and topography before fitting. A receiver inside an active prism may create physical or numerical problems. Air/ground separation must match the representation.

For N data and M parameters, a dense scalar sensitivity needs approximately N × M × bytes_per_element. MVI adds three components. RAM, disk and matrix_free modes trade storage, computation and I/O; matrix_free does not remove evaluation cost or guarantee faster execution.

## Execution and export

run_inversion_workflow publishes NPZ, VTK, data CSV and run.json in a new directory. It retains observations, sigma, regional, predictions, model and history. require_data_target can enforce the data objective, but completed execution does not demonstrate geological recovery.

Scalar gravity output is density contrast. Negative susceptibility, where allowed, is an effective contrast under the adopted reference and regional, not automatically an absolute measured property.

## Known geometry versus free geometry

fit_prism_density and fit_prism_magnetization estimate properties of fixed-geometry prisms. This condition reduces ambiguity and differs from recovering a free voxel body. apparent_layer_property also conditions on layer geometry; stabilisation and background must be declared.

See [standalone controls](../../guides/technical/standalone_inversion.md), [regularisation](../../reference/methods/regularization_conventions.md), [apparent properties](../../reference/methods/apparent_properties.md), [recovery](../../validation/reports/voxel_recovery_validation.md) and [SimPEG](https://simpeg.xyz/).

## Related implementation

[inversion](../../../terraworkbench_core/inversion.py), [inversion_workflows](../../../terraworkbench_core/inversion_workflows.py), [spatial_constraints](../../../terraworkbench_core/spatial_constraints.py), [regularization_profiles](../../../terraworkbench_core/regularization_profiles.py), [prism_inversion](../../../terraworkbench_core/prism_inversion.py), [apparent_properties](../../../terraworkbench_core/apparent_properties.py)

![Magnetic susceptibility inversion form with the observed field and receiver elevation selected.](../assets/en/release120-inversion.png)

![Horizontal section of the synthetic susceptibility model, 625 m below the mesh top, in QGIS.](../assets/shared/release120-inversion-map.png)

---

[Contents](README.md) · [Previous](14_structure_depth.md) · [Next](16_mvi_joint_inversion.md)
