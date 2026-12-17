# 10. Magnetometria, campo principal e fontes compactas

[English](../en/10_magnetometry.md) · [Español](../es/10_magnetometria.md) · [Português](../pt/10_magnetometria.md)

## Identificar a grandeza de entrada

Campo total, anomalia residual ao IGRF e diferença entre sensores não são intercambiáveis. Subtrair novamente o campo principal de uma anomalia introduz erro de magnitude. Registrar estação-base, data e correções anteriores. Um nome comercial ou histórico do canal não descreve necessariamente seu conteúdo atual.

igrf_field calcula componentes Leste, Norte e Cima, campo total e elementos angulares via ppigrf. Entradas: longitude/latitude geodésicas, altura em quilômetros e data válida para os coeficientes instalados. O Core registra arquivo, hash e intervalo de épocas. Não reprojeta coordenadas nem converte datum vertical automaticamente. [IGRF representa o campo principal](https://www.ncei.noaa.gov/products/international-geomagnetic-reference-field), não anomalias locais.

## RTP, RTE e componentes

Por padrão, a RTP preserva a média da entrada nas células válidas. A saída com média zero é opcional. Na cadeia magnética, a opção afeta a grade RTP publicada; as derivadas e os demais produtos usam a mesma superfície de cálculo.

A redução ao polo ou equador transforma uma anomalia sob hipóteses de direção do campo e magnetização. Uma direção induzida pode ser insuficiente com remanência. Condições que produzem denominadores pequenos exigem estabilização; um mapa simétrico não certifica correção física.

magnetic_components oferece conversão de componentes e reconstrução de TMI a partir de gradientes com direções explícitas. Recuperação de modos fracos e nível médio depende das restrições do método; integrar gradientes não recupera necessariamente um datum absoluto medido. Documentar unidades e componentes não observáveis.

## Produtos de realce

| Produto | Destaque | Limitação |
| --- | --- | --- |
| Derivadas horizontais e THDR | Variação lateral | Sensibilidade a ruído e orientação |
| Derivada vertical | Ondas curtas | Amplifica erros de alta frequência |
| Amplitude do gradiente total | Combinação de gradientes | Não é suscetibilidade |
| Ângulo Tilt, theta e TDX | Contrastes e razões de gradientes | Instabilidade com denominadores pequenos |
| Pseudogravidade | Transformação sob modelo de fonte | Requer hipóteses; não é gravidade medida |

Unidades e restauração de tendência dependem do produto. Preservar uma grade corrigida sem realces como referência da modelagem quantitativa.

## RTP + Ângulo Tilt com contexto do levantamento

Na pilha de filtros, seleciona-se uma grade magnética residual projetada e abre-se **RTP + Ângulo Tilt**. Define-se a extensão final dentro da grade. São usados até 10 km de dados disponíveis ao redor da extensão antes de recortar os dois GeoTIFFs. Uma extensão vazia processa toda a entrada. No modo IGRF automático, usa-se uma data válida do levantamento nos metadados ou informa-se a data explicitamente.

O Ângulo Tilt é dado em graus, positivo para baixo. Usa-se FFT por padrão. **Diferenças centrais** muda apenas as derivadas X/Y. A derivada vertical continua usando FFT. O filtro Butterworth opcional de segunda ordem afeta apenas o Ângulo Tilt. Um corte igual a zero o desativa.

Se o Ângulo Tilt mostrar textura fina, comece com um corte de duas vezes o espaçamento entre linhas. Nesse comprimento de onda o filtro conserva 71% da amplitude, e 97% no dobro do corte. Um corte mais longo limpa mais o mapa e apaga detalhes que os voos resolvem. Para usar o mesmo corte na TGA e na primeira derivada vertical, adicione antes de cada uma **Butterworth passa-baixa** de ordem 2, e conserve a grade e o RTP sem filtro.

![Formulário RTP + Ângulo Tilt com extensão final dentro do RMI de Kemess, diferenças centrais e Butterworth desativado.](../assets/pt/release120-rtp-tilt.png)

No filtro **Ângulo Tilt** independente, seleciona-se a convenção de sinal vertical da grade de referência. A convenção histórica é positiva para cima. A opção positiva para baixo segue a convenção da grade Ângulo Tilt publicada no Search Phase III.

![Formulário de Ângulo Tilt independente com o sinal positivo para baixo selecionado.](../assets/pt/release120-tilt.png)

## Dipolos e objetos compactos

magnetic_dipole_field e fit_magnetic_dipoles fornecem cálculo direto e ajuste local de posições/momentos. Exigem geometria, intervalos iniciais, limites e observações suficientes. Um dipolo ajustado não classifica UXO nem determina risco, material ou idade. Verificar a aproximação frente ao tamanho do objeto e à distância do sensor.

Ver [componentes magnéticas](../../reference/methods/magnetic_component_api.md), [fontes compactas](../../reference/methods/compact_magnetics.md) e [contratos de aquisição](../../guides/technical/standalone_acquisition.md).

RTP e RTE são transformações do campo magnético. A pseudogravidade magnética aplica integração vertical escalonada a uma anomalia reduzida à vertical, como o resultado da RTP. A RTE mantém direções horizontais. Informe a pseudogravidade em unidades interpretativas de escala, a menos que haja calibração independente em unidades de gravidade.

DX, DY, 1VD, 2VD, THDR e TGA se aplicam a qualquer campo potencial. Ângulo Tilt usa por padrão as derivadas X/Y históricas do Harmonica, FFT para Z, sinal positivo para cima e Butterworth desligado. O método X/Y também aceita FFT ou diferenças centrais. Etapas salvas com grav_tilt são executadas com os parâmetros originais positivos para cima. Gere TGA, THDR e Ângulo Tilt em paralelo a partir do mesmo campo ou resultado da RTP. Aplicar um segundo TGA deriva a amplitude e amplifica o ruído.

## Implementação relacionada

[geomagnetism](../../../terraworkbench_core/geomagnetism.py), [magnetic_components](../../../terraworkbench_core/magnetic_components.py), [magnetic_pipeline](../../../terraworkbench_core/magnetic_pipeline.py), [magnetic_products](../../../terraworkbench_core/magnetic_products.py), [compact_magnetics](../../../terraworkbench_core/compact_magnetics.py)

![Ângulo Tilt de Kemess positivo para baixo, com diferenças centrais em X/Y e corte Butterworth de 500 m, no QGIS.](../../guides/images/kemess-visual-pt-08-tilt-result.png)

---

[Índice](README.md) · [Anterior](09_fft_espectros.md) · [Próximo](11_gravimetria.md)

## Suscetibilidade magnética aparente (SI)

Modelo de camada induzida finita: chi(k)=2 exp(k h) T_RTP(k)/[F (1-exp(-k t))], k em rad/m, F em nT, t=1 m por padrão. Para RTP use inclinação 90 e declinação 0; para TMI, informam-se os ângulos relativos ao norte de quadrícula para a RTP interna. Saída SI de contraste com média zero. Use para uma camada plana conhecida; remanência, espessura incerta e inclinações baixas enviesam o resultado. Os ganhos RTP e descendente são limitados separadamente. Blakely (1995), Potential Theory in Gravity and Magnetic Applications.

## Decorrugação (faixas das linhas de voo)

H=1-B_HP(k) C(delta), com C=cos(pi delta/(2 w))^2 dentro da semilargura angular w em torno da normal ao voo e zero fora. O azimute é medido no sentido horário a partir do norte de quadrícula. Suprime faixas de aquisição de comprimento de onda curto paralelas ao voo. Revise a componente removida: feições geológicas paralelas também podem ser perdidas.

## Filtro casado (camada rasa / profunda)

P_j=A_j exp(-2 k h_j); H_j=P_j/(P_rasa+P_profunda). Ajusta potências positivas ao espectro radial. Profundidades zero solicitam ajustes lineares do logaritmo da potência nos terços alto e baixo; revise estas profundidades estatísticas antes de interpretar. Separa regional e residual de conjuntos independentes. Sobreposição espectral e geologia correlacionada impedem separação exata. Spector e Grant (1970), doi:10.1190/1.1440092; Syberg (1972), doi:10.1111/j.1365-2478.1972.tb00619.x.

A amplitude do gradiente total (TGA) é sqrt(DX² + DY² + DZ²), a norma do vetor gradiente. O ângulo Tilt é atan2(DZ, THDR), um ângulo expresso em graus. Outros programas chamam esses produtos de sinal analítico (AS, ASIG) e derivada tilt (TDR). Esses nomes funcionam como termos de busca no catálogo. O nome TGA segue Li (2006); a formulação parte de Nabighian (1972) e Roest et al. (1992). Permanecem o ruído das derivadas e os efeitos de magnetização 3D. As receitas salvas continuam funcionando com os identificadores anteriores.

### Preparação FFT do Ângulo Tilt e da TGA

Na Pilha de filtros, escolha **Histórica** para reproduzir receitas anteriores. **Extensão refletida** permite definir a tendência (−1 nenhuma, 0 média, 1 plano), a extensão percentual por lado e a transição da margem. **Extensão por vizinho com transição** aplica um cosseno ao quadrado em função da distância aos dados válidos. A saída recupera a grade e o NoData originais. A exclusão de borda opcional define como NoData as células dentro da distância indicada e informa a cobertura. A tendência removida não é adicionada aos produtos de derivadas. No Desktop, use preparation com historical, reflect ou nearest. Na CLI use terraworkbench run RECEITA.json --operation potential.prepared_gradient --output RESULTADO, com os parâmetros da [referência da API](../../reference/api/en.md).
