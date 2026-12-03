# 29. Como visualizar modelos de inversão

[English](../en/29_inversion_viewer.md) · [Español](../es/29_visor_inversiones.md) · [Português](../pt/29_visualizador_inversoes.md)

## Abrir um resultado

Abra Raster → TerraWorkbench → Visualizador de inversões. Escolha o NPZ da inversão. As novas exportações de Processing de gravidade, magnetismo escalar, MVI e conjunta incluem geometria de células, máscara ativa e viewer_manifest.json junto ao NPZ. Mantenha esses arquivos juntos. A mensagem de conclusão também oferece Abrir no visualizador de inversões. Isso abre o modelo salvo sem repetir a inversão nem alterar os arquivos originais.

Um NPZ antigo contendo apenas model e active não permite reconstruir de forma confiável a malha nem o sistema de coordenadas. O visualizador rejeita a falta de geometria. Exporte novamente ou converta explicitamente usando a malha original salva e um CRS declarado. Nunca deduza o CRS pela magnitude das coordenadas. Um CRS ausente permanece não especificado e desativa a seleção no mapa; não representa um lugar na Terra.

## Revisar o ajuste e comparar variantes

Ao final, a mensagem informa se a meta de ajuste foi atingida e se o limite de iterações foi alcançado. Abra o resultado e escolha **Revisar inversão** para ver o registro. O WRMS é o RMS dos resíduos divididos individualmente pelo seu desvio padrão. O χ exibido é o quadrado do WRMS, ou média dos quadrados dos resíduos padronizados, e é comparado com a meta indicada. A inversão conjunta mostra gravimetria e magnetometria separadamente, além do estado de convergência do solver conjunto. Uma execução pode alcançar o limite de iterações e atingir a meta de ajuste.

Confira os desvios padrão usados (mínimo, mediana e máximo), o tratamento da regional ou mediana, o terreno, os tamanhos das células ativas, a profundidade solicitada, a extensão vertical da malha e os limites da propriedade. O Processing ajusta os valores do campo de entrada selecionado. Se a regional ou mediana foi removida antes, consulte a procedência dos dados de entrada. As exportações do núcleo podem registrar previsões regionais fornecidas. Alguns dados podem faltar em resultados antigos.

A aba Ajuste dos dados mostra observado e predito com uma escala física comum. O resíduo tem sua própria escala divergente simétrica e barra. As coordenadas usam quilômetros e o CRS registrado é indicado. O histograma de (observado − predito) / σ inclui linha em zero, curva N(0,1), média, desvio populacional e χ²/N. Observado versus predito apresenta números nos dois eixos, referência 1:1, RMS e R². A incerteza ausente permanece desconhecida e séries de ajuste ausentes são indicadas. Diagnósticos conserva eixos lineares independentes para φd e φm por iteração. Exportar relatório HTML inclui os mesmos gráficos e estatísticas. O ajuste dos dados, por si só, não determina a recuperação do modelo nem sua resolução espacial.

Escolha **Comparar variantes** e selecione outra execução do mesmo levantamento. O visualizador usa a propriedade selecionada e a mesma cota absoluta, extensão do mapa e escala de cor. Os resultados precisam ter a mesma propriedade, unidades e SRC do levantamento, e a cota deve estar dentro das duas malhas. A aba Diagnósticos compara incerteza, profundidade e outros dados registrados em uma tabela completa comum; a aba Convergência mostra os gráficos por iteração. Valores de WRMS calculados com incertezas distintas usam denominadores diferentes.

A revisão recupera os metadados salvos e os dados que podem ser derivados do resultado. Uma malha retangular deduzida da geometria das células não identifica a classe de malha do solver original. Valores ausentes aparecem como um traço com tooltip explicativo; a profundidade solicitada permanece distinta do intervalo vertical da malha.

![Revisão de uma inversão com ajuste e convergência](../assets/pt/inversion_review.png)

## Escolher uma propriedade física

Gravidade mostra contraste de densidade em g/cm3. Magnetismo escalar mostra suscetibilidade efetiva em SI. Resultados conjuntos oferecem ambas as propriedades separadamente. MVI oferece amplitude de suscetibilidade equivalente e componentes cartesianas X, Y e Z em SI, além de inclinação e declinação em graus. São propriedades efetivas do modelo sob as hipóteses da inversão.

