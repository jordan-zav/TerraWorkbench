# 7. Cruces, nivelación e interpolación

[English](../en/07_leveling_gridding.md) · [Español](../es/07_nivelacion_gridding.md) · [Português](../pt/07_nivelamento_interpolacao.md)

Cuando la solicitud supera el límite, use el tamaño de celda sugerido o reduzca la extensión. El diálogo de Processing ofrece **Continuar solo esta vez**. Para autorizar explícitamente una ejecución desde el formulario, un modelo o un lote, active **Permitir grillas grandes de mínima curvatura** en Parámetros avanzados. Las grillas grandes pueden requerir mucha más memoria y tiempo.

## Orden del procesamiento

La nivelación intenta reducir diferencias entre líneas de un levantamiento ya corregido en tiempo y adquisición. El gridding estima un campo sobre una malla; no arregla por sí mismo errores de lag, estación base o altura. Revisar primero la geometría de líneas, la calidad de cruces y su conectividad.

En un cruce, la diferencia entre observaciones comparables restringe correcciones relativas. Una red desconectada o sin ancla no define un datum absoluto. Los ajustes robustos constantes o polinómicos reducen la influencia de algunos residuos, pero el grado y las líneas aceptadas siguen siendo decisiones del usuario. Registrar cruces rechazados, correcciones estimadas y residuos por línea.

## Validación cuantitativa de la interpolación

En un vuelo sintético de cinco millones de observaciones sobre 100 líneas, la grilla de 159 197 celdas a 25 m presentó un RMS de 0,000355 para la mínima curvatura con tensión 0,1 y de 0,000282 para el bidireccional PCHIP, en unidades del campo analítico. Los cálculos tomaron 35,2 y 2,25 s respectivamente, con picos de memoria de proceso de 412,5 y 389,7 MiB. Se midió una geometría regular, con los datos ya en memoria y sin contabilizar la exportación del raster. El error transversal dependiente de la fase de vuelo siguió siendo medible.

