# 6. QC, trajetória, tempos e correções de aquisição

[English](../en/06_profiles_qc.md) · [Español](../es/06_perfiles_qc.md) · [Português](../pt/06_perfis_qc.md)

## Preservar a ordem de aquisição

Filtros de perfil operam em amostras, tempo ou distância. Database identifica um contêiner, não um domínio matemático. Tempo exige eixo temporal numérico; distância exige abscissa métrica definida por perfil. Distância acumulada segue a trajetória e não é distância radial desde a primeira observação.

Definir linha e sensor antes de filtrar. Nulos, mudanças de grupo, eixos não crescentes e lacunas separam trechos. O motor não ordena, interpola lacunas ou une linhas automaticamente. Inspecionar velocidade, rumo, espaçamento e duplicatas antes de supor amostragem uniforme.

No visualizador acoplável, marque dois canais e ative **Comparar A/B**. Use **Eixo compartilhado** para faixas comparáveis, **Eixo duplo (A esq. / B dir.)** para escalas ou unidades diferentes e **Centrado (sem média)** para comparar as variações em torno da média de cada canal. O visualizador mostra a média e o RMS de A − B para pares da mesma linha com unidades declaradas iguais. O cursor mostra valores originais em todos os modos. As leituras isoladas, inclusive de 1 Hz em uma tabela de 10 Hz, e as estações discretas aparecem como pontos. As células nulas permanecem como lacunas.

![Amostras intercaladas com o cursor na linha de origem](../assets/pt/survey-profile-interleaved.png)

![Comparação em dois eixos com unidades não declaradas](../assets/pt/survey-profile-dual.png)

## Correções magnéticas de aquisição

A estação-base corrige variação temporal sob hipóteses de sincronização e representatividade. Revisar qualidade e suporte temporal: extrapolar além do registro pode introduzir correção sem evidência. Lag desloca a relação medida–posição; registrar o sinal e verificar com linhas repetidas ou sinais comparáveis.

A correção de rumo modela efeitos dependentes de orientação. Tolles–Lawson precisa de dados vetoriais, calibração e geometria adequados; uma regressão que absorve geologia não demonstra compensação instrumental. Preservar matriz de projeto, coeficientes e janelas de calibração para reprodução.

## Escolher filtros de canal

| Processo | Parâmetro decisivo | Risco |
| --- | --- | --- |
| Média ou mediana móvel | Janela ímpar em amostras | Atenuar anomalias estreitas |
| Despike Hampel | Janela e limiar MAD | Confundir sinal real com picos |
| Detrend | Grau e domínio do eixo | Retirar conteúdo regional útil |
| Butterworth | Corte, ordem e amostragem | Conversão errada ou bordas dominantes |
| API específica de notch | Frequência rejeitada e largura | Retirar sinal junto da interferência |

ChannelFilterOptions aceita janela ímpar de 3 a 1.001 amostras, ordem Butterworth de 1 a 10 e até três milhões de linhas por trecho. Em tempo/distância, verifica monotonicidade e uniformidade com tolerância explícita. O corte é expresso em ciclos por unidade do eixo, não nos rad/m da FFT 2D.

Filtros móveis precisam de janelas completas e deixam bordas nulas. Butterworth usa SOS para frente e para trás: reduz defasagem, mas a resposta de amplitude corresponde a duas passagens. Um trecho curto pode ficar sem saída válida; o original não é apresentado silenciosamente como filtrado.

## QC de gravidade móvel

Deriva exige tempos e épocas consistentes. Maré, Eötvös e movimento requerem canais de velocidade e sinais compatíveis; não aplicar correções só porque existe um campo heading. Etapas aéreas não se transferem automaticamente para gravimetria terrestre estacionária.

Ver [aquisição independente](../../guides/technical/standalone_acquisition.md), [regras de canais](../../guides/technical/survey_workspaces.md) e [SOS forward/backward do SciPy](https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.sosfiltfilt.html).

## Implementação relacionada

[channel_filters](../../../terraworkbench_core/channel_filters.py), [profile_distance](../../../terraworkbench_core/profile_distance.py), [profile_preparation](../../../terraworkbench_core/profile_preparation.py), [preprocessing](../../../terraworkbench_core/preprocessing.py), [survey_corrections](../../../terraworkbench_core/survey_corrections.py), [survey_correction_pipeline](../../../terraworkbench_core/survey_correction_pipeline.py), [magnetic_compensation](../../../terraworkbench_core/magnetic_compensation.py)

## Contrato operacional 1.2.0

Num trabalho conectado adiciona-se Flight QC após normalizar relógios e segmentar trajetórias. Selecionam-se tempo, linha, sensor, geometria e alturas declaradas originais. Todos os limiares e unidades são revisados antes da execução. Abre-se a camada QC e sua legenda por combinação de bits; verificam-se fonte de cada indicador, amostras sem geometria e seleção. Mantêm-se resumo por linha/sensor, linhas sinalizadas, limiares e versões fonte. Um indicador ausente não comprova controle não configurado. A correção de perfil cria versão e nunca edita a tabela original.

A camada de pontos de QC conserva o canal de tempo selecionado e sua preparação informa o progresso. O resumo contabiliza as marcações por teste, incluindo velocidade, altura sobre o terreno, rumo, tempo, espaçamento e canal. A comparação de perfis aceita dois canais sem unidades declaradas e mostra um aviso. O modo de diferença mostra a subtração nas amostras pareadas. Conferem-se as unidades antes de interpretar a diferença.

![Indicadores QC e legenda](../assets/pt/campaign_qc.png)

![Resumo QC por linha e sensor](../assets/pt/qc_summary.png)

## Unidades e referências comuns

| Grandeza | Unidade e referência |
| --- | --- |
| X/Y, célula, separação | m; CRS projetado declarado explicitamente |
| Z e altura | m; elevação absoluta positiva para cima, datum vertical declarado; AGL exige terreno compatível |
| Tempo | s; referência GPS/UTC/POSIX declarada e normalização explícita; sem offset presumido |
| Campo / gradiente magnético | nT / nT/m |
| Gravidade / contraste de densidade de inversão | mGal / g/cm3; campos nomeados kg/m3 mantêm kg/m3 |
| Suscetibilidade / MVI | suscetibilidade efetiva SI; campos explícitos _a_m em A/m não são intercambiáveis |
| Direção | Graus, salvo indicação explícita de radianos. O azimute de quadrícula é horário a partir do norte de quadrícula. A direção geográfica e o rumo da plataforma referem-se ao norte verdadeiro, com conversão explícita pela convergência meridiana. |
| Residual / lag | observado menos previsto; lag positivo toma input(t + lag); falta de suporte permanece null |

Cabeçalhos históricos são preservados; aliases e sidecars de colunas indicam unidades. CRS, offset temporal e datum vertical não são inferidos de magnitudes plausíveis. A profundidade do modelo refere-se ao topo da malha, não ao terreno variável.

---

[Índice](README.md) · [Anterior](05_bancos_canais.md) · [Próximo](07_nivelamento_interpolacao.md)
