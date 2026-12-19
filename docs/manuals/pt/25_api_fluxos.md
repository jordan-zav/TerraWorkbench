# 25. API Python, trabalhos e workflows reproduzíveis

[English](../en/25_api_workflows.md) · [Español](../es/25_api_workflows.md) · [Português](../pt/25_api_fluxos.md)

## Três níveis de execução

| Entrada | Saída | Uso |
| --- | --- | --- |
| Função de módulo | Arrays/estruturas em memória | Integração especializada |
| run_operation | Resultado e envelope de procedência | Operações registradas |
| run_core_job / run_core_workflow | Pasta de artefatos tipados | Execução e recarga reproduzíveis |

list_operations consulta o catálogo sem importar motores opcionais; operation_info retorna contrato/metadados. Não é necessário servidor REST. O pacote científico não importa Qt/QGIS; a captura usa ambiente separado.

Exemplo de descoberta:

    from terraworkbench_core.api import list_operations
    catalogo = list_operations()
    for entrada in catalogo:
        print(entrada["id"], entrada["domain"])

O Core registra 127 operações, entre elas as três operações plot. A [referência gerada](../../reference/api/pt.md) vincula as entradas às funções e aos módulos. Contagem de entradas não é contagem de métodos independentes: algumas adaptam kernels ou processos relacionados.

## Procedência e alcance dos hashes

run_operation registra parâmetros explícitos, hash do módulo, versões, UTC e estado. Defaults omitidos, estado de callbacks, arquivos externos e dependências transitivas não ficam automaticamente cobertos pelo mesmo hash. Hash de conteúdo detecta diferenças; não é assinatura digital ou certificado científico.

run_core_job exige pasta de saída existente. Publica manifesto e arrays juntos em pasta única; conserva parciais em falha/cancelamento. load_core_job verifica/reconstrói resultados tipados sem executar o método novamente. Solver com success falso permanece not_converged.

## Encadear operações

O workflow contém steps, cada um com id, operation e parameters. $array referencia array do NPZ de entrada. $result contém passo anterior e chaves/índices explícitos do resultado científico. JSON não referencia passos futuros nem executa código Python.

Arrays são copiados entre passos para proteger resultados anteriores, podendo aumentar memória. O executor limita a 16 passos, receita de 1 MiB e orçamentos declarados de arrays. Para bases grandes, usar lotes/canais em vez de colocar tudo em NPZ.

Cancelamento é cooperativo e depende dos pontos suportados pelo kernel. Uma chamada nativa longa pode não responder imediatamente. A cadeia para em falha, cancelamento ou falta de convergência e conserva evidência parcial.

Ver [workflows](../../guides/technical/core_workflows.md), [receita artificial de camada](../../../sample_data/workflows/gravity_layer.json), [executor](../../../terraworkbench_core/operation_jobs.py) e [implementação do workflow](../../../terraworkbench_core/operation_workflows.py).

## Editor visual de processos Core

1. Adicione a [anomalia magnética sintética](../../../sample_data/synthetic/synthetic_magnetic_anomaly.tif) ao projeto do QGIS. Abra **Raster → TerraWorkbench → Editor de grafos…**. O editor também pode ser aberto em **Processos geofísicos… → Executar fluxo salvo…**. No Desktop, abra **Levantamento → Grafo de processos Core…** para receitas com matrizes incluídas ou de um NPZ.
2. Selecione **magnetic_raster_phase** e clique em **Carregar modelo**. Selecione o nó pendente **magnetic · values**, clique em **Vincular camada raster…**, escolha a camada sintética e a banda **1** e confirme o componente **values**. O editor também vincula **magnetic · spacing**, usado nas duas operações. A receita aplica um filtro radial passa-baixas e calcula atributos de fase monogênica sobre a saída.
3. Em um grafo novo, **Adicionar camada raster…** cria os nós **values** e **spacing**. Conecte-os às portas correspondentes. **Adicionar canal…** usa um espaço de levantamentos aberto. Escolha o banco, o canal e a versão. Para usar uma única linha, informe seu identificador exato. Quando há geometria, **x** e **y** preservam as mesmas linhas de **values**.

   O leitor raster usa uma fonte GDAL local. Se o provedor não permitir leitura direta, salve a camada como GeoTIFF local antes de vinculá-la.

