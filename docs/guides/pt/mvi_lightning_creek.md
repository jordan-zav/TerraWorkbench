# Inversão vetorial magnética em Lightning Creek

[English](../en/mvi_lightning_creek.md) · [Español](../es/mvi_lightning_creek.md) · [Português](mvi_lightning_creek.md)

Neste exercício no QGIS, a mesma anomalia de campo total é ajustada com suscetibilidade escalar e com inversão vetorial magnética (MVI). Usa-se a grade pública de Lightning Creek, Queensland. Baixe o NetCDF pela ficha e habilite as dependências opcionais de inversão 3D no TerraWorkbench. [Ficha e atribuição](../../datasets/pt/lightning_creek.md) · [Inversão no QGIS](depth_inversion.md).

## 1. Converter e revisar a grade

Execute o [preparador](../../../scripts/prepare_lightning_creek.py) com o Python do QGIS no terminal. Informe o NetCDF e uma pasta de saída, por exemplo, **python prepare_lightning_creek.py lightning-creek-magnetic-grid.nc lightning**. Abra **lightning_creek.tif** como camada raster. Configure o projeto em EPSG:32754. Nas propriedades da camada, confira o SRC e aplique uma rampa divergente.

| Verificação | Valor |
| --- | --- |
| Variável e unidade | total_field_anomaly, nT. O preparador aplica a escala 0,1 e o deslocamento de aproximadamente −1 785,3 nT aos valores compactados. |
| Grade e SRC | 346 colunas × 370 linhas, 50 m. WGS 84 / UTM 54S (EPSG:32754). |
| Receptores e faixa | Cota ortométrica de 500 m. Anomalia entre −1 785,3 e +3 798,1 nT. |
| Rampa da captura | Azul em −2 000, branco em 0, vermelho em +2 000 nT. |

![Mapa QGIS da anomalia com a janela de amostragem](../images/lightning-grid.png)

**Está no caminho certo se…** a janela mostra um lobo positivo ao norte e um negativo ao sul. A assimetria convida a testar se uma direção livre melhora o ajuste. A geometria das fontes também pode produzir assimetria, e uma anomalia dipolar sozinha não demonstra remanência.

**Se vir isso, confira…** se a camada aparece em outra região ou todos os valores são positivos, confira o SRC atribuído e se o raster está descompactado. Os 500 m são a cota do plano de observação ao qual a grade foi levada. O levantamento original foi voado a 80 m sobre o terreno.

## 2. Preparar as observações

Carregue **lightning_creek_points.csv** como camada de texto delimitado com geometria de ponto. Use **easting_m** como X e **northing_m** como Y. O preparador toma centros de pixel a cada cinco linhas e colunas. Conserva a anomalia de entrada sem remover outro regional nem aplicar redução ao polo.

| Verificação | Valor |
| --- | --- |
| SRC da geometria | EPSG:32754 |
| Amostras | 17 × 17 = 289, espaçadas 250 m |
| Campos em nT | **tmi_nt** e **sigma_nt**. O σ uniforme de 50 nT é uma suposição didática. |
| Campos de cota | **receiver_m** = 500 m e **ground_m** = 250 m. O terreno plano é uma simplificação didática. |

![Centros de pixel selecionados sobre o recorte](../images/lightning-points.png)

**Está no caminho certo se…** os pontos cobrem os dois lobos e seus campos são numéricos. São amostras de uma grade interpolada e podem estar correlacionadas.

**Se vir isso, confira…** se a tabela é carregada sem pontos ou deslocada, confira o separador, X/Y e a atribuição de EPSG:32754.

## 3. Ajustar suscetibilidade escalar

Na caixa de ferramentas de Processamento, abra **TerraWorkbench → Inversão 3D de campos potenciais → Inversão 3D de suscetibilidade magnética (SimPEG)**. Use os valores da tabela e uma pasta **scalar**. A suscetibilidade não negativa restringe a magnetização induzida à direção do campo.

