# 7. Cruzamentos, nivelamento e interpolação

[English](../en/07_leveling_gridding.md) · [Español](../es/07_nivelacion_gridding.md) · [Português](../pt/07_nivelamento_interpolacao.md)

Quando a solicitação exceder o limite, use o tamanho de célula sugerido ou reduza a extensão. A janela de Processamento oferece **Continuar somente desta vez**. Para autorizar uma execução no formulário, no modelo ou em lote, ative **Permitir grades grandes de curvatura mínima** em Parâmetros avançados. Grades grandes podem exigir muito mais memória e tempo.

## Ordem de processamento

O nivelamento reduz diferenças entre linhas após correções temporais e de aquisição. A geração de grade estima um campo em uma malha; não resolve sozinha erros de lag, estação-base ou altura. Revisar primeiro geometria de linhas, qualidade de cruzamentos e conectividade.

Diferenças entre observações comparáveis em um cruzamento restringem correções relativas. Uma rede desconectada ou sem âncora não determina datum absoluto. Ajustes robustos constantes ou polinomiais reduzem a influência de alguns resíduos, mas grau e linhas aceitas continuam sendo escolhas do usuário. Registrar cruzamentos rejeitados, correções e resíduos por linha.

## Validação quantitativa da interpolação

Em um levantamento aéreo sintético com cinco milhões de observações em 100 linhas, a grade de 159.197 células a 25 m apresentou RMS de 0,000355 para a curvatura mínima com tensão 0,1 e de 0,000282 para a interpolação bidirecional PCHIP, em unidades do campo analítico. O cálculo levou 35,2 e 2,25 s, respectivamente, com picos de memória de processo de 412,5 e 389,7 MiB. O ensaio usou geometria regular e entradas em memória, com a exportação do raster fora da medição. O erro transversal ainda variou conforme a posição entre linhas.