![Editor de grafos do QGIS com o raster magnético sintético vinculado e as etapas de filtragem e fase](../assets/pt/core-workflow-graph.png)

No editor de grafos, abra **Receita JSON** e selecione **Exportar diagrama…**. Escolha SVG ou PNG na janela de salvamento. A exportação usa a receita válida atual, incluindo alterações ainda não salvas. Os números nas setas remetem à lista de portas conectadas. Os cartões mostram a operação e os parâmetros principais.

![Diagrama exportado da receita de filtragem magnética e fase](../assets/pt/core-workflow-recipe-diagram.png)

4. Escolha uma **Pasta de saída** existente e clique em **Executar fluxo**. As entradas vinculadas são gravadas em uma subpasta como **inputs.npz** e **provenance.json**, com hashes SHA-256. No Core, as linhas e colunas do raster crescem para norte e leste, com espaçamentos positivos nessa ordem. As células NoData contam para o limite de entrada e são preservadas como NaN. Operações que exigem grades completas podem rejeitá-las. O filtro e o cálculo de fase exigem um SRC projetado em metros.
5. Selecione **phase** e depois **phase_symmetry** em **Execução e saídas**. Clique em **Carregar como camada**. O GeoTIFF é adicionado ao projeto com o SRC, a geotransformação e a ordem das linhas originais. A ação informa o motivo quando a etapa selecionada não tem uma saída com forma compatível. **Exportar relatório HTML…** salva o relatório da execução.

![Etapa de fase concluída com phase_symmetry selecionado e confirmação de que a camada foi adicionada](../assets/pt/core-workflow-outputs.png)

**Salvar receita…** preserva referências como **{"$array": "magnetic · values"}**. Ao abrir o JSON, as fontes ficam pendentes até serem vinculadas novamente ou fornecidas em **NPZ de entrada (opcional)**. Para usar um NPZ existente, crie o nó em **Adicionar $array…** com a chave exata e conecte-o à porta de entrada. As matrizes manuais e vinculadas podem ser combinadas quando as chaves são distintas. Guarde a cópia das entradas junto à receita para repetir a execução com os mesmos dados.

## Implementação relacionada

[operations](../../../terraworkbench_core/operations.py), [operation_jobs](../../../terraworkbench_core/operation_jobs.py), [operation_workflows](../../../terraworkbench_core/operation_workflows.py)

<a id="package-api"></a>

## Pacote instalado, API estável e linha de comando

A distribuição terraworkbench instala o import terraworkbench_core e as entradas equivalentes terraworkbench e python -m terraworkbench_core. Não instala QGIS, Qt nem plugin. Os comandos instalam a partir do PyPI em ambiente isolado; a partir de uma cópia do repositório, use python -m pip install . Exige Python >=3.10, NumPy >=1.23,<3 e SciPy >=1.12,<2. SciPy 1.8 não é suportado. SimPEG e MIRAGE exigem Python >=3.11; em 3.10 os marcadores excluem motores, sem habilitar inversão.

    python -m pip install terraworkbench
    python -m pip install "terraworkbench[storage,tables,coordinates,kml,export,inversion,lineaments]"
    python -m pip install "terraworkbench[all]"

## Extras por capacidade

| Extra | Capacidade / dependências |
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
| all | Todos os extras portáveis; exclui native-export |

all contém extras portáveis e exclui native-export; GDAL exige biblioteca nativa compatível prévia. MIRAGE eleva NumPy para >=1.26. lineaments não inclui pesos neurais. Wavelets do MIRAGE e DWT do núcleo são capacidades distintas. Descobrir operações não instala pacotes.

## Fachada pública e erros

