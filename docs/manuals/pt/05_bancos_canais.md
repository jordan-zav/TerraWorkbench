# 5. Workspaces, canais, versões e linhagem

[English](../en/05_workspaces_channels.md) · [Español](../es/05_bases_canales.md) · [Português](../pt/05_bancos_canais.md)

## Modelo de armazenamento

SurveyStore combina catálogo SQLite e arquivos Parquet imutáveis. O catálogo identifica bases, canais, versões e eventos. Parquet permite ler por colunas e lotes; processar uma variável não exige carregar todos os canais. O workspace é uma unidade de trabalho, não um arquivo GDB proprietário.

A base preserva alinhamento de linhas. Selecionar colunas não o altera. Máscaras e filtros de visualização restringem consultas, sem reordenar automaticamente a aquisição. A geometria armazenada identifica canais XY e SRC, sem transformar coordenadas.

O mapa trata tabelas sem canal de linha e tabelas com identificadores de estação ou campos de circuito como observações de estação. Preserva os atributos de circuito, exibe a camada Estações e desenha a envoltória convexa quando os pontos delimitam uma área. A envoltória abrange os espaços entre estações. As propriedades exibem as observações e a envoltória.

![Observações de estação e envoltória convexa](../assets/pt/survey-station-properties.png)

## Primeira base pela interface

Abrir **Bancos de dados…** no Fluxo de trabalho TerraWorkbench ou **Bancos de levantamentos…** no menu Raster do QGIS. Se a camada ativa pertence a um levantamento, o explorador seleciona seu banco. Após importar texto ou uma GDB, clicar em **Abrir banco de dados** na barra de mensagens do QGIS para abrir o banco importado na primeira linha. Criar um workspace em uma pasta vazia e revisar o assistente de texto antes de aceitar.

Selecionar um banco abre uma planilha somente leitura com todos os canais. Linha, fiducial ou tempo, X e Y vêm primeiro. Os demais seguem a ordem do banco. Os cabeçalhos mostram as unidades e a dica exibe origem, tipo e versão. A busca e as setas percorrem as linhas na ordem de ocorrência. O papel de linha atribuído tem prioridade sobre a detecção pelo nome. O botão do canal de linha permite alterá-lo. A planilha lê pequenos lotes durante a rolagem. **Todas as linhas** usa páginas e os filtros de visualização existentes.

Usar **Colunas…** ou o menu de contexto do cabeçalho para mudar a visibilidade. A configuração é lembrada para cada banco. As ações usam uma coluna da planilha ou a seleção lateral. **Perfis** acompanha a linha e os canais numéricos marcados. Clicar em uma linha da planilha marca a posição da amostra. Preservar a pasta completa do workspace ao fazer cópias dos produtos.

![Versões de canais](../assets/pt/linaje.svg)

Figura 2. Fontes e canais derivados em um exemplo conceitual. A versão de entrada, além do nome, determina o conteúdo processado.

## Anexar observações a um banco existente

Selecione um banco e escolha **Banco de dados → Anexar à base atual…**. Revise as opções do importador de texto ou selecione um Parquet. O esquema completo da fonte deve corresponder aos canais de destino por nome, tipo e unidade. O Parquet declara unidades nos metadados unit de cada campo. A opção de API allow_missing_channels=True preenche os canais de destino omitidos com nulos tipados. As linhas mantêm a ordem do arquivo e o catálogo publica juntas as novas versões. O evento de anexação registra a fonte, o número de linhas e os identificadores de versão.

## Adicionar um levantamento ao mapa do QGIS

No assistente de texto, revise as funções X, Y e linha opcional e escolha o SRC de origem se estiver ausente. Com as coordenadas e o SRC conhecidos, o TerraWorkbench adiciona automaticamente um grupo. A ação **Adicionar levantamento ao mapa…** permite reconstruir o grupo com uma seleção filtrada ou atribuir coordenadas e SRC em um único diálogo.

O grupo inclui Linhas de voo, Linhas de controle quando disponíveis, Limite do levantamento e Amostras. Os rótulos das extremidades aparecem ao aproximar o mapa. Amostras inicia desligada e tem seu próprio limite de escala. Sem canal de linha, são criados apenas Amostras e Limite do levantamento. O GeoPackage é salvo em results do workspace. [Regras de geometria e classificação](../../guides/technical/survey_map_layers.md).

