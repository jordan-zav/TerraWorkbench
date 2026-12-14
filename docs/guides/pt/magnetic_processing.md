# Processamento magnético com uma receita

[English](../en/magnetic_processing.md) · [Español](../es/magnetic_processing.md) · [Português](../pt/magnetic_processing.md)

Partir de geometria, relógio, calibração e linhas de controle revisados. Os valores mostrados ilustram o formulário; não são parâmetros recomendados para outro levantamento.

O CSV de pontos sintéticos incluído não contém relógio de aquisição, data nem controles aceitos. A cadeia completa exige um levantamento com esses dados.

As capturas mostram a interface usada no exemplo. Siga os nomes de controles e camadas indicados no texto.

1. Escolher Ferramentas > Trabalho conectado do levantamento… e informar um nome de receita. Usar Adicionar etapa… e conferir canais de entrada e referências às etapas anteriores.

   ![1. Processamento magnético com uma receita](../images/pt-recipe.png)

2. Escolher QC de voo na lista de operações e clicar em Adicionar etapa…. Conferir Canal de relógio, Canal de linha de navegação e Intervalo máximo (s) antes de aceitar os parâmetros revisados.

   ![2. Processamento magnético com uma receita](../images/pt-step-qc.png)

3. Adicionar Remover IGRF por data. Conferir Canal de data (opcional) e Altitude absoluta (m); usar altura elipsoidal e evitar remover duas vezes a mesma referência.

   ![3. Processamento magnético com uma receita](../images/pt-step-igrf.png)

4. Adicionar Nivelar com controles aceitos após aceitar as linhas de controle no mapa. Conferir Máscara de controles revisados e revisar os resíduos dos cruzamentos após executar.

   ![4. Processamento magnético com uma receita](../images/pt-step-level.png)

5. Adicione **Interpolar todo o levantamento** e depois **Micronivelamento direcional**. Selecione a **Grade de apoio** e confira o azimute das linhas. O trabalho conectado sugere 3,75 vezes o espaçamento medido entre linhas de produção na transversal e 12,5 vezes na longitudinal. Arredonda aos 50 m mais próximos, com mínimo de 50 m. Sem espaçamento medido, sugere 750 m na transversal e 2 500 m na longitudinal. Confira esses valores iniciais com a geometria do levantamento e a componente removida.

   ![5. Processamento magnético com uma receita](../images/pt-step-microlevel.png)

6. Adicione **Filtro de grade (magnetometria ou gravimetria)** e selecione **RTP — Redução ao polo (IGRF-14 / manual, estabilizada)** em **Produto da grade**. Para RTP manual, defina o modo de campo como 0 e informe a inclinação (positiva para baixo) e a declinação (no sentido horário a partir do norte geográfico). Revise o sinal e os efeitos de borda.

   ![6. Processamento magnético com uma receita](../images/pt-step-filter.png)

7. Clicar em Salvar receita e Executar cadeia revisada. Em Camadas, conferir os nomes dos canais e o sufixo que distingue os grupos ao repetir a receita.

   ![7. Processamento magnético com uma receita](../images/en-chain-groups.png)

   *Captura histórica de duas execuções da mesma receita magnética BAS. O segundo grupo mostra o sufixo (2). Os nomes das camadas correspondem à receita anterior.*

O Fluxo de trabalho TerraWorkbench nomeia os produtos **base > filtro > filtro** com os nomes curtos dos operadores na ordem de execução. Uma grade chamada RMI, por exemplo, gera **RMI > RTP > TDR**. Ao renomear uma grade intermediária, esse nome vira a base dos filtros seguintes. Abra **TerraWorkbench → Ver histórico de processamento** no menu da camada raster para conferir entradas, parâmetros e avisos.

[← Índice de fluxos](README.md) · [Manual](../../manuals/pt/README.md)

## Suscetibilidade magnética aparente (SI)

Modelo de camada induzida finita: chi(k)=2 exp(k h) T_RTP(k)/[F (1-exp(-k t))], k em rad/m, F em nT, t=1 m por padrão. Para RTP use inclinação 90 e declinação 0; para TMI, informam-se os ângulos relativos ao norte de quadrícula para a RTP interna. Saída SI de contraste com média zero. Use para uma camada plana conhecida; remanência, espessura incerta e inclinações baixas enviesam o resultado. Os ganhos RTP e descendente são limitados separadamente. Blakely (1995), Potential Theory in Gravity and Magnetic Applications.

## Decorrugação (faixas das linhas de voo)

H=1-B_HP(k) C(delta), com C=cos(pi delta/(2 w))^2 dentro da semilargura angular w em torno da normal ao voo e zero fora. O azimute é medido no sentido horário a partir do norte de quadrícula. Suprime faixas de aquisição de comprimento de onda curto paralelas ao voo. Revise a componente removida: feições geológicas paralelas também podem ser perdidas.

## Filtro casado (camada rasa / profunda)

P_j=A_j exp(-2 k h_j); H_j=P_j/(P_rasa+P_profunda). Ajusta potências positivas ao espectro radial. Profundidades zero solicitam ajustes lineares do logaritmo da potência nos terços alto e baixo; revise estas profundidades estatísticas antes de interpretar. Separa regional e residual de conjuntos independentes. Sobreposição espectral e geologia correlacionada impedem separação exata. Spector e Grant (1970), doi:10.1190/1.1440092; Syberg (1972), doi:10.1111/j.1365-2478.1972.tb00619.x.
