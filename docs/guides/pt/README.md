# Fluxos passo a passo

[English](../en/README.md) · [Español](../es/README.md) · [Português](../pt/README.md)

Escopo: são tutoriais de interface, não validação científica ou de campo. Devem ser revisados QC, suporte, resíduos e hipóteses de cada conjunto de dados. Os controles do plugin são mostrados em português; alguns botões do QGIS permanecem em inglês. O fluxo GRD e a árvore de grupos usam capturas revisadas em inglês. Fontes e hashes: [procedência](../images/provenance.json).

- [Aeromagnetometria de baixa latitude no Altiplano boliviano](altiplano_low_latitude.md) · [Ficha de dados](../../datasets/pt/noaa_bolivian_altiplano.md) · [Script de preparação](../../../scripts/prepare_altiplano.py)
- [Importar um levantamento e visualizar linhas](quick_start.md) — 10 capturas
- [Bancos, linhas e canais](database_channels.md) — 18 capturas
- [Processamento magnético com uma receita](magnetic_processing.md) · [Diagrama](../images/pt-workflow-magnetic.svg) — 7 capturas
- [Criar uma grade de um canal](gridding.md) — 8 capturas
- [Profundidade de fontes e inversão](depth_inversion.md) — Capturas e valores padrão de uma execução pequena no QGIS
- [Transecto de inversão, A/B/B−A vertical e suporte](inversion_transect.md)
- [Cena 3D integrada](integrated_3d_scene.md)
- [MDE do levantamento e controle Copernicus](integrated_3d_scene.md#mde-do-levantamento-e-controle-copernicus)
  - [Grades geofísicas e MDE da área](integrated_3d_scene.md#grades-geofísicas-e-mde-da-área)
  - [Compartilhar a cena em HTML ou glTF](integrated_3d_scene.md#compartilhar-a-cena)
  - [Interpretar a cena](integrated_3d_scene.md#interpretar-a-cena)
- [Avisos de atualização](../../manuals/pt/02_instalacao.md#avisos-de-atualização)
- [Fluxos sem QGIS com Python e a CLI](headless_python_cli.md)
- [Importar e preservar um GRD Geosoft](geosoft_grd.md) — 5 capturas

- [Processar a magnetometria da fase III no recorte Kemess](search_iii_kemess.md)

  [Página de download da Geoscience BC](https://www.geosciencebc.com/projects/2017-sea02/) · [Qual ZIP baixar e como preparar o CSV de Kemess](../../datasets/pt/search_phase_iii.md#download-and-prepare-kemess)

- [Gravimetria aérea, terrestre e costeira conectada no QGIS](gravity_workflow.md) · [Diagrama](../images/pt-workflow-gravity.svg)
- [Gravimetria terrestre e inversão 3D de densidade com Carson Sink CG-5](carson_sink_gravity.md) · [Ficha de dados](../../datasets/pt/usgs_carson_sink.md) · [Preparador](../../../scripts/prepare_carson_sink.py)
- [Inversão magnética escalar e vetorial em Lightning Creek](mvi_lightning_creek.md) · [Ficha de dados](../../datasets/pt/lightning_creek.md) · [Preparador](../../../scripts/prepare_lightning_creek.py)
- [Radiometria aérea conectada e mapas ternários no QGIS](radiometry_workflow.md) · [Diagrama](../images/pt-workflow-radiometry.svg)
- [Radiometria aérea em Hydraulic e Tellus A9](hydraulic_radiometry.md) · [Hydraulic](../../datasets/pt/nrcan_hydraulic.md#download-and-prepare-hydraulic-radiometry) · [Tellus A9](../../datasets/pt/gsi_tellus_a9.md) · [Preparador](../../../scripts/prepare_hydraulic_radiometry.py)

![Nove etapas do TerraWorkbench, com correções por método e retorno do micronivelamento à interpolação](../images/pt-workflow-overview.svg)

[Manual](../../manuals/pt/README.md) · [Cadernos do núcleo](../../../notebooks/README.pt.md)

[Exportação de pranchas no QGIS](../../manuals/pt/30_interpretacao_mapas.md#exportar-uma-prancha-geofísica) · [Referência de ferramentas por etapa](tool_reference.md)

[Worms por continuação e robustez de profundidade](potential_structure.md).

- [Perfis editáveis GRAV–MAG 2D](potential_forward.md)
- [Guias técnicas](../technical/README.md)

## Solução de problemas

[Buscar por sintoma](troubleshooting.md)
