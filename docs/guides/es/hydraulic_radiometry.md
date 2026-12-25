# Radiometría aérea en Hydraulic · recorrido visual

![Linaje de Hydraulic desde las ventanas gamma hasta las razones y el ternario](../images/es-lineage-hydraulic.svg)

[English](../en/hydraulic_radiometry.md) · [Português](../pt/hydraulic_radiometry.md) · [Índice de flujos](README.md)

## Descarga los datos y empieza

1. **Hydraulic.** Abre el [visor de datos geofísicos de NRCan (Seequent DAP)](https://geophysical-data.canada.ca/Portal/Search) y busca **Hydraulic**, proyecto **413**, parte **6**. En el visor elige **GDB Point Data – Final** para obtener **BC_2004_G_Hydraulic - GDB Point Data - Final.gdb**. La ficha de catálogo identifica el levantamiento. Los archivos numéricos se obtienen en el visor.
2. Sigue la [exportación GX y preparación de los CSV](../../datasets/es/nrcan_hydraulic.md) para generar **Hydraulic.csv** y **Hydraulic-1Hz.csv**. Crea un proyecto de levantamiento en TerraWorkbench e importa **Hydraulic.csv** en el paso 1.
3. **Comparación Tellus A9.** [Descarga el ZIP XYZ](https://gsi.geodata.gov.ie/downloads/Geophysics/Data/GSI_Tellus_A9_RAD_DATA_2022.zip) y las [grillas oficiales](https://gsi.geodata.gov.ie/downloads/Geophysics/Data/GSI_Tellus_A9_RAD_GRIDS_2022.zip). Abre **RAD_A9_2022_WEB.XYZ** como **secciones Geosoft XYZ** en EPSG:2157, según las [instrucciones de importación de Tellus](../../datasets/es/gsi_tellus_a9.md); usa las grillas oficiales en la comparación.

Sigue el levantamiento Hydraulic de NRCan desde las ventanas instrumentales hasta el mapa conectado K–eTh–eU. Las capturas de QGIS 3.44.12 usan el levantamiento real. Descarga la GDB original y prepara ambos CSV antes de empezar. [Datos de Hydraulic y preparación](../../datasets/es/nrcan_hydraulic.md#download-and-prepare-hydraulic-radiometry) · [Referencia Tellus A9](../../datasets/es/gsi_tellus_a9.md)

## 1. Importar la navegación y las observaciones gamma

En **Bases de levantamientos > Base > Nuevo proyecto**, crea un proyecto. Abre **Hydraulic.csv** desde **Base > Importar > Texto, CSV, XYZ o TSV**. Selecciona **Delimitado**, coma y punto decimal. Indica encabezado **1** y primera fila de datos **2**. Revisa **Canales**.

| Campo | Valor |
| --- | --- |
| X / Y | **EASTING / NORTHING**, m |
| Línea / tipo | **line**, entero / **line_type**, texto con rol de tipo de línea |
| Reloj / vuelo | **TIME**, s / **FLIGHT**, rol vuelo |
| Despeje / atmósfera | **RALT**, **RALT_STP** y **BALT**, m. **TEMP**, °C. |
| Ventanas / adquisición | **R_POT**, **R_URA**, **R_THO**, **R_TOT**, **R_COS**, **R_RDN**, **R_UPU** en cps. **R_LIVE** en ms. |
| Concentraciones publicadas | **F_POT**, %. **F_URA** y **F_THO**, ppm. |
| CRS y mapa | **EPSG:26910**, NAD83 / UTM zona 10N. Activa **Crear mapa del levantamiento al importar**. |

![Importación de Hydraulic con línea entera y unidades](../images/hydraulic-visual-es-01-import.png)

![Líneas de vuelo, controles en naranja y contorno](../images/hydraulic-visual-es-01-survey.png)

**Vas bien si…** La base tiene **125 467 filas** y el mapa distingue **13 entidades de vuelo y 10 de control**. **Sugerir canales** propone las unidades comunes. Confirma también las unidades de despeje STP y tiempo vivo.

**Si ves esto, revisa…** Si aparecen nombres genéricos, revisa separador y encabezado antes de volver a sugerir canales. Si el mapa se desplaza, comprueba EPSG:26910 y X/Y. Si vuelos y controles se agrupan, asigna el rol correcto a **line_type**.

## 2. Leer el perfil intercalado y comparar A/B

Abre el visor acoplable de **Perfiles del levantamiento** en la línea **70040**, llamada **L70040** en la GDB. Selecciona **R_POT** y usa el eje de muestra para ver el espaciado original.

![Perfil de R_POT intercalado y cursor](../images/hydraulic-visual-es-02-profile.png)

| Campo | Valor |
| --- | --- |
| Perfil individual | **R_POT**, cps, eje **Muestra** |
| Comparar A/B | **F_POT** como A y **F_URA** como B |
| Escala | **Doble eje**, K (%) a la izquierda y eU (ppm) a la derecha |

![Comparación A/B en doble eje y valores originales bajo el cursor](../images/hydraulic-visual-es-02-dual.png)

**Vas bien si…** **L70040** contiene **1 149** lecturas gamma separadas por diez filas de origen. El visor mantiene el trazo y ancla el cursor a una lectura real. Cada unidad conserva su escala y la lectura del cursor conserva los valores originales.

**Si ves esto, revisa…** Si cada fila tiene un valor gamma, verifica el archivo importado y los nulos. Si A/B usa una escala, elige **Doble eje**. La diferencia pareada requiere unidades compatibles.

## 3. Conectar la cadena IAEA-TECDOC-1363

Importa **Hydraulic-1Hz.csv** como otra base con las mismas unidades, roles y CRS. El recorte conserva el reloj y **source_row**. En **Herramientas > Trabajo conectado del levantamiento**, añade los pasos en orden. Revisa cada formulario, marca la confirmación y pulsa **Aceptar**. Vincula cada etapa a las salidas anteriores, salvo los canales originales indicados. Las secuencias de coeficientes siguen el orden **K / eU / eTh / TC**.

| Campo | Valor |
| --- | --- |
| QC de ventanas y tiempo vivo | **R_POT**, **R_URA**, **R_THO**, **R_TOT**, **R_COS**, **R_UPU**, **R_RDN**, **R_LIVE**. Intervalo **1 000 ms**. |
| Corrección de tiempo muerto | **Tiempo vivo medido**, intervalo **1 000 ms**. El radón suministrado ya está corregido a cps. |
| Fondo de aeronave, cps | **12,3913 / 3,25725 / 6,55249 / 148,29**. U ascendente **0,498797**. |
| Coeficientes cósmicos, cps/cps | **0,052280 / 0,045686 / 0,051165 / 0,950089**. U ascendente **0,005280**. **Hann 9**, **line**, **TIME**, salto máximo **2 s**. |
| Radón descendente suministrado | **R_RDN** a través del paso de tiempo vivo. Respuestas K / eTh / TC **0,93 / 0,08 / 14,18**. Respuesta U **1**. |
| Separación Compton | Canal de altura **RALT_STP**. α / β / γ **0,224 / 0,375 / 0,714**, a / b / g **0,053 / −0,001 / 0,000010**. Gradientes α / β / γ **0,00049 / 0,00065 / 0,00069 m⁻¹**. |
| Atenuación STP | **STP precalculada**, **RALT_STP**, referencia **110 m STP**. μ positivos **0,009297 / 0,008396 / 0,007610 / 0,007454 m⁻¹**. |
| Sensibilidad | **56,9544 cps/%**, **8,37329 cps/ppm**, **3,67909 cps/ppm** y **20,6605 cps/(nGy/h)** para dosis por TC. |
| Pesos de dosis natural | **13,08 / 5,43 / 2,69** en (nGy/h) por unidad de concentración de K / eU / eTh. |

![QC de ventanas y tiempo vivo](../images/hydraulic-visual-es-03-qc.png)

![Fondo de aeronave y filtro Hann cósmico](../images/hydraulic-visual-es-03-background.png)

![Radón suministrado](../images/hydraulic-visual-es-03-radon.png)

![Separación Compton con gradientes por altura](../images/hydraulic-visual-es-03-stripping.png)

| Modo STP | Canales |
| --- | --- |
| **STP precalculada** | **RALT_STP** en Hydraulic o **E_HGT** en Tellus A9, directamente en m STP |
| **Presión medida** | Despeje radar (m), temperatura (°C) y presión observada en el campo de **kPa** o **hPa** |
| **Altitud de presión ISA** | En Tellus A9, **GCLEAR**, **TEMP** y **BARO** (m). El modelo ISA convierte la altitud de presión a presión antes de aplicar la corrección STP. |

![Despeje STP archivado de Hydraulic](../images/hydraulic-visual-es-03-stp.png)

![Tellus A9 con GCLEAR, TEMP y BARO en modo ISA](../images/radiometry-es-stp-baro.png)

![Sensibilidades de concentración y tasa de dosis](../images/hydraulic-visual-es-03-concentration.png)

**Vas bien si…** K/eU/eTh calibrados alcanzan **r = 0,9959 / 0,9965 / 0,9954** frente a **F_POT / F_URA / F_THO** en **12 548** pares. La dosis se expresa en nGy/h. El acuerdo corresponde al radón suministrado y a la receta narrativa de **110 m**. [DB413TR y datos Hydraulic](../../datasets/es/nrcan_hydraulic.md#download-and-prepare-hydraulic-radiometry) · [IAEA-TECDOC-1363, capítulo 5](https://www-pub.iaea.org/MTCD/Publications/PDF/te_1363_web.pdf)

**Si ves esto, revisa…** Para correcciones muy grandes, verifica m, ms y cps y la referencia de **110 m**. **BALT** y **BARO** son altitudes. El modo de presión medida requiere una observación de presión. El detector ascendente requiere calibración de la aeronave.

## 4. Comparar razones por muestra y acumuladas

Añade **Razones de radioelementos** después de concentraciones y vincula K, eU y eTh. En el modo puntual se divide en cada fila para obtener eU/eTh, eU/K y eTh/K. En el acumulado se dividen las sumas de una ventana contigua a lo largo de la línea. Vincula **line** y **TIME** para conservar orden y saltos.

| Campo | Valor |
| --- | --- |
| Umbrales puntuales del ejercicio | K ≥ **0,15 %**, eU > **0 ppm**, eTh > **1 ppm** |
| Ventana acumulada | Radio de **20** muestras por lado, salto máximo **2 s** |
| Sumas mínimas | **1 % K**, **5 ppm eU**, **5 ppm eTh** |
| Salidas | **eU/eTh** adimensional, **eU/K** y **eTh/K** en ppm/%, canal con el conteo de muestras |

![Razones acumuladas con umbrales por elemento](../images/hydraulic-visual-es-04-ratios.png)

**Vas bien si…** El corte de denominador suprime picos y el acumulado registra cuántas observaciones aportan a cada valor. En las **3 712** filas de vuelo con ambos resultados de este ejercicio, el percentil 99 de eU/eTh baja de **1,330** por muestra a **0,653** con acumulación. En otro cotejo con **F_RUT**, el RMSE puntual fue **21,68** antes del corte de eTh y **0,086** en las **8 695** filas de vuelo retenidas por **eTh > 1 ppm**.

**Si ves esto, revisa…** Inspecciona denominadores cercanos a cero y cómo cambia el soporte. El archivo usa cero para razones rechazadas y TerraWorkbench deja celdas vacías por defecto. Coteja máscaras equivalentes y registra ambas recetas.

## 5. Suavizar a lo largo de las líneas e interpolar cada elemento

Añade **Interpolar todo el levantamiento** y selecciona una concentración. Aplica **Hann** en línea antes de interpolar para controlar el aliasing según [IAEA §7.3](https://www-pub.iaea.org/MTCD/Publications/PDF/te_1363_web.pdf). Coteja con el filtro en **Ninguno**. Repite con K, eU y eTh según corresponda. **IDW** permite revisar rápidamente el soporte con un radio finito. Usa una distancia de blanqueo positiva para **Mínima curvatura**.

| Campo | Valor |
| --- | --- |
| Filtro y agrupación | **Hann**, **5** muestras, **line**, **TIME**, **FLIGHT** |
| Límites por tramo | **2 s** y **150 m**. Cambios de línea y lecturas ausentes también separan tramos. |
| Cotejo de eU | **F_URA**, solo vuelos. Mínima curvatura a **50 m**, blanqueo **1 000 m**, hasta **100** iteraciones. Muestreo bilineal en los centros oficiales de **125 m**. |

![Filtro Hann y controles de suavizado previo](../images/hydraulic-visual-es-smoothing.png)

![Grilla oficial de eU y dos interpolaciones con el mismo soporte](../images/hydraulic-comparison-eu.png)

**Vas bien si…** En **12 088** celdas comunes, el RMSE de eU cae de **0,278 a 0,202 ppm**, una reducción de **47,13 %** del MSE. Este cotejo parte de **F_URA** publicado. El paso siguiente utiliza los canales calibrados y nivelados.

**Si ves esto, revisa…** Si el efecto del filtro es pequeño, comprueba el recorte de 1 Hz, la unidad del reloj y los saltos admitidos. Coteja los mismos centros y la misma máscara.

## 6. Crear y recargar el GeoTIFF ternario conectado

En el mismo trabajo, agrega **Nivelar con controles aceptados** para cada elemento calibrado. Usa **line** y **control** (1 identifica un control). Revisa los cruces. Añade **Interpolar todo el levantamiento**, activa **Ternario radioelemental RGB** y selecciona las tres salidas niveladas. Un paso conectado interpola los elementos en los mismos ejes y publica el GeoTIFF.

| Campo | Valor |
| --- | --- |
| K / eTh / eU | Salidas niveladas de **K (%) / eTh (ppm) / eU (ppm)** |
| Grilla | **EPSG:26910**, **125 m**, **Mínima curvatura**, **375 m** de blanqueo. Conserva Hann y los límites de salto del paso 5. |
| Realce | **P2–P98** por banda. **Ecualización** redistribuye los colores mediante la CDF recortada. **Cotas físicas** reutiliza pares mínimo/máximo en orden K, eTh, eU. |
| Cuatro bandas | **K rojo**, **eTh verde**, **eU azul**, **alfa** en el soporte finito común |

![Ternario conectado con canales nivelados, mínima curvatura y Hann](../images/hydraulic-visual-es-ternary-form.png)

![RGBA en QGIS e historial con las tres entradas niveladas](../images/hydraulic-visual-es-ternary-result.png)

**Vas bien si…** El mapa tiene **12 466** celdas opacas y transparencia fuera del soporte común. Desde el menú de la capa, abre **TerraWorkbench > Ver historial de procesamiento**. Selecciona el ternario y abre **Entradas y salidas** para ver las tres ramas niveladas. Comparten la cadena de correcciones en una sola cronología. En el trabajo conectado de la base de 1 Hz original, elige **Cargar receta de GeoTIFF ternario**, revisa y vuelve a ejecutar. Las cuatro bandas coinciden píxel a píxel.

**Si ves esto, revisa…** Si el mapa aparece gris, verifica el render multibanda y el alfa **4**. Si la receta indica otra base, abre la original con las versiones de entrada. Si cambian los colores entre mapas, usa las mismas cotas físicas.

### Cotejar con Tellus A9

El archivo A9 tiene **251 233** muestras en **EPSG:2157**. Usa las concentraciones publicadas **C_POT_DLU**, **C_THO_DLU** y **C_URA_DLU** para evaluar la interpolación con independencia de la corrección instrumental. IDW en los centros oficiales de **50 m** obtiene **r = 0,9903 / 0,9924 / 0,9979** para K / eTh / eU. La figura muestra ambos ternarios sobre el mismo soporte con cotas físicas derivadas del P2–P98 de las grillas oficiales. En **Imagen ternaria — K/eTh/eU**, indica **0,585–2,018 %**, **2,558–10,733 ppm** y **0,328–1,472 ppm** en orden K, eTh, eU para aproximar ese realce. [Descarga, cortes de altura y licencia de Tellus A9](../../datasets/es/gsi_tellus_a9.md)

![Ternarios Tellus de las grillas oficiales y del IDW de concentraciones finales](../images/tellus-ternary-comparison.png)

[Solución de problemas · La grilla queda llena de vacíos o demasiado suave](troubleshooting.md#la-grilla-queda-llena-de-vacíos-o-demasiado-suave)
