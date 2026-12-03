# 29. Cómo ver modelos de inversión

[English](../en/29_inversion_viewer.md) · [Español](../es/29_visor_inversiones.md) · [Português](../pt/29_visualizador_inversoes.md)

## Abrir un resultado

Abra Ráster → TerraWorkbench → Visor de inversiones. Elija el NPZ de la inversión. Las nuevas exportaciones de Processing de gravedad, magnetismo escalar, MVI y conjunta incluyen geometría de celdas, máscara activa y viewer_manifest.json junto al NPZ. Conserve estos archivos juntos. El mensaje de finalización también ofrece Abrir en el visor de inversiones. Esto abre el modelo guardado sin repetir la inversión ni modificar los archivos originales.

Un NPZ antiguo que contiene solo model y active no permite reconstruir de forma fiable la malla ni el sistema de coordenadas. El visor rechaza la falta de geometría. Expórtelo de nuevo o conviértalo explícitamente usando su malla original guardada y un CRS declarado. Nunca deduzca el CRS por la magnitud de las coordenadas. Un CRS ausente queda sin especificar y desactiva la selección en el mapa; no representa un lugar en la Tierra.

## Revisar el ajuste y comparar variantes

Al finalizar, el mensaje informa si se alcanzó el objetivo de ajuste y si se llegó al máximo de iteraciones. Abra el resultado y elija **Revisar inversión** para ver el registro. El WRMS es el RMS de los residuos divididos individualmente por su desviación estándar. El χ mostrado es el cuadrado del WRMS, o promedio de los cuadrados de los residuos estandarizados, y se compara con el objetivo indicado. La inversión conjunta muestra por separado gravimetría y magnetometría, además del estado de convergencia del solver conjunto. Una ejecución puede alcanzar el máximo de iteraciones y cumplir el objetivo de ajuste.

Revise las desviaciones estándar usadas (mínimo, mediana y máximo), el tratamiento del regional o la mediana, el terreno, los tamaños de las celdas activas, la profundidad solicitada, la extensión vertical de la malla y los límites de la propiedad. Processing ajusta los valores del campo de entrada seleccionado. Si el regional o la mediana se retiraron antes, consulte la procedencia de los datos de entrada. Las exportaciones del núcleo pueden registrar predicciones regionales suministradas. Algunos datos pueden faltar en resultados antiguos.

La pestaña Ajuste de datos muestra observado y predicho con una misma escala física. El residual tiene su propia escala divergente simétrica y su barra. Las coordenadas usan kilómetros y se indica el SRC registrado. El histograma de (observado − predicho) / σ incorpora línea en cero, curva N(0,1), media, desviación poblacional y χ²/N. Observado frente a predicho muestra números en ambos ejes, referencia 1:1, RMS y R². La incertidumbre ausente queda sin determinar y las series de ajuste ausentes se indican explícitamente. Diagnósticos conserva ejes lineales independientes para φd y φm por iteración. Exportar informe HTML incluye los mismos gráficos y estadísticas. El ajuste de datos por sí solo no determina la recuperación del modelo ni su resolución espacial.

Elija **Comparar variantes** y seleccione otra ejecución del mismo levantamiento. El visor usa la propiedad elegida y la misma cota absoluta, extensión de mapa y escala de color. Ambos resultados deben tener la misma propiedad, unidades y SRC del levantamiento, y la cota debe estar dentro de las dos mallas. La pestaña Diagnósticos compara incertidumbre, profundidad y otros datos registrados en una tabla completa común; la pestaña Convergencia muestra los gráficos por iteración. Los WRMS calculados con incertidumbres distintas usan denominadores diferentes.

La revisión recupera los metadatos guardados y los datos que pueden derivarse del resultado. Una malla rectangular deducida de la geometría de celdas no identifica la clase de malla del solver original. Los valores ausentes aparecen como un guion con tooltip explicativo; la profundidad solicitada se distingue del intervalo vertical de la malla.

![Revisión de una inversión con ajuste y convergencia](../assets/es/inversion_review.png)

## Elegir una propiedad física

Gravedad muestra contraste de densidad en g/cm3. Magnetismo escalar muestra susceptibilidad efectiva en SI. Los resultados conjuntos ofrecen ambas propiedades por separado. MVI ofrece amplitud de susceptibilidad equivalente y componentes cartesianas X, Y y Z en SI, además de inclinación y declinación en grados. Son propiedades efectivas del modelo bajo los supuestos de inversión.

