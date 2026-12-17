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

## Magnetometria a partir de canais brutos

As etapas estão em **Ferramentas > Trabalho conectado do levantamento**. O ajuste da compensação está em **Ferramentas > Compensação de sensores UAV**. Importa-se o arquivo com o tempo em segundos e os campos em nT.

1. **QC de voo.** Revisam-se velocidade, lacunas e altura livre antes de corrigir.
2. **Remover picos do sensor.** Executa-se uma vez por sensor, sobre o canal bruto. Com dois sensores na mesma plataforma, a geologia quase se cancela na diferença e o sensor sadio guia o reparo. A marca 1 indica linhas reparadas. A marca 2 indica degraus, eventos longos e extremos de linha, que mantêm o valor. Com um só sensor restam mais eventos para revisar no perfil.
3. **Estimar a compensação.** Com voo de calibração usa-se **TL escalar (18 termos)**. Sem ele, **TL escalar a partir de linhas de produção** ajusta os mesmos termos em uma banda de manobras, no quarto mais calmo das linhas. Ajusta-se um sensor de uma aeronave por vez. Com a data vazia usam-se todas as datas e grava-se um modelo por data.
4. **Aplicar modelos de sensores UAV.** O formulário seleciona o modelo mais recente de cada data ajustado sobre o canal escolhido.
5. **Base, lag e rumo.** Um lag medido em ensaio é escrito em **Lag conhecido**, com o ensaio ou relatório que o sustenta. O valor se aplica a todas as linhas da etapa.
6. **Base, IGRF, nivelamento e grade.** Segue-se o capítulo 07 e o percurso de [Kemess](../../guides/pt/search_iii_kemess.md).

![Formulário para remover picos com o segundo sensor como guia.](../assets/pt/raw-survey-despike.png)

![Ajuste da compensação a partir de linhas de produção, com banda de manobras e linhas reservadas.](../assets/pt/raw-survey-compensation.png)

Estima-se o limite inferior da banda com velocidade / (1,4 × altura sobre o terreno). A 26,5 m/s e 94 m resulta 0,2 Hz. Abaixo desse valor o ajuste começa a absorver geologia. As linhas reservadas verificam a banda e não validam o desvio por rumo. Comparam-se linhas de sentidos opostos e cruzamentos antes de aceitar o modelo.

Quando o levantamento tem várias aeronaves, a calculadora cria o identificador, por exemplo **where(c('flight') < 55000, 51, 55)**. Esse canal numérico é escrito como **51.0** no ID do sensor.

### Mudança de estação base

Ao mover a base, seu registro salta pela diferença de campo entre os dois locais. Com uma única referência, esse salto passa para as linhas voadas depois. Os formulários **Combinar canais** e **Base, lag e rumo** avisam quando o registro tem níveis separados por mais de 100 nT.

- Se a base é um canal do levantamento, em **Combinar canais** escolhe-se **Observado − variação da base, uma referência por estação**.
- Se a base é um registro separado, em **Base, lag e rumo** escolhe-se **Uma mediana por estação detectada**.

Cada nível usa a mediana de suas próprias amostras. Se a base volta ao primeiro local, recupera a mesma referência. As derivas contínuas, como as de uma tempestade magnética, ficam em um só nível. Uma mudança menor que 100 nT não gera aviso, por isso se revisa o registro de campo da base. A defasagem restante entre estações é removida pelo nivelamento com linhas de controle.

![Aviso de dois níveis de base ao subtrair o canal diurnal.](../assets/pt/raw-survey-base-levels.png)

Nos canais brutos de Kemess, a estimativa a partir de linhas de produção reduziu a dispersão frente ao canal compensado publicado de 3,45 para 0,86 nT a bombordo e de 2,40 para 0,80 nT a estibordo. As 30 amostras com picos acima de 50 nT foram reparadas. A banda e os limiares foram testados nesse único levantamento. A correção de lag corta os extremos de cada linha, por isso convém voar alguns segundos além do bloco.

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
