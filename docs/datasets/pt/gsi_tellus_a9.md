# GSI · Tellus 2022 A9, Cork

[English](../en/gsi_tellus_a9.md) · [Español](../es/gsi_tellus_a9.md) · [Português](gsi_tellus_a9.md)

| Registro | Valor |
| --- | --- |
| Citação | Geological Survey Ireland. Levantamento geofísico aéreo Tellus, bloco A9 (Cork), publicação radiométrica de 2022. Levantamento realizado de 25 de julho a 21 de setembro de 2021. |
| Referência técnica | Sander Geophysics Limited, relatório técnico TR-904-000 do bloco A9 do Tellus, março de 2022, §9 e tabelas 18–19. [Relatório](https://gsi.geodata.gov.ie/downloads/Geophysics/Reports/GSI_Tellus_TR_904_000.pdf) · [Notas de publicação](https://gsi.ie/wp-content/uploads/2026/07/Tellus_Airborne_Block_A9_Data_Release.pdf) |
| Catálogo | [Bloco A9 do GSI](https://www.gsi.ie/data-and-maps/geophysics/#Tellus2022-A9blockCork) |
| Licença | Contém dados do setor público irlandês (Geological Survey Ireland) sob a licença [Creative Commons Atribuição 4.0 Internacional (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/). Atribua os dados ao GSI e identifique o processamento derivado. |
| Geometria | **IRENET95 / Irish Transverse Mercator (EPSG:2157)**. **251 233** amostras a 1 Hz em **272** seções de linhas de voo. Altura nominal de voo de **60 m** e espaçamento entre linhas de **200 m**. |
| Produtos oficiais | Quatro grades numéricas de **50 m** para K, eU, eTh e TC. O pacote de grades também inclui uma imagem ternária renderizada. |

<a id="download-and-import-tellus-a9"></a>

## Baixar e importar Tellus A9

| Arquivo | SHA-256 |
| --- | --- |
| [GSI_Tellus_A9_RAD_DATA_2022.zip](https://gsi.geodata.gov.ie/downloads/Geophysics/Data/GSI_Tellus_A9_RAD_DATA_2022.zip) | dc67851b9b419cea5d79b1ffd709e05bfc931b73ed10ef6eeced187517d23394 |
| RAD_A9_2022_WEB.XYZ no ZIP de linhas | 87540acbe8bfcc41d5310c83abd779a257d35a8300ee614d43b793c526263fc6 |
| [GSI_Tellus_A9_RAD_GRIDS_2022.zip](https://gsi.geodata.gov.ie/downloads/Geophysics/Data/GSI_Tellus_A9_RAD_GRIDS_2022.zip) | d953baad7ed10c8e20e6940636e5efdd9ad286ff39628bbeba84f8f1e0cbf79a |
| PDF do relatório TR-904-000 | 93c473280caea093663b65c894f5b79f1d5c2bf2a9dc8e5d9b50ad2f69947ff2 |

Extraia os arquivos localmente. Importe **RAD_A9_2022_WEB.XYZ** como **XYZ Geosoft por seções**, com as coordenadas **ITM_X** e **ITM_Y** em EPSG:2157 e o identificador de linha do cabeçalho da seção. Preserve os valores originais de **DATE**. Importe cada GRD numérico oficial no mesmo SRC e no espaçamento original de 50 m. [Importar uma grade Geosoft (inglês)](../../guides/en/geosoft_grd.md)

| Família de canais | Campo e unidade |
| --- | --- |
| Janelas com correção de atraso | **R_POT**, **R_URA**, **R_THO** e **R_TOT**, todos em cps |
| Entradas STP | **E_HGT**, altura efetiva sobre o terreno arquivada, em m STP. **GCLEAR**, altura sobre o terreno em m. **BARO**, altitude barométrica em m. **TEMP**, °C. |
| Concentrações publicadas | **C_POT_DLU** (%), **C_URA_DLU** (ppm), **C_THO_DLU** (ppm), **C_TOT_DLU** (cps) |

O pacote público de linhas omite o tempo vivo e os dados de radiação cósmica, janela de U voltada para cima e espectro completo necessários para reproduzir toda a redução da contratada. Pode-se usar **E_HGT** diretamente. A opção ISA estima a pressão a partir de **BARO** e usa **TEMP** com **GCLEAR**. A comparação de interpolação validada parte das concentrações publicadas e aplica IDW (12 vizinhos, potência 2, raio de 400 m) aos centros das células oficiais após os cortes de altura do relatório (**E_HGT** abaixo de 450 m para K, eTh e TC e abaixo de 300 m para eU). Nas células em comum, **r = 0,9903, 0,9979 e 0,9924** para K, eU e eTh, respectivamente.

[Tutorial em português](../../guides/pt/hydraulic_radiometry.md) · [English tutorial](../../guides/en/hydraulic_radiometry.md) · [Tutorial en español](../../guides/es/hydraulic_radiometry.md)