X es este de grilla, Y norte de grilla y Z hacia arriba. La inclinación es positiva hacia abajo; la declinación se mide en sentido horario desde el norte de grilla en [0, 360). Un vector nulo tiene ángulos indefinidos (NoData); un vector puramente vertical también tiene declinación indefinida. Estas direcciones se refieren a la grilla del levantamiento y no añaden corrección de convergencia al norte verdadero.

## Cortes horizontales

Elija la propiedad y mueva el deslizador de profundidad o escriba una profundidad numérica. Se mide bajo el techo de la malla, no bajo la topografía variable. Cambie a Cota para escribir Z absoluta positiva hacia arriba. El deslizador cubre los límites interiores de los centros de celda para evitar la cara superior exterior vacía. Cada actualización sustituye la capa horizontal actual del grupo del resultado; al reabrir el visor o la vista 3D se reutiliza el grupo existente del resultado. Las coordenadas y distancias están en metros.

Los GeoTIFF horizontales conservan el CRS del levantamiento. Los valores se muestrean en centros de píxel regulares desde la celda contenedora, sin interpolación ni promedios. Las celdas inactivas y los puntos fuera del modelo son NoData. El espaciado predeterminado es el menor ancho de celda en cada eje del corte. Una malla adaptativa puede repetir el mismo valor en varios píxeles; esto no agrega resolución al modelo.

## Cortes verticales y dibujados

Escriba Y y pulse XZ para un corte este/cota. Escriba X y pulse YZ para un corte norte/cota. Pulsar punto del mapa rellena ambas coordenadas tras transformar del CRS del mapa al CRS del levantamiento. Pulse Dibujar línea de corte, marque vértices sucesivos y termine con clic derecho. Esc cancela y restaura la herramienta previa del mapa. Los vértices idénticos consecutivos se rechazan.

El corte dibujado sigue la distancia acumulada en todos los segmentos, no la cuerda recta entre extremos. Los GeoTIFF verticales no tienen CRS geográfico. Quedan ocultos en el mapa geográfico y se muestran en el lienzo independiente de distancia local/cota del panel. Sus ejes están en metros; no se pueden superponer geográficamente como rásteres ordinarios.

Los cortes XZ, YZ y dibujados actualizan una traza persistente en el mapa, con línea oscura, borde blanco y etiquetas A y A' en los extremos. El GeoPackage y su estilo se guardan junto a los cortes y se incluyen al guardar el proyecto QGIS. Conserve estos archivos con el proyecto.

La ampliación visual usa remuestreo bilineal; las celdas exportadas conservan sus valores exactos. GeoRamp abre el editor opcional del estado común de color. Sus cambios se propagan al mapa, la sección, las capas 3D abiertas y todas sus leyendas.

## Colores y comprobación de datos

Los límites automáticos de color usan los percentiles 2–98 % del modelo finito completo de la propiedad y conservan un rango entre profundidades. Las componentes X/Y/Z MVI usan ±P98 del valor absoluto, sin sesgo por la proporción de signos. Los extremos siguen visibles con colores saturados. El botón 2–98 % restaura este valor por defecto. La comparación usa ambos modelos completos para un rango robusto común. Mapa, sección vertical, vóxeles 3D, sección 3D y leyendas comparten rampa, límites físicos, logaritmo y opacidad. Por defecto se usa una rampa perceptual secuencial para susceptibilidad y amplitud; las componentes MVI con signo usan RdBu divergente centrada en cero. La densidad usa un valor inicial divergente simétrico. El arcoíris geofísico sigue disponible como opción. Desmarque Límites automáticos para escribir mínimo y máximo, o use 2–98 % o arrastre los límites naranjas del histograma. La pestaña Color compacta mantiene visibles los controles principales y el histograma al tamaño de dock por defecto. Los modelos constantes reciben un intervalo mínimo solo para dibujar. Las etiquetas usan tres cifras significativas y ticks intermedios redondeados; los valores guardados y el CSV conservan toda su precisión. Los estilos QML siguen junto a los GeoTIFF.

El mapa y el corte vertical tienen barras de color con la misma función de transferencia. Los límites MVI con signo siguen simétricos al editarlos. XZ e YZ muestran distancia desde el inicio y cota absoluta en metros; las líneas dibujadas usan distancia acumulada. Ajustar sección al panel limita la vista al modelo por defecto y muestra la exageración vertical resultante. Edite la exageración para fijar un valor; reactive el ajuste automático para seguir los cambios del panel. La grilla privada de presentación estira solo la Z visual. Los sondeos y los GeoTIFF/CSV exportados conservan la elevación física.

