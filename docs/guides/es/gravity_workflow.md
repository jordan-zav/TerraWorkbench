# Gravimetría conectada en QGIS

[English](../en/gravity_workflow.md) · [Español](../es/gravity_workflow.md) · [Português](../pt/gravity_workflow.md)

Descarga el [CSV sintético](../../../sample_data/synthetic/gravity_workflow.csv) y el [MDE](../../../sample_data/synthetic/gravity_dem.tif). Estos ejemplos CC0 contienen 56 lecturas simuladas, un SRC proyectado local y una base conocida. Las capturas usan QGIS 3.44.12. Si el levantamiento ya tiene gravedad absoluta corregida, comienza la reducción en gravedad normal. Al final se incluye un ejemplo público pequeño.

Abre **Ráster → TerraWorkbench → Bases de levantamiento**, crea un proyecto y elige **Base de datos → Importar → Texto, CSV, XYZ o TSV**. Tras importar, abre **Herramientas → Trabajo conectado del levantamiento**. Marca la casilla de revisión y pulsa **Aceptar** en cada formulario. Luego pulsa **Ejecutar cadena revisada**. Las capturas muestran pasos con nombre. En un trabajo nuevo, selecciona la salida correspondiente en la lista de pasos anteriores, que puede mostrar identificadores como step1. El trabajo registra versiones inmutables de canales y añade las grillas como capas de QGIS.

## 1. Importar el CSV

![Importar el CSV](../images/gravity-es-import.png)

| Campo | Valor |
| --- | --- |
| Formato delimitado; punto decimal | Coma, encabezado 1, datos desde la fila 2 |
| Geometría | x, y, line; EPSG:32631 |
| Unidades | gravity_mgal y tide_mgal en mGal; alturas en m; time en s |

![Resultado · Importar el CSV](../images/gravity-es-import-result.png)

**Vas bien si** La tabla tiene 56 filas, con 54 muestras móviles y dos repeticiones de base.

**Si ves esto, revisa** Si aparece una sola columna, revisa la coma. Si el mapa está desplazado, revisa X/Y y el SRC.

## 2. Corregir lectura, deriva, marea y Eötvös

![Corregir lectura, deriva, marea y Eötvös](../images/gravity-es-record.png)

| Campo | Valor |
| --- | --- |
| Lectura y marea | gravity_mgal; tide_mgal |
| Tiempo y máscara de base | time (s); base_repeat |
| Modelo de deriva y gravedad de base | Repeticiones en base fija; 978020 mGal |
| Signo Eötvös y geometría | Sumar término; x, y, line |

![Resultado · Corregir lectura, deriva, marea y Eötvös](../images/gravity-es-record-result.png)

**Vas bien si** Las dos lecturas de base quedan en 978020 mGal. La deriva va de 0,0 a 1,2 mGal, la marea de 0,10 a 0,16 mGal y Eötvös llega a 374,37 mGal.

**Si ves esto, revisa** Si hay filas vacías, revisa la cobertura de base y el orden temporal por línea. Usa el signo del equipo. Suministra la marea como término a restar y desactiva Eötvös en levantamientos estacionarios.

## 3. Calcular la gravedad normal

![Calcular la gravedad normal](../images/gravity-es-normal.png)

| Campo | Valor |
| --- | --- |
| X/Y del levantamiento | x e y; EPSG:32631 |
| Referencia | GRS80 a altura elipsoidal cero |

![Resultado · Calcular la gravedad normal](../images/gravity-es-normal-result.png)

**Vas bien si** Hay 56 valores cercanos a 978033,97 mGal.

**Si ves esto, revisa** Si faltan valores o difieren mucho, revisa el SRC y la asignación de ejes.

## 4. Calcular la anomalía de aire libre

![Calcular la anomalía de aire libre](../images/gravity-es-faa.png)

| Campo | Valor |
| --- | --- |
| Gravedad absoluta y normal | Resultados del gravímetro corregido y GRS80 |
| Altura y datum | observation_height; nivel medio del mar |
| Gradiente | 0,3086 mGal/m |

![Resultado · Calcular la anomalía de aire libre](../images/gravity-es-faa-result.png)

**Vas bien si** La anomalía abarca 21,04–26,45 mGal. El término de altura abarca 37,34–55,24 mGal.

