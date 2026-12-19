# 5. Workspaces, canales, versiones y linaje

[English](../en/05_workspaces_channels.md) · [Español](../es/05_bases_canales.md) · [Português](../pt/05_bancos_canais.md)

## Modelo de almacenamiento

SurveyStore combina un catálogo SQLite con archivos Parquet inmutables. El catálogo identifica bases, canales, versiones y eventos. Parquet permite lectura por columnas y lotes; no es necesario cargar todas las variables para procesar una sola. El workspace es una unidad de trabajo, no un archivo GDB propietario.

Una base conserva alineación de filas. Seleccionar columnas no altera esa alineación. Una máscara o un filtro de vista limita una consulta; no reordena automáticamente la adquisición original. La geometría almacenada identifica canales XY y CRS, sin transformar sus coordenadas.

El mapa trata las tablas sin canal de línea y las que tienen identificadores de estación o campos de circuito como observaciones de estación. Conserva los atributos de circuito, muestra la capa Estaciones y dibuja la envolvente convexa cuando los puntos encierran un área. La envolvente abarca los espacios entre estaciones. Las propiedades muestran las observaciones y la envolvente.

![Observaciones por estación y envolvente convexa](../assets/es/survey-station-properties.png)

## Primera base desde la interfaz

Abrir **Bases de datos…** en el Flujo de trabajo TerraWorkbench o **Bases de levantamientos…** en el menú Ráster de QGIS. Si la capa activa pertenece a un levantamiento, el explorador selecciona su base. Tras importar texto o una GDB, pulsar **Abrir base de datos** en la barra de mensajes de QGIS para abrir la base importada en su primera línea. Crear un workspace nuevo en una carpeta vacía y revisar el asistente de texto antes de aceptar.

Al seleccionar una base se abre una hoja de solo lectura con todos los canales. Primero aparecen línea, fiducial o tiempo, X e Y. El resto conserva el orden de la base. Los encabezados muestran la unidad y un tooltip con origen, tipo y versión. El buscador y las flechas recorren las líneas en orden de aparición. El rol de línea asignado tiene prioridad sobre la detección por nombre. El botón de canal de línea permite cambiarlo. Al desplazarse, la hoja lee pequeños lotes. **Todas las filas** usa páginas y los filtros de vista existentes.

Usar **Columnas…** o el menú contextual del encabezado para cambiar la visibilidad. La configuración se recuerda por base. Las acciones de canales usan una columna de la hoja o la selección lateral. **Perfiles** sigue la línea y los canales numéricos marcados. Al pulsar una fila se señala su posición de muestra. Conservar la carpeta completa del workspace al respaldar los productos.

![Versiones de canales](../assets/es/linaje.svg)

Figura 2. Un ejemplo conceptual de fuentes y canales derivados. La versión de entrada, además del nombre, determina qué contenido se procesó.

## Anexar observaciones a una base existente

Selecciona una base y elige **Base de datos → Anexar a la base actual…**. Revisa las opciones del importador de texto o selecciona un Parquet. El esquema completo del archivo debe coincidir con los canales de destino por nombre, tipo y unidad. Parquet declara unidades en el metadato unit de cada campo. La opción de API allow_missing_channels=True rellena los canales de destino omitidos con nulos tipados. Las filas conservan el orden del archivo y el catálogo publica juntas las nuevas versiones. El evento de anexado registra el origen, el recuento de filas y las versiones.

## Añadir un levantamiento al mapa de QGIS

En el asistente de texto se revisan los roles X, Y y línea opcional, y se elige el CRS de origen si falta. Con coordenadas y CRS conocidos, TerraWorkbench añade automáticamente un grupo. La acción **Añadir levantamiento al mapa…** permite regenerar el grupo con una selección filtrada o asignar las coordenadas y el CRS pendientes en un único diálogo.

El grupo incluye Líneas de vuelo, Líneas de control si existen, Contorno del levantamiento y Muestras. Las etiquetas de extremo aparecen al acercarse. Muestras se carga apagada y tiene un límite de escala propio. Sin canal de línea solo se generan Muestras y Contorno del levantamiento. El GeoPackage se guarda en results del workspace. [Reglas de geometría y clasificación](../../guides/technical/survey_map_layers.md).