**Mostrar observaciones y residuos (CSV)** lee las tablas de la carpeta, muestra los residuos con signo en el mapa y deja los puntos observados disponibles en el árbol de capas. Elija **Seleccionar residuo en el mapa**, pulse un punto y lea el valor observado, la predicción y el residuo (observado menos predicho). Para una inversión conjunta, active la capa de residuos pertinente antes de seleccionar. Esc restaura la herramienta anterior. Las tablas antiguas sin predicciones muestran ese valor como sin registro.

![Modelo escalar Cottonwood de 50 m guardado en el visor](../assets/es/inversion_viewer.png)

Figura 7. Modelo escalar Cottonwood de 50 m guardado, abierto en QGIS Desktop 3.44.12 Windows con perfil aislado. No se repitió la inversión. El mapa usa coordenadas del levantamiento; el lienzo vertical, distancia local y elevación física. Capturas por API de widgets y Qt3D nativo, sin control del escritorio.

## Processing y productos guardados

Processing → TerraWorkbench → Inversión 3D de campos potenciales → Cargar resultado de inversión crea GeoTIFF Float64 XY, XZ e YZ y sus estilos QML en la carpeta elegida; luego añade un grupo de resultado. PROPERTY acepta density, susceptibility, amplitude, x, y, z, inclination o declination; déjelo vacío para la primera propiedad disponible. DEPTH es profundidad bajo el techo de la malla en metros. Se rechazan nombres de salida existentes; elija una carpeta nueva. Las capas verticales permanecen ocultas en el mapa geográfico.

Cada corte se limita a dos millones de píxeles antes de reservar memoria; aumente Espaciado de píxel en el panel o RESOLUTION en Processing si supera ese límite. La API del núcleo también admite una resolución explícita. El muestreo más grueso sigue seleccionando la celda contenedora, sin interpolar.

## Contratos y límites

Las celdas usan límites semiabiertos: la cara inferior pertenece a la celda y la superior a la siguiente; el límite superior exterior queda fuera. Los píxeles conservan exactamente el valor Float64 seleccionado. La amplitud y los ángulos MVI derivados usan las fórmulas declaradas y aritmética de punto flotante. Las pruebas sintéticas cubren celdas inactivas, fronteras, anchos adaptativos y líneas con quiebre. Las pruebas offscreen de QGIS comparan cortes congelados G/M/V con una asignación independiente de celdas y verifican la escritura y lectura GeoTIFF. Comprueban el comportamiento del software, no recuperación geológica ni usabilidad medida.

Implementación: [inversion_viewer](../../../terraworkbench_core/inversion_viewer.py). Consulte [convenciones de inversión](15_inversion_potencial.md) y [MVI y modelos conjuntos](16_mvi_conjunta.md).

## Contrato operativo 1.2.0

Carga, comparación y cortes se ejecutan como tareas cancelables en el plugin; la cancelación es cooperativa entre operaciones y no interrumpe una llamada NumPy/GDAL activa. Los ejes y la precisión adaptativa permiten revisión numérica y los controles admiten edición completa. open_result síncrono sigue disponible para scripts; el plugin utiliza open_result_async. Los cortes se guardan en viewer-sections y se restauran al reabrir el proyecto. Se conservan rasters, estilos, manifiesto y NPZ; se comprueban rutas tras mover el proyecto. El proyecto no es un archivo portable con todas las fuentes.

## Unidades y marcos comunes

| Magnitud | Unidad y marco |
| --- | --- |
| X/Y, celda, separación | m; CRS proyectado declarado explícitamente |
| Z y altura | m; elevación absoluta positiva hacia arriba, datum vertical declarado; AGL requiere terreno compatible |
| Tiempo | s; referencia GPS/UTC/POSIX declarada y normalización explícita; sin offset supuesto |
| Campo / gradiente magnético | nT / nT/m |
| Gravedad / contraste de densidad de inversión | mGal / g/cm3; campos nombrados kg/m3 conservan kg/m3 |
| Susceptibilidad / MVI | susceptibilidad efectiva SI; campos explícitos _a_m en A/m no son intercambiables |
| Dirección | grados salvo radianes explícitos; azimut de grilla horario desde norte de grilla; campo/heading geográficos usan norte verdadero y conversión explícita por convergencia |
| Residual / lag | observado menos predicho; lag positivo toma input(t + lag); falta de soporte queda null |

Se conservan cabeceras históricas; alias y sidecars de columnas indican unidades. No se infieren CRS, offset temporal ni datum vertical por magnitudes plausibles. La profundidad del modelo se refiere al techo de malla, no al terreno variable.

