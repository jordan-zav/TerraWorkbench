# TerraWorkbench: manual completo por capítulos

[English](../en/README.md) · [Español](../es/README.md) · [Português](../pt/README.md)

## Descarga los datos y empieza

1. [Descarga el CSV de prueba CC0](../../../sample_data/synthetic/synthetic_survey_points.csv) con **Download raw file** en GitHub o abre la copia incluida.
2. En QGIS, entra en **Ráster → TerraWorkbench → Bases de levantamientos**, crea un espacio de trabajo y abre el CSV con **Importar texto / Parquet**. Consulta el [ejercicio de importación](../../guides/es/quick_start.md) para ver los controles. Usa el CRS y los metadatos del CSV en el [README de datos de ejemplo](../../../sample_data/README.md). Asigna easting y northing a X/Y, line_id a Línea y EPSG:32718 como CRS del levantamiento. Ejecuta la importación para dibujar las líneas.
3. Para un levantamiento real, elige [Kemess](../../guides/es/search_iii_kemess.md), [Carson Sink](../../guides/es/carson_sink_gravity.md) o [Hydraulic/Tellus A9](../../guides/es/hydraulic_radiometry.md). Cada guía empieza por la descarga y la primera acción.

Actualizado el 16 de diciembre de 2026 · capítulos 07 y 10. Revisión general, 16 de noviembre de 2026.

Este manual desarrolla desde cero los conceptos, procedimientos, contratos y límites de los módulos disponibles. Complementa el manual práctico EN/ES/PT de la interfaz y las campañas científicas existentes. La documentación no equivale a nuevas pruebas de campo ni declara resuelta toda la geofísica.

## Cómo usarlo

Seguir los capítulos en orden para aprender el entorno, o consultar una disciplina y volver a las convenciones compartidas. Los capítulos 15 a 17 distinguen modelo, ajuste, convergencia y recuperación. Las APIs experimentales y las integraciones especializadas pendientes se señalan en contexto.

Las firmas exhaustivas se generan desde el código. Los docstrings originales conservan su idioma técnico; las notas editoriales, títulos y navegación tienen versión ES/EN/PT. Los IDs, nombres de canales, claves y ecuaciones no cambian al traducir.

## Capítulos