Las líneas de vuelo son gris oscuro y las de control naranja oscuro. Ambas llevan halo blanco y muestran flechas en el sentido de adquisición a 1:150.000 o más cerca. Otras líneas son punteadas. El contorno tiene doble trazo, blanco y turquesa, con un brillo interior que se desvanece hacia dentro.


## Crear una variable derivada

Se recomienda expresar primero la magnitud y su unidad: mag_anomaly_nt, gravity_complete_bouguer_mgal o sensor_height_m. Añadir el paso distintivo cuando se necesiten alternativas, por ejemplo mag_anomaly_lowpass_nt. Una etiqueta no sustituye los parámetros registrados.

La fórmula usa un lenguaje aritmético restringido. Por ejemplo, c("field_nt") − c("main_field_nt") calcula una resta de canales alineados. No es un intérprete Python general y no debe usarse para ejecutar imports o instrucciones externas.

La derivación conserva versiones de entrada. Si el contenido cambió desde la revisión de la receta, detenerse y revisar otra vez. Duplicar un canal puede crear un alias de la misma versión inmutable sin copiar todos sus bytes; versiones posteriores evolucionan por separado.

## Inspeccionar el grafo de flujo de la base

1. Se selecciona una base y se abre **Base de datos → Grafo de flujo…**. La misma acción está en **Canal**. **Todos los canales** muestra la base, las versiones de los canales y las operaciones que las crearon o utilizaron.
2. Sigue las flechas desde los canales de entrada por las correcciones y columnas derivadas hasta las grillas publicadas, los filtros y las inversiones. Las exportaciones de la pila de filtros y los sombreados cargados en el proyecto QGIS también aparecen cuando su historial apunta a un producto registrado. Una inversión de observaciones puntuales sale de su canal.
3. Haz clic en una caja para consultar su fecha y hora, parámetros, unidades, metadatos, salidas y advertencias. Abre **Registro** para leer el archivo asociado cuando esté disponible. Usa **Ajustar grafo**, el zoom y el arrastre del fondo para navegar.
4. Elige un canal para seguir su procedencia y las operaciones que consumieron sus versiones o sus derivados. Cambia de canal para comparar parámetros y salidas entre flujos. Para editar o reutilizar una receta de canal, usa **Pipeline del canal…**.

**Exportar diagrama…** guarda el grafo visible en SVG o PNG. La exportación conserva el filtro de canal activo.

En TerraWorkbench Desktop, se selecciona una base y se abre **Levantamiento → Grafo de flujo…**. El selector de canales filtra el linaje registrado. Al seleccionar un nodo se muestran sus parámetros, sus salidas y el registro disponible.

## Publicar cálculos externos

publish_channels recibe arrays de longitud igual a las filas de la base, unidad por salida, versiones exactas de los canales usados y procedencia con nombre de operación. Solo admite nombres nuevos. Las salidas se publican juntas bajo transacción; NaN se guarda como nulo e infinitos o longitudes distintas se rechazan.

Registrar parameters, libraries y engine permite mostrar parámetros, bibliotecas y motor en el inspector de linaje. Incluir también fuentes de topografía, campo inductor y selección si participaron en el cálculo, aunque no aparezcan directamente en la fórmula final.

## Capacidad y trabajo seguro

La capacidad total de una base no es el límite de un filtro por tramo. El filtrado de canales admite hasta tres millones de muestras por tramo continuo, sujeto a los demás presupuestos. Una base con varias líneas puede contener más filas. No concatenar líneas para eludir controles de continuidad.

Un presupuesto de arrays publicados limita su tamaño float64 combinado; no limita toda la RAM del proceso ni incluye buffers del motor. Guardar originales fuera de los archivos derivados y respaldar catálogo y Parquet de manera coherente.

Ver [workspaces](../../guides/technical/survey_workspaces.md), [explorador](../../guides/technical/survey_explorer.md) y [contratos de evidencia](../../guides/technical/api_evidence.md).

## Implementación relacionada

[survey_store](../../../terraworkbench_core/survey_store.py), [survey_explorer](../../../terraworkbench_core/survey_explorer.py), [survey_recipes](../../../terraworkbench_core/survey_recipes.py)

## Perfiles por línea

En la hoja de bases, elige una línea y pulsa **Perfiles**. El botón **Abrir perfiles del levantamiento** de QGIS abre el panel en la línea activa, la última usada o la primera disponible. Usa **Elegir en mapa** dentro del panel para hacer clic sobre una línea o selecciona una entidad de línea o muestra. El panel marca la muestra más cercana a esa posición. Al pasar el cursor sobre el perfil, QGIS marca la muestra en el mapa.