A fachada suportada é terraworkbench_core.api: nomes de api.__all__ e métodos públicos dos tipos exportados. Adições são compatíveis em 1.x; remoções ou alterações incompatíveis exigem versão maior e DeprecationWarning durante pelo menos uma versão menor anterior. Nomes privados e módulos de implementação não têm essa garantia. py.typed e api.pyi descrevem a fachada tipada, sem prometer unidades verificadas por tipos nem dicionários exaustivos. Aliases mantêm identidade e assinatura. help(api.Symbol) mostra parâmetros exatos; arrays NumPy e caminhos Path/str seguem cada assinatura.

SurveyStore, ColumnSpec, TextImportOptions, inspect_text e read_channels cobrem importação/armazenamento. magnetic_line_corrections, fit_heading e fit_lag oferecem correção/calibração magnética; save_calibration/load_calibration mantêm artefatos aceitos. normalize_sensor_layout, fit_compensation e sensor_gradient servem UAV. clean_crosshatch_levels e microlevel_grid nivelam. MinimumCurvatureGridder, DistanceGridder, BidirectionalGridder e SincGridder interpolam segundo seus contratos. apply_proposals e prepare_channel_step apoiam receitas. euler_profile, werner_profile e spi_profile interpretam perfis. run_inversion_workflow, InversionModel, Section, load_inversion_result e inversion_review cobrem inversão/revisão. extract_lineaments delega ao MIRAGE.

ValueError/TypeError indicam entradas inválidas; ImportError indica motores ausentes/incompatíveis, incluindo MirageUnavailable; OSError cobre I/O; InterruptedError é cancelamento; RuntimeError cobre execução/solver, incluindo workflows parciais. Subclasses externas permanecem visíveis. Capturam-se categorias sem comparar mensagens. Não há envoltória universal nem rollback geral: após falha revisam-se state e manifestos.

## Exemplo API autocontido

Os [scripts independentes do manual e dos guias](../../../examples/manual/api/README.pt.md) usam os dados incluídos com o pacote instalado. Para arquivos de texto, inspect_text devolve um dicionário de sugestões de formato. Construa TextImportOptions com entradas ColumnSpec explícitas antes de passá-las a SurveyStore.import_file. Uma etapa conectada com ID de algoritmo do catálogo QGIS exige um grid_filter_runner do hospedeiro. Receitas independentes podem usar um produto de grade do núcleo ou chamar apply_proposals.

Com storage instalado, o bloco completo executa numa pasta nova sem QGIS nem dados externos. Importa 30 amostras artificiais, publica raw menos reference como canal nT versionado, verifica valores 98–127, escreve grade com eixos completos e executa pequeno workflow registrado. A referência aritmética é sintética e não calibra base física. O procedimento BAS real aparece no capítulo 27.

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

## Contratos e saídas CLI

O exemplo cria package-example-new/job.json, workflow.json e grid.json. A pasta package-example-new já existe. Os comandos reutilizam entradas persistidas e cada execução cria nova identidade. Alterar versões fonte exige novo plano revisado.

    terraworkbench info
    terraworkbench validate package-example-new/workflow.json
    terraworkbench grid package-example-new/grid.json
    terraworkbench run package-example-new/workflow.json --output package-example-new
    terraworkbench run package-example-new/job.json --workspace package-example-new/workspace

Opções de importação usam columns como lista de ColumnSpec: [{"name":"time","data_type":"float"},{"name":"raw","data_type":"float","unit":"nT"},{"name":"reference","data_type":"float","unit":"nT"}]. O objeto JSON leva chave columns, não um dicionário indexado por coluna. A grade declara x_axis e y_axis completos; não escolhe ROI reduzida silenciosa.

