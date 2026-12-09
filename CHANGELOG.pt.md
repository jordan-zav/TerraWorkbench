# Histórico de alterações

## 1.3.3 — 2026-12-08

- Adiciona importação por arraste em fila no QGIS e no Desktop para .gdb Geosoft (detectando cópias .twarchive verificadas existentes sem abrir o GX), .twarchive, .gxf, .xyz de linhas e viewer_manifest.json.
- Inclui atalhos contextuais em camadas de levantamento para abrir direto o banco ou os perfis, e o Grafo de fluxo interativo por banco e canal com documentação atualizada em EN/ES/PT.

## 1.3.2 — 2026-12-03

- As páginas obsoletas foram removidas e os redirecionamentos para links antigos foram mantidos no leitor do QGIS. Os manuais em inglês, espanhol e português usam os caminhos canônicos dos capítulos.

## 1.3.1 — 2026-12-03

Os nomes dos capítulos correspondem ao idioma. O leitor do QGIS segue os caminhos novos e resolve os links locais anteriores. Os tutoriais de campo colocam o download, o arquivo de entrada e a primeira operação no início. Hydraulic e Toodoggone usam o visualizador da NRCan/Seequent.

## 1.3.0 — 2026-12-03

Consulte as [notas da 1.3.0](docs/releases/1.3.0.pt.md).

## 1.2.0 — 2026-12-01

- Fluxo conectado de espectrometria gama (controle de qualidade, tempo vivo, fundos de aeronave, cósmico e radônio, stripping, altura, concentrações e dose, razões, nivelamento e grade) segundo a IAEA-TECDOC-1363.
- Gravimetria: maré terrestre calculada (Longman 1959, a 4,6 µGal de ETERNA/HW95), ajuste de rede com várias bases e resíduos, e Bouguer completa costeira e marinha.
- Histórico de processamento portátil dentro de cada GeoTIFF, herdado da tabela de origem até o último filtro, com visualizador traduzido, registros por execução e recarga como receita.
- A inversão de vetor magnético regulariza por padrão cada componente separadamente; a direção recuperada coincide com o SimPEG.
- O micronivelamento sugere comprimentos de onda conforme o espaçamento medido; os nomes de camada respeitam o nome do usuário e listam todos os filtros; sombreamento mais suave de perto.
- Validado a partir de dados de linha com levantamentos públicos do NRCan (Hydraulic, Toodoggone River); correções em canais de linha GDB, coordenadas e rejeição de cruzamentos.

- Motor opcional MIRAGE atualizado para 1.4.1.
- Visualizador de inversões e perfis vinculados ao mapa: abas Modelo/Corte/Seção/Cor/Dados, consultas XYZ e propriedade, percurso de profundidade, comparação de variantes e exportações GeoTIFF/PNG/SVG/CSV. Revisão do ajuste registrado com mapas observado/predito/resíduo, resíduos normalizados, paridade e relatório HTML portátil.
- Vista 3D nativa do QGIS para inversões: isosuperfícies limitadas, centros de voxels amostrados, setas MVI, limites da malha, terreno e cortes móveis. Cenas GeoPackage persistentes, tarefas canceláveis e exagero visual explícito preservam valores e coordenadas canônicos.
- 69 filtros, incluindo susceptibilidade aparente, decorrugação de faixas de voo e filtro casado para separar fontes rasas/profundas, com hipóteses e limites documentados. DWT direcional e prévias complementam a pilha de filtros.
- Bancos de levantamentos do tipo Oasis com 45 ferramentas revisadas: importação de seções XYZ Geosoft, versões imutáveis de canais, formatos/unidades persistentes, operações de canal, renumeração/inversão/recorte/reamostragem de linhas, distância/velocidade projetada e relatórios CSV com canal e unidades. O acesso GDB proprietário continua opcional e requer licença separada.
- Referência de 142 ferramentas em inglês, espanhol e português, guias atualizados e notebooks executáveis. A distribuição independente terraworkbench 1.2.0 mantém o import terraworkbench_core, a fachada API estável e a CLI.
- Rampas perceptuais, estado físico de cor comum 2D/3D e GeoRamp, padrões P2–P98 e limites MVI com sinal, histograma editável, unidades compactas e opacidade independente do terreno. Alterações visuais preservam as matrizes originais; cancelamento e ciclo de vida 3D foram reforçados.

### Adicionados

Exploração de inversões com abas Modelo/Corte/Seção/Cor/Dados, seção redimensionável,
consulta XYZ e propriedade com cruzes vinculadas, percurso de profundidades e
exportações GeoTIFF, PNG, SVG e CSV. Rampas integradas, escala logarítmica positiva,
opacidade e histograma com percentis 2–98 %. A revisão inclui mapas de
observado/predito/resíduo na mesma escala, histograma normalizado, gráfico de
paridade e relatório HTML portátil. O painel 3D atualiza limiar, representação,
opacidade, exagero, visibilidade e cortes móveis X/Y/Z no mesmo canvas; inclui
vistas predefinidas e captura com escala física.

O perfil de inversão inclui o traçado correspondente no mapa. Os lineamentos do MIRAGE usam linhas claras com contorno escuro para facilitar a leitura sobre rasters. O visualizador inclui rampas de cores integradas e acesso ao GeoRamp.

