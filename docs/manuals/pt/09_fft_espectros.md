# 9. FFT, continuação, derivadas e análise espectral

[English](../en/09_fft_spectra.md) · [Español](../es/09_fft_espectros.md) · [Português](../pt/09_fft_espectros.md)

## Amostragem e preparação

A FFT 2D exige raster regular e unidades horizontais coerentes. frequency_grid retorna números de onda angulares kx, ky e seu módulo, em radianos por unidade de comprimento. Não fornecer ciclos/m quando se esperam rad/m. A frequência de Nyquist é 1/(2Δx) em ciclos por comprimento; a célula limita ondas curtas representáveis.

prepare_fft_grid pode retirar média/plano, refletir bordas, aplicar taper fora da área original e tratar lacunas segundo política explícita. Seu estado passa a finish_fft_grid para recorte, recuperação de máscara e eventual restauração da tendência. Preenchimento nearest permite o cálculo, mas não transforma lacunas em medidas.

## Operadores elementares

### Prévia ao vivo e cores

A janela de entrada é reutilizada ao editar parâmetros. Alterar a extensão, banda, fonte ou data de modificação do arquivo invalida esse cache de uma única janela.

Ative Prévia ao vivo no Fluxo de trabalho TerraWorkbench. Alterações e navegação aguardam 300 ms; um único worker cancela solicitações obsoletas e publica apenas o resultado atual. Uma camada temporária Prévia representa a pilha até o filtro selecionado. F6 alterna antes/depois. Desativar a opção ou fechar o painel remove a camada. Aplicar executa toda a pilha na resolução nativa com proveniência.

A leitura cobre a extensão visível com margem de observações de 50% por lado, limitada à fonte, na resolução da tela (máximo de 512 amostras por lado visível). Filtros FFT mantêm reflexão e taper; outras pilhas recebem margem adicional refletida com taper. Comprimentos regionais, cortes abruptos e RTP instável podem depender de observações externas à janela. Compare o resultado nativo antes de interpretar.

Ajustar cores (GeoRamp) abre paletas científicas e histogramas interativos para a prévia ou entrada. Produtos magnéticos usam classic_geophysics; derivadas com sinal e Ângulo Tilt usam blue_white_red com limites simétricos em torno de zero. Instalar GeoRamp abre sua ficha no gerenciador quando ausente. GeoRamp é opcional e pode ser instalado separadamente; as rampas geofísicas integradas funcionam sem ele.

    Continuação ascendente: H(k,h) = exp(−k h), h > 0
    Derivada em X: Hx = i kx
    Derivada em Y: Hy = i ky

A derivada vertical depende da convenção da API. Não transferir o sinal de z positivo para baixo a uma malha positiva para cima apenas por semelhança de nomes. Derivadas amplificam altas frequências e devem ser avaliadas junto do ruído.

![Exemplo sintético de continuação](../assets/pt/continuacion.png)

Figura 3. Sinal artificial periódico de dois comprimentos de onda. Os pontos mostram a transferência medida após processamento pelo Core; as curvas não representam levantamento nem comparação independente entre motores.

## Escolha da transferência

O grupo da pilha descreve o objetivo. O domínio exibido na ajuda descreve a implementação. Os filtros por comprimento de onda incluem passa-altas gaussiano, Butterworth, transições em cosseno e filtros ideais de banda. Os cossenos direcionais e a remoção de estrias também operam por Fourier. A continuação FFT transfere o campo entre planos e a continuação por fontes equivalentes ajusta um modelo físico. A separação regional–residual inclui a regional gaussiana, o campo menos sua continuação ascendente e o filtro casado.

UC — Continuação ascendente começa na altura 100. Regional — Passa-baixas gaussiano começa no comprimento de onda 1000. Residual — Campo menos continuação ascendente começa na altura 500. Os três parâmetros são editáveis em unidades do SRC. Os IDs MAG/GRAV salvos no Processing mantêm os padrões quando o parâmetro é omitido: 500 para a continuação e 5000 para a regional GRAV. Um valor salvo explicitamente tem precedência.

Os acessos MAG e GRAV para DX/DY usam diferenças finitas. As opções FFT usam i kx ou i ky para a primeira derivada. A 1VD positiva para cima usa −k e a integração vertical usa +1/k para uma derivada positiva para baixo. Respeite a convenção de sinal e expresse as unidades da derivada como U/Lⁿ, com U a unidade do campo, L a unidade horizontal do SRC e n a ordem da derivação.

Butterworth permite transições graduais; filtros ideais têm transições abruptas e podem gerar oscilações. Filtros direcionais precisam de azimute e largura angular. Notch pode retirar interferência e sinal. Uma transferência radial tabelada exige números de onda crescentes desde zero e orçamento explícito de ganho; o último ganho é mantido acima do último nó.

A continuação descendente amplifica progressivamente ondas curtas e é instável sem regularização. Estabilizador e ganho máximo são parte do método. A integração é singular no modo zero ou nos eixos; registrar quais modos são retirados/estabilizados. Não restaurar tendência após derivada ou passa-altas apenas porque um helper permite.

## Espectros e interpretação

radial_power_spectrum e spectral_analysis oferecem PSD, agrupamento e ajustes de profundidade. Verificar detrend, normalização, anéis/setores, intervalo de k e amostras por bin. A inclinação espectral depende do modelo de fontes e intervalo ajustado: erro de regressão não é incerteza geológica de profundidade.

matched_layer_filters, Wiener e coerência/admitância usam modelos, ruído ou camadas prescritas; não descobrem sozinhos a geometria correta. Helpers históricos de preparação preservam compatibilidade de receitas; os nomes não provam equivalência com outros programas.

Ver [análise espectral e alcance](../../reference/methods/core_implementation_scope.md), [filtros radiais](../../reference/methods/magnetic_component_api.md) e [manual prático](../../handbook/pt/handbook.md).

## Implementação relacionada

[spectral](../../../terraworkbench_core/spectral.py), [spectral_analysis](../../../terraworkbench_core/spectral_analysis.py), [radial_filters](../../../terraworkbench_core/radial_filters.py), [filter_recipes](../../../terraworkbench_core/filter_recipes.py), [classic_style](../../../terraworkbench_core/classic_style.py)

## Contrato operacional 1.2.0

A operação directional_dwt usa o extra wavelets (PyWavelets). Registram-se família, níveis, direção nos eixos da grade, força e máscara. Inspecionam-se resultado e sinal removido com a mesma faixa física de cores. Este filtro discreto difere das wavelets gaussianas derivativas do MIRAGE. A atenuação direcional pode remover anomalias geológicas reais; comparam-se parâmetros e originais.

![Formulário DWT direcional](../assets/pt/dwt.png)

---

[Índice](README.md) · [Anterior](08_filtros_espaciais.md) · [Próximo](10_magnetometria.md)
