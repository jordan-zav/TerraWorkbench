# GSI · Tellus 2022 A9, Cork

[English](../en/gsi_tellus_a9.md) · [Español](gsi_tellus_a9.md) · [Português](../pt/gsi_tellus_a9.md)

| Registro | Valor |
| --- | --- |
| Cita | Geological Survey Ireland. Levantamiento geofísico aéreo Tellus, bloque A9 (Cork), publicación radiométrica de 2022. Vuelo realizado del 25 de julio al 21 de septiembre de 2021. |
| Referencia técnica | Sander Geophysics Limited, informe técnico TR-904-000 del bloque A9 de Tellus, marzo de 2022, §9 y tablas 18–19. [Informe](https://gsi.geodata.gov.ie/downloads/Geophysics/Reports/GSI_Tellus_TR_904_000.pdf) · [Notas de publicación](https://gsi.ie/wp-content/uploads/2026/07/Tellus_Airborne_Block_A9_Data_Release.pdf) |
| Catálogo | [Bloque A9 del GSI](https://www.gsi.ie/data-and-maps/geophysics/#Tellus2022-A9blockCork) |
| Licencia | Contiene datos del sector público irlandés (Geological Survey Ireland) bajo la licencia [Creative Commons Atribución 4.0 Internacional (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/). Atribuye los datos al GSI e identifica el procesamiento derivado. |
| Geometría | **IRENET95 / Irish Transverse Mercator (EPSG:2157)**. **251 233** muestras a 1 Hz en **272** secciones de líneas de vuelo. Altura nominal de vuelo de **60 m** y separación entre líneas de **200 m**. |
| Productos oficiales | Cuatro grillas numéricas de **50 m** para K, eU, eTh y TC. El archivo de grillas también incluye una imagen ternaria renderizada. |

<a id="download-and-import-tellus-a9"></a>

## Descarga e importación de Tellus A9

| Archivo | SHA-256 |
| --- | --- |
| [GSI_Tellus_A9_RAD_DATA_2022.zip](https://gsi.geodata.gov.ie/downloads/Geophysics/Data/GSI_Tellus_A9_RAD_DATA_2022.zip) | dc67851b9b419cea5d79b1ffd709e05bfc931b73ed10ef6eeced187517d23394 |
| RAD_A9_2022_WEB.XYZ en el ZIP de líneas | 87540acbe8bfcc41d5310c83abd779a257d35a8300ee614d43b793c526263fc6 |
| [GSI_Tellus_A9_RAD_GRIDS_2022.zip](https://gsi.geodata.gov.ie/downloads/Geophysics/Data/GSI_Tellus_A9_RAD_GRIDS_2022.zip) | d953baad7ed10c8e20e6940636e5efdd9ad286ff39628bbeba84f8f1e0cbf79a |
| PDF del informe TR-904-000 | 93c473280caea093663b65c894f5b79f1d5c2bf2a9dc8e5d9b50ad2f69947ff2 |

Extrae los archivos en tu equipo. Importa **RAD_A9_2022_WEB.XYZ** como **XYZ Geosoft por secciones**, con las coordenadas **ITM_X** e **ITM_Y** en EPSG:2157 y el identificador de línea del encabezado de sección. Conserva los valores originales de **DATE**. Importa cada GRD numérico oficial en el mismo SRC y con su espaciado original de 50 m. [Importar una grilla Geosoft (inglés)](../../guides/en/geosoft_grd.md)

| Familia de canales | Campo y unidad |
| --- | --- |
| Ventanas con corrección de retardo | **R_POT**, **R_URA**, **R_THO** y **R_TOT**, todos en cps |
| Entradas STP | **E_HGT**, altura efectiva sobre el terreno archivada, en m STP. **GCLEAR**, altura sobre el terreno en m. **BARO**, altitud barométrica en m. **TEMP**, °C. |
| Concentraciones publicadas | **C_POT_DLU** (%), **C_URA_DLU** (ppm), **C_THO_DLU** (ppm), **C_TOT_DLU** (cps) |

El archivo público de líneas omite el tiempo vivo y las entradas de radiación cósmica, ventana de U orientada hacia arriba y espectro completo que hacen falta para reproducir toda la reducción de referencia. Se puede usar directamente **E_HGT**. La opción ISA estima la presión a partir de **BARO** y usa **TEMP** con **GCLEAR**. La comparación de interpolación validada parte de las concentraciones publicadas y aplica IDW (12 vecinos, potencia 2, radio de 400 m) en los centros de celda oficiales tras aplicar los umbrales de altura del informe (**E_HGT** inferior a 450 m para K, eTh y TC e inferior a 300 m para eU). En las celdas comunes, **r = 0,9903, 0,9979 y 0,9924** para K, eU y eTh, respectivamente.

[Tutorial en español](../../guides/es/hydraulic_radiometry.md) · [English tutorial](../../guides/en/hydraulic_radiometry.md) · [Tutorial em português](../../guides/pt/hydraulic_radiometry.md)
