# Inventario de evidencia de gradiometría medida

Consulta: 2026-12-03. Alcance: campañas públicas, componentes realmente adquiridas, ejes, unidades, CRS y permiso de uso. Esta revisión no demuestra inexistencia de referencias: registra qué se pudo verificar en esta tarea. No se implementa ni se anuncia importación/QC de tensor medido hasta disponer de un contrato y una muestra contrastables.

| Candidato y fuente primaria | Evidencia comprobada | Falta para habilitar el flujo |
| --- | --- | --- |
| [Etheridge AGG 2024, GSQ](https://www.data.qld.gov.au/dataset/gg104290) y [API GSQ](https://geoscience.data.qld.gov.au/api/3/action/package_show?id=gg104290) | Campaña AGG adquirida por Xcalibur en 2024; licencia CC BY 4.0 en el catálogo; recursos separados de datos localizados, grillas e informes. La respuesta JSON completa se conserva en la entrega. | Los recursos S3 de informe y README devolvieron HTTP 403, tanto con la URL del catálogo como con barras normalizadas. No se verificaron encabezados, ejes, unidades ni separación entre componentes adquiridas y reconstruidas. No se presenta como tensor validado. |
| [New Brunswick, compilación](https://www2.gnb.ca/content/gnb/en/departments/erd/open-data/geophysical-data/gravity-gradiometry-compiled.html) | La página oficial distingue Tzz medido de Tz conformado y derivados Shape Index; indica NAD83 NB Double Stereographic y ER Mapper. Incluye campañas Bathurst 2005, Falcon 2013 y SWN 2010. | Una compilación raster no establece por sí sola los canales originales, su marco de ejes, unidades y permiso aplicable a una muestra vectorial reproducible. No se equipara un producto derivado a una medición tensorial. |
| [Kauring, Geoscience Australia](https://www.ga.gov.au/about/projects/resources/kauring) y [paquete SGL](https://ecat.ga.gov.au/geonetwork/srv/api/records/e9e9c7f7-6896-384f-e044-00144fdd4fa6?language=eng) | Sitio de prueba de gravedad aérea y gradiometría; el paquete SGL exige consultar su acuerdo de licencia y notas. | La presencia de un sitio AGG no convierte el paquete SGL de gravedad aérea en tensor medido. No se verificaron componentes ni permiso del conjunto tensorial pertinente. |

## Decisión y continuidad

No se añadió un importador de gradiometría medida ni un resultado de contraste para este alcance. Tampoco se usaron gradientes calculados desde grillas como sustitutos. Para continuar, obtener de una fuente autorizada datos localizados y diccionario del instrumento con componentes adquiridas, signos y marco de ejes, unidades, CRS completo y permiso. Contrastar lectura y QC con el informe del proveedor, preservando la distinción entre medido, filtrado y reconstruido. No se requieren materiales privados.

## English

Measured tensor import/QC is not enabled. Public catalogues identify candidate surveys, but the accessible records and samples did not establish the complete measured-component contract. Etheridge catalogue metadata were obtained; its report and README download URLs returned HTTP 403. New Brunswick publishes a compiled measured Tzz product but this review did not verify the original component dictionary, units and applicable sample permission. Kauring's airborne-gravity package is not evidence of acquired tensor channels. This is a bounded evidence inventory, not a claim that suitable public data do not exist.

## Português

A importação/QC de tensor medido não foi habilitada. Catálogos públicos identificam candidatos, mas os registros e amostras acessíveis não estabeleceram o contrato completo das componentes medidas. Os metadados de Etheridge foram obtidos; URLs de relatório e README retornaram HTTP 403. New Brunswick publica Tzz medido compilado, mas esta revisão não confirmou o dicionário original, unidades e permissão aplicável à amostra. O pacote de gravidade aérea de Kauring não comprova canais tensoriais adquiridos. Este é um inventário limitado, não uma afirmação de inexistência de dados públicos adequados.