**Si ves esto, revisa** Si el paso rechaza la gravedad absoluta, comprueba si la entrada es relativa. Vincúlala primero a una base absoluta. Usa la altura del sensor referida al datum declarado.

## 5. Comprobar una densidad de prueba

![Comprobar una densidad de prueba](../images/gravity-es-density.png)

| Campo | Valor |
| --- | --- |
| Entradas | Resultado de aire libre; ground_height |
| Incertidumbre gravimétrica | 1 mGal |

![Resultado · Comprobar una densidad de prueba](../images/gravity-es-density-result.png)

**Vas bien si** El trabajo muestra 2011,8 ± 304,1 kg/m³ y publica 56 residuos. Las reducciones usan 2450 kg/m³ porque es la densidad de la lámina sintética.

**Si ves esto, revisa** Si la estimación es inestable, amplía el rango de alturas y revisa los desplazamientos entre líneas y la geología correlacionada con el relieve. El ajuste Parasnis incluye intercepto e informa incertidumbre condicional.

![Resumen del trabajo](../images/gravity-es-chain-result.png)

## 6. Calcular Bouguer simple

![Calcular Bouguer simple](../images/gravity-es-simple.png)

| Campo | Valor |
| --- | --- |
| Entradas | Resultado de aire libre; ground_height en m |
| Densidades de roca y agua | 2450 y 1040 kg/m³ |
| Datum vertical | Nivel medio del mar |

![Resultado · Calcular Bouguer simple](../images/gravity-es-simple-result.png)

**Vas bien si** El término de lámina abarca 12,33–16,85 mGal y la anomalía 6,56–11,05 mGal.

**Si ves esto, revisa** Si el término de lámina es minúsculo, revisa la densidad en kg/m³. Para la lámina se usa la altura del suelo.

## 7. Calcular Bouguer completa terrestre con un MDE

![Calcular Bouguer completa terrestre con un MDE](../images/gravity-es-complete.png)

| Campo | Valor |
| --- | --- |
| Entradas | Resultado de aire libre; ground_height; observation_height; x e y |
| MDE y datum vertical | gravity_dem.tif, banda 1; nivel medio del mar |
| Densidad de roca/agua | 2450 / 1040 kg/m³ |
| Tolerancia de altura y despeje mínimo | 10 m / 0,1 m |

![Resultado · Calcular Bouguer completa terrestre con un MDE](../images/gravity-es-complete-result.png)

**Vas bien si** El terreno aporta 3,40–6,05 mGal, Bullard B 0,16–0,21 mGal y Bouguer completa abarca 10,29–15,77 mGal.

**Si ves esto, revisa** Si falta cobertura, revisa que el MDE esté orientado al norte, con el mismo SRC en metros y datum vertical, y sin NoData. Usa hasta 10000 celdas y revisa cuánto terreno circundante representa el ráster.

## 8. Nivelar con controles revisados

![Nivelar con controles revisados](../images/gravity-es-level.png)

| Campo | Valor |
| --- | --- |
| Observación | Resultado de Bouguer completa |
| Geometría y controles | x, y, line; control_mask |
| Sigma de atípicos y peso entre vecinos | 4,5 y 0 |

![Resultado · Nivelar con controles revisados](../images/gravity-es-level-result.png)

**Vas bien si** En nueve cruces, el RMS baja de unos 2,00 mGal a menos de 0,01 mGal. Las 54 filas móviles reciben correcciones relativas.

**Si ves esto, revisa** Si el trabajo informa que no hay cruces, revisa la máscara de líneas de control y las intersecciones reales. Las lecturas aisladas de base quedan sin nivelar.

## 9. Interpolar la anomalía nivelada

![Interpolar la anomalía nivelada](../images/gravity-es-grid.png)

| Campo | Valor |
| --- | --- |
| Observación y geometría | Resultado nivelado; x, y |
| Método | IDW, 8 vecinos |
| Celda y radio | 25 m / 60 m |

![Resultado · Interpolar la anomalía nivelada](../images/gravity-es-grid-result.png)

**Vas bien si** La grilla usa 54 observaciones en mGal, con píxeles de 25 m y áreas vacías fuera del soporte.

**Si ves esto, revisa** Si casi todo queda vacío o relleno, compara las filas válidas, la celda y el radio con el espaciado de líneas.

