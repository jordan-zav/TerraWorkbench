# 24. Interface QGIS, formulários, idiomas e capturas

[English](../en/24_qgis_gui.md) · [Español](../es/24_gui_qgis.md) · [Português](../pt/24_interface_qgis.md)

## Entradas da interface

No QGIS, abra Raster → TerraWorkbench → **TerraWorkbench — Processos geofísicos…**. O mesmo menu oferece o explorador de bases, o **Fluxo de trabalho TerraWorkbench**, as dependências e a base de conhecimento. Também é possível abrir o painel em Exibir → Painéis → **Fluxo de trabalho TerraWorkbench**.

O centro de processos reúne o provedor QGIS e o catálogo avançado do Core. Em **Executar fluxo salvo… → Editor de grafos**, podem-se conectar operações, validar as dependências e salvar ou executar a receita resultante. O [capítulo de API e fluxos](25_api_fluxos.md#editor-visual-de-processos-core) descreve o editor e sua relação com a CLI. O explorador abre workspaces, seleciona bases/canais, mostra páginas e perfis e aplica filtros de visualização. A pilha de filtros do painel trabalha com rasters. Esses espaços não representam os mesmos tipos de dado nem compartilham todos os parâmetros.

A disponibilidade é específica por processo. Algumas APIs têm formulário próprio; outras usam editor avançado. Uma função fora do registro ainda exige Python ou coordenação explícita.

## Prancha rápida

O botão **Prancha rápida**, no cabeçalho do painel, usa a camada ativa no QGIS. Um raster regular local de uma banda é exportado diretamente. Para pontos ou linhas de levantamento, é possível revisar o campo numérico e o tamanho de célula sugeridos. Cada vértice de uma linha recebe o valor do campo da feição. A ferramenta interpola as amostras por curvatura mínima multinível e adiciona o GeoTIFF estilizado ao projeto.

A prancha usa o estilo conforme o nome da camada, o idioma do TerraWorkbench, a orientação automática e a data de aquisição quando consta nos metadados. A convergência e o norte magnético exigem um SRC projetado verificável. O PNG abre no visualizador do sistema. Cada execução cria uma pasta nova na pasta de saída configurada ou ao lado do projeto salvo. Se o projeto ainda não foi salvo e não há pasta de saída configurada, abre-se um seletor de pasta.

## Fluxo com uma grade

1. Importar GRD ou outro raster e revisar a conversão de trabalho.
2. Confirmar camada, unidades, SRC e máscara.
3. Escolher operação e revisar parâmetros.
4. Executar para nova saída; inspecionar diferenças e bordas.
5. Salvar receita e produtos para repetir a sequência.

Pasta de saída vazia pode usar temporários de Processing. Uma pasta escolhida cria contexto de execução e preserva receita/intermediários conforme a ferramenta. Receita não certifica que a próxima execução recebeu os mesmos bytes.

## Sombreamento rápido

Selecione um raster de banda única e clique em **Sombreamento**, junto de **Pasta de trabalho** no Fluxo de trabalho TerraWorkbench. O menu de contexto do raster oferece as mesmas opções. O botão aplica a paleta geofísica clássica do GeoRamp entre os percentis 2 e 98 das amostras válidas e insere o sombreamento em tempo real do QGIS sobre o raster, sem criar arquivos. Clique novamente para ocultar ou mostrar o efeito. O menu permite mudar o azimute, a altura, a intensidade (×0,5, ×1, ×2 ou ×4) e a paleta (clássica ou cinza). O padrão é azimute de 315°, altura de 45° e mesclagem Multiplicar com 34% de opacidade.

**Calcular sombreamento…** grava um GeoTIFF Float32 com a geometria e o NoData da entrada. O azimute é medido a partir do norte no sentido horário. Use os atalhos de bússola, selecione vários azimutes para criar saídas individuais ou selecione **Combinado (multidirecional)** para calcular a média aritmética com peso 1/N para cada uma das N direções escolhidas. O cálculo é executado em segundo plano. Os resultados entram no grupo da camada e são gravados na pasta de trabalho do projeto ou na pasta temporária do QGIS. Cada GeoTIFF registra a origem, os ângulos, os pesos e o fator z efetivo.

O fator z automático é tan(30°) dividido pelo percentil 90 das magnitudes finitas do gradiente por unidade de coordenada horizontal, calculadas com o tamanho da célula. Se esse percentil for zero, usa o percentil 90 dos gradientes positivos. Uma grade plana usa um fator igual a um. O efeito visual estima os gradientes em blocos de células nativas contíguas. Multiplicar toda a grade por uma constante positiva divide o fator automático pela mesma constante. O cálculo também aceita um fator explícito.

## Formulários avançados

Formulários usam assinaturas reais, rótulos escritos nos três idiomas e validadores. Valores físicos obrigatórios não são inventados. Arrays podem vir de NPZ por @nome ou objeto JSON $array. Revisar forma, dtype, unidades e comprimento; inspecionar cabeçalho não carrega nem valida toda a física.

NPZ não permite objetos pickle. Existem orçamentos de JSON/arrays e os trabalhos conservam manifest.json e arrays.npz. Erros originais dos motores podem estar em inglês. IDs de API, chaves de receitas e nomes dos canais permanecem estáveis ao mudar idioma.

## Capturar sem controlar a área de trabalho

ui.evidence_api exige QApplication real na plataforma offscreen. Isolar perfil e QSettings antes dos widgets evita alterar preferências do usuário. capture_widget salva widget real em PNG novo; capture_workspace abre base existente e espera a pré-visualização. Plataformas desktop e sobrescritas são rejeitadas.

![Synthetic CC0 survey / datos sintéticos / dados sintéticos](../assets/pt/workspace_canada.png)

Figura 5. Captura offscreen real dos dados sintéticos CC0 incluídos. Documenta integração da base com a interface usando valores artificiais, sem inversão de levantamento de campo nem validação geológica. O nome histórico da imagem permanece para compatibilidade dos links.

Renderização offscreen não substitui testes de acessibilidade, interação e apresentação em cada desktop suportado. O motor não precisa de uma janela visível para executar.

Ver [guia da interface](../../guides/technical/geophysical_workbench_gui.md), [localização](../../guides/technical/localization.md), [API de capturas](../../guides/technical/api_evidence.md) e [catálogo QGIS](../../reference/catalogues/pt/qgis.md).

![Leitor real dos 28 capítulos capturado pela API offscreen. O idioma do leitor não altera as preferências globais do usuário.](../assets/pt/manual_completo.png)

Figura 6. Leitor real dos 28 capítulos capturado pela API offscreen. O idioma do leitor não altera as preferências globais do usuário.

---

[Índice](README.md) · [Anterior](23_integracao_experimentos.md) · [Próximo](25_api_fluxos.md)

## Referências de integração com o QGIS

- [Estrutura da interface](../../../ui/README.md)
- [Integração com o QGIS](../../../qgis_plugin/README.md)
- [Recursos de identidade visual do plugin](../../../assets/branding/README.md)
