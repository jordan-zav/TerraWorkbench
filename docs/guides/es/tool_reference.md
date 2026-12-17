# Referencia de herramientas por etapa

Seguir las etapas numeradas. El control de calidad puede requerir volver a la adquisición o las correcciones. La micronivelación actúa sobre una grilla preliminar: grillar primero, revisar las bandas y volver a la etapa 4 si corresponde. Las estimaciones de profundidad orientan los supuestos de la inversión. En las fichas de grilla genéricas, U representa la unidad del campo de entrada (por ejemplo nT o mGal); k es el número de onda angular radial. Alturas y longitudes de onda deben usar la unidad de longitud de los ejes de grilla.

[Guías](README.md) · [EN](../en/tool_reference.md) · [ES](../es/tool_reference.md) · [PT](../pt/tool_reference.md)

![Referencia de herramientas por etapa](../images/es-workflow-overview.svg)

152 herramientas registradas; 55 también están disponibles en el Flujo de trabajo TerraWorkbench. Cada filtro tiene una entrada con ambas rutas de acceso.

## 1. Importar y organizar

![Importar y organizar](../images/es-stage-01.png)

### Base de conocimiento TerraWorkbench

Abre explicaciones de métodos, ecuaciones, notas de parámetros y referencias consultables en la base de conocimiento.

| Campo | Detalle |
|---|---|
| Ubicación | Raster > TerraWorkbench > Base de conocimiento TerraWorkbench |
| Entradas | Términos de búsqueda o tema científico seleccionado; no requiere grilla de campo. |
| Salidas | Vistas de texto, ecuaciones y referencias de la base; sin producto numérico. |
| Cuándo usarla | Antes de configurar un método poco conocido, revisar aquí sus supuestos y volver a la herramienta con unidades explícitas. |
| Riesgo o error común | Una explicación del manual no comprueba el conjunto cargado ni elige automáticamente parámetros de calibración válidos. |

### Calculadora de canales…

Evalúa una expresión matemática restringida sobre canales de toda la base y publica un canal versionado nuevo.

| Campo | Detalle |
|---|---|
| Ubicación | Bases de levantamientos > Canal > Calcular… |
| Entradas | Base, versiones de canales nombrados y expresión; unidad de salida declarada para la magnitud calculada. |
| Salidas | Canal calculado nuevo en las unidades declaradas, con fórmula y procedencia de versiones de entrada. |
| Cuándo usarla | Tras revisar unidades de canales fuente, calcular una magnitud derivada antes de enlazarla a una receta. |
| Riesgo o error común | Los filtros de vista no limitan el cálculo; división por valores pequeños y unidades incompatibles requieren tratamiento explícito. |

### Combinar canales

Combina versiones enlazadas explícitamente de canales con una fórmula restringida dentro del trabajo conectado. Al restar un canal de base, avisa si la estación cambió de sitio y ofrece una referencia por estación.

| Campo | Detalle |
|---|---|
| Ubicación | Herramientas > Trabajo conectado del levantamiento… > Combinar canales |
| Entradas | Alias de canales enlazados, expresión matemática y unidad de salida declarada. |
| Salidas | Canal nuevo de fórmula alineado por fila, con procedencia de expresión y enlaces. |
| Cuándo usarla | Tras elegir versiones compatibles o salidas previas, calcular la combinación antes de correcciones posteriores. |
| Riesgo o error común | Los alias deben enlazar las versiones previstas; restar canales de unidades físicas distintas produce valores sin significado. |

### Crear tramos de navegación

Asigna identificadores de tramos de navegación según posiciones, huecos temporales, giros y agrupación de adquisición declarada.

| Campo | Detalle |
|---|---|
| Ubicación | Herramientas > Trabajo conectado del levantamiento… > Crear tramos de navegación |
| Entradas | x/y versionadas (m), tiempo (s), grupo, hueco temporal máximo (s) y umbral de giro (grados). |
| Salidas | Canal nuevo de identificador de tramo y procedencia de segmentación. |
| Cuándo usarla | Tras validar reloj y coordenadas, separar trayectorias interrumpidas antes de QC y correcciones por línea. |
| Riesgo o error común | Los tramos describen continuidad solamente; no deben convertirse automáticamente en líneas de amarre/control aceptadas. |

### Dependencias de TerraWorkbench…

Comprueba disponibilidad de paquetes Python opcionales en el entorno QGIS activo y ofrece gestión de dependencias.

| Campo | Detalle |
|---|---|
| Ubicación | Raster > TerraWorkbench > Dependencias de TerraWorkbench… |
| Entradas | Entorno Python QGIS activo y grupo de dependencias opcionales seleccionado. |
| Salidas | Estado y diagnóstico de dependencias y resultado de la gestión de instalación solicitada. |
| Cuándo usarla | Antes de elegir un backend opcional, revisar aquí su disponibilidad y volver a la herramienta correspondiente. |
| Riesgo o error común | Un paquete instalado en otro Python puede seguir ausente en QGIS; disponibilidad no valida resultados numéricos. |

### Distancia y velocidad por línea…

Calcula distancia acumulada por tramo contiguo y, opcionalmente, velocidad y azimut de grilla desde coordenadas proyectadas y tiempo.

| Campo | Detalle |
|---|---|
| Ubicación | Bases de levantamientos > Línea > Distancia y velocidad por línea… |
| Entradas | Líneas, x/y proyectadas con conversión de longitud del SRC, tiempo continuo opcional (s). |
| Salidas | Canales versionados de distancia (m), velocidad opcional (m/s) y azimut de grilla (grados). |
| Cuándo usarla | Tras revisar coordenadas y tiempo, derivar geometría longitudinal antes de remuestrear o elegir umbrales de velocidad. |
| Riesgo o error común | Identificadores repetidos a través de huecos no forman una trayectoria continua; tiempo no monótono invalida velocidad. |

### Editor de grafos…

Abre el editor visual para conectar operaciones del Core y ejecutar recetas JSON portables.

| Campo | Detalle |
|---|---|
| Ubicación | Ráster > TerraWorkbench > Editor de grafos… |
| Entradas | Bandas ráster de QGIS, versiones de canales, matrices NPZ opcionales y parámetros de las operaciones. |
| Salidas | Manifiestos y resultados del flujo, una instantánea de las entradas vinculadas y capas GeoTIFF opcionales. |
| Cuándo usarla | Se usa para encadenar operaciones del Core e inspeccionar sus salidas intermedias. |
| Riesgo o error común | Se deben comprobar las unidades, las celdas NoData y el significado espacial de las grillas antes de cargarlas en el mapa. |

### Invertir dirección de líneas…

Invierte tramos contiguos seleccionados en una base derivada, moviendo tiempos y todos los canales con sus filas originales.

| Campo | Detalle |
|---|---|
| Ubicación | Bases de levantamientos > Línea > Invertir dirección de líneas… |
| Entradas | Base, identificadores de línea y tramos seleccionados para invertir. |
| Salidas | Base nueva con tramos seleccionados invertidos y valores/unidades conservados. |
| Cuándo usarla | Tras confirmar el sentido deseado de perfil, invertir líneas seleccionadas antes de mostrar perfiles consistentes. |
| Riesgo o error común | Invertir cambia orden de filas, no fechas de medición; algoritmos que requieren tiempo creciente necesitan revisión aparte. |

### Normalizar reloj

Normaliza escala y unidad declaradas del reloj de adquisición a un canal continuo de segundos en una receta con versiones fijadas.

| Campo | Detalle |
|---|---|
| Ubicación | Herramientas > Trabajo conectado del levantamiento… > Normalizar reloj |
| Entradas | Canal versionado de tiempo, escala/unidad declaradas y canal de fecha cuando corresponda. |
| Salidas | Canal nuevo de segundos normalizados (s), con ajustes de reloj registrados. |
| Cuándo usarla | Antes de sincronizar o corregir por tiempo, declarar escala/fecha y normalizar el reloj para los pasos siguientes. |
| Riesgo o error común | Segundos del día, UTC y tiempo GPS no son intercambiables; normalizar no infiere fecha ni escala ausentes. |

### Partir líneas…

Crea identificadores secuenciales cuando distancia acumulada o cambio de rumbo alcanza el umbral de partición, conservando filas.

| Campo | Detalle |
|---|---|
| Ubicación | Bases de levantamientos > Línea > Partir líneas… |
| Entradas | Canal de línea de la base, x/y proyectadas, umbral de distancia (m) y de giro (grados). |
| Salidas | Canal versionado nuevo de líneas partidas; mediciones originales conservadas. |
| Cuándo usarla | Tras revisar navegación, separar giros o recorridos largos antes de QC por línea y nivelación. |
| Riesgo o error común | La partición por distancia usa geometría proyectada; umbrales de distancia o giro pequeños fragmentan perfiles continuos reales. |

### Propiedades del levantamiento

Inspecciona el levantamiento importado: nombre del archivo, CRS, recuentos de líneas, cobertura métrica y nulos por canal actual.

| Campo | Detalle |
|---|---|
| Ubicación | Base > Propiedades del levantamiento… |
| Entradas | Una base; roles X/Y/línea y CRS asignados para geometría métrica; reloj en segundos para intervalos temporales. |
| Salidas | Resumen de solo lectura, JSON al portapapeles o archivo y CSV de canales; no publica canales. |
| Cuándo usarla | Justo después de importar, revisa CRS, recuentos de vuelo/control, cobertura y observaciones ausentes antes de corregir. |
| Riesgo o error común | Espaciado y boundary son estimaciones del mapa; coordenadas geográficas usan proyección métrica local. Relojes desconocidos no se convierten; los filtros de vista no restringen el inventario. |

### Recortar base por polígono…

Publica una base derivada con filas dentro o en el borde de un polígono válido, manteniendo alineados todos los canales.

| Campo | Detalle |
|---|---|
| Ubicación | Bases de levantamientos > Base > Recortar base por polígono… |
| Entradas | Base, canales de coordenadas/SRC y polígono de recorte válido. |
| Salidas | Base recortada nueva con filas retenidas y unidades de todos los canales conservadas. |
| Cuándo usarla | Tras definir área de interés y SRC, recortar la base antes de QC regional o grillado. |
| Riesgo o error común | Un polígono en SRC errado selecciona observaciones incorrectas; recortar la base cambia cobertura, no solo la vista. |

### Remuestrear la base completa…

Remuestrea todos los canales de la base sobre un eje regular de distancia o tiempo dentro de tramos contiguos.

| Campo | Detalle |
|---|---|
| Ubicación | Bases de levantamientos > Base > Remuestrear la base completa… |
| Entradas | Base, líneas, x/y proyectadas, tiempo opcional, paso de distancia (m) o tiempo (s), ajustes de huecos. |
| Salidas | Base remuestreada nueva con canales alineados y eje de muestreo declarado. |
| Cuándo usarla | Tras resolver huecos y unidades de coordenadas/tiempo, regularizar muestras antes de comparar perfiles o filtrar. |
| Riesgo o error común | La interpolación crea muestras derivadas, no mediciones nuevas; pasos grandes pierden detalle y los huecos deben permanecer separados. |

### Renumerar líneas…

Asigna identificadores secuenciales con prefijo, inicio e incremento elegidos, conservando metadatos de tipo de línea.

| Campo | Detalle |
|---|---|
| Ubicación | Bases de levantamientos > Línea > Renumerar líneas… |
| Entradas | Canal de línea de la base, prefijo, número inicial e incremento. |
| Salidas | Base derivada con líneas renumeradas, unidades y metadatos de tipo conservados. |
| Cuándo usarla | Tras importar etiquetas inconsistentes, renumerar antes de seleccionar líneas de vuelo y control para una receta. |
| Riesgo o error común | Renumerar cambia etiquetas, no geometría de navegación; revisar selecciones posteriores que citaban identificadores anteriores. |

### TerraWorkbench — Bases de levantamientos…

Abre el workspace de levantamientos para importar observaciones, asignar roles y gestionar versiones derivadas inmutables.

| Campo | Detalle |
|---|---|
| Ubicación | Raster > TerraWorkbench > TerraWorkbench — Bases de levantamientos… |
| Entradas | Archivos de levantamiento o workspace existente con metadatos y versiones de canales. |
| Salidas | Bases del workspace, roles asignados, versiones elegidas y definiciones de recetas guardadas. |
| Cuándo usarla | Al iniciar el proyecto, organizar bases y declarar roles de coordenadas/tiempo/campo antes de construir una receta conectada. |
| Riesgo o error común | Asignar roles no convierte unidades desconocidas ni resuelve relojes ambiguos; revisar metadatos de importación antes de procesar. |

### TerraWorkbench — Procesos geofísicos…

Abre el centro de procesos geofísicos para elegir y configurar una operación Core registrada.

| Campo | Detalle |
|---|---|
| Ubicación | Raster > TerraWorkbench > TerraWorkbench — Procesos geofísicos… |
| Entradas | Proceso Core elegido, archivos/canales y parámetros declarados de ese proceso. |
| Salidas | Salidas específicas del proceso e información de ejecución mostradas por el centro. |
| Cuándo usarla | Tras identificar tipo de dato y pregunta física, revisar el contrato del proceso antes de ejecutarlo. |
| Riesgo o error común | Procesos con nombres parecidos pueden requerir geometría y unidades distintas; aceptar parámetros no establece idoneidad científica. |

### Trabajo conectado del levantamiento

Ejecuta una receta revisada del workspace con versiones fijadas de canales y referencias explícitas a pasos previos, conservando ejecuciones anteriores.

| Campo | Detalle |
|---|---|
| Ubicación | Processing > TerraWorkbench > Preparación de levantamientos > Trabajo conectado del levantamiento |
| Entradas | Carpeta de workspace y receta revisada guardada con enlaces a versiones de canales. |
| Salidas | Trabajo registrado, procedencia, nuevas versiones de canales y artefactos de grilla/modelo solicitados por la receta. |
| Cuándo usarla | Tras revisar roles, parámetros y versiones en el editor, ejecutar la cadena antes de aceptar sus canales derivados. |
| Riesgo o error común | Una receta reproduce entradas declaradas; no repara roles, unidades o calibraciones errados durante la revisión. |

### Unir líneas contiguas…

Reetiqueta tramos completos adyacentes de adquisición seleccionados como una línea sin reordenar observaciones.

| Campo | Detalle |
|---|---|
| Ubicación | Bases de levantamientos > Línea > Unir líneas contiguas… |
| Entradas | Canal de línea de la base, tramos adyacentes seleccionados e identificador destino. |
| Salidas | Canal versionado nuevo de identificador de línea; campos alineados por fila. |
| Cuándo usarla | Tras revisar continuidad de navegación, unir tramos contiguos antes de estadísticas por línea o nivelación. |
| Riesgo o error común | Compartir identificador no prueba continuidad; unir tramos físicamente ajenos vuelve engañosas las correcciones posteriores. |

## 2. Control de calidad

![Control de calidad](../images/es-stage-02.png)

### 05 Informe de calidad del canal radiométrico

Resume valores finitos, ausentes y menores que el mínimo, junto con estadísticas de distribución de un canal radiométrico ráster.

| Campo | Detalle |
|---|---|
| Ubicación | Processing > TerraWorkbench > Espectrometría de rayos gamma > 05 Informe de calidad del canal radiométrico |
| Entradas | Banda radiométrica en sus unidades declaradas y mínimo físico esperado. |
| Salidas | JSON: conteos de calidad y estadísticas del canal en unidades de entrada. |
| Cuándo usarla | Tras importar o calibrar, identificar rangos radiométricos inválidos antes de cocientes e imágenes ternarias. |
| Riesgo o error común | Un informe estadístico QC no verifica calibración del detector ni equilibrio secular de las cadenas de uranio/torio. |

### Abrir perfiles del levantamiento

Abre el panel de Perfiles. Usa Elegir en mapa dentro del panel para inspeccionar una línea en una posición del mapa.

| Campo | Detalle |
|---|---|
| Ubicación | Raster > TerraWorkbench > Abrir perfiles del levantamiento |
| Entradas | Base de levantamientos activa, última base usada o primera base disponible. |
| Salidas | Vista de perfil de la línea elegida, con valores en unidades guardadas y posición enlazada al mapa. |
| Cuándo usarla | Tras publicar capas de levantamiento del workspace, seleccionar una línea o una observación cercana para revisar cambios de canal antes de decisiones QC. |
| Riesgo o error común | Solo capas enlazadas al workspace aportan contexto de base; esta acción no muestrea un transecto ráster dibujado arbitrariamente. |

### Control de calidad

Mide la separación respecto a la altura libre, el ajuste con el relieve por sentido y las diferencias entre sentidos por sector. También evalúa líneas retiradas, diferencias en una malla común y una vista alineada al vuelo.

| Campo | Detalle |
|---|---|
| Ubicación | Trabajo conectado o cadena guiada > Control de calidad. DEM del levantamiento y control Copernicus. |
| Entradas | Líneas de vuelo ordenadas en un SRC proyectado en metros, radar/láser confirmado o modelo de elevación declarado según corresponda, y canales magnéticos en nT. Las pruebas de grilla usan ajustes JSON declarados y, opcionalmente, matrices NPZ o GeoTIFF locales. |
| Salidas | Diagnósticos en pantalla y guardados con medidas y datos faltantes, y mapa opcional de la razón por estación. Las pruebas de grilla añaden residuos en soporte común, mapas de diferencia y desacuerdo y tres vistas alineadas. |
| Cuándo usarla | Revisar la adquisición y comparar etapas antes de decidir cómo procesar. |
| Riesgo o error común | Confirmar que el radar/láser mide altura sobre el terreno. El ajuste con el relieve puede ser inconcluyente. |

### Estadísticas por línea…

Calcula por línea conteos, ausentes, extremos, media y desviación estándar poblacional exactos sobre toda la base.

| Campo | Detalle |
|---|---|
| Ubicación | Bases de levantamientos > Línea > Estadísticas por línea… |
| Entradas | Base, canal numérico (unidades declaradas) y canal identificador de línea. |
| Salidas | Tabla por línea; extremos/media/desviación en unidades del canal y conteos adimensionales. |
| Cuándo usarla | Tras importar o corregir, comparar distribuciones por línea antes de elegir umbrales de atípicos o nivelación. |
| Riesgo o error común | La agrupación sigue identificador exacto, no tramos contiguos; la desviación poblacional no es incertidumbre de la media. |

### Estimación automática del lag de canal

Busca un rango configurable de desfase temporal y maximiza la correlación absoluta de Pearson entre un canal de respuesta retrasado y uno de referencia. Un lag positivo indica que la respuesta llega tarde; tw_timecor es el tiempo original menos el lag.

| Campo | Detalle |
|---|---|
| Ubicación | Processing > TerraWorkbench > Preparación de datos de levantamiento > Estimación automática del lag de canal |
| Entradas | Puntos ordenados, tiempo (s), canales retrasado y de referencia, lag máximo y paso de búsqueda (s). |
| Salidas | Puntos con lag estimado y tiempo corregido (s); curva lag–correlación. |
| Cuándo usarla | Después de sincronizar relojes continuos, estimar retraso de respuesta antes de aplicar lag con signo a las líneas. |
| Riesgo o error común | La correlación absoluta puede elegir una coincidencia anticorrelacionada o repetitiva; revisar la curva y la convención tiempo menos lag. |