Marca los canales que quieres ver. Cada gráfico tiene su propia escala vertical. Elige el eje de fiducial o distancia acumulada en metros, según los canales y el CRS de la base. Usa la rueda para acercar, arrastra con el botón derecho para desplazar y pulsa las flechas izquierda y derecha sobre el gráfico para recorrer las líneas.

Haz clic para seleccionar una muestra o arrastra con el botón izquierdo para seleccionar un tramo. El gráfico activo es el canal que se edita. **Dummy** marca las muestras como nulas y **Deshacer** y **Rehacer** recorren el historial. **Interpolar** rellena huecos interiores por el eje actual con un método lineal o Akima. Si no hay tramo seleccionado, se usa toda la línea. Akima requiere cinco posiciones válidas distintas. Las estadísticas se calculan con todas las muestras del tramo.

En **Herramientas**, revisa candidatos a picos con una ventana de cinco muestras y un umbral relativo a la MAD o absoluto en unidades del canal. Aplica la vista previa para marcar los candidatos como dummy. La cuarta diferencia centrada muestra cambios rápidos en el orden de adquisición. **Guardar canal** publica los cambios de las líneas editadas del canal activo bajo un nombre nuevo y registra el origen, sus versiones y las operaciones en el catálogo. Las demás muestras conservan sus valores de origen.

## Trabajos conectados y calibración de adquisición

En las acciones del workspace elige **Trabajo conectado del levantamiento**. Añade pasos revisados con selectores de canales: normalizar relojes, segmentar la trayectoria original, QC, combinaciones aritméticas, correcciones magnéticas, IGRF, nivelación, gridding del levantamiento completo, micronivelación, filtros magnéticos e inversión. Selecciona directamente salidas anteriores; los archivos intermedios permanecen en el workspace. Los originales son inmutables y cada salida numérica conserva exactamente el número de filas original. Observaciones faltantes o sin restricción quedan nulas. Los rásteres y modelos se enlazan al trabajo y los modelos terminados se abren en el visor de inversiones.

Elige **Guardar receta** y un nombre. Las recetas fijan versiones, unidades y tipos de fuentes, entradas de base y hashes de calibraciones aceptadas. Cargar y ampliar una receta conserva esos vínculos. Si cambia una fuente, se detiene la ejecución y se requiere una nueva revisión. Repetir crea versiones distintas de canales y un registro nuevo; los pasos terminados sobreviven a cancelación o fallo. Los trabajos también se ejecutan desde Processing terraworkbench:survey_job. Conserva todo el workspace para transportarlo, incluidas recetas, calibraciones, escenarios y resultados.

Abre **Controles, lag y rumbo** mientras usas el mapa del levantamiento. Selecciona entidades de controles reales para publicar una máscara explícita, o muestras originales/un tramo de navegación para calibrar. Un tránsito o segmento perpendicular nunca se acepta automáticamente como control. El mapa registra identidad de filas originales y versiones; hay que regenerar las capas desactualizadas. La nivelación usa cruces medidos con controles aceptados; las líneas sin restricción quedan nulas y el solucionador constante usa media cero, sin considerar los controles un datum absoluto.

El lag usa una referencia física independiente en un tramo continuo: un retardo positivo toma entrada(t + lag), el negativo toma antes; los bordes quedan nulos y no se atraviesan huecos. Los ángulos de rumbo crecen en sentido horario desde el norte verdadero. El rumbo de cuadrícula requiere conversión explícita por convergencia del CRS. Se ajusta una corrección aditiva c·cos(azimut) + s·sin(azimut); el término DC se informa separado y no se aplica. Revisa RMS y tabla antes/después, identifica sensor y fecha de adquisición y documenta la referencia física. Guardar un escenario no acepta una calibración. Tras revisar, acepta coeficientes para reutilizarlos por sensor, fecha y unidad del campo en los pasos magnéticos; se conservan filas originales seleccionadas, fecha de creación y versiones de fuentes.

Las estaciones base son bases del workspace con reloj declarado y campo total o tres componentes vectoriales. Normaliza vuelo y estación a segundos GPS continuos desde 1980. Las marcas repetidas requieren una política explícita de media; no se adivinan desfases de reloj ni se extrapola. Deben cubrir todos los tiempos finitos del levantamiento, incluidas observaciones en huecos internos de la estación; reloj incompatible, extremos sin cobertura o huecos excesivos detienen el trabajo con una causa.

