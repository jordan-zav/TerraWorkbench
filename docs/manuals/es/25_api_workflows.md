# 25. API Python, trabajos y flujos reproducibles

[English](../en/25_api_workflows.md) · [Español](../es/25_api_workflows.md) · [Português](../pt/25_api_fluxos.md)

## Tres niveles de ejecución

| Entrada | Resultado | Uso |
| --- | --- | --- |
| Función del módulo | Arrays o estructuras en memoria | Integración especializada |
| run_operation | Resultado y envoltorio de procedencia | Operaciones registradas |
| run_core_job / run_core_workflow | Carpeta de artefactos tipados | Ejecución y recarga reproducibles |

list_operations consulta el catálogo sin importar motores opcionales. operation_info consulta contrato y metadatos de una operación. No es necesario levantar un servidor REST. El paquete científico no importa Qt o QGIS; la captura de interfaz utiliza su runtime separado.

Ejemplo de descubrimiento:

    from terraworkbench_core.api import list_operations
    catalogo = list_operations()
    for entrada in catalogo:
        print(entrada["id"], entrada["domain"])

Core registra 127 operaciones, incluidas las tres operaciones plot. La [referencia generada](../../reference/api/es.md) vincula cada entrada con su función y módulo. La cantidad de entradas no es la cantidad de métodos independientes: algunas son adaptadores de kernels o procesos relacionados.

## Procedencia y alcance de hashes

run_operation registra parámetros explícitos, hash del módulo implementador, versiones, tiempos UTC y estado. Los valores predeterminados omitidos, estado de callbacks, archivos externos y dependencias transitivas no quedan cubiertos automáticamente por el mismo hash. Una huella de contenido detecta diferencias, pero no es firma digital ni certificado científico.

run_core_job requiere una carpeta de salida existente. Publica el par de manifiesto y arrays mediante una carpeta única; conserva parciales ante fallo o cancelación. load_core_job recarga y verifica la estructura tipada sin volver a ejecutar el método. Un solver con success falso queda como not_converged.

## Encadenar operaciones

Un workflow contiene steps; cada paso tiene id, operation y parameters. Una referencia $array identifica un array del NPZ de entrada. Una referencia $result contiene una lista con paso anterior y claves/índices de su resultado científico. No permite referencias futuras ni ejecutar código Python desde JSON.

Las matrices se copian al entregarlas al siguiente paso. Esto protege resultados previos, pero puede aumentar memoria. El ejecutor limita a 16 pasos, receta de 1 MiB y presupuestos de arrays declarados. Para bases grandes, usar lotes y canales en lugar de empaquetar toda la base en NPZ.

La cancelación es cooperativa; solo puede interrumpirse en puntos soportados por el kernel. Un proceso que está dentro de una llamada nativa larga no responde necesariamente de inmediato. La cadena se detiene ante fallo, cancelación o falta de convergencia y conserva evidencia parcial.

Ver [workflows](../../guides/technical/core_workflows.md), [ejemplo artificial de capa](../../../sample_data/workflows/gravity_layer.json), [ejecutor](../../../terraworkbench_core/operation_jobs.py) y [recetas](../../../terraworkbench_core/operation_workflows.py).

## Editor visual de procesos Core

1. Añada la [anomalía magnética sintética](../../../sample_data/synthetic/synthetic_magnetic_anomaly.tif) al proyecto de QGIS. Abra **Ráster → TerraWorkbench → Editor de grafos…**. El editor también se abre desde **Procesos geofísicos… → Ejecutar flujo guardado…**. En Desktop, abra **Levantamiento → Grafo de procesos Core…** para recetas con matrices incluidas o de un NPZ.
2. Seleccione **magnetic_raster_phase** y pulse **Cargar plantilla**. Seleccione el nodo pendiente **magnetic · values**, pulse **Vincular capa ráster…**, elija la capa sintética y la banda **1**, y confirme el componente **values**. El editor también vincula **magnetic · spacing**, que alimenta ambas operaciones. La receta aplica un filtro radial de paso bajo y calcula atributos de fase monogénica sobre la salida.
3. En un grafo nuevo, **Añadir capa ráster…** crea los nodos **values** y **spacing**. Conéctelos a los puertos correspondientes. **Añadir canal…** usa un espacio de levantamiento abierto. Elija la base, el canal y la versión. Para usar una sola línea, introduzca su identificador exacto. Si hay geometría, **x** e **y** conservan las mismas filas que **values**.

   El lector ráster usa una fuente GDAL local. Si el proveedor no admite lectura directa, guarde la capa como GeoTIFF local antes de vincularla.