X é leste da grade, Y norte da grade e Z para cima. A inclinação é positiva para baixo; a declinação é medida no sentido horário a partir do norte da grade em [0, 360). Um vetor nulo tem ângulos indefinidos (NoData); um vetor puramente vertical também tem declinação indefinida. Essas direções referem-se à grade do levantamento e não acrescentam correção de convergência para o norte verdadeiro.

## Cortes horizontais

Escolha a propriedade e mova o controle de profundidade ou digite uma profundidade numérica. Ela é medida abaixo do topo da malha, não abaixo da topografia variável. Mude para Cota para informar Z absoluto positivo para cima. O controle cobre limites interiores dos centros de célula para evitar a face superior exterior vazia. Cada atualização substitui a camada horizontal atual no grupo do resultado; ao reabrir o visor ou a vista 3D, o grupo existente do resultado é reutilizado. Coordenadas e distâncias estão em metros.

Os GeoTIFF horizontais preservam o CRS do levantamento. Os valores são amostrados nos centros regulares de pixel a partir da célula que contém o ponto, sem interpolação nem médias. Células inativas e pontos fora do modelo são NoData. O espaçamento padrão é a menor largura de célula em cada eixo do corte. Uma malha adaptativa pode repetir o mesmo valor em vários pixels; isso não acrescenta resolução ao modelo.

## Cortes verticais e desenhados

Digite Y e pressione XZ para um corte leste/cota. Digite X e pressione YZ para um corte norte/cota. Selecionar ponto no mapa preenche ambas as coordenadas após transformar do CRS do mapa para o CRS do levantamento. Pressione Desenhar linha de corte, marque vértices sucessivos e termine com clique direito. Esc cancela e restaura a ferramenta anterior do mapa. Vértices idênticos consecutivos são rejeitados.

O corte desenhado segue a distância acumulada em todos os segmentos, não a corda reta entre os extremos. Os GeoTIFF verticais não têm CRS geográfico. Ficam ocultos no mapa geográfico e aparecem no canvas separado de distância local/cota do painel. Seus eixos estão em metros; não podem ser sobrepostos geograficamente como rasters comuns.

Os cortes XZ, YZ e desenhados atualizam um traçado persistente no mapa, com linha escura, borda branca e rótulos A e A' nas extremidades. O GeoPackage e seu estilo são salvos junto aos cortes e incluídos ao salvar o projeto QGIS. Mantenha esses arquivos com o projeto.

A ampliação visual usa reamostragem bilinear; as células exportadas preservam seus valores exatos. GeoRamp abre o editor opcional do estado comum de cor. As mudanças se propagam ao mapa, à seção, às camadas 3D abertas e a todas as legendas.

## Cores e verificação de dados

Os limites automáticos de cor usam os percentis 2–98 % de todo o modelo finito da propriedade e preservam um intervalo entre profundidades. Componentes X/Y/Z MVI usam ±P98 do valor absoluto, sem viés da proporção de sinais. Os extremos permanecem visíveis com cores saturadas. O botão 2–98 % restaura esse padrão. A comparação usa os dois modelos completos para um intervalo robusto comum. Mapa, seção vertical, voxels 3D, seção 3D e legendas compartilham paleta, limites físicos, logaritmo e opacidade. O padrão é uma paleta perceptual sequencial para suscetibilidade e amplitude; componentes MVI com sinal usam RdBu divergente centrada em zero. A densidade usa um padrão divergente simétrico. O arco-íris geofísico permanece como opção. Desmarque Limites automáticos para informar mínimo e máximo, ou use 2–98 % ou arraste os limites laranja do histograma. A aba Cor compacta mantém os controles principais e o histograma visíveis no tamanho padrão do painel. Modelos constantes recebem um intervalo mínimo apenas para desenho. Os rótulos usam três algarismos significativos e marcas intermediárias arredondadas; os valores salvos e o CSV preservam toda a precisão. Estilos QML permanecem junto aos GeoTIFF.

O mapa e o corte vertical têm barras de cor com a mesma função de transferência. Limites MVI com sinal permanecem simétricos ao editar. XZ e YZ mostram distância desde o início e cota absoluta em metros; linhas desenhadas usam distância acumulada. Ajustar seção ao painel limita a vista ao modelo por padrão e mostra o exagero vertical resultante. Edite o exagero para fixar um valor; reative o ajuste automático para acompanhar o painel. A grade privada de apresentação estica apenas a Z visual. Consultas e GeoTIFF/CSV exportados conservam a elevação física.

