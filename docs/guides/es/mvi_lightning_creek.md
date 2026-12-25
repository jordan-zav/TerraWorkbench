# Inversión magnética vectorial en Lightning Creek

[English](../en/mvi_lightning_creek.md) · [Español](mvi_lightning_creek.md) · [Português](../pt/mvi_lightning_creek.md)

En este ejercicio de QGIS se ajusta la misma anomalía de campo total con susceptibilidad escalar y con inversión vectorial magnética (MVI). Se usa la grilla pública de Lightning Creek, Queensland. Descarga el NetCDF desde la ficha y habilita las dependencias de inversión 3D opcionales en TerraWorkbench. [Ficha y atribución](../../datasets/es/lightning_creek.md) · [Inversión en QGIS](depth_inversion.md).

## 1. Convertir y revisar la grilla

Ejecuta el [preparador](../../../scripts/prepare_lightning_creek.py) con el Python de QGIS en la terminal. Pasa el NetCDF y una carpeta de salida, por ejemplo, **python prepare_lightning_creek.py lightning-creek-magnetic-grid.nc lightning**. Abre **lightning_creek.tif** como capa ráster. Configura el proyecto en EPSG:32754. En las propiedades de la capa revisa el SRC y aplica una rampa divergente.

| Comprobación | Valor |
| --- | --- |
| Variable y unidad | total_field_anomaly, nT. El preparador aplica la escala 0,1 y el desplazamiento de aproximadamente −1 785,3 nT a los valores empaquetados. |
| Grilla y SRC | 346 columnas × 370 filas, 50 m. WGS 84 / UTM 54S (EPSG:32754). |
| Receptores y rango | Cota ortométrica de 500 m. Anomalía entre −1 785,3 y +3 798,1 nT. |
| Rampa de la captura | Azul a −2 000, blanco a 0, rojo a +2 000 nT. |

![Mapa QGIS de la anomalía con la ventana de muestreo](../images/lightning-grid.png)

**Vas bien si…** en la ventana se ve un lóbulo positivo al norte y uno negativo al sur. Su asimetría invita a probar si una dirección libre mejora el ajuste. La geometría de las fuentes también puede producir asimetría y una anomalía dipolar por sí sola no demuestra remanencia.

**Si ves esto, revisa…** si la capa aparece en otra zona o todo queda positivo, comprueba el SRC asignado y que el ráster esté desempaquetado. Los 500 m son la cota del plano de observación al que se llevó la grilla. El levantamiento original se voló a 80 m sobre el terreno.

## 2. Preparar las observaciones

Carga **lightning_creek_points.csv** como capa de texto delimitado con geometría de punto. Usa **easting_m** como X y **northing_m** como Y. El preparador toma centros de píxel cada cinco filas y columnas. Conserva la anomalía de entrada sin retirar otro regional ni aplicar reducción al polo.

| Comprobación | Valor |
| --- | --- |
| SRC de la geometría | EPSG:32754 |
| Muestras | 17 × 17 = 289, espaciadas 250 m |
| Campos en nT | **tmi_nt** y **sigma_nt**. La σ uniforme de 50 nT es un supuesto didáctico. |
| Campos de cota | **receiver_m** = 500 m y **ground_m** = 250 m. El plano de terreno es una simplificación didáctica. |

![Centros de píxel seleccionados sobre el recorte](../images/lightning-points.png)

**Vas bien si…** los puntos cubren ambos lóbulos y sus campos son numéricos. Son muestras de una grilla interpolada y pueden estar correlacionadas.

**Si ves esto, revisa…** si la tabla se carga sin puntos o desplazada, revisa el separador, X/Y y la asignación de EPSG:32754.

## 3. Ajustar susceptibilidad escalar

En la caja de herramientas de Procesos, abre **TerraWorkbench → Inversión 3D de campos potenciales → Inversión 3D de susceptibilidad magnética (SimPEG)**. Usa los valores de la tabla y una carpeta **scalar**. La susceptibilidad no negativa restringe la magnetización inducida a la dirección del campo.

