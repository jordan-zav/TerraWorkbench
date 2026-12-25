# 29. Cómo ver modelos de inversión

[English](../en/29_inversion_viewer.md) · [Español](../es/29_visor_inversiones.md) · [Português](../pt/29_visualizador_inversoes.md)

## Revisar la inversión gravimétrica pequeña en QGIS

1. En **Ráster → TerraWorkbench → Visor de inversiones** se elige **Elegir resultado de inversión** y se carga inversion_model.npz junto con viewer_manifest.json. También se puede usar el aviso que aparece al terminar Procesos. En **Modelo** se comprueba que la propiedad sea contraste de densidad en g/cm³.

   ![Modelo de densidad guardado en el visor.](../assets/es/inv-model-es.png)

   *Modelo de densidad guardado en el visor.*

2. En **Corte** se elige profundidad bajo el techo de la malla o cota absoluta y se comprueba la capa horizontal en el mapa. En **Sección** se indica Y y se pulsa **XZ**, o se dibuja una línea. El panel vertical usa distancia local y cota física. La exageración visual conserva las cotas exportadas.

   ![Controles del corte horizontal y capa en el mapa.](../assets/es/inv-slice-es.png)

   *Controles del corte horizontal y capa en el mapa.*

   ![Corte vertical y controles de sección.](../assets/es/inv-section-es.png)

   *Corte vertical y controles de sección.*

3. En **Revisar inversión → Diagnósticos** se revisan el RMS ponderado, χ²/N y su meta, el número de iteraciones y el historial de la función objetivo. Una tarea puede terminar al alcanzar el límite de iteraciones antes de ajustar a la incertidumbre declarada. Se exporta la revisión HTML para conservar el diagnóstico y los gráficos.

   ![Diagnóstico de convergencia y ajuste de la ejecución terminada.](../assets/es/inv-review-es.png)

   *Diagnóstico de convergencia y ajuste de la ejecución terminada.*

4. En **Datos**, **Mostrar observaciones y residuos (CSV)** publica las capas de estaciones. Con **Seleccionar residuo en el mapa**, una estación muestra la observación, la predicción y el residuo en mGal. El residuo se calcula como observado menos predicho.

   ![Estación seleccionada en la capa de residuos gravimétricos.](../assets/es/inv-data-es.png)

   *Estación seleccionada en la capa de residuos gravimétricos.*