![Editor de grafos de QGIS con el ráster magnético sintético vinculado y los pasos de filtrado y fase](../assets/es/core-workflow-graph.png)

En el editor de grafos, abre **Receta JSON** y elige **Exportar diagrama…**. Selecciona SVG o PNG en el cuadro de guardado. Se exporta la receta válida que tienes abierta, incluidos los cambios sin guardar. Los números de las flechas remiten a la lista de puertos conectados. Las tarjetas muestran la operación y los parámetros principales.

![Diagrama exportado de la receta de filtrado magnético y fase](../assets/es/core-workflow-recipe-diagram.png)

4. Elija una **Carpeta de salida** existente y pulse **Ejecutar flujo**. Las entradas vinculadas se guardan en una subcarpeta como **inputs.npz** y **provenance.json**, con hashes SHA-256. En el Core, las filas y columnas del ráster crecen hacia el norte y el este, con espaciados positivos en ese orden. Las celdas NoData cuentan para el límite de entrada y se conservan como NaN. Las operaciones que requieren grillas completas pueden rechazarlas. El filtro y el cálculo de fase requieren un CRS proyectado en metros.
5. Seleccione **phase** y luego **phase_symmetry** en **Ejecución y salidas**. Pulse **Cargar como capa**. El GeoTIFF se añade al proyecto con el CRS, la geotransformación y el orden de filas originales. La acción muestra el motivo si el paso seleccionado no tiene una salida de forma compatible. **Exportar reporte HTML…** guarda el informe de la ejecución.

![Paso de fase completado con phase_symmetry seleccionado y confirmación de la carga de la capa](../assets/es/core-workflow-outputs.png)

**Guardar receta…** conserva referencias como **{"$array": "magnetic · values"}**. Al abrir el JSON, las fuentes quedan pendientes hasta volver a vincularlas o suministrarlas en **NPZ de entrada (opcional)**. Para usar un NPZ existente, cree el nodo con **Añadir $array…** y la clave exacta, y conéctelo al puerto de entrada. Las matrices manuales y vinculadas se combinan si sus claves son únicas. Conserve la instantánea junto a la receta para repetir la ejecución con las mismas entradas.

## Implementación relacionada

[operations](../../../terraworkbench_core/operations.py), [operation_jobs](../../../terraworkbench_core/operation_jobs.py), [operation_workflows](../../../terraworkbench_core/operation_workflows.py)

<a id="package-api"></a>

## Paquete instalado, API estable y línea de comandos

La distribución terraworkbench instala el import terraworkbench_core y las entradas equivalentes terraworkbench y python -m terraworkbench_core. No instala QGIS, Qt ni el plugin. Los comandos lo instalan desde PyPI en un entorno aislado; desde una copia del repositorio se usa python -m pip install . Requiere Python >=3.10, NumPy >=1.23,<3 y SciPy >=1.12,<2. SciPy 1.8 no está soportado. SimPEG y MIRAGE exigen Python >=3.11; en 3.10 los marcadores excluyen los motores, sin habilitar inversión.

    python -m pip install terraworkbench
    python -m pip install "terraworkbench[storage,tables,coordinates,kml,export,inversion,lineaments]"
    python -m pip install "terraworkbench[all]"

## Extras por capacidad

