# TerraWorkbench Knowledge Base

[English](README.md) · [Español](../es/README.md) · [Português](../pt/README.md)

This technical knowledge base supports open, reproducible magnetometry, gravity,
gamma-ray radiometry, spectral processing, survey quality control, forward
modelling and inversion in QGIS and in the Python core.

The knowledge base covers four areas:

1. **Scientific foundations** include formulas, conventions, assumptions and limitations.
2. **Current coverage** describes what TerraWorkbench implements and tests.
3. **Software references** provide open-source projects for study and comparison.
4. **Gaps** identify candidate capabilities that need design, validation and testing.

<a id="navegación"></a>

## Navigation

The [full manual in English, Spanish and Portuguese](../../manuals/README.md)
introduces the contracts, procedures and limits of the available code, with
runnable synthetic examples, figures and an API reference generated from source.
Each edition has 31 chapters and is available in the graphical reader. These
editions complement the concise method notes in the practical handbook, which
has its own source and exporter.

The [voxel recovery validation](../../validation/reports/voxel_recovery_validation.md)
distinguishes data fit, numerical accuracy and body recovery. It documents
cell-wise bounds, spatial assumptions and tests against held-out geometries.
Multiple geological configurations can fit the same data.

The practical handbook provides a starting point, with 15 chapters and 34
equivalent method notes, shared equations and links to primary sources. The
graphical interface includes search and a chapter selector. The handbook covers
GRD import, channels, coordinate reference systems, profiles, interpolation,
filters, magnetometry, gravity, radiometry, source interpretation, inversion,
electrical and electromagnetic methods, ground-penetrating radar, seismics
and LAS well logs.

- [Manual práctico en español](../es/handbook.md)
- [Practical handbook in English](handbook.md)
- [Manual prático em português](../pt/handbook.md)

The [source for the Foundations tab](../../../ui/knowledge_content.py) supplies
the three portable editions through [export_handbook.py](../../../scripts/export_handbook.py).
The [coverage map](../roadmap_cobertura.md) describes the scope of the public
gravity and radiometry cases. The [Carson Sink](../../guides/en/carson_sink_gravity.md)
and [Hydraulic and Tellus A9](../../guides/en/hydraulic_radiometry.md) guides use
field data. The [Python notebook](../../../notebooks/README.md) and
[API example](../../../examples/manual/api/README.md) indexes collect procedures
that run without QGIS and provide navigation in all three languages.

The historical documents below are preserved in full. Their level of detail
varies by language. The practical handbook is the common, synchronised reference.
The original technical API reference is identified as English-language material
and opens on request. Identifiers, channel names, JSON keys and original library
messages retain their spelling across languages.

| Document | Purpose |
| --- | --- |
| [Referencia de campos potenciales — Español](../es/potential_fields_reference.md) | Scientific reference on magnetometry, gravity, FFT, preparation and 3D inversion |
| [Potential-field reference — English](potential_fields_reference.md) | English reference for the same TerraWorkbench scientific domains |
| [Referência de campos potenciais — Português](../pt/potential_fields_reference.md) | Portuguese reference for the same TerraWorkbench scientific domains |
| [Reference repositories](../repositorios_referencia.md) | Open-source projects grouped by function, licence and appropriate use |
| [Coverage and gaps](../roadmap_cobertura.md) | Current capabilities, gaps and the order of planned extensions |
| [Historical software register](../sources.json) | Historical inventory with dates of earlier licence reviews |
| [Handbook sources](../handbook_sources.json) | Links between method notes and sources, generated from the interface content |
| [Processing overlap audit](../../validation/reports/processing_overlap_audit.md) | Shared interfaces, differences between methods and scope of the review |
| [Numerical and capacity validation](../../validation/reports/numerical_capacity_validation.md) | Independent comparisons, databases with eight million rows and recovery after interruption |
| [Inversion validation](../../validation/reports/inversion_validation.md) | Synthetic cases, independent prediction, gravity conventions and recovery limits |
| [Public inversion benchmark](../../validation/reports/public_inversion_benchmark.md) | Versioned external dataset, reference reproduction and differences between engines |
| [Processing benchmark with public data](../../validation/reports/public_processing_benchmark.md) | Gravity, magnetics, terrain, interpolation, radiometry and spectra, with sources, hashes, errors and limits |
| [Convergence and resolution](../../validation/reports/inversion_convergence_resolution.md) | Internal solver, parameter sensitivity and ambiguity of deep geometries |
| [Validation of other inversion methods](../../validation/reports/inversion_methods_validation.md) | MVI, directional controls and electrical, FDEM and SP fits with fixed geometry |
| [Dispersive IP and constrained MVI](../../reference/methods/dispersive_ip_mvi.md) | Spectral and time-domain Cole–Cole, pulses, windows, linearised spatial inversion and vector MVI controls |
| [IP with current history](../../reference/methods/ip_current_history.md) | Signed pulses, polarisation memory, primary normalisation and time-domain fitting by zone |
| [Stacked IP modelling and inversion](../../reference/methods/ip_stacking.md) | Selection of current-off intervals, weights and explicit stacking conventions |

