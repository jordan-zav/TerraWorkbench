# 11. Gravimetria terrestre, redes e modelos 2D

> **Gravimetria terrestre validada com dados de campo** · Em Carson Sink, o fluxo foi reproduzido desde as leituras CG-5 e uma rede multibase de 19 dias até a anomalia de Bouguer completa. O RMSE nas estações foi de 0,44 mGal frente à redução publicada. Bushveld verificou a redução regional desde a gravidade absoluta. A redução costeira e marinha foi testada desde a anomalia de ar livre publicada até Bouguer completa e uma grade de mínima curvatura na baía de Monterey, com 254 amostras terrestres e aquáticas dos produtos IGPP v33 e SRTM15+. Um exemplo separado de embarcação verifica a correção de movimento. [IGPP v33](https://www.generic-mapping-tools.org/remote-datasets/earth-faa.html).
>
> **Redução aérea bruta em desenvolvimento** · O termo Eötvös de Harlan (1968) está disponível e foi comparado à correção de movimento entregue de QUEST (RMSE de 0,205 mGal). A redução completa desde acelerações brutas AIRGrav segue em desenvolvimento.

[English](../en/11_gravimetry.md) · [Español](../es/11_gravimetria.md) · [Português](../pt/11_gravimetria.md)

## Da leitura instrumental à anomalia

Começar identificando a entrada: leitura relativa, gravidade observada calibrada, distúrbio, anomalia de ar livre ou Bouguer. Resolver correções instrumentais e de movimento antes de interpretar uma anomalia como efeito do subsolo. Não deduzir o estado do processamento pelo nome do arquivo.

normal_gravity_grs80 retorna gravidade normal sobre o elipsoide GRS80 em mGal, pela fórmula de Somigliana. normal_gravity_somigliana aceita constantes explícitas; ao alterá-las, não rotular automaticamente o resultado como GRS80. Elevação do receptor e do terreno participam de termos distintos.

A redução clássica de ar livre usa a altitude ortométrica H do sensor em metros, como MSLZ ou uma cota levantada em NAVD88. Um distúrbio gravimétrico usa a gravidade normal na altitude geométrica h acima do elipsoide, como em Bushveld. Confirme o datum da altitude GPS. Vale h = H + N, sendo N a ondulação geoidal. Substituir MSLZ por GPSZ em QUEST desloca o termo linear de ar livre em cerca de 3,7 mGal. O formulário conectado sinaliza possíveis divergências entre canal e datum e permite manter a seleção.

![Aviso de datum vertical para GPSZ em redução ao nível médio do mar](../assets/pt/connected-gravity-datum.png)

## Esquema de redução

Em uma convenção terrestre habitual, a anomalia de Bouguer simples combina gravidade observada, normal, correção de ar livre e atração da placa:

    g_B_simples = g_observada − γ + C_ar_livre − C_placa

O termo de placa depende de densidade e altura do terreno; ar livre depende da altura de observação. Manter explícitos coeficiente da placa, unidades e referência de altura. land_gravity_reduction solicita esses elementos e produz procedência numérica.

A anomalia completa acrescenta terreno e, conforme a receita, curvatura ou outras reduções. Verificar sinal e definição de atração/correção recebida. Um distúrbio calculado com gravidade normal na altura correspondente não é idêntico a todas as definições de anomalia de ar livre.

### Exibir produtos gravimétricos em prancha

A paleta divergente **blue_white_red** é usada nas predefinições **bouguer** e **isostasy**. Ambas usam mGal, e a segunda adota limites simétricos em torno de zero por padrão. Essas opções afetam a apresentação. A unidade registrada no raster tem prioridade na exportação pelo QGIS. Para exportar uma derivada, conferem-se a ordem do filtro e a unidade, como mGal/m ou mGal/m². Os formatos e as opções de página estão descritos no [capítulo de interpretação e layouts](30_interpretacao_mapas.md#exportar-uma-prancha-geofísica).

## Redes e deriva

adjust_gravity_network estima uma rede com estações, instrumentos, tempos e referências. As âncoras fixam o datum; se forem incertas, não tratá-las depois como exatas nem descartar a covariância comum induzida. Deriva estimada não corrige automaticamente marés ou cargas não fornecidas.

fit_bouguer_density explora densidade sob relação estatística declarada. A associação anomalia–topografia pode refletir geologia além da densidade de redução. Examinar intervalos, resíduos e sensibilidade antes de adotar um único valor regional.

## Maré terrestre e ajuste conectado de rede

A etapa do gravímetro subtrai a contribuição fornecida ou sintetizada em mGal, positiva para baixo como a gravidade observada. Longman (1959) calcula a aceleração lunissolar a partir do tempo de aquisição, latitude e longitude geodésicas e altura de observação acima do nível do mar. A implementação aproxima UT1 por UTC e usa um fator gravimétrico constante de 1,16. O modelo cobre a maré da Terra sólida. A carga oceânica, o movimento polar e os efeitos atmosféricos exigem termos separados quando relevantes. [Longman (1959)](https://doi.org/10.1029/JZ064i012p02351).

A comparação horária a 0°, 30°, 50° e 70° N durante 30 dias em janeiro de 2024 deu diferença absoluta máxima de 4,59 µGal e RMS por local de 1,03–1,38 µGal frente ao ETERNA PREDICT 3.4 com HW95. As duas previsões usaram o mesmo fator de 1,16 para a maré lunissolar da Terra sólida. Longman é uma opção inicial adequada à precisão típica de exploração de 10–50 µGal. Se a correção admitir erro de poucos µGal, forneça um canal de maré de um modelo adequado ao local e considere a carga oceânica quando pertinente. [Wenzel (1996), ETERNA](https://publikationen.bibliothek.kit.edu/188396).

A opção multibase estima a gravidade da estação junto com um intercepto e uma deriva linear por circuito. Selecione pelo menos uma base absoluta exata e repita estações suficientes em tempos distintos para determinar a rede. Os erros padrão da leitura definem os pesos de variância inversa. O resíduo é a observação menos a predição após retirar a maré. A marca usa o resíduo dividido pelo erro padrão ajustado por alavancagem e o erro formal por estação assume erros de leitura independentes. Uma base exata tem erro formal zero. A base de levantamento publica os valores ajustados e todos os diagnósticos por leitura. A receita registra as entradas e os parâmetros de correção. [Exemplos de gravimetria conectada](../../guides/pt/gravity_workflow.md).

O ajuste esparso supera o limite do antigo solver denso. Confira circuitos e bases fixas, graus de liberdade e RMS dos resíduos em mGal ponderado pelo inverso da variância. Uma leitura com alavancagem próxima de 1 carece de controle independente do resíduo. A base registra a alavancagem, o número de leituras válidas por estação, os resíduos padronizados e as sinalizações. Um possível valor atípico tem |r/σ| acima do limiar. O sinal fica vazio quando não é possível avaliar o resíduo.

Na versão 1.3.0, o fluxo terrestre conectado admite terreno relativo ao plano da estação (TC_Ω), até 250.000 células do MDE e 250 milhões de interações estação–célula, e grade por mínima curvatura multiescala com tensão e mascaramento. Para um sensor em movimento, declare o sinal de Eötvös e a referência de altitude de voo ao escolher o modelo aerotransportado de Harlan.

## Bouguer marinha e costeira

O modelo costeiro usa o nível médio do mar como plano zero e a profundidade da água d positiva para baixo. Para observações na superfície ou acima dela, o efeito com sinal da placa sobre a água é A = −2πG(ρrocha − ρágua)d × 10⁵ mGal. A anomalia simples é FAA − A e a substituição da água acrescenta uma correção positiva. Em terra, A = 2πGρrocha h × 10⁵ para a altura do terreno h. Ar livre usa a altitude independente do sensor.

O modelo completo usa um MDE orientado ao norte, com cotas positivas para cima para terreno e fundo. A rocha acima de zero contribui com densidade ρrocha. O fundo submerso contribui com um déficit de densidade ρágua − ρrocha entre o fundo e zero. Ambos os componentes afetam todas as estações, inclusive as terrestres próximas da costa. Com P como efeito com sinal dos prismas e T = A − P, a anomalia completa é FAA − A + T − B = FAA − P − B. Bullard B aplica o polinômio terrestre à espessura local e o escala pela densidade com sinal de cada meio. É uma aproximação local de curvatura. Avalie a sensibilidade à extensão finita e à resolução do MDE.

Use as densidades padrão de 2670 kg/m³ para rocha e 1030 kg/m³ para água no modo costeiro. O plano de referência representa a superfície da água. Lagos elevados exigem um modelo que represente sua superfície de água separadamente. Revise o sinal da batimetria, as unidades em metros e a cobertura do fundo submerso. [Exemplo conectado de bacia costeira](../../guides/pt/gravity_workflow.md#bouguer-marinha-e-costeira).

## Perfis poligonais

polygon_gravity_2d usa seção X/Z positiva para cima, densidade em kg/m³ e extensão infinita normal à seção. Retorna componente vertical positiva para baixo em mGal. fit_polygon_densities ajusta propriedades com geometria fixa; não recupera automaticamente vértices ou extensão lateral finita.

## Controles de aceitação

Conferir latitude, datum horizontal, alturas, escala instrumental, bases repetidas, deriva, ar livre, densidade e topografia. Examinar cada correção separadamente. Antes da inversão, confirmar componente para cima/baixo e se o dado é contraste em relação a um regional.

Ver [reduções e convenções](../../guides/technical/standalone_acquisition.md), [redes e perfis](../../validation/reports/2d_extensions.md) e [gravidade normal do Boule](https://www.fatiando.org/boule/latest/user_guide/normal_gravity.html). Os valores padrão devem ser conferidos com os metadados do levantamento.

## Implementação relacionada

[gravity_corrections](../../../terraworkbench_core/gravity_corrections.py), [gravity_network](../../../terraworkbench_core/gravity_network.py), [gravity_profiles](../../../terraworkbench_core/gravity_profiles.py)

![Formulário de anomalia de ar livre com os campos de entrada e correção.](../assets/pt/release120-gravity.png)

---

[Índice](README.md) · [Anterior](10_magnetometria.md) · [Próximo](12_terreno_isostasia.md)