| Control | Valor |
| --- | --- |
| Capa de puntos de observación · Campo de datos observados | CSV de puntos · **tmi_nt** |
| Campo de desviación estándar · Campo de elevación del receptor · Campo de elevación del terreno/topografía | **sigma_nt** · **receiver_m** · **ground_m** |
| Tipo de malla · Tamaño horizontal de celda · Tamaño vertical de celda | **TensorMesh (uniforme)** · 250 m · 200 m |
| Profundidad del modelo · Celdas de relleno horizontal · Límite de seguridad: celdas activas | 1 000 m · 2 · 4 000 |
| Máximo de iteraciones de inversión · Límites inferior/superior | 20 · 0 a 1 SI |
| Norma de regularización p · Máximo de iteraciones IRLS · Valor del modelo de referencia escalar | 2 · 0 · 0 |
| Intensidad · Inclinación · Declinación del campo inductor | 51 874,5 nT · −52,97° · +6,68° |
| Guardar matriz de sensibilidad en disco | Desactivado |

![Formulario de susceptibilidad escalar](../images/lightning-scalar-setup-es.png)

**Vas bien si…** se guardan **inversion_model.npz** y **viewer_manifest.json** juntos y hay 2 205 celdas activas. Los valores del campo se calcularon en el centro del recorte con IGRF-14 para el 1 de julio de 1990 como fecha representativa. Se introduce declinación respecto al norte verdadero. Procesos aplica la corrección al norte de cuadrícula, que aquí da +6,59°. [Modelo IGRF](https://www.ncei.noaa.gov/products/international-geomagnetic-reference-field).

**Si ves esto, revisa…** si faltan observaciones, verifica cota, anomalía y σ positiva. Si faltan los motores, revisa la instalación opcional antes de reintentar.

## 4. Ajustar un vector

Abre **Inversión vectorial magnética 3D — MVI (SimPEG)** en el mismo grupo. Repite campos, malla y campo inductor. Usa una carpeta **mvi**. MVI permite que la dirección efectiva varíe y admite una contribución no alineada con el campo, como la remanencia. La inversión estima el vector total efectivo.

| Control | Valor |
| --- | --- |
| Observaciones, σ, geometría y campo | Iguales al paso 3 |
| Regularización MVI | **Por componente vectorial** |
| Límite inferior del modelo · Límite superior del modelo | −1 · +1 SI por componente |

![Formulario de MVI por componente vectorial](../images/lightning-mvi-setup-es.png)

**Vas bien si…** ambos resúmenes indican 289 observaciones y 2 205 celdas activas.

**Si ves esto, revisa…** si los modelos no tienen la misma malla, revisa tamaño de celda, profundidad, relleno, terreno y filtro de puntos. Conserva las dos carpetas de salida.

## 5. Revisar ajuste y residuos

En **Ráster → TerraWorkbench → Visor de inversiones**, pulsa **Elegir resultado de inversión** y abre cada NPZ por turno. En **Revisar inversión → Diagnósticos**, comprueba el ajuste y las iteraciones. En **Ajuste de datos**, compara observado, predicho y residuo (observado menos predicho). Para identificar una estación usa **Datos → Mostrar observaciones y residuos (CSV) → Seleccionar residuo en el mapa**.

| Ejecución | RMS (nT) | RMS ponderado | Iteraciones | Tiempo (s) | Pico RSS (MiB) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Escalar | 42,7 | 0,853 | 5 | 4,41 | 364 |
| MVI por componente | 32,7 | 0,653 | 4 | 3,25 | 378 |

![Ajuste y residuos del modelo escalar](../images/lightning-scalar-fit-es.png)

![Ajuste y residuos del modelo MVI](../images/lightning-mvi-fit-es.png)

**Vas bien si…** ambas ejecuciones alcanzan el objetivo de ajuste (RMS ponderado ≤ 1). MVI reduce el RMS global, pero conserva residuos agrupados cerca del centro de la anomalía. Los tiempos incluyen Procesos y la escritura de resultados. La memoria es el pico de memoria residente del proceso QGIS muestreado cada 20 ms, con los motores ya importados y un hilo por biblioteca numérica. [Registro de ejecución](../images/lightning-provenance.json).

**Si ves esto, revisa…** si un modelo parece dejar menos residuo por el color, lee las barras. Los límites divergentes son distintos, aproximadamente ±152 nT en el escalar y ±194 nT en MVI.

## 6. Comparar cortes y leer la dirección

Abre cada modelo por turno. En **Modelo → Propiedad del modelo**, selecciona **Susceptibilidad (SI)** o **Amplitud MVI (SI)**. En **Sección** introduce la misma **Y (m)** y pulsa **XZ**. En **Color** desactiva **Límites de color automáticos**, fija el rango común y pulsa **Aplicar límites de color**. En MVI, cambia luego a **Inclinación MVI** y **Declinación MVI** y reactiva los límites automáticos para los ángulos. Lee la celda indicada pasando el cursor por el corte.

| Comprobación | Valor |
| --- | --- |
| Corte XZ y escala SI común | Y = 7 588 493,82 m · 0 a 0,55 SI |
| Celda de lectura | X = 476 358,318 m · Z = 150 m |
| Valores en esa celda | 0,515 SI escalar · 0,242 SI de amplitud MVI · I = −22,5° · D = +0,46° de cuadrícula |

![Corte XZ de susceptibilidad](../images/lightning-scalar-section-es.png)

![Corte XZ de amplitud vectorial](../images/lightning-mvi-section-es.png)

![Inclinación MVI en el corte y lectura de celda](../images/lightning-inclination-es.png)

![Declinación MVI en el corte y lectura de celda](../images/lightning-declination-es.png)

**Vas bien si…** los cortes tienen el mismo emplazamiento y escala SI. El escalar tiene una zona intensa más marcada en el corte. En la celda mostrada, la dirección MVI se aparta del campo introducido. La inclinación es positiva hacia abajo y la declinación se mide en sentido horario desde el norte de cuadrícula.

**Si ves esto, revisa…** si la declinación parece saltar al cruzar el norte, comprueba el cierre circular de 0° y 360°. Lee direcciones donde la amplitud sea apreciable. La amplitud MVI es una susceptibilidad equivalente, el módulo del vector en SI. La susceptibilidad de la roca se mide en muestras. [Referencia del visor](../../manuals/es/29_visor_inversiones.md).

## 7. Cambiar solo la regularización y cerrar la lectura

Repite el paso 4 en una carpeta **amplitude**, con **Regularización MVI → Por amplitud**. En el resultado **mvi**, selecciona **Amplitud MVI (SI)** y en **Corte** elige **Cota (m)**. Fija la escala común en **Color** y pulsa **Comparar variantes**. Abre el NPZ de **amplitude**. Para comparar la dirección, abre cada NPZ y vuelve a leer la misma celda del paso 6.

| Comprobación | Valor |
| --- | --- |
| Cota y escala común | 150 m · 0 a 0,26 SI |
| Por amplitud, medidas de ejecución | RMS 35,3 nT · RMS ponderado 0,705 · 4 iteraciones · 3,36 s · 375 MiB de pico RSS |
| Misma celda, por amplitud | 0,224 SI · I = −29,1° · D = +0,14° de cuadrícula |
| Celda vecina al norte, Y = 7 588 743,82 m | Por componente, 0,223 SI e I = −77,7°. Por amplitud, 0,256 SI e I = −81,1°. |

![Comparación de las dos regularizaciones MVI a la misma cota](../images/lightning-regularization-es.png)

**Vas bien si…** ambas regularizaciones alcanzan el objetivo, pero cambian la amplitud y la dirección de la misma celda. La inclinación también cambia unos 50° entre dos celdas vecinas de amplitud parecida. La dirección se lee como tendencia de una zona y se contrasta con otros datos, por ejemplo mediciones de remanencia en muestras. Los datos admiten varios modelos regularizados. En este ejercicio se puede afirmar que MVI reduce el RMS con los valores elegidos y admite una dirección efectiva distinta. El ajuste no separa contribuciones inducidas y remanentes ni determina de forma única la geometría, la profundidad o la dirección de una unidad geológica.

**Si ves esto, revisa…** si el visor rechaza la comparación, verifica propiedad, SRC y cota. **Comparar variantes** requiere la misma propiedad, por eso aquí se usa para dos MVI.
