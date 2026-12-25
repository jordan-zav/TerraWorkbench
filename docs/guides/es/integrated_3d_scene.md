# Escena 3D integrada en QGIS

[English](../en/integrated_3d_scene.md) · [Español](integrated_3d_scene.md) · [Português](../pt/integrated_3d_scene.md)

Con la vista nativa abierta, QGIS muestra la escena en vivo. Las figuras identificadas como vista previa se exportaron con TerraWorkbench, que usa la cámara y las capas activas.

1. **Abrir el panel.** En un proyecto QGIS, se define un CRS proyectado en metros y se guarda el proyecto para fijar dónde se almacenarán los datos de escena. Se abre **Ráster → TerraWorkbench → Agregar a la escena 3D…** y se elige un MDE. Se confirma el asistente para abrir el panel. Para volver al estado vacío, se selecciona el nombre del único conjunto en el árbol y se pulsa **Quitar**. Desde ese estado se pueden soltar archivos en el árbol o pulsar **Agregar a la escena**.

   ![Panel tras la primera importación](../assets/integrated_3d/panel-first-es.png)

   *Figura 1. Panel tras la primera importación.*

   ![Panel sin conjuntos y con el destino de arrastre](../assets/integrated_3d/panel-empty-es.png)

   *Figura 2. Panel sin conjuntos y con el destino de arrastre.*

2. **Importar archivos juntos.** Se arrastran al árbol una grilla Surfer o Geosoft (.grd), un MDE GeoTIFF (.tif), un ráster RGB, una malla Wavefront (.obj), una malla y modelo UBC (.msh y .sus) y un CSV con puntos XYZ. El asistente agrupa los pares y muestra la detección y su confianza. Se selecciona cada origen para comprobar su acción y rellenar sus campos. Las grillas geofísicas y los rásteres RGB abren los controles de colocación del mapa. Los MDE aportan cotas a la escena.

   ![Asistente con un modelo UBC y controles de volumen](../assets/integrated_3d/wizard-model-es.png)

   *Figura 3. Asistente con un modelo UBC y controles de volumen.*

   ![Colocación de un GeoTIFF RGB desde el asistente](../assets/integrated_3d/wizard-map-rgb-es.png)

   *Figura 4. Colocación de un GeoTIFF RGB desde el asistente.*

   ![Asignación de campos de puntos XYZ](../assets/integrated_3d/wizard-samples-es.png)

   *Figura 5. Asignación de campos de puntos XYZ.*

   ![Detección de una grilla Surfer](../assets/integrated_3d/wizard-anomaly-es.png)

   *Figura 6. Detección de una grilla Surfer.*

   ![Detección de una malla Wavefront](../assets/integrated_3d/wizard-surface-es.png)

   *Figura 7. Detección de una malla Wavefront.*

3. **Comprobar las coordenadas y las unidades.** Se confirma el CRS horizontal del archivo, el del proyecto o uno explícito. Se declara la referencia vertical de cada origen y se elige m o ft para Z. Las cotas de la escena quedan en metros con Z positiva hacia arriba. Se comprueba la compatibilidad de alturas ortométricas, elipsoidales y profundidades, ya que declarar una referencia no convierte por sí solo un datum. Para puntos y superficies compatibles se puede indicar un CRS de destino compuesto o 3D y utilizar un geoide PROJ local. Se registran por separado las unidades del atributo de color y, cuando corresponda, el tipo de densidad. Para un volumen se elige entre isosuperficies y centros de celda. La exageración inicial se indica al iniciar la escena y ajusta la visualización. Se pulsa **Importar todo** y se comprueba si el panel advierte de referencias mezcladas.

   ![Referencia vertical, unidades Z y exageración inicial](../assets/integrated_3d/wizard-first-es.png)

   *Figura 8. Referencia vertical, unidades Z y exageración inicial.*

4. **Usar el árbol y los menús.** Se expande cada conjunto y se marca la casilla del elemento que se quiere mostrar. Las flechas reordenan la lista que se entrega a QGIS. La posición en profundidad se mantiene. **Agregar** reúne archivos, mapas y cintas de falla. **Vista** controla la cámara, la luz y los recortes. **Estilo** reúne ajustes del elemento, elevación de capas y rótulos de ejes. **Exportar** reúne la vista previa, la animación y el diagnóstico. Algunos comandos se habilitan después de cargar la escena o al seleccionar un tipo de elemento.

   ![Árbol con superficies, volumen, puntos y mapa](../assets/integrated_3d/panel-tree-es.png)

   *Figura 9. Árbol con superficies, volumen, puntos y mapa.*

   ![Menú Agregar](../assets/integrated_3d/menu-add-es.png)

   *Figura 10. Menú Agregar.*

   ![Menú Vista](../assets/integrated_3d/menu-view-es.png)

   *Figura 11. Menú Vista.*

   ![Menú Estilo](../assets/integrated_3d/menu-style-es.png)

   *Figura 12. Menú Estilo.*

   ![Menú Exportar](../assets/integrated_3d/menu-export-es.png)

   *Figura 13. Menú Exportar.*

   ![Vista previa de TerraWorkbench con los archivos importados](../assets/integrated_3d/preview-mixed-es.png)

   *Figura 14. Vista previa de TerraWorkbench con los archivos importados.*