| Controle | Valor |
| --- | --- |
| Camada de pontos de observação · Campo de dados observados | CSV de pontos · **tmi_nt** |
| Campo de desvio padrão · Campo de elevação do receptor · Campo de elevação do terreno/topografia | **sigma_nt** · **receiver_m** · **ground_m** |
| Tipo de malha · Tamanho horizontal da célula · Tamanho vertical da célula | **TensorMesh (uniforme)** · 250 m · 200 m |
| Profundidade do modelo · Células de extensão horizontal · Limite de segurança: células ativas | 1 000 m · 2 · 4 000 |
| Máximo de iterações da inversão · Limite inferior/superior do modelo | 20 · 0 a 1 SI |
| Norma p de regularização · Máximo de iterações IRLS · Valor do modelo de referência escalar | 2 · 0 · 0 |
| Intensidade · Inclinação · Declinação do campo indutor | 51 874,5 nT · −52,97° · +6,68° |
| Armazenar matriz de sensibilidade em disco | Desativado |

![Formulário de suscetibilidade escalar](../images/lightning-scalar-setup-pt.png)

**Está no caminho certo se…** **inversion_model.npz** e **viewer_manifest.json** são salvos juntos e há 2 205 células ativas. Os valores do campo foram calculados no centro do recorte com IGRF-14 para 1 de julho de 1990 como data representativa. A declinação é informada em relação ao norte verdadeiro. O Processamento aplica a correção ao norte da quadrícula, que aqui resulta em +6,59°. [Modelo IGRF](https://www.ncei.noaa.gov/products/international-geomagnetic-reference-field).

**Se vir isso, confira…** se faltam observações, confira cota, anomalia e σ positivo. Se faltam os motores, revise a instalação opcional antes de tentar novamente.

## 4. Ajustar um vetor

Abra **Inversão vetorial magnética 3D — MVI (SimPEG)** no mesmo grupo. Repita campos, malha e campo indutor. Use uma pasta **mvi**. A MVI permite que a direção efetiva varie e admite uma contribuição não alinhada ao campo, como a remanência. A inversão estima o vetor total efetivo.

| Controle | Valor |
| --- | --- |
| Observações, σ, geometria e campo | Iguais ao passo 3 |
| Regularização MVI | **Por componente vetorial** |
| Limite inferior do modelo · Limite superior do modelo | −1 · +1 SI por componente |

![Formulário de MVI por componente vetorial](../images/lightning-mvi-setup-pt.png)

**Está no caminho certo se…** os dois resumos indicam 289 observações e 2 205 células ativas.

**Se vir isso, confira…** se os modelos têm malhas diferentes, confira tamanho de célula, profundidade, extensão, terreno e filtro de pontos. Conserve as duas pastas de saída.

## 5. Revisar ajuste e resíduos

Em **Raster → TerraWorkbench → Visualizador de inversões**, pressione **Escolher resultado de inversão** e abra um NPZ de cada vez. Em **Revisar inversão → Diagnósticos**, confira o ajuste e as iterações. Em **Ajuste dos dados**, compare observado, predito e resíduo (observado menos predito). Para identificar uma estação, use **Dados → Mostrar observações e resíduos (CSV) → Selecionar resíduo no mapa**.

| Execução | RMS (nT) | RMS ponderado | Iterações | Tempo (s) | Pico RSS (MiB) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Escalar | 42,7 | 0,853 | 5 | 4,41 | 364 |
| MVI por componente | 32,7 | 0,653 | 4 | 3,25 | 378 |

![Ajuste e resíduos do modelo escalar](../images/lightning-scalar-fit-pt.png)

![Ajuste e resíduos do modelo MVI](../images/lightning-mvi-fit-pt.png)

**Está no caminho certo se…** as duas execuções alcançam a meta de ajuste (RMS ponderado ≤ 1). A MVI reduz o RMS global, mas conserva resíduos agrupados perto do centro da anomalia. Os tempos incluem o Processamento e a gravação dos resultados. A memória é o pico de memória residente do processo QGIS, amostrado a cada 20 ms, com os motores já importados e uma thread por biblioteca numérica. [Registro de execução](../images/lightning-provenance.json).

**Se vir isso, confira…** se um modelo parece deixar menos resíduo pela cor, leia as barras. Os limites divergentes são distintos, cerca de ±152 nT no escalar e ±194 nT na MVI.

## 6. Comparar seções e ler a direção

Abra um modelo de cada vez. Em **Modelo → Propriedade do modelo**, selecione **Suscetibilidade (SI)** ou **Amplitude MVI (SI)**. Em **Seção**, informe o mesmo **Y (m)** e pressione **XZ**. Em **Cor**, desative **Limites de cor automáticos**, fixe a faixa comum e pressione **Aplicar limites de cor**. Na MVI, mude depois para **Inclinação MVI** e **Declinação MVI** e reative os limites automáticos para os ângulos. Leia a célula indicada passando o cursor pela seção.

| Verificação | Valor |
| --- | --- |
| Seção XZ e escala SI comum | Y = 7 588 493,82 m · 0 a 0,55 SI |
| Célula de leitura | X = 476 358,318 m · Z = 150 m |
| Valores nessa célula | 0,515 SI escalar · 0,242 SI de amplitude MVI · I = −22,5° · D = +0,46° da quadrícula |

![Seção XZ de suscetibilidade](../images/lightning-scalar-section-pt.png)

![Seção XZ de amplitude vetorial](../images/lightning-mvi-section-pt.png)

![Inclinação MVI na seção e leitura da célula](../images/lightning-inclination-pt.png)

![Declinação MVI na seção e leitura da célula](../images/lightning-declination-pt.png)

**Está no caminho certo se…** as seções têm a mesma posição e escala SI. O modelo escalar tem uma zona intensa mais marcada na seção. Na célula mostrada, a direção MVI se afasta do campo informado. A inclinação é positiva para baixo e a declinação é medida em sentido horário a partir do norte da quadrícula.

**Se vir isso, confira…** se a declinação parece saltar ao cruzar o norte, considere o fechamento circular em 0° e 360°. Leia direções onde a amplitude seja apreciável. A amplitude MVI é uma suscetibilidade equivalente, o módulo do vetor em SI. A suscetibilidade da rocha é medida em amostras. [Referência do visualizador](../../manuals/pt/29_visualizador_inversoes.md).

## 7. Mudar somente a regularização e concluir a leitura

Repita o passo 4 em uma pasta **amplitude**, com **Regularização MVI → Por amplitude**. No resultado **mvi**, selecione **Amplitude MVI (SI)** e, em **Corte**, escolha **Cota (m)**. Fixe a escala comum em **Cor** e pressione **Comparar variantes**. Abra o NPZ de **amplitude**. Para comparar a direção, abra cada NPZ e volte a ler a célula do passo 6.

| Verificação | Valor |
| --- | --- |
| Cota e escala comum | 150 m · 0 a 0,26 SI |
| Por amplitude, medidas da execução | RMS 35,3 nT · RMS ponderado 0,705 · 4 iterações · 3,36 s · pico RSS de 375 MiB |
| Mesma célula, por amplitude | 0,224 SI · I = −29,1° · D = +0,14° da quadrícula |
| Célula vizinha ao norte, Y = 7 588 743,82 m | Por componente, 0,223 SI e I = −77,7°. Por amplitude, 0,256 SI e I = −81,1°. |

![Comparação das duas regularizações MVI na mesma cota](../images/lightning-regularization-pt.png)

**Está no caminho certo se…** as duas regularizações alcançam a meta, mas mudam a amplitude e a direção da mesma célula. A inclinação também muda cerca de 50° entre duas células vizinhas de amplitude parecida. A direção é lida como tendência de uma zona e contrastada com outros dados, por exemplo medições de remanência em amostras. Os dados admitem vários modelos regularizados. Neste exercício, a MVI reduz o RMS com os valores escolhidos e admite uma direção efetiva distinta. O ajuste não separa contribuições induzidas e remanentes nem determina de forma única a geometria, a profundidade ou a direção de uma unidade geológica.

**Se vir isso, confira…** se o visualizador rejeita a comparação, confira propriedade, SRC e cota. **Comparar variantes** exige a mesma propriedade, por isso é usado aqui para dois resultados MVI.
