# 11. Land gravity, networks and 2D models

> **Land gravity validated with field data** · Carson Sink CG-5 was replayed from meter readings through a 19-day multibase network and complete Bouguer anomaly. Station CBA RMSE was 0.44 mGal against the published reduction. Bushveld tested regional reduction from absolute gravity. The coastal and marine reduction was tested from published free-air anomaly to complete Bouguer and a minimum-curvature grid at Monterey Bay, using 254 land and water samples from the IGPP v33 and SRTM15+ products. A separate controlled boat example covers motion correction. [IGPP v33](https://www.generic-mapping-tools.org/remote-datasets/earth-faa.html).
>
> **Raw airborne reduction in development** · The Harlan (1968) Eötvös term is available and was checked against the delivered QUEST motion correction (0.205 mGal RMSE). Full reduction from raw AIRGrav accelerations remains in development.

[English](../en/11_gravimetry.md) · [Español](../es/11_gravimetria.md) · [Português](../pt/11_gravimetria.md)

## From instrument readings to an anomaly

Begin a reduction by identifying the input: relative reading, calibrated observed gravity, disturbance, free-air anomaly or Bouguer anomaly. Resolve instrument and motion corrections before interpreting an anomaly as a subsurface effect. Do not infer processing status from a filename.

normal_gravity_grs80 returns normal gravity on the GRS80 ellipsoid in mGal using Somigliana. normal_gravity_somigliana accepts explicit constants; changing them means the result must not automatically be labelled GRS80. Receiver elevation and terrain elevation enter different terms.

Classical free-air reduction uses orthometric observation height H in metres, such as MSLZ or a surveyed NAVD88 elevation. A gravity disturbance uses normal gravity at the geometric height h above the ellipsoid, as in Bushveld. Confirm the datum of any GPS height; h = H + N, where N is the geoid undulation. Substituting GPSZ for MSLZ in QUEST shifts the linear free-air term by about 3.7 mGal. The connected form flags likely channel–datum mismatches and leaves the selection under your control.

![Vertical datum warning for GPSZ in a mean sea level reduction](../assets/en/connected-gravity-datum.png)

## Reduction scheme

Under a common land convention, simple Bouguer anomaly combines observed and normal gravity, free-air correction and slab attraction:

    g_B_simple = g_observed − γ + C_free_air − C_slab

The slab term depends on density and terrain height; free air depends on observation height. Keep slab coefficient, units and height reference explicit. land_gravity_reduction requests these in its contract and produces numerical provenance.

Complete anomaly adds terrain and, depending on the recipe, curvature or other reductions. Verify the sign and definition of an incoming attraction or correction. A gravity disturbance formed using normal gravity at the relevant elevation is not identical to every free-air-anomaly definition.

## Networks and drift

adjust_gravity_network estimates a network using stations, instruments, times and references. Anchors set the datum; uncertain anchors must not later be treated as exact, and their common covariance must be retained. Estimated drift does not automatically correct unsupplied tides or loading.

fit_bouguer_density explores density under a declared statistical relationship. Anomaly–topography association can reflect geology as well as reduction density. Examine ranges, residuals and sensitivity before adopting one value across an area.

## Solid-Earth tide and connected network adjustment

The meter step subtracts the supplied or synthesized tide contribution in mGal, positive downward as observed gravity. Longman (1959) computes the lunisolar acceleration from acquisition time, geodetic latitude and longitude, and observation height above sea level. The implementation uses UTC as an approximation to UT1 and a constant gravimetric factor of 1.16. The model covers solid-Earth tides. Ocean loading, polar motion and atmospheric effects require separate terms when relevant. [Longman (1959)](https://doi.org/10.1029/JZ064i012p02351).

An hourly comparison at 0°, 30°, 50° and 70° N over 30 days in January 2024 gave a maximum absolute difference of 4.59 µGal and site RMS differences of 1.03–1.38 µGal against ETERNA PREDICT 3.4 with HW95. Both predictions used the same factor of 1.16 for the solid-Earth lunisolar tide. Longman is suitable as a default for typical exploration precision of 10–50 µGal. For a correction budget of only a few µGal, use a supplied tide channel from a site-appropriate model and account for ocean loading where relevant. [Wenzel (1996), ETERNA](https://publikationen.bibliothek.kit.edu/188396).

The multibase option fits station gravity plus a separate intercept and linear drift for each circuit. Select at least one exact absolute base and repeat enough stations at distinct times to constrain the network. Reading standard errors set the inverse-variance weights. The residual is observation minus the prediction after the tide is removed. The flag uses the residual divided by its leverage-adjusted standard error, and the formal station error assumes independent reading errors. An exact base has zero formal error. The workspace publishes the adjusted values and all reading diagnostics, and the recipe records the acquisition inputs and correction parameters. [Connected gravity examples](../../guides/en/gravity_workflow.md).

The sparse adjustment scales past the historical dense solver limit. Inspect the number of circuits and fixed bases, degrees of freedom and inverse-variance-weighted residual RMS in mGal. A reading with leverage near 1 has no independent residual check. The workspace publishes leverage, valid station reading counts, standardised residuals and flags. A possible outlier has |r/σ| above the chosen threshold; untestable residuals have an empty flag.

In 1.3.0, the connected land workflow supports terrain relative to the station plane (TC_Ω), up to 250,000 DEM cells and 250 million station–cell interactions, and multilevel minimum-curvature gridding with tension and blanking. For moving sensors, declare the Eötvös sign and flight-height reference before selecting the Harlan airborne model.

## Marine and coastal Bouguer

The coastal model uses mean sea level as the zero plane and takes positive-down water depth d. For observations at the surface or above it, the signed plate effect offshore is A = −2πG(ρrock − ρwater)d × 10⁵ mGal. The simple anomaly is FAA − A, so the water replacement adds a positive correction. At dry stations, A = 2πGρrock h × 10⁵ for ground height h. Free air uses the separate sensor height.

The complete model uses one north-up DEM with positive-up ground and bed elevations. The gravity of rock above zero contributes at ρrock. A submerged bed contributes a deficit at ρwater − ρrock between the bed and zero. Both components affect every station, including dry stations near the coast. If P is the signed prism effect and T = A − P, the complete anomaly is FAA − A + T − B = FAA − P − B. Bullard B uses the land polynomial on local thickness with the signed density for each medium. This is a local curvature approximation. Evaluate sensitivity to the finite DEM extent and resolution.

Use 2670 kg/m³ for the initial rock density and 1030 kg/m³ for water in coastal mode. The water surface is represented by the reference plane, so elevated lakes require a model that represents their water surface separately. Inspect bathymetry sign, metre units and coverage of the submerged bed. [Connected coastal basin example](../../guides/en/gravity_workflow.md#marine-and-coastal-bouguer).

## Polygon profiles

polygon_gravity_2d uses X/upward-Z sections, kg/m³ density and infinite extent normal to the section. Its vertical component is downward-positive in mGal. fit_polygon_densities fits properties with fixed geometry; it does not automatically recover vertices or finite lateral extent.

## Acceptance checks

Verify latitude, horizontal datum, heights, instrument scale, repeat bases, drift, free-air term, density and topography. Inspect corrections separately. Before inversion, confirm whether observations are upward- or downward-positive and whether they are contrasts relative to a regional.

For publication, the [Bouguer and residual isostatic anomaly sheet presets](25_api_workflows.md#geodetic-norths-and-sheet-options) apply display settings to an existing grid. They do not apply gravity reductions.

See [reductions and conventions](../../guides/technical/standalone_acquisition.md), [networks and profiles](../../validation/reports/2d_extensions.md) and [Boule normal gravity](https://www.fatiando.org/boule/latest/user_guide/normal_gravity.html). Function defaults do not replace survey metadata.

## Related implementation

[gravity_corrections](../../../terraworkbench_core/gravity_corrections.py), [gravity_network](../../../terraworkbench_core/gravity_network.py), [gravity_profiles](../../../terraworkbench_core/gravity_profiles.py)

![Free-air anomaly form with input and correction fields.](../assets/en/release120-gravity.png)

---

[Contents](README.md) · [Previous](10_magnetometry.md) · [Next](12_terrain_isostasy.md)
