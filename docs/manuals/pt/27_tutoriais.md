# 27. Tutoriais reproduzíveis desde o início

[English](../en/27_tutorials.md) · [Español](../es/27_tutoriales.md) · [Português](../pt/27_tutoriais.md)

## Conteúdo dos exemplos

Os [exemplos da API instalada](../../../examples/manual/api/README.pt.md) usam os dados incluídos e aceitam --output. Também cobrem profundidade de fontes, inversão, interpolação em grade e o fluxo de Kemess por CSV. Siga o tutorial D para as capturas do QGIS.

O [roteiro visual Search III / Kemess](../../guides/pt/search_iii_kemess.md) acompanha as observações magnéticas reais no QGIS, com pontos de controle, filtros RTP e Ângulo Tilt separados e comparações com as grades publicadas do conjunto de dados.

Os programas em examples/manual usam dados artificiais para controles numéricos conhecidos. Criam saídas novas em pasta escolhida, sem baixar levantamentos nem exigir credenciais. Seus números ensinam contratos, não parâmetros recomendados para um survey. As capturas do manual público usam os exemplos sintéticos CC0 incluídos e registram fonte, linhas e idioma separados dos benchmarks científicos.

No repositório, com Core e extras necessários instalados:

    python examples/manual/workspace.py --output CARPETA_NUEVA
    python examples/manual/fft.py --output OTRA_CARPETA_NUEVA
    python examples/manual/workflow.py --output TERCERA_CARPETA_NUEVA

Cada destino precisa ser novo para preservar execuções anteriores. Escolher caminhos apropriados à máquina. Não copiar literalmente a pasta de outro usuário nem sobrescrever seu workspace.

O [tutorial visual de gravimetria](../../guides/pt/gravity_workflow.md) percorre o trabalho conectado das leituras calibradas em CSV à grade filtrada, com verificações numéricas.

O [tutorial Carson Sink CG-5](../../guides/pt/carson_sink_gravity.md) usa ocupações de campo, uma rede multibase e reduções publicadas, e inverte um residual Airy local para obter contraste de densidade 3D.

O [tutorial de Lightning Creek](../../guides/pt/mvi_lightning_creek.md) ajusta a mesma anomalia magnética pública com suscetibilidade escalar e com MVI e compara resíduos, seções, direção e duas regularizações.

O [roteiro Hydraulic e Tellus A9](../../guides/pt/hydraulic_radiometry.md) acompanha dados reais de radiometria aérea, da importação e do controle de qualidade aos mapas de radioelementos e à composição ternária.

## Tutorial A. Base e canais

O [exemplo de workspace](../../../examples/manual/workspace.py) cria linhas artificiais com coordenadas projetadas, sinal e offset conhecido. Importa CSV, atribui geometria, subtrai canais, publica seleção de avaliação e exporta CSV/linhagem.

Conferir contagem, valores corrigidos contra a fórmula e hash do original. Abrir o workspace na GUI verifica paginação/seleção. O SRC descreve coordenadas artificiais, não um local de campo.

## Tutorial B. FFT com resposta conhecida

O [exemplo FFT](../../../examples/manual/fft.py) cria dois comprimentos de onda periódicos, aplica continuação ascendente e compara atenuação com exp(−kh). Exporta arrays/métricas. Não exige IGRF ou QGIS porque já é sinal artificial em grade nivelada.

Suporte completo e periódico separa o operador do preenchimento de bordas. Preparação e máscaras de dados reais precisam de revisão própria. Testar alturas não valida processamento de terreno variável.

## Tutorial C. Operações registradas e workflow

O [exemplo de workflow](../../../examples/manual/workflow.py) consulta o registro, calcula um semiespaço MT conhecido e executa a receita pública de camada gravimétrica. Recarrega os trabalhos e verifica resultados salvos, separando cálculo científico de publicação.

Recuperar propriedade com geometria exata e sem ruído é um controle pequeno, não inversão 3D livre nem resolução geológica de um levantamento.

## Tutorial D. Capturas da GUI

Com Python do QGIS, a [ferramenta de evidência visual](../../../scripts/capture_manual_ui.py) aceita --synthetic, isola perfil/preferências e chama a API offscreen. Importa sample_data/synthetic sem baixar surveys nem executar inversões. Não controla teclado, mouse ou janelas do usuário; preservar hashes de entrada, linhas e idioma.

## Verificação final

Exemplos emitem resumos legíveis e JSON de métricas. O [registro de execução](../_meta/examples.json) identifica ambiente, fonte e critérios observados. Reexecutar quando kernels/ambientes mudarem; data histórica não significa execução nova.

