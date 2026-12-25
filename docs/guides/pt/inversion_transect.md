# Revisão de inversão por transecto no QGIS e Desktop

[English](../en/inversion_transect.md) · [Español](../es/inversion_transect.md) · [Português](inversion_transect.md)

## Exercício guiado com dois modelos

Copie as pastas A e B do [exemplo sintético](../assets/transect/example/README.md) para um local com permissão de escrita. Mantenha cada NPZ junto do manifesto e deixe fit.npz em A. O exercício usa modelos e curvas salvos e dispensa a execução do SimPEG.

1. No **QGIS**, abra **Raster → TerraWorkbench → Visualizador de inversões** e carregue A/model.npz. No **Desktop**, use **Profundidade e Inversão 3D → Carregar modelo NPZ** e escolha o mesmo arquivo. Abra a aba **Transecto**. Se a janela for baixa, clique em **Ampliar gráficos** e role a área do gráfico. **Mostrar controles** restaura o formulário.
2. Em **Vértices XY (JSON)** cole [[500000, 8650050], [500800, 8650050]]. Defina **Tolerância transversal** e **Passo de amostragem** em 25 m. Mantenha todas as linhas registradas selecionadas e pressione **Aplicar**. Devem restar oito observações. L10 passa a 8 m do traçado e L20 fica a 120 m, fora da tolerância.
3. Passe o cursor sobre o resíduo positivo a 350 m ou coloque o foco no gráfico e use as setas esquerda e direita. O visualizador deve mostrar **L10-04**. O resíduo é +0,16 mGal e sigma é 0,08 mGal, por isso o gráfico mostra +2. A linha laranja liga o perfil à seção. O ponto laranja localiza a estação original, a 8 m do eixo do transecto.

![QGIS com o resíduo L10-04 ligado ao mapa e à seção](../assets/transect/qgis-linked-pt.png)

4. Clique em **Escolher B** e abra B/model.npz. A e B compartilham uma escala de densidade. B−A tem escala própria centrada em zero. Os três painéis ficam em branco entre 650 e 800 m porque B não possui células ativas nesse trecho. O branco indica NoData. O perfil superior continua mostrando o ajuste registrado de A.
5. Confira a mensagem sobre suporte. O exemplo não inclui diagnóstico de resolução salvo. A posição do cursor e a mudança de densidade entre A e B descrevem outros aspectos da revisão.

![Desktop com A, B, B−A e o trecho final sem cobertura comum](../assets/transect/desktop-compare-pt.png)

Veja também a [comparação no QGIS](../assets/transect/qgis-compare-pt.png) e o [cursor vinculado no Desktop](../assets/transect/desktop-linked-pt.png). As capturas são do QGIS 3.44.12 e do Desktop 1.3.0 executados fora da tela.

## Controles e limites do transecto

Abra um resultado salvo de inversão gravimétrica ou magnética escalar e escolha Transecto. A comparação XY existente continua disponível por Comparar variantes no QGIS. A aba usa o modelo e o ajuste registrados; não executa novamente a inversão. Capture vértices no mapa QGIS e termine com clique direito, ou capture vértices no mapa Desktop e pressione Aplicar. Também é possível inserir uma lista JSON de vértices XY projetados, por exemplo [[0, 0], [100, 0]]. Se o ajuste registrar identificadores de linha, selecione uma linha para seguir a ordem original de aquisição.

Declare a tolerância transversal em metros. Apenas observações originais dentro dessa distância de um segmento finito aparecem. A distância acompanha a polilinha e suas curvas. A visualização conserva os IDs das observações, mostra observado e predito como pontos, barras sigma somente quando sigma foi registrada e resíduo normalizado somente quando sigma existe. Não liga pontos separados nem interpola linhas distantes. Ao passar pelo ponto ou seção, o cursor liga mapa, perfil e observação original. A seção inferior usa valores da célula ativa que contém cada amostra; fora da malha e em células inativas mostra NoData.

Escolha B para ver A, B e B−A na mesma distância e elevação. Propriedade e unidades devem coincidir. Os dois modelos exigem CRS projetados em metros equivalentes, incluindo datum, e metadados compatíveis de datum ou referência vertical declarados. Se ambos omitirem a referência vertical, a interface informa isso. O passo de amostragem é declarado em metros; uma grade visual mais fina não aumenta a resolução da malha. B é amostrado nos centros da visualização de A, e os três painéis mostram somente a área comum ativa e finita. NoData não é preenchido e as malhas não são deslocadas para forçar correspondência.