As linhas de voo são cinza-escuro e as de controle são laranja-escuro. Ambas têm halo branco e mostram setas no sentido de aquisição a 1:150.000 ou mais perto. As outras linhas são pontilhadas. O limite tem dois traços, branco e verde-azulado, com um brilho interno que se torna transparente.


## Criar uma variável derivada

Nomear primeiro grandeza e unidade: mag_anomaly_nt, gravity_complete_bouguer_mgal ou sensor_height_m. Acrescentar o passo distintivo para alternativas, como mag_anomaly_lowpass_nt. O rótulo não substitui parâmetros registrados.

A fórmula usa linguagem aritmética restrita. Por exemplo, c("field_nt") − c("main_field_nt") subtrai canais alinhados. Não é um interpretador Python geral e não deve executar imports ou instruções externas.

A derivação conserva versões de entrada. Se o conteúdo mudou após a revisão da receita, parar e revisar novamente. Duplicar um canal pode criar alias da mesma versão imutável sem copiar todos os bytes; versões futuras evoluem independentemente.

## Inspecionar o grafo de fluxo do banco

1. Selecione um banco e escolha **Banco de dados → Grafo de fluxo…**. A mesma ação está em **Canal**. Comece com **Todos os canais** para ver o banco, as versões dos canais e as operações que os criaram ou utilizaram.
2. Siga as setas dos canais de entrada pelas correções e colunas derivadas até as grades publicadas, os filtros e as inversões. As exportações da pilha de filtros e os sombreamentos carregados no projeto QGIS também aparecem quando seu histórico aponta para um produto registrado. Uma inversão de observações pontuais parte de seu canal.
3. Clique em uma caixa para consultar data e hora, parâmetros, unidades, metadados, saídas e avisos. Abra **Registro** para ler o arquivo associado quando estiver disponível. Use **Ajustar grafo**, o zoom e o arraste do fundo para navegar.
4. Escolha um canal para seguir sua origem e as operações que consumiram suas versões ou seus derivados. Alterne entre canais para comparar parâmetros e saídas dos fluxos. Para editar ou reutilizar uma receita de canal, use **Pipeline do canal…**.

**Exportar diagrama…** salva o grafo exibido em SVG ou PNG. A exportação respeita o filtro de canal ativo.

No TerraWorkbench Desktop, selecione um banco e abra **Grafo de fluxo…** no menu de levantamento. Use o seletor de canais para filtrar a linhagem registrada e selecione um nó para consultar seus parâmetros, saídas e registro, quando disponível.

## Publicar cálculos externos

publish_channels recebe arrays com o mesmo número de linhas da base, uma unidade por saída, versões exatas dos canais utilizados e procedência com o nome da operação. Os nomes precisam ser novos. As saídas são publicadas juntas em transação; NaN vira nulo, enquanto infinitos ou comprimentos incompatíveis são rejeitados.

Registrar parameters, libraries e engine mostra parâmetros, bibliotecas e motor no inspetor de linhagem. Incluir topografia, campo indutor e seleção quando participarem, mesmo que não apareçam diretamente na fórmula final.

## Capacidade e segurança

A capacidade total da base difere do limite do filtro por trecho. O filtrado de canais aceita até três milhões de amostras por trecho contínuo, sujeito aos demais orçamentos. Uma base com várias linhas pode ter mais registros. Não concatenar linhas para contornar os controles de continuidade.

O orçamento de arrays publicados limita seu tamanho float64 combinado; não limita toda a RAM nem inclui buffers do motor. Separar originais de derivados e fazer backup coerente de catálogo e Parquet.

Ver [workspaces](../../guides/technical/survey_workspaces.md), [explorador](../../guides/technical/survey_explorer.md) e [contratos de evidência](../../guides/technical/api_evidence.md).

## Implementação relacionada

[survey_store](../../../terraworkbench_core/survey_store.py), [survey_explorer](../../../terraworkbench_core/survey_explorer.py), [survey_recipes](../../../terraworkbench_core/survey_recipes.py)

## Perfis por linha

