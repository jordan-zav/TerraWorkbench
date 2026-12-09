# Documentation / Documentación / Documentação

[English](README.md) · [Español](README.es.md) · [Português](README.pt.md)

[Desktop quick start: local wheels, CC0 map, linked selection and PNG export](../desktop/QUICKSTART.md).

Standalone Desktop installation (local build, without QGIS): [English](../desktop/INSTALL.md) · [Español](../desktop/INSTALL.es.md) · [Português](../desktop/INSTALL.pt.md).

| Start here / Para empezar / Para começar | English | Español | Português |
| --- | --- | --- | --- |
| 1. Import a survey / Importar un levantamiento / Importar um levantamento | [Quick start](guides/en/quick_start.md) | [Inicio rápido](guides/es/quick_start.md) | [Início rápido](guides/pt/quick_start.md) |
| 2. Follow a tutorial / Seguir un tutorial / Seguir um tutorial | [QGIS workflows](guides/en/README.md) | [Flujos QGIS](guides/es/README.md) | [Fluxos QGIS](guides/pt/README.md) |
| Airborne, ground and coastal gravity / Gravimetría aérea, terrestre y costera / Gravimetria aérea, terrestre e costeira | [Gravity](guides/en/gravity_workflow.md) | [Gravimetría](guides/es/gravity_workflow.md) | [Gravimetria](guides/pt/gravity_workflow.md) |
| Airborne radiometry / Radiometría aérea / Radiometria aérea | [Radiometry](guides/en/radiometry_workflow.md) | [Radiometría](guides/es/radiometry_workflow.md) | [Radiometria](guides/pt/radiometry_workflow.md) |
| Airborne magnetics / Magnetometría aérea / Magnetometria aérea | [Search Phase III / Kemess](guides/en/search_iii_kemess.md) | [Search Phase III / Kemess](guides/es/search_iii_kemess.md) | [Search Phase III / Kemess](guides/pt/search_iii_kemess.md) |
| Ground gravity and 3D inversion / Gravimetría terrestre e inversión 3D / Gravimetria terrestre e inversão 3D | [Carson Sink CG-5 / USGS 3DEP](guides/en/carson_sink_gravity.md) | [Carson Sink CG-5 / USGS 3DEP](guides/es/carson_sink_gravity.md) | [Carson Sink CG-5 / USGS 3DEP](guides/pt/carson_sink_gravity.md) |
| Airborne gamma-ray spectrometry and RGBA ternary / Espectrometría gamma aérea y ternario RGBA / Espectrometria gama aérea e ternário RGBA | [NRCan Hydraulic / GSI Tellus A9](guides/en/hydraulic_radiometry.md) | [NRCan Hydraulic / GSI Tellus A9](guides/es/hydraulic_radiometry.md) | [NRCan Hydraulic / GSI Tellus A9](guides/pt/hydraulic_radiometry.md) |
| Python and CLI without QGIS / Python y CLI sin QGIS / Python e CLI sem QGIS | [Headless workflows](guides/en/headless_python_cli.md) | [Flujos sin QGIS](guides/es/headless_python_cli.md) | [Fluxos sem QGIS](guides/pt/headless_python_cli.md) |
| Editable 2D GRAV–MAG profiles / Perfiles editables / Perfis editáveis | [Forward modelling](guides/potential_forward_en.md) | [Modelado directo](guides/potential_forward_es.md) | [Modelagem direta](guides/potential_forward_pt.md) |
| 3. Look up a tool / Consultar una herramienta / Consultar uma ferramenta | [Tool reference](guides/en/tool_reference.md) | [Referencia](guides/es/tool_reference.md) | [Referência](guides/pt/tool_reference.md) |
| 4. Read the complete manual / Leer el manual completo / Ler o manual completo | [Manual](manuals/en/README.md) | [Manual](manuals/es/README.md) | [Manual](manuals/pt/README.md) |

[Python notebooks](../notebooks/README.md) / [Cuadernos Python](../notebooks/README.es.md) / [Cadernos Python](../notebooks/README.pt.md) · [Practical handbook / Fichas prácticas / Fichas práticas](handbook/README.md) · [Core API and method reference / API y métodos / API e métodos](reference/README.md)


The complete 31-chapter manual covers import, processing, inversion, uncertainty, the QGIS interface and the Core APIs. The practical handbook has shorter method cards in English, Spanish and Portuguese.

Documentation is separated by purpose:

