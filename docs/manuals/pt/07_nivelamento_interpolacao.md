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

O método bidirecional interpola linearmente ao longo de cada perfil. As novas execuções bidirecionais usam por padrão a cúbica natural entre perfis, com quatro intervalos de trabalho por célula de saída e reamostragem cúbica para os eixos do SRC. Une trechos de voo quase colineares e aplica os limites de lacunas e cobertura. Para reproduzir a configuração histórica, escolha linear ou PCHIP com uma subdivisão. Use o azimute estimado ou informe um azimute medido a partir do norte da grade. A tendência opcional ajusta um plano, interpola os resíduos e repõe o plano.

Na CLI do núcleo, execute grid com uma receita JSON contendo coordinates, values, line_ids, x_axis e y_axis para interpolação bidirecional. As opções incluem cross_method, working_factor, line_azimuth e distâncias de suporte. Use cell_size na receita existente de curvatura mínima.

A curvatura mínima com tensão usa restrições fora dos nós de Briggs, refinamento progressivo e condições naturais discretas nas bordas. Examine os metadados de convergência do GeoTIFF. Desative a média por célula para selecionar diretamente a observação mais próxima de cada nó em cada nível quando a amostragem ao longo da linha é densa.

Valores nulos e não finitos são excluídos. Indique um valor nulo numérico se o canal usa um código finito. Combine uma distância máxima com o polígono **survey_boundary** gerado pelo mapa do levantamento para atribuir NoData fora da cobertura. O polígono preserva ilhas e lacunas e é transformado para o SRC de saída. A distância é medida do centro da célula às observações válidas.

## Validação espacial

Reservar blocos ou linhas antes de selecionar parâmetros. Medir erro em pontos não utilizados e examinar sua localização; um RMS global pode ocultar extrapolação ruim nas bordas. Validação aleatória entre pontos próximos da mesma linha pode ser otimista.

Um variograma empírico depende de distância, bins, tendência, pares e anisotropia. Seu modelo não transforma a variância de krigagem em incerteza total de aquisição/interpretação. Fontes equivalentes precisam de separação dos receptores, unidades e superfície de previsão explícitas.

## Micronivelamento

Aplicar depois das correções principais e do nivelamento de cruzamentos, para tratar corrugação direcional residual. Comparar a correção retirada com amplitude e orientação de estruturas reais. Mudar azimute, corte ou máscara pode alterar sinal geológico, especialmente paralelo ao voo.

No trabalho conectado, revise a correção máxima em unidades do campo e a largura gaussiana à meia altura da suavização ao longo de cada linha. O limite automático usa o percentil 75 do valor absoluto das medianas de corrugação por linha, limitado pelo RMS dos cruzamentos aceitos quando disponível. A largura proposta é o dobro do espaçamento entre linhas, ou 500 m quando o espaçamento é desconhecido. A ferramenta de raster usa o percentil 75 da corrugação absoluta do raster e aceita um RMS de cruzamentos opcional. Confira o percentual limitado antes da suavização, a energia quadrática média removida em unidades do campo ao quadrado e o aviso quando o pico excede o RMS dos cruzamentos.

Comece com o limite automático, indicado por −1, e revise o Ângulo Tilt e o relevo sombreado com dois azimutes de iluminação. Se restarem faixas paralelas aos voos, aumente o limite para 1,5 vez o valor automático, mostrado nos resultados da etapa. Um limite em unidades do campo não se transfere de um levantamento para outro. O automático é de 3,92 nT em [Kemess](../../guides/pt/search_iii_kemess.md), onde os cruzamentos fecham em 7,7 nT, e de 0,01 nT em [Altiplano](../../guides/pt/altiplano_low_latitude.md), onde fecham em 0,2 nT. Um limite de 6 nT melhora o primeiro mapa e remove anomalias reais do segundo. Compare linhas de controle reservadas antes e depois da mudança.

Preservar separadamente correções por linha, superfície aplicada e produto final. Aparência mais suave não basta como critério de aceitação.

Detalhes: [interpolação](../../reference/methods/interpolation_methods.md), [pipeline básico](../../guides/technical/basic_processing_migration.md), [fontes equivalentes e métodos](../../reference/methods/core_implementation_scope.md) e [extensões geoestatísticas](../../validation/reports/2d_extensions.md).

Em um levantamento sintético com espaçamento de 200 m entre linhas e células de 25 m, o par 750 × 2 500 m reduziu o RMS das faixas em 90,0% e preservou de 91,7% a 98,4% do pico verdadeiro dos alvos compactos de 300 a 1 200 m. O lineamento a 4° da direção do voo reteve 76,3% do pico. Os antigos valores fixos de 100 × 1 000 m reduziram as faixas em apenas 0,2% nesse espaçamento. Um alvo de 150 m entre linhas de voo chegou à grade de apoio com 34,2% do pico verdadeiro, o que evidencia o efeito da amostragem transversal.

