# 13. Radiometria gama, espectros e radônio

> **Validado com levantamentos aéreos** · A cadeia conectada de janelas do IAEA-TECDOC-1363 foi testada em Hydraulic. K, eU e eTh em linha apresentaram r > 0,994 com o radônio fornecido e a receita narrativa a 110 m. Em Tellus A9, a interpolação das concentrações publicadas foi validada contra as grades oficiais de 50 m (r de K/eU/eTh = 0,9903/0,9979/0,9924). O radônio ascendente requer calibração específica da aeronave. NASVD de 256/1024 canais faz parte do fluxo espectral independente.

[English](../en/13_radiometry.md) · [Español](../es/13_radiometria.md) · [Português](../pt/13_radiometria.md)

## Produtos e observações

Concentrações K, eU e eTh, taxas de contagem e espectros por canal são entradas diferentes. K costuma ser expresso em porcentagem; eU/eTh, em ppm equivalentes sob hipóteses de calibração e equilíbrio. Um RGB sozinho não preserva incerteza nem escala necessariamente comparável entre campanhas.

radiometry oferece razões seguras, taxa de dose terrestre, fator F, ternários e QC. O ternário usa K em vermelho, eTh em verde e eU em azul; registrar percentis e normalização. Razões exigem suporte suficiente no denominador. safe_ratio e limiares acumulativos evitam interpretar divisões por valores quase nulos como enriquecimento seguro.

## Calibrar contagens

1. Identificar integração temporal, tempo vivo e correções anteriores.
2. Aplicar o modelo pertinente de tempo morto ou vivo sem dupla correção.
3. Estimar e retirar fundos de instrumento, cósmico e radônio com calibração adequada.
4. Resolver mistura de janelas/espectros com matriz de resposta calibrada.
5. Corrigir altura para uma referência justificada.
6. Converter em concentrações e propagar incerteza sob hipóteses declaradas.

Para detector não paralisável, a correção de tempo morto é n = m/(1 − τm). Falha quando o denominador não é positivo. live_time_correction é diferente: exige tempo vivo medido e taxas normalizadas ao intervalo. Não combinar ambas rotineiramente.

## Trabalho aéreo conectado

Use um trabalho conectado para a redução ordenada de janelas gama aéreas. A receita vincula QC dos canais, tempo vivo ou morto, fundos da aeronave e cósmico, radônio atmosférico, separação Compton, atenuação STP, concentrações, dose, razões, nivelamento e grade. Informe os coeficientes de calibração do levantamento e confira as unidades de saída. A mesma receita revisada é executada a partir da base e do Processing. [Radiometria aérea conectada no QGIS](../../guides/pt/radiometry_workflow.md).

A etapa de altura aceita STP efetiva em metros, altura radar com temperatura e pressão em kPa/hPa, ou altura radar com temperatura e altitude de pressão ISA. A correção de altura mantém cps, as concentrações usam % e ppm, a dose usa nGy/h e as razões usam 1 ou ppm/%. Aplique limiares explícitos por elemento antes das razões pontuais ou acumuladas. Hann ou Savitzky–Golay ao longo da linha reduzem aliasing antes da interpolação (IAEA §§7.3 e 7.5). A grade conectada combina K, eTh e eU em vermelho, verde e azul com P2–P98, equalização ou limites físicos. O GeoTIFF RGBA incorpora o histórico completo e a receita com as versões revisadas. O canal alfa segue o suporte comum.

![Grade ternária de K, eTh e eU com suavização ao longo da linha e curvatura mínima](../assets/pt/connected-radiometry-ternary.png)

## Espectros e covariância

energy_rebin e fit_energy_calibration tratam escala energética e redistribuição de bins. Integrar janelas exige limites energéticos e tratamento de covariância. fit_full_spectrum e spectral_unmix resolvem modelos distintos; documentar padrões, unidades, fundo e restrições.

NASVD e MNF reduzem ruído sob hipóteses estatísticas. Suavizar não cria informação energética; avaliar viés de amplitude, covariância e componentes negativas. fit_radiometric_response e radiometric_concentrations precisam de padrões e resposta instrumental pertinentes. Não existe sensibilidade universal para todo detector.

## Radônio: alcance real

Há correções por detector ascendente, janelas calibradas, espectro completo e proxy temporal com detectores emparelhados. Coeficientes e fundos exigem calibração; correlação ou solução algébrica não demonstram reconstrução atmosférica completa em campo. Examinar qui-quadrado, resíduos espectrais, componentes negativas e estabilidade temporal.

Padrões de laboratório e simulações não substituem condições aéreas, pressão, umidade, altura e geometria do sistema. Os relatórios existentes preservam essas limitações.

Leituras: [IAEA-TECDOC-1363](https://www-pub.iaea.org/MTCD/Publications/PDF/te_1363_web.pdf), [contratos de calibração e radônio](../../validation/reports/2d_extensions.md), [métodos implementados](../../reference/methods/core_implementation_scope.md) e [campanha pública](../../validation/reports/public_processing_benchmark.md). A IAEA fornece contexto metodológico, não valida automaticamente coeficientes ou código locais.

## Implementação relacionada

[radiometry](../../../terraworkbench_core/radiometry.py), [survey_job_radiometry](../../../terraworkbench_core/survey_job_radiometry.py), [radiometric_calibration](../../../terraworkbench_core/radiometric_calibration.py), [radiometric_spectra](../../../terraworkbench_core/radiometric_spectra.py), [radiometric_radon](../../../terraworkbench_core/radiometric_radon.py), [radon_corrections](../../../terraworkbench_core/radon_corrections.py)

![Formulário de qualidade radiométrica com o potássio sintético de entrada, o mínimo esperado e a saída JSON.](../assets/pt/release120-radiometry.png)

---

[Índice](README.md) · [Anterior](12_terreno_isostasia.md) · [Próximo](14_estrutura_profundidade.md)
