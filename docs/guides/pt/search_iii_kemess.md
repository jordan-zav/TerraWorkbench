# Search III em Kemess · roteiro visual

[English](../en/search_iii_kemess.md) · [Español](../es/search_iii_kemess.md) · [Índice de fluxos](README.md)

A linhagem deste roteiro é exportada no QGIS com **Exportar diagrama…**. A figura mostra as etapas do processamento. [Geoscience BC](../../datasets/pt/search_phase_iii.md)

![Linhagem Search III do controle de voo e da correção diurna até RTP, Ângulo Tilt, TGA e 1VD](../images/pt-lineage-kemess.svg)

## Baixe os dados e comece

1. [Baixe o ZIP magnético ASCII original da Geoscience BC (2,1 GB)](https://www.geosciencebc.com/i/pdf/SearchIII/GBCR2018-02-ASCII-Magnetics.zip). Na [página oficial](https://www.geosciencebc.com/projects/2017-sea02/), ele está em **Deliverables → Final Deliverables → Survey Data → Magnetic Database**.
2. Extraia os três XYZ e siga os [comandos de preparação](../../datasets/pt/search_phase_iii.md) para gerar **Kemess_SearchIII_30km_5Hz.csv**.
3. No QGIS, crie um projeto de levantamento no TerraWorkbench, escolha **Banco de dados → Importar → Texto, CSV, XYZ ou TSV** e abra esse CSV no passo 1.

O roteiro parte das observações magnéticas de Kemess e chega à grade, ao RTP e ao Ângulo Tilt. As telas foram capturadas no QGIS 3.44.12 com perfil isolado. [Dados, relatório e download](../../datasets/pt/search_phase_iii.md#download-and-prepare-kemess) · [Preparação do CSV](../../../scripts/prepare_kemess.py)

Em cada formulário do trabalho conectado, marca-se a revisão e clica-se em **OK** para adicionar a etapa. O trabalho roda da janela principal. QC, IGRF e nivelamento são publicados antes do trabalho seguinte. A grade de apoio e o micronivelamento rodam juntos na etapa 6.

As capturas mostram a interface usada no exemplo. Siga os nomes de controles e camadas indicados no texto.

O CSV também conserva os canais brutos dos dois sensores. Para começar por eles, segue-se [Magnetometria a partir de canais brutos](../../manuals/pt/06_perfis_qc.md#magnetometria-a-partir-de-canais-brutos).

## 1. Importar o CSV uma vez

O projeto guarda as observações, os canais e o histórico. Em **Bancos de levantamentos > Banco > Novo projeto**, cria-se o projeto. Em **Banco > Importar > Texto, CSV, XYZ ou TSV**, abre-se **Kemess_SearchIII_30km_5Hz.csv**.

![Importação de Kemess com EPSG:26909](../images/kemess-visual-pt-01-import.png)


| Campo | Valor |
| --- | --- |
| Formato, separador, decimal | Delimitado, vírgula, ponto |
| Cabeçalho / primeira linha de dados | 1 / 2 |
| X, Y, linha | **x_nad83_9n**, **y_nad83_9n**, **line** |
| Tipo da linha | **Inteiro** |
| Data, tempo | **date_iso**, **fiducial** em s |
| SRC e mapa | **EPSG:26909** e **Criar mapa do levantamento ao importar** |

![Mapa com linhas de voo e de controle](../images/kemess-visual-pt-01-survey.png)


**Você está no caminho certo se…** O banco mostra uma tabela com **562 355 registros** e um mapa com **162 linhas de voo** e **17 linhas de controle**. O contorno turquesa marca o limite externo do levantamento.

**Se vir isto, confira…** Confira o SRC quando os dados aparecem fora da área. Se o nome já estiver em uso, abre-se o banco Kemess existente. Uma segunda importação requer um nome livre, inclusive entre os bancos arquivados.

## 2. QC de voo

Em **Ferramentas > Trabalho conectado do levantamento**, adiciona-se **QC de voo**. Os indicadores mostram trechos que merecem revisão por velocidade, altura livre ou interrupções na aquisição.

![QC com fiducial em segundos e altura livre por radar](../images/kemess-visual-pt-02-qc.png)


| Campo | Valor |
| --- | --- |
| X, Y, linha | **x_nad83_9n**, **y_nad83_9n**, **line** |
| Tempo, valor, altura livre | **fiducial**, **mag_ave_diu**, **altrad_heli** |
| Velocidade mínima, altura livre máxima, intervalo máximo | **10 m/s**, **250 m**, **1 s** |
| Curva máxima | **35°** |
| Outros limites | **0**, desativados |

![Canais de QC publicados](../images/kemess-visual-pt-02-qc-result.png)


O trabalho publica os canais de QC com os **562 355 registros** preservados. O resultado de QC tem mediana de **26,5 m/s** e **37** amostras de radar acima de **250 m**. Confira a unidade do relógio quando surgem velocidades extremas. A altura livre por radar pode ser comparada com **altlas_heli** e **gpsz − dem**.

## 3. Calcular a correção diurna

A correção de cada sensor precede a média. Em **Canal > Calcular**, executam-se as três fórmulas nesta ordem.

| Saída | Expressão | Unidade |
| --- | --- | --- |
| **port_diu** | **c('magport_lag') - c('diurnal_cor')** | nT |
| **star_diu** | **c('magstar_lag') - c('diurnal_cor')** | nT |
| **ave_diu** | **(c('port_diu') + c('star_diu')) / 2** | nT |

![Calculadora para o sensor de bombordo](../images/kemess-visual-pt-03-port_diu.png)

![Calculadora para o sensor de boreste](../images/kemess-visual-pt-03-star_diu.png)

![Calculadora para a média dos sensores](../images/kemess-visual-pt-03-ave_diu.png)


![Média calculada e média publicada na mesma tabela](../images/kemess-visual-pt-03-diurnal-result.png)


O canal **ave_diu** vai de **55 605,33 a 62 336,74 nT**, com diferença de cerca de **0,001 nT** em relação a **mag_ave_diu**. Confira as fórmulas caso falte **star_diu** ou **ave_diu**. A etapa de IGRF usa a média já publicada.

## 4. Remover IGRF por data

Adiciona-se **Remover IGRF por data** ao trabalho conectado. A altura GPS **gpsz** aproxima a altura elipsoidal em metros.

![IGRF com ave_diu, gpsz e date_iso](../images/kemess-visual-pt-04-igrf.png)


| Campo | Valor |
| --- | --- |
| Valor | **ave_diu** |
| X, Y | **x_nad83_9n**, **y_nad83_9n** |
| Altura, data | **gpsz**, **date_iso** |
| Data constante | Em branco |

![Residual publicado ao lado da data e do campo observado](../images/kemess-visual-pt-04-igrf-result.png)


O canal **ave_diu_igrf** vai de **−971,84 a 5 767,29 nT**. O campo IGRF-14 calculado fica em média **17,81 nT** abaixo do canal **igrf** publicado, baseado no IGRF 2015. Confira **date_iso** se aparecer “Invalid survey calendar date”. O campo **date** do CSV usa AAAAMMDD. Se o formulário propuser **altlas_heli**, ajustam-se separadamente o valor e a altura.

## 5. Nivelar com controles aceitos

No painel de camadas do QGIS, ativa-se **Linhas de controle** (**Tie lines**) e selecionam-se as 17 feições. Em **Ferramentas > Controles, lag e rumo**, marca-se a confirmação e clica-se em **Aceitar controles selecionados**. A ação usa o canal de linha e a seleção no mapa. Os campos de lag e rumo podem ficar como estão. Em seguida, adiciona-se **Nivelar com controles aceitos** ao **Trabalho conectado do levantamento** e executa-se o trabalho.

![As 17 linhas de controle selecionadas](../images/kemess-visual-pt-05-select-controls.png)

![Confirmação dos controles medidos](../images/kemess-visual-pt-05-accept-controls.png)


| Campo de Nivelar com controles aceitos | Valor |
| --- | --- |
| X, Y, linha | **x_nad83_9n**, **y_nad83_9n**, **line** |
| Valor e controle | **ave_diu_igrf** e a máscara salva |
| Método e altitude | **Variável ao longo da linha** e **gpsz** |

![Nivelamento variável com controles aceitos](../images/kemess-visual-pt-05-level.png)

![Desajustes nos cruzamentos após o nivelamento](../images/kemess-visual-pt-05-misties.png)

A opção **Variável ao longo da linha** conserva uma constante robusta por voo e controle, ponderada pela incerteza dos cruzamentos, e registra a correção por ponto. É o mesmo ajuste do caderno e da interface. No diagnóstico do sudoeste com o IGRF fornecido, **9 de 16** controles reservados melhoraram. O ganho mediano de **0,091 nT** ficou dentro da variação de **0,214 nT** entre partições e a correção variável foi descartada.

No sudoeste de baixo gradiente, faixas contínuas paralelas aos voos de 55° alternam com o sentido de voo. A diferença com sinal foi de **−23 nT** no canal bruto de bombordo, **−10 nT** após a compensação e **−6 nT** após a correção do lag. Os controles 19144 e 19150 registram a diferença. Uma constante de rumo e a ponderação dos cruzamentos deixaram as faixas. A causa provável é um resíduo de compensação que ainda não foi demonstrado.

## 6. Gerar a grade de apoio e aplicar o micronivelamento

Adiciona-se **Interpolar todo o levantamento** com o residual nivelado e a máscara revisada. Usa-se a spline cúbica natural apenas nas linhas de voo, com quatro subdivisões, célula de 50 m, azimute de 55°, máscara de distância de 500 m e lacunas máximas de 500 m entre linhas e 100 m entre amostras.

![Grade de apoio cúbica natural](../images/kemess-visual-pt-06-support.png)

Em **Micronivelamento direcional**, selecionam-se essa grade de apoio e o mesmo canal. Aplica-se a proposta de **950 × 3 100 m**, com suavização FWHM de **500 m** e limite de **6 nT**. Reduz as faixas alongadas a 55° que persistem após a constante por linha. A causa ainda precisa ser demonstrada e corrigida.

O valor **−1** propõe o limite automático, **3,92 nT** nestes dados. Esse limite é atingido por 69% das amostras e restam faixas fracas no Ângulo Tilt. O limite de 6 nT foi escolhido para este levantamento após a revisão dos mapas. Em outro levantamento, convém partir do automático, revisar a componente removida e aumentá-lo por etapas. Contas por falta de linhas exigem revisar o interpolador e a amostragem, como em [Altiplano](altiplano_low_latitude.md).

![Micronivelamento com limite de 6 nT e suavização longitudinal](../images/kemess-visual-pt-06-micro.png)

Em planta, removem-se **4,03 nT RMS** e até **9,99 nT**. Em relação à amplitude local em uma janela de 1,5 km, a mediana é **0,43%** e o P95 **1,72%**. Removem-se **5,30 nT** sobre o alto de **511 nT** (1,04%). A razão direcional de 400–600 m cai de **0,498 para 0,362** no bloco e de **7,96 para 0,25** na janela do caderno.

![Componente removida em planta e detalhe do sudoeste](../images/kemess-removed-pt.png)

Nos traços fortes a menos de 15° do voo, a variação mediana do gradiente transversal é de **−0,9%**. O custo recai sobre corpos delgados, fracos e paralelos ao voo. O teste adiciona ao canal nivelado corpos sintéticos com perfil gaussiano e compara o sinal conservado.

| Corpo sintético | Limite automático | Limite de 6 nT |
| --- | --- | --- |
| 2,5 km de comprimento, semilargura de 300 m, qualquer rumo | 99–100% | 96–100% |
| 8 km de comprimento, semilargura de 150 m, a 20° ou mais do voo | 95–100% | 93–100% |
| 8 km de comprimento, semilargura de 150 m, a 10° do voo | 90–91% | 85–89% |
| 8 km de comprimento, semilargura de 150 m, paralelo ao voo, 5 nT | 91% | 74% |

Compara-se um traço fraco alinhado aos voos com o canal anterior ao micronivelamento antes de interpretá-lo ou descartá-lo.

![Sudoeste antes e depois, com iluminação a 145°](../images/kemess-suroeste-145-pt.png)

## 7. Interpolar todo o levantamento

Em **Ferramentas > Criar grade do canal selecionado**, seleciona-se o residual micronivelado **ave_diu_igrf_lev_mlev**. Usa-se interpolação bidirecional cúbica natural, apenas nas linhas de voo e com os limites anteriores. A célula é de 50 m em EPSG:26909 e a malha de trabalho é de 12,5 m. Excluem-se as 17 linhas de controle da etapa 5. Para reproduzir os centros do caderno, define-se a extensão externa E 622875–651825 m, N 6307875–6337975 m.

![Formulário de interpolação cúbica natural](../images/kemess-visual-pt-07-grid.png)

O modo cúbico com gradiente inclui 25% da estimativa que usa **transgrad** em nT/m.

![Opção com gradiente transversal medido](../images/kemess-visual-pt-07-grid-gradient.png)

![Grade residual de 50 m](../images/kemess-visual-pt-07-grid-result.png)

## 8. Aplicar RTP, Ângulo Tilt e derivadas

No **Fluxo de trabalho TerraWorkbench**, adiciona-se RTP à grade nova e encadeia-se **Ângulo Tilt**. Para RTP, usa-se campo manual com 75,15° de inclinação e 19,11° de declinação verdadeira, remoção da média, preenchimento refletido de 25% e janela de 100%. Para o Ângulo Tilt, usam-se diferenças centrais, sinal positivo para baixo e corte Butterworth de **500 m**, duas vezes o espaçamento entre linhas.

![Pilha de RTP e Ângulo Tilt](../images/kemess-visual-pt-08-stack.png)

A grade residual e o RTP conservam todos os comprimentos de onda. O filtro suaviza os produtos derivados, que amplificam os comprimentos de onda curtos que os voos não resolvem entre linhas. A 500 m conserva 71% da amplitude, a 750 m 91% e a 1 km 97%. Um corte mais longo limpa mais o mapa e apaga detalhes que os voos resolvem. Para alvos estreitos ao longo de uma linha, consulta-se também o Ângulo Tilt com o corte em **0**.

A partir do RTP, recalculam-se a primeira derivada vertical e a **Amplitude do gradiente total (TGA)**, em nT/m. Para aplicar o mesmo corte, adiciona-se antes **Butterworth passa-baixa** com 500 m e ordem **2**. Interpreta-se o Ângulo Tilt onde o gradiente supera o ruído. O Ângulo Tilt é denso em todo o bloco, com voos a cerca de 94 m do terreno e linhas espaçadas 250 m. Essa textura também aparece na grade publicada.

![RTP em nT](../images/kemess-visual-pt-08-rtp-result.png)

![Ângulo Tilt em graus](../images/kemess-visual-pt-08-tilt-result.png)

## 9. Inverter e registrar modelo (MVI)

O exercício opcional compara o residual observado com a previsão de uma inversão magnética vetorial sobre uma superfície de referência plana. Cria-se um polígono EPSG:26909 de **4 × 4 km**, centrado em **E 636772,638, N 6322926,723**, e abre-se **Banco > Recortar banco por polígono** para criar um novo banco. Na calculadora, cria-se **rmi_flights** com **where(c('mascara') == 0, c('ave_diu_igrf_lev_mlev'), null)**. Substitui-se **mascara** pelo nome da máscara revisada na etapa 5. Em **Trabalho conectado do levantamento**, adiciona-se **Inverter e registrar modelo**.

![Formulário de MVI com o residual de voo recortado](../images/kemess-visual-pt-10-mvi.png)

| Campo | Valor |
| --- | --- |
| Modelo, valor, cota | **MVI**, **rmi_flights**, **gpsz** positiva para cima |
| X, Y | **x_nad83_9n**, **y_nad83_9n** |
| Célula, profundidade, margem | **500 × 500 × 400 m**, **1 600 m**, **2** células |
| Incerteza, iterações, limite de células ativas | **10 nT**, **2**, **8 000** |
| Campo, inclinação, declinação de grade | **56 562 nT**, **75,15°**, **17,15°** |
| Regional constante | Remoção da mediana desmarcada |

A variante do caderno usa o DEM e 96 observações com cota GPS absoluta. O RMS de **204,27 nT** supera o alvo de ajuste.

## 10. Abrir o histórico de processamento do Ângulo Tilt

Selecione **Kemess RMI > RTP > Ângulo Tilt** no Fluxo de trabalho TerraWorkbench e clique em **Ver histórico de processamento**. A mesma ação está em **TerraWorkbench** no menu da camada raster.

![Histórico de processamento do Ângulo Tilt com os parâmetros do filtro selecionados](../images/kemess-visual-pt-11-history.png)

O histórico inclui o CSV, a base, o micronivelamento, a interpolação, o RTP e o Ângulo Tilt.

## 11. Comparar as grades publicadas do conjunto de dados

Abre-se cada GRD em **Importar > Arquivo de grade de levantamento**. Compara-se a grade cúbica sem gradiente com **MAG_RMI** e a variante com gradiente medido com **MAGge_RMI**, com centros alinhados e máscara comum. As grades publicadas usam outras decisões de nivelamento. A diferença por si só não mede o erro. Os vieses (local menos publicado) são **+12,36 nT** e **+12,38 nT**. Os desvios padrão são **11,21 nT** e **14,81 nT**, respectivamente.

[Ver o Ângulo Tilt recalculado nas duas grades com o mesmo filtro](../images/kemess-tilt-publicada-pt.png) · [Geoscience BC](../../datasets/pt/search_phase_iii.md#source-citation-and-use)

Fonte dos dados: Geoscience BC. CGG Canada Services Ltd. (2018). *Search Project Phase III: MIDAS High Resolution Magnetic and Radiometric Survey, project 701503*. Geoscience BC Report 2018-02, 72 pp.

[Solução de problemas · O campo residual fica deslocado após remover o IGRF](troubleshooting.md#o-campo-residual-fica-deslocado-após-remover-o-igrf)