## Vista 3D nativa de QGIS

Elija **Ver en 3D** después de cargar un resultado. Seleccione propiedad, representación y umbral, y pulse **Ver en 3D** en el diálogo. La cámara nativa de QGIS permite órbita, zoom y desplazamiento. El panel adjunto incorpora deslizador de percentil del umbral, opacidad, exageración vertical, selección de representación e interruptores para las capas disponibles. Los cambios conservan el lienzo nativo y la cámara; la topología de isosuperficies se recalcula de forma asíncrona al cambiar el umbral. Las propiedades con signo usan escala divergente; las demás, secuencial. La leyenda muestra los límites físicos.

Las isosuperficies aceptan de uno a ocho umbrales separados por comas. Marching cubes interpola un muestreo regular por celda contenedora en XYZ reales del levantamiento, con Z positiva hacia arriba. Solo contribuyen cubos con ocho muestras activas finitas; las superficies pueden quedar abiertas junto a celdas inactivas o bordes de malla. Las mallas adaptativas se muestrean al espaciado elegido. Los cubos que intersectan celdas inactivas registradas se excluyen incluso con espaciado grueso. Esto no añade resolución a la inversión ni garantiza la topología a escalas menores que una celda. Los umbrales fuera del rango muestreado no producen superficie.

Los centros de vóxeles muestran celdas activas con valor mayor o igual al primer umbral, como cubos del tamaño visual elegido. El paso entre celdas sigue su orden almacenado; si aún se supera el máximo, índices equiespaciados imponen el límite explícito. El diálogo informa cantidades elegibles y mostradas. Las flechas MVI usan el umbral y los colores de amplitud; la dirección sigue X/Y/Z almacenadas y la longitud es amplitud por escala vectorial en m/SI. Las puntas señalan la dirección positiva del vector. Son vectores de susceptibilidad efectiva, no vectores de campo medidos.

La exageración vertical escala la Z visual respecto al centro vertical de la malla. Cada GeoPackage persistente contiene capas canónicas terminadas en _xyz con elevaciones originales y capas separadas _display para la escena. Las capas visuales registran escala, pivote y fuente canónica como propiedades; no interprete su Z exagerada como elevación del terreno. La opacidad controla superficies y el tamaño de vóxel controla los cubos. La caja muestra los límites de malla. La topografía registrada se triangula si existe; los resultados históricos sin XYZ del terreno no inventan terreno a partir de receptores. Incluir corte horizontal activo añade un plano coloreado a la elevación actual (hasta 100 muestras en el eje horizontal más largo).

El cálculo y la escritura GeoPackage corren en una tarea cancelable. La cancelación es cooperativa entre llamadas nativas acotadas. Límites: dos millones de muestras regulares, 100000 triángulos de isosuperficie, 20000 celdas mostradas y 20000 puntos de terreno. Aumente espaciado o paso para mallas grandes. Las fuentes de escena y QML quedan en viewer-sections junto al resultado y se restauran con las capas del proyecto; guarde el proyecto QGIS para conservar su vista 3D nativa. Mantenga juntos GeoPackage, proyecto y resultado al trasladarlos. Debe declarar explícitamente un CRS proyectado en metros.

![Escena nativa QGIS 3D de inversión](../assets/es/inversion_3d.png)

Escena nativa QGIS 3D renderizada mediante API con perfil aislado. Esta comprobación de software no demuestra recuperación geológica ni usabilidad manual.


## Exploración interactiva y exportaciones

Los archivos históricos fit.npz independientes pueden guardar coordenadas locales distintas del CRS del modelo. La tabla de diagnóstico declara el marco de observación; un marco no declarado se conserva tal como fue registrado y no se publica como capas de puntos georreferenciadas. Para usar una traslación documentada, coloque fit_frame.json junto al ajuste con schema_version 1, source_file, source_sha256, units "m", translation_m [X, Y, Z] y un crs explícito. Se verifica el hash antes de trasladar una copia privada de las coordenadas. No deduzca desplazamientos por la magnitud de los valores. Las capturas de Cottonwood usan la traslación documentada de la demostración original; no se editaron los modelos ni las predicciones.

El visor agrupa los controles en Modelo, Corte, Sección, Color y Datos. Arrastre el separador para redimensionar la sección. Cancelar aparece durante la carga, generación de cortes o comparación. La profundidad muestra modo, valor y metros. Profundidad anterior, Profundidad siguiente y Animar avanzan según el menor espaciado vertical; la animación espera a que termine cada corte y se detiene al cerrar el panel.