5. **Estilizar y apilar superficies.** Se selecciona la fila de un elemento y se regula **Opacidad (%)**. En **Estilo → Elemento seleccionado…** se revisan los controles de color y material disponibles para ese elemento. Para apilar superficies se importa cada una por separado, se selecciona su fila y se abre **Vista → Desplazamiento Z de superficie…**. Un valor positivo eleva la copia que dibuja la escena. Se ajusta la opacidad de cada superficie para distinguir las que se superponen.

   ![Opacidad del elemento seleccionado](../assets/integrated_3d/panel-opacity-es.png)

   *Figura 15. Opacidad del elemento seleccionado.*

   ![Diálogo de estilo del elemento](../assets/integrated_3d/element-style-es.png)

   *Figura 16. Diálogo de estilo del elemento.*

   ![Desplazamiento de una superficie en metros](../assets/integrated_3d/surface-offset-es.png)

   *Figura 17. Desplazamiento de una superficie en metros.*

   ![Vista previa de TerraWorkbench con superficies apiladas](../assets/integrated_3d/preview-stacked-es.png)

   *Figura 18. Vista previa de TerraWorkbench con superficies apiladas.*

6. **Colocar un mapa en un plano.** Se abre **Agregar → Colocar mapa en un plano…** y se selecciona **Desde archivo…** o una capa del proyecto. Para un plano horizontal se comprueba la extensión y se fija su cota. Para un plano vertical se definen los dos extremos XY de la traza y las cotas inferior y superior. Un archivo georreferenciado aporta la extensión inicial. También se puede elegir el modo de drapeado sobre un MDE o una superficie de la escena. Los mapas RGB conservan los colores muestreados y una grilla escalar usa una rampa numérica.

   ![Archivo RGB colocado en un plano horizontal](../assets/integrated_3d/map-file-es.png)

   *Figura 19. Archivo RGB colocado en un plano horizontal.*

   ![Capa del proyecto colocada en un plano vertical](../assets/integrated_3d/map-layer-es.png)

   *Figura 20. Capa del proyecto colocada en un plano vertical.*

   ![Vista previa de TerraWorkbench con un mapa horizontal y otro vertical](../assets/integrated_3d/preview-planes-es.png)

   *Figura 21. Vista previa de TerraWorkbench con un mapa horizontal y otro vertical.*

7. **Elevar capas 2D.** Se abre **Estilo → Elevación de la capa…** y se elige una capa del proyecto. Para un ráster se puede fijar una cota y un desplazamiento, desplazar los valores de elevación de un MDE o drapear un mapa sobre un MDE distinto con cobertura común. En el modo de desplazamiento, el MDE se convierte en terreno del proyecto. Para un vector 2D se puede elegir **Absoluta**, **Relativa al terreno** o **Sobre el terreno**. Se indica un campo o expresión de Z cuando la geometría necesita una cota por entidad y se revisa la capa 3D derivada en el proyecto. Los modos de terreno permiten elegir el MDE del proyecto.

   ![Cota fija de un ráster](../assets/integrated_3d/elevation-fixed-es.png)

   *Figura 22. Cota fija de un ráster.*

   ![Desplazamiento aplicado a las muestras del MDE](../assets/integrated_3d/elevation-offset-es.png)

   *Figura 23. Desplazamiento aplicado a las muestras del MDE.*

   ![Cota de un vector desde un campo](../assets/integrated_3d/elevation-field-es.png)

   *Figura 24. Cota de un vector desde un campo.*

   ![Ráster drapeado sobre un MDE](../assets/integrated_3d/elevation-drape-es.png)

   *Figura 25. Ráster drapeado sobre un MDE.*

   ![Vista previa de TerraWorkbench de las copias ráster elevadas](../assets/integrated_3d/preview-elevation-es.png)

   *Figura 26. Vista previa de TerraWorkbench de las copias ráster elevadas.*

8. **Orientar, recortar e iluminar.** En **Vista** se elige **Planta**, **Perfil N–S**, **Perfil E–O** u **Oblicua**. **Guardar o reemplazar vista…** conserva el encuadre con un nombre. En **Extensión de caja de recorte…** se fijan los mínimos y máximos X, Y y Z del modelo antes de exagerar la Z. Se puede combinar la caja con planos de recorte de una inversión. En **Luz principal…** se ajustan el azimut horario desde el norte, la altura angular y la intensidad. La luz sombrea el terreno, los tubos de sondajes y las imágenes exportadas con relieve. En la ventana 3D los cuerpos del modelo conservan el color exacto de la leyenda.

   ![Vista previa de TerraWorkbench en planta](../assets/integrated_3d/view-plan-es.png)

   *Figura 27. Vista previa de TerraWorkbench en planta.*

   ![Vista previa de TerraWorkbench en perfil N–S](../assets/integrated_3d/view-ns-es.png)

   *Figura 28. Vista previa de TerraWorkbench en perfil N–S.*

   ![Vista previa de TerraWorkbench en perfil E–O](../assets/integrated_3d/view-ew-es.png)

   *Figura 29. Vista previa de TerraWorkbench en perfil E–O.*

   ![Vista previa de TerraWorkbench en oblicua](../assets/integrated_3d/view-oblique-es.png)

   *Figura 30. Vista previa de TerraWorkbench en oblicua.*

   ![Nombre de un encuadre](../assets/integrated_3d/view-save-es.png)

   *Figura 31. Nombre de un encuadre.*

   ![Límites de la caja en coordenadas del modelo](../assets/integrated_3d/clip-box-es.png)

   *Figura 32. Límites de la caja en coordenadas del modelo.*

   ![Vista previa de TerraWorkbench con el límite oeste aplicado](../assets/integrated_3d/preview-clip-es.png)

   *Figura 33. Vista previa de TerraWorkbench con el límite oeste aplicado.*

   ![Ajustes de la luz principal](../assets/integrated_3d/main-light-es.png)

   *Figura 34. Ajustes de la luz principal.*

