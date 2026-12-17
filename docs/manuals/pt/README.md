# TerraWorkbench: manual completo por capítulos

[English](../en/README.md) · [Español](../es/README.md) · [Português](../pt/README.md)

## Baixe os dados e comece

1. [Baixe o CSV de teste CC0](../../../sample_data/synthetic/synthetic_survey_points.csv) com **Download raw file** no GitHub ou abra a cópia incluída.
2. No QGIS, escolha **Raster → TerraWorkbench → Bancos de levantamentos**, crie um workspace e abra o CSV em **Importar texto / Parquet**. Consulte o [exercício de importação](../../guides/pt/quick_start.md) para ver os controles. O exercício usa o SRC e os metadados do CSV no [README de dados de exemplo](../../../sample_data/README.md). Associe easting e northing a X/Y, line_id a Linha e EPSG:32718 ao SRC do levantamento. A importação desenha as linhas.
3. Para um levantamento real, escolha [Kemess](../../guides/pt/search_iii_kemess.md), [Carson Sink](../../guides/pt/carson_sink_gravity.md) ou [Hydraulic/Tellus A9](../../guides/pt/hydraulic_radiometry.md). Cada guia começa pelo download e pela primeira ação.

Atualizado em 16 de dezembro de 2026 · capítulos 07 e 10. Revisão geral, 16 de novembro de 2026.

Este manual desenvolve desde o início conceitos, procedimentos, contratos e limites dos módulos disponíveis. Complementa o manual prático EN/ES/PT da interface e as campanhas científicas existentes. Documentação não é nova campanha de campo nem declaração de que toda a geofísica esteja resolvida.

## Como usar

Seguir os capítulos em ordem para aprender o ambiente, ou consultar uma disciplina e retornar às convenções compartilhadas. Os capítulos 15 a 17 distinguem modelo, ajuste, convergência e recuperação. APIs experimentais e integração especializada pendente são identificadas no contexto.

Assinaturas completas são extraídas do código. Docstrings originais preservam idioma técnico; notas editoriais, títulos e navegação têm edições ES/EN/PT. IDs, canais, chaves e equações não mudam na tradução.

## Capítulos

