# Radiometria aérea conectada no QGIS

![Fluxo radiométrico desde janelas brutas ou concentrações publicadas até mapas ternários](../images/pt-workflow-radiometry.svg)

> **Validado com levantamentos aéreos** · A cadeia conectada de janelas do IAEA-TECDOC-1363 foi testada em Hydraulic. K, eU e eTh em linha apresentaram r > 0,994 com o radônio fornecido e a receita narrativa a 110 m. Em Tellus A9, a interpolação das concentrações publicadas foi validada contra as grades oficiais de 50 m (r de K/eU/eTh = 0,9903/0,9979/0,9924). O radônio ascendente requer calibração específica da aeronave. NASVD de 256/1024 canais faz parte do fluxo espectral independente.

[English](../en/radiometry_workflow.md) · [Español](../es/radiometry_workflow.md) · [Português](../pt/radiometry_workflow.md)

[Roteiro visual com dados de Hydraulic e Tellus A9](hydraulic_radiometry.md)

Monte um trabalho revisado que parte de janelas gama aéreas para obter concentrações, taxa de dose, razões e uma grade de potássio. O trabalho publica versões alinhadas dos canais e registra entradas, parâmetros e histórico de processamento. As capturas no QGIS 3.44.12 usam os dados didáticos CC0 e os exemplos identificados de Tellus A9.

Importe o [CSV sintético](../../../sample_data/synthetic/radiometry_workflow.csv) em um espaço de levantamento. Atribua X e Y em metros em WGS 84 / UTM 31N (EPSG:32631), line como texto e time_s como relógio em segundos. Use control_mask como máscara de linhas de controle aceitas. As quatro janelas brutas e os canais cósmico e de radônio estão em cps, live_ms em ms, clearance_m em m, temperature_c em °C e pressure_kpa em kPa. As colunas true_* fornecem valores independentes para conferir os resultados.

Abra o diálogo de trabalhos conectados para a base importada. Adicione as etapas na ordem indicada e revise os seletores de cada formulário. K, eU e eTh preselecionam as saídas anteriores disponíveis. Escolha a versão correspondente da contagem total para obter sua taxa e dose. Guarde com a receita a calibração do detector e a altura de referência do levantamento.

## Usar a cadeia guiada

No trabalho conectado, selecione **Radiometria** e clique em **Adicionar cadeia guiada…**. Indique se são janelas brutas de taxas ou concentrações publicadas. Com janelas brutas, use as calibrações da aquisição ao revisar as correções. Com controles aceitos, cada radioelemento pode ser nivelado antes da interpolação e da composição do ternário RGB.

A lista indica a ordem e o objetivo de cada etapa. Uma etapa com canal ou requisito ausente fica desmarcada e informa o que falta. Clique em **Revisar etapas selecionadas** e confira os canais e parâmetros propostos. Cada formulário mostra o progresso e exige confirmação antes de **Aceitar etapa**. **Pular** recalcula as propostas para as etapas restantes. **Parar** permite manter as etapas aceitas ou descartar as adições do guia. Salve e execute a receita revisada no trabalho conectado.

![Lista ordenada de etapas no exemplo de gravimetria](../images/guided-pt-list.png)

![Revisão de uma etapa no exemplo de gravimetria](../images/guided-pt-step.png)

## QC de canais radiométricos

Vincule raw_k, raw_u, raw_th, raw_total, cosmic, radon e live_ms. Use o intervalo inicial de 1000 ms. Os bits 1, 2, 4 e 8 marcam janelas elementares, tempo vivo, radônio e janelas auxiliares inválidos. As linhas marcadas mantêm sua posição com valores vazios nos canais da etapa.

![Controle de qualidade de canais](../images/radiometry-pt-qc.png)

## Tempo vivo / tempo morto

Escolha tempo vivo medido, mantenha 1000 ms e selecione as versões do QC. O denominador é o tempo vivo em milissegundos. A opção não paralisável usa a taxa total do detector e um tempo morto calibrado em segundos. Seu valor inicial é zero. O proxy de radônio fornecido já está expresso em cps corrigidas pelo tempo vivo.

![Tempo vivo](../images/radiometry-pt-live.png)

## Fundo da aeronave e cósmico

Use as versões de tempo vivo e vincule line e time_s. Defina o comprimento Hann cósmico como 5. Para K/eU/eTh/TC use fundos da aeronave de 9 / 6 / 4 / 85 cps e inclinações cósmicas de 0,05 / 0,04 / 0,03 / 0,8 cps/cps. O comprimento inicial de 1 preserva as amostras. O filtro usa bordas refletidas e trechos contíguos. A lacuna inicial do relógio é 2 s. Fundos e inclinações começam em zero.