| Extra | Capacidad / dependencias |
| --- | --- |
| storage | Arrow/Parquet — pyarrow |
| tables | DataFrame — pandas |
| coordinates | CRS — pyproj |
| survey-map | pyarrow, pyproj, shapely |
| kml | defusedxml, shapely, pyproj, pandas |
| vectors | Fiona + kml |
| multisensor | rasterio, geopandas, pyogrio, pyproj, shapely, Fiona, defusedxml, affine |
| wavelets | PyWavelets |
| archaeology | scikit-image, PyWavelets, rasterio, pyproj |
| inversion | SimPEG 0.25.x, discretize 0.12.x, choclo 0.3.x, pymatsolver; Python >=3.11 |
| em, electrical | inversion |
| harmonica, prisms | Harmonica 0.7.x, numba, xarray |
| borehole | lasio / LAS |
| geomagnetism | ppigrf / IGRF |
| structure | scikit-image |
| export | rasterio, Fiona, affine |
| native-export | GDAL >=3.6,<4 |
| lineaments | mirage-geo >=1.3,<2; import mirage; Python >=3.11 |
| documentation | matplotlib |
| validation | psutil |
| all | Todos los extras portables; excluye native-export |

all contiene extras portables y excluye native-export; GDAL necesita biblioteca nativa compatible previa. MIRAGE eleva NumPy a >=1.26. lineaments no incluye pesos neurales. Las wavelets de MIRAGE y DWT del núcleo son capacidades distintas. Descubrir operaciones no instala paquetes.

## Fachada pública y errores

La fachada soportada es terraworkbench_core.api: nombres de api.__all__ y métodos públicos de sus tipos exportados. Las adiciones son compatibles en 1.x; retiradas o cambios incompatibles requieren versión mayor y DeprecationWarning durante al menos una versión menor previa. Nombres privados y módulos de implementación no tienen esa garantía. py.typed y api.pyi describen la fachada tipada, sin prometer unidades comprobadas por tipos ni diccionarios exhaustivos. Los alias conservan identidad y firma. help(api.Symbol) muestra parámetros exactos; arrays NumPy y rutas Path/str siguen cada firma.

SurveyStore, ColumnSpec, TextImportOptions, inspect_text y read_channels cubren importación/almacenamiento. magnetic_line_corrections, fit_heading y fit_lag proporcionan corrección/calibración magnética; save_calibration/load_calibration conservan artefactos de aceptación. normalize_sensor_layout, fit_compensation y sensor_gradient sirven UAV. clean_crosshatch_levels y microlevel_grid nivelan. MinimumCurvatureGridder, DistanceGridder, BidirectionalGridder y SincGridder interpolan según sus contratos. apply_proposals y prepare_channel_step apoyan recetas. euler_profile, werner_profile y spi_profile interpretan perfiles. run_inversion_workflow, InversionModel, Section, load_inversion_result e inversion_review cubren inversión/revisión. extract_lineaments delega en MIRAGE.

ValueError/TypeError indican entradas inválidas; ImportError señala motores ausentes/incompatibles, incluido MirageUnavailable; OSError cubre I/O; InterruptedError es cancelación; RuntimeError cubre ejecución/solver, incluidos workflows parciales. Se conservan subclases externas. Se capturan categorías, sin comparar mensajes. No existe envoltura universal ni rollback general: tras fallo se revisan state y manifiestos.

## Ejemplo API autocontenido

Los [scripts independientes del manual y las guías](../../../examples/manual/api/README.es.md) usan los datos incluidos con el paquete instalado. Para archivos de texto, inspect_text devuelve un diccionario de sugerencias de formato. Construye TextImportOptions con entradas ColumnSpec explícitas antes de pasarlas a SurveyStore.import_file. Un paso conectado con un ID de algoritmo del catálogo QGIS requiere un grid_filter_runner del anfitrión. Las recetas independientes pueden usar un producto ráster del núcleo o llamar a apply_proposals.

