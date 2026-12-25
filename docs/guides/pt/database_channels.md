# Bancos, linhas e canais

[English](../en/database_channels.md) · [Español](../es/database_channels.md) · [Português](../pt/database_channels.md)

Preservar as observações originais e publicar canais derivados com nomes reconhecíveis.

Após importar, clique em **Ver propriedades**, ou selecione um banco e escolha **Banco > Propriedades do levantamento…**. O menu de contexto do banco e o botão visível **Propriedades do levantamento…** junto à planilha de canais abrem a mesma janela somente leitura. Confira Geral, Conteúdo, Extensão e Canais antes de processar. A origem mostra apenas o nome do arquivo. As coordenadas mantêm o SRC do levantamento; comprimentos e cobertura são métricos, com projeção local para SRC geográfico. Espaçamento, contorno e rumo axial seguem as estimativas do mapa. Sem geometria, sem canal de tempo ou com unidades de tempo desconhecidas aparece Indisponível. Os nulos incluem NaN. Copiar transfere JSON; Exportar JSON e Exportar CSV de canais salvam o resumo atual. O inventário abrange todo o levantamento, sem filtros de visualização, e fica em cache até mudar canais ou metadados.

A janela abre com as contagens, os valores nulos e a extensão X/Y. **Calcular métricas de voo** acrescenta comprimento, intervalo de amostras, espaçamento e rumo axial sem calcular a área. Em **Área de cobertura**, **Estimar área** soma faixas das linhas amostradas. Lacunas entre faixas permanecem abertas e sobreposições podem ser contadas duas vezes. Sem uma largura confiável, usa uma envoltória convexa que preenche lacunas e une blocos separados. **Calcular área detalhada** executa o método original do contorno em segundo plano depois de informar o tempo de espera. Ao cancelar, a estimativa permanece visível.

![Survey properties](../images/survey-properties-pt.png)

1. Selecionar um banco e abrir Banco. Usar Renomear banco… ou Duplicar banco… conforme necessário e conferir o banco ativo antes de cada ação.

   ![1. Bancos, linhas e canais](../images/pt-menu-database.png)

2. Escolher Linha > Canal de linha… e selecionar o identificador da linha. Usar Escolher linha… para conferir a ordem e a cobertura de cada linha.

   ![2. Bancos, linhas e canais](../images/pt-menu-line.png)

3. Selecionar um canal numérico e abrir Canal. Conferir as unidades antes de usar Estatísticas…, Histograma… ou Filtrar canal….

   ![3. Bancos, linhas e canais](../images/pt-menu-channel.png)

4. Escolher Canal > Filtrar canal…. Configurar Processo, Domínio do eixo e Linha / perfil; conferir o nome do novo canal e a janela antes de OK.

   ![4. Bancos, linhas e canais](../images/pt-filter.png)

5. Abrir Perfis e selecionar a saída em Canal e o original em Comparar B. Clicar em Desenhar perfil e conferir lacunas e amplitudes do sinal.

   ![5. Bancos, linhas e canais](../images/pt-profile.png)

6. Escolha Canal > Calcular… para abrir a calculadora de canais. Informe um nome novo, unidades e uma expressão como where(c('MagR') > 50000, c('MagR') - 50000, null). Os nomes são exatos; use Inserir canal para inserir uma referência. As funções básicas incluem abs, sqrt, log, log10, exp, sin, cos, minimum e maximum; ângulos trigonométricos são em radianos. As comparações aceitam <, <=, >, >=, == e !=. Use isnull para testar nulos e where para escolher um ramo; operandos nulos em comparações dão falso e aritmética inválida dá nulo. Todo o banco é processado. A fórmula e suas versões de entrada ficam disponíveis em Canal > Cadeia do canal para editar como um novo canal.

   ![Ferramenta de banco de dados](../images/db-calculator-pt.png)

7. Escolha Linha > Estatísticas por linha…, selecione os canais numérico e de linha e clique em Executar. O relatório lista registros, valores finitos, nulos, mínimo, máximo, média e desvio populacional de todas as linhas. Trechos repetidos de um identificador são agrupados; identificadores nulos são excluídos. Filtros de visualização não se aplicam. O relatório não cria um canal.

   ![Ferramenta de banco de dados](../images/db-statistics-pt.png)

8. Escolha Linha > Dividir linhas…. Selecione o canal de linha original e canais X/Y distintos com unidades em metros, defina a distância acumulada máxima do trecho e o ângulo de curva e nomeie o novo canal de linhas. O limite de distância ou uma curva estritamente acima do ângulo inicia um identificador sequencial; 180 graus desativa a divisão por rumo. Limites de linha e coordenadas nulas interrompem a continuidade. O teste de distância inclui a aresta de entrada; seu ponto final inicia o próximo trecho com distância zero. Revise os IDs e ative o resultado em Linha > Canal de linha…. Os registros não são reordenados e as coordenadas não mudam.

   ![Ferramenta de banco de dados](../images/db-split-pt.png)

9. Escolha Linha > Unir linhas contíguas…. Selecione o canal de linha, pelo menos dois IDs com Ctrl/Shift, um identificador unido e um novo canal. Somente linhas que aparecem uma vez cada em trechos contíguos do arquivo podem ser unidas; trechos separados ou repetidos e colisões com o identificador de destino são rejeitados. Outros IDs e nulos são preservados. Revise a saída e escolha em Linha > Canal de linha…. Dividir e unir registram versões exatas das entradas e parâmetros; o histórico pode ser consultado, mas não há editor conectado de receitas. Ambas as ferramentas aceitam até três milhões de registros; o seletor de união lista até 10 000 IDs.

   ![Ferramenta de banco de dados](../images/db-join-pt.png)

