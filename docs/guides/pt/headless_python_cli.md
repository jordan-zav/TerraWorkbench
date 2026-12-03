# Fluxos sem QGIS com Python e a CLI

[English](../en/headless_python_cli.md) · [Español](../es/headless_python_cli.md) · [Português](../pt/headless_python_cli.md)

Execute fluxos versionados em terminal, servidor ou notebook com a [distribuição TerraWorkbench no PyPI](https://pypi.org/project/terraworkbench/). Instale a distribuição **terraworkbench** e importe **terraworkbench_core** no Python.

## 1. Instalar e verificar os motores

Use um ambiente isolado. A base exige Python 3.10 ou posterior. Para inversão e lineamentos, use Python 3.11 ou posterior.

    python -m pip install terraworkbench

Para este roteiro, instale os extras de armazenamento, coordenadas, exportação e inversão.

    python -m pip install "terraworkbench[storage,tables,coordinates,export,inversion]"

Para uma instalação mais ampla, escolha o extra all.

    python -m pip install "terraworkbench[all]"

| Extra | Recurso |
| --- | --- |
| **storage** | PyArrow e Parquet para canais versionados |
| **tables** | pandas para processamento tabular |
| **coordinates** | pyproj para sistemas e transformações de coordenadas |
| **harmonica** | Harmonica para modelagem e correções de campos potenciais |
| **inversion** | SimPEG, discretize e choclo para modelagem 3D |
| **lineaments** | MIRAGE para extrair lineamentos |
| **all** | Todos os extras exceto **native-export**, instalado separadamente |
| **export** | Rasterio e Fiona para exportar rasters e vetores portáveis |

Execute **terraworkbench** para conferir a versão, os comandos e o estado dos motores. **ok** indica que os módulos foram encontrados e **-** indica que faltam. Execute o cálculo para verificar que o motor carrega e funciona. **terraworkbench info** gera JSON com a API e o catálogo de operações. Para verificar a receita, use **terraworkbench validate** em vez de um subcomando **check**.

O exemplo completo usa o código-fonte do TerraWorkbench 1.3. O wheel 1.2.0.post1 oferece a tela inicial, importação, validação e inversão autônoma. Para mínima curvatura conectada, repetição ternária e anexação, use uma cópia de trabalho que inclua a implementação 1.3. Mantenha as dependências instaladas acima. Trabalhe em uma pasta gravável, adicione a cópia ao caminho de busca de módulos Python e substitua cada comando **terraworkbench** abaixo por **python -m terraworkbench_core**. Confira o local importado com **python -c "import terraworkbench_core; print(terraworkbench_core.__file__)"**.

Para executar apenas a gravidade com PyPI 1.2.0.post1, siga as etapas 2–4 e grave somente a receita gravimétrica. Em **gravity-steps.json**, altere **method** para **idw**, troque **blanking_distance** por **search_radius** com 125 e adicione **neighbours** com 8. Em **pin_recipes.py**, use **("gravity",)** como lista de receitas e execute somente os comandos de gravidade da etapa 3. A tela inicial informa a versão do núcleo. Use **python -m pip show terraworkbench** para verificar a versão da distribuição.

Por exemplo, defina **PYTHONPATH** no terminal. Substitua o caminho pelo local da sua cópia.

    export PYTHONPATH=/path/to/TerraWorkbench

No PowerShell, defina a mesma variável com esta sintaxe.

    $env:PYTHONPATH = 'path/to/TerraWorkbench'

## 2. Importar um CSV para uma área de trabalho versionada

Salve o bloco como **make_inputs.py** e execute **python make_inputs.py** em uma pasta nova. Ele gera dois dias sintéticos e **import.json**, com tipos, funções e unidades. As coordenadas e cotas estão em metros, o SRC é EPSG:32631 e as observações de gravidade e seus desvios padrão estão em mGal. As taxas sintéticas representam janelas já corrigidas antes da conversão para concentração.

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

Use um terminal que redirecione a saída padrão como UTF-8, como Bash ou PowerShell 7. No Windows PowerShell 5.1, use **| Out-File -Encoding utf8** no lugar de **>**.

    terraworkbench import survey.csv --workspace workspace --options import.json > import-result.json

Guarde o JSON com o identificador do banco. A importação declara as funções das coordenadas e os trabalhos abaixo declaram explicitamente o SRC projetado.

## 3. Validar e executar receitas conectadas

Salve as etapas gravimétricas em **gravity-steps.json**. A primeira subtrai o canal regional. A segunda usa esse resultado por meio de **@local.value** e grava um GeoTIFF em mGal com mínima curvatura e máscara.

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

Salve as etapas radiométricas em **radiometry-steps.json**. Para dados de campo, substitua as sensibilidades ilustrativas pela calibração do instrumento. A grade usa as três concentrações anteriores, uma janela Hann e limites fixos para K/eTh/eU.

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

Salve o bloco abaixo como **pin_recipes.py** e execute **python pin_recipes.py**. Ele grava receitas JSON completas com o identificador do banco e as versões de entrada. Guarde as receitas e a área de trabalho para repetir a execução.

    import json
    from pathlib import Path
    from terraworkbench_core import api

    database = json.loads(Path("import-result.json").read_text(encoding="utf-8-sig"))["database_id"]
    store = api.SurveyStore("workspace")
    for name in ("gravity", "radiometry"):
        steps = json.loads(Path(name + "-steps.json").read_text(encoding="utf-8"))
        plan = api.create_survey_job(store, database, steps)
        Path(name + "-job.json").write_text(json.dumps(plan, indent=2), encoding="utf-8")

Valide cada receita com versões fixadas antes de executá-la.

    terraworkbench validate gravity-job.json
    terraworkbench run gravity-job.json --workspace workspace > gravity-result.json
    terraworkbench validate radiometry-job.json
    terraworkbench run radiometry-job.json --workspace workspace > radiometry-result.json

O resultado informa caminhos relativos à área de trabalho. Em cada etapa, veja **details.raster** para a grade gravimétrica e **details.ternary_raster** para RGBA. O comando autônomo **terraworkbench grid** avalia a mínima curvatura em eixos métricos explícitos e retorna valores em JSON. A etapa conectada **Grade** deste exemplo grava o GeoTIFF com histórico portável.

## 4. Inverter as observações gravimétricas originais

Salve o bloco como **prepare_invert.py** e execute **python prepare_invert.py**. O NPZ declara coordenadas com cota positiva para cima, observações em mGal, desvios padrão positivos e a predição regional. O motor subtrai a predição das observações originais. A receita define o SRC projetado e a gravidade positiva para baixo.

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

Passe o NPZ e a receita numérica para a inversão em uma nova pasta de saída.

    terraworkbench invert --kind gravity --input gravity-data.npz --recipe invert.json --output inversion > inversion-result.json

Confira o ajuste em **run.json** e os valores observados, preditos e residuais em **data.csv**. Guarde **model.npz** para o visualizador QGIS e **model.vtk** para um visualizador externo compatível. Interprete o resultado conforme as hipóteses em [profundidade de fontes e inversão](depth_inversion.md).

## 5. Ler o histórico portável, repetir RGBA e anexar um dia no Python

Execute na mesma pasta com o núcleo 1.3. O código lê os metadados do GeoTIFF com Rasterio, recupera a receita conectada, executa **run_survey_job** com as mesmas versões e verifica a igualdade de pixels nas quatro bandas. Anexe o novo dia após repetir a receita. O CSV diário inclui todos os canais originais. Aqui **allow_missing_channels=True** mantém nulos os canais derivados nas novas linhas. **append_file** valida o esquema existente e retorna o número de linhas acrescentadas e as novas versões. Grave outra receita com essas novas versões para usar as observações anexadas.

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

## Continuar com exemplos e notebooks

Scripts em Python

- [guide_gravity_workflow.py](../../../examples/manual/api/guide_gravity_workflow.py)
- [guide_radiometry_workflow.py](../../../examples/manual/api/guide_radiometry_workflow.py)
- [guide_magnetic_processing.py](../../../examples/manual/api/guide_magnetic_processing.py)
- [guide_search_iii_kemess.py](../../../examples/manual/api/guide_search_iii_kemess.py)

Notebooks Jupyter

- [01. Importar e explorar](../../../notebooks/01_import_explore.ipynb)
- [02. Controle de qualidade e IGRF](../../../notebooks/02_qc_igrf.ipynb)
- [03. Nivelamento e micronivelamento](../../../notebooks/03_level_microlevel.ipynb)
- [04. Grades e filtros](../../../notebooks/04_gridding_filters.ipynb)
- [05. Profundidade e inversão](../../../notebooks/05_depth_inversion.ipynb)
- [06. Visão geral dos fluxos](../../../notebooks/06_workflow_tour.ipynb)
- [07. Search III em Kemess](../../../notebooks/07_search_iii_kemess.ipynb)
- [08. Rede gravimétrica, Bouguer e inversão](../../../notebooks/08_gravity_network_bouguer_inversion.ipynb)
- [09. Radiometria e mapas ternários](../../../notebooks/09_radiometry_iaea_ternary.ipynb)

[Capítulo 25 e sua referência de API](../../manuals/pt/25_api_workflows.md) · [← Índice de fluxos](README.md)