### QC de canales radiométricos

Marca ventanas espectrales, tiempo vivo y observaciones auxiliares inválidos.

| Campo | Detalle |
|---|---|
| Ubicación | Herramientas > Trabajo conectado del levantamiento… > QC de canales radiométricos |
| Entradas | K, U y Th crudos y canales opcionales cósmico, ascendente, total, radón y tiempo vivo en ms. |
| Salidas | Ventanas alineadas y máscara de bits QC. |
| Cuándo usarla | Revisa las entradas gamma aéreas antes de corregirlas. |
| Riesgo o error común | Vincula los canales pertinentes a la adquisición. Los blancos de canales ajenos pueden excluir filas válidas. |

### QC de drape y altura sobre terreno contra DEM

Muestrea un DEM en cada punto, calcula altitud de plataforma menos elevación del terreno e informa residuales respecto de la altura objetivo y banderas mínimas/máximas configurables. La transformación horizontal de SRC es automática.

| Campo | Detalle |
|---|---|
| Ubicación | Processing > TerraWorkbench > Preparación de datos de levantamiento > QC de drape y altura sobre terreno contra DEM |
| Entradas | Puntos con altitud de plataforma (m), DEM (m), altura objetivo, tolerancia y límites mínimo/máximo (m). |
| Salidas | Puntos con altura sobre DEM, residual al objetivo (m) y banderas QC; resumen de drape. |
| Cuándo usarla | Tras importar altitud de plataforma, comparar altura sobre terreno con el objetivo de vuelo antes de correcciones dependientes de altura. |
| Riesgo o error común | La conversión horizontal de SRC no concilia datums verticales; alturas de plataforma y DEM incompatibles crean fallos falsos de despeje. |

### QC de espaciamiento y líneas de vuelo faltantes

Compara separación entre líneas de vuelo vecinas con el espaciamiento esperado y marca posibles líneas faltantes.

| Campo | Detalle |
|---|---|
| Ubicación | Processing > TerraWorkbench > Preparación de datos de levantamiento > QC de espaciamiento y líneas de vuelo faltantes |
| Entradas | Capa de puntos, identificadores de línea, espaciamiento esperado (m) y tolerancia. |
| Salidas | Tabla QC de espaciamiento con separaciones medidas (m) e indicadores de líneas faltantes. |
| Cuándo usarla | Después del QC de vuelo, revisar huecos de cobertura antes de elegir celda y límites de interpolación. |
| Riesgo o error común | Amarres, trayectorias curvas o etiquetas de línea erradas pueden simular una línea faltante; revisar huecos marcados en el mapa. |

### QC de estación base magnética

Audita muestras de estación base magnética por tiempos inválidos o invertidos, huecos, picos locales robustos, tasa de cambio y deriva lineal del registro completo. Puede desenvolver segundos del día al cruzar medianoche.

| Campo | Detalle |
|---|---|
| Ubicación | Processing > TerraWorkbench > Preparación de datos de levantamiento > QC de estación base magnética |
| Entradas | Observaciones de base: tiempo (s), campo magnético (nT), umbrales de hueco/tasa/deriva y ventana robusta de picos. |
| Salidas | Puntos de base con banderas QC y resumen de huecos, picos y deriva. |
| Cuándo usarla | Antes de corregir variación diurna, comprobar que la base magnética cubra los tiempos de vuelo sin picos ni huecos. |
| Riesgo o error común | Desenvolver medianoche no repara una fecha o escala de reloj errónea; la deriva de todo el registro no mide actividad local. |

### QC de líneas de vuelo — navegación, altura y tasa del canal

Audita puntos ordenados de líneas de vuelo sin eliminar observaciones. Añade intervalo temporal, espaciamiento, velocidad, azimut referido al norte verdadero, cambio de rumbo, tasa de cambio del canal, máscara de bits y bandera de aprobación, además de una tabla resumen por línea.

| Campo | Detalle |
|---|---|
| Ubicación | Processing > TerraWorkbench > Preparación de datos de levantamiento > QC de líneas de vuelo — navegación, altura y tasa del canal |
| Entradas | Puntos ordenados, tiempo continuo (s), líneas, valor (U), altura opcional (m), umbrales de velocidad/espaciado/giro/tasa. |
| Salidas | Puntos con intervalos, espaciado (m), velocidad (m/s), azimut al norte verdadero, tasa y banderas; resumen por línea. |
| Cuándo usarla | Tras asignar roles de tiempo y línea, localizar huecos de navegación, giros y tasas anómalas antes de corregir y nivelar. |
| Riesgo o error común | Las banderas QC siguen límites configurados y no borran muestras malas; filas desordenadas pueden crear fallos falsos de velocidad o rumbo. |

### QC de líneas repetidas y corrección por offset mediano

Compara líneas repetidas mediante coincidencias con la referencia más cercana dentro de una distancia definida. La línea con más muestras válidas de cada grupo es la referencia.

| Campo | Detalle |
|---|---|
| Ubicación | Processing > TerraWorkbench > Preparación de datos de levantamiento > QC de líneas repetidas y corrección por offset mediano |
| Entradas | Puntos con campo (U), líneas y grupos repetidos, distancia máxima de emparejamiento (m), corrección opcional de offset. |
| Salidas | Puntos de comparación repetida (U) y resumen QC por grupo con offsets medianos. |
| Cuándo usarla | Tras las correcciones iniciales, comparar vuelos repetidos para evaluar repetibilidad antes de aceptar offsets o grillar. |
| Riesgo o error común | Las parejas espaciales más cercanas pueden comparar partes distintas de una anomalía; un offset mediano no corrige errores variables en el tiempo. |

### QC de vuelo

Calcula velocidad de navegación, azimut de grilla y banderas de calidad alineados por fila en la receta sin descartar observaciones.

| Campo | Detalle |
|---|---|
| Ubicación | Herramientas > Trabajo conectado del levantamiento… > QC de vuelo |
| Entradas | Campo versionado, x/y (m), tiempo normalizado (s), segmento/grupo y límites QC configurados. |
| Salidas | Canales de banderas adimensionales, velocidad (m/s) y azimut de grilla (grados). |
| Cuándo usarla | Después de normalizar reloj y segmentar, revisar QC de receta antes de elegir entradas de corrección. |
| Riesgo o error común | La receta informa azimut de grilla mientras QC de vuelo de Processing usa norte verdadero; difieren por convergencia meridiana. |

## 3. Correcciones: diurna, IGRF, lag y altura

![Correcciones: diurna, IGRF, lag y altura](../images/es-stage-03.png)

### 01 Gravedad normal — campo de latitud GRS80

Evalúa la fórmula de gravedad normal Somigliana GRS80 en la latitud de cada celda sobre el elipsoide de referencia.

| Campo | Detalle |
|---|---|
| Dominio numérico | MODELO FÍSICO / GRILLA ESPACIAL |
| Ubicación | Processing > TerraWorkbench > Correcciones y anomalías gravimétricas > 01 Gravedad normal — campo de latitud GRS80. Flujo de trabajo TerraWorkbench > 01 Gravedad normal — campo de latitud GRS80 |
| Entradas | Ráster georreferenciado que define la malla de salida y las latitudes geográficas. |
| Salidas | GeoTIFF: gravedad normal GRS80 (mGal). |
| Cuándo usarla | Tras validar el SRC del ráster, crear el campo de latitud antes de reducir gravedad observada. |
| Riesgo o error común | La gravedad superficial GRS80 no es un campo normal corregido por altura; tratarla como gravedad a cota de sensor duplica u omite términos de altura. |

### 02 Reducción por latitud — Gravedad menos GRS80 en el elipsoide

Resta la gravedad normal GRS80 evaluada en el elipsoide de referencia a la latitud de cada celda. La operación no aplica reducción por altura.

| Campo | Detalle |
|---|---|
| Dominio numérico | MODELO FÍSICO / GRILLA ESPACIAL |
| Ubicación | Processing > TerraWorkbench > Correcciones y anomalías gravimétricas > 02 Reducción por latitud — Gravedad menos GRS80 en el elipsoide. Flujo de trabajo TerraWorkbench > 02 Reducción por latitud — Gravedad menos GRS80 en el elipsoide |
| Entradas | Grilla de gravedad observada (mGal), georreferencia transformable a latitud geográfica. |
| Salidas | GeoTIFF de gravedad observada menos gravedad normal elipsoidal (mGal). |
| Cuándo usarla | Tras comprobar posiciones geográficas, retirar variación de latitud antes de aplicar reducciones de altura y masa. |
| Riesgo o error común | La gravedad normal se evalúa en el elipsoide de referencia, no a altura de sensor; aún falta tratar altura. Para una perturbación de gravedad a la altura de observación se necesita evaluar la gravedad normal a esa misma altura. |

### 03 Corrección de aire libre

Calcula CAA = gradiente_vertical × altura geométrica. La altura de entrada está en metros y la salida en mGal; el gradiente predeterminado es 0.3086 mGal/m.

| Campo | Detalle |
|---|---|
| Dominio numérico | MODELO FÍSICO / GRILLA ESPACIAL |
| Ubicación | Processing > TerraWorkbench > Correcciones y anomalías gravimétricas > 03 Corrección de aire libre. Flujo de trabajo TerraWorkbench > 03 Corrección de aire libre |
| Entradas | Grilla de altura geométrica (m), gradiente vertical (predeterminado 0.3086 mGal/m). |
| Salidas | GeoTIFF: corrección aditiva de aire libre (mGal). |
| Cuándo usarla | Tras fijar el datum de altura, calcular el término de aire libre antes de sumarlo a gravedad reducida por latitud. |
| Riesgo o error común | Usar altura en kilómetros o mezclar alturas geométricas y ortométricas sesga este término lineal. |

### 03 Tasa de dosis absorbida terrestre

Forma la tasa de dosis absorbida terrestre como suma ponderada de concentraciones calibradas K, eU y eTh.

| Campo | Detalle |
|---|---|
| Ubicación | Processing > TerraWorkbench > Espectrometría de rayos gamma > 03 Tasa de dosis absorbida terrestre |
| Entradas | Grillas alineadas K (%), eU (ppm), eTh (ppm) y coeficientes de dosis. |
| Salidas | GeoTIFF: tasa de dosis absorbida terrestre (nGy/h). |
| Cuándo usarla | Tras calibrar concentraciones y comprobar unidades, estimar dosis terrestre antes de cartografiar su variación espacial. |
| Riesgo o error común | El resultado es dosis absorbida terrestre, no dosis efectiva personal; unidades de concentración incompatibles invalidan coeficientes. |

### 04 Anomalía de aire libre — gravedad observada + elevación

Resta gravedad normal GRS80 de la observada y añade el término lineal de altura de aire libre.

| Campo | Detalle |
|---|---|
| Ubicación | Processing > TerraWorkbench > Correcciones y anomalías gravimétricas > 04 Anomalía de aire libre — gravedad observada + elevación |
| Entradas | Ráster de gravedad observada (mGal), altura geométrica (m), gradiente de aire libre (mGal/m). |
| Salidas | GeoTIFF: anomalía de aire libre (mGal). |
| Cuándo usarla | Tras revisar latitud y altura, formar anomalía de aire libre antes de restar atracción de masa Bouguer. |
| Riesgo o error común | La aproximación lineal de altura no retira masa topográfica y debe usar la referencia geométrica declarada. |

### 05 Corrección por curvatura terrestre — Bullard B

Corrección de casquete esférico Lambert/Bullard-B para elevaciones terrestres no negativas. El polinomio se escala por densidad desde 2670 kg/m³.

| Campo | Detalle |
|---|---|
| Dominio numérico | MODELO FÍSICO / GRILLA ESPACIAL |
| Ubicación | Processing > TerraWorkbench > Correcciones y anomalías gravimétricas > 05 Corrección por curvatura terrestre — Bullard B. Flujo de trabajo TerraWorkbench > 05 Corrección por curvatura terrestre — Bullard B |
| Entradas | Grilla de elevación terrestre (m), densidad de corteza (kg/m³). |
| Salidas | GeoTIFF: término de curvatura Bullard B (mGal). |
| Cuándo usarla | Tras definir elevaciones terrestres y densidad, calcular Bullard B antes de ensamblar Bouguer completa. |
| Riesgo o error común | Este polinomio de Lambert usa elevación terrestre no negativa; aplicarlo mar adentro viola la convención implementada. |

### 06 Anomalía de Bouguer simple

Forma Bouguer simple como gravedad observada menos normal más corrección de aire libre menos atracción de placa infinita.

| Campo | Detalle |
|---|---|
| Ubicación | Processing > TerraWorkbench > Correcciones y anomalías gravimétricas > 06 Anomalía de Bouguer simple |
| Entradas | Grilla de gravedad observada (mGal), elevación alineada (m), densidad y gradiente de aire libre. |
| Salidas | GeoTIFF: anomalía de Bouguer simple (mGal). |
| Cuándo usarla | Tras comprobar elevación y densidad, calcular Bouguer simple antes de añadir efectos de terreno y curvatura. |
| Riesgo o error común | Bouguer simple aún contiene efectos de relieve; no debe rotularse Bouguer completa en terreno accidentado. |

### 07 Conteos crudos — corrección por tiempo muerto

Aplica la corrección de detector no paralizable n / (1 - n tau) a la tasa n.

| Campo | Detalle |
|---|---|
| Dominio numérico | ESPACIAL / CELDA A CELDA |
| Ubicación | Processing > TerraWorkbench > Espectrometría de rayos gamma > 07 Conteos crudos — corrección por tiempo muerto. Flujo de trabajo TerraWorkbench > 07 Conteos crudos — corrección por tiempo muerto |
| Entradas | Grilla de tasa cruda n (cps), tiempo muerto del detector tau (s). |
| Salidas | GeoTIFF: tasa corregida por tiempo muerto (cps). |
| Cuándo usarla | Al comenzar la reducción de conteos crudos, corregir tiempo muerto antes de restar fondos. |
| Riesgo o error común | Cerca de n tau = 1 la corrección es inestable; el tiempo muerto se expresa en segundos, no microsegundos. |

### 07 Corrección de terreno — prismas DEM

Calcula la diferencia entre la placa infinita de Bouguer y la atracción exacta de prismas rectangulares del DEM proyectado, evaluada sobre cada celda. La salida es el término de terreno que se añade a la anomalía de Bouguer simple.

| Campo | Detalle |
|---|---|
| Dominio numérico | MODELO FÍSICO / GRILLA ESPACIAL |
| Ubicación | Processing > TerraWorkbench > Correcciones y anomalías gravimétricas > 07 Corrección de terreno — prismas DEM. Flujo de trabajo TerraWorkbench > 07 Corrección de terreno — prismas DEM |
| Entradas | DEM proyectado y geometría de observación (m), densidades de corteza/agua y separación del receptor. |
| Salidas | GeoTIFF: corrección de terreno que se suma a Bouguer simple (mGal). |
| Cuándo usarla | Tras preparar un DEM proyectado y densidad, calcular el término de terreno antes de ensamblar Bouguer completa. |
| Riesgo o error común | La extensión finita del DEM, separación del receptor y discretización de prismas afectan el término; un DEM recortado omite relieve lejano. |

### 08 Anomalía de Bouguer completa — terrestre

Forma la anomalía de Bouguer completa terrestre como observada - normal GRS80 + aire libre - placa Bouguer + terreno - Bullard B. Las entradas deben ser rásteres alineados.

| Campo | Detalle |
|---|---|
| Ubicación | Processing > TerraWorkbench > Correcciones y anomalías gravimétricas > 08 Anomalía de Bouguer completa — terrestre |
| Entradas | Grilla alineada de gravedad observada (mGal), elevaciones/DEM (m), densidad y ajustes de terreno/curvatura. |
| Salidas | GeoTIFF: anomalía de Bouguer completa terrestre (mGal). |
| Cuándo usarla | Tras revisar gravedad normal, aire libre, placa, terreno y curvatura, ensamblar la anomalía terrestre antes del análisis regional. |
| Riesgo o error común | Un signo errado en terreno o Bullard B sesga Bouguer completa; la cobertura incompleta del DEM sigue siendo una limitación. |

### 08 Conteos crudos — fondo de aeronave, cósmico y radón

Resta fondos explícitos de aeronave, cósmico y atmosférico/radón de las tasas crudas.

| Campo | Detalle |
|---|---|
| Dominio numérico | ESPACIAL / CELDA A CELDA |
| Ubicación | Processing > TerraWorkbench > Espectrometría de rayos gamma > 08 Conteos crudos — fondo de aeronave, cósmico y radón. Flujo de trabajo TerraWorkbench > 08 Conteos crudos — fondo de aeronave, cósmico y radón |
| Entradas | Grilla de ventana cruda (cps), fondo de aeronave y términos cósmico/radón (cps). |
| Salidas | GeoTIFF: tasa de ventana sin fondos (cps). |
| Cuándo usarla | Después de corregir tiempo muerto, retirar conteos no terrestres antes de stripping y calibración de sensibilidad. |
| Riesgo o error común | Los coeficientes de fondo deben proceder de calibración del levantamiento; una resta excesiva crea tasas terrestres negativas. |

### 09 Conteos crudos — corrección de atenuación por altura

Normaliza tasas a una altura de referencia sobre terreno mediante atenuación exponencial con el coeficiente del canal.

| Campo | Detalle |
|---|---|
| Ubicación | Processing > TerraWorkbench > Espectrometría de rayos gamma > 09 Conteos crudos — corrección de atenuación por altura |
| Entradas | Grilla de tasa (cps), altura alineada sobre terreno (m), altura de referencia (m), coeficiente de atenuación (1/m). |
| Salidas | GeoTIFF: tasa normalizada a altura de referencia (cps). |
| Cuándo usarla | Tras corregir fondos y stripping, compensar cambios de altura antes de convertir tasas en concentraciones. |
| Riesgo o error común | La altura es sobre terreno, no altitud elipsoidal; un coeficiente de atenuación errado amplifica artefactos de altura. |

### 09 Profundidad isostática del Moho de Airy

Predice la profundidad del Moho, positiva hacia abajo, sumando a la profundidad de referencia la elevación multiplicada por la densidad cortical y dividida por el contraste manto–corteza. Este modelo local de Airy usa una sola grilla de elevación con signo.

| Campo | Detalle |
|---|---|
| Dominio numérico | MODELO FÍSICO / GRILLA ESPACIAL |
| Ubicación | Processing > TerraWorkbench > Correcciones y anomalías gravimétricas > 09 Profundidad isostática del Moho de Airy. Flujo de trabajo TerraWorkbench > 09 Profundidad isostática del Moho de Airy |
| Entradas | Grilla topográfica/de basamento (m), profundidad de Moho de referencia (m), densidades de corteza y manto (kg/m³). |
| Salidas | GeoTIFF: profundidad del Moho de Airy (m). |
| Cuándo usarla | Tras definir densidades y carga regional, construir la interfaz Airy antes de calcular gravedad de raíces. |
| Riesgo o error común | Use metros y un contraste de densidad manto–corteza positivo. Este acceso carece de términos separados de carga de agua o flexión. Interprete la salida como una estimación de compensación local. |