O trabalho conectado sugere 3,75 vezes o espaçamento medido entre linhas de produção na transversal e 12,5 vezes na longitudinal. Arredonda aos 50 m mais próximos, com mínimo de 50 m. Sem espaçamento medido, sugere 750 m na transversal e 2 500 m na longitudinal. Confira esses valores iniciais com a geometria do levantamento e a componente removida.

![Micronivelamento direcional com correção máxima de 6 nT e suavização longitudinal.](../../guides/images/kemess-visual-pt-06-micro.png)

## Implementação relacionada

[line_processing](../../../terraworkbench_core/line_processing.py), [gridding_methods](../../../terraworkbench_core/gridding_methods.py), [survey_processing](../../../terraworkbench_core/survey_processing.py), [survey_grid_pipeline](../../../terraworkbench_core/survey_grid_pipeline.py), [equivalent_sources](../../../terraworkbench_core/equivalent_sources.py), [geostatistics](../../../terraworkbench_core/geostatistics.py)

## Nivelamento conectado por cruzamentos

Em um trabalho magnético conectado, aceita-se a máscara de controles em **Controles, lag e rumo** e abre-se Nivelar com controles aceitos. **Constante por linha** permanece como padrão. Um peso de vizinhança positivo penaliza os saltos entre linhas de voo sobrepostas.

Em **Variável ao longo da linha**, indica-se a altitude de observação em metros com datum vertical comum e coordenadas projetadas em metros. O ajuste estima constantes para voos e controles e um termo local nas linhas de voo. A incerteza combina em quadratura 2 nT de ruído de base, 3 m de erro de posição vezes o gradiente local e 0,5 nT/m vezes a diferença de altitude. Um cruzamento é classificado como confiável até 6 nT. A ponderação de Huber limita resíduos grandes. A correlação exponencial mantém a correção local contínua entre o primeiro e o último cruzamento confiável. A correção é interpolada em nós e retorna à constante a 1 km de cada extremidade.

A decisão usa a mediana de todos os controles reservados. Um erro restrito a um setor cruza poucos controles e pode ficar sem correção mesmo sendo real. Convém examinar as zonas calmas com luz transversal às linhas e comparar os sentidos de voo nesse setor.

A validação aninhada reserva controles completos e compara a mediana absoluta dos desajustes centrados nos cruzamentos confiáveis. A constante ponderada é mantida se o ganho mediano pareado for de até 0,05 nT, ficar dentro da variação estimada entre partições ou se menos de quatro controles forem avaliados. Revisam-se quantos controles melhoram, o ganho mediano, a variação entre partições, as incertezas, a correção máxima e o canal de correção por ponto. Consulte [Kemess](../../guides/pt/search_iii_kemess.md).

![Ajuste robusto de constantes e opção de nivelamento magnético variável ponderado pela incerteza e validado com controles completos.](../../guides/images/kemess-visual-pt-05-level.png)

## Interpolação com gradiente transversal medido

Selecione **Cúbica natural com gradiente transversal medido (mistura de 25%)** e um canal numérico em nT/m, como **transgrad**. O algoritmo alinha o sinal ao campo interpolado. Em cada nó medido, o gradiente observado fornece 25% da inclinação e a cúbica natural fornece o restante. Se a medição estiver ausente, usa-se a inclinação da cúbica natural. A opção anterior de gradiente PCHIP está disponível para reproduzir receitas.

![Formulário cúbico natural com quatro subdivisões e azimute de voo de 55°.](../../guides/images/kemess-visual-pt-07-grid.png)

![Modo opcional com gradiente transversal medido.](../../guides/images/kemess-visual-pt-07-grid-gradient.png)

![Grade cúbica natural de 50 m do residual de voo micronivelado no QGIS.](../../guides/images/kemess-visual-pt-07-grid-result.png)

---

[Índice](README.md) · [Anterior](06_perfis_qc.md) · [Próximo](08_filtros_espaciais.md)

Gerar grade do canal selecionado abre um formulário cujos parâmetros mudam conforme o método, com SRC projetado, célula automática visível e exclusão de linhas de controle; Avançado abre o Processing completo.


## Como distinguir artefatos

