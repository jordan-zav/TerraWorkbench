# Bases, líneas y canales

[English](../en/database_channels.md) · [Español](../es/database_channels.md) · [Português](../pt/database_channels.md)

Conservar las observaciones originales y publicar los canales derivados con nombres reconocibles.

Tras importar, pulsa **Ver propiedades**, o selecciona una base y elige **Base > Propiedades del levantamiento…**. El menú contextual de la base y el botón visible **Propiedades del levantamiento…** junto a la hoja de canales abren la misma ventana de solo lectura. Revisa General, Contenido, Extensión y Canales antes de procesar. El origen muestra solo el nombre del archivo. Las coordenadas conservan el CRS del levantamiento; longitudes y cobertura son métricas, con proyección local para CRS geográfico. Espaciado, boundary y rumbo axial siguen las estimaciones del mapa. Sin geometría, sin canal de tiempo o con unidades de tiempo desconocidas aparece No disponible. Los nulos incluyen NaN. Copiar transfiere JSON; Exportar JSON y Exportar CSV de canales guardan el resumen actual. El inventario abarca todo el levantamiento, sin filtros de vista, y se guarda en caché hasta cambiar canales o metadatos.

La ventana abre con los conteos, los nulos y la extensión X/Y. **Calcular métricas de vuelo** añade longitud, intervalo de muestras, espaciado y rumbo axial sin calcular el área. En **Área de cobertura**, **Estimar área** suma franjas de líneas muestreadas. Los huecos entre franjas quedan abiertos y los solapes pueden contarse dos veces. Si falta un ancho fiable, usa una envolvente convexa que rellena huecos y une bloques separados. **Calcular área detallada** ejecuta el método original del contorno en segundo plano tras advertir cuánto puede tardar. Al cancelar, la estimación queda visible.

![Survey properties](../images/survey-properties-es.png)

1. Seleccionar una base y abrir Base. Usar Renombrar base… o Duplicar base… según corresponda y comprobar la base activa antes de cada acción.

   ![1. Bases, líneas y canales](../images/es-menu-database.png)

2. Elegir Línea > Canal de línea… y seleccionar el identificador de línea. Usar Elegir línea… para comprobar el orden y la cobertura de cada línea.

   ![2. Bases, líneas y canales](../images/es-menu-line.png)

3. Seleccionar un canal numérico y abrir Canal. Comprobar las unidades antes de usar Estadísticas…, Histograma… o Filtrar canal….

   ![3. Bases, líneas y canales](../images/es-menu-channel.png)

4. Elegir Canal > Filtrar canal…. Configurar Proceso, Dominio del eje y Línea / perfil; comprobar el nombre del canal nuevo y la ventana antes de OK.

   ![4. Bases, líneas y canales](../images/es-filter.png)

5. Abrir Perfiles y seleccionar la salida en Canal y el original en Comparar B. Pulsar Dibujar perfil y comprobar huecos y amplitudes de la señal.

   ![5. Bases, líneas y canales](../images/es-profile.png)

6. Elige Canal > Calcular… para abrir la calculadora de canales. Indica un nombre nuevo, unidades y una expresión como where(c('MagR') > 50000, c('MagR') - 50000, null). Los nombres son exactos; usa Insertar canal para insertar una referencia. Las funciones básicas incluyen abs, sqrt, log, log10, exp, sin, cos, minimum y maximum; los ángulos trigonométricos van en radianes. Las comparaciones admiten <, <=, >, >=, == y !=. Usa isnull para comprobar nulos y where para elegir una rama; los operandos nulos de comparaciones dan falso y la aritmética inválida da nulo. Se procesa toda la base. La fórmula y sus versiones de entrada quedan disponibles en Canal > Cadena del canal para editarla como un canal nuevo.

   ![Herramienta de base de datos](../images/db-calculator-es.png)

7. Elige Línea > Estadísticas por línea…, selecciona los canales numérico y de línea y pulsa Ejecutar. El informe muestra filas, valores finitos, nulos, mínimo, máximo, media y desviación poblacional de todas las líneas. Los tramos repetidos de un identificador se agrupan; se excluyen los identificadores nulos. No aplica filtros de vista. Este informe no crea un canal.

   ![Herramienta de base de datos](../images/db-statistics-es.png)

8. Elige Línea > Partir líneas…. Selecciona el canal de línea original y canales X/Y distintos con unidades en metros, define la distancia acumulada máxima del tramo y el ángulo de giro y nombra el nuevo canal de líneas. El umbral de distancia o un giro estrictamente superior al ángulo inicia un identificador secuencial; 180 grados desactiva el corte por rumbo. Los límites de línea y las coordenadas nulas interrumpen la continuidad. La prueba de distancia incluye la arista entrante; su extremo inicia el siguiente tramo con distancia cero. Revisa los IDs y activa el resultado mediante Línea > Canal de línea…. No se reordenan filas ni se cambian coordenadas.

   ![Herramienta de base de datos](../images/db-split-es.png)

9. Elige Línea > Unir líneas contiguas…. Selecciona el canal de línea, al menos dos IDs con Ctrl/Mayús, un identificador unido y un canal nuevo. Solo se unen líneas que aparecen una vez cada una en tramos contiguos del archivo; se rechazan tramos separados o repetidos y colisiones con el identificador destino. Los demás IDs y nulos se conservan. Revisa la salida y elígela mediante Línea > Canal de línea…. Partir y unir registran versiones exactas de entrada y parámetros; su historial es consultable, pero no tienen editor conectado de recetas. Ambas herramientas admiten hasta tres millones de filas; el selector de unión lista hasta 10 000 IDs.

   ![Herramienta de base de datos](../images/db-join-es.png)

