# 4. Importação de texto, GRD e dados geoespaciais

[English](../en/04_importing.md) · [Español](../es/04_importacion.md) · [Português](../pt/04_importacao.md)

## Inspecionar antes de carregar

A detecção automática sugere codificação, separador, linha de cabeçalho, início dos dados e tipos. Ela usa uma amostra do arquivo; uma sugestão plausível não garante a mesma estrutura nas linhas seguintes. Revisar linhas físicas numeradas, nomes duplicados, sinais, ausências e separador decimal.

A importação de levantamentos utiliza survey_text_import. O módulo histórico text_import oferece outra API de tabelas baseada em pandas; não intercambiar suas opções nem supor resultados SurveyStore. A referência de API preserva ambas as assinaturas.

Na inspeção e ao escolher **Sugerir canais**, o assistente propõe unidades para cabeçalhos numéricos reconhecidos, como mGal para g_obs, cps para R_POT, % para F_POT e ppm para F_URA. Revise a contagem de sugestões e edite as células antes de importar. Repetir a sugestão preserva as células de unidade preenchidas.

Os nomes também podem declarar coordenadas e data. Com cabeçalhos como x_nad83_9n, y_nad83_9n e date_iso, o assistente atribui as funções X, Y e Data e propõe o SRC EPSG:26909. A proposta exige o mesmo datum e a mesma zona UTM nos dois nomes, mais o hemisfério quando o datum precisa dele. A data é reconhecida se os valores da amostra têm a forma AAAA-MM-DD, AAAA/MM/DD ou AAAAMMDD.

Se o arquivo traz latitude e longitude, o assistente as compara com a posição projetada. Com mais de 100 m de diferença, deixa o SRC vazio e mostra a distância. Assim se detecta, por exemplo, um par em WGS84 rotulado como PSAD56. O SRC é confirmado com o relatório do levantamento.

![Funções e SRC propostos a partir dos nomes dos canais](../assets/pt/survey-import-roles.png)

![Unidades sugeridas para cabeçalhos numéricos](../assets/pt/survey-import-units.png)

## Procedimento com texto

1. Preservar o original e registrar tamanho, data e hash.
2. Inspecionar vírgula, ponto e vírgula, tabulação ou espaços.
3. Identificar comentários e cabeçalhos, incluindo seções por linha quando presentes.
4. Declarar tipos, unidades e colunas XY, Z, tempo, linha e sensor.
5. Pré-visualizar linhas convertidas e conferir nulos e nomes.
6. Importar para uma base nova e comparar contagens, intervalos e amostras.

Um identificador como 001 pode ser texto significativo. Convertê-lo em inteiro elimina zeros iniciais. Um FID exportado não é necessariamente tempo ou distância; Z pode representar altura de plataforma, terreno ou outra grandeza.

### Funções de aquisição