![Fundo da aeronave e cósmico](../images/radiometry-pt-background.png)

## Radônio atmosférico

Escolha radônio fornecido no U descendente e vincule o proxy. Informe 0,8 / 0,09 / 12 cps/cps para K/eTh/TC. A resposta de U é 1 por definição. As outras respostas e interceptos começam em zero. A opção ascendente usa U, Th e U ascendente com fundo da aeronave e cósmico corrigidos, coeficientes a₁, a₂, aᵤ, aₜₕ, bᵤ e bₜₕ e comprimentos Hann independentes. Informe a calibração medida e delimite o filtro com linha e tempo.

![Radônio atmosférico](../images/radiometry-pt-radon.png)

## Separação Compton

Vincule clearance_m para os gradientes. Use α = 0,22, β = 0,38, γ = 0,70, a = 0,05, b = −0,001 e g = 0,002. Os coeficientes de resposta começam em zero. Os gradientes iniciais de α, β e γ são 0,00049 / 0,00065 / 0,00069 por metro, conforme a Tabela 5.1 da AIEA. A calibração pode fornecer outros gradientes. Sem vincular a altura, os coeficientes são avaliados à altura zero.

![Separação Compton](../images/radiometry-pt-stripping.png)

## Altura STP e atenuação

Escolha um modo e informe a altura de referência e as magnitudes positivas de atenuação. Para o exemplo, use pressão medida com clearance_m, temperature_c e pressure_kpa, referência de 120 m STP e 0,009 / 0,008 / 0,007 / 0,006 m⁻¹ para K/eU/eTh/TC.

- **Altura STP pré-calculada** usa diretamente a altura efetiva em metros, como RALT_STP, E_HGT ou H_STP.
- **Pressão medida** combina altura radar em metros e temperatura do ar em °C com um canal de pressão em kPa ou hPa. Selecione o campo da unidade declarada.
- **Altitude de pressão ISA** usa altura radar, temperatura do ar e altitude de pressão em metros, como BARO de Tellus A9. A troposfera ISA usa P = 101,325 × (1 − 0,0065 × h / 288,15)^5,25588 kPa, entre −2.000 e 11.000 m. Informe altitude de pressão para h. A referência STP é 0 °C e 101,325 kPa (equação 5.13 do IAEA). Após a conversão, os três modos aplicam a mesma atenuação exponencial.

![Altura STP e atenuação](../images/radiometry-pt-height.png)

O formulário didático acima usa pressão medida. Os dois formulários de Tellus A9 mostram as outras opções com os canais de altura publicados.

![STP direta a partir de E_HGT e ISA a partir de BARO em Tellus A9](../images/radiometry-pt-stp-direct.png)

![STP direta a partir de E_HGT e ISA a partir de BARO em Tellus A9](../images/radiometry-pt-stp-baro.png)

## Concentrações e taxa de dose absorvida

Informe sensibilidades de 60 cps/%, 8 cps/ppm, 4 cps/ppm e 20 cps/(nGy/h) para TC. O formulário começa em zero e exige valores positivos para K/eU/eTh. Omitir a contagem total ou deixar sua sensibilidade em zero pula a dose por TC. Os pesos iniciais de dose natural são 13,078, 5,675 e 2,494 (nGy/h) por unidade de concentração correspondente.

![Concentrações e dose](../images/radiometry-pt-concentration.png)

## Razões de radioelementos

Escolha por amostra com K acima de 0,15 % para denominadores de K e eTh acima de 0 ppm para eU/eTh. No modo acumulado, vincule line e preferencialmente time_s. Os limiares iniciais são 1 % K, 5 ppm eU e 5 ppm eTh, com raio de 20 amostras por lado e lacuna máxima de 2 s. A razão é emitida ao alcançar os três limiares. A saàda de contagem de amostras registra o tamanho da janela usada.

Os limiares opcionais por amostra usam K ≥ mínimo, eU > mínimo e eTh > mínimo. No modo por amostra, cada razão verifica seus próprios elementos. No modo acumulado, qualquer amostra rejeitada interrompe a janela. As chaves de receita são min_k_pct, min_eu_ppm e min_eth_ppm. As razões inválidas ficam vazias por padrão. A receita pode definir invalid_value como sentinela finito para comparações de arquivo.

![Razões](../images/radiometry-pt-ratios.png)

## Nivelar com controles aceitos

