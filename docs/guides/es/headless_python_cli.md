# Flujos sin QGIS con Python y la CLI

[English](../en/headless_python_cli.md) · [Español](../es/headless_python_cli.md) · [Português](../pt/headless_python_cli.md)

Los informes de flujo de trabajo HTML usan rótulos en inglés. La ayuda de la CLI y los títulos predeterminados de perfiles también están en inglés. La opción de idioma de la CLI localiza los rótulos generados en mapas y magnetogramas.

Ejecuta flujos versionados en terminal, servidor o cuaderno con la [distribución TerraWorkbench en PyPI](https://pypi.org/project/terraworkbench/). El paquete se instala como **terraworkbench** y se importa como **terraworkbench_core**.

## 1. Instalar y comprobar los motores

Usa un entorno aislado. La base requiere Python 3.10 o posterior. Para inversión y lineamientos, usa Python 3.11 o posterior.

    python -m pip install terraworkbench

Para este recorrido, instala los extras de almacenamiento, coordenadas, exportación e inversión.

    python -m pip install "terraworkbench[storage,tables,coordinates,export,inversion]"

Para una instalación más amplia, elige el extra all.

    python -m pip install "terraworkbench[all]"

| Extra | Capacidad |
| --- | --- |
| **storage** | PyArrow y Parquet para canales versionados |
| **tables** | pandas para procesamiento tabular |
| **coordinates** | pyproj para sistemas y transformaciones de coordenadas |
| **harmonica** | Harmonica para modelado y correcciones de campos potenciales |
| **inversion** | SimPEG, discretize y choclo para modelado 3D |
| **lineaments** | MIRAGE para extraer lineamientos |
| **documentation** | Matplotlib para exportar figuras sin interfaz gráfica |
| **all** | Todos los extras salvo **native-export**, de instalación separada |
| **export** | Rasterio y Fiona para exportar rásteres y vectores portables |

Ejecuta **terraworkbench** para consultar versión, comandos y estado de los motores. **ok** indica que se encontró el módulo y **-** indica que falta. Una ejecución comprueba que el motor puede cargarse y calcular. **terraworkbench info** emite JSON con la API y el catálogo de operaciones. La comprobación de recetas se hace con **terraworkbench validate** en lugar de un subcomando **check**.

El ejemplo completo usa el código fuente de TerraWorkbench 1.3. La rueda 1.2.0.post1 admite el saludo, la importación, la validación y la inversión autónoma. Para mínima curvatura conectada, repetición ternaria y anexión, usa una copia de trabajo que incluya la implementación 1.3. Conserva las dependencias instaladas arriba. Trabaja en una carpeta con permiso de escritura, añade esa copia a la ruta de búsqueda de módulos de Python y sustituye cada comando **terraworkbench** de abajo por **python -m terraworkbench_core**. Comprueba qué código se importó con **python -c "import terraworkbench_core; print(terraworkbench_core.__file__)"**.

Para ejecutar solo la gravedad con PyPI 1.2.0.post1, sigue los pasos 2–4 y guarda solo la receta gravimétrica. En **gravity-steps.json**, cambia **method** a **idw**, sustituye **blanking_distance** por **search_radius** con 125 y añade **neighbours** con 8. En **pin_recipes.py**, usa **("gravity",)** como lista de recetas y ejecuta solo los comandos de gravedad del paso 3. El saludo indica la versión del núcleo. Usa **python -m pip show terraworkbench** para consultar la versión distribuida.

Por ejemplo, configura **PYTHONPATH** en la terminal. Sustituye la ruta por la ubicación de tu copia.

    export PYTHONPATH=/path/to/TerraWorkbench

En PowerShell, configura la misma variable con esta sintaxis.

    $env:PYTHONPATH = 'path/to/TerraWorkbench'

## 2. Importar un CSV a una carpeta de trabajo versionada

Guarda el bloque como **make_inputs.py** y ejecuta **python make_inputs.py** en una carpeta nueva. Genera dos días sintéticos y **import.json**, con tipos, roles y unidades. Las coordenadas y cotas están en metros, el CRS es EPSG:32631 y las observaciones de gravedad y sus desviaciones estándar están en mGal. Las tasas sintéticas representan ventanas corregidas antes de convertirlas a concentraciones.

    import csv
    import json
    import math
    from pathlib import Path

    columns = [
        ("x", "float", "x", "m"), ("y", "float", "y", "m"),
        ("z", "float", "height_orthometric", "m"), ("line", "text", "line", ""),
        ("seconds", "float", "time", "s"), ("bouguer", "float", "", "mGal"),
        ("regional", "float", "", "mGal"), ("sigma", "float", "", "mGal"),
        ("k_cps", "float", "", "cps"), ("th_cps", "float", "", "cps"),
        ("u_cps", "float", "", "cps"),
    ]
    options = {"columns": [dict(name=n, data_type=t, role=r, unit=u)
                           for n, t, r, u in columns]}
    Path("import.json").write_text(json.dumps(options, indent=2), encoding="utf-8")
    rows = []
    for j in range(4):
        for i in range(11):
            x, y = 500000 + 50*i, 5100000 + 100*j
            anomaly = 1.4 * math.exp(-((i-5)**2 + (2*j-3)**2) / 12)
            rows.append([x, y, 100, f"L{j+1}", i, 8 + anomaly, 8, 0.15,
                         90 + 8*math.sin(i/3), 35+j+i, 19+j+i/3])
    for name, block in (("survey.csv", rows), ("day2.csv", [
        [x, y+400, z, "D2-"+line, seconds+86400, *data]
        for x, y, z, line, seconds, *data in rows
    ])):
        with Path(name).open("w", newline="", encoding="utf-8") as file:
            writer = csv.writer(file)
            writer.writerow([item[0] for item in columns])
            writer.writerows(block)

Usa una terminal que redirija la salida estándar como UTF-8, como Bash o PowerShell 7. En Windows PowerShell 5.1, usa **| Out-File -Encoding utf8** en vez de **>**.

    terraworkbench import survey.csv --workspace workspace --options import.json > import-result.json

Conserva el JSON con el identificador de la base. La importación declara los roles de coordenadas y los trabajos de abajo declaran explícitamente el CRS proyectado.

## 3. Validar y ejecutar recetas conectadas

Guarda los pasos gravimétricos como **gravity-steps.json**. El primer paso resta el canal regional. El segundo recibe ese resultado mediante **@local.value** y escribe un GeoTIFF en mGal con mínima curvatura y máscara.

    [
      {
        "id": "local",
        "operation": "formula",
        "channels": {"value": "bouguer", "reference": "regional"},
        "parameters": {"expression": "c('value') - c('reference')", "unit": "mGal"}
      },
      {
        "id": "grid",
        "operation": "grid",
        "channels": {"value": "@local.value", "x": "x", "y": "y"},
        "parameters": {"crs": "EPSG:32631", "method": "minimum_curvature",
                       "cell_size": 50, "blanking_distance": 125, "unit": "mGal"}
      }
    ]

Guarda los pasos radiométricos como **radiometry-steps.json**. Para datos de campo, sustituye las sensibilidades ilustrativas por la calibración de tu instrumento. El paso de grilla usa las tres concentraciones anteriores, una ventana Hann y cotas fijas para K/eTh/eU.

    [
      {
        "id": "calibrate",
        "operation": "rad_concentration",
        "channels": {"k": "k_cps", "th": "th_cps", "u": "u_cps"},
        "parameters": {"sensitivity_k": 45, "sensitivity_th": 8, "sensitivity_u": 10}
      },
      {
        "id": "ternary",
        "operation": "grid",
        "channels": {"value": "@calibrate.k", "th": "@calibrate.th",
                     "u": "@calibrate.u", "x": "x", "y": "y",
                     "line": "line", "time": "seconds"},
        "parameters": {"crs": "EPSG:32631", "method": "idw",
                       "cell_size": 50, "search_radius": 125, "neighbours": 8,
                       "pre_grid_smooth": "hann", "smooth_samples": 5,
                       "smooth_gap_seconds": 2, "smooth_gap_m": 100,
                       "unit": "%", "ternary_stretch": "physical",
                       "ternary_limits": [[0, 3], [0, 10], [0, 6]]}
      }
    ]

Guarda el siguiente bloque como **pin_recipes.py** y ejecuta **python pin_recipes.py**. Escribe las recetas JSON completas con el identificador de base y las versiones de entrada. Conserva las recetas junto a la carpeta de trabajo para repetir la ejecución.

    import json
    from pathlib import Path
    from terraworkbench_core import api

    database = json.loads(Path("import-result.json").read_text(encoding="utf-8-sig"))["database_id"]
    store = api.SurveyStore("workspace")
    for name in ("gravity", "radiometry"):
        steps = json.loads(Path(name + "-steps.json").read_text(encoding="utf-8"))
        plan = api.create_survey_job(store, database, steps)
        Path(name + "-job.json").write_text(json.dumps(plan, indent=2), encoding="utf-8")

Valida cada receta con versiones fijadas antes de ejecutarla.

    terraworkbench validate gravity-job.json
    terraworkbench run gravity-job.json --workspace workspace > gravity-result.json
    terraworkbench validate radiometry-job.json
    terraworkbench run radiometry-job.json --workspace workspace > radiometry-result.json

El resultado lista rutas relativas a la carpeta de trabajo. Consulta **details.raster** para la grilla de gravedad y **details.ternary_raster** para RGBA en el paso correspondiente. El comando autónomo **terraworkbench grid** evalúa mínima curvatura sobre ejes métricos explícitos y devuelve valores JSON. El paso conectado **Grilla** del ejemplo escribe el GeoTIFF con historial portable.

## 4. Invertir las observaciones gravimétricas originales

Guarda el bloque como **prepare_invert.py** y ejecuta **python prepare_invert.py**. El NPZ declara coordenadas con cota positiva hacia arriba, observaciones en mGal, desviaciones estándar positivas y la predicción regional. El motor resta esa predicción de las observaciones originales. La receta fija el CRS proyectado y la convención de gravedad positiva hacia abajo.

    import json
    from pathlib import Path
    import numpy as np

    data = np.genfromtxt(
        "survey.csv", delimiter=",", names=True, usecols=(0, 1, 2, 5, 6, 7)
    )
    xyz = np.column_stack([data[name] for name in ("x", "y", "z")])
    np.savez("gravity-data.npz", xyz=xyz, observed=data["bouguer"],
             standard_deviation=data["sigma"], regional_prediction=data["regional"])
    options = {"crs": "EPSG:32631", "cell_xy": 100, "cell_z": 50, "depth": 250,
               "padding": 2, "iterations": 8, "max_cells": 5000,
               "gravity_component": "down"}
    Path("invert.json").write_text(json.dumps(options, indent=2), encoding="utf-8")

Pasa el NPZ y la receta numérica a la inversión en una carpeta de salida nueva.

    terraworkbench invert --kind gravity --input gravity-data.npz --recipe invert.json --output inversion > inversion-result.json

Consulta el ajuste en **run.json** y los valores observados, predichos y residuos en **data.csv**. Conserva **model.npz** para el visor QGIS y **model.vtk** para un visor externo compatible. Interpreta el resultado según los supuestos de [profundidad de fuentes e inversión](depth_inversion.md).

## 5. Leer el historial portable, repetir RGBA y anexar un día desde Python

Ejecuta el bloque en la misma carpeta con el núcleo 1.3. Lee los metadatos del GeoTIFF con Rasterio, recupera la receta conectada, ejecuta **run_survey_job** con las mismas versiones y comprueba la igualdad de píxeles en las cuatro bandas. Anexa el nuevo día después de repetir la receta. El CSV diario incluye todos los canales originales. Aquí **allow_missing_channels=True** deja nulos los canales derivados en las nuevas filas. **append_file** valida el esquema existente y devuelve el conteo de filas añadidas y las nuevas versiones. Guarda otra receta con las versiones nuevas para usar las observaciones anexadas.

    import json
    from pathlib import Path

    import numpy as np
    import rasterio
    from terraworkbench_core import api, provenance
    from terraworkbench_core.survey_job_radiometry import ternary_recipe_from_history

    def read_history(path):
        with rasterio.open(path) as raster:
            tags = raster.tags(ns=provenance.DOMAIN)
        return provenance.decode(tags["TW_PROVENANCE"], tags["TW_PROVENANCE_ENCODING"])

    def product(report, step_id, key):
        entries = report["record"]["steps"]
        return next(step["details"][key] for step in entries if step["id"] == step_id)

    store = api.SurveyStore("workspace")
    gravity = json.loads(Path("gravity-result.json").read_text(encoding="utf-8-sig"))
    scalar = store.root / product(gravity, "grid", "raster")
    with rasterio.open(scalar) as raster:
        print(raster.crs, raster.units)
    print(len(read_history(scalar)["steps"]))

    radiometry = json.loads(Path("radiometry-result.json").read_text(encoding="utf-8-sig"))
    original = store.root / product(radiometry, "ternary", "ternary_raster")
    recipe = ternary_recipe_from_history(read_history(original))
    repeated, manifest = api.run_survey_job(store, recipe)
    assert repeated["state"] == "complete"
    copy = store.root / product({"record": repeated}, "ternary", "ternary_raster")
    with rasterio.open(original) as a, rasterio.open(copy) as b:
        assert (a.crs, a.transform, a.shape, a.colorinterp) == (
            b.crs, b.transform, b.shape, b.colorinterp
        )
        np.testing.assert_array_equal(a.read(), b.read())

    raw = json.loads(Path("import.json").read_text(encoding="utf-8"))
    raw["columns"] = [api.ColumnSpec(**column) for column in raw["columns"]]
    added = store.append_file(recipe["database_id"], "day2.csv",
                              text_options=api.TextImportOptions(**raw),
                              allow_missing_channels=True)
    print(added["rows_added"], manifest)

## 6. Inspeccionar DAG de workflows y linaje sin interfaz gráfica

Core registra 127 operaciones, incluidas plot.magnetogram, plot.stacked_profiles y plot.map. Usa info --operation para consultar los metadatos y graph ports para ver las entradas obligatorias, los valores predeterminados y las claves de resultados conocidas.

Descarga la [receta de la capa gravimétrica](../../../sample_data/workflows/gravity_layer.json) como **gravity_layer.json** en tu carpeta de trabajo. Calcula la respuesta de una capa y pasa la grilla predicha a un segundo paso. Puedes inspeccionar la receta y el grafo sin ejecutar las operaciones.

    terraworkbench info --operation potential.layer_response
    terraworkbench graph ports potential.layer_response
    terraworkbench graph inspect-recipe gravity_layer.json > gravity-graph.json
    terraworkbench graph compile gravity-graph.json --output gravity-compiled.json
    terraworkbench run gravity-compiled.json --output .
    terraworkbench graph inspect-run WORKFLOW_FOLDER

**inspect-recipe** devuelve los nodos, las aristas y el orden de ejecución. Una arista de resultado indica la clave del paso anterior y el parámetro que la consume. **compile** valida las conexiones y guarda una receta nueva en orden de dependencias. **run** crea una subcarpeta única dentro de la carpeta de salida existente. Sustituye **WORKFLOW_FOLDER** por la carpeta exacta devuelta por run. **inspect-run** muestra el estado de los pasos, los hashes de los manifiestos y las dimensiones de las matrices resultantes.

Para el linaje, sustituye **DATABASE_ID** por el ID de **import-result.json** del paso 2. El primer comando muestra el historial de esa base de datos. El segundo conserva los antecedentes y descendientes del canal bouguer. Omite el filtro para ver los demás canales y ramas.

    terraworkbench lineage --workspace workspace --database DATABASE_ID
    terraworkbench lineage --workspace workspace --database DATABASE_ID --channel bouguer

Las mismas llamadas de API sirven en un cuaderno o script. El ejemplo usa la receta de la capa gravimétrica y la carpeta de trabajo del paso 2. El DAG describe el cálculo previsto. El linaje sigue las versiones de canales, los pasos ejecutados y los productos registrados.

    from pathlib import Path
    import json
    from terraworkbench_core import api

    plan = json.loads(Path("gravity_layer.json").read_text(encoding="utf-8"))
    ports = api.operation_signature_ports("potential.layer_response")
    print(ports["inputs"], ports["known_outputs"])
    graph = api.recipe_to_workflow_graph(plan)
    print(graph["order"], graph["edges"])
    compiled = api.workflow_graph_to_recipe(graph["nodes"], graph["edges"])
    run = api.run_core_workflow(json.dumps(compiled), ".")
    print(api.inspect_workflow_run(run["folder"])["status"])

    catalogue_id = json.loads(Path("import-result.json").read_text(
        encoding="utf-8-sig"))["database_id"]
    store = api.SurveyStore("workspace")
    lineage = api.build_workspace_lineage_graph(store, catalogue_id)
    print(api.filter_workspace_lineage_graph(lineage, "bouguer")["edges"])

### Generar informes y barrer un parámetro

Exporta la ejecución guardada como un HTML autónomo. El informe enlaza los nodos del grafo con sus pasos, permite copiar hashes SHA-256 e incluye las figuras PNG disponibles. Usa **--no-figures** para omitir las vistas previas.

    terraworkbench report WORKFLOW_FOLDER --output gravity-report.html

El barrido reutiliza la receta y la ejecuta para cada valor. Este ejemplo cambia en metros la profundidad al techo del paso response y registra cada resultado y estado en sweep.json. Pasa **--input ARRAYS.npz** si la receta usa matrices externas.

    terraworkbench sweep gravity_layer.json --step response --parameter top_depth_m --values "[5,10,20]" --output .

## 7. Exportar magnetogramas, perfiles apilados y mapas

Instala el extra **documentation** para disponer de Matplotlib. Usa PNG para figuras ráster con una resolución definida y SVG o PDF para texto y líneas escalables. Una grilla escalar puede conservar una imagen ráster dentro de un archivo vectorial. La resolución predeterminada es de 300 ppp.

    python -m pip install "terraworkbench[documentation]"

Guarda el siguiente bloque como **make_figures.py** y ejecuta **python make_figures.py** en tu carpeta de trabajo. Genera una grilla magnética sintética, dos perfiles sobre un eje de distancia común y una receta GeoRamp. También produce una figura de cada tipo con la API pública de Python.

    from pathlib import Path
    import json
    import numpy as np
    from terraworkbench_core import api

    x = [500000, 500025, 500050]
    y = [5100000, 5100025, 5100050]
    values = [[-8, -2, 3], [-4, 5, 8], [0, 3, 10]]
    distance = [0, 25, 50]
    series = [[-8, -2, 3], [-4, 5, 8]]
    grid = {"values": values, "x_axis": x, "y_axis": y}
    recipe = {
        "format": "georamp-recipe", "version": 1, "ramp": "blue_white_red",
        "method": "linear", "render": "continuous", "invert": False,
        "band": 1, "bins": 39, "sigma": 2, "shift_log": False,
        "compact_legend": False, "manual_limits": [-10, 10]
    }

    Path("magnetic-grid.json").write_text(json.dumps(grid), encoding="utf-8")
    Path("signed-colors.json").write_text(json.dumps(recipe), encoding="utf-8")
    np.savez("survey-figures.npz", **grid, distance=distance, series=series)

    print(api.render_magnetogram(values, x, y, "magnetogram-python.png",
                                 contours=True, dpi=300))
    print(api.render_stacked_profiles(distance, series, "profiles-python.svg",
                                      labels=["L1", "L2"], ylabel="Amplitude (nT)"))
    print(api.render_map(values, x, y, "map-python.pdf", units="nT",
                         georamp_recipe="signed-colors.json", hillshade=True))

En la grilla, cada fila corresponde a una coordenada y, y cada columna a una coordenada x. Indica los centros de celda proyectados en metros, en orden estrictamente ascendente o descendente. Proyecta o transforma las coordenadas antes de graficar. Para los perfiles, indica una serie o varias filas con un valor por distancia, o un objeto JSON que asocie rótulos de leyenda con series. null en JSON y NaN en NPZ indican huecos. Los metadatos JSON opcionales son descriptivos. Define el título, las unidades y los rótulos de ejes mediante las opciones de la figura.

Los tres renderizadores aceptan ambos formatos de entrada. Estos comandos reutilizan los archivos generados por el script. Elige un nombre de salida que esté libre dentro de una carpeta existente.

    terraworkbench render magnetogram magnetic-grid.json --output magnetogram.png --ramp classic_geophysics --title "Magnetic anomaly" --units nT --contours --hillshade --azimuth 45 --altitude 35 --dpi 300 --subtitle "Residual field" --source "Synthetic grid"
    terraworkbench render profiles survey-figures.npz --output profiles.svg --title "Traverse profiles" --xlabel "Distance (m)" --ylabel "Amplitude (nT)" --dpi 300
    terraworkbench render map magnetic-grid.json --output magnetic-map.pdf --georamp-recipe signed-colors.json --hillshade --title "Magnetic map" --units nT --dpi 300

En magnetogramas y mapas, --hillshade activa el sombreado. Define --azimuth y --altitude en grados para controlar la dirección de la luz. Sus valores predeterminados son 315° y 45°, respectivamente.

Por defecto, ambos comandos de mapas añaden un marco con coordenadas en los cuatro lados. Las marcas del eje norte se giran para facilitar la lectura. En una cuadrícula métrica, el marco incluye flecha de norte y barra de escala en metros o kilómetros. **--crs** identifica el sistema de coordenadas de entrada, **--subtitle** añade contexto y **--source** identifica la fuente. Los metadatos JSON incluyen el CRS. Si se omite, el pie indica coordenadas cartesianas locales en metros. **--no-frame** usa ejes sencillos. Los parámetros de Python son **crs**, **subtitle**, **source**, **map_frame**, **north_arrow** y **scale_bar**.

Pasa **--georamp-recipe** para reutilizar la paleta y el estiramiento de un archivo JSON GeoRamp v1.

El magnetograma usa classic_geophysics y nT de forma predeterminada. Los perfiles comparten ejes y usan tab10 para los colores de las líneas. El mapa usa viridis con la etiqueta de unidades vacía. El sombreado realza los gradientes de la grilla suministrada y cambia sus colores de presentación. Para un mapa gravimétrico, indica mGal y usa la grilla de gravedad correspondiente.

El JSON resultante incluye la ruta, el formato, los límites de color o amplitud y la paleta. En PNG también se indican las dimensiones en píxeles. Reutilizar un nombre de figura existente produce un error de E/S. Revisa ejes, unidades y límites de color antes de incorporar la figura a un informe.

### Exportar desde una receta Core encadenada

Guarda el bloque como **figures-workflow.json**. Usa el NPZ creado arriba. El paso del mapa recibe la respuesta gravimétrica predicha por el paso de modelado anterior. El magnetograma y los perfiles usan datos sintéticos que representan observaciones guardadas en el NPZ. Las rutas de las figuras se interpretan desde la carpeta actual. Elige archivos distintos a los de las exportaciones previas y a la carpeta del trabajo.

    {
      "steps": [
        {
          "id": "response",
          "operation": "potential.layer_response",
          "parameters": {"values": [[-50, 100, -50], [-50, 100, -50], [-50, 100, -50]],
                         "spacing": [25, 25], "kind": "density",
                         "top_depth_m": 10, "thickness_m": 50}
        },
        {
          "id": "map",
          "operation": "plot.map",
          "parameters": {"values": {"$result": ["response", "predicted"]},
                         "x_axis": {"$array": "x_axis"}, "y_axis": {"$array": "y_axis"},
                         "output_path": "gravity-workflow.pdf", "units": "mGal"}
        },
        {
          "id": "magnetogram",
          "operation": "plot.magnetogram",
          "parameters": {"values": {"$array": "values"}, "x_axis": {"$array": "x_axis"},
                         "y_axis": {"$array": "y_axis"}, "output_path": "mag-workflow.png",
                         "georamp_recipe": "signed-colors.json", "contours": true}
        },
        {
          "id": "profiles",
          "operation": "plot.stacked_profiles",
          "parameters": {"distance": {"$array": "distance"}, "series": {"$array": "series"},
                         "output_path": "profiles-workflow.svg", "ylabel": "Amplitude (nT)"}
        }
      ]
    }

Ejecuta la receta guardada desde la carpeta que contiene el NPZ y la receta de color.

    terraworkbench run figures-workflow.json --input survey-figures.npz --output .

### Nortes geodésicos y opciones de lámina

En **Processing → TerraWorkbench → Diseños de campaña**, **Exportar lámina geofísica** y **Exportar magnetograma** generan PNG, SVG o PDF a partir de una banda de un ráster regular sin rotación. La banda predeterminada es la primera. Los rótulos siguen el idioma de TerraWorkbench y, en modo automático, la configuración regional de QGIS. En Python se usa **language="es"** y en la CLI, **--language es**. Ambos usan inglés de forma predeterminada y conservan los títulos, subtítulos y créditos de fuente suministrados.

**Orientación de página** ofrece **Automática** (valor predeterminado), **Apaisada** y **Vertical**. En Python, **page_orientation** y, en la CLI, **--page-orientation** admiten **auto**, **landscape** y **portrait**. Con el marco cartográfico activo, el modo automático elige la orientación que permite el mapa más grande conservando su proporción original. En mapas anchos, el mapa y la barra de color horizontal se centran como conjunto.

El diagrama distingue el norte verdadero, el norte de cuadrícula y, si hay declinación disponible, el norte magnético. La convergencia γ se calcula en el centro del mapa con un CRS proyectado verificable. En Processing, **Fecha del levantamiento** admite AAAA-MM-DD o DD/MM/AAAA. Su valor predeterminado, **auto**, busca la fecha de adquisición o de inicio del levantamiento en los metadatos y en el XML de origen. Se prioriza una fecha de adquisición única. Si falta, se busca una fecha de inicio única. El cálculo automático omite IGRF si hay varias fechas distintas en el conjunto que tiene prioridad o si falta una fecha válida. Un campo vacío omite la consulta a IGRF. En Python y la CLI se indica una fecha completa con **survey_date** o **--survey-date** en formato AAAA-MM-DD. IGRF evalúa la declinación D a altura elipsoidal cero cuando el modelo está disponible.

La declinación manual (**DECLINATION_DEG**, **declination_deg** o **--declination-deg**) tiene prioridad y se expresa en grados positivos hacia el este. **ANNUAL_CHANGE_DEG**, **annual_change_deg** o **--annual-change-deg** expresa la variación anual manual en grados por año con signo. El ángulo desde el norte de cuadrícula hasta el norte magnético es D − γ. Los rayos se dibujan de forma esquemática. En coordenadas geográficas, la escala varía con la latitud y se omite la barra de escala métrica.

En Processing la selección del preajuste es automática. En Python se activa con **preset="auto"** y en la CLI, con **--preset auto**. Se intenta identificar el producto por el nombre de origen y después por el título. El ángulo de inclinación de la señal (tilt) tiene prioridad sobre la señal analítica, el gradiente horizontal y las derivadas verticales, seguidos por la anomalía residual y el campo de origen. La continuación conserva el estilo del producto de origen. Las derivadas gravimétricas usan unidades acordes con su orden cuando se identifica el campo. Las unidades explícitas tienen prioridad. En la CLI, el nombre del archivo de entrada identifica el producto para la selección automática. **--source** indica el crédito de la lámina.

Los preajustes **bouguer** e **isostasy** usan la paleta **blue_white_red** y unidades de mGal. **bouguer** toma por defecto los percentiles 2 y 98. **isostasy**, cuyo alias es **isobouguer**, amplía esos límites para que sean simétricos respecto de cero. Los títulos predeterminados son **Anomalía de Bouguer**, **Anomalía isostática residual** e **Intensidad magnética residual** para **rmi**. El preajuste **free_air** usa la rampa y los límites de Bouguer y su título predeterminado es **Anomalía de aire libre**.

## 8. Compartir paletas y recetas portables de GeoRamp

[GeoRamp](https://github.com/jordan-zav/GeoRamp) es el proyecto complementario para la representación científica con color. Core incluye 27 paletas, entre ellas classic_geophysics e intense_geophysics para imágenes magnéticas, blue_white_red para anomalías con signo, viridis para campos secuenciales y terrain para elevación. Ejecuta **terraworkbench ramps** o llama a **api.list_color_ramps()** para consultar los nombres disponibles en tu entorno.

Un JSON **georamp-recipe v1** guarda el nombre de la paleta o sus puntos de color personalizados, el estiramiento, la inversión y el modo continuo o discreto. El ejemplo fija los límites en −10 y 10. Para comparar campañas, usa las mismas unidades físicas y los mismos límites fijos. Sin receta, los renderizadores de grillas usan por defecto los percentiles 2 y 98. La paleta de la receta tiene prioridad sobre --ramp.

La CLI y el Core de Python usan los módulos de Python de **georamp** para las definiciones de paletas, la validación y las funciones auxiliares compatibles cuando se pueden importar. Core incluye un motor NumPy compatible para uso autónomo. Carga la receta con **api.load_georamp_recipe** y aplica el color con **api.apply_color_ramp** a una matriz 2D para obtener RGBA de tipo uint8, con transparencia en las celdas sin datos.

    from terraworkbench_core import api

    recipe = api.load_georamp_recipe("signed-colors.json")
    colors = api.apply_color_ramp([[-8, 0, 8]], recipe=recipe)
    print(colors["rgba"].shape, colors["vmin"], colors["vmax"])

Instala GeoRamp por separado para editar y exportar recetas. En un entorno con su paquete Python, también puedes validar directamente la configuración guardada.

    from pathlib import Path
    import json
    from georamp import recipes

    print(recipes.validate_recipe(json.loads(Path("signed-colors.json").read_text(
        encoding="utf-8")))

En TerraWorkbench Desktop, el motor de visualización acepta nombres de paletas y rutas a recetas GeoRamp mediante **ColormapSpec**. Algunos nombres de Desktop conservan sus tablas de color históricas. Para aplicar una receta portable en QGIS, activa el complemento, abre **Ajustar colores (GeoRamp)** para el ráster y carga el JSON en el diálogo de GeoRamp. Si GeoRamp está ausente, TerraWorkbench puede aplicar su estilo habitual de QGIS a los productos de una sola banda. Conserva la receta junto a los datos y la figura para reutilizarla.

## Continuar con ejemplos y cuadernos

Scripts de Python

- [guide_gravity_workflow.py](../../../examples/manual/api/guide_gravity_workflow.py)
- [guide_radiometry_workflow.py](../../../examples/manual/api/guide_radiometry_workflow.py)
- [guide_magnetic_processing.py](../../../examples/manual/api/guide_magnetic_processing.py)
- [guide_search_iii_kemess.py](../../../examples/manual/api/guide_search_iii_kemess.py)

Cuadernos Jupyter

- [01. Importar y explorar](../../../notebooks/01_import_explore.ipynb)
- [02. Control de calidad e IGRF](../../../notebooks/02_qc_igrf.ipynb)
- [03. Nivelación y micronivelación](../../../notebooks/03_level_microlevel.ipynb)
- [04. Grillado y filtros](../../../notebooks/04_gridding_filters.ipynb)
- [05. Profundidad e inversión](../../../notebooks/05_depth_inversion.ipynb)
- [06. Recorrido de flujos](../../../notebooks/06_workflow_tour.ipynb)
- [07. Search III en Kemess](../../../notebooks/07_search_iii_kemess.ipynb)
- [08. Red gravimétrica, Bouguer e inversión](../../../notebooks/08_gravity_network_bouguer_inversion.ipynb)
- [09. Radiometría y mapas ternarios](../../../notebooks/09_radiometry_iaea_ternary.ipynb)

[Capítulo 25 y su referencia API](../../manuals/es/25_api_workflows.md) · [← Índice de flujos](README.md)
