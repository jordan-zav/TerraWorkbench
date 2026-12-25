# Anomalía magnética de campo total de Lightning Creek

[English](../en/lightning_creek.md) · [Español](lightning_creek.md) · [Português](../pt/lightning_creek.md)

Grilla de la anomalía magnética de campo total sobre el complejo de sills de Lightning Creek, en Queensland, Australia. El proyecto Fatiando a Terra la derivó para documentación y tutoriales a partir del levantamiento P1029 de Geoscience Australia.

## Fuente, cita y uso

Se citan el levantamiento original y la grilla derivada.

- Geophysical Acquisition & Processing Section (2019). *MIM Data from Mt Isa Inlier, QLD (P1029), magnetic line data, AWAGS levelled*. Geoscience Australia, Canberra. [pid.geoscience.gov.au/dataset/ga/142419](https://pid.geoscience.gov.au/dataset/ga/142419)
- Uieda, L. & Gomez, M. (2022). *Fatiando a Terra Data: Lightning Creek Sill Complex, Australia - Airborne total-field magnetic anomaly grid*. Zenodo. [10.5281/zenodo.7079711](https://doi.org/10.5281/zenodo.7079711)

Ambos se publican con licencia [Creative Commons Atribución 4.0 Internacional](https://creativecommons.org/licenses/by/4.0/). TerraWorkbench publica mapas derivados con esta atribución. El NetCDF se descarga de su proveedor.

## Ficha

| Elemento | Valor |
| --- | --- |
| Levantamiento original | P1029, 1990–1992, líneas cada 200 m y 80 m de altura sobre el terreno, nivelado a AWAGS |
| Procesamiento de los autores de la grilla | Recorte, proyección a UTM e interpolación a 50 m a una altura de 500 m |
| Tamaño | 346 columnas × 370 filas |
| SRC | WGS 84 / UTM zona 54S (EPSG:32754). El registro del levantamiento declara GDA94 (EPSG:4283). |
| Altura | Ortométrica, 500 m en todos los nodos |
| Rango | −1 785,3 a +3 798,1 nT |

## Descargar y preparar

| Archivo | SHA-256 |
| --- | --- |
| [lightning-creek-magnetic-grid.nc](https://zenodo.org/records/7079711/files/lightning-creek-magnetic-grid.nc), 183 298 bytes | d83f5d89f82cee128227746e2edab4498d37a3904c4770752135b7972d64629f |
| **lightning_creek_points.csv**, salida del preparador | 21b374685b0613eaee5c0aa1aeea5339d1cf75fe8b00c69e9bcfd715c70ca6c1 |

El [preparador](../../../scripts/prepare_lightning_creek.py) comprueba el hash, escribe el GeoTIFF desempaquetado y toma 289 puntos. La incertidumbre de 50 nT y la cota de terreno de 250 m del CSV son supuestos didácticos que añade el preparador.

[Tutorial de inversión magnética vectorial](../../guides/es/mvi_lightning_creek.md)