## Operaciones de base completa y formato persistente

Estas herramientas trabajan sobre toda la base, sin filtros de vista. Renumerar, invertir, recortar y remuestrear publican otra base con todos los canales actuales alineados, incluidos los archivados, y conservan el original. Los roles, tipos de línea, unidades y formatos se trasladan a los nuevos identificadores de canal. Límite: tres millones de filas y 256 MiB de datos por operación. Hay cancelación antes de publicar y procedencia con parámetros y versiones exactas; estas operaciones estructurales no tienen editor de recetas conectado.

1. Base > Importar > Texto, CSV, XYZ o TSV reconoce secciones XYZ de Geosoft. Revisa el modo Secciones XYZ de Geosoft y las columnas de la cabecera. Las líneas Line y Tie crean los canales XYZ line y XYZ line type (traverse/tie); / introduce comentarios y * representa un nulo. Los IDs conservan ceros iniciales. Se rechazan secciones ambiguas, filas sin sección y recuentos de columnas incompatibles. Es un dialecto de texto, no un lector universal de GDB. Si el archivo ya incluye una columna LINE, la detección conserva su esquema de columnas existente. Para añadir también los canales de sección y su tipo, elige explícitamente Secciones XYZ de Geosoft, pulsa Sugerir canales y revisa la vista previa.

   ![Importación XYZ en QGIS](../images/db-xyz-es.png)

2. Canal > Formato y unidades del canal… permite decimales fijos, notación científica o cifras significativas. Las unidades son etiquetas: no convierten valores. La hoja, las estadísticas del perfil y los informes por línea recuperan la configuración al reabrir el proyecto, sin redondear datos almacenados ni exportaciones.

   ![Formato persistente en QGIS](../images/db-format-es.png)

3. Línea > Renumerar líneas… solicita prefijo, primer número, incremento positivo y base nueva. Numera por primera aparición; las repeticiones de un ID conservan su número y los nulos siguen nulos. Se conserva la clasificación de vuelo/control, tanto en canales como en metadatos.

   ![Renumeración en QGIS](../images/db-renumber-es.png)

4. Línea > Invertir dirección de líneas… invierte los tramos de IDs seleccionados, o los orienta hacia un azimut de grilla en grados desde el norte. El modo por rumbo exige CRS proyectado y rechaza coordenadas inválidas y trayectorias sin rumbo definido. Todos los canales se reordenan juntos, incluidos reloj y fiducial: no se recalculan y pueden quedar decrecientes.

   ![Dirección de líneas en QGIS](../images/db-reverse-es.png)

5. Base > Recortar base por polígono… utiliza todas las entidades de una capa poligonal QGIS. Configura antes la geometría y el CRS del levantamiento. La capa se transforma al CRS de la base; incluye bordes y excluye huecos y XY nulos. Una salida vacía o un polígono inválido no publica una base.

   ![Recorte por polígono en QGIS](../images/db-clip-es.png)

6. Base > Remuestrear la base completa… crea estaciones regulares por distancia en metros o tiempo numérico en segundos, ancladas al inicio de cada tramo de línea. Distancia exige CRS proyectado y convierte sus unidades a metros. Los continuos usan interpolación lineal sin cruzar nulos; enteros, texto, booleanos, IDs y categorías usan vecino más cercano, con empates al anterior. Declara categorías adicionales si están codificadas como flotantes. XY/eje nulos separan tramos y se rechazan estaciones repetidas o decrecientes. No extrapola ni aplica filtro antialias. Diezmar filas originales conserva la primera observación en cada estación o después de ella, sin duplicarla.

   ![Remuestreo conjunto en QGIS](../images/db-resample-es.png)

7. Línea > Distancia y velocidad por línea… usa la geometría del levantamiento y publica el prefijo elegido con el sufijo _distance (m). Para publicar también _speed (m/s), seleccionar un reloj numérico en segundos. Distancia reinicia en cada tramo o hueco XY; velocidad usa la arista entrante y es nula en el primer punto o ante tiempo nulo/no positivo. Un CRS geográfico o inválido se rechaza con aviso: reproyecta primero.

   ![Distancia y velocidad en QGIS](../images/db-kinematics-es.png)

Los formularios Calcular, Partir líneas, Unir líneas y Estadísticas por línea agrupan campos y ayuda sin un separador vacío grande. El título del informe por línea identifica canal y unidades; sus columnas numéricas se alinean a la derecha y mantienen decimales consistentes. Exportar CSV incluye canal, unidades y valores con precisión completa; elige un archivo nuevo.

![Informe por línea con canal y unidades](../images/db-statistics-result-es.png)


[← Índice de flujos](README.md) · [Manual](../../manuals/es/README.md)

Los roles muestran las declaraciones del asistente de importación; tienen prioridad la geometría activa y el canal de línea elegido en la hoja. También puedes declarar los roles magnético, IGRF y diurna en el asistente. Sin declaraciones solo se muestran los roles de navegación que resuelve el mapa; las otras celdas quedan vacías. Puedes declarar Latitud y Longitud para las coordenadas geográficas de origen aunque la geometría X/Y activa sea proyectada. La fecha de importación aparece en hora local del equipo; el JSON conserva UTC.

[Solución de problemas · La importación muestra una sola columna](troubleshooting.md#la-importación-muestra-una-sola-columna)