Escolha uma linha na planilha da base e clique em **Perfis**. O botão **Abrir perfis do levantamento** do QGIS abre o painel na linha ativa, na última usada ou na primeira disponível. Use **Escolher no mapa** dentro do painel para clicar em uma linha ou selecione uma feição de linha ou amostra. O painel marca a amostra mais próxima da posição escolhida. Passe o cursor pelo perfil para marcar a amostra original no mapa.

Marque os canais que deseja exibir. Cada gráfico tem sua própria escala vertical. Escolha o eixo fiducial ou a distância acumulada em metros, conforme os campos e o SRC da base. Use a roda para ampliar, arraste com o botão direito para deslocar e pressione as setas esquerda e direita no gráfico para percorrer as linhas.

Clique para selecionar uma amostra ou arraste com o botão esquerdo para selecionar um trecho. Edite o canal ativo com **Dummy**, **Desfazer** e **Refazer**. **Interpolar** preenche lacunas internas no eixo atual por método linear ou Akima. Sem seleção, considera a linha inteira. Akima exige cinco posições válidas distintas. As estatísticas usam todas as amostras do trecho.

Em **Ferramentas**, visualize picos candidatos com janela de cinco amostras e limiar relativo ao MAD ou absoluto em unidades do canal. Aplique a prévia para marcar as amostras como dummy. A quarta diferença centrada destaca mudanças rápidas na ordem de aquisição. **Salvar canal** publica as edições das linhas visitadas do canal ativo com um novo nome e registra a origem, versões e operações no catálogo. As demais amostras mantêm os valores de origem.

## Trabalhos conectados e calibração de aquisição

Nas ações do workspace escolha **Trabalho conectado do levantamento**. Adicione etapas revisadas com seletores de canais: normalizar relógios, segmentar a trajetória original, QC, combinações aritméticas, correções magnéticas, IGRF, nivelamento, gridding do levantamento completo, micronivelamento, filtros magnéticos e inversão. Selecione diretamente saídas anteriores; arquivos intermediários permanecem no workspace. Originais são imutáveis e cada saída numérica mantém exatamente a quantidade original de linhas. Observações ausentes ou sem restrição ficam nulas. Rasters e modelos são vinculados ao trabalho e modelos concluídos abrem no visualizador de inversões.

Escolha **Salvar receita** e um nome. Receitas fixam versões, unidades e tipos das fontes, entradas da base e hashes de calibrações aceitas. Carregar e ampliar uma receita preserva esses vínculos. Alterar uma fonte interrompe a execução e exige nova revisão. Repetir cria versões distintas de canais e um novo registro; etapas concluídas sobrevivem a cancelamento ou falha. Trabalhos também executam pelo Processing terraworkbench:survey_job. Preserve todo o workspace para transportá-lo, incluindo receitas, calibrações, cenários e resultados.

Abra **Controles, lag e rumo** enquanto usa o mapa do levantamento. Selecione feições de controles reais para publicar uma máscara explícita, ou amostras originais/um trecho de navegação para calibrar. Trânsito ou segmento perpendicular nunca é aceito automaticamente como controle. O mapa registra identidades das linhas originais e versões; camadas desatualizadas devem ser reconstruídas. O nivelamento usa cruzamentos medidos com controles aceitos; linhas sem restrição ficam nulas e o solucionador constante usa média zero, sem tratar controles como datum absoluto.

Lag usa referência física independente em um trecho contínuo: atraso positivo amostra entrada(t + lag), negativo amostra antes; bordas ficam nulas e lacunas não são atravessadas. Ângulos de rumo crescem no sentido horário a partir do norte verdadeiro. Rumo da grade exige conversão explícita pela convergência do SRC. A correção aditiva ajustada é c·cos(azimute) + s·sin(azimute); o termo DC é relatado separadamente e não aplicado. Revise RMS e tabela antes/depois, identifique sensor e data da aquisição e documente a referência física. Salvar cenário não aceita calibração. Após revisar, aceite coeficientes para reutilizar por sensor, data e unidade do campo nas etapas magnéticas; preservam-se amostras originais selecionadas, data de criação e versões das fontes.

Estações base são bancos do workspace com relógios declarados e campo total ou três componentes vetoriais. Normalize levantamento e base para segundos GPS contínuos desde 1980. Marcas repetidas exigem política explícita de média; nenhum deslocamento de relógio é adivinhado e não há extrapolação. A cobertura deve incluir todos os tempos finitos do levantamento, inclusive observações em lacunas internas da estação; relógio incompatível, extremos sem cobertura ou lacunas excessivas interrompem o trabalho com a causa.

