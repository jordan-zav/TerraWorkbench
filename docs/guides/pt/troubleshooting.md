# Solução de problemas

[English](../en/troubleshooting.md) · [Español](../es/troubleshooting.md) · [Português](troubleshooting.md)

Procure o sintoma, confirme a causa e aplique a correção. Os ensaios usam dados sintéticos pequenos. Seus números ilustram o efeito. Os valores de processamento são escolhidos com base no próprio levantamento.

[Dados sintéticos CC0](../../datasets/pt/troubleshooting_synthetic.md) · [Gerador](../../../scripts/build_troubleshooting_evidence.py) · [Registro de execução e SHA-256](../images/troubleshooting/troubleshooting-provenance.json)

## Sintomas

- [O mapa aparece deslocado](#o-mapa-aparece-deslocado)
- [A importação mostra uma única coluna](#a-importação-mostra-uma-única-coluna)
- [Aparecem faixas paralelas às linhas](#aparecem-faixas-paralelas-às-linhas)
- [A FFT produz uma borda falsa e oscilações](#a-fft-produz-uma-borda-falsa-e-oscilações)
- [A RTP produz faixas em baixa inclinação](#a-rtp-produz-faixas-em-baixa-inclinação)
- [O campo residual fica deslocado após remover o IGRF](#o-campo-residual-fica-deslocado-após-remover-o-igrf)
- [A grade fica cheia de vazios ou suave demais](#a-grade-fica-cheia-de-vazios-ou-suave-demais)
- [O Ângulo Tilt parece binário](#o-ângulo-tilt-parece-binário)
- [O nivelamento não encontra cruzamentos](#o-nivelamento-não-encontra-cruzamentos)
- [A correção Bouguer quase não altera a anomalia](#a-correção-bouguer-quase-não-altera-a-anomalia)
- [A altura GNSS diverge do terreno](#a-altura-gnss-diverge-do-terreno)
- [A inversão ajusta pouco ou demais](#a-inversão-ajusta-pouco-ou-demais)
- [O modelo fica colado à borda da malha](#o-modelo-fica-colado-à-borda-da-malha)
- [A ferramenta informa que faltam dependências](#a-ferramenta-informa-que-faltam-dependências)
- [As camadas 3D não aparecem](#as-camadas-3d-não-aparecem)

## O mapa aparece deslocado

**Causa**

As coordenadas foram interpretadas com outro datum ou outra zona UTM. O exemplo usa PSAD56 / UTM zona 18S.

**Como confirmar**

Compare a camada com pontos de controle independentes. Confira datum, zona e hemisfério nos metadados de origem.

**Correção**

Defina o SRC de origem confirmado para interpretar os números existentes. Depois reprojete uma cópia para o SRC de destino para calcular novas coordenadas. Selecione a transformação de datum adequada à área do levantamento.

| Parâmetro ou medida | Resultado do ensaio |
| --- | --- |
| Origem confirmada → destino | EPSG:24878 → EPSG:32718 |
| RMS com datum e zona errados → corrigido | 432 m / 653,5 km → 0,007 m |

O painel A mostra o erro e o painel B, a correção. A linha azul contínua é o controle e a laranja tracejada, as coordenadas interpretadas.

![O mapa aparece deslocado · 1](../images/troubleshooting/datum.png)

![O mapa aparece deslocado · 2](../images/troubleshooting/zone.png)

**Está no caminho certo se**

Os pontos coincidem com o controle dentro da precisão esperada.

**Se vir isso, confira**

Se restar um deslocamento quase constante, confira a operação de datum. Se o salto for grande, confira também a zona e o hemisfério.

[Referência do manual · Contrato espacial](../../manuals/pt/03_coordenadas.md#contrato-espacial)

## A importação mostra uma única coluna

**Causa**

O separador escolhido difere do arquivo. A prévia lê cada linha como um único campo.

**Como confirmar**

Abra Revisar importação de texto e compare o texto numerado com a prévia. Confira também o símbolo decimal.

**Correção**

Em Separador, selecione Ponto e vírgula (;). Clique em Sugerir canais e Atualizar prévia. Revise as funções e os tipos antes de importar.

| Parâmetro ou medida | Resultado do ensaio |
| --- | --- |
| Colunas da prévia | 1 → 3 (E, N, MAG) |

Prévia com tabulação e prévia corrigida com ponto e vírgula.

![A importação mostra uma única coluna · Antes](../images/troubleshooting/columns-pt-bad.png)

![A importação mostra uma única coluna · Depois](../images/troubleshooting/columns-pt-fixed.png)

**Está no caminho certo se**

Aparecem três colunas e MAG mantém a parte decimal.

**Se vir isso, confira**

Se faltarem colunas ou aparecerem NULL inesperados, confira as linhas de cabeçalho e de início dos dados e o símbolo decimal.

[Referência do manual · Procedimento com texto](../../manuals/pt/04_importacao.md#procedimento-com-texto)

## Aparecem faixas paralelas às linhas

**Causa**

Restaram diferenças entre linhas ou uma corrugação residual após interpolar.

**Como confirmar**

Compare o azimute das faixas com os traçados das linhas. Confira os resíduos dos cruzamentos e um perfil transversal.

**Correção**

Corrija primeiro os erros de nivelamento. Para faixas residuais, execute **Micronivelamento direcional** na direção das linhas. Compare a correção com a entrada e interpole novamente se trabalhar em canais.

| Parâmetro ou medida | Resultado do ensaio |
| --- | --- |
| Azimute, ondas transversal e longitudinal | 0° / 400 m / 1200 m |
| RMS do erro em relação ao sinal sintético | 0,2475 → 0,0019 |

A, grade com corrugação. B, resultado do micronivelamento. Os dois painéis usam a mesma escala.

![Aparecem faixas paralelas às linhas](../images/troubleshooting/stripes.png)

**Está no caminho certo se**

A energia das faixas diminui e a anomalia de controle preserva sua forma.

**Se vir isso, confira**

Se a correção contiver a feição procurada, confira os comprimentos de onda e o azimute.

[Referência do manual · Micronivelamento](../../manuals/pt/07_nivelamento_interpolacao.md#micronivelamento)

## A FFT produz uma borda falsa e oscilações

**Causa**

A repetição periódica implícita une bordas incompatíveis. Um corte abrupto também pode produzir oscilações.

**Como confirmar**

Compare as bordas opostas na entrada e examine perfis na borda e no interior.

**Correção**

Na preparação FFT, retire o plano, estenda por reflexão e suavize a extensão. Recorte para o domínio original. Para oscilações de um corte abrupto, teste uma transição suave em frequência.

| Parâmetro ou medida | Resultado do ensaio |
| --- | --- |
| Plano, extensão e suavização | sem plano → plano de ordem 1 · 0 → 25% · 100% |
| RMS junto à borda | 0,03773 → 0,00019 |
| Corte e RMS das oscilações | 175 m · 0,00737 → 0,00004 |

Primeira figura, derivada vertical sem (A) e com (B) preparação FFT. Segunda figura, filtros ideal (A) e Butterworth (B) aplicados à mesma feição compacta.

![A FFT produz uma borda falsa e oscilações · 1](../images/troubleshooting/fft.png)

![A FFT produz uma borda falsa e oscilações · 2](../images/troubleshooting/fft-ringing.png)

**Está no caminho certo se**

A amplitude do artefato junto à borda cai e a feição interna permanece no ensaio.

**Se vir isso, confira**

Se a borda ainda dominar, revise o suporte e compare outra largura de extensão antes de interpretar.

[Referência do manual · Amostragem e preparação](../../manuals/pt/09_fft_espectros.md#amostragem-e-preparação)

## A RTP produz faixas em baixa inclinação

**Causa**

A redução ao polo amplifica componentes mal condicionadas quando a inclinação é baixa.

**Como confirmar**

Confira inclinação, declinação e ganho. Compare com a anomalia de entrada e teste ambos os destinos na mesma escala.

**Correção**

Teste **RTE — Redução ao equador (IGRF-14 / manual, estabilizada)** com as direções do levantamento, mantenha o controle de ganho e compare com um produto pouco sensível à direção do campo. Considere a remanência antes de interpretar.

| Parâmetro ou medida | Resultado do ensaio |
| --- | --- |
| Inclinação, declinação, ganho máximo | 4° / 0° / 100 |
| RMS em relação à resposta de cada destino | 0,1729 → 0,0007 |

A, RTP. B, RTE. Ambas partem da mesma entrada sintética. A forma esperada muda com o destino.

![A RTP produz faixas em baixa inclinação](../images/troubleshooting/rtp.png)

**Está no caminho certo se**

No ensaio, a RTE preserva sua resposta de referência com menos faixas.

**Se vir isso, confira**

Se ambas as reduções forem sensíveis ao ruído, confira as direções e a hipótese de magnetização induzida.

[Referência do manual · RTP, RTE e componentes](../../manuals/pt/10_magnetometria.md#rtp-rte-e-componentes)

## O campo residual fica deslocado após remover o IGRF

**Causa**

O campo principal foi subtraído duas vezes ou avaliado com outra data ou altura de observação.

**Como confirmar**

Rastreie o histórico do canal, compare TMI com IGRF e confira a data de aquisição e o datum vertical. Verifique se a ferramenta pede metros ou quilômetros.

**Correção**

Volte ao canal anterior à subtração. Em **Remover IGRF por data**, confira **Canal de data (opcional)** e **Altitude absoluta (m)**. Use a data da aquisição e a altura elipsoidal do sensor. O cálculo deste ensaio usa km. Subtraia o campo principal uma vez e salve um novo canal.

| Parâmetro ou medida | Resultado do ensaio |
| --- | --- |
| Datas e alturas, correta → errada | 2024-06-01 → 2020-01-01 · 1,3 → 0,0 km |
| RMS para subtração dupla, data e altura erradas → corrigido | 24562,5 / 299,2 / 14,3 → 0,0 nT |

Primeira figura, subtração dupla (A) e sua correção (B). Segunda figura, data errada (A), altura errada (B) e correção (C). O eixo horizontal é o número da amostra. As duas figuras usam escalas distintas.

![O campo residual fica deslocado após remover o IGRF · 1](../images/troubleshooting/igrf-double.png)

![O campo residual fica deslocado após remover o IGRF · 2](../images/troubleshooting/igrf-reference.png)

**Está no caminho certo se**

O residual recupera a amplitude sintética. O histórico contém uma única subtração explícita.

**Se vir isso, confira**

Se o viés persistir, confira a data, longitude, latitude e altura por linha e verifique se o fornecedor já removeu o IGRF.

[Referência do manual · Identificar a grandeza de entrada](../../manuals/pt/10_magnetometria.md#identificar-a-grandeza-de-entrada)

## A grade fica cheia de vazios ou suave demais

**Causa**

Um raio curto deixa células sem vizinhos. Uma vizinhança ampla com pouca diferenciação de pesos suaviza feições entre as amostras.

**Como confirmar**

Compare a máscara de suporte com as observações. Examine um perfil transversal às linhas.

**Correção**

Para IDW, ajuste raio, vizinhos e potência conforme espaçamento e suporte. Valide com pontos ou linhas reservados. Mantenha NoData fora do alcance justificável.

| Parâmetro ou medida | Resultado do ensaio |
| --- | --- |
| Vizinhos / raio / potência | 4 / 4 m / 2,0 → 32 / 50 m / 0,5 → 4 / 12 m / 2,0 |
| Células vazias e picos entre amostras | 68,6% → 0,0% → 0,0% · 0,82 → 0,44 → 0,81 |

A, raio curto. B, suavização excessiva. C, ajuste revisado. O branco indica NoData. Todos os painéis usam a mesma escala.

![A grade fica cheia de vazios ou suave demais](../images/troubleshooting/grid.png)

**Está no caminho certo se**

Os vazios entre linhas com suporte diminuem e o contraste entre observações volta.

**Se vir isso, confira**

Se a cobertura avançar para fora do levantamento ou os picos sumirem, revise o raio e a máscara.

[Referência do manual · Escolher interpolador](../../manuals/pt/07_nivelamento_interpolacao.md#escolher-interpolador)

## O Ângulo Tilt parece binário

**Causa**

O Ângulo Tilt se aproxima dos extremos quando o gradiente horizontal é pequeno em relação à derivada vertical. Ruído de alta frequência pode gerar esse padrão.

**Como confirmar**

Confira o histograma e os dois gradientes. Verifique se a rampa de cores é contínua e se a célula usa unidades compatíveis.

**Correção**

Parta de uma grade bem preparada. Teste um corte suave de ondas curtas e compare o Ângulo Tilt em escala angular fixa. Confira se o cruzamento por zero de interesse permanece.

| Parâmetro ou medida | Resultado do ensaio |
| --- | --- |
| Corte de ondas curtas | 0 → 250 m |
| Células com &#124;Ângulo Tilt&#124; > 70° na feição sintética | 79,8% → 3,3% |

Ângulo Tilt sem corte (A) e com passa-baixa (B), em escala fixa de −90° a 90°. O branco fica fora da máscara comum da feição sintética.

![O Ângulo Tilt parece binário](../images/troubleshooting/tilt.png)

**Está no caminho certo se**

A proporção de extremos diminui e o resultado permanece contínuo.

**Se vir isso, confira**

Se os cruzamentos mudarem ou feições sumirem, revise o corte e a grade de origem.

[Referência do manual · Produtos de realce](../../manuals/pt/10_magnetometria.md#produtos-de-realce)

## O nivelamento não encontra cruzamentos

**Causa**

As linhas de controle selecionadas não intersectam as linhas de produção. Erros de seleção, SRC ou identificadores também podem deixar a tabela vazia.

**Como confirmar**

Desenhe ambos os conjuntos e confira a tabela de cruzamentos antes de estimar correções.

**Correção**

Corrija a seleção ou a geometria de origem e use linhas transversais medidas. Recalcule os cruzamentos e o nivelamento. Se faltarem cruzamentos, registre a limitação e use um método que aceite o controle disponível.

| Parâmetro ou medida | Resultado do ensaio |
| --- | --- |
| Cruzamentos aceitos | 0 → 4 |
| RMS residual corrigido | 0,00 |

As linhas azuis são as de produção e a laranja, a de controle. A, seleção sem cruzamentos. B, linha medida que as cruza.

![O nivelamento não encontra cruzamentos](../images/troubleshooting/crossovers.png)

**Está no caminho certo se**

Aparecem cruzamentos aceitos e seu resíduo cai após a correção.

**Se vir isso, confira**

Se alguns grupos de linhas ficarem isolados, confira a conectividade e a sobreposição.

[Referência do manual · Ordem de processamento](../../manuals/pt/07_nivelamento_interpolacao.md#ordem-de-processamento)

## A correção Bouguer quase não altera a anomalia

**Causa**

A densidade da correção foi digitada em g/cm³ onde a ferramenta espera kg/m³.

**Como confirmar**

Confira a unidade do parâmetro e compare a magnitude da placa em uma estação de altura conhecida.

**Correção**

Converta a densidade do ensaio de 2,67 g/cm³ para 2670 kg/m³. Recalcule a partir do canal anterior à correção e confira também o sinal.

| Parâmetro ou medida | Resultado do ensaio |
| --- | --- |
| Densidade digitada → correta | 2,67 → 2670 kg/m³ |
| Correção de placa a 560 m | 0,063 → 62,703 mGal |

Correção de placa em mGal em função da altura em metros. A, densidade informada como 2,67. B, densidade informada como 2670 kg/m³. Os dois painéis usam a mesma escala.

![A correção Bouguer quase não altera a anomalia](../images/troubleshooting/bouguer.png)

**Está no caminho certo se**

A correção de placa recupera a magnitude esperada e varia com a altura.

**Se vir isso, confira**

Se ainda houver diferença, confira as unidades de altura e gravidade e as demais correções do fluxo.

[Referência do manual · Esquema de redução](../../manuals/pt/11_gravimetria.md#esquema-de-redução)

## A altura GNSS diverge do terreno

**Causa**

A altura elipsoidal h foi comparada com a ortométrica H. A diferença depende da ondulação do geoide N.

**Como confirmar**

Confira o datum vertical do GNSS e do MDE de controle. Verifique se a altura representa o sensor, o terreno ou uma distância acima do terreno.

**Correção**

Use o modelo de geoide do datum de destino e calcule H = h − N. Confira o sinal com pontos de controle. Uma constante reproduz apenas este ensaio sintético.

| Parâmetro ou medida | Resultado do ensaio |
| --- | --- |
| Ondulação sintética | -23 m |
| RMS em relação ao controle | 23,0 → 0,0 m |

A linha azul contínua é o terreno de controle e a laranja tracejada, a altura usada no cálculo. A, altura elipsoidal sem correção. B, altura ortométrica.

![A altura GNSS diverge do terreno](../images/troubleshooting/height.png)

**Está no caminho certo se**

A altura convertida coincide com o perfil de controle dentro da precisão esperada.

**Se vir isso, confira**

Se o resíduo variar no espaço, confira o geoide, a referência vertical e o deslocamento do sensor.

[Referência do manual · Alturas que devem permanecer distintas](../../manuals/pt/03_coordenadas.md#alturas-que-devem-permanecer-distintas)

## A inversão ajusta pouco ou demais

**Causa**

Poucas iterações ou regularização forte deixam estrutura nos resíduos. Uma incerteza pequena demais pode levar ao ajuste do ruído.

**Como confirmar**

Compare observado e predito, examine os resíduos espaciais e confira RMS ponderado, incerteza e motivo de parada.

**Correção**

Confira unidades, componente e estimativa de incerteza. Ajuste a regularização e o limite de iterações. Compare variantes com a mesma incerteza de avaliação e use dados reservados quando disponíveis.

| Parâmetro ou medida | Resultado do ensaio |
| --- | --- |
| σ de avaliação | 0,015 mGal |
| RMS ponderado comum | 6,50 → 0,38 → 0,82 |
| RMS em relação ao sinal limpo | 0,095 → 0,011 → 0,010 mGal |

A, ajuste insuficiente. B, ajuste excessivo. C, ajuste revisado. A linha azul contínua é o dado observado, a laranja tracejada, o predito e a pontilhada, o sinal sintético limpo.

![A inversão ajusta pouco ou demais](../images/troubleshooting/inversion.png)

**Está no caminho certo se**

O ajuste melhora sem transferir ao modelo a variação que corresponde ao ruído.

**Se vir isso, confira**

Se o RMS for baixo mas o modelo variar muito com pesos ou malha, verifique o ajuste do ruído e a resolução.

[Referência do manual · Objetivo e restrições](../../manuals/pt/15_inversao_potenciais.md#objetivo-e-restrições)

## O modelo fica colado à borda da malha

**Causa**

O domínio corta a resposta da fonte ou a geometria disponível força a solução junto à borda.

**Como confirmar**

Examine cortes com a borda e a área coberta pelas observações. Compare onde cai o máximo em dois domínios.

**Correção**

Amplie a malha lateralmente e repita com a mesma célula central, os mesmos dados e a mesma incerteza. Se a fonte permanecer fora da cobertura, limite a interpretação ou acrescente observações.

| Parâmetro ou medida | Resultado do ensaio |
| --- | --- |
| Células de extensão lateral | 0 → 3 |
| Fração da soma de contrastes na coluna leste | 59,9% → 7,5% |
| RMS ponderado comum | 0,63 → 0,76 |

Corte do contraste de densidade no domínio inicial (A) e ampliado (B). A linha vertical marca a borda leste e a área sombreada, a cobertura das observações.

![O modelo fica colado à borda da malha](../images/troubleshooting/mesh.png)

**Está no caminho certo se**

No ensaio, o máximo deixa a coluna externa após ampliar o domínio.

**Se vir isso, confira**

Se ele migrar a cada ampliação, confira topografia, restrições, cobertura e resolução junto ao perímetro.

[Referência do manual · Discretização e memória](../../manuals/pt/15_inversao_potenciais.md#discretização-e-memória)

## A ferramenta informa que faltam dependências

**Causa**

O Python do QGIS está sem um pacote opcional ou tem uma versão incompatível.

**Como confirmar**

Abra o Gerenciador de dependências e confira o pacote indicado na mesma instância do QGIS que executa a ferramenta.

**Correção**

Instale o grupo indicado no Gerenciador de dependências e reinicie o QGIS. Confira o estado e execute novamente.

| Parâmetro ou medida | Resultado do ensaio |
| --- | --- |
| Importação das dependências de inversão | falha de importação → disponível · SimPEG / discretize |

Estado do Gerenciador de dependências antes e depois de habilitar o ambiente isolado com as dependências de inversão.

![A ferramenta informa que faltam dependências · Antes](../images/troubleshooting/dependencies-pt-bad.png)

![A ferramenta informa que faltam dependências · Depois](../images/troubleshooting/dependencies-pt-fixed.png)

**Está no caminho certo se**

O ambiente importa SimPEG e discretize e executa a inversão pequena.

**Se vir isso, confira**

Se o erro persistir, confira o diagnóstico de versão e o perfil do QGIS que recebeu a instalação.

Se o menu TerraWorkbench mostrar apenas **Dependências…**, falta o SciPy. Instale-o nessa janela e o complemento completo é iniciado na mesma sessão.

Se o pacote foi instalado no QGIS 3 e o QGIS 4 ainda o indica como ausente, instale-o também no QGIS 4. Cada versão principal mantém seu próprio perfil.

Se os bancos de levantamentos falharem com o aviso de que o PyArrow exige NumPy 2, o Python do QGIS inclui o NumPy 1. Use o PyArrow 25 ou anterior nesse ambiente.

[Referência do manual · Diagnóstico mínimo](../../manuals/pt/02_instalacao.md#diagnóstico-mínimo)

## As camadas 3D não aparecem

**Causa**

O limiar pode excluir todas as células ativas da propriedade escolhida.

**Como confirmar**

Compare o limiar com a faixa das células ativas. Confira também visibilidade, extensão, SRC e convenções de altitude.

**Correção**

Em **Ver em 3D**, selecione **Centros de voxels** e baixe o limiar para uma faixa útil. Atualize a geometria e reenquadre a cena.

| Parâmetro ou medida | Resultado do ensaio |
| --- | --- |
| Limiares de densidade | 0,424 → 0,242 g/cm³ |
| Células visíveis | 0 → 3 |

Exportações da cena 3D no QGIS com limiar fora e dentro da faixa. A caixa indica o domínio.

![As camadas 3D não aparecem · Antes](../images/troubleshooting/scene-pt-bad.png)

![As camadas 3D não aparecem · Depois](../images/troubleshooting/scene-pt-fixed.png)

**Está no caminho certo se**

A seleção registra células visíveis e a geometria aparece dentro da caixa.

**Se vir isso, confira**

Se houver células selecionadas e a vista continuar vazia, confira visibilidade, câmera, extensão, cotas e motor 3D.

[Referência do manual · Vista 3D nativa do QGIS](../../manuals/pt/29_visualizador_inversoes.md#vista-3d-nativa-do-qgis)