Declara CRS proyectado en metros, altura elipsoidal del sensor, celda/radio de grilla y malla/presupuestos de inversión. Las grillas cubren toda la extensión finita; aumentar celda es elegir resolución explícita, no un recorte. La micronivelación resta la corrugación muestreada de los puntos originales. La inversión usa todas las observaciones puntuales originales finitas del canal seleccionado, sin diezmado implícito a grilla. Revisa QC, soporte, parada y límites de datos: terminar numéricamente no es aceptación geológica. La falta de controles certificados, referencias de adquisición, relojes de base o terreno es un límite del dataset y no se sustituye con calibraciones inventadas.

Implementación: [survey_jobs](../../../terraworkbench_core/survey_jobs.py), [survey_job_products](../../../terraworkbench_core/survey_job_products.py), [survey_calibration](../../../terraworkbench_core/survey_calibration.py).


## Compensación UAV por sensor y fecha

Importa el original con **Revisar importación de texto**, declarando nulos, unidades de campo en nT, escala de reloj, roles sensor/fecha y posiciones de los sensores. El formato largo tiene un sensor por fila. Para formato ancho elige **Preparar sensores anchos**, añade una fila por sensor y selecciona su escalar, X/Y/Z del sensor, tiempo y posiciones. Una base larga nueva conserva todas las columnas originales y source_row; sensor_id mantiene los ID textuales. Las salidas usan el prefijo sensor_ para no reemplazar originales. La navegación solo se comparte si se omite explícitamente. Declara el mismo datum de altura y un CRS proyectado en metros. Se rechazan unidades asignadas diferentes.

Abre la base de calibración y elige **Compensación de sensores UAV**. Selecciona un ID de sensor y fecha de calibración/adquisición, sus canales observado y vectoriales, su referencia independiente por canal o constante declarada en nT y la evidencia de esa referencia. Normaliza los relojes a segundos únicos y ordenados; indica el hueco máximo. Las derivadas TL se cortan en vectores inválidos y huecos temporales. La calibración del módulo vectorial estático no identifica la orientación absoluta. Los vectores reorientados al terreno no sustituyen los de adquisición en ejes del sensor. Confirma una maniobra independiente de bajo gradiente antes de estimar. Repite por separado para cada sensor/fecha.

Revisa la tabla de muestras, RMS antes/después, rangos vectoriales, rango y condición identificable; la ayuda emergente conserva valores singulares, excitación por término y diagnóstico completo. TL puede tener libertades internas y sesgo de regularización: ajustar el escalar no prueba recuperar cada coeficiente. Conservar la media de calibración no estima una corrección DC. Una maniobra deficiente puede bajar el RMS y dejar coeficientes mal determinados. Ningún ajuste se valida automáticamente. **Guardar escenario** conserva la exploración por separado; **Guardar modelo aceptado** requiere una nueva revisión explícita. Los modelos conservan coeficientes, fecha, filas exactas usadas, versiones de entrada, rangos de campo/tiempo/vector, condición y excitación.

En **Trabajo conectado**, añade **Aplicar modelos de sensores UAV** y selecciona exactamente un modelo aceptado por sensor/fecha. Asigna vectores y tiempo normalizado. Modelos ausentes, incompatibles, escenarios o archivos modificados detienen la ejecución; no se sustituye otro sensor. Los canales corregido y retirado tienen versiones y alimentan base, IGRF y productos posteriores. Se crean mapas de puntos antes/después por sensor con idénticos rangos de color; sus metadatos conservan diagnósticos. Las estadísticas distinguen RMS residual de calibración y dispersión del levantamiento. Para interpolar formato largo, selecciona el canal sensor y **Solo este ID sensor** para generar grillas independientes. No mezcles silenciosamente observaciones de sensores.

Añade **Gradiente de sensores sincronizados** solo con posiciones reales, el mismo datum vertical, CRS proyectado en metros y pares exactos de fecha/tiempo normalizado. La diferencia finita firmada es (campo_B − campo_A) / distancia de A a B, en nT/m, guardada en filas A. No es un vector gradiente completo ni se deduce de posiciones duplicadas de una antena GNSS. La separación se guarda en metros; filas sin pareja quedan nulas. Se rechazan claves sensor/fecha/tiempo repetidas y separación cero. Selecciona un vuelo si los tiempos se repiten entre vuelos.