9. **Crear cintas de falla y escalar puntos.** Se carga una capa de líneas en QGIS. En **Agregar → Crear cinta de falla…** se elige la traza y se indican buzamiento, dirección horaria desde el norte y profundidad vertical. Para una traza 2D se suministra además su cota inicial. Después se selecciona un elemento de puntos y se abre **Vista → Escalar puntos por atributo…**. Se elige un campo numérico y dos tamaños en metros. Se distribuyen cinco clases entre ambos tamaños. Los valores ausentes y los campos constantes usan el menor.

   ![Selección de la traza](../assets/integrated_3d/fault-source-es.png)

   *Figura 35. Selección de la traza.*

   ![Geometría de la cinta de falla](../assets/integrated_3d/fault-geometry-es.png)

   *Figura 36. Geometría de la cinta de falla.*

   ![Atributo para el tamaño](../assets/integrated_3d/point-attribute-es.png)

   *Figura 37. Atributo para el tamaño.*

   ![Tamaños extremos de los puntos](../assets/integrated_3d/point-sizes-es.png)

   *Figura 38. Tamaños extremos de los puntos.*

   ![Vista previa de TerraWorkbench de una cinta y puntos escalados](../assets/integrated_3d/preview-structures-es.png)

   *Figura 39. Vista previa de TerraWorkbench de una cinta y puntos escalados.*

   **Mostrar los sondajes como tubos.** Se selecciona en el árbol una capa de sondajes con líneas y se abre **Estilo → Elemento seleccionado…**. En **Radio del tubo (m)** se escribe el radio y con cero se recuperan las líneas. **Colorear tubos por** ofrece los atributos numéricos de la capa y **Etiqueta del pozo** escribe el nombre junto a la boca de cada sondaje en la vista previa y en las imágenes. Los tramos sin dato quedan en gris. El radio se mide en horizontal y la sección se mantiene circular al exagerar la Z. Las coordenadas y los valores guardados se conservan.

   ![Opciones de los tubos de sondajes](../assets/integrated_3d/tube-options-es.png)

   *Figura 40. Radio, atributo de color y etiqueta de los sondajes.*

   **Mostrar varios umbrales en el modelo.** Se selecciona en el árbol el elemento del modelo y se abre **Estilo → Elemento seleccionado… → Umbrales, colores y opacidad…**. Cada fila contiene un umbral, su color y su opacidad, hasta ocho. En **Cajas de celdas** y **Vóxeles** la fila abarca los valores desde su umbral hasta el siguiente. En **Isosuperficies** corresponde a una superficie. **Color de la escala** toma el color de la barra. Un umbral menor que el usado al crear la escena vuelve a construir la geometría y conserva los estilos. Los valores del modelo se mantienen.

   ![Umbrales con color y opacidad propios](../assets/integrated_3d/levels-options-es.png)

   *Figura 41. Umbrales con color y opacidad propios.*

10. **Abrir un resultado de inversión y trazar secciones.** En el **Visor de inversiones** se abre un resultado guardado. En **Ver en 3D** se eligen la propiedad, la representación y los umbrales y se pulsa **Añadir a la escena 3D integrada**. El modelo debe compartir el CRS proyectado de la escena y una referencia vertical compatible. Se selecciona la inversión y se activan secciones por Este, Norte o elevación. Los deslizadores mueven los planos. Se puede mantener el volumen completo o recortar uno de los lados. En **Dibujar cortina en mapa QGIS** se marcan vértices en el mapa y se termina con clic derecho. Se puede abrir la lámina o exportar la sección como CSV o PNG.

   [Guía de inversión por profundidad](depth_inversion.md) · [Guía de transecta de inversión](inversion_transect.md) · [Capítulo del visor de inversiones](../../manuals/es/29_visor_inversiones.md) · [Inversión de campos potenciales](../../manuals/es/15_inversion_potencial.md) · [Inversión MVI conjunta](../../manuals/es/16_mvi_conjunta.md)

   ![Controles de secciones de volumen y cortina](../assets/integrated_3d/sections-es.png)

   *Figura 42. Controles de secciones de volumen y cortina.*

   ![Vista previa de TerraWorkbench con las secciones de la inversión](../assets/integrated_3d/preview-sections-es.png)

   *Figura 43. Vista previa de TerraWorkbench con las secciones de la inversión.*

