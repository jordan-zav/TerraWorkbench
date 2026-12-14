# 15. Modelagem e inversão de gravidade e suscetibilidade

[English](../en/15_potential_field_inversion.md) · [Español](../es/15_inversion_potencial.md) · [Português](../pt/15_inversao_potenciais.md)

## Executar uma inversão pequena no QGIS

1. No gerenciador de dependências do TerraWorkbench, instala-se **Inversão 3D opcional** caso faltem SimPEG, discretize ou choclo. Reinicia-se o QGIS. Na Caixa de Ferramentas de Processamento, abre-se **TerraWorkbench → Inversão 3D de campos potenciais**.

2. Carrega-se uma camada de pontos com anomalia numérica, desvio padrão positivo e elevações dos receptores. Para uma grade, reprojeta-se para um SRC projetado em metros se necessário e executa-se **Pixels raster para pontos** na banda de anomalia. Cada ponto recebe a posição e o valor do centro do pixel. Excluem-se os pixels NoData e acrescentam-se as elevações e incertezas do levantamento. Na figura, uma janela de 8 × 8 do raster gravimétrico sintético a partir da coluna e da linha 32, contadas desde zero gera 64 pontos em EPSG:32718.

   ![Conversão da janela gravimétrica de 8 × 8 em pontos no QGIS.](../assets/pt/inv-grid-pt.png)

   *Conversão da janela gravimétrica de 8 × 8 em pontos no QGIS.*

3. Para reproduzir as inversões com canais pontuais, carrega-se [synthetic_survey_points.csv](../../../sample_data/synthetic/synthetic_survey_points.csv) usando easting e northing em EPSG:32718. Conservam-se 453250 ≤ X ≤ 453950 e 8644950 ≤ Y ≤ 8647750 (64 pontos). Usa-se height_m como elevação do receptor, com topografia em branco. Acrescentam-se os desvios padrão constantes do exercício sigma_g = 0,05 mGal e sigma_m = 2 nT. As ferramentas 3D exigem pelo menos cinco observações válidas por conjunto. A omissão de sigma aciona uma estimativa automática. Sem elevação do receptor, usa-se Z da geometria ou 0 para pontos 2D.

4. Seleciona-se **Inversão 3D de densidade gravimétrica (SimPEG)** com gravity_mgal e sigma_g, ou **Inversão 3D de suscetibilidade magnética (SimPEG)** com magnetic_nt e sigma_m. Configuram-se células horizontais de 200 m, verticais de 150 m, profundidade de 600 m, uma célula de preenchimento, limite de 1 000 células ativas e quatro iterações. Usa-se TensorMesh, desativa-se a gravação de sensibilidades em disco para o teste e escolhe-se uma pasta nova para cada execução. Para magnetometria, verifica-se o campo indutor. O exercício mantém os valores padrão. O Processamento espera a componente vertical da gravidade positiva para cima em mGal nos dois formulários gravimétricos. Converte-se o sinal dos dados positivos para baixo antes de vincular o campo.

   ![Inversão gravimétrica com o campo observado e a malha pequena.](../assets/pt/inv-gravity-pt.png)

   *Inversão gravimétrica com o campo observado e a malha pequena.*

   ![Inversão magnética escalar com a mesma geometria.](../assets/pt/inv-magnetic-pt.png)

   *Inversão magnética escalar com a mesma geometria.*

5. Clica-se em **Executar** e acompanha-se o **Registro** do Processamento e a barra de progresso. O progresso avança nos pontos de controle do solver. Para interromper, clica-se em **Cancelar** e aguarda-se a saída da tarefa. O cancelamento é cooperativo e pode deixar a pasta ou arquivos intermediários. Para repetir, escolhe-se uma pasta nova. Se o QGIS indicar falha de execução após o pedido de cancelamento, confere-se a mensagem de cancelamento no registro antes de repetir.

   ![Registro e progresso do Processamento durante a tarefa gravimétrica.](../assets/pt/inv-progress-pt.png)

   *Registro e progresso do Processamento durante a tarefa gravimétrica.*

   ![Registro do Processamento após cancelar a tarefa gravimétrica.](../assets/pt/inv-cancelled-pt.png)

   *Registro do Processamento após cancelar a tarefa gravimétrica.*

6. Ao terminar, abre-se o resultado no [visualizador de inversões](29_visualizador_inversoes.md). A pasta contém um volume VTK, inversion_model.npz, viewer_manifest.json, o CSV de observações, predições e resíduos e inversion_summary.json com o histórico de convergência. Mantêm-se juntos o NPZ e o manifesto. O visualizador cria camadas de cortes no QGIS e pode carregar as de observações e resíduos.

   ![Registro do Processamento após gravar o modelo e os produtos de convergência.](../assets/pt/inv-completed-pt.png)

   *Registro do Processamento após gravar o modelo e os produtos de convergência.*

