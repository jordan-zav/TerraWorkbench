# Historial de cambios

## Próxima entrega

- El panel **Flujo de trabajo TerraWorkbench** incorpora **Lámina rápida**. Exporta rásteres de una banda o interpola capas de puntos y líneas por mínima curvatura multinivel. El PNG usa el estilo del producto, el idioma elegido, la orientación automática y la fecha documentada del levantamiento cuando está disponible.
- El visor de inversiones incorpora tres planos de sección independientes, recorte por semiespacios y cortinas verticales sobre trazas dibujadas en el mapa. Se exportan láminas PNG, muestras CSV con metadatos JSON, bloques CSV e isosuperficies OBJ.
- El contexto 3D admite sondajes, estaciones, líneas de vuelo y un modelo digital de elevación con un ráster proyectado sobre su superficie. El selector detecta posibles capas de sondajes y muestra el estado y los enlaces de OpenLog y Geoscience.
- La escena 3D integrada reúne varios modelos y capas bajo una cámara común, con control de visibilidad, umbrales, opacidad y rampas por elemento. Guarda el estado en el proyecto QGIS y exporta PNG con rótulos, escalas de color y leyendas de tamaño.
- La escena incorpora vistas predefinidas y guardadas, caja de recorte XYZ, luz direccional, superficies apiladas con desplazamiento vertical, mapas sobre planos horizontales o verticales, tamaño de puntos según atributo y cintas de falla según buzamiento. La animación exporta órbitas o recorridos de vistas como secuencias PNG o MP4 mediante FFmpeg.
- El importador por arrastre y su asistente reconocen volúmenes, mallas, superficies, rásteres, nubes de puntos y tablas de puntos o bloques. Permiten revisar el formato detectado, la asignación de campos, el CRS, las unidades y la referencia vertical por archivo. Para geometrías compatibles se admite la transformación vertical mediante una cuadrícula local de geoide de PROJ.
- El visor 3D encola los cambios, aplica límites de visualización y ofrece recuperación en modo seguro. El panel permite copiar el diagnóstico de la sesión.
- La documentación se organiza por idioma y tipo de recurso. Se actualizaron los índices, las rutas de los manuales y la referencia de herramientas. El lector de QGIS conserva redirecciones para rutas anteriores y carga en línea las figuras ráster de la documentación.

## 1.4.0 — 2026-12-13

- Los magnetogramas y mapas sin interfaz incorporan marco cartográfico, coordenadas en cuatro lados, flecha de norte, escala y metadatos GeoRamp.
- Los comandos report y sweep exportan HTML interactivo autónomo y guardan ejecuciones independientes para cada valor de un parámetro.
- QGIS mejora las ayudas de trazado y la exportación de informes de flujos de trabajo y figuras desde el visor de perfiles.
- Los estilos de producto siguen la prioridad de los filtros. Bouguer y la anomalía isostática residual usan blue_white_red. El alias isobouguer selecciona el preajuste de anomalía isostática residual.
- Las láminas geofísicas y los magnetogramas comparten rótulos en español, inglés y portugués, orientación automática de página y un diagrama geodésico con convergencia de cuadrícula y declinación magnética opcional. El mapa ancho y su barra de color se centran como conjunto.
- El visor 3D de inversiones en QGIS incorpora un marco graduado, norte de cuadrícula, fondo blanco de publicación y proyección de un ráster sobre el terreno.
- QGIS y TerraWorkbench Desktop construyen, validan y ejecutan grafos acíclicos dirigidos de flujos del núcleo. Las herramientas de grafo de la CLI inspeccionan puertos de operaciones, recetas y ejecuciones guardadas, o compilan un grafo en una receta. El linaje del espacio de trabajo sigue las versiones de canales, los pasos ejecutados y los productos registrados.
- La escena integrada incorpora identificación de elementos, mediciones de distancia y profundidad, líneas de vuelo a la altura del sensor, perfiles apilados, cortes del terreno y una barra de escala.
- La escena exporta un binario glTF (GLB) y un visor HTML interactivo autónomo con nombres de capas localizados y graduaciones legibles. La exportación de puntos a LAS o LAZ conserva el SRC y las elevaciones originales e incluye estaciones de vuelo y centros de celdas activas del modelo.
- Los rásteres RGB y las grillas geofísicas se muestran sobre el terreno, en planos fijos o flotantes, o como superficies 2,5D. Las capas 2D de QGIS admiten elevación nativa y drapeado. La ecualización de histograma y el sombreado mejoran el contraste. La textura del drapeado se muestrea de forma independiente de la malla del terreno.
- La escena descarga Copernicus GLO-30 para el área. El DEM del levantamiento resta la altura radar de la cota GPS, contrasta el resultado con Copernicus e informa la separación del sensor respecto a la superficie. Una grilla local de PROJ convierte alturas elipsoidales WGS 84 a EGM2008. También se puede introducir una ondulación geoidal local conocida.
- Los transectos de inversión conjunta llevan un SRC declarado y recuperan perfiles anteriores. El peso de acoplamiento se muestra en notación científica y la revisión separa el ajuste gravimétrico del resumen conjunto.
- La escena se guarda y reabre sin aumentar repetidamente el XML del proyecto QGIS y libera los diálogos 3D reemplazados al recargar. La interfaz simplificada usa los colores del tema de QGIS y mejora el contraste en temas oscuros.
- TerraWorkbench puede comprobar actualizaciones al iniciar QGIS y muestra las notas de la versión. Las herramientas de sondajes informan de las actualizaciones de OpenLog y Geoscience disponibles en el catálogo de QGIS.
- Los manuales en español, inglés y portugués incluyen capturas verificadas de inversiones, transectos conjuntos y el visor 3D integrado.

