# Notebooks do Core Python

[English](README.md) · [Español](README.es.md) · [Português](README.pt.md)

Use Jupyter com TerraWorkbench Core sem QGIS. Os percursos sintéticos funcionam sem baixar dados. O notebook 07 usa dados de campo opcionais de Search Phase III. Os notebooks 08 e 09 acrescentam comparações de campo opcionais aos percursos sintéticos. Execute a partir do checkout com o interpretador de testes ou instale o Core com os extras de armazenamento, coordenadas, mapas de levantamento, geomagnetismo e inversão. O extra survey-map fornece Shapely para o nivelamento. A execução requer nbformat, nbclient e ipykernel. O executor usa o mesmo interpretador para cada kernel.

1. [Importar e explorar uma base de levantamento](01_import_explore.ipynb)
2. [Controle de qualidade e IGRF](02_qc_igrf.ipynb)
3. [Nivelamento e micronivelamento](03_level_microlevel.ipynb)
4. [Interpolação em grade e filtros de grade](04_gridding_filters.ipynb)
5. [Métodos de profundidade e uma inversão breve](05_depth_inversion.ipynb)
6. [Percurso completo com ferramentas de banco de dados e filtros espectrais](06_workflow_tour.ipynb)
7. [Levantamento magnético Search Phase III / Kemess](07_search_iii_kemess.ipynb) — correções, comparações com a contratada, grade de 50 m, RTP, Tilt, TGA e uma pequena MVI.
8. [Rede terrestre de estações, anomalia de Bouguer e inversão de densidade](08_gravity_network_bouguer_inversion.ipynb)
9. [Radiometria aérea, reduções IAEA e mapa ternário reproduzível](09_radiometry_iaea_ternary.ipynb)

Para o notebook 07, prepare o CSV conforme a [ficha do conjunto de dados](../docs/datasets/en/search_phase_iii.md). Defina TW_KEMESS_CSV com a localização do arquivo ou use o nome indicado no notebook se o abrir diretamente no Jupyter. Para executar a suíte com dados de campo, use o caminho absoluto. O executor atribui um diretório de trabalho a cada kernel. Se o CSV estiver ausente, o notebook explica como obtê-lo e pula os cálculos de campo. Os resultados versionados contêm somente diagnósticos agregados.

Para os notebooks 08 e 09 use Python 3.11 ou posterior e uma versão do Core com os fluxos conectados de terreno, rede e radiometria. A versão 1.2.0.post1 do PyPI é anterior a esses recursos. Use o primeiro comando para uma versão publicada que os inclua ou o segundo a partir do checkout. Com um Core compatível no ambiente do kernel, abra os dois notebooks diretamente no Jupyter. Ambos geram suas entradas sintéticas.

    pip install "terraworkbench[all]" nbformat nbclient ipykernel

    python -m pip install ".[all]" nbformat nbclient ipykernel

Defina TW_CARSON_OCCUPATIONS_CSV e TW_CARSON_DEM_TIF em conjunto para a comparação de [Carson Sink](../docs/datasets/en/usgs_carson_sink.md). Defina TW_HYDRAULIC_RAD_CSV para [Hydraulic](../docs/datasets/en/nrcan_hydraulic.md). Use caminhos absolutos para os três arquivos. Os notebooks descrevem as entradas preparadas e a calibração.

A partir da raiz do repositório, execute o [executor de notebooks](../scripts/run_notebooks.py).

    python scripts/run_notebooks.py --output /caminho/para/executados

O executor usa um diretório temporário novo por notebook e registra tempos de execução e hashes de origem. Ao abri-los diretamente no Jupyter, os notebooks 08 e 09 escrevem em um novo subdiretório de work/. As saídas versionadas são textos curtos da execução padrão. As inversões didáticas ilustram a API e o ajuste aos dados.

[Guias ilustrados do QGIS](../docs/guides/pt/README.md)
