# Carson Sink CG-5

[English](../en/usgs_carson_sink.md) · [Español](usgs_carson_sink.md) · [Português](../pt/usgs_carson_sink.md)

| Resumen |
| --- |
| Campaña gravimétrica terrestre en el oeste de Nevada, con ocupaciones diarias CG-5, bases fijas y reducciones publicadas por estación. |
| Usa el archivo GDR para las lecturas y el contraste, y el MDE 3DEP del USGS para el terreno. |

<a id="source-citation-and-use"></a>

## Fuente, cita y condiciones de uso

Usa la cita de GDR tal como se publicó. E., James (2013). *Gravity Survey of the Carson Sink - Data and Maps*. University of Nevada, Geothermal Data Repository, DOI 10.15121/1136729. Zonge International realizó la campaña para la Universidad de Nevada en Reno. El archivo contiene registros de CG-5 y de LaCoste & Romberg. Este tutorial usa los registros CG-5 con atribución CC BY 4.0 y documenta todos los pasos de preparación. [Registro y cita de GDR](https://gdr.openei.org/submissions/361) · [Catálogo y licencia del DOE](https://catalog.data.gov/dataset/gravity-survey-of-the-carson-sink-data-and-maps)

Cita el terreno por separado. U.S. Geological Survey, *3D Elevation Program (3DEP), seamless DEM*, National Map Elevation ImageServer, recortes de Carson Sink en EPSG:26911 a 400 m y 1200 m. Los productos de elevación USGS 3DEP son datos del Gobierno de Estados Unidos de dominio público. Los hashes de abajo identifican las respuestas de referencia del servicio. El servicio puede actualizar el mosaico de elevación de origen. [USGS 3DEP](https://www.usgs.gov/3d-elevation-program/about-3dep-products-services) · [Servicios de elevación de The National Map](https://apps.nationalmap.gov/services/)

<a id="download-and-prepare-carson-sink"></a>

## Descarga y preparación de Carson Sink

| Entrada | Uso | SHA-256 de referencia |
| --- | --- | --- |
| [CarsonSink_Gravity_Study_2013.zip](https://gdr.openei.org/files/361/CarsonSink_Gravity_Study_2013.zip) | Archivo original de 750 MB, con 19 bases Geosoft diarias de CG-5 en **New_2013_Survey/Data/Daily_gravity_readings**. | **1dc1c901434dcd1c4beebd41f45167a9c6093ae20daef631e41058f76e00bc55** |
| **13023_UNR_CarsonSink_Gravity_2013.csv** dentro de **New_2013_Survey/Data/Gravity_principal_facts** | Valores publicados para comparación. El preparador lee este archivo directamente desde el ZIP. | **0691f94c9920b7b388c9126ea994b92f3024abc15ed0844a01b5c26891a68fb4** |
| **13023_UNR_Carson_Sink_Gravity_Survey_and_Integration_Report_ 14Feb14.pdf** dentro de **Report** | Informe del levantamiento y apéndice E con la ficha histórica de la Base 9. | **3c7f355afc48d88ccf220b3333bacff809fdc8070840649b78864522dd90e5f4** |
| [carson-3dep-400.tif](https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer/exportImage?bbox=300000,4320000,396000,4428000&bboxSR=26911&imageSR=26911&size=240,270&format=tiff&pixelType=F32&interpolation=RSP_BilinearInterpolation&f=image) | Descarga el recorte de 240 × 270 con este nombre de archivo para **TC_Omega**. | **a9b4fee00e8abecfbf37bf6220462bdf29a3bce84ba397cb2cd0cb68a35bb0b7** |
| [carson-3dep-1200.tif](https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer/exportImage?bbox=300000,4320000,396000,4428000&bboxSR=26911&imageSR=26911&size=80,90&format=tiff&pixelType=F32&interpolation=RSP_BilinearInterpolation&f=image) | Descarga el recorte de 80 × 90 con este nombre de archivo para el modelo regional espacial de Airy. | **b172c30e2ae02097b26a66342f1522f4f7f078f42307725e0554f698e0552af1** |

Las descargas sirven para las tres guías. Conserva los originales y los productos de trabajo fuera de Git. Ambos recortes del MDE abarcan de 300 000 a 396 000 m al Este y de 4 320 000 a 4 428 000 m al Norte. Para obtener las ocupaciones, usa los 19 GDB diarios **CG5_** y la tabla de datos gravimétricos principales del ZIP.

<a id="build-the-tutorial-csvs--crear-los-csv--gerar-os-csv"></a>

### Crear los CSV del tutorial

Ejecuta el [preparador](../../../scripts/prepare_carson_sink.py) desde la carpeta de TerraWorkbench con Python 3.11 o posterior. La extracción automática en modo de solo lectura usa Geosoft GX Python y su entorno de ejecución redistribuible. La exportación de referencia usó GX Python 2026.1. Instala el paquete Python y el entorno de ejecución compatibles mediante [Seequent GX Developer](https://github.com/GeosoftInc/gxpy). El paso ráster opcional utiliza Rasterio y NumPy.

    python scripts/prepare_carson_sink.py CarsonSink_Gravity_Study_2013.zip --gx-root "GX runtime" --dem carson-3dep-400.tif --output CarsonSink_prepared

Si ya exportaste los GDB diarios, pasa **--gx-csv "daily CSV exports"** en lugar de **--gx-root**. Conserva el nombre base de cada GDB para nombrar el CSV y exporta exactamente los encabezados siguientes. Confirma los recuentos esperados y compara los hashes del JSON antes de abrir QGIS.

    Station,Type,Date,Time,X,Y,NAVD88,WGS84_E_HT_M_,Height,SD,Reading,ETC,TideCorr

La opción **--dem-bounds W S E N** recorta a píxeles completos en EPSG:26911. Usa el MDE completo de 400 m en el tutorial para conservar la cobertura del terreno. El script verifica que el norte quede arriba, que los píxeles sean cuadrados, que los datos sean finitos y que haya como máximo 250 000 celdas. Al indicar **--dem**, confirma en los metadatos de origen que las cotas están referidas a NAVD88.

| Salida | Contenido |
| --- | --- |
| **CarsonSink_CG5_occupations.csv** | 883 ocupaciones, 667 identificadores de estación y 19 circuitos. Se omiten 16 de los 899 registros originales porque las bases auxiliares carecen de posición o cota. Los registros se ordenan por nombre del archivo diario y, dentro de él, por el orden original de las filas. |
| **CarsonSink_CG5_published.csv** | 655 estaciones de campo emparejadas, con las medias por estación de las ocupaciones publicadas que se pudieron emparejar y las unidades originales de reducción. Usa los valores publicados como referencia de procesamiento. |
| **CarsonSink_3DEP_NAVD88.tif** | Banda 1 verificada o recorte en la grilla original, de salida opcional. Conserva las cotas de las celdas del MDE en metros. El remuestreo y la transformación vertical requieren operaciones independientes. |
| **CarsonSink_CG5.summary.json** | SHA-256 de entradas y salidas, recuentos, registro de omisiones y valores de bases fijas. Consérvalo con los CSV. |

[Open the tutorial](../../guides/en/carson_sink_gravity.md) · [Abrir el tutorial](../../guides/es/carson_sink_gravity.md) · [Abrir o tutorial](../../guides/pt/carson_sink_gravity.md)

<a id="reference-frames-and-channels"></a>

## Marcos de referencia y canales

| Canal | Significado |
| --- | --- |
| **x**, **y** | NAD83 / UTM zona 11N, EPSG:26911, metros. **grid_x** y **grid_y** quedan vacíos para controles y bases. |
| **ground_m** | Cota ortométrica H de la marca de estación, con referencia **NAVD88** (**MSLZ** por convención en TerraWorkbench). Úsala para la corrección clásica de aire libre y el plano del terreno en la estación. |
| **ellipsoid_m** | Altura geométrica GPS h del campo **WGS84_E_HT_M_**, vinculada a H mediante el modelo de geoide GEOID12A del levantamiento. El campo original se identifica como WGS84 y el SRC horizontal proyectado es NAD83. Una altura elipsoidal en NAD83 requiere una transformación documentada o una fuente que la proporcione explícitamente. |
| **station_id**, **circuit_id** | Identificadores de texto. El sufijo **_BASE9003** de un archivo diario se normaliza al nombre de circuito que figura en los datos principales. |
| **time_s**, **utc** | Hora original redondeada y convertida de UTC−07:00 a UTC con un desplazamiento de +7 h. Los segundos numéricos se cuentan desde 2013-05-01T00:00:00Z. |
| **meter_at_mark_mgal**, **weight_error_mgal** | Lectura calibrada más el producto de 0,3086 mGal/m por la altura del instrumento. El error estándar tiene un mínimo de 0,02 mGal. |
| **published_tide_down_mgal**, **instrument_tide_down_mgal** | Términos de corrección positivos hacia abajo, obtenidos al invertir el signo de los valores aditivos originales. El tutorial calcula el término de Longman a partir del tiempo y la posición. |
| **published_faa_mgal**, **published_sba_b_mgal**, **published_cba_mgal** | Valores publicados de anomalía de aire libre, Bouguer simple con Bullard B y Bouguer completa a 2,67 g/cm³. El emparejamiento usa circuito, estación y segundo UTC. |

GEOID12A vincula las alturas geométricas y ortométricas del levantamiento. Aplica una transformación de datum documentada antes de combinar cotas con distintos sistemas de referencia. La Base 9 usa las coordenadas de 1973, 39°29.71′ N y 118°45.25′ W, interpretadas como NAD27 y transformadas a EPSG:26911 solo para la marea. Sus alturas ortométrica y geométrica son de aproximadamente 1208 m y 1184 m, respectivamente. La base se excluye de la comparación y de la grilla. Se omiten 10, 4 y 2 registros de las estaciones auxiliares **9002**, **9004** y **9009**, respectivamente, por falta de geometría o cota suficiente en el archivo. [Informe original de campo y datos](https://gdr.openei.org/submissions/361)