Con storage instalado, el bloque completo se ejecuta en carpeta nueva sin QGIS ni datos externos. Importa 30 muestras artificiales, publica raw menos reference como canal nT versionado, comprueba valores 98–127, escribe una grilla con ejes completos y ejecuta un workflow registrado pequeño. La referencia aritmética es sintética y no calibra una base física. El procedimiento BAS real se desarrolla en el capítulo 27.

    from pathlib import Path
    import json
    import numpy as np
    from terraworkbench_core import api

    output = Path("package-example-new")
    output.mkdir(exist_ok=False)
    source = output / "survey.csv"
    source.write_text("time,raw,reference\n" + "".join(
        f"{i},{100+i},2\n" for i in range(30)), encoding="utf-8")
    store = api.SurveyStore(output / "workspace", create=True)
    options = api.TextImportOptions(columns=[
        api.ColumnSpec("time", "float", unit="s"),
        api.ColumnSpec("raw", "float", unit="nT"),
        api.ColumnSpec("reference", "float", unit="nT")])
    database = store.import_file(source, text_options=options)
    plan = api.create_survey_job(store, database, [{
        "id": "base", "operation": "formula",
        "channels": {"value": "raw", "reference": "reference"},
        "parameters": {"expression": "c('value')-c('reference')", "unit": "nT"}}])
    (output / "job.json").write_text(json.dumps(plan), encoding="utf-8")
    record, manifest = api.run_survey_job(store, plan)
    channel = record["steps"][0]["channels"]["value"]
    values = api.read_channels(store, database, [channel])[channel]
    np.testing.assert_array_equal(values, np.arange(30)+98)
    grid = dict(coordinates=[[0,0],[1,0],[0,1],[1,1]],
                values=[5,5,5,5], cell_size=1, x_axis=[0,1], y_axis=[0,1])
    (output / "grid.json").write_text(json.dumps(grid), encoding="utf-8")
    workflow = {"steps": [{"id": "response", "operation": "potential.layer_response",
        "parameters": {"values": [[1.]*4]*4, "spacing": [1.,1.], "kind": "density",
                       "top_depth_m": 0., "thickness_m": 2.}}]}
    api.validate_core_workflow(workflow)
    (output / "workflow.json").write_text(json.dumps(workflow), encoding="utf-8")
    result = api.run_core_workflow(json.dumps(workflow), output)
    print(database, channel, manifest, result["folder"])


<a id="package-cli"></a>

## Contratos y salidas CLI

El ejemplo crea package-example-new/job.json, workflow.json y grid.json. La carpeta package-example-new ya existe. Los comandos reutilizan entradas persistidas y cada ejecución crea una identidad de corrida nueva. Cambiar versiones fuente exige un plan revisado nuevo.

    terraworkbench info
    terraworkbench validate package-example-new/workflow.json
    terraworkbench grid package-example-new/grid.json
    terraworkbench run package-example-new/workflow.json --output package-example-new
    terraworkbench run package-example-new/job.json --workspace package-example-new/workspace

Las opciones de importación usan columns como lista de ColumnSpec: [{"name":"time","data_type":"float"},{"name":"raw","data_type":"float","unit":"nT"},{"name":"reference","data_type":"float","unit":"nT"}]. El objeto JSON lleva la clave columns, sin diccionario indexado por columna. La grilla declara x_axis e y_axis completos; no elige una ROI reducida silenciosa.

