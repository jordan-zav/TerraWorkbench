# Anomalia magnética de campo total de Lightning Creek

[English](../en/lightning_creek.md) · [Español](../es/lightning_creek.md) · [Português](lightning_creek.md)

Grade da anomalia magnética de campo total sobre o complexo de sills de Lightning Creek, em Queensland, Austrália. O projeto Fatiando a Terra a derivou para documentação e tutoriais a partir do levantamento P1029 da Geoscience Australia.

## Fonte, citação e uso

Citam-se o levantamento original e a grade derivada.

- Geophysical Acquisition & Processing Section (2019). *MIM Data from Mt Isa Inlier, QLD (P1029), magnetic line data, AWAGS levelled*. Geoscience Australia, Canberra. [pid.geoscience.gov.au/dataset/ga/142419](https://pid.geoscience.gov.au/dataset/ga/142419)
- Uieda, L. & Gomez, M. (2022). *Fatiando a Terra Data: Lightning Creek Sill Complex, Australia - Airborne total-field magnetic anomaly grid*. Zenodo. [10.5281/zenodo.7079711](https://doi.org/10.5281/zenodo.7079711)

Ambos são publicados com licença [Creative Commons Atribuição 4.0 Internacional](https://creativecommons.org/licenses/by/4.0/). O TerraWorkbench publica mapas derivados com esta atribuição. O NetCDF é baixado do provedor.

## Ficha

| Item | Valor |
| --- | --- |
| Levantamento original | P1029, 1990–1992, linhas a cada 200 m e 80 m de altura sobre o terreno, nivelado ao AWAGS |
| Processamento dos autores da grade | Recorte, projeção para UTM e interpolação a 50 m na altura de 500 m |
| Tamanho | 346 colunas × 370 linhas |
| SRC | WGS 84 / UTM zona 54S (EPSG:32754). O registro do levantamento declara GDA94 (EPSG:4283). |
| Altura | Ortométrica, 500 m em todos os nós |
| Faixa | −1 785,3 a +3 798,1 nT |

## Baixar e preparar

| Arquivo | SHA-256 |
| --- | --- |
| [lightning-creek-magnetic-grid.nc](https://zenodo.org/records/7079711/files/lightning-creek-magnetic-grid.nc), 183 298 bytes | d83f5d89f82cee128227746e2edab4498d37a3904c4770752135b7972d64629f |
| **lightning_creek_points.csv**, saída do preparador | 21b374685b0613eaee5c0aa1aeea5339d1cf75fe8b00c69e9bcfd715c70ca6c1 |

O [preparador](../../../scripts/prepare_lightning_creek.py) confere o hash, grava o GeoTIFF descompactado e amostra 289 pontos. A incerteza de 50 nT e a cota de terreno de 250 m do CSV são suposições didáticas acrescentadas pelo preparador.

[Tutorial de inversão magnética vetorial](../../guides/pt/mvi_lightning_creek.md)