### 10 Anomalía residual isostática de Airy

Resta de Bouguer la gravedad de raíces Airy cartesianas finitas. Las alturas de observación deben alinearse con Bouguer; el basamento regional independiente puede ser más extenso y grueso en el mismo CRS métrico.

| Campo | Detalle |
|---|---|
| Ubicación | Processing > TerraWorkbench > Correcciones y anomalías gravimétricas > 10 Anomalía residual isostática de Airy |
| Entradas | Grilla Bouguer (mGal), alturas de observación y grillas regionales de basamento/agua (m), densidades de corteza/manto/agua. |
| Salidas | GeoTIFF: residual isostático Airy de raíces finitas (mGal). |
| Cuándo usarla | Tras la reducción de Bouguer completa y un modelo Airy, revisar el soporte regional finito antes de interpretar residuales isostáticos. |
| Riesgo o error común | La extensión regional finita omite atracción de raíces externas; Bouguer y alturas de observación deben compartir referencia vertical. |

### 10 Conteos corregidos — calibración de sensibilidad

Resta el offset de calibración de la tasa corregida y divide por sensibilidad del levantamiento para obtener concentración.

| Campo | Detalle |
|---|---|
| Dominio numérico | ESPACIAL / CELDA A CELDA |
| Ubicación | Processing > TerraWorkbench > Espectrometría de rayos gamma > 10 Conteos corregidos — calibración de sensibilidad. Flujo de trabajo TerraWorkbench > 10 Conteos corregidos — calibración de sensibilidad |
| Entradas | Grilla de canal corregido (cps), offset (cps), sensibilidad (cps por % K o por ppm eU/eTh). |
| Salidas | GeoTIFF: concentración calibrada (% K o ppm eU/eTh). |
| Cuándo usarla | Tras corregir tiempo muerto, fondos, stripping y altura, convertir cps antes de productos cuantitativos K/eU/eTh. |
| Riesgo o error común | La sensibilidad corresponde a detector, canal y geometría de calibración; el valor predeterminado no certifica unidades de concentración. |

### 11 Residual isostático de Airy (FFT periódica)

Gravedad de raíces Airy por serie de Parker en un plano de observación constante. La grilla regional completa se repite periódicamente, incluida su media; no ajusta constantes ni rellena huecos.

| Campo | Detalle |
|---|---|
| Ubicación | Processing > TerraWorkbench > Correcciones y anomalías gravimétricas > 11 Residual isostático de Airy (FFT periódica) |
| Entradas | Grilla Bouguer (mGal), grillas regionales completas de basamento/agua (m), plano de observación constante y densidades Airy. |
| Salidas | GeoTIFF: residual isostático Airy periódico (mGal). |
| Cuándo usarla | Tras preparar una grilla regional Airy completa, comparar gravedad de raíces periódicas con Bouguer antes de elegir un modelo residual isostático. |
| Riesgo o error común | La repetición periódica, incluida la carga media, difiere de raíces finitas; la serie de Parker requiere comprobar convergencia. |

### 11 Ventanas crudas — stripping espectral calibrado

Resuelve el sistema de respuesta de ventanas 3×3 para retirar contaminación espectral cruzada K/U/Th.

| Campo | Detalle |
|---|---|
| Ubicación | Processing > TerraWorkbench > Espectrometría de rayos gamma > 11 Ventanas crudas — stripping espectral calibrado |
| Entradas | Tres grillas alineadas de tasas K/U/Th (cps), seis coeficientes de respuesta cruzada. |
| Salidas | Un GeoTIFF de tres bandas: tasas de ventanas K/U/Th con stripping (cps). |
| Cuándo usarla | Después de tiempo muerto y fondos, separar ventanas solapadas antes de convertir altura y sensibilidad. |
| Riesgo o error común | Una matriz mal condicionada o con orden errado amplifica ruido y mezcla canales elementales. |

### Altura STP y atenuación

Usa despeje STP equivalente para normalizar exponencialmente a la referencia calibrada.

| Campo | Detalle |
|---|---|
| Ubicación | Herramientas > Trabajo conectado del levantamiento… > Altura STP y atenuación |
| Entradas | Tasas separadas, despeje, °C y kPa opcionales y magnitudes de atenuación de cada ventana. |
| Salidas | Tasas normalizadas y despeje STP en metros. |
| Cuándo usarla | Aplica antes de calibrar con sensibilidades. |
| Riesgo o error común | Usa despeje sobre el terreno y respeta el rango de alturas y supuestos topográficos de la calibración. |

### Anomalía de Bouguer marina y costera

Reduce la anomalía de aire libre de estación a Bouguer costera simple o completa.

| Campo | Detalle |
|---|---|
| Ubicación | Processing > TerraWorkbench > Preparación de levantamientos > Anomalía de Bouguer marina y costera |
| Entradas | Anomalía de aire libre, profundidad positiva hacia abajo, altura de terreno y densidades. El modo completo añade altura del sensor y MDE combinado. |
| Salidas | Puntos de estación con anomalía y términos con signo en mGal. |
| Cuándo usarla | Reducir estaciones sobre agua y tierra en un levantamiento costero. |
| Riesgo o error común | Revisa el nivel medio del mar, el signo de batimetría y la cobertura del MDE finito. |

### Anomalía de Bouguer simple

Resta la atracción de la lámina infinita de la anomalía de aire libre.

| Campo | Detalle |
|---|---|
| Ubicación | Herramientas > Trabajo conectado del levantamiento… > Anomalía de Bouguer simple |
| Entradas | Anomalía de aire libre, altura del terreno en m y densidades de roca/agua en kg/m³. El modo costero también usa profundidad de agua positiva hacia abajo en metros. |
| Salidas | Anomalía simple y término de lámina en mGal. |
| Cuándo usarla | Revisar la reducción por densidad antes del modelado de terreno opcional. |
| Riesgo o error común | El relieve local fuerte puede dominar la reducción de lámina infinita. |

### Anomalía gravimétrica de aire libre

Resta la gravedad normal y suma el término lineal por altura referida al datum declarado.

| Campo | Detalle |
|---|---|
| Ubicación | Herramientas > Trabajo conectado del levantamiento… > Anomalía gravimétrica de aire libre |
| Entradas | Gravedad absoluta y normal en mGal, altura de observación en m y gradiente en mGal/m. |
| Salidas | Anomalía de aire libre y término de altura en mGal. |
| Cuándo usarla | Obtener la anomalía para Bouguer o cartografiar el campo de aire libre. |
| Riesgo o error común | Un datum vertical erróneo o una entrada relativa introducen sesgo. |

### Anomalía magnética — retirar campo principal IGRF-14

Evalúa IGRF-14 independientemente en cada punto válido y resta su intensidad total del campo magnético total observado. Genera componentes este, norte y positiva hacia abajo en nT, además de declinación, inclinación, intensidad total y anomalía.

| Campo | Detalle |
|---|---|
| Ubicación | Processing > TerraWorkbench > Preparación de datos de levantamiento > Anomalía magnética — retirar campo principal IGRF-14 |
| Entradas | Puntos con campo total (nT), altitud elipsoidal (m), campo de fecha calendario o fecha fija. |
| Salidas | Puntos con anomalía y campos IGRF este/norte/abajo/total (nT), inclinación y declinación (grados). |
| Cuándo usarla | Tras confirmar fecha y altitud elipsoidal del levantamiento, retirar el campo principal antes de nivelar y transformar magnetometría. |
| Riesgo o error común | IGRF modela campo principal, no variación diurna ni remanencia; fecha o datum de altura errados sesgan la anomalía. |

### Aplicar modelos de sensores UAV

Aplica modelos UAV aceptados e inmutables por grupo sensor/fecha y registra la contribución retirada de plataforma.

| Campo | Detalle |
|---|---|
| Ubicación | Herramientas > Trabajo conectado del levantamiento… > Aplicar modelos de sensores UAV |
| Entradas | Canales versionados de campo total/vectorial, tiempo, asignación sensor/fecha y referencias a modelos aceptados. |
| Salidas | Canales de campo compensado e interferencia retirada (nT), con procedencia del modelo. |
| Cuándo usarla | Tras asignar sensor y fecha y ajustar un modelo con un vuelo de calibración, o con líneas de producción si ese vuelo falta, compensar la interferencia de la aeronave antes de gradientes o nivelación. |
| Riesgo o error común | Un modelo calibrado para un sensor/fecha no se transfiere solo por nombre; grupos no cubiertos no deben heredar coeficientes ajenos. |

### Base, lag y rumbo

Aplica correcciones revisadas de base, lag con signo, rumbo y Hampel de la receta con diagnósticos alineados por fila.

| Campo | Detalle |
|---|---|
| Ubicación | Herramientas > Trabajo conectado del levantamiento… > Base, lag y rumbo |
| Entradas | Campo (nT), tiempo (s), líneas, canales de base/referencia, un lag conocido con el ensayo que lo respalda y ajustes de calibración revisados. |
| Salidas | Canales de campo corregido y correcciones lag/despike/base/rumbo/total (nT). |
| Cuándo usarla | Tras revisar reloj normalizado y calibración, corregir el canal magnético antes de retirar IGRF o nivelar según configuración. |
| Riesgo o error común | Un lag conocido se aplica a todas las filas del paso. Un rumbo no nulo requiere calibración revisada. La mejora visual no valida los coeficientes. Una base desplazada con menos de 100 nT de diferencia no genera aviso. |

### Bouguer completa con MDE

Combina lámina con signo, terreno por prismas finitos y Bullard B en estaciones terrestres y costeras.

| Campo | Detalle |
|---|---|
| Ubicación | Herramientas > Trabajo conectado del levantamiento… > Bouguer completa con MDE |
| Entradas | Canal de aire libre, estaciones y alturas, MDE local orientado al norte, densidad en kg/m³. El modo costero usa profundidad positiva hacia abajo y cotas de fondo en el MDE. |
| Salidas | Anomalía completa, lámina, terreno y curvatura en mGal, con SHA-256 del MDE. |
| Cuándo usarla | Reducir estaciones sobre agua y tierra en un levantamiento costero. |
| Riesgo o error común | La extensión finita y un datum vertical inconsistente pueden sesgar el resultado. |

### Concentraciones y tasa de dosis absorbida

Convierte cuentas corregidas a concentraciones aparentes y tasas de dosis absorbida.

| Campo | Detalle |
|---|---|
| Ubicación | Herramientas > Trabajo conectado del levantamiento… > Concentraciones y tasa de dosis absorbida |
| Entradas | Tasas corregidas a la referencia de calibración y sensibilidades del detector. |
| Salidas | K en %, eU y eTh en ppm y dosis absorbida en nGy/h. |
| Cuándo usarla | Reduce las tasas corregidas antes de calcular razones o grillas. |
| Riesgo o error común | Introduce sensibilidades para el detector a la misma altura de referencia. |

### Corrección de gravedad móvil — deriva, campo de marea y Eötvös

Resta deriva lineal y marea suministrada o terrestre Longman 1959 y aplica el término Eötvös elegido.

| Campo | Detalle |
|---|---|
| Ubicación | Processing > TerraWorkbench > Preparación de datos de levantamiento > Corrección de gravedad móvil — deriva, campo de marea y Eötvös |
| Entradas | Puntos ordenados (mGal y segundos), líneas, fuente de marea, tasa de deriva y signo Eötvös. Longman usa un origen ISO 8601 con zona, altura de observación y factor de amplitud. |
| Salidas | Puntos con gravedad móvil corregida y diagnósticos de corrección (mGal). |
| Cuándo usarla | Tras revisar posición y tiempo, corrige los términos instrumentales y de marea antes de reducir e interpolar gravedad. |
| Riesgo o error común | La contribución de marea comparte el signo hacia abajo de la gravedad observada. Revisa el desfase horario y la convención Eötvös. |

### Corrección de levantamiento radiométrico — ventanas crudas a K/eU/eTh

Aplica corrección por tiempo muerto usando el conteo total, sustracción explícita del fondo por ventana, stripping espectral 3x3 calibrado, normalización opcional por altura sobre el terreno y conversión por sensibilidad antes de interpolar. Conserva los campos originales y añade cps corregidos, K (%), eU (ppm), eTh (ppm), dosis y una bandera de validez.

| Campo | Detalle |
|---|---|
| Ubicación | Processing > TerraWorkbench > Espectrometría de rayos gamma > Corrección de levantamiento radiométrico — ventanas crudas a K/eU/eTh |
| Entradas | Puntos con tasas K/U/Th y total (cps), altura (m), tiempo muerto (s), fondos, matriz de respuesta, atenuación y sensibilidades. |
| Salidas | Puntos con cps corregidos, K (%), eU/eTh (ppm), dosis (nGy/h) y bandera de validez; campos crudos conservados. |
| Cuándo usarla | Tras revisar ventanas crudas y altura sobre terreno, ejecutar la cadena calibrada antes de grillar concentraciones. |
| Riesgo o error común | Usar conteos de una ventana para tiempo muerto total o repetir correcciones sobre concentraciones calibradas sesga todos los canales. |

### Corrección de lámina de Bouguer (Bullard A)

Calcula el efecto gravitatorio de la topografía mediante la aproximación de placa infinita de Bouguer implementada por Harmonica. Las alturas de entrada deben ser geométricas y estar en metros; la salida está en mGal.

| Campo | Detalle |
|---|---|
| Dominio numérico | MODELO FÍSICO / GRILLA ESPACIAL |
| Ubicación | Processing > TerraWorkbench > Correcciones y anomalías gravimétricas > Corrección de lámina de Bouguer (Bullard A). Flujo de trabajo TerraWorkbench > Corrección de lámina de Bouguer (Bullard A) |
| Entradas | Ráster de altura geométrica (m), densidades de corteza y agua (kg/m³). |
| Salidas | GeoTIFF: atracción de la placa de Bouguer (mGal). |
| Cuándo usarla | Después de la reducción de aire libre, calcular la placa antes de restarla para Bouguer simple. |
| Riesgo o error común | La placa infinita ignora relieve local; densidad y convención de altura terrestre o acuática controlan signo y magnitud. |

### Corrección de líneas magnéticas — base, lag, rumbo y despike

Corrige líneas magnéticas ordenadas antes de nivelar cruces e interpolar. Un lag con signo muestrea la entrada en tiempo + lag; la variación de la estación base se interpola solo dentro de su cobertura temporal; el rumbo usa coeficientes explícitos de coseno/seno; el despike Hampel conserva el campo crudo.

| Campo | Detalle |
|---|---|
| Ubicación | Processing > TerraWorkbench > Preparación de datos de levantamiento > Corrección de líneas magnéticas — base, lag, rumbo y despike |
| Entradas | Puntos ordenados por línea con campo (nT), tiempo (s), tiempo/campo de base, lag con signo, coeficientes de rumbo y ajustes Hampel. |
| Salidas | Puntos con campo crudo, canal magnético corregido y diagnósticos por componente (nT). |
| Cuándo usarla | Después del QC de vuelo/base y de estimar lag, corregir efectos de adquisición magnética antes de nivelar cruces. |
| Riesgo o error común | El lag con signo muestrea tiempo más lag, mientras el estimador informa tiempo corregido como tiempo menos lag; la base exige relojes solapados. |

### Despike radiométrico — mediana/MAD local

Sustituye valores atípicos por la mediana local según la desviación absoluta mediana en una ventana cuadrada con bordes reflejados. Los huecos se rellenan temporalmente con la mediana global para calcular las estadísticas y se enmascaran en la salida.

| Campo | Detalle |
|---|---|
| Dominio numérico | ESPACIAL / VENTANA LOCAL |
| Ubicación | Processing > TerraWorkbench > Espectrometría de rayos gamma > Despike radiométrico — mediana/MAD local. Flujo de trabajo TerraWorkbench > Despike radiométrico — mediana/MAD local |
| Entradas | Grilla radiométrica (unidades del canal), radio de vecindad (celdas), umbral en sigmas MAD. |
| Salidas | GeoTIFF: canal radiométrico sin picos en unidades de entrada. |
| Cuándo usarla | Tras marcar picos en QC radiométrico, probar despike antes de cocientes y realces de cambios locales. |
| Riesgo o error común | Un blanco radiométrico real compacto puede cumplir la regla de atípico; comparar celdas reemplazadas con el original. |

### Estimar densidad de Bouguer

Ajusta un intercepto y densidad de lámina Parasnis por mínimos cuadrados ponderados.

| Campo | Detalle |
|---|---|
| Ubicación | Herramientas > Trabajo conectado del levantamiento… > Estimar densidad de Bouguer |
| Entradas | Anomalía de aire libre, altura de terreno no negativa e incertidumbre de gravedad. |
| Salidas | Densidad y desviación condicional (kg/m³), y residuo en mGal. |
| Cuándo usarla | Comparar una densidad de reducción de prueba con varias alturas. |
| Riesgo o error común | La geología correlacionada con el relieve puede sesgar la densidad. |

### Fondo de aeronave y cósmico

Resta el intercepto de aeronave y la respuesta calibrada a la ventana cósmica.

| Campo | Detalle |
|---|---|
| Ubicación | Herramientas > Trabajo conectado del levantamiento… > Fondo de aeronave y cósmico |
| Entradas | Ventanas corregidas por tiempo vivo, monitor cósmico y fondos y pendientes de cada canal. |
| Salidas | Tasas elementales, de conteo total y ascendentes con fondo retirado según selección. |
| Cuándo usarla | Ejecuta antes de aislar la respuesta al radón atmosférico. |
| Riesgo o error común | Conserva el orden de adquisición de las líneas y fija un salto de reloj adecuado para Hann. |

### Gradiente de sensores sincronizados

Calcula la diferencia finita con signo (B - A) dividida por separación de sensores en dirección A→B, en filas A sincronizadas sin emparejar fechas distintas.

| Campo | Detalle |
|---|---|
| Ubicación | Herramientas > Trabajo conectado del levantamiento… > Gradiente de sensores sincronizados |
| Entradas | Campo de sensores (nT), identificadores, tiempo sincronizado (s), x/y/altura (m), SRC métrico y base mínima. |
| Salidas | Canal gradiente (nT/m) y separación de sensores (m), alineados a filas del sensor A. |
| Cuándo usarla | Tras alinear relojes de sensores y compensar plataforma, derivar gradiente de base medida antes de interpretar cambios magnéticos pequeños. |
| Riesgo o error común | Invertir orden de sensores invierte signo del gradiente; una base corta o incierta amplifica errores de posición y campo. |

### Gravedad normal (GRS80)

Calcula el campo normal de Somigliana sobre el elipsoide GRS80 a partir de la latitud geodésica.

| Campo | Detalle |
|---|---|
| Ubicación | Herramientas > Trabajo conectado del levantamiento… > Gravedad normal (GRS80) |
| Entradas | X e Y del levantamiento con el SRC declarado. |
| Salidas | Canal de gravedad normal en mGal. |
| Cuándo usarla | Preparar el campo de referencia antes de reducir gravedad absoluta. |
| Riesgo o error común | Un SRC erróneo produce un sesgo dependiente de la latitud. |

### Gravímetro, deriva, marea y Eötvös

