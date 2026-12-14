<div align="center">
<img src="assets/branding/terraworkbench-icon.png" alt="TerraWorkbench" width="160">

# TerraWorkbench

O Fluxo de trabalho TerraWorkbench inclui Prévia ao vivo: editar parâmetros ou mover o mapa atualiza uma única camada temporária até o filtro selecionado. F6 alterna antes/depois. Aplicar executa toda a pilha na resolução nativa e registra a proveniência. A prévia usa uma janela ampliada na resolução da tela; filtros de comprimento de onda regional podem diferir do resultado completo.

TerraWorkbench admite GeoRamp opcional para ajustar interativamente paletas científicas, cores e histogramas. As rampas integradas funcionam sem ele. Ajustar cores (GeoRamp) abre a camada de prévia ou entrada. Se estiver ausente, Instalar GeoRamp abre o gerenciador de complementos e o processamento continua disponível. Instalações por ZIP podem exigir instalar GeoRamp separadamente.

[![Estado do código](https://img.shields.io/badge/status-source%20checkout-475569)](#estado-do-projeto)
[![Versão 1.4.2](https://img.shields.io/badge/version-1.4.2-2563eb)](metadata.txt)
[![QGIS 3.44–3.x](https://img.shields.io/badge/QGIS-3.44%E2%80%933.x-589632?logo=qgis&logoColor=white)](metadata.txt)
[![Python Core ≥3.10; inversão ≥3.11](https://img.shields.io/badge/Python-Core%203.10%2B%20%7C%20inversion%203.11%2B-3776ab)](pyproject.toml)
[![Dependências 2D](https://img.shields.io/badge/2D-requirements%2Fbase.txt-3776ab)](requirements/base.txt)
[![Licença: GPL-3.0-or-later](https://img.shields.io/badge/license-GPL--3.0--or--later-0f766e)](LICENSE)
</div>

A versão **1.4.2** é a candidata local para QGIS, Core e Desktop. Consulte as [notas da versão](docs/releases/pt/1.4.2.md).

A série **1.3.x** amplia a base da 1.2.0 (papéis de aquisição, relógios e alturas, QC cartográfico, correções magnéticas encadeadas, calibrações aceitas de defasagem e rumo, nivelamento, canais versionados, compensação UAV, Euler/Werner/SPI, lineamentos com MIRAGE 1.4.2 e DWT direcional) e acrescenta documentação trilíngue localizada, pacote Desktop independente, importação por arraste em fila para <code>.grd</code>, <code>.gdb</code> e <code>.twarchive</code> no QGIS e no Desktop, com suporte adicional a <code>.gxf</code>, <code>.xyz</code> de linhas e manifestos de inversão no QGIS, além de um **Grafo de fluxo** interativo por banco e canal. A distribuição independente é <code>terraworkbench</code> (módulo <code>terraworkbench_core</code>, interface estável <code>terraworkbench_core.api</code> e CLI <code>terraworkbench</code>).

- Visualizador de inversões e perfis vinculados ao mapa: abas Modelo/Corte/Seção/Cor/Dados, consultas XYZ e propriedade, percurso de profundidade, comparação de variantes e exportações GeoTIFF/PNG/SVG/CSV. Revisão do ajuste registrado com mapas observado/predito/resíduo, resíduos normalizados, paridade e relatório HTML portátil.
- O visualizador 3D do QGIS combina isossuperfícies, centros de voxels, vetores MVI, seções ortogonais e cortinas com sondagens e terreno. A [cena 3D integrada](docs/guides/pt/integrated_3d_scene.md) reúne várias inversões e camadas importadas com controles de recorte, iluminação e estilo, vistas salvas e exportação de imagens e animações. O assistente revisa SRC, referência vertical e unidades. A recuperação em modo seguro oferece limites reduzidos.
- O Fluxo de trabalho TerraWorkbench oferece 55 ferramentas catalogadas, incluindo suscetibilidade aparente, decorrugação de faixas de voo e filtro casado para separar fontes rasas e profundas. A [Prancha rápida](docs/manuals/pt/24_interface_qgis.md#prancha-rápida) gera um PNG cartográfico da camada ativa e interpola pontos ou linhas quando necessário.
- Bancos de levantamentos do tipo Oasis com ferramentas para importação de seções XYZ Geosoft, versões imutáveis de canais, formatos/unidades persistentes, operações de canal, renumeração/inversão/recorte/reamostragem de linhas, distância/velocidade projetada e relatórios CSV com canal e unidades. O acesso GDB proprietário continua opcional e requer licença separada.
- Referência de 149 ferramentas em inglês, espanhol e português, guias atualizados e cadernos executáveis. A distribuição independente terraworkbench 1.4.2 mantém o módulo <code>terraworkbench_core</code>, a interface estável da API e a CLI.
- Rampas perceptuais, estado físico de cor comum 2D/3D e GeoRamp, padrões P2–P98 e limites MVI com sinal, histograma editável, unidades compactas e opacidade independente do terreno. Alterações visuais preservam as matrizes originais; cancelamento e ciclo de vida 3D foram reforçados.


GeoRamp é um plugin do QGIS do mesmo autor e é recomendado para rampas de cores. [GeoRamp](https://plugins.qgis.org/plugins/georamp/) · [CHANGELOG.pt.md](CHANGELOG.pt.md)

<p align="center"><a href="README.md">English</a> · <a href="README.es.md">Español</a> · <strong>Português</strong></p>

TerraWorkbench é um ambiente aberto no QGIS para gerenciar levantamentos geofísicos, processar seus dados e executar inversões. Seu motor Python, <code>terraworkbench_core</code>, também funciona sem QGIS; alguns fluxos ainda exigem adaptadores QGIS/GDAL ou dependências científicas opcionais.

[![Janela real do QGIS com o mapa de anomalia magnética da Grã-Bretanha, sombreamento e paleta geofísica clássica, camadas automáticas do levantamento e a pilha de filtros do TerraWorkbench com pasta de trabalho e filtro THDR — Derivada horizontal total](docs/assets/readme-hero.png)](docs/assets/readme-hero.png)

Grã-Bretanha, grade local por spline de placa fina (TPS) de 1 km → THDR — Derivada horizontal total (nT/m). Dados de [Uieda (2022)](https://doi.org/10.5281/zenodo.5879260) ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)), com materiais do British Geological Survey © UKRI 2021 sob a [Open Government Licence](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/). Costa de [Natural Earth](https://www.naturalearthdata.com/downloads/10m-physical-vectors/10m-coastline/). [Simbologia com GeoRamp](https://github.com/jordan-zav/GeoRamp). [Gerador](docs/assets/generate_readme_hero.py) · [Parâmetros e hashes](docs/assets/readme-hero-record.json).


Os estilos de produto seguem a prioridade dos filtros. Bouguer e a anomalia isostática residual usam blue_white_red. O alias isobouguer seleciona a predefinição de anomalia isostática residual. As pranchas geofísicas e os magnetogramas compartilham rótulos em português, inglês e espanhol, orientação automática da página e um diagrama geodésico com convergência meridiana e declinação magnética opcional. O mapa largo e sua barra de cores são centralizados como conjunto. O visualizador 3D de inversões no QGIS acrescenta uma caixa de referência graduada, norte de quadrícula e fundo branco para publicação, além de sobreposição de raster ao terreno pela API do visualizador.

O QGIS e o TerraWorkbench Desktop constroem, validam e executam grafos acíclicos dirigidos de fluxos do núcleo. As ferramentas de grafo da CLI inspecionam portas de operações, receitas e execuções salvas, ou compilam um grafo em uma receita. A linhagem do espaço de trabalho acompanha as versões de canais, as etapas executadas e os produtos registrados. [Nortes geodésicos e opções de prancha](docs/guides/pt/headless_python_cli.md#nortes-geodésicos-e-opções-de-prancha)

## Recursos principais

### Bancos de levantamentos

Os levantamentos são organizados em **Raster → TerraWorkbench → Bancos de levantamentos…**: catálogo SQLite, canais Parquet imutáveis, versões de canais e linhagem exata das versões de entrada. O espaço de trabalho importa texto revisado ou Parquet plano, lê canais selecionados, calcula derivados, exporta CSV e cria camadas de pontos QGIS. Os originais permanecem intactos. A edição de perfis publica versões derivadas; a tabela paginada é uma prévia e não sobrescreve células originais. Os canais originais são imutáveis. Os trabalhos conectados cobrem magnetometria (incluindo suscetibilidade e MVI), gravimetria (incluindo redução, nivelamento, interpolação e filtros) e espectrometria gama (IAEA-TECDOC-1363).

O importador sugere unidades quando há evidência suficiente. Os mapas aceitam levantamentos por estações discretas e sua envoltória convexa, e o menu contextual em qualquer camada de levantamento abre diretamente seu banco ou seus perfis. <code>SurveyStore.append_file</code> anexa arquivos de forma transacional. Os perfis exibem canais intercalados com frequências distintas (por exemplo, 1 Hz em uma tabela de 10 Hz) sem interpolar lacunas e comparam perfis A/B com eixo compartilhado, dois eixos verticais ou escalas centralizadas. O **Grafo de fluxo** permite acompanhar a linhagem completa do banco e coluna de origem até o pré-processamento, interpolação em grade, filtros, sombreamento e inversão, exibindo parâmetros, unidades e metadados em cada caixa com filtro por canal para comparar pipelines. Arrastar arquivos <code>.grd</code>, <code>.gdb</code> (detectando cópias <code>.twarchive</code> existentes sem abrir o GX), <code>.twarchive</code>/<code>archive.json</code>, <code>.gxf</code>, <code>.xyz</code> de linhas ou <code>viewer_manifest.json</code> para o QGIS inicia o fluxo correspondente. A fila do Desktop aceita .grd, .gdb e .twarchive.

### Processamento

| Área | Fluxos incluídos |
| --- | --- |
| Realce magnético | Derivadas horizontais/verticais, sinal analítico, THDR, tilt, TDX, theta e gradientes direcionais |
| Realce gravimétrico | Derivadas, continuação, separação regional/residual e amplitude do gradiente total |
| Redução gravimétrica | GRS80, distúrbio, ar livre, Bullard B, Bouguer, terreno com DEM e residual isostático Airy |
| Processamento espectral | Butterworth, filtros ideais, cosseno, cosseno direcional, continuação e integração |
| Correção de campo | RTP, RTE, transformação fonte-destino e IGRF-14 |
| Espectrometria gama | Correção de contagens IAEA-TECDOC-1363, três modos de altura STP, limiares por elemento, suavização por linha e mapas ternários RGBA |
| Preparação de levantamentos | Importação, QC de voo/base/lag/rumo, linhas repetidas, nivelamento de cruzamentos, interpolação em grade e micronivelamento |
| Interpolação física | Fontes equivalentes Harmonica e previsão em altura relativa declarada |
| Automação | Processing, lotes, Modelador e receitas JSON reutilizáveis do Fluxo de trabalho TerraWorkbench |

O processamento básico inclui TPS global até 2.000 pontos únicos, aproximação TPS explicitamente local para entradas maiores, suavização binomial de nove pontos e controle automático de ganho por RMS local. Consulte [escopo e limites](docs/guides/technical/basic_processing_migration.md).

#### Entradas de levantamento compatíveis

| Entrada | Suporte e limites |
| --- | --- |
| Geosoft binário <code>.GRD</code> | Leitor nativo; recupera SRC e metadados disponíveis de título/data/XML |
| GeoTIFF, GXF, AAIGrid e XYZ regular | GDAL; conversão para GeoTIFF preparado para análise |
| Grid regular CSV/ASCII X-Y-valor | Exige grid regular completo; não interpola pontos irregulares silenciosamente |
| Camadas de pontos | IDW, vizinho mais próximo, TPS global/local e mínima curvatura experimental |
| Esri FileGDB | Rasters, classes de feições e tabelas via GDAL/OGR |
| Geosoft <code>.gdb</code> de arquivo único | Runtime BSD GX Developer opcional, somente Windows, para inventário/exportação em CSV aberto e camadas QGIS |

Um banco de canais Geosoft não é um Esri FileGDB. A ponte opcional não modifica levantamentos originais nem inclui código Geosoft no pacote.

No Windows, a conversão de GDB requer Seequent Connect e uma conta Seequent ID gratuita. O gerenciador de dependências pede autorização antes de baixar o runtime completo GX 2024.2 (cerca de 345 MiB). Se faltar .NET 6, instale o [Microsoft .NET 6 Desktop Runtime x64](https://dotnet.microsoft.com/en-us/download/dotnet/6.0), que inclui os frameworks de desktop e núcleo. Se uma conta de organização solicitar checkout, escolha While app is running. A reserva termina ao fechar o GX. Para trabalhar sem uma conta Seequent, importe XYZ ou CSV. [GDB](docs/guides/technical/gdb_open_archive.md).

<details>
<summary><strong>Filtros de exploração magnética e gravimétrica</strong></summary>

### Filtros magnéticos

- Primeiras derivadas horizontais DX e DY
- Primeira derivada vertical DZ e segunda DZ2
- Continuação ascendente configurável e realce residual
- Derivada horizontal total THDR e ângulo de inclinação (tilt)
- Gradiente horizontal direcional com azimute configurável
- Amplitude do sinal analítico AS / ASA
- Ângulo de inclinação horizontal TDX e mapa do ângulo theta

### Filtros gravimétricos

- Primeiras derivadas horizontais DX e DY
- Primeira derivada vertical DZ e segunda DZ2
- Continuação ascendente configurável
- Campo regional gaussiano e campo residual
- Derivada horizontal total THDR
- Ângulo de inclinação e amplitude do gradiente total

### Correções e anomalias gravimétricas

- Gravidade normal GRS80 e anomalia clássica de ar livre a partir da gravidade observada calibrada e da altitude ortométrica H (MSL ou datum documentado, como NAVD88).
- Distúrbio da gravidade no ponto de observação, com a gravidade normal avaliada à altura geométrica elipsoidal h (por exemplo, GPS/WGS84). Os fluxos conectados verificam a referência vertical declarada e bloqueiam alturas incompatíveis.
- Ajuste esparso de redes de múltiplas bases com deriva por circuito, graus de liberdade (DOF), RMS ponderado dos resíduos, alavancagem (<code>leverage</code>) por leitura e controle de estações sem redundância.
- Correção elipsoidal de Eötvös em levantamentos aéreos segundo Harlan (1968), com correções explícitas de deriva e de maré externa quando aplicáveis.
- Anomalias Bouguer terrestres simples e completa, Bullard B e redução Bouguer costeira e marinha com batimetria e contraste de densidade rocha–água.
- Correção de terreno com MDE <code>TC_Omega</code> em relação ao plano da estação, com limite de cálculo configurável.
- Interpolação conectada por curvatura mínima, profundidade do Moho de Airy e [resíduos isostáticos regionais](docs/reference/methods/isostasy.md) com prismas finitos ou um modelo FFT explicitamente periódico.

A convenção de sinais para Bouguer em terra é
<code>observada − GRS80 + ar livre − placa + terreno − Bullard B</code>.
Aplique as correções pertinentes à gravidade calibrada sem redução.
Os rasters alinhados devem compartilhar SRC, extensão e grade. Use uma
referência vertical documentada comum para estações, MDE e modelos de Airy.
Valores NoData nas estações são preservados e lacunas na carga regional são
rejeitadas. A modelagem direta cresce com o número de pares estação–prisma.
Examine os efeitos de borda e a sensibilidade à densidade, à profundidade e à resolução.

Os identificadores do Processamento <code>mag_directional_horizontal_gradient</code>,
<code>mag_upward_continuation</code> e <code>grav_upward_continuation</code>
designam operações configuráveis. Defina o azimute do gradiente e a distância
de continuação nos parâmetros.

</details>

<details>
<summary><strong>Espectrometria de raios gama e produtos radiométricos</strong></summary>

O fluxo da IAEA-TECDOC-1363 abrange concentrações calibradas e correções das taxas brutas de contagem nas janelas espectrais.

- Corrige o tempo morto de um detector não paralisável e subtrai as contribuições da aeronave, da radiação cósmica e do radônio. Aplica uma matriz calibrada de correção do espalhamento entre três janelas, normalização exponencial por altura e calibração de sensibilidade. Preserva os canais brutos e acrescenta cps corrigidos, K, eU, eTh, dose e validade.
- A altura efetiva à temperatura e pressão padrão (STP) admite três modos: <code>E_HGT</code> ou <code>RALT_STP</code> diretos, altura sobre o terreno com pressão medida (kPa ou hPa) e temperatura T, ou altura sobre o terreno com T e pressão estimada pela altitude barométrica troposférica ISA <code>BARO</code>.
- As razões pontuais verificam os elementos de cada amostra. As razões de concentrações acumuladas usam uma janela ao longo da linha e limiares independentes para as somas de K, eU e eTh (valores padrão de 1% K, 5 ppm eU e 5 ppm eTh). Os produtos incluem eTh/K, eU/K e eU/eTh. Outros produtos incluem <code>F = K × eU / eTh</code>, taxa de dose absorvida terrestre e controle de qualidade por canal em JSON.
- A suavização ao longo da linha antes da interpolação em grade (IAEA §7.3) oferece Hann, média móvel e Savitzky–Golay.
- O mapa ternário RGBA conectado combina K (vermelho), eTh (verde) e eU (azul) com máscara alfa, realce por percentis, histórico portável dos três ramos e recarga da receita com reprodução pixel a pixel ao executá-la com as versões originais das entradas.

Configure as correções com a calibração instrumental e o relatório de
processamento. Para grades públicas já corrigidas, comece pelos produtos e
controles de qualidade. Os produtos raster exigem SRC, extensão, dimensões e
alinhamento em comum. O nivelamento, a interpolação em grade e o
micronivelamento também se aplicam aos canais radiométricos.

</details>

<details>
<summary><strong>Transformações magnéticas RTP, RTE e IGRF-14</strong></summary>

- Redução ao polo com IGRF-14 automático ou direção de campo manual
- Redução ao equador
- Transformação geral entre direções de campo magnético de origem e destino
- Data do levantamento recuperada dos metadados, com ajuste manual
- Direção opcional de magnetização remanente
- Limite explícito de ganho máximo para estabilizar o cálculo

O modo automático avalia IGRF-14 no centro do raster, para a data do
levantamento e a altitude de observação, com <code>ppigrf</code>. A inclinação
é positiva para baixo e a declinação é medida no sentido horário a partir do
norte geográfico. RTP e RTE podem ser mal condicionadas em baixas latitudes
magnéticas e exigem estabilização e revisão.

O Fluxo de trabalho TerraWorkbench agrupa RTP, RTE e a transformação geral em
**Transformações da direção do campo magnético**. Uma FFT bidimensional leva
o raster do espaço cartográfico aos números de onda. Aplica-se a função de
transferência nesse domínio e uma FFT inversa devolve um GeoTIFF espacial.

</details>

<details>
<summary><strong>Processamento espectral FFT e Fluxo de trabalho TerraWorkbench</strong></summary>

Os rótulos indicam o domínio de cálculo.

- **ESPACIAL / DIFERENÇAS FINITAS** para derivadas entre células vizinhas, como DX e DY de exploração
- **FREQUÊNCIA / FOURIER** para transformações por FFT bidimensional
- **MISTO / ESPACIAL + FREQUÊNCIA** para o ângulo de inclinação ou o sinal analítico, com derivadas horizontais espaciais e derivada vertical por FFT
- **MODELO FÍSICO / GRADE ESPACIAL** para Bouguer, terreno e redução gravimétrica
- **ESPACIAL / CÉLULA A CÉLULA** para transformações independentes de células alinhadas

O motor espectral retira uma média ou um plano, amplia a grade por reflexão
e aplica um decaimento cossenoidal apenas na margem acrescentada. Multiplica
operadores de transferência compatíveis sobre uma única FFT 2D direta,
calcula as transformadas inversas solicitadas, recorta à extensão original
e pode repor a tendência. A receita guarda os parâmetros de pré-processamento.

- Butterworth passa-baixas, passa-altas, passa-faixa e rejeita-faixa
- Derivadas por FFT para leste, norte e na vertical ascendente, de ordem 1 a 5
- Passa-faixa e rejeita-faixa ideais, com aviso de oscilações
- Passa-baixas e passa-altas com transição cossenoidal
- Passagem e rejeição direcionais por cosseno com azimute e grau configuráveis
- Continuação descendente estabilizada com decaimento Butterworth e limite de ganho
- Integração horizontal para leste e norte, e integração vertical
- Pseudogravidade magnética de grade RTP/RTE com correção de fase e escala interpretativa explícita

O painel acoplável do Fluxo de trabalho TerraWorkbench encadeia cada saída ao filtro seguinte.
Permite editar, reordenar, duplicar e salvar etapas em receitas JSON. Os
resultados podem ser temporários ou gravados como GeoTIFF final com os
rasters intermediários.

Comprimentos de onda, distâncias de continuação e espaçamento de pixels usam as
unidades do SRC. A FFT exige raster regular com o norte para cima, em SRC
projetado e sem células NoData ou valores não finitos.

</details>

<details>
<summary><strong>Controle de linhas, interpolação em grade e micronivelamento</strong></summary>

**Controle de cruzamentos e nivelamento com linhas de controle.** Em camadas de
pontos do QGIS, reconstrói as trajetórias, interpola as medidas nos cruzamentos,
rejeita valores atípicos pelo desvio absoluto mediano (MAD) e ajusta correções
de média zero por linha conectada, sejam constantes, lineares ou quadráticas
amortecidas. Preserva os valores brutos e gera pontos corrigidos, resíduos nos
cruzamentos, correções por linha e RMS antes e depois.

**Pré-processamento magnético.** Verifica intervalo amostral, espaçamento,
velocidade, rumo relativo ao norte verdadeiro, curvas, altura sobre o terreno
e frequência dos canais. Subtrai a intensidade total IGRF-14 ponto a ponto
após as correções de base, defasagem e rumo. Compara linhas repetidas por
correspondências espaciais indexadas, com deslocamento mediano robusto opcional.
Preserva os campos brutos e registra correção, resíduo e validade.

O controle avançado estima a defasagem pela curva completa de correlação.
Audita lacunas, picos, frequência e deriva da base magnética, inclusive na
passagem pela meia-noite, e detecta espaçamento anômalo e possíveis linhas
ausentes. Amostra um MDE para verificar o acompanhamento do terreno e a altura
de voo. A classificação de tempestades exige um índice geomagnético externo.
O MDE e as alturas da plataforma devem compartilhar o datum vertical.

**Interpolação de pontos em grade.** Aceita SRC de saída projetado, tamanho de
célula explícito ou definido pela densidade amostral, IDW, vizinho mais próximo,
TPS global ou local e curvatura mínima multinível experimental. A curvatura
mínima aplica restrições de Briggs fora dos nós, informa a convergência, separa
o raio de busca inicial da máscara de saída e evita que o domínio final herde
o arredondamento assimétrico da grade mais grossa. A interpolação sinc com
janela permite ampliar rasters e requer uma malha de amostragem regular. A
[referência de interpolação](docs/reference/methods/interpolation_methods.md)
descreve os parâmetros e limites para pontos GPS irregulares e resolução medida.

**Micronivelamento direcional.** Estima o bandamento de ondas curtas transversal
às linhas e preserva os comprimentos de onda mais longos ao longo delas.
Grava a grade corrigida e o componente removido para auditoria.

</details>

### Inversão 3D

SimPEG permite inversão limitada de contraste de densidade, suscetibilidade escalar e gravidade–magnetismo conjunta com gradiente cruzado. MVI admite coordenadas cartesianas e esféricas em etapas pela API pública <code>terraworkbench_core.inversion.run_potential_field_inversion</code>, com <code>kind="mvi"</code> e <code>mvi_parameterization="spherical"</code>; consulte o [contrato MVI esférico](docs/reference/methods/spherical_mvi.md). Uma implementação numérica não demonstra por si só recuperação geológica.

<details>
<summary><strong>Entradas, saídas e limites de inversão</strong></summary>

Os fluxos aceitam observações projetadas, incertezas, elevação dos receptores e topografia opcional. Admitem TensorMesh e TreeMesh refinada por observações/topografia, kernels integrais Choclo, sensibilidades em disco, limites de células ativas e cancelamento entre iterações. Densidade e suscetibilidade escalar expõem controles Lp/IRLS e modelo de referência limitado. MVI esférico possui controles de amplitude/ângulos e validação separados.

As coordenadas devem ser projetadas em metros; a declinação magnética geográfica é convertida para os eixos do grid pela convergência meridiana. As saídas incluem VTK, NPZ, QC JSON e CSV observado/predito/residual. A inversão não é única: avalie tamanho de célula, profundidade do domínio, incertezas, limites, topografia, campo indutor, regularização e pesos de acoplamento.

</details>

### Core independente

A distribuição independente terraworkbench 1.4.2 usa o módulo <code>terraworkbench_core</code> sem QGIS nem Qt. A interface compatível é terraworkbench_core.api, com CLI terraworkbench. O plugin inclui a mesma implementação numérica. Exportação nativa e orquestração do anfitrião têm dependências separadas. Ver [escopo do Core](docs/guides/technical/scientific_core.md) e instalação pip abaixo.

### Idiomas da documentação e interface

Os manuais e a interface estão disponíveis em inglês, espanhol e português. **Configurações** troca a interface e o catálogo Processing sem reiniciar QGIS, e armazena padrões de fluxo, carregamento de resultados, dicas científicas, caminho Geosoft opcional e acesso a dependências/exemplos. **Conhecimento** abre a biblioteca local de capítulos.

## Instalação

A primeira instalação de dependências pode levar cerca de 10 minutos, conforme a conexão e os caches disponíveis.

### Plugin QGIS

Baixe TerraWorkbench-1.4.2.zip na [versão 1.4.2 no GitHub](https://github.com/jordan-zav/TerraWorkbench/releases/tag/v1.4.2). No QGIS, abra **Complementos → Gerenciar e instalar complementos → Instalar a partir do ZIP** e selecione o arquivo.

Para empacotar este código-fonte, use o empacotador com lista explícita:

~~~sh
python scripts/package_plugin.py
~~~

O comando valida os arquivos-fonte e os metadados e cria <code>dist/TerraWorkbench-1.4.2.zip</code> para esta cópia. No Windows, a alternativa interativa é <code>scripts/build_dist.bat</code>. Mantenha a versão desta cópia se for apenas empacotar.

O instalador Windows atual verifica a descoberta e depois instala/atualiza o perfil ativo:

~~~bat
scripts/install_update_open_qgis.bat --check
scripts/install_update_open_qgis.bat
~~~

Use <code>--no-launch</code> para não abrir QGIS. Defina <code>QGIS_ROOT</code> somente se a descoberta não selecionar a instalação desejada.

Os metadados declaram QGIS 3.44–3.x. O contrato de dependências 2D é [requirements/base.txt](requirements/base.txt); não fixa um mínimo global de Python para todas as combinações de pacotes. O Core independente declara Python ≥3.10. A inversão exige Python QGIS/independente ≥3.11 e a pilha opcional de [requirements/inversion.txt](requirements/inversion.txt): SimPEG 0.25, discretize 0.12 e Choclo 0.3.

O gerenciador integrado lê esses arquivos, instala somente com aprovação explícita em diretório próprio do perfil QGIS e preserva a precedência dos pacotes do host. Os pacotes 3D opcionais são separados do fluxo 2D. Reinicie QGIS após instalar ou reparar dependências; a compatibilidade das bibliotecas nativas depende do ambiente do host.

### Core com pip

Instale o Core **1.4.2** a partir desta cópia do código-fonte em um ambiente Python isolado.

    python -m pip install .
    python -m pip install ".[all]"
    terraworkbench
    terraworkbench info
    terraworkbench import --help
    terraworkbench validate --help
    terraworkbench run --help
    terraworkbench grid --help
    terraworkbench invert --help

Execute <code>terraworkbench</code> sem argumentos para ver as boas-vindas e verificar imediatamente a disponibilidade dos motores opcionais. Use <code>terraworkbench info</code> para consultar o catálogo JSON, <code>validate</code> para verificar receitas e <code>run</code> para executar tarefas. Para tarefas de levantamento, forneça a receita e <code>--workspace</code> a qualquer um desses comandos. A CLI também oferece <code>import</code>, <code>grid</code> e <code>invert</code>.

Requisitos base: Python >=3.10, NumPy >=1.23,<3 e SciPy >=1.12,<2. Inversão e lineamentos exigem Python >=3.11; os marcadores excluem esses motores em 3.10. MIRAGE eleva NumPy para >=1.26. all inclui motores portáveis e exclui native-export: GDAL exige biblioteca nativa compatível instalada separadamente. O [guia do pacote, extras, API e CLI](docs/manuals/pt/25_api_fluxos.md#package-api) explica capacidades, erros e exemplos.

### Desktop independente

Siga o [guia de instalação do Desktop](desktop/INSTALL.pt.md) para instalar os pacotes Core e Desktop da mesma revisão 1.4.2 em um ambiente isolado.

### Linux e macOS

O plugin foi testado no Windows. O plugin completo não foi testado no Linux ou macOS; a [validação de inversão](docs/validation/reports/inversion3d_extensions.md) registra CI no Linux em revisões identificadas.

## Início rápido

### QGIS

1. No TerraWorkbench, escolha **Importar… → Dados de exemplo incluídos** e carregue <code>synthetic_magnetic_anomaly.tif</code>.
2. Abra **Fluxo de trabalho TerraWorkbench**, adicione uma derivada magnética como DX, execute e examine o raster; salve a receita JSON se necessário.
3. Abra **Raster → TerraWorkbench → Bancos de levantamentos…**, crie um espaço de trabalho em uma pasta nova vazia e importe <code>sample_data/synthetic/synthetic_survey_points.csv</code> pelo assistente de revisão. Confirme canais, unidades e SRC explicitamente.

Os exemplos incluídos são pequenos dados sintéticos educativos em EPSG:32718, sob CC0-1.0; não são observações de campo nem evidência geológica. A [captura existente do Fluxo de trabalho TerraWorkbench](docs/assets/filter-stack.png) ilustra a interface. Originais locais de terceiros continuam excluídos dos pacotes salvo comprovação dos direitos de redistribuição.

### Python

Na raiz do repositório, leia uma linha sintética incluída e aplique uma média centrada de cinco amostras com o Core independente. Quatro amostras de borda ficam indefinidas porque o filtro exige janelas completas:

~~~python
from pathlib import Path
import numpy as np
from terraworkbench_core.channel_filters import ChannelFilterOptions, filter_segment

path = Path("sample_data/synthetic/synthetic_survey_points.csv")
data = np.genfromtxt(path, delimiter=",", names=True, dtype=None, encoding="utf-8")
line = data[data["line_id"] == data["line_id"][0]]
options = ChannelFilterOptions(method="mean", window=5)
filtered, diagnostics = filter_segment(np.arange(line.size), line["magnetic_nt"], options)
print("samples:", line.size, "finite filtered:", np.isfinite(filtered).sum())
~~~

## Reproduzir os testes públicos de referência

Use o [guia de processamento](docs/validation/reports/public_processing_benchmark.md) e o [guia de inversão](docs/validation/reports/public_inversion_benchmark.md), com seus catálogos de entradas fixadas e critérios numéricos declarados. Escolha o cache e uma nova pasta de saída explicitamente; por exemplo, <code>python scripts/benchmark_public_processing.py --cache PASTA_CACHE --output NOVA_SAIDA</code>. Preserve falhas e limitações. Repetir dados conhecidos não é validação cega nova nem garante identidade de ponto flutuante entre plataformas. Materiais editoriais do estudo permanecem no arquivo de desenvolvimento e não são necessários para usar o plugin público.

## Documentação

- [Manual inglês](docs/manuals/en/README.md), [manual espanhol](docs/manuals/es/README.md), [manual português](docs/manuals/pt/README.md) e [visão geral](docs/manuals/README.md).
- [Fichas práticas e base de conhecimento](docs/handbook/pt/README.md).
- [Índice da documentação](docs/README.pt.md) e [estrutura do repositório](docs/guides/technical/repository_structure.md).

## Validação e limites

Comece pela [evidência de validação](docs/validation/README.md) e pelo [relatório de referência/recuperação MVI](docs/validation/reports/mvi_reference_validation.md). A [validação MVI esférica](docs/reference/methods/spherical_mvi.md) é separada e não elimina falhas dos benchmarks cartesianos. A inversão não é única; resultados de recuperação, incluindo critérios que falharam, estão documentados. Um bom ajuste não estabelece profundidade, volume ou direção de magnetização únicos.

Requisitos e limites científicos permanecem nas seções expansíveis: FFT exige raster regular projetado, orientado ao norte, sem NoData/não finitos; estabilização RTP/RTE, calibração instrumental, datums verticais coerentes e sensibilidade às bordas de correção exigem revisão. A concordância com referências independentes limita-se aos casos registrados, sem equivalência universal.

## Como citar

Use [CITATION.cff](CITATION.cff) para citar o software e registre a revisão exata utilizada. DOI arquivístico do software para todas as versões: [10.5281/zenodo.24119093](https://doi.org/10.5281/zenodo.24119093); cada versão também tem seu DOI próprio no Zenodo (1.0.0: [10.5281/zenodo.24119094](https://doi.org/10.5281/zenodo.24119094)). O arquivo deixa como comentários os identificadores ainda não atribuídos, como o ORCID.

## Contribuir

Consulte [CONTRIBUTING.md](CONTRIBUTING.md) para relatar problemas, executar testes e Ruff, e respeitar a separação Core/plugin. Responsável: Jordan Zavaleta (GisGeo Dev), [jordanzav@gisgeo.dev](mailto:jordanzav@gisgeo.dev).

## Licença e software de terceiros

TerraWorkbench usa [GPL-3.0-or-later](LICENSE). Bibliotecas de terceiros mantêm suas licenças; consulte [avisos de terceiros](docs/legal/THIRD_PARTY_LICENSES.md). É um projeto comunitário independente, não um produto oficial de QGIS, Fatiando a Terra ou SimPEG. Copyright © Jordan Zavaleta.

<a id="project-status"></a>

## Estado do projeto

As [notas da versão 1.4.2](docs/releases/pt/1.4.2.md) descrevem as mudanças. O [catálogo de complementos do QGIS](https://plugins.qgis.org/plugins/TerraWorkbench/) lista as versões aprovadas para instalação pelo QGIS.

O [DOI da versão 1.2.0](https://doi.org/10.5281/zenodo.24729233) faz parte do histórico de versões. [CITATION.cff](CITATION.cff) mantém o DOI de conceito.

Métodos experimentais mantêm seus limites. Testes e capturas não certificam recuperação geológica. A revisão científica independente das novidades continua necessária.

A [campanha pública de processamento](docs/validation/reports/public_processing_benchmark.md) registra entradas fixadas e referências numéricas independentes; os [relatórios de inversão](docs/validation/README.md) distinguem execução, convergência e recuperação. Verificações históricas QGIS 3.44, Processing/Filter Stack e estrutura ZIP são evidência de suas revisões registradas.

## Desinstalação completa

Primeiro abra o gestor de dependências do TerraWorkbench e pressione **Remover dependências e preferências**. Confira a pasta exata do perfil ativo, o número de arquivos, o total de bytes e as chaves; depois confirme. Reinicie o QGIS conforme indicado; se o plugin continuar instalado, solicitará reinstalar as dependências. Para desinstalar completamente, remova o TerraWorkbench pelo **Gerenciar e Instalar Complementos** do QGIS após a limpeza.

Alternativa manual: feche o QGIS e remova somente <code>PERFIL_ATIVO/python/dependencies/TerraWorkbench/PYTHON_MAJOR.MINOR</code>, usando o perfil informado pelo QGIS, inclusive com raiz de perfis personalizada. Remova somente as chaves sob <code>TerraWorkbench/</code> da configuração QSettings desse perfil: defaultOutputDirectory, keepIntermediate, defaultBand, openInspectorAfterAdd, confirmClearStack, addFinalResultToProject, showScientificTooltips, geosoftLocation, localTestDataDirectory, language, dependencyDialogVersion e surveyWorkspace. Confira outras chaves do mesmo espaço. Preserve outros perfis, versões do Python e plugins. A ação automática recusa links e junções; nunca apaga ao executar unload ou desativar o plugin. DLLs carregadas podem impedir a remoção no Windows; pare de usar o plugin, reinicie o QGIS e use a alternativa manual se necessário.

Oasis montaj, Geosoft e Seequent são marcas de seus respectivos titulares. O TerraWorkbench não é afiliado a eles nem conta com seu endosso.

## Contrato operacional

O plugin declara QGIS 3.44–3.99; somente QGIS 3.44.12 no Windows foi testado. GeoRamp é um editor de cores QGIS opcional; as rampas integradas funcionam sem ele. As dependências científicas são diagnosticadas no perfil ativo preservando Python/Qt/GDAL do anfitrião. Instalar o pacote independente não instala o plugin nem QGIS.

A edição de perfis publica versões derivadas; a tabela paginada é uma prévia e não sobrescreve células originais. Os canais originais são imutáveis. Os trabalhos conectados cobrem magnetometria (incluindo suscetibilidade e MVI), gravimetria (incluindo redução, nivelamento, interpolação e filtros) e espectrometria gama (IAEA-TECDOC-1363).

## Guias ilustrados e tutoriais reproduzíveis

Três roteiros passo a passo no QGIS com dados de campo.

- [Search Phase III / Kemess](docs/guides/pt/search_iii_kemess.md) · Magnetometria aérea, da preparação à inversão vetorial magnética (MVI).
- [Carson Sink CG-5 / USGS 3DEP](docs/guides/pt/carson_sink_gravity.md) · Gravimetria terrestre, das leituras CG-5 com múltiplas bases e do terreno USGS 3DEP à inversão 3D de densidade.
- [NRCan Hydraulic / GSI Tellus A9](docs/guides/pt/hydraulic_radiometry.md) · Espectrometria gama aérea, das linhas de voo ao mapa ternário RGBA.

Consulte o [índice de guias ilustrados em português](docs/guides/pt/README.md), o [catálogo de dados de campo](docs/datasets/pt/README.md) e a [preparação dos cadernos Python](notebooks/README.pt.md). Os nove cadernos do Core usam os mesmos arquivos Python nos três idiomas. Para 08 e 09, instale um Core compatível a partir deste código-fonte. Veja também [Python e CLI sem QGIS](docs/guides/pt/headless_python_cli.md).

- [01 · Importação e exploração](notebooks/01_import_explore.ipynb)
- [02 · Controle de qualidade e IGRF](notebooks/02_qc_igrf.ipynb)
- [03 · Nivelamento e micronivelamento](notebooks/03_level_microlevel.ipynb)
- [04 · Interpolação em grade e filtros](notebooks/04_gridding_filters.ipynb)
- [05 · Profundidade e inversão](notebooks/05_depth_inversion.ipynb)
- [06 · Visão geral do fluxo](notebooks/06_workflow_tour.ipynb)
- [07 · Caso de campo Kemess](notebooks/07_search_iii_kemess.ipynb)
- [08 · Rede gravimétrica, Bouguer e inversão 3D](notebooks/08_gravity_network_bouguer_inversion.ipynb)
- [09 · Radiometria IAEA e mapa ternário](notebooks/09_radiometry_iaea_ternary.ipynb)
