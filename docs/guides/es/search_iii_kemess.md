# Search III en Kemess · recorrido visual

[English](../en/search_iii_kemess.md) · [Português](../pt/search_iii_kemess.md) · [Índice de flujos](README.md)

El linaje de este recorrido se exporta desde QGIS con **Exportar diagrama…**. Se muestran los pasos de procesamiento. [Geoscience BC](../../datasets/es/search_phase_iii.md)

![Linaje de Search III, desde control de vuelo y corrección diurna hasta RTP, Ángulo Tilt, TGA y 1VD](../images/es-lineage-kemess.svg)

## Descarga los datos y empieza

1. [Descarga el ZIP magnético ASCII original de Geoscience BC (2,1 GB)](https://www.geosciencebc.com/i/pdf/SearchIII/GBCR2018-02-ASCII-Magnetics.zip). En la [página oficial](https://www.geosciencebc.com/projects/2017-sea02/) figura en **Deliverables → Final Deliverables → Survey Data → Magnetic Database**.
2. Extrae los tres XYZ y sigue los [comandos de preparación](../../datasets/es/search_phase_iii.md) para generar **Kemess_SearchIII_30km_5Hz.csv**.
3. En QGIS, crea un proyecto de levantamiento en TerraWorkbench, entra en **Base de datos → Importar → Texto, CSV, XYZ o TSV** y abre ese CSV en el paso 1.

El recorrido lleva el recorte magnético Kemess de las observaciones a una grilla, RTP y Ángulo Tilt. Las capturas corresponden a QGIS 3.44.12 con un perfil aislado. [Datos, informe y descarga](../../datasets/es/search_phase_iii.md#download-and-prepare-kemess) · [Preparación del CSV](../../../scripts/prepare_kemess.py)

El CSV también conserva los canales crudos de ambos sensores. Para empezar desde ellos se sigue [Magnetometría desde canales crudos](../../manuals/es/06_perfiles_qc.md#magnetometría-desde-canales-crudos).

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


![Promedio calculado y promedio publicado en la misma tabla](../images/kemess-visual-es-03-diurnal-result.png)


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


**ave_diu_igrf** queda entre **−971,84 y 5 767,29 nT**. El campo IGRF-14 calculado queda en promedio **17,81 nT** por debajo del canal **igrf** publicado, basado en IGRF 2015. Revisa **date_iso** antes de repetir si aparece «Invalid survey calendar date». El canal **date** del CSV usa AAAAMMDD. Si el formulario propone **altlas_heli**, se cambian por separado valor y altura.

## 5. Nivelar con controles aceptados

En el panel de capas se activa **Líneas de control** (**Tie lines**). Con la herramienta de selección de QGIS se seleccionan sus 17 entidades. En **Herramientas > Controles, lag y rumbo**, se marca la confirmación y se pulsa **Aceptar controles seleccionados**. Para esta acción se usa el canal de línea y la selección del mapa. Los controles de lag y rumbo se dejan como están. Después se añade **Nivelar con controles aceptados** en **Trabajo conectado del levantamiento** y se ejecuta el trabajo.

![Las 17 líneas de control seleccionadas en el mapa](../images/kemess-visual-es-05-select-controls.png)

![Confirmación de los controles medidos](../images/kemess-visual-es-05-accept-controls.png)


| Campo de Nivelar con controles aceptados | Valor |
| --- | --- |
| X, Y, línea | **x_nad83_9n**, **y_nad83_9n**, **line** |
| Valor y controles | **ave_diu_igrf** y la máscara guardada |
| Método y cota | **Variable a lo largo de la línea** y **gpsz** |

![Nivelación variable con controles aceptados](../images/kemess-visual-es-05-level.png)

![Desajustes en cruces después de nivelar](../images/kemess-visual-es-05-misties.png)

La opción **Variable a lo largo de la línea** conserva una constante robusta por vuelo y control, ponderada por la incertidumbre de los cruces, y registra la corrección por punto. Es el mismo ajuste del cuaderno y de la interfaz. En el diagnóstico del suroeste con el IGRF suministrado mejoraron **9 de 16** controles reservados. La ganancia mediana de **0,091 nT** quedó dentro de la variación de **0,214 nT** entre particiones y se descartó la corrección variable.

En el suroeste tranquilo, franjas continuas paralelas a los vuelos de 55° alternan con el sentido de vuelo. La diferencia con signo fue de **−23 nT** en babor bruto, **−10 nT** tras la compensación y **−6 nT** tras el lag. Los controles 19144 y 19150 registran la diferencia. Una constante de rumbo y los pesos en los cruces dejaron las franjas. La causa probable es un residuo de compensación que sigue sin demostrarse.

## 6. Preparar el apoyo y aplicar la micronivelación

Se agrega **Interpolar todo el levantamiento** con el residual nivelado y la máscara revisada. Se usa cúbico natural solo con vuelos, cuatro subdivisiones, celda de 50 m, azimut de 55°, blanqueo de 500 m y huecos máximos de 500 m entre líneas y 100 m entre muestras.

![Apoyo cúbico natural](../images/kemess-visual-es-06-support.png)

En **Micronivelación direccional** se seleccionan ese apoyo y el mismo canal. Se aplica la propuesta de **950 × 3 100 m**, suavizado FWHM de **500 m** y tope de **6 nT**. Reduce las franjas alargadas de 55° que deja la constante por línea. Su causa queda por demostrar y corregir.

El valor **−1** propone el tope automático, **3,92 nT** en estos datos. El 69 % de las muestras llega a ese límite y quedan franjas débiles en el Ángulo Tilt. El tope de 6 nT se eligió para este levantamiento tras revisar los mapas. En otro levantamiento conviene partir del automático, revisar el componente retirado y subirlo por pasos. Las cuentas por falta de líneas requieren revisar el interpolador y el muestreo, como en [Altiplano](altiplano_low_latitude.md).

![Micronivelación con tope de 6 nT y suavizado longitudinal](../images/kemess-visual-es-06-micro.png)

En planta se retiran **4,03 nT RMS** y hasta **9,99 nT**. Frente a la amplitud local en una ventana de 1,5 km, la mediana es **0,43 %** y el P95 **1,72 %**. Se retiran **5,30 nT** sobre el alto de **511 nT** (1,04 %). La razón direccional de 400–600 m baja de **0,498 a 0,362** en el bloque y de **7,96 a 0,25** en la ventana del cuaderno.

![Componente retirado en planta y detalle del suroeste](../images/kemess-removed-es.png)

En los rasgos fuertes a menos de 15° del vuelo, el gradiente transversal cambia **−0,9 %** en mediana. El coste recae en los cuerpos delgados, débiles y paralelos al vuelo. La prueba añade al canal nivelado cuerpos sintéticos con perfil gaussiano y compara la señal conservada.

| Cuerpo sintético | Tope automático | Tope de 6 nT |
| --- | --- | --- |
| 2,5 km de largo, semiancho de 300 m, cualquier rumbo | 99–100 % | 96–100 % |
| 8 km de largo, semiancho de 150 m, a 20° o más del vuelo | 95–100 % | 93–100 % |
| 8 km de largo, semiancho de 150 m, a 10° del vuelo | 90–91 % | 85–89 % |
| 8 km de largo, semiancho de 150 m, paralelo al vuelo, 5 nT | 91 % | 74 % |

Un rasgo débil alineado con los vuelos se coteja con el canal previo a la micronivelación antes de interpretarlo o descartarlo.

![Relieve del suroeste antes y después, con luz a 145°](../images/kemess-suroeste-145-es.png)

## 7. Interpolar todo el levantamiento

En **Herramientas > Crear grilla del canal seleccionado**, se selecciona el residual micronivelado **ave_diu_igrf_lev_mlev**. Se usa interpolación bidireccional cúbica natural, solo con vuelos y con los límites anteriores. La celda es de 50 m en EPSG:26909 y la malla de trabajo de 12,5 m. Se excluyen las 17 líneas de control del paso 5. Para reproducir los centros del cuaderno, se fija la extensión exterior E 622875–651825 m, N 6307875–6337975 m.

![Formulario de grilla cúbica natural](../images/kemess-visual-es-07-grid.png)

El modo cúbico con gradiente mezcla un 25 % de la estimación que usa **transgrad** en nT/m.

![Opción con gradiente transversal medido](../images/kemess-visual-es-07-grid-gradient.png)

![Residual de 50 m](../images/kemess-visual-es-07-grid-result.png)

## 8. Aplicar RTP, Ángulo Tilt y derivadas

En el **Flujo de trabajo TerraWorkbench** se añade RTP a la grilla nueva y se encadena **Ángulo Tilt**. Para RTP se usa campo manual con 75,15° de inclinación y 19,11° de declinación verdadera, media, 25 % de relleno reflejado y ventana del 100 %. Para el Ángulo Tilt se usan diferencias centrales, signo positivo hacia abajo y un corte Butterworth de **500 m**, dos veces el espaciado entre líneas.

![Pila de RTP y Ángulo Tilt](../images/kemess-visual-es-08-stack.png)

La grilla residual y el RTP conservan todas sus longitudes de onda. El filtro suaviza los productos derivados, que amplifican las longitudes de onda cortas que los vuelos no resuelven entre líneas. A 500 m conserva el 71 % de la amplitud, a 750 m el 91 % y a 1 km el 97 %. Un corte más largo limpia más el mapa y borra detalle que los vuelos sí resuelven. Para blancos angostos a lo largo de una línea se consulta también el Ángulo Tilt con el corte en **0**.

A partir del RTP se recalculan la primera derivada vertical y la **Amplitud del gradiente total (TGA)**, en nT/m. Para aplicarles el mismo corte se añade antes **Butterworth de paso bajo** con 500 m y orden **2**. El Ángulo Tilt se interpreta donde el gradiente supera el ruido. El Ángulo Tilt es denso en todo el bloque, con vuelos a unos 94 m sobre el terreno y líneas cada 250 m. Esta textura también aparece en la grilla publicada.

![RTP en nT](../images/kemess-visual-es-08-rtp-result.png)

![Ángulo Tilt en grados](../images/kemess-visual-es-08-tilt-result.png)

## 9. Invertir y registrar modelo (MVI)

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

La variante del cuaderno usa el DEM y 96 observaciones con cota GPS absoluta. El RMS de **204,27 nT** supera el objetivo de ajuste.

## 10. Abrir el historial de procesamiento de Ángulo Tilt

Selecciona **Kemess RMI > RTP > Ángulo Tilt** en el Flujo de trabajo TerraWorkbench y pulsa **Ver historial de procesamiento**. La misma acción está en **TerraWorkbench** en el menú de la capa ráster.

![Historial de procesamiento de Ángulo Tilt con los parámetros del filtro seleccionados](../images/kemess-visual-es-11-history.png)

El historial incluye el CSV, la base, la micronivelación, la interpolación, RTP y Ángulo Tilt.

## 11. Cotejar las grillas publicadas del conjunto de datos

Cada GRD se abre en **Importar > Archivo de grilla de levantamiento**. Se cotejan el cúbico sin gradiente con **MAG_RMI** y la variante con gradiente con **MAGge_RMI** sobre centros alineados y máscara común. Las grillas publicadas aplican otras decisiones de nivelación. La diferencia por sí sola no mide el error. Los sesgos (local menos publicado) son **+12,36 nT** y **+12,38 nT**. Las desviaciones estándar son **11,21 nT** y **14,81 nT**, respectivamente.

[Ver el Ángulo Tilt recalculado sobre ambas grillas con el mismo filtro](../images/kemess-tilt-publicada-es.png) · [Geoscience BC](../../datasets/es/search_phase_iii.md#source-citation-and-use)

Fuente de los datos: Geoscience BC. CGG Canada Services Ltd. (2018). *Search Project Phase III: MIDAS High Resolution Magnetic and Radiometric Survey, project 701503*. Geoscience BC Report 2018-02, 72 pp.

[Solución de problemas · El campo residual queda desplazado al retirar IGRF](troubleshooting.md#el-campo-residual-queda-desplazado-al-retirar-igrf)
