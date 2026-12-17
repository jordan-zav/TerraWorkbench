# Referência de ferramentas por etapa

Seguir as etapas numeradas. O controle de qualidade pode exigir retorno à aquisição ou às correções. O micronivelamento atua em uma grade preliminar: interpolar primeiro, inspecionar as faixas e retornar à etapa 4 quando necessário. As estimativas de profundidade orientam as hipóteses da inversão. Nas fichas de grade genéricas, U representa a unidade do campo de entrada (por exemplo nT ou mGal); k é o número de onda angular radial. Alturas e comprimentos de onda devem usar a unidade de comprimento dos eixos da grade.

[Guias](README.md) · [EN](../en/tool_reference.md) · [ES](../es/tool_reference.md) · [PT](../pt/tool_reference.md)

![Referência de ferramentas por etapa](../images/pt-workflow-overview.svg)

152 ferramentas registradas; 55 também estão disponíveis no Fluxo de trabalho TerraWorkbench. Cada filtro possui uma entrada com ambos os caminhos de acesso.

## 1. Importar e organizar

![Importar e organizar](../images/pt-stage-01.png)

### Base de conhecimento TerraWorkbench

Abre explicações de métodos, equações, notas de parâmetros e referências pesquisáveis na base de conhecimento.

| Campo | Detalhe |
|---|---|
| Localização | Raster > TerraWorkbench > Base de conhecimento TerraWorkbench |
| Entradas | Termos de busca ou tema científico selecionado; não exige grade de campo. |
| Saídas | Vistas de texto, equações e referências da base; sem produto numérico. |
| Quando usar | Antes de configurar um método pouco conhecido, revisar suas hipóteses aqui e retornar à ferramenta com unidades explícitas. |
| Risco ou erro comum | Uma explicação do manual não verifica o conjunto carregado nem escolhe automaticamente parâmetros de calibração válidos. |

### Calculadora de canais…

Avalia uma expressão matemática restrita sobre canais do banco inteiro e publica um canal versionado novo.

| Campo | Detalhe |
|---|---|
| Localização | Bancos de levantamentos > Canal > Calcular… |
| Entradas | Banco, versões dos canais nomeados e expressão; unidade de saída declarada para a grandeza calculada. |
| Saídas | Canal calculado novo nas unidades declaradas, com fórmula e procedência das versões de entrada. |
| Quando usar | Após revisar unidades dos canais de origem, calcular uma grandeza derivada antes de vinculá-la a uma receita. |
| Risco ou erro comum | Filtros de vista não limitam o cálculo; divisão por valores pequenos e unidades incompatíveis exigem tratamento explícito. |

### Combinar canais

Combina versões explicitamente vinculadas dos canais com uma fórmula restrita dentro do trabalho conectado. Ao subtrair um canal de base, avisa se a estação mudou de lugar e oferece uma referência por estação.

| Campo | Detalhe |
|---|---|
| Localização | Ferramentas > Trabalho conectado do levantamento… > Combinar canais |
| Entradas | Aliases dos canais vinculados, expressão matemática e unidade de saída declarada. |
| Saídas | Canal novo de fórmula alinhado por linha, com procedência da expressão e vínculos. |
| Quando usar | Após escolher versões compatíveis ou saídas anteriores, calcular a combinação antes de correções posteriores. |
| Risco ou erro comum | Aliases devem vincular as versões pretendidas; subtrair canais de unidades físicas diferentes produz valores sem significado. |

### Criar trechos de navegação

Atribui identificadores de trechos de navegação segundo posições, lacunas temporais, curvas e agrupamento de aquisição declarado.

| Campo | Detalhe |
|---|---|
| Localização | Ferramentas > Trabalho conectado do levantamento… > Criar trechos de navegação |
| Entradas | x/y versionadas (m), tempo (s), grupo, lacuna temporal máxima (s) e limite de curva (graus). |
| Saídas | Canal novo de identificador de trecho e procedência da segmentação. |
| Quando usar | Após validar relógio e coordenadas, separar trajetórias interrompidas antes de QC e correções por linha. |
| Risco ou erro comum | Trechos descrevem apenas continuidade; não devem virar automaticamente linhas de amarração/controle aceitas. |

### Dependências do TerraWorkbench…

Verifica disponibilidade de pacotes Python opcionais no ambiente QGIS ativo e oferece gestão de dependências.

| Campo | Detalhe |
|---|---|
| Localização | Raster > TerraWorkbench > Dependências do TerraWorkbench… |
| Entradas | Ambiente Python QGIS ativo e grupo de dependências opcionais selecionado. |
| Saídas | Estado e diagnóstico de dependências e resultado da gestão de instalação solicitada. |
| Quando usar | Antes de escolher um backend opcional, revisar sua disponibilidade aqui e retornar à ferramenta correspondente. |
| Risco ou erro comum | Um pacote instalado em outro Python pode continuar ausente no QGIS; disponibilidade não valida resultados numéricos. |

### Distância e velocidade por linha…

Calcula distância acumulada por trecho contíguo e, opcionalmente, velocidade e azimute da grade a partir de coordenadas projetadas e tempo.

| Campo | Detalhe |
|---|---|
| Localização | Bancos de levantamentos > Linha > Distância e velocidade por linha… |
| Entradas | Linhas, x/y projetadas com conversão de comprimento do SRC, tempo contínuo opcional (s). |
| Saídas | Canais versionados de distância (m), velocidade opcional (m/s) e azimute da grade (graus). |
| Quando usar | Após revisar coordenadas e tempo, derivar geometria longitudinal antes de reamostrar ou escolher limites de velocidade. |
| Risco ou erro comum | Identificadores repetidos através de lacunas não formam trajetória contínua; tempo não monotônico invalida velocidade. |

### Dividir linhas…

Cria identificadores sequenciais quando distância acumulada ou mudança de rumo atinge o limite de divisão, preservando linhas da tabela.

| Campo | Detalhe |
|---|---|
| Localização | Bancos de levantamentos > Linha > Dividir linhas… |
| Entradas | Canal de linha do banco, x/y projetadas, limite de distância (m) e de curva (graus). |
| Saídas | Canal versionado novo de linhas divididas; medições originais preservadas. |
| Quando usar | Após revisar navegação, separar curvas ou percursos longos antes de QC por linha e nivelamento. |
| Risco ou erro comum | A divisão por distância usa geometria projetada; limites de distância ou curva pequenos fragmentam perfis contínuos reais. |

### Editor de grafos…

Abre o editor visual para conectar operações do Core e executar receitas JSON portáteis.

| Campo | Detalhe |
|---|---|
| Localização | Raster > TerraWorkbench > Editor de grafos… |
| Entradas | Bandas raster do QGIS, versões de canais, matrizes NPZ opcionais e parâmetros das operações. |
| Saídas | Manifestos e resultados do fluxo, uma cópia das entradas vinculadas e camadas GeoTIFF opcionais. |
| Quando usar | Usa-se para encadear operações do Core e inspecionar suas saídas intermediárias. |
| Risco ou erro comum | Devem-se verificar as unidades, as células NoData e o significado espacial das grades antes de carregá-las no mapa. |

### Inverter direção das linhas…

Inverte trechos contíguos selecionados em um banco derivado, movendo tempos e todos os canais com suas linhas originais.

| Campo | Detalhe |
|---|---|
| Localização | Bancos de levantamentos > Linha > Inverter direção das linhas… |
| Entradas | Banco, identificadores de linha e trechos selecionados para inverter. |
| Saídas | Banco novo com trechos selecionados invertidos e valores/unidades preservados. |
| Quando usar | Após confirmar o sentido desejado do perfil, inverter linhas selecionadas antes de exibir perfis consistentes. |
| Risco ou erro comum | Inverter altera ordem das linhas, não datas de medição; algoritmos que exigem tempo crescente precisam de revisão separada. |

### Normalizar relógio

Normaliza escala e unidade declaradas do relógio de aquisição para um canal contínuo de segundos em uma receita com versões fixadas.

| Campo | Detalhe |
|---|---|
| Localização | Ferramentas > Trabalho conectado do levantamento… > Normalizar relógio |
| Entradas | Canal versionado de tempo, escala/unidade declaradas e canal de data quando necessário. |
| Saídas | Canal novo de segundos normalizados (s), com ajustes de relógio registrados. |
| Quando usar | Antes de sincronizar ou corrigir por tempo, declarar escala/data e normalizar o relógio para as etapas seguintes. |
| Risco ou erro comum | Segundos do dia, UTC e tempo GPS não são intercambiáveis; normalizar não infere data nem escala ausentes. |

### Propriedades do levantamento

Inspeciona o levantamento importado: nome do arquivo, SRC, contagens de linhas, cobertura métrica e nulos por canal atual.

| Campo | Detalhe |
|---|---|
| Localização | Banco > Propriedades do levantamento… |
| Entradas | Um banco; papéis X/Y/linha e SRC atribuídos para geometria métrica; relógio em segundos para intervalos temporais. |
| Saídas | Resumo somente leitura, JSON na área de transferência ou arquivo e CSV de canais; não publica canais. |
| Quando usar | Logo após importar, confira SRC, contagens de voo/controle, cobertura e observações ausentes antes das correções. |
| Risco ou erro comum | Espaçamento e contorno são estimativas do mapa; coordenadas geográficas usam projeção métrica local. Relógios desconhecidos ficam indisponíveis; filtros de visualização não restringem o inventário. |

### Reamostrar o banco completo…

Reamostra todos os canais do banco sobre um eixo regular de distância ou tempo dentro de trechos contíguos.

| Campo | Detalhe |
|---|---|
| Localização | Bancos de levantamentos > Banco > Reamostrar o banco completo… |
| Entradas | Banco, linhas, x/y projetadas, tempo opcional, passo de distância (m) ou tempo (s), ajustes de lacunas. |
| Saídas | Banco reamostrado novo com canais alinhados e eixo de amostragem declarado. |
| Quando usar | Após resolver lacunas e unidades de coordenadas/tempo, regularizar amostras antes de comparar perfis ou filtrar. |
| Risco ou erro comum | A interpolação cria amostras derivadas, não medições novas; passos grandes perdem detalhe e lacunas devem permanecer separadas. |

### Recortar banco por polígono…

Publica um banco derivado com linhas dentro ou na borda de um polígono válido, mantendo todos os canais alinhados.

| Campo | Detalhe |
|---|---|
| Localização | Bancos de levantamentos > Banco > Recortar banco por polígono… |
| Entradas | Banco, canais de coordenadas/SRC e polígono de recorte válido. |
| Saídas | Banco recortado novo com linhas retidas e unidades de todos os canais preservadas. |
| Quando usar | Após definir área de interesse e SRC, recortar o banco antes de QC regional ou interpolação. |
| Risco ou erro comum | Um polígono em SRC errado seleciona observações incorretas; recortar o banco altera cobertura, não apenas a vista. |

### Renumerar linhas…

Atribui identificadores sequenciais com prefixo, início e incremento escolhidos, preservando metadados de tipo de linha.

| Campo | Detalhe |
|---|---|
| Localização | Bancos de levantamentos > Linha > Renumerar linhas… |
| Entradas | Canal de linha do banco, prefixo, número inicial e incremento. |
| Saídas | Banco derivado com linhas renumeradas, unidades e metadados de tipo preservados. |
| Quando usar | Após importar rótulos inconsistentes, renumerar antes de selecionar linhas de voo e controle para uma receita. |
| Risco ou erro comum | Renumerar altera rótulos, não geometria da navegação; revisar seleções posteriores que citavam identificadores anteriores. |

### TerraWorkbench — Bancos de levantamentos…

Abre o workspace de levantamentos para importar observações, atribuir papéis e gerenciar versões derivadas imutáveis.

| Campo | Detalhe |
|---|---|
| Localização | Raster > TerraWorkbench > TerraWorkbench — Bancos de levantamentos… |
| Entradas | Arquivos de levantamento ou workspace existente com metadados e versões de canais. |
| Saídas | Bancos do workspace, papéis atribuídos, versões escolhidas e definições de receitas salvas. |
| Quando usar | No início do projeto, organizar bancos e declarar papéis de coordenadas/tempo/campo antes de construir uma receita conectada. |
| Risco ou erro comum | Atribuir papéis não converte unidades desconhecidas nem resolve relógios ambíguos; revisar metadados da importação antes de processar. |

### TerraWorkbench — Processos geofísicos…

Abre o centro de processos geofísicos para escolher e configurar uma operação Core registrada.

| Campo | Detalhe |
|---|---|
| Localização | Raster > TerraWorkbench > TerraWorkbench — Processos geofísicos… |
| Entradas | Processo Core escolhido, arquivos/canais e parâmetros declarados desse processo. |
| Saídas | Saídas específicas do processo e informações de execução exibidas pelo centro. |
| Quando usar | Após identificar tipo de dado e pergunta física, revisar o contrato do processo antes de executá-lo. |
| Risco ou erro comum | Processos com nomes parecidos podem exigir geometria e unidades diferentes; aceitar parâmetros não estabelece adequação científica. |

### Trabalho conectado do levantamento

Executa uma receita revisada do workspace com versões fixadas dos canais e referências explícitas a etapas anteriores, preservando execuções anteriores.

| Campo | Detalhe |
|---|---|
| Localização | Processing > TerraWorkbench > Preparação de levantamentos > Trabalho conectado do levantamento |
| Entradas | Pasta do workspace e receita revisada salva com vínculos às versões de canais. |
| Saídas | Trabalho registrado, procedência, novas versões de canais e artefatos de grade/modelo solicitados pela receita. |
| Quando usar | Após revisar papéis, parâmetros e versões no editor, executar a cadeia antes de aceitar seus canais derivados. |
| Risco ou erro comum | Uma receita reproduz entradas declaradas; não corrige papéis, unidades ou calibrações errados durante a revisão. |

### Unir linhas contíguas…

Rerotula trechos completos adjacentes de aquisição selecionados como uma linha sem reordenar observações.

| Campo | Detalhe |
|---|---|
| Localização | Bancos de levantamentos > Linha > Unir linhas contíguas… |
| Entradas | Canal de linha do banco, trechos adjacentes selecionados e identificador de destino. |
| Saídas | Canal versionado novo de identificador de linha; campos alinhados por linha da tabela. |
| Quando usar | Após revisar continuidade da navegação, unir trechos contíguos antes de estatísticas por linha ou nivelamento. |
| Risco ou erro comum | Compartilhar identificador não prova continuidade; unir trechos fisicamente distintos torna enganosas as correções posteriores. |

## 2. Controle de qualidade

![Controle de qualidade](../images/pt-stage-02.png)

### 05 Relatório de qualidade do canal radiométrico

Resume valores finitos, ausentes e inferiores ao mínimo, com estatísticas de distribuição de um canal radiométrico raster.

| Campo | Detalhe |
|---|---|
| Localização | Processing > TerraWorkbench > Espectrometria de raios gama > 05 Relatório de qualidade do canal radiométrico |
| Entradas | Banda radiométrica nas unidades declaradas e mínimo físico esperado. |
| Saídas | JSON: contagens de qualidade e estatísticas do canal nas unidades de entrada. |
| Quando usar | Após importar ou calibrar, identificar intervalos radiométricos inválidos antes de razões e imagens ternárias. |
| Risco ou erro comum | Um relatório estatístico QC não verifica calibração do detector nem equilíbrio secular das cadeias de urânio/tório. |

### Abrir perfis do levantamento

Abre o painel de Perfis. Use Escolher no mapa dentro do painel para inspecionar uma linha em uma posição do mapa.

| Campo | Detalhe |
|---|---|
| Localização | Raster > TerraWorkbench > Abrir perfis do levantamento |
| Entradas | Banco de levantamentos ativo, último banco usado ou primeiro banco disponível. |
| Saídas | Vista do perfil da linha escolhida, com valores nas unidades salvas e posição vinculada ao mapa. |
| Quando usar | Após publicar camadas do levantamento do workspace, selecionar uma linha ou observação próxima para revisar variações dos canais antes de decisões QC. |
| Risco ou erro comum | Apenas camadas vinculadas ao workspace fornecem contexto do banco; esta ação não amostra um transecto raster desenhado arbitrariamente. |

### Controle de qualidade

Mede o espaçamento em relação à altura livre, o ajuste ao relevo por sentido e as diferenças entre sentidos por setor. Também avalia linhas retiradas, diferenças em uma grade comum e uma revisão alinhada ao voo.

| Campo | Detalhe |
|---|---|
| Localização | Trabalho conectado ou cadeia guiada > Controle de qualidade. MDE do levantamento e controle Copernicus. |
| Entradas | Linhas de voo ordenadas em SRC projetado em metros, radar/laser confirmado ou modelo de elevação declarado conforme o caso, e canais magnéticos em nT. As verificações da grade usam configurações JSON declaradas e, opcionalmente, matrizes NPZ ou GeoTIFF locais. |
| Saídas | Diagnósticos na tela e salvos com medidas e dados ausentes, além de mapa opcional da razão por estação. As verificações da grade acrescentam resíduos no suporte comum, mapas de diferença e discordância e três vistas alinhadas. |
| Quando usar | Revisar a aquisição e comparar etapas antes de decidir como processar. |
| Risco ou erro comum | Confirmar que o radar/laser mede altura sobre o terreno. O ajuste ao relevo pode ser inconclusivo. |

### Estatísticas por linha…

Calcula por linha contagens, ausentes, extremos, média e desvio padrão populacional exatos no banco inteiro.

| Campo | Detalhe |
|---|---|
| Localização | Bancos de levantamentos > Linha > Estatísticas por linha… |
| Entradas | Banco, canal numérico (unidades declaradas) e canal identificador de linha. |
| Saídas | Tabela por linha; extremos/média/desvio nas unidades do canal e contagens adimensionais. |
| Quando usar | Após importar ou corrigir, comparar distribuições por linha antes de escolher limites de atípicos ou nivelamento. |
| Risco ou erro comum | O agrupamento segue identificador exato, não trechos contíguos; desvio populacional não é incerteza da média. |

### Estimativa automática do lag do canal

Busca uma faixa configurável de defasagem temporal e maximiza a correlação absoluta de Pearson entre um canal de resposta atrasado e um canal de referência. Lag positivo indica resposta tardia; tw_timecor é o tempo original menos o lag.

| Campo | Detalhe |
|---|---|
| Localização | Processing > TerraWorkbench > Preparação de dados de levantamento > Estimativa automática do lag do canal |
| Entradas | Pontos ordenados, tempo (s), canais atrasado e de referência, lag máximo e passo de busca (s). |
| Saídas | Pontos com lag estimado e tempo corrigido (s); curva lag–correlação. |
| Quando usar | Após sincronizar relógios contínuos, estimar atraso da resposta antes de aplicar lag com sinal às linhas. |
| Risco ou erro comum | A correlação absoluta pode escolher uma coincidência anticorrelacionada ou repetitiva; revisar a curva e a convenção tempo menos lag. |

