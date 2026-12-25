# Radiometría aérea conectada en QGIS

![Flujo radiométrico desde ventanas crudas o concentraciones publicadas hasta mapas ternarios](../images/es-workflow-radiometry.svg)

> **Validado con levantamientos aéreos** · Se comprobó la cadena conectada de ventanas del IAEA-TECDOC-1363 en Hydraulic. K, eU y eTh en línea dieron r > 0,994 con el radón suministrado y la receta narrativa a 110 m. En Tellus A9 se validó la interpolación desde concentraciones publicadas frente a las grillas oficiales de 50 m (r de K/eU/eTh = 0,9903/0,9979/0,9924). El radón ascendente requiere calibración específica de la aeronave. NASVD de 256/1024 canales pertenece al flujo espectral independiente.

[English](../en/radiometry_workflow.md) · [Español](../es/radiometry_workflow.md) · [Português](../pt/radiometry_workflow.md)

[Recorrido visual con datos de Hydraulic y Tellus A9](hydraulic_radiometry.md)

Prepara un trabajo revisado que pasa de ventanas gamma aéreas a concentraciones, tasa de dosis, razones y una grilla de potasio. El trabajo publica versiones alineadas de los canales y registra entradas, parámetros e historial de procesamiento. Las capturas de QGIS 3.44.12 usan los datos didácticos CC0 y los ejemplos identificados de Tellus A9.

Importa el [CSV sintético](../../../sample_data/synthetic/radiometry_workflow.csv) en un espacio de levantamiento. Asigna X e Y en metros en WGS 84 / UTM 31N (EPSG:32631), line como texto y time_s como reloj en segundos. Usa control_mask como máscara de líneas de control aceptadas. Las cuatro ventanas crudas y los canales cósmico y de radón están en cps, live_ms en ms, clearance_m en m, temperature_c en °C y pressure_kpa en kPa. Las columnas true_* aportan valores independientes para cotejar los resultados.

Abre el diálogo de trabajos conectados para la base importada. Agrega los pasos en el orden indicado y revisa los selectores en cada formulario. K, eU y eTh preseleccionan las salidas anteriores disponibles. Elige la versión correspondiente de conteo total para obtener su tasa y dosis. Conserva con la receta la calibración del detector y el despeje de referencia del levantamiento.

## Usar la cadena guiada

En el trabajo conectado, selecciona **Radiometría** y pulsa **Añadir cadena guiada…**. Indica si son ventanas crudas de tasas o concentraciones publicadas. Con ventanas crudas, usa las calibraciones de la adquisición al revisar las correcciones. Con controles aceptados, se puede nivelar cada radioelemento por separado antes de interpolar y generar el ternario RGB.

La lista indica el orden y el propósito de cada paso. Si falta un canal o un requisito, el paso queda desmarcado e indica qué falta. Pulsa **Revisar pasos seleccionados** y comprueba los canales y parámetros propuestos. Cada formulario muestra el avance y requiere confirmación antes de **Aceptar paso**. **Omitir** recalcula las propuestas de los pasos restantes. **Detener** permite conservar los pasos aceptados o descartar lo que añadió la guía. Guarda y ejecuta la receta revisada desde el trabajo conectado.

![Lista ordenada de pasos en el ejemplo de gravimetría](../images/guided-es-list.png)

![Revisión de un paso en el ejemplo de gravimetría](../images/guided-es-step.png)

## QC de canales radiométricos

Vincula raw_k, raw_u, raw_th, raw_total, cosmic, radon y live_ms. Usa el intervalo inicial de 1000 ms. Los bits 1, 2, 4 y 8 marcan ventanas elementales, tiempo vivo, radón y ventanas auxiliares inválidos. Las filas marcadas conservan su posición con valores vacíos en los canales del paso.

![Control de calidad de canales](../images/radiometry-es-qc.png)

## Tiempo vivo / tiempo muerto

Elige tiempo vivo medido, conserva 1000 ms y selecciona las versiones del QC. El denominador es el tiempo vivo en milisegundos. La alternativa no paralizable usa la tasa total del detector y un tiempo muerto calibrado en segundos. Su valor inicial es cero. El proxy suministrado de radón ya está expresado en cps corregidas por tiempo vivo.

![Tiempo vivo](../images/radiometry-es-live.png)

## Fondo de aeronave y cósmico

Usa las versiones de tiempo vivo y vincula line y time_s. Fija la longitud Hann cósmica en 5. Para K/eU/eTh/TC indica fondos de aeronave de 9 / 6 / 4 / 85 cps y pendientes cósmicas de 0,05 / 0,04 / 0,03 / 0,8 cps/cps. La longitud Hann inicial de 1 conserva las muestras. El filtro usa extremos reflejados y tramos contiguos. El salto de reloj inicial es 2 s. Los fondos y pendientes comienzan en cero.

