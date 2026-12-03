# Documentación

[English](README.md) · [Español](README.es.md) · [Português](README.pt.md)

[Inicio rápido de Desktop: wheels locales, mapa CC0, selección enlazada y exportación PNG](../desktop/QUICKSTART.es.md).

Instalación de Desktop independiente (compilación local, sin QGIS): [English](../desktop/INSTALL.md) · [Español](../desktop/INSTALL.es.md) · [Português](../desktop/INSTALL.pt.md).

| Para empezar | English | Español | Português |
| --- | --- | --- | --- |
| 1. Importar un levantamiento | [Quick start](guides/en/quick_start.md) | [Inicio rápido](guides/es/quick_start.md) | [Início rápido](guides/pt/quick_start.md) |
| 2. Seguir un tutorial | [QGIS workflows](guides/en/README.md) | [Flujos en QGIS](guides/es/README.md) | [Fluxos no QGIS](guides/pt/README.md) |
| Gravimetría aérea, terrestre y costera | [Gravity](guides/en/gravity_workflow.md) | [Gravimetría](guides/es/gravity_workflow.md) | [Gravimetria](guides/pt/gravity_workflow.md) |
| Radiometría aérea | [Radiometry](guides/en/radiometry_workflow.md) | [Radiometría](guides/es/radiometry_workflow.md) | [Radiometria](guides/pt/radiometry_workflow.md) |
| Magnetometría aérea | [Search Phase III / Kemess](guides/en/search_iii_kemess.md) | [Search Phase III / Kemess](guides/es/search_iii_kemess.md) | [Search Phase III / Kemess](guides/pt/search_iii_kemess.md) |
| Gravimetría terrestre e inversión 3D | [Carson Sink CG-5 / USGS 3DEP](guides/en/carson_sink_gravity.md) | [Carson Sink CG-5 / USGS 3DEP](guides/es/carson_sink_gravity.md) | [Carson Sink CG-5 / USGS 3DEP](guides/pt/carson_sink_gravity.md) |
| Espectrometría gamma aérea y mapa ternario RGBA | [NRCan Hydraulic / GSI Tellus A9](guides/en/hydraulic_radiometry.md) | [NRCan Hydraulic / GSI Tellus A9](guides/es/hydraulic_radiometry.md) | [NRCan Hydraulic / GSI Tellus A9](guides/pt/hydraulic_radiometry.md) |
| Python y CLI sin QGIS | [Headless workflows](guides/en/headless_python_cli.md) | [Flujos sin QGIS](guides/es/headless_python_cli.md) | [Fluxos sem QGIS](guides/pt/headless_python_cli.md) |
| 3. Consultar una herramienta | [Tool reference](guides/en/tool_reference.md) | [Referencia de herramientas](guides/es/tool_reference.md) | [Referência de ferramentas](guides/pt/tool_reference.md) |
| 4. Leer el manual completo | [Manual](manuals/en/README.md) | [Manual](manuals/es/README.md) | [Manual](manuals/pt/README.md) |

[Cuadernos Python](../notebooks/README.es.md) · [Manual práctico](handbook/README.es.md) · [API del núcleo y referencia de métodos](reference/README.md)

El manual completo de 31 capítulos abarca importación, procesamiento, inversión, incertidumbre, la interfaz de QGIS y las API del núcleo. El manual práctico reúne fichas breves de métodos en español, inglés y portugués.

