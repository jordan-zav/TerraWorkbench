# Processamento magnético com uma receita

![Fluxo magnético com controle de cruzamentos, retorno após o micronivelamento e inversão conforme a remanência](../images/pt-workflow-magnetic.svg)

[English](../en/magnetic_processing.md) · [Español](../es/magnetic_processing.md) · [Português](../pt/magnetic_processing.md)

Partir de geometria, relógio, calibração e linhas de controle revisados. Os valores mostrados ilustram o formulário; não são parâmetros recomendados para outro levantamento.

O CSV de pontos sintéticos incluído não contém relógio de aquisição, data nem controles aceitos. A cadeia completa exige um levantamento com esses dados.

As capturas mostram a interface usada no exemplo. Siga os nomes de controles e camadas indicados no texto.

## Usar a cadeia guiada

No trabalho conectado, selecione **Magnetometria** e clique em **Adicionar cadeia guiada…**. Indique se o IGRF já foi removido do campo de entrada. Informe a inclinação revisada do campo para propor RTP ou RTE quando seu valor absoluto é inferior a 20°. Se for necessário micronivelar, marque a etapa para habilitar a segunda interpolação.

A lista indica a ordem e o objetivo de cada etapa. Uma etapa com canal ou requisito ausente fica desmarcada e informa o que falta. Clique em **Revisar etapas selecionadas** e confira os canais e parâmetros propostos. Cada formulário mostra o progresso e exige confirmação antes de **Aceitar etapa**. **Pular** recalcula as propostas para as etapas restantes. **Parar** permite manter as etapas aceitas ou descartar as adições do guia. Salve e execute a receita revisada no trabalho conectado.

![Lista ordenada de etapas no exemplo de gravimetria](../images/guided-pt-list.png)

![Revisão de uma etapa no exemplo de gravimetria](../images/guided-pt-step.png)

## Etapas manuais

1. Escolher Ferramentas > Trabalho conectado do levantamento… e informar um nome de receita. Usar Adicionar etapa… e conferir canais de entrada e referências às etapas anteriores.

   ![1. Processamento magnético com uma receita](../images/pt-recipe.png)

2. Escolher QC de voo na lista de operações e clicar em Adicionar etapa…. Conferir Canal de relógio, Canal de linha de navegação e Intervalo máximo (s) antes de aceitar os parâmetros revisados.

   ![2. Processamento magnético com uma receita](../images/pt-step-qc.png)

3. Adicionar Remover IGRF por data. Conferir Canal de data (opcional) e Altitude absoluta (m); usar altura elipsoidal e evitar remover duas vezes a mesma referência.

   ![3. Processamento magnético com uma receita](../images/pt-step-igrf.png)

4. Adicionar Nivelar com controles aceitos após aceitar as linhas de controle no mapa. Conferir Máscara de controles revisados e revisar os resíduos dos cruzamentos após executar.

   ![4. Processamento magnético com uma receita](../images/pt-step-level.png)

5. Adicionar **Interpolar todo o levantamento** e depois **Micronivelamento direcional**. Selecionar a **Grade de apoio** e verificar o azimute das linhas. Os [critérios de micronivelamento](../../manuals/pt/07_nivelamento_interpolacao.md#micronivelamento) indicam como escolher o tamanho inicial da célula a partir do espaçamento entre linhas.

   ![5. Processamento magnético com uma receita](../images/pt-step-microlevel.png)

6. Adicione **Filtro de grade (magnetometria ou gravimetria)** e selecione **RTP — Redução ao polo (IGRF-14 / manual, estabilizada)** em **Produto da grade**. Para RTP manual, defina o modo de campo como 0 e informe a inclinação (positiva para baixo) e a declinação (no sentido horário a partir do norte geográfico). Revise o sinal e os efeitos de borda.

   ![6. Processamento magnético com uma receita](../images/pt-step-filter.png)

7. Clicar em Salvar receita e Executar cadeia revisada. Em Camadas, conferir os nomes dos canais e o sufixo que distingue os grupos ao repetir a receita.

   ![7. Processamento magnético com uma receita](../images/en-chain-groups.png)

   *Captura histórica de duas execuções da mesma receita magnética BAS. O segundo grupo mostra o sufixo (2). Os nomes das camadas correspondem à receita anterior.*

O Fluxo de trabalho TerraWorkbench nomeia os produtos **base > filtro > filtro** com os nomes curtos dos operadores na ordem de execução. Uma grade chamada RMI, por exemplo, gera **RMI > RTP > Ângulo Tilt**. Ao renomear uma grade intermediária, esse nome vira a base dos filtros seguintes. Abra **TerraWorkbench → Ver histórico de processamento** no menu da camada raster para conferir entradas, parâmetros e avisos.

[← Índice de fluxos](README.md) · [Manual](../../manuals/pt/README.md)

## Suscetibilidade magnética aparente (SI)

Usar uma grade reduzida ao polo ou informar os ângulos do campo para a redução interna da intensidade magnética total. Definir a espessura da camada e a altura do sensor antes de estimar a [suscetibilidade aparente](../../manuals/pt/10_magnetometria.md#suscetibilidade-magnética-aparente-si).

## Decorrugação (faixas das linhas de voo)

Informar o azimute das linhas de voo, aplicar a [decorrugação](../../manuals/pt/10_magnetometria.md#decorrugação-faixas-das-linhas-de-voo) e verificar se a componente removida contém feições geológicas alinhadas com elas.

## Filtro casado (camada rasa / profunda)

Aplicar o [filtro casado](../../manuals/pt/10_magnetometria.md#filtro-casado-camada-rasa--profunda) à grade magnética, revisar as profundidades ajustadas e comparar as saídas rasa e profunda.

[Solução de problemas · A RTP produz faixas em baixa inclinação](troubleshooting.md#a-rtp-produz-faixas-em-baixa-inclinação)
