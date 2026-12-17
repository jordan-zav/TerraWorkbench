# 31. Lineamientos con el motor MIRAGE instalado

[← README](README.md)

[English](../en/31_lineaments.md) · [Español](../es/31_lineamientos.md) · [Português](../pt/31_lineamentos.md)

## Propósito y límites

TerraWorkbench prepara una grilla métrica y llama a la API pública de MIRAGE 1.4.1 instalado por separado. El motor conserva su propio repositorio. Ninguna ruta identifica el origen geológico de un rasgo. Las curvas detectadas pueden reflejar contrastes de adquisición, procesamiento, superficie o subsuelo; interpretarlas requiere evidencia independiente.

## Instalación

Abra el administrador de dependencias y seleccione Dependencia MIRAGE. Instala la versión fija MIRAGE 1.4.1 desde PyPI (mirage-geo==1.4.1), según requirements/lineaments.txt. La ausencia o incompatibilidad del motor produce un diagnóstico traducido; las demás herramientas de TerraWorkbench siguen disponibles. Wavelets e inferencia neuronal requieren los extras opcionales wavelets y nn de MIRAGE. Los modelos son externos, se eligen expresamente y se verifican por SHA-256. Importar el complemento o abrir este panel no descarga archivos.

El administrador también ofrece Instalar ONNX Runtime opcional (CPU). Instala únicamente la biblioteca de inferencia de requirements/lineaments-nn.txt, nunca pesos; seleccione por separado un manifiesto externo de modelo verificado.

La opción geomática predeterminada es ahora el perfil de validación sintética del motor MIRAGE instalado. Su método, umbral y escalas físicas provienen de la calibración sellada y quedan en la procedencia. Red neuronal conserva un umbral inicial de 0,5; use el umbral validado del modelo externo seleccionado. En Processing, dejar vacío el umbral opcional usa ese valor de la ruta. Son valores de partida, no probabilidades geológicas calibradas; seleccione umbrales mediante validación para la grilla y el modelo concretos.

## Flujo de trabajo

Abra Lineamientos MIRAGE desde el menú Ráster. Seleccione un ráster completo con CRS proyectado en metros y píxeles cuadrados orientados al norte. Elija una preparación opcional: original, reducción al polo, Ángulo Tilt, THDR o derivadas; estas operaciones pertenecen al núcleo de TerraWorkbench. Para RTP introduzca la inclinación y declinación del campo con la convención del levantamiento; no se infiere remanencia. Elija Geomática o Red neuronal y después un método. Revise las escalas físicas recomendadas, el umbral de respuesta y la longitud mínima de curva. Las recomendaciones no eligen una interpretación geológica ni reemplazan el análisis de sensibilidad.

## Vista previa y ejecución

Vista previa en una ventana calcula la ventana central de hasta 192 por 192 celdas nativas. Conserva el tamaño de celda y actualiza el origen; no representa un resultado regional ni una predicción de toda la grilla remuestreada. Las curvas aparecen en rojo sobre la respuesta normalizada. Extraer y cargar ejecuta una tarea QGIS, escribe un GeoPackage y un GeoTIFF de respuesta nuevos y los carga en QGIS. Cancelar es cooperativo; se rechazan destinos existentes. El procesamiento completo está limitado a 16 millones de celdas y no funciona fuera de memoria. Processing expone mirage_extract, mirage_worming, mirage_wavelets y mirage_anisotropy en el proveedor TerraWorkbench.

## Métodos y salidas

La ruta geomática ofrece crestas históricas del ángulo Tilt de MIRAGE, crestas del gradiente horizontal, worming por alturas de continuación elegidas por el usuario, wavelets gaussianas derivativas multiescala y anisotropía local por tensor de estructura. La altura de worming no es una profundidad de fuente inferida. La capa lineaments del GeoPackage contiene route, method, length, azimuth, strength, scale y height, con valores nulos donde no corresponden. Worming añade la capa de puntos worms con altura y amplitud original del gradiente por vértice. Anisotropía produce dos bandas ráster: azimut tangente y coherencia; su capa de líneas queda vacía por diseño. La ruta neuronal exige un manifiesto ONNX externo y ejecuta solamente ONNX Runtime en CPU; sus curvas usan las mismas funciones de enlace y vectorización de la ruta geomática. La salida neuronal sigue siendo experimental hasta contar con respaldo del banco y de validación externa.