| Comando | Contrato |
| --- | --- |
| import INPUT --workspace PATH --options OPTIONS.json | JSON TextImportOptions; retorna database_id |
| validate RECIPE.json | Verifica workflow ou survey-job sem executar solvers |
| validate PARAMS.json --operation ID --input ARRAYS.npz | Resolve arrays e verifica assinatura registrada |
| run RECIPE.json --output FOLDER | Passos existentes e referências $result; destino deve existir |
| run JOB.json --workspace PATH | Trabalho com versões exatas fixadas |
| run PARAMS.json --operation ID --output FOLDER --input ARRAYS.npz | Operação registrada por run_core_job |
| grid GRID.json | coordinates, values, cell_size, x_axis, y_axis, options opcional |
| invert --kind susceptibility/gravity/mvi --input INPUT.npz --recipe RECIPE.json --output PATH | Arrays xyz, observed, standard_deviation; --mesh-ubc opcional |
| info --operation ID | Metadados e portas da operação |
| graph ports / inspect-recipe [--svg PATH --language CODE] / compile / inspect-run | Consultar portas, converter receitas em grafos, compilar grafos e inspecionar execuções |
| lineage --workspace PATH --database ID [--channel NAME] | Linhagem do banco de dados e de seus canais em JSON |
| report WORKFLOW_FOLDER --output REPORT.html [--no-figures] | HTML autônomo com grafo navegável, hashes e prévias PNG opcionais |
| sweep RECIPE.json --step ID --parameter NAME --values LIST --output FOLDER | Uma execução salva por valor com manifesto da varredura |
| ramps | Catálogo de 27 paletas nomeadas |
| render magnetogram INPUT --output FIGURE [--contours] [--hillshade] [--azimuth DEG] [--altitude DEG] | Grade magnética escalar com isolinhas opcionais |
| render profiles INPUT --output FIGURE [--xlabel LABEL] [--ylabel LABEL] | Um ou mais perfis com eixos comuns de distância e amplitude |
| render map INPUT --output FIGURE [--hillshade] [--azimuth DEG] [--altitude DEG] | Grade geofísica escalar com relevo sombreado opcional |

Sucesso emite um JSON em stdout e código 0; --help emite texto. Progresso, avisos e diagnóstico usam stderr. Falha deixa stdout sem JSON de resultado e emite error, message e exit_code em stderr, possivelmente após avisos de bibliotecas. Não se presume que todo stderr seja um único JSON. Códigos: 2 argumentos/entradas, 3 dependência opcional, 4 I/O, 5 execução, 130 cancelamento. Células não finitas são null JSON. Mantém-se python -m terraworkbench_core.inversion. Inversão exige pasta nova e não sobrescreve originais.

Trabalhos fixam versões e só referenciam passos anteriores. Os trabalhos conectados cobrem magnetometria (incluindo suscetibilidade e MVI), gravimetria (incluindo redução, nivelamento e interpolação de grades) e [espectrometria gama](../../guides/pt/radiometry_workflow.md) (IAEA-TECDOC-1363). Orçamentos de saída não limitam toda a memória do solver. Menor RMS não aceita calibração de campo nem demonstra recuperação geológica.

O pacote terraworkbench do PyPI, com o extra all e os recursos integrados de correção de terreno, ajuste de rede e radiometria, permite executar os exemplos sem QGIS. O roteiro começa pelo [notebook de gravimetria terrestre](../../../notebooks/08_gravity_network_bouguer_inversion.ipynb) e seu [script de API gravimétrica](../../../examples/manual/api/guide_gravity_workflow.py), ou pelo [notebook de radiometria aérea](../../../notebooks/09_radiometry_iaea_ternary.ipynb) e seu [script de API radiométrica](../../../examples/manual/api/guide_radiometry_workflow.py). Os scripts usam os dados sintéticos incluídos e gravam summary.json. Os notebooks geram suas entradas e aceitam dados de campo opcionais.

## Grafos de fluxos e linhagem da área de trabalho

Consulte uma operação registrada com **api.operation_signature_ports**. Converta uma receita do Core em nós e arestas com **api.recipe_to_workflow_graph(plan)**. Compile o grafo editado com **api.workflow_graph_to_recipe(graph["nodes"], graph["edges"])**. O compilador valida as conexões direcionadas e ordena as etapas por dependência. Após executar, **api.inspect_workflow_run(result["folder"])** lê os estados, manifestos e descrições das matrizes gravados em disco.

No exemplo anterior, **store**, **database** e **channel** identificam a área de trabalho e seu novo canal em nT. O grafo de linhagem inclui versões de canais, etapas de processamento e produtos associados. O filtro conserva os caminhos que chegam ao canal escolhido ou partem dele.

    lineage = api.build_workspace_lineage_graph(store, database)
    selected = api.filter_workspace_lineage_graph(lineage, channel)
    print(selected["nodes"], selected["edges"])

