# Worms por continuação e robustez de profundidade

[English](../en/potential_structure.md) · [Español](../es/potential_structure.md) · [Português](../pt/potential_structure.md)

## Baixe os dados e comece

Para reproduzir as **figuras de campo**, baixe **bushveld-gravity.csv.xz** na [publicação Bushveld](https://github.com/fatiando-data/bushveld-gravity/releases/tag/v1) e **britain-magnetic.csv.xz** na [publicação Britain](https://github.com/fatiando-data/britain-magnetic/releases/tag/v1). Mantenha os dois arquivos compactados juntos. Execute [validate_potential_structure.py](../../../scripts/validate_potential_structure.py) com **--cache** apontando para essa pasta, **--output** para uma pasta nova e **--mirage-wheel** para o wheel do MIRAGE 1.4.1. Os exercícios de interface abaixo usam os arquivos sintéticos incluídos.

## Objetivo e limites científicos

Conecta bordas GRAV/MAG existentes do MIRAGE 1.4.1 no TerraWorkbench. Altura de continuação é uma coordenada de processamento positiva para cima, nunca profundidade de fonte. Euler, Werner e SPI dependem de geometria, derivadas e hipóteses; mesmo grupos estáveis não são observações do embasamento. O erro do ajuste omite erros correlacionados das derivadas e inadequação do modelo.

Euler informa condição SVD do projeto escalado; Werner, condição do ajuste linear escalado. SPI usa número de onda local e não possui condição de projeto equivalente. Rejeições Euler/Werner contam janelas. SPI distingue amostras, segmentos e picos: somar seus contadores não fornece janelas rejeitadas.

## Fluxo QGIS

1. Use SRC projetado em metros, com datum e zona conhecidos. Execute worming MIRAGE em todas as alturas previstas e preserve o GeoPackage 2D original. Esta ferramenta não modifica MIRAGE nem deduz níveis ausentes.
2. Abra Processing → TerraWorkbench → Estrutura de potenciais → Conectar worms GRAV/MAG por altura. Selecione lineamentos e campo de altura. Declare TODAS as alturas, inclusive níveis vazios, e o referencial vertical. Alturas são metros não negativos relativos ao mesmo plano de observação. Um campo opcional de suporte 0/1 exclui linhas sem suporte; NULL é rejeitado. Divida linhas em NoData. O extrator FFT MIRAGE existente exige entrada finita completa; o conector nunca preenche células ausentes.
3. Ajuste distância, passo, sobreposição recíproca e diferença angular. Padrões ilustrativos: 100 m, 25 m, 0.5 e 30 graus. São controles de engenharia, não calibração geológica. Justifique a distância pela resolução e incerteza posicional; o passo deve ser no máximo metade da distância. Repita com metade/dobro da distância e outros limites. Linhas curvas ou isotrópicas podem ter direção principal global pouco confiável.
4. O GeoPackage contém lines, candidates e audit. Mantém ID da feição do provedor mais índice multiparte e atributos MIRAGE selecionados. Cada par admissível entre níveis adjacentes mantém sobreposição, distância mediana, ângulo e marcas accepted/ambiguous. Sobreposição é a menor fração de posições regularmente amostradas dentro da distância da outra polilinha. Direção compara eixos principais sem orientação. Vários candidatos em qualquer extremidade tornam todos ambíguos. Conectores entre centroides que se cruzam também são ambíguos. Os conectores associam linhas inteiras; não são superfícies geológicas com correspondência de vértices.
5. Persistência conta níveis distintos unidos somente por vínculos únicos aceitos e registra o intervalo de altura. Níveis declarados vazios ou sem suporte bloqueiam conexões. Não extrapola. Carregue lines/candidates no QGIS 3D usando Z absoluto da geometria: continua sendo altura de continuação relativa ao referencial declarado. Não aplique sobre terreno nem apresente como elevação absoluta sem deslocamento de referência apropriado. Core/Desktop exportam GeoJSON 3D com SRC/referencial; é intercâmbio local projetado, não GeoJSON geográfico RFC 7946.

Para profundidade, abra Euler, Werner ou SPI existentes. Mantenha limites de qualidade e acrescente Execuções de robustez como lista JSON. Exemplo Euler:

    [{"window_size":9,"structural_index":1},{"window_size":15,"structural_index":1}]

Werner permite tamanho de janela, passo e grau do fundo. SPI permite modelo, exclusão de bordas, distância/proeminência de picos, amplitude mínima, direção e extensão FFT; não possui janela móvel de ajuste. Mudar extensão recalcula derivadas e é rejeitado quando fornecidas externamente. Euler também permite extensão FFT; Werner permite direção. Controles incompatíveis e execuções efetivas duplicadas são rejeitados. Exige pelo menos duas execuções.

Declare tolerâncias XY/Z e mínimo de execuções de suporte. O agrupamento usa ligação completa determinista: todos os pares de um grupo satisfazem ambas as tolerâncias, evitando cadeias distantes. Não mistura índices Euler, graus de fundo Werner, modelos SPI ou direções diferentes. Se uma solução cabe em vários grupos, todos os grupos alternativos ficam ambíguos e não estável. É uma partição reproduzível, não um agrupamento geológico único.

Pontos preservam todas as soluções individuais, run_id, group_id, supported_runs, run_fraction e stable. SUMMARY mantém receitas, aceitos/rejeitados, resumo de condição das soluções aceitas e membros dos grupos. Proveniência por feição mantém metadados das execuções; solution_id e group_id reconstroem membros. Cobertura conta execuções distintas sobre todas as compatíveis, inclusive execuções sem soluções aceitas. Janelas repetidas não aumentam esse número. stable significa apenas que o mínimo solicitado foi cumprido nas tolerâncias: examine também run_fraction. Dispersão não é intervalo de confiança. Exporte SUMMARY quando não houver soluções: uma camada vazia não guarda proveniência por feição.

## Core e Desktop

API pública: terraworkbench_core.api.connect_worms e robust_depth_grid. interpret_grid aceita robustness_runs, horizontal_tolerance, vertical_tolerance e minimum_runs; sem robustness_runs mantém resultados anteriores. Registro: structure.connect_worms e depth.interpret_grid. Worms exige o extra coordinates (pyproj). Chamadas diretas de profundidade com arrays pressupõem uma única unidade de comprimento.

Desktop: Profundidade e Inversão 3D → Estrutura de potenciais e robustez. Para worms abra lista JSON de registros id, height, coordinates ou objeto com lista lines. Declare SRC, referencial, GRAV/MAG e tolerâncias em controles JSON. Para profundidade abra GeoTIFF projetado em metros e informe elevação e robustness_runs. O painel específico executa tarefas canceláveis, mostra candidatos/grupos e exporta a revisão completa sem sobrescrever arquivos. Não usa nem modifica o visualizador de inversão. Inspecione a cena 3D em visualizador compatível externo; o painel não tem renderização 3D interativa.

## Roteiro no Desktop: vínculos aceitos, ambíguos e níveis vazios

1. Abra **Profundidade e inversão 3D → Estrutura de potenciais e robustez**. Selecione **Worms por continuação** e abra [walkthrough-lines.json](../assets/potential_structure/walkthrough-lines.json), com cinco linhas sintéticas em EPSG:32718.
2. Substitua os controles explícitos pelo JSON abaixo e execute. Nesta primeira receita, os níveis de 0 e 100 m são adjacentes. A0 → A100 é aceito com separação de 2 m. B0 → B100a e B0 → B100b passam com sobreposição total a 2 e 4 m. Ambos são ambíguos porque compartilham B0.

   ~~~json
   {"crs":"EPSG:32718","height_frame":"relative_observation_plane","field_kind":"MAG","distance_tolerance":10,"sampling_step":2,"minimum_overlap":0.5,"maximum_angle":30,"continuation_heights":[0,100]}
   ~~~

   ![Três candidatos no Desktop, um aceito e dois ambíguos](../assets/potential_structure/walkthrough-links-pt.png)

3. Use **Exportar revisão completa** e salve como links.geojson. Em lines, A0 e A100 têm persistence_levels = 2 e height_span = 100 m. Cada linha B tem persistence_levels = 1.
4. Mantenha o arquivo e as tolerâncias. Altere continuation_heights para [0,50,100] e execute novamente. Não há linhas a 50 m. A tabela fica vazia, tested_pairs passa de 6 para 0 e todas as linhas ficam com persistence_levels = 1. Exporte empty.geojson para comparar as receitas e os registros das linhas.

   ![Tabela vazia de candidatos com o nível de 50 m declarado](../assets/potential_structure/walkthrough-empty-pt.png)

### Abrir diretamente um GeoPackage do MIRAGE

Com o extra physics do Desktop instalado, selecione o .gpkg original em **Worms por continuação**. O leitor usa a camada lineaments, seu CRS projetado em metros e o campo height. Remova crs dos controles para usar o CRS da camada ou informe o CRS correspondente como verificação. Mantenha a lista completa de níveis do MIRAGE, inclusive os vazios, e declare o referencial. Os identificadores exportados combinam o ID da feição no provedor e o índice da parte a partir de zero, separados por dois-pontos. A revisão preserva XY de cada parte, os atributos e o WKT original do CRS. A camada opcional de pontos worms contém os vértices. A entrada JSON do roteiro anterior continua disponível e requer CRS explícito.

## Roteiro no Desktop: grupos de Werner e soluções originais

1. Selecione **Werner** e abra [walkthrough-werner.tif](../assets/potential_structure/walkthrough-werner.tif). Os três perfis sintéticos paralelos amostram a mesma resposta ideal de uma lâmina fina a cada 10 m. Cole os controles abaixo e execute.

   ~~~json
   {"elevation":0,"stride":10,"horizontal_tolerance":1,"vertical_tolerance":1,"minimum_runs":2,"robustness_runs":[{"window_size":21},{"window_size":31}]}
   ~~~

2. Na tabela, o grupo 0 tem duas execuções de apoio entre duas compatíveis, fração de 1 e profundidade mediana de 125 m. Salve a revisão completa como depth.json.

   ![Tabela de grupos de Werner no Desktop](../assets/potential_structure/walkthrough-depth-pt.png)

3. Compare as 17 soluções originais do grupo 0 com o código abaixo. A lista members contém os identificadores das soluções individuais. Cada solução mantém seu ID de execução, o início da janela e os diagnósticos originais do ajuste. Compare, por exemplo, 0:0 (21 amostras) com 1:0 (31 amostras) e depois a profundidade dos membros com a mediana do grupo. As soluções recuperam 125 m na precisão exibida, embora as janelas e os números de condição sejam diferentes. A amplitude de cerca de 8,4 × 10⁻⁸ m reflete a dispersão numérica nesses dados ideais.

~~~python
import json
from pathlib import Path

review = json.loads(Path("depth.json").read_text(encoding="utf-8"))
group = next(g for g in review["groups"] if g["group_id"] == 0)
print(group["depth_median"], group["depth_span"], group["run_ids"])
for row in review["individuals"]:
    if row["solution_id"] in group["members"]:
        fit = row["solution"]
        print(row["solution_id"], fit["samples"], fit["window_start"],
              fit["depth"], fit["condition"])
~~~

O extra io do Desktop fornece suporte a GeoTIFF e CRS. Para regenerar as duas entradas e as nove capturas, execute **python scripts/check_potential_structure_walkthrough.py OUTPUT** com QT_QPA_PLATFORM=offscreen e um novo diretório de saída.

## Validação reproduzível

tests/test_potential_structure.py verifica fontes analíticas independentes de dipolo, lâmina e número de onda, suporte ausente, ambiguidade, invariância de ordem e ruído. tests/qgis_potential_structure_smoke.py executa o ZIP extraído por Processing e verifica Z e auditoria GeoPackage com MIRAGE 1.4.1. tests/desktop_potential_structure_smoke.py executa tarefas Qt instaladas e exportações EN/ES/PT. scripts/validate_potential_structure.py reutiliza gravimetria Bushveld e magnetometria britânica, verifica hash registrado e documenta projeção/interpolação. Bushveld não informa datum horizontal original: WGS84 é hipótese didática explícita. Observações públicas irregulares são interpoladas linearmente sem equalizar alturas; suas profundidades verificam somente o fluxo de software. Não validam profundidade geológica nem plano comum de observação. Recuperação sintética fornece os testes de precisão numérica.

Fundamentos primários: [Reid e colaboradores (1990), Euler](https://www.reid-geophys.co.uk/wp-content/uploads/2017/11/Reid-et-al-1990.pdf), [Boschetti e colaboradores, análise multiescala](https://www.per.marine.csiro.au/staff/Fabio.Boschetti/papers/Wavelet%20based%20inversion%20of%20gravity%20data.pdf), [tutorial gravimétrico Fatiando](https://www.fatiando.org/tutorials/notebooks/gravity-processing.html). As políticas conservadoras de conexão e agrupamento são escolhas de implementação do TerraWorkbench.

## Capturas e atribuição dos dados

As camadas recebem renderizadores nativos 2D e 3D com Z absoluto. Vínculos aceitos são verdes; candidatos ambíguos são laranja. Configuração do renderizador e exportação geométrica foram verificadas fora de tela; uma cena GPU interativa não foi testada.

![Controles de conexão QGIS](../assets/potential_structure/qgis-pt.png)

![Revisão de robustez no Desktop instalado](../assets/potential_structure/desktop-pt.png)

![Diagnóstico público GRAV por continuação](../assets/potential_structure/GRAV-worms-3d.png)

![Diagnóstico público MAG por continuação](../assets/potential_structure/MAG-worms-3d.png)

As figuras derivam de [Bushveld](https://github.com/fatiando-data/bushveld-gravity), Santiago R. Soler e Leonardo Uieda, CC BY 4.0, originais NOAA/ETOPO1 em domínio público; e da [magnetometria britânica](https://github.com/fatiando-data/britain-magnetic), Fatiando a Terra, CC BY 4.0, contendo materiais do British Geological Survey © UKRI 2021 sob Open Government Licence. A compilação britânica converte explicitamente o datum para WGS84. Aqui foram acrescentados recorte, projeção, interpolação linear, continuação e conexão conservadora. São exemplos de processamento sem profundidade geológica verificada independentemente.

[Solução de problemas · A FFT produz uma borda falsa e oscilações](troubleshooting.md#a-fft-produz-uma-borda-falsa-e-oscilações)
