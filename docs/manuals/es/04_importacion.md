# 4. Importación de texto, GRD y datos geoespaciales

[English](../en/04_importing.md) · [Español](../es/04_importacion.md) · [Português](../pt/04_importacao.md)

## Inspeccionar antes de cargar

La detección automática propone codificación, separador, fila de encabezados, inicio de datos y tipos. Se basa en una muestra del archivo; una propuesta razonable no garantiza que todas las filas posteriores tengan la misma estructura. Revisar las líneas físicas numeradas, los nombres duplicados, signos, ausencias y separador decimal.

La importación de surveys usa survey_text_import. El módulo histórico text_import contiene otra API de tablas basada en pandas; no intercambiar sus opciones ni asumir que sus resultados son SurveyStore. La referencia de API conserva ambas firmas.

Al inspeccionar el archivo y al pulsar **Sugerir canales**, el asistente propone unidades para encabezados numéricos reconocidos, como mGal para g_obs, cps para R_POT, % para F_POT y ppm para F_URA. Revisa el conteo de sugerencias y edita las celdas antes de importar. Al repetir la sugerencia se conservan las celdas de unidad con contenido.

Los nombres también pueden declarar coordenadas y fecha. Con encabezados como x_nad83_9n, y_nad83_9n y date_iso, el asistente asigna los roles X, Y y Fecha, y propone el CRS EPSG:26909. Para proponerlo exige el mismo datum y la misma zona UTM en ambos nombres, más el hemisferio cuando el datum lo necesita. La fecha se reconoce si los valores de muestra tienen la forma AAAA-MM-DD, AAAA/MM/DD o AAAAMMDD.

Si el archivo trae latitud y longitud, el asistente las compara con la posición proyectada. Con más de 100 m de diferencia deja el CRS vacío y muestra la distancia. Así se detecta, por ejemplo, un par en WGS84 rotulado como PSAD56. El CRS se confirma con el informe del levantamiento.

![Roles y CRS propuestos a partir de los nombres de los canales](../assets/es/survey-import-roles.png)

![Unidades sugeridas para encabezados numéricos](../assets/es/survey-import-units.png)

## Procedimiento con texto

1. Conservar el original y registrar tamaño, fecha y hash.
2. Obtener la inspección; revisar coma, punto y coma, tabulador o espacios.
3. Identificar filas de comentarios y encabezados, incluidas secciones por línea cuando existan.
4. Declarar tipos, unidades, columnas XY, Z, tiempo, línea y sensor.
5. Previsualizar filas convertidas y comprobar nulos y nombres.
6. Importar a una base nueva y comparar cantidad de filas, rangos y muestras.

Un identificador como 001 puede ser texto significativo. Convertirlo a entero elimina los ceros iniciales. Un FID de exportación no necesariamente es un tiempo ni una distancia, y el nombre Z puede representar altura de plataforma, terreno u otra cantidad.

### Roles de adquisición

