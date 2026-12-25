# Solución de problemas

[English](../en/troubleshooting.md) · [Español](troubleshooting.md) · [Português](../pt/troubleshooting.md)

Busca el síntoma, confirma la causa y aplica el arreglo. Los ensayos usan datos sintéticos pequeños. Sus números ilustran el efecto. Los valores de proceso se eligen a partir del propio levantamiento.

[Datos sintéticos CC0](../../datasets/es/troubleshooting_synthetic.md) · [Generador](../../../scripts/build_troubleshooting_evidence.py) · [Registro de ejecución y SHA-256](../images/troubleshooting/troubleshooting-provenance.json)

## Síntomas

- [El mapa aparece desplazado](#el-mapa-aparece-desplazado)
- [La importación muestra una sola columna](#la-importación-muestra-una-sola-columna)
- [Aparecen franjas paralelas a las líneas](#aparecen-franjas-paralelas-a-las-líneas)
- [La FFT produce un borde falso y rizado](#la-fft-produce-un-borde-falso-y-rizado)
- [La RTP genera bandas a baja inclinación](#la-rtp-genera-bandas-a-baja-inclinación)
- [El campo residual queda desplazado al retirar IGRF](#el-campo-residual-queda-desplazado-al-retirar-igrf)
- [La grilla queda llena de vacíos o demasiado suave](#la-grilla-queda-llena-de-vacíos-o-demasiado-suave)
- [El Ángulo Tilt parece binario](#el-ángulo-tilt-parece-binario)
- [La nivelación no encuentra cruces](#la-nivelación-no-encuentra-cruces)
- [La corrección de Bouguer casi no cambia la anomalía](#la-corrección-de-bouguer-casi-no-cambia-la-anomalía)
- [La altura GNSS no coincide con el terreno](#la-altura-gnss-no-coincide-con-el-terreno)
- [La inversión no ajusta o ajusta demasiado](#la-inversión-no-ajusta-o-ajusta-demasiado)
- [El modelo queda pegado al borde de la malla](#el-modelo-queda-pegado-al-borde-de-la-malla)
- [La herramienta avisa que faltan dependencias](#la-herramienta-avisa-que-faltan-dependencias)
- [Las capas 3D no aparecen](#las-capas-3d-no-aparecen)

## El mapa aparece desplazado

**Causa**

Se interpretaron los números con otro datum o con otra zona UTM. En este ejemplo las coordenadas están en PSAD56 / UTM 18S.

**Cómo confirmarlo**

Compara la capa con puntos de control independientes. Comprueba datum, zona y hemisferio en los metadatos.

**Arreglo**

Define el SRC de origen confirmado para interpretar los números existentes. Después reproyecta una copia al SRC de destino para calcular coordenadas nuevas. Selecciona la transformación de datum aplicable a la zona del levantamiento.

| Parámetro o medida | Resultado del ensayo |
| --- | --- |
| Origen confirmado → destino | EPSG:24878 → EPSG:32718 |
| RMS con datum y zona errados → corregido | 432 m / 653,5 km → 0,007 m |

El panel A muestra el error y el panel B, el arreglo. La línea azul continua es el control y la naranja discontinua, las coordenadas interpretadas.

![El mapa aparece desplazado · 1](../images/troubleshooting/datum.png)

![El mapa aparece desplazado · 2](../images/troubleshooting/zone.png)

**Vas bien si**

Los puntos coinciden con el control dentro de la precisión esperada.

**Si ves esto, revisa**

Si queda un desplazamiento casi constante, verifica la operación de datum. Si el salto es grande, revisa también la zona y el hemisferio.

[Referencia del manual · Contrato espacial](../../manuals/es/03_coordenadas.md#contrato-espacial)

## La importación muestra una sola columna

**Causa**

El separador elegido no coincide con el archivo. La vista previa lee cada fila como un solo campo.

**Cómo confirmarlo**

Abre Revisar importación de texto y compara el texto numerado con la vista previa. Verifica también el símbolo decimal.

**Arreglo**

En Separador, elige Punto y coma (;). Pulsa Sugerir canales y Actualizar vista previa. Revisa los roles y tipos antes de importar.

| Parámetro o medida | Resultado del ensayo |
| --- | --- |
| Columnas de vista previa | 1 → 3 (E, N, MAG) |

Vista previa con tabulador y vista previa corregida con punto y coma.

![La importación muestra una sola columna · Antes](../images/troubleshooting/columns-es-bad.png)

![La importación muestra una sola columna · Después](../images/troubleshooting/columns-es-fixed.png)

**Vas bien si**

Aparecen tres columnas y MAG conserva su parte decimal.

**Si ves esto, revisa**

Si faltan columnas o ves NULL inesperados, revisa las filas de encabezado y de inicio de datos, y el símbolo decimal.

[Referencia del manual · Procedimiento con texto](../../manuals/es/04_importacion.md#procedimiento-con-texto)

## Aparecen franjas paralelas a las líneas

**Causa**

Quedaron diferencias entre líneas o una corrugación residual al interpolar.

**Cómo confirmarlo**

Compara el azimut de las franjas con las trazas. Revisa los residuos de cruce y el perfil transversal a las líneas.

**Arreglo**

Resuelve primero los errores de nivelación. Para las franjas residuales, ejecuta **Micronivelación direccional** con la dirección de las líneas. Compara la corrección con la entrada y vuelve a grillar si trabajas sobre canales.

| Parámetro o medida | Resultado del ensayo |
| --- | --- |
| Azimut, ondas transversal y longitudinal | 0° / 400 m / 1200 m |
| RMS del error frente a la señal sintética | 0,2475 → 0,0019 |

A, grilla con corrugación. B, resultado de micronivelar. Ambos paneles usan la misma escala.

![Aparecen franjas paralelas a las líneas](../images/troubleshooting/stripes.png)

**Vas bien si**

Disminuye la energía de las franjas y se conserva la forma de la anomalía de control.

**Si ves esto, revisa**

Si la corrección contiene el rasgo que buscabas, revisa las longitudes de onda y el azimut.

[Referencia del manual · Micronivelación](../../manuals/es/07_nivelacion_gridding.md#micronivelación)

## La FFT produce un borde falso y rizado

**Causa**

La repetición periódica implícita une extremos incompatibles. Un corte brusco también puede producir oscilaciones.

**Cómo confirmarlo**

Compara bordes opuestos en la entrada y revisa perfiles en el borde y en el interior.

**Arreglo**

En la preparación FFT, retira el plano, extiende por reflexión y aplica una transición en la extensión. Recorta al dominio original. Si el rizado se debe al corte de banda, prueba una transición suave en frecuencia.

| Parámetro o medida | Resultado del ensayo |
| --- | --- |
| Plano, extensión y transición | sin plano → plano de orden 1 · 0 → 25% · 100% |
| RMS junto al borde | 0,03773 → 0,00019 |
| Corte y RMS del rizado | 175 m · 0,00737 → 0,00004 |

Primera figura, derivada vertical sin preparación FFT (A) y con ella (B). Segunda figura, filtros ideal (A) y Butterworth (B) aplicados al mismo rasgo compacto.

![La FFT produce un borde falso y rizado · 1](../images/troubleshooting/fft.png)

![La FFT produce un borde falso y rizado · 2](../images/troubleshooting/fft-ringing.png)

**Vas bien si**

Cae la amplitud del artefacto junto al borde y se conserva el rasgo interior del ensayo.

**Si ves esto, revisa**

Si el borde domina todavía, revisa el soporte y compara otro ancho de extensión antes de interpretar.

[Referencia del manual · Muestreo y preparación](../../manuals/es/09_fft_espectros.md#muestreo-y-preparación)

## La RTP genera bandas a baja inclinación

**Causa**

La reducción al polo amplifica componentes mal condicionadas cuando la inclinación es baja.

**Cómo confirmarlo**

Revisa inclinación, declinación y ganancia. Compara con la anomalía de entrada y ensaya ambos destinos con la misma escala.

**Arreglo**

Prueba **RTE — Reducción al ecuador (IGRF-14 / manual, estabilizada)** con las direcciones del levantamiento, mantén control de ganancia y compara con un producto poco dependiente de la dirección. Considera la remanencia antes de interpretar.

| Parámetro o medida | Resultado del ensayo |
| --- | --- |
| Inclinación, declinación, ganancia máxima | 4° / 0° / 100 |
| RMS frente a la respuesta de cada destino | 0,1729 → 0,0007 |

A, RTP. B, RTE. Ambas parten de la misma entrada sintética. La forma esperada cambia con el destino.

![La RTP genera bandas a baja inclinación](../images/troubleshooting/rtp.png)

**Vas bien si**

En el ensayo, la RTE conserva su respuesta de referencia con menor contaminación por bandas.

**Si ves esto, revisa**

Si ambas reducciones son sensibles al ruido, revisa las direcciones y el supuesto de magnetización inducida.

[Referencia del manual · RTP, RTE y componentes](../../manuals/es/10_magnetometria.md#rtp-rte-y-componentes)

## El campo residual queda desplazado al retirar IGRF

**Causa**

Se restó el campo principal dos veces o se evaluó con otra fecha o altura de observación.

**Cómo confirmarlo**

Traza el linaje del canal, compara TMI con IGRF y revisa la fecha de adquisición y el datum vertical. Verifica si la herramienta pide metros o kilómetros.

**Arreglo**

Vuelve al canal previo a la sustracción. En **Retirar IGRF por fecha**, revisa **Canal de fecha (opcional)** y **Altura absoluta (m)**. Usa la fecha de adquisición y la altura elipsoidal del sensor. El cálculo de este ensayo usa km. Resta el campo principal una vez y guarda un canal nuevo.

| Parámetro o medida | Resultado del ensayo |
| --- | --- |
| Fechas y alturas, correcta → errada | 2024-06-01 → 2020-01-01 · 1,3 → 0,0 km |
| RMS por doble sustracción, fecha y altura erradas → corregido | 24562,5 / 299,2 / 14,3 → 0,0 nT |

Primera figura, doble sustracción (A) y su corrección (B). Segunda figura, fecha errada (A), altura errada (B) y corrección (C). El eje horizontal es el número de muestra. Las dos figuras usan escalas distintas.

![El campo residual queda desplazado al retirar IGRF · 1](../images/troubleshooting/igrf-double.png)

![El campo residual queda desplazado al retirar IGRF · 2](../images/troubleshooting/igrf-reference.png)

**Vas bien si**

El residual recupera la amplitud sintética. El historial contiene una sustracción explícita.

**Si ves esto, revisa**

Si el sesgo persiste, revisa por línea la fecha, longitud, latitud y altura y comprueba si el proveedor ya retiró IGRF.

[Referencia del manual · Identificar la magnitud de entrada](../../manuals/es/10_magnetometria.md#identificar-la-magnitud-de-entrada)

## La grilla queda llena de vacíos o demasiado suave

**Causa**

Un radio corto deja celdas sin vecinos. Un vecindario amplio con pesos poco contrastados aplana los rasgos entre muestras.

**Cómo confirmarlo**

Compara la máscara de soporte con las observaciones. Inspecciona un perfil que corte las líneas.

**Arreglo**

Para IDW, ajusta radio, vecinos y potencia según el espaciamiento y el soporte. Valida con puntos o líneas reservados. Mantén NoData fuera del alcance defendible.

| Parámetro o medida | Resultado del ensayo |
| --- | --- |
| Vecinos / radio / potencia | 4 / 4 m / 2,0 → 32 / 50 m / 0,5 → 4 / 12 m / 2,0 |
| Celdas vacías y picos entre muestras | 68,6% → 0,0% → 0,0% · 0,82 → 0,44 → 0,81 |

A, radio corto. B, suavizado excesivo. C, ajuste revisado. El blanco indica NoData. Todos los paneles usan la misma escala.

![La grilla queda llena de vacíos o demasiado suave](../images/troubleshooting/grid.png)

**Vas bien si**

Se reduce el vacío entre las líneas respaldadas y vuelve el contraste entre observaciones.

**Si ves esto, revisa**

Si aparece cobertura fuera del levantamiento o se pierden máximos, revisa el radio y la máscara.

[Referencia del manual · Elección de interpolador](../../manuals/es/07_nivelacion_gridding.md#elección-de-interpolador)

## El Ángulo Tilt parece binario

**Causa**

El Ángulo Tilt se acerca a sus extremos cuando el gradiente horizontal es muy pequeño respecto a la derivada vertical. El ruido de alta frecuencia puede generar ese patrón.

**Cómo confirmarlo**

Revisa el histograma y ambos gradientes. Comprueba que la rampa de colores sea continua y que la celda se exprese en unidades compatibles.

**Arreglo**

Parte de una grilla bien preparada. Prueba un corte suave de onda corta y compara el Ángulo Tilt con una escala angular fija. Revisa que persista el cruce por cero de interés.

| Parámetro o medida | Resultado del ensayo |
| --- | --- |
| Corte de onda corta | 0 → 250 m |
| Celdas con &#124;Ángulo Tilt&#124; > 70° dentro del rasgo sintético | 79,8% → 3,3% |

Ángulo Tilt sin corte (A) y con paso bajo (B), en una escala fija de −90° a 90°. El blanco queda fuera de la máscara común del rasgo sintético.

![El Ángulo Tilt parece binario](../images/troubleshooting/tilt.png)

**Vas bien si**

Disminuye la proporción de valores extremos sin convertir el producto a clases.

**Si ves esto, revisa**

Si se desplazan los cruces o desaparecen rasgos, revisa el corte y la grilla original.

[Referencia del manual · Productos de realce](../../manuals/es/10_magnetometria.md#productos-de-realce)

## La nivelación no encuentra cruces

**Causa**

Las líneas de control seleccionadas no intersectan las líneas de producción. También pueden faltar por una selección, un SRC o identificadores errados.

**Cómo confirmarlo**

Dibuja ambos conjuntos y comprueba la tabla de cruces antes de estimar correcciones.

**Arreglo**

Corrige la selección o la geometría de origen y usa transversales medidas. Recalcula cruces y nivelación. Si no existen, conserva esa limitación y busca un método con controles disponibles.

| Parámetro o medida | Resultado del ensayo |
| --- | --- |
| Cruces aceptados | 0 → 4 |
| RMS residual corregido | 0,00 |

Las líneas azules son las de producción y la naranja, la de control. A, selección sin cruces. B, línea medida que las cruza.

![La nivelación no encuentra cruces](../images/troubleshooting/crossovers.png)

**Vas bien si**

Aparecen cruces admitidos y baja su residual tras corregir.

**Si ves esto, revisa**

Si algunos grupos de líneas quedan aislados, revisa la conectividad y el solape.

[Referencia del manual · Orden del procesamiento](../../manuals/es/07_nivelacion_gridding.md#orden-del-procesamiento)

## La corrección de Bouguer casi no cambia la anomalía

**Causa**

En el control de densidad de la corrección se ingresaron g/cm³ donde se esperan kg/m³.

**Cómo confirmarlo**

Confirma la unidad del parámetro y compara la magnitud de la placa para una estación de altura conocida.

**Arreglo**

Convierte la densidad del ensayo de 2,67 g/cm³ a 2670 kg/m³. Recalcula desde el canal previo a la corrección y verifica también el signo.

| Parámetro o medida | Resultado del ensayo |
| --- | --- |
| Densidad introducida → correcta | 2,67 → 2670 kg/m³ |
| Corrección de placa a 560 m | 0,063 → 62,703 mGal |

Corrección de placa en mGal frente a la altura en metros. A, densidad introducida como 2,67. B, densidad introducida como 2670 kg/m³. Ambos paneles usan la misma escala.

![La corrección de Bouguer casi no cambia la anomalía](../images/troubleshooting/bouguer.png)

**Vas bien si**

La corrección de placa recupera la magnitud esperada y varía con la altura.

**Si ves esto, revisa**

Si difiere aún, revisa las unidades de altura y gravedad y otras correcciones del flujo.

[Referencia del manual · Esquema de reducción](../../manuals/es/11_gravimetria.md#esquema-de-reducción)

## La altura GNSS no coincide con el terreno

**Causa**

Se comparó la altura elipsoidal h con la ortométrica H. La diferencia depende de la ondulación del geoide N.

**Cómo confirmarlo**

Comprueba el datum vertical del GNSS y del DEM de control. Verifica si la altura corresponde al sensor, al terreno o a una distancia sobre el terreno.

**Arreglo**

Usa el modelo de geoide del datum de destino y calcula H = h − N. Verifica el signo con puntos de control. Usar una constante solo reproduce este ensayo sintético.

| Parámetro o medida | Resultado del ensayo |
| --- | --- |
| Ondulación sintética | -23 m |
| RMS frente al control | 23,0 → 0,0 m |

La línea azul continua es el terreno de control y la naranja discontinua, la altura usada en el cálculo. A, altura elipsoidal sin corregir. B, altura ortométrica.

![La altura GNSS no coincide con el terreno](../images/troubleshooting/height.png)

**Vas bien si**

La altura convertida coincide con el perfil de control dentro de la precisión prevista.

**Si ves esto, revisa**

Si el residuo cambia espacialmente, revisa el geoide, la referencia vertical y el offset del sensor.

[Referencia del manual · Alturas que no se deben intercambiar](../../manuals/es/03_coordenadas.md#alturas-que-no-se-deben-intercambiar)

## La inversión no ajusta o ajusta demasiado

**Causa**

Pocas iteraciones o una regularización fuerte dejan estructura en los residuos. Una incertidumbre demasiado pequeña puede forzar el ajuste del ruido.

**Cómo confirmarlo**

Compara observado y predicho, inspecciona residuos espaciales y lee RMS ponderado, incertidumbre y motivo de parada.

**Arreglo**

Revisa unidades, componente y estimación de incertidumbre. Ajusta la regularización y el límite de iteraciones. Compara variantes con la misma incertidumbre de evaluación y usa datos reservados cuando existan.

| Parámetro o medida | Resultado del ensayo |
| --- | --- |
| σ de evaluación | 0,015 mGal |
| RMS ponderado común | 6,50 → 0,38 → 0,82 |
| RMS frente a la señal limpia | 0,095 → 0,011 → 0,010 mGal |

A, ajuste insuficiente. B, ajuste excesivo. C, ajuste revisado. La línea azul continua es el dato observado, la naranja discontinua, el predicho y la punteada, la señal sintética limpia.

![La inversión no ajusta o ajusta demasiado](../images/troubleshooting/inversion.png)

**Vas bien si**

El ajuste mejora sin trasladar al modelo la variación que corresponde al ruido.

**Si ves esto, revisa**

Si el RMS es bajo pero el modelo cambia mucho al variar pesos o malla, revisa el ajuste a ruido y la resolución.

[Referencia del manual · Objetivo y restricciones](../../manuals/es/15_inversion_potencial.md#objetivo-y-restricciones)

## El modelo queda pegado al borde de la malla

**Causa**

El dominio corta la respuesta de la fuente o el óptimo queda forzado por la geometría disponible.

**Cómo confirmarlo**

Inspecciona cortes con el borde y la huella de observaciones. Compara dónde cae el máximo en dos dominios.

**Arreglo**

Amplía la malla lateralmente y repite con la misma celda central, datos e incertidumbre. Si la fuente sigue fuera de la cobertura, limita su interpretación o añade observaciones.

| Parámetro o medida | Resultado del ensayo |
| --- | --- |
| Celdas de extensión lateral | 0 → 3 |
| Fracción de la suma de contrastes en la columna oriental | 59,9% → 7,5% |
| RMS ponderado común | 0,63 → 0,76 |

Corte del contraste de densidad con el dominio inicial (A) y ampliado (B). La línea vertical marca el borde oriental y el sombreado, la huella de las observaciones.

![El modelo queda pegado al borde de la malla](../images/troubleshooting/mesh.png)

**Vas bien si**

En el ensayo, el máximo deja la columna exterior tras ampliar el dominio.

**Si ves esto, revisa**

Si migra con cada ampliación, revisa topografía, restricciones, cobertura y resolución junto al perímetro.

[Referencia del manual · Discretización y memoria](../../manuals/es/15_inversion_potencial.md#discretización-y-memoria)

## La herramienta avisa que faltan dependencias

**Causa**

El Python de QGIS carece de un paquete opcional o tiene una versión incompatible.

**Cómo confirmarlo**

Abre el Administrador de dependencias y consulta el paquete indicado. Comprueba el mensaje en el mismo QGIS donde ejecutas la herramienta.

**Arreglo**

Instala el grupo indicado desde el Administrador de dependencias y reinicia QGIS. Vuelve a comprobar el estado y ejecuta la herramienta.

| Parámetro o medida | Resultado del ensayo |
| --- | --- |
| Importación de la pila de inversión | importación fallida → disponible · SimPEG / discretize |

Estado del Administrador de dependencias antes y después de habilitar el entorno aislado con la pila de inversión.

![La herramienta avisa que faltan dependencias · Antes](../images/troubleshooting/dependencies-es-bad.png)

![La herramienta avisa que faltan dependencias · Después](../images/troubleshooting/dependencies-es-fixed.png)

**Vas bien si**

El entorno puede importar SimPEG y discretize y ejecutar la inversión pequeña.

**Si ves esto, revisa**

Si persiste, revisa el diagnóstico de versión y el perfil de QGIS que recibió la instalación.

Si en el menú TerraWorkbench solo aparece **Dependencias…**, falta SciPy. Instálalo desde esa ventana y el complemento completo se inicia en la misma sesión.

Si el paquete se instaló en QGIS 3 y QGIS 4 lo sigue dando por ausente, instálalo también desde QGIS 4. Cada versión mayor tiene su propio perfil.

Si las bases de levantamientos fallan con el aviso de que PyArrow requiere NumPy 2, el Python de QGIS incluye NumPy 1. Usa PyArrow 25 o anterior en ese entorno.

[Referencia del manual · Diagnóstico mínimo](../../manuals/es/02_instalacion.md#diagnóstico-mínimo)

## Las capas 3D no aparecen

**Causa**

El umbral puede excluir todas las celdas activas de la propiedad elegida.

**Cómo confirmarlo**

Compara el umbral con el rango de celdas activas. Revisa también la visibilidad, la extensión y la compatibilidad de SRC y cotas.

**Arreglo**

En **Ver en 3D**, elige **Centros de vóxeles** y baja el umbral a un valor dentro del rango útil. Actualiza la geometría y encuadra la escena.

| Parámetro o medida | Resultado del ensayo |
| --- | --- |
| Umbrales de densidad | 0,424 → 0,242 g/cm³ |
| Celdas visibles | 0 → 3 |

Exportaciones de la escena 3D en QGIS con el umbral fuera y dentro del rango. La caja marca el dominio.

![Las capas 3D no aparecen · Antes](../images/troubleshooting/scene-es-bad.png)

![Las capas 3D no aparecen · Después](../images/troubleshooting/scene-es-fixed.png)

**Vas bien si**

La selección informa celdas visibles y la geometría aparece dentro de la caja.

**Si ves esto, revisa**

Si hay celdas seleccionadas y la vista sigue vacía, comprueba visibilidad, cámara, extensión, cotas y motor 3D.

[Referencia del manual · Vista 3D nativa de QGIS](../../manuals/es/29_visor_inversiones.md#vista-3d-nativa-de-qgis)
