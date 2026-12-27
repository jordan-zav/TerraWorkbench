<div align="center">
<img src="assets/branding/terraworkbench-icon.png" alt="TerraWorkbench" width="160">

# TerraWorkbench

TerraWorkbench es un entorno de código abierto para profesionales de la geofísica y equipos de levantamiento que gestionan, procesan e invierten datos geofísicos en QGIS. El Core de Python también funciona de forma independiente.

El **Flujo de trabajo TerraWorkbench** incluye **Vista previa en vivo**, que actualiza una única capa temporal al editar parámetros o mover el mapa, hasta el filtro seleccionado. F6 alterna antes/después. Aplicar procesa toda la pila a resolución nativa y conserva su procedencia. La vista previa usa una ventana ampliada a resolución de pantalla; los filtros de longitud de onda regional pueden diferir del resultado completo.

TerraWorkbench admite GeoRamp opcional para ajustar interactivamente paletas científicas, colores e histogramas. Las rampas integradas funcionan sin él. El botón Ajustar colores (GeoRamp) abre la capa de vista previa o la entrada. Si falta GeoRamp, Instalar GeoRamp abre el gestor de complementos; el procesamiento sigue disponible. La instalación desde ZIP puede requerir instalar GeoRamp por separado.

[![Versión 1.7.1](https://img.shields.io/badge/version-1.7.1-2563eb)](metadata.txt)
[![QGIS 3.44–4.99](https://img.shields.io/badge/QGIS-3.44%E2%80%934.99-589632?logo=qgis&logoColor=white)](metadata.txt)
[![Python Core ≥3.10; inversión ≥3.11](https://img.shields.io/badge/Python-Core%203.10%2B%20%7C%20inversion%203.11%2B-3776ab)](pyproject.toml)
[![Dependencias 2D](https://img.shields.io/badge/2D-requirements%2Fbase.txt-3776ab)](requirements/base.txt)
[![Licencia: GPL-3.0-or-later](https://img.shields.io/badge/license-GPL--3.0--or--later-0f766e)](LICENSE)
</div>

La versión **1.7.1** está disponible para [QGIS en GitHub](https://github.com/jordan-zav/TerraWorkbench/releases/tag/v1.7.1) y como [Core de Python en PyPI](https://pypi.org/project/terraworkbench/1.7.1/). [Notas de la versión](docs/releases/es/1.7.1.md).

- **Lámina rápida** exporta el ráster activo de una banda o interpola puntos y líneas de levantamiento por mínima curvatura desde **Flujo de trabajo TerraWorkbench**. La lámina PNG aplica el estilo del producto y abre el resultado en el visor del sistema. [Manual de QGIS](docs/manuals/es/24_gui_qgis.md#lámina-rápida)
- **Escena 3D integrada** reúne modelos de inversión, secciones, sondajes, terreno y otras capas en una vista que se guarda con el proyecto QGIS. Incluye vistas guardadas, recorte XYZ, iluminación, superficies apiladas, mapas en planos, puntos por tamaño y cintas de falla. El visor exporta láminas, geometría y animaciones. [Guía de la escena](docs/guides/es/integrated_3d_scene.md) · [Planos y cortinas](docs/guides/es/inversion_transect.md#planos-y-cortinas-del-visor-3d)
- El **asistente de importación 3D** revisa por archivo el formato, los campos, el CRS, las unidades y la referencia vertical. El visor dispone de un modo seguro para recuperar sesiones interrumpidas. [Importación de archivos](docs/guides/es/integrated_3d_scene.md#importar-archivos)

**1.7.1** · El complemento y su panel Acerca de muestran a Jordan Zavaleta como autor. [Notas de versión](docs/releases/es/1.7.1.md)

**1.7.0** · TerraWorkbench funciona en QGIS 4 y QGIS 3.44. La escena 3D integrada exporta imágenes con tamaño de impresión y resolución, e incorpora umbrales, sondajes como tubos, profundidad a un umbral y figuras comparativas. Se añaden un tutorial de inversión magnética y una guía de solución de problemas. [Notas de versión](docs/releases/es/1.7.0.md)

La serie **1.3.x** amplía la base de 1.2.0 (roles de adquisición, relojes y alturas, QC cartográfico, correcciones magnéticas encadenadas, calibraciones aceptadas de desfase y rumbo, nivelación, canales versionados, compensación UAV, Euler/Werner/SPI, lineamientos con MIRAGE 1.4.1 y DWT direccional) e incorpora documentación trilingüe localizada, paquete Desktop independiente, importación por arrastre en cola y un **Grafo de flujo** interactivo por base y canal. QGIS admite <code>.grd</code>, <code>.gdb</code>, <code>.twarchive</code>, <code>.gxf</code>, <code>.xyz</code> de líneas y manifiestos de inversión. Desktop admite por arrastre <code>.grd</code>, <code>.gdb</code> y <code>.twarchive</code>. La distribución independiente es <code>terraworkbench</code> (módulo <code>terraworkbench_core</code>, interfaz estable <code>terraworkbench_core.api</code> y CLI <code>terraworkbench</code>).

- Visor de inversiones y perfiles enlazados al mapa: pestañas Modelo/Corte/Sección/Color/Datos, consultas XYZ y propiedad, recorrido de profundidad, comparación de variantes y exportaciones GeoTIFF/PNG/SVG/CSV. Revisión del ajuste registrado con mapas observado/predicho/residual, residuos normalizados, paridad e informe HTML portátil.
- Vista 3D nativa de QGIS para inversiones: isosuperficies acotadas, centros de vóxeles muestreados, flechas MVI, límites de malla, terreno y cortes móviles. Escenas GeoPackage persistentes, tareas cancelables y exageración visual explícita conservan valores y coordenadas canónicos.
- El Flujo de trabajo TerraWorkbench ofrece 55 herramientas catalogadas, entre ellas susceptibilidad aparente, decorrugación de bandas de vuelo y filtro adaptado para separar fuentes someras/profundas, con hipótesis y límites documentados. DWT direccional y vistas previas complementan la pila de filtros.
- Bases de levantamiento tipo Oasis con importación de secciones XYZ Geosoft, versiones inmutables de canales, formatos/unidades persistentes, operaciones de canal, renumeración/inversión/recorte/remuestreo de líneas, distancia/velocidad proyectada e informes CSV con canal y unidades. El acceso GDB propietario sigue siendo opcional y requiere licencia separada.
- Referencia de 152 herramientas en inglés, español y portugués, guías actualizadas y cuadernos ejecutables. La distribución independiente terraworkbench 1.7.1 conserva el módulo <code>terraworkbench_core</code>, la interfaz estable de la API y la CLI.
- Rampas perceptuales, estado físico de color común 2D/3D y GeoRamp, valores P2–P98 y límites MVI con signo, histograma editable, unidades compactas y opacidad independiente del terreno. Los cambios visuales conservan las matrices originales; se refuerzan cancelación y ciclo de vida 3D.


GeoRamp es un plugin de QGIS del mismo autor y se recomienda para las rampas de color. [GeoRamp](https://plugins.qgis.org/plugins/georamp/) · [CHANGELOG.es.md](CHANGELOG.es.md)

<p align="center"><a href="README.md">English</a> · <strong>Español</strong> · <a href="README.pt.md">Português</a></p>

[![Ventana real de QGIS con el mapa de anomalía magnética de Gran Bretaña, sombreado y paleta geofísica clásica, capas automáticas del levantamiento y la pila de filtros de TerraWorkbench con carpeta de trabajo y filtro THDR — Derivada horizontal total](docs/assets/readme-hero.png)](docs/assets/readme-hero.png)

Gran Bretaña, grilla local por spline de placa delgada (TPS) de 1 km → THDR — Derivada horizontal total (nT/m). Datos de [Uieda (2022)](https://doi.org/10.5281/zenodo.5879260) ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)), con materiales del British Geological Survey © UKRI 2021 bajo la [Open Government Licence](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/). Costa de [Natural Earth](https://www.naturalearthdata.com/downloads/10m-physical-vectors/10m-coastline/). [Simbología con GeoRamp](https://github.com/jordan-zav/GeoRamp). [Generador](docs/assets/generate_readme_hero.py) · [Parámetros y hashes](docs/assets/readme-hero-record.json).


Los estilos de producto siguen la prioridad de los filtros. Bouguer y la anomalía isostática residual usan blue_white_red. El alias isobouguer selecciona el preajuste de anomalía isostática residual. Las láminas geofísicas y los magnetogramas comparten rótulos en español, inglés y portugués, orientación automática de página y un diagrama geodésico con convergencia de cuadrícula y declinación magnética opcional. El mapa ancho y su barra de color se centran como conjunto. El visor 3D de inversiones en QGIS incorpora un marco graduado, norte de cuadrícula, fondo blanco de publicación y proyección de un ráster sobre el terreno.

QGIS y TerraWorkbench Desktop construyen, validan y ejecutan grafos acíclicos dirigidos de flujos del núcleo. Las herramientas de grafo de la CLI inspeccionan puertos de operaciones, recetas y ejecuciones guardadas, o compilan un grafo en una receta. El linaje del espacio de trabajo sigue las versiones de canales, los pasos ejecutados y los productos registrados. [Nortes geodésicos y opciones de lámina](docs/guides/es/headless_python_cli.md)

## Funciones clave

### Bases de levantamientos

Los levantamientos se organizan desde **Ráster → TerraWorkbench → Bases de levantamientos…**: catálogo SQLite, canales Parquet inmutables, versiones de canales y linaje exacto de versiones de entrada. El espacio de trabajo importa texto revisado o Parquet plano, lee canales seleccionados, calcula derivados, exporta CSV y crea capas de puntos QGIS. Los originales permanecen intactos. La edición de perfiles publica versiones derivadas; la tabla paginada es una vista previa y no sobrescribe celdas originales. Los canales originales son inmutables. Los trabajos conectados cubren magnetometría (incluidas susceptibilidad y MVI), gravimetría (incluidas reducción, nivelación, interpolación y filtros) y espectrometría gamma (IAEA-TECDOC-1363).

El importador sugiere unidades cuando la evidencia es suficiente. Los mapas admiten levantamientos por estaciones discretas y su envolvente convexa, y el menú contextual sobre cualquier capa de levantamiento abre directamente su base o sus perfiles. <code>SurveyStore.append_file</code> permite anexar archivos de forma transaccional. Los perfiles muestran canales intercalados con distintas frecuencias (por ejemplo, 1 Hz en una tabla de 10 Hz) sin interpolar huecos y comparan perfiles A/B con un eje compartido, dos ejes verticales o escalas centradas. El **Grafo de flujo** permite seguir el linaje completo desde la base y columna de origen hasta el preprocesamiento, mallado, filtros, sombreado e inversión, inspeccionando parámetros, unidades y metadatos en cada caja y filtrando por canal para comparar pipelines. Arrastrar archivos <code>.grd</code>, <code>.gdb</code> (detectando copias <code>.twarchive</code> existentes sin abrir GX), <code>.twarchive</code>/<code>archive.json</code>, <code>.gxf</code>, <code>.xyz</code> de líneas o <code>viewer_manifest.json</code> sobre QGIS inicia el flujo correspondiente. La cola de Desktop admite .grd, .gdb y .twarchive.

### Procesamiento

| Área | Flujos incluidos |
| --- | --- |
| Realce magnético | Derivadas horizontales/verticales, amplitud del gradiente total (TGA), THDR, tilt, TDX, theta y gradientes direccionales |
| Realce gravimétrico | Derivadas, continuación, separación regional/residual y amplitud de gradiente total |
| Reducción gravimétrica | GRS80, perturbación, aire libre, Bullard B, Bouguer, terreno con DEM y residual isostático Airy |
| Procesamiento espectral | Butterworth, filtros ideales, coseno, coseno direccional, continuación e integración |
| Corrección de campo | RTP, RTE, transformación fuente-destino e IGRF-14 |
| Espectrometría gamma | Corrección de conteos IAEA-TECDOC-1363, tres modos de altura STP, umbrales por elemento, suavizado por línea y mapas ternarios RGBA |
| Preparación de levantamientos | Importación, QC de vuelo/base/lag/rumbo, líneas repetidas, nivelación de cruces, mallado y micronivelación |
| Interpolación física | Fuentes equivalentes de Harmonica y predicción a altura relativa declarada |
| Automatización | Processing, lotes, Modelador y recetas JSON reutilizables del Flujo de trabajo TerraWorkbench |

El procesamiento básico incluye TPS global hasta 2.000 puntos únicos, aproximación TPS explícitamente local para entradas mayores, suavizado binomial de nueve puntos y control automático de ganancia por RMS local. Consulta [alcance y límites](docs/guides/technical/basic_processing_migration.md).

#### Entradas de levantamiento compatibles

| Entrada | Soporte y límites |
| --- | --- |
| Geosoft binario <code>.GRD</code> | Lector nativo; recupera CRS y metadatos de título/fecha/XML disponibles |
| GeoTIFF, GXF, AAIGrid y XYZ regular | GDAL; conversión a GeoTIFF preparado para análisis |
| Malla regular CSV/ASCII X-Y-valor | Exige malla completa regular; no interpola puntos irregulares silenciosamente |
| Capas de puntos | IDW, vecino próximo, TPS global/local y mínima curvatura multinivel y grillado bidireccional alineado con las líneas de vuelo (cúbico natural en malla fina o PCHIP) |
| Esri FileGDB | Rásteres, clases de entidades y tablas mediante GDAL/OGR |
| Geosoft <code>.gdb</code> de un archivo | Runtime BSD GX Developer opcional, solo Windows, para inventario/exportación a CSV abierto y capas QGIS |

Una base de canales Geosoft no es una Esri FileGDB. El puente opcional no modifica levantamientos originales ni incorpora código Geosoft al paquete.

En Windows, la conversión de GDB requiere Seequent Connect y una cuenta Seequent ID gratuita. El administrador de dependencias solicita autorización antes de descargar GX 2024.2 completo (unos 345 MiB). Si falta .NET 6, instale [Microsoft .NET 6 Desktop Runtime x64](https://dotnet.microsoft.com/en-us/download/dotnet/6.0), que incluye los frameworks de escritorio y núcleo. Si una cuenta de organización muestra el checkout, seleccione While app is running. La reserva termina al cerrar GX. Para trabajar sin una cuenta Seequent, importe XYZ o CSV. [GDB](docs/guides/technical/gdb_open_archive.md).

<details>
<summary><strong>Filtros de exploración magnética y gravimétrica</strong></summary>

### Filtros magnéticos

- Primeras derivadas horizontales DX y DY
- Primera derivada vertical DZ y segunda DZ2
- Continuación ascendente configurable y realce residual
- Derivada horizontal total THDR y ángulo Tilt
- Gradiente horizontal direccional con azimut configurable
- Amplitud del gradiente total (TGA)
- Ángulo Tilt horizontal TDX y mapa del ángulo theta

### Filtros gravimétricos

- Primeras derivadas horizontales DX y DY
- Primera derivada vertical DZ y segunda DZ2
- Continuación ascendente configurable
- Campo regional gaussiano y campo residual
- Derivada horizontal total THDR
- Ángulo Tilt y amplitud del gradiente total

### Correcciones y anomalías gravimétricas

- Gravedad normal GRS80 y anomalía de aire libre clásica a partir de gravedad observada calibrada y altura ortométrica H (MSL o un datum documentado como NAVD88).
- Perturbación gravimétrica en el punto de observación, con gravedad normal evaluada a la altura geométrica elipsoidal h (por ejemplo, GPS/WGS84). Los trabajos conectados comprueban la referencia vertical declarada y bloquean alturas incompatibles.
- Ajuste disperso de redes multibase con deriva por circuito, grados de libertad (DOF), RMS ponderado de residuos, apalancamiento (<code>leverage</code>) por lectura y control de estaciones sin redundancia.
- Corrección elipsoidal de Eötvös para vuelos según Harlan (1968), con correcciones explícitas de deriva y marea externa cuando corresponden.
- Anomalías de Bouguer terrestre simple y completa, Bullard B y reducción de Bouguer costera y marina con batimetría y contraste de densidad roca–agua.
- Corrección topográfica con MDE <code>TC_Omega</code> respecto al plano de la estación, con límite de cálculo configurable.
- Mallado conectado por mínima curvatura, profundidad del Moho de Airy y [residuos isostáticos regionales](docs/reference/methods/isostasy.md) con prismas finitos o un modelo FFT explícitamente periódico.

La convención de signos para Bouguer terrestre es
<code>observada − GRS80 + aire libre − placa + terreno − Bullard B</code>.
Aplica las correcciones pertinentes a la gravedad calibrada sin reducir.
Los rásteres alineados deben compartir CRS, extensión y cuadrícula. Usa una
referencia vertical documentada común para estaciones, MDE y modelos de Airy.
Se conserva NoData en las estaciones y se rechazan huecos en la carga regional.
El costo del modelado directo crece con los pares estación–prisma. Revisa los
efectos de borde y la sensibilidad a densidad, profundidad y resolución.

Los identificadores de Processing <code>mag_directional_horizontal_gradient</code>,
<code>mag_upward_continuation</code> y <code>grav_upward_continuation</code>
designan operaciones configurables. Define el azimut del gradiente y la distancia
de continuación en los parámetros.

</details>

<details>
<summary><strong>Espectrometría de rayos gamma y productos radiométricos</strong></summary>

El flujo de IAEA-TECDOC-1363 abarca concentraciones calibradas y correcciones de las tasas de conteo brutas de las ventanas espectrales.

- Corrige el tiempo muerto de un detector no paralizable y resta los fondos de aeronave, radiación cósmica y radón. Aplica una matriz calibrada de desmezcla de tres ventanas, normalización exponencial por altura y calibración por sensibilidad. Conserva los canales brutos y añade cps corregidos, K, eU, eTh, dosis y validez.
- La altura efectiva a temperatura y presión estándar (STP) admite tres modos: <code>E_HGT</code> o <code>RALT_STP</code> directos, altura sobre el terreno con presión medida (kPa o hPa) y temperatura T, o altura sobre el terreno con T y presión estimada por altitud barométrica troposférica ISA <code>BARO</code>.
- Las razones puntuales comprueban los elementos de cada muestra. Las razones de concentraciones acumuladas usan una ventana de línea y umbrales independientes de las sumas de K, eU y eTh (valores por defecto de 1 % K, 5 ppm eU y 5 ppm eTh). Entre los productos figuran eTh/K, eU/K y eU/eTh. Otros productos incluyen <code>F = K × eU / eTh</code>, tasa de dosis absorbida terrestre y control de calidad por canal en JSON.
- El suavizado a lo largo de la línea antes del mallado (IAEA §7.3) ofrece Hann, media móvil y Savitzky–Golay.
- El mapa ternario RGBA conectado combina K (rojo), eTh (verde) y eU (azul) con máscara alfa, realce por percentiles, historial portable de las tres ramas y recarga de la receta con reproducción píxel a píxel al ejecutar con las versiones originales de entrada.

Configura las correcciones con la calibración instrumental y el informe de
procesamiento. Para grillas públicas ya corregidas, empieza por los productos
y controles de calidad. Los productos ráster requieren CRS, extensión,
dimensiones y alineación comunes. La nivelación de líneas, el mallado y la
micronivelación también se aplican a canales radiométricos.

</details>

<details>
<summary><strong>Transformaciones magnéticas RTP, RTE e IGRF-14</strong></summary>

- Reducción al polo con IGRF-14 automático o dirección de campo manual
- Reducción al ecuador
- Transformación general entre direcciones de campo magnético de origen y destino
- Fecha del levantamiento recuperada de los metadatos, con ajuste manual
- Dirección opcional de magnetización remanente
- Límite explícito de ganancia máxima para estabilizar el cálculo

El modo automático evalúa IGRF-14 en el centro del ráster, para la fecha del
levantamiento y la altitud de observación, mediante <code>ppigrf</code>.
La inclinación es positiva hacia abajo y la declinación se mide en sentido
horario desde el norte geográfico. RTP y RTE pueden estar mal condicionadas
en latitudes magnéticas bajas y requieren estabilización y revisión.

El Flujo de trabajo TerraWorkbench agrupa RTP, RTE y la transformación general en
**Transformaciones de dirección del campo magnético**. Una FFT bidimensional
lleva el ráster del espacio cartográfico a los números de onda. Allí se aplica
la función de transferencia y una FFT inversa devuelve un GeoTIFF espacial.

</details>

<details>
<summary><strong>Procesamiento espectral FFT y Flujo de trabajo TerraWorkbench</strong></summary>

Las etiquetas indican el dominio de cálculo.

- **ESPACIAL / DIFERENCIAS FINITAS** para derivadas entre celdas vecinas, como DX y DY de exploración
- **FRECUENCIA / FOURIER** para transformaciones por FFT bidimensional
- **MIXTO / ESPACIAL + FRECUENCIA** para el ángulo Tilt o la amplitud del gradiente total (TGA), que combinan derivadas horizontales espaciales con una derivada vertical por FFT
- **MODELO FÍSICO / GRILLA ESPACIAL** para Bouguer, terreno y reducción gravimétrica
- **ESPACIAL / CELDA A CELDA** para transformaciones independientes de celdas alineadas

El motor espectral retira una media o un plano, amplía la grilla por reflexión
y aplica un ahusamiento cosenoidal solo al margen añadido. Multiplica operadores
de transferencia compatibles sobre una sola FFT 2D directa, calcula las
transformadas inversas solicitadas, recorta a la extensión original y puede
restituir la tendencia. La receta guarda los parámetros de preprocesamiento.

- Butterworth pasabajos, pasaaltos, pasabanda y rechazabanda
- Derivadas por FFT hacia el este, el norte y en vertical ascendente, de orden 1 a 5
- Pasabanda y rechazabanda ideales, con aviso de oscilaciones
- Pasabajos y pasaaltos con transición cosenoidal
- Paso y rechazo direccionales por coseno con azimut de rumbo y grado configurables
- Continuación descendente estabilizada con ahusamiento Butterworth y límite de ganancia
- Integración horizontal hacia el este y el norte, e integración vertical
- Pseudogravedad magnética de una grilla RTP/RTE con corrección de fase y escala interpretativa explícita

El panel acoplable del Flujo de trabajo TerraWorkbench alimenta cada resultado al filtro
siguiente. Permite editar, reordenar, duplicar y guardar los pasos en recetas
JSON. Los resultados pueden quedar temporales o guardarse como GeoTIFF final
junto con los rásteres intermedios.

Las longitudes de onda, las distancias de continuación y el espaciado de píxeles
usan las unidades del CRS. La FFT requiere un ráster regular con el norte arriba,
en un CRS proyectado y sin celdas NoData ni valores no finitos.

</details>

<details>
<summary><strong>Control de líneas, mallado y micronivelación</strong></summary>

**Control de cruces y nivelación con líneas de enlace.** En capas de puntos de
QGIS, reconstruye las trayectorias, interpola las mediciones en cruces, descarta
atípicos con la desviación absoluta mediana (MAD) y ajusta correcciones de media
cero por línea conectada, ya sean constantes, lineales o cuadráticas amortiguadas.
Conserva los valores brutos y entrega puntos corregidos, residuos de cruces,
correcciones por línea y RMS antes y después.

**Preprocesamiento magnético.** Audita intervalo de muestreo, espaciado,
velocidad, rumbo respecto al norte geográfico, giros, altura sobre el terreno
y frecuencia de cada canal. Resta la intensidad total IGRF-14 punto por punto
después de las correcciones de base, desfase y rumbo. Compara líneas repetidas
mediante coincidencias espaciales indexadas, con desplazamiento mediano robusto
opcional. Conserva los campos brutos y registra corrección, residuo y validez.

El control avanzado estima el desfase con la curva completa de correlación.
Audita huecos, picos, frecuencia y deriva de la base magnética, incluso al pasar
por medianoche, y detecta separaciones anómalas y posibles líneas ausentes.
Muestrea un MDE para comprobar el seguimiento del terreno y la altura de vuelo.
La clasificación de tormentas requiere un índice geomagnético externo. El MDE
y las cotas de la plataforma deben compartir datum vertical.

**Mallado de puntos.** Admite un CRS de salida proyectado, tamaño de celda
explícito o basado en la densidad, IDW, vecino más próximo, TPS global o local
y mínima curvatura multinivel y grillado bidireccional alineado con las líneas de
vuelo, con cúbico natural en una malla de trabajo más fina o PCHIP. La mínima
curvatura tiene un tope predeterminado de 500.000 nodos de trabajo, incluidos
los márgenes. Aplica
restricciones de Briggs fuera de nodo, informa la convergencia, separa el radio
de búsqueda inicial de la máscara de salida y evita que el dominio final
herede el redondeo asimétrico de la grilla gruesa. La interpolación sinc con
ventana permite ampliar rásteres y requiere un retículo de muestreo regular.
La [referencia de interpolación](docs/reference/methods/interpolation_methods.md)
describe sus parámetros y sus límites para puntos GPS irregulares y resolución medida.

**Micronivelación direccional.** Estima el bandeado de onda corta transversal a
las líneas y conserva las longitudes de onda mayores a lo largo de ellas.
La corrección tiene un límite configurable. Guarda la grilla corregida y el componente retirado para auditoría.

</details>

### Inversión 3D

SimPEG permite inversión acotada de contraste de densidad, susceptibilidad escalar y gravedad–magnetismo conjunta con gradiente cruzado. MVI admite coordenadas cartesianas y esféricas por etapas mediante la API pública <code>terraworkbench_core.inversion.run_potential_field_inversion</code>, con <code>kind="mvi"</code> y <code>mvi_parameterization="spherical"</code>; consulta el [contrato MVI esférico](docs/reference/methods/spherical_mvi.md). Una implementación numérica no demuestra por sí sola recuperación geológica.

<details>
<summary><strong>Entradas, salidas y límites de inversión</strong></summary>

Los flujos aceptan observaciones proyectadas, incertidumbres, elevación de receptores y topografía opcional. Admiten TensorMesh y TreeMesh refinada por observaciones/topografía, núcleos integrales Choclo, sensibilidades en disco, límites de celdas activas y cancelación entre iteraciones. Densidad y susceptibilidad escalar exponen controles Lp/IRLS y un modelo de referencia acotado. MVI esférico tiene controles de amplitud/ángulos y validación separados.

Las coordenadas deben estar proyectadas en metros; la declinación magnética geográfica se convierte a ejes de malla mediante convergencia meridiana. Las salidas incluyen VTK, NPZ, QC JSON y CSV observado/predicho/residual. La inversión no es única: evalúa tamaño de celda, profundidad del dominio, incertidumbres, cotas, topografía, campo inductor, regularización y pesos de acoplamiento.

</details>

### Core independiente

La distribución independiente terraworkbench 1.7.1 usa el módulo <code>terraworkbench_core</code> sin QGIS ni Qt. La interfaz compatible es terraworkbench_core.api, con CLI terraworkbench. El plugin incluye la misma implementación numérica. Exportación nativa y orquestación del anfitrión tienen dependencias aparte. Véanse [alcance del Core](docs/guides/technical/scientific_core.md) e instalación pip más abajo.

### Idiomas de documentación e interfaz

Los manuales y la interfaz están disponibles en inglés, español y portugués. **Configuración** cambia la interfaz y el catálogo Processing sin reiniciar QGIS, y guarda valores de flujo, carga de resultados, ayudas científicas, ruta Geosoft opcional y acceso a dependencias/ejemplos. **Conocimiento** abre la biblioteca local de capítulos.

## Instalación

1. **Complemento QGIS.** Descarga TerraWorkbench-1.7.1.zip de la [versión en GitHub](https://github.com/jordan-zav/TerraWorkbench/releases/tag/v1.7.1) y selecciónalo en **Complementos → Administrar e instalar complementos → Instalar a partir de ZIP**.
2. **Core independiente.** Ejecuta <code>python -m pip install terraworkbench==1.7.1</code> en un entorno Python aislado. Ejecuta <code>terraworkbench</code> para consultar los motores disponibles.
3. **Desktop.** Sigue la [guía de instalación de Desktop](desktop/INSTALL.md) para instalar versiones compatibles de Core y Desktop.

En el primer inicio se abre el gestor de dependencias si faltan paquetes requeridos. Si falta SciPy, el complemento completo se inicia en la misma sesión cuando queda instalado. QGIS 3 y QGIS 4 usan perfiles separados, por lo que cada versión necesita su propia instalación.

Consulta el [capítulo de instalación](docs/manuals/es/02_instalacion.md) para el instalador de Windows, la preparación del ZIP desde el código y los requisitos de dependencias.

## Inicio rápido

### QGIS

1. En TerraWorkbench, elige **Importar… → Datos de ejemplo incluidos** y carga <code>synthetic_magnetic_anomaly.tif</code>.
2. Abre **Flujo de trabajo TerraWorkbench**, agrega una derivada magnética como DX, ejecútala y revisa el ráster; guarda la receta JSON si lo necesitas.
3. Abre **Ráster → TerraWorkbench → Bases de levantamientos…**, crea un espacio de trabajo en una carpeta nueva vacía e importa <code>sample_data/synthetic/synthetic_survey_points.csv</code> mediante el asistente de revisión. Confirma canales, unidades y CRS explícitamente.

Los ejemplos incluidos son datos sintéticos educativos pequeños en EPSG:32718, bajo CC0-1.0; no son observaciones de campo ni evidencia geológica. La [captura del panel TerraWorkbench Workflow](docs/assets/filter-stack.png) ilustra la interfaz. Los originales locales de terceros siguen excluidos de los paquetes salvo que se acrediten derechos de redistribución.

### Python

Desde la raíz del repositorio, lee una línea sintética incluida y aplica una media centrada de cinco muestras con Core independiente. Cuatro muestras de borde quedan indefinidas porque el filtro exige ventanas completas:

~~~python
from pathlib import Path
import numpy as np
from terraworkbench_core.channel_filters import ChannelFilterOptions, filter_segment

path = Path("sample_data/synthetic/synthetic_survey_points.csv")
data = np.genfromtxt(path, delimiter=",", names=True, dtype=None, encoding="utf-8")
line = data[data["line_id"] == data["line_id"][0]]
options = ChannelFilterOptions(method="mean", window=5)
filtered, diagnostics = filter_segment(np.arange(line.size), line["magnetic_nt"], options)
print("samples:", line.size, "finite filtered:", np.isfinite(filtered).sum())
~~~

## Reproducir las pruebas públicas de referencia

Sigue la [guía de procesamiento](docs/validation/reports/public_processing_benchmark.md) y la [guía de inversión](docs/validation/reports/public_inversion_benchmark.md), con sus catálogos de entradas fijadas y criterios numéricos declarados. Elige explícitamente la caché y una carpeta nueva de salida; por ejemplo, <code>python scripts/benchmark_public_processing.py --cache CARPETA_CACHE --output NUEVA_SALIDA</code>. Conserva fallos y limitaciones. Repetir datos conocidos no es una validación ciega nueva ni garantiza identidad de coma flotante entre plataformas. Los materiales editoriales del estudio permanecen en el archivo de desarrollo y no son necesarios para usar el plugin público.

## Documentación

- [Manual inglés](docs/manuals/en/README.md), [manual español](docs/manuals/es/README.md), [manual portugués](docs/manuals/pt/README.md) y [vista general](docs/manuals/README.md).
- [Fichas prácticas y base de conocimiento](docs/handbook/es/README.md).
- [Índice de documentación](docs/README.es.md) y [estructura del repositorio](docs/guides/technical/repository_structure.md).

## Validación y límites

Empieza por [evidencia de validación](docs/validation/README.md) y el [informe de referencia/recuperación MVI](docs/validation/reports/mvi_reference_validation.md). La [validación MVI esférica](docs/reference/methods/spherical_mvi.md) es separada y no elimina los fallos de las pruebas cartesianas. La inversión no es única; los resultados de recuperación, incluidos los criterios fallidos, están documentados. Un buen ajuste no establece profundidad, volumen o dirección de magnetización únicos.

Los requisitos y límites científicos permanecen en los desplegables de procesamiento: FFT exige ráster regular, proyectado y orientado al norte, sin NoData/no finitos; la estabilización RTP/RTE, calibración instrumental, coherencia de datums verticales y sensibilidad a bordes de corrección requieren revisión. La concordancia con referencias independientes se limita a los casos registrados, sin equivalencia universal.

## Cómo citar

Usa [CITATION.cff](CITATION.cff) para citar el software y registra la revisión exacta utilizada. DOI archivístico del software para todas las versiones: [10.5281/zenodo.24119093](https://doi.org/10.5281/zenodo.24119093). DOI por versión: 1.7.0 ([10.5281/zenodo.25622567](https://doi.org/10.5281/zenodo.25622567)), 1.6.0 ([10.5281/zenodo.25425767](https://doi.org/10.5281/zenodo.25425767)), 1.5.0 ([10.5281/zenodo.25316016](https://doi.org/10.5281/zenodo.25316016)) y 1.0.0 ([10.5281/zenodo.24119094](https://doi.org/10.5281/zenodo.24119094)). El archivo deja como comentarios los identificadores aún sin asignar, como el ORCID.

## Contribuir

Consulta [CONTRIBUTING.md](CONTRIBUTING.md) para reportar problemas, ejecutar pruebas y Ruff, y respetar la separación Core/plugin. Responsable: Jordan Zavaleta, [jordanzav@gisgeo.dev](mailto:jordanzav@gisgeo.dev).

## Licencia y software de terceros

TerraWorkbench usa [GPL-3.0-or-later](LICENSE). Las bibliotecas de terceros conservan sus licencias; consulta [avisos de terceros](docs/legal/THIRD_PARTY_LICENSES.md). Es un proyecto comunitario independiente, no un producto oficial de QGIS, Fatiando a Terra o SimPEG. Copyright © Jordan Zavaleta.

## Agradecimientos

[GRD_Loader](https://github.com/Loop3D/grd_loader) y [SGTool](https://github.com/swaxi/SGTool), complementos de QGIS publicados por Mark Jessell con licencia MIT, incorporaron el trabajo con grillas Geosoft y el procesamiento de campos potenciales a QGIS. TerraWorkbench usa el lector de [Harmonica](https://github.com/fatiando/harmonica) para archivos Geosoft GRD. Ambos complementos son antecedentes independientes.

<a id="project-status"></a>

## Estado del proyecto

Las [notas de la versión 1.7.1](docs/releases/es/1.7.1.md) describen los cambios. El [catálogo de complementos de QGIS](https://plugins.qgis.org/plugins/TerraWorkbench/) indica las versiones aprobadas para instalar desde QGIS.

La versión 1.7.0 está archivada con el DOI [10.5281/zenodo.25622567](https://doi.org/10.5281/zenodo.25622567). La versión 1.6.0 está archivada con el DOI [10.5281/zenodo.25425767](https://doi.org/10.5281/zenodo.25425767). La versión 1.5.0 está archivada con el DOI [10.5281/zenodo.25316016](https://doi.org/10.5281/zenodo.25316016). El DOI de concepto [10.5281/zenodo.24119093](https://doi.org/10.5281/zenodo.24119093) abarca todas las versiones. El [DOI de la versión 1.2.0](https://doi.org/10.5281/zenodo.24729233) forma parte del historial de versiones.

Los métodos experimentales conservan sus límites. Las pruebas y capturas no certifican recuperación geológica. Sigue siendo necesaria la revisión científica independiente de las novedades.

La [campaña pública de procesamiento](docs/validation/reports/public_processing_benchmark.md) registra entradas fijadas y referencias numéricas independientes; los [informes de inversión](docs/validation/README.md) distinguen ejecución, convergencia y recuperación. Las comprobaciones históricas de QGIS 3.44, Processing/Filter Stack y estructura ZIP son evidencia de sus revisiones registradas.

## Desinstalación completa

Primero abre el gestor de dependencias de TerraWorkbench y pulsa **Eliminar dependencias y preferencias**. Revisa la carpeta exacta del perfil activo, el número de archivos, los bytes totales y las claves; después confirma. Reinicia QGIS como se indica; si el complemento sigue instalado, pedirá reinstalar las dependencias. Para desinstalar completamente, elimina TerraWorkbench desde **Administrar e instalar complementos** de QGIS después de la limpieza.

Alternativa manual: cierra QGIS y elimina únicamente <code>PERFIL_ACTIVO/python/dependencies/TerraWorkbench/PYTHON_MAJOR.MINOR</code>, usando el perfil que informa QGIS, incluida una raíz de perfiles personalizada. Elimina solo las claves bajo <code>TerraWorkbench/</code> de la configuración QSettings de ese perfil: defaultOutputDirectory, keepIntermediate, defaultBand, openInspectorAfterAdd, confirmClearStack, addFinalResultToProject, showScientificTooltips, geosoftLocation, localTestDataDirectory, language, dependencyDialogVersion y surveyWorkspace. Revisa cualquier clave adicional del mismo espacio. Conserva otros perfiles, versiones de Python y complementos. La acción automática rechaza enlaces y uniones; nunca borra al ejecutar unload ni al desactivar el complemento. En Windows, las DLL cargadas pueden impedir el borrado; deja de usar el complemento, reinicia QGIS y aplica la alternativa manual si hace falta.

Oasis montaj, Geosoft y Seequent son marcas de sus respectivos titulares. TerraWorkbench no está afiliado a ellos ni cuenta con su respaldo.

## Contrato operativo

El plugin declara QGIS 3.44–4.99. Las comprobaciones fuera de pantalla en Windows abarcan QGIS 3.44.12 (Qt 5) y 4.4.1 (Qt 6). GeoRamp es un editor de colores QGIS opcional; las rampas integradas funcionan sin él. El almacenamiento de levantamientos en la compilación de QGIS 4 probada usa el paquete PyArrow correspondiente de OSGeo4W. Las dependencias científicas se diagnostican en el perfil activo preservando Python/Qt/GDAL del anfitrión. Instalar el paquete independiente no instala el plugin ni QGIS.

La edición de perfiles publica versiones derivadas; la tabla paginada es una vista previa y no sobrescribe celdas originales. Los canales originales son inmutables. Los trabajos conectados cubren magnetometría (incluidas susceptibilidad y MVI), gravimetría (incluidas reducción, nivelación, interpolación y filtros) y espectrometría gamma (IAEA-TECDOC-1363).

## Guías ilustradas y tutoriales reproducibles

Cuatro recorridos paso a paso en QGIS con datos de campo.

- [Search Phase III / Kemess](docs/guides/es/search_iii_kemess.md) · Magnetometría aérea, desde la preparación hasta la inversión vectorial magnética (MVI).
- [Altiplano boliviano](docs/guides/es/altiplano_low_latitude.md) · Magnetometría aérea de baja latitud, desde la revisión del datum y del muestreo hasta el grillado y los mapas magnéticos.
- [Carson Sink CG-5 / USGS 3DEP](docs/guides/es/carson_sink_gravity.md) · Gravimetría terrestre, desde las lecturas multibase CG-5 y el terreno USGS 3DEP hasta la inversión 3D de densidad.
- [Lightning Creek](docs/guides/es/mvi_lightning_creek.md) · Inversión magnética vectorial (MVI), desde una grilla pública de anomalía hasta el ajuste, los cortes y la dirección, comparada con la susceptibilidad escalar.
- [NRCan Hydraulic / GSI Tellus A9](docs/guides/es/hydraulic_radiometry.md) · Espectrometría gamma aérea, desde las líneas de vuelo hasta el mapa ternario RGBA.

Consulta el [índice de guías ilustradas en español](docs/guides/es/README.md), el [catálogo de datos de campo](docs/datasets/es/README.md) y la [preparación de los cuadernos Python](notebooks/README.es.md). Los nueve cuadernos del Core usan los mismos archivos Python en los tres idiomas. Para ejecutar 08 y 09, instala terraworkbench==1.7.1 con los extras de los cuadernos. Consulta también [Python y CLI sin QGIS](docs/guides/es/headless_python_cli.md).

- [01 · Importación y exploración](notebooks/01_import_explore.ipynb)
- [02 · Control de calidad e IGRF](notebooks/02_qc_igrf.ipynb)
- [03 · Nivelación y micronivelación](notebooks/03_level_microlevel.ipynb)
- [04 · Mallado y filtros](notebooks/04_gridding_filters.ipynb)
- [05 · Profundidad e inversión](notebooks/05_depth_inversion.ipynb)
- [06 · Recorrido del flujo](notebooks/06_workflow_tour.ipynb)
- [07 · Caso de campo Kemess](notebooks/07_search_iii_kemess.ipynb)
- [08 · Red gravimétrica, Bouguer e inversión 3D](notebooks/08_gravity_network_bouguer_inversion.ipynb)
- [09 · Radiometría IAEA y mapa ternario](notebooks/09_radiometry_iaea_ternary.ipynb)
