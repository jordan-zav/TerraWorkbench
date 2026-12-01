# Radiometria aérea conectada no QGIS

> **Em desenvolvimento** · Ferramentas completas. Validação com um levantamento real em andamento.
>
> A comparação com os produtos publicados de Hydraulic resultou em K r = 0,95, eTh r = 0,84 e eU r = 0,66. A validação de ponta a ponta está pendente e a receita de filtragem de Hydraulic continua inédita.

[English](../en/radiometry_workflow.md) · [Español](../es/radiometry_workflow.md) · [Português](../pt/radiometry_workflow.md)

Monte um trabalho revisado que parte de janelas gama aéreas para obter concentrações, taxa de dose, razões e uma grade de potássio. O trabalho publica versões alinhadas dos canais e registra entradas, parâmetros e histórico de processamento. Os formulários foram capturados com dados didáticos CC0 no QGIS 3.44.12.

Importe o [CSV sintético](../../../sample_data/synthetic/radiometry_workflow.csv) em um espaço de levantamento. Atribua X e Y em metros em WGS 84 / UTM 31N (EPSG:32631), line como texto e time_s como relógio em segundos. Use control_mask como máscara de linhas de controle aceitas. As quatro janelas brutas e os canais cósmico e de radônio estão em cps, live_ms em ms, clearance_m em m, temperature_c em °C e pressure_kpa em kPa. As colunas true_* fornecem valores independentes para conferir os resultados.

Abra o diálogo de trabalhos conectados para a base importada. Adicione as etapas na ordem indicada e revise os seletores de cada formulário. K, eU e eTh preselecionam as saídas anteriores disponíveis. Escolha a versão correspondente da contagem total para obter sua taxa e dose. Guarde com a receita a calibração do detector e a altura de referência do levantamento.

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

Escolha calcular STP com temperatura e pressão. Vincule clearance_m, temperature_c e pressure_kpa. Informe 120 m STP como referência e magnitudes de atenuação de 0,009 / 0,008 / 0,007 / 0,006 m⁻¹ para K/eU/eTh/TC. Referência e magnitudes começam em zero. O outro modo recebe a altura efetiva STP em metros. Revise a faixa de ajuste quando a altura sobre o terreno variar muito.

![Altura STP e atenuação](../images/radiometry-pt-height.png)

## Concentrações e taxa de dose absorvida

Informe sensibilidades de 60 cps/%, 8 cps/ppm, 4 cps/ppm e 20 cps/(nGy/h) para TC. O formulário começa em zero e exige valores positivos para K/eU/eTh. Omitir a contagem total ou deixar sua sensibilidade em zero pula a dose por TC. Os pesos iniciais de dose natural são 13,078, 5,675 e 2,494 (nGy/h) por unidade de concentração correspondente.

![Concentrações e dose](../images/radiometry-pt-concentration.png)

## Razões de radioelementos

Escolha por amostra com K acima de 0,15 % para denominadores de K e eTh acima de 0 ppm para eU/eTh. No modo acumulado, vincule line e preferencialmente time_s. Os limiares iniciais são 1 % K, 5 ppm eU e 5 ppm eTh, com raio de 20 amostras por lado e lacuna máxima de 2 s. A razão é emitida ao alcançar os três limiares. A saàda de contagem de amostras registra o tamanho da janela usada.

![Razões](../images/radiometry-pt-ratios.png)

## Nivelar com controles aceitos

Escolha o K calibrado e revise a máscara de controle. O nivelamento conectado estima um ajuste robusto por linha de voo a partir dos cruzamentos com controles aceitos. Compare as diferenças antes e depois e repita para eU e eTh se os controles justificarem.

![Nivelamento por cruzamentos](../images/radiometry-pt-level.png)

## Interpolar todo o levantamento

Escolha o K nivelado e IDW com célula de 50 m, raio de 120 m e oito vizinhos neste exemplo. Inspecione a área coberta e a unidade %. Repita com o canal correspondente para mapear outros produtos.

![Grade](../images/radiometry-pt-grid.png)

Execute o trabalho e confira resultados, sinalizadores, unidades e diferenças nos cruzamentos. Nas 84 amostras, K, eU, eTh e TC recuperam os valores independentes do CSV com tolerância de 2 × 10⁻¹¹ em suas respectivas unidades. Salve a receita revisada no mesmo espaço e execute a ferramenta Trabalho conectado de levantamento do Processing com esse espaço e a receita. A repetição usa as mesmas versões de entrada e publica novos resultados com seu histórico.

Abra **TerraWorkbench → Ver histórico de processamento** no menu da camada raster K para conferir as versões dos canais, os parâmetros e os avisos que levaram à grade.

![Radiometria aérea conectada no QGIS](../images/radiometry-pt-result.png)

[IAEA-TECDOC-1363, capítulo 5](https://www-pub.iaea.org/MTCD/Publications/PDF/te_1363_web.pdf) · [Grasty e Minty, AGSO Record 1995/60, §4](https://www.ga.gov.au/image_cache/GA7667.pdf)