Resta marea suministrada o Longman 1959 y corrige deriva. Ajusta una red multibase anclada para circuitos estacionarios o aplica Eötvös con signo en líneas móviles.

| Campo | Detalle |
|---|---|
| Ubicación | Herramientas > Trabajo conectado del levantamiento… > Gravímetro, deriva, marea y Eötvös |
| Entradas | Lecturas calibradas y segundos. Elige fuente de marea y modo de deriva. La red usa estaciones, circuitos, bases fijas y errores de lectura. |
| Salidas | Gravedad corregida y canales de corrección, más residuos, marcas de atípicos y errores estándar de estación para una red. |
| Cuándo usarla | Preparar las observaciones antes de reducir a aire libre. |
| Riesgo o error común | Las repeticiones de una base abarcan el levantamiento. La red multibase requiere suficientes repeticiones y tiempos para determinar cada pendiente. |

### Radón atmosférico

Retira el aporte atmosférico de radón estimado en la ventana U descendente.

| Campo | Detalle |
|---|---|
| Ubicación | Herramientas > Trabajo conectado del levantamiento… > Radón atmosférico |
| Entradas | Tasas con fondo corregido y proxy suministrado o ventana U ascendente calibrada con términos de contribución del terreno. |
| Salidas | Tasas sin aporte de radón y proxy de radón en U descendente en cps. |
| Cuándo usarla | Aplica antes de resolver el solapamiento Compton entre ventanas. |
| Riesgo o error común | Elige longitudes de filtro y constantes del detector y revisa los residuos. |

### Razones de radioelementos

Calcula eU/eTh, eU/K y eTh/K con denominadores locales o muestras acumuladas.

| Campo | Detalle |
|---|---|
| Ubicación | Herramientas > Trabajo conectado del levantamiento… > Razones de radioelementos |
| Entradas | K, eU y eTh calibrados, umbrales y líneas para acumular. Define umbrales por elemento y muestra en ambos modos. |
| Salidas | Tres canales de razones y cantidad de muestras de ventana opcional. |
| Cuándo usarla | Compara proporciones de radioelementos con soporte suficiente. |
| Riesgo o error común | Los denominadores bajos o huecos reducen el soporte. Revisa qué umbrales se alcanzaron. |

### Retirar IGRF por fecha

Evalúa IGRF por fecha en posición y altura de cada fila válida y resta intensidad del campo principal en la receta.

| Campo | Detalle |
|---|---|
| Ubicación | Herramientas > Trabajo conectado del levantamiento… > Retirar IGRF por fecha |
| Entradas | Campo total (nT), x/y con SRC, altura elipsoidal (m), enlaces y ajustes de fecha. |
| Salidas | Canales de anomalía e intensidad principal retirada (nT), con procedencia de fecha/modelo. |
| Cuándo usarla | Tras revisar reloj/fecha y altitud, formar la anomalía magnética antes de nivelar y grillar en la receta. |
| Riesgo o error común | Una fecha fija puede representar mal levantamientos multifecha; la referencia de altura debe coincidir con los supuestos de entrada IGRF. |

### Retirar picos del sensor

Detecta picos instrumentales cortos con la cuarta diferencia. Un segundo sensor de la misma plataforma cancela casi toda la geología y guía la reparación.

| Campo | Detalle |
|---|---|
| Ubicación | Herramientas > Trabajo conectado del levantamiento… > Retirar picos del sensor |
| Entradas | Campo crudo (nT), segundo sensor opcional (nT), tiempo (s), líneas, cuarta diferencia mínima (nT), razón al nivel local, evento más largo (muestras) y hueco del reloj (s). |
| Salidas | Campo limpio y componente retirado (nT), y banderas: 1 reparada, 2 por revisar. |
| Cuándo usarla | Tras el QC de vuelo y antes de compensar, una vez por sensor sobre el canal crudo. |
| Riesgo o error común | Con un solo sensor, las anomalías someras y angostas se parecen a picos. Los escalones, eventos largos y extremos de línea conservan su valor y requieren revisión en el perfil. |

### Separación Compton

Resuelve la matriz calibrada de respuesta K/U/Th con gradientes de altura opcionales.

| Campo | Detalle |
|---|---|
| Ubicación | Herramientas > Trabajo conectado del levantamiento… > Separación Compton |
| Entradas | Ventanas con fondo corregido, coeficientes de plataformas de calibración y despeje sobre terreno opcional. |
| Salidas | Tasas separadas de K, U y Th en cps. |
| Cuándo usarla | Ejecuta antes de la atenuación exponencial y conversión a concentración. |
| Riesgo o error común | Verifica el sentido de los coeficientes y su condicionamiento. Los gradientes se expresan por metro. |

### Tiempo vivo / tiempo muerto

Normaliza las tasas seleccionadas al tiempo vivo de adquisición.

| Campo | Detalle |
|---|---|
| Ubicación | Herramientas > Trabajo conectado del levantamiento… > Tiempo vivo / tiempo muerto |
| Entradas | Tasas normalizadas al intervalo y tiempo vivo medido, o tasa total del detector y tiempo muerto en segundos. |
| Salidas | Tasas corregidas por tiempo vivo en cps. |
| Cuándo usarla | Ejecuta antes de estimar fondos instrumentales y atmosféricos. |
| Riesgo o error común | Usa un modelo de corrección y comprueba la convención de tasa total del detector. |

## 4. Nivelación y micronivelación

![Nivelación y micronivelación](../images/es-stage-04.png)

### Control de cruces y nivelación con líneas de amarre

Encuentra cruces entre líneas de vuelo y amarre, interpola observaciones, rechaza atípicos con MAD robusto y resuelve correcciones constantes, lineales o cuadráticas amortiguadas de media cero para cada línea conectada. Las posiciones polinómicas se normalizan por línea y el amortiguamiento limita oscilaciones no sustentadas en sus extremos.

| Campo | Detalle |
|---|---|
| Ubicación | Processing > TerraWorkbench > Preparación de datos de levantamiento > Control de cruces y nivelación con líneas de amarre |
| Entradas | Puntos ordenados, canal de campo (U), identificadores de línea/tipo, etiquetas de amarre, umbral MAD y orden de corrección 0–2. |
| Salidas | Puntos nivelados (U), puntos QC de cruces y tabla de correcciones por línea. |
| Cuándo usarla | Tras las correcciones físicas, usar cruces de vuelo y amarre para reducir offsets de línea antes de grillar y micronivelar residuos. |
| Riesgo o error común | Las redes de cruces desconectadas carecen de datum común; ajustes de orden alto pueden curvar extremos poco controlados pese al amortiguamiento. |

### Micronivelación direccional

En Trabajo conectado del levantamiento, revise la corrección máxima en unidades del campo y el ancho gaussiano a media altura del suavizado longitudinal de cada línea. El tope automático usa el percentil 75 del valor absoluto de las medianas de corrugación por línea y queda limitado por el RMS de los cruces aceptados cuando existe. El ancho propuesto es dos veces el espaciado de vuelo, con 500 m cuando falta el espaciado. La herramienta de raster usa el percentil 75 de la corrugación absoluta del raster y admite un RMS de cruces opcional. Revise el porcentaje topado antes de suavizar, la energía cuadrática media retirada en unidades del campo al cuadrado y el aviso si el pico supera el RMS de cruces.

| Campo | Detalle |
|---|---|
| Ubicación | Processing > TerraWorkbench > Preparación de datos de levantamiento > Micronivelación direccional |
| Entradas | Grilla preliminar de campo (U), azimut de vuelo, longitud transversal máxima y longitudinal mínima. |
| Salidas | GeoTIFF: campo micronivelado y corrugación estimada (U). |
| Cuándo usarla | Después de nivelar cruces y obtener una grilla preliminar, retirar bandas residuales de adquisición antes de los mapas finales de derivadas. |
| Riesgo o error común | La micronivelación puede borrar geología paralela al vuelo; revisar la grilla de corrección guardada frente a controles independientes. |

### Micronivelación direccional

Retira corrugación direccional de una grilla previa de receta y resta la corrección muestreada de los valores puntuales originales. En Trabajo conectado del levantamiento, revise la corrección máxima en unidades del campo y el ancho gaussiano a media altura del suavizado longitudinal de cada línea. El tope automático usa el percentil 75 del valor absoluto de las medianas de corrugación por línea y queda limitado por el RMS de los cruces aceptados cuando existe. El ancho propuesto es dos veces el espaciado de vuelo, con 500 m cuando falta el espaciado. La herramienta de raster usa el percentil 75 de la corrugación absoluta del raster y admite un RMS de cruces opcional. Revise el porcentaje topado antes de suavizar, la energía cuadrática media retirada en unidades del campo al cuadrado y el aviso si el pico supera el RMS de cruces.

| Campo | Detalle |
|---|---|
| Ubicación | Herramientas > Trabajo conectado del levantamiento… > Micronivelación direccional |
| Entradas | Grilla magnética previa (nT), x/y (m), azimut de vuelo y ajustes de longitudes direccionales. |
| Salidas | Grilla micronivelada; canales alineados de valor y componente retirada (nT). Comparar RMS de corrección, RMS de cruces y amplitud P95–P05 del campo. |
| Cuándo usarla | Tras nivelar con controles aceptados y grillar preliminarmente, retirar bandas residuales antes de filtros magnéticos finales. |
| Riesgo o error común | Un residual pequeño por fila no prueba micronivelación segura; revisar geología paralela al vuelo en la grilla retirada. |

### Nivelar con controles aceptados

Ajuste robusto de constantes y opción de nivelación magnética variable ponderada por incertidumbre y validada con controles completos.

| Campo | Detalle |
|---|---|
| Ubicación | Herramientas > Trabajo conectado del levantamiento… > Nivelar con controles aceptados |
| Entradas | Campo corregido en nT, coordenadas proyectadas en metros, líneas y máscara aceptada. El modo variable requiere cota de observación en metros con un datum común. |
| Salidas | Campo nivelado, corrección por punto, cruces fiables, incertidumbre, corrección máxima y decisión de validación. La tabla de cruces incluye gradiente local, diferencia de altura y revisión relativa al levantamiento. |
| Cuándo usarla | Tras corregir magnetometría y aceptar controles, reducir desajustes de cruces antes del grillado conectado. |
| Riesgo o error común | Las filas sin restricción quedan nulas, no cero implícito; tramos de navegación inferidos no constituyen controles aceptados. |

## 5. Grillado

![Grillado](../images/es-stage-05.png)

### Interpolación de grilla sinc con ventana (Lanczos)

Remuestrea una grilla regular mediante un núcleo de interpolación sin(x)/x con ventana.

| Campo | Detalle |
|---|---|
| Dominio numérico | ESPACIAL / INTERPOLACIÓN |
| Ubicación | Processing > TerraWorkbench > Preparación de datos de levantamiento > Interpolación de grilla sinc con ventana (Lanczos). Flujo de trabajo TerraWorkbench > Interpolación de grilla sinc con ventana (Lanczos) |
| Entradas | Ráster regular proyectado orientado al norte (U), factores enteros de expansión X/Y y soporte Lanczos en lóbulos. |
| Salidas | GeoTIFF en una malla más fina con los mismos centros extremos y unidad de campo U. Cada espaciado de salida es el de entrada dividido por el factor de expansión respectivo. |
| Cuándo usarla | Después de elegir una malla común de comparación, remuestrear un producto grillado antes de superponerlo u operar grillas. |
| Riesgo o error común | La interpolación sinc puede oscilar cerca de saltos abruptos y no añade información espacial independiente. |

### Interpolar puntos de levantamiento a GeoTIFF

El método bidireccional interpola linealmente a lo largo de cada perfil. Las ejecuciones bidireccionales nuevas usan por defecto el cúbico natural entre perfiles, con cuatro intervalos de trabajo por celda de salida y remuestreo cúbico a los ejes del SRC. Une tramos de vuelo casi colineales y mantiene los límites de huecos y de cobertura. Para reproducir los ajustes históricos, seleccione lineal o PCHIP con una subdivisión. Puede dejar que se estime el azimut o introducir uno medido respecto al norte de grilla. La tendencia opcional ajusta un plano, interpola los residuos y repone el plano.

| Campo | Detalle |
|---|---|
| Ubicación | Processing > TerraWorkbench > Preparación de datos de levantamiento > Interpolar puntos de levantamiento a GeoTIFF |
| Entradas | Puntos con canal numérico (U), SRC proyectado, tamaño de celda, método y ajustes de cobertura/huecos. |
| Salidas | GeoTIFF: campo interpolado del levantamiento (U), con máscara de cobertura declarada. |
| Cuándo usarla | Tras corregir y nivelar, elegir una celda sustentada por separación de líneas y muestras antes de filtrar la grilla. |
| Riesgo o error común | Celdas finas no aumentan resolución medida; interpolación ilimitada puede llenar zonas no levantadas que luego parecen datos FFT válidos. |

### Interpolar todo el levantamiento

Interpola el canal elegido del levantamiento en una malla métrica regular y publica grillas y valores muestreados por fila. Las ejecuciones bidireccionales nuevas usan un spline cúbico natural con cuatro subdivisiones por celda.

| Campo | Detalle |
|---|---|
| Ubicación | Herramientas > Trabajo conectado del levantamiento… > Interpolar todo el levantamiento |
| Entradas | Campo versionado (U), x/y (m), SRC métrico, espaciado y ajustes de interpolación/cobertura. El filtro opcional en línea requiere identificadores de línea, tiempo de adquisición en segundos y un ancho impar en muestras. |
| Salidas | Grilla GeoTIFF, artefacto interno y campo interpolado alineado por fila (U). |
| Cuándo usarla | Tras corregir y nivelar en la receta, grillar el campo aceptado antes de micronivelar o filtrar grillas. |
| Riesgo o error común | La receta usa cobertura declarada y selección opcional de sensor; espaciado fino no recupera geología no muestreada. |

## 6. Filtrado y realce

![Filtrado y realce](../images/es-stage-06.png)

### 1VD — Primera derivada vertical

Deriva la campo potencial respecto a la altura positiva hacia arriba mediante multiplicación de Fourier, con orden de derivación 1.

| Campo | Detalle |
|---|---|
| Dominio numérico | FRECUENCIA / FOURIER |
| Ubicación | Processing > TerraWorkbench > Derivadas y realce de bordes > 1VD — Primera derivada vertical. Flujo de trabajo TerraWorkbench > 1VD — Primera derivada vertical |
| Entradas | Grilla regular proyectada de campo potencial (U); espaciado en metros. |
| Salidas | GeoTIFF en unidades de entrada por unidad de longitud del SRC (por ejemplo, nT/m o mGal/m). |
| Cuándo usarla | Tras grillar, examinar cambios de campo potencial en altura positiva hacia arriba antes de combinar gradientes o trazar contactos. |
| Riesgo o error común | El orden 1 amplifica longitudes de onda cortas de campo potencial; la altura positiva hacia arriba sigue la grilla y deben revisarse las derivadas de borde. |

### 2VD — Segunda derivada vertical

Deriva la campo potencial respecto a la altura positiva hacia arriba mediante multiplicación de Fourier, con orden de derivación 2.

| Campo | Detalle |
|---|---|
| Dominio numérico | FRECUENCIA / FOURIER |
| Ubicación | Processing > TerraWorkbench > Derivadas y realce de bordes > 2VD — Segunda derivada vertical. Flujo de trabajo TerraWorkbench > 2VD — Segunda derivada vertical |
| Entradas | Grilla regular proyectada de campo potencial (U); espaciado en metros. |
| Salidas | GeoTIFF en unidades de entrada por unidad de longitud del SRC al cuadrado (por ejemplo, nT/m² o mGal/m²). |
| Cuándo usarla | Tras grillar, examinar cambios de campo potencial en altura positiva hacia arriba antes de combinar gradientes o trazar contactos. |
| Riesgo o error común | El orden 2 amplifica longitudes de onda cortas de campo potencial; la altura positiva hacia arriba sigue la grilla y deben revisarse las derivadas de borde. |

### AGC — Control automático de ganancia (RMS local)

Reescala cada celda por RMS global dividido por RMS local, con piso RMS y ganancia máxima; no retira la media.

| Campo | Detalle |
|---|---|
| Dominio numérico | ESPACIAL / VENTANA LOCAL |
| Ubicación | Processing > TerraWorkbench > Estadística local y ganancia > AGC — Control automático de ganancia (RMS local). Flujo de trabajo TerraWorkbench > AGC — Control automático de ganancia (RMS local) |
| Entradas | Grilla de campo (U), ventana cuadrada en píxeles, piso RMS y límite de ganancia. |
| Salidas | GeoTIFF: campo con ganancia local (U nominales, amplitudes reescaladas). |
| Cuándo usarla | Después de conservar una grilla cuantitativa, realzar anomalías locales débiles para trazado visual y comparar con los datos sin escalar. |
| Riesgo o error común | AGC destruye amplitudes relativas entre regiones; su salida no debe usarse como dato calibrado de inversión. |

### Butterworth de paso alto

Atenúa longitudes de onda mayores que el corte con una respuesta Butterworth radial de orden n.

| Campo | Detalle |
|---|---|
| Dominio numérico | FRECUENCIA / FOURIER |
| Ubicación | Processing > TerraWorkbench > Filtros de longitud de onda > Butterworth de paso alto. Flujo de trabajo TerraWorkbench > Butterworth de paso alto |
| Entradas | Grilla de campo completa, regular y proyectada (U); longitudes de corte en unidades de la grilla y orden n. |
| Salidas | GeoTIFF: campo con Butterworth pasaaltos, mismas unidades U. |
| Cuándo usarla | Retirar variación regional amplia tras grillar y antes de examinar anomalías someras. |
| Riesgo o error común | Las longitudes cortas conservadas incluyen ruido de adquisición; una transición más abrupta no distingue ruido de geología. |

### Butterworth de paso bajo

Atenúa longitudes de onda menores que el corte mediante una transición Butterworth radial suave de orden n.

| Campo | Detalle |
|---|---|
| Dominio numérico | FRECUENCIA / FOURIER |
| Ubicación | Processing > TerraWorkbench > Filtros de longitud de onda > Butterworth de paso bajo. Flujo de trabajo TerraWorkbench > Butterworth de paso bajo |
| Entradas | Grilla de campo completa, regular y proyectada (U); longitudes de corte en unidades de la grilla y orden n. |
| Salidas | GeoTIFF: campo con Butterworth pasabajos, mismas unidades U. |
| Cuándo usarla | Estimar un regional suavizado tras grillar y antes de obtener un residual por resta. |
| Riesgo o error común | El suavizado también retira anomalías reales estrechas; el corte es una longitud espacial, no una profundidad de fuente. |

### Butterworth de paso de banda

Multiplica respuestas Butterworth pasaaltos y pasabajos para conservar longitudes de onda entre dos cortes; el orden n controla la pendiente de transición.

| Campo | Detalle |
|---|---|
| Dominio numérico | FRECUENCIA / FOURIER |
| Ubicación | Processing > TerraWorkbench > Filtros de longitud de onda > Butterworth de paso de banda. Flujo de trabajo TerraWorkbench > Butterworth de paso de banda |
| Entradas | Grilla de campo completa, regular y proyectada (U); longitudes de corte en unidades de la grilla y orden n. |
| Salidas | GeoTIFF: campo con Butterworth pasabanda, mismas unidades U. |
| Cuándo usarla | Aislar una escala intermedia de anomalías después del grillado y antes de comparar mapas de contactos. |
| Riesgo o error común | Invertir los cortes de longitud de onda o aumentar demasiado el orden deforma la banda buscada. |