| Artefato | Aspecto e verificação | O que evitar |
|---|---|---|
| Erro de nivelamento | Faixas contínuas ao longo de toda a linha, mais visíveis em áreas tranquilas. Comparar perfis vizinhos, resíduos de cruzamento e sentidos de voo por setor. | Forçar o ajuste de linhas para fechar cruzamentos afetados pelo gradiente ou pela altura. |
| Contas | Uma por linha sobre anomalias fortes e oblíquas. Comparar com os perfis originais e repetir com outro interpolador transversal. | Usar micronivelamento para ocultar um efeito da interpolação. |
| Textura de ruído no Ângulo Tilt | Textura onde a Amplitude do gradiente total (TGA) é baixa. Comparar com a TGA e com a escala de ruído declarada. | Interpretar contornos de baixo gradiente como contatos sem conferir o campo. |
| Pente de células | Padrão alinhado à grade que segue uma borda ou aparece após a transformada. Comparar o campo e o produto com outra extensão ou margem. | Confundir a periodicidade da célula com o espaçamento entre linhas de voo. |

Consultar os tutoriais do [Altiplano](../../guides/pt/altiplano_low_latitude.md) e de [Kemess](../../guides/pt/search_iii_kemess.md).

### Medidas para revisão

Abrir **Controle de qualidade** no trabalho conectado ou na cadeia guiada. O mesmo formulário está em **MDE do levantamento e controle Copernicus**. Os avisos são opcionais. Os dados de entrada e os produtos numéricos da receita são preservados.

