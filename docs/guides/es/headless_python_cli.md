# Flujos sin QGIS con Python y la CLI

[English](../en/headless_python_cli.md) · [Español](../es/headless_python_cli.md) · [Português](../pt/headless_python_cli.md)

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