**Mostrar observações e resíduos (CSV)** lê as tabelas da pasta, mostra os resíduos com sinal no mapa e disponibiliza os pontos observados na árvore de camadas. Escolha **Selecionar resíduo no mapa**, clique em um ponto e leia o valor observado, a previsão e o resíduo (observado menos previsto). Para uma inversão conjunta, ative a camada de resíduos correspondente antes de selecionar. Esc restaura a ferramenta anterior. Tabelas antigas sem previsões mostram esse valor como sem registro.

![Modelo escalar Cottonwood de 50 m salvo no visualizador](../assets/pt/inversion_viewer.png)

Figura 7. Modelo escalar Cottonwood de 50 m salvo, aberto no QGIS Desktop 3.44.12 Windows com perfil isolado. A inversão não foi repetida. O mapa usa coordenadas do levantamento; o canvas vertical, distância local e elevação física. Capturas por APIs de widgets e Qt3D nativo, sem controle do desktop.

## Processing e produtos salvos

Processing → TerraWorkbench → Inversão 3D de campos potenciais → Carregar resultado de inversão cria GeoTIFF Float64 XY, XZ e YZ e seus estilos QML na pasta escolhida; depois adiciona um grupo de resultado. PROPERTY aceita density, susceptibility, amplitude, x, y, z, inclination ou declination; deixe vazio para a primeira propriedade disponível. DEPTH é profundidade abaixo do topo da malha em metros. Nomes de saída existentes são recusados; escolha uma pasta nova. Camadas verticais permanecem ocultas no mapa geográfico.



## Contratos e limites

As células usam limites semiabertos: a face inferior pertence à célula e a superior à seguinte; o limite superior exterior fica fora. Os pixels preservam exatamente o valor Float64 selecionado. A amplitude e os ângulos MVI derivados usam as fórmulas declaradas e aritmética de ponto flutuante. Testes sintéticos cobrem células inativas, fronteiras, larguras adaptativas e linhas com quebras. Os testes offscreen do QGIS comparam cortes congelados G/M/V com uma atribuição independente de células e verificam a gravação e leitura GeoTIFF. Verificam o comportamento do software, não recuperação geológica nem usabilidade medida.

Implementação: [inversion_viewer](../../../terraworkbench_core/inversion_viewer.py). Consulte [convenções de inversão](15_inversao_potenciais.md) e [MVI e modelos conjuntos](16_mvi_conjunta.md).

## Contrato operacional 1.2.0

Carga, comparação e seções executam-se como tarefas canceláveis no plugin; o cancelamento é cooperativo entre operações e não interrompe chamada NumPy/GDAL ativa. Eixos e precisão adaptativa permitem revisão numérica e os controles admitem edição completa. open_result síncrono permanece para scripts; o plugin usa open_result_async. As seções são salvas em viewer-sections e restauradas ao reabrir o projeto. Mantêm-se rasters, estilos, manifesto e NPZ; verificam-se caminhos após mover o projeto. O projeto não é um arquivo portável com todas as fontes.

## Unidades e referências comuns

| Grandeza | Unidade e referência |
| --- | --- |
| X/Y, célula, separação | m; CRS projetado declarado explicitamente |
| Z e altura | m; elevação absoluta positiva para cima, datum vertical declarado; AGL exige terreno compatível |
| Tempo | s; referência GPS/UTC/POSIX declarada e normalização explícita; sem offset presumido |
| Campo / gradiente magnético | nT / nT/m |
| Gravidade / contraste de densidade de inversão | mGal / g/cm3; campos nomeados kg/m3 mantêm kg/m3 |
| Suscetibilidade / MVI | suscetibilidade efetiva SI; campos explícitos _a_m em A/m não são intercambiáveis |
| Direção | graus salvo radianos explícitos; azimute de grade horário do norte de grade; campo/heading geográficos usam norte verdadeiro e conversão explícita por convergência |
| Residual / lag | observado menos previsto; lag positivo toma input(t + lag); falta de suporte permanece null |

Cabeçalhos históricos são preservados; aliases e sidecars de colunas indicam unidades. CRS, offset temporal e datum vertical não são inferidos de magnitudes plausíveis. A profundidade do modelo refere-se ao topo da malha, não ao terreno variável.

## Vista 3D nativa do QGIS