Escolha o K calibrado e revise a máscara de controle. O nivelamento conectado estima um ajuste robusto por linha de voo a partir dos cruzamentos com controles aceitos. Compare as diferenças antes e depois e repita para eU e eTh se os controles justificarem.

![Nivelamento por cruzamentos](../images/radiometry-pt-level.png)

## Interpolar todo o levantamento

Escolha o K nivelado e IDW com célula de 50 m, raio de 120 m e oito vizinhos neste exemplo. Inspecione a área coberta e a unidade %. Repita com o canal correspondente para mapear outros produtos.

Antes de interpolar a radiometria, é possível escolher Hann, média móvel ou Savitzky–Golay de grau 2. Defina uma largura ímpar em amostras e vincule o identificador de linha e o relógio de aquisição em segundos. O filtro respeita a ordem de aquisição e é interrompido em mudanças de linha, reinícios do relógio, lacunas temporais ou espaciais e observações ausentes. O histórico do GeoTIFF registra o filtro e sua configuração. Escolha Nenhum para interpolar os valores originais.

![Grade](../images/radiometry-pt-grid.png)

![Filtro Hann e limites de lacunas antes da interpolação do ternário](../images/radiometry-pt-smoothing.png)

## Ternário radioelementar RGB conectado

Em **Interpolar todo o levantamento**, ative **Ternário radioelementar RGB** e vincule K (%), eTh (ppm) e eU (ppm) do banco de dados ou de etapas anteriores de calibração ou nivelamento. A etapa interpola os três na mesma malha com suporte comum de observações. Para reproduzir a captura, nivele K, eTh e eU separadamente com **control_mask** e use as três saídas niveladas. Defina célula de 50 m, raio IDW de 120 m e oito vizinhos. Escolha Hann de cinco amostras, **line**, **time_s** e limites de 2 s e 150 m. Revise a filtragem de perfis no IAEA §7.3 e a redução de aliasing ao longo da linha no §7.5. Estão disponíveis Hann, média móvel e Savitzky–Golay. Para o ternário, escolha IDW, PCHIP bidirecional ou curvatura mínima. Na curvatura mínima, defina uma distância de máscara positiva em metros para limitar a extrapolação longe das observações. Se já tiver três grades alinhadas, execute **Imagem ternária — K/eTh/eU**.

![Formulário do ternário RGB conectado com os controles de Hann](../images/radiometry-pt-ternary-form.png)

Escolha o realce padrão P2–P98, equalização por distribuição acumulada entre esses percentis ou pares explícitos de mínimo e máximo na ordem K, eTh, eU. Reutilize limites físicos para comparar mapas na mesma escala. O GeoTIFF RGBA é carregado como camada colorida multibanda com K em vermelho, eTh em verde e eU em azul. A quarta banda dá transparência fora do suporte comum. Abra **Ver histórico de processamento** para consultar as três ramificações de entrada. Use **Carregar receita de GeoTIFF ternário** no diálogo conectado para executar a ramificação com as versões revisadas no espaço de trabalho original. O GeoTIFF separado mantém a receita e o histórico.

Selecione o ternário e abra **Entradas e saídas**. As três entradas niveladas aparecem ali e suas etapas compartilham uma cronologia.

![RGBA no QGIS com as três entradas niveladas no histórico](../images/radiometry-pt-ternary-result.png)

Execute o trabalho e confira resultados, sinalizadores, unidades e diferenças nos cruzamentos. Nas 84 amostras, K, eU, eTh e TC recuperam os valores independentes do CSV com tolerância de 2 × 10⁻¹¹ em suas respectivas unidades. Salve a receita revisada no mesmo espaço e execute a ferramenta Trabalho conectado de levantamento do Processing com esse espaço e a receita. A repetição usa as mesmas versões de entrada e publica novos resultados com seu histórico.

Abra **TerraWorkbench → Ver histórico de processamento** no menu da camada raster K para conferir as versões dos canais, os parâmetros e os avisos que levaram à grade.

![Radiometria aérea conectada no QGIS](../images/radiometry-pt-result.png)

[IAEA-TECDOC-1363, capítulo 5](https://www-pub.iaea.org/MTCD/Publications/PDF/te_1363_web.pdf) · [Grasty e Minty, AGSO Record 1995/60, §4](https://www.ga.gov.au/image_cache/GA7667.pdf)

[Solução de problemas · A grade fica cheia de vazios ou suave demais](troubleshooting.md#a-grade-fica-cheia-de-vazios-ou-suave-demais)
