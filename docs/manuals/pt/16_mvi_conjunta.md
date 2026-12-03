# 16. MVI, inversão conjunta e hipóteses estruturais

[English](../en/16_mvi_joint_inversion.md) · [Español](../es/16_mvi_conjunta.md) · [Português](../pt/16_mvi_conjunta.md)

## Diferenças em relação à suscetibilidade escalar

MVI permite componentes vetoriais de magnetização efetiva em vez de fixar a direção ao campo indutor. Aumenta parâmetros e ambiguidade. Melhor ajuste pode refletir maior flexibilidade, não direção geologicamente correta.

A representação cartesiana usa componentes por eixo. A esférica separa amplitude e ângulos e introduz dificuldades na amplitude nula e nos polos. Ao comparar/exportar, verificar se o campo é suscetibilidade efetiva SI ou magnetização A/m; nomes históricos sem sufixo mantêm convenções de compatibilidade documentadas.

## Controles do solver

Para uma fonte magnética isolada e com boa cobertura, a MVI pode localizar o corpo de alta amplitude, com incerteza nas direções dos seus voxels. A MVI estima a magnetização total, que soma a magnetização induzida e a remanente. Na esfera sintética, a direção ponderada pela amplitude do corpo recuperado ficou a cerca de 20° do vetor verdadeiro com regularização por componentes e a 33° com regularização por amplitude. Comece com a opção por componentes do QGIS, use incertezas de medição e compare tamanhos de célula e origens da malha antes de interpretar as direções. Com restrições geológicas independentes, teste a formulação esférica ou um modelo limitado ao volume da fonte.

Regularização vetorial, de amplitude ou por componentes impõe priors distintos. O esquema esférico possui etapa cartesiana e regras de carta para amplitude zero/polos. Azimute indefinido em um polo não é direção determinada.

Escalar amplitude SI e ângulos em radianos afeta o solve interno. Diagnósticos distinguem resíduos CG brutos e escalados; satisfazer um não implica satisfazer o outro. IRLS adaptativo é a referência do Core; estratégias com pesos congelados permanecem diagnósticos experimentais e podem esgotar orçamentos.

## Inversão conjunta

run_joint_cross_gradient_inversion combina gravidade e magnetometria com penalização de gradiente cruzado. Favorece relações estruturais sob o peso escolhido, mas não impõe relação petrofísica única. Regiões sem gradiente também afetam a interpretação do acoplamento.

Cada conjunto precisa de sigma, regional, componente e unidades próprios. Examinar os desajustes separadamente: soma baixa pode ocultar um conjunto mal explicado. Distinguir objetivo de dados, tolerância CG e critério externo de mudança de modelo. O Hessiano Gauss–Newton do gradiente cruzado e o modo histórico estabilizado mantêm diferenças de receita.

## Comunicar o estado atual

Relatórios do repositório incluem testes sintéticos, comparações e casos de recuperação reprovados. Não resumir como MVI resolvida ou inversão 3D encerrada. Geometria conhecida e voxels livres respondem a perguntas distintas.

Antes de interpretar, comparar modelos iniciais, referências, pesos estruturais, limites e resolução em um desenho previamente fixado. Reservar observações/geometrias para avaliação final. Mapas de resíduos, direção e amplitude devem acompanhar estados de convergência e limites físicos.

Ver [MVI esférica](../../reference/methods/spherical_mvi.md), [estabilidade](../../validation/reports/mvi_stability.md), [IRLS](../../validation/reports/lagged_irls.md), [sensibilidade externa](../../validation/reports/mvi_outer_sensitivity.md), [aceitação](../../validation/reports/mvi_acceptance.md) e [diagnóstico causal](../../validation/reports/mvi_causal_diagnosis.md).

## Implementação relacionada

[spherical_mvi](../../../terraworkbench_core/spherical_mvi.py)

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

![Formulário de inversão vetorial magnética com o campo observado, a elevação do receptor e os limites do modelo.](../assets/pt/release120-mvi.png)

![Corte horizontal da amplitude sintética MVI a 625 m abaixo do topo da malha, no QGIS.](../assets/shared/release120-mvi-map.png)

---

[Índice](README.md) · [Anterior](15_inversao_potenciais.md) · [Próximo](17_resolucao_incerteza.md)
