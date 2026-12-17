# 6. QC, trayectoria, tiempos y correcciones de adquisición

[English](../en/06_profiles_qc.md) · [Español](../es/06_perfiles_qc.md) · [Português](../pt/06_perfis_qc.md)

## Conservar el orden de adquisición

Los filtros de perfiles trabajan en muestras, tiempo o distancia. Database identifica un contenedor, no un dominio matemático. Para tiempo se necesita un eje temporal numérico; para distancia, una abscisa métrica definida por perfil. La distancia acumulada sigue la trayectoria y no equivale a distancia radial desde la primera observación.

Definir línea y sensor antes de filtrar. Los nulos, cambios de grupo, ejes no crecientes y huecos separan tramos. El motor no ordena, interpola huecos ni une líneas por su cuenta. Inspeccionar velocidad, dirección, espaciado y muestras duplicadas antes de considerar un tramo uniforme.

En el visor acoplable, marca dos canales y activa **Comparar A/B**. Usa **Eje compartido** para rangos comparables, **Doble eje (A izq. / B der.)** para escalas o unidades distintas y **Centrado (sin media)** para comparar las variaciones de cada canal alrededor de su media. El visor muestra la media y el RMS de A − B para pares de la misma fila con unidades declaradas iguales. El cursor muestra valores originales en los tres modos. Las lecturas aisladas, incluidas las de 1 Hz en una tabla de 10 Hz, y las estaciones discretas se muestran como puntos. Se conservan los huecos de las celdas nulas.

![Muestras intercaladas con el cursor en la fila de origen](../assets/es/survey-profile-interleaved.png)

![Comparación con dos ejes y unidades sin declarar](../assets/es/survey-profile-dual.png)

## Correcciones magnéticas de adquisición

La estación base corrige variación temporal bajo supuestos de sincronización y representatividad. Revisar calidad de base y soporte temporal: extrapolar una estación más allá de sus registros puede crear una corrección sin evidencia. El lag desplaza la relación entre medida y posición; documentar su signo y verificarlo con líneas repetidas o señales comparables.

La corrección de rumbo modela efectos dependientes de orientación. Tolles–Lawson requiere datos vectoriales, calibración y geometría pertinentes; una regresión que absorbe señal geológica no es compensación instrumental demostrada. Conservar diseño, coeficientes y ventanas de calibración para reproducir el resultado.

## Magnetometría desde canales crudos

Los pasos están en **Herramientas > Trabajo conectado del levantamiento**. El ajuste de compensación está en **Herramientas > Compensación de sensores UAV**. Se importa el archivo con el tiempo en segundos y los campos en nT.

1. **QC de vuelo.** Se revisan velocidad, huecos y despeje antes de corregir.
2. **Retirar picos del sensor.** Se ejecuta una vez por sensor, sobre el canal crudo. Con dos sensores en la misma plataforma, la geología casi se cancela en la diferencia y el sensor sano guía la reparación. La bandera 1 marca filas reparadas. La bandera 2 marca escalones, eventos largos y extremos de línea, que conservan su valor. Con un solo sensor quedan más eventos por revisar en el perfil.
3. **Estimar la compensación.** Con vuelo de calibración se usa **TL escalar (18 términos)**. Sin él, **TL escalar desde líneas de producción** ajusta los mismos términos en una banda de maniobras, sobre la cuarta parte más tranquila de las líneas. Se ajusta un sensor de una aeronave a la vez. Con la fecha vacía se usan todas las fechas y se guarda un modelo por fecha.
4. **Aplicar modelos de sensores UAV.** El formulario selecciona el modelo más reciente de cada fecha ajustado sobre el canal elegido.
5. **Base, lag y rumbo.** Un lag medido en un ensayo se escribe en **Lag conocido**, con el ensayo o informe que lo respalda. El valor se aplica a todas las filas del paso.
6. **Base, IGRF, nivelación y grilla.** Se sigue el capítulo 07 y el recorrido de [Kemess](../../guides/es/search_iii_kemess.md).

![Formulario para retirar picos con el segundo sensor como guía.](../assets/es/raw-survey-despike.png)

![Ajuste de la compensación desde líneas de producción, con banda de maniobras y líneas reservadas.](../assets/es/raw-survey-compensation.png)

El límite inferior de la banda se estima con velocidad / (1,4 × altura sobre el terreno). A 26,5 m/s y 94 m resulta 0,2 Hz. Por debajo de ese valor el ajuste empieza a absorber geología. Las líneas reservadas comprueban la banda y no validan el desfase por rumbo. Se comparan líneas de sentidos opuestos y cruces antes de aceptar el modelo.

Cuando el levantamiento tiene varias aeronaves, la calculadora crea el identificador, por ejemplo **where(c('flight') < 55000, 51, 55)**. Ese canal numérico se escribe como **51.0** en el ID del sensor.

### Cambio de estación base

Al mover la base, su registro salta por la diferencia de campo entre los dos sitios. Con una sola referencia, ese salto pasa a las líneas voladas después. Los formularios **Combinar canales** y **Base, lag y rumbo** avisan cuando el registro tiene niveles separados por más de 100 nT.

- Si la base es un canal del levantamiento, en **Combinar canales** se elige **Observado − variación de base, una referencia por estación**.
- Si la base es un registro aparte, en **Base, lag y rumbo** se elige **Una mediana por estación detectada**.

Cada nivel usa la mediana de sus propias muestras. Si la base vuelve al primer sitio, recupera la misma referencia. Las derivas continuas, como las de una tormenta, quedan en un solo nivel. Un cambio menor de 100 nT no genera aviso, por lo que se revisa la bitácora de la base. El desfase restante entre estaciones lo retira la nivelación con líneas de control.