## Operações do banco completo e formato persistente

Estas ferramentas processam todo o banco, sem filtros de visualização. Renumerar, inverter, recortar e reamostrar publicam outro banco com todos os canais atuais alinhados, incluindo os arquivados, preservando o original. Papéis, tipos de linha, unidades e formatos acompanham os novos identificadores de canal. Limite: três milhões de registros e 256 MiB de dados por operação. Há cancelamento antes da publicação e procedência com versões exatas e parâmetros; operações estruturais não têm editor de receitas conectado.

1. Banco > Importar > Texto, CSV, XYZ ou TSV reconhece seções XYZ Geosoft. Revise o modo Seções XYZ Geosoft e as colunas do cabeçalho. Seções Line e Tie criam os canais XYZ line e XYZ line type (traverse/tie); / introduz comentários e * representa nulo. IDs preservam zeros iniciais. Seções ambíguas, registros sem seção e contagens de colunas incompatíveis são rejeitados. É um dialeto de texto, não um leitor universal de GDB. Se o arquivo já inclui uma coluna LINE, a detecção preserva seu esquema de colunas existente. Para acrescentar também os canais de seção e seu tipo, escolha explicitamente Seções XYZ Geosoft, pressione Sugerir canais e revise a prévia.

   ![Importação XYZ no QGIS](../images/db-xyz-pt.png)

2. Canal > Formato e unidades do canal… oferece decimais fixos, notação científica ou algarismos significativos. Unidades rotulam valores sem conversão. A planilha, as estatísticas de perfil e os relatórios por linha recuperam a configuração ao reabrir o projeto, sem arredondar os dados armazenados ou exportações.

   ![Formato persistente no QGIS](../images/db-format-pt.png)

3. Linha > Renumerar linhas… solicita prefixo, primeiro número, incremento positivo e banco novo. Numera por primeira aparição; IDs repetidos mantêm o número e nulos permanecem nulos. A classificação voo/controle é preservada em canais e metadados.

   ![Renumeração no QGIS](../images/db-renumber-pt.png)

4. Linha > Inverter direção das linhas… inverte trechos de IDs selecionados ou os orienta para um azimute de grade em graus a partir do norte. O modo por rumo requer SRC projetado e rejeita coordenadas inválidas ou rumos indefinidos. Todos os canais são reordenados juntos, incluindo relógios e fiduciais: não são recalculados e podem ficar decrescentes.

   ![Direção das linhas no QGIS](../images/db-reverse-pt.png)

5. Banco > Recortar banco por polígono… usa todas as feições de uma camada poligonal QGIS. Configure primeiro a geometria e o SRC do levantamento. A camada é transformada para o SRC do banco; inclui bordas e exclui buracos/XY nulos. Saída vazia ou polígono inválido não publica banco.

   ![Recorte por polígono no QGIS](../images/db-clip-pt.png)

6. Banco > Reamostrar o banco completo… cria estações regulares por distância em metros ou tempo numérico em segundos, ancoradas no início de cada trecho de linha. Distância requer SRC projetado e converte suas unidades para metros. Canais contínuos usam interpolação linear sem cruzar nulos; inteiros, texto, booleanos, IDs e categorias usam vizinho mais próximo, com empates no anterior. Declare categorias adicionais quando codificadas como flutuantes. XY/eixo nulos separam trechos; estações repetidas ou decrescentes são rejeitadas. Não extrapola nem aplica filtro antialias. Decimar registros originais conserva a primeira observação em cada estação ou depois dela, sem duplicação.

   ![Reamostragem conjunta no QGIS](../images/db-resample-pt.png)

7. Linha > Distância e velocidade por linha… usa a geometria do levantamento e publica o prefixo escolhido com o sufixo _distance (m). Para publicar também _speed (m/s), selecionar um relógio numérico em segundos. Distância reinicia por trecho ou lacuna XY; velocidade usa a aresta de entrada e é nula no primeiro ponto ou com diferenças de tempo nulas/não positivas. SRC geográfico/inválido é rejeitado com aviso: reprojete primeiro.

   ![Distância e velocidade no QGIS](../images/db-kinematics-pt.png)

Os formulários Calcular, Dividir linhas, Unir linhas e Estatísticas por linha agrupam campos e ajuda sem um separador vazio grande. O título do relatório identifica canal e unidades; colunas numéricas são alinhadas à direita com decimais consistentes. Exportar CSV inclui canal, unidades e valores com precisão completa; escolha um arquivo novo.

![Relatório por linha com canal e unidades](../images/db-statistics-result-pt.png)


[← Índice de fluxos](README.md) · [Manual](../../manuals/pt/README.md)

Os papéis mostram as declarações do assistente de importação; a geometria ativa e o canal de linha escolhido na planilha têm prioridade. Também é possível declarar os papéis magnético, IGRF e diurna no assistente. Sem declarações, aparecem apenas os papéis de navegação resolvidos pelo mapa; as outras células ficam vazias. Latitude e Longitude podem ser declaradas para as coordenadas geográficas de origem, mesmo com geometria X/Y ativa projetada. A data de importação aparece na hora local do computador; o JSON mantém UTC.

[Solução de problemas · A importação mostra uma única coluna](troubleshooting.md#a-importação-mostra-uma-única-coluna)
