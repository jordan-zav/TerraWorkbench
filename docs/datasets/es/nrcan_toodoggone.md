# NRCan · BC III – Toodoggone River

[English](../en/nrcan_toodoggone.md) · [Español](nrcan_toodoggone.md) · [Português](../pt/nrcan_toodoggone.md)

| Ficha | Valor |
| --- | --- |
| Editor | Natural Resources Canada, Geological Survey of Canada, Canadian Airborne Geophysical Data Base |
| Levantamiento | Campo magnético total, ala fija, del 21 de julio al 9 de septiembre de 1997, 33 682 km de línea, líneas de producción cada 800 m |
| Catálogo | [Ficha de Open Government](https://open.canada.ca/data/en/dataset/64d48f52-6552-53c0-a471-796c28da87f9) · [API del catálogo](https://open.canada.ca/data/api/3/action/package_show?id=64d48f52-6552-53c0-a471-796c28da87f9) · [Proyecto GDR 273](https://gdr.agg.nrcan.gc.ca/gdrdap/dap/index-eng.php?db_project_no=273) |
| Licencia | [Licencia de Gobierno Abierto de Canadá](https://open.canada.ca/en/open-government-licence-canada), según el catálogo y el registro OSTR |
| Mapas oficiales | [GSC Open File 3495](https://doi.org/10.4095/210115) · [Descarga del archivo](https://ostr-backend-prod.azure.cloud.nrcan-rncan.gc.ca/server/api/core/bitstreams/6698ddb8-002e-4e91-8c2c-043e94fc200b/content), 91 293 475 bytes, SHA-256 22f0d190f458ff1b3540a4a0370e46b71fc7c7ef27a1150b1f47f51a1c874376 |

La lámina 1 identifica a Sander Geophysics e indica líneas de control cada 5 km y una altura nominal de 305 m sobre el terreno. La superficie de vuelo se diseñó para reducir las diferencias de cota en los cruces. El procesamiento publicado incluyó la revisión de los cruces entre líneas de producción y de control, el grillado a 200 m del campo total nivelado y la sustracción del IGRF para 1997,75 a 2060 m. El mapa superpone un sombreado del gradiente vertical calculado. El ZIP contiene ocho láminas cartográficas escaneadas. [Resumen del programa GSC, pp. 75–77](https://publications.gc.ca/collections/collection_2017/rncan-nrcan/M44-1998-4.pdf#page=82).

La validación usó archivos descargados antes de NRCan, porque GDR respondió HTTP 503 el 1 de diciembre de 2026. Los valores SHA-256 siguientes identifican las copias locales. Queda pendiente compararlas con los archivos servidos directamente por GDR. El DOI y el archivo OSTR identifican la edición cartográfica. GDR identifica los datos numéricos y el informe técnico. Este levantamiento es el proyecto 273 del catálogo, volado en 1997. [NATGAM Toodoggone 2003](https://open.canada.ca/data/en/dataset/c7a1f39d-9f63-5ddf-92e6-eb21641ada5c) es un vuelo distinto.

| Entrada | Bytes | SHA-256 |
| --- | ---: | --- |
| gsc_toodoggone.gdb | 40 459 264 | c662239ad4e85ddec30eacb3a7e18e593bb4671d12f8be7205ee8c8f591cf920 |
| DB273TR_BC_III-Toodoggone_River_pdfA.pdf | 9 265 907 | 68dacc0ac635d8781fc84c95a9f470f88566ce1b9deb1a243267add080833257 |
| ZIP del informe técnico | 9 056 621 | 4cf722d44953f52530fe957aa768fe0112e0d832f0e8de0f572aff7fad0f4b3b |
| rtf_273.GRD, RMI | 1 624 712 | ffcb142b0bfcfeb188f475c2557e3b5463eb79c25561e678b6c4da6eaca28c38 |
| ZIP del campo total residual a 200 m | 1 639 783 | afee61b899076758f6a61133cfc34cdcbe72076e66c45a996a986a7c845ee6c3 |
| tf_273.GRD, campo total | 1 609 107 | 2355e06001906dfc36f73fdf9d9d50e8b8386dd795878c60f3a3fd5bb6eb6957 |
| ZIP del campo total a 200 m | 1 623 353 | 56ad417e88bd2c3d4108d5ac2dd78e02b5e684c51c6e30979b310fe27d64c129 |
| vd1_273.GRD, primera derivada vertical | 2 206 458 | b69049f3ac0636b473ec74022fe9a09b5d02486d244c6d96f7208c43e1210123 |
| ZIP de la primera derivada vertical a 200 m | 2 222 543 | 66b3abdf8adb97117009a4b7e8f497c518cceb1dcb6d073c2ff6a04f109c5a76 |

El informe DB273TR, pp. 12 y 20–28, indica un desfase de 0,65 s aplicado durante la compilación, un filtro de 67 puntos para el magnetómetro base, orientaciones de 90°/0° para líneas de producción y control, y la sustracción del IGRF 1995 en 1997,62 y 2400 m antes de nivelar. El IGRF se restituyó antes del grillado de mínima curvatura. El informe no menciona decorrugación. La leyenda del mapa describe el campo residual para 1997,75 y 2060 m. La GDB tiene longitud y latitud en NAD83 (EPSG:4269). Las grillas digitales usan NAD83 / UTM 9N (EPSG:26909). La copia de la GDB cubre una franja al sur de la extensión de las grillas. Las copias no incluían una RTP oficial.

[Importar y conservar un GRD de Geosoft](../../guides/es/geosoft_grd.md)