![Fondo de aeronave y cósmico](../images/radiometry-es-background.png)

## Radón atmosférico

Elige el radón suministrado del U descendente y vincula el proxy. Introduce 0,8 / 0,09 / 12 cps/cps para K/eTh/TC. La respuesta de U es 1 por definición. Las otras respuestas e interceptos comienzan en cero. La alternativa ascendente usa U, Th y U ascendente con fondo de aeronave y cósmico ya corregido, coeficientes a₁, a₂, aᵤ, aₜₕ, bᵤ y bₜₕ y longitudes Hann independientes. Introduce la calibración medida y usa la línea y el tiempo para acotar el filtro.

![Radón atmosférico](../images/radiometry-es-radon.png)

## Separación Compton

Vincula clearance_m para los gradientes. Usa α = 0,22, β = 0,38, γ = 0,70, a = 0,05, b = −0,001 y g = 0,002. Los coeficientes de respuesta comienzan en cero. Los gradientes iniciales de α, β y γ son 0,00049 / 0,00065 / 0,00069 por metro, según la tabla 5.1 del OIEA. Puedes indicar otros gradientes de calibración. Si dejas el despeje vacío, se evalúan los coeficientes a altura cero.

![Separación Compton](../images/radiometry-es-stripping.png)

## Altura STP y atenuación

Elige un modo e introduce la altura de referencia y las magnitudes positivas de atenuación. Para el ejemplo, usa presión medida con clearance_m, temperature_c y pressure_kpa, referencia de 120 m STP y 0,009 / 0,008 / 0,007 / 0,006 m⁻¹ para K/eU/eTh/TC.

- **Despeje STP precalculado** usa directamente la altura efectiva en metros, por ejemplo RALT_STP, E_HGT o H_STP.
- **Presión medida** combina despeje radar en metros y temperatura del aire en °C con un canal de presión en kPa o hPa. Selecciona el campo de la unidad declarada.
- **Altitud de presión ISA** usa el despeje radar, la temperatura del aire y la altitud de presión en metros, por ejemplo BARO de Tellus A9. La troposfera ISA usa P = 101,325 × (1 − 0,0065 × h / 288,15)^5,25588 kPa, entre −2.000 y 11.000 m. Introduce la altitud de presión como h. La referencia STP es 0 °C y 101,325 kPa (ecuación 5.13 del IAEA). Tras la conversión, los tres modos aplican la misma atenuación exponencial.

![Altura STP y atenuación](../images/radiometry-es-height.png)

El formulario didáctico anterior usa presión medida. Los dos de Tellus A9 muestran las otras opciones con los canales de altura publicados.

![STP directa desde E_HGT e ISA desde BARO en Tellus A9](../images/radiometry-es-stp-direct.png)

![STP directa desde E_HGT e ISA desde BARO en Tellus A9](../images/radiometry-es-stp-baro.png)

## Concentraciones y tasa de dosis absorbida

Introduce las sensibilidades de 60 cps/%, 8 cps/ppm, 4 cps/ppm y 20 cps/(nGy/h) para TC. El formulario parte de cero y requiere valores positivos para K/eU/eTh. Si omites el conteo total o dejas su sensibilidad en cero, se omite la dosis por TC. Los pesos iniciales de dosis natural son 13,078, 5,675 y 2,494 (nGy/h) por su unidad de concentración.

![Concentraciones y dosis](../images/radiometry-es-concentration.png)

## Razones de radioelementos

Elige por muestra con K por encima de 0,15 % en los denominadores de K y eTh por encima de 0 ppm en eU/eTh. Para el método acumulado, vincula line y preferiblemente time_s. Los umbrales iniciales son 1 % K, 5 ppm eU y 5 ppm eTh, con radio de 20 muestras por lado y salto máximo de 2 s. Se emite una razón al alcanzar los tres umbrales. La salida de cantidad de muestras registra el tamaño de la ventana usada.

Los umbrales opcionales por muestra usan K ≥ mínimo, eU > mínimo y eTh > mínimo. En modo puntual cada cociente comprueba sus propios elementos. En modo acumulado cualquier muestra rechazada corta la ventana. Las claves de receta son min_k_pct, min_eu_ppm y min_eth_ppm. Las razones inválidas quedan vacías por defecto. La receta puede definir invalid_value como centinela finito para comparaciones de archivo.