### QC da estação base magnética

Audita amostras da estação base magnética quanto a tempo inválido ou invertido, lacunas, picos locais robustos, taxa de mudança e deriva linear do registro completo. Pode desenrolar segundos do dia ao cruzar a meia-noite.

| Campo | Detalhe |
|---|---|
| Localização | Processing > TerraWorkbench > Preparação de dados de levantamento > QC da estação base magnética |
| Entradas | Observações da base: tempo (s), campo magnético (nT), limites de lacuna/taxa/deriva e janela robusta de picos. |
| Saídas | Pontos da base com indicadores QC e resumo de lacunas, picos e deriva. |
| Quando usar | Antes de corrigir variação diurna, verificar se a base magnética cobre os tempos de voo sem picos ou lacunas. |
| Risco ou erro comum | Desenvolver meia-noite não corrige data ou escala de relógio errada; a deriva do registro inteiro não mede atividade local. |

### QC de canais radiométricos

Sinaliza janelas espectrais, tempo vivo e observações auxiliares inválidos.

| Campo | Detalhe |
|---|---|
| Localização | Ferramentas > Trabalho conectado do levantamento… > QC de canais radiométricos |
| Entradas | K, U e Th brutos e canais opcionais cósmico, ascendente, total, radônio e tempo vivo em ms. |
| Saídas | Janelas alinhadas e máscara de bits QC. |
| Quando usar | Revise as entradas gama aéreas antes das correções. |
| Risco ou erro comum | Vincule os canais pertinentes à aquisição. Campos vazios em canais alheios podem excluir linhas válidas. |

### QC de drape e altura sobre terreno contra DEM

Amostra um DEM em cada ponto, calcula altitude da plataforma menos elevação do terreno e informa resíduos da altura alvo e flags mínimas/máximas configuráveis. A transformação horizontal do SRC é automática.

| Campo | Detalhe |
|---|---|
| Localização | Processing > TerraWorkbench > Preparação de dados de levantamento > QC de drape e altura sobre terreno contra DEM |
| Entradas | Pontos com altitude da plataforma (m), MDE (m), altura desejada, tolerância e limites mínimo/máximo (m). |
| Saídas | Pontos com altura sobre MDE, resíduo ao objetivo (m) e indicadores QC; resumo de drape. |
| Quando usar | Após importar altitude da plataforma, comparar altura sobre terreno com o objetivo de voo antes de correções dependentes de altura. |
| Risco ou erro comum | A conversão horizontal de SRC não concilia datums verticais; alturas da plataforma e do MDE incompatíveis criam falhas falsas de afastamento. |

### QC de espaçamento e linhas de voo ausentes

Compara separação entre linhas de voo vizinhas com o espaçamento esperado e marca possíveis linhas ausentes.

| Campo | Detalhe |
|---|---|
| Localização | Processing > TerraWorkbench > Preparação de dados de levantamento > QC de espaçamento e linhas de voo ausentes |
| Entradas | Camada de pontos, identificadores de linha, espaçamento esperado (m) e tolerância. |
| Saídas | Tabela QC de espaçamento com separações medidas (m) e indicadores de linhas ausentes. |
| Quando usar | Após o QC de voo, revisar lacunas de cobertura antes de escolher célula e limites de interpolação. |
| Risco ou erro comum | Amarrações, trajetórias curvas ou rótulos de linha errados podem simular uma linha ausente; revisar lacunas marcadas no mapa. |

### QC de linhas de voo — navegação, altura e taxa do canal

Audita pontos ordenados das linhas de voo sem excluir observações. Adiciona intervalo temporal, espaçamento, velocidade, azimute referido ao norte verdadeiro, mudança de rumo, taxa de mudança do canal, máscara de bits e indicador de aprovação, além de uma tabela resumo por linha.

| Campo | Detalhe |
|---|---|
| Localização | Processing > TerraWorkbench > Preparação de dados de levantamento > QC de linhas de voo — navegação, altura e taxa do canal |
| Entradas | Pontos ordenados, tempo contínuo (s), linhas, valor (U), altura opcional (m), limites de velocidade/espaçamento/curva/taxa. |
| Saídas | Pontos com intervalos, espaçamento (m), velocidade (m/s), azimute ao norte verdadeiro, taxa e indicadores; resumo por linha. |
| Quando usar | Após atribuir papéis de tempo e linha, localizar lacunas de navegação, curvas e taxas anômalas antes de corrigir e nivelar. |
| Risco ou erro comum | Indicadores QC seguem limites configurados e não excluem amostras ruins; linhas desordenadas podem criar falhas falsas de velocidade ou rumo. |

### QC de linhas repetidas e correção por offset mediano

Compara linhas repetidas por correspondências com a referência mais próxima dentro de uma distância definida. A linha com mais amostras válidas de cada grupo é a referência.

| Campo | Detalhe |
|---|---|
| Localização | Processing > TerraWorkbench > Preparação de dados de levantamento > QC de linhas repetidas e correção por offset mediano |
| Entradas | Pontos com campo (U), linhas e grupos repetidos, distância máxima de pareamento (m), correção opcional de offset. |
| Saídas | Pontos de comparação repetida (U) e resumo QC por grupo com offsets medianos. |
| Quando usar | Após correções iniciais, comparar voos repetidos para avaliar repetibilidade antes de aceitar offsets ou interpolar. |
| Risco ou erro comum | Pares espaciais mais próximos podem comparar partes distintas de uma anomalia; um offset mediano não corrige erros variáveis no tempo. |

### QC de voo

Calcula velocidade de navegação, azimute da grade e indicadores de qualidade alinhados por linha na receita sem descartar observações.

| Campo | Detalhe |
|---|---|
| Localização | Ferramentas > Trabalho conectado do levantamento… > QC de voo |
| Entradas | Campo versionado, x/y (m), tempo normalizado (s), segmento/grupo e limites QC configurados. |
| Saídas | Canais de indicadores adimensionais, velocidade (m/s) e azimute da grade (graus). |
| Quando usar | Após normalizar relógio e segmentar, revisar QC da receita antes de escolher entradas de correção. |
| Risco ou erro comum | A receita informa azimute da grade enquanto QC de voo do Processing usa norte verdadeiro; diferem pela convergência meridiana. |

## 3. Correções: diurna, IGRF, atraso e altura

![Correções: diurna, IGRF, atraso e altura](../images/pt-stage-03.png)

### 01 Gravidade normal — campo de latitude GRS80

Avalia a fórmula de gravidade normal Somigliana GRS80 na latitude de cada célula sobre o elipsoide de referência.

| Campo | Detalhe |
|---|---|
| Domínio numérico | MODELO FÍSICO / GRADE ESPACIAL |
| Localização | Processing > TerraWorkbench > Correções e anomalias gravimétricas > 01 Gravidade normal — campo de latitude GRS80. Fluxo de trabalho TerraWorkbench > 01 Gravidade normal — campo de latitude GRS80 |
| Entradas | Raster georreferenciado que define a malha de saída e as latitudes geográficas. |
| Saídas | GeoTIFF: gravidade normal GRS80 (mGal). |
| Quando usar | Após validar o SRC do raster, criar o campo de latitude antes de reduzir gravidade observada. |
| Risco ou erro comum | A gravidade superficial GRS80 não é um campo normal corrigido por altura; tratá-la como gravidade na cota do sensor duplica ou omite termos de altura. |

### 02 Redução por latitude — Gravidade menos GRS80 no elipsoide

Subtrai a gravidade normal GRS80 avaliada no elipsoide de referência na latitude de cada célula. A operação não aplica redução por altura.

| Campo | Detalhe |
|---|---|
| Domínio numérico | MODELO FÍSICO / GRADE ESPACIAL |
| Localização | Processing > TerraWorkbench > Correções e anomalias gravimétricas > 02 Redução por latitude — Gravidade menos GRS80 no elipsoide. Fluxo de trabalho TerraWorkbench > 02 Redução por latitude — Gravidade menos GRS80 no elipsoide |
| Entradas | Grade de gravidade observada (mGal), georreferência transformável em latitude geográfica. |
| Saídas | GeoTIFF de gravidade observada menos gravidade normal elipsoidal (mGal). |
| Quando usar | Após verificar posições geográficas, remover variação de latitude antes de aplicar reduções de altura e massa. |
| Risco ou erro comum | A gravidade normal é avaliada no elipsoide de referência, não na altura do sensor; ainda falta tratar altura. Para uma perturbação da gravidade na altura de observação, é preciso avaliar a gravidade normal nessa mesma altura. |

### 03 Correção de ar livre

Calcula CAL = gradiente_vertical × altura geométrica. A altura de entrada está em metros e a saída em mGal; o gradiente padrão é 0,3086 mGal/m.

| Campo | Detalhe |
|---|---|
| Domínio numérico | MODELO FÍSICO / GRADE ESPACIAL |
| Localização | Processing > TerraWorkbench > Correções e anomalias gravimétricas > 03 Correção de ar livre. Fluxo de trabalho TerraWorkbench > 03 Correção de ar livre |
| Entradas | Grade de altura geométrica (m), gradiente vertical (padrão 0.3086 mGal/m). |
| Saídas | GeoTIFF: correção aditiva de ar livre (mGal). |
| Quando usar | Após fixar o datum de altura, calcular o termo de ar livre antes de somá-lo à gravidade reduzida por latitude. |
| Risco ou erro comum | Usar altura em quilômetros ou misturar alturas geométricas e ortométricas altera este termo linear. |

### 03 Taxa de dose absorvida terrestre

Forma a taxa de dose absorvida terrestre como soma ponderada de concentrações calibradas K, eU e eTh.

| Campo | Detalhe |
|---|---|
| Localização | Processing > TerraWorkbench > Espectrometria de raios gama > 03 Taxa de dose absorvida terrestre |
| Entradas | Grades alinhadas K (%), eU (ppm), eTh (ppm) e coeficientes de dose. |
| Saídas | GeoTIFF: taxa de dose absorvida terrestre (nGy/h). |
| Quando usar | Após calibrar concentrações e verificar unidades, estimar dose terrestre antes de mapear sua variação espacial. |
| Risco ou erro comum | O resultado é dose absorvida terrestre, não dose efetiva pessoal; unidades de concentração incompatíveis invalidam coeficientes. |

### 04 Anomalia ar-livre — gravidade observada + elevação

Subtrai gravidade normal GRS80 da observada e adiciona o termo linear de altura de ar livre.

| Campo | Detalhe |
|---|---|
| Localização | Processing > TerraWorkbench > Correções e anomalias gravimétricas > 04 Anomalia ar-livre — gravidade observada + elevação |
| Entradas | Raster de gravidade observada (mGal), altura geométrica (m), gradiente de ar livre (mGal/m). |
| Saídas | GeoTIFF: anomalia de ar livre (mGal). |
| Quando usar | Após revisar latitude e altura, formar anomalia de ar livre antes de subtrair atração da massa de Bouguer. |
| Risco ou erro comum | A aproximação linear de altura não remove massa topográfica e deve usar a referência geométrica declarada. |

### 05 Correção da curvatura terrestre — Bullard B

Correção de calota esférica Lambert/Bullard B para elevação terrestre não negativa. O polinômio é escalonado em densidade a partir de 2670 kg/m³.

| Campo | Detalhe |
|---|---|
| Domínio numérico | MODELO FÍSICO / GRADE ESPACIAL |
| Localização | Processing > TerraWorkbench > Correções e anomalias gravimétricas > 05 Correção da curvatura terrestre — Bullard B. Fluxo de trabalho TerraWorkbench > 05 Correção da curvatura terrestre — Bullard B |
| Entradas | Grade de elevação terrestre (m), densidade da crosta (kg/m³). |
| Saídas | GeoTIFF: termo de curvatura Bullard B (mGal). |
| Quando usar | Após definir elevações terrestres e densidade, calcular Bullard B antes de montar Bouguer completa. |
| Risco ou erro comum | Este polinômio de Lambert usa elevação terrestre não negativa; aplicá-lo no mar viola a convenção implementada. |

### 06 Anomalia Bouguer simples

Forma Bouguer simples como gravidade observada menos normal mais correção de ar livre menos atração de placa infinita.

| Campo | Detalhe |
|---|---|
| Localização | Processing > TerraWorkbench > Correções e anomalias gravimétricas > 06 Anomalia Bouguer simples |
| Entradas | Grade de gravidade observada (mGal), elevação alinhada (m), densidade e gradiente de ar livre. |
| Saídas | GeoTIFF: anomalia de Bouguer simples (mGal). |
| Quando usar | Após verificar elevação e densidade, calcular Bouguer simples antes de adicionar efeitos de terreno e curvatura. |
| Risco ou erro comum | Bouguer simples ainda contém efeitos do relevo; não deve ser rotulada Bouguer completa em terreno acidentado. |

### 07 Contagens brutas — correção de tempo morto

Aplica a correção de detector não paralisável n / (1 - n tau) à taxa n.

| Campo | Detalhe |
|---|---|
| Domínio numérico | ESPACIAL / CÉLULA A CÉLULA |
| Localização | Processing > TerraWorkbench > Espectrometria de raios gama > 07 Contagens brutas — correção de tempo morto. Fluxo de trabalho TerraWorkbench > 07 Contagens brutas — correção de tempo morto |
| Entradas | Grade de taxa bruta n (cps), tempo morto do detector tau (s). |
| Saídas | GeoTIFF: taxa corrigida por tempo morto (cps). |
| Quando usar | No início da redução de contagens brutas, corrigir tempo morto antes de subtrair fundos. |
| Risco ou erro comum | Perto de n tau = 1 a correção é instável; o tempo morto é expresso em segundos, não microssegundos. |

### 07 Correção de terreno — prismas do MDE

Calcula a diferença entre a placa infinita de Bouguer e a atração exata de prismas retangulares do MDE projetado. A saída é o termo de terreno adicionado à anomalia de Bouguer simples.

| Campo | Detalhe |
|---|---|
| Domínio numérico | MODELO FÍSICO / GRADE ESPACIAL |
| Localização | Processing > TerraWorkbench > Correções e anomalias gravimétricas > 07 Correção de terreno — prismas do MDE. Fluxo de trabalho TerraWorkbench > 07 Correção de terreno — prismas do MDE |
| Entradas | MDE projetado e geometria de observação (m), densidades de crosta/água e afastamento do receptor. |
| Saídas | GeoTIFF: correção de terreno a somar a Bouguer simples (mGal). |
| Quando usar | Após preparar um MDE projetado e densidade, calcular o termo de terreno antes de montar Bouguer completa. |
| Risco ou erro comum | A extensão finita do MDE, afastamento do receptor e discretização dos prismas afetam o termo; um MDE recortado omite relevo distante. |

### 08 Anomalia Bouguer completa — terrestre

Forma a anomalia de Bouguer completa terrestre como observada - normal GRS80 + ar livre - placa de Bouguer + terreno - Bullard B. As entradas devem ser rasters alinhados.

| Campo | Detalhe |
|---|---|
| Localização | Processing > TerraWorkbench > Correções e anomalias gravimétricas > 08 Anomalia Bouguer completa — terrestre |
| Entradas | Grade alinhada de gravidade observada (mGal), elevações/MDE (m), densidade e ajustes de terreno/curvatura. |
| Saídas | GeoTIFF: anomalia de Bouguer completa terrestre (mGal). |
| Quando usar | Após revisar gravidade normal, ar livre, placa, terreno e curvatura, montar a anomalia terrestre antes da análise regional. |
| Risco ou erro comum | Um sinal errado no terreno ou Bullard B altera Bouguer completa sistematicamente; cobertura incompleta do MDE continua sendo uma limitação. |

### 08 Contagens brutas — fundo da aeronave, cósmico e radônio

Subtrai fundos explícitos de aeronave, cósmico e atmosférico/radônio das taxas brutas.

| Campo | Detalhe |
|---|---|
| Domínio numérico | ESPACIAL / CÉLULA A CÉLULA |
| Localização | Processing > TerraWorkbench > Espectrometria de raios gama > 08 Contagens brutas — fundo da aeronave, cósmico e radônio. Fluxo de trabalho TerraWorkbench > 08 Contagens brutas — fundo da aeronave, cósmico e radônio |
| Entradas | Grade de janela bruta (cps), fundo da aeronave e termos cósmico/radônio (cps). |
| Saídas | GeoTIFF: taxa da janela sem fundos (cps). |
| Quando usar | Após corrigir tempo morto, remover contagens não terrestres antes de stripping e calibração de sensibilidade. |
| Risco ou erro comum | Coeficientes de fundo devem vir da calibração do levantamento; subtração excessiva cria taxas terrestres negativas. |

### 09 Contagens brutas — correção de atenuação por altura

Normaliza taxas a uma altura de referência sobre terreno por atenuação exponencial com o coeficiente do canal.

| Campo | Detalhe |
|---|---|
| Localização | Processing > TerraWorkbench > Espectrometria de raios gama > 09 Contagens brutas — correção de atenuação por altura |
| Entradas | Grade de taxa (cps), altura alinhada sobre terreno (m), altura de referência (m), coeficiente de atenuação (1/m). |
| Saídas | GeoTIFF: taxa normalizada à altura de referência (cps). |
| Quando usar | Após corrigir fundos e stripping, compensar variações de altura antes de converter taxas em concentrações. |
| Risco ou erro comum | A altura é sobre terreno, não altitude elipsoidal; um coeficiente de atenuação errado amplifica artefatos de altura. |

### 09 Profundidade isostática do Moho de Airy

Estima a profundidade do Moho, positiva para baixo, somando à profundidade de referência a elevação multiplicada pela densidade crustal e dividida pelo contraste manto–crosta. Este modelo local de Airy usa uma única grade de elevação com sinal.

| Campo | Detalhe |
|---|---|
| Domínio numérico | MODELO FÍSICO / GRADE ESPACIAL |
| Localização | Processing > TerraWorkbench > Correções e anomalias gravimétricas > 09 Profundidade isostática do Moho de Airy. Fluxo de trabalho TerraWorkbench > 09 Profundidade isostática do Moho de Airy |
| Entradas | Grade topográfica/de embasamento (m), profundidade do Moho de referência (m), densidades da crosta e manto (kg/m³). |
| Saídas | GeoTIFF: profundidade do Moho de Airy (m). |
| Quando usar | Após definir densidades e carga regional, construir a interface Airy antes de calcular gravidade das raízes. |
| Risco ou erro comum | Use metros e um contraste de densidade manto–crosta positivo. Este acesso não aplica termos específicos de carga de água ou flexura. Interprete a saída como estimativa de compensação local. |

### 10 Anomalia residual isostática de Airy

Subtrai de Bouguer a gravidade de raízes de Airy cartesianas finitas. As alturas de observação devem alinhar com Bouguer; o embasamento regional independente pode ser maior e mais grosso no mesmo CRS métrico.