### Butterworth de rechazo de banda (notch)

Complementa el pasabanda Butterworth para suprimir un anillo de frecuencias espaciales.

| Campo | Detalle |
|---|---|
| Dominio numérico | FRECUENCIA / FOURIER |
| Ubicación | Processing > TerraWorkbench > Filtros de longitud de onda > Butterworth de rechazo de banda (notch). Flujo de trabajo TerraWorkbench > Butterworth de rechazo de banda (notch) |
| Entradas | Grilla de campo completa, regular y proyectada (U); longitudes de corte en unidades de la grilla y orden n. |
| Salidas | GeoTIFF: campo con rechazo Butterworth, mismas unidades U. |
| Cuándo usarla | Después de revisar el espectro, rechazar una banda conocida antes de interpretar las anomalías restantes. |
| Riesgo o error común | El rechazo radial elimina señal geológica de las mismas longitudes en todas las orientaciones. |

### Conectar worms GRAV/MAG por altura

Vincula lineamientos en alturas de continuación adyacentes declaradas y marca candidatos múltiples o cruzados.

| Campo | Detalle |
|---|---|
| Ubicación | Processing > TerraWorkbench > Estructura de potenciales > Conectar worms GRAV/MAG por altura |
| Entradas | Capa de líneas en un CRS proyectado en metros, campo y marco de altura, lista completa de niveles y tolerancias. |
| Salidas | GeoPackage con líneas, candidatos y auditoría. Z guarda la altura de continuación. |
| Cuándo usarla | Revisa bordes GRAV o MAG multiescala de MIRAGE y comprueba qué asociaciones persisten. |
| Riesgo o error común | Declara los niveles vacíos para impedir asociaciones a través de escalas sin observaciones. |

### Continuación descendente — estabilizada

Continúa un campo potencial hacia abajo mediante ganancia espectral exponencial limitada y un estabilizador Butterworth pasabajos.

| Campo | Detalle |
|---|---|
| Dominio numérico | FRECUENCIA / FOURIER |
| Ubicación | Processing > TerraWorkbench > Continuación de campos > Continuación descendente — estabilizada. Flujo de trabajo TerraWorkbench > Continuación descendente — estabilizada |
| Entradas | Grilla de campo completa y proyectada (U); distancia descendente, longitud de corte, orden y ganancia máxima. |
| Salidas | GeoTIFF: campo continuado hacia abajo con estabilización (U). |
| Cuándo usarla | Tras evaluar ruido y grillar, probar un descenso pequeño antes de comparar bordes de fuentes someras. |
| Riesgo o error común | La continuación descendente amplifica el ruido exponencialmente; el límite de ganancia y el pasabajos modifican la solución ideal y no recuperan señal ausente. |

### Coseno direccional — paso

Da paso a estructuras del rumbo geológico elegido mediante un coseno elevado a una potencia alrededor de la dirección normal de Fourier.

| Campo | Detalle |
|---|---|
| Dominio numérico | FRECUENCIA / FOURIER |
| Ubicación | Processing > TerraWorkbench > Filtros direccionales > Coseno direccional — paso. Flujo de trabajo TerraWorkbench > Coseno direccional — paso |
| Entradas | Grilla de campo completa y proyectada (U), azimut en grados y potencia del coseno. |
| Salidas | GeoTIFF: campo con paso direccional (U). |
| Cuándo usarla | Tras grillar y revisar el espectro, realzar una orientación antes de comparar lineamientos. |
| Riesgo o error común | La dirección de Fourier es normal a las bandas espaciales; el paso direccional puede ocultar estructuras cruzadas. |

### Coseno direccional — rechazo

Rechaza estructuras del rumbo geológico elegido mediante el complemento de un coseno elevado a una potencia alrededor de la dirección normal de Fourier.

| Campo | Detalle |
|---|---|
| Dominio numérico | FRECUENCIA / FOURIER |
| Ubicación | Processing > TerraWorkbench > Filtros direccionales > Coseno direccional — rechazo. Flujo de trabajo TerraWorkbench > Coseno direccional — rechazo |
| Entradas | Grilla de campo completa y proyectada (U), azimut en grados y potencia del coseno. |
| Salidas | GeoTIFF: campo con rechazo direccional (U). |
| Cuándo usarla | Tras grillar y revisar el espectro, suprimir un artefacto direccional conocido antes de revisar estructuras residuales. |
| Riesgo o error común | La dirección de Fourier es normal a las bandas espaciales; el rechazo direccional puede borrar estructuras reales de la orientación rechazada. |

### DX — Derivada al este (diferencias finitas)

Deriva el campo potencial respecto a la coordenada este mediante diferencias finitas, con orden de derivación n.

| Campo | Detalle |
|---|---|
| Dominio numérico | ESPACIAL / DIFERENCIA FINITA |
| Ubicación | Processing > TerraWorkbench > Derivadas y realce de bordes > DX — Derivada al este (diferencias finitas). Flujo de trabajo TerraWorkbench > DX — Derivada al este (diferencias finitas) |
| Entradas | Grilla regular proyectada de campo potencial (U); espaciado en metros; orden de derivación n. |
| Salidas | GeoTIFF en unidades de entrada divididas por la unidad de longitud del SRC elevada a ORDER (primer orden: nT/m o mGal/m). |
| Cuándo usarla | Tras grillar, examinar cambios de campo potencial en coordenada este antes de combinar gradientes o trazar contactos. |
| Riesgo o error común | El orden n amplifica longitudes de onda cortas de campo potencial; la coordenada este sigue la grilla y deben revisarse las derivadas de borde. |

### DY — Derivada al norte (diferencias finitas)

Deriva el campo potencial respecto a la coordenada norte mediante diferencias finitas, con orden de derivación n.

| Campo | Detalle |
|---|---|
| Dominio numérico | ESPACIAL / DIFERENCIA FINITA |
| Ubicación | Processing > TerraWorkbench > Derivadas y realce de bordes > DY — Derivada al norte (diferencias finitas). Flujo de trabajo TerraWorkbench > DY — Derivada al norte (diferencias finitas) |
| Entradas | Grilla regular proyectada de campo potencial (U); espaciado en metros; orden de derivación n. |
| Salidas | GeoTIFF en unidades de entrada divididas por la unidad de longitud del SRC elevada a ORDER (primer orden: nT/m o mGal/m). |
| Cuándo usarla | Tras grillar, examinar cambios de campo potencial en coordenada norte antes de combinar gradientes o trazar contactos. |
| Riesgo o error común | El orden n amplifica longitudes de onda cortas de campo potencial; la coordenada norte sigue la grilla y deben revisarse las derivadas de borde. |

### Decorrugación (bandas de líneas de vuelo)

Combina un pasaaltos Butterworth y un rechazo angular cosenoidal alrededor de la normal al vuelo para suprimir longitudes transversales cortas.

| Campo | Detalle |
|---|---|
| Dominio numérico | FRECUENCIA / FOURIER |
| Ubicación | Processing > TerraWorkbench > Filtros direccionales > Decorrugación (bandas de líneas de vuelo). Flujo de trabajo TerraWorkbench > Decorrugación (bandas de líneas de vuelo) |
| Entradas | Grilla de campo completa (U), azimut de vuelo, longitud de corte, orden Butterworth y semiancho angular. |
| Salidas | GeoTIFF: campo decorrugado (U). |
| Cuándo usarla | Tras nivelar líneas y obtener una grilla preliminar, atenuar corrugación paralela al vuelo antes de cartografiar contactos. |
| Riesgo o error común | La decorrugación puede retirar geología paralela a las líneas; comparar la componente eliminada y comprobar el azimut desde norte de grilla. |

### Derivada horizontal direccional

Proyecta las derivadas horizontales magnéticas sobre el azimut a como dx sen(a) + dy cos(a).

| Campo | Detalle |
|---|---|
| Dominio numérico | ESPACIAL / DIFERENCIA FINITA |
| Ubicación | Processing > TerraWorkbench > Derivadas y realce de bordes > Derivada horizontal direccional. Flujo de trabajo TerraWorkbench > Derivada horizontal direccional |
| Entradas | Grilla de campo potencial (U), espaciado métrico y azimut (grados). |
| Salidas | GeoTIFF en unidades de entrada por unidad de longitud del SRC (por ejemplo, nT/m o mGal/m). |
| Cuándo usarla | Tras grillar magnetometría, probar cambios transversales a un rumbo estructural antes de cartografiar lineamientos. |
| Riesgo o error común | El azimut es horario desde el norte de grilla; elegir una dirección paralela al contacto puede ocultarlo. |

### Derivada vertical, positiva hacia arriba (FFT configurable)

Multiplica el espectro del campo potencial por (-k)^n para calcular explícitamente la derivada vertical positiva hacia arriba.

| Campo | Detalle |
|---|---|
| Dominio numérico | FRECUENCIA / FOURIER |
| Ubicación | Processing > TerraWorkbench > Derivadas y realce de bordes > Derivada vertical, positiva hacia arriba (FFT configurable). Flujo de trabajo TerraWorkbench > Derivada vertical, positiva hacia arriba (FFT configurable) |
| Entradas | Grilla regular proyectada de campo potencial (U); espaciado en metros; orden de derivación n. |
| Salidas | GeoTIFF: derivada de campo potencial respecto a altura positiva hacia arriba, U/m^n. Si los ejes del SRC usan otra unidad de longitud, sustituya el metro por esa unidad en la derivada o integral. |
| Cuándo usarla | Tras grillar, examinar cambios de campo potencial en altura positiva hacia arriba antes de combinar gradientes o trazar contactos. |
| Riesgo o error común | El orden n amplifica longitudes de onda cortas de campo potencial; la altura positiva hacia arriba sigue la grilla y deben revisarse las derivadas de borde. |

### Derivada — Este (FFT)

Deriva el campo potencial respecto a la coordenada este mediante multiplicación de Fourier, con orden de derivación n.

| Campo | Detalle |
|---|---|
| Dominio numérico | FRECUENCIA / FOURIER |
| Ubicación | Processing > TerraWorkbench > Derivadas y realce de bordes > Derivada — Este (FFT). Flujo de trabajo TerraWorkbench > Derivada — Este (FFT) |
| Entradas | Grilla regular proyectada de campo potencial (U); espaciado en metros; orden de derivación n. |
| Salidas | GeoTIFF: derivada de campo potencial respecto a coordenada este, U/m^n. Si los ejes del SRC usan otra unidad de longitud, sustituya el metro por esa unidad en la derivada o integral. |
| Cuándo usarla | Tras grillar, examinar cambios de campo potencial en coordenada este antes de combinar gradientes o trazar contactos. |
| Riesgo o error común | El orden n amplifica longitudes de onda cortas de campo potencial; la coordenada este sigue la grilla y deben revisarse las derivadas de borde. |

### Derivada — Norte (FFT)

Deriva el campo potencial respecto a la coordenada norte mediante multiplicación de Fourier, con orden de derivación n.

| Campo | Detalle |
|---|---|
| Dominio numérico | FRECUENCIA / FOURIER |
| Ubicación | Processing > TerraWorkbench > Derivadas y realce de bordes > Derivada — Norte (FFT). Flujo de trabajo TerraWorkbench > Derivada — Norte (FFT) |
| Entradas | Grilla regular proyectada de campo potencial (U); espaciado en metros; orden de derivación n. |
| Salidas | GeoTIFF: derivada de campo potencial respecto a coordenada norte, U/m^n. Si los ejes del SRC usan otra unidad de longitud, sustituya el metro por esa unidad en la derivada o integral. |
| Cuándo usarla | Tras grillar, examinar cambios de campo potencial en coordenada norte antes de combinar gradientes o trazar contactos. |
| Riesgo o error común | El orden n amplifica longitudes de onda cortas de campo potencial; la coordenada norte sigue la grilla y deben revisarse las derivadas de borde. |

### Filtro DWT direccional

Atenúa coeficientes direccionales de detalle de una descomposición wavelet discreta según ejes de grilla y reconstruye el campo.

| Campo | Detalle |
|---|---|
| Ubicación | Processing > TerraWorkbench > Gravedad y magnetometría > Filtro DWT direccional |
| Entradas | Grilla de campo (U), familia wavelet, niveles y ajustes de atenuación direccional. |
| Salidas | GeoTIFF: campo filtrado DWT (U), con NoData original restaurado. |
| Cuándo usarla | Tras identificar bandas alineadas con los ejes, probar atenuación DWT antes de comparar la grilla corregida con una alternativa FFT. |
| Riesgo o error común | Los ejes wavelet siguen la grilla, no cualquier azimut de vuelo; puede retirarse detalle geológico alineado. |

### Filtro adaptado (capa somera / profunda)

Ajusta espectros de potencia positivos somero y profundo Pj = Aj exp(-2 k hj) y pondera la componente elegida por Pj / suma(P).

| Campo | Detalle |
|---|---|
| Dominio numérico | FRECUENCIA / FOURIER |
| Ubicación | Processing > TerraWorkbench > Separación regional–residual > Filtro adaptado (capa somera / profunda). Flujo de trabajo TerraWorkbench > Filtro adaptado (capa somera / profunda) |
| Entradas | Grilla de campo completa y proyectada (U), profundidades somera/profunda en metros y componente elegida. |
| Salidas | GeoTIFF: componente somera o profunda del filtro adaptado (U). |
| Cuándo usarla | Tras revisar el espectro, separar conjuntos estadísticos someros y profundos antes de comparar regional y residual. |
| Riesgo o error común | El solapamiento o la correlación entre fuentes impiden separación exacta; profundidades de entrada cero solicitan estimaciones de tercios espectrales, no interfaces medidas. |

### Filtro de grilla (magnetometría o gravimetría)

Ejecuta un filtro magnético o gravimétrico registrado sobre una grilla de un paso previo y muestrea el resultado en las filas de observación.

| Campo | Detalle |
|---|---|
| Ubicación | Herramientas > Trabajo conectado del levantamiento… > Filtro de grilla (magnetometría o gravimetría) |
| Entradas | Grilla previa de receta, x/y de observación (m), filtro registrado y parámetros numéricos. |
| Salidas | Artefacto de grilla filtrada y canal muestreado alineado por fila en unidades del operador. |
| Cuándo usarla | Después de grillar en la receta, filtrar la grilla fijada antes de comparar canales derivados y mapas. |
| Riesgo o error común | La unidad de salida declarada debe corresponder al operador; la receta no infiere unidades de derivadas desde la entrada magnética. |

### Filtro gaussiano de paso alto

Resta el suavizado gaussiano del campo potencial para conservar su componente de longitud de onda corta.

| Campo | Detalle |
|---|---|
| Dominio numérico | FRECUENCIA / FOURIER |
| Ubicación | Processing > TerraWorkbench > Filtros de longitud de onda > Filtro gaussiano de paso alto. Flujo de trabajo TerraWorkbench > Filtro gaussiano de paso alto |
| Entradas | Grilla regular proyectada de campo potencial (U); longitud de onda de corte en unidades de longitud de la grilla. |
| Salidas | GeoTIFF: componente de paso alto de campo potencial (U). |
| Cuándo usarla | Tras grillar el campo potencial, examinar anomalías pequeñas antes de cartografiar derivadas. |
| Riesgo o error común | El pasaaltos gaussiano también conserva ruido del campo potencial; no equivale a un corte abrupto. |

### Flujo de trabajo TerraWorkbench

Construye una secuencia ordenada de filtros de grilla registrados y permite conservar productos intermedios para comparación.

| Campo | Detalle |
|---|---|
| Ubicación | Raster > TerraWorkbench > Flujo de trabajo TerraWorkbench |
| Entradas | Ráster con unidades declaradas; lista ordenada de filtros y parámetros por paso. |
| Salidas | Ráster final filtrado e intermedios solicitados, con unidades dependientes del operador. |
| Cuándo usarla | Tras aceptar un campo grillado, ordenar transformaciones y realces antes de exportar la rama elegida. |
| Riesgo o error común | El orden importa: AGC antes de transformaciones cuantitativas pierde amplitudes y derivadas repetidas amplifican ruido. |

### Fuentes equivalentes — ajustar y continuar grilla regular

Ajusta fuentes puntuales equivalentes enterradas a una grilla regular completa y predice en la misma malla horizontal a una altura relativa.

| Campo | Detalle |
|---|---|
| Dominio numérico | MODELO FÍSICO / FUENTES EQUIVALENTES |
| Ubicación | Processing > TerraWorkbench > Continuación de campos > Fuentes equivalentes — ajustar y continuar grilla regular. Flujo de trabajo TerraWorkbench > Fuentes equivalentes — ajustar y continuar grilla regular |
| Entradas | Grilla de campo completa y proyectada (U), altura relativa de predicción, profundidad de fuentes, amortiguamiento y agrupación. |
| Salidas | GeoTIFF: campo predicho por fuentes equivalentes (U). |
| Cuándo usarla | Tras validar cobertura de grilla, probar continuación regularizada antes de interpretar variaciones con altura. |
| Riesgo o error común | Las fuentes equivalentes son una representación ajustada, no cuerpos geológicos recuperados; profundidad, amortiguamiento y agrupación afectan la predicción. |

### Integración horizontal — Este

Integra en dirección este dividiendo coeficientes de Fourier por el número de onda imaginario correspondiente y anulando el eje singular.

| Campo | Detalle |
|---|---|
| Dominio numérico | FRECUENCIA / FOURIER |
| Ubicación | Processing > TerraWorkbench > Integración de campos > Integración horizontal — Este. Flujo de trabajo TerraWorkbench > Integración horizontal — Este |
| Entradas | Grilla regular proyectada de derivada (U/m), ejes métricos. |
| Salidas | GeoTIFF: campo integrado en dirección este (U), sin constante recuperada. Si los ejes del SRC usan otra unidad de longitud, sustituya el metro por esa unidad en la derivada o integral. |
| Cuándo usarla | Después de preparar una grilla de derivada este, reconstruir su variación espacial antes de comparar con el campo original. |
| Riesgo o error común | El contenido de número de onda este cero no se recupera; integrar no restaura la constante del campo. |

### Integración horizontal — Norte

Integra en dirección norte dividiendo coeficientes de Fourier por el número de onda imaginario correspondiente y anulando el eje singular.

| Campo | Detalle |
|---|---|
| Dominio numérico | FRECUENCIA / FOURIER |
| Ubicación | Processing > TerraWorkbench > Integración de campos > Integración horizontal — Norte. Flujo de trabajo TerraWorkbench > Integración horizontal — Norte |
| Entradas | Grilla regular proyectada de derivada (U/m), ejes métricos. |
| Salidas | GeoTIFF: campo integrado en dirección norte (U), sin constante recuperada. Si los ejes del SRC usan otra unidad de longitud, sustituya el metro por esa unidad en la derivada o integral. |
| Cuándo usarla | Después de preparar una grilla de derivada norte, reconstruir su variación espacial antes de comparar con el campo original. |
| Riesgo o error común | El contenido de número de onda norte cero no se recupera; integrar no restaura la constante del campo. |

