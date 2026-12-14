# 30. Profundidade de fontes e layouts de campanha

[English](../en/30_map_interpretation.md) · [Español](../es/30_interpretacion_mapas.md) · [Português](../pt/30_interpretacao_mapas.md)

## Estimar profundidades

Na Caixa de Ferramentas de Processamento, em **TerraWorkbench → Interpretação de profundidades**, estão disponíveis **Profundidade de fontes por Euler**, **Profundidade de fontes por Werner** ou **Profundidade de fontes por SPI de perfis**. Selecione uma banda de raster local ou um campo numérico de uma malha pontual completa e equidistante. Para pontos dispersos, informe tamanho de célula e raio IDW positivos em metros. A receita registra as células sem suporte. Use **Interpolar pontos do levantamento para GeoTIFF** se precisar examinar a cobertura antes de interpretar. Recorte à área com suporte antes de executar Euler ou SPI com FFT. Informe a cota do plano de observação em metros no datum vertical do levantamento.

Euler usa um índice estrutural e uma janela móvel quadrada. Werner usa uma janela de perfil e um modelo de lâmina fina. Escolha a direção transversal ao rumo para Werner e SPI. SPI utiliza o modelo selecionado de contato, lâmina fina ou cilindro. Confira os limiares e as contagens de rejeição no catálogo vetorial e no log do Processamento. A profundidade é positiva abaixo do plano de observação. Z cresce para cima. As hipóteses do modelo, a interpolação e as bordas da FFT podem enviesar as estimativas.

![Formulário de Euler](../assets/pt/release120-euler.png)

## Layouts editáveis e pranchas raster

### Criar um layout editável

Abra Processamento → TerraWorkbench → Layouts de campanha → Criar layout de campanha. Escolha um modelo, liste as sobreposições antes da camada que define a extensão e informe os créditos, a licença e o histórico de processamento. Para controle de qualidade, use camadas de indicadores ou resíduos com simbologia. Para interpretação, sobreponha o catálogo de profundidades à grade de anomalia. Para um relatório de inversão, selecione inversion_summary.json e use uma seção horizontal ou mapa de diagnóstico. Compare RMS normalizado, iterações concluídas e desajuste. O ajuste por si só não estabelece a recuperação geológica.

Revise a legenda, o norte de quadrícula, as coordenadas e os textos em Projeto → Layouts. Edite os itens ali e salve o projeto no QGIS. Use Exportar pacote de layout quando quiser um PNG ou PDF e o manifesto com soma de verificação. Escolha uma pasta nova. O pacote contém o documento renderizado e o manifesto. Guarde o projeto e as camadas de origem para continuar a edição.

![Mapa de grade](../assets/pt/campaign_grid.png)

![Mapa de controle de qualidade](../assets/pt/campaign_qc.png)

O mapa de controle de qualidade mostra a camada de indicadores da revisão de aquisição e sua legenda. A fonte está indicada no [capítulo de importação](04_importacao.md).

![Mapa de interpretação](../assets/pt/campaign_interpretation.png)

![Relatório de inversão](../assets/pt/campaign_inversion.png)

### Exportar uma prancha geofísica

Na Caixa de Ferramentas de Processamento, **TerraWorkbench → Layouts de campanha** reúne **Exportar prancha geofísica** e **Exportar magnetograma**. Esses algoritmos geram diretamente um PNG, PDF ou SVG a partir de uma banda de um raster regular sem rotação. A banda 1 e a orientação **Automática** são os padrões. **Paisagem** e **Retrato** fixam a orientação. O título personalizado é opcional, e os rótulos gerados seguem o idioma do TerraWorkbench.

Em um SRC projetado verificável, o diagrama mostra o norte verdadeiro e o norte de quadrícula no centro do mapa. Para incluir o norte magnético, informa-se a data completa de aquisição para o IGRF ou a declinação manual em graus, positiva a leste. O padrão **auto** busca a data nos metadados de aquisição do raster e nos arquivos XML auxiliares. A declinação manual tem precedência e admite uma variação anual com sinal em graus por ano.

O estilo automático deriva do nome do arquivo de origem. A unidade registrada na banda tem prioridade. Bouguer e a anomalia isostática residual usam **blue_white_red** em mGal. A segunda usa limites simétricos em torno de zero por padrão. Os [parâmetros de exportação em Python e na CLI](../../guides/pt/headless_python_cli.md#nortes-geodésicos-e-opções-de-prancha) detalham as prioridades dos filtros e os valores padrão.

[Sumário](README.md) · [Anterior](29_visualizador_inversoes.md)