## Relatórios de fluxos e varreduras de parâmetros

Exporte a execução salva como um HTML autônomo. O relatório vincula os nós do grafo às etapas, permite copiar hashes SHA-256 e incorpora as figuras PNG disponíveis. Os rótulos do relatório HTML são gerados em inglês. Use **--no-figures** para omitir as prévias.

    terraworkbench report WORKFLOW_FOLDER --output gravity-report.html

A varredura reutiliza a receita e executa uma vez para cada valor. Este exemplo varia a profundidade ao topo em metros na etapa response e registra cada resultado e estado em sweep.json. Passe **--input ARRAYS.npz** se a receita usa matrizes externas.

    terraworkbench sweep gravity_layer.json --step response --parameter top_depth_m --values "[5,10,20]" --output .

    from pathlib import Path

    recipe_json = Path("gravity_layer.json").read_text(encoding="utf-8")
    api.export_workflow_report("WORKFLOW_FOLDER", "gravity-report.html")
    api.run_workflow_sweep(recipe_json, ".", step_id="response",
                           parameter="top_depth_m", values=[5, 10, 20])

## Exportar figuras e reutilizar receitas GeoRamp

Escolha PNG, SVG ou PDF pela extensão de saída. Instale o extra **documentation** para usar o Matplotlib. As grades usam **values**, **x_axis** e **y_axis**, com uma linha por y e uma coluna por x. Forneça os centros de célula projetados em metros. Os perfis usam **distance** e **series**. Ambos aceitam JSON e NPZ. O caminho de saída deve estar livre e a pasta deve existir.

As funções públicas de Python **api.render_magnetogram**, **api.render_stacked_profiles** e **api.render_map** retornam os mesmos metadados da CLI, incluindo formato, limites e paleta. Em receitas do Core, use **plot.magnetogram**, **plot.stacked_profiles** ou **plot.map** com output_path explícito. Uma referência **$result** permite plotar o resultado de um cálculo anterior.

Os dois comandos de mapas usam uma moldura por padrão, com coordenadas métricas completas nos quatro lados, rótulos do eixo norte girados, seta de norte e escala gráfica em metros ou quilômetros. Use **--crs** para identificar as coordenadas projetadas existentes, **--subtitle** para contextualizar o mapa e **--source** para indicar a fonte. Os metadados JSON incluem o CRS. Quando omitido, o rodapé identifica uma grade cartesiana local em metros. **--no-frame** usa eixos simples. Em Python, use **crs**, **subtitle**, **source**, **map_frame**, **north_arrow** e **scale_bar**.

O formato JSON **georamp-recipe v1** armazena pontos de cor ou uma paleta nomeada, o realce e os limites de exibição. Use **--georamp-recipe** em magnetogram ou map, ou passe **georamp_recipe** em Python. A paleta da receita tem precedência sobre a paleta passada por nome. No Python, valide as configurações com **api.load_georamp_recipe** e gere RGBA com **api.apply_color_ramp**. O Core usa o pacote georamp quando ele pode ser importado e inclui uma implementação NumPy compatível.

Os comandos a seguir usam a grade, os perfis e a receita de cores do guia.

    terraworkbench ramps
    terraworkbench render magnetogram magnetic-grid.json --output magnetogram.png --units nT --contours --hillshade --azimuth 45 --altitude 35
    terraworkbench render profiles survey-figures.npz --output profiles.svg
    terraworkbench render map magnetic-grid.json --output magnetic-map.pdf --georamp-recipe signed-colors.json --units nT

Em magnetogramas e mapas, --hillshade ativa o relevo sombreado. Defina --azimuth e --altitude em graus para controlar a direção da luz. Os valores padrão são 315° e 45°, respectivamente.

Consulte o [guia de Python e CLI sem interface gráfica](../../guides/pt/headless_python_cli.md) para executar exemplos com JSON e NPZ, exportar figuras e usar receitas portáveis no Desktop e no QGIS.

---

[Índice](README.md) · [Anterior](24_interface_qgis.md) · [Próximo](26_recursos_desenvolvimento.md)