## Procedencia y evidencia

El JSON de procedencia adjunto registra versión de MIRAGE, commit de compilación, indicador de fuente modificada, hashes del código numérico, preparación y parámetros. Si la fuente estaba modificada, revise los hashes en vez de considerar que el commit identifica por sí solo la compilación exacta. El banco físico usa escenas sintéticas de prismas disjuntas, tolerancia de posición en celdas, precisión, recall, error medio de posición, error de azimut, continuidad y tiempo. Las curvas de entrenamiento y validación se conservan separadas de las métricas de prueba reservada. Los pesos preentrenados con fotografías no demuestran precisión geofísica. Una comparación sintética no demuestra validez de campo.

## Implementación

El adaptador fino es terraworkbench_core/lineaments.py. Delega toda extracción, recomendación y vista previa a MIRAGE. Los parámetros Processing y la coordinación de tareas pertenecen al anfitrión. El ZIP del complemento TerraWorkbench no incluye código MIRAGE ni pesos. Fuentes y licencias: https://github.com/jordan-zav/MIRAGE y https://github.com/xavysp/TEED .

![MIRAGE](../assets/es/lineamientos.png)

## Perfiles científicos y evidencia ampliada

Seleccione Perfil validado en sintéticos para usar la calibración instalada. En este perfil, alturas y escalas wavelet se derivan del tamaño de celda; los campos de escala separados corresponden a los métodos elegidos expresamente. Valores anteriores de arrays restaura THDR con umbral 0,2. Las crestas del ángulo Tilt históricas siguen disponibles por separado. Ninguna opción de arrays declara paridad con archivos v1.2: MIRAGE ofrece el perfil intacto legacy-v120 mediante su API de archivos, CLI y plugin propio de QGIS.

Wavelets ahora refleja el soporte completo del filtro antes de recortar y normalizar; la supresión de crestas también exige curvatura negativa. Se evitan bordes artificiales del relleno con ceros y flancos convexos sin alterar coordenadas de mapa. La comparación científica usa 3000 escenas físicas disjuntas y tres semillas TEED, selección solo en validación e intervalos pareados con margen para el error de posición. El banco público mide cobertura de fallas publicadas a 250/500/1000 m, densidad de detecciones sin falla cercana y concordancia axial de azimut. Son medidas de concordancia cartográfica, no precisión geológica ni prueba de que cada falla tenga borde magnético. Las tres regiones australianas comparten compilación nacional y no son organismos independientes.

## Contrato operativo 1.2.0

MIRAGE requiere Python >=3.11. El plugin fija mirage-geo==1.4.1 (import mirage); pip install mirage es otro nombre. Requiere NumPy >=1.26,<3, SciPy >=1.11,<2, scikit-image >=0.22,<0.27, Shapely >=2,<3 y PyProj >=3.6,<4. TerraWorkbench eleva SciPy a >=1.12. io/gui opcionales necesitan Rasterio >=1.3,<2, GeoPandas >=0.14,<2 y Fiona >=1.9,<2; gui también Pillow >=10,<14. wavelets usa PyWavelets >=1.6,<2; nn usa ONNX Runtime >=1.18,<2, CPU en este plugin. No se instalan pesos. La instalación en perfil limpio debe superar diagnóstico funcional tras reiniciar, sin reemplazar binarios incompatibles del anfitrión.

La vista previa trabaja en una ventana de celdas nativas; la ejecución completa rechaza más de 16 millones de celdas. Staging y journal complete/failed/cancelled gobiernan la validez del conjunto. Tras cierre abrupto, la recuperación es explícita: se conserva el journal, se revisa su estado y se recupera antes de aceptar el conjunto. Una transacción multifichero no garantiza atomicidad del sistema de archivos. Los worms son geometrías XY con altura por nivel, sin cadenas LineStringZ conectadas ni profundidad geológica inferida.
