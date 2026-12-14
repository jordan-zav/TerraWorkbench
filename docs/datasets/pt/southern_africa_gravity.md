# Gravimetria terrestre da África Austral v1

[English](../en/southern_africa_gravity.md) · [Español](../es/southern_africa_gravity.md) · [Português](southern_africa_gravity.md)

A compilação da África Austral fornece gravidade absoluta em mGal, longitude e latitude em graus e altitude sobre o nível do mar em metros. O datum horizontal original não foi especificado. Para fins didáticos, o exemplo interpreta as coordenadas como WGS 84 e projeta explicitamente o recorte de 26–28° E e 27–25° S para EPSG:32735. O recorte contém 620 pontos. A hipótese de projeção limita a interpretação posicional.

| Registro | Valor |
| --- | --- |
| Citação | Leonardo Uieda (2022). Fatiando a Terra Data: Southern Africa - Ground-based gravity, v1. Compilação a partir do NOAA NCEI. |
| Identificador persistente | [DOI 10.5281/zenodo.5882430](https://doi.org/10.5281/zenodo.5882430) |
| Fonte e licença | [Publicação e proveniência](https://github.com/fatiando-data/southern-africa-gravity), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) para a compilação redistribuída. As medições originais são de domínio público. |
| Download original | [southern-africa-gravity.csv.xz](https://github.com/fatiando-data/southern-africa-gravity/releases/download/v1/southern-africa-gravity.csv.xz) |
| SHA-256 do download | f5f8e5eb6cd97f104fbb739cf389113cbf28ca8ee003043fab720a0fa7262cac |

O fluxo de trabalho conectado usa diretamente a gravidade absoluta publicada. O arquivo não contém horário de aquisição, ocupações repetidas de bases nem séries de maré. O [exercício sintético](../../guides/pt/gravity_workflow.md) inclui esses campos e um MDE correspondente. O teste básico com dados públicos lê o original compactado, verifica seu hash e registra separadamente o exemplo projetado. O arquivo-fonte é baixado separadamente do complemento.

[English guide](../../guides/en/gravity_workflow.md) · [Guía en español](../../guides/es/gravity_workflow.md) · [Guia em português](../../guides/pt/gravity_workflow.md)