| # | Tema |
| ---: | --- |
| 01 | [O que é o TerraWorkbench e como começar](01_inicio.md) |
| 02 | [Instalação, dependências e ambiente](02_instalacao.md) · [Avisos de atualização](02_instalacao.md#avisos-de-atualização) |
| 03 | [Coordenadas, unidades, alturas e convenções](03_coordenadas.md) |
| 04 | [Importação de texto, GRD e dados geoespaciais](04_importacao.md) |
| 05 | [Workspaces, canais, versões e linhagem](05_bancos_canais.md) |
| 06 | [QC, trajetória, tempos e correções de aquisição](06_perfis_qc.md) |
| 07 | [Cruzamentos, nivelamento e interpolação](07_nivelamento_interpolacao.md) |
| 08 | [Filtros espaciais, máscaras e mosaicos](08_filtros_espaciais.md) |
| 09 | [FFT, continuação, derivadas e análise espectral](09_fft_espectros.md) |
| 10 | [Magnetometria, campo principal e fontes compactas](10_magnetometria.md) |
| 11 | [Gravimetria terrestre, redes e modelos 2D](11_gravimetria.md) |
| 12 | [Terreno, isostasia, flexura e tensores](12_terreno_isostasia.md) |
| 13 | [Radiometria gama, espectros e radônio](13_radiometria.md) |
| 14 | [Atributos estruturais e profundidade de fontes](14_estrutura_profundidade.md) |
| 15 | [Modelagem e inversão de gravidade e suscetibilidade](15_inversao_potenciais.md) |
| 16 | [MVI, inversão conjunta e hipóteses estruturais](16_mvi_conjunta.md) |
| 17 | [Convergência, resolução, incerteza e validação](17_resolucao_incerteza.md) |
| 18 | [Resistividade DC, geometria ABMN e PDE](18_eletrica_cc.md) |
| 19 | [IP, SIP, Cole–Cole e histórico de corrente](19_ip_sip.md) |
| 20 | [FDEM, TEM, transientes e magnetotelúrica](20_em_mt.md) |
| 21 | [Potencial espontâneo e redes de referência](21_potencial_espontaneo.md) |
| 22 | [GPR, traços sísmicos e sondagens](22_ondas_sondagens.md) |
| 23 | [Integração multifonte e métodos experimentais](23_integracao_experimentos.md) |
| 24 | [Interface QGIS, formulários, idiomas e capturas](24_interface_qgis.md) |
| 25 | [API Python, trabalhos e workflows reproduzíveis](25_api_fluxos.md) |
| 26 | [Recursos, testes, empacotamento e manutenção](26_recursos_desenvolvimento.md) |
| 27 | [Tutoriais reproduzíveis desde o início](27_tutoriais.md) |
| 28 | [Evidência científica, capítulos de resultados e publicação](28_evidencias_publicacao.md) |
| 29 | [Como visualizar modelos de inversão](29_visualizador_inversoes.md) · [Interpretar a cena](../../guides/pt/integrated_3d_scene.md#interpretar-a-cena) · [Compartilhar a cena](../../guides/pt/integrated_3d_scene.md#compartilhar-a-cena) · [Grades geofísicas e MDE Copernicus](../../guides/pt/integrated_3d_scene.md#grades-geofísicas-e-mde-da-área) · [MDE do levantamento e controle Copernicus](../../guides/pt/integrated_3d_scene.md#mde-do-levantamento-e-controle-copernicus) |
| 30 | [Profundidade de fontes e layouts de campanha](30_interpretacao_mapas.md) |
| 31 | [Lineamentos com o motor MIRAGE instalado](31_lineamentos.md) |

## Referências e material de apoio

- [Referência de API](../../reference/api/pt.md)
- [Inventário estruturado](../../reference/api/core_inventory.json)
- [Notas editoriais de API](../../reference/api/notes/pt.json)
- [Catálogo QGIS](../../reference/catalogues/pt/qgis.md)
- [Fontes e política de citações](fontes.md)
- [Exemplos executados](../_meta/examples.json)
- [Capturas reais do Canadá](../_meta/captures.json)
- [Índice geral](../../README.pt.md)
- [Manual prático](../../handbook/pt/handbook.md)

## Recursos do projeto

- [Apresentação do projeto](../../../README.pt.md)
- [Histórico de alterações](../../../CHANGELOG.pt.md)
- [Dados de exemplo incluídos](../../../sample_data/README.md)

## Imagens e reprodutibilidade

O inventário visual inclui diagramas conceituais, figuras numéricas controladas, workspace e leitor, aquisição, compensação multissensor, indicadores e resumos QC, DWT, visualizador/revisão, profundidade de fontes, quatro layouts e MIRAGE. O registro distingue as imagens de interface de 16 de novembro das históricas. Hashes demonstram identidade; paridade estrutural e renders offscreen não certificam usabilidade, aceitação de janelas estreitas/DPI nem validade geológica.

A leitura exige apenas a árvore documental; links de código precisam do checkout completo. Não são gerados PDFs. Relatórios históricos permanecem no idioma original com métricas e datas intactas.

## O que significa completo

Todo módulo Python de terraworkbench_core tem capítulo na cobertura compartilhada. As três edições têm os mesmos 31 IDs, seções, tabelas e links técnicos verificados por manifesto de paridade. Isso verifica cobertura documental e correspondência estrutural, não validação científica universal ou estabilidade de toda função.

Avaliar cada área com contratos, referências, testes e resultados. Datas e contagens históricas não certificam revisões posteriores.

[31. Lineamentos com o motor MIRAGE instalado](31_lineamentos.md)


[API](25_api_fluxos.md#package-api) · [CLI](25_api_fluxos.md#package-cli) · [BAS](27_tutoriais.md#bas-workflow) · [UAV](27_tutoriais.md#uav-workflow)

[Referência de ferramentas por etapa](../../guides/pt/tool_reference.md)