| Campo | Detalhe |
|---|---|
| Localização | Processing > TerraWorkbench > Correções e anomalias gravimétricas > 10 Anomalia residual isostática de Airy |
| Entradas | Grade de Bouguer (mGal), alturas de observação e grades regionais de embasamento/água (m), densidades de crosta/manto/água. |
| Saídas | GeoTIFF: resíduo isostático Airy de raízes finitas (mGal). |
| Quando usar | Após a redução de Bouguer completa e um modelo de Airy, revisar o suporte regional finito antes de interpretar resíduos isostáticos. |
| Risco ou erro comum | A extensão regional finita omite atração de raízes externas; Bouguer e alturas de observação devem compartilhar referência vertical. |

### 10 Contagens corrigidas — calibração de sensibilidade

Subtrai o offset de calibração da taxa corrigida e divide pela sensibilidade do levantamento para obter concentração.

| Campo | Detalhe |
|---|---|
| Domínio numérico | ESPACIAL / CÉLULA A CÉLULA |
| Localização | Processing > TerraWorkbench > Espectrometria de raios gama > 10 Contagens corrigidas — calibração de sensibilidade. Fluxo de trabalho TerraWorkbench > 10 Contagens corrigidas — calibração de sensibilidade |
| Entradas | Grade de canal corrigido (cps), offset (cps), sensibilidade (cps por % K ou por ppm eU/eTh). |
| Saídas | GeoTIFF: concentração calibrada (% K ou ppm eU/eTh). |
| Quando usar | Após corrigir tempo morto, fundos, stripping e altura, converter cps antes de produtos quantitativos K/eU/eTh. |
| Risco ou erro comum | A sensibilidade corresponde a detector, canal e geometria de calibração; o valor padrão não certifica unidades de concentração. |

### 11 Janelas brutas — stripping espectral calibrado

Resolve o sistema de resposta de janelas 3×3 para remover contaminação espectral cruzada K/U/Th.

| Campo | Detalhe |
|---|---|
| Localização | Processing > TerraWorkbench > Espectrometria de raios gama > 11 Janelas brutas — stripping espectral calibrado |
| Entradas | Três grades alinhadas de taxas K/U/Th (cps), seis coeficientes de resposta cruzada. |
| Saídas | Um GeoTIFF de três bandas: taxas das janelas K/U/Th com stripping (cps). |
| Quando usar | Após tempo morto e fundos, separar janelas sobrepostas antes de converter altura e sensibilidade. |
| Risco ou erro comum | Uma matriz mal condicionada ou com ordem errada amplifica ruído e mistura canais elementares. |

### 11 Residual isostático de Airy (FFT periódica)

Gravidade de raízes de Airy pela série de Parker em um plano de observação constante. A grade regional completa se repete periodicamente, incluindo sua média; não ajusta constantes nem preenche lacunas.

| Campo | Detalhe |
|---|---|
| Localização | Processing > TerraWorkbench > Correções e anomalias gravimétricas > 11 Residual isostático de Airy (FFT periódica) |
| Entradas | Grade de Bouguer (mGal), grades regionais completas de embasamento/água (m), plano de observação constante e densidades Airy. |
| Saídas | GeoTIFF: resíduo isostático Airy periódico (mGal). |
| Quando usar | Após preparar uma grade regional Airy completa, comparar gravidade de raízes periódicas com Bouguer antes de escolher um modelo residual isostático. |
| Risco ou erro comum | A repetição periódica, incluindo a carga média, difere de raízes finitas; a série de Parker exige verificar convergência. |

### Altura STP e atenuação

Usa altura STP equivalente para normalizar exponencialmente à referência calibrada.

| Campo | Detalhe |
|---|---|
| Localização | Ferramentas > Trabalho conectado do levantamento… > Altura STP e atenuação |
| Entradas | Taxas separadas, altura sobre terreno, °C e kPa opcionais e magnitudes de atenuação por janela. |
| Saídas | Taxas normalizadas e altura STP em metros. |
| Quando usar | Aplique antes de calibrar por sensibilidades. |
| Risco ou erro comum | Use altura sobre o terreno e respeite a faixa de alturas e as hipóteses topográficas da calibração. |

### Anomalia Bouguer marinha e costeira

Reduz a anomalia de ar livre de estação a Bouguer costeira simples ou completa.

| Campo | Detalhe |
|---|---|
| Localização | Processing > TerraWorkbench > Preparação de levantamentos > Anomalia Bouguer marinha e costeira |
| Entradas | Anomalia ar livre, profundidade positiva para baixo, altitude do terreno e densidades. O modo completo acrescenta altitude do sensor e MDE combinado. |
| Saídas | Pontos de estação com anomalia e termos com sinal em mGal. |
| Quando usar | Reduzir estações sobre água e terra em um levantamento costeiro. |
| Risco ou erro comum | Revise o nível médio do mar, o sinal da batimetria e a cobertura do MDE finito. |

### Anomalia Bouguer simples

Subtrai a atração da placa infinita da anomalia de ar livre.

| Campo | Detalhe |
|---|---|
| Localização | Ferramentas > Trabalho conectado do levantamento… > Anomalia Bouguer simples |
| Entradas | Anomalia ar livre, altitude do terreno em m e densidades de rocha/água em kg/m³. O modo costeiro também usa profundidade da água positiva para baixo em metros. |
| Saídas | Anomalia simples e termo de placa em mGal. |
| Quando usar | Revisar a redução por densidade antes da modelagem opcional do terreno. |
| Risco ou erro comum | Relevo local acentuado pode dominar a redução de placa infinita. |

### Anomalia gravimétrica ar livre

Subtrai a gravidade normal e soma o termo linear de altitude no datum declarado.

| Campo | Detalhe |
|---|---|
| Localização | Ferramentas > Trabalho conectado do levantamento… > Anomalia gravimétrica ar livre |
| Entradas | Gravidade absoluta e normal em mGal, altitude de observação em m e gradiente em mGal/m. |
| Saídas | Anomalia ar livre e termo de altitude em mGal. |
| Quando usar | Obter a anomalia para Bouguer ou mapear o campo de ar livre. |
| Risco ou erro comum | Um datum vertical errado ou uma entrada relativa introduzem viés. |

### Anomalia magnética — remover campo principal IGRF-14

Avalia o IGRF-14 independentemente em cada ponto válido e subtrai sua intensidade total do campo magnético total observado. Gera componentes leste, norte e positiva para baixo em nT, além de declinação, inclinação, intensidade total e anomalia.

| Campo | Detalhe |
|---|---|
| Localização | Processing > TerraWorkbench > Preparação de dados de levantamento > Anomalia magnética — remover campo principal IGRF-14 |
| Entradas | Pontos com campo total (nT), altitude elipsoidal (m), campo de data de calendário ou data fixa. |
| Saídas | Pontos com anomalia e campos IGRF leste/norte/baixo/total (nT), inclinação e declinação (graus). |
| Quando usar | Após confirmar data e altitude elipsoidal do levantamento, remover o campo principal antes de nivelar e transformar magnetometria. |
| Risco ou erro comum | IGRF modela campo principal, não variação diurna nem remanência; data ou datum de altura errados alteram a anomalia. |

### Aplicar modelos de sensores UAV

Aplica modelos UAV aceitos e imutáveis por grupo sensor/data e registra a contribuição removida da plataforma.

| Campo | Detalhe |
|---|---|
| Localização | Ferramentas > Trabalho conectado do levantamento… > Aplicar modelos de sensores UAV |
| Entradas | Canais versionados de campo total/vetorial, tempo, atribuição sensor/data e referências a modelos aceitos. |
| Saídas | Canais de campo compensado e interferência removida (nT), com procedência do modelo. |
| Quando usar | Após atribuir sensor e data e ajustar um modelo com um voo de calibração, ou com linhas de produção se esse voo faltar, compensar a interferência da aeronave antes de gradientes ou nivelamento. |
| Risco ou erro comum | Um modelo calibrado para um sensor/data não se transfere apenas pelo nome; grupos não cobertos não devem herdar coeficientes alheios. |

### Base, lag e rumo

Aplica correções revisadas de base, lag com sinal, rumo e Hampel da receita com diagnósticos alinhados por linha.

| Campo | Detalhe |
|---|---|
| Localização | Ferramentas > Trabalho conectado do levantamento… > Base, lag e rumo |
| Entradas | Campo (nT), tempo (s), linhas, canais de base/referência, um lag conhecido com o ensaio que o sustenta e ajustes de calibração revisados. |
| Saídas | Canais de campo corrigido e correções lag/despike/base/rumo/total (nT). |
| Quando usar | Após revisar relógio normalizado e calibração, corrigir o canal magnético antes de remover IGRF ou nivelar conforme configuração. |
| Risco ou erro comum | Um lag conhecido se aplica a todas as linhas da etapa. Um rumo não nulo exige calibração revisada. A melhora visual não valida os coeficientes. Uma base deslocada com menos de 100 nT de diferença não gera aviso. |

### Bouguer completa com MDE

Combina placa com sinal, terreno por prismas finitos e Bullard B em estações terrestres e costeiras.

| Campo | Detalhe |
|---|---|
| Localização | Ferramentas > Trabalho conectado do levantamento… > Bouguer completa com MDE |
| Entradas | Canal ar livre, estações e altitudes, MDE local orientado ao norte e densidade em kg/m³. O modo costeiro usa profundidade positiva para baixo e cotas do fundo no MDE. |
| Saídas | Anomalia completa, placa, terreno e curvatura em mGal, com SHA-256 do MDE. |
| Quando usar | Reduzir estações sobre água e terra em um levantamento costeiro. |
| Risco ou erro comum | A extensão finita e um datum vertical inconsistente podem enviesar o resultado. |

### Concentrações e taxa de dose absorvida

Converte contagens corrigidas em concentrações aparentes e taxas de dose absorvida.

| Campo | Detalhe |
|---|---|
| Localização | Ferramentas > Trabalho conectado do levantamento… > Concentrações e taxa de dose absorvida |
| Entradas | Taxas corrigidas à referência de calibração e sensibilidades do detector. |
| Saídas | K em %, eU e eTh em ppm e dose absorvida em nGy/h. |
| Quando usar | Reduza as taxas corrigidas antes de calcular razões ou grades. |
| Risco ou erro comum | Informe sensibilidades para o detector na mesma altura de referência. |

### Correção da lâmina de Bouguer (Bullard A)

Calcula o efeito gravitacional da topografia pela aproximação da placa infinita de Bouguer implementada pelo Harmonica. As alturas devem ser geométricas e expressas em metros; a saída é em mGal.

| Campo | Detalhe |
|---|---|
| Domínio numérico | MODELO FÍSICO / GRADE ESPACIAL |
| Localização | Processing > TerraWorkbench > Correções e anomalias gravimétricas > Correção da lâmina de Bouguer (Bullard A). Fluxo de trabalho TerraWorkbench > Correção da lâmina de Bouguer (Bullard A) |
| Entradas | Raster de altura geométrica (m), densidades de crosta e água (kg/m³). |
| Saídas | GeoTIFF: atração da placa de Bouguer (mGal). |
| Quando usar | Após a redução de ar livre, calcular a placa antes de subtraí-la para Bouguer simples. |
| Risco ou erro comum | A placa infinita ignora relevo local; densidade e convenção de altura terrestre ou aquática controlam sinal e magnitude. |

### Correção de gravidade móvel — deriva, campo de maré e Eötvös

Subtrai a deriva linear e a maré fornecida ou terrestre Longman 1959 e aplica o termo Eötvös escolhido.

| Campo | Detalhe |
|---|---|
| Localização | Processing > TerraWorkbench > Preparação de dados de levantamento > Correção de gravidade móvel — deriva, campo de maré e Eötvös |
| Entradas | Pontos ordenados (mGal e segundos), linhas, fonte de maré, taxa de deriva e sinal Eötvös. Longman usa origem ISO 8601 com fuso, altura da observação e fator de amplitude. |
| Saídas | Pontos com gravidade móvel corrigida e diagnósticos de correção (mGal). |
| Quando usar | Após revisar posição e tempo, corrija os termos instrumentais e de maré antes de reduzir e interpolar a gravidade. |
| Risco ou erro comum | A contribuição de maré segue o sinal para baixo da gravidade observada. Revise o deslocamento UTC e a convenção Eötvös. |

### Correção de levantamento radiométrico — janelas brutas para K/eU/eTh

Aplica correção de tempo morto usando a contagem total, subtração explícita do fundo por janela, stripping espectral 3x3 calibrado, normalização opcional por altura sobre o terreno e conversão por sensibilidade antes da interpolação. Preserva os campos originais e acrescenta cps corrigidos, K (%), eU (ppm), eTh (ppm), dose e um indicador de validade.

| Campo | Detalhe |
|---|---|
| Localização | Processing > TerraWorkbench > Espectrometria de raios gama > Correção de levantamento radiométrico — janelas brutas para K/eU/eTh |
| Entradas | Pontos com taxas K/U/Th e total (cps), altura (m), tempo morto (s), fundos, matriz de resposta, atenuação e sensibilidades. |
| Saídas | Pontos com cps corrigidos, K (%), eU/eTh (ppm), dose (nGy/h) e indicador de validade; campos brutos preservados. |
| Quando usar | Após revisar janelas brutas e altura sobre terreno, executar a cadeia calibrada antes de interpolar concentrações. |
| Risco ou erro comum | Usar contagens de uma janela para tempo morto total ou repetir correções em concentrações calibradas altera todos os canais. |

### Correção de linhas magnéticas — base, lag, rumo e despike

Corrige linhas magnéticas ordenadas antes do nivelamento de cruzamentos e da interpolação. Um lag com sinal amostra a entrada em tempo + lag; a variação da estação base é interpolada apenas dentro de sua cobertura temporal; o rumo usa coeficientes explícitos de cosseno/seno; o despike Hampel preserva o campo bruto.

| Campo | Detalhe |
|---|---|
| Localização | Processing > TerraWorkbench > Preparação de dados de levantamento > Correção de linhas magnéticas — base, lag, rumo e despike |
| Entradas | Pontos ordenados por linha com campo (nT), tempo (s), tempo/campo da base, lag com sinal, coeficientes de rumo e ajustes Hampel. |
| Saídas | Pontos com campo bruto, canal magnético corrigido e diagnósticos por componente (nT). |
| Quando usar | Após o QC de voo/base e a estimativa de lag, corrigir efeitos da aquisição magnética antes de nivelar cruzamentos. |
| Risco ou erro comum | O lag com sinal amostra tempo mais lag, enquanto o estimador informa tempo corrigido como tempo menos lag; a base exige relógios sobrepostos. |

### Despike radiométrico — mediana/MAD local

Substitui valores atípicos pela mediana local com uma regra de desvio absoluto mediano em janela quadrada com bordas refletidas. As lacunas são preenchidas temporariamente com a mediana global para calcular as estatísticas e são mascaradas na saída.

| Campo | Detalhe |
|---|---|
| Domínio numérico | ESPACIAL / JANELA LOCAL |
| Localização | Processing > TerraWorkbench > Espectrometria de raios gama > Despike radiométrico — mediana/MAD local. Fluxo de trabalho TerraWorkbench > Despike radiométrico — mediana/MAD local |
| Entradas | Grade radiométrica (unidades do canal), raio da vizinhança (células), limite em sigmas MAD. |
| Saídas | GeoTIFF: canal radiométrico sem picos nas unidades de entrada. |
| Quando usar | Após marcar picos no QC radiométrico, testar despike antes de razões e realces de variações locais. |
| Risco ou erro comum | Um alvo radiométrico real compacto pode cumprir a regra de atípico; comparar células substituídas com o original. |

### Estimar densidade Bouguer

Ajusta intercepto e densidade de placa Parasnis por mínimos quadrados ponderados.

| Campo | Detalhe |
|---|---|
| Localização | Ferramentas > Trabalho conectado do levantamento… > Estimar densidade Bouguer |
| Entradas | Anomalia ar livre, altitude de terreno não negativa e incerteza de gravidade. |
| Saídas | Densidade e desvio condicional (kg/m³), e resíduo em mGal. |
| Quando usar | Comparar uma densidade de redução de teste usando várias altitudes. |
| Risco ou erro comum | Geologia correlacionada com o relevo pode enviesar a densidade. |

### Fundo da aeronave e cósmico

Subtrai o intercepto da aeronave e a resposta calibrada à janela cósmica.

| Campo | Detalhe |
|---|---|
| Localização | Ferramentas > Trabalho conectado do levantamento… > Fundo da aeronave e cósmico |
| Entradas | Janelas corrigidas pelo tempo vivo, monitor cósmico e fundos e inclinações por canal. |
| Saídas | Taxas elementares, totais e ascendentes após remoção de fundo conforme seleção. |
| Quando usar | Execute antes de isolar a resposta ao radônio atmosférico. |
| Risco ou erro comum | Mantenha as linhas na ordem de aquisição e defina uma lacuna de relógio adequada para Hann. |

### Gradiente de sensores sincronizados

Calcula a diferença finita com sinal (B - A) dividida pela separação dos sensores na direção A→B, nas linhas A sincronizadas sem parear datas distintas.

| Campo | Detalhe |
|---|---|
| Localização | Ferramentas > Trabalho conectado do levantamento… > Gradiente de sensores sincronizados |
| Entradas | Campo dos sensores (nT), identificadores, tempo sincronizado (s), x/y/altura (m), SRC métrico e base mínima. |
| Saídas | Canal gradiente (nT/m) e separação dos sensores (m), alinhados às linhas do sensor A. |
| Quando usar | Após alinhar relógios dos sensores e compensar plataforma, derivar gradiente da base medida antes de interpretar pequenas variações magnéticas. |
| Risco ou erro comum | Inverter ordem dos sensores inverte o sinal do gradiente; uma base curta ou incerta amplifica erros de posição e campo. |

### Gravidade normal (GRS80)

Calcula o campo normal de Somigliana no elipsoide GRS80 com a latitude geodésica.

| Campo | Detalhe |
|---|---|
| Localização | Ferramentas > Trabalho conectado do levantamento… > Gravidade normal (GRS80) |
| Entradas | X e Y do levantamento com o SRC declarado. |
| Saídas | Canal de gravidade normal em mGal. |
| Quando usar | Preparar o campo de referência antes de reduzir a gravidade absoluta. |
| Risco ou erro comum | Um SRC errado gera viés dependente da latitude. |

### Gravímetro, deriva, maré e Eötvös

Subtrai maré fornecida ou Longman 1959 e corrige a deriva. Ajusta uma rede multibase ancorada para circuitos estacionários ou aplica Eötvös com sinal em linhas móveis.