O painel de suporte permanece indisponível sem transect_support.json ligado por SHA-256 ao NPZ exato. O produtor deve ser matrix_free_resolution.stochastic_linear_resolution para um sistema linear fixo, irrestrito, de densidade ou suscetibilidade escalar, com soluções convergentes e ordem correspondente das células ativas. A diagonal de resolução e o erro de sondagem descrevem suporte nesse sistema. Não representam profundidade de investigação nem incerteza geológica. Não se extrapolam para MVI, IRLS, ajustes não lineares ou runs sem registro.

Para um run linear fixo que cumpra o contrato, passe o resultado inalterado de stochastic_linear_resolution a save_transect_support, com a tolerância CG real e a declaração explícita fixed_unconstrained_linear. O auxiliar cria o registro vinculado uma vez e recusa sobrescrever um registro existente. Preserve na proveniência o operador de sensibilidade, regularização, desvios padrão dos dados, beta e ordem dos parâmetros para reproduzir o cálculo.

As capturas e os testes sintéticos verificam o software. Não comprovam recuperação geológica, QC de campo nem correção do datum vertical dos dados externos.

## Transecto e folha da inversão gravimétrica pequena

1. No visualizador do QGIS, carrega-se a [inversão gravimétrica](../../manuals/pt/15_inversao_potenciais.md). Em **Transecto**, informa-se [[453250, 8646150], [453950, 8646150]] em **Vértices XY (JSON)**. Configuram-se tolerância de 50 m e espaçamento de 100 m e clica-se em **Aplicar**. Aparecem as oito observações dessa linha e o corte vertical.

   ![Ajuste gravimétrico e corte do modelo ao longo do transecto de 700 m.](../images/inv-transect-pt.png)

   *Ajuste gravimétrico e corte do modelo ao longo do transecto de 700 m.*

2. Em **Modelo → Ver em 3D → Seções do volume**, clica-se em **Desenhar cortina no mapa QGIS**. Acrescentam-se os dois vértices do traçado e termina-se com o botão direito. Abre-se **Prancha de seção**. Os controles de exportação PNG e CSV no painel de seções preservam a folha anotada e os valores amostrados em coordenadas físicas.

   ![Folha da cortina com distância acumulada, elevação e localização do traçado.](../images/inv-sheet-pt.png)

   *Folha da cortina com distância acumulada, elevação e localização do traçado.*

## Planos e cortinas no visualizador 3D

Em **Ver em 3D → Seções do volume**, ativam-se de forma independente os planos Leste, Norte e Elevação. O eixo vertical também pode indicar profundidade abaixo do topo da malha. Cada controle deslizante mostra a coordenada física do plano. Pode-se exibir o volume completo ou manter um dos lados de cada plano ativo. Com vários recortes, conserva-se a interseção dos lados escolhidos. O recorte atua sobre as faces das isossuperfícies, os segmentos das setas e os centros dos voxels. A moldura, o terreno e as seções têm controles próprios de visibilidade.

![Três planos ortogonais de suscetibilidade em Cottonwood](../images/cottonwood-3d-planes-pt.png)

Com **Desenhar cortina no mapa do QGIS**, marcam-se os vértices do traçado. O botão direito finaliza o desenho e Esc o cancela. O QGIS transforma os vértices para o SRC projetado em metros declarado pelo modelo. A cortina acompanha as inflexões do traçado e compartilha a rampa de cores, os limites e a opacidade do visualizador.

![Cortina vertical de Cottonwood junto às isossuperfícies](../images/cottonwood-3d-curtain-pt.png)

A **Prancha de seção** apresenta distância projetada acumulada, elevação física, exagero vertical, barra de cores, vértices e azimute de quadrícula, medido no sentido horário a partir do norte da quadrícula. O minimapa localiza o traçado em relação à malha. Os rótulos da prancha seguem o idioma do TerraWorkbench. A exportação oferece a prancha PNG e um CSV com as colunas distance, x, y, z e value. O JSON associado ao CSV registra o SRC, as unidades, o exagero, os vértices e os azimutes.

![Prancha de Cottonwood com rótulos em espanhol, elevação física e localização do traçado](../images/cottonwood-3d-section-sheet-pt.png)

A amostragem é trilinear quando os centros das células ativas vizinhas formam uma grade local regular. Nos limites ou nas transições de tamanho, usa-se o valor da célula que contém a amostra. Para a inclinação e a declinação MVI, usa-se o valor da célula. Fora do volume ativo, o PNG mostra um fundo hachurado e o CSV deixa o valor vazio. O exagero vertical afeta a apresentação e o CSV conserva as elevações físicas.

[Solução de problemas · O modelo fica colado à borda da malha](troubleshooting.md#o-modelo-fica-colado-à-borda-da-malha)