1. **Espaçamento e altura.** Selecionar as linhas de voo e confirmar que o radar ou laser mede altura sobre o terreno. Em cada estação usa-se o maior espaçamento transversal disponível até uma linha vizinha com sobreposição. Os limites das zonas de espaçamento são indicados em metros. A alternativa subtrai a elevação da altitude na mesma referência vertical e indica a altura como estimada. Reid usa altura sobre as fontes magnéticas, com razões de até 2 para campo total e até 1 para gradientes. [Reid (1980), tabela 2](https://doi.org/10.1190/1.1441102).
2. **Cruzamentos.** Revisar o gradiente local e a diferença de altura na mesma referência vertical. A revisão orientativa marca cada medida acima de Q3 + 1,5 amplitudes interquartis, com pelo menos oito cruzamentos válidos para essa medida. A incerteza usa o modelo do nivelamento variável. Os cruzamentos e as decisões de nivelamento são preservados.
3. **Micronivelamento.** Comparar o RMS da correção com o RMS dos cruzamentos e a amplitude P95–P05 do campo. O critério orientativo de correção desprezível é até 10% do RMS dos cruzamentos e até 1% da amplitude. No Altiplano, foram documentados 0,013 nT frente a 0,196 nT. O limite automático foi testado em dois levantamentos.
4. **Ângulo Tilt.** Solicitar o raster opcional de revisão. O valor 1 marca as células onde a TGA é igual ou inferior à escala de ruído selecionada. Como proposta orientativa, usar o RMS dos cruzamentos dividido pela menor dimensão da célula. O Ângulo Tilt principal é preservado. No Desktop, informar noise_scale ou crossover_rms nos parâmetros do Ângulo Tilt para salvar um GeoTIFF separado.
5. **Datum horizontal.** Comparar a altitude barométrica menos o radar com o modelo de elevação. Revisar o deslocamento, a dispersão antes e depois, a incerteza orientativa e os ajustes por sentido de voo. A divisão por sentido ajuda a reconhecer o atraso do altímetro. As operações EPSG compatíveis são listadas para o datum proposto. Relevo plano e ajustes pouco determinados dão um resultado inconclusivo.
6. **Sentidos de voo.** Definir setores tranquilos, azimute e um ou mais canais em nT. A diferença é o sentido positivo (em direção ao azimute) menos o oposto. Usa-se a mediana das comparações com as duas linhas vizinhas que voam no sentido oposto. O formulário exige 600 m de sobreposição, amostra a cada 25 m e informa a incerteza orientativa e o número de linhas centrais usadas e disponíveis. O limite de gradiente é opcional. Convém começar sem ele, pois uma inclinação regional suave pode superar um limite estrito e ocultar uma diferença real. No sudoeste de Kemess a diferença é de −6,0 ± 1,1 nT com 22 linhas e de −3,3 ± 1,3 nT com as 6 que restam com um limite de 0,025 nT/m. Com menos de quatro trios ou um único sentido central, o teste é inconclusivo.

### Modelo de elevação

Um modelo digital do terreno (DTM) representa apenas o solo. Um modelo digital de superfície (DSM) inclui objetos acima dele. Na ordem de preferência, usar levantamento topográfico ou GNSS, DTM de LiDAR com pontos classificados como solo, DTM de fotogrametria de drone com pontos de controle e, como opção regional, Copernicus. A fotogrametria é confiável em terreno aberto e limitada sob vegetação densa, pois a câmera não vê o solo. Conferir data, datum horizontal e referência vertical do modelo local e declarar DTM ou DSM.

Copernicus GLO-30 é um DSM de aproximadamente 30 m. Inclui copas e edifícios e suaviza o relevo abrupto, por isso a altura livre estimada pode ser menor que a real. O produto especifica erro vertical absoluto abaixo de 4 m (LE90), uma especificação do produto que não caracteriza a altura sobre o solo local. A confirmação mostra a fonte e a área com margem de busca. Apenas os limites da área são enviados. É possível escolher um arquivo local ou prosseguir sem modelo de elevação. Radar ou laser confirmado fornece diretamente a razão de amostragem. [Especificações do Copernicus](https://dataspace.copernicus.eu/explore-data/data-collections/copernicus-contributing-missions/collections-description/COP-DEM).

## Histórico de processamento e privacidade

Abra TerraWorkbench → Ver histórico de processamento no menu da camada. O histórico também está disponível em Bancos de levantamentos, Fluxo de trabalho TerraWorkbench e no visualizador de inversão. Selecione uma etapa para ver os rótulos, as opções e as unidades dos parâmetros, junto com os avisos e o registro local. O resumo copiado, o relatório exportado e Propriedades da camada → Informação no QGIS também mostram parâmetros legíveis. Marque **Mostrar nomes internos** para consultar os identificadores e valores registrados no visualizador, no resumo e no relatório. O JSON exportado sempre conserva os identificadores e valores registrados.

![Histórico de processamento com os parâmetros legíveis do ângulo Tilt](../assets/pt/processing-history.png)

**Carregar como receita** adiciona os filtros compatíveis em série à pilha na ordem registrada. Selecione um raster de entrada ou use o raster de origem se ele ainda estiver carregado no projeto. Revise os avisos sobre filtros indisponíveis ou etapas que a pilha não consegue executar. O botão fica desativado quando o histórico não contém filtros.

Os GeoTIFFs conservam o histórico quando são copiados. Guarde o arquivo .provenance.json junto à grade ao passar por programas que possam eliminar metadados. Você pode copiar o resumo ou exportar JSON, Markdown e texto.

Por padrão, o histórico portátil guarda nomes de arquivos e caminhos relativos ao banco. Nas configurações de processamento é possível habilitar caminhos completos para novas saídas. Os registros locais podem conter caminhos completos. Eles ficam na pasta logs do banco e podem ser limpos nas configurações.

### Verificações da grade

Em **Controle de qualidade**, escolha a verificação. Pode-se indicar onde salvar os resultados.

- **Vista de revisão da grade.** Selecione um raster e o banco do levantamento ou a camada de linhas do formulário. Escolha o canal de linha, revise o azimute proposto e ative os traçados se necessário. A iluminação transversal destaca faixas paralelas às linhas de voo. Os dois relevos usam o mesmo exagero, obtido da mediana do gradiente do campo. Em **Realce do relevo**, Áreas calmas destaca faixas fracas e Anomalias fortes preserva o detalhe onde a amplitude é alta.
- **Comparar duas grades.** Selecione dois rasters com o mesmo SRC e unidade. Revise a malha proposta a partir da interseção e da célula maior. Indique um limiar ou use o erro mediano ou o RMS da última verificação de linhas da sessão. Poucas anomalias fortes podem elevar o RMS; nesse caso o erro mediano descreve melhor a maior parte do levantamento. Com limiar zero, gera-se apenas o mapa de diferença. A discordância marca onde a diferença absoluta supera o limiar. A diferença não diz qual das duas grades está correta.
- **Retirar linhas completas.** Selecione o banco e os canais. Use os controles aceitos ou retire uma a cada N linhas de produção para testar um espaçamento maior. Use as configurações de um raster de referência ou do formulário de interpolação. Revise a célula, a extensão e o passo do gradiente. Pode-se comparar com um segundo interpolador na mesma área e com os mesmos limites de distância. Com linhas de controle, o erro soma a interpolação, o nivelamento e as diferenças de altura de voo. Com linhas de produção, cada linha retirada duplica o espaçamento local; por isso os limites de distância são duplicados e o erro supera o da grade final.

![Vista de revisão da grade no QGIS.](../assets/pt/grid-check-review.png)

Nas duas verificações numéricas, selecione uma camada de polígonos e seu campo de nome para obter estatísticas por setor. São apresentados o erro mediano absoluto, o RMS, o viés e a cobertura. Os mapas são carregados no projeto. Se a verificação orientar a escolha das configurações, reserve linhas independentes para avaliar essa escolha.

Em **Avançado**, importe uma receita ou exporte uma para repeti-la com terraworkbench survey-advice, indicando a verificação e o NPZ gerado quando aplicável.