### Valores padrão do Processamento

| Controle | Valor padrão |
| --- | --- |
| Malha e geometria | TensorMesh, células de 250 m horizontais e 125 m verticais, profundidade de 3 000 m e duas células de preenchimento horizontal. TreeMesh tem dois níveis de refinamento. |
| Limite de células ativas e iterações | 250 000 células ativas e 20 iterações. |
| Regularização escalar | p = 2, zero iterações IRLS e propriedade de referência 0. A norma esparsa p < 2 requer IRLS. |
| Limites | Contraste de densidade de −1,5 a +1,5 g/cm³ e suscetibilidade de 0 a 1 SI. |
| Campo magnético | 50 000 nT, inclinação de 60°, declinação de 0°. O complemento converte a declinação em relação ao norte verdadeiro para a referência da grade no centro do levantamento. |
| Matrizes de sensibilidade | Gravadas em disco por padrão. |

## Preparar o problema

A inversão exige observações, incertezas, coordenadas de receptores, malha, máscara ativa e relação física entre propriedade e resposta. O motor potencial usa metros e elevação positiva para cima. Declarar componente gravimétrica up ou down. Suscetibilidade usa TMI em nT e propriedade SI; o motor integral gravimétrico usa densidade em g/cm³.

Não inverter gravidade observada ou campo magnético total sem definir regional e correções apropriados. regional_prediction é retirado no espaço de dados; reference_model regulariza propriedades. São termos distintos, não substitutos.

## Objetivo e restrições

Uma formulação de referência combina desajuste e regularização:

    φ(m) = ‖Wd (F(m) − d)‖² + β φm(m, mref)

Wd depende de desvios padrão nas unidades dos dados. Escolher sigma arbitrário e depois afirmar que RMS ponderado ≈ 1 certifica ruído instrumental é incorreto. Regularização, beta, norma e referência fornecem informação ou preferências sobre o modelo.

run_potential_field_inversion aceita malha construída ou fornecida, células ativas, limites escalares/por célula, modelo inicial e referência. spatial_property_constraints e build_cell_difference_prior acrescentam hipóteses explícitas. Não derivar restrições geológicas da mesma anomalia e tratá-las depois como evidência independente.

## Discretização e memória

Definir célula, profundidade, padding e topografia antes do ajuste. Um receptor dentro de prisma ativo pode causar problemas físicos ou numéricos. A separação ar/terreno precisa ser coerente com a representação.

Para N dados e M parâmetros, sensibilidade escalar densa exige aproximadamente N × M × bytes_por_elemento. MVI acrescenta três componentes. RAM, disco e matrix_free trocam armazenamento, cálculo e I/O; matrix_free não elimina custo de avaliação nem garante execução mais rápida.

## Execução e exportação

run_inversion_workflow publica NPZ, VTK, CSV de dados e run.json em pasta nova. Conserva observações, sigma, regional, previsão, modelo e histórico. require_data_target pode exigir o objetivo de dados, mas execução concluída não demonstra recuperação geológica.

A saída gravimétrica escalar é contraste de densidade. Suscetibilidade negativa, se permitida, é contraste efetivo sob referência/regional adotados, não automaticamente uma propriedade absoluta medida.

## Geometria conhecida e geometria livre

fit_prism_density e fit_prism_magnetization estimam propriedades de prismas com geometria fixa. Essa condição reduz ambiguidade e difere de recuperar um corpo livre voxel a voxel. apparent_layer_property também condiciona a geometria de camada; estabilização e background devem ser declarados.

Ver [controles standalone](../../guides/technical/standalone_inversion.md), [regularização](../../reference/methods/regularization_conventions.md), [propriedades aparentes](../../reference/methods/apparent_properties.md), [recuperação](../../validation/reports/voxel_recovery_validation.md) e [SimPEG](https://simpeg.xyz/).

## Implementação relacionada

[inversion](../../../terraworkbench_core/inversion.py), [inversion_workflows](../../../terraworkbench_core/inversion_workflows.py), [spatial_constraints](../../../terraworkbench_core/spatial_constraints.py), [regularization_profiles](../../../terraworkbench_core/regularization_profiles.py), [prism_inversion](../../../terraworkbench_core/prism_inversion.py), [apparent_properties](../../../terraworkbench_core/apparent_properties.py)

![Formulário de inversão de suscetibilidade magnética com o campo observado e a elevação do receptor selecionados.](../assets/pt/release120-inversion.png)

![Corte horizontal do modelo sintético de suscetibilidade a 625 m abaixo do topo da malha, no QGIS.](../assets/shared/release120-inversion-map.png)

---

[Índice](README.md) · [Anterior](14_estrutura_profundidade.md) · [Próximo](16_mvi_conjunta.md)
