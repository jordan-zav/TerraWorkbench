# Radiometría aérea conectada en QGIS

> **En desarrollo** · Herramientas completas. Validación con un levantamiento real en curso.
>
> El cotejo con los productos publicados de Hydraulic dio K r = 0,95, eTh r = 0,84 y eU r = 0,66. Queda pendiente la validación de principio a fin y la receta de filtrado de Hydraulic sigue sin publicarse.

[English](../en/radiometry_workflow.md) · [Español](../es/radiometry_workflow.md) · [Português](../pt/radiometry_workflow.md)

Prepara un trabajo revisado que pasa de ventanas gamma aéreas a concentraciones, tasa de dosis, razones y una grilla de potasio. El trabajo publica versiones alineadas de los canales y registra entradas, parámetros e historial de procesamiento. Los formularios se capturaron con datos didácticos CC0 en QGIS 3.44.12.

Importa el [CSV sintético](../../../sample_data/synthetic/radiometry_workflow.csv) en un espacio de levantamiento. Asigna X e Y en metros en WGS 84 / UTM 31N (EPSG:32631), line como texto y time_s como reloj en segundos. Usa control_mask como máscara de líneas de control aceptadas. Las cuatro ventanas crudas y los canales cósmico y de radón están en cps, live_ms en ms, clearance_m en m, temperature_c en °C y pressure_kpa en kPa. Las columnas true_* aportan valores independientes para cotejar los resultados.

Abre el diálogo de trabajos conectados para la base importada. Agrega los pasos en el orden indicado y revisa los selectores en cada formulario. K, eU y eTh preseleccionan las salidas anteriores disponibles. Elige la versión correspondiente de conteo total para obtener su tasa y dosis. Conserva con la receta la calibración del detector y el despeje de referencia del levantamiento.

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

Elige calcular STP a partir de temperatura y presión. Vincula clearance_m, temperature_c y pressure_kpa. Introduce 120 m STP como referencia y magnitudes de atenuación de 0,009 / 0,008 / 0,007 / 0,006 m⁻¹ para K/eU/eTh/TC. Los valores iniciales de referencia y magnitudes son cero. El otro modo recibe el despeje STP efectivo en metros. Revisa el rango de ajuste cuando el despeje varíe mucho.

![Altura STP y atenuación](../images/radiometry-es-height.png)

## Concentraciones y tasa de dosis absorbida

Introduce las sensibilidades de 60 cps/%, 8 cps/ppm, 4 cps/ppm y 20 cps/(nGy/h) para TC. El formulario parte de cero y requiere valores positivos para K/eU/eTh. Si omites el conteo total o dejas su sensibilidad en cero, se omite la dosis por TC. Los pesos iniciales de dosis natural son 13,078, 5,675 y 2,494 (nGy/h) por su unidad de concentración.

![Concentraciones y dosis](../images/radiometry-es-concentration.png)

## Razones de radioelementos

Elige por muestra con K por encima de 0,15 % en los denominadores de K y eTh por encima de 0 ppm en eU/eTh. Para el método acumulado, vincula line y preferiblemente time_s. Los umbrales iniciales son 1 % K, 5 ppm eU y 5 ppm eTh, con radio de 20 muestras por lado y salto máximo de 2 s. Se emite una razón al alcanzar los tres umbrales. La salida de cantidad de muestras registra el tamaño de la ventana usada.

![Razones](../images/radiometry-es-ratios.png)

## Nivelar con controles aceptados

Selecciona el canal de K calibrado y revisa la máscara de control. La nivelación conectada estima un ajuste robusto por línea de vuelo a partir de sus cruces con controles aceptados. Compara los desajustes antes y después y repite la operación para eU y eTh si sus controles lo justifican.

![Nivelación por cruces](../images/radiometry-es-level.png)

## Interpolar todo el levantamiento

Selecciona el K nivelado e IDW con una celda de 50 m, radio de 120 m y ocho vecinos en este ejemplo. Inspecciona la huella y la unidad %. Repite con el canal correspondiente para generar otros productos.

![Grilla](../images/radiometry-es-grid.png)

Ejecuta el trabajo y revisa salidas, banderas, unidades y desajustes en cruces. En las 84 muestras, K, eU, eTh y TC recuperan los valores independientes del CSV con tolerancia de 2 × 10⁻¹¹ en sus unidades respectivas. Guarda la receta revisada en el mismo espacio y ejecuta la herramienta Trabajo conectado de levantamiento de Processing con ese espacio y la receta. La repetición emplea las mismas versiones de entrada y publica resultados nuevos con su historial.

Abre **TerraWorkbench → Ver historial de procesamiento** en el menú de la capa ráster K para revisar las versiones de canal, parámetros y advertencias que llevaron a la grilla.

![Radiometría aérea conectada en QGIS](../images/radiometry-es-result.png)

[IAEA-TECDOC-1363, capítulo 5](https://www-pub.iaea.org/MTCD/Publications/PDF/te_1363_web.pdf) · [Grasty y Minty, AGSO Record 1995/60, §4](https://www.ga.gov.au/image_cache/GA7667.pdf)
