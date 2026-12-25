# Carson Sink CG-5 · gravimetría terrestre e inversión 3D de densidad

![Linaje de Carson Sink desde las ocupaciones CG-5 hasta la grilla de Bouguer completa, 1VD y residual Airy](../images/es-lineage-carson.svg)

[English](../en/carson_sink_gravity.md) · [Português](../pt/carson_sink_gravity.md) · [Índice de guías](README.md)

## Descarga los datos y empieza

1. [Descarga el ZIP gravimétrico Carson Sink 2013 (750 MB)](https://gdr.openei.org/files/361/CarsonSink_Gravity_Study_2013.zip). Extrae las 19 bases diarias CG-5 de **New_2013_Survey/Data/Daily_gravity_readings**.
2. Sigue los [comandos de preparación y las descargas USGS 3DEP](../../datasets/es/usgs_carson_sink.md) para generar **CarsonSink_CG5_occupations.csv** y **CarsonSink_3DEP_NAVD88.tif**. Descarga también el DEM separado de 1200 m para el paso de Airy. La extracción GDB requiere Seequent GX.
3. En QGIS, crea un espacio de levantamiento y abre **CarsonSink_CG5_occupations.csv** con **Importar texto** en el paso 1.

Reduce ocupaciones reales CG-5 a anomalía de Bouguer completa en TerraWorkbench 1.3.0, contrasta el resultado con las estaciones publicadas e invierte un residual Airy local para obtener un contraste de densidad 3D. Las capturas se tomaron en QGIS 3.44.12. La inversión usa SimPEG 0.25.2.

Prepara los CSV y el MDE de 400 m según la [ficha del dataset](../../datasets/es/usgs_carson_sink.md). Conserva el MDE de 1200 m para Airy. En el **Espacio de levantamiento**, crea un espacio de trabajo y copia a su raíz el GeoTIFF preparado de 400 m para poder usar un nombre relativo.

## 1. Importa las ocupaciones y revisa el mapa de estaciones

Abre **Importar texto** y selecciona **CarsonSink_CG5_occupations.csv**. Confirma el separador coma, encabezado en la fila 1 y datos desde la fila 2. En **Canales**, conserva los identificadores como texto, asigna X e Y y revisa las unidades sugeridas. Selecciona el SRC y activa **Crear mapa del levantamiento**. Deja sin asignar el rol Línea en este mapa. El circuito queda disponible como canal para el ajuste de deriva.

| Campo | Valor |
| --- | --- |
| X / Y | **x** / **y**, m |
| SRC | NAD83 / UTM zona 11N, **EPSG:26911** |
| Identificadores | **station_id**, **circuit_id**, texto |
| Reloj | **time_s**, s desde **2013-05-01T00:00:00Z** |
| Lectura calibrada / error | **meter_at_mark_mgal** / **weight_error_mgal**, mGal |
| Alturas | **ground_m** (NAVD88), **ellipsoid_m** (GPS), m |

![Tabla de importación con roles y unidades del CSV de Carson](../images/carson-visual-es-01-import.png)
![Mapa de estaciones de Carson Sink con envolvente convexa y área proyectada](../images/carson-visual-es-01-stations.png)

Abre el **Visor de perfiles** desde el espacio de levantamiento. Compara la lectura con **ground_m** mediante **Doble eje** para leer mGal y m. Para probar **Centrado**, compara dos canales en mGal, como **reading_mgal** y **meter_at_mark_mgal**, y observa sus desviaciones respecto de sus medias. Usa el orden de muestras como eje X. En una campaña de estaciones discretas, este eje sigue el orden de adquisición.

![Visor de perfiles con lectura calibrada y cota ortométrica en ejes separados](../images/carson-visual-es-01-profiles.png)

En modo centrado, las dos curvas muestran desviaciones respecto de la media de cada canal en mGal.

![Perfil A/B centrado para la lectura del sensor y la lectura trasladada a la marca](../images/carson-visual-es-01-profiles-centered.png)

**Vas bien si…** El espacio contiene **883 ocupaciones** y el mapa muestra **667 estaciones** y una envolvente de **3 532,19 km²** en EPSG:26911. La envolvente incluye los controles con posición utilizable y describe la huella del mapa.

**Si ves esto, revisa…** Si aparecen líneas que unen puntos sucesivos, quita el rol Línea de este mapa. Si faltan unidades para coordenadas, reloj o lectura, declara **m**, **s** y **mGal**. Las sugerencias dependen del nombre del canal.

## 2. Modela la marea terrestre y ajusta la red dispersa multibase

Abre **Trabajo conectado del levantamiento** y añade el paso de gravímetro, deriva y marea. Si asignas identificadores de receta, llama **record** a este paso. Usa la red de bases fijas con deriva lineal por circuito. La lectura ya está calibrada y trasladada a la marca de estación. El término Longman se resta con signo positivo hacia abajo.

| Campo | Valor |
| --- | --- |
| Lectura / error estándar | **meter_at_mark_mgal** / **weight_error_mgal** |
| Coordenadas / altura para marea | **x**, **y** / **ellipsoid_m**, como en la corrida de referencia |
| Marea | **Tierra sólida · Longman 1959**, factor **1,16** |
| Reloj / época | **time_s** / **2013-05-01T00:00:00Z** |
| Deriva | **Red multibase · lineal por circuito** |
| Identificadores / umbral | **station_id**, **circuit_id** / **3** errores estándar |
| Eötvös | **Desactivado / estacionario** |

Escribe las gravedades de base en mGal en el campo JSON.

    {"9": 979730.770, "9000": 979731.801, "9003": 979746.656, "9203": 979703.400}

![Formulario conectado con Longman, reloj y bases fijas por circuito](../images/carson-visual-es-02-longman.png)
![Resumen de red y tabla de residuos con apalancamiento y lecturas por estación](../images/gravity-es-qc.png)

**Vas bien si…** El QC muestra **19 circuitos**, **4 bases fijas**, **182 grados de libertad** y **0,00478 mGal** de RMS ponderado. La estación **2490** ocupa la fila **828** en el orden de datos del CSV preparado. Tiene una lectura y apalancamiento cercano a **1**. La tabla muestra hasta 200 filas prioritarias. Busca la fila 828 en los canales publicados si queda fuera de la vista previa.

**Si ves esto, revisa…** El residuo estandarizado vacío y el apalancamiento alto señalan lecturas sin control independiente. Hay 624 estaciones de una sola lectura y cero posibles atípicos al umbral elegido. Revisa amarres repetidos, anclajes e identificadores antes de cambiar el umbral.

## 3. Calcula gravedad normal GRS80 y comprueba el datum vertical

Añade **Gravedad normal (GRS80)** con **x** e **y**. El paso obtiene latitud geodésica desde EPSG:26911 y evalúa sobre el elipsoide. Añade **Anomalía de aire libre**, enlaza ambas salidas e indica la cota ortométrica de la marca. La arroba identifica una salida conectada. En el formulario elige la salida equivalente del selector.

| Campo | Valor |
| --- | --- |
| Observada / normal | **@record.value** / **@normal.value** |
| Canal de altura | **ground_m**, equivalente a **MSLZ** |
| Datum vertical | **Ortométrico · MSL / NAVD88** |
| Gradiente de aire libre | **0,3086 mGal/m** |

    FAA = observada − normal_GRS80 + 0,3086 × H

![Aviso al elegir por error la altura elipsoidal GPS para aire libre clásico](../images/gravity-es-datum.png)

**Vas bien si…** El datum sigue siendo ortométrico y la altura es **ground_m**. La captura selecciona a propósito **ellipsoid_m** para activar el aviso.

**Si ves esto, revisa…** Vuelve a **ground_m** si aparece el aviso. En las ocupaciones de campo de Carson, poner la altura GPS en esta fórmula desplaza la anomalía entre **−7,63 y −7,13 mGal**. Una perturbación elipsoidal evalúa la gravedad normal a la altura geométrica y es otra magnitud. La [ficha del dataset](../../datasets/es/usgs_carson_sink.md#reference-frames-and-channels) identifica la referencia GPS publicada.

## 4. Calcula Bouguer completa con TC_Omega y contrasta las estaciones

Añade **Bouguer completa** y enlaza la salida de aire libre. Selecciona el terreno relativo al plano de estación y el MDE NAVD88 de 400 m. Sus **240 × 270** celdas incluyen terreno alrededor de la campaña.

| Campo | Valor |
| --- | --- |
| Entrada / coordenadas | **@faa.value** / **x**, **y** |
| Altura de observación y terreno en la marca | **ground_m** en ambos |
| Medio / densidad | Terrestre / **2670 kg/m³**, equivalente a **2,67 g/cm³** |
| Terreno / MDE | **TC_Omega**, plano de estación / **CarsonSink_3DEP_NAVD88.tif** |
| Tolerancia MDE–estación / despeje de prisma | **37 m** / **0,1 m** |

![Formulario Bouguer completa con terreno relativo al plano de estación y MDE de 400 m](../images/carson-visual-es-04-terrain.png)

El trabajo publica la anomalía completa y los términos de losa, terreno y curvatura. Para el contraste, conserva las filas con **grid_x**, CBA calculada y **published_cba_mgal** finitos. Agrupa por **station_id**, promedia las dos anomalías por grupo y calcula la raíz de la media de las diferencias al cuadrado. El preparador guarda las medias publicadas emparejadas en **CarsonSink_CG5_published.csv**.

![Comparación con la anomalía publicada por estación e histograma de diferencias](../images/carson-comparison-stations.png)

**Vas bien si…** Los **655** pares dan **0,44 mGal de RMSE** (0,4361 mGal) y una diferencia media calculada menos publicada de **−0,157 mGal**. El contraste usa la reducción publicada en GDR a la misma densidad nominal.

**Estaciones fuera del MDE o de la tolerancia.** Se revisan el CRS, el datum NAVD88, la cobertura y el tamaño de celda. El MDE USGS 3DEP de 400 m y la reducción de referencia publicada emplean muestreo y extensión diferentes. Se conservan las diferencias por estación junto con el resultado.

## 5. Grilla las anomalías, deriva 1VD y retira el regional Airy

Añade **Grilla** al mismo trabajo conectado. Usa **grid_x** y **grid_y** para excluir bases y controles de la interpolación y enlaza Bouguer completa.

| Campo | Valor |
| --- | --- |
| Método / SRC de salida | **Mínima curvatura**, **EPSG:26911** |
| Tamaño de celda / corte por distancia | **500 m** / **3000 m** |
| Envolvente convexa / máximo de iteraciones | Activada / **200** |
| Entrada | Bouguer completa a **2,67 g/cm³** |

![Mínima curvatura de Bouguer completa con etapa y densidad en el título](../images/carson-visual-es-05-bouguer.png)
![Historial de procesamiento con los pasos conectados de gravimetría](../images/carson-visual-es-05-history.png)

En la grilla abre **Ver historial de procesamiento** y revisa dependencias y convergencia. Ejecuta **Primera derivada vertical (1VD)** de la grilla CBA desde Procesos. En **Anomalía residual isostática de Airy**, usa CBA como entrada, el MDE de 400 m alineado a la grilla CBA por interpolación bilineal como altura de observación y el recorte 3DEP de 1200 m como regional. Las cotas de ambos son ortométricas. Usa Moho de referencia a **25 000 m**, corteza de **2670 kg/m³** y manto de **3070 kg/m³**. Para inspeccionar el Moho, ejecuta **Profundidad del Moho isostático de Airy** con el MDE regional y los mismos parámetros.

![Primera derivada vertical de la grilla conectada Bouguer completa](../images/carson-visual-en-05-1vd.png)
![Residual isostático Airy espacial sobre la malla de Carson Sink](../images/carson-visual-05-airy.png)

**Vas bien si…** El título de la grilla indica la etapa y la densidad. La banda GeoTIFF y su historial portátil muestran **mGal** para CBA y residual Airy, **mGal/m** para 1VD y **m** para la profundidad del Moho.

**Si ves esto, revisa…** Comprueba convergencia y corte antes de interpretar el borde o las longitudes de onda cortas de 1VD. La altura de observación se alinea a CBA y el regional abarca terreno circundante. Revisa ambas extensiones y referencias verticales.

## 6. Centra un residual local e invierte el contraste de densidad 3D

Carga el CSV de contraste como puntos EPSG:26911. Ordena por **station_id** numérico. Centra un cuadrado de **13 km** en las medianas de X e Y de las estaciones de contraste (363 110,83 E y 4 388 396,65 N en la referencia, en m). Muestrea el residual Airy espacial en las estaciones del cuadrado, conserva muestras finitas y aplica esta selección en el mismo orden.

    paso = max(1, cantidad_de_filas_finitas // 30)
    filas_inversion = filas_finitas[::paso][:40]

El recorte de referencia produce **38 estaciones**. Resta la mediana local, aproximadamente **−89,920 mGal**, a las muestras. Usa **ground_m** para la altura absoluta de observación y la topografía de estación. Crea **sigma_mgal** numérico con valor **2,0**.

| Campo | Valor |
| --- | --- |
| Herramienta | **Inversión 3D de densidad gravimétrica** |
| Datos / elevación / topografía / incertidumbre | Residual local centrado / **ground_m** / **ground_m** / **sigma_mgal** |
| Celda horizontal / vertical | **2000 m** / **500 m** |
| Profundidad / relleno / límite de celdas | **2000 m** / **1** / **1500** |
| Límites de contraste / iteraciones | **−0,6 a +0,6 g/cm³** / **4** solicitadas |
| Referencia numérica | **500** celdas, **400** activas y RMS normalizado **0,322** |

Abre **inversion_model.npz** en el **Visor de inversiones**. Revisa cortes y rampa de contraste en **Color**, y los valores observados, predichos y residuos en **Datos**. El residuo es observado menos predicho en mGal. En **Modelo**, elige **Ver en 3D → Centros de vóxeles**. Escribe **-0.6** como umbral para incluir todas las celdas activas, fija el paso en **1** y pulsa **Ver en 3D** para abrir los vóxeles, la caja de malla y el terreno en la vista nativa de QGIS.

![Visor de inversiones con la rampa de contraste de densidad](../images/carson-visual-es-06-density.png)
![Pestaña Datos con gravedad observada, predicha y residuo](../images/carson-visual-es-06-data.png)

La corrida offscreen abrió la vista nativa y comprobó sus tres capas. La vista previa representa esa misma geometría con un render independiente del fotograma OpenGL nativo.

![Vista previa 3D de los centros de vóxeles, caja de malla y terreno del mismo modelo](../images/carson-visual-es-06-scene.png)
![Observado, predicho y residuo en las mismas 38 estaciones con escala común en mGal](../images/carson-comparison-inversion.png)

**Vas bien si…** El modelo se expresa en **g/cm³**, y Datos y el CSV de ajuste usan **mGal**. Las tres capas de la escena comparten EPSG:26911. La inversión ajusta la señal local centrada bajo la malla, límites e incertidumbre elegidos.

**Si ves esto, revisa…** Si los datos siguen alrededor de −90 mGal, revisa la resta de la mediana después del muestreo y que usaste Airy espacial. El RMS normalizado evalúa el ajuste del subconjunto. Interpretar densidad o profundidad requiere evaluar sensibilidad al regional, regularización, resolución y controles geológicos independientes.

[Tutorial de gravimetría conectada](gravity_workflow.md) · [Manual del Visor de inversiones](../../manuals/es/29_visor_inversiones.md)

[Solución de problemas · La altura GNSS no coincide con el terreno](troubleshooting.md#la-altura-gnss-no-coincide-con-el-terreno)