O solver multinível tem um limite padrão de 500.000 nós de trabalho, incluindo margens. Uma extensão quadrada de 50 km a 25 m requer 4.020.025 nós. O programa informa o limite e sugere uma célula de pelo menos 71,5 m para essa extensão. Os resultados da comparação externa aguardam autorização para divulgação. [Briggs (1974)](https://doi.org/10.1190/1.1440410) · [Smith e Wessel (1990)](https://doi.org/10.1190/1.1442837)

## Escolher interpolador

| Método | Controles principais | Cuidado |
| --- | --- | --- |
| Vizinho mais próximo | Distribuição de pontos | Descontinuidades entre regiões |
| IDW | Potência, vizinhos, raio | Linhas densas podem dominar |
| TPS global | Suavidade e suporte completo | Custo de sistema denso |
| TPS local | Vizinhança e suavidade | Não equivale ao ajuste global |
| Mínima curvatura experimental | Malha, iterações e convergência | Conferir resíduos e limites; não supor equivalência proprietária |
| Sinc | Amostragem e suporte | Não recupera detalhe não adquirido |
| Krigagem ordinária | Variograma, vizinhos, efeito pepita | Justificar o modelo estatístico |
| Fontes equivalentes | Profundidade e damping | Problema físico regularizado, não interpolação neutra |

Células menores podem melhorar a apresentação sem aumentar resolução física. Fixar extensão, origem e célula antes de comparar produtos. Comparações numéricas precisam do mesmo lattice ou de reamostragem documentada.

## Interpolação de linhas de voo

Abra **Interpolar pontos do levantamento para GeoTIFF** no Processing. Selecione um canal numérico, um SRC projetado e, para o método bidirecional, o campo que identifica as linhas de produção. Exclua linhas de amarração, curvas e linhas de orientação incompatível. Com identificadores e tamanho automático, divide-se a mediana do espaçamento transversal por 4 ou 5. Sem identificadores, usa-se a densidade de pontos.

O método bidirecional interpola linearmente ao longo de cada perfil e depois entre perfis com interpolação linear ou cúbica PCHIP. A tendência opcional ajusta um plano, interpola os resíduos e repõe o plano. Os limites de lacuna ao longo e entre linhas evitam atravessar intervalos sem suporte. Para linhas oblíquas, a malha alinhada ao voo é reamostrada sobre os eixos do SRC.

A curvatura mínima com tensão usa restrições fora dos nós de Briggs, refinamento progressivo e condições naturais discretas nas bordas. Examine os metadados de convergência do GeoTIFF. Desative a média por célula para selecionar diretamente a observação mais próxima de cada nó em cada nível quando a amostragem ao longo da linha é densa.

Valores nulos e não finitos são excluídos. Indique um valor nulo numérico se o canal usa um código finito. Combine uma distância máxima com o polígono **survey_boundary** gerado pelo mapa do levantamento para atribuir NoData fora da cobertura. O polígono preserva ilhas e lacunas e é transformado para o SRC de saída. A distância é medida do centro da célula às observações válidas.

## Validação espacial

Reservar blocos ou linhas antes de selecionar parâmetros. Medir erro em pontos não utilizados e examinar sua localização; um RMS global pode ocultar extrapolação ruim nas bordas. Validação aleatória entre pontos próximos da mesma linha pode ser otimista.

Um variograma empírico depende de distância, bins, tendência, pares e anisotropia. Seu modelo não transforma a variância de krigagem em incerteza total de aquisição/interpretação. Fontes equivalentes precisam de separação dos receptores, unidades e superfície de previsão explícitas.

## Micronivelamento

Aplicar depois das correções principais e do nivelamento de cruzamentos, para tratar corrugação direcional residual. Comparar a correção retirada com amplitude e orientação de estruturas reais. Mudar azimute, corte ou máscara pode alterar sinal geológico, especialmente paralelo ao voo.

Preservar separadamente correções por linha, superfície aplicada e produto final. Aparência mais suave não basta como critério de aceitação.

Detalhes: [interpolação](../../reference/methods/interpolation_methods.md), [pipeline básico](../../guides/technical/basic_processing_migration.md), [fontes equivalentes e métodos](../../reference/methods/core_implementation_scope.md) e [extensões geoestatísticas](../../validation/reports/2d_extensions.md).

Em um levantamento sintético com espaçamento de 200 m entre linhas e células de 25 m, o par 750 × 2 500 m reduziu o RMS das faixas em 90,0% e preservou de 91,7% a 98,4% do pico verdadeiro dos alvos compactos de 300 a 1 200 m. O lineamento a 4° da direção do voo reteve 76,3% do pico. Os antigos valores fixos de 100 × 1 000 m reduziram as faixas em apenas 0,2% nesse espaçamento. Um alvo de 150 m entre linhas de voo chegou à grade de apoio com 34,2% do pico verdadeiro, o que evidencia o efeito da amostragem transversal.

O trabalho conectado sugere 3,75 vezes o espaçamento medido entre linhas de produção na transversal e 12,5 vezes na longitudinal. Arredonda aos 50 m mais próximos, com mínimo de 50 m. Sem espaçamento medido, sugere 750 m na transversal e 2 500 m na longitudinal. Confira esses valores iniciais com a geometria do levantamento e a componente removida.

## Implementação relacionada

[line_processing](../../../terraworkbench_core/line_processing.py), [gridding_methods](../../../terraworkbench_core/gridding_methods.py), [survey_processing](../../../terraworkbench_core/survey_processing.py), [survey_grid_pipeline](../../../terraworkbench_core/survey_grid_pipeline.py), [equivalent_sources](../../../terraworkbench_core/equivalent_sources.py), [geostatistics](../../../terraworkbench_core/geostatistics.py)

## Peso entre linhas de voo adjacentes

Em um trabalho magnético conectado, abre-se a etapa de nivelamento por cruzamentos após aceitar a máscara de linhas de controle em **Controles, lag e rumo**. Define-se o peso das diferenças de ajuste entre linhas adjacentes sobrepostas. Zero mantém o ajuste histórico. Um peso positivo penaliza saltos entre as correções estimadas. Conferem-se os resíduos dos cruzamentos aceitos e as correções por linha antes da publicação.

![Formulário de nivelamento conectado com peso zero e máscara de controles revisados pendente.](../assets/pt/release120-level.png)

## Interpolação com gradiente transversal medido

Seleciona-se a interpolação bidirecional de linhas de voo e **Gradiente transversal medido (mistura de 25%)**. Escolhe-se um canal numérico em nT/m, como **transgrad** em Search Phase III. O algoritmo alinha o sinal do gradiente ao campo interpolado. Onde há medições, 25% da inclinação transversal vêm do gradiente medido e 75% de PCHIP. Na falta de uma medição, usa-se a inclinação PCHIP. Sem um canal de gradiente, pode-se escolher PCHIP diretamente. Excluem-se as linhas de controle e ajustam-se as distâncias de máscara e lacuna ao levantamento.

![Formulário de interpolação bidirecional para pontos de Kemess, com mag_rmi, transgrad medido, célula de 50 m e exclusão de linhas de controle.](../../guides/images/kemess-pt-transgrad.png)

![Grade de Kemess no mapa do QGIS, com célula de 50 m e gradiente transversal medido.](../assets/shared/release120-gridding-map.png)

---

[Índice](README.md) · [Anterior](06_perfis_qc.md) · [Próximo](08_filtros_espaciais.md)

Gerar grade do canal selecionado abre um formulário cujos parâmetros mudam conforme o método, com SRC projetado, célula automática visível e exclusão de linhas de controle; Avançado abre o Processing completo.


## Histórico de processamento e privacidade

Abra TerraWorkbench → Ver histórico de processamento no menu da camada. O histórico também está disponível em Bancos de levantamentos, Fluxo de trabalho TerraWorkbench e no visualizador de inversão. Selecione uma etapa para ver os rótulos, as opções e as unidades dos parâmetros, junto com os avisos e o registro local. O resumo copiado, o relatório exportado e Propriedades da camada → Informação no QGIS também mostram parâmetros legíveis. Marque **Mostrar nomes internos** para consultar os identificadores e valores registrados no visualizador, no resumo e no relatório. O JSON exportado sempre conserva os identificadores e valores registrados.

![Histórico de processamento com os parâmetros legíveis do TDR](../assets/pt/processing-history.png)

**Carregar como receita** adiciona os filtros compatíveis em série à pilha na ordem registrada. Selecione um raster de entrada ou use o raster de origem se ele ainda estiver carregado no projeto. Revise os avisos sobre filtros indisponíveis ou etapas que a pilha não consegue executar. O botão fica desativado quando o histórico não contém filtros.

Os GeoTIFFs conservam o histórico quando são copiados. Guarde o arquivo .provenance.json junto à grade ao passar por programas que possam eliminar metadados. Você pode copiar o resumo ou exportar JSON, Markdown e texto.

Por padrão, o histórico portátil guarda nomes de arquivos e caminhos relativos ao banco. Nas configurações de processamento é possível habilitar caminhos completos para novas saídas. Os registros locais podem conter caminhos completos. Eles ficam na pasta logs do banco e podem ser limpos nas configurações.