Mueva el cursor sobre mapa o sección para leer X, Y, Z del levantamiento y la propiedad almacenada con sus unidades. Las cruces enlazadas proyectan el punto del mapa sobre la sección activa; una polilínea usa el segmento más cercano. Las celdas inactivas o externas indican Sin datos. XZ, YZ y polilínea mantienen la traza A–A' visible. PNG y SVG incluyen ejes y leyenda. CSV conserva u, v, XYZ del levantamiento, identificador de celda y valores de precisión completa; las celdas inactivas mantienen NaN e identificador −1. Exportar corte horizontal GeoTIFF guarda un ráster Float64 sin pérdida con su CRS y lo añade al proyecto.

Color ofrece rampas geofísica, secuencial y divergente, opacidad, histograma por número de celdas y límites de percentiles 2–98 %. La escala logarítmica muestra valores positivos; cero y negativos quedan fuera del rango mostrado. El histograma cuenta celdas, no volumen. Las componentes MVI con signo mantienen límites simétricos. Estos controles afectan solo la presentación; no modifican valores de inversión guardados.

En 3D, elija X, Y o Z para el plano de corte móvil. Su posición aparece inmediatamente en metros, incluso antes de moverlo. Solo se muestran barras para las capas de modelo y sección visibles. El terreno sombreado tiene más contraste sobre el fondo oscuro. Las vistas planta, norte, este e isométrica y Restablecer cámara recuperan encuadres conocidos. La escala se evalúa en el objetivo de cámara y es aproximada en perspectiva. Capturar imagen 3D guarda píxeles Qt3D nativos, barras visibles y escala aproximada. La captura anotada usa enlaces PyQt3D compatibles; en su ausencia abre la exportación nativa de QGIS. La geometría canónica _xyz permanece intacta. El plano móvil es transitorio. Las actualizaciones conservan los proveedores anteriores hasta que terminan los cargadores nativos para cerrar con seguridad los cortes móviles y cambios de representación.

![Controles de color e histograma de propiedad](../assets/es/inversion_color.png)

![Diagnósticos registrados del solver](../assets/es/inversion_diagnostics.png)

Las capturas usan el resultado guardado de demostración Cottonwood de 50 m. Fuente: [datos geofísicos aerotransportados del Gobierno de Canadá](https://open.canada.ca/data/en/dataset/1ea0ac61-86a7-5a0c-a3ea-c3967ffde147), Open Government Licence – Canada, según su procedencia conservada. La incertidumbre supuesta es una entrada de demostración. No se repitió la inversión para estas capturas.

---

[Contenido](README.md) · [Anterior](28_evidencia_publicacion.md)

[Profundidad de fuentes y composiciones de campaña](30_interpretacion_mapas.md)


La opacidad del terreno comienza en 45 % y tiene un control propio, independiente de la opacidad del modelo. Se conserva al alternar isosuperficies, vóxeles y flechas MVI. Sin terreno registrado, el control deshabilitado explica la causa. Los controles deshabilitados de paleta, logaritmo y vectores también explican sus requisitos de propiedad o representación. La unidad de cada barra aparece encima de la rampa; debajo solo hay ticks redondeados y separados, incluido el cero en rangos con signo. Los límites exactos siguen disponibles en los controles y el tooltip.

La comparación conserva la paleta elegida, las clases externas de GeoRamp, la opacidad y la escala logarítmica. Los límites automáticos usan ambos modelos completos; los manuales se mantienen fijos. Al cambiar el rango común se conservan las posiciones relativas de las clases personalizadas.

![Comparación del mismo resultado conservado para revisar el diálogo y la escala común](../assets/es/inversion_compare.png)

![Centros de vóxeles bajo terreno semitransparente](../assets/es/inversion_voxels.png)

![Flechas MVI coloreadas por amplitud](../assets/es/inversion_vectors.png)

![Sección 3D móvil con coordenada física y unidades](../assets/es/inversion_section3d.png)


El proyecto QGIS conserva el modelo, las capas exportadas de la escena y las secciones 2D. Las ventanas 3D nativas de TerraWorkbench pertenecen a la sesión y se omiten al guardar: tras reabrir, se abre el Visor de inversiones y se elige Ver en 3D para reconstruir una vista nativa bajo demanda. Así se evita la restauración insegura de fuentes vectoriales nativas en QGIS 3.44.12. Los proyectos existentes con vistas TerraWorkbench serializadas deben guardarse como una revisión nueva con esas vistas cerradas antes de reabrir el visor; se conserva el proyecto original.