## 10. Micronivelar el bandeado direccional

![Micronivelar el bandeado direccional](../images/gravity-es-micro.png)

| Campo | Valor |
| --- | --- |
| Observación y soporte | Observaciones niveladas y grilla IDW |
| Azimut de grilla | 90° |
| Longitudes de onda transversal / longitudinal | 75 m / 250 m |

![Resultado · Micronivelar el bandeado direccional](../images/gravity-es-micro-result.png)

**Vas bien si** La componente retirada tiene menos de 0,06 mGal de magnitud en las filas del levantamiento.

**Si ves esto, revisa** Si aparecen anomalías coherentes en la componente retirada, revisa el azimut y las longitudes de onda. Examina el término retirado antes de usar este paso opcional en líneas aéreas o marinas.

## 11. Extraer el regional gaussiano

![Extraer el regional gaussiano](../images/gravity-es-filter.png)

| Campo | Valor |
| --- | --- |
| Grilla de apoyo | Grilla micronivelada |
| Producto / longitud de onda de corte | Regional — Pasa bajos gaussiano / 200 m |

![Resultado · Extraer el regional gaussiano](../images/gravity-es-filter-result.png)

**Vas bien si** El regional muestreado en las filas del levantamiento abarca unos 11,44–13,72 mGal.

**Si ves esto, revisa** Si la grilla pierde casi toda variación espacial, compara la longitud de onda con la extensión y resolución.

## 12. Extraer el residual gravimétrico

![Extraer el residual gravimétrico](../images/gravity-es-residual.png)

| Campo | Valor |
| --- | --- |
| Grilla de apoyo | Grilla micronivelada |
| Producto y altura | Residual — Campo menos continuación ascendente / 50 m |

![Resultado · Extraer el residual gravimétrico](../images/gravity-es-residual-result.png)

**Vas bien si** El residual muestreado abarca unos −0,79 a 1,65 mGal.

**Si ves esto, revisa** Si esperas reconstruir la entrada con dos salidas, usa la grilla de continuación a la misma altura. Este residual resta la continuación ascendente.

## 13. Continuar hacia arriba

![Continuar hacia arriba](../images/gravity-es-continuation.png)

| Campo | Valor |
| --- | --- |
| Grilla de apoyo | Grilla micronivelada |
| Producto y altura | UC — Continuación ascendente / 50 m |

![Resultado · Continuar hacia arriba](../images/gravity-es-continuation-result.png)

**Vas bien si** El campo continuado muestreado abarca unos 12,04–13,22 mGal.

**Si ves esto, revisa** Si el resultado apenas cambia, compara la altura con la celda de 25 m y la longitud de onda de la anomalía.

## 14. Calcular la primera derivada vertical

![Calcular la primera derivada vertical](../images/gravity-es-derivative.png)

| Campo | Valor |
| --- | --- |
| Grilla de apoyo | Grilla micronivelada |
| Producto | 1VD — Primera derivada vertical |

![Resultado · Calcular la primera derivada vertical](../images/gravity-es-derivative-result.png)

**Vas bien si** La derivada muestreada abarca unos −0,111 a 0,069 mGal/m, con la misma geometría de grilla.

**Si ves esto, revisa** Si dominan los bordes, revisa el soporte, los huecos y el ruido de onda corta antes de interpretar la derivada.

## Continuar en la Pila de filtros

Selecciona la grilla de anomalía publicada como entrada ráster de **Pila de filtros**. Elige un filtro de gravedad, revisa su longitud de onda o altura en metros e inspecciona el resultado antes de guardar. Si quieres regional, residual, continuación y derivada de una misma grilla en una receta, selecciona explícitamente la misma grilla de apoyo en cada producto.

## Ejemplo público con gravedad absoluta

Usa [Gravimetría terrestre de África austral v1](../../datasets/southern_africa_gravity.md). La fuente aporta longitud, latitud, altura sobre el nivel del mar y gravedad absoluta. Declara cómo interpretas las coordenadas de origen y reproyecta a un SRC métrico adecuado antes de interpolar. En el recorte documentado de 620 filas se usa EPSG:32735, gravedad normal, aire libre, Bouguer simple y una grilla IDW de 5000 m. El CSV publicado carece de reloj del instrumento, marea y series de base. Aplica las reducciones respaldadas por los metadatos.
