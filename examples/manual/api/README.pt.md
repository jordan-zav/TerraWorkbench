# Exemplos independentes do manual

[English](README.md) · [Español](README.es.md) · [Português](README.pt.md)

Use Python 3.11 ou posterior. Instale terraworkbench[all] em um ambiente virtual para executar todos os exemplos com os motores portáteis. Cada script aceita --output seguido por um novo diretório e grava summary.json. Execute os scripts pelo caminho correspondente a partir de qualquer diretório.

    python examples/manual/api/guide_quick_start.py --output survey-example
    python examples/manual/api/ch25_api_workflows.py --output api-example
    python examples/manual/api/guide_gravity_workflow.py --output gravity-example
    python examples/manual/api/guide_radiometry_workflow.py --output radiometry-example

Os scripts localizam sample_data em relação à árvore de código. Se usar uma cópia separada dessa pasta, defina TW_SAMPLE_DATA com o caminho absoluto. O guia Kemess aceita dados externos por meio de TW_KEMESS_CSV. Seu resumo registra a omissão se a variável ou o arquivo estiver ausente.

Os guias de gravidade e radiometria usam os CSVs sintéticos e o MDE de gravidade versionados. Eles exigem uma versão do Core com os fluxos conectados de terreno e ternário. A partir do checkout, instale com python -m pip install ".[all]". Cada resumo lista os caminhos de saída relativos à execução e os SHA-256 dos GeoTIFFs. A receita de gravidade identifica o MDE fixado que é copiado ao seu lado. Resolva esse caminho a partir do diretório de execução ao repetir a receita.

A exportação pública do código-fonte omite os dados da NRCan. O exemplo GRD exige o MDE de Hydraulic em sample_data/nrcan/Hydraulic. Consulte as [notas dos dados de exemplo](../../../sample_data/README.md).

Os exemplos usam a interface estável do Core para as operações numéricas que ela oferece e leitores específicos para formatos. O exemplo Geosoft GRD usa Harmonica e Rasterio. Os exemplos de profundidade de fontes e visualizador de inversões exportam matrizes ou tabelas para inspeção. O [manual](../../../docs/manuals/README.md) abrange a persistência do projeto QGIS, a simbologia, a seleção interativa no mapa, os layouts finais e a cena 3D nativa.

| Fluxo | Exemplos | Extras |
| --- | --- | --- |
| Importação e canais de levantamento | [guide_quick_start.py](guide_quick_start.py), [guide_database_channels.py](guide_database_channels.py) | storage |
| Transformação de coordenadas de ida e volta | [ch03_coordenadas.py](ch03_coordenadas.py) | coordinates |
| Geosoft GRD | [guide_geosoft_grd.py](guide_geosoft_grd.py) | harmonica, export |
| Interpolação em grade e micronivelamento | [guide_gridding.py](guide_gridding.py), [guide_magnetic_processing.py](guide_magnetic_processing.py) | storage, coordinates, export |
| Profundidade e inversão | [guide_depth_inversion.py](guide_depth_inversion.py), [ch29_visor_inversiones.py](ch29_visor_inversiones.py) | inversion, export |
| Lineamentos | [ch31_lineamientos.py](ch31_lineamientos.py) | lineaments, export |
| Bouguer completa, mínima curvatura, 1VD e Airy | [guide_gravity_workflow.py](guide_gravity_workflow.py) | storage, coordinates, survey-map, harmonica, export |
| Redução gama IAEA, STP e repetição de ternário com Hann | [guide_radiometry_workflow.py](guide_radiometry_workflow.py) | storage, tables, coordinates, export |
| Recorte de referência de Kemess | [guide_search_iii_kemess.py](guide_search_iii_kemess.py) | all |

Os resultados demonstram a reprodutibilidade para as entradas e a versão dos exemplos. A validação de campo está documentada nos guias dos conjuntos de dados.