## Nortes geodésicos e opções de prancha

O Processamento do QGIS exporta a banda selecionada do raster com **Exportar prancha geofísica** ou **Exportar magnetograma**, em **Layouts de campanha**. Os rótulos gerados seguem o idioma do TerraWorkbench, que em modo automático segue a configuração regional do QGIS. Em Python são aceitos **language="en"**, **"es"** e **"pt"**. A CLI usa **--language**. Em Python e na CLI o padrão é inglês. Títulos, subtítulos e créditos de fonte explícitos são preservados.

A orientação automática escolhe o formato de página que oferece a maior área útil de mapa, preservando as proporções da grade. **page_orientation** em Python e **--page-orientation** na CLI aceitam **auto**, **landscape** e **portrait**. Em mapas largos, o mapa e a barra de cores horizontal são centralizados como conjunto entre o cabeçalho e o rodapé.

Com um SRC projetado reconhecido e pyproj disponível, calcula-se a convergência meridiana γ no centro do mapa. A estrela indica o norte verdadeiro e NQ indica o norte de quadrícula. Uma data de levantamento completa, informada com **survey_date** ou **--survey-date** no formato AAAA-MM-DD, acrescenta a declinação magnética D do IGRF à altura elipsoidal zero quando o modelo está disponível. No Processamento, o padrão **auto** procura uma data completa de aquisição e, na falta dela, a data de início do levantamento. A busca abrange os metadados do raster e os arquivos XML auxiliares lidos com defusedxml. Datas conflitantes da mesma categoria deixam a declinação do IGRF indisponível. O campo manual aceita AAAA-MM-DD ou DD/MM/AAAA. Com o campo vazio, usa-se apenas a declinação manual, se fornecida. A declinação manual (**declination_deg** ou **--declination-deg**) tem prioridade. A declinação e a convergência são positivas a leste do norte verdadeiro. **annual_change_deg** ou **--annual-change-deg** indica a variação anual com sinal para um valor manual. O diagrama mostra o ângulo D − γ do norte de quadrícula ao norte magnético. Seus raios são esquemáticos. Em coordenadas geográficas, a prancha identifica a unidade angular dos eixos e omite a escala métrica e o diagrama. Para coordenadas locais ou um SRC não reconhecido, a moldura assume metros e usa uma seta de norte simples.

Com **preset="auto"** (CLI **--preset auto**), o renderizador examina primeiro o nome da origem e depois o título fornecido. Dentro de cada nome, o ângulo Tilt tem prioridade sobre as derivadas (amplitude do gradiente total (TGA), gradiente horizontal, derivadas verticais), seguidas pelos resíduos e pelo campo de base. A continuação preserva o estilo do produto subjacente. As derivadas gravimétricas preservam as unidades de gravidade conforme a ordem da derivada quando o nome identifica o campo. Unidades explícitas têm prioridade. Na CLI, o nome do arquivo de entrada identifica o produto para a seleção automática. **--source** fornece o crédito na prancha.

As predefinições **bouguer** e **isostasy** usam a paleta **blue_white_red** e mGal. Ambas partem dos percentis 2 e 98. **isostasy** simetriza o intervalo em torno de zero na ausência de limites explícitos. Em **bouguer**, a simetria pode ser solicitada com **symmetric_zero=True** em Python ou **--symmetric-zero** na CLI. **isobouguer** é um alias de **isostasy**. Os títulos padrão distinguem **Anomalia de Bouguer** e **Anomalia isostática residual**. RMI usa **Intensidade magnética residual**. A predefinição **free_air** usa a paleta e os limites de Bouguer e o título padrão é **Anomalia de ar livre**.

Módulos de origem · [rendering](../../../terraworkbench_core/rendering.py), [geophysical_presets](../../../terraworkbench_core/geophysical_presets.py), [geodesy_diagram](../../../terraworkbench_core/geodesy_diagram.py), [survey_metadata_date](../../../terraworkbench_core/survey_metadata_date.py).

## Importações de compatibilidade

- [Caminhos de importação compatíveis](../../../compat/README.md)