### Integración vertical (convención positiva hacia abajo)

Aplica ponderación espectral radial 1/k, anulando el modo cero, para formar la integral vertical implementada.

| Campo | Detalle |
|---|---|
| Dominio numérico | FRECUENCIA / FOURIER |
| Ubicación | Processing > TerraWorkbench > Integración de campos > Integración vertical (convención positiva hacia abajo). Flujo de trabajo TerraWorkbench > Integración vertical (convención positiva hacia abajo) |
| Entradas | Grilla regular proyectada de la derivada vertical positiva hacia abajo (U/L), con L la unidad de longitud del SRC. |
| Salidas | GeoTIFF: campo integrado verticalmente (U). |
| Cuándo usarla | Tras revisar derivadas, integrar una grilla de gradiente vertical antes de comprobar consistencia con el campo medido. |
| Riesgo o error común | La convención 1/k invierte el signo de una derivada positiva hacia arriba. Cambie el signo de esa derivada antes de integrar si necesita recuperar la polaridad original. El modo cero no se recupera. |

### Mapa theta — Ángulo theta

Calcula theta como acos(THDR / amplitud del gradiente total), en grados; asigna cero donde la amplitud es nula.

| Campo | Detalle |
|---|---|
| Dominio numérico | MIXTO / ESPACIAL + FRECUENCIA |
| Ubicación | Processing > TerraWorkbench > Derivadas y realce de bordes > Mapa theta — Ángulo theta. Flujo de trabajo TerraWorkbench > Mapa theta — Ángulo theta |
| Entradas | Grilla de campo potencial (U), ejes proyectados regulares. |
| Salidas | GeoTIFF: ángulo theta (grados). |
| Cuándo usarla | Tras revisar las derivadas, usar theta para comparar el dominio horizontal y vertical del gradiente antes de trazar límites. |
| Riesgo o error común | Aquí theta es un ángulo, no el cociente coseno; los ceros asignados a gradiente nulo no prueban contactos. |

### Mediana circular (disco 2D)

Sustituye cada celda válida por la mediana en un disco de radio r píxeles; radio uno usa cuatro vecinos axiales y el centro.

| Campo | Detalle |
|---|---|
| Dominio numérico | ESPACIAL / VENTANA LOCAL |
| Ubicación | Processing > TerraWorkbench > Suavizado espacial > Mediana circular (disco 2D). Flujo de trabajo TerraWorkbench > Mediana circular (disco 2D) |
| Entradas | Grilla de campo (U), radio del disco en píxeles. |
| Salidas | GeoTIFF: campo de mediana circular (U), con NoData original. |
| Cuándo usarla | Tras localizar picos aislados de grilla, suprimirlos antes de calcular derivadas y comparar blancos estrechos con el original. |
| Riesgo o error común | La mediana circular puede retirar blancos reales aislados; el radio en píxeles no es una longitud de corte física. |

### Paso alto con transición cosenoidal

Complementa una rampa cosenoidal pasabajos entre los límites de longitud de onda larga y corta.

| Campo | Detalle |
|---|---|
| Dominio numérico | FRECUENCIA / FOURIER |
| Ubicación | Processing > TerraWorkbench > Filtros de longitud de onda > Paso alto con transición cosenoidal. Flujo de trabajo TerraWorkbench > Paso alto con transición cosenoidal |
| Entradas | Grilla de campo completa, regular y proyectada (U); longitudes de corte en unidades de la grilla y límites de transición. |
| Salidas | GeoTIFF: campo con pasaaltos cosenoidal, mismas unidades U. |
| Cuándo usarla | Suprimir tendencias amplias tras grillar cuando se busca una transición suave acotada antes del mapa residual. |
| Riesgo o error común | Una transición cosenoidal estrecha se acerca a un corte abrupto y puede generar oscilaciones junto a anomalías fuertes. |

### Paso bajo con transición cosenoidal

Conserva longitudes de onda largas y desciende suavemente a cero en una transición cosenoidal entre dos límites.

| Campo | Detalle |
|---|---|
| Dominio numérico | FRECUENCIA / FOURIER |
| Ubicación | Processing > TerraWorkbench > Filtros de longitud de onda > Paso bajo con transición cosenoidal. Flujo de trabajo TerraWorkbench > Paso bajo con transición cosenoidal |
| Entradas | Grilla de campo completa, regular y proyectada (U); longitudes de corte en unidades de la grilla y límites de transición. |
| Salidas | GeoTIFF: campo con pasabajos cosenoidal, mismas unidades U. |
| Cuándo usarla | Suavizar un regional grillado con límites explícitos de transición antes de compararlo con productos residuales. |
| Riesgo o error común | Los rasgos dentro de la transición cosenoidal quedan parcialmente atenuados; sus amplitudes no se conservan íntegramente. |

### Paso de banda ideal

Conserva coeficientes de Fourier solo dentro de la banda radial elegida, con cortes abruptos.

| Campo | Detalle |
|---|---|
| Dominio numérico | FRECUENCIA / FOURIER |
| Ubicación | Processing > TerraWorkbench > Filtros de longitud de onda > Paso de banda ideal. Flujo de trabajo TerraWorkbench > Paso de banda ideal |
| Entradas | Grilla regular proyectada del campo (U) y longitudes de onda de corte corta y larga en unidades de longitud del SRC. |
| Salidas | GeoTIFF: campo con pasabanda ideal, mismas unidades U. |
| Cuándo usarla | Examinar un intervalo preciso de longitudes tras grillar y antes de evaluar sensibilidad con pasabandas suaves. |
| Riesgo o error común | Los límites abruptos de paso crean lóbulos laterales; contactos adicionales aparentes pueden ser oscilaciones espectrales. |

### Pseudogravedad magnética — Integración vertical tras corregir la fase

Integra una grilla magnética corregida en fase con el operador radial 1/k y un factor de escala explícito para formar pseudogravedad.

| Campo | Detalle |
|---|---|
| Dominio numérico | FRECUENCIA / FOURIER |
| Ubicación | Processing > TerraWorkbench > Transformaciones del campo magnético > Pseudogravedad magnética — Integración vertical tras corregir la fase. Flujo de trabajo TerraWorkbench > Pseudogravedad magnética — Integración vertical tras corregir la fase |
| Entradas | Anomalía magnética regular proyectada tras RTP o una transformación equivalente a campo y magnetización verticales (nT). Indique un factor de escala en las unidades deseadas por nT·L, con L la unidad de longitud del SRC. |
| Salidas | GeoTIFF de pseudogravedad escalada, en nT·L multiplicado por el factor indicado. |
| Cuándo usarla | Tras RTP, compare patrones magnéticos regionales con la gravedad bajo una relación supuesta entre densidad y magnetización. |
| Riesgo o error común | La RTE deja direcciones horizontales. Use una anomalía reducida a la vertical para obtener pseudogravedad convencional. Calibre el resultado de forma independiente antes de interpretar valores en mGal. |

### RTE — Reducción al ecuador (IGRF-14 / manual, estabilizada)

Reduce una anomalía magnética a campo inductor y magnetización horizontales, conservando la declinación del campo, mediante una transformación de Fourier con ganancia limitada.

| Campo | Detalle |
|---|---|
| Dominio numérico | FRECUENCIA / FOURIER |
| Ubicación | Processing > TerraWorkbench > Transformaciones del campo magnético > RTE — Reducción al ecuador (IGRF-14 / manual, estabilizada). Flujo de trabajo TerraWorkbench > RTE — Reducción al ecuador (IGRF-14 / manual, estabilizada) |
| Entradas | Grilla de anomalía magnética (nT); ángulos de campo y magnetización (grados), manuales o fecha/altitud IGRF; ganancia máxima. |
| Salidas | GeoTIFF: anomalía magnética reducida al ecuador (nT). |
| Cuándo usarla | Tras retirar el campo principal y grillar, probar reducción ecuatorial a baja inclinación antes de interpretar contactos. |
| Riesgo o error común | RTE no retira remanencia automáticamente; los nulos direccionales del espectro y los límites de ganancia afectan el resultado. |

### RTP + Ángulo Tilt

Algoritmo obsoleto que conserva la compatibilidad. En flujos nuevos, se añaden RTP y Tilt como filtros separados.

| Campo | Detalle |
|---|---|
| Ubicación | Modelos y recetas guardados de Procesamiento |
| Entradas | Ráster RMI magnético proyectado, dirección de campo o fecha del levantamiento, extensión final y corte Butterworth opcionales y método de derivadas horizontales. |
| Salidas | GeoTIFF de RTP y Tilt alineados con las celdas originales. El Tilt se expresa en grados. |
| Cuándo usarla | Se abre un modelo guardado que ya usa el algoritmo combinado. |
| Riesgo o error común | Un ráster ya recortado limita el margen. El Butterworth atenúa los rasgos de longitud de onda corta. |

### RTP — Reducción al polo (Harmonica manual)

Recoloca los lóbulos de anomalía magnética hacia sus fuentes como si campo inductor y magnetización fueran verticales, mediante reducción manual de Harmonica.

| Campo | Detalle |
|---|---|
| Dominio numérico | FRECUENCIA / FOURIER |
| Ubicación | Processing > TerraWorkbench > Transformaciones del campo magnético > RTP — Reducción al polo (Harmonica manual). Flujo de trabajo TerraWorkbench > RTP — Reducción al polo (Harmonica manual) |
| Entradas | Grilla de anomalía magnética (nT); ángulos de campo y magnetización (grados), solo manuales. |
| Salidas | GeoTIFF: anomalía magnética reducida al polo (nT). |
| Cuándo usarla | Tras grillar la anomalía y elegir direcciones manuales, recolocar lóbulos hacia sus fuentes antes de analizar gradientes. |
| Riesgo o error común | RTP manual se vuelve inestable a baja inclinación; comparar RTE o un transformador estabilizado y revisar el supuesto de remanencia. |

### RTP — Reducción al polo (IGRF-14 / manual, estabilizada)

Recoloca los lóbulos de anomalía magnética hacia sus fuentes como si campo inductor y magnetización fueran verticales, mediante transformación de Fourier con ganancia limitada y direcciones manuales o IGRF.

| Campo | Detalle |
|---|---|
| Dominio numérico | FRECUENCIA / FOURIER |
| Ubicación | Processing > TerraWorkbench > Transformaciones del campo magnético > RTP — Reducción al polo (IGRF-14 / manual, estabilizada). Flujo de trabajo TerraWorkbench > RTP — Reducción al polo (IGRF-14 / manual, estabilizada) |
| Entradas | Grilla de anomalía magnética (nT); ángulos de campo y magnetización (grados), manuales o fecha/altitud IGRF; ganancia máxima. |
| Salidas | GeoTIFF: anomalía magnética reducida al polo (nT). |
| Cuándo usarla | Tras grillar la anomalía, usar IGRF de la fecha o direcciones manuales para comparar un campo vertical antes de interpretar fuentes. |
| Riesgo o error común | El límite de ganancia reduce amplificación RTP a baja inclinación pero no recupera direcciones espectrales ausentes; IGRF no determina magnetización remanente. |

### Rechazo de banda ideal

Anula los coeficientes de Fourier dentro de una banda radial de longitudes de onda y conserva los externos.

| Campo | Detalle |
|---|---|
| Dominio numérico | FRECUENCIA / FOURIER |
| Ubicación | Processing > TerraWorkbench > Filtros de longitud de onda > Rechazo de banda ideal. Flujo de trabajo TerraWorkbench > Rechazo de banda ideal |
| Entradas | Grilla regular proyectada del campo (U) y longitudes de onda de corte corta y larga en unidades de longitud del SRC. |
| Salidas | GeoTIFF: campo con rechazo ideal, mismas unidades U. |
| Cuándo usarla | Probar el retiro de una banda espectral delimitada tras revisar el espectro y antes de elegir un rechazo más suave. |
| Riesgo o error común | Los bordes discontinuos del rechazo producen oscilaciones que pueden parecer anomalías paralelas. |

### Regional — Pasa bajos gaussiano

Estima el campo regional con un pasa bajos gaussiano. La longitud de onda de corte editable empieza en 1000 unidades del SRC.

| Campo | Detalle |
|---|---|
| Dominio numérico | FRECUENCIA / FOURIER |
| Ubicación | Processing > TerraWorkbench > Separación regional–residual > Regional — Pasa bajos gaussiano. Flujo de trabajo TerraWorkbench > Regional — Pasa bajos gaussiano |
| Entradas | Grilla regular proyectada de campo potencial (U); longitud de onda de corte en unidades de longitud de la grilla. |
| Salidas | GeoTIFF en la unidad de entrada (por ejemplo, nT o mGal). |
| Cuándo usarla | Tras grillar el campo potencial, estimar una componente regional amplia antes de restar el residual. |
| Riesgo o error común | La atenuación gaussiana puede unir anomalías vecinas del campo potencial; la longitud no estima directamente profundidad. |

### Residual — Campo menos continuación ascendente

Resta el campo continuado hacia arriba del campo original. La respuesta es 1 − exp(−kh). La altura editable empieza en 500 unidades del SRC.

| Campo | Detalle |
|---|---|
| Dominio numérico | FRECUENCIA / FOURIER |
| Ubicación | Processing > TerraWorkbench > Separación regional–residual > Residual — Campo menos continuación ascendente. Flujo de trabajo TerraWorkbench > Residual — Campo menos continuación ascendente |
| Entradas | Grilla regular proyectada de campo potencial (U); desplazamiento de altura h en unidades de longitud de la grilla. |
| Salidas | GeoTIFF en la unidad de entrada (por ejemplo, nT o mGal). |
| Cuándo usarla | Tras nivelar el campo de campo potencial y elegir la altura de continuación, cartografiar contrastes someros antes de detectar bordes. |
| Riesgo o error común | El residual del campo de campo potencial depende de h; la resta no aísla un intervalo geológico de profundidad. |

### Suavizado binomial de nueve puntos

Convoluciona repetidamente la grilla con el núcleo binomial normalizado de nueve puntos para reducir variación local.

| Campo | Detalle |
|---|---|
| Dominio numérico | ESPACIAL / CONVOLUCIÓN |
| Ubicación | Processing > TerraWorkbench > Suavizado espacial > Suavizado binomial de nueve puntos. Flujo de trabajo TerraWorkbench > Suavizado binomial de nueve puntos |
| Entradas | Grilla de campo (U), número de iteraciones de suavizado. |
| Salidas | GeoTIFF: campo suavizado con nueve puntos (U). |
| Cuándo usarla | Tras revisar rugosidad de escala de celda, aplicar suavizado moderado antes de obtener gradientes. |
| Riesgo o error común | Repetir el suavizado de nueve puntos ensancha anomalías; el número de iteraciones modifica la resolución efectiva. |

### Susceptibilidad magnética aparente (SI)

Invierte la respuesta magnética de capa finita inducida como chi(k) = 2 exp(k h) T_RTP(k) / [F (1-exp(-k t))], con límites de ganancia separados.

| Campo | Detalle |
|---|---|
| Dominio numérico | FRECUENCIA / FOURIER |
| Ubicación | Processing > TerraWorkbench > Transformaciones del campo magnético > Susceptibilidad magnética aparente (SI). Flujo de trabajo TerraWorkbench > Susceptibilidad magnética aparente (SI) |
| Entradas | Grilla de anomalía magnética (nT), campo F (nT), techo h y espesor t (m), ángulos del campo y límites de ganancia. |
| Salidas | GeoTIFF: contraste de susceptibilidad aparente de media cero (SI). |
| Cuándo usarla | Tras corregir la anomalía y definir profundidad y espesor de una capa plana, cartografiar susceptibilidad aparente antes de invertir en 3D. |
| Riesgo o error común | El espesor desconocido, la remanencia y la inclinación baja sesgan la susceptibilidad; el contraste de media cero no es susceptibilidad absoluta de roca. |

### TDX — Ángulo Tilt horizontal

Calcula el tilt horizontal magnético como atan2(THDR, abs(dz)), en grados.

| Campo | Detalle |
|---|---|
| Dominio numérico | MIXTO / ESPACIAL + FRECUENCIA |
| Ubicación | Processing > TerraWorkbench > Derivadas y realce de bordes > TDX — Ángulo Tilt horizontal. Flujo de trabajo TerraWorkbench > TDX — Ángulo Tilt horizontal |
| Entradas | Grilla de campo potencial (U), ejes proyectados métricos. |
| Salidas | GeoTIFF: ángulo TDX (grados). |
| Cuándo usarla | Después de revisar gradientes, comparar máximos TDX con contactos del tilt antes de delinear bordes de fuentes. |
| Riesgo o error común | El valor absoluto de dz elimina su polaridad; TDX no identifica el signo de la magnetización. |

### TGA — Amplitud del gradiente total

Combina tres derivadas como sqrt(dx² + dy² + dz²). Admite el procesamiento histórico o controles explícitos de tendencia, margen, transición FFT y exclusión NoData.

| Campo | Detalle |
|---|---|
| Dominio numérico | MIXTO / ESPACIAL + FRECUENCIA |
| Ubicación | Processing > TerraWorkbench > Derivadas y realce de bordes > TGA — Amplitud del gradiente total. Flujo de trabajo TerraWorkbench > TGA — Amplitud del gradiente total |
| Entradas | Grilla regular proyectada de campo potencial (U), espaciado en metros. |
| Salidas | GeoTIFF en unidades de entrada por unidad de longitud del SRC (por ejemplo, nT/m o mGal/m). |
| Cuándo usarla | Tras revisar derivadas, comparar máximos de la amplitud del gradiente total (TGA) con bordes de fuentes antes de interpretar contactos. |
| Riesgo o error común | La amplitud del gradiente total amplifica ruido de derivadas y no es universalmente independiente de magnetización para fuentes 3D. Inicie cada producto derivado desde el campo de origen o el mismo resultado de RTP. Aplicar TGA después de TGA vuelve a derivar la amplitud y amplifica el ruido. |

### THDR — Derivada horizontal total

Calcula la magnitud del gradiente horizontal sqrt(dx² + dy²) de la campo potencial, realzando cambios laterales.

| Campo | Detalle |
|---|---|
| Dominio numérico | ESPACIAL / DIFERENCIA FINITA |
| Ubicación | Processing > TerraWorkbench > Derivadas y realce de bordes > THDR — Derivada horizontal total. Flujo de trabajo TerraWorkbench > THDR — Derivada horizontal total |
| Entradas | Grilla regular proyectada de campo potencial (U), espaciado en metros. |
| Salidas | GeoTIFF en unidades de entrada por unidad de longitud del SRC (por ejemplo, nT/m o mGal/m). |
| Cuándo usarla | Tras nivelar y grillar, comparar máximos THDR de la campo potencial con contactos de fuerte buzamiento antes de trazar límites de fuentes. |
| Riesgo o error común | Los máximos THDRs pueden desplazarse por remanencia, buzamiento y fuentes vecinas; una cresta no traza el contacto exacto. |

### Transformar dirección del campo magnético

Transforma una anomalía magnética a ángulos de campo destino especificados usando direcciones explícitas de campo y magnetización de fuente, con ganancia espectral limitada.