Declare SRC projetado em metros, altura elipsoidal do sensor, célula/raio da grade e malha/orçamentos da inversão. Grades cobrem toda a extensão finita; aumentar a célula é escolher resolução explícita, não recortar. Micronivelamento subtrai a corrugação amostrada dos pontos originais. Inversão usa todas as observações pontuais originais finitas do canal selecionado, sem dizimação implícita para grade. Revise QC, suporte, parada e limites dos dados: conclusão numérica não é aceitação geológica. Ausência de controles certificados, referências de aquisição, relógios de base ou terreno limita o dataset e não deve ser substituída por calibração inventada.

Implementação: [survey_jobs](../../../terraworkbench_core/survey_jobs.py), [survey_job_products](../../../terraworkbench_core/survey_job_products.py), [survey_calibration](../../../terraworkbench_core/survey_calibration.py).


## Compensação UAV por sensor e data

Importe o original com **Revisar importação de texto**, declarando nulos, unidades de campo em nT, escala do relógio, papéis sensor/data e posições dos sensores. O formato longo tem um sensor por linha. Para formato largo escolha **Preparar sensores largos**, adicione uma linha por sensor e selecione escalar, X/Y/Z do sensor, tempo e posições. Uma base longa nova preserva todas as colunas originais e source_row; sensor_id mantém IDs textuais. Saídas usam o prefixo sensor_ para preservar originais. A navegação só é compartilhada quando explicitamente omitida. Declare o mesmo datum vertical e SRC projetado em metros. Unidades mapeadas diferentes são rejeitadas.

Abra a base de calibração e escolha **Compensação de sensores UAV**. Selecione um ID de sensor e data de calibração/aquisição, seus canais observado e vetoriais, sua referência independente por canal ou constante declarada em nT e a evidência dessa referência. Normalize relógios para segundos únicos e ordenados; indique a lacuna máxima. Derivadas TL são separadas em vetores inválidos e lacunas temporais. A calibração estática da norma vetorial não identifica orientação absoluta. Vetores reorientados ao terreno não substituem os de aquisição nos eixos do sensor. Confirme uma manobra independente de baixo gradiente antes de estimar. Repita separadamente para cada sensor/data.

Revise a tabela de amostras, RMS antes/depois, intervalos vetoriais, posto e condição identificável; a dica preserva valores singulares, excitação por termo e diagnóstico completo. TL pode ter liberdades internas e viés de regularização: ajustar o escalar não prova recuperar cada coeficiente. Preservar a média da calibração não estima uma correção DC. Uma manobra deficiente pode reduzir RMS deixando coeficientes mal determinados. Nenhum ajuste é validado automaticamente. **Salvar cenário** preserva exploração separada; **Salvar modelo aceito** exige nova revisão explícita. Modelos preservam coeficientes, data, linhas exatas usadas, versões de entrada, intervalos de campo/tempo/vetor, condição e excitação.

Em **Trabalho conectado**, adicione **Aplicar modelos de sensores UAV** e selecione exatamente um modelo aceito por sensor/data. Mapeie vetores e tempo normalizado. Modelos ausentes, incompatíveis, cenários ou arquivos alterados interrompem a execução; outro sensor não é substituído. Canais corrigidos e removidos são versionados e alimentam base, IGRF e produtos posteriores. Mapas de pontos antes/depois são criados por sensor com intervalos de cor idênticos; metadados preservam diagnósticos. Estatísticas distinguem RMS residual de calibração e dispersão do levantamento. Para interpolar formato longo, selecione o canal sensor e **Apenas este ID sensor** para gerar grades independentes. Não misture silenciosamente observações de sensores.

Adicione **Gradiente de sensores sincronizados** apenas com posições reais, mesmo datum vertical, SRC projetado em metros e pares exatos de data/tempo normalizado. A diferença finita com sinal é (campo_B − campo_A) / distância de A para B, em nT/m, salva nas linhas A. Não é vetor gradiente completo nem é inferida de posições duplicadas de antena GNSS. A separação fica em metros; linhas sem par são nulas. Chaves sensor/data/tempo repetidas e separação zero são rejeitadas. Selecione um voo se horários se repetirem entre voos.