Escolha **Ver em 3D** após carregar um resultado. Selecione propriedade, representação e limiar e pressione **Ver em 3D** no diálogo. A câmera nativa do QGIS permite órbita, zoom e deslocamento. O painel adjunto inclui controle do percentil do limiar, opacidade, exagero vertical, seleção de representação e interruptores das camadas disponíveis. As alterações mantêm o canvas nativo e a câmera; a topologia de isosuperfícies é recalculada de forma assíncrona ao alterar o limiar. Propriedades com sinal usam escala divergente; as demais, sequencial. A legenda mostra os limites físicos.

As isosuperfícies aceitam de um a oito limiares separados por vírgulas. Marching cubes interpola uma amostragem regular por célula contenedora em XYZ reais do levantamento, com Z positiva para cima. Somente cubos com oito amostras ativas finitas contribuem; as superfícies podem permanecer abertas junto a células inativas ou limites da malha. Malhas adaptativas são amostradas no espaçamento escolhido. Cubos que intersectam células inativas registradas são excluídos mesmo com espaçamento grosseiro. Isso não acrescenta resolução à inversão nem garante a topologia em escalas menores que uma célula. Limiares fora do intervalo amostrado não produzem superfície.

Os centros de voxels mostram células ativas com valor maior ou igual ao primeiro limiar, como cubos do tamanho visual escolhido. O passo entre células segue sua ordem armazenada; se o máximo ainda for excedido, índices equidistantes impõem o limite explícito. O diálogo informa quantidades elegíveis e exibidas. As setas MVI usam o limiar e as cores de amplitude; a direção segue X/Y/Z armazenados e o comprimento é amplitude vezes escala vetorial em m/SI. As pontas indicam a direção positiva do vetor. São vetores de suscetibilidade efetiva, não vetores de campo medidos.

O exagero vertical escala a Z visual em torno do centro vertical da malha. Cada GeoPackage persistente contém camadas canônicas terminadas em _xyz com elevações originais e camadas separadas _display para a cena. As camadas visuais registram escala, pivô e fonte canônica como propriedades; não interprete sua Z exagerada como elevação do terreno. A opacidade controla superfícies e o tamanho de voxel controla os cubos. A caixa mostra os limites da malha. A topografia registrada é triangulada quando existe; resultados históricos sem XYZ do terreno não inventam terreno a partir dos receptores. Incluir seção horizontal ativa adiciona um plano colorido na elevação atual (até 100 amostras no maior eixo horizontal).

O cálculo e a gravação GeoPackage rodam em tarefa cancelável. O cancelamento é cooperativo entre chamadas nativas limitadas. Limites: dois milhões de amostras regulares, 100000 triângulos de isosuperfície, 20000 células exibidas e 20000 pontos de terreno. Aumente espaçamento ou passo para malhas grandes. Fontes da cena e QML ficam em viewer-sections junto ao resultado e são restaurados com as camadas do projeto; salve o projeto QGIS para preservar sua vista 3D nativa. Mantenha GeoPackage, projeto e resultado juntos ao movê-los. Declare explicitamente um SRC projetado em metros.

![Cena nativa QGIS 3D de inversão](../assets/pt/inversion_3d.png)

Cena nativa QGIS 3D renderizada por API com perfil isolado. Esta verificação de software não demonstra recuperação geológica nem usabilidade manual.


## Exploração interativa e exportações

Arquivos históricos fit.npz independentes podem guardar coordenadas locais diferentes do CRS do modelo. A tabela de diagnóstico declara o referencial das observações; um referencial não declarado é mantido como registrado e não é publicado como camadas de pontos georreferenciadas. Para usar uma translação documentada, mantenha fit_frame.json junto ao ajuste com schema_version 1, source_file, source_sha256, units "m", translation_m [X, Y, Z] e crs explícito. O hash é verificado antes de transladar uma cópia privada das coordenadas. Não deduza deslocamentos pela magnitude dos valores. As capturas de Cottonwood usam a translação documentada da demonstração original; modelos e previsões não foram editados.

O visualizador agrupa os controles em Modelo, Corte, Seção, Cor e Dados. Arraste o divisor para redimensionar a seção. Cancelar aparece durante carregamento, geração de cortes ou comparação. A profundidade mostra modo, valor e metros. Profundidade anterior, Próxima profundidade e Animar avançam pelo menor espaçamento vertical; a animação aguarda cada corte e para ao fechar o painel.