![Aviso de dos niveles de base al restar el canal diurnal.](../assets/es/raw-survey-base-levels.png)

En los canales crudos de Kemess, la estimación desde líneas de producción redujo la dispersión frente al canal compensado publicado de 3,45 a 0,86 nT en babor y de 2,40 a 0,80 nT en estribor. Las 30 muestras con picos de más de 50 nT quedaron reparadas. La banda y los umbrales se probaron en ese único levantamiento. El lag recorta los extremos de cada línea, por lo que conviene volar unos segundos más allá del bloque.

## Selección de filtros de canal

| Proceso | Parámetro decisivo | Riesgo |
| --- | --- | --- |
| Media o mediana móvil | Ventana impar en muestras | Atenuar anomalías estrechas |
| Despike Hampel | Ventana y umbral MAD | Confundir señal real con picos |
| Detrend | Grado y dominio del eje | Retirar contenido regional útil |
| Butterworth | Corte, orden y frecuencia de muestreo | Cortes mal convertidos o bordes dominantes |
| Notch por API específica | Frecuencia rechazada y ancho | Retirar señal junto con interferencia |

ChannelFilterOptions admite ventana impar de 3 a 1.001 muestras, orden Butterworth de 1 a 10 y un máximo de tres millones de filas por tramo. En tiempo o distancia se comprueba monotonía y uniformidad dentro de una tolerancia explícita. La frecuencia de corte se expresa en ciclos por unidad del eje, no en radianes por metro del FFT 2D.

Los filtros móviles necesitan ventanas completas y dejan bordes nulos. El Butterworth usa SOS hacia delante y atrás; reduce desfase pero su respuesta de amplitud es la del filtro aplicado dos veces. Un tramo corto puede quedar sin salida válida: no se presenta la copia original como si estuviera filtrada.

## QC de gravedad móvil

La deriva exige tiempos y épocas consistentes. Marea, Eötvös y movimiento requieren convenciones de signo y canales de velocidad compatibles; no aplicar correcciones por simple disponibilidad de un campo llamado heading. En gravedad terrestre estacionaria estos pasos no se trasladan automáticamente desde un flujo aéreo.

Ver [adquisición independiente](../../guides/technical/standalone_acquisition.md), [reglas de canales](../../guides/technical/survey_workspaces.md) y [SOS forward/backward de SciPy](https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.sosfiltfilt.html).

## Implementación relacionada

[channel_filters](../../../terraworkbench_core/channel_filters.py), [profile_distance](../../../terraworkbench_core/profile_distance.py), [profile_preparation](../../../terraworkbench_core/profile_preparation.py), [preprocessing](../../../terraworkbench_core/preprocessing.py), [survey_corrections](../../../terraworkbench_core/survey_corrections.py), [survey_correction_pipeline](../../../terraworkbench_core/survey_correction_pipeline.py), [magnetic_compensation](../../../terraworkbench_core/magnetic_compensation.py)

## Contrato operativo 1.2.0

En un trabajo conectado se añade Flight QC después de normalizar relojes y segmentar trayectorias. Se seleccionan tiempo, línea, sensor, geometría y alturas declaradas originales. Se revisan todos los umbrales y unidades antes de ejecutar. Se abre la capa QC y su leyenda por combinación de bits; se inspeccionan fuente de cada bandera, muestras sin geometría y selección. Se conserva el resumen por línea/sensor, las filas señaladas, umbrales y versiones fuente. Una bandera ausente no acredita un control sin configurar. La corrección de un perfil crea una versión y nunca edita la tabla original.

La capa de puntos de QC conserva el canal de tiempo seleccionado y su preparación indica el progreso. El resumen cuenta las banderas por prueba, incluidas velocidad, altura sobre el terreno, rumbo, tiempo, espaciado y canal. La comparación de perfiles admite dos canales sin unidades declaradas y muestra un aviso. El modo diferencia muestra la resta en las muestras emparejadas. Se revisan las unidades antes de interpretar la diferencia.

![Banderas QC y leyenda](../assets/es/campaign_qc.png)

![Resumen QC por línea y sensor](../assets/es/qc_summary.png)

## Unidades y marcos comunes

| Magnitud | Unidad y marco |
| --- | --- |
| X/Y, celda, separación | m; CRS proyectado declarado explícitamente |
| Z y altura | m; elevación absoluta positiva hacia arriba, datum vertical declarado; AGL requiere terreno compatible |
| Tiempo | s; referencia GPS/UTC/POSIX declarada y normalización explícita; sin offset supuesto |
| Campo / gradiente magnético | nT / nT/m |
| Gravedad / contraste de densidad de inversión | mGal / g/cm3; campos nombrados kg/m3 conservan kg/m3 |
| Susceptibilidad / MVI | susceptibilidad efectiva SI; campos explícitos _a_m en A/m no son intercambiables |
| Dirección | grados salvo radianes explícitos; azimut en sentido horario desde el norte de cuadrícula; campo y rumbo geográficos referidos al norte verdadero, con conversión por convergencia |
| Residual / lag | observado menos predicho; lag positivo toma input(t + lag); falta de soporte queda null |

Se conservan cabeceras históricas; los alias y los archivos auxiliares de columnas indican las unidades. El CRS, el desfase temporal y el datum vertical se declaran a partir de los metadatos de adquisición. La profundidad del modelo se refiere al techo de malla, no al terreno variable.

---

[Índice](README.md) · [Anterior](05_bases_canales.md) · [Siguiente](07_nivelacion_gridding.md)