<a id="regla-de-evidencia"></a>

## Evidence criteria

Evidence is recorded separately for core implementation, synthetic testing,
independent comparison, QGIS integration and field validation. An implemented
API can have synthetic evidence alone. A visible form establishes the presence
of its controls.

Validation for a specific use requires:

- documented formula and sign convention
- defined units, coordinate reference system, vertical direction and azimuth
- physical parameters identified separately from numerical parameters
- a synthetic test with an expected response
- comparison with at least one independent implementation or publication
- a QGIS test with output that can be reopened
- warnings about instability, edges, NoData and non-uniqueness
- stated dependencies and licences where applicable

A planned capability still requires validation. Numerical equivalence requires
quantitative comparison.

Each method note lists its contextual sources. Verification of the implemented
equations requires specific evidence. Adaptive bounds, finite-layer properties
and structural attributes require their own tests and derivations. Chapter
sources provide general background.

<a id="convenciones-mínimas-compartidas"></a>

## Shared minimum conventions

Each future entry must specify:

- **domain** such as spatial, FFT, mixed, physical correction or inversion
- **input** such as points, lines, a regular raster, a DEM, topography or a 3D model
- **output and units** such as nT, nT/m, mGal, kg/m³ or SI
- **axes** for east, north and the positive vertical direction
- **azimuth** with its origin and direction of rotation
- **height** as geometric or ellipsoidal, orthometric or above ground
- **magnetic field** with date, IGRF, inclination, declination and remanence
- **stability** with filling, detrending, padding, tapering, gain and edge treatment
- **uncertainty** with sensitivity to noise, discretisation, regularisation and the initial model

<a id="flujo-para-incorporar-una-referencia"></a>

## Adding a reference

1. Record the canonical URL, licence and date in sources.json.
2. Review the documentation, tests and publication before considering code reuse.
3. Record differences in axes, units, FFT convention and normalisation.
4. Design a small, reproducible synthetic case.
5. Implement the method through a QGIS algorithm with explicit parameters.
6. Compare results and tolerances and retain the validation evidence.
7. Update the coverage matrix and the user-facing handbook.

<a id="procedencia"></a>

## Provenance

The [3D inversion extensions](../../validation/reports/inversion3d_extensions.md)
document storage and sensitivity operators, joint artifacts, MVI units and
scalable linear diagnostics with explicit scientific limits.

The [2D extensions](../../validation/reports/2d_extensions.md) document calibrated
radon reconstruction, gravity from polygons and geostatistics, including
conventions, uncertainty, references and reproducible validation.

The initial scientific reference came from the project's working materials.
The files here are versioned and evolve with the code. Claims about external
software are verified against its repositories or official documentation.
Attached material serves as reference.