| Comando | Contrato |
| --- | --- |
| import INPUT --workspace PATH --options OPTIONS.json | JSON TextImportOptions; devuelve database_id |
| validate RECIPE.json | Comprueba workflow o survey-job sin ejecutar solvers |
| validate PARAMS.json --operation ID --input ARRAYS.npz | Resuelve arrays y comprueba firma registrada |
| run RECIPE.json --output FOLDER | Pasos existentes y referencias $result; destino debe existir |
| run JOB.json --workspace PATH | Trabajo con versiones exactas fijadas |
| run PARAMS.json --operation ID --output FOLDER --input ARRAYS.npz | Operación registrada mediante run_core_job |
| grid GRID.json | coordinates, values, cell_size, x_axis, y_axis, options opcional |
| invert --kind susceptibility/gravity/mvi --input INPUT.npz --recipe RECIPE.json --output PATH | Arrays xyz, observed, standard_deviation; --mesh-ubc opcional |
| info --operation ID | Metadatos y puertos de la operación |
| graph ports / inspect-recipe [--svg PATH --language CODE] / compile / inspect-run | Consultar puertos, convertir recetas a grafos, compilar grafos e inspeccionar ejecuciones |
| lineage --workspace PATH --database ID [--channel NAME] | Linaje de la base de datos y sus canales en JSON |
| report WORKFLOW_FOLDER --output REPORT.html [--no-figures] | HTML autónomo con grafo navegable, hashes y vistas previas PNG opcionales |
| sweep RECIPE.json --step ID --parameter NAME --values LIST --output FOLDER | Una ejecución guardada por valor con un manifiesto del barrido |
| ramps | Catálogo de 27 paletas con nombre |
| render magnetogram INPUT --output FIGURE [--contours] [--hillshade] [--azimuth DEG] [--altitude DEG] | Grilla magnética escalar con contornos opcionales |
| render profiles INPUT --output FIGURE [--xlabel LABEL] [--ylabel LABEL] | Uno o más perfiles con ejes comunes de distancia y amplitud |
| render map INPUT --output FIGURE [--hillshade] [--azimuth DEG] [--altitude DEG] | Grilla geofísica escalar con sombreado opcional |

El éxito emite un JSON en stdout y código 0; --help emite texto. Progreso, avisos y diagnóstico usan stderr. El fallo deja stdout sin JSON de resultado y emite error, message y exit_code en stderr, posiblemente después de avisos de bibliotecas. No se presupone que todo stderr sea un único JSON. Códigos: 2 argumentos/entradas, 3 dependencia opcional, 4 I/O, 5 ejecución, 130 cancelación. Las celdas no finitas son null JSON. Se conserva python -m terraworkbench_core.inversion. La inversión requiere carpeta nueva y no sobrescribe originales.

Los trabajos fijan versiones y solo referencian pasos anteriores. Los trabajos conectados cubren magnetometría (incluidas susceptibilidad y MVI), gravimetría (incluidas reducción, nivelación e interpolación de grillas) y [espectrometría gamma](../../guides/es/radiometry_workflow.md) (IAEA-TECDOC-1363). Los presupuestos de salida no acotan toda la memoria del solver. Menor RMS no acepta una calibración de campo ni demuestra recuperación geológica.

Para trabajar sin QGIS, se instala desde PyPI una versión de terraworkbench con las funciones de terreno, ajuste de redes y radiometría, mediante el extra all. Se puede comenzar con el [notebook de gravimetría terrestre](../../../notebooks/08_gravity_network_bouguer_inversion.ipynb) y su [script de API gravimétrica](../../../examples/manual/api/guide_gravity_workflow.py), o con el [notebook de radiometría aérea](../../../notebooks/09_radiometry_iaea_ternary.ipynb) y su [script de API radiométrica](../../../examples/manual/api/guide_radiometry_workflow.py). Los scripts usan los datos sintéticos incluidos y escriben summary.json. Los notebooks generan sus entradas y admiten datos de campo opcionales.

## Grafos de flujos de trabajo y linaje del espacio de trabajo

Consulta una operación registrada con **api.operation_signature_ports**. Convierte una receta Core en nodos y aristas con **api.recipe_to_workflow_graph(plan)**. Compila el grafo editado con **api.workflow_graph_to_recipe(graph["nodes"], graph["edges"])**. El compilador valida las conexiones dirigidas y ordena los pasos por dependencia. Después de ejecutar, **api.inspect_workflow_run(result["folder"])** lee los estados, manifiestos y descripciones de matrices guardados en disco.

En el ejemplo anterior, **store**, **database** y **channel** identifican la carpeta de trabajo y su nuevo canal en nT. El grafo de linaje incluye versiones de canales, pasos de procesamiento y productos asociados. El filtro conserva los caminos que llegan al canal elegido o salen de él.

    lineage = api.build_workspace_lineage_graph(store, database)
    selected = api.filter_workspace_lineage_graph(lineage, channel)
    print(selected["nodes"], selected["edges"])

## Informes de flujos de trabajo y barridos de parámetros

