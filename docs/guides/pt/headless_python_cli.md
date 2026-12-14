# Fluxos sem QGIS com Python e a CLI

[English](../en/headless_python_cli.md) · [Español](../es/headless_python_cli.md) · [Português](../pt/headless_python_cli.md)

O exportador de relatórios HTML do fluxo de trabalho usa rótulos em inglês. A ajuda da CLI e os títulos padrão dos perfis também estão em inglês. A opção de idioma da CLI localiza os rótulos gerados em mapas e magnetogramas.

Execute fluxos versionados em terminal, servidor ou notebook com a [distribuição TerraWorkbench no PyPI](https://pypi.org/project/terraworkbench/). Instale a distribuição **terraworkbench** e importe **terraworkbench_core** no Python.

## 1. Instalar e verificar os motores

Use um ambiente isolado. A base exige Python 3.10 ou posterior. Para inversão e lineamentos, use Python 3.11 ou posterior.

    python -m pip install terraworkbench

Para o roteiro completo, são necessários os extras de armazenamento, tabelas, coordenadas, exportação, documentação, geomagnetismo e inversão.

    python -m pip install "terraworkbench[storage,tables,coordinates,export,documentation,geomagnetism,inversion]"

Para uma instalação mais ampla, escolha o extra all.

    python -m pip install "terraworkbench[all]"

| Extra | Recurso |
| --- | --- |
| **storage** | PyArrow e Parquet para canais versionados |
| **tables** | pandas para processamento tabular |
| **coordinates** | pyproj para sistemas e transformações de coordenadas |
| **geomagnetism** | ppigrf para avaliar o IGRF a partir da data do levantamento |
| **harmonica** | Harmonica para modelagem e correções de campos potenciais |
| **inversion** | SimPEG, discretize e choclo para modelagem 3D |
| **lineaments** | MIRAGE para extrair lineamentos |
| **documentation** | Matplotlib para exportar figuras sem interface gráfica |
| **all** | Todos os extras exceto **native-export**, instalado separadamente |
| **export** | Rasterio e Fiona para exportar rasters e vetores portáveis |

Execute **terraworkbench** para conferir a versão, os comandos e o estado dos motores. **ok** indica que os módulos foram encontrados e **-** indica que faltam. Execute o cálculo para verificar que o motor carrega e funciona. **terraworkbench info** gera JSON com a API e o catálogo de operações. Para verificar a receita, use **terraworkbench validate** em vez de um subcomando **check**.

O roteiro completo, incluindo os grafos e as opções de prancha, usa o código-fonte do TerraWorkbench 1.4.2. O wheel 1.2.0.post1 oferece a tela inicial, importação, validação e inversão autônoma. A execução conectada por mínima curvatura, a reprodução do mapa ternário e a anexação de arquivos estão disponíveis a partir da série 1.3. Mantenha as dependências instaladas acima. Trabalhe em uma pasta gravável, adicione a cópia ao caminho de busca de módulos Python e substitua cada comando **terraworkbench** abaixo por **python -m terraworkbench_core**. Confira o local importado com **python -c "import terraworkbench_core; print(terraworkbench_core.__file__)"**.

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

## 6. Inspecionar DAGs de fluxos e linhagem sem interface gráfica

O Core registra 127 operações, entre elas plot.magnetogram, plot.stacked_profiles e plot.map. Use info --operation para consultar os metadados e graph ports para conferir as entradas obrigatórias, os valores padrão e as chaves de resultado conhecidas.

Baixe a [receita da camada gravimétrica](../../../sample_data/workflows/gravity_layer.json) como **gravity_layer.json** na sua pasta de trabalho. Ela calcula a resposta de uma camada e passa a grade prevista para uma segunda etapa. É possível inspecionar a receita e o grafo sem executar as operações.

    terraworkbench info --operation potential.layer_response
    terraworkbench graph ports potential.layer_response
    terraworkbench graph inspect-recipe gravity_layer.json > gravity-graph.json
    terraworkbench graph compile gravity-graph.json --output gravity-compiled.json
    terraworkbench run gravity-compiled.json --output .
    terraworkbench graph inspect-run WORKFLOW_FOLDER

**inspect-recipe** retorna os nós, as arestas e a ordem de execução. Uma aresta de resultado registra a chave da etapa anterior e o parâmetro que a recebe. **compile** valida as conexões e grava uma nova receita na ordem das dependências. **run** cria uma subpasta única na pasta de saída existente. Substitua **WORKFLOW_FOLDER** pela pasta exata retornada por run. **inspect-run** mostra o estado das etapas, os hashes dos manifestos e as dimensões das matrizes resultantes.

Para a linhagem, substitua **DATABASE_ID** pelo ID em **import-result.json**, da etapa 2. O primeiro comando exibe o histórico desse banco de dados. O segundo conserva as origens e os descendentes do canal bouguer. Omita o filtro para ver os demais canais e ramos.

    terraworkbench lineage --workspace workspace --database DATABASE_ID
    terraworkbench lineage --workspace workspace --database DATABASE_ID --channel bouguer

As mesmas chamadas da API funcionam em um notebook ou script. O exemplo usa a receita da camada gravimétrica e a área de trabalho da etapa 2. O DAG descreve o cálculo planejado. A linhagem acompanha as versões dos canais, as etapas executadas e os produtos registrados.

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

### Gerar relatórios e variar um parâmetro

Exporte a execução salva como um HTML autônomo. O relatório vincula os nós do grafo às etapas, permite copiar hashes SHA-256 e incorpora as figuras PNG disponíveis. Os rótulos do relatório HTML são gerados em inglês. Use **--no-figures** para omitir as prévias.

    terraworkbench report WORKFLOW_FOLDER --output gravity-report.html

A varredura reutiliza a receita e executa uma vez para cada valor. Este exemplo varia a profundidade ao topo em metros na etapa response e registra cada resultado e estado em sweep.json. Passe **--input ARRAYS.npz** se a receita usa matrizes externas.

    terraworkbench sweep gravity_layer.json --step response --parameter top_depth_m --values "[5,10,20]" --output .

## 7. Exportar magnetogramas, perfis empilhados e mapas

Instale o extra **documentation** para usar o Matplotlib. Use PNG para figuras raster com resolução definida e SVG ou PDF para textos e linhas escaláveis. Uma grade escalar pode aparecer como imagem raster dentro de um arquivo vetorial. A resolução padrão é de 300 dpi.

    python -m pip install "terraworkbench[documentation]"

Salve o bloco a seguir como **make_figures.py** e execute **python make_figures.py** na sua pasta de trabalho. Ele gera uma grade magnética sintética, dois perfis com eixo de distância compartilhado e uma receita GeoRamp. Também produz uma figura de cada tipo com a API pública de Python.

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

Na grade, cada linha corresponde a uma coordenada y, e cada coluna a uma coordenada x. Forneça os centros de células projetados em metros, em ordem estritamente crescente ou decrescente. Projete ou transforme as coordenadas antes de plotar. Para os perfis, informe uma série ou várias linhas com um valor por distância, ou um objeto JSON que associe rótulos da legenda às séries. null em JSON e NaN em NPZ indicam lacunas. Os metadados JSON opcionais são descritivos. Use as opções da figura para definir títulos, unidades e rótulos de eixos.

Os três renderizadores aceitam ambos os formatos de entrada. Estes comandos reutilizam os arquivos gerados pelo script. Escolha um nome de saída livre em uma pasta existente.

    terraworkbench render magnetogram magnetic-grid.json --output magnetogram.png --ramp classic_geophysics --title "Magnetic anomaly" --units nT --contours --hillshade --azimuth 45 --altitude 35 --dpi 300 --subtitle "Residual field" --source "Synthetic grid"
    terraworkbench render profiles survey-figures.npz --output profiles.svg --title "Traverse profiles" --xlabel "Distance (m)" --ylabel "Amplitude (nT)" --dpi 300
    terraworkbench render map magnetic-grid.json --output magnetic-map.pdf --georamp-recipe signed-colors.json --hillshade --title "Magnetic map" --units nT --dpi 300

Em magnetogramas e mapas, --hillshade ativa o relevo sombreado. Defina --azimuth e --altitude em graus para controlar a direção da luz. Os valores padrão são 315° e 45°, respectivamente.

Os dois comandos de mapa usam uma moldura com coordenadas nos quatro lados. Em coordenadas projetadas, os eixos conservam a unidade horizontal do SRC e a escala gráfica é apresentada em metros ou quilômetros. Use **--crs** para identificar as coordenadas projetadas existentes, **--subtitle** para contextualizar o mapa e **--source** para indicar a fonte. Os metadados JSON incluem o CRS. Quando omitido, o rodapé identifica uma grade cartesiana local em metros. **--no-frame** usa eixos simples. Em Python, use **crs**, **subtitle**, **source**, **map_frame**, **north_arrow** e **scale_bar**.

Passe **--georamp-recipe** para reutilizar a paleta e o realce de um arquivo JSON GeoRamp v1.

Sem predefinição de produto, o magnetograma usa classic_geophysics e nT por padrão. Os perfis compartilham os eixos e usam tab10 para as cores das linhas. Nas mesmas condições, o mapa usa viridis e deixa o rótulo da unidade em branco. O relevo sombreado realça gradientes na grade fornecida e altera as cores de exibição. Para um mapa gravimétrico, indique mGal e use a grade de gravidade correspondente.

O JSON de resultado contém o caminho de saída, o formato, os limites de cor ou amplitude e a paleta. Em PNG, também são fornecidas as dimensões em pixels. Reutilizar o nome de uma figura existente resulta em erro de E/S. Confira os eixos, as unidades e os limites de cor antes de usar a figura em um relatório.

### Exportar de uma receita Core encadeada

Salve este bloco como **figures-workflow.json**. Ele usa o NPZ criado acima. A etapa do mapa recebe a resposta gravimétrica prevista pela etapa anterior de modelagem. O magnetograma e os perfis usam dados sintéticos que representam observações armazenadas no NPZ. Os caminhos das figuras são relativos à pasta atual. Use nomes distintos dos usados em exportações anteriores e da pasta do trabalho.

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

Execute a receita salva a partir da pasta que contém o NPZ e a receita de cores.

    terraworkbench run figures-workflow.json --input survey-figures.npz --output .

### Nortes geodésicos e opções de prancha

O Processamento do QGIS exporta a banda selecionada do raster com **Exportar prancha geofísica** ou **Exportar magnetograma**, em **Layouts de campanha**. Os rótulos gerados seguem o idioma do TerraWorkbench, que em modo automático segue a configuração regional do QGIS. Em Python são aceitos **language="en"**, **"es"** e **"pt"**. A CLI usa **--language**. Em Python e na CLI o padrão é inglês. Títulos, subtítulos e créditos de fonte explícitos são preservados.

A orientação automática escolhe o formato de página que oferece a maior área útil de mapa, preservando as proporções da grade. **page_orientation** em Python e **--page-orientation** na CLI aceitam **auto**, **landscape** e **portrait**. Em mapas largos, o mapa e a barra de cores horizontal são centralizados como conjunto entre o cabeçalho e o rodapé.

Com um SRC projetado reconhecido e pyproj disponível, calcula-se a convergência meridiana γ no centro do mapa. A estrela indica o norte verdadeiro e NQ indica o norte de quadrícula. Uma data de levantamento completa, informada com **survey_date** ou **--survey-date** no formato AAAA-MM-DD, acrescenta a declinação magnética D do IGRF à altura elipsoidal zero quando o modelo está disponível. No Processamento, o padrão **auto** procura uma data completa de aquisição e, na falta dela, a data de início do levantamento. A busca abrange os metadados do raster e os arquivos XML auxiliares lidos com defusedxml. Datas conflitantes da mesma categoria deixam a declinação do IGRF indisponível. O campo manual aceita AAAA-MM-DD ou DD/MM/AAAA. Com o campo vazio, usa-se apenas a declinação manual, se fornecida. A declinação manual (**declination_deg** ou **--declination-deg**) tem prioridade. A declinação e a convergência são positivas a leste do norte verdadeiro. **annual_change_deg** ou **--annual-change-deg** indica a variação anual com sinal para um valor manual. O diagrama mostra o ângulo D − γ do norte de quadrícula ao norte magnético. Seus raios são esquemáticos. Em coordenadas geográficas, a prancha identifica a unidade angular dos eixos e omite a escala métrica e o diagrama. Para coordenadas locais ou um SRC não reconhecido, a moldura assume metros e usa uma seta de norte simples.

Com **preset="auto"** (CLI **--preset auto**), o renderizador examina primeiro o nome da origem e depois o título fornecido. Dentro de cada nome, o ângulo de inclinação (tilt) tem prioridade sobre as derivadas (sinal analítico, gradiente horizontal, derivadas verticais), seguidas pelos resíduos e pelo campo de base. A continuação preserva o estilo do produto subjacente. As derivadas gravimétricas preservam as unidades de gravidade conforme a ordem da derivada quando o nome identifica o campo. Unidades explícitas têm prioridade. Na CLI, o nome do arquivo de entrada identifica o produto para a seleção automática. **--source** fornece o crédito na prancha.

As predefinições **bouguer** e **isostasy** usam a paleta **blue_white_red** e mGal. Ambas partem dos percentis 2 e 98. **isostasy** simetriza o intervalo em torno de zero na ausência de limites explícitos. Em **bouguer**, a simetria pode ser solicitada com **symmetric_zero=True** em Python ou **--symmetric-zero** na CLI. **isobouguer** é um alias de **isostasy**. Os títulos padrão distinguem **Anomalia de Bouguer** e **Anomalia isostática residual**. RMI usa **Intensidade magnética residual**. A predefinição **free_air** usa a paleta e os limites de Bouguer e o título padrão é **Anomalia de ar livre**.

## 8. Compartilhar paletas e receitas portáveis do GeoRamp

[GeoRamp](https://github.com/jordan-zav/GeoRamp) é o projeto complementar para representação científica por cores. O Core inclui 27 paletas, como classic_geophysics e intense_geophysics para imagens magnéticas, blue_white_red para anomalias com sinal, viridis para campos sequenciais e terrain para elevação. Execute **terraworkbench ramps** ou chame **api.list_color_ramps()** para consultar os nomes disponíveis no seu ambiente.

Um JSON **georamp-recipe v1** armazena o nome da paleta ou pontos de cor personalizados, o realce, a inversão e o modo contínuo ou discreto. O exemplo fixa os limites em −10 e 10. Ao comparar levantamentos, mantenha as mesmas unidades físicas e os mesmos limites fixos. Sem receita, os renderizadores de grades usam os percentis 2 e 98 por padrão. A paleta da receita tem precedência sobre --ramp.

A CLI e o Core Python usam os módulos Python de **georamp** para definições de paletas, validação e funções auxiliares compatíveis quando é possível importá-los. O Core inclui um motor NumPy compatível para uso independente. Carregue a receita com **api.load_georamp_recipe** e aplique as cores a uma matriz 2D com **api.apply_color_ramp** para obter RGBA do tipo uint8, com transparência nas células sem dados.

    from terraworkbench_core import api

    recipe = api.load_georamp_recipe("signed-colors.json")
    colors = api.apply_color_ramp([[-8, 0, 8]], recipe=recipe)
    print(colors["rgba"].shape, colors["vmin"], colors["vmax"])

Instale o GeoRamp separadamente para editar e exportar receitas. Em um ambiente com seu pacote Python, você também pode validar as configurações gravadas diretamente.

    from pathlib import Path
    import json
    from georamp import recipes

    print(recipes.validate_recipe(json.loads(Path("signed-colors.json").read_text(
        encoding="utf-8")))

No TerraWorkbench Desktop, o motor de exibição aceita nomes de paletas e caminhos de receitas GeoRamp por meio de **ColormapSpec**. Alguns nomes do Desktop conservam suas tabelas de cores históricas. Para aplicar uma receita portável no QGIS, habilite o complemento, abra **Ajustar cores (GeoRamp)** para o raster e carregue o JSON na janela do GeoRamp. Se o GeoRamp estiver ausente, o TerraWorkbench ainda pode aplicar o estilo padrão do QGIS a produtos de banda única. Guarde a receita com os dados e a figura para reutilização.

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

[Capítulo 25 e sua referência de API](../../manuals/pt/25_api_fluxos.md) · [← Índice de fluxos](README.md)
