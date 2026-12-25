# NRCan · BC III – Toodoggone River

[English](../en/nrcan_toodoggone.md) · [Español](../es/nrcan_toodoggone.md) · [Português](nrcan_toodoggone.md)

| Ficha | Valor |
| --- | --- |
| Editor | Natural Resources Canada, Geological Survey of Canada, Canadian Airborne Geophysical Data Base |
| Levantamento | Campo magnético total, asa fixa, de 21 de julho a 9 de setembro de 1997, 33 682 km de linha, linhas de produção a cada 800 m |
| Catálogo | [Ficha do Open Government](https://open.canada.ca/data/en/dataset/64d48f52-6552-53c0-a471-796c28da87f9) · [API do catálogo](https://open.canada.ca/data/api/3/action/package_show?id=64d48f52-6552-53c0-a471-796c28da87f9) · [Projeto GDR 273](https://gdr.agg.nrcan.gc.ca/gdrdap/dap/index-eng.php?db_project_no=273) |
| Licença | [Licença de Governo Aberto do Canadá](https://open.canada.ca/en/open-government-licence-canada), conforme o catálogo e o registro OSTR |
| Mapas oficiais | [GSC Open File 3495](https://doi.org/10.4095/210115) · [Baixar o arquivo](https://ostr-backend-prod.azure.cloud.nrcan-rncan.gc.ca/server/api/core/bitstreams/6698ddb8-002e-4e91-8c2c-043e94fc200b/content), 91 293 475 bytes, SHA-256 22f0d190f458ff1b3540a4a0370e46b71fc7c7ef27a1150b1f47f51a1c874376 |

A folha 1 identifica a Sander Geophysics e indica linhas de controle a cada 5 km e altura nominal de 305 m sobre o terreno. A superfície de voo foi projetada para reduzir diferenças de cota nos cruzamentos. O processamento publicado incluiu a revisão dos cruzamentos entre linhas de produção e de controle, a interpolação em grade de 200 m do campo total nivelado e a remoção do IGRF para 1997,75 a 2060 m. O mapa sobrepõe um sombreamento do gradiente vertical calculado. O ZIP contém oito folhas cartográficas digitalizadas. [Resumo do programa GSC, pp. 75–77](https://publications.gc.ca/collections/collection_2017/rncan-nrcan/M44-1998-4.pdf#page=82).

A validação usou arquivos baixados antes da NRCan, pois o GDR respondeu HTTP 503 em 1 de dezembro de 2026. Os valores SHA-256 abaixo identificam as cópias locais. A comparação com arquivos fornecidos diretamente pelo GDR está pendente. O DOI e o arquivo OSTR identificam a edição cartográfica. O GDR identifica os dados numéricos e o relatório técnico. Este levantamento é o projeto 273 do catálogo, voado em 1997. [NATGAM Toodoggone 2003](https://open.canada.ca/data/en/dataset/c7a1f39d-9f63-5ddf-92e6-eb21641ada5c) é um voo distinto.

| Entrada | Bytes | SHA-256 |
| --- | ---: | --- |
| gsc_toodoggone.gdb | 40 459 264 | c662239ad4e85ddec30eacb3a7e18e593bb4671d12f8be7205ee8c8f591cf920 |
| DB273TR_BC_III-Toodoggone_River_pdfA.pdf | 9 265 907 | 68dacc0ac635d8781fc84c95a9f470f88566ce1b9deb1a243267add080833257 |
| ZIP do relatório técnico | 9 056 621 | 4cf722d44953f52530fe957aa768fe0112e0d832f0e8de0f572aff7fad0f4b3b |
| rtf_273.GRD, RMI | 1 624 712 | ffcb142b0bfcfeb188f475c2557e3b5463eb79c25561e678b6c4da6eaca28c38 |
| ZIP do campo total residual a 200 m | 1 639 783 | afee61b899076758f6a61133cfc34cdcbe72076e66c45a996a986a7c845ee6c3 |
| tf_273.GRD, campo total | 1 609 107 | 2355e06001906dfc36f73fdf9d9d50e8b8386dd795878c60f3a3fd5bb6eb6957 |
| ZIP do campo total a 200 m | 1 623 353 | 56ad417e88bd2c3d4108d5ac2dd78e02b5e684c51c6e30979b310fe27d64c129 |
| vd1_273.GRD, primeira derivada vertical | 2 206 458 | b69049f3ac0636b473ec74022fe9a09b5d02486d244c6d96f7208c43e1210123 |
| ZIP da primeira derivada vertical a 200 m | 2 222 543 | 66b3abdf8adb97117009a4b7e8f497c518cceb1dcb6d073c2ff6a04f109c5a76 |

O relatório DB273TR, pp. 12 e 20–28, indica defasagem de 0,65 s aplicada na compilação, filtro de 67 pontos para o magnetômetro base, orientações de 90°/0° para linhas de produção e controle e remoção do IGRF 1995 em 1997,62 e 2400 m antes do nivelamento. O IGRF foi restituído antes da interpolação por mínima curvatura. O relatório não menciona decorrugação. A legenda do mapa descreve o campo residual para 1997,75 e 2060 m. A GDB tem longitude e latitude em NAD83 (EPSG:4269). As grades digitais usam NAD83 / UTM 9N (EPSG:26909). A cópia da GDB cobre uma faixa ao sul da extensão das grades. As cópias não incluíam uma RTP oficial.

[Importar e conservar um GRD do Geosoft](../../guides/pt/geosoft_grd.md)