![Assistente de compensação UAV, observações sintéticas](../assets/pt/uav_compensation.png)

A captura é um widget real QGIS 3.44.12 offscreen com coeficientes sintéticos conhecidos; não é validação de campo. O voo público CC0 de Kulüke já contém canais escalares/vetoriais calibrados e vetores reorientados. Um ajuste TL adicional com referência estacionária e baixo gradiente suposto é demonstração experimental, não recuperação da interferência verdadeira de aquisição. A aceitação de campo exige qualidade independente da referência, cobertura de manobra e verificações reservadas. Reduzir RMS não fornece por si só esses fatos.

Implementação: [survey_compensation](../../../terraworkbench_core/survey_compensation.py), [solver](../../../terraworkbench_core/magnetic_compensation.py).

## Unidades e referências comuns

| Grandeza | Unidade e referência |
| --- | --- |
| X/Y, célula, separação | m; CRS projetado declarado explicitamente |
| Z e altura | m; elevação absoluta positiva para cima, datum vertical declarado; AGL exige terreno compatível |
| Tempo | s; referência GPS/UTC/POSIX declarada e normalização explícita; sem offset presumido |
| Campo / gradiente magnético | nT / nT/m |
| Gravidade / contraste de densidade de inversão | mGal / g/cm3; campos nomeados kg/m3 mantêm kg/m3 |
| Suscetibilidade / MVI | suscetibilidade efetiva SI; campos explícitos _a_m em A/m não são intercambiáveis |
| Direção | Graus, salvo indicação explícita de radianos. O azimute de quadrícula é horário a partir do norte de quadrícula. A direção geográfica e o rumo da plataforma referem-se ao norte verdadeiro, com conversão explícita pela convergência meridiana. |
| Residual / lag | observado menos previsto; lag positivo toma input(t + lag); falta de suporte permanece null |

Cabeçalhos históricos são preservados; aliases e sidecars de colunas indicam unidades. CRS, offset temporal e datum vertical não são inferidos de magnitudes plausíveis. A profundidade do modelo refere-se ao topo da malha, não ao terreno variável.

## Menus e operações ao longo da linha

A barra Banco / Linha / Canal / Ferramentas reúne as ações existentes de bancos, seleção e tipo de linha, canais e processos; os botões habituais e Ações de canais continuam disponíveis.

Canal > Preencher lacunas cria um canal versionado com interpolação linear ou spline cúbica natural em cada trecho de linha, com limite de amostras nulas ou distância/tempo entre apoios, sem extrapolar extremos nem preencher lacunas maiores, e informa quantos valores foram preenchidos.

Canal > Reamostrar / decimar cria um canal versionado por intervalos de amostras ou metros, com média opcional dos valores válidos: mantém o resultado na primeira linha de cada intervalo ocupado e deixa as demais nulas, sem criar coordenadas novas.

Canal > Derivada ao longo da linha cria a primeira derivada em relação à distância em metros ou ao tempo em segundos, usando diferenças centrais no interior e unilaterais nos extremos de cada trecho válido, com unidades como nT/m ou nT/s.

Canal > Histograma, ao lado de Estatísticas, conta todas as amostras válidas da linha e dos filtros ativos, sem limitar a contagem aos pontos desenhados no perfil.

As três operações exigem um canal de linha, processam todas as linhas separadamente e registram as versões exatas de sinal, linha e eixo na procedência; linha/eixo nulo, mudança de linha ou eixo não crescente separa os trechos, e a derivada também se interrompe em valores nulos de sinal. O eixo físico deve estar em metros ou segundos; não há conversão de unidades. O limite é de três milhões de linhas por banco; a tarefa pode ser cancelada antes da publicação e os originais permanecem imutáveis.


## Calculadora e ferramentas de linhas

| Menu | Entrada | Saída | Limites |
| --- | --- | --- | --- |
| Canal > Calcular | Expressão e canais de entrada | Canal derivado com versões de origem rastreáveis | Nomes exatos de canais e ângulos em radianos. Operações inválidas geram nulos. |
| Linha > Estatísticas por linha | Canal numérico e identificadores de linha | Relatório e CSV com precisão integral, canal e unidades | Identificadores repetidos são agrupados, e os nulos são omitidos. |
| Linha > Dividir linhas | Identificadores, X/Y distintos em metros e limites de distância e giro | Identificadores sequenciais em um novo canal | Limites de linha e coordenadas nulas interrompem o trecho. O limite de 180° desativa a divisão por giro. |
| Linha > Unir linhas adjacentes | Dois ou mais identificadores adjacentes e um identificador de destino livre | Novo canal de linha | Apenas trechos contíguos e sem repetições. O seletor lista até 10 000 identificadores. |

