# Profundidade de fontes e inversão

[English](../en/depth_inversion.md) · [Español](../es/depth_inversion.md) · [Português](../pt/depth_inversion.md)

O [exercício no Processamento](../../manuals/pt/15_inversao_potenciais.md) usa 64 estações e abrange a conversão de raster em pontos, valores da malha, progresso em segundo plano, cancelamento e arquivos de saída. O [exercício MVI e conjunto](../../manuals/pt/16_mvi_conjunta.md) usa a mesma entrada. O [exercício do visualizador](../../manuals/pt/29_visualizador_inversoes.md) acompanha os cortes, o diagnóstico e o envio do resultado à cena integrada.

## Estimar profundidades de fontes a partir de uma grade

No QGIS com Python 3.11 ou posterior, abra o gerenciador de dependências do TerraWorkbench, instale os pacotes base ausentes e escolha **Instalar inversão 3D opcional**. Reinicie o QGIS e verifique se SimPEG, discretize e choclo estão disponíveis antes de executar o trabalho conectado.

Partir de observações com suporte ou de uma grade em um SRC projetado em metros. Euler, SPI e Werner são estimadores alternativos; a inversão é outra rota de modelagem.

Para uma verificação com o raster incluído synthetic_magnetic_anomaly.tif, informar uma cota de observação de 0 m. Manter os limites de 0 e 5 000 m e os demais valores padrão. Cada método produz uma camada de pontos com profundidade em metros.

1. Abrir Profundidade de fontes por Euler em TerraWorkbench > Interpretação de profundidades na Caixa de ferramentas de processamento. Escolher Raster de entrada e definir Cota de observação (m), limites, janela e índice estrutural; conferir o SRC projetado em metros.

   ![1. Profundidade de fontes e inversão](../../manuals/assets/pt/release120-euler.png)

2. Para comparar um modelo local de fonte 2D, abrir Profundidade de fontes por SPI de perfis. Conferir Direção do perfil e Modelo de fonte SPI; comparar agrupamentos estáveis com Euler.

   ![2. Profundidade de fontes e inversão](../images/pt-depth-spi.png)

3. Com perfis ordenados, abrir Profundidade de fontes por Werner. Conferir Tamanho da janela (amostras), Passo da janela (amostras) e Direção do perfil. Conferir Resíduo relativo máximo e Número de condição máximo. Executar cada método e consultar as rejeições em Log.

   ![3. Profundidade de fontes e inversão](../images/pt-depth-werner.png)

## Preparar as observações pontuais

Comece pelos canais versionados de X, Y, cota de observação, anomalia e incerteza. Use um SRC métrico projetado e um datum vertical coerente, com cotas positivas para cima nos receptores e na topografia. Guarde o canal original, a estimativa regional e o resíduo com nomes distintos.

| Campo | Valor a conferir |
| --- | --- |
| Grandeza observada | Anomalia TMI corrigida em nT ou anomalia de gravidade em mGal com componente e sinal declarados. |
| Regional e residual | Para contraste de densidade local, retire um regional justificado. Use, por exemplo, uma mediana para um deslocamento sintético constante ou um regional derivado de modelo Airy. Confira nos perfis quais comprimentos de onda foram retirados. Subtraia o regional uma única vez. |
| Incerteza | Use um desvio padrão positivo para cada observação ou um valor uniforme justificado em nT ou mGal. Estime com repetições, fechamentos de base ou outros controles. |
| Malha e limites | Defina tamanho horizontal e vertical de célula, profundidade, preenchimento e limite de células ativas conforme a amostragem e a escala do alvo. Use limites fisicamente plausíveis para susceptibilidade, magnetização ou densidade. |

## Selecionar um modelo no SimPEG

Em **Trabalho conectado do levantamento**, adicione **Inverter e registrar modelo**. Confira canais, topografia, modelo de referência e regularização antes da execução. Teste primeiro a sensibilidade à malha, à incerteza e aos limites com uma execução pequena.

Para o modelo conjunto, use **Inversão 3D conjunta de gravidade e magnetismo (gradientes cruzados)** no Processing com as duas camadas de pontos.

![4. Profundidade de fontes e inversão](../images/pt-step-inversion.png)

| Modelo | O que estima |
| --- | --- |
| **Susceptibilidade escalar** | Susceptibilidade em SI para magnetização induzida. Confira inclinação, declinação e intensidade do campo. |
| **Vetor de magnetização (MVI)** | Um vetor cartesiano no formulário do Processamento. A formulação esférica na API do núcleo estima amplitude e ângulos. |
| **Contraste de densidade gravimétrico** | Contraste com sinal em g/cm³ em relação ao fundo de referência. Declare a componente e o sinal da gravidade. |
| **Conjunta gravidade–magnetismo** | Contraste de densidade e susceptibilidade escalar a partir de suas respectivas observações. Os gradientes cruzados favorecem limites estruturais comuns e cada conjunto mantém suas unidades e incertezas. |

## Revisar o resultado em 2D e 3D

1. Em **Modelo**, confira propriedade ativa, unidades, malha e diagnóstico de convergência. Compare o RMS ponderado (WRMS) com a meta normalizada pela incerteza e o qui-quadrado com a meta e o número de observações. Um WRMS próximo de 1 é coerente com o ruído declarado. Inspecione os resíduos espaciais e compare modelos plausíveis antes de interpretar profundidades.
2. Em **Corte**, escolha um nível horizontal ou uma profundidade. Em **Seção**, corte um plano vertical ou um traçado transversal à anomalia. Leia a seção em SI ou g/cm³ conforme a propriedade. Em **Cor**, use limites comparáveis entre profundidades ou variantes, por exemplo simétricos em torno de zero para densidade com sinal.
3. Em **Dados**, ative **Mostrar observações e resíduos (CSV)** e escolha **Selecionar resíduo no mapa**. Escolha um ponto e compare observado, predito e resíduo em nT ou mGal. O resíduo é o observado menos o predito. Procure anomalias coerentes, faixas de linha e efeitos de borda e confira o suporte da aquisição.

![Seção vertical de uma inversão sintética de densidade no visualizador QGIS](../images/inversion-130-pt-section.png)

![Comparação dos dados para a mesma inversão de densidade](../images/inversion-130-pt-data.png)

Abra **Ver em 3D**, escolha uma representação e confirme **Ver em 3D** para abrir a cena 3D nativa do QGIS. Ajuste o limiar e inspecione o modelo com as estações ou com o traçado da seção. O limiar altera as células visíveis. Confira as feições importantes nas seções sem limiar.

![Cena 3D nativa do QGIS com o modelo de densidade de Carson Sink](../images/carson-visual-pt-06-scene.png)

Percorra os guias de [inversão escalar e vetorial em Lightning Creek](mvi_lightning_creek.md), [inversão magnética vetorial em Kemess](search_iii_kemess.md) e [gravidade e inversão de densidade em Carson Sink](carson_sink_gravity.md). Para execução em lote, consulte [Python e CLI](headless_python_cli.md).

[← Índice de fluxos](README.md) · [Manual](../../manuals/pt/README.md)

[Solução de problemas · A inversão ajusta pouco ou demais](troubleshooting.md#a-inversão-ajusta-pouco-ou-demais)