El solver multinivel tiene un límite predeterminado de 500 000 nodos de trabajo, incluidos los márgenes. Una extensión cuadrada de 50 km a 25 m requiere 4 020 025 nodos. El programa informa el límite y sugiere una celda de al menos 71,5 m para esa extensión. La comparación externa queda pendiente de autorización para divulgar resultados. [Briggs (1974)](https://doi.org/10.1190/1.1440410) · [Smith y Wessel (1990)](https://doi.org/10.1190/1.1442837)

## Elección de interpolador

| Método | Qué controla el resultado | Precaución |
| --- | --- | --- |
| Vecino más cercano | Distribución de puntos | Discontinuidad entre dominios de vecinos |
| IDW | Potencia, vecinos, radio | Alta densidad de línea puede dominar |
| TPS global | Suavidad y soporte completo | Coste de sistema denso |
| TPS local | Vecindario y suavidad | No equivale al ajuste global |
| Mínima curvatura experimental | Malla, iteración y convergencia | Verificar residuos y límites; no asumir equivalencia propietaria |
| Sinc | Muestreo y soporte | No recupera detalle no adquirido |
| Kriging ordinario | Variograma, vecinos, nugget | Modelo estadístico debe justificarse |
| Fuentes equivalentes | Profundidad de fuentes y damping | Problema físico regularizado, no interpolación neutra |

Reducir el tamaño de celda puede mejorar la representación visual sin aumentar resolución física. Definir extensión, origen y celda antes de comparar productos. Para una comparación numérica, las dos grillas necesitan exactamente la misma retícula de muestreo o un remuestreo documentado.

## Gridding de líneas de vuelo

En Processing, abra **Interpolar puntos de levantamiento a GeoTIFF**. Seleccione un canal numérico, un SRC proyectado y, para el método bidireccional, el campo que identifica las líneas de producción. Excluya líneas de amarre, giros y líneas de orientación incompatible. Con identificadores de línea y celda automática, el tamaño se calcula dividiendo la mediana del espaciado transversal por 4 o 5. Sin el campo de línea, se usa la densidad de puntos.

El método bidireccional interpola linealmente a lo largo de cada perfil. Las ejecuciones bidireccionales nuevas usan por defecto el cúbico natural entre perfiles, con cuatro intervalos de trabajo por celda de salida y remuestreo cúbico a los ejes del SRC. Une tramos de vuelo casi colineales y mantiene los límites de huecos y de cobertura. Para reproducir los ajustes históricos, seleccione lineal o PCHIP con una subdivisión. Puede dejar que se estime el azimut o introducir uno medido respecto al norte de grilla. La tendencia opcional ajusta un plano, interpola los residuos y repone el plano.

En la CLI del núcleo, ejecute el comando grid con una receta JSON que incluya coordinates, values, line_ids, x_axis e y_axis para la interpolación bidireccional. Las opciones incluyen cross_method, working_factor, line_azimuth y las distancias de soporte. Use cell_size en la receta existente de mínima curvatura.

La mínima curvatura con tensión usa restricciones fuera de nodo de Briggs, refinamiento grueso a fino y condiciones naturales discretas en el borde. Revise los metadatos de convergencia del GeoTIFF. Desactive el promedio por celda para seleccionar directamente la observación más próxima a cada nodo en cada nivel cuando la densidad a lo largo del vuelo es alta.

Los valores nulos y no finitos se excluyen. Indique un valor nulo numérico si el canal usa un código finito. Combine una distancia máxima con el polígono **survey_boundary** generado por el mapa del levantamiento para asignar NoData fuera del soporte. El polígono conserva islas y huecos y se transforma al SRC de salida. El límite de distancia se mide desde el centro de celda a las observaciones válidas.

## Validación espacial

Reservar bloques o líneas antes de seleccionar parámetros del interpolador. Medir error en puntos no usados y observar su localización; un RMS global puede ocultar extrapolación mala en bordes. La validación aleatoria entre puntos muy cercanos de la misma línea puede ser excesivamente favorable.

Un variograma empírico depende de distancia, bins, tendencia, pares disponibles y anisotropía. Un modelo de variograma no convierte el kriging variance en incertidumbre total de adquisición o de interpretación. Las fuentes equivalentes necesitan fuentes separadas de los receptores, unidades y superficie de predicción explícitas.

## Micronivelación

Se usa después de correcciones principales y nivelación de cruces, para tratar corrugación direccional residual. Comparar la corrección retirada con la amplitud y orientación de estructuras reales. Cambiar azimut, cutoff o máscara puede modificar la señal geológica, especialmente si es paralela al vuelo.

En Trabajo conectado del levantamiento, revise la corrección máxima en unidades del campo y el ancho gaussiano a media altura del suavizado longitudinal de cada línea. El tope automático usa el percentil 75 del valor absoluto de las medianas de corrugación por línea y queda limitado por el RMS de los cruces aceptados cuando existe. El ancho propuesto es dos veces el espaciado de vuelo, con 500 m cuando falta el espaciado. La herramienta de raster usa el percentil 75 de la corrugación absoluta del raster y admite un RMS de cruces opcional. Revise el porcentaje topado antes de suavizar, la energía cuadrática media retirada en unidades del campo al cuadrado y el aviso si el pico supera el RMS de cruces.

Empiece con el tope automático, que se indica con −1, y revise el Ángulo Tilt y el relieve sombreado con dos azimuts de luz. Si quedan franjas paralelas a los vuelos, suba el tope a 1,5 veces el valor automático, que aparece en los resultados del paso. Un tope en unidades del campo no se traslada de un levantamiento a otro. El automático es de 3,92 nT en [Kemess](../../guides/es/search_iii_kemess.md), donde los cruces cierran a 7,7 nT, y de 0,01 nT en [Altiplano](../../guides/es/altiplano_low_latitude.md), donde cierran a 0,2 nT. Un tope de 6 nT mejora el primer mapa y retira anomalías reales del segundo. Compare líneas de control reservadas antes y después del cambio.

Las correcciones por línea, superficie aplicada y producto final deben conservarse como salidas distintas. Un aspecto más suave no es un criterio suficiente de aceptación.

Detalles en [interpolación](../../reference/methods/interpolation_methods.md), [pipeline básico](../../guides/technical/basic_processing_migration.md), [fuentes equivalentes y métodos](../../reference/methods/core_implementation_scope.md) y [extensiones de geostatística](../../validation/reports/2d_extensions.md).

Ensayo histórico con corrección sin tope. En un levantamiento sintético con líneas cada 200 m y celdas de 25 m, el par 750 × 2 500 m redujo el RMS de las franjas un 90,0 % y conservó entre el 91,7 % y el 98,4 % del pico verdadero de los blancos compactos de 300 a 1 200 m. El lineamiento a 4° del vuelo retuvo el 76,3 % de su pico. Los antiguos valores fijos de 100 × 1 000 m redujeron las franjas solo un 0,2 % para ese espaciamiento. Un blanco de 150 m situado entre vuelos llegó a la grilla de apoyo con el 34,2 % del pico verdadero, lo que muestra la dependencia del muestreo transversal.

El trabajo conectado propone 3,75 veces el espaciado medido entre líneas de producción en sentido transversal y 12,5 veces en sentido longitudinal. Redondea a los 50 m más cercanos, con un mínimo de 50 m. Si falta el espaciado, propone 750 m transversales y 2 500 m longitudinales. Revisa estos valores iniciales con la geometría del levantamiento y el componente retirado.

![Micronivelación direccional con corrección máxima de 6 nT y suavizado longitudinal.](../../guides/images/kemess-visual-es-06-micro.png)

## Implementación relacionada

[line_processing](../../../terraworkbench_core/line_processing.py), [gridding_methods](../../../terraworkbench_core/gridding_methods.py), [survey_processing](../../../terraworkbench_core/survey_processing.py), [survey_grid_pipeline](../../../terraworkbench_core/survey_grid_pipeline.py), [equivalent_sources](../../../terraworkbench_core/equivalent_sources.py), [geostatistics](../../../terraworkbench_core/geostatistics.py)

## Nivelación conectada por cruces

En un trabajo magnético conectado, se acepta la máscara de controles en **Controles, lag y rumbo** y se abre Nivelar con controles aceptados. **Constante por línea** sigue siendo el modo predeterminado. Un peso positivo de vecindad penaliza los saltos entre vuelos con solape.

En **Variable a lo largo de la línea**, se indica la cota de observación en metros con un datum vertical común y coordenadas proyectadas en metros. El ajuste estima constantes de vuelos y controles y un término local en los vuelos. La incertidumbre combina en cuadratura 2 nT de ruido base, 3 m de error de posición por el gradiente local y 0,5 nT/m por la diferencia de cota. Un cruce se clasifica como fiable hasta 6 nT. La ponderación de Huber limita los residuos grandes. La correlación exponencial mantiene continua la corrección local entre el primer y el último cruce fiable. La corrección se interpola en nudos y vuelve a la constante a 1 km de cada extremo.

La decisión usa la mediana de todos los controles reservados. Un error presente solo en un sector toca pocos controles y puede quedar sin corregir aunque sea real. Conviene revisar las zonas tranquilas con luz a través de las líneas y comparar los sentidos de vuelo en ese sector.

La validación anidada reserva controles completos y compara la mediana absoluta de los desajustes centrados en cruces fiables. Se conserva la constante ponderada si la ganancia mediana por pares es de hasta 0,05 nT, queda dentro de la variación estimada entre particiones o se evaluaron menos de cuatro controles. Se revisan cuántos controles mejoran, la ganancia mediana, la variación entre particiones, las incertidumbres, la corrección máxima y el canal de corrección por punto. Véase [Kemess](../../guides/es/search_iii_kemess.md).

![Ajuste robusto de constantes y opción de nivelación magnética variable ponderada por incertidumbre y validada con controles completos.](../../guides/images/kemess-visual-es-05-level.png)

## Interpolación con gradiente transversal medido

Seleccione **Cúbico natural con gradiente transversal medido (mezcla del 25 %)** y un canal numérico en nT/m como **transgrad**. El algoritmo alinea su signo con el campo interpolado. En cada nodo con medida, la pendiente medida aporta el 25 % y la pendiente del cúbico natural aporta el resto. Si falta la medida, se usa la pendiente del cúbico natural. La opción anterior de gradiente PCHIP sigue disponible para reproducir recetas.

![Formulario cúbico natural con cuatro subdivisiones y azimut de vuelo de 55°.](../../guides/images/kemess-visual-es-07-grid.png)

![Modo opcional con gradiente transversal medido.](../../guides/images/kemess-visual-es-07-grid-gradient.png)

![Grilla cúbica natural de 50 m del residual micronivelado de vuelo en QGIS.](../../guides/images/kemess-visual-es-07-grid-result.png)

---

[Índice](README.md) · [Anterior](06_perfiles_qc.md) · [Siguiente](08_filtros_espaciales.md)

Crear grilla del canal seleccionado abre un formulario con parámetros que cambian según el método, CRS proyectado, celda automática visible y exclusión de líneas de control; Avanzado abre Processing completo.


## Cómo distinguir artefactos

| Artefacto | Aspecto y comprobación | Qué evitar |
|---|---|---|
| Error de nivelación | Franjas continuas a lo largo de toda la línea, más visibles en zonas tranquilas. Comparar perfiles vecinos, residuos de cruce y sentidos de vuelo por sector. | Ajustar cada línea hasta cerrar cruces afectados por gradiente o altura. |
| Cuentas | Una por línea sobre anomalías fuertes y oblicuas. Comparar la grilla con los perfiles originales y repetir con otro interpolador transversal. | Aplicar micronivelación para ocultar un efecto de interpolación. |
| Textura de ruido en Ángulo Tilt | Textura en zonas de baja Amplitud del gradiente total (TGA). Comparar con la TGA y la escala de ruido declarada. | Interpretar contornos de bajo gradiente como contactos sin revisar el campo. |
| Peine de celdas | Patrón alineado con la grilla que sigue un borde o aparece tras la transformada. Comparar el campo y el producto con otra extensión o margen. | Confundir la periodicidad de la celda con la separación entre vuelos. |

Véanse los tutoriales de [Altiplano](../../guides/es/altiplano_low_latitude.md) y [Kemess](../../guides/es/search_iii_kemess.md).

### Medidas para decidir

En Trabajo conectado o en la cadena guiada, abrir **Control de calidad**. El mismo formulario está en **DEM del levantamiento y control Copernicus**. Los avisos son diagnósticos opcionales. Se conservan los datos y productos de la receta.

1. **Separación y altura.** Seleccionar líneas de vuelo y confirmar que el radar o láser mide altura sobre el terreno. En cada estación se usa la mayor separación transversal disponible hacia una línea vecina con solape. Los límites entre zonas se indican en metros. La alternativa resta la elevación a la altitud en una referencia vertical común y rotula la altura como estimada. Reid usa altura sobre las fuentes magnéticas, con razones de hasta 2 para campo total y hasta 1 para gradientes. [Reid (1980), tabla 2](https://doi.org/10.1190/1.1441102).
2. **Cruces.** Revisar el gradiente local y la diferencia de altura en una referencia vertical común. La revisión orientativa marca cada medida por encima de Q3 + 1,5 rangos intercuartílicos, con al menos ocho cruces válidos para esa medida. La incertidumbre usa el modelo de la nivelación variable. Se preservan los cruces y las decisiones de nivelación.
3. **Micronivelación.** Comparar el RMS de la corrección con el RMS de cruces y la amplitud P95–P05 del campo. Criterio orientativo de corrección despreciable, hasta el 10 % del RMS de cruces y hasta el 1 % de la amplitud. En Altiplano se documentaron 0,013 nT frente a 0,196 nT. El tope automático se ha probado en dos levantamientos.
4. **Ángulo Tilt.** Solicitar el ráster opcional de revisión. El valor 1 marca las celdas donde la TGA es igual o inferior a la escala de ruido indicada. Como propuesta orientativa puede usarse el RMS de cruces dividido por la menor dimensión de la celda. Se conserva el Ángulo Tilt principal. En Desktop, indicar noise_scale o crossover_rms en los parámetros de Ángulo Tilt para guardar un GeoTIFF separado.
5. **Datum horizontal.** Comparar la altitud barométrica menos el radar con el modelo de elevación. Revisar el desplazamiento, la dispersión antes y después, la incertidumbre orientativa y los ajustes por sentido de vuelo. La separación por sentido ayuda a reconocer el retardo del altímetro. Las operaciones EPSG compatibles solo se listan para el datum propuesto. El relieve plano y los ajustes poco determinados dan una prueba inconcluyente.
6. **Sentidos de vuelo.** Definir sectores tranquilos, azimut y uno o más canales en nT. La diferencia es del sentido positivo (hacia el azimut) menos el opuesto. Se usa la mediana de comparaciones con las dos líneas vecinas que vuelan en sentido contrario. El formulario exige 600 m de solape, muestrea a 25 m e informa la incertidumbre orientativa y el número de líneas centrales usadas y disponibles. El límite de gradiente es opcional. Conviene empezar sin él, porque una pendiente regional suave puede superar un límite estricto y ocultar una diferencia real. En el suroeste de Kemess la diferencia es de −6,0 ± 1,1 nT con 22 líneas y de −3,3 ± 1,3 nT con las 6 que deja un límite de 0,025 nT/m. Con menos de cuatro tripletes o un solo sentido central, la prueba es inconcluyente.

### Modelo de elevación

Un modelo digital del terreno (DTM) representa solo el suelo. Un modelo digital de superficie (DSM) incluye objetos sobre él. En orden de preferencia, usar levantamiento topográfico o GNSS, DTM de LiDAR con puntos clasificados como suelo, DTM de fotogrametría de dron con puntos de control y, como opción regional, Copernicus. La fotogrametría es fiable en terreno despejado y limitada bajo vegetación densa, pues la cámara no ve el suelo. Revisar fecha, datum horizontal y referencia vertical del modelo local y declarar si es DTM o DSM.

Copernicus GLO-30 es un DSM de aproximadamente 30 m. Incluye copas y edificios y suaviza relieve abrupto, por lo que la altura libre estimada puede resultar menor que la real. El producto indica un error vertical absoluto inferior a 4 m (LE90), una especificación del producto que no caracteriza la altura sobre el suelo local. Antes de descargar, se muestra la fuente y el área con margen de búsqueda. Solo se envía la extensión del área. También se puede elegir un archivo local o seguir sin modelo. Con radar o láser confirmado, la razón de muestreo se obtiene directamente. [Especificaciones de Copernicus](https://dataspace.copernicus.eu/explore-data/data-collections/copernicus-contributing-missions/collections-description/COP-DEM).

## Historial de procesamiento y privacidad

Abre TerraWorkbench → Ver historial de procesamiento desde el menú contextual de la capa. También puedes abrir el historial desde Bases de levantamientos, Flujo de trabajo TerraWorkbench y el visor de inversión. Selecciona un paso para ver las etiquetas, las opciones y las unidades de sus parámetros, junto con los avisos y el registro local. El resumen copiado, el informe exportado y Propiedades de capa → Información de QGIS también muestran los parámetros legibles. Activa **Mostrar nombres internos** para consultar los identificadores y valores registrados en el visor, el resumen y el informe. El JSON exportado siempre conserva los identificadores y valores registrados.

![Historial de procesamiento con los parámetros legibles del ángulo Tilt](../assets/es/processing-history.png)

**Cargar como receta** añade los filtros compatibles en serie a la pila, en el orden registrado. Selecciona un ráster de entrada o usa el ráster de origen si sigue cargado en el proyecto. Revisa los avisos sobre filtros no disponibles o pasos que la pila no puede ejecutar. El botón se desactiva cuando el historial no contiene filtros.

Los GeoTIFF conservan su historial al copiarlos. Conserva el archivo hermano .provenance.json cuando pases la grilla por software que pueda descartar sus metadatos. Puedes copiar el resumen y exportar JSON, Markdown o texto.

Por defecto, el historial portátil guarda nombres de archivo y rutas relativas a la base. En Configuración → Procesamiento puedes habilitar las rutas completas para nuevas salidas. Los registros de texto pueden contener rutas completas. Permanecen en la carpeta logs de la base y puedes borrarlos desde la configuración.

### Pruebas de la grilla

En **Control de calidad**, elija la prueba. Puede indicar dónde guardar los resultados.

- **Vista de revisión de la grilla.** Seleccione un ráster y la base del levantamiento o la capa de líneas del formulario. Elija el canal de línea, revise el azimut propuesto y active las trazas si hacen falta. La luz transversal resalta franjas paralelas a las líneas de vuelo. Los dos relieves comparten una misma exageración, tomada de la mediana del gradiente del campo. En **Realce del relieve**, Zonas tranquilas destaca franjas débiles y Anomalías fuertes conserva el detalle donde la amplitud es alta.
- **Comparar dos grillas.** Seleccione dos rásteres con el mismo SRC y unidad. Revise la malla propuesta a partir de la intersección y la celda mayor. Indique un umbral o use el error mediano o el RMS de la última prueba de líneas de la sesión. Unas pocas anomalías fuertes pueden elevar el RMS; en ese caso el error mediano describe mejor la mayor parte del levantamiento. Con umbral cero se genera solo el mapa de diferencia. El desacuerdo marca dónde la diferencia absoluta supera el umbral. La diferencia no dice cuál de las dos grillas es correcta.
- **Retirar líneas completas.** Seleccione la base y los canales. Use los controles aceptados o retire una de cada N líneas de producción para ensayar una separación mayor. Tome los ajustes del ráster de referencia o del formulario de grillado. Revise celda, extensión y paso del gradiente. Puede comparar con un segundo interpolador en la misma área y con los mismos límites de distancia. Con líneas de control, el error suma el grillado, la nivelación y las diferencias de altura de vuelo. Con líneas de producción, cada línea retirada duplica la separación local, por lo que se duplican los límites de distancia y el error supera al de la grilla final.

![Vista de revisión de la grilla en QGIS.](../assets/es/grid-check-review.png)

En las dos pruebas numéricas se puede seleccionar una capa de polígonos y su campo de nombre para obtener estadísticas por sector. Se informan el error mediano absoluto, el RMS, el sesgo y la cobertura. Los mapas se cargan en el proyecto. Si se eligen ajustes con la prueba, resérvense líneas independientes para evaluar esa elección.

En **Avanzado** se importa una receta o se exporta para repetirla con terraworkbench survey-advice, indicando la prueba y el NPZ generado cuando corresponda.
