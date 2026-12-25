# Criar uma grade de um canal

[English](../en/gridding.md) · [Español](../es/gridding.md) · [Português](../pt/gridding.md)

## Primeira grade

Partir de observações revisadas em um SRC projetado em metros. As etapas 2–4 comparam métodos alternativos; deve ser executado o adequado ao levantamento.

1. Selecionar um canal numérico e clicar em Gerar grade do canal selecionado…. Conferir o banco ativo e as unidades do canal antes de abrir o formulário.

   ![1. Criar uma grade de um canal](../images/pt-workspace.png)

2. Escolher Ponderação pela distância inversa (IDW) em Método de interpolação. Conferir SRC de saída projetado, Tamanho de célula (0 = automático), vizinhos, potência e um raio de busca finito.

   ![2. Criar uma grade de um canal](../images/pt-grid-idw.png)

3. Para testar curvatura mínima, selecionar Curvatura mínima (solver multinível). Configurar Tolerância (unidades do canal) e Máximo de iterações; conferir a convergência em Log após clicar em Executar.

   ![3. Criar uma grade de um canal](../images/pt-grid-curvature.png)

4. Com linhas aproximadamente paralelas, escolha **Interpolação bidirecional de linhas de voo** em **Método de interpolação**. O exemplo usa **Samples [EPSG:3031]**, **Canal** MagRTC e **Campo identificador de linha de voo** line_2. Em **Interpolação entre linhas**, escolha **Spline cúbica natural** e defina **Subdivisões de trabalho por célula de saída** como **4**. Deixe **Remover e repor uma tendência planar** desmarcado e defina a **distância de mascaramento** como **−1** (duas vezes o espaçamento). Use **Excluir linhas de controle** se o levantamento as incluir.

   ![4. Criar uma grade de um canal](../images/pt-grid-bidirectional.png)

5. Escolher um GeoTIFF de saída durável e clicar em Executar para o método selecionado. Conferir a nova camada em Camadas e compará-la com perfis, limites e áreas sem suporte.

   ![5. Criar uma grade de um canal](../images/grid-result-pt.png)

A imagem mostra magnetic_nt de synthetic_survey_points.csv em EPSG:32718. Foi aplicado IDW com célula de 100 m e raio de busca de 450 m.

## Escolher o interpolador conforme o suporte dos dados

Abra **Criar grade do canal** para um canal versionado ou **Interpolar pontos do levantamento** no Processing para uma camada de pontos. Defina explicitamente o SRC projetado de saída. Compare o intervalo amostral ao longo da linha com o espaçamento entre linhas ou estações antes de escolher o tamanho da célula. Uma célula menor refina a imagem sem acrescentar detalhe resolvido.

| Método | Quando usar | Parâmetros e verificações |
| --- | --- | --- |
| **IDW** | Pontos densos e bem distribuídos ou estações com suporte local definido. | Defina um raio de busca finito em metros e um limite de vizinhos. Verifique halos circulares nas amostras isoladas e NoData fora do raio. |
| **PCHIP bidirecional** | Linhas de voo aproximadamente paralelas e regulares, com amostragem mais densa ao longo da linha. | Atribua o campo de linha, exclua as linhas de controle e limite os saltos longitudinais e transversais. O PCHIP preserva a forma em cada direção. Verifique faixas e bordas. |
| **Mínima curvatura** | Superfícies suaves de campos potenciais, como anomalias Bouguer completas ou magnéticas. | Ajuste a tensão para limitar oscilações, a tolerância nas unidades do canal e o limite de iterações. Verifique a convergência no registro. Defina uma distância de máscara finita em metros para manter as lacunas sem suporte como NoData. |

![Formulário de mínima curvatura em Criar grade do canal](../images/gridding-130-pt-curvature.png)

## Filtrar ruído ao longo da linha antes da interpolação

Em **Trabalho conectado do levantamento**, adicione uma etapa de **Grade** e vincule os canais de linha e tempo numérico. Escolha **Hann** para um passa-baixas com pesos decrescentes nas extremidades, **Média móvel** para uma média local simples ou **Savitzky–Golay** para preservar a forma gradual de picos com ajuste quadrático. Defina a janela em amostras na frequência do canal a interpolar. O TerraWorkbench divide as sequências em mudanças de linha e em saltos de tempo ou distância conforme os limites configurados. Compare os perfis originais e filtrados perto de curvas, lacunas e anomalias estreitas. A filtragem ao longo da linha reduz o aliasing quando o intervalo da grade é superior ao de medição. [IAEA-TECDOC-1363 §§ 7.3–7.5](https://www-pub.iaea.org/mtcd/publications/pdf/te_1363_web.pdf#page=90)

## Construir um mapa ternário K–eTh–eU

1. Ative **Ternário radioelemental RGB** e vincule **Potássio** a K (%), **Tório** a eTh (ppm) e **Urânio** a eU (ppm) na mesma etapa de **Grade**. Use concentrações calibradas. O trabalho interpola os três canais em uma grade comum a partir das observações conjuntamente válidas.
2. Escolha IDW, PCHIP bidirecional ou mínima curvatura e confira os saltos ou a máscara. Vermelho representa K, verde eTh e azul eU. A banda alfa torna transparentes as células sem suporte.
3. Use **P2–P98** para um realce robusto, **equalização** para redistribuir o contraste de um produto ou **limites físicos fixos** para comparar campanhas na mesma escala. RGB codifica intensidades de visualização. Conserve as concentrações numéricas para análise quantitativa.
4. Abra **Ver histórico de processamento** no GeoTIFF. Confira as versões, unidades, SRC, interpolação, suavização e realce. O raster escalar carrega a unidade da banda. O histórico RGBA registra as unidades de concentração de origem e a procedência do processamento.

![Etapa de grade conectada com os três canais de concentração e filtro Hann](../images/gridding-130-pt-ternary.png)

![Resultado ternário K–eTh–eU do levantamento Hydraulic](../images/hydraulic-visual-pt-ternary-result.png)

Siga o [fluxo de radiometria](radiometry_workflow.md) ou [repita as receitas no terminal](headless_python_cli.md).

[← Índice de fluxos](README.md) · [Manual](../../manuals/pt/README.md)

[Solução de problemas · A grade fica cheia de vazios ou suave demais](troubleshooting.md#a-grade-fica-cheia-de-vazios-ou-suave-demais)
