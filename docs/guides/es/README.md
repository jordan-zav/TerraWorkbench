# Flujos paso a paso

[English](../en/README.md) · [Español](../es/README.md) · [Português](../pt/README.md)

Los tutoriales muestran el uso de la interfaz. La interpretación de cada conjunto de datos requiere revisar el control de calidad, el soporte, los residuos y los supuestos. Los controles de TerraWorkbench aparecen en español. Algunas capturas de QGIS, del flujo GRD y del árbol de grupos muestran controles en inglés. [Procedencia de las capturas](../images/provenance.json).

- [Magnetometría aérea de baja latitud en el Altiplano boliviano](altiplano_low_latitude.md) · [Ficha de datos](../../datasets/es/noaa_bolivian_altiplano.md) · [Preparador](../../../scripts/prepare_altiplano.py)
- [Importar un levantamiento y ver líneas](quick_start.md) — 10 capturas
- [Bases, líneas y canales](database_channels.md) — 18 capturas
- [Exportar con Lámina rápida](../../manuals/es/24_gui_qgis.md#lámina-rápida)
- [Procesamiento magnético con una receta](magnetic_processing.md) · [Diagrama](../images/es-workflow-magnetic.svg) — 7 capturas
- [Crear una grilla de un canal](gridding.md) — 8 capturas
- [Profundidad de fuentes e inversión](depth_inversion.md) — Capturas y valores por defecto de una ejecución pequeña en QGIS
- [Transecto de inversión, A/B/B−A vertical y soporte](inversion_transect.md)
- [Escena 3D integrada](integrated_3d_scene.md)
- [DEM del levantamiento y control Copernicus](integrated_3d_scene.md#dem-del-levantamiento-y-control-copernicus)
  - [Grillas geofísicas y DEM del área](integrated_3d_scene.md#grillas-geofísicas-y-dem-del-área)
  - [Compartir la escena en HTML o glTF](integrated_3d_scene.md#compartir-la-escena)
  - [Interpretar la escena](integrated_3d_scene.md#interpretar-la-escena)
- [Avisos de actualización](../../manuals/es/02_instalacion.md#avisos-de-actualización)
- [Flujos sin QGIS con Python y la CLI](headless_python_cli.md)
- [Importar y conservar un GRD de Geosoft](geosoft_grd.md) — 5 capturas

- [Procesar la magnetometría de Search Phase III en Kemess](search_iii_kemess.md)

  [Página de descarga de Geoscience BC](https://www.geosciencebc.com/projects/2017-sea02/) · [Qué ZIP bajar y cómo preparar el CSV de Kemess](../../datasets/es/search_phase_iii.md#download-and-prepare-kemess)

- [Gravimetría aérea, terrestre y costera conectada en QGIS](gravity_workflow.md) · [Diagrama](../images/es-workflow-gravity.svg)
- [Gravimetría terrestre e inversión 3D de densidad con Carson Sink CG-5](carson_sink_gravity.md) · [Ficha de datos](../../datasets/es/usgs_carson_sink.md) · [Preparador](../../../scripts/prepare_carson_sink.py)
- [Inversión magnética escalar y vectorial en Lightning Creek](mvi_lightning_creek.md) · [Ficha de datos](../../datasets/es/lightning_creek.md) · [Preparador](../../../scripts/prepare_lightning_creek.py)
- [Radiometría aérea conectada y mapas ternarios en QGIS](radiometry_workflow.md) · [Diagrama](../images/es-workflow-radiometry.svg)
- [Radiometría aérea en Hydraulic y Tellus A9](hydraulic_radiometry.md) · [Hydraulic](../../datasets/es/nrcan_hydraulic.md#download-and-prepare-hydraulic-radiometry) · [Tellus A9](../../datasets/es/gsi_tellus_a9.md) · [Preparador](../../../scripts/prepare_hydraulic_radiometry.py)

![Nueve etapas de TerraWorkbench, con correcciones por método y retorno de la micronivelación al grillado](../images/es-workflow-overview.svg)

[Manual](../../manuals/es/README.md) · [Cuadernos del núcleo](../../../notebooks/README.es.md)

[Referencia de herramientas por etapa](tool_reference.md)

[Worms por continuación y robustez de profundidad](potential_structure.md).

- [Perfiles editables GRAV–MAG 2D](potential_forward.md)
- [Guías técnicas](../technical/README.md)

## Solución de problemas

[Buscar por síntoma](troubleshooting.md)