<a id="bas-workflow"></a>

## Levantamento magnético BAS contínuo e ramo UAV independente

**Baixe os dados e comece.** Na [ficha do British Antarctic Survey](https://data.bas.ac.uk/full-record.php?id=GB%2FNERC%2FBAS%2FPDC%2F01320), acesse **Access Data → Get Data**, baixe **Thwaites_mag_final_2019.csv** e abra-o em **Bancos de levantamentos → Importar texto / Parquet**. Atribua X/Y e o relógio GPS conforme os metadados de origem.

O procedimento acompanha um workspace da aquisição revisada à entrega por formulários existentes, sem código externo. A informação BAS / UK Polar Data Centre Thwaites de Jordan e Robinson (2021), versão 1.0, está em [importação e atribuição](04_importacao.md). Aplicam-se licença e DOI originais; não se relicencia como CC0. Canais públicos calibrados não representam aquisição bruta conhecida. Falta de controles, relógio de base ou referências de manobra é limitação; não justifica inventar offsets nem corrigir para completar um diagrama.

1. **Fonte e workspace.** Cria-se pasta vazia em Survey databases e preservam-se arquivos BAS, citação, licença e hashes. Review text import define separador, cabeçalho, primeira linha, nulls e tipos na prévia analisada. Atribuem-se papéis separados X/Y ou longitude/latitude, linha/tipo, voo, sensor e data. Revisam-se unidades espaciais, temporais e magnéticas antes de aprovação. Coluna derivada não é automaticamente leitura bruta.
2. **Relógio e altura.** Analyze channel normaliza relógio declarado GPS/UTC/POSIX para segundos GPS contínuos desde 1980-01-06. Preservam-se relógio fonte e normalização. A data do voo resolve meia-noite; não se presume offset GPS/UTC. Elevação do sensor é elipsoidal ou ortométrica; AGL exige terreno compatível. Falta de grades verticais PROJ interrompe conversão. Tempos e alturas originais permanecem.
3. **Trajetória e QC.** Connected survey job seleciona tempo normalizado e segmenta trajetórias em ordem de aquisição com voo/linha, intervalo e giro explícitos. Flight QC recebe limiares de velocidade, separação, altura e taxa do canal justificados pelo relatório de aquisição, com unidades. O mapa mostra combinações de bits, controles falhos e linhas sem localização. Inspecionam-se seleção e resumo por linha/sensor antes de aceitar máscara utilizável. A captura ilustra QC real; não certifica limiares para todos os voos BAS.
4. **Portas de base e calibração.** Base disponível é importada como outro banco do workspace. Seu relógio cobre todos os tempos finitos, incluindo lacunas internas, com intervalo máximo e política de repetidos explícitos. Canais BAS já corrigidos não são corrigidos novamente. Sem base física omite-se o passo e registra-se a causa. Controls, lag and heading usa controles selecionados e linhas originais. Trânsito perpendicular não é linha de controle aceita. Lag exige referência independente num passe contínuo: lag positivo toma input(t + lag) e bordas sem suporte ficam null. Heading usa norte verdadeiro ou conversão explícita por convergência. Revisam-se sensor/data, versões, resíduos e referência antes de aceitar coeficientes; salvar cenário não aceita calibração. Sem evidência interrompe-se esse ramo; só se continua com entrada já calibrada e revisada explicitamente.
5. **Correções conectadas.** O trabalho magnético liga canal revisado, base compatível disponível e calibração lag/heading aceita para sensor/data. Cada saída é entrada selecionada do próximo passo, sem intercâmbio CSV temporário. Revisam-se subtração física, sinal, suporte temporal e nulls. IGRF só é removido quando corresponde à definição da entrada e data/posição/altura; não se remove novamente de canal de anomalia. A receita JSON fixa versões e hashes de calibração.
6. **Nivelamento e grade completa.** Controles aceitos definem interseções medidas. Nivelamento constante tem referência de média zero e linhas sem restrição ficam null. Comparam-se resíduos de cruzamentos. A grade usa canal pontual corrigido, CRS métrico, célula/raio registrados, extensão finita completa e máscara. Revisa-se parada de curvatura mínima ou alternativa; célula menor não cria observações. Micronivelamento mantém componente removido e publica produtos corrigidos. DWT é opcional e comparado ao original com escala comum.
7. **Inversão.** Suscetibilidade ou MVI usa todos os pontos originais finitos do canal versionado, sem decimar grade implícita. Declaram-se elevação, CRS, incerteza, campo indutor, malha, células ativas, limites, profundidade e orçamentos. Se o levantamento completo exceder recursos, interrompe-se ou prepara-se entrada separada com justificativa explícita; não há ROI oculta nem promessa regional fora da memória. Gravidade/radiometria não herdam esse trabalho. Mantêm-se artefatos e histórico completo de parada.
8. **Revisão guiada.** A mensagem final abre visualizador e Revisar inversão. WRMS, χ como seu quadrado, incertezas, histórico de desajuste/regularização, limite de iterações e objetivo são revisados separados de recuperação geológica. XY usa elevação absoluta ou profundidade desde topo; XZ/YZ e traçados usam distância/elevação local. Comparação mantém propriedade, CRS, elevação e cores comuns. Residual é observado menos previsto. Modelo, malha/máscara, viewer_manifest.json, CSV e viewer-sections permanecem juntos e verifica-se reabertura. Ver em 3D abre a cena nativa do QGIS para modelos com SRC projetado em metros.
9. **Interpretação e entrega.** Euler/Werner/SPI recebe dados suportados, plano de observação declarado e hipóteses de modelo/direção. MIRAGE é opcional e independente e não prova origem geológica. Layouts adicionam indicadores QC, vetores ou seção com unidades, norte de quadrícula, atribuição, escala e histórico. Exportação contém documento e manifesto, sem projeto de fontes portáveis. Entregam-se workspace completo, receita fixada, calibrações aceitas, modelos, journals, hashes e limites. A suíte não é porta de aceitação geológica.

A rota BAS é contínua para entradas apoiadas por seus metadados. Base/calibração/terreno ausente interrompe essa operação explicitamente, sem substituto sintético apresentado como campo. Demonstração completa de aquisição exige essas entradas apoiadas independentemente.

<a id="uav-workflow"></a>

## Ramo independente de aquisição UAV

O ramo UAV usa outro workspace e evidência própria. Voo público já calibrado, como Kulüke CC0 do capítulo 05, demonstra processamento e não fornece coeficientes verdadeiros de interferência original.

1. Revisa-se formato longo (sensor por linha) ou Prepare wide sensors, atribuindo campo escalar, X/Y/Z do corpo, tempo e posições reais por sensor. IDs lexicais e source_row permanecem. Declaram-se grupos voo/data e referências métricas/verticais comuns; posições GNSS idênticas não são separação entre sensores.
2. Em UAV sensor compensation selecionam-se sensor/data/voo e manobra independente de baixo gradiente. Fornecem-se campo, vetores do corpo, tempo único normalizado, intervalo máximo e referência/evidência independente. Vetores reorientados à Terra não substituem corpo; norma estática não recupera orientação absoluta. Reserva-se outra manobra ou passe antes do ajuste.
3. Revisam-se posto, condição, valores singulares, excitação, intervalos, coeficientes e resíduos reservados. Save scenario mantém exploração; Save accepted model é aceitação revisada separada. Menor RMS de calibração não basta. Cada sensor/data exige modelo próprio; ausência, incompatibilidade ou mudança da fonte interrompe execução.
4. Apply UAV sensor models em Connected survey job publica canais corrigidos e removed do Core por sensor/data/voo. Mapas antes/depois mantêm limites físicos; RMS de calibração e dispersão do levantamento são métricas distintas. Only this sensor ID permite grades separadas. Saídas ligam passos magnéticos de base/IGRF/nivelamento/grade/inversão/revisão somente com requisitos próprios cumpridos.
5. Synchronized sensor gradient exige pares exatos data/tempo normalizados, separação real não nula e datum comum. Armazena (field_B − field_A)/distância de A a B em nT/m nas linhas A; sem par fica null. Diferença finita com sinal não é vetor gradiente completo. A entrega mantém modelos, partição independente, versões, receita e artefatos de revisão magnéticos.

![Mapa QC UAV](../assets/pt/qc_uav.png)

![Resumo QC UAV](../assets/pt/qc_uav_summary.png)

---

[Índice](README.md) · [Anterior](26_recursos_desenvolvimento.md) · [Próximo](28_evidencias_publicacao.md)


As novas grades da cadeia usam o nome do canal ou resultado e sao agrupadas pelo rotulo da receita, ou nome do banco quando nao houver rotulo. Repeticoes colocam o contador no final de cada nome completo. Nomes e arquivos historicos sao preservados. Guias ilustrados estao no [indice de fluxos](../../guides/pt/README.md), com [cadernos Core](../../../notebooks/README.pt.md) para execucao apenas Python.


Os grupos de cada execução usam o rótulo da receita ou o nome do banco. Se o nome já existir, o novo grupo recebe um sufixo como (2); os grupos e nomes de camadas existentes são preservados.