![Razones](../images/radiometry-es-ratios.png)

## Nivelar con controles aceptados

Selecciona el canal de K calibrado y revisa la máscara de control. La nivelación conectada estima un ajuste robusto por línea de vuelo a partir de sus cruces con controles aceptados. Compara los desajustes antes y después y repite la operación para eU y eTh si sus controles lo justifican.

![Nivelación por cruces](../images/radiometry-es-level.png)

## Interpolar todo el levantamiento

Selecciona el K nivelado e IDW con una celda de 50 m, radio de 120 m y ocho vecinos en este ejemplo. Inspecciona la huella y la unidad %. Repite con el canal correspondiente para generar otros productos.

Antes de interpolar radiometría puedes elegir Hann, media móvil o Savitzky–Golay de grado 2. Indica un ancho impar en muestras y vincula el identificador de línea y el reloj de adquisición en segundos. El filtro respeta el orden de adquisición y se corta al cambiar de línea, reiniciarse el reloj, superar un salto temporal o espacial o faltar una observación. El historial del GeoTIFF registra el filtro y su configuración. Elige Ninguno para interpolar los valores originales.

![Grilla](../images/radiometry-es-grid.png)

![Filtro Hann y límites de salto antes de interpolar el ternario](../images/radiometry-es-smoothing.png)

## Ternario radioelemental RGB conectado

En **Interpolar todo el levantamiento**, activa **Ternario radioelemental RGB** y vincula K (%), eTh (ppm) y eU (ppm) de la base o de pasos previos de calibración o nivelación. El paso interpola los tres en una misma malla con soporte común de observaciones. Para reproducir la captura, nivela K, eTh y eU por separado con **control_mask** y usa las tres salidas niveladas. Define celda de 50 m, radio IDW de 120 m y ocho vecinos. Elige Hann de cinco muestras, **line**, **time_s** y saltos máximos de 2 s y 150 m. Revisa primero el filtrado en perfiles del IAEA §7.3 y el antialiasing en línea del §7.5. Puedes usar Hann, media móvil o Savitzky–Golay. Para el ternario, elige IDW, PCHIP bidireccional o mínima curvatura. En mínima curvatura, fija una distancia de máscara positiva en metros para limitar la extrapolación lejos de las observaciones. Si ya tienes tres grillas alineadas, ejecuta **Imagen ternaria — K/eTh/eU**.

![Formulario ternario RGB conectado con los controles de Hann](../images/radiometry-es-ternary-form.png)

Elige el realce predeterminado P2–P98, ecualización por distribución acumulada entre esos percentiles o pares explícitos de mínimo y máximo en orden K, eTh, eU. Usa límites físicos comunes para comparar mapas a la misma escala. El GeoTIFF RGBA se carga como capa de color multibanda con K en rojo, eTh en verde y eU en azul. La cuarta banda da transparencia fuera del soporte común. Abre **Ver historial de procesamiento** para consultar las tres ramas de entrada. Usa **Cargar receta de GeoTIFF ternario** en el diálogo de trabajo conectado para ejecutar la rama con las versiones revisadas en el espacio de trabajo original. El archivo suelto conserva tanto la receta como el historial.

Selecciona el ternario y abre **Entradas y salidas**. Allí aparecen las tres entradas niveladas y sus pasos comparten una cronología.

![RGBA en QGIS con las tres entradas niveladas en el historial](../images/radiometry-es-ternary-result.png)

Ejecuta el trabajo y revisa salidas, banderas, unidades y desajustes en cruces. En las 84 muestras, K, eU, eTh y TC recuperan los valores independientes del CSV con tolerancia de 2 × 10⁻¹¹ en sus unidades respectivas. Guarda la receta revisada en el mismo espacio y ejecuta la herramienta Trabajo conectado de levantamiento de Processing con ese espacio y la receta. La repetición emplea las mismas versiones de entrada y publica resultados nuevos con su historial.

Abre **TerraWorkbench → Ver historial de procesamiento** en el menú de la capa ráster K para revisar las versiones de canal, parámetros y advertencias que llevaron a la grilla.

![Radiometría aérea conectada en QGIS](../images/radiometry-es-result.png)

[IAEA-TECDOC-1363, capítulo 5](https://www-pub.iaea.org/MTCD/Publications/PDF/te_1363_web.pdf) · [Grasty y Minty, AGSO Record 1995/60, §4](https://www.ga.gov.au/image_cache/GA7667.pdf)

[Solución de problemas · La grilla queda llena de vacíos o demasiado suave](troubleshooting.md#la-grilla-queda-llena-de-vacíos-o-demasiado-suave)