![Asistente de compensación UAV, observaciones sintéticas](../assets/es/uav_compensation.png)

La captura es un widget real de QGIS 3.44.12 offscreen con coeficientes sintéticos conocidos; no es validación de campo. El vuelo público CC0 de Kulüke ya contiene canales escalares/vectoriales calibrados y vectores reorientados. Un ajuste TL adicional con referencia estacionaria y bajo gradiente supuesto es una demostración experimental, no recuperación de la interferencia verdadera de adquisición. Aceptar en campo requiere calidad independiente de referencia, cobertura de maniobra y comprobaciones reservadas. Bajar RMS no aporta por sí solo esos hechos.

Implementación: [survey_compensation](../../../terraworkbench_core/survey_compensation.py), [solver](../../../terraworkbench_core/magnetic_compensation.py).

## Unidades y marcos comunes

| Magnitud | Unidad y marco |
| --- | --- |
| X/Y, celda, separación | m; CRS proyectado declarado explícitamente |
| Z y altura | m; elevación absoluta positiva hacia arriba, datum vertical declarado; AGL requiere terreno compatible |
| Tiempo | s; referencia GPS/UTC/POSIX declarada y normalización explícita; sin offset supuesto |
| Campo / gradiente magnético | nT / nT/m |
| Gravedad / contraste de densidad de inversión | mGal / g/cm3; campos nombrados kg/m3 conservan kg/m3 |
| Susceptibilidad / MVI | susceptibilidad efectiva SI; campos explícitos _a_m en A/m no son intercambiables |
| Dirección | grados salvo radianes explícitos; azimut en sentido horario desde el norte de cuadrícula; campo y rumbo geográficos referidos al norte verdadero, con conversión por convergencia |
| Residual / lag | observado menos predicho; lag positivo toma input(t + lag); falta de soporte queda null |

Se conservan cabeceras históricas; los alias y los archivos auxiliares de columnas indican las unidades. El CRS, el desfase temporal y el datum vertical se declaran a partir de los metadatos de adquisición. La profundidad del modelo se refiere al techo de malla, no al terreno variable.

## Menus y operaciones por linea

La barra Base / Línea / Canal / Herramientas reúne las acciones existentes de bases, selección y tipo de línea, canales y procesos; los botones habituales y Acciones de canales siguen disponibles.

Canal > Rellenar huecos crea un canal versionado con interpolación lineal o spline cúbica natural por tramo de línea, con límite de muestras nulas o distancia/tiempo entre apoyos, sin extrapolar extremos ni rellenar huecos mayores, e informa los valores rellenados.

Canal > Remuestrear / decimar crea un canal versionado por intervalos de muestras o metros, con promedio opcional de valores válidos: conserva el resultado en la primera fila de cada intervalo ocupado y deja nulas las demás, sin crear coordenadas nuevas.

Canal > Derivada a lo largo de la línea crea la primera derivada respecto a un eje de distancia en metros o tiempo en segundos, usando diferencias centrales interiores y unilaterales en los extremos de cada tramo válido, con unidades como nT/m o nT/s.

Canal > Histograma, junto a Estadísticas, cuenta todas las muestras válidas de la línea y los filtros activos, sin limitarse a los puntos dibujados del perfil.

Las tres operaciones requieren un canal de línea, procesan todas las líneas por separado y conservan las versiones exactas de señal, línea y eje en la procedencia; una línea/eje nulo, cambio de línea o eje no creciente separa los tramos, y la derivada tampoco cruza valores nulos de señal. El eje físico debe estar ya en metros o segundos; no se convierten unidades. El límite es de tres millones de filas por base; la tarea se puede cancelar antes de publicar y los originales quedan inmutables.


## Calculadora y herramientas de líneas

| Menú | Entrada | Salida | Límites |
| --- | --- | --- | --- |
| Canal > Calcular | Expresión y canales de entrada | Canal derivado con versiones de origen trazables | Nombres de canal exactos y ángulos en radianes. Las operaciones inválidas producen nulos. |
| Línea > Estadísticas por línea | Canal numérico e identificadores de línea | Informe y CSV de precisión completa, con canal y unidades | Se agrupan los identificadores repetidos y se omiten los nulos. |
| Línea > Partir líneas | Identificadores, X/Y distintos en metros y umbrales de distancia y giro | Identificadores secuenciales en un canal nuevo | Los límites de línea y las coordenadas nulas interrumpen el tramo. Con 180° se desactiva la división por giro. |
| Línea > Unir líneas adyacentes | Dos o más identificadores adyacentes y un identificador de destino libre | Canal de línea nuevo | Solo se unen tramos contiguos sin repeticiones. El selector lista hasta 10 000 identificadores. |