Exporta la ejecución guardada como un HTML autónomo. El informe enlaza los nodos del grafo con sus pasos, permite copiar hashes SHA-256 e incluye las figuras PNG disponibles. Usa **--no-figures** para omitir las vistas previas.

    terraworkbench report WORKFLOW_FOLDER --output gravity-report.html

El barrido reutiliza la receta y la ejecuta para cada valor. Este ejemplo cambia en metros la profundidad al techo del paso response y registra cada resultado y estado en sweep.json. Pasa **--input ARRAYS.npz** si la receta usa matrices externas.

    terraworkbench sweep gravity_layer.json --step response --parameter top_depth_m --values "[5,10,20]" --output .

    from pathlib import Path

    recipe_json = Path("gravity_layer.json").read_text(encoding="utf-8")
    api.export_workflow_report("WORKFLOW_FOLDER", "gravity-report.html")
    api.run_workflow_sweep(recipe_json, ".", step_id="response",
                           parameter="top_depth_m", values=[5, 10, 20])

## Exportar figuras y reutilizar recetas GeoRamp

Elige PNG, SVG o PDF mediante la extensión de salida. Instala el extra **documentation** para disponer de Matplotlib. Las grillas usan **values**, **x_axis** y **y_axis**, con una fila por y y una columna por x. Indica los centros de celda proyectados en metros. Los perfiles usan **distance** y **series**. Ambos admiten JSON y NPZ. La ruta de salida debe estar libre y su carpeta debe existir.

Las funciones públicas de Python **api.render_magnetogram**, **api.render_stacked_profiles** y **api.render_map** devuelven los mismos metadatos que la CLI, incluidos formato, límites y paleta. En recetas Core, usa **plot.magnetogram**, **plot.stacked_profiles** o **plot.map** con output_path explícito. Una referencia **$result** permite graficar el resultado de un cálculo anterior.

Por defecto, ambos comandos de mapas añaden un marco con coordenadas en los cuatro lados. Las marcas del eje norte se giran para facilitar la lectura. En una cuadrícula métrica, el marco incluye flecha de norte y barra de escala en metros o kilómetros. **--crs** identifica el sistema de coordenadas de entrada, **--subtitle** añade contexto y **--source** identifica la fuente. Los metadatos JSON incluyen el CRS. Si se omite, el pie indica coordenadas cartesianas locales en metros. **--no-frame** usa ejes sencillos. Los parámetros de Python son **crs**, **subtitle**, **source**, **map_frame**, **north_arrow** y **scale_bar**.

El formato JSON **georamp-recipe v1** guarda puntos de color o una paleta con nombre, el estiramiento y los límites de visualización. Indica **--georamp-recipe** en magnetogram o map, o pasa **georamp_recipe** desde Python. La paleta de la receta tiene prioridad sobre la paleta indicada por nombre. Desde Python, valida los ajustes con **api.load_georamp_recipe** y genera RGBA con **api.apply_color_ramp**. Core aprovecha el paquete georamp cuando se puede importar e incluye una implementación NumPy compatible.

Los comandos siguientes usan la grilla, los perfiles y la receta de color de la guía.

    terraworkbench ramps
    terraworkbench render magnetogram magnetic-grid.json --output magnetogram.png --units nT --contours --hillshade --azimuth 45 --altitude 35
    terraworkbench render profiles survey-figures.npz --output profiles.svg
    terraworkbench render map magnetic-grid.json --output magnetic-map.pdf --georamp-recipe signed-colors.json --units nT

En magnetogramas y mapas, --hillshade activa el sombreado. Define --azimuth y --altitude en grados para controlar la dirección de la luz. Sus valores predeterminados son 315° y 45°, respectivamente.

Consulta la [guía de Python y CLI sin interfaz gráfica](../../guides/es/headless_python_cli.md) para ver ejemplos ejecutables con JSON y NPZ, exportación de figuras y uso de recetas portables en Desktop y QGIS.

---

[Índice](README.md) · [Anterior](24_gui_qgis.md) · [Siguiente](26_recursos_desarrollo.md)