11. **Preparar sondajes.** Se suelta el juego de CSV de bocas, trayectorias y ensayes o intervalos. Se revisan las tres pestañas, los campos obligatorios y la referencia de elevación de la boca o profundidad a lo largo del sondaje. Al pulsar **Importar todo**, el diálogo de OpenLog ofrece el mapeo y enlaces al complemento o a su importador si está activo. **Sondajes y contexto**, desde **Ver en 3D**, también muestra la disponibilidad de OpenLog y Geoscience y el acceso al gestor de complementos. Geoscience permite calcular trayectorias. Cuando las capas resultantes ya están en el proyecto, se añaden como contexto con Z o con un campo de cota absoluta para líneas y puntos 2D.

   ![Campos de la boca del sondaje](../assets/integrated_3d/wizard-collar-es.png)

   *Figura 44. Campos de la boca del sondaje.*

   ![Campos de la trayectoria](../assets/integrated_3d/wizard-survey-es.png)

   *Figura 45. Campos de la trayectoria.*

   ![Campos de los intervalos](../assets/integrated_3d/wizard-intervals-es.png)

   *Figura 46. Campos de los intervalos.*

   ![Mapeo y acceso a la instalación de OpenLog](../assets/integrated_3d/openlog-offer-es.png)

   *Figura 47. Mapeo y acceso a la instalación de OpenLog.*

   ![Disponibilidad de OpenLog y Geoscience](../assets/integrated_3d/drillhole-plugins-es.png)

   *Figura 48. Disponibilidad de OpenLog y Geoscience.*

12. **Publicar, guardar y recuperar.** Se pulsa **Agregar al proyecto 3D** para usar las capas persistentes en vistas nativas de QGIS. Si se aplica un tema de mapa fijo, se incluye el grupo **Capas de la escena 3D integrada** en ese tema. Con **Vista → Usar escala Z del proyecto** se adopta la escala personalizada de otra vista 3D. Si se importaron archivos con una escala distinta, se vuelven a importar con el nuevo factor. Al guardar el proyecto se conservan los ajustes de escena. Se mantienen juntos el proyecto, sus GeoPackage y los archivos de resultados. Después de una interrupción se puede aceptar la recuperación en modo seguro, que reduce el detalle y desactiva el drapeado de terreno y las nubes de puntos. **Exportar → Copiar diagnóstico 3D** copia el registro al portapapeles.

   ![Escala Z personalizada de una vista QGIS](../assets/integrated_3d/project-scale-es.png)

   *Figura 49. Escala Z personalizada de una vista QGIS.*

   ![Confirmación tras agregar las capas al proyecto](../assets/integrated_3d/project-published-es.png)

   *Figura 50. Confirmación tras agregar las capas al proyecto.*

   ![Aviso de recuperación de una sesión interrumpida](../assets/integrated_3d/safe-mode-es.png)

   *Figura 51. Aviso de recuperación de una sesión interrumpida.*

   ![Panel restaurado en modo seguro](../assets/integrated_3d/safe-restored-es.png)

   *Figura 52. Panel restaurado en modo seguro.*

   ![Confirmación de copia del diagnóstico](../assets/integrated_3d/diagnostics-confirmation-es.png)

   *Figura 53. Confirmación de copia del diagnóstico.*

13. **Exportar una imagen y una animación.** En **Exportar → Exportar imagen (PNG)…** se escriben el ancho y el alto en centímetros o pulgadas y la resolución en DPI. El cuadro calcula los píxeles y la altura del texto menor en puntos, y avisa si resultará difícil de leer. **Tamaño de textos y líneas** los amplía o reduce sin cambiar el tamaño de la imagen. El fondo puede ser el de la escena, blanco o transparente. Las casillas muestran u ocultan el título, las leyendas y la caja con los ejes y la flecha norte.

   La imagen se dibuja con el motor 3D de QGIS a la resolución pedida, con la cámara, los recortes, las opacidades y la luz de la escena. **Relieve con la luz principal** da volumen a los cuerpos y modifica su tono. Al desmarcarla, el color coincide con la leyenda. **Sombras proyectadas** y **Oclusión ambiental** son opcionales. En un equipo sin OpenGL se usa un dibujo simplificado, que ordena las piezas por su distancia a la cámara y puede fallar donde se cruzan superficies translúcidas.

   ![Opciones de la imagen](../assets/integrated_3d/image-options-es.png)

   *Figura 54. Tamaño, resolución y contenido de la imagen.*

   ![Imagen exportada del modelo de Lightning Creek con sondajes sintéticos](../assets/integrated_3d/export-scene-es.png)

   *Figura 55. Imagen exportada del modelo de amplitud MVI de Lightning Creek con cinco sondajes sintéticos.*

   **Comparar umbrales o modelos.** En **Exportar → Exportar comparación (PNG)…** se eligen de dos a cuatro umbrales de un modelo o de dos a cuatro modelos visibles con las mismas unidades. Todas las vistas usan la cámara actual, los recortes y una sola escala de color. Después se fijan el tamaño y la resolución como en una imagen simple. Para un modelo importado, los umbrales deben estar dentro de los valores guardados en la escena.

   ![Tres umbrales con la misma cámara y escala de color](../assets/integrated_3d/compare-scene-es.png)

   *Figura 56. Tres umbrales del modelo de Lightning Creek con sondajes sintéticos.*

   **Generar imágenes desde un script.** Las funciones scene_image y comparison_image crean las mismas figuras desde la consola de Python de QGIS, sin abrir la ventana 3D. Reciben el NPZ de una inversión y solo leen los datos de entrada. La cámara, los umbrales, el recorte y el tamaño quedan escritos en el script, de modo que la figura se puede repetir.

   ~~~python
   from pathlib import Path
   from qgis.core import QgsProject
   from TerraWorkbench.qgis_plugin.scene_script import comparison_image, scene_image

   carpeta = Path(QgsProject.instance().homePath())
   modelo = carpeta / "inversion_model.npz"
   camara = {"heading": 32, "pitch": 66, "distance": 4000}
   scene_image(carpeta / "figura.png", modelo, property="amplitude", representation="blocks",
               thresholds=[{"threshold": 0.12, "color": "#2a9d8f", "opacity": 0.12},
                           {"threshold": 0.19, "color": "#d7263d"}],
               drillholes=carpeta / "sondajes.gpkg", hole_radius=20, hole_label="hole_id",
               depth_threshold=0.19, camera=camara, size=(16, 10.5), dpi=300)
   comparison_image(carpeta / "comparacion.png", modelo, property="amplitude", representation="blocks",
                    thresholds=[0.12, 0.15, 0.19], camera=camara)
   ~~~

   pitch se mide en grados desde la vertical, con cero para la vista en planta. distance se expresa en metros. La ayuda de Python de scene_image describe todas las opciones, entre ellas clip_box, exaggeration, terrain y las de la imagen. Los archivos existentes se conservan salvo que se indique overwrite=True.

   En **Exportar animación…** se selecciona una órbita o un recorrido por las vistas guardadas en su orden de guardado. El recorrido está disponible a partir de dos vistas y utiliza hasta ocho. Se elige una carpeta de destino y el visor crea una subcarpeta con los fotogramas PNG. Si se detecta FFmpeg, se ofrece generar también MP4 a 12 fotogramas por segundo.

   ![Selección del recorrido en el exportador](../assets/integrated_3d/animation-dialog-es.png)

   *Figura 57. Selección del recorrido en el exportador.*

   ![Fotograma PNG exportado por TerraWorkbench](../assets/integrated_3d/animation-frame-es.png)

   *Figura 58. Fotograma PNG exportado por TerraWorkbench.*