| # | Tema |
| ---: | --- |
| 01 | [Qué es TerraWorkbench y cómo empezar](01_inicio.md) |
| 02 | [Instalación, dependencias y entorno](02_instalacion.md) · [Avisos de actualización](02_instalacion.md#avisos-de-actualización) |
| 03 | [Coordenadas, unidades, alturas y convenciones](03_coordenadas.md) |
| 04 | [Importación de texto, GRD y datos geoespaciales](04_importacion.md) |
| 05 | [Workspaces, canales, versiones y linaje](05_bases_canales.md) |
| 06 | [QC, trayectoria, tiempos y correcciones de adquisición](06_perfiles_qc.md) |
| 07 | [Cruces, nivelación e interpolación](07_nivelacion_gridding.md) |
| 08 | [Filtros espaciales, máscaras y mosaicos](08_filtros_espaciales.md) |
| 09 | [FFT, continuación, derivadas y análisis espectral](09_fft_espectros.md) |
| 10 | [Magnetometría, campo principal y fuentes compactas](10_magnetometria.md) |
| 11 | [Gravimetría terrestre, redes y modelos 2D](11_gravimetria.md) |
| 12 | [Terreno, isostasia, flexura y tensores](12_terreno_isostasia.md) |
| 13 | [Radiometría gamma, espectros y radón](13_radiometria.md) |
| 14 | [Atributos estructurales y profundidad de fuentes](14_estructura_profundidad.md) |
| 15 | [Modelado e inversión de gravedad y susceptibilidad](15_inversion_potencial.md) |
| 16 | [MVI, inversión conjunta y supuestos estructurales](16_mvi_conjunta.md) |
| 17 | [Convergencia, resolución, incertidumbre y validación](17_resolucion_incertidumbre.md) |
| 18 | [Resistividad DC, geometría ABMN y PDE](18_electrica_dc.md) |
| 19 | [IP, SIP, Cole–Cole e historial de corriente](19_ip_sip.md) |
| 20 | [FDEM, TEM, transitorios y magnetotelúrica](20_em_mt.md) |
| 21 | [Potencial espontáneo y redes de referencia](21_potencial_espontaneo.md) |
| 22 | [GPR, sísmica, procesamiento de trazas y sondeos](22_ondas_sondeos.md) |
| 23 | [Integración multifuente y métodos experimentales](23_integracion_experimentos.md) |
| 24 | [Interfaz QGIS, formularios, idiomas y capturas](24_gui_qgis.md) |
| 25 | [API Python, trabajos y workflows reproducibles](25_api_workflows.md) |
| 26 | [Recursos, pruebas, empaquetado y mantenimiento](26_recursos_desarrollo.md) |
| 27 | [Tutoriales reproducibles desde cero](27_tutoriales.md) |
| 28 | [Evidencia científica, capítulos de resultados y publicación](28_evidencia_publicacion.md) |
| 29 | [Cómo ver modelos de inversión](29_visor_inversiones.md) · [Interpretar la escena](../../guides/es/integrated_3d_scene.md#interpretar-la-escena) · [Compartir la escena](../../guides/es/integrated_3d_scene.md#compartir-la-escena) · [Grillas geofísicas y DEM Copernicus](../../guides/es/integrated_3d_scene.md#grillas-geofísicas-y-dem-del-área) · [DEM del levantamiento y control Copernicus](../../guides/es/integrated_3d_scene.md#dem-del-levantamiento-y-control-copernicus) |
| 30 | [Profundidad de fuentes y composiciones de campaña](30_interpretacion_mapas.md) |
| 31 | [Lineamientos con el motor MIRAGE instalado](31_lineamientos.md) |

## Referencias y material de apoyo

- [Referencia de API](../../reference/api/es.md)
- [Inventario estructurado](../../reference/api/core_inventory.json)
- [Notas editoriales de API](../../reference/api/notes/es.json)
- [Catálogo QGIS](../../reference/catalogues/es/qgis.md)
- [Fuentes y política de citas](fuentes.md)
- [Ejemplos ejecutados](../_meta/examples.json)
- [Capturas reales de Canadá](../_meta/captures.json)
- [Índice general](../../README.es.md)
- [Manual práctico](../../handbook/es/handbook.md)

## Recursos del proyecto

- [Presentación del proyecto](../../../README.es.md)
- [Historial de cambios](../../../CHANGELOG.es.md)
- [Datos de ejemplo incluidos](../../../sample_data/README.md)

## Imágenes y reproducibilidad

El inventario visual incluye diagramas conceptuales, figuras numéricas controladas, workspace y lector, importación de adquisición, compensación multisensor, banderas y resúmenes QC, DWT, visor/revisión, profundidad de fuentes, cuatro composiciones y MIRAGE. El registro distingue las imágenes de interfaz del 16 de noviembre de las históricas. Los hashes demuestran identidad; la paridad estructural y los renders offscreen no certifican usabilidad, aceptación de ventanas estrechas/DPI ni validez geológica.

Para leer basta el árbol documental; los enlaces a código requieren el checkout completo. No se generan PDF. Los informes históricos se conservan en el idioma original y con sus métricas y fechas intactas.

## Qué significa completo

Todos los módulos Python de terraworkbench_core tienen capítulo en la cobertura compartida. Las tres ediciones tienen los mismos 31 IDs, secciones, tablas y enlaces técnicos, comprobados por un manifiesto de paridad. Esto verifica cobertura documental y correspondencia estructural, no validación científica universal ni estabilidad de toda función.

La evidencia de cada área se evalúa con contratos, referencias, pruebas y resultados. Fechas y conteos históricos no certifican una revisión posterior.

[31. Lineamientos con el motor MIRAGE instalado](31_lineamientos.md)


[API](25_api_workflows.md#package-api) · [CLI](25_api_workflows.md#package-cli) · [BAS](27_tutoriales.md#bas-workflow) · [UAV](27_tutoriales.md#uav-workflow)

[Referencia de herramientas por etapa](../../guides/es/tool_reference.md)