Mova o cursor sobre mapa ou seção para ler X, Y, Z do levantamento e a propriedade armazenada com suas unidades. As cruzes vinculadas projetam o ponto do mapa na seção ativa; uma polilinha usa o segmento mais próximo. Células inativas ou externas indicam Sem dados. XZ, YZ e polilinha mantêm o traçado A–A' visível. PNG e SVG incluem eixos e legenda. CSV mantém u, v, XYZ do levantamento, identificador da célula e valores com precisão completa; células inativas preservam NaN e identificador −1. Exportar corte horizontal GeoTIFF salva um raster Float64 sem perda com seu SRC e o adiciona ao projeto.

Cor oferece rampas geofísica, sequencial e divergente, opacidade, histograma por número de células e limites dos percentis 2–98 %. A escala logarítmica mostra valores positivos; zero e negativos ficam fora do intervalo exibido. O histograma conta células, não volume. Componentes MVI com sinal mantêm limites simétricos. Esses controles alteram apenas a apresentação; não modificam valores de inversão salvos.

Em 3D, escolha X, Y ou Z para o plano de corte móvel. A posição aparece imediatamente em metros, mesmo antes de movê-lo. Barras aparecem apenas para camadas de modelo e seção visíveis. O terreno sombreado tem mais contraste no fundo escuro. Vistas superior, norte, leste e isométrica e Redefinir câmera restauram enquadramentos conhecidos. A escala é avaliada no alvo da câmera e é aproximada em perspectiva. Capturar imagem 3D salva pixels Qt3D nativos, barras visíveis e escala aproximada. A captura anotada usa vínculos PyQt3D compatíveis; sem eles abre a exportação nativa do QGIS. A geometria canônica _xyz permanece intacta. O plano móvel é transitório. As atualizações conservam provedores anteriores até os carregadores nativos terminarem para fechar com segurança cortes móveis e mudanças de representação.

![Controles de cor e histograma da propriedade](../assets/pt/inversion_color.png)

![Diagnósticos registrados do solver](../assets/pt/inversion_diagnostics.png)

As capturas usam o resultado salvo de demonstração Cottonwood de 50 m. Fonte: [dados geofísicos aerotransportados do Governo do Canadá](https://open.canada.ca/data/en/dataset/1ea0ac61-86a7-5a0c-a3ea-c3967ffde147), Open Government Licence – Canada, conforme a proveniência preservada. A incerteza suposta é uma entrada de demonstração. A inversão não foi repetida para estas capturas.

---

[Conteúdo](README.md) · [Anterior](28_evidencias_publicacao.md)

[Profundidade de fontes e layouts de campanha](30_interpretacao_mapas.md)


Cada seção é limitada a dois milhões de pixels antes da alocação; Pixel spacing ou RESOLUTION do Processing podem ser aumentados explicitamente. Amostragem mais grossa seleciona a célula contenedora sem interpolar.


A opacidade do terreno começa em 45 % e tem controle próprio, independente da opacidade do modelo. Ela é mantida ao alternar isosuperfícies, voxels e setas MVI. Sem terreno registrado, o controle desabilitado explica a causa. Controles desabilitados de paleta, logaritmo e vetores também explicam seus requisitos de propriedade ou representação. A unidade de cada barra aparece acima da paleta; abaixo ficam apenas marcas arredondadas e separadas, incluindo zero em intervalos com sinal. Os limites exatos continuam disponíveis nos controles e na dica.

A comparação preserva a paleta escolhida, as classes externas do GeoRamp, a opacidade e a escala logarítmica. Os limites automáticos usam os dois modelos completos; os manuais permanecem fixos. Alterar o intervalo comum mantém as posições relativas das classes personalizadas.

![Comparação do mesmo resultado preservado para revisar o diálogo e a escala comum](../assets/pt/inversion_compare.png)

![Centros de voxels sob terreno semitransparente](../assets/pt/inversion_voxels.png)

![Setas MVI coloridas por amplitude](../assets/pt/inversion_vectors.png)

![Seção 3D móvel com coordenada física e unidades](../assets/pt/inversion_section3d.png)


O projeto QGIS conserva o modelo, as camadas exportadas da cena e as seções 2D. As janelas 3D nativas do TerraWorkbench pertencem à sessão e são omitidas ao salvar: após reabrir, abre-se o Visualizador de inversões e escolhe-se Ver em 3D para reconstruir uma vista nativa sob demanda. Isso evita a restauração insegura de fontes vetoriais nativas no QGIS 3.44.12. Projetos existentes com vistas TerraWorkbench serializadas devem ser salvos como uma nova revisão com essas vistas fechadas antes de reabrir o visualizador; o projeto original é preservado.