## Grillas geofísicas y DEM del área

1. **Comprobar la detección.** Se arrastra una grilla TMI, RTP, Bouguer, Ángulo Tilt o un GeoTIFF de una banda. El asistente usa el nombre de la capa o del archivo y las unidades disponibles para distinguir los datos de elevación. Se confirma la acción **Mapa de color**. Si hay un DEM, se propone **Drapear sobre terreno**. Si falta, se propone **Cota fija** y se ofrece **Obtener DEM del área…**.

   ![Grilla TMI detectada como mapa de color](../assets/integrated_3d/grid-wizard-es.png)

   *Figura 59. TMI sintética detectada como mapa en el asistente de QGIS.*

2. **Ajustar el color y el sombreado.** Se selecciona el DEM y se elige el estirado **Lineal**, **Percentiles 2–98** o **Ecualización de histograma**. La ecualización se propone para grillas magnéticas. Se conserva la rampa de la capa cuando está disponible. Para iluminar el mapa se elige la elevación del terreno o los valores de la grilla y se ajustan el azimut, la altura de la luz y la intensidad. El sombreado de la grilla realza sus variaciones. Puede usarse también a cota fija. La leyenda muestra las unidades y el estirado. Las exportaciones PNG, HTML y GLB conservan los colores y el sombreado.

   ![Controles de ecualización y sombreado de la grilla](../assets/integrated_3d/grid-shading-es.png)

   *Figura 60. Ecualización de histograma y luz desde el noroeste configuradas en el asistente.*

   ![Grilla TMI drapeada con sombreado](../assets/integrated_3d/grid-draped-es.png)

   *Figura 61. Vista previa de TerraWorkbench con la TMI drapeada sobre el DEM sintético.*

   En drapeados de más de 256 celdas (grillas normales de levantamiento) se genera una textura con el estirado y el sombreado seleccionados. Conserva la resolución de la grilla hasta 2.048 píxeles en el lado mayor. El ajuste de resolución de la malla controla la geometría del terreno. La vista nativa recorta las zonas sin datos con una máscara de hasta 256 píxeles en el lado mayor. La vista previa, el GLB y el HTML conservan la transparencia del PNG. Se conserva el PNG junto al GeoPackage para reabrir la escena.

   ![Comparación entre color por celda y textura raster](../assets/integrated_3d/drape-comparison-es.png)

   *Figura 62. Vistas previas de TerraWorkbench de la misma grilla de 1000 × 1000. Arriba se muestra el color por celda y abajo la textura sobre la malla. La vista 3D nativa se muestra en vivo en QGIS.*

3. **Representar una altura de vuelo.** En el árbol se selecciona el mapa y se abre **Estilo → Elemento seleccionado…**. Se elige **Flotar sobre el terreno** y se introduce la altura en metros sobre el DEM, por ejemplo 140 m. La separación sigue el terreno. El mismo modo está disponible para mapas RGB.

   ![Grilla a 140 m sobre el terreno](../assets/integrated_3d/grid-floating-es.png)

   *Figura 63. Vista previa de TerraWorkbench con la grilla a 140 m sobre el DEM.*

