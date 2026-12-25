# Carson Sink CG-5 · gravimetria terrestre e inversão 3D de densidade

![Linhagem de Carson Sink das ocupações CG-5 à grade Bouguer completa, 1VD e residual Airy](../images/pt-lineage-carson.svg)

[English](../en/carson_sink_gravity.md) · [Español](../es/carson_sink_gravity.md) · [Índice de guias](README.md)

## Baixe os dados e comece

1. [Baixe o ZIP gravimétrico Carson Sink 2013 (750 MB)](https://gdr.openei.org/files/361/CarsonSink_Gravity_Study_2013.zip). Extraia os 19 bancos diários CG-5 de **New_2013_Survey/Data/Daily_gravity_readings**.
2. Siga os [comandos de preparação e os downloads USGS 3DEP](../../datasets/pt/usgs_carson_sink.md) para gerar **CarsonSink_CG5_occupations.csv** e **CarsonSink_3DEP_NAVD88.tif**. Baixe também o DEM separado de 1200 m para o passo de Airy. A extração GDB requer Seequent GX.
3. No QGIS, crie um workspace de levantamento e abra **CarsonSink_CG5_occupations.csv** com **Importar texto** no passo 1.

Reduza ocupações reais CG-5 até a anomalia Bouguer completa no TerraWorkbench 1.3.0, compare com as estações publicadas e inverta o residual Airy local para obter contraste de densidade 3D. As capturas foram feitas no QGIS 3.44.12. A inversão usa SimPEG 0.25.2.

Prepare os CSVs e o MDE de 400 m conforme a [ficha do conjunto de dados](../../datasets/pt/usgs_carson_sink.md). Mantenha também o MDE de 1200 m para Airy. No **Espaço de levantamento**, crie um espaço de trabalho e copie o GeoTIFF preparado de 400 m para a raiz desse espaço para usar um caminho relativo.

## 1. Importe as ocupações e inspecione o mapa de estações

Abra **Importar texto** e selecione **CarsonSink_CG5_occupations.csv**. Confirme vírgula como separador, cabeçalho na linha 1 e dados a partir da linha 2. Em **Canais**, mantenha os identificadores como texto, atribua X e Y e revise as unidades sugeridas. Escolha o SRC e marque **Criar mapa de levantamento**. Deixe a função Linha sem atribuição para este mapa. O circuito fica disponível como canal para o ajuste de deriva.

| Campo | Valor |
| --- | --- |
| X / Y | **x** / **y**, m |
| SRC | NAD83 / UTM zona 11N, **EPSG:26911** |
| Identificadores | **station_id**, **circuit_id**, texto |
| Relógio | **time_s**, s desde **2013-05-01T00:00:00Z** |
| Leitura calibrada / erro | **meter_at_mark_mgal** / **weight_error_mgal**, mGal |
| Alturas | **ground_m** (NAVD88), **ellipsoid_m** (GPS), m |

![Importação do CSV de Carson com funções e unidades por canal](../images/carson-visual-pt-01-import.png)
![Estações de Carson Sink com envoltória convexa e área projetada](../images/carson-visual-pt-01-stations.png)

Abra o **Visualizador de perfis** no espaço de levantamento. Compare a leitura e **ground_m** em **Eixo duplo** para ler mGal e m. Para usar **Centrado**, compare dois canais em mGal, como **reading_mgal** e **meter_at_mark_mgal**, e examine os desvios em relação à média de cada canal. Use a ordem das amostras como eixo X. Para as estações discretas, ela segue a sequência de aquisição.

![Visualizador de perfis com leitura calibrada e cota ortométrica em eixos separados](../images/carson-visual-pt-01-profiles.png)

No modo centrado, cada curva mostra os desvios em relação à média do próprio canal em mGal.

![Perfil A/B centrado para a leitura do instrumento e a leitura transferida para a marca](../images/carson-visual-pt-01-profiles-centered.png)

**Você está no caminho certo se…** O espaço contém **883 ocupações** e o mapa mostra **667 estações** e envoltória de **3 532,19 km²** no EPSG:26911. A envoltória inclui os controles com posição utilizável e descreve a cobertura do mapa.

**Se vir isto, verifique…** Se o mapa ligar pontos sucessivos, desassocie a função Linha para este produto. Se faltarem unidades nas coordenadas, no relógio ou na leitura, informe **m**, **s** e **mGal**. As sugestões dependem dos nomes dos canais.

## 2. Modele a maré terrestre e ajuste a rede esparsa multibase

Abra **Trabalho conectado do levantamento** e adicione a etapa de gravímetro, deriva e maré. Se você atribuir IDs da receita, use **record** para essa etapa. Escolha a rede multibase com deriva linear por circuito. A leitura já está calibrada e transferida para a marca da estação. Subtraia o termo de Longman com convenção positiva para baixo.

| Campo | Valor |
| --- | --- |
| Leitura / erro padrão | **meter_at_mark_mgal** / **weight_error_mgal** |
| Coordenadas / altura para maré | **x**, **y** / **ellipsoid_m**, como na execução de referência |
| Maré | **Terra sólida · Longman 1959**, fator **1,16** |
| Relógio / época | **time_s** / **2013-05-01T00:00:00Z** |
| Deriva | **Rede multibase · linear por circuito** |
| Identificadores / limiar | **station_id**, **circuit_id** / **3** erros padrão |
| Eötvös | **Desativado / estacionário** |

Informe as gravidades de base em mGal no campo JSON.

    {"9": 979730.770, "9000": 979731.801, "9003": 979746.656, "9203": 979703.400}

![Formulário conectado com Longman, época e bases fixas por circuito](../images/carson-visual-pt-02-longman.png)
![Resumo da rede e tabela de resíduos com alavancagem e leituras por estação](../images/gravity-pt-qc.png)

**Você está no caminho certo se…** O QC mostra **19 circuitos**, **4 bases fixas**, **182 graus de liberdade** e RMS ponderado de **0,00478 mGal**. A estação **2490** é a linha **828** na ordem dos dados do CSV preparado. Tem uma leitura e alavancagem perto de **1**. A tabela exibe até 200 linhas prioritárias. Procure a linha 828 nos canais publicados caso fique fora da prévia.

**Se vir isto, verifique…** Resíduo padronizado em branco com alavancagem alta indica leitura sem controle independente. São 624 estações de leitura única e zero possíveis valores atípicos com o limiar escolhido. Revise as amarrações repetidas, as bases e os IDs antes de alterar o limiar.

## 3. Calcule a gravidade normal GRS80 e confira o datum vertical

Adicione **Gravidade normal (GRS80)** com **x** e **y**. A etapa deriva a latitude geodésica do EPSG:26911 e calcula a gravidade normal no elipsoide. Adicione **Anomalia ar livre**, conecte as duas saídas e informe a cota ortométrica da marca. A arroba indica uma saída conectada. No formulário, escolha a saída correspondente no seletor.

| Campo | Valor |
| --- | --- |
| Observada / normal | **@record.value** / **@normal.value** |
| Canal de altura | **ground_m**, equivalente a **MSLZ** |
| Datum vertical | **Ortométrico · MSL / NAVD88** |
| Gradiente ar livre | **0,3086 mGal/m** |

    FAA = observada − normal_GRS80 + 0,3086 × H

![Aviso de datum ao selecionar a altura elipsoidal GPS para ar livre clássico](../images/gravity-pt-datum.png)

**Você está no caminho certo se…** O datum permanece ortométrico e a altura é **ground_m**. A captura seleciona **ellipsoid_m** de propósito para mostrar o aviso.

**Se vir isto, verifique…** Se o aviso aparecer, volte para **ground_m**. Nas ocupações de campo de Carson, a substituição pela altura GPS muda a anomalia ar livre entre **−7,63 e −7,13 mGal**. A perturbação elipsoidal é outra grandeza e avalia a gravidade normal à altura geométrica. A [ficha do conjunto de dados](../../datasets/pt/usgs_carson_sink.md#reference-frames-and-channels) registra a referência da altura GPS.

## 4. Calcule Bouguer completa com TC_Omega e compare as estações

Adicione **Bouguer completa** e conecte ar livre. Selecione terreno relativo ao plano da estação e o MDE NAVD88 de 400 m. As **240 × 270** células incluem o relevo ao redor da campanha.

| Campo | Valor |
| --- | --- |
| Entrada / coordenadas | **@faa.value** / **x**, **y** |
| Altura de observação e terreno na marca | **ground_m** nos dois campos |
| Ambiente / densidade | Terrestre / **2670 kg/m³**, ou **2,67 g/cm³** |
| Terreno / MDE | **TC_Omega**, plano da estação / **CarsonSink_3DEP_NAVD88.tif** |
| Tolerância MDE–estação / altura livre mínima | **37 m** / **0,1 m** |

![Formulário de Bouguer completa com terreno relativo à estação e o MDE de 400 m](../images/carson-visual-pt-04-terrain.png)

O trabalho publica a anomalia completa e os termos de placa, terreno e curvatura. Para a comparação, mantenha linhas finitas em **grid_x**, CBA calculada e **published_cba_mgal**. Agrupe por **station_id**, obtenha as médias de cada anomalia por estação e calcule a raiz da média das diferenças ao quadrado. O preparador salva as médias publicadas pareadas em **CarsonSink_CG5_published.csv**.

![Anomalia calculada versus publicada e histograma das diferenças pareadas](../images/carson-comparison-stations.png)

**Você está no caminho certo se…** Os **655** pares dão **0,44 mGal de RMSE** (0,4361 mGal) e diferença média calculada menos publicada de **−0,157 mGal**. A referência GDR usa a mesma densidade nominal.

**Se vir isto, verifique…** Se alguma estação está fora do MDE ou da tolerância, confira SRC, NAVD88, cobertura e tamanho da célula. O MDE USGS 3DEP de 400 m e a correção de terreno publicada com o levantamento usam amostragem e suporte distintos. Guarde as diferenças junto ao resultado.

## 5. Gere a grade, calcule 1VD e remova o regional Airy

Adicione **Grade** ao trabalho conectado. Use **grid_x** e **grid_y** para retirar bases e controles da interpolação e conecte Bouguer completa.

| Campo | Valor |
| --- | --- |
| Método / SRC da saída | **Curvatura mínima**, **EPSG:26911** |
| Célula / distância de máscara | **500 m** / **3000 m** |
| Envoltória convexa / máximo de iterações | Ativa / **200** |
| Entrada | Bouguer completa a **2,67 g/cm³** |

![Curvatura mínima da Bouguer completa com etapa e densidade no título](../images/carson-visual-pt-05-bouguer.png)
![Histórico de processamento das etapas conectadas de gravimetria](../images/carson-visual-pt-05-history.png)

Na grade, abra **Ver histórico de processamento** e confira as dependências e a convergência. Na caixa de tarefas, aplique a **Primeira derivada vertical (1VD)** à CBA. Para **Anomalia residual isostática de Airy**, use a CBA como entrada, o MDE de 400 m alinhado à grade de CBA por interpolação bilinear como altura de observação e o MDE 3DEP de 1200 m como regional. Ambos têm cotas ortométricas. Use profundidade de referência do Moho de **25 000 m**, crosta de **2670 kg/m³** e manto de **3070 kg/m³**. Para inspecionar o Moho separadamente, execute **Profundidade do Moho isostático de Airy** sobre o MDE regional com os mesmos parâmetros.

![Primeira derivada vertical da grade conectada de Bouguer completa](../images/carson-visual-en-05-1vd.png)
![Residual Airy espacial na grade de Carson Sink](../images/carson-visual-05-airy.png)

**Você está no caminho certo se…** O título identifica etapa e densidade. A banda GeoTIFF e o histórico portátil informam **mGal** para CBA e residual Airy, **mGal/m** para 1VD e **m** para profundidade do Moho.

**Se vir isto, verifique…** Confira convergência e máscara antes de interpretar bordas ou comprimentos de onda curtos na 1VD. A altura de observação segue a grade de CBA e o regional cobre o terreno ao redor. Confira as duas extensões e referências verticais.

## 6. Centre um residual local e inverta o contraste de densidade 3D

Abra o CSV de comparação como pontos no EPSG:26911. Ordene pelo **station_id** numérico. Centre um quadrado de **13 km** nas medianas de X e Y das estações de comparação (363 110,83 E e 4 388 396,65 N na referência, em m). Amostre o residual espacial Airy nas estações do recorte, mantenha as amostras finitas e aplique a seleção na mesma ordem.

    passo = max(1, quantidade_de_linhas_finitas // 30)
    linhas_inversao = linhas_finitas[::passo][:40]

O recorte de referência contém **38 estações**. Subtraia das amostras a mediana local de aproximadamente **−89,920 mGal**. Use **ground_m** para a elevação absoluta da observação e a topografia das estações. Crie **sigma_mgal** numérico com valor **2,0**.

| Campo | Valor |
| --- | --- |
| Ferramenta | **Inversão 3D de densidade gravimétrica** |
| Dados / elevação / topografia / incerteza | Residual local centrado / **ground_m** / **ground_m** / **sigma_mgal** |
| Célula horizontal / vertical | **2000 m** / **500 m** |
| Profundidade / preenchimento / limite de células | **2000 m** / **1** / **1500** |
| Limites do contraste / iterações | **−0,6 a +0,6 g/cm³** / **4** solicitadas |
| Referência numérica | **500** células, **400** ativas e RMS normalizado **0,322** |

Abra **inversion_model.npz** no **Visualizador de inversões**. Examine os cortes e a escala de contraste em **Cor** e os valores observados, previstos e resíduos em **Dados**. O resíduo é observado menos previsto, em mGal. Em **Modelo**, escolha **Ver em 3D → Centros de voxels**. Use **-0.6** como limiar para incluir todas as células ativas, defina o passo como **1** e clique em **Ver em 3D** para abrir os voxels, a caixa da malha e o terreno na vista nativa do QGIS.

![Visualizador de inversões com escala de contraste de densidade](../images/carson-visual-pt-06-density.png)
![Aba Dados mostrando gravidade observada, prevista e residual](../images/carson-visual-pt-06-data.png)

A execução offscreen abriu a vista nativa e conferiu suas três camadas. A prévia representa a mesma geometria em uma renderização independente do quadro OpenGL nativo.

![Prévia 3D dos centros de voxels, caixa da malha e terreno do mesmo modelo](../images/carson-visual-pt-06-scene.png)
![Observado, previsto e residual nas mesmas 38 estações com escala em mGal](../images/carson-comparison-inversion.png)

**Você está no caminho certo se…** O modelo usa **g/cm³** e os valores de Dados e do CSV de ajuste usam **mGal**. As três camadas da cena compartilham EPSG:26911. A inversão ajusta o sinal local centrado para a grade, os limites e a incerteza escolhidos.

**Se vir isto, verifique…** Se os valores continuarem perto de −90 mGal, confira a subtração da mediana após a amostragem e o uso do residual espacial Airy. O RMS normalizado mede o ajuste ao subconjunto. A interpretação da densidade ou profundidade exige estudar a sensibilidade à remoção do regional, à regularização, à resolução e aos controles geológicos independentes.

[Tutorial de gravimetria conectada](gravity_workflow.md) · [Manual do Visualizador de inversões](../../manuals/pt/29_visualizador_inversoes.md)

[Solução de problemas · A altura GNSS diverge do terreno](troubleshooting.md#a-altura-gnss-diverge-do-terreno)