| Campo | Detalhe |
|---|---|
| Localização | Ferramentas > Trabalho conectado do levantamento… > Gravímetro, deriva, maré e Eötvös |
| Entradas | Leituras calibradas e segundos. Escolha a fonte de maré e o modo de deriva. A rede usa estações, circuitos, bases fixas e erros de leitura. |
| Saídas | Gravidade corrigida e canais de correção, além de resíduos, marcas de valores atípicos e erros padrão por estação para uma rede. |
| Quando usar | Preparar as observações antes de reduzir ao ar livre. |
| Risco ou erro comum | As repetições de uma base abrangem o levantamento. A rede multibase exige repetições e tempos suficientes para determinar cada inclinação. |

### Radônio atmosférico

Retira a contribuição atmosférica de radônio estimada na janela U descendente.

| Campo | Detalhe |
|---|---|
| Localização | Ferramentas > Trabalho conectado do levantamento… > Radônio atmosférico |
| Entradas | Taxas com fundo corrigido e proxy fornecido ou janela U ascendente calibrada com termos de contribuição do terreno. |
| Saídas | Taxas com radônio subtraído e proxy de radônio no U descendente em cps. |
| Quando usar | Aplique antes de resolver a sobreposição Compton entre janelas. |
| Risco ou erro comum | Escolha comprimentos de filtro e constantes do detector e confira os resíduos. |

### Razões de radioelementos

Calcula eU/eTh, eU/K e eTh/K com denominadores locais ou amostras acumuladas.

| Campo | Detalhe |
|---|---|
| Localização | Ferramentas > Trabalho conectado do levantamento… > Razões de radioelementos |
| Entradas | K, eU e eTh calibrados, limiares e linhas para acumulação. Defina limiares por elemento e amostra nos dois modos. |
| Saídas | Três canais de razões e contagem opcional de amostras na janela. |
| Quando usar | Compare proporções de radioelementos com suporte suficiente. |
| Risco ou erro comum | Denominadores baixos ou lacunas reduzem o suporte. Confira quais limiares foram atingidos. |

### Remover IGRF por data

Avalia IGRF por data na posição e altura de cada linha válida e subtrai intensidade do campo principal na receita.

| Campo | Detalhe |
|---|---|
| Localização | Ferramentas > Trabalho conectado do levantamento… > Remover IGRF por data |
| Entradas | Campo total (nT), x/y com SRC, altura elipsoidal (m), vínculos e ajustes de data. |
| Saídas | Canais de anomalia e intensidade principal removida (nT), com procedência da data/modelo. |
| Quando usar | Após revisar relógio/data e altitude, formar a anomalia magnética antes de nivelar e interpolar na receita. |
| Risco ou erro comum | Uma data fixa pode representar mal levantamentos de várias datas; a referência de altura deve coincidir com as hipóteses de entrada IGRF. |

### Remover picos do sensor

Detecta picos instrumentais curtos com a quarta diferença. Um segundo sensor da mesma plataforma cancela quase toda a geologia e guia o reparo.

| Campo | Detalhe |
|---|---|
| Localização | Ferramentas > Trabalho conectado do levantamento… > Remover picos do sensor |
| Entradas | Campo bruto (nT), segundo sensor opcional (nT), tempo (s), linhas, quarta diferença mínima (nT), razão ao nível local, evento mais longo (amostras) e lacuna do relógio (s). |
| Saídas | Campo limpo e componente removida (nT), e marcas: 1 reparada, 2 para revisar. |
| Quando usar | Após o QC de voo e antes de compensar, uma vez por sensor sobre o canal bruto. |
| Risco ou erro comum | Com um só sensor, anomalias rasas e estreitas se parecem com picos. Degraus, eventos longos e extremos de linha mantêm o valor e exigem revisão no perfil. |

### Separação Compton

Resolve a matriz calibrada de resposta K/U/Th com gradientes de altura opcionais.

| Campo | Detalhe |
|---|---|
| Localização | Ferramentas > Trabalho conectado do levantamento… > Separação Compton |
| Entradas | Janelas com fundo corrigido, coeficientes de plataformas de calibração e altura sobre terreno opcional. |
| Saídas | Taxas separadas de K, U e Th em cps. |
| Quando usar | Execute antes da atenuação exponencial e conversão em concentração. |
| Risco ou erro comum | Confira o sentido dos coeficientes e seu condicionamento. Os gradientes são expressos por metro. |

### Tempo vivo / tempo morto

Normaliza as taxas selecionadas pelo tempo vivo de aquisição.

| Campo | Detalhe |
|---|---|
| Localização | Ferramentas > Trabalho conectado do levantamento… > Tempo vivo / tempo morto |
| Entradas | Taxas normalizadas pelo intervalo e tempo vivo medido, ou taxa total do detector e tempo morto em segundos. |
| Saídas | Taxas corrigidas pelo tempo vivo em cps. |
| Quando usar | Execute antes de estimar fundos instrumentais e atmosféricos. |
| Risco ou erro comum | Use um modelo de correção e confira a convenção da taxa total do detector. |

## 4. Nivelamento e micronivelamento

![Nivelamento e micronivelamento](../images/pt-stage-04.png)

### Controle de cruzamentos e nivelamento por linhas de amarração

Encontra cruzamentos entre linhas de voo e amarração, interpola observações, rejeita valores atípicos com MAD robusto e resolve correções constantes, lineares ou quadráticas amortecidas de média zero para cada linha conectada. As posições polinomiais são normalizadas por linha e o amortecimento limita oscilações sem suporte nas extremidades.

| Campo | Detalhe |
|---|---|
| Localização | Processing > TerraWorkbench > Preparação de dados de levantamento > Controle de cruzamentos e nivelamento por linhas de amarração |
| Entradas | Pontos ordenados, canal de campo (U), identificadores de linha/tipo, rótulos de amarração, limite MAD e ordem de correção 0–2. |
| Saídas | Pontos nivelados (U), pontos QC de cruzamentos e tabela de correções por linha. |
| Quando usar | Após correções físicas, usar cruzamentos de voo e amarração para reduzir offsets de linha antes de interpolar e micronivelar resíduos. |
| Risco ou erro comum | Redes de cruzamentos desconectadas carecem de datum comum; ajustes de ordem alta podem curvar extremos pouco controlados apesar do amortecimento. |

### Micronivelamento direcional

No trabalho conectado, revise a correção máxima em unidades do campo e a largura gaussiana à meia altura da suavização ao longo de cada linha. O limite automático usa o percentil 75 do valor absoluto das medianas de corrugação por linha, limitado pelo RMS dos cruzamentos aceitos quando disponível. A largura proposta é o dobro do espaçamento entre linhas, ou 500 m quando o espaçamento é desconhecido. A ferramenta de raster usa o percentil 75 da corrugação absoluta do raster e aceita um RMS de cruzamentos opcional. Confira o percentual limitado antes da suavização, a energia quadrática média removida em unidades do campo ao quadrado e o aviso quando o pico excede o RMS dos cruzamentos.

| Campo | Detalhe |
|---|---|
| Localização | Processing > TerraWorkbench > Preparação de dados de levantamento > Micronivelamento direcional |
| Entradas | Grade preliminar de campo (U), azimute de voo, comprimento transversal máximo e longitudinal mínimo. |
| Saídas | GeoTIFFs: campo micronivelado e corrugação estimada (U). |
| Quando usar | Após nivelar cruzamentos e obter uma grade preliminar, remover faixas residuais de aquisição antes dos mapas finais de derivadas. |
| Risco ou erro comum | O micronivelamento pode apagar geologia paralela ao voo; revisar a grade de correção salva com controles independentes. |

### Micronivelamento direcional

Remove corrugação direcional de uma grade anterior da receita e subtrai a correção amostrada dos valores pontuais originais. No trabalho conectado, revise a correção máxima em unidades do campo e a largura gaussiana à meia altura da suavização ao longo de cada linha. O limite automático usa o percentil 75 do valor absoluto das medianas de corrugação por linha, limitado pelo RMS dos cruzamentos aceitos quando disponível. A largura proposta é o dobro do espaçamento entre linhas, ou 500 m quando o espaçamento é desconhecido. A ferramenta de raster usa o percentil 75 da corrugação absoluta do raster e aceita um RMS de cruzamentos opcional. Confira o percentual limitado antes da suavização, a energia quadrática média removida em unidades do campo ao quadrado e o aviso quando o pico excede o RMS dos cruzamentos.

| Campo | Detalhe |
|---|---|
| Localização | Ferramentas > Trabalho conectado do levantamento… > Micronivelamento direcional |
| Entradas | Grade magnética anterior (nT), x/y (m), azimute de voo e ajustes de comprimentos direcionais. |
| Saídas | Grade micronivelada; canais alinhados de valor e componente removida (nT). Comparar RMS da correção, RMS de cruzamentos e amplitude P95–P05 do campo. |
| Quando usar | Após nivelar com controles aceitos e interpolar preliminarmente, remover faixas residuais antes dos filtros magnéticos finais. |
| Risco ou erro comum | Um resíduo pequeno por linha não prova micronivelamento seguro; revisar geologia paralela ao voo na grade removida. |

### Nivelar com controles aceitos

Ajuste robusto de constantes e opção de nivelamento magnético variável ponderado pela incerteza e validado com controles completos.

| Campo | Detalhe |
|---|---|
| Localização | Ferramentas > Trabalho conectado do levantamento… > Nivelar com controles aceitos |
| Entradas | Campo corrigido em nT, coordenadas projetadas em metros, linhas e máscara aceita. O modo variável exige altitude de observação em metros com datum comum. |
| Saídas | Campo nivelado, correção por ponto, cruzamentos confiáveis, incerteza, correção máxima e decisão da validação. A tabela de cruzamentos inclui gradiente local, diferença de altura e revisão relativa ao levantamento. |
| Quando usar | Após corrigir magnetometria e aceitar controles, reduzir desajustes nos cruzamentos antes da interpolação conectada. |
| Risco ou erro comum | Linhas da tabela sem restrição ficam nulas, não zero implícito; trechos de navegação inferidos não constituem controles aceitos. |

## 5. Interpolação em grade

![Interpolação em grade](../images/pt-stage-05.png)

### Interpolar pontos do levantamento para GeoTIFF

O método bidirecional interpola linearmente ao longo de cada perfil. As novas execuções bidirecionais usam por padrão a cúbica natural entre perfis, com quatro intervalos de trabalho por célula de saída e reamostragem cúbica para os eixos do SRC. Une trechos de voo quase colineares e aplica os limites de lacunas e cobertura. Para reproduzir a configuração histórica, escolha linear ou PCHIP com uma subdivisão. Use o azimute estimado ou informe um azimute medido a partir do norte da grade. A tendência opcional ajusta um plano, interpola os resíduos e repõe o plano.

| Campo | Detalhe |
|---|---|
| Localização | Processing > TerraWorkbench > Preparação de dados de levantamento > Interpolar pontos do levantamento para GeoTIFF |
| Entradas | Pontos com canal numérico (U), SRC projetado, tamanho de célula, método e ajustes de cobertura/lacunas. |
| Saídas | GeoTIFF: campo interpolado do levantamento (U), com máscara de cobertura declarada. |
| Quando usar | Após corrigir e nivelar, escolher uma célula sustentada pela separação de linhas e amostras antes de filtrar a grade. |
| Risco ou erro comum | Células finas não aumentam resolução medida; interpolação ilimitada pode preencher áreas não levantadas que depois parecem dados FFT válidos. |

### Interpolar todo o levantamento

Interpola o canal escolhido do levantamento em uma malha métrica regular e publica grades e valores amostrados por linha. As novas execuções bidirecionais usam uma spline cúbica natural com quatro subdivisões por célula.

| Campo | Detalhe |
|---|---|
| Localização | Ferramentas > Trabalho conectado do levantamento… > Interpolar todo o levantamento |
| Entradas | Campo versionado (U), x/y (m), SRC métrico, espaçamento e ajustes de interpolação/cobertura. O filtro opcional ao longo da linha requer identificadores de linha, tempo de aquisição em segundos e largura ímpar em amostras. |
| Saídas | Grade GeoTIFF, artefato interno e campo interpolado alinhado por linha (U). |
| Quando usar | Após corrigir e nivelar na receita, interpolar o campo aceito antes de micronivelar ou filtrar grades. |
| Risco ou erro comum | A receita usa cobertura declarada e seleção opcional de sensor; espaçamento fino não recupera geologia não amostrada. |

### Interpolação de grade sinc com janela (Lanczos)

Reamostra uma grade regular por um núcleo de interpolação sin(x)/x com janela.

| Campo | Detalhe |
|---|---|
| Domínio numérico | ESPACIAL / INTERPOLAÇÃO |
| Localização | Processing > TerraWorkbench > Preparação de dados de levantamento > Interpolação de grade sinc com janela (Lanczos). Fluxo de trabalho TerraWorkbench > Interpolação de grade sinc com janela (Lanczos) |
| Entradas | Raster regular projetado orientado ao norte (U), fatores inteiros de expansão X/Y e suporte Lanczos em lóbulos. |
| Saídas | GeoTIFF em uma malha mais fina com os mesmos centros extremos e unidade de campo U. Cada espaçamento de saída é o de entrada dividido pelo fator de expansão correspondente. |
| Quando usar | Após escolher uma malha comum de comparação, reamostrar um produto interpolado antes de sobrepor ou operar grades. |
| Risco ou erro comum | A interpolação sinc pode oscilar perto de saltos abruptos e não adiciona informação espacial independente. |

## 6. Filtragem e realce

![Filtragem e realce](../images/pt-stage-06.png)

### 1VD — Primeira derivada vertical

Deriva a campo potencial em relação à altura positiva para cima por multiplicação de Fourier, com ordem de derivação 1.

| Campo | Detalhe |
|---|---|
| Domínio numérico | FREQUÊNCIA / FOURIER |
| Localização | Processing > TerraWorkbench > Derivadas e realce de bordas > 1VD — Primeira derivada vertical. Fluxo de trabalho TerraWorkbench > 1VD — Primeira derivada vertical |
| Entradas | Grade regular projetada de campo potencial (U); espaçamento em metros. |
| Saídas | GeoTIFF em unidades de entrada por unidade de comprimento do SRC (por exemplo, nT/m ou mGal/m). |
| Quando usar | Após interpolar, examinar variações de campo potencial na altura positiva para cima antes de combinar gradientes ou traçar contatos. |
| Risco ou erro comum | A ordem 1 amplifica comprimentos de onda curtos de campo potencial; a altura positiva para cima segue a grade e exige revisão nas bordas. |

### 2VD — Segunda derivada vertical

Deriva a campo potencial em relação à altura positiva para cima por multiplicação de Fourier, com ordem de derivação 2.

| Campo | Detalhe |
|---|---|
| Domínio numérico | FREQUÊNCIA / FOURIER |
| Localização | Processing > TerraWorkbench > Derivadas e realce de bordas > 2VD — Segunda derivada vertical. Fluxo de trabalho TerraWorkbench > 2VD — Segunda derivada vertical |
| Entradas | Grade regular projetada de campo potencial (U); espaçamento em metros. |
| Saídas | GeoTIFF em unidades de entrada por unidade de comprimento do SRC ao quadrado (por exemplo, nT/m² ou mGal/m²). |
| Quando usar | Após interpolar, examinar variações de campo potencial na altura positiva para cima antes de combinar gradientes ou traçar contatos. |
| Risco ou erro comum | A ordem 2 amplifica comprimentos de onda curtos de campo potencial; a altura positiva para cima segue a grade e exige revisão nas bordas. |

### AGC — Controle automático de ganho (RMS local)

Reescala cada célula pela RMS global dividida pela RMS local, com piso RMS e ganho máximo; não remove a média.

| Campo | Detalhe |
|---|---|
| Domínio numérico | ESPACIAL / JANELA LOCAL |
| Localização | Processing > TerraWorkbench > Estatística local e ganho > AGC — Controle automático de ganho (RMS local). Fluxo de trabalho TerraWorkbench > AGC — Controle automático de ganho (RMS local) |
| Entradas | Grade de campo (U), janela quadrada em pixels, piso RMS e limite de ganho. |
| Saídas | GeoTIFF: campo com ganho local (U nominais, amplitudes reescaladas). |
| Quando usar | Após preservar uma grade quantitativa, realçar anomalias locais fracas para traçado visual e comparar com os dados sem escala. |
| Risco ou erro comum | AGC destrói amplitudes relativas entre regiões; sua saída não deve ser usada como dado calibrado de inversão. |

### Butterworth notch (rejeita-faixa)

Complementa o passa-banda Butterworth para suprimir um anel de frequências espaciais.

| Campo | Detalhe |
|---|---|
| Domínio numérico | FREQUÊNCIA / FOURIER |
| Localização | Processing > TerraWorkbench > Filtros por comprimento de onda > Butterworth notch (rejeita-faixa). Fluxo de trabalho TerraWorkbench > Butterworth notch (rejeita-faixa) |
| Entradas | Grade de campo completa, regular e projetada (U); comprimentos de corte nas unidades da grade e ordem n. |
| Saídas | GeoTIFF: campo com rejeição Butterworth, mesmas unidades U. |
| Quando usar | Após revisar o espectro, rejeitar uma banda conhecida antes de interpretar as anomalias restantes. |
| Risco ou erro comum | A rejeição radial remove sinal geológico dos mesmos comprimentos em todas as orientações. |

### Butterworth passa-alta

Atenua comprimentos de onda maiores que o corte com uma resposta Butterworth radial de ordem n.

| Campo | Detalhe |
|---|---|
| Domínio numérico | FREQUÊNCIA / FOURIER |
| Localização | Processing > TerraWorkbench > Filtros por comprimento de onda > Butterworth passa-alta. Fluxo de trabalho TerraWorkbench > Butterworth passa-alta |
| Entradas | Grade de campo completa, regular e projetada (U); comprimentos de corte nas unidades da grade e ordem n. |
| Saídas | GeoTIFF: campo com Butterworth passa-altas, mesmas unidades U. |
| Quando usar | Remover variação regional ampla após interpolar e antes de examinar anomalias rasas. |
| Risco ou erro comum | Os comprimentos curtos preservados incluem ruído de aquisição; uma transição mais abrupta não distingue ruído de geologia. |

### Butterworth passa-baixa

Atenua comprimentos de onda menores que o corte por uma transição Butterworth radial suave de ordem n.

| Campo | Detalhe |
|---|---|
| Domínio numérico | FREQUÊNCIA / FOURIER |
| Localização | Processing > TerraWorkbench > Filtros por comprimento de onda > Butterworth passa-baixa. Fluxo de trabalho TerraWorkbench > Butterworth passa-baixa |
| Entradas | Grade de campo completa, regular e projetada (U); comprimentos de corte nas unidades da grade e ordem n. |
| Saídas | GeoTIFF: campo com Butterworth passa-baixas, mesmas unidades U. |
| Quando usar | Estimar um regional suavizado após interpolar e antes de obter um residual por subtração. |
| Risco ou erro comum | A suavização também remove anomalias reais estreitas; o corte é um comprimento espacial, não uma profundidade de fonte. |