| Campo | Detalle |
|---|---|
| Dominio numérico | FRECUENCIA / FOURIER |
| Ubicación | Processing > TerraWorkbench > Transformaciones del campo magnético > Transformar dirección del campo magnético. Flujo de trabajo TerraWorkbench > Transformar dirección del campo magnético |
| Entradas | Grilla de anomalía magnética (nT); ángulos del campo fuente (manuales o IGRF de la fecha), ángulos de magnetización fuente, ángulos del campo destino (grados) y ganancia máxima. |
| Salidas | GeoTIFF: anomalía magnética transformada a direcciones especificadas de campo y magnetización (nT). |
| Cuándo usarla | Tras preparar la anomalía, probar hipótesis de dirección, incluida remanencia, antes de decidir si la reducción al polo es defendible. |
| Riesgo o error común | Confundir magnetización de fuente con campo inductor produce una anomalía transformada plausible pero con fase incorrecta. |

### UC — Continuación ascendente

Prolonga el campo hacia arriba al aplicar exp(−kh). La altura editable empieza en 100 unidades del SRC.

| Campo | Detalle |
|---|---|
| Dominio numérico | FRECUENCIA / FOURIER |
| Ubicación | Processing > TerraWorkbench > Continuación de campos > UC — Continuación ascendente. Flujo de trabajo TerraWorkbench > UC — Continuación ascendente |
| Entradas | Grilla regular proyectada de campo potencial (U); desplazamiento de altura h en unidades de longitud de la grilla. |
| Salidas | GeoTIFF en la unidad de entrada (por ejemplo, nT o mGal). |
| Cuándo usarla | Tras grillar el campo potencial, comparar alturas para evaluar continuidad de fuentes amplias antes de interpretar el regional. |
| Riesgo o error común | Alturas grandes borran anomalías estrechas del campo potencial; la continuación supone espacio sin fuentes entre planos. |

### Ver historial de procesamiento

Abre la secuencia del producto con pasos heredados, parámetros, referencias de entrada y salida y mensajes del registro local.

| Campo | Detalle |
|---|---|
| Ubicación | Menú contextual del ráster > TerraWorkbench > Ver historial de procesamiento |
| Entradas | Capa ráster con historial embebido, JSON hermano o cadena de filtros registrada. |
| Salidas | Secuencia en pantalla y exportación opcional a JSON, Markdown o texto. |
| Cuándo usarla | Antes de compartir un ráster derivado, revisa su ascendencia y exporta el resumen de procesamiento. |
| Riesgo o error común | El registro local puede contener rutas completas. Exporta el historial portátil al compartir detalles de procesamiento. |

### Ángulo Tilt

Calcula atan2(DZ, THDR) con signo en grados. Usa por defecto las derivadas X/Y históricas de Harmonica, signo positivo hacia arriba y Butterworth desactivado. Se puede elegir FFT o diferencias centrales para X/Y, cambiar el signo y activar el corte Butterworth de orden 2. Admite el procesamiento histórico o controles explícitos de tendencia, margen, transición FFT y exclusión NoData.

| Campo | Detalle |
|---|---|
| Dominio numérico | MIXTO O FRECUENCIA / CONFIGURABLE |
| Ubicación | Processing > TerraWorkbench > Derivadas y realce de bordes > Ángulo Tilt. Flujo de trabajo TerraWorkbench > Ángulo Tilt |
| Entradas | Grilla regular proyectada de campo potencial (U), espaciado en metros. |
| Salidas | GeoTIFF: ángulo tilt con signo, grados. Un ráster opcional marca celdas donde la Amplitud del gradiente total (TGA) es igual o inferior a la escala de ruido. |
| Cuándo usarla | Tras revisar gradientes de la campo potencial, comparar contornos cero del tilt con contactos candidatos antes de modelar profundidad. |
| Riesgo o error común | Los gradientes casi nulos hacen al Tilt sensible al ruido. Usa la misma convención de signo en las grillas comparadas. |

## 7. Interpretación: lineamientos, señal y profundidad de fuentes

![Interpretación: lineamientos, señal y profundidad de fuentes](../images/es-stage-07.png)

### 01 Razón radiométrica — canales configurables

Divide el ráster numerador elegido por el denominador y enmascara denominadores no finitos o inestables.

| Campo | Detalle |
|---|---|
| Ubicación | Processing > TerraWorkbench > Espectrometría de rayos gamma > 01 Razón radiométrica — canales configurables |
| Entradas | Grillas alineadas de numerador y denominador, denominador absoluto mínimo en sus unidades. |
| Salidas | GeoTIFF: razón de canales, unidades del numerador divididas por las del denominador. |
| Cuándo usarla | Tras calibrar y corregistrar radiometría, comparar proporciones elementales antes de interpretar ternarios o alteración. |
| Riesgo o error común | Un denominador cercano a cero produce cocientes extremos; las unidades dependen de los dos canales y pueden no ser adimensionales. |

### 04 Parámetro F interpretativo — K × eU / eTh

Calcula el parámetro interpretativo F = K × eU / eTh con protección de denominador mínimo.

| Campo | Detalle |
|---|---|
| Ubicación | Processing > TerraWorkbench > Espectrometría de rayos gamma > 04 Parámetro F interpretativo — K × eU / eTh |
| Entradas | Grillas alineadas K (%), eU/eTh (ppm) y denominador eTh mínimo. |
| Salidas | GeoTIFF: parámetro F según la convención de K en porcentaje. |
| Cuándo usarla | Tras calibrar y revisar K/U/Th, comparar máximos F con litología antes de proponer blancos de alteración. |
| Riesgo o error común | eTh bajo infla F; un F alto aislado no distingue alteración de litología primaria o desequilibrio. |

### Anisotropía local

Estima orientación preferente y coherencia local de anisotropía de grilla mediante MIRAGE.

| Campo | Detalle |
|---|---|
| Ubicación | Processing > TerraWorkbench > Lineamientos MIRAGE > Anisotropía local |
| Entradas | Grilla completa métrica orientada al norte y de celda cuadrada (U); ajustes de azimut/coherencia. |
| Salidas | GeoPackage: candidatos de lineamientos; GeoTIFF de respuesta opcional con bandas azimut/coherencia. |
| Cuándo usarla | Tras acondicionar la grilla, comparar direcciones coherentes antes de elegir orientaciones de lineamientos a revisar. |
| Riesgo o error común | Coherencia alta puede seguir bandas de vuelo o textura de interpolación en lugar de estructura. |

### Lineamientos MIRAGE

Extrae candidatos de lineamientos de una grilla mediante la ruta geomática o neuronal MIRAGE elegida.

| Campo | Detalle |
|---|---|
| Ubicación | Processing > TerraWorkbench > Lineamientos MIRAGE > Lineamientos MIRAGE |
| Entradas | Grilla completa métrica orientada al norte y de celda cuadrada (U); ruta, método, umbral y longitud mínima. |
| Salidas | GeoPackage: candidatos de lineamientos; GeoTIFF de respuesta opcional. |
| Cuándo usarla | Tras revisar artefactos de la grilla, generar candidatos antes del contraste geológico con cartografía independiente. |
| Riesgo o error común | Los bordes detectados pueden ser culturales o de adquisición; la ruta neuronal requiere el modelo compatible declarado. |

### Lineamientos MIRAGE

Abre el diálogo de lineamientos MIRAGE para seleccionar grilla, ruta de extracción y parámetros.

| Campo | Detalle |
|---|---|
| Ubicación | Raster > TerraWorkbench > Lineamientos MIRAGE |
| Entradas | Ráster de campo seleccionado, ruta/método de extracción y parámetros admitidos. |
| Salidas | Extracción configurada que produce GeoPackage de candidatos y ráster de respuesta opcional. |
| Cuándo usarla | Tras preparar una grilla de interpretación, configurar candidatos aquí antes de revisar la capa resultante. |
| Riesgo o error común | El menú abre el extractor; una entrada o umbral sin revisar puede convertir artefactos de adquisición en candidatos. |

### Profundidad de fuentes por Euler

Resuelve homogeneidad de Euler en ventanas móviles para posición y profundidad de fuente con índice estructural elegido, filtrando residual y condicionamiento.

| Campo | Detalle |
|---|---|
| Ubicación | Processing > TerraWorkbench > Interpretación de profundidades > Profundidad de fuentes por Euler |
| Entradas | Grilla o puntos nivelados en SRC métrico (unidades del campo), cota (m), índice, ventanas y umbrales de rechazo. |
| Salidas | Catálogo puntual de profundidad de fuentes y resumen JSON; posición/cota/profundidad en metros. |
| Cuándo usarla | Tras nivelar y revisar derivadas, comparar agrupaciones Euler entre ventanas e índices antes de elegir geometría de inversión. |
| Riesgo o error común | Un índice estructural errado o fuentes vecinas sesgan profundidad Euler; índice cero estima un offset de contacto, no un término de fondo. |

### Profundidad de fuentes por SPI de perfiles

Estima profundidad SPI desde máximos de número de onda local en perfiles nivelados como (índice + 1) / K para el modelo 2D elegido.

| Campo | Detalle |
|---|---|
| Ubicación | Processing > TerraWorkbench > Interpretación de profundidades > Profundidad de fuentes por SPI de perfiles |
| Entradas | Grilla o puntos proyectados, cota (m), dirección de perfil, modelo, umbrales de amplitud y prominencia de máximos. |
| Salidas | Catálogo SPI de profundidad (m) en máximos aceptados y resumen JSON. |
| Cuándo usarla | Tras preparar perfiles completos y nivelados, comparar profundidades de máximos SPI con Euler o Werner antes de proponer geometría de fuente. |
| Riesgo o error común | Aquí SPI es una estimación 2D por perfil; celdas fuera de máximos y fuentes oblicuas o vecinas no aportan restricciones equivalentes. |

### Profundidad de fuentes por Werner

Ajusta soluciones locales de Werner para lámina delgada en perfiles nivelados y filtra residuos y condicionamiento de ventanas.

| Campo | Detalle |
|---|---|
| Ubicación | Processing > TerraWorkbench > Interpretación de profundidades > Profundidad de fuentes por Werner |
| Entradas | Grilla o puntos proyectados, cota (m), dirección de perfil, ventana/paso y límites de residual/condición. |
| Salidas | Catálogo Werner de profundidad (m) y resumen JSON de soluciones aceptadas/rechazadas. |
| Cuándo usarla | Tras elegir perfiles transversales a una fuente supuestamente 2D, comparar soluciones Werner estables antes de interpretar profundidad. |
| Riesgo o error común | Werner supone una lámina delgada local; rumbo oblicuo, cota variable y anomalías solapadas pueden generar soluciones falsas. |

### Wavelets multiescala (opcional)

Extrae respuestas wavelet multiescala mediante el método wavelets de MIRAGE.

| Campo | Detalle |
|---|---|
| Ubicación | Processing > TerraWorkbench > Lineamientos MIRAGE > Wavelets multiescala (opcional) |
| Entradas | Grilla completa métrica orientada al norte y de celda cuadrada (U); escalas wavelet (m), umbral y longitud mínima. |
| Salidas | GeoPackage: candidatos de lineamientos; GeoTIFF de respuesta opcional. |
| Cuándo usarla | Tras elegir escalas sustentadas por resolución de grilla, comparar respuestas persistentes antes de aceptar candidatos de lineamientos. |
| Riesgo o error común | Las escalas wavelet son longitudes espaciales, no profundidades; su elección puede omitir estructuras estrechas o amplias. |

### Worming por alturas de continuación

Sigue respuestas de borde MIRAGE a través de una secuencia de alturas de continuación ascendente.

| Campo | Detalle |
|---|---|
| Ubicación | Processing > TerraWorkbench > Lineamientos MIRAGE > Worming por alturas de continuación |
| Entradas | Grilla completa métrica orientada al norte y de celda cuadrada (U); alturas de continuación (m), umbral y longitud mínima. |
| Salidas | GeoPackage: candidatos de lineamientos; GeoTIFF de respuesta opcional. |
| Cuándo usarla | Tras preparar una grilla de campo potencial, comparar persistencia de bordes con altura antes de elegir candidatos estructurales regionales. |
| Riesgo o error común | Las trayectorias worm pueden unir respuestas de fuentes vecinas; la altura de continuación no resuelve directamente profundidad. |

## 8. Profundidad e inversión

![Profundidad e inversión](../images/es-stage-08.png)

### Inversión 3D de densidad gravimétrica (SimPEG)

Ajusta un modelo 3D acotado de contraste de densidad a observaciones mediante kernels integrales SimPEG en TensorMesh o TreeMesh adaptativa.

| Campo | Detalle |
|---|---|
| Ubicación | Processing > TerraWorkbench > Inversión 3D de campos potenciales > Inversión 3D de densidad gravimétrica (SimPEG) |
| Entradas | Puntos de observación: campo y desviación estándar (mGal), cotas de receptor/topografía (m); celdas/profundidad de malla (m), límites y regularización de densidad. |
| Salidas | Carpeta: contraste de densidad (g/cm³, más exportación explícita kg/m³), VTK/NPZ, QC JSON y CSV observado/predicho/residual (mGal). |
| Cuándo usarla | Tras corregir y evaluar profundidades de fuentes, probar un modelo de contraste de densidad frente a los datos antes de revisar secciones y residuos. |
| Riesgo o error común | La solución de contraste de densidad intercambia profundidad, geometría y regularización; un buen ajuste no establece geología única. |

### Inversión 3D de susceptibilidad magnética (SimPEG)

Ajusta un modelo 3D acotado de susceptibilidad a observaciones mediante kernels integrales SimPEG en TensorMesh o TreeMesh adaptativa.

| Campo | Detalle |
|---|---|
| Ubicación | Processing > TerraWorkbench > Inversión 3D de campos potenciales > Inversión 3D de susceptibilidad magnética (SimPEG) |
| Entradas | Puntos de observación: campo y desviación estándar (nT), cotas de receptor/topografía (m); celdas/profundidad de malla (m), límites y intensidad inductora (nT), direcciones (grados) y ajustes de inversión. |
| Salidas | Carpeta: modelo de susceptibilidad (SI), VTK/NPZ, QC JSON y CSV observado/predicho/residual (nT). |
| Cuándo usarla | Tras corregir y evaluar profundidades de fuentes, probar un modelo de susceptibilidad frente a los datos antes de revisar secciones y residuos. |
| Riesgo o error común | La solución de susceptibilidad intercambia profundidad, geometría y regularización; un buen ajuste no establece geología única. |

### Inversión conjunta 3D gravedad–magnetometría (gradiente cruzado)

Ajusta conjuntamente modelos escalares gravimétrico y magnético en una malla, con penalización de gradiente cruzado para favorecer similitud estructural.

| Campo | Detalle |
|---|---|
| Ubicación | Processing > TerraWorkbench > Inversión 3D de campos potenciales > Inversión conjunta 3D gravedad–magnetometría (gradiente cruzado) |
| Entradas | Puntos de gravedad (mGal) y magnetometría (nT) con incertidumbres, malla/topografía comunes, direcciones de campo y acoplamiento. |
| Salidas | Carpeta: contraste de densidad (g/cm³) y susceptibilidad (SI), gravedad (mGal)/magnetometría (nT) predichas, residuos y QC conjunto. |
| Cuándo usarla | Tras revisar gravedad y magnetometría por separado, probar límites compartidos antes de comparar con inversiones independientes. |
| Riesgo o error común | El acoplamiento por gradiente cruzado puede transferir artefactos entre datos; no impone ni prueba una razón fija densidad–susceptibilidad. |

### Inversión vectorial magnética 3D — MVI (SimPEG)

Ajusta un modelo 3D acotado de magnetización total a anomalías del campo total mediante kernels integrales SimPEG en TensorMesh o TreeMesh adaptativa. La regularización por componentes es la predeterminada. Elige la regularización por amplitud para reproducir la receta anterior de Processing.

| Campo | Detalle |
|---|---|
| Ubicación | Processing > TerraWorkbench > Inversión 3D de campos potenciales > Inversión vectorial magnética 3D — MVI (SimPEG) |
| Entradas | Puntos de observación: campo y desviación estándar (nT), cotas de receptor/topografía (m); celdas/profundidad de malla (m), límites y intensidad inductora (nT), direcciones (grados) y ajustes de inversión. |
| Salidas | Carpeta: modelo vectorial en susceptibilidad efectiva SI y campos de magnetización rotulados explícitamente (A/m), VTK/NPZ, QC y CSV residual (nT). |
| Cuándo usarla | Tras corregir y evaluar profundidades de fuentes, probar un modelo de vector de magnetización frente a los datos antes de revisar secciones y residuos. |
| Riesgo o error común | La solución de vector de magnetización intercambia profundidad, geometría y regularización; un buen ajuste no establece geología única. |

### Invertir y registrar modelo

Ejecuta inversión de susceptibilidad o vector magnético desde observaciones finitas y registra modelo con predicciones/residuos alineados.

| Campo | Detalle |
|---|---|
| Ubicación | Herramientas > Trabajo conectado del levantamiento… > Invertir y registrar modelo |
| Entradas | Valores magnéticos y sigma (nT), x/y/cota absoluta (m), SRC métrico y ajustes de malla susceptibilidad/MVI. |
| Salidas | Modelo y diagnósticos guardados; canales predicho y residual alineados por fila (nT). |
| Cuándo usarla | Tras aceptar observaciones magnéticas corregidas e incertidumbres, ajustar el modelo de receta antes de revisar secciones y canales residuales. |
| Riesgo o error común | Este paso acepta susceptibilidad o MVI magnéticas, no gravedad; cotas absolutas o sigma errados sesgan diagnósticos. |

### Modelo de perfil GRAV–MAG 2D…

Edita una sección de polígonos y compara curvas gravimétricas y magnéticas calculadas con observaciones del perfil.

| Campo | Detalle |
|---|---|
| Ubicación | Ráster > TerraWorkbench > Modelo de perfil GRAV–MAG 2D… |
| Entradas | Perfil de receptores en metros, vértices y contrastes de cuerpos, azimut y campo magnético inductor. |
| Salidas | Vista y exportación de curvas calculadas y observadas, residuos, cuerpos y receta para reabrir. |
| Cuándo usarla | Explora el efecto de editar cuerpos 2D manteniendo las observaciones del perfil. |
| Riesgo o error común | La respuesta magnética supone inducción y los cuerpos se prolongan indefinidamente perpendicularmente a la sección. |

## 9. Salida y mapas

![Salida y mapas](../images/es-stage-09.png)

### 02 Imagen ternaria — K/eTh/eU

Construye una composición RGB radiométrica con K rojo, eTh verde y eU azul, usando estiramiento percentil y normalización opcional de proporciones.

| Campo | Detalle |
|---|---|
| Ubicación | Processing > TerraWorkbench > Espectrometría de rayos gamma > 02 Imagen ternaria — K/eTh/eU |
| Entradas | Grillas alineadas K (%), eTh/eU (ppm), percentiles inferior/superior y opción de normalización. |
| Salidas | GeoTIFF de tres bandas: valores de visualización RGB K/eTh/eU. |
| Cuándo usarla | Tras revisar concentraciones y corregistro, comparar dominios de color ternario antes de delimitar unidades litológicas. |
| Riesgo o error común | El recorte percentil y la normalización cambian el significado del color; un color brillante no mide concentración absoluta. |