A versão 1.2.0 conecta papéis de aquisição, relógios e alturas, QC cartográfico com indicadores, correções magnéticas encadeadas, calibrações aceitas de lag/heading, nivelamento e canais de resultados versionados. Adiciona compensação UAV multissensor, seções de inversão com revisão guiada do ajuste, Euler/Werner/SPI a partir de camadas, modelos de mapas, lineamentos com MIRAGE externo opcional, DWT direcional e diagnóstico funcional de dependências. A distribuição independente é terraworkbench 1.2.0, com import terraworkbench_core, fachada estável terraworkbench_core.api e comando terraworkbench.

O atalho **RTP + Tilt** calcula os dois rasters usando até 10 km de dados
disponíveis ao redor da extensão solicitada. As diferenças centrais são
opcionais para as derivadas horizontais. O filtro Tilt independente oferece
as duas convenções de sinal. O nivelamento por cruzamentos aceita um peso entre
linhas vizinhas de voos distintos. A interpolação bidirecional aceita um canal
de gradiente transversal medido em nT/m com mistura fixa de 25 % e usa PCHIP
onde faltam medições.

As Propriedades do levantamento abrem com o inventário e calculam sob demanda
as métricas de voo, a área estimada e a área detalhada cancelável.
O tutorial de Search Phase III cobre o fluxo de Kemess em inglês, espanhol e português.

### Alterações

A fachada estável é terraworkbench_core.api; adições compatíveis são permitidas em 1.x. Remoções ou alterações incompatíveis exigem versão maior e pelo menos uma versão menor anterior com DeprecationWarning. Unidades, componentes removidos com sinal e proveniência são explícitos. A edição de perfis gera versões; a tabela não edita células originais.

A importação GDB em lotes informa o progresso e permite cancelamento. O leitor
GX limita a espera e avisa quando é preciso iniciar sessão. A interpolação lê
diretamente do armazenamento. A importação de texto detecta o tempo numérico e
sugere unidades. O QC de voo prepara mais rápido os pontos do mapa, inclui o
tempo e conta as sinalizações por teste. A comparação de perfis aceita canais
sem unidades declaradas e oferece um modo de diferença. As camadas filtradas
mostram no nome a grade de entrada e a cadeia de filtros. A interpolação sugere
uma distância de máscara e o RTP IGRF automático usa a data do levantamento
quando disponível.

### Correções

Cancelar acompanha o estado das tarefas; eixos e valores compactos cabem no painel.
A inspeção de resíduos também aceita fit.npz. A liberação 3D desconecta callbacks
de destruição antes de encerrar Qt. Alterações visuais preservam os valores
originais da inversão e as geometrias canônicas XYZ.

O fechamento 3D cancela o trabalho pendente, interrompe as chamadas de sincronização do mapa e libera as vistas nativas na thread da interface antes do encerramento do aplicativo.

A instalação de dependências resolve contra o anfitrião/perfil ativo e instala apenas distribuições resolvidas ausentes, evitando substituir DLL carregadas no Windows ao adicionar inversão após o stack base.

Melhoram-se legendas QC e resumos por linha/sensor, diagnóstico de dependências e proteção dos binários do anfitrião, eixos e precisão do visualizador e aliases/sidecars de unidades. MIRAGE usa staging e journal complete/failed/cancelled; o cancelamento cooperativo mantém diagnósticos. Journal completo marca um conjunto válido, sem garantir atomicidade de todo o sistema de arquivos.

### Compatibilidade

O plugin declara QGIS 3.44–3.99; somente QGIS 3.44.12 no Windows foi testado. GeoRamp é um editor de cores QGIS opcional; as rampas integradas funcionam sem ele. As dependências científicas são diagnosticadas no perfil ativo preservando Python/Qt/GDAL do anfitrião. Instalar o pacote independente não instala o plugin nem QGIS. Python >=3.10; NumPy >=1.23,<3; SciPy >=1.12,<2; inversion/lineaments Python >=3.11; MIRAGE NumPy >=1.26.

### Migração

O nome interno anterior terraworkbench-core/0.1.0 é substituído por terraworkbench/1.2.0; mantém-se o import terraworkbench_core. Novas integrações usam a fachada api. Formatos de workspace e canais originais são preservados; receitas fixam versões de entrada e hashes de calibrações aceitas. NPZ antigos de inversão exigem malha original e CRS declarado antes da conversão. Manifestos permanecem junto aos modelos. Não há DOI de versão atribuído; mantém-se o DOI de conceito.

### Limites

A edição de perfis publica versões derivadas; a tabela paginada é uma prévia e não sobrescreve células originais. Os canais originais são imutáveis. Os trabalhos conectados cobrem magnetometria e gravimetria, com redução, nivelamento, interpolação e filtros gravimétricos. Radiometria usa ferramentas individuais. A 1.3.0 é o objetivo anunciado para worms conectados em 3D em várias alturas, fluxos conectados de radiometria, processamento fora da memória, QGIS 4 e Android; estão fora da 1.2.0.

A versão 1.2.0 está preparada para publicação com data de 22 de novembro de 2026; plugin e distribuição independente usam 1.2.0. Métodos experimentais mantêm seus limites. O DOI de versão 1.2.0 não está atribuído; [CITATION.cff](CITATION.cff) mantém o DOI de conceito. Testes e capturas não certificam recuperação geológica. A revisão científica independente das novidades continua necessária.

## 1.1.0

Adiciona marcas de graduação aos eixos do visualizador de perfis. Melhora a robustez da interpolação e avisa quando a escala da grade solicitada é inadequada para curvatura mínima. Corrige o cálculo de IGRF e tilt. Preserva por padrão o nível médio na redução ao polo (RTP), inclusive na prévia. Adiciona prévia em tempo real à pilha de filtros e recomenda GeoRamp para rampas de cores.