### Butterworth passa-banda

Multiplica respostas Butterworth passa-altas e passa-baixas para conservar comprimentos de onda entre dois cortes; a ordem n controla a inclinação da transição.

| Campo | Detalhe |
|---|---|
| Domínio numérico | FREQUÊNCIA / FOURIER |
| Localização | Processing > TerraWorkbench > Filtros por comprimento de onda > Butterworth passa-banda. Fluxo de trabalho TerraWorkbench > Butterworth passa-banda |
| Entradas | Grade de campo completa, regular e projetada (U); comprimentos de corte nas unidades da grade e ordem n. |
| Saídas | GeoTIFF: campo com Butterworth passa-banda, mesmas unidades U. |
| Quando usar | Isolar uma escala intermediária de anomalias após interpolar e antes de comparar mapas de contatos. |
| Risco ou erro comum | Inverter os cortes de comprimento de onda ou elevar demais a ordem deforma a banda desejada. |

### Conectar worms GRAV/MAG por altura

Vincula lineamentos em alturas de continuação adjacentes declaradas e sinaliza candidatos múltiplos ou cruzados.

| Campo | Detalhe |
|---|---|
| Localização | Processing > TerraWorkbench > Estrutura de potenciais > Conectar worms GRAV/MAG por altura |
| Entradas | Camada de linhas em CRS projetado em metros, campo e referencial de altura, lista de níveis e tolerâncias. |
| Saídas | GeoPackage com linhas, vínculos candidatos e auditoria. Z armazena a altura de continuação. |
| Quando usar | Revise bordas GRAV ou MAG multiescala do MIRAGE e confira quais associações persistem. |
| Risco ou erro comum | Declare os níveis vazios para impedir associações através de escalas sem observações. |

### Continuação descendente — estabilizada

Continua um campo potencial para baixo com ganho espectral exponencial limitado e um estabilizador Butterworth passa-baixas.

| Campo | Detalhe |
|---|---|
| Domínio numérico | FREQUÊNCIA / FOURIER |
| Localização | Processing > TerraWorkbench > Continuação de campos > Continuação descendente — estabilizada. Fluxo de trabalho TerraWorkbench > Continuação descendente — estabilizada |
| Entradas | Grade de campo completa e projetada (U); distância descendente, comprimento de corte, ordem e ganho máximo. |
| Saídas | GeoTIFF: campo continuado para baixo com estabilização (U). |
| Quando usar | Após avaliar ruído e interpolar, testar uma descida pequena antes de comparar bordas de fontes rasas. |
| Risco ou erro comum | A continuação para baixo amplifica o ruído exponencialmente; o limite de ganho e o passa-baixas alteram a solução ideal e não recuperam sinal ausente. |

### Cosseno direcional — passagem

Dá passagem a estruturas da direção geológica escolhida por um cosseno elevado a uma potência em torno da direção normal de Fourier.

| Campo | Detalhe |
|---|---|
| Domínio numérico | FREQUÊNCIA / FOURIER |
| Localização | Processing > TerraWorkbench > Filtros direcionais > Cosseno direcional — passagem. Fluxo de trabalho TerraWorkbench > Cosseno direcional — passagem |
| Entradas | Grade de campo completa e projetada (U), azimute em graus e potência do cosseno. |
| Saídas | GeoTIFF: campo com passagem direcional (U). |
| Quando usar | Após interpolar e revisar o espectro, realçar uma orientação antes de comparar lineamentos. |
| Risco ou erro comum | A direção de Fourier é normal às faixas espaciais; a passagem direcional pode ocultar estruturas cruzadas. |

### Cosseno direcional — rejeição

Rejeita estruturas da direção geológica escolhida pelo complemento de um cosseno elevado a uma potência em torno da direção normal de Fourier.

| Campo | Detalhe |
|---|---|
| Domínio numérico | FREQUÊNCIA / FOURIER |
| Localização | Processing > TerraWorkbench > Filtros direcionais > Cosseno direcional — rejeição. Fluxo de trabalho TerraWorkbench > Cosseno direcional — rejeição |
| Entradas | Grade de campo completa e projetada (U), azimute em graus e potência do cosseno. |
| Saídas | GeoTIFF: campo com rejeição direcional (U). |
| Quando usar | Após interpolar e revisar o espectro, suprimir um artefato direcional conhecido antes de revisar estruturas residuais. |
| Risco ou erro comum | A direção de Fourier é normal às faixas espaciais; a rejeição direcional pode apagar estruturas reais da orientação rejeitada. |

### DX — Derivada para leste (diferenças finitas)

Deriva o campo potencial em relação à coordenada leste por diferenças finitas, com ordem de derivação n.

| Campo | Detalhe |
|---|---|
| Domínio numérico | ESPACIAL / DIFERENÇA FINITA |
| Localização | Processing > TerraWorkbench > Derivadas e realce de bordas > DX — Derivada para leste (diferenças finitas). Fluxo de trabalho TerraWorkbench > DX — Derivada para leste (diferenças finitas) |
| Entradas | Grade regular projetada de campo potencial (U); espaçamento em metros; ordem de derivação n. |
| Saídas | GeoTIFF em unidades de entrada divididas pela unidade de comprimento do SRC elevada a ORDER (primeira ordem: nT/m ou mGal/m). |
| Quando usar | Após interpolar, examinar variações de campo potencial em coordenada leste antes de combinar gradientes ou traçar contatos. |
| Risco ou erro comum | A ordem n amplifica comprimentos de onda curtos de campo potencial; a coordenada leste segue a grade e exige revisão nas bordas. |

### DY — Derivada para norte (diferenças finitas)

Deriva o campo potencial em relação à coordenada norte por diferenças finitas, com ordem de derivação n.

| Campo | Detalhe |
|---|---|
| Domínio numérico | ESPACIAL / DIFERENÇA FINITA |
| Localização | Processing > TerraWorkbench > Derivadas e realce de bordas > DY — Derivada para norte (diferenças finitas). Fluxo de trabalho TerraWorkbench > DY — Derivada para norte (diferenças finitas) |
| Entradas | Grade regular projetada de campo potencial (U); espaçamento em metros; ordem de derivação n. |
| Saídas | GeoTIFF em unidades de entrada divididas pela unidade de comprimento do SRC elevada a ORDER (primeira ordem: nT/m ou mGal/m). |
| Quando usar | Após interpolar, examinar variações de campo potencial em coordenada norte antes de combinar gradientes ou traçar contatos. |
| Risco ou erro comum | A ordem n amplifica comprimentos de onda curtos de campo potencial; a coordenada norte segue a grade e exige revisão nas bordas. |

### Decorrugação (faixas das linhas de voo)

Combina um passa-altas Butterworth e uma rejeição angular cossenoidal em torno da normal ao voo para suprimir comprimentos transversais curtos.

| Campo | Detalhe |
|---|---|
| Domínio numérico | FREQUÊNCIA / FOURIER |
| Localização | Processing > TerraWorkbench > Filtros direcionais > Decorrugação (faixas das linhas de voo). Fluxo de trabalho TerraWorkbench > Decorrugação (faixas das linhas de voo) |
| Entradas | Grade de campo completa (U), azimute de voo, comprimento de corte, ordem Butterworth e semilargura angular. |
| Saídas | GeoTIFF: campo decorrugado (U). |
| Quando usar | Após nivelar linhas e obter uma grade preliminar, atenuar corrugação paralela ao voo antes de mapear contatos. |
| Risco ou erro comum | A decorrugação pode remover geologia paralela às linhas; comparar a componente removida e verificar o azimute a partir do norte de quadrícula. |

### Derivada horizontal direcional

Projeta as derivadas horizontais magnéticas sobre o azimute a como dx sen(a) + dy cos(a).

| Campo | Detalhe |
|---|---|
| Domínio numérico | ESPACIAL / DIFERENÇA FINITA |
| Localização | Processing > TerraWorkbench > Derivadas e realce de bordas > Derivada horizontal direcional. Fluxo de trabalho TerraWorkbench > Derivada horizontal direcional |
| Entradas | Grade de campo potencial (U), espaçamento métrico e azimute (graus). |
| Saídas | GeoTIFF em unidades de entrada por unidade de comprimento do SRC (por exemplo, nT/m ou mGal/m). |
| Quando usar | Após interpolar magnetometria, testar variações transversais a uma direção estrutural antes de mapear lineamentos. |
| Risco ou erro comum | O azimute é horário a partir do norte de quadrícula; escolher uma direção paralela ao contato pode ocultá-lo. |

### Derivada vertical, positiva para cima (FFT configurável)

Multiplica o espectro do campo potencial por (-k)^n para calcular explicitamente a derivada vertical positiva para cima.

| Campo | Detalhe |
|---|---|
| Domínio numérico | FREQUÊNCIA / FOURIER |
| Localização | Processing > TerraWorkbench > Derivadas e realce de bordas > Derivada vertical, positiva para cima (FFT configurável). Fluxo de trabalho TerraWorkbench > Derivada vertical, positiva para cima (FFT configurável) |
| Entradas | Grade regular projetada de campo potencial (U); espaçamento em metros; ordem de derivação n. |
| Saídas | GeoTIFF: derivada de campo potencial em relação a altura positiva para cima, U/m^n. Se os eixos do SRC usarem outra unidade de comprimento, substitua o metro por essa unidade na derivada ou integral. |
| Quando usar | Após interpolar, examinar variações de campo potencial na altura positiva para cima antes de combinar gradientes ou traçar contatos. |
| Risco ou erro comum | A ordem n amplifica comprimentos de onda curtos de campo potencial; a altura positiva para cima segue a grade e exige revisão nas bordas. |

### Derivada — leste (FFT)

Deriva o campo potencial em relação à coordenada leste por multiplicação de Fourier, com ordem de derivação n.

| Campo | Detalhe |
|---|---|
| Domínio numérico | FREQUÊNCIA / FOURIER |
| Localização | Processing > TerraWorkbench > Derivadas e realce de bordas > Derivada — leste (FFT). Fluxo de trabalho TerraWorkbench > Derivada — leste (FFT) |
| Entradas | Grade regular projetada de campo potencial (U); espaçamento em metros; ordem de derivação n. |
| Saídas | GeoTIFF: derivada de campo potencial em relação a coordenada leste, U/m^n. Se os eixos do SRC usarem outra unidade de comprimento, substitua o metro por essa unidade na derivada ou integral. |
| Quando usar | Após interpolar, examinar variações de campo potencial em coordenada leste antes de combinar gradientes ou traçar contatos. |
| Risco ou erro comum | A ordem n amplifica comprimentos de onda curtos de campo potencial; a coordenada leste segue a grade e exige revisão nas bordas. |

### Derivada — norte (FFT)

Deriva o campo potencial em relação à coordenada norte por multiplicação de Fourier, com ordem de derivação n.

| Campo | Detalhe |
|---|---|
| Domínio numérico | FREQUÊNCIA / FOURIER |
| Localização | Processing > TerraWorkbench > Derivadas e realce de bordas > Derivada — norte (FFT). Fluxo de trabalho TerraWorkbench > Derivada — norte (FFT) |
| Entradas | Grade regular projetada de campo potencial (U); espaçamento em metros; ordem de derivação n. |
| Saídas | GeoTIFF: derivada de campo potencial em relação a coordenada norte, U/m^n. Se os eixos do SRC usarem outra unidade de comprimento, substitua o metro por essa unidade na derivada ou integral. |
| Quando usar | Após interpolar, examinar variações de campo potencial em coordenada norte antes de combinar gradientes ou traçar contatos. |
| Risco ou erro comum | A ordem n amplifica comprimentos de onda curtos de campo potencial; a coordenada norte segue a grade e exige revisão nas bordas. |

### Filtro DWT direcional

Atenua coeficientes direcionais de detalhe de uma decomposição wavelet discreta segundo os eixos da grade e reconstrói o campo.

| Campo | Detalhe |
|---|---|
| Localização | Processing > TerraWorkbench > Gravidade e magnetometria > Filtro DWT direcional |
| Entradas | Grade de campo (U), família wavelet, níveis e ajustes de atenuação direcional. |
| Saídas | GeoTIFF: campo filtrado DWT (U), com NoData original restaurado. |
| Quando usar | Após identificar faixas alinhadas aos eixos, testar atenuação DWT antes de comparar a grade corrigida com uma alternativa FFT. |
| Risco ou erro comum | Os eixos wavelet seguem a grade, não qualquer azimute de voo; detalhes geológicos alinhados podem ser removidos. |

### Filtro casado (camada rasa / profunda)

Ajusta espectros de potência positivos raso e profundo Pj = Aj exp(-2 k hj) e pondera a componente escolhida por Pj / soma(P).

| Campo | Detalhe |
|---|---|
| Domínio numérico | FREQUÊNCIA / FOURIER |
| Localização | Processing > TerraWorkbench > Separação regional–residual > Filtro casado (camada rasa / profunda). Fluxo de trabalho TerraWorkbench > Filtro casado (camada rasa / profunda) |
| Entradas | Grade de campo completa e projetada (U), profundidades rasa/profunda em metros e componente escolhida. |
| Saídas | GeoTIFF: componente rasa ou profunda do filtro casado (U). |
| Quando usar | Após revisar o espectro, separar conjuntos estatísticos rasos e profundos antes de comparar regional e residual. |
| Risco ou erro comum | Sobreposição ou correlação entre fontes impede separação exata; profundidades de entrada zero solicitam estimativas de terços espectrais, não interfaces medidas. |

### Filtro de grade (magnetometria ou gravimetria)

Executa um filtro magnético ou gravimétrico registrado sobre uma grade de etapa anterior e amostra o resultado nas linhas de observação.

| Campo | Detalhe |
|---|---|
| Localização | Ferramentas > Trabalho conectado do levantamento… > Filtro de grade (magnetometria ou gravimetria) |
| Entradas | Grade anterior da receita, x/y de observação (m), filtro registrado e parâmetros numéricos. |
| Saídas | Artefato de grade filtrada e canal amostrado alinhado por linha nas unidades do operador. |
| Quando usar | Após interpolar na receita, filtrar a grade fixada antes de comparar canais derivados e mapas. |
| Risco ou erro comum | A unidade de saída declarada deve corresponder ao operador; a receita não infere unidades de derivadas a partir da entrada magnética. |

### Filtro gaussiano passa-alta

Subtrai a suavização gaussiana do campo potencial para conservar sua componente de comprimento de onda curto.

| Campo | Detalhe |
|---|---|
| Domínio numérico | FREQUÊNCIA / FOURIER |
| Localização | Processing > TerraWorkbench > Filtros por comprimento de onda > Filtro gaussiano passa-alta. Fluxo de trabalho TerraWorkbench > Filtro gaussiano passa-alta |
| Entradas | Grade regular projetada de campo potencial (U); comprimento de onda de corte em unidades de comprimento da grade. |
| Saídas | GeoTIFF: componente passa-altas de campo potencial (U). |
| Quando usar | Após interpolar o campo potencial, examinar pequenas anomalias antes de mapear derivadas. |
| Risco ou erro comum | O passa-altas gaussiano também conserva ruído do campo potencial; não equivale a um corte abrupto. |

### Fluxo de trabalho TerraWorkbench

Constrói uma sequência ordenada de filtros de grade registrados e permite preservar produtos intermediários para comparação.

| Campo | Detalhe |
|---|---|
| Localização | Raster > TerraWorkbench > Fluxo de trabalho TerraWorkbench |
| Entradas | Raster com unidades declaradas; lista ordenada de filtros e parâmetros por etapa. |
| Saídas | Raster final filtrado e intermediários solicitados, com unidades dependentes do operador. |
| Quando usar | Após aceitar um campo interpolado, ordenar transformações e realces antes de exportar o ramo escolhido. |
| Risco ou erro comum | A ordem importa: AGC antes de transformações quantitativas perde amplitudes e derivadas repetidas amplificam ruído. |

### Fontes equivalentes — ajustar e continuar grade regular

Ajusta fontes pontuais equivalentes enterradas a uma grade regular completa e prevê na mesma malha horizontal em uma altura relativa.

| Campo | Detalhe |
|---|---|
| Domínio numérico | MODELO FÍSICO / FONTES EQUIVALENTES |
| Localização | Processing > TerraWorkbench > Continuação de campos > Fontes equivalentes — ajustar e continuar grade regular. Fluxo de trabalho TerraWorkbench > Fontes equivalentes — ajustar e continuar grade regular |
| Entradas | Grade de campo completa e projetada (U), altura relativa de previsão, profundidade das fontes, amortecimento e agrupamento. |
| Saídas | GeoTIFF: campo previsto por fontes equivalentes (U). |
| Quando usar | Após validar cobertura da grade, testar continuação regularizada antes de interpretar variações com altura. |
| Risco ou erro comum | Fontes equivalentes são uma representação ajustada, não corpos geológicos recuperados; profundidade, amortecimento e agrupamento afetam a previsão. |

### Integração horizontal — leste

Integra na direção leste dividindo coeficientes de Fourier pelo número de onda imaginário correspondente e anulando o eixo singular.

| Campo | Detalhe |
|---|---|
| Domínio numérico | FREQUÊNCIA / FOURIER |
| Localização | Processing > TerraWorkbench > Integração de campos > Integração horizontal — leste. Fluxo de trabalho TerraWorkbench > Integração horizontal — leste |
| Entradas | Grade regular projetada de derivada (U/m), eixos métricos. |
| Saídas | GeoTIFF: campo integrado na direção leste (U), sem constante recuperada. Se os eixos do SRC usarem outra unidade de comprimento, substitua o metro por essa unidade na derivada ou integral. |
| Quando usar | Após preparar uma grade de derivada leste, reconstruir sua variação espacial antes de comparar com o campo original. |
| Risco ou erro comum | O conteúdo de número de onda leste zero não é recuperado; integrar não restaura a constante do campo. |

### Integração horizontal — norte

Integra na direção norte dividindo coeficientes de Fourier pelo número de onda imaginário correspondente e anulando o eixo singular.

| Campo | Detalhe |
|---|---|
| Domínio numérico | FREQUÊNCIA / FOURIER |
| Localização | Processing > TerraWorkbench > Integração de campos > Integração horizontal — norte. Fluxo de trabalho TerraWorkbench > Integração horizontal — norte |
| Entradas | Grade regular projetada de derivada (U/m), eixos métricos. |
| Saídas | GeoTIFF: campo integrado na direção norte (U), sem constante recuperada. Se os eixos do SRC usarem outra unidade de comprimento, substitua o metro por essa unidade na derivada ou integral. |
| Quando usar | Após preparar uma grade de derivada norte, reconstruir sua variação espacial antes de comparar com o campo original. |
| Risco ou erro comum | O conteúdo de número de onda norte zero não é recuperado; integrar não restaura a constante do campo. |

### Integração vertical (convenção positiva para baixo)

