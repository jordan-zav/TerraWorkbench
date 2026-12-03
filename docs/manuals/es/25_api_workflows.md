# 25. API Python, trabajos y workflows reproducibles

[English](../en/25_api_workflows.md) · [Español](../es/25_api_workflows.md) · [Português](../pt/25_api_workflows.md)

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

La cantidad de entradas no es la cantidad de métodos independientes: algunas son adaptadores de kernels o procesos relacionados. La [referencia generada](../../reference/api/es.md) relaciona todas las entradas con sus funciones y módulos.

## Procedencia y alcance de hashes

run_operation registra parámetros explícitos, hash del módulo implementador, versiones, tiempos UTC y estado. Los defaults omitidos, estado de callbacks, archivos externos y dependencias transitivas no quedan cubiertos automáticamente por el mismo hash. Una huella de contenido detecta diferencias, pero no es firma digital ni certificado científico.

run_core_job requiere una carpeta de salida existente. Publica el par de manifiesto y arrays mediante una carpeta única; conserva parciales ante fallo o cancelación. load_core_job recarga y verifica la estructura tipada sin volver a ejecutar el método. Un solver con success falso queda como not_converged.

## Encadenar operaciones

Un workflow contiene steps; cada paso tiene id, operation y parameters. Una referencia $array identifica un array del NPZ de entrada. Una referencia $result contiene una lista con paso anterior y claves/índices de su resultado científico. No permite referencias futuras ni ejecutar código Python desde JSON.

Las matrices se copian al entregarlas al siguiente paso. Esto protege resultados previos, pero puede aumentar memoria. El ejecutor limita a 16 pasos, receta de 1 MiB y presupuestos de arrays declarados. Para bases grandes, usar lotes y canales en lugar de empaquetar toda la base en NPZ.

La cancelación es cooperativa; solo puede interrumpirse en puntos soportados por el kernel. Un proceso que está dentro de una llamada nativa larga no responde necesariamente de inmediato. La cadena se detiene ante fallo, cancelación o falta de convergencia y conserva evidencia parcial.

Ver [workflows](../../guides/core_workflows.md), [ejemplo artificial de capa](../../../sample_data/workflows/gravity_layer.json), [ejecutor](../../../terraworkbench_core/operation_jobs.py) y [recetas](../../../terraworkbench_core/operation_workflows.py).

## Implementación relacionada

[operations](../../../terraworkbench_core/operations.py), [operation_jobs](../../../terraworkbench_core/operation_jobs.py), [operation_workflows](../../../terraworkbench_core/operation_workflows.py)

<a id="package-api"></a>

## Paquete instalado, API estable y línea de comandos

La distribución terraworkbench 1.2.0 instala el import terraworkbench_core y las entradas equivalentes terraworkbench y python -m terraworkbench_core. No instala QGIS, Qt ni el plugin. Los comandos lo instalan desde PyPI en un entorno aislado; desde una copia del repositorio se usa python -m pip install . Requiere Python >=3.10, NumPy >=1.23,<3 y SciPy >=1.12,<2. SciPy 1.8 no está soportado. SimPEG y MIRAGE exigen Python >=3.11; en 3.10 los marcadores excluyen los motores, sin habilitar inversión.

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

El éxito emite un JSON en stdout y código 0; --help emite texto. Progreso, avisos y diagnóstico usan stderr. El fallo deja stdout sin JSON de resultado y emite error, message y exit_code en stderr, posiblemente después de avisos de bibliotecas. No se presupone que todo stderr sea un único JSON. Códigos: 2 argumentos/entradas, 3 dependencia opcional, 4 I/O, 5 ejecución, 130 cancelación. Las celdas no finitas son null JSON. Se conserva python -m terraworkbench_core.inversion. La inversión requiere carpeta nueva y no sobrescribe originales.

Los trabajos fijan versiones y solo referencian pasos anteriores. Los trabajos conectados cubren magnetometría (incluidas susceptibilidad y MVI), gravimetría (incluidas reducción, nivelación e interpolación de grillas) y [espectrometría gamma](../../guides/es/radiometry_workflow.md) (IAEA-TECDOC-1363). Los presupuestos de salida no acotan toda la memoria del solver. Menor RMS no acepta una calibración de campo ni demuestra recuperación geológica.

Para trabajar sin QGIS con terraworkbench desde PyPI, usa una versi?n con las funciones conectadas de terreno, red y radiometr?a y el extra all. Empieza con el [notebook de gravimetr?a terrestre](../../../notebooks/08_gravity_network_bouguer_inversion.ipynb) y su [script de API gravim?trica](../../../examples/manual/api/guide_gravity_workflow.py), o con el [notebook de radiometr?a a?rea](../../../notebooks/09_radiometry_iaea_ternary.ipynb) y su [script de API radiom?trica](../../../examples/manual/api/guide_radiometry_workflow.py). Los scripts usan los datos sint?ticos incluidos y escriben summary.json. Los notebooks generan sus entradas y admiten datos de campo opcionales.

---

[Índice](README.md) · [Anterior](24_gui_qgis.md) · [Siguiente](26_recursos_desarrollo.md)

## Importaciones de compatibilidad

- [Rutas de importación compatibles](../../../compat/README.md)
