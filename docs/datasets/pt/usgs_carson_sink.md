# Carson Sink CG-5

[English](../en/usgs_carson_sink.md) · [Español](../es/usgs_carson_sink.md) · [Português](usgs_carson_sink.md)

| Resumo |
| --- |
| Levantamento gravimétrico terrestre no oeste de Nevada, com ocupações diárias CG-5, bases fixas e reduções publicadas por estação. |
| Use o arquivo GDR para as leituras e a comparação, e o MDE 3DEP do USGS para o terreno. |

<a id="source-citation-and-use"></a>

## Fonte, citação e condições de uso

Use a citação do GDR conforme publicada. E., James (2013). *Gravity Survey of the Carson Sink - Data and Maps*. University of Nevada, Geothermal Data Repository, DOI 10.15121/1136729. A Zonge International realizou o levantamento para a Universidade de Nevada em Reno. O arquivo contém registros de CG-5 e de LaCoste & Romberg. Este tutorial usa os registros de CG-5 com atribuição CC BY 4.0 e documenta todas as etapas de preparação. [Registro e citação do GDR](https://gdr.openei.org/submissions/361) · [Catálogo e licença do DOE](https://catalog.data.gov/dataset/gravity-survey-of-the-carson-sink-data-and-maps)

Cite o terreno separadamente. U.S. Geological Survey, *3D Elevation Program (3DEP), seamless DEM*, National Map Elevation ImageServer, recortes de Carson Sink em EPSG:26911 a 400 m e 1200 m. Os produtos de elevação USGS 3DEP são dados de domínio público do governo dos Estados Unidos. Os hashes abaixo identificam as respostas de referência do serviço. O serviço pode atualizar o mosaico de elevação de origem. [USGS 3DEP](https://www.usgs.gov/3d-elevation-program/about-3dep-products-services) · [Serviços de elevação do The National Map](https://apps.nationalmap.gov/services/)

<a id="download-and-prepare-carson-sink"></a>

## Baixar e preparar os dados de Carson Sink

| Entrada | Uso | SHA-256 de referência |
| --- | --- | --- |
| [CarsonSink_Gravity_Study_2013.zip](https://gdr.openei.org/files/361/CarsonSink_Gravity_Study_2013.zip) | Arquivo original de 750 MB, com 19 bancos Geosoft diários de CG-5 em **New_2013_Survey/Data/Daily_gravity_readings**. | **1dc1c901434dcd1c4beebd41f45167a9c6093ae20daef631e41058f76e00bc55** |
| **13023_UNR_CarsonSink_Gravity_2013.csv** em **New_2013_Survey/Data/Gravity_principal_facts** | Valores publicados para comparação. O preparador lê esse arquivo diretamente no ZIP. | **0691f94c9920b7b388c9126ea994b92f3024abc15ed0844a01b5c26891a68fb4** |
| **13023_UNR_Carson_Sink_Gravity_Survey_and_Integration_Report_ 14Feb14.pdf** em **Report** | Relatório do levantamento e apêndice E com a ficha histórica da Base 9. | **3c7f355afc48d88ccf220b3333bacff809fdc8070840649b78864522dd90e5f4** |
| [carson-3dep-400.tif](https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer/exportImage?bbox=300000,4320000,396000,4428000&bboxSR=26911&imageSR=26911&size=240,270&format=tiff&pixelType=F32&interpolation=RSP_BilinearInterpolation&f=image) | Baixe o recorte de 240 × 270 com este nome de arquivo para **TC_Omega**. | **a9b4fee00e8abecfbf37bf6220462bdf29a3bce84ba397cb2cd0cb68a35bb0b7** |
| [carson-3dep-1200.tif](https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer/exportImage?bbox=300000,4320000,396000,4428000&bboxSR=26911&imageSR=26911&size=80,90&format=tiff&pixelType=F32&interpolation=RSP_BilinearInterpolation&f=image) | Baixe o recorte de 80 × 90 com este nome de arquivo para o modelo regional espacial de Airy. | **b172c30e2ae02097b26a66342f1522f4f7f078f42307725e0554f698e0552af1** |

Os mesmos downloads servem para os três guias. Mantenha os originais e os produtos de trabalho fora do Git. Os dois recortes do MDE abrangem de 300 000 a 396 000 m na coordenada leste e de 4 320 000 a 4 428 000 m na coordenada norte. Para obter as ocupações, use os 19 GDBs diários **CG5_** e a tabela de dados gravimétricos principais do ZIP.

<a id="build-the-tutorial-csvs--crear-los-csv--gerar-os-csv"></a>

### Gerar os CSVs do tutorial

Execute o [preparador](../../../scripts/prepare_carson_sink.py) na pasta do TerraWorkbench com Python 3.11 ou posterior. A extração automática em modo somente leitura usa o Geosoft GX Python e seu ambiente de execução redistribuível. A exportação de referência usou o GX Python 2026.1. Instale o pacote Python e o ambiente de execução compatíveis por meio do [Seequent GX Developer](https://github.com/GeosoftInc/gxpy). A etapa raster opcional usa Rasterio e NumPy.

    python scripts/prepare_carson_sink.py CarsonSink_Gravity_Study_2013.zip --gx-root "GX runtime" --dem carson-3dep-400.tif --output CarsonSink_prepared

Se já exportou os GDBs diários, passe **--gx-csv "daily CSV exports"** no lugar de **--gx-root**. Preserve o nome base de cada GDB para nomear o CSV e exporte exatamente os cabeçalhos abaixo. Confira as contagens esperadas e compare os hashes do JSON antes de abrir o QGIS.

    Station,Type,Date,Time,X,Y,NAVD88,WGS84_E_HT_M_,Height,SD,Reading,ETC,TideCorr

A opção **--dem-bounds W S E N** recorta em pixels completos no EPSG:26911. Use o MDE completo de 400 m no tutorial para manter a cobertura do terreno. O script verifica a orientação com norte para cima, pixels quadrados, dados finitos e o limite de 250 000 células. Ao indicar **--dem**, confirme nos metadados de origem que as cotas estão referidas ao NAVD88.

| Saída | Conteúdo |
| --- | --- |
| **CarsonSink_CG5_occupations.csv** | 883 ocupações, 667 identificadores de estação e 19 circuitos. São omitidos 16 dos 899 registros de origem porque as bases auxiliares não têm posição ou cota. Os registros seguem o nome do arquivo diário e, dentro dele, a ordem original das linhas. |
| **CarsonSink_CG5_published.csv** | 655 estações de campo pareadas, com as médias por estação das ocupações publicadas que puderam ser pareadas e as unidades originais de redução. Use os valores publicados como referência de processamento. |
| **CarsonSink_3DEP_NAVD88.tif** | Banda 1 verificada ou recorte na grade original, de saída opcional. Preserva as cotas das células do MDE em metros. A reamostragem e a transformação vertical exigem operações separadas. |
| **CarsonSink_CG5.summary.json** | SHA-256 de entradas e saídas, contagens, registro de omissões e valores das bases fixas. Mantenha-o junto aos CSVs. |

[Open the tutorial](../../guides/en/carson_sink_gravity.md) · [Abrir el tutorial](../../guides/es/carson_sink_gravity.md) · [Abrir o tutorial](../../guides/pt/carson_sink_gravity.md)

<a id="reference-frames-and-channels"></a>

## Referenciais e canais

| Canal | Significado |
| --- | --- |
| **x**, **y** | NAD83 / UTM zona 11N, EPSG:26911, metros. **grid_x** e **grid_y** ficam em branco para controles e bases. |
| **ground_m** | Altitude ortométrica H do marco da estação, com referência **NAVD88** (**MSLZ** por convenção no TerraWorkbench). Use-a para a correção clássica de ar livre e o plano do terreno na estação. |
| **ellipsoid_m** | Altura geométrica GPS h do campo **WGS84_E_HT_M_**, vinculada a H pelo modelo geoidal GEOID12A do levantamento. O campo de origem é identificado como WGS84 e o SRC horizontal projetado é NAD83. Uma altura elipsoidal em NAD83 exige uma transformação documentada ou uma fonte que a forneça explicitamente. |
| **station_id**, **circuit_id** | Identificadores de texto. O sufixo **_BASE9003** de um arquivo diário é normalizado para o nome do circuito na tabela de dados principais. |
| **time_s**, **utc** | Horário de origem arredondado e convertido de UTC−07:00 para UTC com um deslocamento de +7 h. Os segundos numéricos são contados a partir de 2013-05-01T00:00:00Z. |
| **meter_at_mark_mgal**, **weight_error_mgal** | Leitura calibrada somada ao produto de 0,3086 mGal/m pela altura do instrumento. O erro padrão tem mínimo de 0,02 mGal. |
| **published_tide_down_mgal**, **instrument_tide_down_mgal** | Termos de correção positivos para baixo, obtidos pela inversão do sinal dos valores aditivos originais. O tutorial calcula o termo de Longman a partir do tempo e da posição. |
| **published_faa_mgal**, **published_sba_b_mgal**, **published_cba_mgal** | Valores publicados de anomalia ar livre, Bouguer simples com Bullard B e Bouguer completa a 2,67 g/cm³. O pareamento usa circuito, estação e segundo UTC. |

O GEOID12A vincula as alturas geométricas e ortométricas do levantamento. Aplique uma transformação de datum documentada antes de combinar cotas de referenciais distintos. A Base 9 usa as coordenadas de 1973, 39°29.71′ N e 118°45.25′ W, interpretadas como NAD27 e transformadas para EPSG:26911 apenas para a maré. Suas alturas ortométrica e geométrica são de aproximadamente 1208 m e 1184 m, respectivamente. A base é excluída da comparação e da grade. São omitidos 10, 4 e 2 registros das estações auxiliares **9002**, **9004** e **9009**, respectivamente, porque o arquivo não fornece geometria ou cota suficiente. [Relatório de campo original e dados](https://gdr.openei.org/submissions/361)
