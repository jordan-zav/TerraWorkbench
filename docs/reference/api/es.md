# Referencia de API

[English](en.md) · [Español](es.md) · [Português](pt.md)

[Índice del manual](../../manuals/es/README.md)

[Firmas, operaciones y docstrings en inglés](en.md)

Notas editoriales basadas en la implementación.

[API / CLI](../../manuals/es/25_api_workflows.md#package-api)

## _calibration

[_calibration](en.md#_calibration)

**integer_budget**

Valida un presupuesto entero con un mínimo explícito. Se usa para celdas, interacciones o muestras según la operación; el nombre del argumento identifica la magnitud limitada. No estima memoria total.

## basic_processing

[basic_processing](en.md#basic_processing)

**ThinPlateGridder.__init__**

Construye el interpolador TPS a partir de coordenadas y valores, con smoothing y soporte global o por vecinos. Revisar coste y geometría antes de evaluar consultas; los parámetros por defecto no seleccionan una escala geológica.

## channel_filters

[channel_filters](en.md#channel_filters)

**ChannelFilterOptions**

Configuración de filtro 1D: método, dominio, eje, grupos, sensor, continuidad, ventana, cortes y presupuestos. Los campos y defaults se enumeran debajo; validate comprueba compatibilidad.

**ChannelFilterOptions.validate**

Comprueba método y dominio, obligatoriedad del eje temporal/espacial, ventana impar, umbrales, cortes, uniformidad y límite por tramo. Lanza un error si la receta no cumple el contrato.

**ChannelFilterOptions.to_dict**

Serializa los campos de configuración a un diccionario. Conserva valores de receta; no ejecuta filtrado ni añade metadatos de adquisición.

## classic_style

[classic_style](en.md#classic_style)

**classic_fft_size**

Helper de compatibilidad que selecciona un tamaño FFT de la familia implementada. Sus comparaciones históricas tienen un rango probado limitado; el nombre no demuestra equivalencia general con otro motor.

**prepare_independent**

Prepara una grilla con tratamiento biharmónico y extensión explícita, limitado por número de incógnitas. Requiere scikit-image. Es una política de preparación independiente y debe distinguirse de los filtros aplicados después.

**central_valid**

Calcula una diferencia central sobre el eje indicado con espaciado explícito y soporte finito de vecinos. Los bordes no respaldados permanecen ausentes en lugar de inventar una derivada de un solo lado.

## geodesy_diagram

[geodesy_diagram](en.md#geodesy_diagram)

**NorthDirections.grid_to_magnetic_deg**

Ángulo con signo del norte de cuadrícula al norte magnético en grados, cuando ambas direcciones están disponibles.

## geophysical_presets

[geophysical_presets](en.md#geophysical_presets)

**GeophysicalPreset**

Valores predeterminados inmutables para la representación de un producto geofísico.

**normalize_product_id**

Normaliza un identificador de producto para buscarlo en el catálogo de preajustes.

## grid_tools

[grid_tools](en.md#grid_tools)

**directional_filter**

Aplica un notch direccional a una grilla 2D: relleno nearest para calcular, padding reflejado y restauración del soporte original. Devuelve raster y diagnóstico de la diferencia retirada. Los ángulos y filas siguen la convención documentada por el módulo.

**mosaic_files**

Lee de dos a 32 raster distintos, monobanda y norte-arriba, con CRS métrico, resolución y unidades compatibles, para preparar el mosaico según settings. Requiere rasterio y no transforma unidades físicas por su cuenta.

**wavelet_settings**

Valida forma, celda, dirección de corrugación en ejes de grilla, familia wavelet, niveles, fuerza y padding. Devuelve ajustes del método wavelet; los niveles son escalas numéricas, no estratos inferidos.

## gridding_methods

[gridding_methods](en.md#gridding_methods)

**MinimumCurvatureGridder.__init__**

Prepara observaciones y controles de la mínima curvatura experimental, incluidos soporte, desample, tolerancias, tensión, fronteras y solver. Una celda pequeña y un límite de iteraciones no garantizan resolución o convergencia.

**SincGridder.__init__**

Prepara interpolación sinc con coordenadas, datos y espaciado explícito. Radio, blanking y fallback determinan soporte y tratamiento de consultas no respaldadas; revisar el supuesto de muestreo.

**SincGridder.evaluate**

Evalúa consultas con el interpolador sinc construido y respeta su política de soporte y cancelación. No elige un nuevo muestreo ni convierte CRS.

**SincGridder.grid**

Evalúa el interpolador sinc en los ejes X/Y suministrados. Los ejes fijan lattice y tamaño de salida; admite cancelación y progreso.

## inversion

[inversion](en.md#inversion)

**InversionResult**

Contenedor del resultado de una inversión potencial: malla, máscara activa, modelo, predicción, tipo, historia y diagnósticos. Interpretar unidades y flags según el tipo; disponer del contenedor no certifica convergencia o recuperación.

**JointInversionResult**

Contenedor de inversión conjunta con modelos y predicciones de ambos conjuntos, geometría compartida y diagnósticos. Revisar el desajuste individual de cada variable y los criterios internos/externos.

## inversion_cartography

[inversion_cartography](en.md#inversion_cartography)

**AxisGraduation**

Geometría y valores de las marcas de un eje de la jaula en coordenadas del modelo.

**DrapedSurface**

Malla del ráster drapeado y curvas opcionales en las coordenadas del terreno.

## inversion_sections

[inversion_sections](en.md#inversion_sections)

**VolumeSection.coordinates**

Convierte las coordenadas de sección a XYZ físicos sobre el plano o la traza de la cortina.

**VolumeSection.tiles**

Devuelve las cuatro esquinas XYZ y el valor muestreado de cada tesela con valor finito.

**VolumeSection.table**

Devuelve la abscisa de sección, X, Y y Z físicos y el valor muestreado en cada centro de tesela, incluido NoData.

## inversion_workflows

[inversion_workflows](en.md#inversion_workflows)

**save_manifest**

Publica el manifiesto serializable del workflow numérico en la ruta indicada mediante la lógica de guardado del módulo. Es infraestructura de procedencia; no calcula ni verifica por sí sola el modelo físico.

## line_processing

[line_processing](en.md#line_processing)

**residual_statistics**

Resume diferencias de cruces después de las correcciones por línea, con selección keep opcional. Sus estadísticas describen los cruces proporcionados, no el error absoluto del levantamiento.

## magnetic_compensation

[magnetic_compensation](en.md#magnetic_compensation)

**calibrate_tolles_lawson**

Estima la calibración Tolles–Lawson a partir de canal magnético, componentes vectoriales y tiempo. Requiere referencia de campo y confirmación de un contexto de bajo gradiente; conserva ridge y controles de discontinuidades.

**apply_tolles_lawson**

Aplica un modelo Tolles–Lawson existente a canales de campo, vector y tiempo compatibles. Verificar unidades de tiempo, huecos y correspondencia de columnas antes de reutilizar una calibración.

**apply_vector_calibration**

Aplica una calibración vectorial existente a las columnas indicadas. La operación depende del modelo y orden de componentes guardados; no estima de nuevo sus coeficientes ni corrige un datum geográfico.

## magnetic_pipeline

[magnetic_pipeline](en.md#magnetic_pipeline)

**MagneticPipelineOptions**

Opciones de generación de productos magnéticos y controles de preparación. Los campos muestran la receta real del pipeline; no representan parámetros de adquisición inferidos automáticamente.

**MagneticPipelineOptions.validate**

Verifica coherencia de los ajustes del pipeline magnético antes de calcular. Una receta válida sintácticamente todavía requiere unidades, direcciones y datos físicos apropiados.

## multisensor_fusion

[multisensor_fusion](en.md#multisensor_fusion)

**stack_layers**

Apila raster 2D con forma idéntica y construye su máscara finita común. Devuelve valores y máscara; exige soporte compartido suficiente y no registra ni reproyecta capas automáticamente.

**rgb_composite**

Combina exactamente tres capas en RGB adimensional para visualización. Usa límites explícitos o percentiles de soporte común y devuelve los límites empleados; no preserva unidades físicas en el RGB.

**pca_fusion**

Recorta por percentiles, centra y estandariza variables de soporte común, y calcula componentes por descomposición de covarianza. Registra escalas y cargas con signo determinista; las componentes no son clases geológicas.

**anomaly_coincidence**

Calcula coincidencia de anomalías con un umbral percentil declarado sobre capas compatibles. El conteo o producto de coincidencia no es una probabilidad de objeto ni una clasificación de material.

## multisensor_project

[multisensor_project](en.md#multisensor_project)

**vector_operations**

Prepara operaciones vectoriales con archivo, CRS objetivo, bounds y contexto de grillas opcionales. Verifica transformación y soporte con geopandas/PROJ; no confundir reproyección horizontal con transformación vertical.

## operation_jobs

[operation_jobs](en.md#operation_jobs)

**parse_job_parameters**

Decodifica parámetros JSON y resuelve referencias explícitas a arrays previamente cargados. Rechaza estructuras ambiguas o no permitidas; no evalúa expresiones Python ni ejecuta la operación científica.

## paired_flights

[paired_flights](en.md#paired_flights)

**PairOptions**

Hipótesis y criterios de aceptación de pares: método de altura, intervalo de separación, distancia a puntos y política de salida. No incorpora valores de adquisición de un sitio privado; deben ser suministrados por el usuario.

**PairResult**

Contenedor de resultados y soporte de la diferencia de alturas. Consultar los campos y máscaras para distinguir cobertura disponible, separación aceptada y pseudogradiente; no usar solo el array final.

## profile_distance

[profile_distance](en.md#profile_distance)

**along_profile_distance**

Calcula distancia horizontal acumulada en orden de adquisición, en metros. Usa geodesia para un CRS geográfico y conversión de unidades para uno lineal; conserva ausencias y no conecta a través de pares de coordenadas inválidos. Separar las líneas antes de llamar.

## spectral

[spectral](en.md#spectral)

**butterworth_lowpass**

Construye una ganancia radial pasa-bajas a partir de número de onda angular, longitud de onda de corte y orden. Devuelve la transferencia, no una grilla filtrada; revisar unidades y aplicar con el operador FFT.

**butterworth_highpass**

Construye la transferencia radial pasa-altas complementaria según longitud de onda y orden. El corte pertenece al dominio de longitudes de onda definido por el Core, no a Hz de una serie temporal.

**butterworth_bandpass**

Combina cortes de longitud de onda larga y corta para una banda radial Butterworth. Revisar orden y ordenamiento de cortes antes de aplicar; la selección de banda modifica qué escalas se interpretan.

**ideal_bandpass**

Construye una banda radial de transición abrupta entre longitudes de onda. La discontinuidad espectral puede causar oscilaciones espaciales; el nombre ideal no significa ausencia de artefactos.

**vertical_integration_transfer**

Devuelve 1/k para los modos radiales positivos y cero para el modo DC. La integración no recupera el nivel medio que ese modo no contiene.

## spherical_mvi

[spherical_mvi](en.md#spherical_mvi)

**cartesian_from_spherical**

Convierte el vector de parámetros esféricos al layout cartesiano interno, con sus amplitudes y ángulos. No rota entre CRS ni convierte susceptibilidad efectiva en magnetización física.

**spherical_from_cartesian**

Convierte componentes cartesianas a la representación interna de amplitud y ángulos. En amplitud nula o polos, interpretar las cartas y grados de libertad según las salvaguardas del módulo.

**spherical_regularizer**

Construye la regularización de amplitud y ángulos para la malla, máscara activa, referencia y normas suministradas. Es una pieza de bajo nivel del solve esférico; no debe sustituirse por una regularización escalar ignorando las unidades mixtas.

**run_spherical_mvi**

Ejecuta MVI esférica por etapas con presupuesto cartesiano inicial, amplitud máxima, normas angulares y estrategia IRLS explícitos. Consultar opciones y diagnósticos del motor principal; completar etapas no demuestra recuperar la dirección geológica verdadera.

## survey_correction_pipeline

[survey_correction_pipeline](en.md#survey_correction_pipeline)

**MagneticCorrectionOptions**

Receta de correcciones magnéticas de adquisición y sus canales auxiliares. Validar tiempos, unidades, grupos y soporte de base antes de aplicarla a otro dataset.

**MagneticCorrectionOptions.validate**

Comprueba los controles de la receta de corrección y rechaza valores o combinaciones incompatibles. No certifica la calidad de estación base ni estima metadatos ausentes.

## survey_grid_pipeline

[survey_grid_pipeline](en.md#survey_grid_pipeline)

**run_magnetic_grid_pipeline**

Coordina el procesamiento de canales de una base y su publicación sobre una grilla plantilla. La geometría, corrección y opciones son explícitas; conservar soporte, versiones y controles de cancelación.

## survey_processing

[survey_processing](en.md#survey_processing)

**grid_survey**

Kernel de gridding por tiles con core, halo, radio y callbacks suministrados por el coordinador. Las opciones pueden distinguir direcciones; no es una llamada que elija automáticamente CRS, resolución y modelo físico.

## survey_recipes

[survey_recipes](en.md#survey_recipes)

**prepare_channel_step**

Prepara una fórmula o filtro de canal desde un nodo de linaje. Verifica base y versiones actuales, sin sustituir silenciosamente entradas nuevas. Devuelve un plan para revisión, no lo ejecuta por sí solo.

## survey_store

[survey_store](en.md#survey_store)

**Formula.__init__**

Analiza y valida la expresión en el lenguaje aritmético restringido de canales. Identifica dependencias y rechaza operaciones no permitidas; no usa eval de Python.

**Formula.calculate**

Evalúa el árbol validado sobre un diccionario de arrays de canal. El llamador conserva responsabilidad por alineación y unidades; el resultado no reordena ni une filas.

**SurveyStore**

Almacén de catálogo SQLite y versiones Parquet con lectura selectiva. Mantener catálogo y archivos de datos coherentes; las APIs públicas usan identificadores de base y canal, no rutas arbitrarias dentro del catálogo.

**SurveyStore.__init__**

Abre un workspace existente o crea uno con create verdadero. El modo de creación exige un destino válido y evita tratar una carpeta de datos previa como una base nueva.

**SurveyStore.databases**

Lista las bases registradas y sus metadatos del catálogo. No carga todos los valores de sus canales.

**SurveyStore.channels**

Consulta canales y su versión actual para una base. Usar version_id para fijar entradas revisadas; un nombre por sí solo no identifica contenido inmutable.

**SurveyStore.history**

Consulta el historial de eventos de la base. Complementa el grafo de linaje; no constituye una prueba independiente de corrección científica.

**SurveyStore.import_file**

Importa un archivo a una base nueva, por lotes y con opciones de texto revisadas cuando se proporcionan. Conserva el original y publica datos completos junto al catálogo; verificar conteos y unidades después de cargar.

**SurveyStore.derive**

Calcula una fórmula como versión derivada con unidad y dependencias. expected_versions comprueba entradas revisadas y new_channel_only evita reemplazar un nombre existente cuando se exige salida nueva.

**SurveyStore.rename_channel**

Cambia el nombre y, si se solicita, la etiqueta de unidad del canal. Cambiar la unidad registrada no convierte numéricamente sus valores; una conversión física debe ser una transformación explícita.

**SurveyStore.configure_geometry**

Asocia canales X/Y y definición de CRS al catálogo de la base. Asigna significado espacial, sin reproyectar coordenadas ni transformar elevaciones.

**SurveyStore.export_csv**

Exporta las columnas seleccionadas a un destino nuevo, con filtros de filas opcionales y procesamiento por lotes. Mantener aparte receta, CRS y unidades si el receptor del CSV no conserva esos metadatos.

## survey_text_import

[survey_text_import](en.md#survey_text_import)

**ColumnSpec**

Definición revisable de una columna de texto: nombre, tipo y demás opciones declaradas. Sus campos forman parte de la receta de conversión, no se deben inferir a partir del nombre únicamente.

**TextImportOptions**

Receta de parser de surveys: codificación, delimitadores, filas, comentarios, ausencias y especificación de columnas. La inspección propone estos campos sobre una muestra; el usuario revisa el formato completo.

**TextImportOptions.to_dict**

Convierte las opciones y columnas del parser en una estructura serializable para revisar o conservar la receta.

**TextImportOptions.validate**

Comprueba coherencia del parser, índices de filas, modos y columnas. Una configuración válida todavía puede encontrar datos mal formados más adelante en el archivo.

**convert**

Convierte un token según su especificación de columna y reglas de nulos/decimales. El tipo textual conserva identificadores que perderían información al convertirse a número.

**parsed_rows**

Itera filas convertidas de un survey con sus opciones explícitas. Respeta estructura, comentarios y cancelación; no carga toda la base para inspeccionar una sola fila.

**preview**

Genera una vista acotada de filas usando la receta de importación. El límite de preview no prueba que el resto del archivo tenga la misma estructura.

**arrow_batches**

Convierte filas a lotes Arrow del tamaño indicado para almacenamiento selectivo. Requiere PyArrow y conserva tipos y ausencias definidos por el parser.

## terrain_tree_walk

[terrain_tree_walk](en.md#terrain_tree_walk)

**get_builder**

Obtiene de manera perezosa el constructor compilado del árbol de terreno mediante Numba. Es infraestructura del método adaptativo, no una API de corrección completa en sí misma.

**get_walker**

Obtiene el recorrido compilado que evalúa el árbol de terreno. El módulo evita una caché de compilación en disco fuera del entorno del llamador; las tolerancias físicas pertenecen al método que lo invoca.

## text_import

[text_import](en.md#text_import)

**inspect_text**

Inspecciona una tabla con la API histórica de pandas y opciones explícitas de separador, codificación, encabezado y ausencias. No es el mismo contrato que survey_text_import para workspaces.

**csv_options**

Traduce el resultado de inspección tabular a opciones del lector. Verificar sus valores antes de reutilizarlos en otro archivo; no mezclarlo con TextImportOptions del parser de surveys.

**read_text_table**

Lee una tabla mediante el lector histórico con nrows opcional. Requiere el extra tables; cargar toda la tabla puede consumir más RAM que el procesamiento de canales por lotes.

## vector_grid_audit

[vector_grid_audit](en.md#vector_grid_audit)

**polygon_samples**

Extrae soporte raster dentro de una geometría poligonal válida sobre una grilla norte-arriba. Revisa ventana, máscara y cobertura; no reproyecta el polígono a partir de un CRS supuesto.

**prepared_samples**

Muestrea con índices poligonales ya preparados y resume celdas esperadas, válidas y fracción de cobertura. La preparación debe corresponder al mismo lattice; no reutilizarla tras cambiar transformación o forma.
