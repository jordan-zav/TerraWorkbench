# Search III en Kemess · recorrido visual

[English](../en/search_iii_kemess.md) · [Português](../pt/search_iii_kemess.md) · [Índice de flujos](README.md)

## Descarga los datos y empieza

1. [Descarga el ZIP magnético ASCII original de Geoscience BC (2,1 GB)](https://www.geosciencebc.com/i/pdf/SearchIII/GBCR2018-02-ASCII-Magnetics.zip). En la [página oficial](https://www.geosciencebc.com/projects/2017-sea02/) figura en **Deliverables → Final Deliverables → Survey Data → Magnetic Database**.
2. Extrae los tres XYZ y sigue los [comandos de preparación](../../datasets/es/search_phase_iii.md) para generar **Kemess_SearchIII_30km_5Hz.csv**.
3. En QGIS, crea un proyecto de levantamiento en TerraWorkbench, entra en **Base de datos → Importar → Texto, CSV, XYZ o TSV** y abre ese CSV en el paso 1.

El recorrido lleva el recorte magnético Kemess de las observaciones a una grilla, RTP y Tilt. Las capturas corresponden a QGIS 3.44.12 con un perfil aislado. Las comparaciones usan productos CGG de Search Phase III, Geoscience BC. [Datos, informe y descarga](../../datasets/es/search_phase_iii.md#download-and-prepare-kemess) · [Preparación del CSV](../../../scripts/prepare_kemess.py)

En cada formulario del trabajo conectado se marca la revisión y se pulsa **Aceptar** para añadir el paso. El trabajo se ejecuta desde su ventana principal. QC, IGRF y nivelación se publican antes de pasar al siguiente trabajo. La grilla de apoyo y la micronivelación se ejecutan juntas en el paso 6.

## 1. Importar el CSV una sola vez

El proyecto de levantamientos conserva las filas, los canales y su historial. En **Bases de levantamientos > Base > Nuevo proyecto**, se crea el proyecto. En **Base > Importar > Texto, CSV, XYZ o TSV**, se abre **Kemess_SearchIII_30km_5Hz.csv**.

![Importación de Kemess con EPSG:26909](../images/kemess-visual-es-01-import.png)


| Campo | Valor |
| --- | --- |
| Formato, separador, decimal | Delimitado, coma, punto |
| Encabezado / primera fila de datos | 1 / 2 |
| X, Y, línea | **x_nad83_9n**, **y_nad83_9n**, **line** |
| Tipo de línea | **Entero** |
| Fecha, tiempo | **date_iso**, **fiducial** en s |
| CRS y mapa | **EPSG:26909** y **Crear mapa del levantamiento al importar** |

![Mapa con vuelos y controles](../images/kemess-visual-es-01-survey.png)


**Vas bien si…** La base muestra **562 355 filas** y el mapa distingue **162 vuelos** y **17 controles**. El borde turquesa marca el contorno exterior del levantamiento.

**Si ves esto, revisa…** Comprueba el SRC si el mapa cae fuera de la zona. Si aparece un nombre repetido, se vuelve a seleccionar la base Kemess existente. Para una importación adicional se requiere un nombre libre, incluidas las bases archivadas.

## 2. QC de vuelo

En **Herramientas > Trabajo conectado del levantamiento**, se agrega **QC de vuelo**. Los indicadores permiten inspeccionar velocidad, despeje e interrupciones en la adquisición.

![QC con fiducial en segundos y radar de despeje](../images/kemess-visual-es-02-qc.png)


| Campo | Valor |
| --- | --- |
| X, Y, línea | **x_nad83_9n**, **y_nad83_9n**, **line** |
| Tiempo, valor, despeje | **fiducial**, **mag_ave_diu**, **altrad_heli** |
| Velocidad mínima, despeje máximo, intervalo máximo | **10 m/s**, **250 m**, **1 s** |
| Giro máximo | **35°** |
| Otros límites | **0**, desactivados |

![Canales de QC publicados](../images/kemess-visual-es-02-qc-result.png)


Aparecen canales de QC y la base conserva 562 355 filas. El resultado de QC tiene una mediana de **26,5 m/s** y **37** muestras por encima de **250 m**. Revisa que el tiempo esté en segundos si aparecen velocidades extremas. Para investigar un despeje alto se compara el radar con **altlas_heli** y **gpsz − dem**.

## 3. Calcular la corrección diurna

Cada sensor se corrige antes de promediarlos. En **Canal > Calcular**, se ejecutan tres fórmulas, en este orden.

| Salida | Expresión | Unidad |
| --- | --- | --- |
| **port_diu** | **c('magport_lag') - c('diurnal_cor')** | nT |
| **star_diu** | **c('magstar_lag') - c('diurnal_cor')** | nT |
| **ave_diu** | **(c('port_diu') + c('star_diu')) / 2** | nT |

![Calculadora para babor](../images/kemess-visual-es-03-port_diu.png)

![Calculadora para estribor](../images/kemess-visual-es-03-star_diu.png)

![Calculadora para el promedio](../images/kemess-visual-es-03-ave_diu.png)


![Promedio calculado y promedio CGG en la misma tabla](../images/kemess-visual-es-03-diurnal-result.png)


**ave_diu** abarca **55 605,33 a 62 336,74 nT** y coincide con **mag_ave_diu** a unos **0,001 nT**. Revisa las tres fórmulas cuando falten **star_diu** o **ave_diu**. El IGRF requiere el promedio ya publicado.

## 4. Retirar IGRF por fecha

En un trabajo conectado se agrega **Retirar IGRF por fecha**. La altura de GPS **gpsz** se usa como aproximación a la altura elipsoidal en metros.

![IGRF configurado con ave_diu, gpsz y date_iso](../images/kemess-visual-es-04-igrf.png)


| Campo | Valor |
| --- | --- |
| Valor | **ave_diu** |
| X, Y | **x_nad83_9n**, **y_nad83_9n** |
| Altura, fecha | **gpsz**, **date_iso** |
| Fecha constante | Vacía |

![Canal residual publicado junto a la fecha y el campo observado](../images/kemess-visual-es-04-igrf-result.png)


**ave_diu_igrf** queda entre **−971,84 y 5 767,29 nT**. El campo IGRF-14 calculado queda en promedio **17,81 nT** por debajo del canal **igrf** de CGG, basado en IGRF 2015. Revisa **date_iso** antes de repetir si aparece «Invalid survey calendar date». El canal **date** del CSV usa AAAAMMDD. Si el formulario propone **altlas_heli**, se cambian por separado valor y altura.

## 5. Nivelar con controles aceptados

En el panel de capas se activa **Líneas de control** (**Tie lines**). Con la herramienta de selección de QGIS se seleccionan sus 17 entidades. En **Herramientas > Controles, lag y rumbo**, se marca la confirmación y se pulsa **Aceptar controles seleccionados**. Para esta acción se usa el canal de línea y la selección del mapa. Los controles de lag y rumbo se dejan como están. Después se añade **Nivelar con controles aceptados** en **Trabajo conectado del levantamiento** y se ejecuta el trabajo.

![Las 17 líneas de control seleccionadas en el mapa](../images/kemess-visual-es-05-select-controls.png)

![Confirmación de los controles medidos](../images/kemess-visual-es-05-accept-controls.png)


| Campo de Nivelar con controles aceptados | Valor |
| --- | --- |
| X, Y, línea | **x_nad83_9n**, **y_nad83_9n**, **line** |
| Valor y controles | **ave_diu_igrf** y la máscara recién guardada |
| Sigma de rechazo robusto | **4,5** |
| Peso de las diferencias de ajuste entre vuelos contiguos | **4** |

![Nivelación con peso 4](../images/kemess-visual-es-05-level.png)

![Resultado de la nivelación en Tie-line misties](../images/kemess-visual-es-05-misties.png)


**Vas bien si…** Se abre **Misties de líneas de control** y muestra **1 061 de 1 082** cruces aceptados, con RMS de **17,62 a 12,88 nT**. Esa ventana confirma que el paso terminó. El ajuste histórico con peso cero da **12,49 nT** y sirve para reconocer la cifra **17,6 → 12,5 nT** de la guía anterior. El resumen **Cruces aceptados** cuenta los cruces admitidos. La columna **Aceptado** permite revisar los rechazos.

**Si ves esto, revisa…** Revisa que la selección pertenezca a la capa de controles y que el valor sea el residual IGRF. La capa de muestras y la de vuelos no representan esa selección.

![Antes y después de nivelar frente a RMI de CGG. Fila inferior, ventana SW.](../images/kemess-comparison-level.png)


## 6. Generar el apoyo y micronivelar

En **el mismo trabajo conectado**, se agrega **Interpolar todo el levantamiento** y, a continuación, **Micronivelación direccional**. La grilla de apoyo estima el componente alineado con el vuelo.

![Apoyo bidireccional PCHIP solo con vuelos](../images/kemess-visual-es-06-support.png)

![Longitudes de onda iniciales a partir del espaciado medido](../images/kemess-visual-es-06-micro-defaults.png)

En el recorte completo de Kemess el formulario propone **900 × 3 050 m**. Introduce **55° / 750 / 2 500 m** para reproducir la receta de comparación.

![Micronivelación con la grilla de apoyo seleccionada](../images/kemess-visual-es-06-micro.png)


| Campo | Valor |
| --- | --- |
| Observación en ambos pasos | **ave_diu_igrf_lev**, el canal nivelado |
| Apoyo | **PCHIP bidireccional solo con vuelos**, **line**, máscara revisada |
| Celda, blanqueo, hueco entre líneas, hueco entre muestras | **50, 500, 500, 100 m** |
| Grilla de entrada | Paso PCHIP inmediatamente anterior |
| Azimut, transversal, longitudinal | **55°**, **750 m**, **2 500 m** |

![Canales nivelado, micronivelado y componente retirado en la línea 10403](../images/kemess-visual-es-06-micro-result.png)


El componente retirado forma franjas finas paralelas a los vuelos. En el recorte, su RMS es **13,25 nT** y el 96 % central de las celdas cae entre **−29,40 y +29,02 nT**. En el SW el RMS es **4,08 nT**. Revisa la entrada cuando el selector esté vacío. Se añade el apoyo en la misma cadena o se elige una grilla publicada de la misma base y CRS. El canal de corrección de la nivelación contiene los ajustes de línea. Para estos dos pasos se selecciona el campo nivelado.

En un levantamiento sintético con líneas cada 200 m y celdas de 25 m, el par 750 × 2 500 m redujo el RMS de las franjas un 90,0 % y conservó entre el 91,7 % y el 98,4 % del pico verdadero de los blancos compactos de 300 a 1 200 m. El lineamiento a 4° del vuelo retuvo el 76,3 % de su pico. Los antiguos valores fijos de 100 × 1 000 m redujeron las franjas solo un 0,2 % para ese espaciamiento. Un blanco de 150 m situado entre vuelos llegó a la grilla de apoyo con el 34,2 % del pico verdadero, lo que muestra la dependencia del muestreo transversal.

El trabajo conectado propone 3,75 veces el espaciado medido entre líneas de producción en sentido transversal y 12,5 veces en sentido longitudinal. Redondea a los 50 m más cercanos, con un mínimo de 50 m. Si falta el espaciado, propone 750 m transversales y 2 500 m longitudinales. Revisa estos valores iniciales con la geometría del levantamiento y el componente retirado.

![Antes y después de micronivelar junto al RMI de CGG](../images/kemess-comparison-micro.png)

![Componente retirado con escala común. Las cruces marcan los sitios de contraste.](../images/kemess-comparison-removed.png)


## 7. Interpolar todo el levantamiento

En la base se selecciona **ave_diu_igrf_lev_mlev**. En **Herramientas > Crear grilla del canal seleccionado**, se interpola el residual con el gradiente transversal medido.

![Formulario de la grilla final](../images/kemess-visual-es-07-grid.png)


| Campo | Valor |
| --- | --- |
| Método | **Interpolación bidireccional de líneas de vuelo** |
| Interpolación transversal, gradiente | **Gradiente transversal medido, 25 %**, **transgrad** |
| CRS, celda | **EPSG:26909**, **50 m** |
| Blanqueo / hueco entre líneas / hueco entre muestras | **500 / 500 / 100 m** |
| Archivo de salida | **Kemess RMI.tif** |
| Excluir líneas de control | **19130, 19144, 19150, 19153, 19160, 19163, 19170, 19173, 19180, 19183, 19190, 19200, 19210, 19220, 19231, 19242, 19252** |

![RMI final de 50 m](../images/kemess-visual-es-07-grid-result.png)


**Vas bien si…** El ráster indica **50 m** y **nT**, cubre las líneas de vuelo y conserva los huecos de cobertura.

**Si ves esto, revisa…** Revisa celda y blanqueo cuando el formulario presente valores automáticos. Si falta **transgrad**, se puede usar PCHIP y registrar la diferencia respecto a este ejercicio.

![PCHIP, mezcla del gradiente y referencia MAGge_RMI de CGG](../images/kemess-comparison-grid.png)


## 8. Aplicar RTP y Tilt como dos filtros

Selecciona **Kemess RMI** en la **Flujo de trabajo TerraWorkbench**. El catálogo muestra cada operador una vez. Añade **RTP — Reducción al polo (IGRF-14 / manual, estabilizada)** y luego **TDR — Tilt**. Abre **Parámetros** para cada filtro.

![Pila con RTP seguido de Tilt](../images/kemess-visual-es-08-stack.png)

![RTP manual en la pila](../images/kemess-visual-es-08-rtp.png)

![Tilt con diferencias centrales y signo de CGG](../images/kemess-visual-es-08-tilt.png)


| Campo | Valor |
| --- | --- |
| RTP · campo, inclinación, declinación verdadera | **Manual (0)**, **75,15°**, **19,11°** |
| RTP · tendencia, relleno reflejado, ventana, restaurar tendencia | **Media (0)**, **25 %**, **100 %**, **0** |
| RTP · magnetización, ganancia y media | Ángulos vacíos, **100**, conservar media **1** |
| Tilt · X/Y, signo, Butterworth | **Diferencias centrales**, **positivo hacia abajo (como CGG)**, **0 m** |
| Extensión final espectral | Vacía para el recorte entero |
| Salidas | Carpeta de salida y **Guardar cada ráster intermedio** |

Para obtener solo el SW, en **Extensión final espectral** se escribe **633620,642620,6307977,6316977** en EPSG:26909. La pila usa hasta **10 km** de datos reales alrededor y recorta al terminar. Al pulsar **Aplicar**, ambos filtros se ejecutan en la misma pila.

El informe de CGG (GBCR2018-02, página 17) declara un RTP con declinación **18° E** e inclinación **75°**, con magnetización solo inducida. Los valores **19,11°** y **75,15°** de esta guía provienen del IGRF-14 en la fecha y el lugar del levantamiento. Para cotejar con el RTP y el Tilt de CGG en las mismas condiciones, se repite el RTP en modo manual con **75°** y **18°**. El mismo informe describe la nivelación con controles, la micronivelación y la grilla mejorada con gradiente transversal medido, pero no publica sus parámetros. Por eso la comparación con CGG mide una cercanía y no una igualdad celda a celda.

![Límites SW en la extensión final espectral](../images/kemess-visual-es-08-stack-sw.png)


![RTP en nT](../images/kemess-visual-es-08-rtp-result.png)

![Tilt en grados y con escala propia](../images/kemess-visual-es-08-tilt-result.png)

Abre el GeoTIFF intermedio de RTP desde la carpeta de ejecución, selecciona la capa y activa **Sombreado**. Acércate para inspeccionar las transiciones con sombreado suave.

![Acercamiento del RTP con sombreado visual](../images/kemess-visual-es-08-rtp-zoom.png)


El RTP abarca **−889,39 a 6 562,54 nT** y el Tilt **−89,97° a +89,80°**, con transiciones visibles. Revisa la simbología de Tilt si el mapa parece binario. Se recalculan sus límites para ese ráster o se fija la escala de **−90° a +90°**. Si el patrón se invierte respecto a CGG, se selecciona **Positivo hacia abajo**. El antiguo algoritmo combinado de Processing quedó obsoleto y sigue disponible para modelos guardados.

![RMI de entrada, RTP y RTP de CGG](../images/kemess-comparison-rtp.png)

![Tilt histórico, Tilt de este recorrido y Tilt de CGG con la misma escala](../images/kemess-comparison-tilt.png)


La pila conserva el nombre de la grilla y concatena todos los operadores en orden de ejecución. Los productos del ejercicio son **Kemess RMI > RTP** y **Kemess RMI > RTP > TDR**. Si renombras una grilla intermedia, su nuevo nombre sirve de base para los filtros siguientes.

## 9. Cotejar la referencia CGG

En **Importar > Archivo de grilla de levantamiento** se abre cada GRD. [Importar y conservar GRD](geosoft_grd.md)

| Producto | Grilla de CGG |
| --- | --- |
| Residual | **MAG_RMI** |
| Residual mejorado | **MAGge_RMI** |
| RTP y Tilt | **MAGge_RMI_RTP**, **MAGge_RMI_RTP_TILT** |
| Sistema, celda y solape | **EPSG:26909**, **50 m**, centros alineados y máscara común |

![Selector de importación con el residual mejorado de CGG](../images/kemess-visual-es-09-cgg-import.png)

![Grilla CGG MAGge_RMI en la extensión de Kemess](../images/kemess-visual-es-09-cgg-result.png)

![Diferencia Tilt TerraWorkbench menos CGG para las tres longitudes ensayadas](../images/kemess-comparison-difference.png)


Las anomalías se cotejan sobre la misma extensión y con la misma escala. Revisa CRS, desplazamiento de centros y NoData cuando aparezca una franja en el límite del solape. La ventana SW mide **9 × 9 km**, con esquina inferior izquierda **E 633620, N 6307977**.

| Tilt, máscara común | RMS de franjas SW | RMS frente a CGG SW | RMS frente a CGG completo |
| --- | ---: | ---: | ---: |
| Histórico, IDW | 9,40° | 17,99° | 11,98° |
| **750 × 2 500 m** | **3,82°** | **16,07°** | **12,83°** |
| 850 × 2 000 m | 3,08° | 15,89° | 13,39° |
| 900 × 2 500 m | 3,12° | 15,90° | 13,33° |
| CGG | 2,85° | — | — |

Se usa **750 × 2 500 m** porque mantiene la mejora del SW y reduce la discrepancia en todo el recorte frente a las dos variantes de mayor respuesta. El RMS del componente retirado suavizado a σ = 500 m es **0,50 nT**. Las anomalías marcadas se mantienen, aunque cambian sus amplitudes. El alto SW pasa de **637 a 630 nT** de contraste local, frente a **644 nT** de CGG. En **K** el bajo pasa de **−176 a −190 nT**, frente a **−182 nT** de CGG. Los mayores aumentos respecto al Tilt histórico aparecen en partes del norte y del este. La banda direccional incluye señal que puede ser geológica.

## 10. Invertir y registrar modelo (MVI)

El ejercicio opcional compara el residual observado con la predicción de una inversión vectorial magnética sobre superficie de referencia plana. Se crea un polígono EPSG:26909 de **4 × 4 km** centrado en **E 636772,638, N 6322926,723**. En **Base > Recortar base por polígono** se crea una base nueva. En la Calculadora se crea **rmi_flights** con **where(c('mascara') == 0, c('ave_diu_igrf_lev_mlev'), null)**. Se reemplaza **mascara** por el nombre de la máscara revisada en el paso 5. En **Trabajo conectado del levantamiento** se añade **Invertir y registrar modelo**.

![Formulario MVI con el residual de vuelo recortado](../images/kemess-visual-es-10-mvi.png)

| Campo | Valor |
| --- | --- |
| Modelo, valor, cota | **MVI**, **rmi_flights**, **gpsz** positiva arriba |
| X, Y | **x_nad83_9n**, **y_nad83_9n** |
| Celda, profundidad, margen | **500 × 500 × 400 m**, **1 600 m**, **2** celdas |
| Incertidumbre, iteraciones, celdas activas máximas | **10 nT**, **2**, **8 000** |
| Campo, inclinación, declinación de cuadrícula | **56 562 nT**, **75,15°**, **17,15°** |
| Regional constante | Retirar mediana desmarcado |

![Observaciones, predicción y residual en la base recortada](../images/kemess-visual-es-10-mvi-result.png)

La ventana contiene **14 993 filas** y la inversión usa **13 947 observaciones de vuelo finitas**. Tras dos iteraciones, el RMS residual es **211,47 nT** y el ajuste objetivo queda sin alcanzar. Revisa si se seleccionó un ráster, si se incluyeron controles o si la cota corresponde al despeje. Selecciona puntos de vuelo micronivelados con altura absoluta. El formulario conectado usa una superficie de referencia plana. El cuaderno de Search III muestra una variante con DEM, 96 observaciones y RMS residual de **199,8 nT**.

Para TGA se usa una pila separada desde el RMI o RTP que corresponda a la referencia. **MAGge_RMI_ASIG** es TGA sobre el residual mejorado, en nT/m.

## 11. Abrir el historial de procesamiento de Tilt

Selecciona **Kemess RMI > RTP > TDR** en el Flujo de trabajo TerraWorkbench y pulsa **Ver historial de procesamiento**. La misma acción está en **TerraWorkbench** en el menú de la capa ráster.

![Historial de procesamiento de Tilt con los parámetros del filtro seleccionados](../images/kemess-visual-es-11-history.png)

**Vas bien si…** La lista incluye el CSV, la base de levantamientos, la interpolación, RTP y Tilt. Selecciona Tilt para ver sus parámetros.

**Si ves esto, revisa…** Si aparecen menos pasos, comprueba el nombre del ráster seleccionado y que se haya generado en el paso 8.