- [Guides](guides/README.md): operational workflows and interface usage.
- [Reference](reference/README.md): method contracts, generated APIs and QGIS catalogues.
- [Validation](validation/README.md): reports and machine-readable public summaries and permitted campaign records.
- [Research](research/README.md): proposals and experimental scope, distinct from validated capabilities.
- [Public benchmark datasets](datasets/README.md) / Datos públicos de referencia / Dados públicos de referência
  - [Search Phase III / Kemess](datasets/search_phase_iii.md)
  - [Carson Sink CG-5 / USGS 3DEP](datasets/usgs_carson_sink.md)
  - [NRCan Hydraulic](datasets/nrcan_hydraulic.md)
  - [GSI Tellus A9](datasets/gsi_tellus_a9.md)
  - [NRCan Toodoggone](https://open.canada.ca/data/en/dataset/64d48f52-6552-53c0-a471-796c28da87f9)
  - [Southern Africa ground gravity](datasets/southern_africa_gravity.md)
- [Legal](legal/README.md): third-party notices.

The [path migration map](path_migrations.json) records the former locations. Reports retain their historical language and stated scope. Test counts are snapshots, not current release certificates.

| Area | Entry points |
| --- | --- |
| Repository and contribution boundaries | [Repository structure](guides/repository_structure.md) |
| Independent engine and API | [Scientific Core](guides/scientific_core.md), [Core implementation scope](research/core_expansion_implementation.md), [typed workflows](guides/core_workflows.md), [standalone acquisition](guides/standalone_acquisition.md) |
| Survey data and import | [Workspaces](guides/survey_workspaces.md), [survey explorer](guides/survey_explorer.md), [basic processing](guides/basic_processing_migration.md), [interpolation](reference/methods/interpolation_methods.md) |
| QGIS interface | [Workbench](guides/geophysical_workbench_gui.md), [localization](guides/localization.md), [Python API captures and evidence](guides/api_evidence.md) |
| Potential fields | [Magnetic components](reference/methods/magnetic_component_api.md), [compact sources](reference/methods/compact_magnetics.md), [apparent properties](reference/methods/apparent_properties.md), [terrain](reference/methods/adaptive_terrain.md), [isostasy](reference/methods/isostasy.md) |
| Calibrated radiometry, profile gravity and geostatistics | [2D extensions, contracts and validation](validation/reports/2d_extensions.md) |
| 3D inversion expansion | [Matrix-free storage, joint artifacts and linear uncertainty](validation/reports/inversion3d_extensions.md) |
| MVI evidence map (start here) | [Reading order and the operator, optimization, identifiability and geological questions](validation/mvi_evidence_map.md) |
| MVI independent references | [Public sources, native comparison and recovery controls](validation/reports/mvi_reference_validation.md) |
| Spherical MVI | [Staged API, angle conventions, storage and validation](reference/methods/spherical_mvi.md) |
| MVI causal audit | [Fixed-objective verification, null-space evidence and unresolved nonlinear fits](validation/reports/mvi_causal_diagnosis.md) |
| MVI numerical stability | [Stopping, zero-amplitude charts and failed angular searches](validation/reports/mvi_stability.md) |
| MVI IRLS strategies | [Adaptive default, frozen diagnostics, mixed-unit CG and chart safeguards](validation/reports/lagged_irls.md) |
| MVI outer budgets and prior sensitivity | [Adaptive continuation, frozen weights and beta controls](validation/reports/mvi_outer_sensitivity.md) |
| MVI acceptance and downloaded data | [Three geometries, public prediction references and field-format correction](validation/reports/mvi_acceptance.md) |
| Geological recovery validation | [Explicit spatial priors, body metrics and frozen multi-geometry campaign](validation/reports/voxel_recovery_validation.md) |
| Regularization recipe compatibility | [Physical gradients and normalized cell differences](reference/methods/regularization_conventions.md) |
| Structural interpretation | [Attributes](reference/methods/structural_attributes.md), [source depth](reference/methods/source_depth.md) |
| Inversion | [Standalone controls](guides/standalone_inversion.md), [validation](validation/reports/inversion_validation.md), [public benchmark](validation/reports/public_inversion_benchmark.md), [resolution](validation/reports/inversion_convergence_resolution.md), [other methods](validation/reports/inversion_methods_validation.md) |
| Dispersive and stacked IP | [Cole-Cole and MVI controls](reference/methods/dispersive_ip_mvi.md), [current histories](reference/methods/ip_current_history.md), [explicit stacking](reference/methods/ip_stacking.md) |
| QA and research backlog | [Public processing campaign](validation/reports/public_processing_benchmark.md), [numerical/capacity checks](validation/reports/numerical_capacity_validation.md), [processing overlap audit](validation/reports/processing_overlap_audit.md), [research scope](research/geophysics_expansion.md), [candidate catalogue](research/geophysics_backlog.json) |

The handbook source and citation manifest are documented in
[the knowledge-base index](handbook/README.md). Original report evidence
remains in its recorded location; these documents do not embed private surveys.

Inversion viewer: [English](manuals/en/29_inversion_viewer.md) · [Español](manuals/es/29_visor_inversiones.md) · [Português](manuals/pt/29_visualizador_inversoes.md).

Source depth and campaign layouts: [English](manuals/en/30_map_interpretation.md) · [Español](manuals/es/30_interpretacion_mapas.md) · [Português](manuals/pt/30_interpretacao_mapas.md).
The version 1.1.0 inversion replay (distributed separately from this release) provides frozen scalar/vector recipes, derived results and explicit recovery failures, independently of the original replay archive.

## Release notes

[TerraWorkbench 1.3.3](releases/1.3.3.en.md) · [TerraWorkbench 1.3.2](releases/1.3.2.en.md) · [TerraWorkbench 1.3.1](releases/1.3.1.en.md) · [TerraWorkbench 1.3.0](releases/1.3.0.en.md) · [TerraWorkbench 1.2.0](releases/1.2.0.md).

Potential structure / Estructura de potenciales / Estrutura de potenciais: [English](guides/en/potential_structure.md) · [Español](guides/es/potential_structure.md) · [Português](guides/pt/potential_structure.md).