[Notas completas de la versión 1.4.0](https://github.com/jordan-zav/TerraWorkbench/blob/v1.4.0/docs/releases/es/1.4.0.md)

## 1.3.3 — 2026-12-08

- QGIS y Desktop admiten el arrastre en cola de .grd, .gdb Geosoft y .twarchive, con detección de copias .twarchive verificadas sin iniciar GX. QGIS admite también .gxf, .xyz de líneas y viewer_manifest.json.
- Añade accesos contextuales en capas de levantamiento para abrir la base o los perfiles y consultar el grafo interactivo de flujo por base y canal.

## 1.3.2 — 2026-12-03

- Se retiraron las páginas obsoletas y se conservaron las redirecciones de los enlaces antiguos en el lector de QGIS. Los manuales en inglés, español y portugués usan las rutas canónicas de sus capítulos.

## 1.3.1 — 2026-12-03

Los nombres de los capítulos corresponden al idioma. El lector de QGIS sigue las rutas nuevas y resuelve los enlaces locales anteriores. Los tutoriales de campo ponen la descarga, el archivo de entrada y la primera operación al inicio. Hydraulic y Toodoggone usan el visor de NRCan/Seequent.

## 1.3.0 — 2026-12-03

Consulta las [notas de la 1.3.0](docs/releases/es/1.3.0.md).

## 1.2.0 — 2026-12-01

- Flujo conectado de espectrometría gamma (control de calidad, tiempo vivo, fondos de aeronave, cósmico y radón, stripping, altura, concentraciones y dosis, razones, nivelación y grilla) según IAEA-TECDOC-1363.
- Gravimetría: marea terrestre calculada (Longman 1959, a 4,6 µGal de ETERNA/HW95), ajuste de red con varias bases y residuos, y Bouguer completa costera y marina.
- Historial de procesamiento portátil dentro de cada GeoTIFF, heredado desde la tabla de origen hasta el último filtro, con visor traducido, registros por ejecución y recarga como receta.
- La inversión de vector magnético regulariza por defecto cada componente por separado; la dirección recuperada coincide con SimPEG.
- La micronivelación propone longitudes de onda según el espaciamiento medido; los nombres de capa respetan el nombre del usuario y listan todos los filtros; sombreado más suave de cerca.
- Validado desde datos de línea con levantamientos públicos de NRCan (Hydraulic, Toodoggone River); correcciones en canales de línea GDB, coordenadas y rechazo de cruces.

- Motor opcional MIRAGE actualizado a 1.4.1.
- Visor de inversiones y perfiles enlazados al mapa: pestañas Modelo/Corte/Sección/Color/Datos, consultas XYZ y propiedad, recorrido de profundidad, comparación de variantes y exportaciones GeoTIFF/PNG/SVG/CSV. Revisión del ajuste registrado con mapas observado/predicho/residual, residuos normalizados, paridad e informe HTML portátil.
- Vista 3D nativa de QGIS para inversiones: isosuperficies acotadas, centros de vóxeles muestreados, flechas MVI, límites de malla, terreno y cortes móviles. Escenas GeoPackage persistentes, tareas cancelables y exageración visual explícita conservan valores y coordenadas canónicos.
- 69 filtros, con susceptibilidad aparente, decorrugación de bandas de vuelo y filtro adaptado para separar fuentes someras/profundas, con hipótesis y límites documentados. DWT direccional y vistas previas complementan la pila de filtros.
- Bases de levantamiento tipo Oasis con 45 herramientas revisadas: importación de secciones XYZ Geosoft, versiones inmutables de canales, formatos/unidades persistentes, operaciones de canal, renumeración/inversión/recorte/remuestreo de líneas, distancia/velocidad proyectada e informes CSV con canal y unidades. El acceso GDB propietario sigue siendo opcional y requiere licencia separada.
- Referencia de 142 herramientas en inglés, español y portugués, guías actualizadas y notebooks ejecutables. La distribución independiente terraworkbench 1.2.0 conserva el import terraworkbench_core, la fachada API estable y la CLI.
- Rampas perceptuales, estado físico de color común 2D/3D y GeoRamp, valores P2–P98 y límites MVI con signo, histograma editable, unidades compactas y opacidad independiente del terreno. Los cambios visuales conservan las matrices originales; se refuerzan cancelación y ciclo de vida 3D.

### Añadidos

Exploración de inversiones con pestañas Modelo/Corte/Sección/Color/Datos, sección
redimensionable, consulta XYZ y propiedad con cruces enlazadas, recorrido de
profundidades y exportaciones GeoTIFF, PNG, SVG y CSV. Rampas integradas, escala
logarítmica positiva, opacidad e histograma con percentiles 2–98 %. La revisión
añade mapas de observado/predicho/residual con escala común, histograma normalizado,
gráfico de paridad e informe HTML portátil. El panel 3D actualiza umbral,
representación, opacidad, exageración, visibilidad y cortes móviles X/Y/Z sobre
el mismo lienzo; incluye vistas predefinidas y captura con escala física.

El perfil de inversión incorpora su traza correspondiente en el mapa. Los lineamientos de MIRAGE usan líneas claras con borde oscuro para facilitar su lectura sobre rásteres. El visor incluye rampas de color integradas y acceso a GeoRamp.

La versión 1.2.0 conecta roles de adquisición, relojes y alturas, QC cartográfico con banderas, correcciones magnéticas encadenadas, calibraciones aceptadas de lag/heading, nivelación y canales de resultados versionados. Añade compensación UAV multisensor, cortes de inversión con revisión guiada del ajuste, Euler/Werner/SPI desde capas, plantillas de mapas, lineamientos con MIRAGE externo opcional, DWT direccional y diagnóstico funcional de dependencias. La distribución independiente es terraworkbench 1.2.0, con import terraworkbench_core, fachada estable terraworkbench_core.api y comando terraworkbench.

El atajo **RTP + Tilt** calcula ambos rásteres con hasta 10 km de datos
disponibles alrededor de la extensión solicitada. Las diferencias centrales
son opcionales para las derivadas horizontales. El filtro Tilt independiente
ofrece ambas convenciones de signo. La nivelación de cruces admite un peso
entre líneas vecinas de vuelos distintos. La interpolación bidireccional acepta un
canal de gradiente transversal medido en nT/m con mezcla fija del 25 % y usa
PCHIP cuando faltan medidas.

Las Propiedades del levantamiento abren con el inventario y calculan a pedido
las métricas de vuelo, el área estimada y el área detallada cancelable.
El tutorial de Search Phase III cubre el flujo de Kemess en inglés, español y portugués.

### Cambios

La fachada estable es terraworkbench_core.api; se permiten adiciones compatibles en 1.x. Retiradas o cambios incompatibles requieren una versión mayor y al menos una versión menor previa con DeprecationWarning. Se explicitan unidades, componentes retiradas con signo y procedencia. La edición de perfiles genera versiones; la tabla no edita celdas originales.

La importación GDB por lotes informa el progreso y admite cancelación. El lector
GX limita la espera y avisa si se necesita iniciar sesión. La interpolación lee el
almacén directamente. La importación de texto detecta el tiempo numérico y
sugiere unidades. El QC de vuelo prepara más rápido los puntos del mapa, incluye
el tiempo y cuenta las banderas por prueba. La comparación de perfiles admite
canales sin unidades declaradas y ofrece un modo de diferencia. Las capas
filtradas llevan en el nombre la grilla de entrada y la cadena de filtros.
La interpolación sugiere una distancia de máscara y el RTP IGRF automático usa la fecha
del levantamiento cuando está disponible.

### Correcciones

Cancelar sigue el estado de las tareas; ejes y valores compactos caben en el visor.
La inspección de residuales también admite fit.npz. La liberación 3D desconecta
callbacks de destrucción antes de cerrar Qt. Los cambios visuales conservan
los valores originales de inversión y las geometrías canónicas XYZ.

El cierre 3D cancela el trabajo pendiente, detiene las llamadas de sincronización del mapa y libera las vistas nativas en el hilo de la interfaz antes del desmontaje del anfitrión.

La instalación de dependencias resuelve contra el anfitrión/perfil activo e instala solo las distribuciones resueltas faltantes, evitando reemplazar DLL cargadas en Windows al añadir inversión tras el stack base.

Se mejoran leyendas QC y resúmenes por línea/sensor, diagnóstico de dependencias y protección de binarios del anfitrión, ejes y precisión del visor y alias/sidecars de unidades. MIRAGE utiliza staging y journal complete/failed/cancelled; la cancelación cooperativa conserva diagnósticos. El journal completo marca un conjunto válido, sin garantizar atomicidad de todo el sistema de archivos.

### Compatibilidad

El plugin declara QGIS 3.44–3.99; solo se ha probado QGIS 3.44.12 en Windows. GeoRamp es un editor de colores QGIS opcional; las rampas integradas funcionan sin él. Las dependencias científicas se diagnostican en el perfil activo preservando Python/Qt/GDAL del anfitrión. Instalar el paquete independiente no instala el plugin ni QGIS. Python >=3.10; NumPy >=1.23,<3; SciPy >=1.12,<2; inversion/lineaments Python >=3.11; MIRAGE NumPy >=1.26.

### Migración

El nombre interno anterior terraworkbench-core/0.1.0 se sustituye por terraworkbench/1.2.0; se mantiene el import terraworkbench_core. Las integraciones nuevas usan la fachada api. Se conservan formatos de workspace y canales originales; las recetas fijan versiones de entrada y hashes de calibraciones aceptadas. Los NPZ antiguos de inversión requieren malla original y CRS declarado antes de convertirse. Se conservan los manifiestos con los modelos. No hay DOI de versión asignado; se mantiene el DOI de concepto.

### Límites

La edición de perfiles publica versiones derivadas; la tabla paginada es una vista previa y no sobrescribe celdas originales. Los canales originales son inmutables. Los trabajos conectados cubren magnetometría y gravimetría, con reducción, nivelación, interpolación y filtros gravimétricos. Radiometría usa herramientas individuales. La 1.3.0 es el objetivo anunciado para worms multialtura conectados en 3D, flujos conectados de radiometría, procesamiento fuera de memoria, QGIS 4 y Android; quedan fuera de la 1.2.0.

La versión 1.2.0 está preparada para publicación con fecha 22 de noviembre de 2026; plugin y distribución independiente usan 1.2.0. Los métodos experimentales conservan sus límites. El DOI de versión 1.2.0 no está asignado; [CITATION.cff](CITATION.cff) conserva el DOI de concepto. Las pruebas y capturas no certifican recuperación geológica. Sigue siendo necesaria la revisión científica independiente de las novedades.

## 1.1.0

Añade marcas de graduación a los ejes del visor de perfiles. Mejora la robustez de la interpolación y avisa cuando la escala de la grilla solicitada no es adecuada para mínima curvatura. Corrige el cálculo de IGRF y tilt. Conserva por defecto el nivel medio en la reducción al polo (RTP), también en la vista previa. Incorpora la vista previa en vivo de la pila de filtros y recomienda GeoRamp para las rampas de color.
