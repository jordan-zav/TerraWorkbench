# 30. Profundidade de fontes e layouts de campanha

[English](../en/30_map_interpretation.md) · [Español](../es/30_interpretacion_mapas.md) · [Português](../pt/30_interpretacao_mapas.md)

## Estimar profundidades

Abra Processamento → TerraWorkbench → Interpretação de profundidades. Escolher **Profundidade de fontes por Euler**, **Profundidade de fontes por Werner** ou **Profundidade de fontes por SPI de perfis**. Selecione uma banda de ráster local ou um campo numérico de uma malha pontual completa e equidistante. Para pontos dispersos, informe tamanho de célula e raio IDW positivos em metros. A receita registra as células sem suporte. Use **Interpolar pontos do levantamento para GeoTIFF** se precisar examinar a cobertura antes de interpretar. Recorte à área com suporte antes de executar Euler ou SPI com FFT. Informe a cota do plano de observação em metros no datum vertical do levantamento.

Euler usa um índice estrutural e uma janela móvel quadrada. Werner usa uma janela de perfil e um modelo de lâmina fina. Escolha a direção transversal ao rumo para Werner e SPI. SPI utiliza o modelo selecionado de contato, lâmina fina ou cilindro. Confira os limiares e as contagens de rejeição no catálogo vetorial e no log do Processamento. A profundidade é positiva abaixo do plano de observação. Z cresce para cima. As hipóteses do modelo, a interpolação e as bordas da FFT podem enviesar as estimativas.

![Formulário de Euler](../assets/pt/release120-euler.png)

## Criar um layout editável

Abra Processamento → TerraWorkbench → Layouts de campanha → Criar layout de campanha. Escolha um modelo, liste as sobreposições antes da camada que define a extensão e informe os créditos, a licença e o histórico de processamento. Para controle de qualidade, use camadas de indicadores ou resíduos com simbologia. Para interpretação, sobreponha o catálogo de profundidades à grade de anomalia. Para um relatório de inversão, selecione inversion_summary.json e use uma seção horizontal ou mapa de diagnóstico. Compare RMS normalizado, iterações concluídas e desajuste. O ajuste por si só não estabelece a recuperação geológica.

Revise a legenda, o norte da grade, as coordenadas e os textos em Projeto → Layouts. Edite os itens ali e salve o projeto no QGIS. Use Exportar pacote de layout quando quiser um PNG ou PDF e o manifesto com soma de verificação. Escolha uma pasta nova. O pacote contém o documento renderizado e o manifesto. Guarde o projeto e as camadas de origem para continuar a edição.

![Mapa de grade](../assets/pt/campaign_grid.png)

![Mapa de controle de qualidade](../assets/pt/campaign_qc.png)

A imagem QC mostra a camada real de indicadores e sua legenda da revisão de aquisição. A atribuição BAS / UK Polar Data Centre permanece no capítulo 04. Substitui a ilustração anterior de anomalia; um layout salvo pode incorporar esta camada com seu estilo.

![Mapa de interpretação](../assets/pt/campaign_interpretation.png)

![Relatório de inversão](../assets/pt/campaign_inversion.png)

[Sumário](README.md) · [Anterior](29_visualizador_inversoes.md)