## Operações do banco completo e formato persistente

| Menu | Entrada | Saída | Limites |
| --- | --- | --- | --- |
| Banco > Importar > Texto, CSV, XYZ ou TSV | Texto XYZ Geosoft com seções Line e Tie | Banco com identificadores e tipos de linha no modo explícito de seções | Seções ambíguas e linhas irregulares são rejeitadas. A detecção automática preserva as colunas LINE existentes. |
| Canal > Formato e unidades do canal | Canal, precisão de exibição e unidades | Configuração persistente de exibição | Valores armazenados e exportados mantêm a precisão integral. |
| Linha > Renumerar linhas | Prefixo, primeiro número e incremento positivo | Novo banco com identificadores por ordem de ocorrência | Números atribuídos, nulos e tipos de linha são preservados. |
| Linha > Inverter direção das linhas | Identificadores selecionados ou azimute de grade | Novo banco com os canais reordenados em conjunto | O modo por azimute requer SRC projetado. O relógio e os fiduciais mantêm seus valores. |
| Banco > Recortar banco por polígono | Camada poligonal do QGIS e geometria do levantamento | Novo banco com observações no interior e no contorno | Buracos e coordenadas nulas são excluídos. Resultados vazios ou inválidos são rejeitados. |
| Banco > Reamostrar o banco completo | Intervalo entre estações por distância ou tempo | Novo banco com estações interpoladas ou linhas selecionadas por decimação | Distância requer SRC projetado. Sem extrapolação, interpolação sobre lacunas ou filtro antialiasing. |
| Linha > Distância e velocidade por linha | Geometria projetada e relógio opcional em segundos | Canal de distância (m) e, quando aplicável, de velocidade (m/s) | A distância reinicia em lacunas e mudanças de trecho. A velocidade requer incremento positivo de tempo. |

Dividir e unir aceitam até três milhões de linhas. Renumerar, inverter, recortar e reamostrar aceitam três milhões de linhas e 256 MiB por operação. Essas quatro operações abrangem todo o banco e preservam o alinhamento dos canais, os metadados e o banco original.

O procedimento com capturas está no [guia de bancos, linhas e canais](../../guides/pt/database_channels.md#operações-do-banco-completo-e-formato-persistente).


---

[Índice](README.md) · [Anterior](04_importacao.md) · [Próximo](06_perfis_qc.md)

Após a importação, abre-se **Ver propriedades** ou escolhe-se **Banco > Propriedades do levantamento…**. O menu de contexto do banco e a planilha de canais abrem o mesmo formulário somente leitura.

O inventário mostra o arquivo de origem, as contagens de linhas da tabela e de nulos, a extensão e os canais. Abrange todo o levantamento e fica em cache até que os canais ou metadados mudem. As coordenadas são exibidas no SRC do levantamento. O comprimento e a área são calculados em coordenadas métricas.

**Calcular métricas de voo** refina a classificação das linhas e calcula comprimento total, intervalos médios de amostragem e tempo, espaçamentos nominais e rumo axial. O intervalo de tempo exige um canal temporal com unidades reconhecidas. **Estimar área** indica o método usado. As faixas amostradas deixam lacunas abertas e podem contar sobreposições duas vezes. Sem uma largura confiável, pode ser usado o envoltório convexo. **Calcular área detalhada** constrói o contorno de cobertura e pode ser cancelado. O JSON e o CSV de canais exportam o estado atual do inventário.

![Propriedades do levantamento sintético incluído, com as métricas de voo e as duas áreas de cobertura calculadas.](../assets/pt/release120-properties.png)

A geometria ativa e o canal de linha selecionado prevalecem sobre os papéis de importação. Campos sem declaração ficam vazios, exceto quando resolvidos pela navegação do mapa. Latitude e longitude geográficas podem coexistir com X/Y projetadas. A interface mostra a hora local de importação e o JSON conserva a hora UTC.
