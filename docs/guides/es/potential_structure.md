# Worms por continuación y robustez de profundidad

[English](../en/potential_structure.md) · [Español](../es/potential_structure.md) · [Português](../pt/potential_structure.md)

## Descarga los datos y empieza

Para reproducir las **figuras de campo**, descarga **bushveld-gravity.csv.xz** desde la [publicación de Bushveld](https://github.com/fatiando-data/bushveld-gravity/releases/tag/v1) y **britain-magnetic.csv.xz** desde la [publicación de Britain](https://github.com/fatiando-data/britain-magnetic/releases/tag/v1). Conserva ambos archivos comprimidos juntos. Ejecuta [validate_potential_structure.py](../../../scripts/validate_potential_structure.py) con **--cache** apuntando a esa carpeta, **--output** a una carpeta nueva y **--mirage-wheel** al wheel de MIRAGE 1.4.1. Los ejercicios de interfaz de abajo usan los archivos sintéticos incluidos.

## Objetivo y límites científicos

Conecta bordes GRAV/MAG existentes de MIRAGE 1.4.1 dentro de TerraWorkbench. La altura de continuación es una coordenada de procesamiento positiva hacia arriba, nunca profundidad de fuente. Euler, Werner y SPI dependen de geometría, derivadas e hipótesis; un grupo estable tampoco es una observación de basamento. El error del ajuste omite errores correlacionados de derivadas y discrepancias del modelo.

Euler informa condición SVD del diseño escalado; Werner, condición del ajuste lineal escalado. SPI utiliza número de onda local y no tiene una condición de diseño equivalente. Los rechazados de Euler/Werner cuentan ventanas. SPI distingue muestras, segmentos y picos: sus contadores no se suman como ventanas rechazadas.

## Flujo QGIS

1. Usa un CRS proyectado en metros, con datum y zona conocidos. Ejecuta worming MIRAGE con todas las alturas previstas y conserva el GeoPackage 2D original. Esta herramienta no modifica MIRAGE ni deduce niveles ausentes.
2. Abre Processing → TerraWorkbench → Estructura de potenciales → Conectar worms GRAV/MAG por altura. Selecciona lineamientos y campo de altura. Declara TODAS las alturas, incluso niveles vacíos, y el marco vertical. Las alturas son metros no negativos relativos al mismo plano de observación. El campo opcional de soporte 0/1 excluye líneas sin soporte; rechaza NULL. Divide las líneas al llegar a NoData. El extractor FFT MIRAGE existente requiere entrada finita completa; el conector nunca rellena celdas.
3. Ajusta distancia, paso, solape recíproco y diferencia angular. Valores ilustrativos: 100 m, 25 m, 0.5 y 30 grados. Son controles de ingeniería, no calibración geológica. Justifica distancia por resolución e incertidumbre posicional; el paso debe ser como máximo la mitad. Repite con distancia mitad/doble y otros solapes/ángulos. La dirección principal global es limitada para líneas curvas o isotrópicas.
4. El GeoPackage contiene lines, candidates y audit. Conserva ID de entidad del proveedor más índice multiparte y atributos MIRAGE seleccionados. Cada par admisible entre niveles adyacentes mantiene solape, distancia mediana, ángulo y marcas accepted/ambiguous. El solape es la menor fracción de posiciones muestreadas regularmente a distancia admisible de la otra polilínea. La dirección compara ejes principales sin orientación. Si cualquier extremo tiene varios candidatos, todos quedan ambiguos. También se marcan conectores entre centroides que se cruzan. Los conectores asocian líneas completas; no son superficies geológicas con correspondencia de vértices.
5. La persistencia cuenta niveles distintos unidos solo por vínculos únicos aceptados y registra el intervalo de altura. Los niveles declarados vacíos o sin soporte bloquean conexiones. No extrapola. Carga lines/candidates en QGIS 3D usando Z absoluta de geometría: sigue siendo altura de continuación relativa al marco declarado. No la apoyes sobre terreno ni la presentes como elevación absoluta sin aplicar la referencia correspondiente. Core/Desktop exportan GeoJSON 3D con CRS/marco; es intercambio local proyectado, no GeoJSON geográfico RFC 7946.

Para profundidad, abre Euler, Werner o SPI existentes. Mantén sus umbrales de calidad y añade Corridas de robustez como lista JSON. Ejemplo Euler:

    [{"window_size":9,"structural_index":1},{"window_size":15,"structural_index":1}]

Werner admite ventana, paso y grado de fondo. SPI admite modelo, exclusión de bordes, distancia/prominencia de picos, amplitud mínima, dirección y extensión FFT; no tiene ventana móvil de ajuste. Cambiar extensión recalcula derivadas y se rechaza si fueron suministradas externamente. Euler también admite extensión FFT; Werner admite dirección. Rechaza controles ajenos y corridas efectivas duplicadas. Se requieren al menos dos.

Declara tolerancias XY/Z y mínimo de corridas de soporte. La agrupación es determinista por enlace completo: todos los pares de un grupo cumplen las dos tolerancias, sin cadenas de soluciones lejanas. No mezcla índices Euler, grados de fondo Werner, modelos SPI ni direcciones distintas. Si una solución cabe en varios grupos, todos los grupos alternativos quedan ambiguos y no estable. Es una partición reproducible, no una agrupación geológica única.

Los puntos conservan todas las soluciones individuales, run_id, group_id, supported_runs, run_fraction y stable. SUMMARY conserva recetas, aceptados/rechazados, resumen de condición de soluciones aceptadas y miembros de grupos. La proveniencia por entidad guarda metadatos de corridas; solution_id y group_id reconstruyen los miembros. La cobertura cuenta corridas distintas sobre todas las compatibles, incluidas las que no aceptaron soluciones. Ventanas repetidas no inflan ese recuento. stable solo indica que se cumplió el mínimo de corridas dentro de tolerancias: revisa también run_fraction. La dispersión no es un intervalo de confianza. Exporta SUMMARY cuando no haya soluciones: una capa vacía no guarda proveniencia por entidad.

## Core y Desktop

API pública: terraworkbench_core.api.connect_worms y robust_depth_grid. interpret_grid acepta robustness_runs, horizontal_tolerance, vertical_tolerance y minimum_runs; sin robustness_runs mantiene el resultado anterior. Registro: structure.connect_worms y depth.interpret_grid. Worms requiere el extra coordinates (pyproj). Las llamadas directas de profundidad con arrays presuponen una única unidad de longitud.

Desktop: Profundidad e Inversión 3D → Estructura de potenciales y robustez. Para worms abre una lista JSON de registros id, height, coordinates, o un objeto con lista lines. Declara CRS, marco, GRAV/MAG y tolerancias en controles JSON. Para profundidad abre GeoTIFF proyectado en metros y declara elevación de observación y robustness_runs. El panel específico ejecuta tareas cancelables, muestra candidatos/grupos y exporta la revisión completa sin sobrescribir archivos. No usa ni modifica el visor de inversión. La escena 3D se inspecciona con un visor compatible externo; este panel no incluye renderizador 3D interactivo.

## Recorrido de Desktop: vínculos aceptados, ambiguos y niveles vacíos

1. Abre **Profundidad e inversión 3D → Estructura de potenciales y robustez**. Selecciona **Worms por continuación** y abre [walkthrough-lines.json](../assets/potential_structure/walkthrough-lines.json), cinco líneas sintéticas en EPSG:32718.
2. Sustituye los controles explícitos por el JSON siguiente y ejecuta. En esta primera receta, 0 y 100 m son niveles adyacentes. A0 → A100 se acepta con una separación de 2 m. B0 → B100a y B0 → B100b pasan con solape completo a 2 y 4 m. Ambos son ambiguos porque comparten B0.

   ~~~json
   {"crs":"EPSG:32718","height_frame":"relative_observation_plane","field_kind":"MAG","distance_tolerance":10,"sampling_step":2,"minimum_overlap":0.5,"maximum_angle":30,"continuation_heights":[0,100]}
   ~~~

   ![Tres candidatos en Desktop, uno aceptado y dos ambiguos](../assets/potential_structure/walkthrough-links-es.png)

3. Pulsa **Exportar revisión completa** y guarda links.geojson. En lines, A0 y A100 tienen persistence_levels = 2 y height_span = 100 m. Cada línea B tiene persistence_levels = 1.
4. Mantén el archivo y las tolerancias. Cambia continuation_heights a [0,50,100] y ejecuta de nuevo. No hay líneas a 50 m. La tabla queda vacía, tested_pairs pasa de 6 a 0 y todas las líneas quedan con persistence_levels = 1. Exporta empty.geojson para comparar ambas recetas y sus registros de línea.

   ![Tabla vacía de candidatos al declarar el nivel de 50 m](../assets/potential_structure/walkthrough-empty-es.png)

### Abrir directamente un GeoPackage de MIRAGE

Con el extra physics de Desktop instalado, selecciona el .gpkg original en **Worms por continuación**. El lector usa la capa lineaments, su CRS proyectado en metros y su campo height. Quita crs de los controles para usar el CRS de la capa o escribe el CRS coincidente para comprobarlo. Conserva la lista completa de niveles de MIRAGE, incluidos los vacíos, y declara el marco de referencia. Los identificadores exportados combinan el ID de entidad del proveedor y el índice de parte desde cero, separados por dos puntos. La revisión conserva XY de cada parte, los atributos y el WKT original del CRS. La capa de puntos opcional worms contiene vértices. La entrada JSON del recorrido anterior sigue disponible y requiere un CRS explícito.

## Recorrido de Desktop: grupos de Werner y soluciones originales

1. Selecciona **Werner** y abre [walkthrough-werner.tif](../assets/potential_structure/walkthrough-werner.tif). Los tres perfiles sintéticos paralelos muestrean la misma respuesta ideal de una lámina delgada cada 10 m. Pega estos controles y ejecuta.

   ~~~json
   {"elevation":0,"stride":10,"horizontal_tolerance":1,"vertical_tolerance":1,"minimum_runs":2,"robustness_runs":[{"window_size":21},{"window_size":31}]}
   ~~~

2. En la tabla, el grupo 0 tiene dos ejecuciones de respaldo de dos compatibles, una fracción de 1 y una profundidad mediana de 125 m. Guarda la revisión completa como depth.json.

   ![Tabla de grupos de Werner en Desktop](../assets/potential_structure/walkthrough-depth-es.png)

3. Compara las 17 soluciones originales del grupo 0 con el código siguiente. La lista members contiene los identificadores de las soluciones individuales. Cada solución conserva su ID de ejecución, el inicio de ventana y los diagnósticos originales del ajuste. Compara, por ejemplo, 0:0 (21 muestras) con 1:0 (31 muestras) y luego la profundidad de todos los miembros con la mediana del grupo. Recuperan 125 m a la precisión mostrada, aunque difieren las ventanas y los números de condición. El rango de aproximadamente 8,4 × 10⁻⁸ m refleja la dispersión numérica en estos datos ideales.

~~~python
import json
from pathlib import Path

review = json.loads(Path("depth.json").read_text(encoding="utf-8"))
group = next(g for g in review["groups"] if g["group_id"] == 0)
print(group["depth_median"], group["depth_span"], group["run_ids"])
for row in review["individuals"]:
    if row["solution_id"] in group["members"]:
        fit = row["solution"]
        print(row["solution_id"], fit["samples"], fit["window_start"],
              fit["depth"], fit["condition"])
~~~

El extra io de Desktop proporciona soporte para GeoTIFF y CRS. Para regenerar las dos entradas y las nueve capturas, ejecuta **python scripts/check_potential_structure_walkthrough.py OUTPUT** con QT_QPA_PLATFORM=offscreen y un directorio de salida nuevo.

## Validación reproducible

tests/test_potential_structure.py comprueba fuentes analíticas independientes de dipolo, lámina y número de onda, soporte ausente, ambigüedad, invariancia al orden y ruido. tests/qgis_potential_structure_smoke.py ejecuta el ZIP extraído mediante Processing y verifica Z y auditoría GeoPackage con MIRAGE 1.4.1. tests/desktop_potential_structure_smoke.py ejecuta tareas Qt instaladas y exportaciones EN/ES/PT. scripts/validate_potential_structure.py reutiliza Bushveld y magnetometría de Gran Bretaña, verifica el hash registrado y documenta proyección/interpolación. Bushveld no declara datum horizontal original: WGS84 es un supuesto didáctico explícito. Los datos públicos irregulares se grillan linealmente sin igualar alturas; sus profundidades solo comprueban el flujo de software. No validan profundidad geológica ni plano común de observación. La recuperación sintética aporta las comprobaciones de precisión numérica.

Fundamento primario: [Reid y colaboradores (1990), Euler](https://www.reid-geophys.co.uk/wp-content/uploads/2017/11/Reid-et-al-1990.pdf), [Boschetti y colaboradores, análisis multiescala](https://www.per.marine.csiro.au/staff/Fabio.Boschetti/papers/Wavelet%20based%20inversion%20of%20gravity%20data.pdf), [tutorial gravimétrico Fatiando](https://www.fatiando.org/tutorials/notebooks/gravity-processing.html). Las políticas conservadoras de conexión y agrupación son decisiones de implementación de TerraWorkbench.

## Capturas y atribución de datos

Las capas reciben renderizadores nativos 2D y 3D con Z absoluta. Los vínculos aceptados son verdes; los ambiguos, naranjas. Se comprobó configuración del renderizador y exportación de geometría fuera de pantalla; no se probó una escena GPU interactiva.

![Controles de conexión QGIS](../assets/potential_structure/qgis-es.png)

![Revisión de robustez en Desktop instalado](../assets/potential_structure/desktop-es.png)

![Diagnóstico público GRAV por continuación](../assets/potential_structure/GRAV-worms-3d.png)

![Diagnóstico público MAG por continuación](../assets/potential_structure/MAG-worms-3d.png)

Las figuras derivan de [Bushveld](https://github.com/fatiando-data/bushveld-gravity), Santiago R. Soler y Leonardo Uieda, CC BY 4.0, originales NOAA/ETOPO1 de dominio público; y de [magnetometría británica](https://github.com/fatiando-data/britain-magnetic), Fatiando a Terra, CC BY 4.0, con materiales del British Geological Survey © UKRI 2021 bajo Open Government Licence. La compilación británica convierte explícitamente su datum a WGS84. Aquí se añadieron recorte, proyección, interpolación lineal, continuación y conexión conservadora. Son ejemplos de procesamiento sin profundidad geológica verificada independientemente.

[Solución de problemas · La FFT produce un borde falso y rizado](troubleshooting.md#la-fft-produce-un-borde-falso-y-rizado)
