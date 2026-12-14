# Gravimetria conectada no QGIS

As predefinições de Bouguer e de anomalia isostática residual usam **blue_white_red** e mGal. Bouguer usa os percentis 2 e 98. A predefinição isostática amplia esses limites simetricamente em torno de zero na ausência de limites explícitos. **isobouguer** é um alias de **isostasy**. Os títulos padrão distinguem **Anomalia de Bouguer** e **Anomalia isostática residual**. RMI usa **Intensidade magnética residual**.

## Baixe os dados e comece

Para o **exercício público de gravidade absoluta**, [baixe southern-africa-gravity.csv.xz](https://github.com/fatiando-data/southern-africa-gravity/releases/download/v1/southern-africa-gravity.csv.xz), descompacte e abra o CSV em **Bancos de levantamentos → Importar → Texto, CSV, XYZ ou TSV**. Confira as [coordenadas e colunas](../../datasets/pt/southern_africa_gravity.md) antes de executar Gravidade normal. Para ocupações CG-5 originais, siga o [tutorial Carson Sink](carson_sink_gravity.md).

> **Gravimetria terrestre validada com dados de campo** · Em Carson Sink, o fluxo foi reproduzido desde as leituras CG-5 e uma rede multibase de 19 dias até a anomalia Bouguer completa. O RMSE nas estações foi de 0,44 mGal frente à redução publicada. Bushveld verificou a redução regional desde a gravidade absoluta. A redução costeira e marinha foi testada desde a anomalia ar livre publicada até Bouguer completa e uma grade de mínima curvatura na baía de Monterey, com 254 amostras terrestres e aquáticas dos produtos IGPP v33 e SRTM15+. Um exemplo separado de embarcação verifica a correção de movimento. [IGPP v33](https://www.generic-mapping-tools.org/remote-datasets/earth-faa.html).
>
> **Redução aérea bruta em desenvolvimento** · O termo Eötvös de Harlan (1968) está disponível e foi comparado à correção de movimento entregue de QUEST (RMSE de 0,205 mGal). A redução completa desde acelerações brutas AIRGrav segue em desenvolvimento.

Para trabalhar com ocupações CG-5 reais, siga [Carson Sink do campo à inversão 3D](carson_sink_gravity.md).

[English](../en/gravity_workflow.md) · [Español](../es/gravity_workflow.md) · [Português](../pt/gravity_workflow.md)

Baixe o [CSV sintético](../../../sample_data/synthetic/gravity_workflow.csv) e o [MDE](../../../sample_data/synthetic/gravity_dem.tif). Os exemplos CC0 usam 56 leituras simuladas, um SRC projetado local e uma base conhecida. As capturas usam QGIS 3.44.12. Se o levantamento já tiver gravidade absoluta corrigida, comece a redução na gravidade normal. Ao final há um exemplo público pequeno.

Abra **Raster → TerraWorkbench → Bancos de levantamento**, crie um projeto e escolha **Banco de dados → Importar → Texto, CSV, XYZ ou TSV**. Depois, abra **Ferramentas → Trabalho conectado do levantamento**. Marque a caixa de revisão e selecione **OK** em cada formulário. Em seguida, selecione **Executar cadeia revisada**. As capturas usam etapas nomeadas. Em um trabalho novo, escolha o resultado correspondente na lista de etapas anteriores, que pode mostrar IDs como step1. O trabalho registra versões imutáveis dos canais e adiciona as grades como camadas do QGIS.

As capturas mostram a interface usada no exemplo. Siga os nomes de controles e camadas indicados no texto.

## 1. Importar o CSV

![Importar o CSV](../images/gravity-pt-import.png)

| Campo | Valor |
| --- | --- |
| Formato delimitado; ponto decimal | Vírgula, cabeçalho 1, dados a partir da linha 2 |
| Geometria | x, y, line; EPSG:32631 |
| Unidades | gravity_mgal e tide_mgal em mGal; altitudes em m; time em s |

![Resultado · Importar o CSV](../images/gravity-pt-import-result.png)

A tabela tem 56 linhas, com 54 amostras móveis e duas repetições de base.

Se aparecer uma única coluna, confira a vírgula. Se o mapa estiver deslocado, confira X/Y e o SRC.

## 2. Gravímetro, deriva, maré e Eötvös

![Corrigir leitura, deriva, maré e Eötvös](../images/gravity-pt-record.png)

| Campo | Valor |
| --- | --- |
| Leitura e maré | gravity_mgal; tide_mgal |
| Tempo e máscara de base | time (s); base_repeat |
| Modelo de deriva e gravidade de base | Repetições em base fixa; 978020 mGal |
| Sinal Eötvös e geometria | Somar termo; x, y, line |

![Resultado · Corrigir leitura, deriva, maré e Eötvös](../images/gravity-pt-record-result.png)

As duas leituras de base ficam em 978020 mGal. A deriva vai de 0,0 a 1,2 mGal, a maré de 0,10 a 0,16 mGal e Eötvös chega a 374,37 mGal.

Se houver linhas vazias, confira a cobertura de base e a ordem temporal por linha. Use o sinal do equipamento. Forneça a maré como termo a subtrair e desative Eötvös em levantamentos estacionários.

### Sintetizar a maré terrestre

Importe o [exemplo de 10 leituras sem canal de maré](../../../sample_data/synthetic/gravity_tide.csv) em EPSG:32631. Escolha **Terra sólida · Longman 1959** na mesma etapa do gravímetro. Selecione **time** (segundos), informe **2026-01-01T12:00:00Z** como hora a 0 s e use **observation_height** (metros acima do nível médio do mar). A origem exige Z ou um deslocamento UTC numérico. Mantenha o fator gravimétrico de 1,16. Escolha **Repetições em base fixa**, selecione **base_repeat**, informe 978020 mGal e desative Eötvös.

![Opções de Longman](../images/gravity-pt-tide-form.png)

O canal de maré contém a contribuição para a gravidade dirigida para baixo em mGal. A etapa a subtrai de cada leitura antes de estimar a deriva. As duas repetições retornam 978020 mGal e as outras oito linhas abrangem 978020,05–978020,40 mGal. Em Processing, **Correção de gravidade móvel** oferece a mesma fonte de maré e os mesmos campos. Para este exemplo use 0,12 mGal/h e desative Eötvös. Longman modela a maré lunissolar da Terra sólida.

A comparação horária a 0°, 30°, 50° e 70° N durante 30 dias em janeiro de 2024 deu diferença absoluta máxima de 4,59 µGal e RMS por local de 1,03–1,38 µGal frente ao ETERNA PREDICT 3.4 com HW95. As duas previsões usaram o mesmo fator de 1,16 para a maré lunissolar da Terra sólida. Longman é uma opção inicial adequada à precisão típica de exploração de 10–50 µGal. Se a correção admitir erro de poucos µGal, forneça um canal de maré de um modelo adequado ao local e considere a carga oceânica quando pertinente. [Wenzel (1996), ETERNA](https://publikationen.bibliothek.kit.edu/188396).

### Ajustar dois circuitos com bases fixas

Importe a [rede de 17 leituras](../../../sample_data/synthetic/gravity_multibase.csv) em EPSG:32631. Importe **station_id** e **circuit_id** como texto. Na etapa do gravímetro, desative a maré para estes dados e escolha **Rede multibase · linear por circuito**. Selecione **time**, **station_id**, **circuit_id** e **reading_std_mgal**. Informe **{"A": 978020, "B": 978022}** para as bases fixas. Os pesos são 1/σ². O erro constante de 0,01 mGal se aplica quando você deixa o canal de erro vazio. O limiar inicial é de 3 erros padrão do resíduo ajustados por alavancagem.

![Opções da rede multibase](../images/gravity-pt-network-form.png)

O ajuste esparso supera o limite do antigo solver denso. Confira circuitos e bases fixas, graus de liberdade e RMS dos resíduos em mGal ponderado pelo inverso da variância. Uma leitura com alavancagem próxima de 1 carece de controle independente do resíduo. A base registra a alavancagem, o número de leituras válidas por estação, os resíduos padronizados e as sinalizações. Um possível valor atípico tem |r/σ| acima do limiar. O sinal fica vazio quando não é possível avaliar o resíduo.

A gravidade ajustada em R1 e R2 é 978021,25 e 978019,75 mGal. As derivas são +0,36 e −0,18 mGal/h. A tabela mostra primeiro a leitura 11, com resíduo de +0,16 mGal. As marcas preservam as leituras no ajuste para revisão. A base guarda todos os resíduos, marcas e erros formais por estação. Use o canal de gravidade ajustada para a redução ao ar livre.

![Tabela de resíduos da rede multibase](../images/gravity-pt-network-result.png)

Com dados de campo, examine juntos o resumo e a tabela da rede. A execução Carson mostra 19 circuitos, quatro bases fixas, graus de liberdade e leituras sem redundância.

![QC de Carson com resumo multibase, alavancagem e leituras por estação](../images/gravity-pt-qc.png)

### Eötvös aerotransportado

Para um sensor em movimento, escolha o sinal e o modelo de Eötvös na etapa do gravímetro. **Esférico** mantém o padrão das receitas salvas e usa velocidades projetadas. **Aerotransportado elipsoidal · Harlan (1968)** usa um elipsoide WGS84 ou GRS80, altitude de voo em metros e velocidades obtidas por cordas geodésicas ou de coordenadas de um SRC conforme, corrigidas pela convergência e pela escala. Se a altitude for referida ao nível médio do mar, associe a ondulação geoidal para obter h = H + N. Se o campo estiver vazio, a altitude elipsoidal é aproximada por H e a escolha é registrada. Em uma rede multibase estacionária, a altitude para calcular a maré é independente das entradas de Eötvös.

## 3. Gravidade normal (GRS80)

![Calcular a gravidade normal](../images/gravity-pt-normal.png)

| Campo | Valor |
| --- | --- |
| X/Y do levantamento | x e y; EPSG:32631 |
| Referência | GRS80 à altitude elipsoidal zero |

![Resultado · Calcular a gravidade normal](../images/gravity-pt-normal-result.png)

Há 56 valores próximos de 978033,97 mGal.

Se faltarem valores ou houver grande diferença, confira o SRC e os eixos.

## 4. Anomalia gravimétrica ar livre

A redução clássica de ar livre usa a altitude ortométrica H do sensor em metros, como MSLZ ou uma cota levantada em NAVD88. Um distúrbio gravimétrico usa a gravidade normal na altitude geométrica h acima do elipsoide, como em Bushveld. Confirme o datum da altitude GPS. Vale h = H + N, sendo N a ondulação geoidal. Substituir MSLZ por GPSZ em QUEST desloca o termo linear de ar livre em cerca de 3,7 mGal. O formulário conectado sinaliza possíveis divergências entre canal e datum e permite manter a seleção.

![Calcular a anomalia ar livre](../images/gravity-pt-faa.png)

No exemplo Carson, a seleção da altura GPS com datum ortométrico ativa o aviso.

![Aviso de datum vertical para o canal GPS de altura elipsoidal](../images/gravity-pt-datum.png)

| Campo | Valor |
| --- | --- |
| Gravidade absoluta e normal | Resultados do gravímetro corrigido e GRS80 |
| Altitude e datum | observation_height; nível médio do mar |
| Gradiente | 0,3086 mGal/m |

![Resultado · Calcular a anomalia ar livre](../images/gravity-pt-faa-result.png)

A anomalia abrange 21,04–26,45 mGal. O termo de altitude abrange 37,34–55,24 mGal.

Se a etapa rejeitar a gravidade absoluta, veja se a entrada é relativa. Vincule-a primeiro a uma base absoluta. Use a altitude do sensor no datum declarado.

## 5. Estimar densidade Bouguer

![Verificar uma densidade de teste](../images/gravity-pt-density.png)

| Campo | Valor |
| --- | --- |
| Entradas | Resultado ar livre; ground_height |
| Incerteza gravimétrica | 1 mGal |

![Resultado · Verificar uma densidade de teste](../images/gravity-pt-density-result.png)

O trabalho mostra 2011,8 ± 304,1 kg/m³ e publica 56 resíduos. As reduções usam 2450 kg/m³, que é a densidade da placa sintética.

Se a estimativa for instável, use uma faixa maior de altitudes e confira os desníveis entre linhas e a geologia correlacionada com o relevo. O ajuste Parasnis inclui intercepto e informa incerteza condicional.

![Resumo do trabalho](../images/gravity-pt-chain-result.png)

## 6. Anomalia Bouguer simples

![Calcular Bouguer simples](../images/gravity-pt-simple.png)

| Campo | Valor |
| --- | --- |
| Entradas | Resultado ar livre; ground_height em m |
| Densidades da rocha e da água | 2450 e 1040 kg/m³ |
| Datum vertical | Nível médio do mar |

![Resultado · Calcular Bouguer simples](../images/gravity-pt-simple-result.png)

O termo de placa abrange 12,33–16,85 mGal e a anomalia 6,56–11,05 mGal.

Se o termo de placa for muito pequeno, confira a densidade em kg/m³. Use a altitude do terreno para a placa.

## 7. Bouguer completa com MDE

![Calcular Bouguer completa terrestre com um MDE](../images/gravity-pt-complete.png)

| Campo | Valor |
| --- | --- |
| Entradas | Resultado ar livre; ground_height; observation_height; x e y |
| MDE e datum vertical | gravity_dem.tif, banda 1; nível médio do mar |
| Densidade da rocha/água | 2450 / 1040 kg/m³ |
| Tolerância de altitude e altura mínima | 10 m / 0,1 m |

![Resultado · Calcular Bouguer completa terrestre com um MDE](../images/gravity-pt-complete-result.png)

Com **Plano do datum · legado**, o terreno contribui com 3,40–6,05 mGal, Bullard B com 0,16–0,21 mGal e Bouguer completa abrange 10,29–15,77 mGal.

Se faltar cobertura, confira o MDE orientado ao norte, com o mesmo SRC em metros e datum vertical, sem NoData. Confira quanto terreno ao redor o raster representa.

Em um trabalho terrestre novo, escolha **Plano da estação**. A atração do MDE é subtraída da atração de uma referência plana finita com a mesma extensão. Um MDE plano na altitude da estação produz correção topográfica zero. Bouguer completa é ar livre menos a placa infinita, mais esse termo de terreno, menos Bullard B. **Plano do datum · legado** reproduz a redução anterior e é usado no modo marinho e costeiro. A etapa conectada aceita até 250.000 células e 250 milhões de interações estação–célula.

## Bouguer marinha e costeira

Importe o [CSV da bacia costeira](../../../sample_data/synthetic/gravity_coastal.csv) em EPSG:32631 com x, y e line como papéis de geometria. Abra o [MDE combinado de terra e fundo](../../../sample_data/synthetic/gravity_coastal_dem.tif) no QGIS. Os dois arquivos são CC0. O exemplo tem oito leituras de barco e duas leituras repetidas em terra.

| Etapa | Ajustes |
| --- | --- |
| Gravímetro | gravity_mgal, time em segundos, x/y e line. Some Eötvös. Use os ajustes padrão de deriva e maré com esses canais. |
| Gravidade normal e ar livre | Derive GRS80 a partir do SRC da estação. Use o canal corrigido, observation_height acima do nível médio do mar e 0,3086 mGal/m. |
| Bouguer simples e completa | Escolha **Marinho e costeiro (água e terra)** e use a mesma saída de ar livre nas duas etapas. Vincule water_depth e ground_height. Use 2670 kg/m³ para rocha e 1030 kg/m³ para água. |
| Bouguer completa | Vincule também observation_height e x/y. Selecione gravity_coastal_dem.tif, banda 1. Use a tolerância MDE/estação padrão de 10 m e a altura mínima de 0,1 m. |

![Formulário conectado de Bouguer completa costeira](../images/gravity-pt-coastal-complete.png)

A profundidade é positiva para baixo em metros, com zero em terra. Use ground_height em metros acima do nível médio do mar em terra. Sobre a água, esse canal pode ficar vazio. Em um levantamento só sobre água, o campo é opcional. Use a altitude do sensor acima do nível médio do mar para ar livre e para os prismas, inclusive no barco. O MDE contém cotas negativas para o fundo. Use um MDE completo, orientado ao norte, no SRC das estações em metros e com até 250.000 células. Cubra a área submersa com as cotas do fundo e revise a extensão ao redor das estações. Ajuste a densidade da água à salinidade local quando necessário.

Eötvös é aproximadamente +73,30 mGal para leste e −72,52 mGal para oeste a 5 m/s, com zero no ponto terrestre repetido. A anomalia completa recupera 7,25 mGal em todas as estações. O efeito negativo da placa sobre água aumenta a anomalia simples ao ser subtraído. O termo de terreno pode ter ambos os sinais. O exemplo usa uma aproximação local de Bullard B e o MDE finito fornecido.

Escolha **Anomalia Bouguer marinha e costeira** no Processing para reduzir uma camada de pontos com um campo de ar livre. Para o exemplo selecione **free_air_anomaly**. O modo completo usa também **observation_height** e o MDE combinado. As saídas temporárias usam o nome da camada seguido de SBA ou CBA. Para repetir a cadeia instrumental e de redução, salve a receita revisada e execute **Trabalho conectado do levantamento** no Processing.

![Bouguer marinha e costeira no Processing](../images/gravity-pt-coastal-processing.png)

## 8. Nivelar com controles aceitos

![Nivelar com controles revisados](../images/gravity-pt-level.png)

| Campo | Valor |
| --- | --- |
| Observação | Resultado de Bouguer completa |
| Geometria e controles | x, y, line; control_mask |
| Sigma de atípicos e peso entre vizinhos | 4,5 e 0 |

![Resultado · Nivelar com controles revisados](../images/gravity-pt-level-result.png)

Em nove cruzamentos, o RMS cai de cerca de 2,00 mGal para menos de 0,01 mGal. As 54 linhas móveis recebem correções relativas.

Se o trabalho indicar falta de cruzamentos, confira a máscara de linhas de controle e as interseções reais. Leituras isoladas da base ficam sem nivelamento.

## 9. Interpolar todo o levantamento

![Interpolar a anomalia nivelada](../images/gravity-pt-grid.png)

| Campo | Valor |
| --- | --- |
| Observação e geometria | Resultado nivelado; x, y |
| Método | IDW, 8 vizinhos |
| Célula e raio | 25 m / 60 m |

![Resultado · Interpolar a anomalia nivelada](../images/gravity-pt-grid-result.png)

Esta configuração de Carson conecta Bouguer completa à curvatura mínima com célula de 500 m e máscara de distância de 3000 m.

![Curvatura mínima conectada ao canal CBA de Carson Sink](../images/gravity-pt-connected-mc.png)

A grade usa 54 observações em mGal, com pixels de 25 m e áreas vazias fora do suporte.

Se quase tudo ficar vazio ou preenchido, compare as linhas válidas, a célula e o raio com o espaçamento das linhas.

Selecione **Mínima curvatura** para usar o método multiescala. Defina o tamanho da célula, a tensão (0 a 1), o máximo de iterações e a distância de máscara. Uma distância zero desativa a máscara por distância. O fecho convexo limita a grade à área amostrada. O GeoTIFF incorpora os parâmetros selecionados. Receitas sem método continuam usando IDW.

## 10. Micronivelamento direcional

O trabalho conectado sugere 3,75 vezes o espaçamento medido entre linhas de produção na transversal e 12,5 vezes na longitudinal. Arredonda aos 50 m mais próximos, com mínimo de 50 m. Sem espaçamento medido, sugere 750 m na transversal e 2 500 m na longitudinal. Confira esses valores iniciais com a geometria do levantamento e a componente removida.

A tabela indica os comprimentos de onda explícitos do exemplo de 56 leituras.

![Micronivelar faixas direcionais](../images/gravity-pt-micro.png)

| Campo | Valor |
| --- | --- |
| Observação e suporte | Observações niveladas e grade IDW |
| Azimute da grade | 90° |
| Comprimentos de onda transversal / longitudinal | 75 m / 250 m |

![Resultado · Micronivelar faixas direcionais](../images/gravity-pt-micro-result.png)

A componente removida tem magnitude inferior a 0,06 mGal nas linhas do levantamento.

Se aparecerem anomalias coerentes na componente removida, confira o azimute e os comprimentos de onda. Revise a componente antes de usar esta etapa opcional em linhas aéreas ou marinhas.

## 11. Regional — Passa-baixas gaussiano

Use **Filtro de grade (magnetometria ou gravimetria)** para cada filtro conectado e selecione o operador indicado em **Produto da grade**.

![Extrair o regional gaussiano](../images/gravity-pt-filter.png)

| Campo | Valor |
| --- | --- |
| Grade de apoio | Grade micronivelada |
| Produto / comprimento de onda de corte | Regional — Passa-baixas gaussiano / 200 m |

![Resultado · Extrair o regional gaussiano](../images/gravity-pt-filter-result.png)

O regional amostrado nas linhas do levantamento abrange cerca de 11,44–13,72 mGal.

Se a grade perder quase toda a variação espacial, compare o comprimento de onda com a extensão e a resolução.

## 12. Residual — Campo menos continuação ascendente

![Extrair o residual gravimétrico](../images/gravity-pt-residual.png)

| Campo | Valor |
| --- | --- |
| Grade de apoio | Grade micronivelada |
| Produto e altura | Residual — Campo menos continuação ascendente / 50 m |

![Resultado · Extrair o residual gravimétrico](../images/gravity-pt-residual-result.png)

O residual amostrado abrange cerca de −0,79 a 1,65 mGal.

Se precisar reconstruir a entrada com duas saídas, use a grade de continuação à mesma altura. Este residual subtrai a continuação ascendente.

## 13. UC — Continuação ascendente

![Continuar para cima](../images/gravity-pt-continuation.png)

| Campo | Valor |
| --- | --- |
| Grade de apoio | Grade micronivelada |
| Produto e altura | UC — Continuação ascendente / 50 m |

![Resultado · Continuar para cima](../images/gravity-pt-continuation-result.png)

O campo continuado amostrado abrange cerca de 12,04–13,22 mGal.

Se o resultado quase não mudar, compare a altura com a célula de 25 m e o comprimento de onda da anomalia.

## 14. 1VD — Primeira derivada vertical

![Calcular a primeira derivada vertical](../images/gravity-pt-derivative.png)

| Campo | Valor |
| --- | --- |
| Grade de apoio | Grade micronivelada |
| Produto | 1VD — Primeira derivada vertical |

![Resultado · Calcular a primeira derivada vertical](../images/gravity-pt-derivative-result.png)

A derivada amostrada abrange cerca de −0,111 a 0,069 mGal/m, com a mesma geometria de grade.

Se as bordas dominarem, revise o suporte, as lacunas e o ruído de onda curta antes de interpretar a derivada.

## Continuar no Fluxo de trabalho TerraWorkbench

Selecione a anomalia publicada como raster de entrada na **Fluxo de trabalho TerraWorkbench**. Cada filtro da pilha usa o resultado anterior. Para obter quatro produtos independentes, execute cada filtro separadamente a partir do mesmo raster de entrada. Em um trabalho conectado, escolha a mesma etapa de grade micronivelada como apoio de cada filtro.

O Fluxo de trabalho TerraWorkbench nomeia os produtos **base > filtro > filtro** com os nomes curtos dos operadores na ordem de execução. Uma grade chamada RMI, por exemplo, gera **RMI > RTP > TDR**. Ao renomear uma grade intermediária, esse nome vira a base dos filtros seguintes. Abra **TerraWorkbench → Ver histórico de processamento** no menu da camada raster para conferir entradas, parâmetros e avisos.

## Exemplo público com gravidade absoluta

Use [Gravidade terrestre da África Austral v1](../../datasets/pt/southern_africa_gravity.md). A fonte fornece longitude, latitude, altitude sobre o nível do mar e gravidade absoluta. Declare a interpretação das coordenadas de origem e reprojete para um SRC métrico adequado antes de interpolar. No recorte documentado de 620 linhas usa-se EPSG:32735, gravidade normal, ar livre, Bouguer simples e uma grade IDW de 5000 m. O CSV publicado não tem relógio do instrumento, maré e séries de base. Aplique as reduções apoiadas pelos metadados.