4. **Explorar el relieve 2.5D.** En el mismo diálogo se selecciona **Relieve 2.5D** y se indica su exageración. Z representa los valores de la grilla escalados alrededor de la cota de referencia. Para una interpretación con elevaciones físicas se usa el modo drapeado, flotante o a cota fija.

   ![Ajuste de la exageración del relieve 2.5D](../assets/integrated_3d/grid-relief-dialog-es.png)

   *Figura 64. Control de exageración y aviso sobre el significado de Z.*

   ![Relieve 2.5D de los valores magnéticos](../assets/integrated_3d/grid-relief-es.png)

   *Figura 65. Vista previa de TerraWorkbench del relieve generado con los valores TMI.*

5. **Obtener el DEM del área.** Se abre **Agregar → Obtener DEM del área…** y se revisa la extensión con margen. También se puede iniciar desde el asistente del mapa. QGIS descarga el recorte de Copernicus GLO-30 por HTTPS, lo guarda en la carpeta de trabajo o en la caché del perfil y lo incorpora a la escena. Se puede cancelar desde el progreso. El modelo de superficie tiene una resolución aproximada de 30 m y alturas ortométricas referidas al geoide EGM2008, cercano al nivel medio del mar. Las alturas elipsoidales de GPS requieren una referencia vertical compatible antes de compararse con el DEM. Se comprueban el resultado y la atribución. [Licencia y atribución de Copernicus](../../legal/THIRD_PARTY_LICENSES.md#copernicus-dem-glo-30-public).

   ![Confirmación de la extensión y atribución del DEM](../assets/integrated_3d/dem-area-dialog-es.png)

   *Figura 66. Revisión de la extensión con margen y la referencia vertical antes de descargar.*

   ![DEM Copernicus incorporado a la escena](../assets/integrated_3d/dem-area-result-es.png)

   *Figura 67. Vista previa de TerraWorkbench del DEM Copernicus recortado para una extensión inferior a 10 km².*

## Compartir la escena

1. **Preparar los elementos visibles.** Se marcan en el árbol las capas que se desea compartir y se revisan los recortes, las cotas y los colores. La exportación usa la geometría que dibuja la escena. El GLB y el HTML incorporan el PNG del drapeado y sus coordenadas de textura.

   ![Vista previa de TerraWorkbench antes de compartir](../assets/integrated_3d/web-export-preview-es.png)

   *Figura 68. Vista previa de TerraWorkbench antes de compartir. La escena nativa se ve en vivo en QGIS.*

2. **Guardar un visor web.** Se elige **Exportar → Exportar escena web (HTML)…** y se guarda el archivo. La tarea muestra el progreso y se puede cancelar desde el gestor de tareas de QGIS. Cuando el tamaño lo exige, se muestrean triángulos, segmentos y puntos y se muestra un aviso. El límite de tamaño es 50 MB. El panel también avisa si se omite una nube LAS/LAZ nativa.

   ![Menú Exportar con las acciones HTML y glTF](../assets/integrated_3d/web-export-menu-es.png)

   *Figura 69. Acciones HTML y glTF en el menú Exportar.*

3. **Abrir el HTML.** Se comparte un único archivo y se abre localmente en un navegador con WebGL 2. Se arrastra para rotar y se usa la rueda para acercar o alejar. Se arrastra con Mayús o con el botón derecho para desplazar. Las casillas controlan las capas y sus leyendas. Los ejes muestran coordenadas del CRS y la flecha indica el norte de cuadrícula. El control de exageración vertical cambia la escala visual de las elevaciones.

   ![Visor local con modelo 3D, ejes, norte y leyendas](../assets/integrated_3d/web-export-browser-es.png)

   *Figura 70. HTML autónomo abierto desde disco, con exageración vertical de 1,5×.*

4. **Intercambiar el modelo.** Se elige **Exportar → Exportar glTF (.glb)…** para abrir la geometría en una aplicación compatible con glTF 2.0. Los metadatos de la escena en extras conservan el CRS horizontal, las unidades en metros, el origen Este/Norte/elevación y la exageración. Cada capa conserva su leyenda disponible y su pivote vertical. Los vértices locales anteriores a la transformación del nodo corresponden a Este, arriba y sur. Para recuperar la posición de escena en metros se suman las componentes X e Y de glTF al Este y a la elevación del origen, y se resta Z al Norte del origen. La escala del nodo conserva la exageración visible.

   ![Diálogo de guardado de la escena glTF](../assets/integrated_3d/web-export-save-es.png)

   *Figura 71. Selección del archivo glTF binario.*

5. **Guardar una nube de puntos.** Se muestran en el árbol las capas de puntos, las muestras, las estaciones de vuelo o los modelos de interés. En **Exportar → Exportar puntos (LAS/LAZ)…** se elige el destino. El archivo LAS 1.4 registra el CRS de la escena en la cabecera y conserva las cotas originales. Los modelos aportan un punto por centro de celda activa. El campo adicional Value guarda el valor y HasValue indica si existe. SourceId identifica la capa dentro del archivo y SourceType indica puntos (1), estaciones de vuelo (2) o celdas (3). Se requiere PDAL. Si PDAL carece de compresión LAZ, se genera LAS.

   ![Comando para exportar puntos desde la escena](../assets/integrated_3d/point-export-es.png)

   *Figura 72. Comando LAS/LAZ del menú Exportar.*

## Interpretar la escena

1. **Identificar elementos.** En **Interpretar → Identificar** se selecciona un elemento visible de la ventana 3D de QGIS. En **Interpretar → Abrir vista previa…** se usa **Identificar** sobre la imagen. El panel permite copiar X, Y y Z en el CRS de la escena, con Z en metros y sin exageración. Se muestra el valor y las unidades disponibles. Para una isosuperficie se consulta la celda activa que contiene el punto, cuando existe. En un intervalo de sondaje se muestran los campos originales, incluidos el identificador y las profundidades de inicio y fin cuando están presentes. Se pulsa Esc o **Terminar consulta** para salir del modo de consulta de la ventana nativa.

   ![Consulta de una estación de vuelo](../assets/integrated_3d/interpret-identify-es.png)

   *Figura 73. Consulta de TMI en la vista previa de TerraWorkbench. La vista 3D nativa se ve en vivo en QGIS.*

2. **Medir distancias y profundidad.** En **Medir distancia** se señalan dos elementos. Se obtiene la distancia espacial, la distancia horizontal y el desnivel, positivo cuando el segundo punto está más alto. En **Profundidad bajo terreno** se selecciona un punto para calcular la cota del terreno menos la cota del punto. El panel muestra la altura sobre el terreno o la profundidad por debajo. Donde falta cobertura, la medida no está disponible. El terreno original sigue disponible para la medida después del recorte. Se pulsa **Actualizar vista** para adoptar la cámara actual en la vista previa. La barra de escala de la vista previa y del PNG se evalúa en el centro de la vista. En el HTML se actualiza con el zoom. Ambos formatos muestran las leyendas de los elementos visibles.

   ![Medición de distancia 3D](../assets/integrated_3d/interpret-measure-es.png)

   *Figura 74. Distancia, proyección horizontal y desnivel en la vista previa de TerraWorkbench. La vista 3D nativa se ve en vivo en QGIS.*

   ![Medición de profundidad bajo el terreno](../assets/integrated_3d/interpret-depth-es.png)

   *Figura 75. Diferencia de cotas respecto del terreno en la vista previa de TerraWorkbench. La vista 3D nativa se ve en vivo en QGIS.*

3. **Medir la profundidad a un umbral.** En **Interpretar → Profundidad a un umbral…** se eligen los sondajes, el modelo y el umbral y se pulsa **Calcular**. La tabla muestra, para cada sondaje, el primer punto bajo la boca donde la traza entra en una celda que alcanza el umbral. Indica la profundidad a lo largo del sondaje, la profundidad vertical, la cota y el alto de esa celda. Los sondajes sin contacto aparecen como **No alcanza**. **Agregar a la escena** coloca un marcador rotulado en cada contacto y uno gris al final de los sondajes que no alcanzan el umbral. El contacto cae en una cara de celda, por lo que la profundidad no puede ser más precisa que el alto de la celda. El rótulo se mantiene cuando el cuerpo oculta el marcador.

   ![Bloques por umbral y profundidad al primer contacto](../assets/integrated_3d/levels-scene-es.png)

   *Figura 76. Amplitud MVI de Lightning Creek con tres umbrales y profundidad a 0.19 SI en cinco sondajes sintéticos.*

4. **Configurar el vuelo.** En **Interpretar → Datos de vuelo y perfiles…** se selecciona una capa de puntos o líneas del proyecto. Se elige una cota absoluta por campo o por geometría Z, o se suma el altímetro radar en metros al MDE. Se indica la referencia vertical del campo absoluto o del MDE externo. Al usar terreno de la escena con radar se hereda su referencia. Si se combinan referencias elipsoidales y ortométricas, el panel muestra un aviso. Se elige el campo de color y, si corresponde, se dibujan postes hasta el terreno donde hay cobertura.

   ![Configuración de alturas y perfiles de vuelo](../assets/integrated_3d/interpret-flight-settings-es.png)

   *Figura 77. Altura del sensor, postes y perfil por TMI.*

5. **Dibujar perfiles apilados.** En el mismo diálogo se selecciona **Cortina vertical** o **Curva desplazada**. Para puntos se eligen el ID de línea y el orden de las estaciones. Para líneas se usa el orden de sus vértices y el valor de cada elemento. La línea base sigue la cota del sensor. El desplazamiento vertical es el valor menos la referencia, dividido por las unidades del campo por metro. Se ajustan el intervalo de muestreo y el máximo de perfiles. **Agregar a la escena** inicia una tarea cancelable desde el gestor de tareas de QGIS. Sensor, postes, perfiles y línea base se pueden mostrar por separado en el árbol.

   ![Cortinas apiladas con TMI y postes](../assets/integrated_3d/interpret-flight-profiles-es.png)

   *Figura 78. Perfiles de TMI y postes en la vista previa de TerraWorkbench. La vista 3D nativa se ve en vivo en QGIS.*

6. **Cortar el terreno.** En **Interpretar → Corte del terreno…** se elige una caja solo para el terreno o un plano vertical norte–sur, este–oeste o por dos puntos XY. El plano conserva el lado izquierdo al mirar del primer punto al segundo. **Invertir corte del terreno** cambia el lado del plano. **Restaurar terreno** retira el corte. Se mantiene la geometría de la inversión, la configuración de la caja general y la opacidad aplicada a las capas.

   ![Corte del terreno con exposición de la inversión](../assets/integrated_3d/interpret-terrain-cut-es.png)

   *Figura 79. Corte del terreno en la vista previa de TerraWorkbench. La vista 3D nativa se ve en vivo en QGIS.*

## DEM del levantamiento y control Copernicus

1. En **Agregar → DEM del levantamiento y control Copernicus…** se selecciona una capa de puntos o líneas o una base de levantamientos. Se confirman los campos en metros: GPS menos radar o láser, DTM del contratista o cota de estación terrestre. En una entidad lineal, el campo se aplica a todos sus vértices. Para muestras con alturas variables se usan puntos con identificador de línea y orden.

2. Se declara la referencia vertical. Copernicus GLO-30 usa EGM2008. Al seleccionar **Elipsoide WGS 84**, el asistente comprueba si PROJ encuentra la grilla local. Con la grilla disponible, se aplica la transformación de EPSG:4979 al CRS compuesto EPSG:4326 + EPSG:3855. Si falta, se confirma la descarga cancelable de 80,6 MB al directorio de usuario de PROJ. Sin conexión se puede introducir una ondulación local conocida N, con H = h − N. La conversión requiere una de esas dos fuentes.

   ![Asistente con la grilla EGM2008 local detectada](../assets/integrated_3d/grid-detected-es.png)

   *Figura 80. Grilla EGM2008 local detectada al declarar alturas elipsoidales.*

   ![Confirmación de descarga de la grilla EGM2008](../assets/integrated_3d/grid-offer-es.png)

   *Figura 81. Tamaño y destino antes de iniciar la descarga.*

   Se obtiene el recorte con **Obtener DEM del área…**. Se ajustan el tamaño de celda, la distancia de la máscara y el filtro local de picos. IDW interpola las cotas válidas.

   ![Radar sintético y ondulación de geoide conocida de 28 m.](../assets/integrated_3d/survey-dem-wizard-es.png)

   *Figura 82. Radar sintético y ondulación de geoide conocida de 28 m.*

3. El mapa representa DEM del levantamiento menos Copernicus. El informe guardado con los GeoTIFF presenta media, mediana, desviación estándar, P5, P95, cobertura y picos descartados. Un desplazamiento casi constante amerita revisar datum y calibración. Las diferencias positivas en bosque pueden reflejar el dosel. Se comprueban vegetación y registros de vuelo. El radar puede producir ruido sobre agua y pendientes fuertes. La fusión opcional exige al menos 80 % de cobertura, diez celdas comparables y ambos percentiles dentro de la tolerancia. El DEM derivado combina el levantamiento cerca de las líneas con Copernicus entre ellas.

   ![Mapa de diferencias en QGIS. El rojo indica cotas mayores en el DEM del levantamiento.](../assets/integrated_3d/survey-dem-difference-es.png)

   *Figura 83. Mapa de diferencias en QGIS. El rojo indica cotas mayores en el DEM del levantamiento.*

   ![Informe con estadísticas del ejemplo sintético, un pico descartado y señal del dosel.](../assets/integrated_3d/survey-dem-report-es.png)

   *Figura 84. Informe con estadísticas del ejemplo sintético, un pico descartado y señal del dosel.*

4. En **Solo sensor: altura libre** se resta la superficie Copernicus de la altura GPS convertida a EGM2008. El CSV contiene clearance_m y en una base se publica un canal alineado con sus filas. El color de cada segmento usa la menor altura libre de sus extremos. El informe identifica los mínimos y los tramos muestreados bajo el umbral. La altura libre se refiere a la superficie Copernicus en las estaciones observadas y no sustituye una comprobación operativa de seguridad de vuelo.

   ![Informe de altura libre con un tramo por debajo de 50 m.](../assets/integrated_3d/survey-dem-clearance-es.png)

   *Figura 85. Informe de altura libre con un tramo por debajo de 50 m.*

## Formatos y límites de visualización

- El asistente también admite volúmenes GOCAD Voxet, NetCDF 3D y NPZ de inversión. VTK requiere un lector compatible. Geosoft Voxel usa el entorno GX de Seequent. Se conserva el binario junto a la cabecera Voxet. Para mallas, se admiten TSurf y, con meshio, PLY y STL.
- Se pueden importar puntos y líneas vectoriales con Z, nubes LAS/LAZ mediante PDAL y tablas CSV/TXT de bloques con X, Y, Z, DX, DY, DZ y valor. El recorte de una nube requiere un proveedor con filtros por coordenadas.
- La susceptibilidad en cgs se multiplica por 4π para pasar a SI. Se distingue la densidad absoluta del contraste de densidad.
- Los límites normales de la escena son 32 capas y 60 000 triángulos por capa. **Vista → Límites avanzados** permite duplicarlos. El modo seguro admite 12 capas y 12 000 triángulos por capa. Si el asistente advierte sobre un volumen grande, se puede aceptar una visualización con detalle reducido o cancelar la importación.
- Los registros de sesión se guardan en la carpeta terraworkbench/scene3d del perfil QGIS. Si se va a abrir una vista previa de Qgis2threejs, primero se cierran las vistas 3D de QGIS.

[Solución de problemas · Las capas 3D no aparecen](troubleshooting.md#las-capas-3d-no-aparecen)