**Descarga y empieza.** En la [ficha de British Antarctic Survey](https://data.bas.ac.uk/full-record.php?id=GB%2FNERC%2FBAS%2FPDC%2F01320), entra en **Access Data → Get Data**, descarga **Thwaites_mag_final_2019.csv** y ábrelo desde **Bases de levantamientos → Importar texto / Parquet**. Asigna X/Y y el reloj GPS según los metadatos de origen.

La opción **Crear mapa del levantamiento al importar** está activada por defecto. El progreso indica las filas escritas en el levantamiento. Por encima de 500.000 filas o 10 millones de celdas de atributos, TerraWorkbench crea un mapa simplificado con los canales de coordenadas. **Construir mapa** permite generar las capas detalladas desde el workspace. Si el archivo carece de líneas de navegación, normaliza el reloj y usa **Segmentar trayectorias** en **Analizar canal**.

Al convertir un GDB de Geosoft en un archivo abierto, el cuadro de progreso muestra el porcentaje completado y el tiempo restante estimado de cada etapa que puede medir. El archivo conserva todas las observaciones nativas para la hoja, los perfiles y el grillado.

En Canales asigna vuelo, línea, tipo de línea (levantamiento o control), sensor y fecha a canales distintos. Identifica por separado las alturas sobre el terreno (AGL), elipsoidal y ortométrica, y escribe sus unidades. Para el reloj de origen, elige GPS, UTC o POSIX y escribe su unidad en la tabla de canales. La declaración se guarda con la configuración de importación. El reloj y las alturas conservan sus valores de origen.

Escribe NaN u otro marcador de ausencia en Valores nulos. Separa varios marcadores con punto y coma y actualiza la vista interpretada. La vista previa cuenta sus nulos e indica las celdas nulas con NULL. Pasa el puntero sobre un encabezado para ver el recuento de su columna.

En el workspace se propone la fecha declarada como filtro de vista. Escribe la fecha tal como aparece en la fuente. Selecciona un canal numérico y pulsa **Crear grilla del canal seleccionado…** para abrir el formulario existente con la capa de muestras filtrada, el canal seleccionado y el campo de línea configurado. Elige el método, el tamaño de celda y el destino del ráster antes de ejecutar.

![Vista interpretada de observaciones Thwaites con reloj GPS y nulos declarados.](../assets/es/acquisition_preview.png)

Contiene información de BAS / UK Polar Data Centre de Jordan y Robinson (2021), versión 1.0. [DOI](https://doi.org/10.5285/eb6bf8df-ea87-4c3c-8f27-33fa8d5ac663) · [OGL v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/).

Usa **Analizar canal** para abrir QC de vuelo o inversión magnética escalar o vectorial con la misma selección filtrada del workspace. En QC se propone un reloj numérico con unidad s. En inversión se propone la elevación del receptor si se declaró una sola altura elipsoidal u ortométrica en metros. Revisa los otros campos, parámetros técnicos y destinos en cada formulario.
Conserva los destinos propuestos para guardar cada ejecución en una carpeta separada de resultados. Si la ejecución termina correctamente, el historial de la base conserva el algoritmo, la capa de entrada, los filtros, los parámetros y las rutas de salida relativas al workspace. Processing abre en QGIS las capas configuradas.

### Navegación y correcciones desde el workspace

En **Analizar canal**, normaliza el reloj GPS, UTC o POSIX importado a segundos continuos desde el 06/01/1980. Para relojes numéricos usa segundos o milisegundos. Los relojes de calendario aceptan una marca completa o una hora con canal de fecha. Se conservan los segundos intercalares UTC. La vigencia adoptada para la tabla IERS termina antes del 01/01/2027. [Tabla IERS](https://hpiers.obspm.fr/iers/bul/bulc/ntp/leap-seconds.list) Con una fecha de vuelo GPS separada, una hora corrida como 24:00:00.7 avanza al día siguiente.

Segmenta las trayectorias proyectadas en orden de adquisición con el reloj, los canales de vuelo y línea, el límite de hueco temporal y el ángulo entre tramos consecutivos. El canal nuevo se publica y se muestra en el mapa. Revisa giros, huecos y orden de adquisición antes de corregir.

Selecciona una altura declarada en metros y su referencia de destino. AGL requiere un canal de terreno en el datum absoluto correspondiente. Para convertir entre elipsoidal y ortométrica, indica el EPSG vertical e instala la rejilla de geoide PROJ requerida. La publicación se detiene si falta la rejilla.

Elige el campo de fecha de IGRF para una sola ejecución con varios días. Usa fechas AAAA-MM-DD o AAAA/MM/DD. Los controles de fecha constante siguen disponibles. El workspace también abre los formularios de QC, lag, estación base, correcciones magnéticas y nivelación por cruces. Indica el DEM, estación o información de líneas de control que requiera cada operación. Con los destinos propuestos, IGRF, correcciones magnéticas y nivelación publican canales corregidos por fila de origen. Desde Historial abre una inversión publicada, guarda el proyecto QGIS y usa **Visor de inversiones** para volver a abrir el resultado.


## GRD y otros raster

La extensión GRD puede corresponder a varias codificaciones. El adaptador debe reconocer el formato; no tratar cualquier archivo GRD como un raster binario Geosoft. Verificar dimensiones, georreferenciación, CRS recuperado, título, unidades y NoData antes de procesar.

El flujo del plugin puede producir GeoTIFF de trabajo a partir de GRD u otros formatos compatibles. El archivo original permanece intacto. Una salida temporal debe exportarse a una carpeta elegida si se necesita conservarla. Registrar conversión, escala/offset y remuestreo, si lo hubo.

Al arrastrar un GRD binario de Geosoft a la ventana de QGIS, se agrega como GeoTIFF de trabajo temporal mediante la misma conversión. Los GRD de Surfer y ASCII de Esri conservan el lector nativo de QGIS. Para conservar la capa temporal, guardarla con **Guardar como…** o en la carpeta de trabajo.

Una tabla XYZ irregular necesita un paso de gridding. Un lector de grilla regular no debe rellenar posiciones faltantes ni inventar una resolución. Si faltan filas o columnas, diagnosticarlo explícitamente.

## Arrastrar archivos a QGIS y abrirlos en Desktop

| Elemento | Cómo abrirlo |
| --- | --- |
| .grd binario Geosoft | Arrastra uno o varios archivos a QGIS con TerraWorkbench habilitado para importar rasters temporales en secuencia. QGIS abre los formatos Surfer y Esri ASCII con su propio lector. Guarda la capa temporal en un destino permanente si la necesitas después. |
| .gdb Geosoft | Arrastra el archivo individual a QGIS para iniciar la importación Geosoft (en cola ordenada si sueltas varios). Una carpeta FileGDB sigue el flujo de QGIS/Esri. Si ya existe una copia .twarchive verificada junto al GDB o en el espacio de trabajo, QGIS pregunta si deseas abrirla al instante sin GX o reconvertir el original. |
| .twarchive / archive.json | Arrastra la carpeta .twarchive o su archive.json a QGIS (o usa **Abrir copia abierta de levantamiento…**) para cargar directamente la copia verificada sin GX. |
| Grilla .gxf | Arrastra una grilla GXF válida a QGIS con TerraWorkbench habilitado (o elige el archivo en el diálogo de importación de grillas) para convertirla a un GeoTIFF temporal. |
| .xyz de líneas Geosoft | Arrastra un archivo XYZ de líneas Geosoft a QGIS para abrir la importación al espacio de trabajo, o elige **Base de datos → Importar → Texto, CSV, XYZ o TSV…** y revisa **Secciones XYZ Geosoft** (Line/Tie, tipos y nulos). |
| viewer_manifest.json | Arrástralo a QGIS (junto al NPZ de inversión) para abrir el **Visor de inversiones** con la geometría y metadatos guardados. |
| TerraWorkbench Desktop | Arrastra .grd Geosoft, .gdb de archivo único (con detección automática de .twarchive) o .twarchive / archive.json directamente sobre la ventana principal, o usa **Archivo → Abrir ráster…**, la importación del workspace y **Cargar modelo NPZ…**. |

## Bases externas

Esri FileGDB contiene capas o tablas accesibles mediante el stack geoespacial compatible. La GeoDatabase Geosoft de archivo único utiliza el puente opcional de inventario y exportación. Exportar canales a un formato abierto no significa que el Core procese con el software propietario.

## Aceptación de una importación

La carga se considera revisada cuando coinciden conteos esperados, columnas críticas, unidades, coordenadas y valores muestreados. Separar errores de sintaxis de valores físicamente improbables: ambos requieren tratamiento, pero no la misma corrección.

Lecturas: [workspaces](../../guides/technical/survey_workspaces.md), [importadores y arquitectura](../../guides/technical/scientific_core.md), [modelo GDAL](https://gdal.org/en/stable/user/raster_data_model.html).

## Implementación relacionada

[survey_text_import](../../../terraworkbench_core/survey_text_import.py), [text_import](../../../terraworkbench_core/text_import.py)

La importación de texto reconoce el tiempo numérico y sugiere unidades para canales magnéticos y de altura habituales. Se revisan el reloj, el tipo y las unidades antes de aceptar. La importación GDB por lotes indica el progreso y admite cancelación. El lector GX opcional tiene un tiempo de espera acotado y avisa si hay que iniciar sesión en Seequent Connect.

---

[Índice](README.md) · [Anterior](03_coordenadas.md) · [Siguiente](05_bases_canales.md)

## Copia abierta de una GDB Geosoft

La opción Convertir a archivo abierto (recomendado) crea una carpeta SurveyStore con catálogo SQLite, Parquet de tipos nativos, archive.json y verification.json. Conserva enteros, float32/64, texto, espectros de tamaño fijo, dummies como nulos y los fiduciales propios de cada línea/canal. No remuestrea en silencio. Una segunda lectura GX compara cada canal y solo acepta una copia con cero diferencias y sin canales ilegibles.

En Windows, la conversión de GDB requiere Seequent Connect y una cuenta Seequent ID gratuita. El administrador de dependencias solicita autorización antes de descargar GX 2024.2 completo (unos 345 MiB). Si falta .NET 6, instale [Microsoft .NET 6 Desktop Runtime x64](https://dotnet.microsoft.com/en-us/download/dotnet/6.0), que incluye los frameworks de escritorio y núcleo. Si una cuenta de organización muestra el checkout, seleccione While app is running. La reserva termina al cerrar GX. Para trabajar sin una cuenta Seequent, importe XYZ o CSV.

Durante el arranque y la apertura, GX dispone de hasta 60 segundos por etapa cronometrada. Si falla el acceso o GX no responde, el diálogo indica cómo comprobar la sesión y la licencia de Seequent Connect.

Abrir copia abierta de levantamiento acepta archive.json, catalog.sqlite o Parquet y carga las observaciones. Se aplican los mismos límites del mapa automático. La API también acepta la carpeta. Las copias abiertas funcionan sin Geosoft ni Seequent ID. El CSV heredado sigue disponible y omite parte de los metadatos.

[Esquema, verificación, CLI y términos](../../guides/technical/gdb_open_archive.md).

## Gestión de bases y canales

La cabecera muestra el CRS actual y los canales X/Y; Asignar coordenadas / CRS permite revisarlos sin cambiar los valores. Reproyectar coordenadas abre directamente la creación de dos canales nuevos versionados, conservando los originales. La ventana puede maximizarse y recuerda su tamaño al cerrarse. Seleccionar la cabecera o una columna de la tabla permite usar Crear grilla y las demás acciones del canal; una única base del proyecto se usa automáticamente.

Usa **Archivar base** o **Archivar canal** para ocultar una entrada y conservar sus versiones. Usa **Restaurar** para recuperarla. **Eliminar definitivamente** lista las entradas archivadas y pide una segunda confirmación. Elimina los archivos de uso exclusivo de la entrada. Las columnas de un Parquet compartido permanecen en disco y los canales derivados conservan la procedencia registrada. Asigna un reemplazo antes de archivar un canal con rol. Si el nombre de importación ya está en uso, se propone un sufijo editable, incluso cuando el nombre está archivado. Los menús también permiten renombrar, duplicar y editar unidades de canales. Calcular crea un canal derivado mediante una expresión y conserva las versiones anteriores. Estadísticas muestra recuentos, mínimo, máximo, media y desviación estándar poblacional de todas las muestras válidas de la línea y los filtros activos. El menú contextual del selector de líneas permite elegir una línea o todas las filas y asignar vuelo, control u otra; cada cambio de tipo conserva su valor previo en el historial. La selección de línea de la hoja no reemplaza los filtros explícitos de exportación o procesamiento.