- [Guías](guides/es/README.md) de flujos de trabajo y uso de la interfaz.
- [Referencia](reference/README.md) de contratos de métodos, API generadas y catálogos de QGIS.
- [Validación](validation/README.md) con informes, resúmenes públicos legibles por máquina y registros de campañas autorizados.
- [Investigación](research/README.md) con propuestas y alcance experimental, separado de las capacidades validadas.
- [Datos públicos de referencia](datasets/README.es.md)
  - [Search Phase III / Kemess](datasets/search_phase_iii.es.md)
  - [Carson Sink CG-5 / USGS 3DEP](datasets/usgs_carson_sink.es.md)
  - [NRCan Hydraulic](datasets/nrcan_hydraulic.es.md)
  - [GSI Tellus A9](datasets/gsi_tellus_a9.es.md)
  - [NRCan Toodoggone](https://open.canada.ca/data/en/dataset/64d48f52-6552-53c0-a471-796c28da87f9)
  - [Gravimetría terrestre de África austral](datasets/southern_africa_gravity.es.md)
- [Información legal](legal/README.md) con avisos de terceros.

El [mapa de migración de rutas](path_migrations.json) registra las ubicaciones anteriores. Los informes conservan su idioma histórico y el alcance declarado. Los recuentos de pruebas corresponden a su fecha de ejecución.

| Área | Documentos |
| --- | --- |
| Estructura y contribuciones al repositorio | [Estructura del repositorio](guides/repository_structure.md) |
| Motor independiente y API | [Núcleo científico](guides/scientific_core.md), [alcance del núcleo](research/core_expansion_implementation.md), [flujos con tipos explícitos](guides/core_workflows.md), [adquisición independiente](guides/standalone_acquisition.md) |
| Datos e importación de levantamientos | [Espacios de trabajo](guides/survey_workspaces.md), [explorador de levantamientos](guides/survey_explorer.md), [procesamiento básico](guides/basic_processing_migration.md), [interpolación](reference/methods/interpolation_methods.md) |
| Interfaz de QGIS | [Banco de trabajo](guides/geophysical_workbench_gui.md), [localización](guides/localization.md), [capturas y evidencias de la API de Python](guides/api_evidence.md) |
| Campos potenciales | [Componentes magnéticas](reference/methods/magnetic_component_api.md), [fuentes compactas](reference/methods/compact_magnetics.md), [propiedades aparentes](reference/methods/apparent_properties.md), [terreno](reference/methods/adaptive_terrain.md), [isostasia](reference/methods/isostasy.md) |
| Radiometría calibrada, gravimetría de perfiles y geoestadística | [Extensiones 2D, contratos y validación](validation/reports/2d_extensions.md) |
| Ampliación de la inversión 3D | [Almacenamiento sin matriz explícita, artefactos conjuntos e incertidumbre lineal](validation/reports/inversion3d_extensions.md) |
| Mapa de evidencias de MVI | [Orden de lectura y cuestiones del operador, la optimización, la identificabilidad y la geología](validation/mvi_evidence_map.md) |
| Referencias independientes de MVI | [Fuentes públicas, comparación con implementaciones nativas y controles de recuperación](validation/reports/mvi_reference_validation.md) |
| MVI esférica | [API por etapas, convenciones angulares, almacenamiento y validación](reference/methods/spherical_mvi.md) |
| Auditoría causal de MVI | [Verificación con función objetivo fija, evidencia del espacio nulo y ajustes no lineales sin resolver](validation/reports/mvi_causal_diagnosis.md) |
| Estabilidad numérica de MVI | [Criterios de parada, parametrizaciones en amplitud nula y búsquedas angulares fallidas](validation/reports/mvi_stability.md) |
| Estrategias IRLS en MVI | [Modo adaptativo predeterminado, diagnósticos con pesos fijos, gradientes conjugados con unidades mixtas y salvaguardas de parametrización](validation/reports/lagged_irls.md) |
| Presupuesto de iteraciones externas y sensibilidad al modelo previo en MVI | [Continuación adaptativa, pesos fijos y controles de beta](validation/reports/mvi_outer_sensitivity.md) |
| Aceptación de MVI y datos descargados | [Tres geometrías, referencias públicas de predicción y corrección del formato de campo](validation/reports/mvi_acceptance.md) |
| Validación de la recuperación geológica | [Información previa espacial explícita, métricas de cuerpos y campaña congelada con varias geometrías](validation/reports/voxel_recovery_validation.md) |
| Compatibilidad de recetas de regularización | [Gradientes físicos y diferencias normalizadas entre celdas](reference/methods/regularization_conventions.md) |
| Interpretación estructural | [Atributos](reference/methods/structural_attributes.md), [profundidad de fuentes](reference/methods/source_depth.md) |
| Inversión | [Controles independientes de QGIS](guides/standalone_inversion.md), [validación](validation/reports/inversion_validation.md), [comparación pública de referencia](validation/reports/public_inversion_benchmark.md), [resolución](validation/reports/inversion_convergence_resolution.md), [otros métodos](validation/reports/inversion_methods_validation.md) |
| Polarización inducida dispersiva y apilada | [Cole-Cole y controles de MVI](reference/methods/dispersive_ip_mvi.md), [historiales de corriente](reference/methods/ip_current_history.md), [apilado explícito](reference/methods/ip_stacking.md) |
| Control de calidad y líneas de investigación | [Campaña pública de procesamiento](validation/reports/public_processing_benchmark.md), [comprobaciones numéricas y de capacidad](validation/reports/numerical_capacity_validation.md), [auditoría de solapamiento del procesamiento](validation/reports/processing_overlap_audit.md), [alcance de la investigación](research/geophysics_expansion.md), [catálogo de líneas candidatas](research/geophysics_backlog.json) |

La [base de conocimiento](handbook/README.es.md) documenta la fuente y el manifiesto de citas del manual práctico. La evidencia original de los informes permanece en la ubicación registrada. Los levantamientos privados quedan fuera de esta documentación.

Visor de inversiones · [English](manuals/en/29_inversion_viewer.md) · [Español](manuals/es/29_visor_inversiones.md) · [Português](manuals/pt/29_visualizador_inversoes.md).

Profundidad de fuentes y trazados de campaña · [English](manuals/en/30_map_interpretation.md) · [Español](manuals/es/30_interpretacion_mapas.md) · [Português](manuals/pt/30_interpretacao_mapas.md).

El paquete de reproducción de inversiones de la versión 1.1.0 se distribuye por separado. Aporta recetas escalares y vectoriales congeladas, resultados derivados y fallos de recuperación explícitos, con independencia del archivo de reproducción original.

<a id="release-notes"></a>

## Notas de la versión

[TerraWorkbench 1.3.0](releases/1.3.0.es.md) · [TerraWorkbench 1.2.0](releases/1.2.0.md).