**Baixe os dados e comece.** Na [ficha do British Antarctic Survey](https://data.bas.ac.uk/full-record.php?id=GB%2FNERC%2FBAS%2FPDC%2F01320), acesse **Access Data → Get Data**, baixe **Thwaites_mag_final_2019.csv** e abra-o em **Bancos de levantamentos → Importar texto / Parquet**. Atribua X/Y e o relógio GPS conforme os metadados de origem.

**Criar mapa do levantamento ao importar** está ativado por padrão. O progresso indica as linhas gravadas no levantamento. Acima de 500.000 linhas ou 10 milhões de células de atributos, o TerraWorkbench cria um mapa simplificado com os canais de coordenadas. **Gerar mapa** permite criar as camadas detalhadas no espaço de trabalho. Se o arquivo não tiver linhas de navegação, normalize o relógio e use **Segmentar trajetórias** em **Analisar canal**.

Ao converter um GDB da Geosoft em um arquivo aberto, a janela de progresso mostra a porcentagem concluída e o tempo restante estimado de cada etapa mensurável. O arquivo preserva todas as observações nativas para a planilha, os perfis e a geração de grades.

Na aba Canais, atribua voo, linha, tipo de linha (levantamento ou controle), sensor e data a canais distintos. Identifique separadamente as alturas acima do terreno (AGL), elipsoidal e ortométrica, e informe suas unidades. Para o relógio de origem, escolha GPS, UTC ou POSIX e informe a unidade na tabela de canais. A declaração é salva com a configuração de importação. O relógio e as alturas preservam os valores de origem.

Digite NaN ou outro marcador de ausência em Valores nulos. Separe vários marcadores com ponto e vírgula e atualize a prévia interpretada. A prévia conta os nulos e marca as células nulas com NULL. Passe o ponteiro sobre o cabeçalho para ver a contagem da coluna.

No workspace, a data declarada é sugerida como filtro de visualização. Digite a data como aparece na fonte. Selecione um canal numérico e escolha **Gerar grade do canal selecionado…** para abrir o formulário existente com a camada de amostras filtrada, o canal selecionado e o campo de linha configurado. Escolha o método, a dimensão da célula e o destino do raster antes de executar.

![Prévia interpretada de observações de Thwaites com relógio GPS e valores nulos declarados.](../assets/pt/acquisition_preview.png)

Contém informações de BAS / UK Polar Data Centre de Jordan e Robinson (2021), versão 1.0. [DOI](https://doi.org/10.5285/eb6bf8df-ea87-4c3c-8f27-33fa8d5ac663) · [OGL v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/).

Use **Analisar canal** para abrir QC de voo ou inversão magnética escalar ou vetorial com a mesma seleção filtrada do workspace. No QC é sugerido um relógio numérico com unidade s. Na inversão é sugerida a elevação do receptor se houver uma única altura elipsoidal ou ortométrica em metros. Revise os outros campos, ajustes técnicos e destinos em cada formulário.
Mantenha os destinos propostos para salvar cada execução em uma pasta separada de resultados. Após uma execução bem-sucedida, o histórico do banco registra o algoritmo, a camada de entrada, os filtros, os parâmetros e os caminhos de saída relativos ao workspace. O Processing abre as camadas configuradas no QGIS.

### Navegação e correções no workspace

Em **Analisar canal**, normalize o relógio GPS, UTC ou POSIX importado para segundos contínuos desde 06/01/1980. Use segundos ou milissegundos para relógios numéricos. Relógios de calendário aceitam um instante completo ou hora com canal de data. Os segundos intercalares UTC são preservados. A validade adotada para a tabela IERS vai até 01/01/2027, exclusivo. [Tabela IERS](https://hpiers.obspm.fr/iers/bul/bulc/ntp/leap-seconds.list) Com uma data de voo GPS separada, uma hora acumulada como 24:00:00.7 avança para o dia seguinte.

Segmente trajetórias projetadas em ordem de aquisição com o relógio, os canais de voo e linha, o limite do intervalo temporal e o ângulo entre trechos consecutivos. O canal novo é publicado e exibido no mapa. Revise curvas, intervalos e ordem de aquisição antes de corrigir.

Selecione uma altura declarada em metros e a referência de destino. AGL exige um canal de terreno no datum absoluto correspondente. Para converter entre elipsoidal e ortométrica, informe o EPSG vertical e instale a grade de geoide PROJ exigida. A publicação para quando a grade está ausente.

Escolha o campo de data do IGRF para executar vários dias de uma vez. Use datas AAAA-MM-DD ou AAAA/MM/DD. Os controles de data constante continuam disponíveis. O workspace também abre os formulários de QC, atraso, estação base, correções magnéticas e nivelamento por cruzamentos. Forneça o DEM, a estação e as informações das linhas de controle exigidos. Com os destinos propostos, IGRF, correções magnéticas e nivelamento publicam canais corrigidos por linha de origem. Abra uma inversão publicada no Histórico, salve o projeto QGIS e use **Visualizador de inversões** para reabrir o resultado.


## GRD e outros raster

A extensão GRD pode representar diferentes codificações. O adaptador precisa reconhecer o formato; não interpretar todo GRD como raster binário Geosoft. Verificar dimensões, georreferenciamento, SRC recuperado, título, unidades e NoData antes de processar.

O plugin pode criar GeoTIFF de trabalho a partir de GRD ou outros formatos compatíveis. O original permanece intacto. Exportar resultados temporários para uma pasta escolhida quando for necessário conservá-los. Registrar conversão, escala/offset e qualquer reamostragem.

Ao arrastar um GRD binário Geosoft para a janela do QGIS, ele é adicionado como GeoTIFF de trabalho temporário pela mesma conversão. GRD Surfer e ASCII Esri mantêm o leitor nativo do QGIS. Para conservar a camada temporária, salvá-la com **Salvar como…** ou na pasta de trabalho.

Uma tabela XYZ irregular exige geração de grade. Um leitor de grade regular não deve preencher posições ausentes nem inventar resolução silenciosamente. Diagnosticar explicitamente linhas ou colunas faltantes.

## Arrastar arquivos para o QGIS e abri-los no Desktop

| Item | Como abrir |
| --- | --- |
| .grd binário Geosoft | Arraste um ou mais arquivos para o QGIS com o TerraWorkbench habilitado para importar rasters temporários em sequência. O QGIS abre os formatos Surfer e Esri ASCII com seu próprio leitor. Salve a camada temporária em um destino permanente se precisar dela depois. |
| .gdb Geosoft | Arraste o arquivo individual para o QGIS para iniciar a importação Geosoft (em fila ordenada se soltar vários). Uma pasta FileGDB segue o fluxo do QGIS/Esri. Se já houver um .twarchive verificado ao lado da GDB ou no workspace, o QGIS pergunta se deseja abri-lo imediatamente sem GX ou reconverter o original. |
| .twarchive / archive.json | Arraste a pasta .twarchive ou seu archive.json para o QGIS (ou use **Abrir cópia aberta de levantamento…**) para carregar diretamente a cópia verificada sem GX. |
| Grade .gxf | Arraste uma grade GXF válida para o QGIS com o TerraWorkbench habilitado (ou escolha na caixa de importação de grades) para convertê-la em um GeoTIFF temporário. |
| .xyz de linhas Geosoft | Arraste um arquivo XYZ de linhas Geosoft para o QGIS para abrir a importação no workspace, ou escolha **Banco de dados → Importar → Texto, CSV, XYZ ou TSV…** e revise **Seções XYZ Geosoft** (Line/Tie, tipos e nulos). |
| viewer_manifest.json | Arraste-o para o QGIS (junto ao NPZ da inversão) para abrir o **Visualizador de inversões** com a geometria e os metadados salvos. |
| TerraWorkbench Desktop | Arraste .grd Geosoft, .gdb de arquivo único (com detecção automática de .twarchive) ou .twarchive / archive.json diretamente na janela principal, ou use **Arquivo → Abrir raster…**, a importação do workspace e **Carregar modelo NPZ…**. |

## Bases externas

A Esri FileGDB contém camadas ou tabelas acessíveis pelo ambiente geoespacial compatível. A GeoDatabase Geosoft de arquivo único utiliza a ponte opcional de inventário/exportação. Exportar canais para formato aberto não significa executar os cálculos do Core no software proprietário.

## Aceitação da importação

A importação foi revisada quando coincidem contagens esperadas, colunas críticas, unidades, coordenadas e valores amostrados. Separar erros de sintaxe de valores fisicamente improváveis: ambos precisam de tratamento, mas não da mesma correção.

Leituras: [workspaces](../../guides/technical/survey_workspaces.md), [importadores e arquitetura](../../guides/technical/scientific_core.md) e [modelo GDAL](https://gdal.org/en/stable/user/raster_data_model.html).

## Implementação relacionada

[survey_text_import](../../../terraworkbench_core/survey_text_import.py), [text_import](../../../terraworkbench_core/text_import.py)

A importação de texto reconhece o tempo numérico e sugere unidades para canais magnéticos e de altitude comuns. Conferem-se o relógio, o tipo e as unidades antes de aceitar. A importação GDB em lotes informa o progresso e pode ser cancelada. O leitor GX opcional tem um tempo de espera limitado e informa quando é preciso entrar no Seequent Connect.

---

[Índice](README.md) · [Anterior](03_coordenadas.md) · [Próximo](05_bancos_canais.md)

## Arquivo aberto de uma GDB Geosoft

Converter para arquivo aberto (recomendado) cria uma pasta SurveyStore com catálogo SQLite, Parquet de tipos nativos, archive.json e verification.json. Preserva inteiros, float32/64, texto, espectros de tamanho fixo, dummies como nulos e os fiduciais próprios de cada linha/canal. Não há reamostragem silenciosa. Uma segunda leitura GX compara cada canal; somente zero diferenças e nenhum canal ilegível produzem uma cópia aceita.

No Windows, a conversão de GDB requer Seequent Connect e uma conta Seequent ID gratuita. O gerenciador de dependências pede autorização antes de baixar o runtime completo GX 2024.2 (cerca de 345 MiB). Se faltar .NET 6, instale o [Microsoft .NET 6 Desktop Runtime x64](https://dotnet.microsoft.com/en-us/download/dotnet/6.0), que inclui os frameworks de desktop e núcleo. Se uma conta de organização solicitar checkout, escolha While app is running. A reserva termina ao fechar o GX. Para trabalhar sem uma conta Seequent, importe XYZ ou CSV.

Durante a inicialização e a abertura, o GX tem até 60 segundos em cada etapa cronometrada. Se o acesso falhar ou o GX não responder, a janela indica como verificar a sessão e a licença do Seequent Connect.

Abrir cópia aberta de levantamento aceita archive.json, catalog.sqlite ou Parquet e carrega as observações. Aplicam-se os mesmos limites do mapa automático. A API também aceita a pasta. Cópias abertas funcionam sem Geosoft ou Seequent ID. O CSV legado continua disponível e omite parte dos metadados.

[Esquema, verificação, CLI e termos](../../guides/technical/gdb_open_archive.md).

## Gestão de bancos e canais

O cabeçalho mostra o SRC atual e os canais X/Y; Atribuir coordenadas / SRC permite revisá-los sem alterar valores. Reprojetar coordenadas abre diretamente a criação de dois novos canais versionados, preservando os originais. A janela pode ser maximizada e lembra seu tamanho ao fechar. Selecionar o cabeçalho ou uma coluna da tabela permite usar Gerar grade e as demais ações do canal; um projeto com um único banco o utiliza automaticamente.

Use **Arquivar banco** ou **Arquivar canal** para ocultar uma entrada e preservar suas versões. Use **Restaurar** para recuperá-la. **Excluir definitivamente** lista as entradas arquivadas e solicita uma segunda confirmação. Remove os arquivos de uso exclusivo da entrada. Colunas de um Parquet compartilhado permanecem no disco e canais derivados mantêm a proveniência registrada. Atribua um substituto antes de arquivar um canal com função. Se o nome de importação já estiver em uso, será oferecido um sufixo editável, inclusive quando o nome estiver arquivado. Os menus também permitem renomear, duplicar e editar unidades de canais. Calcular cria um canal derivado de uma expressão e preserva as versões anteriores. Estatísticas mostra contagens, mínimo, máximo, média e desvio padrão populacional de todas as amostras válidas da linha e dos filtros ativos. O menu de contexto do seletor de linhas permite escolher uma linha ou todas as linhas e atribuir voo, controle ou outra; cada alteração de tipo preserva o valor anterior no histórico. A seleção de linha da planilha não substitui os filtros explícitos de exportação ou processamento.