## Nortes geodésicos y opciones de lámina

En **Processing → TerraWorkbench → Diseños de campaña**, **Exportar lámina geofísica** y **Exportar magnetograma** generan PNG, SVG o PDF a partir de una banda de un ráster regular sin rotación. La banda predeterminada es la primera. Los rótulos siguen el idioma de TerraWorkbench y, en modo automático, la configuración regional de QGIS. En Python se usa **language="es"** y en la CLI, **--language es**. Ambos usan inglés de forma predeterminada y conservan los títulos, subtítulos y créditos de fuente suministrados.

**Orientación de página** ofrece **Automática** (valor predeterminado), **Apaisada** y **Vertical**. En Python, **page_orientation** y, en la CLI, **--page-orientation** admiten **auto**, **landscape** y **portrait**. Con el marco cartográfico activo, el modo automático elige la orientación que permite el mapa más grande conservando su proporción original. En mapas anchos, el mapa y la barra de color horizontal se centran como conjunto.

El diagrama distingue el norte verdadero, el norte de cuadrícula y, si hay declinación disponible, el norte magnético. La convergencia γ se calcula en el centro del mapa con un CRS proyectado verificable. En Processing, **Fecha del levantamiento** admite AAAA-MM-DD o DD/MM/AAAA. Su valor predeterminado, **auto**, busca la fecha de adquisición o de inicio del levantamiento en los metadatos y en el XML de origen. Se prioriza una fecha de adquisición única. Si falta, se busca una fecha de inicio única. El cálculo automático omite IGRF si hay varias fechas distintas en el conjunto que tiene prioridad o si falta una fecha válida. Un campo vacío omite la consulta a IGRF. En Python y la CLI se indica una fecha completa con **survey_date** o **--survey-date** en formato AAAA-MM-DD. IGRF evalúa la declinación D a altura elipsoidal cero cuando el modelo está disponible.

La declinación manual (**DECLINATION_DEG**, **declination_deg** o **--declination-deg**) tiene prioridad y se expresa en grados positivos hacia el este. **ANNUAL_CHANGE_DEG**, **annual_change_deg** o **--annual-change-deg** expresa la variación anual manual en grados por año con signo. El ángulo desde el norte de cuadrícula hasta el norte magnético es D − γ. Los rayos se dibujan de forma esquemática. En coordenadas geográficas, la escala varía con la latitud y se omite la barra de escala métrica.

En Processing la selección del preajuste es automática. En Python se activa con **preset="auto"** y en la CLI, con **--preset auto**. Se intenta identificar el producto por el nombre de origen y después por el título. El ángulo Tilt tiene prioridad sobre la amplitud del gradiente total (TGA), el gradiente horizontal y las derivadas verticales, seguidos por la anomalía residual y el campo de origen. La continuación conserva el estilo del producto de origen. Las derivadas gravimétricas usan unidades acordes con su orden cuando se identifica el campo. Las unidades explícitas tienen prioridad. En la CLI, el nombre del archivo de entrada identifica el producto para la selección automática. **--source** indica el crédito de la lámina.

Los preajustes **bouguer** e **isostasy** usan la paleta **blue_white_red** y unidades de mGal. **bouguer** toma por defecto los percentiles 2 y 98. **isostasy**, cuyo alias es **isobouguer**, amplía esos límites para que sean simétricos respecto de cero. Los títulos predeterminados son **Anomalía de Bouguer**, **Anomalía isostática residual** e **Intensidad magnética residual** para **rmi**. El preajuste **free_air** usa la rampa y los límites de Bouguer y su título predeterminado es **Anomalía de aire libre**.

Módulos de origen · [rendering](../../../terraworkbench_core/rendering.py), [geophysical_presets](../../../terraworkbench_core/geophysical_presets.py), [geodesy_diagram](../../../terraworkbench_core/geodesy_diagram.py), [survey_metadata_date](../../../terraworkbench_core/survey_metadata_date.py).

## Importaciones de compatibilidad

- [Rutas de importación compatibles](../../../compat/README.md)
