# Ejemplos autónomos del manual

[English](README.md) · [Español](README.es.md) · [Português](README.pt.md)

Usa Python 3.11 o posterior. Instala terraworkbench[all] en un entorno virtual para ejecutar todos los ejemplos con los motores portables. Cada script acepta --output seguido de un directorio nuevo y escribe summary.json. Puedes invocar los scripts por su ruta desde cualquier directorio.

    python examples/manual/api/guide_quick_start.py --output survey-example
    python examples/manual/api/ch25_api_workflows.py --output api-example
    python examples/manual/api/guide_gravity_workflow.py --output gravity-example
    python examples/manual/api/guide_radiometry_workflow.py --output radiometry-example

Los scripts resuelven sample_data en relación con el árbol de código. Si usas una copia separada de esa carpeta, configura TW_SAMPLE_DATA con su ruta absoluta. La guía Kemess acepta datos externos mediante TW_KEMESS_CSV. Su resumen registra una omisión si falta la variable o el archivo.

Las guías de gravedad y radiometría usan los CSV sintéticos y el MDE de gravedad versionados. Requieren una versión de Core con los flujos conectados de terreno y ternario. Desde el checkout instala con python -m pip install ".[all]". Cada resumen enumera las rutas de salida relativas a la ejecución y los SHA-256 de los GeoTIFF. La receta de gravedad identifica el MDE fijado que se copia a su lado. Resuelve esa ruta desde el directorio de ejecución al repetir la receta.

La exportación pública de código fuente omite los datos NRCan. El ejemplo GRD necesita el MDE de Hydraulic en sample_data/nrcan/Hydraulic. Consulta las [notas de datos de muestra](../../../sample_data/README.md).

Los ejemplos usan la interfaz estable de Core para las operaciones numéricas que ofrece y lectores específicos para formatos. El ejemplo Geosoft GRD usa Harmonica y Rasterio. Los ejemplos de profundidad de fuentes y visor de inversiones exportan matrices o tablas para inspección. El [manual](../../../docs/manuals/README.md) cubre la persistencia del proyecto QGIS, la simbología, la selección interactiva en el mapa, las composiciones y la escena 3D nativa.

| Flujo | Ejemplos | Extras |
| --- | --- | --- |
| Importación y canales de levantamiento | [guide_quick_start.py](guide_quick_start.py), [guide_database_channels.py](guide_database_channels.py) | storage |
| Ida y vuelta de coordenadas | [ch03_coordenadas.py](ch03_coordenadas.py) | coordinates |
| Geosoft GRD | [guide_geosoft_grd.py](guide_geosoft_grd.py) | harmonica, export |
| Interpolación a grilla y micronivelación | [guide_gridding.py](guide_gridding.py), [guide_magnetic_processing.py](guide_magnetic_processing.py) | storage, coordinates, export |
| Profundidad e inversión | [guide_depth_inversion.py](guide_depth_inversion.py), [ch29_visor_inversiones.py](ch29_visor_inversiones.py) | inversion, export |
| Lineamientos | [ch31_lineamientos.py](ch31_lineamientos.py) | lineaments, export |
| Bouguer completa, mínima curvatura, 1VD y Airy | [guide_gravity_workflow.py](guide_gravity_workflow.py) | storage, coordinates, survey-map, harmonica, export |
| Reducción gamma IAEA, STP y repetición de ternario con Hann | [guide_radiometry_workflow.py](guide_radiometry_workflow.py) | storage, tables, coordinates, export |
| Recorte de referencia de Kemess | [guide_search_iii_kemess.py](guide_search_iii_kemess.py) | all |

Los resultados demuestran reproducibilidad para las entradas y la versión de los ejemplos. La validación de campo se documenta en las guías de los conjuntos de datos.
