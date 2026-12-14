# Carson Sink CG-5 / Carson Sink CG-5 / Carson Sink CG-5

[English](usgs_carson_sink.md) · [Español](../es/usgs_carson_sink.md) · [Português](../pt/usgs_carson_sink.md)

| English | Español | Português |
| --- | --- | --- |
| Ground gravity campaign in western Nevada with daily CG-5 occupations, fixed bases and published station reductions. | Campaña gravimétrica terrestre en el oeste de Nevada, con ocupaciones diarias CG-5, bases fijas y reducciones publicadas por estación. | Levantamento gravimétrico terrestre no oeste de Nevada, com ocupações diárias CG-5, bases fixas e reduções publicadas por estação. |
| Use the GDR archive for readings and comparison. Use the USGS 3DEP DEM for terrain. | Usa el archivo GDR para lecturas y contraste. Usa el MDE 3DEP del USGS para el terreno. | Use o arquivo GDR para leituras e comparação. Use o MDE 3DEP do USGS para o terreno. |

## Source, citation and use

Use the GDR citation as published: E., James (2013). *Gravity Survey of the Carson Sink - Data and Maps*. University of Nevada, Geothermal Data Repository, DOI 10.15121/1136729. The campaign was conducted by Zonge International for the University of Nevada, Reno. The archive contains both CG-5 and LaCoste & Romberg records. This tutorial uses the CG-5 part with CC BY 4.0 attribution and documents all preparation steps. [GDR submission and citation](https://gdr.openei.org/submissions/361) · [DOE catalog and license](https://catalog.data.gov/dataset/gravity-survey-of-the-carson-sink-data-and-maps)

Cite the terrain separately: U.S. Geological Survey, *3D Elevation Program (3DEP), seamless DEM*, National Map Elevation ImageServer, Carson Sink extracts in EPSG:26911 at 400 m and 1200 m. USGS 3DEP elevation products are public-domain U.S. government data. The hashes below identify the reference service responses. The service can revise the underlying elevation mosaic. [USGS 3DEP](https://www.usgs.gov/3d-elevation-program/about-3dep-products-services) · [The National Map elevation services](https://apps.nationalmap.gov/services/)

## Download and prepare Carson Sink

| Input | Use | Reference SHA-256 |
| --- | --- | --- |
| [CarsonSink_Gravity_Study_2013.zip](https://gdr.openei.org/files/361/CarsonSink_Gravity_Study_2013.zip) | Original 750 MB archive, including 19 daily CG-5 Geosoft databases in **New_2013_Survey/Data/Daily_gravity_readings**. | **1dc1c901434dcd1c4beebd41f45167a9c6093ae20daef631e41058f76e00bc55** |
| **13023_UNR_CarsonSink_Gravity_2013.csv** inside **New_2013_Survey/Data/Gravity_principal_facts** | Published comparison values. The preparer reads this ZIP member directly. | **0691f94c9920b7b388c9126ea994b92f3024abc15ed0844a01b5c26891a68fb4** |
| **13023_UNR_Carson_Sink_Gravity_Survey_and_Integration_Report_ 14Feb14.pdf** inside **Report** | Survey report and Appendix E with the historical Base 9 sheet. | **3c7f355afc48d88ccf220b3333bacff809fdc8070840649b78864522dd90e5f4** |
| [carson-3dep-400.tif](https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer/exportImage?bbox=300000,4320000,396000,4428000&bboxSR=26911&imageSR=26911&size=240,270&format=tiff&pixelType=F32&interpolation=RSP_BilinearInterpolation&f=image) | Download the 240 × 270 extract as this filename for **TC_Omega**. | **a9b4fee00e8abecfbf37bf6220462bdf29a3bce84ba397cb2cd0cb68a35bb0b7** |
| [carson-3dep-1200.tif](https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer/exportImage?bbox=300000,4320000,396000,4428000&bboxSR=26911&imageSR=26911&size=80,90&format=tiff&pixelType=F32&interpolation=RSP_BilinearInterpolation&f=image) | Download the 80 × 90 extract as this filename for the spatial Airy regional model. | **b172c30e2ae02097b26a66342f1522f4f7f078f42307725e0554f698e0552af1** |

The downloads are also the inputs for the Spanish and Portuguese guides. Keep the sources and working products outside Git. Both DEM extracts cover easting 300 000–396 000 m and northing 4 320 000–4 428 000 m.

Las descargas sirven para las tres guías. Conserva los originales y los productos de trabajo fuera de Git. Para obtener las ocupaciones, usa los 19 GDB diarios **CG5_** y la tabla de datos principales del ZIP.

Os mesmos downloads servem para os três guias. Mantenha os originais e os produtos de trabalho fora do Git. Use os 19 GDB diários **CG5_** e a tabela de dados principais do ZIP.

### Build the tutorial CSVs / Crear los CSV / Gerar os CSV

Run the [preparer](../../../scripts/prepare_carson_sink.py) from the TerraWorkbench folder with Python 3.11 or later. Automatic read-only GDB extraction uses Geosoft GX Python and its redistributable runtime. The reference export used GX Python 2026.1. Install the compatible Python package and runtime through [Seequent GX Developer](https://github.com/GeosoftInc/gxpy). The optional raster step uses Rasterio and NumPy.

    python scripts/prepare_carson_sink.py CarsonSink_Gravity_Study_2013.zip --gx-root "GX runtime" --dem carson-3dep-400.tif --output CarsonSink_prepared

If you already exported the daily GDBs, pass **--gx-csv "daily CSV exports"** in place of **--gx-root**. Preserve each GDB stem as the CSV filename and export the exact headers below. Confirm the expected counts and compare the hashes in the JSON before opening QGIS.

    Station,Type,Date,Time,X,Y,NAVD88,WGS84_E_HT_M_,Height,SD,Reading,ETC,TideCorr

El script extrae los GDB diarios en modo lectura o usa exportaciones CSV GX con el mismo nombre. La opción **--dem-bounds W S E N** recorta a píxeles completos en coordenadas EPSG:26911. Usa el MDE completo de 400 m en el tutorial para conservar el soporte de terreno. El script verifica una malla norte arriba, píxeles cuadrados, datos finitos y hasta 250 000 celdas. Al indicar **--dem**, confirma con los metadatos de la fuente que las cotas son NAVD88.

O script extrai os GDBs em modo de leitura ou aceita exportações CSV GX com o mesmo nome. A opção **--dem-bounds W S E N** recorta em pixels completos no EPSG:26911. Use o MDE completo de 400 m no tutorial para manter a cobertura do terreno. O script verifica grade com norte para cima, células quadradas, dados finitos e até 250 000 células. Ao indicar **--dem**, confirme nos metadados da fonte que as cotas são NAVD88.

| Output | Contents |
| --- | --- |
| **CarsonSink_CG5_occupations.csv** | 883 occupations, 667 station IDs and 19 circuits. The 899 native records lose 16 auxiliary-base rows with missing position or elevation. Order is daily filename then native row order. |
| **CarsonSink_CG5_published.csv** | 655 matched field stations, with means of matched published occupations per station and original reduction units. The published values are a processing comparison. |
| **CarsonSink_3DEP_NAVD88.tif** | Optional verified band 1 or native-grid crop. It retains DEM cell elevations in metres. Resampling or a vertical transformation requires a separate operation. |
| **CarsonSink_CG5.summary.json** | Input and output SHA-256, counts, omission ledger and fixed-base values. Keep it with the CSVs. |

[Open the tutorial](../../guides/en/carson_sink_gravity.md) · [Abrir el tutorial](../../guides/es/carson_sink_gravity.md) · [Abrir o tutorial](../../guides/pt/carson_sink_gravity.md)

## Reference frames and channels

| Channel | Meaning |
| --- | --- |
| **x**, **y** | NAD83 / UTM zone 11N, EPSG:26911, metres. **grid_x** and **grid_y** are blank for controls and bases. |
| **ground_m** | Orthometric station mark H, source **NAVD88** (conventionally **MSLZ** in TerraWorkbench). Use it for classical free-air and the station terrain plane. |
| **ellipsoid_m** | GPS geometric elevation h from the field **WGS84_E_HT_M_**, linked to H with the survey geoid model GEOID12A. The source field is labelled WGS84, while the horizontal projected CRS is NAD83. A NAD83 ellipsoidal height requires a documented transformation or a source that explicitly supplies it. |
| **station_id**, **circuit_id** | Text identifiers. The suffix **_BASE9003** in one daily filename is normalized to the circuit name used by principal facts. |
| **time_s**, **utc** | Rounded native clock moved from UTC−07:00 to UTC with a +7 h offset. Numeric seconds start at 2013-05-01T00:00:00Z. |
| **meter_at_mark_mgal**, **weight_error_mgal** | Calibrated reading plus 0.3086 mGal/m times instrument height. Standard error floored at 0.02 mGal. |
| **published_tide_down_mgal**, **instrument_tide_down_mgal** | Downward-positive correction terms formed by negating the source additive values. The walkthrough computes the Longman term from time and position. |
| **published_faa_mgal**, **published_sba_b_mgal**, **published_cba_mgal** | Published free-air, simple Bouguer with Bullard B and complete Bouguer at 2.67 g/cm³. Matching uses circuit, station and UTC second. |

GEOID12A links the survey's geometric and orthometric heights. Apply a documented datum transformation before combining elevations from distinct reference systems. Base 9 uses the 1973 coordinates 39°29.71′ N, 118°45.25′ W, interpreted as NAD27 and transformed to EPSG:26911 for tide only. Its elevations are approximately 1208 m orthometric and 1184 m geometric. The base is excluded from the comparison and grid. Auxiliary stations **9002**, **9004** and **9009** lose 10, 4 and 2 records because the archive lacks sufficient geometry or elevation. [Original field report and data](https://gdr.openei.org/submissions/361)