Aplica ponderação espectral radial 1/k, anulando o modo zero, para formar a integral vertical implementada.

| Campo | Detalhe |
|---|---|
| Domínio numérico | FREQUÊNCIA / FOURIER |
| Localização | Processing > TerraWorkbench > Integração de campos > Integração vertical (convenção positiva para baixo). Fluxo de trabalho TerraWorkbench > Integração vertical (convenção positiva para baixo) |
| Entradas | Grade regular projetada da derivada vertical positiva para baixo (U/L), com L igual à unidade de comprimento do SRC. |
| Saídas | GeoTIFF: campo integrado verticalmente (U). |
| Quando usar | Após revisar derivadas, integrar uma grade de gradiente vertical antes de verificar consistência com o campo medido. |
| Risco ou erro comum | A convenção 1/k inverte o sinal de uma derivada positiva para cima. Troque o sinal dessa derivada antes de integrar se precisar recuperar a polaridade original. O modo zero é irrecuperável. |

### Mapa theta — Ângulo theta

Calcula theta como acos(THDR / amplitude do gradiente total), em graus; atribui zero onde a amplitude é nula.

| Campo | Detalhe |
|---|---|
| Domínio numérico | MISTO / ESPACIAL + FREQUÊNCIA |
| Localização | Processing > TerraWorkbench > Derivadas e realce de bordas > Mapa theta — Ângulo theta. Fluxo de trabalho TerraWorkbench > Mapa theta — Ângulo theta |
| Entradas | Grade de campo potencial (U), eixos projetados regulares. |
| Saídas | GeoTIFF: ângulo theta (graus). |
| Quando usar | Após revisar derivadas, usar theta para comparar o domínio horizontal e vertical do gradiente antes de traçar limites. |
| Risco ou erro comum | Aqui theta é um ângulo, não a razão cosseno; zeros atribuídos a gradiente nulo não comprovam contatos. |

### Mediana circular (disco 2D)

Substitui cada célula válida pela mediana em um disco de raio r pixels; raio um usa quatro vizinhos axiais e o centro.

| Campo | Detalhe |
|---|---|
| Domínio numérico | ESPACIAL / JANELA LOCAL |
| Localização | Processing > TerraWorkbench > Suavização espacial > Mediana circular (disco 2D). Fluxo de trabalho TerraWorkbench > Mediana circular (disco 2D) |
| Entradas | Grade de campo (U), raio do disco em pixels. |
| Saídas | GeoTIFF: campo de mediana circular (U), com NoData original. |
| Quando usar | Após localizar picos isolados da grade, suprimi-los antes de calcular derivadas e comparar alvos estreitos com o original. |
| Risco ou erro comum | A mediana circular pode remover alvos reais isolados; o raio em pixels não é um comprimento de corte físico. |

### Passa-alta com transição cossenoidal

Complementa uma rampa cossenoidal passa-baixas entre os limites de comprimento de onda longo e curto.

| Campo | Detalhe |
|---|---|
| Domínio numérico | FREQUÊNCIA / FOURIER |
| Localização | Processing > TerraWorkbench > Filtros por comprimento de onda > Passa-alta com transição cossenoidal. Fluxo de trabalho TerraWorkbench > Passa-alta com transição cossenoidal |
| Entradas | Grade de campo completa, regular e projetada (U); comprimentos de corte nas unidades da grade e limites de transição. |
| Saídas | GeoTIFF: campo com passa-altas cossenoidal, mesmas unidades U. |
| Quando usar | Suprimir tendências amplas após interpolar quando se deseja uma transição suave delimitada antes do mapa residual. |
| Risco ou erro comum | Uma transição cossenoidal estreita se aproxima de um corte abrupto e pode gerar oscilações junto a anomalias fortes. |

### Passa-baixa com transição cossenoidal

Conserva comprimentos de onda longos e decresce suavemente a zero em uma transição cossenoidal entre dois limites.

| Campo | Detalhe |
|---|---|
| Domínio numérico | FREQUÊNCIA / FOURIER |
| Localização | Processing > TerraWorkbench > Filtros por comprimento de onda > Passa-baixa com transição cossenoidal. Fluxo de trabalho TerraWorkbench > Passa-baixa com transição cossenoidal |
| Entradas | Grade de campo completa, regular e projetada (U); comprimentos de corte nas unidades da grade e limites de transição. |
| Saídas | GeoTIFF: campo com passa-baixas cossenoidal, mesmas unidades U. |
| Quando usar | Suavizar um regional interpolado com limites explícitos de transição antes de compará-lo com produtos residuais. |
| Risco ou erro comum | Feições dentro da transição cossenoidal ficam parcialmente atenuadas; suas amplitudes não são preservadas integralmente. |

### Passa-banda ideal

Conserva coeficientes de Fourier somente dentro da banda radial escolhida, com cortes abruptos.

| Campo | Detalhe |
|---|---|
| Domínio numérico | FREQUÊNCIA / FOURIER |
| Localização | Processing > TerraWorkbench > Filtros por comprimento de onda > Passa-banda ideal. Fluxo de trabalho TerraWorkbench > Passa-banda ideal |
| Entradas | Grade regular projetada do campo (U) e comprimentos de onda de corte curto e longo em unidades de comprimento do SRC. |
| Saídas | GeoTIFF: campo com passa-banda ideal, mesmas unidades U. |
| Quando usar | Examinar um intervalo preciso de comprimentos após interpolar e antes de avaliar sensibilidade com passa-bandas suaves. |
| Risco ou erro comum | Limites abruptos de passagem criam lóbulos laterais; contatos adicionais aparentes podem ser oscilações espectrais. |

### Pseudogravidade magnética — Integração vertical após correção de fase

Integra uma grade magnética corrigida em fase com o operador radial 1/k e um fator de escala explícito para formar pseudogravidade.

| Campo | Detalhe |
|---|---|
| Domínio numérico | FREQUÊNCIA / FOURIER |
| Localização | Processing > TerraWorkbench > Transformações do campo magnético > Pseudogravidade magnética — Integração vertical após correção de fase. Fluxo de trabalho TerraWorkbench > Pseudogravidade magnética — Integração vertical após correção de fase |
| Entradas | Anomalia magnética regular projetada após RTP ou transformação equivalente para campo e magnetização verticais (nT). Informe um fator de escala nas unidades desejadas por nT·L, com L igual à unidade de comprimento do SRC. |
| Saídas | GeoTIFF de pseudogravidade escalada, em nT·L multiplicado pelo fator informado. |
| Quando usar | Após RTP, compare padrões magnéticos regionais com a gravidade sob uma relação presumida entre densidade e magnetização. |
| Risco ou erro comum | A RTE deixa direções horizontais. Use uma anomalia reduzida à vertical para obter pseudogravidade convencional. Calibre o resultado de forma independente antes de interpretar valores em mGal. |

### RTE — Redução ao equador (IGRF-14 / manual, estabilizada)

Reduz uma anomalia magnética para campo indutor e magnetização horizontais, mantendo a declinação do campo, com uma transformação de Fourier de ganho limitado.

| Campo | Detalhe |
|---|---|
| Domínio numérico | FREQUÊNCIA / FOURIER |
| Localização | Processing > TerraWorkbench > Transformações do campo magnético > RTE — Redução ao equador (IGRF-14 / manual, estabilizada). Fluxo de trabalho TerraWorkbench > RTE — Redução ao equador (IGRF-14 / manual, estabilizada) |
| Entradas | Grade de anomalia magnética (nT); ângulos do campo e magnetização (graus), manuais ou data/altitude IGRF; ganho máximo. |
| Saídas | GeoTIFF: anomalia magnética reduzida ao equador (nT). |
| Quando usar | Após remover o campo principal e interpolar, testar redução equatorial em baixa inclinação antes de interpretar contatos. |
| Risco ou erro comum | RTE não remove remanência automaticamente; nulos direcionais do espectro e limites de ganho afetam o resultado. |

### RTP + Ângulo Tilt

Algoritmo obsoleto mantido para compatibilidade. Em fluxos novos, adicionam-se RTP e Tilt em filtros separados.

| Campo | Detalhe |
|---|---|
| Localização | Modelos e receitas salvos do Processamento |
| Entradas | Raster RMI magnético projetado, direção de campo ou data do levantamento, extensão final e corte Butterworth opcionais e método de derivadas horizontais. |
| Saídas | GeoTIFF de RTP e Tilt alinhados às células originais. O Tilt é expresso em graus. |
| Quando usar | Abre-se um modelo salvo que já usa o algoritmo combinado. |
| Risco ou erro comum | Um raster já recortado limita a margem. O Butterworth atenua feições de comprimento de onda curto. |

### RTP — Redução ao polo (Harmonica manual)

Reposiciona os lóbulos da anomalia magnética em direção às fontes como se campo indutor e magnetização fossem verticais, por redução manual do Harmonica.

| Campo | Detalhe |
|---|---|
| Domínio numérico | FREQUÊNCIA / FOURIER |
| Localização | Processing > TerraWorkbench > Transformações do campo magnético > RTP — Redução ao polo (Harmonica manual). Fluxo de trabalho TerraWorkbench > RTP — Redução ao polo (Harmonica manual) |
| Entradas | Grade de anomalia magnética (nT); ângulos do campo e magnetização (graus), somente manuais. |
| Saídas | GeoTIFF: anomalia magnética reduzida ao polo (nT). |
| Quando usar | Após interpolar a anomalia e escolher direções manuais, reposicionar lóbulos em direção às fontes antes de analisar gradientes. |
| Risco ou erro comum | RTP manual torna-se instável em baixa inclinação; comparar RTE ou um transformador estabilizado e revisar a hipótese de remanência. |

### RTP — Redução ao polo (IGRF-14 / manual, estabilizada)

Reposiciona os lóbulos da anomalia magnética em direção às fontes como se campo indutor e magnetização fossem verticais, por transformação de Fourier com ganho limitado e direções manuais ou IGRF.

| Campo | Detalhe |
|---|---|
| Domínio numérico | FREQUÊNCIA / FOURIER |
| Localização | Processing > TerraWorkbench > Transformações do campo magnético > RTP — Redução ao polo (IGRF-14 / manual, estabilizada). Fluxo de trabalho TerraWorkbench > RTP — Redução ao polo (IGRF-14 / manual, estabilizada) |
| Entradas | Grade de anomalia magnética (nT); ângulos do campo e magnetização (graus), manuais ou data/altitude IGRF; ganho máximo. |
| Saídas | GeoTIFF: anomalia magnética reduzida ao polo (nT). |
| Quando usar | Após interpolar a anomalia, usar IGRF da data ou direções manuais para comparar um campo vertical antes de interpretar fontes. |
| Risco ou erro comum | O limite de ganho reduz amplificação RTP em baixa inclinação mas não recupera direções espectrais ausentes; IGRF não determina magnetização remanente. |

### Regional — Passa-baixas gaussiano

Estima o campo regional com um passa-baixas gaussiano. O comprimento de onda de corte editável começa em 1000 unidades do SRC.

| Campo | Detalhe |
|---|---|
| Domínio numérico | FREQUÊNCIA / FOURIER |
| Localização | Processing > TerraWorkbench > Separação regional–residual > Regional — Passa-baixas gaussiano. Fluxo de trabalho TerraWorkbench > Regional — Passa-baixas gaussiano |
| Entradas | Grade regular projetada de campo potencial (U); comprimento de onda de corte em unidades de comprimento da grade. |
| Saídas | GeoTIFF na unidade de entrada (por exemplo, nT ou mGal). |
| Quando usar | Após interpolar o campo potencial, estimar uma componente regional ampla antes de subtrair o residual. |
| Risco ou erro comum | A atenuação gaussiana pode unir anomalias vizinhas do campo potencial; o comprimento não estima diretamente profundidade. |

### Rejeita-faixa ideal

Anula os coeficientes de Fourier dentro de uma banda radial de comprimentos de onda e conserva os externos.

| Campo | Detalhe |
|---|---|
| Domínio numérico | FREQUÊNCIA / FOURIER |
| Localização | Processing > TerraWorkbench > Filtros por comprimento de onda > Rejeita-faixa ideal. Fluxo de trabalho TerraWorkbench > Rejeita-faixa ideal |
| Entradas | Grade regular projetada do campo (U) e comprimentos de onda de corte curto e longo em unidades de comprimento do SRC. |
| Saídas | GeoTIFF: campo com rejeição ideal, mesmas unidades U. |
| Quando usar | Testar a remoção de uma banda espectral delimitada após revisar o espectro e antes de escolher uma rejeição mais suave. |
| Risco ou erro comum | As bordas descontínuas da rejeição produzem oscilações que podem parecer anomalias paralelas. |

### Residual — Campo menos continuação ascendente

Subtrai do campo original sua continuação para cima. A resposta é 1 − exp(−kh). A altura editável começa em 500 unidades do SRC.

| Campo | Detalhe |
|---|---|
| Domínio numérico | FREQUÊNCIA / FOURIER |
| Localização | Processing > TerraWorkbench > Separação regional–residual > Residual — Campo menos continuação ascendente. Fluxo de trabalho TerraWorkbench > Residual — Campo menos continuação ascendente |
| Entradas | Grade regular projetada de campo potencial (U); deslocamento de altura h em unidades de comprimento da grade. |
| Saídas | GeoTIFF na unidade de entrada (por exemplo, nT ou mGal). |
| Quando usar | Após nivelar o campo de campo potencial e escolher a altura de continuação, mapear contrastes rasos antes de detectar bordas. |
| Risco ou erro comum | O residual do campo de campo potencial depende de h; a subtração não isola um intervalo geológico de profundidade. |

### Suavização binomial de nove pontos

Convolui repetidamente a grade com o núcleo binomial normalizado de nove pontos para reduzir variação local.

| Campo | Detalhe |
|---|---|
| Domínio numérico | ESPACIAL / CONVOLUÇÃO |
| Localização | Processing > TerraWorkbench > Suavização espacial > Suavização binomial de nove pontos. Fluxo de trabalho TerraWorkbench > Suavização binomial de nove pontos |
| Entradas | Grade de campo (U), número de iterações de suavização. |
| Saídas | GeoTIFF: campo suavizado com nove pontos (U). |
| Quando usar | Após revisar rugosidade na escala da célula, aplicar suavização moderada antes de obter gradientes. |
| Risco ou erro comum | Repetir a suavização de nove pontos alarga anomalias; o número de iterações altera a resolução efetiva. |

### Suscetibilidade magnética aparente (SI)

Inverte a resposta magnética de camada finita induzida como chi(k) = 2 exp(k h) T_RTP(k) / [F (1-exp(-k t))], com limites de ganho separados.

| Campo | Detalhe |
|---|---|
| Domínio numérico | FREQUÊNCIA / FOURIER |
| Localização | Processing > TerraWorkbench > Transformações do campo magnético > Suscetibilidade magnética aparente (SI). Fluxo de trabalho TerraWorkbench > Suscetibilidade magnética aparente (SI) |
| Entradas | Grade de anomalia magnética (nT), campo F (nT), topo h e espessura t (m), ângulos do campo e limites de ganho. |
| Saídas | GeoTIFF: contraste de suscetibilidade aparente de média zero (SI). |
| Quando usar | Após corrigir a anomalia e definir profundidade e espessura de uma camada plana, mapear suscetibilidade aparente antes de inverter em 3D. |
| Risco ou erro comum | Espessura desconhecida, remanência e inclinação baixa enviesam a suscetibilidade; o contraste de média zero não é suscetibilidade absoluta da rocha. |

### TDX — Ângulo Tilt horizontal

Calcula o tilt horizontal magnético como atan2(THDR, abs(dz)), em graus.

| Campo | Detalhe |
|---|---|
| Domínio numérico | MISTO / ESPACIAL + FREQUÊNCIA |
| Localização | Processing > TerraWorkbench > Derivadas e realce de bordas > TDX — Ângulo Tilt horizontal. Fluxo de trabalho TerraWorkbench > TDX — Ângulo Tilt horizontal |
| Entradas | Grade de campo potencial (U), eixos projetados métricos. |
| Saídas | GeoTIFF: ângulo TDX (graus). |
| Quando usar | Após revisar gradientes, comparar máximos TDX com contatos do tilt antes de delimitar bordas das fontes. |
| Risco ou erro comum | O valor absoluto de dz elimina sua polaridade; TDX não identifica o sinal da magnetização. |

### TGA — Amplitude do gradiente total

Combina três derivadas como sqrt(dx² + dy² + dz²). Admite o processamento histórico ou controles explícitos de tendência, margem, transição FFT e exclusão NoData.

| Campo | Detalhe |
|---|---|
| Domínio numérico | MISTO / ESPACIAL + FREQUÊNCIA |
| Localização | Processing > TerraWorkbench > Derivadas e realce de bordas > TGA — Amplitude do gradiente total. Fluxo de trabalho TerraWorkbench > TGA — Amplitude do gradiente total |
| Entradas | Grade regular projetada de campo potencial (U), espaçamento em metros. |
| Saídas | GeoTIFF em unidades de entrada por unidade de comprimento do SRC (por exemplo, nT/m ou mGal/m). |
| Quando usar | Após revisar derivadas, comparar máximos da amplitude do gradiente total (TGA) com bordas das fontes antes de interpretar contatos. |
| Risco ou erro comum | A amplitude do gradiente total amplifica ruído das derivadas e não é universalmente independente da magnetização para fontes 3D. Inicie cada produto derivado a partir do campo original ou do mesmo resultado de RTP. Aplicar TGA depois de TGA deriva novamente a amplitude e amplifica o ruído. |

### THDR — Derivada horizontal total

Calcula a magnitude do gradiente horizontal sqrt(dx² + dy²) da campo potencial, realçando variações laterais.

| Campo | Detalhe |
|---|---|
| Domínio numérico | ESPACIAL / DIFERENÇA FINITA |
| Localização | Processing > TerraWorkbench > Derivadas e realce de bordas > THDR — Derivada horizontal total. Fluxo de trabalho TerraWorkbench > THDR — Derivada horizontal total |
| Entradas | Grade regular projetada de campo potencial (U), espaçamento em metros. |
| Saídas | GeoTIFF em unidades de entrada por unidade de comprimento do SRC (por exemplo, nT/m ou mGal/m). |
| Quando usar | Após nivelar e interpolar, comparar máximos THDR da campo potencial com contatos de forte mergulho antes de traçar limites das fontes. |
| Risco ou erro comum | Máximos THDRs podem se deslocar por remanência, mergulho e fontes vizinhas; uma crista não traça o contato exato. |

### Transformar a direção do campo magnético

Transforma uma anomalia magnética para ângulos de campo de destino especificados usando direções explícitas do campo e magnetização da fonte, com ganho espectral limitado.

