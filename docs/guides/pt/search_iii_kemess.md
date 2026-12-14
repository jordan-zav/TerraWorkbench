# Search III em Kemess · roteiro visual

[English](../en/search_iii_kemess.md) · [Español](../es/search_iii_kemess.md) · [Índice de fluxos](README.md)

## Baixe os dados e comece

1. [Baixe o ZIP magnético ASCII original da Geoscience BC (2,1 GB)](https://www.geosciencebc.com/i/pdf/SearchIII/GBCR2018-02-ASCII-Magnetics.zip). Na [página oficial](https://www.geosciencebc.com/projects/2017-sea02/), ele está em **Deliverables → Final Deliverables → Survey Data → Magnetic Database**.
2. Extraia os três XYZ e siga os [comandos de preparação](../../datasets/pt/search_phase_iii.md) para gerar **Kemess_SearchIII_30km_5Hz.csv**.
3. No QGIS, crie um projeto de levantamento no TerraWorkbench, escolha **Banco de dados → Importar → Texto, CSV, XYZ ou TSV** e abra esse CSV no passo 1.

O roteiro parte das observações magnéticas de Kemess e chega à grade, ao RTP e ao Tilt. As telas foram capturadas no QGIS 3.44.12 com perfil isolado. A comparação usa produtos da CGG do projeto Search Phase III, da Geoscience BC. [Dados, relatório e download](../../datasets/pt/search_phase_iii.md#download-and-prepare-kemess) · [Preparação do CSV](../../../scripts/prepare_kemess.py)

Em cada formulário do trabalho conectado, marca-se a revisão e clica-se em **OK** para adicionar a etapa. O trabalho roda da janela principal. QC, IGRF e nivelamento são publicados antes do trabalho seguinte. A grade de apoio e o micronivelamento rodam juntos na etapa 6.

As capturas mostram a interface usada no exemplo. Siga os nomes de controles e camadas indicados no texto.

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


![Média calculada e média da CGG na mesma tabela](../images/kemess-visual-pt-03-diurnal-result.png)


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


O canal **ave_diu_igrf** vai de **−971,84 a 5 767,29 nT**. O campo IGRF-14 calculado fica em média **17,81 nT** abaixo do canal **igrf** da CGG, baseado no IGRF 2015. Confira **date_iso** se aparecer “Invalid survey calendar date”. O campo **date** do CSV usa AAAAMMDD. Se o formulário propuser **altlas_heli**, ajustam-se separadamente o valor e a altura.

## 5. Nivelar com controles aceitos

No painel de camadas do QGIS, ativa-se **Linhas de controle** (**Tie lines**) e selecionam-se as 17 feições. Em **Ferramentas > Controles, lag e rumo**, marca-se a confirmação e clica-se em **Aceitar controles selecionados**. A ação usa o canal de linha e a seleção no mapa. Os campos de lag e rumo podem ficar como estão. Em seguida, adiciona-se **Nivelar com controles aceitos** ao **Trabalho conectado do levantamento** e executa-se o trabalho.

![As 17 linhas de controle selecionadas](../images/kemess-visual-pt-05-select-controls.png)

![Confirmação dos controles medidos](../images/kemess-visual-pt-05-accept-controls.png)


| Campo de Nivelar com controles aceitos | Valor |
| --- | --- |
| X, Y, linha | **x_nad83_9n**, **y_nad83_9n**, **line** |
| Valor e controle | **ave_diu_igrf** e a máscara salva |
| Sigma de rejeição robusta | **4,5** |
| Peso das diferenças de ajuste entre linhas de voo adjacentes | **4** |

![Nivelamento com peso 4](../images/kemess-visual-pt-05-level.png)

![Resultado em Tie-line misties](../images/kemess-visual-pt-05-misties.png)


**Você está no caminho certo se…** O trabalho abre a janela **Misties de linhas de controle**, com **1 061 de 1 082** cruzamentos aceitos e RMS de **17,62 a 12,88 nT**. A janela indica que o nivelamento terminou. Com peso zero, o ajuste histórico obtém **12,49 nT**, o controle de **17,6 → 12,5 nT** do roteiro anterior. O resumo **Cruzamentos aceitos** conta os cruzamentos admitidos. A coluna **Aceito** permite conferir os rejeitados.

**Se vir isto, confira…** Confira a seleção na camada de controle e o residual de IGRF no campo de valor.

![Antes e depois do nivelamento com o RMI da CGG. A linha inferior mostra a janela SW.](../images/kemess-comparison-level.png)


## 6. Gerar a grade de apoio e micronivelar

No mesmo trabalho conectado, acrescentam-se **Interpolar todo o levantamento** e **Micronivelamento direcional**. A grade de apoio estima o componente alinhado ao voo.

![Apoio PCHIP bidirecional apenas com voos](../images/kemess-visual-pt-06-support.png)

![Comprimentos de onda iniciais a partir do espaçamento medido](../images/kemess-visual-pt-06-micro-defaults.png)

No recorte completo de Kemess, o formulário sugere **900 × 3 050 m**. Informe **55° / 750 / 2 500 m** para reproduzir a receita de comparação.

![Micronivelamento com a grade de apoio selecionada](../images/kemess-visual-pt-06-micro.png)


| Campo | Valor |
| --- | --- |
| Observação nas duas etapas | **ave_diu_igrf_lev**, o campo nivelado |
| Apoio | **PCHIP bidirecional apenas com voos**, **line**, máscara revisada |
| Célula, distância de corte, lacuna entre linhas, lacuna entre amostras | **50, 500, 500, 100 m** |
| Grade de entrada | Etapa PCHIP anterior |
| Azimute, transversal, longitudinal | **55°**, **750 m**, **2 500 m** |

![Canais nivelado, micronivelado e componente removido na linha 10403](../images/kemess-visual-pt-06-micro-result.png)


A componente removida mostra faixas estreitas paralelas aos voos. No recorte, o RMS é **13,25 nT** e os 96 % centrais vão de **−29,40 a +29,02 nT**. No SW, o RMS é **4,08 nT**. Confira a grade de apoio caso o seletor esteja vazio. Inclui-se a etapa na mesma cadeia ou escolhe-se uma grade publicada para o mesmo banco e SRC. O canal de correção do nivelamento guarda os ajustes por linha. Nesta etapa, usa-se o campo nivelado.

Em um levantamento sintético com espaçamento de 200 m entre linhas e células de 25 m, o par 750 × 2 500 m reduziu o RMS das faixas em 90,0 % e preservou de 91,7 % a 98,4 % do pico verdadeiro dos alvos compactos de 300 a 1 200 m. O lineamento a 4° da direção do voo reteve 76,3 % do pico. Os antigos valores fixos de 100 × 1 000 m reduziram as faixas em apenas 0,2 % nesse espaçamento. Um alvo de 150 m entre linhas de voo chegou à grade de apoio com 34,2 % do pico verdadeiro, o que evidencia o efeito da amostragem transversal.

O trabalho conectado sugere 3,75 vezes o espaçamento medido entre linhas de produção na transversal e 12,5 vezes na longitudinal. Arredonda aos 50 m mais próximos, com mínimo de 50 m. Sem espaçamento medido, sugere 750 m na transversal e 2 500 m na longitudinal. Confira esses valores iniciais com a geometria do levantamento e a componente removida.

![Antes e depois do micronivelamento com RMI da CGG](../images/kemess-comparison-micro.png)

![Componente removido em escala comum. As cruzes marcam os pontos de contraste.](../images/kemess-comparison-removed.png)


## 7. Interpolar todo o levantamento

Seleciona-se **ave_diu_igrf_lev_mlev** no banco e abre-se **Ferramentas > Gerar grade do canal selecionado**. O gradiente transversal medido contribui para a interpolação entre linhas.

![Formulário da grade final](../images/kemess-visual-pt-07-grid.png)


| Campo | Valor |
| --- | --- |
| Método | **Interpolação bidirecional de linhas de voo** |
| Interpolação transversal, gradiente | **Gradiente transversal medido, mistura de 25 %**, **transgrad** |
| SRC, célula | **EPSG:26909**, **50 m** |
| Distância de corte / lacuna entre linhas / lacuna entre amostras | **500 / 500 / 100 m** |
| Arquivo de saída | **Kemess RMI.tif** |
| Excluir controles | **19130, 19144, 19150, 19153, 19160, 19163, 19170, 19173, 19180, 19183, 19190, 19200, 19210, 19220, 19231, 19242, 19252** |

![RMI final de 50 m](../images/kemess-visual-pt-07-grid-result.png)


O trabalho gera uma grade de **50 m** em **nT** com falhas de cobertura em NoData. Confira célula e distância de corte quando houver valores automáticos. Um recorte sem **transgrad** pode usar PCHIP, com essa diferença registrada.

![PCHIP, mistura com gradiente e MAGge_RMI da CGG](../images/kemess-comparison-grid.png)


## 8. Aplicar RTP e Tilt em filtros separados

Selecione **Kemess RMI** na **Fluxo de trabalho TerraWorkbench**. O catálogo lista cada operador uma vez. Adicione **RTP — Redução ao polo (IGRF-14 / manual, estabilizada)** e depois **TDR — Tilt**. Abra **Parâmetros** para cada filtro.

![Pilha com RTP seguido de Tilt](../images/kemess-visual-pt-08-stack.png)

![RTP manual na pilha](../images/kemess-visual-pt-08-rtp.png)

![Tilt com diferenças centrais e sinal da CGG](../images/kemess-visual-pt-08-tilt.png)


| Campo | Valor |
| --- | --- |
| RTP · campo, inclinação, declinação verdadeira | **Manual (0)**, **75,15°**, **19,11°** |
| RTP · tendência, extensão refletida, janela, restaurar tendência | **Média (0)**, **25 %**, **100 %**, **0** |
| RTP · magnetização, ganho, preservar média | Ângulos vazios, **100**, **1** |
| Tilt · X/Y, sinal, Butterworth | **Diferenças centrais**, **positivo para baixo (CGG)**, **0 m** |
| Extensão final espectral | Vazia para o recorte completo |
| Saídas | Pasta de saída e **Salvar cada raster intermediário** |

Para obter apenas o SW, preenche-se **Extensão final espectral** com **633620,642620,6307977,6316977**, em EPSG:26909. A pilha usa até **10 km** de dados reais ao redor e recorta os produtos ao final. Os dois filtros rodam na mesma pilha ao clicar em **Aplicar**.

O relatório da CGG (GBCR2018-02, página 17) declara um RTP com declinação **18° E** e inclinação **75°**, com magnetização apenas induzida. Os valores **19,11°** e **75,15°** deste guia vêm do IGRF-14 na data e no local do levantamento. Para comparar com o RTP e o Tilt da CGG nas mesmas condições, repete-se o RTP no modo manual com **75°** e **18°**. O mesmo relatório descreve o nivelamento com controles, o micronivelamento e a grade realçada com gradiente transversal medido, mas não publica seus parâmetros. Por isso, a comparação com a CGG mede proximidade, não igualdade célula a célula.

![Limites SW na extensão final espectral](../images/kemess-visual-pt-08-stack-sw.png)


![RTP em nT](../images/kemess-visual-pt-08-rtp-result.png)

![Tilt em graus com escala própria](../images/kemess-visual-pt-08-tilt-result.png)

Abra o GeoTIFF intermediário de RTP na pasta da execução, selecione a camada e ative **Sombreamento**. Amplie o mapa para conferir as transições com sombreamento suave.

![Aproximação do RTP com sombreamento visual](../images/kemess-visual-pt-08-rtp-zoom.png)


O RTP vai de **−889,39 a 6 562,54 nT** e Tilt de **−89,97° a +89,80°**, com transições visíveis. Confira a simbologia se o mapa parecer binário. Calculam-se os limites do próprio Tilt ou fixa-se a escala de **−90° a +90°**. Para um padrão invertido em relação à CGG, seleciona-se **Positivo para baixo**. O algoritmo combinado do Processamento está obsoleto e continua disponível para modelos salvos.

![RMI de entrada, RTP e RTP da CGG](../images/kemess-comparison-rtp.png)

![Tilt histórico, Tilt do roteiro e Tilt da CGG com a mesma escala](../images/kemess-comparison-tilt.png)


A pilha mantém o nome da grade e acrescenta todos os operadores na ordem de execução. Os produtos do exercício são **Kemess RMI > RTP** e **Kemess RMI > RTP > TDR**. Ao renomear uma grade intermediária, o novo nome se torna a base para os próximos filtros.

## 9. Comparar com a referência da CGG

Em **Importar > Arquivo de grade de levantamento**, abrem-se os GRDs originais. [Importar e preservar GRD](geosoft_grd.md)

| Produto | Grade da CGG |
| --- | --- |
| Residual | **MAG_RMI** |
| Residual melhorado | **MAGge_RMI** |
| RTP e Tilt | **MAGge_RMI_RTP**, **MAGge_RMI_RTP_TILT** |
| SRC, célula, sobreposição | **EPSG:26909**, **50 m**, centros alinhados e máscara comum |

![Seletor de importação com o residual melhorado da CGG](../images/kemess-visual-pt-09-cgg-import.png)

![Grade MAGge_RMI da CGG na extensão de Kemess](../images/kemess-visual-pt-09-cgg-result.png)

![Tilt TerraWorkbench menos Tilt CGG nas três variantes](../images/kemess-comparison-difference.png)


Compare as anomalias na mesma extensão e escala. Confira o SRC, os centros das células e NoData quando a diferença acompanha a borda da área comum. A janela SW mede **9 × 9 km**, com canto inferior esquerdo **E 633620, N 6307977**.

| Tilt, máscara comum | RMS de faixas SW | RMS contra CGG no SW | RMS contra CGG no recorte |
| --- | ---: | ---: | ---: |
| Histórico, IDW | 9,40° | 17,99° | 11,98° |
| **750 × 2 500 m** | **3,82°** | **16,07°** | **12,83°** |
| 850 × 2 000 m | 3,08° | 15,89° | 13,39° |
| 900 × 2 500 m | 3,12° | 15,90° | 13,33° |
| CGG | 2,85° | — | — |

Usa-se **750 × 2 500 m** porque mantém a melhora no SW e reduz a discrepância no recorte completo em relação às duas variantes mais fortes. O RMS do componente removido suavizado com σ = 500 m é **0,50 nT**. As anomalias marcadas permanecem visíveis e seus contrastes mudam. O alto no SW passa de **637 a 630 nT**, contra **644 nT** na CGG. O baixo em **K** passa de **−176 a −190 nT**, contra **−182 nT** na CGG. Os maiores aumentos em relação ao Tilt histórico ocorrem em partes do norte e do leste. A banda direcional pode conter sinal geológico.

## 10. Inverter e registrar modelo (MVI)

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

![Observações, previsão e residual no banco recortado](../images/kemess-visual-pt-10-mvi-result.png)

A janela mostra **14 993 registros** e uma inversão com **13 947 observações finitas de voo**. Após duas iterações, o RMS residual é **211,47 nT** e o ajuste desejado fica por atingir. Confira se a entrada inclui uma grade ou linhas de controle, ou se a cota equivale à altura livre. Selecione pontos de voo micronivelados com altitude absoluta. O formulário conectado usa uma superfície de referência plana. O notebook de Search III mostra uma variante com MDE, 96 observações e RMS residual de **199,8 nT**.

A TGA usa uma pilha separada a partir do RMI ou RTP correspondente à referência. **MAGge_RMI_ASIG** representa a TGA do residual melhorado, em nT/m.

## 11. Abrir o histórico de processamento do Tilt

Selecione **Kemess RMI > RTP > TDR** no Fluxo de trabalho TerraWorkbench e clique em **Ver histórico de processamento**. A mesma ação está em **TerraWorkbench** no menu da camada raster.

![Histórico de processamento do Tilt com os parâmetros do filtro selecionados](../images/kemess-visual-pt-11-history.png)

**Você está no caminho certo se…** A lista inclui o CSV, o banco de levantamentos, a interpolação, RTP e Tilt. Selecione Tilt para ver seus parâmetros.

**Se vir isto, confira…** Se aparecerem menos etapas, confira o nome do raster selecionado e se ele foi gerado na etapa 8.
