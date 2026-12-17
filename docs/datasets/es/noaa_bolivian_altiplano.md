# Aeromagnetismo del Altiplano boliviano, 0530-004

[English](../en/noaa_bolivian_altiplano.md) · [Español](noaa_bolivian_altiplano.md) · [Português](../pt/noaa_bolivian_altiplano.md)

**Cita.** NOAA National Centers for Environmental Information (NCEI), *Aeromagnetic and Bouger Gravity Data from Bolivia*, G01285, levantamiento 0530-004, datos de vuelo BGM de 1991 aportados por US Trade and Development Agency. Contexto regional en Cady, J. W. y Wise, R. A. (1992), *Gravity and magnetic studies*, USGS Bulletin 1975, pp. 56–62 y láminas 4 y 5. Las campañas descritas para la compilación de la lámina 5 y el vuelo BGM de 1991 son entregas distintas. El capítulo no establece el datum de 0530-004. Los 500 m que NOAA cita para la **grilla compuesta** tampoco documentan el espaciado de vuelo de este bloque. [Bulletin 1975](https://doi.org/10.3133/b1975) · [Documentación NOAA de la compilación y BGM](https://www.ngdc.noaa.gov/mgg/gravity/1999/document/html/bolg_doc.html)

El inventario del ZIP incluye DAT, TXT, MAG88T, cabeceras, formatos, notas breves de bloque, registros de conversión y mapas de ubicación. No contiene grillas ni un informe de adquisición y procesamiento. La nota de Cady menciona grillas ASCII del vuelo BGM de 1991 entregadas a USTDA, que no se localizaron en línea. En la cinta 1 de la compilación regional declara UTM en km, meridiano central −69°, latitud base −23° y sin falso este ni falso norte. Esa descripción no fija el SRC ni el datum del vuelo de 1991.

**Acceso y reutilización, verificados el 15 de diciembre de 2026.** El registro ISO de NOAA indica que el Ministerio de Minería y Metalurgia de Bolivia aprobó la liberación pública, con «Use Constraints: None» y «Access Constraints: None». Data.gov muestra CC0 y accessLevel «non-public», en conflicto con la liberación y la descarga abierta de NOAA. El tutorial se apoya en el registro oficial del custodio, cita la fuente y publica mapas derivados. El ZIP y el CSV se preparan localmente. [ISO NOAA G01285](https://data.noaa.gov/waf/NOAA/NESDIS/NGDC/MGG/Geophysics/iso/xml/G01285.xml) · [Ficha data.gov](https://catalog.data.gov/dataset/aeromagnetic-and-bouger-gravity-data-from-bolivia) · [Descarga NOAA](https://www.ngdc.noaa.gov/mgg/trk/aeromag/bolivian_altiplano/bolivian_altiplano.zip)

| Elemento | Valor |
| --- | --- |
| Identificación | 0530-004. El DAT y el DOC dicen Area 3 o BGM3. La cabecera H88T dice Area 4. Usar el identificador de archivo. |
| MAG88T | bolivian_altiplano/0530-004/data/mag88t/0530-004.m88t |
| Originales comparados | data/original/0530-004.DAT y 0530-004.txt, Bolivian_Altiplano .FMT y docs/0530-004.DOC. |
| Alcance medido | 132 682 registros del 12 y 15 de julio de 1991. Latitud −17,4880° a −17,0562°, longitud −69,6483° a −69,0309°. |
| Geometría estimada | Mediana de 24,5 m entre muestras consecutivas. En un transecto transversal, medianas de 504 y 998 m en dos grupos de separación. |
| SRC y datum horizontal | PSAD56 (EPSG:4248) inferido al contrastar altura barométrica menos radar con GLO-30. Transformación EPSG:1202 para Bolivia a WGS 84 (EPSG:4326), seguida de UTM 19S (EPSG:32719). NOAA no declara el datum. |
| Alturas | ALT_BAROM de 5163 a 5254 m, con referencia vertical sin declarar. ALT_RADAR recuperado de 0530-004.txt por línea y fiducial, 132 682 valores de 173 a 1459 m. Medianas de 1178 m en la zona de 500 m y 1006 m en la de 1000 m. ALT_GPS y ALT_RADAR están vacíos en MAG88T. |

| SHA-256 | |
| --- | --- |
| ZIP | 29f7c693a8244b5bc07ff48ce5ad8e64c7f2c9c8be0282cb453b48ea37b20dd4 |
| MAG88T | 7f456f9a43a48b9912e45080e6300210bf0974fbad64ed81fc1d18535c994890 |
| 0530-004.txt | 8a0bb3eaca18caec7d581026f9367d58f231635a4c0f9e57f7e011f799108291 |
| CSV | ebbf2d9d1d34211e8f332d6fdf5a36b9e06eb0fa341b745a1746b5757833e2b7 |

Abrir el [tutorial](../../guides/es/altiplano_low_latitude.md) y seguir el [preparador](../../../scripts/prepare_altiplano.py).