| Campo | Detalhe |
|---|---|
| Domínio numérico | FREQUÊNCIA / FOURIER |
| Localização | Processing > TerraWorkbench > Transformações do campo magnético > Transformar a direção do campo magnético. Fluxo de trabalho TerraWorkbench > Transformar a direção do campo magnético |
| Entradas | Grade de anomalia magnética (nT); ângulos do campo de origem (manuais ou IGRF da data), ângulos de magnetização da fonte, ângulos do campo de destino (graus) e ganho máximo. |
| Saídas | GeoTIFF: anomalia magnética transformada a direções especificadas de campo e magnetização (nT). |
| Quando usar | Após preparar a anomalia, testar hipóteses de direção, incluindo remanência, antes de decidir se a redução ao polo é defensável. |
| Risco ou erro comum | Confundir magnetização da fonte com campo indutor produz uma anomalia transformada plausível mas com fase incorreta. |

### UC — Continuação ascendente

Continua o campo para cima aplicando exp(−kh). A altura editável começa em 100 unidades do SRC.

| Campo | Detalhe |
|---|---|
| Domínio numérico | FREQUÊNCIA / FOURIER |
| Localização | Processing > TerraWorkbench > Continuação de campos > UC — Continuação ascendente. Fluxo de trabalho TerraWorkbench > UC — Continuação ascendente |
| Entradas | Grade regular projetada de campo potencial (U); deslocamento de altura h em unidades de comprimento da grade. |
| Saídas | GeoTIFF na unidade de entrada (por exemplo, nT ou mGal). |
| Quando usar | Após interpolar o campo potencial, comparar alturas para avaliar continuidade de fontes amplas antes de interpretar o regional. |
| Risco ou erro comum | Alturas grandes apagam anomalias estreitas do campo potencial; a continuação supõe espaço sem fontes entre planos. |

### Ver histórico de processamento

Abre a sequência do produto com etapas herdadas, parâmetros, referências de entrada e saída e mensagens do registro local.

| Campo | Detalhe |
|---|---|
| Localização | Menu de contexto do raster > TerraWorkbench > Ver histórico de processamento |
| Entradas | Camada raster com histórico incorporado, JSON associado ou cadeia de filtros registrada. |
| Saídas | Sequência na tela e exportação opcional em JSON, Markdown ou texto. |
| Quando usar | Antes de compartilhar um raster derivado, revise sua origem e exporte o resumo de processamento. |
| Risco ou erro comum | O registro local pode conter caminhos completos. Exporte o histórico portátil para compartilhar detalhes do processamento. |

### Ângulo Tilt

Calcula atan2(DZ, THDR) com sinal em graus. Por padrão, usa as derivadas X/Y históricas do Harmonica, sinal positivo para cima e Butterworth desligado. É possível escolher FFT ou diferenças centrais para X/Y, mudar o sinal e ativar o corte Butterworth de ordem 2. Admite o processamento histórico ou controles explícitos de tendência, margem, transição FFT e exclusão NoData.

| Campo | Detalhe |
|---|---|
| Domínio numérico | MISTO OU FREQUÊNCIA / CONFIGURÁVEL |
| Localização | Processing > TerraWorkbench > Derivadas e realce de bordas > Ângulo Tilt. Fluxo de trabalho TerraWorkbench > Ângulo Tilt |
| Entradas | Grade regular projetada de campo potencial (U), espaçamento em metros. |
| Saídas | GeoTIFF: ângulo tilt com sinal, graus. Um raster opcional marca células onde a Amplitude do gradiente total (TGA) é igual ou inferior à escala de ruído. |
| Quando usar | Após revisar gradientes da campo potencial, comparar contornos zero do tilt com contatos candidatos antes de modelar profundidade. |
| Risco ou erro comum | Gradientes quase nulos tornam o Tilt sensível ao ruído. Use a mesma convenção de sinal nas grades comparadas. |

## 7. Interpretação: lineamentos, sinal e profundidade de fontes

![Interpretação: lineamentos, sinal e profundidade de fontes](../images/pt-stage-07.png)

### 01 Razão radiométrica — canais configuráveis

Divide o raster numerador escolhido pelo denominador e mascara denominadores não finitos ou instáveis.

| Campo | Detalhe |
|---|---|
| Localização | Processing > TerraWorkbench > Espectrometria de raios gama > 01 Razão radiométrica — canais configuráveis |
| Entradas | Grades alinhadas de numerador e denominador, denominador absoluto mínimo em suas unidades. |
| Saídas | GeoTIFF: razão de canais, unidades do numerador divididas pelas do denominador. |
| Quando usar | Após calibrar e corregistrar radiometria, comparar proporções elementares antes de interpretar ternários ou alteração. |
| Risco ou erro comum | Um denominador próximo de zero produz razões extremas; as unidades dependem dos dois canais e podem não ser adimensionais. |

### 04 Parâmetro F interpretativo — K × eU / eTh

Calcula o parâmetro interpretativo F = K × eU / eTh com proteção de denominador mínimo.

| Campo | Detalhe |
|---|---|
| Localização | Processing > TerraWorkbench > Espectrometria de raios gama > 04 Parâmetro F interpretativo — K × eU / eTh |
| Entradas | Grades alinhadas K (%), eU/eTh (ppm) e denominador eTh mínimo. |
| Saídas | GeoTIFF: parâmetro F segundo a convenção de K em porcentagem. |
| Quando usar | Após calibrar e revisar K/U/Th, comparar máximos F com litologia antes de propor alvos de alteração. |
| Risco ou erro comum | eTh baixo infla F; F alto isolado não distingue alteração de litologia primária ou desequilíbrio. |

### Anisotropia local

Estima orientação preferencial e coerência local da anisotropia da grade por MIRAGE.

| Campo | Detalhe |
|---|---|
| Localização | Processing > TerraWorkbench > Lineamentos MIRAGE > Anisotropia local |
| Entradas | Grade completa métrica orientada ao norte e de célula quadrada (U); ajustes de azimute/coerência. |
| Saídas | GeoPackage: candidatos a lineamentos; GeoTIFF de resposta opcional com bandas azimute/coerência. |
| Quando usar | Após condicionar a grade, comparar direções coerentes antes de escolher orientações de lineamentos para revisão. |
| Risco ou erro comum | Coerência alta pode seguir faixas de voo ou textura de interpolação em vez de estrutura. |

### Lineamentos MIRAGE

Extrai candidatos a lineamentos de uma grade pela rota geomática ou neural MIRAGE escolhida.

| Campo | Detalhe |
|---|---|
| Localização | Processing > TerraWorkbench > Lineamentos MIRAGE > Lineamentos MIRAGE |
| Entradas | Grade completa métrica orientada ao norte e de célula quadrada (U); rota, método, limite e comprimento mínimo. |
| Saídas | GeoPackage: candidatos a lineamentos; GeoTIFF de resposta opcional. |
| Quando usar | Após revisar artefatos da grade, gerar candidatos antes do confronto geológico com cartografia independente. |
| Risco ou erro comum | Bordas detectadas podem ser culturais ou de aquisição; a rota neural exige o modelo compatível declarado. |

### Lineamentos MIRAGE

Abre o diálogo de lineamentos MIRAGE para selecionar grade, rota de extração e parâmetros.

| Campo | Detalhe |
|---|---|
| Localização | Raster > TerraWorkbench > Lineamentos MIRAGE |
| Entradas | Raster de campo selecionado, rota/método de extração e parâmetros aceitos. |
| Saídas | Extração configurada que produz GeoPackage de candidatos e raster de resposta opcional. |
| Quando usar | Após preparar uma grade de interpretação, configurar candidatos aqui antes de revisar a camada resultante. |
| Risco ou erro comum | O menu abre o extrator; entrada ou limite sem revisão pode transformar artefatos de aquisição em candidatos. |

### Profundidade de fontes por Euler

Resolve homogeneidade de Euler em janelas móveis para posição e profundidade da fonte com índice estrutural escolhido, filtrando resíduo e condicionamento.

| Campo | Detalhe |
|---|---|
| Localização | Processing > TerraWorkbench > Interpretação de profundidades > Profundidade de fontes por Euler |
| Entradas | Grade ou pontos nivelados em SRC métrico (unidades do campo), cota (m), índice, janelas e limites de rejeição. |
| Saídas | Catálogo pontual de profundidade das fontes e resumo JSON; posição/cota/profundidade em metros. |
| Quando usar | Após nivelar e revisar derivadas, comparar agrupamentos Euler entre janelas e índices antes de escolher geometria da inversão. |
| Risco ou erro comum | Índice estrutural errado ou fontes vizinhas alteram profundidade Euler; índice zero estima um offset de contato, não um termo de fundo. |

### Profundidade de fontes por SPI de perfis

Estima profundidade SPI a partir de máximos do número de onda local em perfis nivelados como (índice + 1) / K para o modelo 2D escolhido.

| Campo | Detalhe |
|---|---|
| Localização | Processing > TerraWorkbench > Interpretação de profundidades > Profundidade de fontes por SPI de perfis |
| Entradas | Grade ou pontos projetados, cota (m), direção do perfil, modelo, limites de amplitude e proeminência dos máximos. |
| Saídas | Catálogo SPI de profundidade (m) nos máximos aceitos e resumo JSON. |
| Quando usar | Após preparar perfis completos e nivelados, comparar profundidades dos máximos SPI com Euler ou Werner antes de propor geometria da fonte. |
| Risco ou erro comum | Aqui SPI é uma estimativa 2D por perfil; células fora dos máximos e fontes oblíquas ou vizinhas não oferecem restrições equivalentes. |

### Profundidade de fontes por Werner

Ajusta soluções locais de Werner para lâmina fina em perfis nivelados e filtra resíduos e condicionamento das janelas.

| Campo | Detalhe |
|---|---|
| Localização | Processing > TerraWorkbench > Interpretação de profundidades > Profundidade de fontes por Werner |
| Entradas | Grade ou pontos projetados, cota (m), direção do perfil, janela/passo e limites de resíduo/condição. |
| Saídas | Catálogo Werner de profundidade (m) e resumo JSON de soluções aceitas/rejeitadas. |
| Quando usar | Após escolher perfis transversais a uma fonte supostamente 2D, comparar soluções Werner estáveis antes de interpretar profundidade. |
| Risco ou erro comum | Werner supõe uma lâmina fina local; direção oblíqua, cota variável e anomalias sobrepostas podem gerar soluções falsas. |

### Wavelets multiescala (opcional)

Extrai respostas wavelet multiescala pelo método wavelets do MIRAGE.

| Campo | Detalhe |
|---|---|
| Localização | Processing > TerraWorkbench > Lineamentos MIRAGE > Wavelets multiescala (opcional) |
| Entradas | Grade completa métrica orientada ao norte e de célula quadrada (U); escalas wavelet (m), limite e comprimento mínimo. |
| Saídas | GeoPackage: candidatos a lineamentos; GeoTIFF de resposta opcional. |
| Quando usar | Após escolher escalas sustentadas pela resolução da grade, comparar respostas persistentes antes de aceitar candidatos a lineamentos. |
| Risco ou erro comum | Escalas wavelet são comprimentos espaciais, não profundidades; sua escolha pode omitir estruturas estreitas ou amplas. |

### Worming por alturas de continuação

Acompanha respostas de borda MIRAGE por uma sequência de alturas de continuação para cima.

| Campo | Detalhe |
|---|---|
| Localização | Processing > TerraWorkbench > Lineamentos MIRAGE > Worming por alturas de continuação |
| Entradas | Grade completa métrica orientada ao norte e de célula quadrada (U); alturas de continuação (m), limite e comprimento mínimo. |
| Saídas | GeoPackage: candidatos a lineamentos; GeoTIFF de resposta opcional. |
| Quando usar | Após preparar uma grade de campo potencial, comparar persistência de bordas com altura antes de escolher candidatos estruturais regionais. |
| Risco ou erro comum | Trajetórias worm podem unir respostas de fontes vizinhas; a altura de continuação não resolve diretamente profundidade. |

## 8. Profundidade e inversão

![Profundidade e inversão](../images/pt-stage-08.png)

### Inversão 3D de densidade gravimétrica (SimPEG)

Ajusta um modelo 3D limitado de contraste de densidade às observações por kernels integrais SimPEG em TensorMesh ou TreeMesh adaptativa.

| Campo | Detalhe |
|---|---|
| Localização | Processing > TerraWorkbench > Inversão 3D de campos potenciais > Inversão 3D de densidade gravimétrica (SimPEG) |
| Entradas | Pontos de observação: campo e desvio padrão (mGal), cotas do receptor/topografia (m); células/profundidade da malha (m), limites e regularização da densidade. |
| Saídas | Pasta: contraste de densidade (g/cm³, mais exportação explícita kg/m³), VTK/NPZ, QC JSON e CSV observado/previsto/residual (mGal). |
| Quando usar | Após corrigir e avaliar profundidades de fontes, testar um modelo de contraste de densidade com os dados antes de revisar seções e resíduos. |
| Risco ou erro comum | A solução de contraste de densidade envolve compensações entre profundidade, geometria e regularização; bom ajuste não estabelece geologia única. |

### Inversão 3D de suscetibilidade magnética (SimPEG)

Ajusta um modelo 3D limitado de suscetibilidade às observações por kernels integrais SimPEG em TensorMesh ou TreeMesh adaptativa.

| Campo | Detalhe |
|---|---|
| Localização | Processing > TerraWorkbench > Inversão 3D de campos potenciais > Inversão 3D de suscetibilidade magnética (SimPEG) |
| Entradas | Pontos de observação: campo e desvio padrão (nT), cotas do receptor/topografia (m); células/profundidade da malha (m), limites e intensidade indutora (nT), direções (graus) e ajustes da inversão. |
| Saídas | Pasta: modelo de suscetibilidade (SI), VTK/NPZ, QC JSON e CSV observado/previsto/residual (nT). |
| Quando usar | Após corrigir e avaliar profundidades de fontes, testar um modelo de suscetibilidade com os dados antes de revisar seções e resíduos. |
| Risco ou erro comum | A solução de suscetibilidade envolve compensações entre profundidade, geometria e regularização; bom ajuste não estabelece geologia única. |

### Inversão conjunta 3D gravidade–magnetometria (gradiente cruzado)

Ajusta conjuntamente modelos escalares gravimétrico e magnético em uma malha, com penalização de gradiente cruzado para favorecer semelhança estrutural.

| Campo | Detalhe |
|---|---|
| Localização | Processing > TerraWorkbench > Inversão 3D de campos potenciais > Inversão conjunta 3D gravidade–magnetometria (gradiente cruzado) |
| Entradas | Pontos de gravidade (mGal) e magnetometria (nT) com incertezas, malha/topografia comuns, direções do campo e acoplamento. |
| Saídas | Pasta: contraste de densidade (g/cm³) e suscetibilidade (SI), gravidade (mGal)/magnetometria (nT) previstas, resíduos e QC conjunto. |
| Quando usar | Após revisar gravidade e magnetometria separadamente, testar limites compartilhados antes de comparar com inversões independentes. |
| Risco ou erro comum | O acoplamento por gradiente cruzado pode transferir artefatos entre dados; não impõe nem prova razão fixa densidade–suscetibilidade. |

### Inversão vetorial magnética 3D — MVI (SimPEG)

Ajusta um modelo 3D limitado de magnetização total às anomalias do campo total com kernels integrais SimPEG em TensorMesh ou TreeMesh adaptativa. A regularização por componentes é o padrão. Selecione a regularização por amplitude para reproduzir a receita anterior do Processamento.

| Campo | Detalhe |
|---|---|
| Localização | Processing > TerraWorkbench > Inversão 3D de campos potenciais > Inversão vetorial magnética 3D — MVI (SimPEG) |
| Entradas | Pontos de observação: campo e desvio padrão (nT), cotas do receptor/topografia (m); células/profundidade da malha (m), limites e intensidade indutora (nT), direções (graus) e ajustes da inversão. |
| Saídas | Pasta: modelo vetorial em suscetibilidade efetiva SI e campos de magnetização rotulados explicitamente (A/m), VTK/NPZ, QC e CSV residual (nT). |
| Quando usar | Após corrigir e avaliar profundidades de fontes, testar um modelo de vetor de magnetização com os dados antes de revisar seções e resíduos. |
| Risco ou erro comum | A solução de vetor de magnetização envolve compensações entre profundidade, geometria e regularização; bom ajuste não estabelece geologia única. |

### Inverter e registrar modelo

Executa inversão de suscetibilidade ou vetor magnético a partir de observações finitas e registra modelo com previsões/resíduos alinhados.

| Campo | Detalhe |
|---|---|
| Localização | Ferramentas > Trabalho conectado do levantamento… > Inverter e registrar modelo |
| Entradas | Valores magnéticos e sigma (nT), x/y/cota absoluta (m), SRC métrico e ajustes de malha suscetibilidade/MVI. |
| Saídas | Modelo e diagnósticos salvos; canais previsto e residual alinhados por linha (nT). |
| Quando usar | Após aceitar observações magnéticas corrigidas e incertezas, ajustar o modelo da receita antes de revisar seções e canais residuais. |
| Risco ou erro comum | Esta etapa aceita suscetibilidade ou MVI magnéticas, não gravidade; cotas absolutas ou sigma errados alteram diagnósticos. |

### Modelo de perfil GRAV–MAG 2D…

Edita uma seção de polígonos e compara curvas gravimétricas e magnéticas calculadas com as observações do perfil.

| Campo | Detalhe |
|---|---|
| Localização | Raster > TerraWorkbench > Modelo de perfil GRAV–MAG 2D… |
| Entradas | Perfil de receptores em metros, vértices e contrastes dos corpos, azimute e campo magnético indutor. |
| Saídas | Prévia e exportação de curvas calculadas e observadas, resíduos, corpos e receita para reabrir. |
| Quando usar | Explore o efeito de editar corpos 2D mantendo as observações do perfil. |
| Risco ou erro comum | A resposta magnética pressupõe indução e os corpos têm extensão infinita perpendicular à seção. |

## 9. Saída e mapas

![Saída e mapas](../images/pt-stage-09.png)

### 02 Imagem ternária — K/eTh/eU

Constrói uma composição RGB radiométrica com K vermelho, eTh verde e eU azul, usando realce percentílico e normalização opcional de proporções.

| Campo | Detalhe |
|---|---|
| Localização | Processing > TerraWorkbench > Espectrometria de raios gama > 02 Imagem ternária — K/eTh/eU |
| Entradas | Grades alinhadas K (%), eTh/eU (ppm), percentis inferior/superior e opção de normalização. |
| Saídas | GeoTIFF de três bandas: valores de visualização RGB K/eTh/eU. |
| Quando usar | Após revisar concentrações e corregistro, comparar domínios de cor ternária antes de delimitar unidades litológicas. |
| Risco ou erro comum | O corte percentílico e a normalização alteram o significado da cor; uma cor brilhante não mede concentração absoluta. |

### Adicionar à cena 3D…

Abre o assistente de importação da cena 3D integrada.

