# Gravimetría conectada en QGIS

Los preajustes **bouguer** e **isostasy** usan la paleta **blue_white_red** y unidades de mGal. **bouguer** toma por defecto los percentiles 2 y 98. **isostasy**, cuyo alias es **isobouguer**, amplía esos límites para que sean simétricos respecto de cero. Los títulos predeterminados son **Anomalía de Bouguer**, **Anomalía isostática residual** e **Intensidad magnética residual** para **rmi**.

## Descarga los datos y empieza

Para el **ejercicio público de gravedad absoluta**, [descarga southern-africa-gravity.csv.xz](https://github.com/fatiando-data/southern-africa-gravity/releases/download/v1/southern-africa-gravity.csv.xz), descomprímelo y abre el CSV en **Bases de levantamientos → Importar → Texto, CSV, XYZ o TSV**. Revisa las [coordenadas y columnas](../../datasets/es/southern_africa_gravity.md) antes de ejecutar Gravedad normal. Para ocupaciones CG-5 originales, sigue el [tutorial Carson Sink](carson_sink_gravity.md).

> **Gravimetría terrestre validada con datos de campo** · En Carson Sink se reprodujo el flujo desde las lecturas CG-5 y una red multibase de 19 días hasta la anomalía de Bouguer completa. El RMSE en estaciones fue de 0,44 mGal respecto a la reducción publicada. Bushveld comprobó la reducción regional desde gravedad absoluta. La reducción costera y marina se probó desde la anomalía de aire libre publicada hasta Bouguer completa y una grilla de mínima curvatura en la bahía de Monterey, con 254 muestras de tierra y agua de los productos IGPP v33 y SRTM15+. La corrección de movimiento se comprobó con un ejemplo separado de barco. [IGPP v33](https://www.generic-mapping-tools.org/remote-datasets/earth-faa.html).
>
> **Reducción aérea cruda en desarrollo** · El término de Eötvös de Harlan (1968) está disponible y se contrastó con la corrección de movimiento entregada de QUEST (RMSE de 0,205 mGal). La reducción completa desde aceleraciones crudas AIRGrav sigue en desarrollo.

Para trabajar con ocupaciones CG-5 reales, sigue [Carson Sink desde campo hasta inversión 3D](carson_sink_gravity.md).

[English](../en/gravity_workflow.md) · [Español](../es/gravity_workflow.md) · [Português](../pt/gravity_workflow.md)

Descarga el [CSV sintético](../../../sample_data/synthetic/gravity_workflow.csv) y el [MDE](../../../sample_data/synthetic/gravity_dem.tif). Estos ejemplos CC0 contienen 56 lecturas simuladas, un SRC proyectado local y una base conocida. Las capturas usan QGIS 3.44.12. Si el levantamiento ya tiene gravedad absoluta corregida, comienza la reducción en gravedad normal. Al final se incluye un ejemplo público pequeño.

Abre **Ráster → TerraWorkbench → Bases de levantamiento**, crea un proyecto y elige **Base de datos → Importar → Texto, CSV, XYZ o TSV**. Tras importar, abre **Herramientas → Trabajo conectado del levantamiento**. Marca la casilla de revisión y pulsa **Aceptar** en cada formulario. Luego pulsa **Ejecutar cadena revisada**. Las capturas muestran pasos con nombre. En un trabajo nuevo, selecciona la salida correspondiente en la lista de pasos anteriores, que puede mostrar identificadores como step1. El trabajo registra versiones inmutables de canales y añade las grillas como capas de QGIS.

Las capturas muestran la interfaz usada en el ejemplo. Sigue los nombres de controles y capas de este texto.

## 1. Importar el CSV

![Importar el CSV](../images/gravity-es-import.png)

| Campo | Valor |
| --- | --- |
| Formato delimitado; punto decimal | Coma, encabezado 1, datos desde la fila 2 |
| Geometría | x, y, line; EPSG:32631 |
| Unidades | gravity_mgal y tide_mgal en mGal; alturas en m; time en s |

![Resultado · Importar el CSV](../images/gravity-es-import-result.png)

La tabla tiene 56 filas, con 54 muestras móviles y dos repeticiones de base.

Si aparece una sola columna, revisa la coma. Si el mapa está desplazado, revisa X/Y y el SRC.

## 2. Gravímetro, deriva, marea y Eötvös

![Corregir lectura, deriva, marea y Eötvös](../images/gravity-es-record.png)

| Campo | Valor |
| --- | --- |
| Lectura y marea | gravity_mgal; tide_mgal |
| Tiempo y máscara de base | time (s); base_repeat |
| Modelo de deriva y gravedad de base | Repeticiones en base fija; 978020 mGal |
| Signo Eötvös y geometría | Sumar término; x, y, line |

![Resultado · Corregir lectura, deriva, marea y Eötvös](../images/gravity-es-record-result.png)

Las dos lecturas de base quedan en 978020 mGal. La deriva va de 0,0 a 1,2 mGal, la marea de 0,10 a 0,16 mGal y Eötvös llega a 374,37 mGal.

Si hay filas vacías, revisa la cobertura de base y el orden temporal por línea. Usa el signo del equipo. Suministra la marea como término a restar y desactiva Eötvös en levantamientos estacionarios.

### Sintetizar la marea terrestre

Importa el [ejemplo de 10 lecturas sin canal de marea](../../../sample_data/synthetic/gravity_tide.csv) en EPSG:32631. Elige **Tierra sólida · Longman 1959** en el mismo paso del gravímetro. Selecciona **time** (segundos), indica **2026-01-01T12:00:00Z** como hora a 0 s y usa **observation_height** (metros sobre el nivel medio del mar). El origen requiere Z o un desfase UTC numérico. Conserva el factor gravimétrico de 1,16. Elige **Repeticiones en base fija**, selecciona **base_repeat**, indica 978020 mGal y desactiva Eötvös.

![Opciones de Longman](../images/gravity-es-tide-form.png)

El canal de marea contiene la contribución a la gravedad hacia abajo en mGal. El paso la resta de cada lectura antes de estimar la deriva. Las dos repeticiones quedan en 978020 mGal y las otras ocho filas abarcan 978020,05–978020,40 mGal. En Processing, **Corrección de gravedad móvil** ofrece la misma fuente de marea y los mismos campos. Para este ejemplo usa 0,12 mGal/h y desactiva Eötvös. Longman modela la marea lunisolar de la Tierra sólida.

La comparación horaria a 0°, 30°, 50° y 70° N durante 30 días de enero de 2024 dio una diferencia absoluta máxima de 4,59 µGal y un RMS por sitio de 1,03–1,38 µGal frente a ETERNA PREDICT 3.4 con HW95. Ambas predicciones usaron el mismo factor de 1,16 para la marea lunisolar de la Tierra sólida. Longman es adecuado como opción inicial para la precisión típica de exploración de 10–50 µGal. Si el presupuesto de error de la corrección es de pocos µGal, suministra un canal de marea de un modelo adecuado al sitio e incluye la carga oceánica cuando corresponda. [Wenzel (1996), ETERNA](https://publikationen.bibliothek.kit.edu/188396).

### Ajustar dos circuitos con bases fijas

Importa la [red de 17 lecturas](../../../sample_data/synthetic/gravity_multibase.csv) en EPSG:32631. Importa **station_id** y **circuit_id** como texto. En el paso del gravímetro, desactiva la marea para estos datos y elige **Red multibase · lineal por circuito**. Selecciona **time**, **station_id**, **circuit_id** y **reading_std_mgal**. Escribe **{"A": 978020, "B": 978022}** para las bases fijas. Los pesos son 1/σ². El error constante de 0,01 mGal se aplica cuando no seleccionas un canal de error. El umbral inicial es 3 errores estándar del residuo ajustados por apalancamiento.

![Opciones de red multibase](../images/gravity-es-network-form.png)

El ajuste disperso supera el límite del antiguo solver denso. Revisa los circuitos y bases fijas, los grados de libertad y el RMS de residuos en mGal ponderado por la inversa de la varianza. Una lectura con apalancamiento cercano a 1 carece de control independiente del residuo. La base registra el apalancamiento, el número de lecturas válidas por estación, los residuos estandarizados y las marcas. Un posible atípico tiene |r/σ| mayor que el umbral. La marca queda vacía cuando no se puede evaluar el residuo.

La gravedad ajustada en R1 y R2 es 978021,25 y 978019,75 mGal. Las derivas son +0,36 y −0,18 mGal/h. La tabla muestra primero la lectura 11 con un residuo de +0,16 mGal. Las marcas conservan las lecturas en el ajuste para revisión. La base guarda todos los residuos, marcas y errores formales de estación. Usa el canal de gravedad ajustada para la reducción de aire libre.

![Tabla de residuos de la red multibase](../images/gravity-es-network-result.png)

Con datos de campo, revisa juntos el resumen y la tabla de la red. La corrida Carson presenta 19 circuitos, cuatro bases fijas, grados de libertad y lecturas sin redundancia.

![QC de Carson con resumen multibase, apalancamiento y lecturas por estación](../images/gravity-es-qc.png)

### Eötvös aéreo

Para un sensor en movimiento, elige el signo y el modelo de Eötvös en el paso del gravímetro. **Esférico** conserva el valor por defecto de las recetas guardadas y usa velocidades proyectadas. **Aéreo elipsoidal · Harlan (1968)** usa un elipsoide WGS84 o GRS80, altura de vuelo en metros y velocidades obtenidas por cuerdas geodésicas o desde coordenadas de un SRC conforme, corregidas por convergencia y escala. Si la altura está referida al nivel medio del mar, vincula la ondulación geoidal para obtener h = H + N. Si se omite, se aproxima la altura elipsoidal por H y se registra esta elección. En una red multibase estacionaria, la altura usada para sintetizar la marea es independiente de los insumos de Eötvös.

## 3. Gravedad normal (GRS80)

![Calcular la gravedad normal](../images/gravity-es-normal.png)

| Campo | Valor |
| --- | --- |
| X/Y del levantamiento | x e y; EPSG:32631 |
| Referencia | GRS80 a altura elipsoidal cero |

![Resultado · Calcular la gravedad normal](../images/gravity-es-normal-result.png)

Hay 56 valores cercanos a 978033,97 mGal.

Si faltan valores o difieren mucho, revisa el SRC y la asignación de ejes.

## 4. Anomalía gravimétrica de aire libre

El aire libre clásico usa la altura ortométrica H del sensor en metros, por ejemplo MSLZ o una cota levantada en NAVD88. Una perturbación gravimétrica usa la gravedad normal a la altura geométrica h sobre el elipsoide, como en Bushveld. Confirma el datum de la altura GPS. Se cumple h = H + N, con N como ondulación geoidal. Sustituir MSLZ por GPSZ en QUEST desplaza el término lineal de aire libre en unos 3,7 mGal. El formulario conectado señala posibles discordancias entre canal y datum y permite conservar la selección.

![Calcular la anomalía de aire libre](../images/gravity-es-faa.png)

En el ejemplo Carson, elegir la cota GPS con el datum ortométrico activa el aviso.

![Aviso de datum vertical al elegir un canal elipsoidal GPS](../images/gravity-es-datum.png)

| Campo | Valor |
| --- | --- |
| Gravedad absoluta y normal | Resultados del gravímetro corregido y GRS80 |
| Altura y datum | observation_height; nivel medio del mar |
| Gradiente | 0,3086 mGal/m |

![Resultado · Calcular la anomalía de aire libre](../images/gravity-es-faa-result.png)

La anomalía abarca 21,04–26,45 mGal. El término de altura abarca 37,34–55,24 mGal.

Si el paso rechaza la gravedad absoluta, comprueba si la entrada es relativa. Vincúlala primero a una base absoluta. Usa la altura del sensor referida al datum declarado.

## 5. Estimar densidad de Bouguer

![Comprobar una densidad de prueba](../images/gravity-es-density.png)

| Campo | Valor |
| --- | --- |
| Entradas | Resultado de aire libre; ground_height |
| Incertidumbre gravimétrica | 1 mGal |

![Resultado · Comprobar una densidad de prueba](../images/gravity-es-density-result.png)

El trabajo muestra 2011,8 ± 304,1 kg/m³ y publica 56 residuos. Las reducciones usan 2450 kg/m³ porque es la densidad de la lámina sintética.

Si la estimación es inestable, amplía el rango de alturas y revisa los desplazamientos entre líneas y la geología correlacionada con el relieve. El ajuste Parasnis incluye intercepto e informa incertidumbre condicional.

![Resumen del trabajo](../images/gravity-es-chain-result.png)

## 6. Anomalía de Bouguer simple

![Calcular Bouguer simple](../images/gravity-es-simple.png)

| Campo | Valor |
| --- | --- |
| Entradas | Resultado de aire libre; ground_height en m |
| Densidades de roca y agua | 2450 y 1040 kg/m³ |
| Datum vertical | Nivel medio del mar |

![Resultado · Calcular Bouguer simple](../images/gravity-es-simple-result.png)

El término de lámina abarca 12,33–16,85 mGal y la anomalía 6,56–11,05 mGal.

Si el término de lámina es minúsculo, revisa la densidad en kg/m³. Para la lámina se usa la altura del suelo.

## 7. Bouguer completa con MDE

![Calcular Bouguer completa terrestre con un MDE](../images/gravity-es-complete.png)

| Campo | Valor |
| --- | --- |
| Entradas | Resultado de aire libre; ground_height; observation_height; x e y |
| MDE y datum vertical | gravity_dem.tif, banda 1; nivel medio del mar |
| Densidad de roca/agua | 2450 / 1040 kg/m³ |
| Tolerancia de altura y despeje mínimo | 10 m / 0,1 m |

![Resultado · Calcular Bouguer completa terrestre con un MDE](../images/gravity-es-complete-result.png)

Con **Plano del datum · histórico**, el terreno aporta 3,40–6,05 mGal, Bullard B 0,16–0,21 mGal y Bouguer completa abarca 10,29–15,77 mGal.

Si falta cobertura, revisa que el MDE esté orientado al norte, con el mismo SRC en metros y datum vertical, y sin NoData. Comprueba cuánto terreno circundante representa el ráster.

Para un trabajo terrestre nuevo, elige **Plano de la estación**. Se resta la atracción del MDE de la de una referencia plana finita de la misma huella. Un MDE plano a la altura de la estación produce una corrección topográfica igual a cero. Bouguer completa es aire libre menos la losa infinita, más este término topográfico, menos Bullard B. **Plano del datum · histórico** reproduce la reducción anterior y se usa en el modo marino y costero. El paso conectado admite hasta 250 000 celdas y 250 millones de interacciones estación–celda.

## Bouguer marina y costera

Importa el [CSV de cuenca costera](../../../sample_data/synthetic/gravity_coastal.csv) en EPSG:32631 con x, y y line como roles de geometría. Abre el [MDE combinado de tierra y fondo](../../../sample_data/synthetic/gravity_coastal_dem.tif) en QGIS. Los dos archivos son CC0. El ejemplo tiene ocho lecturas de barco y dos lecturas repetidas en tierra.

| Paso | Ajustes |
| --- | --- |
| Gravímetro | gravity_mgal, time en segundos, x/y y line. Suma Eötvös. Usa los ajustes iniciales de deriva y marea con estos canales. |
| Gravedad normal y aire libre | Deriva GRS80 del SRC de estación. Usa el canal corregido, observation_height sobre el nivel medio del mar y 0,3086 mGal/m. |
| Bouguer simple y completa | Elige **Marino y costero (agua y tierra)** y usa la misma salida de aire libre en ambos pasos. Vincula water_depth y ground_height. Usa 2670 kg/m³ para roca y 1030 kg/m³ para agua. |
| Bouguer completa | Vincula también observation_height y x/y. Elige gravity_coastal_dem.tif, banda 1. Usa la tolerancia MDE/estación inicial de 10 m y el despeje de 0,1 m. |

![Formulario conectado de Bouguer completa costera](../images/gravity-es-coastal-complete.png)

La profundidad es positiva hacia abajo en metros y vale cero en tierra. Usa ground_height en metros sobre el nivel medio del mar para tierra. En el agua, ese canal puede quedar vacío. En un levantamiento solo sobre agua, el campo es opcional. Usa la altura del sensor sobre el nivel medio del mar para aire libre y para el cálculo por prismas, también en el barco. El MDE contiene cotas negativas para el fondo. Usa un MDE completo, orientado al norte, en el SRC de estación en metros y con hasta 250 000 celdas. Cubre el área sumergida con las elevaciones del fondo y revisa la extensión alrededor de las estaciones. Ajusta la densidad del agua a la salinidad local cuando corresponda.

Eötvös es aproximadamente +73,30 mGal hacia el este y −72,52 mGal hacia el oeste a 5 m/s, con cero en el punto repetido de tierra. La anomalía completa recupera 7,25 mGal en todas las estaciones. El efecto negativo de lámina sobre agua aumenta la anomalía simple al restarlo. El término de terreno puede tener ambos signos. El ejemplo usa una aproximación local de Bullard B y el MDE finito suministrado.

Elige **Anomalía de Bouguer marina y costera** en Processing para reducir una capa de puntos con un campo de aire libre. Para el ejemplo selecciona **free_air_anomaly**. El modo completo usa también **observation_height** y el MDE combinado. Las salidas temporales llevan el nombre de la capa seguido de SBA o CBA. Para repetir toda la cadena instrumental y de reducción, guarda la receta revisada y abre **Trabajo conectado del levantamiento** en Processing.

![Bouguer marina y costera en Processing](../images/gravity-es-coastal-processing.png)

## 8. Nivelar con controles aceptados

![Nivelar con controles revisados](../images/gravity-es-level.png)

| Campo | Valor |
| --- | --- |
| Observación | Resultado de Bouguer completa |
| Geometría y controles | x, y, line; control_mask |
| Sigma de atípicos y peso entre vecinos | 4,5 y 0 |

![Resultado · Nivelar con controles revisados](../images/gravity-es-level-result.png)

En nueve cruces, el RMS baja de unos 2,00 mGal a menos de 0,01 mGal. Las 54 filas móviles reciben correcciones relativas.

Si el trabajo informa que no hay cruces, revisa la máscara de líneas de control y las intersecciones reales. Las lecturas aisladas de base quedan sin nivelar.

## 9. Interpolar todo el levantamiento

![Interpolar la anomalía nivelada](../images/gravity-es-grid.png)

| Campo | Valor |
| --- | --- |
| Observación y geometría | Resultado nivelado; x, y |
| Método | IDW, 8 vecinos |
| Celda y radio | 25 m / 60 m |

![Resultado · Interpolar la anomalía nivelada](../images/gravity-es-grid-result.png)

Esta configuración de Carson conecta Bouguer completa a mínima curvatura con celda de 500 m y corte por distancia de 3000 m.

![Configuración de mínima curvatura conectada al canal CBA de Carson Sink](../images/gravity-es-connected-mc.png)

La grilla usa 54 observaciones en mGal, con píxeles de 25 m y áreas vacías fuera del soporte.

Si casi todo queda vacío o relleno, compara las filas válidas, la celda y el radio con el espaciado de líneas.

Elige **Mínima curvatura** para usar el solver multiescala. Define el tamaño de celda, la tensión (0 a 1), las iteraciones máximas y la distancia de blanqueo. Una distancia cero desactiva el blanqueo por distancia. La envolvente convexa permite limitar la grilla a la huella muestreada. El GeoTIFF incorpora los parámetros seleccionados. Las recetas sin método siguen usando IDW.

## 10. Micronivelación direccional

El trabajo conectado propone 3,75 veces el espaciado medido entre líneas de producción en sentido transversal y 12,5 veces en sentido longitudinal. Redondea a los 50 m más cercanos, con un mínimo de 50 m. Si falta el espaciado, propone 750 m transversales y 2 500 m longitudinales. Revisa estos valores iniciales con la geometría del levantamiento y el componente retirado.

La tabla indica las longitudes de onda explícitas del ejemplo de 56 lecturas.

![Micronivelar el bandeado direccional](../images/gravity-es-micro.png)

| Campo | Valor |
| --- | --- |
| Observación y soporte | Observaciones niveladas y grilla IDW |
| Azimut de grilla | 90° |
| Longitudes de onda transversal / longitudinal | 75 m / 250 m |

![Resultado · Micronivelar el bandeado direccional](../images/gravity-es-micro-result.png)

La componente retirada tiene menos de 0,06 mGal de magnitud en las filas del levantamiento.

Si aparecen anomalías coherentes en la componente retirada, revisa el azimut y las longitudes de onda. Examina el término retirado antes de usar este paso opcional en líneas aéreas o marinas.

## 11. Regional — Pasa bajos gaussiano

Usa **Filtro de grilla (magnetometría o gravimetría)** para cada filtro conectado y selecciona el operador indicado en **Producto de grilla**.

![Extraer el regional gaussiano](../images/gravity-es-filter.png)

| Campo | Valor |
| --- | --- |
| Grilla de apoyo | Grilla micronivelada |
| Producto / longitud de onda de corte | Regional — Pasa bajos gaussiano / 200 m |

![Resultado · Extraer el regional gaussiano](../images/gravity-es-filter-result.png)

El regional muestreado en las filas del levantamiento abarca unos 11,44–13,72 mGal.

Si la grilla pierde casi toda variación espacial, compara la longitud de onda con la extensión y resolución.

## 12. Residual — Campo menos continuación ascendente

![Extraer el residual gravimétrico](../images/gravity-es-residual.png)

| Campo | Valor |
| --- | --- |
| Grilla de apoyo | Grilla micronivelada |
| Producto y altura | Residual — Campo menos continuación ascendente / 50 m |

![Resultado · Extraer el residual gravimétrico](../images/gravity-es-residual-result.png)

El residual muestreado abarca unos −0,79 a 1,65 mGal.

Si esperas reconstruir la entrada con dos salidas, usa la grilla de continuación a la misma altura. Este residual resta la continuación ascendente.

## 13. UC — Continuación ascendente

![Continuar hacia arriba](../images/gravity-es-continuation.png)

| Campo | Valor |
| --- | --- |
| Grilla de apoyo | Grilla micronivelada |
| Producto y altura | UC — Continuación ascendente / 50 m |

![Resultado · Continuar hacia arriba](../images/gravity-es-continuation-result.png)

El campo continuado muestreado abarca unos 12,04–13,22 mGal.

Si el resultado apenas cambia, compara la altura con la celda de 25 m y la longitud de onda de la anomalía.

## 14. 1VD — Primera derivada vertical

![Calcular la primera derivada vertical](../images/gravity-es-derivative.png)

| Campo | Valor |
| --- | --- |
| Grilla de apoyo | Grilla micronivelada |
| Producto | 1VD — Primera derivada vertical |

![Resultado · Calcular la primera derivada vertical](../images/gravity-es-derivative-result.png)

La derivada muestreada abarca unos −0,111 a 0,069 mGal/m, con la misma geometría de grilla.

Si dominan los bordes, revisa el soporte, los huecos y el ruido de onda corta antes de interpretar la derivada.

## Continuar en el Flujo de trabajo TerraWorkbench

Selecciona la anomalía publicada como ráster de entrada en la **Flujo de trabajo TerraWorkbench**. Cada filtro de la pila toma el resultado anterior. Para obtener cuatro productos independientes, ejecuta cada filtro por separado con el mismo ráster de entrada. En un trabajo conectado, elige el mismo paso de grilla micronivelada como apoyo de cada filtro.

El Flujo de trabajo TerraWorkbench nombra los productos **base > filtro > filtro** con los nombres cortos de los operadores en orden de ejecución. Por ejemplo, una grilla llamada RMI produce **RMI > RTP > TDR**. Si renombras una grilla intermedia, ese nombre pasa a ser la base de los filtros siguientes. Abre **TerraWorkbench → Ver historial de procesamiento** en el menú de la capa ráster para revisar entradas, parámetros y advertencias.

## Ejemplo público con gravedad absoluta

Usa [Gravimetría terrestre de África austral v1](../../datasets/es/southern_africa_gravity.md). La fuente aporta longitud, latitud, altura sobre el nivel del mar y gravedad absoluta. Declara cómo interpretas las coordenadas de origen y reproyecta a un SRC métrico adecuado antes de interpolar. En el recorte documentado de 620 filas se usa EPSG:32735, gravedad normal, aire libre, Bouguer simple y una grilla IDW de 5000 m. El CSV publicado carece de reloj del instrumento, marea y series de base. Aplica las reducciones respaldadas por los metadatos.