### Agregar a la escena 3D…

Abre el asistente de importación de la escena 3D integrada y muestra el formato detectado, su confianza y la acción propuesta por archivo.

| Campo | Detalle |
|---|---|
| Ubicación | Ráster > TerraWorkbench > Agregar a la escena 3D… |
| Entradas | Volúmenes, superficies, nubes de puntos, rásteres, vectores o tablas locales. Por archivo se revisan el CRS, la referencia vertical, las unidades y la asignación de campos. |
| Salidas | Elementos de escena y capas de visualización guardados junto al proyecto QGIS. Para tablas de sondajes se muestran los campos que se usan en el importador externo de OpenLog. |
| Cuándo usarla | Para reunir datos 3D en un CRS proyectado en metros. |
| Riesgo o error común | Para comparar cotas o profundidades se requieren referencias verticales compatibles. La escena avisa cuando difieren. |

### Cargar resultado de inversión

Carga un modelo de celdas de inversión guardado y crea secciones horizontales/verticales sin interpolar valores de celda.

| Campo | Detalle |
|---|---|
| Ubicación | Processing > TerraWorkbench > Inversión 3D de campos potenciales > Cargar resultado de inversión |
| Entradas | NPZ de resultado, manifiesto JSON, propiedad, profundidad bajo techo de malla y espaciado de sección (m). |
| Salidas | Carpeta de secciones: cortes horizontales y verticales en unidades de la propiedad guardada. |
| Cuándo usarla | Después de guardar modelo y manifiesto de inversión, cargar secciones antes de revisar ajuste y estructura en el visor. |
| Riesgo o error común | Las secciones verticales usan ejes locales distancia/elevación y no deben superponerse como rásteres de mapa geográfico. |

### Crear composición de campaña

Crea una composición editable de campaña desde plantilla, capas, créditos e historial de procesamiento.

| Campo | Detalle |
|---|---|
| Ubicación | Processing > TerraWorkbench > Composiciones de campaña > Crear composición de campaña |
| Entradas | Plantilla, capas ordenadas, título, créditos/licencia, cadena de proceso y resumen opcional de inversión. |
| Salidas | Composición editable de campaña con nombre en el proyecto QGIS. |
| Cuándo usarla | Tras aceptar capas de interpretación y su orden, componer el mapa antes de exportar la entrega. |
| Riesgo o error común | La última capa seleccionada define extensión; orden errado o créditos ausentes producen una composición engañosa. |

### Exportar lámina geofísica

Exporta una banda de un ráster regular sin rotación, con coordenadas geográficas o proyectadas, rótulos en el idioma de TerraWorkbench y un preajuste inferido del nombre de origen o del título.

| Campo | Detalle |
|---|---|
| Ubicación | Processing → Diseños de campaña |
| Entradas | Ráster, banda (primera por defecto), título opcional, orientación (automática por defecto), fecha del levantamiento y, en su caso, declinación manual y variación anual. |
| Salidas | Una lámina geofísica en PNG, SVG o PDF. |
| Cuándo usarla | Para exportar productos gravimétricos u otros campos escalares con ejes legibles, leyenda y metadatos técnicos. |
| Riesgo o error común | La convergencia de cuadrícula y el diagrama de nortes requieren un CRS proyectado verificable. Se comprueban las unidades y el estilo inferido antes de usar la lámina. |

### Exportar magnetograma

Exporta una banda de un ráster magnético regular sin rotación, con rótulos en el idioma de TerraWorkbench y un preajuste inferido del nombre de origen o del título.

| Campo | Detalle |
|---|---|
| Ubicación | Processing → Diseños de campaña |
| Entradas | Ráster, banda (primera por defecto), título opcional, orientación (automática por defecto), fecha del levantamiento y, en su caso, declinación manual y variación anual. |
| Salidas | Un magnetograma en PNG, SVG o PDF. |
| Cuándo usarla | Para preparar una grilla de intensidad magnética residual u otro producto magnético para publicación. |
| Riesgo o error común | IGRF requiere un CRS proyectado verificable y una fecha completa. La declinación manual tiene prioridad. La fecha automática puede quedar vacía si los metadatos son insuficientes o contradictorios. |

### Exportar paquete de composición

Exporta una composición de campaña a PNG o PDF en una carpeta nueva con manifiesto JSON y suma de comprobación del documento.

| Campo | Detalle |
|---|---|
| Ubicación | Processing > TerraWorkbench > Composiciones de campaña > Exportar paquete de composición |
| Entradas | Composición TerraWorkbench existente, formato PNG/PDF y carpeta nueva de destino. |
| Salidas | Documento cartográfico, manifiesto JSON y suma registrada en la carpeta nueva. |
| Cuándo usarla | Tras revisar extensión, leyenda y créditos en la composición editable, exportar el paquete cartográfico final. |
| Riesgo o error común | La exportación registra el estado actual; la suma del manifiesto prueba identidad del archivo, no corrección cartográfica. |

### Visor de inversiones

Abre un resultado de inversión para revisar conjuntamente secciones del modelo, predicciones, observaciones y residuos.

| Campo | Detalle |
|---|---|
| Ubicación | Raster > TerraWorkbench > Visor de inversiones |
| Entradas | Resultado de inversión y manifiesto guardados, propiedades del modelo y registros observados/predichos. |
| Salidas | Vistas interactivas del modelo/secciones y residuos en las unidades físicas guardadas. |
| Cuándo usarla | Después de cargar una inversión terminada, comparar ajuste y geometría antes de aceptar interpretación o producir mapas. |
| Riesgo o error común | Un modelo suave y residuos pequeños no establecen recuperación ni resolución de fuentes; revisar ponderación de incertidumbres y cobertura. |

## Alias de búsqueda de filtros

El Flujo de trabajo TerraWorkbench acepta nombres, alias, abreviaturas, grupos y dominios en el idioma activo y en inglés. Usa el selector de dominio para limitar los resultados. Processing de QGIS indexa las tres listas de alias.

| Filtro | EN | ES | PT |
|---|---|---|---|
| 01 Gravedad normal — campo de latitud GRS80 | normal gravity, GRS80, Somigliana, theoretical gravity | gravedad normal, gravedad teórica, fórmula de Somigliana | gravidade normal, gravidade teórica, fórmula de Somigliana |
| 02 Reducción por latitud — Gravedad menos GRS80 en el elipsoide | latitude correction, normal field subtraction, GRS80 latitude reduction | corrección por latitud, reducción al elipsoide, resta de gravedad normal | correção de latitude, redução ao elipsoide, subtração da gravidade normal |
| 03 Corrección de aire libre | free-air correction, free air effect, FAC, elevation correction | corrección de aire libre, corrección de Faye, corrección por elevación | correção de ar livre, efeito ar-livre, correção de altitude |
| 05 Corrección por curvatura terrestre — Bullard B | Bullard B, curvature correction, spherical cap | corrección de curvatura terrestre, casquete esférico | correção de curvatura terrestre, calota esférica |
| 07 Conteos crudos — corrección por tiempo muerto | dead time, live time correction, detector dead time | tiempo muerto, corrección de tiempo vivo, tiempo muerto del detector | tempo morto, correção de tempo vivo, tempo morto do detector |
| 07 Corrección de terreno — prismas DEM | terrain correction, topographic correction, Bullard C, DEM prism correction | corrección de terreno, corrección topográfica, corrección con prismas | correção de terreno, correção topográfica, correção com prismas |
| 08 Conteos crudos — fondo de aeronave, cósmico y radón | background subtraction, cosmic background, aircraft background, radon correction | sustracción de fondo, fondo cósmico, fondo de aeronave, corrección de radón | subtração de fundo, fundo cósmico, fundo da aeronave, correção de radônio |
| 09 Profundidad isostática del Moho de Airy | Airy isostasy, Airy-Heiskanen, crustal root, Moho depth | isostasia de Airy, raíz cortical, profundidad del Moho | isostasia de Airy, raiz crustal, profundidade do Moho |
| 10 Conteos corregidos — calibración de sensibilidad | sensitivity calibration, sensitivity coefficients, counts to concentration, cps | calibración de sensibilidad, coeficientes de sensibilidad, cuentas a concentración | calibração de sensibilidade, coeficientes de sensibilidade, contagens para concentração |
| 1VD — Primera derivada vertical | first vertical derivative, FVD, 1VD, DZ, vertical gradient, DRVXYZ, upward derivative, vertical derivative, Harmonica derivative upward | primera derivada vertical, gradiente vertical, derivada en Z, derivada vertical ascendente, derivada vertical positiva hacia arriba | primeira derivada vertical, gradiente vertical, derivada em Z, derivada vertical ascendente, derivada vertical positiva para cima |
| 2VD — Segunda derivada vertical | second vertical derivative, SVD, 2VD, DZ2, DRVXYZ | segunda derivada vertical, derivada vertical de segundo orden | segunda derivada vertical, derivada vertical de segunda ordem |
| AGC — Control automático de ganancia (RMS local) | AGC, automatic gain control, local RMS normalization | control automático de ganancia, normalización RMS local | controle automático de ganho, normalização RMS local |
| Butterworth de paso alto | Butterworth high-pass, Butterworth highpass, HPF, BTWR | Butterworth pasaaltos, Butterworth de paso alto | Butterworth passa-alta, Butterworth passa-altas |
| Butterworth de paso bajo | Butterworth low-pass, Butterworth lowpass, LPF, BTWR | Butterworth pasabajos, Butterworth de paso bajo | Butterworth passa-baixa, Butterworth passa-baixas |
| Butterworth de paso de banda | Butterworth band-pass, Butterworth bandpass, BTWRB | Butterworth pasabanda, Butterworth de paso de banda | Butterworth passa-banda, Butterworth passa-faixa |
| Butterworth de rechazo de banda (notch) | Butterworth notch, Butterworth band-stop, band reject, BTWRN | Butterworth rechaza banda, rechazo de banda | Butterworth rejeita-faixa, rejeição de banda |
| Continuación descendente — estabilizada | downward continuation, DC, CNDN, stabilized downward continuation | continuación descendente, prolongación hacia abajo | continuação descendente, prolongamento para baixo |
| Corrección de lámina de Bouguer (Bullard A) | Bouguer plate, Bouguer slab, Bullard A | lámina de Bouguer, placa de Bouguer, corrección de Bouguer | lâmina de Bouguer, placa de Bouguer, correção de Bouguer |
| Coseno direccional — paso | directional cosine, DCOS, directional pass, azimuth filter | coseno direccional, paso direccional, filtro azimutal | cosseno direcional, passagem direcional, filtro azimutal |
| Coseno direccional — rechazo | directional cosine, DCOS, directional reject, azimuth filter | coseno direccional, rechazo direccional, filtro azimutal | cosseno direcional, rejeição direcional, filtro azimutal |
| Decorrugación (bandas de líneas de vuelo) | decorrugation, de-corrugation, destriping, flight line noise, microlevelling, microleveling | eliminación de estrías, ruido de líneas de vuelo, micronivelación | remoção de estrias, descorrugação, ruído de linhas de voo, micronivelamento |
| Derivada horizontal direccional | directional derivative, azimuthal gradient, directional horizontal gradient | derivada direccional, gradiente azimutal, gradiente horizontal direccional | derivada direcional, gradiente azimutal, gradiente horizontal direcional |
| Derivada vertical, positiva hacia arriba (FFT configurable) | DRVXYZ, Fourier Z derivative, FFT vertical derivative, upward derivative | derivada vertical espectral, derivada Fourier en Z | derivada vertical espectral, derivada Fourier em Z |
| Derivada — Este (FFT) | DX, DRVXYZ, Fourier X derivative, FFT easting derivative | derivada espectral este-oeste, derivada Fourier en X | derivada espectral leste-oeste, derivada Fourier em X |
| Derivada — Norte (FFT) | DY, DRVXYZ, Fourier Y derivative, FFT northing derivative | derivada espectral norte-sur, derivada Fourier en Y | derivada espectral norte-sul, derivada Fourier em Y |
| Despike radiométrico — mediana/MAD local | despike, spike removal, median absolute deviation, MAD, gamma ray spikes | despike, eliminación de picos, desviación absoluta mediana, picos radiométricos | despike, remoção de picos, desvio absoluto mediano, picos radiométricos |
| DX — Derivada al este (diferencias finitas) | DX, gradient X, DRVXYZ, first horizontal derivative X, east-west derivative | derivada este-oeste, gradiente en X, primera derivada horizontal en X | derivada leste-oeste, gradiente em X, primeira derivada horizontal em X |
| DY — Derivada al norte (diferencias finitas) | DY, gradient Y, DRVXYZ, first horizontal derivative Y, north-south derivative | derivada norte-sur, gradiente en Y, primera derivada horizontal en Y | derivada norte-sul, gradiente em Y, primeira derivada horizontal em Y |
| Filtro adaptado (capa somera / profunda) | matched filtering, layered matched filter, depth separation, spectral matched filter | filtro adaptado, filtro casado, separación espectral por profundidad | filtro casado, filtro adaptado, separação espectral por profundidade |
| Filtro gaussiano de paso alto | Gaussian high-pass, Gaussian highpass, Gaussian residual, GAUS | gaussiano pasaaltos, residual gaussiano | Gaussiano passa-alta, residual gaussiano |
| Fuentes equivalentes — ajustar y continuar grilla regular | equivalent sources, EQL, equivalent layer, upward continuation | fuentes equivalentes, capa equivalente, prolongación ascendente | fontes equivalentes, camada equivalente, continuação ascendente |
| Integración horizontal — Este | X integration, INTGX, horizontal integral X | integración en X, integración horizontal este-oeste | integração em X, integração horizontal leste-oeste |
| Integración horizontal — Norte | Y integration, INTGY, horizontal integral Y | integración en Y, integración horizontal norte-sur | integração em Y, integração horizontal norte-sul |
| Integración vertical (convención positiva hacia abajo) | vertical integration, INTG, inverse vertical derivative, 1/k | integración vertical, antiderivada vertical, inversa de la derivada vertical | integração vertical, antiderivada vertical, inversa da derivada vertical |
| Interpolación de grilla sinc con ventana (Lanczos) | sinc interpolation, Lanczos, band-limited resampling | interpolación sinc, remuestreo Lanczos, remuestreo de banda limitada | interpolação sinc, reamostragem Lanczos, reamostragem de banda limitada |
| Mapa theta — Ángulo theta | theta, theta map, theta angle, cosine theta | mapa theta, ángulo theta, coseno theta | mapa theta, ângulo theta, cosseno theta |
| Mediana circular (disco 2D) | median filter, circular median, disk median, rank filter | filtro de mediana, mediana de disco, filtro de rango | filtro de mediana, mediana em disco, filtro de ordem |
| Paso alto con transición cosenoidal | cosine roll-off, cosine rolloff, raised cosine high-pass, COSN | transición cosenoidal, paso alto de coseno elevado | transição cossenoidal, passa-alta de cosseno elevado |
| Paso bajo con transición cosenoidal | cosine roll-off, cosine rolloff, raised cosine low-pass, COSN | transición cosenoidal, paso bajo de coseno elevado | transição cossenoidal, passa-baixa de cosseno elevado |
| Paso de banda ideal | band-pass, bandpass, BPAS, ideal band filter | pasabanda ideal, paso de banda, filtro de banda | passa-banda ideal, passa-faixa, filtro de banda |
| Pseudogravedad magnética — Integración vertical tras corregir la fase | pseudogravity, pseudo-gravity, GPSD, magnetic to gravity transform | pseudogravedad, transformación magnética a gravedad | pseudogravidade, transformação magnética em gravidade |
| Rechazo de banda ideal | ideal notch, ideal band-stop, band reject, NOTCH | rechazo de banda ideal, supresor de banda | rejeita-faixa ideal, rejeição de banda |
| Regional — Pasa bajos gaussiano | Gaussian low-pass, Gaussian lowpass, Gaussian regional, regional separation, GAUS | gaussiano pasabajos, regional gaussiano, separación regional | Gaussiano passa-baixa, regional gaussiano, separação regional |
| Residual — Campo menos continuación ascendente | residual anomaly, regional residual separation, continuation residual | anomalía residual, separación regional residual, residual por continuación | anomalia residual, separação regional residual, residual por continuação |
| RTE — Reducción al ecuador (IGRF-14 / manual, estabilizada) | reduction to equator, reduction to the equator, reduced to equator, RTE, REDE | reducción al ecuador, reducido al ecuador, reducción al ecuador magnético | redução ao equador, reduzido ao equador, redução ao equador magnético |
| RTP — Reducción al polo (Harmonica manual) | reduction to the pole, reduction to pole, reduced to pole, RTP, reduce to magnetic pole | reducción al polo, reducido al polo, reducción al polo magnético | redução ao polo, reduzido ao polo, redução ao polo magnético |
| RTP — Reducción al polo (IGRF-14 / manual, estabilizada) | reduction to the pole, reduction to pole, reduced to pole, RTP, reduce to magnetic pole | reducción al polo, reducido al polo, reducción al polo magnético | redução ao polo, reduzido ao polo, redução ao polo magnético |
| Suavizado binomial de nueve puntos | Hanning, nine-point smoothing, 3x3 convolution, binomial filter, GRIDHANN | suavizado Hanning, suavizado de nueve puntos, filtro binomial | suavização Hanning, suavização de nove pontos, filtro binomial |
| Susceptibilidad magnética aparente (SI) | apparent susceptibility, SUSC, apparent susceptibility mapping | susceptibilidad magnética aparente, mapa de susceptibilidad aparente | suscetibilidade magnética aparente, mapa de suscetibilidade aparente |
| TDX — Ángulo Tilt horizontal | TDX, horizontal tilt, horizontal tilt angle | inclinación horizontal, ángulo tilt horizontal | inclinação horizontal, ângulo tilt horizontal |
| TGA — Amplitud del gradiente total | analytic signal, analytical signal, ASIG, AS, TGA, total gradient, 3D analytic signal, GRIDASIG | señal analítica, amplitud de la señal analítica, gradiente total | sinal analítico, amplitude do sinal analítico, gradiente total |
| THDR — Derivada horizontal total | horizontal gradient magnitude, HGM, total horizontal derivative, THD, THDR, THG | gradiente horizontal total, magnitud del gradiente horizontal, derivada horizontal total | gradiente horizontal total, magnitude do gradiente horizontal, derivada horizontal total |
| Transformar dirección del campo magnético | magnetic field direction transform, transform from magnetic pole, TRFP, phase transform | transformación de dirección magnética, transformación desde el polo, cambio de fase | transformação da direção magnética, transformação a partir do polo, mudança de fase |
| UC — Continuación ascendente | upward continuation, UC, CNUP, continuation to higher elevation | continuación ascendente, prolongación ascendente, prolongación hacia arriba | continuação ascendente, prolongamento ascendente, continuação para cima |
| Ángulo Tilt | tilt derivative, tilt angle, TDR, TILT, theta, TILTDRV | inclinación, derivada tilt, ángulo tilt, inclinación del campo potencial | inclinação, derivada tilt, ângulo tilt, inclinação do campo potencial |