| Campo | Detalhe |
|---|---|
| Localização | Raster > TerraWorkbench > Adicionar à cena 3D… |
| Entradas | Volumes, malhas, rasters, vetores ou tabelas locais com coordenadas, unidades e referência vertical. |
| Saídas | Entradas da cena e camadas de visualização salvas junto ao projeto QGIS. |
| Quando usar | Para reunir dados 3D em um SRC projetado comum. |
| Risco ou erro comum | Confira o SRC e a referência vertical de cada arquivo antes de comparar profundidades ou cotas. |

### Carregar resultado de inversão

Carrega um modelo de células de inversão salvo e cria seções horizontais/verticais sem interpolar valores de célula.

| Campo | Detalhe |
|---|---|
| Localização | Processing > TerraWorkbench > Inversão 3D de campos potenciais > Carregar resultado de inversão |
| Entradas | NPZ do resultado, manifesto JSON, propriedade, profundidade abaixo do topo da malha e espaçamento da seção (m). |
| Saídas | Pasta de seções: cortes horizontais e verticais nas unidades da propriedade salva. |
| Quando usar | Após salvar modelo e manifesto da inversão, carregar seções antes de revisar ajuste e estrutura no visualizador. |
| Risco ou erro comum | Seções verticais usam eixos locais distância/elevação e não devem ser sobrepostas como rasters de mapa geográfico. |

### Criar layout de campanha

Cria uma composição editável de campanha a partir de modelo, camadas, créditos e histórico de processamento.

| Campo | Detalhe |
|---|---|
| Localização | Processing > TerraWorkbench > Layouts de campanha > Criar layout de campanha |
| Entradas | Modelo, camadas ordenadas, título, créditos/licença, cadeia de processamento e resumo opcional da inversão. |
| Saídas | Composição editável de campanha com nome no projeto QGIS. |
| Quando usar | Após aceitar camadas de interpretação e sua ordem, compor o mapa antes de exportar a entrega. |
| Risco ou erro comum | A última camada selecionada define a extensão; ordem errada ou créditos ausentes produzem uma composição enganosa. |

### Exportar magnetograma

Exporta uma banda de raster magnético regular, sem rotação, com estilo inferido do nome de origem ou do título. Os rótulos seguem o idioma do TerraWorkbench e o diagrama de nortes depende da referência espacial.

| Campo | Detalhe |
|---|---|
| Localização | Caixa de Ferramentas de Processamento → TerraWorkbench → Layouts de campanha → Exportar magnetograma |
| Entradas | Raster regular sem rotação, banda (padrão 1), título opcional e orientação (padrão Automática). A data do levantamento usa auto por padrão. A declinação manual e sua variação anual são opcionais. |
| Saídas | Um magnetograma em PNG, SVG ou PDF. |
| Quando usar | Para preparar uma grade de intensidade magnética residual ou outro produto magnético para publicação. |
| Risco ou erro comum | A declinação do IGRF requer data completa, modelo disponível e SRC projetado verificável. A declinação manual tem prioridade. A data automática depende de metadados de aquisição ou de início do levantamento. |

### Exportar pacote de layout

Exporta uma composição de campanha para PNG ou PDF em uma pasta nova com manifesto JSON e soma de verificação do documento.

| Campo | Detalhe |
|---|---|
| Localização | Processing > TerraWorkbench > Layouts de campanha > Exportar pacote de layout |
| Entradas | Composição TerraWorkbench existente, formato PNG/PDF e pasta nova de destino. |
| Saídas | Documento cartográfico, manifesto JSON e soma registrada na pasta nova. |
| Quando usar | Após revisar extensão, legenda e créditos na composição editável, exportar o pacote cartográfico final. |
| Risco ou erro comum | A exportação registra o estado atual; a soma do manifesto prova identidade do arquivo, não correção cartográfica. |

### Exportar prancha geofísica

Exporta uma banda de um raster regular, sem rotação, com coordenadas geográficas ou projetadas. Os rótulos seguem o idioma do TerraWorkbench. O estilo é inferido do nome de origem ou do título.

| Campo | Detalhe |
|---|---|
| Localização | Caixa de Ferramentas de Processamento → TerraWorkbench → Layouts de campanha → Exportar prancha geofísica |
| Entradas | Raster regular sem rotação, banda (padrão 1), título opcional e orientação (padrão Automática). A data do levantamento usa auto por padrão. A declinação manual e sua variação anual são opcionais. |
| Saídas | Uma prancha geofísica em PNG, SVG ou PDF. |
| Quando usar | Para exportar produtos gravimétricos ou outros campos escalares com eixos legíveis, legenda e metadados técnicos. |
| Risco ou erro comum | O diagrama de nortes requer um SRC projetado verificável. Em coordenadas geográficas, os eixos indicam longitude e latitude, e a prancha informa que a escala varia com a latitude. |

### Visualizador de inversões

Abre um resultado de inversão para revisar conjuntamente seções do modelo, previsões, observações e resíduos.

| Campo | Detalhe |
|---|---|
| Localização | Raster > TerraWorkbench > Visualizador de inversões |
| Entradas | Resultado da inversão e manifesto salvos, propriedades do modelo e registros observados/previstos. |
| Saídas | Vistas interativas do modelo/seções e resíduos nas unidades físicas salvas. |
| Quando usar | Após carregar uma inversão concluída, comparar ajuste e geometria antes de aceitar interpretação ou produzir mapas. |
| Risco ou erro comum | Um modelo suave e resíduos pequenos não estabelecem recuperação nem resolução de fontes; revisar ponderação das incertezas e cobertura. |

## Aliases de busca de filtros

O Fluxo de trabalho TerraWorkbench aceita nomes, aliases, abreviações, grupos e domínios no idioma ativo e em inglês. Use o seletor de domínio para limitar os resultados. O Processing do QGIS indexa as três listas de aliases.

| Filtro | EN | ES | PT |
|---|---|---|---|
| 01 Gravidade normal — campo de latitude GRS80 | normal gravity, GRS80, Somigliana, theoretical gravity | gravedad normal, gravedad teórica, fórmula de Somigliana | gravidade normal, gravidade teórica, fórmula de Somigliana |
| 02 Redução por latitude — Gravidade menos GRS80 no elipsoide | latitude correction, normal field subtraction, GRS80 latitude reduction | corrección por latitud, reducción al elipsoide, resta de gravedad normal | correção de latitude, redução ao elipsoide, subtração da gravidade normal |
| 03 Correção de ar livre | free-air correction, free air effect, FAC, elevation correction | corrección de aire libre, corrección de Faye, corrección por elevación | correção de ar livre, efeito ar-livre, correção de altitude |
| 05 Correção da curvatura terrestre — Bullard B | Bullard B, curvature correction, spherical cap | corrección de curvatura terrestre, casquete esférico | correção de curvatura terrestre, calota esférica |
| 07 Contagens brutas — correção de tempo morto | dead time, live time correction, detector dead time | tiempo muerto, corrección de tiempo vivo, tiempo muerto del detector | tempo morto, correção de tempo vivo, tempo morto do detector |
| 07 Correção de terreno — prismas do MDE | terrain correction, topographic correction, Bullard C, DEM prism correction | corrección de terreno, corrección topográfica, corrección con prismas | correção de terreno, correção topográfica, correção com prismas |
| 08 Contagens brutas — fundo da aeronave, cósmico e radônio | background subtraction, cosmic background, aircraft background, radon correction | sustracción de fondo, fondo cósmico, fondo de aeronave, corrección de radón | subtração de fundo, fundo cósmico, fundo da aeronave, correção de radônio |
| 09 Profundidade isostática do Moho de Airy | Airy isostasy, Airy-Heiskanen, crustal root, Moho depth | isostasia de Airy, raíz cortical, profundidad del Moho | isostasia de Airy, raiz crustal, profundidade do Moho |
| 10 Contagens corrigidas — calibração de sensibilidade | sensitivity calibration, sensitivity coefficients, counts to concentration, cps | calibración de sensibilidad, coeficientes de sensibilidad, cuentas a concentración | calibração de sensibilidade, coeficientes de sensibilidade, contagens para concentração |
| 1VD — Primeira derivada vertical | first vertical derivative, FVD, 1VD, DZ, vertical gradient, DRVXYZ, upward derivative, vertical derivative, Harmonica derivative upward | primera derivada vertical, gradiente vertical, derivada en Z, derivada vertical ascendente, derivada vertical positiva hacia arriba | primeira derivada vertical, gradiente vertical, derivada em Z, derivada vertical ascendente, derivada vertical positiva para cima |
| 2VD — Segunda derivada vertical | second vertical derivative, SVD, 2VD, DZ2, DRVXYZ | segunda derivada vertical, derivada vertical de segundo orden | segunda derivada vertical, derivada vertical de segunda ordem |
| AGC — Controle automático de ganho (RMS local) | AGC, automatic gain control, local RMS normalization | control automático de ganancia, normalización RMS local | controle automático de ganho, normalização RMS local |
| Butterworth notch (rejeita-faixa) | Butterworth notch, Butterworth band-stop, band reject, BTWRN | Butterworth rechaza banda, rechazo de banda | Butterworth rejeita-faixa, rejeição de banda |
| Butterworth passa-alta | Butterworth high-pass, Butterworth highpass, HPF, BTWR | Butterworth pasaaltos, Butterworth de paso alto | Butterworth passa-alta, Butterworth passa-altas |
| Butterworth passa-baixa | Butterworth low-pass, Butterworth lowpass, LPF, BTWR | Butterworth pasabajos, Butterworth de paso bajo | Butterworth passa-baixa, Butterworth passa-baixas |
| Butterworth passa-banda | Butterworth band-pass, Butterworth bandpass, BTWRB | Butterworth pasabanda, Butterworth de paso de banda | Butterworth passa-banda, Butterworth passa-faixa |
| Continuação descendente — estabilizada | downward continuation, DC, CNDN, stabilized downward continuation | continuación descendente, prolongación hacia abajo | continuação descendente, prolongamento para baixo |
| Correção da lâmina de Bouguer (Bullard A) | Bouguer plate, Bouguer slab, Bullard A | lámina de Bouguer, placa de Bouguer, corrección de Bouguer | lâmina de Bouguer, placa de Bouguer, correção de Bouguer |
| Cosseno direcional — passagem | directional cosine, DCOS, directional pass, azimuth filter | coseno direccional, paso direccional, filtro azimutal | cosseno direcional, passagem direcional, filtro azimutal |
| Cosseno direcional — rejeição | directional cosine, DCOS, directional reject, azimuth filter | coseno direccional, rechazo direccional, filtro azimutal | cosseno direcional, rejeição direcional, filtro azimutal |
| Decorrugação (faixas das linhas de voo) | decorrugation, de-corrugation, destriping, flight line noise, microlevelling, microleveling | eliminación de estrías, ruido de líneas de vuelo, micronivelación | remoção de estrias, descorrugação, ruído de linhas de voo, micronivelamento |
| Derivada horizontal direcional | directional derivative, azimuthal gradient, directional horizontal gradient | derivada direccional, gradiente azimutal, gradiente horizontal direccional | derivada direcional, gradiente azimutal, gradiente horizontal direcional |
| Derivada vertical, positiva para cima (FFT configurável) | DRVXYZ, Fourier Z derivative, FFT vertical derivative, upward derivative | derivada vertical espectral, derivada Fourier en Z | derivada vertical espectral, derivada Fourier em Z |
| Derivada — leste (FFT) | DX, DRVXYZ, Fourier X derivative, FFT easting derivative | derivada espectral este-oeste, derivada Fourier en X | derivada espectral leste-oeste, derivada Fourier em X |
| Derivada — norte (FFT) | DY, DRVXYZ, Fourier Y derivative, FFT northing derivative | derivada espectral norte-sur, derivada Fourier en Y | derivada espectral norte-sul, derivada Fourier em Y |
| Despike radiométrico — mediana/MAD local | despike, spike removal, median absolute deviation, MAD, gamma ray spikes | despike, eliminación de picos, desviación absoluta mediana, picos radiométricos | despike, remoção de picos, desvio absoluto mediano, picos radiométricos |
| DX — Derivada para leste (diferenças finitas) | DX, gradient X, DRVXYZ, first horizontal derivative X, east-west derivative | derivada este-oeste, gradiente en X, primera derivada horizontal en X | derivada leste-oeste, gradiente em X, primeira derivada horizontal em X |
| DY — Derivada para norte (diferenças finitas) | DY, gradient Y, DRVXYZ, first horizontal derivative Y, north-south derivative | derivada norte-sur, gradiente en Y, primera derivada horizontal en Y | derivada norte-sul, gradiente em Y, primeira derivada horizontal em Y |
| Filtro casado (camada rasa / profunda) | matched filtering, layered matched filter, depth separation, spectral matched filter | filtro adaptado, filtro casado, separación espectral por profundidad | filtro casado, filtro adaptado, separação espectral por profundidade |
| Filtro gaussiano passa-alta | Gaussian high-pass, Gaussian highpass, Gaussian residual, GAUS | gaussiano pasaaltos, residual gaussiano | Gaussiano passa-alta, residual gaussiano |
| Fontes equivalentes — ajustar e continuar grade regular | equivalent sources, EQL, equivalent layer, upward continuation | fuentes equivalentes, capa equivalente, prolongación ascendente | fontes equivalentes, camada equivalente, continuação ascendente |
| Integração horizontal — leste | X integration, INTGX, horizontal integral X | integración en X, integración horizontal este-oeste | integração em X, integração horizontal leste-oeste |
| Integração horizontal — norte | Y integration, INTGY, horizontal integral Y | integración en Y, integración horizontal norte-sur | integração em Y, integração horizontal norte-sul |
| Integração vertical (convenção positiva para baixo) | vertical integration, INTG, inverse vertical derivative, 1/k | integración vertical, antiderivada vertical, inversa de la derivada vertical | integração vertical, antiderivada vertical, inversa da derivada vertical |
| Interpolação de grade sinc com janela (Lanczos) | sinc interpolation, Lanczos, band-limited resampling | interpolación sinc, remuestreo Lanczos, remuestreo de banda limitada | interpolação sinc, reamostragem Lanczos, reamostragem de banda limitada |
| Mapa theta — Ângulo theta | theta, theta map, theta angle, cosine theta | mapa theta, ángulo theta, coseno theta | mapa theta, ângulo theta, cosseno theta |
| Mediana circular (disco 2D) | median filter, circular median, disk median, rank filter | filtro de mediana, mediana de disco, filtro de rango | filtro de mediana, mediana em disco, filtro de ordem |
| Passa-alta com transição cossenoidal | cosine roll-off, cosine rolloff, raised cosine high-pass, COSN | transición cosenoidal, paso alto de coseno elevado | transição cossenoidal, passa-alta de cosseno elevado |
| Passa-baixa com transição cossenoidal | cosine roll-off, cosine rolloff, raised cosine low-pass, COSN | transición cosenoidal, paso bajo de coseno elevado | transição cossenoidal, passa-baixa de cosseno elevado |
| Passa-banda ideal | band-pass, bandpass, BPAS, ideal band filter | pasabanda ideal, paso de banda, filtro de banda | passa-banda ideal, passa-faixa, filtro de banda |
| Pseudogravidade magnética — Integração vertical após correção de fase | pseudogravity, pseudo-gravity, GPSD, magnetic to gravity transform | pseudogravedad, transformación magnética a gravedad | pseudogravidade, transformação magnética em gravidade |
| Regional — Passa-baixas gaussiano | Gaussian low-pass, Gaussian lowpass, Gaussian regional, regional separation, GAUS | gaussiano pasabajos, regional gaussiano, separación regional | Gaussiano passa-baixa, regional gaussiano, separação regional |
| Rejeita-faixa ideal | ideal notch, ideal band-stop, band reject, NOTCH | rechazo de banda ideal, supresor de banda | rejeita-faixa ideal, rejeição de banda |
| Residual — Campo menos continuação ascendente | residual anomaly, regional residual separation, continuation residual | anomalía residual, separación regional residual, residual por continuación | anomalia residual, separação regional residual, residual por continuação |
| RTE — Redução ao equador (IGRF-14 / manual, estabilizada) | reduction to equator, reduction to the equator, reduced to equator, RTE, REDE | reducción al ecuador, reducido al ecuador, reducción al ecuador magnético | redução ao equador, reduzido ao equador, redução ao equador magnético |
| RTP — Redução ao polo (Harmonica manual) | reduction to the pole, reduction to pole, reduced to pole, RTP, reduce to magnetic pole | reducción al polo, reducido al polo, reducción al polo magnético | redução ao polo, reduzido ao polo, redução ao polo magnético |
| RTP — Redução ao polo (IGRF-14 / manual, estabilizada) | reduction to the pole, reduction to pole, reduced to pole, RTP, reduce to magnetic pole | reducción al polo, reducido al polo, reducción al polo magnético | redução ao polo, reduzido ao polo, redução ao polo magnético |
| Suavização binomial de nove pontos | Hanning, nine-point smoothing, 3x3 convolution, binomial filter, GRIDHANN | suavizado Hanning, suavizado de nueve puntos, filtro binomial | suavização Hanning, suavização de nove pontos, filtro binomial |
| Suscetibilidade magnética aparente (SI) | apparent susceptibility, SUSC, apparent susceptibility mapping | susceptibilidad magnética aparente, mapa de susceptibilidad aparente | suscetibilidade magnética aparente, mapa de suscetibilidade aparente |
| TDX — Ângulo Tilt horizontal | TDX, horizontal tilt, horizontal tilt angle | inclinación horizontal, ángulo tilt horizontal | inclinação horizontal, ângulo tilt horizontal |
| TGA — Amplitude do gradiente total | analytic signal, analytical signal, ASIG, AS, TGA, total gradient, 3D analytic signal, GRIDASIG | señal analítica, amplitud de la señal analítica, gradiente total | sinal analítico, amplitude do sinal analítico, gradiente total |
| THDR — Derivada horizontal total | horizontal gradient magnitude, HGM, total horizontal derivative, THD, THDR, THG | gradiente horizontal total, magnitud del gradiente horizontal, derivada horizontal total | gradiente horizontal total, magnitude do gradiente horizontal, derivada horizontal total |
| Transformar a direção do campo magnético | magnetic field direction transform, transform from magnetic pole, TRFP, phase transform | transformación de dirección magnética, transformación desde el polo, cambio de fase | transformação da direção magnética, transformação a partir do polo, mudança de fase |
| UC — Continuação ascendente | upward continuation, UC, CNUP, continuation to higher elevation | continuación ascendente, prolongación ascendente, prolongación hacia arriba | continuação ascendente, prolongamento ascendente, continuação para cima |
| Ângulo Tilt | tilt derivative, tilt angle, TDR, TILT, theta, TILTDRV | inclinación, derivada tilt, ángulo tilt, inclinación del campo potencial | inclinação, derivada tilt, ângulo tilt, inclinação do campo potencial |