## Operaciones de base completa y formato persistente

| Menú | Entrada | Salida | Límites |
| --- | --- | --- | --- |
| Base > Importar > Texto, CSV, XYZ o TSV | Texto XYZ de Geosoft con secciones Line y Tie | Base con identificadores y tipos de línea en el modo explícito de secciones | Se rechazan secciones ambiguas y filas irregulares. La detección automática conserva las columnas LINE existentes. |
| Canal > Formato y unidades del canal | Canal, precisión de visualización y unidades | Configuración persistente de visualización | Los valores almacenados y exportados conservan la precisión completa. |
| Línea > Renumerar líneas | Prefijo, primer número e incremento positivo | Base nueva con identificadores por orden de aparición | Se conservan el número asignado a cada identificador repetido, los nulos y los tipos de línea. |
| Línea > Invertir dirección de líneas | Identificadores seleccionados o azimut de cuadrícula | Base nueva con todos los canales reordenados en conjunto | El modo por azimut exige un SRC proyectado. El reloj y los fiduciales conservan sus valores. |
| Base > Recortar base por polígono | Capa poligonal de QGIS y geometría del levantamiento | Base nueva con observaciones interiores y del borde | Se excluyen huecos y coordenadas nulas. Se rechazan resultados vacíos o inválidos. |
| Base > Remuestrear la base completa | Intervalo de estaciones por distancia o tiempo | Base nueva con estaciones interpoladas o filas diezmadas | La distancia exige un SRC proyectado. Sin extrapolación, interpolación sobre huecos ni filtrado antialias. |
| Línea > Distancia y velocidad por línea | Geometría proyectada y reloj opcional en segundos | Canal de distancia (m) y, si corresponde, de velocidad (m/s) | La distancia se reinicia ante huecos o cambios de tramo. La velocidad exige un incremento de tiempo positivo. |

Partir y unir admiten hasta tres millones de filas. Renumerar, invertir, recortar y remuestrear admiten tres millones de filas y 256 MiB por operación. Estas cuatro operaciones abarcan toda la base y conservan la alineación de los canales, los metadatos y la base original.

El procedimiento con capturas se encuentra en la [guía de bases, líneas y canales](../../guides/es/database_channels.md#operaciones-de-base-completa-y-formato-persistente).


---

[Índice](README.md) · [Anterior](04_importacion.md) · [Siguiente](06_perfiles_qc.md)

Tras importar, se abre **Ver propiedades** o se elige **Base > Propiedades del levantamiento…**. El menú contextual de la base y la hoja de canales abren el mismo formulario de solo lectura.

El inventario muestra el archivo de origen, los conteos de filas y nulos, la extensión y los canales. Abarca todo el levantamiento y se guarda en caché hasta que cambian los canales o metadatos. Las coordenadas se muestran en el CRS del levantamiento. La longitud y el área se calculan en coordenadas métricas.

**Calcular métricas de vuelo** afina la clasificación de líneas y calcula longitud total, intervalos medios de muestras y tiempo, espaciados nominales y rumbo axial. El intervalo temporal requiere un canal de tiempo y unidades reconocidas. **Estimar área** indica el método usado. Las franjas muestreadas dejan los huecos abiertos y pueden contar los solapes dos veces. Si falta un ancho fiable, se puede usar la envolvente convexa. **Calcular área detallada** construye el contorno de cobertura y admite cancelación. El JSON y el CSV de canales exportan el estado actual del inventario.

![Propiedades del levantamiento sintético incluido, con las métricas de vuelo y las dos áreas de cobertura calculadas.](../assets/es/release120-properties.png)

La geometría activa y el canal de línea seleccionado prevalecen sobre los roles de importación. Los roles sin declarar quedan vacíos, salvo los resueltos mediante la navegación del mapa. La latitud y longitud geográficas pueden coexistir con X/Y proyectadas. La interfaz muestra la hora local de importación y el JSON conserva la hora UTC.