5. En **Transecto** se compara el ajuste a lo largo de una traza con el corte del modelo. En el [ejercicio de transecto](../../guides/es/inversion_transect.md#transecto-y-lámina-de-la-inversión-gravimétrica-pequeña) se indican las coordenadas, la tolerancia y la exportación de la lámina.

6. En **Modelo → Ver en 3D** se elige **Isosuperficies**, se mantienen o ajustan los umbrales y se pulsa **Ver en 3D**. En **Secciones del volumen** se activan planos de este, norte o cota. En QGIS se puede girar el modelo en vivo. La figura procede de la exportación de imagen de TerraWorkbench con la misma geometría y cámara, ya que el fotograma nativo Qt3D queda vacío en la captura sin pantalla.

   ![Selección de isosuperficies y umbrales.](../assets/es/inv-3d-es.png)

   *Selección de isosuperficies y umbrales.*

   ![Representación de TerraWorkbench de las isosuperficies y dos planos ortogonales. La vista nativa está disponible en vivo en QGIS.](../assets/es/inv-isosurfaces-es.png)

   *Representación de TerraWorkbench de las isosuperficies y dos planos ortogonales. La vista nativa está disponible en vivo en QGIS.*

7. Para enviar el modelo se pulsa **Añadir a la escena 3D integrada** en el mismo diálogo y se espera la confirmación. El modelo debe compartir el SRC proyectado en metros de la escena abierta. Véase la [guía de la escena 3D integrada](../../guides/es/integrated_3d_scene.md).

   ![Confirmación de que el modelo se añadió a la escena integrada.](../assets/es/inv-send-es.png)

   *Confirmación de que el modelo se añadió a la escena integrada.*

## Abrir un resultado

Abra Ráster → TerraWorkbench → Visor de inversiones. Elija el NPZ de la inversión. Las nuevas exportaciones de Processing de gravedad, magnetismo escalar, MVI y conjunta incluyen geometría de celdas, máscara activa y viewer_manifest.json junto al NPZ. Conserve estos archivos juntos. El mensaje de finalización también ofrece Abrir en el visor de inversiones. Esto abre el modelo guardado sin repetir la inversión ni modificar los archivos originales.

Un NPZ antiguo que contiene solo model y active no permite reconstruir de forma fiable la malla ni el sistema de coordenadas. El visor rechaza la falta de geometría. Expórtelo de nuevo o conviértalo explícitamente usando su malla original guardada y un CRS declarado. Nunca deduzca el CRS por la magnitud de las coordenadas. Un CRS ausente queda sin especificar y desactiva la selección en el mapa; no representa un lugar en la Tierra.

## Revisar el ajuste y comparar variantes

Al finalizar, el mensaje informa si se alcanzó el objetivo de ajuste y si se llegó al máximo de iteraciones. Abra el resultado y elija **Revisar inversión** para ver el registro. El WRMS es el RMS de los residuos divididos individualmente por su desviación estándar. El χ mostrado es el cuadrado del WRMS, o promedio de los cuadrados de los residuos estandarizados, y se compara con el objetivo indicado. La inversión conjunta muestra por separado gravimetría y magnetometría, además del estado de convergencia del solver conjunto. Una ejecución puede alcanzar el máximo de iteraciones y cumplir el objetivo de ajuste.

Revise las desviaciones estándar usadas (mínimo, mediana y máximo), el tratamiento del regional o la mediana, el terreno, los tamaños de las celdas activas, la profundidad solicitada, la extensión vertical de la malla y los límites de la propiedad. Processing ajusta los valores del campo de entrada seleccionado. Si el regional o la mediana se retiraron antes, consulte la procedencia de los datos de entrada. Las exportaciones del núcleo pueden registrar predicciones regionales suministradas. Algunos datos pueden faltar en resultados antiguos.

La pestaña Ajuste de datos muestra observado y predicho con una misma escala física. El residual tiene su propia escala divergente simétrica y su barra. Las coordenadas usan kilómetros y se indica el SRC registrado. El histograma de (observado − predicho) / σ incorpora línea en cero, curva N(0,1), media, desviación poblacional y χ²/N. Observado frente a predicho muestra números en ambos ejes, referencia 1:1, RMS y R². La incertidumbre ausente queda sin determinar y las series de ajuste ausentes se indican explícitamente. Diagnósticos conserva ejes lineales independientes para φd y φm por iteración. Exportar informe HTML incluye los mismos gráficos y estadísticas. El ajuste de datos por sí solo no determina la recuperación del modelo ni su resolución espacial.

Elija **Comparar variantes** y seleccione otra ejecución del mismo levantamiento. El visor usa la propiedad elegida y la misma cota absoluta, extensión de mapa y escala de color. Ambos resultados deben tener la misma propiedad, unidades y SRC del levantamiento, y la cota debe estar dentro de las dos mallas. La pestaña Diagnósticos compara incertidumbre, profundidad y otros datos registrados en una tabla completa común; la pestaña Convergencia muestra los gráficos por iteración. Los WRMS calculados con incertidumbres distintas usan denominadores diferentes.

La revisión recupera los metadatos guardados y los datos que pueden derivarse del resultado. Una malla rectangular deducida de la geometría de celdas no identifica la clase de malla del solver original. Los valores ausentes aparecen como un guion con texto de ayuda emergente; la profundidad solicitada se distingue del intervalo vertical de la malla.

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

## Contrato operativo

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
| Dirección | grados salvo radianes explícitos; azimut en sentido horario desde el norte de cuadrícula; campo y rumbo geográficos referidos al norte verdadero, con conversión por convergencia |
| Residual / lag | observado menos predicho; lag positivo toma input(t + lag); falta de soporte queda null |

Se conservan cabeceras históricas; los alias y los archivos auxiliares de columnas indican las unidades. El CRS, el desfase temporal y el datum vertical se declaran a partir de los metadatos de adquisición. La profundidad del modelo se refiere al techo de malla, no al terreno variable.

## Vista 3D nativa de QGIS

Elija **Ver en 3D** después de cargar un resultado. Seleccione propiedad, representación y umbral, y pulse **Ver en 3D** en el diálogo. La cámara nativa de QGIS permite órbita, zoom y desplazamiento. El panel adjunto incorpora deslizador de percentil del umbral, opacidad, exageración vertical, selección de representación e interruptores para las capas disponibles. Los cambios conservan el lienzo nativo y la cámara; la topología de isosuperficies se recalcula de forma asíncrona al cambiar el umbral. Las propiedades con signo usan escala divergente; las demás, secuencial. La leyenda muestra los límites físicos.

Las isosuperficies aceptan de uno a ocho umbrales separados por comas. Marching cubes interpola un muestreo regular por celda contenedora en XYZ reales del levantamiento, con Z positiva hacia arriba. Solo contribuyen cubos con ocho muestras activas finitas; las superficies pueden quedar abiertas junto a celdas inactivas o bordes de malla. Las mallas adaptativas se muestrean al espaciado elegido. Los cubos que intersectan celdas inactivas registradas se excluyen incluso con espaciado grueso. Esto no añade resolución a la inversión ni garantiza la topología a escalas menores que una celda. Los umbrales fuera del rango muestreado no producen superficie.

Los centros de vóxeles muestran celdas activas con valor mayor o igual al primer umbral, como cubos del tamaño visual elegido. El paso entre celdas sigue su orden almacenado; si aún se supera el máximo, índices equiespaciados imponen el límite explícito. El diálogo informa cantidades elegibles y mostradas. Las flechas MVI usan el umbral y los colores de amplitud; la dirección sigue X/Y/Z almacenadas y la longitud es amplitud por escala vectorial en m/SI. Las puntas señalan la dirección positiva del vector. Son vectores de susceptibilidad efectiva, no vectores de campo medidos.

La exageración vertical escala la Z visual respecto al centro vertical de la malla. Cada GeoPackage persistente contiene capas canónicas terminadas en _xyz con elevaciones originales y capas separadas _display para la escena. Las capas visuales registran escala, pivote y fuente canónica como propiedades; no interprete su Z exagerada como elevación del terreno. La opacidad controla superficies y el tamaño de vóxel controla los cubos. La caja muestra los límites de malla. La topografía registrada se triangula si existe; los resultados históricos sin XYZ del terreno no inventan terreno a partir de receptores. Incluir corte horizontal activo añade un plano coloreado a la elevación actual (hasta 100 muestras en el eje horizontal más largo).

El cálculo y la escritura GeoPackage corren en una tarea cancelable. La cancelación es cooperativa entre llamadas nativas acotadas. Límites: dos millones de muestras regulares, 100 000 triángulos de isosuperficie, 20 000 celdas mostradas y 20 000 puntos de terreno. Aumente espaciado o paso para mallas grandes. Las fuentes de escena y QML quedan en viewer-sections junto al resultado y se restauran con las capas del proyecto; el proyecto QGIS guarda las capas exportadas. La vista 3D nativa se reconstruye desde el visor al reabrir el proyecto. Se mantienen juntos el GeoPackage, el proyecto y el resultado al trasladarlos. Se requiere un CRS proyectado declarado en metros.

![Escena nativa QGIS 3D de inversión](../assets/es/inversion_3d.png)

Escena nativa QGIS 3D renderizada mediante API con perfil aislado. Esta comprobación de software no demuestra recuperación geológica ni usabilidad manual.


El marco graduado de la escena 3D muestra las coordenadas este y norte proyectadas en metros, la cota o la profundidad bajo el techo de la malla y una flecha del norte de cuadrícula. **Fondo** ofrece **Oscuro** y **Blanco de publicación**. La captura exporta un PNG con la pose activa de la cámara, las escalas físicas de color y la exageración de visualización.

Mediante la API del visor 3D, se puede proyectar sobre el terreno registrado un ráster escalar del mismo emplazamiento y en el CRS del modelo, con escala de color independiente y curvas de nivel opcionales. Se representan las celdas válidas que coinciden con el terreno y se conservan los huecos. La proyección del ráster y la exageración vertical se aplican a la vista. Las coordenadas y valores de inversión conservan su escala original.

Módulos de origen · [inversion_cartography](../../../terraworkbench_core/inversion_cartography.py).

El [estilo de rásteres en la escena](../../../terraworkbench_core/scene_raster_style.py) calcula el estirado de color y el sombreado para la [escena 3D integrada](../../guides/es/integrated_3d_scene.md). El [módulo de tubos](../../../terraworkbench_core/scene_tubes.py) construye la malla que rodea la traza de los sondajes. El [módulo de umbrales](../../../terraworkbench_core/scene_levels.py) clasifica las celdas por umbral y el de [profundidad](../../../terraworkbench_core/scene_depth.py) localiza el primer contacto de cada sondaje con el modelo.

## Exploración interactiva y exportaciones

Los archivos históricos fit.npz independientes pueden guardar coordenadas locales distintas del CRS del modelo. La tabla de diagnóstico declara el marco de observación; un marco no declarado se conserva tal como fue registrado y no se publica como capas de puntos georreferenciadas. Para usar una traslación documentada, coloque fit_frame.json junto al ajuste con schema_version 1, source_file, source_sha256, units "m", translation_m [X, Y, Z] y un crs explícito. Se verifica el hash antes de trasladar una copia privada de las coordenadas. No deduzca desplazamientos por la magnitud de los valores. Las capturas de Cottonwood usan la traslación documentada de la demostración original; no se editaron los modelos ni las predicciones.

El visor agrupa los controles en Modelo, Corte, Sección, Color y Datos. Arrastre el separador para redimensionar la sección. Cancelar aparece durante la carga, generación de cortes o comparación. La profundidad muestra modo, valor y metros. Profundidad anterior, Profundidad siguiente y Animar avanzan según el menor espaciado vertical; la animación espera a que termine cada corte y se detiene al cerrar el panel.

Mueva el cursor sobre mapa o sección para leer X, Y, Z del levantamiento y la propiedad almacenada con sus unidades. Las cruces enlazadas proyectan el punto del mapa sobre la sección activa; una polilínea usa el segmento más cercano. Las celdas inactivas o externas indican Sin datos. XZ, YZ y polilínea mantienen la traza A–A' visible. PNG y SVG incluyen ejes y leyenda. CSV conserva u, v, XYZ del levantamiento, identificador de celda y valores de precisión completa; las celdas inactivas mantienen NaN e identificador −1. Exportar corte horizontal GeoTIFF guarda un ráster Float64 sin pérdida con su CRS y lo añade al proyecto.

Color ofrece rampas geofísica, secuencial y divergente, opacidad, histograma por número de celdas y límites de percentiles 2–98 %. La escala logarítmica muestra valores positivos; cero y negativos quedan fuera del rango mostrado. El histograma cuenta celdas, no volumen. Las componentes MVI con signo mantienen límites simétricos. Estos controles afectan solo la presentación; no modifican valores de inversión guardados.

En 3D se pueden activar los planos Este, Norte y Elevación o Profundidad bajo el techo de la malla. Su posición aparece inmediatamente en metros, incluso antes de moverlo. Solo se muestran barras para las capas de modelo y sección visibles. El terreno sombreado tiene más contraste sobre el fondo oscuro. Las vistas planta, norte, este e isométrica y Restablecer cámara recuperan encuadres conocidos. La escala se evalúa en el objetivo de cámara y es aproximada en perspectiva. **Capturar imagen 3D** exporta un PNG que dibuja las capas visibles con la proyección de la cámara activa y las funciones de transferencia de color. Incluye las barras visibles y la escala aproximada en el objetivo de cámara. La geometría original conserva sus coordenadas. Los planos móviles se regeneran al recuperar la escena integrada. Las actualizaciones conservan los proveedores anteriores hasta que terminan los cargadores nativos para cerrar con seguridad los cortes móviles y cambios de representación.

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

## Sondajes, levantamientos y terreno

En **Ver en 3D → Sondajes y contexto** se muestra el estado de cada complemento externo y un enlace a su sitio web o ficha en QGIS. El botón secundario abre el Administrador de complementos de QGIS.

- **OpenLog** ofrece visualización y gestión de sondajes. La edición abierta usa GPL-2.0 o posterior y hay funciones de pago opcionales. Se seleccionan las capas de trazas o intervalos disponibles en QGIS. También se admite abrir un GeoPackage con geometrías Z y seleccionar sus capas. [Sitio web de OpenLog](https://apeiron.technology/openlog/) · [Licencia](https://gitlab.com/geolandia/openlog/openlog-qgis-plugin/-/blob/main/LICENSE)
- **Geoscience** ofrece herramientas de cálculo de trayectorias de sondaje y secciones 2D. En su menú se ejecuta **Desurvey Holes** y se agregan al proyecto las trazas y las salidas de intervalos o puntos con Z. [Ficha de Geoscience](https://plugins.qgis.org/plugins/geoscience/) · [Manual de Geoscience](https://spatialintegration.com/help/geoscience/)

En **Capa del proyecto** se elige una capa de curvas o líneas, puntos o sus variantes multiparte. Se selecciona un **Campo numérico de color** para mostrar una barra propia y se pulsa **Añadir capa**. Con **Color único** se usa un color fijo. Los valores ausentes del campo de color se dibujan con el color del extremo inferior de la escala. Para estaciones o líneas de vuelo ya importadas se utiliza la Z de la geometría o se elige un **Campo de elevación (m)** con la cota absoluta. Para una línea 2D el campo asigna una cota a toda la entidad. Se admiten hasta ocho capas, con 20 000 partes y 100 000 vértices por capa.

En **MDE (banda 1, m)** se elige un ráster de elevación. Se muestrea una malla de hasta 48 × 48 nodos dentro del área del modelo y se omiten las celdas con muestras sin datos. En **Ráster sobre el terreno (banda 1)** se puede elegir otro ráster y declarar sus unidades. El ráster se proyecta sobre el MDE elegido o el terreno registrado en el resultado. Se reproyecta XY al CRS del modelo y se conserva la elevación aportada. Se requieren cotas en metros con Z hacia arriba y una referencia vertical compatible entre las fuentes y el modelo.

![Sondajes, línea de vuelo y MDE sintéticos junto a las isosuperficies de densidad](../../guides/images/contexto-3d-sintetico-es.png)

## Exportación de bloques e isosuperficies

En **Exportar bloques (CSV)** se guardan todas las celdas activas con valor finito para la propiedad vigente, en el orden del modelo. Las siete columnas son **x, y, z, dx, dy, dz, valor**. XYZ corresponde al centro del bloque y las dimensiones son anchos completos. En **Exportar isosuperficies (OBJ)** se guardan los triángulos de las isosuperficies calculadas en la escena, agrupados por nivel. Para habilitar la exportación OBJ se genera primero la representación de isosuperficies.

Cada exportación genera un archivo adjunto, **.csv.json** o **.obj.json**, con el CRS, las unidades, la propiedad, la referencia vertical declarada y los metadatos del formato. Ambas exportaciones usan coordenadas originales con exageración vertical 1×. El JSON también registra la exageración de la vista. En la captura PNG se muestra la exageración aplicada en el visor.

La [guía de la escena 3D integrada](../../guides/es/integrated_3d_scene.md) explica la importación, las vistas, los recortes y la recuperación. La [guía de transecto](../../guides/es/inversion_transect.md#planos-y-cortinas-del-visor-3d) muestra la construcción de cortinas y las exportaciones de sección.
