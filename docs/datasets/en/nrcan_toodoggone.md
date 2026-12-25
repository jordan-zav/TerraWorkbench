# NRCan · BC III – Toodoggone River

[English](nrcan_toodoggone.md) · [Español](../es/nrcan_toodoggone.md) · [Português](../pt/nrcan_toodoggone.md)

| Record | Value |
| --- | --- |
| Publisher | Natural Resources Canada, Geological Survey of Canada, Canadian Airborne Geophysical Data Base |
| Survey | Total field magnetics, fixed-wing, 21 July–9 September 1997, 33,682 line-km, 800 m traverse spacing |
| Catalogue | [Open Government dataset](https://open.canada.ca/data/en/dataset/64d48f52-6552-53c0-a471-796c28da87f9) · [Catalogue API](https://open.canada.ca/data/api/3/action/package_show?id=64d48f52-6552-53c0-a471-796c28da87f9) · [GDR project 273](https://gdr.agg.nrcan.gc.ca/gdrdap/dap/index-eng.php?db_project_no=273) |
| Licence | [Open Government Licence – Canada](https://open.canada.ca/en/open-government-licence-canada), as identified in the catalogue and the OSTR record |
| Official maps | [GSC Open File 3495](https://doi.org/10.4095/210115) · [Archive download](https://ostr-backend-prod.azure.cloud.nrcan-rncan.gc.ca/server/api/core/bitstreams/6698ddb8-002e-4e91-8c2c-043e94fc200b/content), 91,293,475 bytes, SHA-256 22f0d190f458ff1b3540a4a0370e46b71fc7c7ef27a1150b1f47f51a1c874376 |

Sheet 1 names Sander Geophysics and specifies 5 km control spacing and 305 m nominal terrain clearance. The flight surface was designed to reduce elevation differences at crossings. The published processing included reviewed traverse and control intersections, 200 m gridding of the levelled total field and IGRF removal for 1997.75 at 2,060 m. The map overlays shading from the calculated vertical gradient. The ZIP contains eight scanned cartographic sheets. [GSC program summary, pp. 75–77](https://publications.gc.ca/collections/collection_2017/rncan-nrcan/M44-1998-4.pdf#page=82).

The validation used files previously downloaded from NRCan, because the GDR returned HTTP 503 on 1 December 2026. The SHA-256 values below identify the local copies. A comparison with files served directly by GDR is pending. The DOI and OSTR archive identify the map edition. GDR identifies the numerical data and technical report. This survey is catalogue project 273, flown in 1997. [NATGAM Toodoggone 2003](https://open.canada.ca/data/en/dataset/c7a1f39d-9f63-5ddf-92e6-eb21641ada5c) is a separate flight.

| Input | Bytes | SHA-256 |
| --- | ---: | --- |
| gsc_toodoggone.gdb | 40,459,264 | c662239ad4e85ddec30eacb3a7e18e593bb4671d12f8be7205ee8c8f591cf920 |
| DB273TR_BC_III-Toodoggone_River_pdfA.pdf | 9,265,907 | 68dacc0ac635d8781fc84c95a9f470f88566ce1b9deb1a243267add080833257 |
| Technical report ZIP | 9,056,621 | 4cf722d44953f52530fe957aa768fe0112e0d832f0e8de0f572aff7fad0f4b3b |
| rtf_273.GRD, RMI | 1,624,712 | ffcb142b0bfcfeb188f475c2557e3b5463eb79c25561e678b6c4da6eaca28c38 |
| 200 m residual total field ZIP | 1,639,783 | afee61b899076758f6a61133cfc34cdcbe72076e66c45a996a986a7c845ee6c3 |
| tf_273.GRD, total field | 1,609,107 | 2355e06001906dfc36f73fdf9d9d50e8b8386dd795878c60f3a3fd5bb6eb6957 |
| 200 m total field ZIP | 1,623,353 | 56ad417e88bd2c3d4108d5ac2dd78e02b5e684c51c6e30979b310fe27d64c129 |
| vd1_273.GRD, first vertical derivative | 2,206,458 | b69049f3ac0636b473ec74022fe9a09b5d02486d244c6d96f7208c43e1210123 |
| 200 m first vertical derivative ZIP | 2,222,543 | 66b3abdf8adb97117009a4b7e8f497c518cceb1dcb6d073c2ff6a04f109c5a76 |

DB273TR, pp. 12 and 20–28, specifies a 0.65 s lag applied during compilation, a 67-point filter for base magnetometer data, 90°/0° traverse/control orientations, and IGRF 1995 removal at 1997.62 and 2,400 m before levelling. The IGRF was restored before minimum-curvature gridding. The report lists no decorrugation. The map legend describes residual field production at 1997.75 and 2,060 m. The GDB has NAD83 longitude and latitude (EPSG:4269). The digital grids use NAD83 / UTM 9N (EPSG:26909). The GDB copy covers a southern strip of the digital grid footprint. No official RTP was available in the copies.

[Import and preserve a Geosoft GRD](../../guides/en/geosoft_grd.md)
