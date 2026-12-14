# Cuadernos de Core Python

[English](README.md) · [Español](README.es.md) · [Português](README.pt.md)

Usa Jupyter con TerraWorkbench Core sin QGIS. Los recorridos sintéticos funcionan sin descargas de datos. El cuaderno 07 usa datos de campo opcionales de Search Phase III. Los cuadernos 08 y 09 añaden comparaciones de campo opcionales a sus recorridos sintéticos. Ejecuta desde el checkout con el intérprete de pruebas o instala Core con los extras de almacenamiento, coordenadas, mapas de levantamiento, geomagnetismo e inversión. El extra survey-map aporta Shapely para la nivelación. Se requieren nbformat, nbclient e ipykernel. El lanzador usa el mismo intérprete para cada kernel.

1. [Importar y explorar una base de levantamiento](01_import_explore.ipynb)
2. [Control de calidad e IGRF](02_qc_igrf.ipynb)
3. [Nivelación y micronivelación](03_level_microlevel.ipynb)
4. [Interpolación a grilla y filtros de grilla](04_gridding_filters.ipynb)
5. [Métodos de profundidad e inversión breve](05_depth_inversion.ipynb)
6. [Recorrido completo con herramientas de base de datos y filtros espectrales](06_workflow_tour.ipynb)
7. [Levantamiento magnético Search Phase III / Kemess](07_search_iii_kemess.ipynb) — correcciones, comparación con los productos de referencia, grilla de 50 m, RTP, Tilt, TGA y una MVI pequeña.
8. [Red terrestre de estaciones, anomalía de Bouguer e inversión de densidad](08_gravity_network_bouguer_inversion.ipynb)
9. [Radiometría aérea, reducciones IAEA y mapa ternario reproducible](09_radiometry_iaea_ternary.ipynb)

Para el cuaderno 07, prepara el CSV según la [ficha del conjunto de datos](../docs/datasets/en/search_phase_iii.md). Configura TW_KEMESS_CSV con su ubicación o usa el nombre indicado en el cuaderno si lo abres directamente en Jupyter. Para ejecutar la suite con los datos de campo, usa la ruta absoluta. El lanzador asigna a cada kernel su propio directorio de trabajo. Si falta el CSV, el cuaderno explica cómo obtenerlo y omite los cálculos de campo. Los resultados versionados contienen solo diagnósticos agregados.

Para los cuadernos 08 y 09 usa Python 3.11 o posterior y una versión de Core con los flujos conectados de terreno, red y radiometría. La versión 1.2.0.post1 de PyPI es anterior a estas funciones. Usa el primer comando para una versión publicada que las incluya o el segundo desde el checkout. Con Core compatible en el entorno del kernel puedes abrir ambos cuadernos directamente en Jupyter. Ambos generan sus entradas sintéticas.

    pip install "terraworkbench[all]" nbformat nbclient ipykernel

    python -m pip install ".[all]" nbformat nbclient ipykernel

Configura juntos TW_CARSON_OCCUPATIONS_CSV y TW_CARSON_DEM_TIF para la comparación de [Carson Sink](../docs/datasets/en/usgs_carson_sink.md). Configura TW_HYDRAULIC_RAD_CSV para [Hydraulic](../docs/datasets/en/nrcan_hydraulic.md). Usa rutas absolutas para los tres archivos. Los cuadernos describen las entradas preparadas y su calibración.

Desde la raíz del repositorio, ejecuta el [lanzador de cuadernos](../scripts/run_notebooks.py).

    python scripts/run_notebooks.py --output /ruta/a/ejecutados

El lanzador usa un directorio temporal nuevo por cuaderno y registra tiempos de ejecución y hashes de origen. Al abrirlos directamente en Jupyter, los cuadernos 08 y 09 escriben en una subcarpeta nueva de work/. Las salidas versionadas son textos breves de la ejecución estándar. Las inversiones didácticas ilustran la API y el ajuste de datos.

[Guías ilustradas de QGIS](../docs/guides/es/README.md)
