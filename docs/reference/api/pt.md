# Referência de API

[English](en.md) · [Español](es.md) · [Português](pt.md)

[Índice do manual](../../manuals/pt/README.md)

[Assinaturas, operações e docstrings em inglês](en.md)

Notas editoriais baseadas na implementação.

[API / CLI](../../manuals/pt/25_api_fluxos.md#package-api)

## _calibration

[_calibration](en.md#_calibration)

**integer_budget**

Valida orçamento inteiro com mínimo explícito. O chamador identifica células, interações ou amostras; não estima a RAM total.

## basic_processing

[basic_processing](en.md#basic_processing)

**ThinPlateGridder.__init__**

Prepara TPS com coordenadas, valores, suavização e suporte global ou por vizinhos. Conferir geometria e custo; defaults não escolhem escala geológica.

## channel_filters

[channel_filters](en.md#channel_filters)

**ChannelFilterOptions**

Configuração de filtro 1D: método, domínio, eixo, grupos, sensor, continuidade, janela, cortes e orçamentos. Campos/defaults são listados; validate verifica compatibilidade.

**ChannelFilterOptions.validate**

Verifica método/domínio, eixo temporal/espacial obrigatório, janela ímpar, limiares, cortes, uniformidade e limite por trecho. Rejeita receitas incompatíveis.

**ChannelFilterOptions.to_dict**

Serializa campos em dicionário. Preserva ajustes da receita, sem executar filtragem ou inferir metadados de aquisição.

## classic_style

[classic_style](en.md#classic_style)

**classic_fft_size**

Helper de compatibilidade que escolhe família de tamanhos FFT implementada. Comparações históricas têm intervalo limitado; o nome não demonstra equivalência geral de motores.

**prepare_independent**

Prepara grade por tratamento biharmônico e expansão explícita com limite de incógnitas. Exige scikit-image; preparação difere da filtragem posterior.

**central_valid**

Calcula diferença central em eixo/espaçamento explícitos usando vizinhos finitos. Bordas sem suporte ficam ausentes, sem inventar derivada unilateral.

## geodesy_diagram

[geodesy_diagram](en.md#geodesy_diagram)

**NorthDirections.grid_to_magnetic_deg**

Ângulo com sinal do norte de quadrícula ao norte magnético em graus, quando ambas as direções estão disponíveis.

## geophysical_presets

[geophysical_presets](en.md#geophysical_presets)

**GeophysicalPreset**

Valores padrão de visualização de um produto geofísico, como paleta, unidade e critério de limites de cor.

**normalize_product_id**

Normaliza um identificador de produto para buscá-lo no catálogo de predefinições.

## grid_tools

[grid_tools](en.md#grid_tools)

**directional_filter**

Aplica notch direcional em grade 2D com preenchimento nearest, padding refletido e restauração do suporte original. Retorna grade e diagnóstico da diferença retirada; respeitar convenção de ângulos/linhas.

**mosaic_files**

Lê de dois a 32 raster distintos, monobanda e norte-acima, com SRC métrico, resolução e unidades compatíveis, para preparar o mosaico. Exige rasterio; não converte unidades físicas.

**wavelet_settings**

Valida forma, célula, direção de corrugação nos eixos da grade, família wavelet, níveis, intensidade e padding. Níveis são escalas numéricas, não camadas geológicas inferidas.

## gridding_methods

[gridding_methods](en.md#gridding_methods)

**MinimumCurvatureGridder.__init__**

Prepara observações e controles da mínima curvatura experimental: suporte, desamostragem, tolerâncias, tensão, fronteiras e solver. Células pequenas e limites de iteração não garantem resolução ou convergência.

**SincGridder.__init__**

Prepara interpolação sinc com coordenadas, valores e espaçamento explícitos. Raio, blanking e fallback definem suporte das consultas; revisar a hipótese de amostragem.

**SincGridder.evaluate**

Avalia consultas no interpolador sinc com suporte e cancelamento configurados. Não escolhe nova amostragem nem converte SRC.

**SincGridder.grid**

Avalia sinc nos eixos X/Y fornecidos, que definem lattice e tamanho. Aceita cancelamento e progresso.

## inversion

[inversion](en.md#inversion)

**InversionResult**

Contêiner de inversão potencial: malha, máscara ativa, modelo, previsão, tipo, histórico e diagnósticos. Unidades/flags dependem do tipo; não certifica convergência ou recuperação.

**JointInversionResult**

Contêiner conjunto com modelos/previsões dos dois conjuntos, geometria comum e diagnósticos. Examinar cada desajuste e critérios internos/externos.

## inversion_cartography

[inversion_cartography](en.md#inversion_cartography)

**AxisGraduation**

Geometria e valores das marcas de um eixo da caixa de referência 3D em coordenadas do modelo.

**DrapedSurface**

Triângulos coloridos do raster sobreposto ao terreno e curvas de nível opcionais, expressos nas coordenadas do modelo.

## inversion_sections

[inversion_sections](en.md#inversion_sections)

**VolumeSection.coordinates**

Converte as coordenadas da seção em XYZ físicos sobre o plano ou o traçado da cortina.

**VolumeSection.tiles**

Retorna os quatro cantos XYZ e o valor amostrado de cada célula com valor finito.

**VolumeSection.table**

Retorna a abscissa da seção, X, Y e Z físicos e o valor amostrado no centro de cada célula, incluindo NoData.

## inversion_workflows

[inversion_workflows](en.md#inversion_workflows)

**save_manifest**

Publica manifesto serializável na rota indicada com a lógica do módulo. Infraestrutura de procedência não calcula nem valida a física por si só.

## line_processing

[line_processing](en.md#line_processing)

**residual_statistics**

Resume diferenças de cruzamentos após correções por linha, com seleção keep opcional. Descreve os cruzamentos fornecidos, não erro absoluto do levantamento.

## magnetic_compensation

[magnetic_compensation](en.md#magnetic_compensation)

**calibrate_tolles_lawson**

Ajusta calibração Tolles–Lawson com canais magnético, vetoriais e temporal. Exige campo de referência e confirmação de baixo gradiente; conserva ridge e controles de lacunas.

**apply_tolles_lawson**

Aplica modelo Tolles–Lawson existente a canais compatíveis de campo/vetor/tempo. Revisar unidades temporais, lacunas e colunas antes de reutilizar.

**apply_vector_calibration**

Aplica calibração vetorial existente com modelo e ordem de componentes guardados. Não reajusta coeficientes nem corrige datum geográfico.

## magnetic_pipeline

[magnetic_pipeline](en.md#magnetic_pipeline)

**MagneticPipelineOptions**

Opções de produtos magnéticos e preparação. Campos descrevem a receita real, não parâmetros de aquisição inferidos automaticamente.

**MagneticPipelineOptions.validate**

Valida ajustes antes do cálculo. Validade sintática ainda exige unidades, direções e observações físicas adequadas.

## multisensor_fusion

[multisensor_fusion](en.md#multisensor_fusion)

**stack_layers**

Empilha raster 2D de mesma forma e constrói suporte finito comum. Retorna valores/máscara; exige sobreposição suficiente e não registra ou reprojeta camadas.

**rgb_composite**

Combina três camadas em RGB adimensional de visualização. Retorna limites explícitos ou percentis do suporte comum; RGB não conserva unidades físicas.

**pca_fusion**

Recorta percentis, centra/padroniza variáveis de suporte comum e decompõe covariância. Registra escalas e cargas com sinal determinista; componentes não são classes geológicas.

**anomaly_coincidence**

Calcula coincidência com limiar percentil declarado em camadas compatíveis. Contagens/produtos não são probabilidades de objeto nem classes de material.

## multisensor_project

[multisensor_project](en.md#multisensor_project)

**vector_operations**

Prepara operações vetoriais com arquivo, SRC objetivo, limites e contexto de grades opcional. Conferir transformação/suporte em geopandas/PROJ; reprojeção horizontal não transforma alturas.

## operation_jobs

[operation_jobs](en.md#operation_jobs)

**parse_job_parameters**

Decodifica JSON e resolve referências a arrays carregados. Rejeita estruturas ambíguas/não permitidas; não avalia Python nem executa cálculo científico.

## paired_flights

[paired_flights](en.md#paired_flights)

**PairOptions**

Hipóteses/limiares de pares: altura, intervalo de separação, distância aos pontos e saída. O usuário fornece aquisição; não inclui ajustes de local privado.

**PairResult**

Contêiner de saída/suporte dos pares de alturas. Inspecionar campos/máscaras de cobertura, separação aceita e pseudogradiente, não apenas array final.

## profile_distance

[profile_distance](en.md#profile_distance)

**along_profile_distance**

Distância horizontal acumulada em ordem de aquisição, em metros. SRC geográfico usa geodésia; linear converte unidades. Não conecta pares inválidos; separar linhas antes da chamada.

## spectral

[spectral](en.md#spectral)

**butterworth_lowpass**

Constrói ganho radial passa-baixas com número de onda angular, comprimento de corte e ordem. Retorna transferência, não grade filtrada; conferir unidades e aplicar via FFT.

**butterworth_highpass**

Constrói transferência passa-altas complementar. O corte segue comprimentos de onda do Core, não Hz de série temporal.

**butterworth_bandpass**

Combina cortes de onda longa/curta em banda Butterworth radial. Conferir ordem e ordenamento dos cortes; a banda muda escalas interpretadas.

**ideal_bandpass**

Constrói banda radial abrupta. Descontinuidade espectral pode gerar oscilações espaciais; ideal não significa sem artefatos.

**vertical_integration_transfer**

Retorna 1/k para modos radiais positivos e zero no DC. A integração não recupera média ausente nesses modos.

## spherical_mvi

[spherical_mvi](en.md#spherical_mvi)

**cartesian_from_spherical**

Converte parâmetros esféricos internos ao layout cartesiano. Não rotaciona SRC nem converte suscetibilidade efetiva em magnetização física.

**spherical_from_cartesian**

Converte componentes cartesianas em amplitude/ângulos internos. Em amplitude zero/polos, interpretar cartas e graus de liberdade com as salvaguardas do módulo.

**spherical_regularizer**

Constrói regularização de amplitude/ângulos para malha, máscara, referência e normas. Componente de baixo nível não deve ser trocado por regularização escalar ignorando unidades mistas.

**run_spherical_mvi**

Executa MVI esférica por etapas com orçamento cartesiano, amplitude máxima, normas angulares e IRLS explícitos. Consultar opções/diagnósticos; concluir etapas não prova direção geológica verdadeira.

## survey_correction_pipeline

[survey_correction_pipeline](en.md#survey_correction_pipeline)

**MagneticCorrectionOptions**

Receita de correção magnética e canais auxiliares. Validar tempos, unidades, grupos e suporte da base antes de reutilizar em outros dados.

**MagneticCorrectionOptions.validate**

Verifica ajustes e rejeita valores/combinações incompatíveis. Não certifica estação-base nem estima metadados ausentes.

## survey_grid_pipeline

[survey_grid_pipeline](en.md#survey_grid_pipeline)

**run_magnetic_grid_pipeline**

Coordena processamento de canais e publicação na grade modelo. Geometria, correção e opções são explícitas; preservar suporte, versões e cancelamento.

## survey_processing

[survey_processing](en.md#survey_processing)

**grid_survey**

Kernel de grade por tiles com core, halo, raio e callbacks fornecidos. Opções podem distinguir direções; não escolhe automaticamente SRC, resolução ou física.

## survey_recipes

[survey_recipes](en.md#survey_recipes)

**prepare_channel_step**

Prepara fórmula/filtro do nó de linhagem, verificando base/versões sem substituir entradas novas. Retorna plano de revisão, não execução.

## survey_store

[survey_store](en.md#survey_store)

**Formula.__init__**

Analisa/valida a aritmética restrita de canais. Identifica dependências e rejeita operações não permitidas sem eval Python.

**Formula.calculate**

Avalia árvore validada sobre arrays de canais. O chamador responde por alinhamento/unidades; não ordena nem une linhas.

**SurveyStore**

Armazém SQLite/Parquet versionado com leitura seletiva. Manter catálogo/dados coerentes; chamadas usam IDs de base/canal, não caminhos arbitrários no catálogo.

**SurveyStore.__init__**

Abre workspace existente ou cria com create verdadeiro. Valida destino e evita tratar pasta anterior como base nova.

**SurveyStore.databases**

Lista bases e metadados do catálogo sem carregar todos os valores de canais.

**SurveyStore.channels**

Consulta canais/versões atuais. Usar version_id para fixar entradas revisadas; nomes não identificam conteúdo imutável.

**SurveyStore.history**

Consulta histórico de eventos. Complementa linhagem; não é evidência científica independente.

**SurveyStore.import_file**

Importa base nova por lotes com opções revisadas quando fornecidas. Preserva originais e publica dados/catálogo completos; conferir contagens/unidades.

**SurveyStore.derive**

Calcula fórmula como versão derivada com unidade/dependências. expected_versions verifica entradas; new_channel_only pode exigir nome novo.

**SurveyStore.rename_channel**

Muda nome e rótulo opcional de unidade. Rotular metadados não converte valores; conversão física exige transformação explícita.

**SurveyStore.configure_geometry**

Associa canais X/Y e SRC ao catálogo sem reprojetar coordenadas ou transformar elevações.

**SurveyStore.export_csv**

Exporta colunas por lotes para destino novo com filtros opcionais. Preservar receita/SRC/unidades separadamente se o consumidor CSV não os mantiver.

## survey_text_import

[survey_text_import](en.md#survey_text_import)

**ColumnSpec**

Definição revisada de coluna: nome, tipo e opções. Campos são receita de conversão, não metadados inferidos só do nome.

**TextImportOptions**

Receita do parser: codificação, separadores, linhas, comentários, ausências e colunas. A inspeção sugere por amostra; revisar o formato completo.

**TextImportOptions.to_dict**

Serializa opções/colunas para revisão ou conservação da receita.

**TextImportOptions.validate**

Verifica coerência do parser, índices, modos e colunas. Configuração válida ainda pode encontrar linhas posteriores malformadas.

**convert**

Converte token conforme coluna e regras de nulos/decimais. Tipo textual preserva IDs que conversão numérica poderia danificar.

**parsed_rows**

Itera linhas convertidas com opções explícitas, estrutura, comentários e cancelamento, sem carregar toda a base.

**preview**

Retorna prévia limitada de linhas convertidas. O limite não garante mesma estrutura no restante.

**arrow_batches**

Converte linhas em lotes Arrow do tamanho declarado, preservando tipos/nulos. Exige PyArrow.

## terrain_tree_walk

[terrain_tree_walk](en.md#terrain_tree_walk)

**get_builder**

Obtém sob demanda o construtor Numba da árvore de terreno. Infraestrutura adaptativa interna, não correção completa isoladamente.

**get_walker**

Obtém percurso compilado da árvore. Evita cache de compilação fora do ambiente do chamador; tolerâncias físicas pertencem ao método invocador.

## text_import

[text_import](en.md#text_import)

**inspect_text**

Inspeciona tabela pela API histórica pandas com separador, codificação, cabeçalhos e ausências explícitos. Difere do parser de workspaces.

**csv_options**

Transforma inspeção tabular em opções do leitor. Revisar antes de reutilizar; não misturar com TextImportOptions de surveys.

**read_text_table**

Lê tabela pelo leitor histórico com nrows opcional. Exige tables; carregar tudo pode consumir mais memória que canais por lotes.

## vector_grid_audit

[vector_grid_audit](en.md#vector_grid_audit)

**polygon_samples**

Extrai suporte raster em polígono válido sobre grade norte-acima. Revisar janela/máscara/cobertura; não reprojeta a partir de SRC presumido.

**prepared_samples**

Amostra índices poligonais preparados e informa células esperadas/válidas e cobertura. Exige mesmo lattice; não reutilizar após mudar transformação ou forma.
