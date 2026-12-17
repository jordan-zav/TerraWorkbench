# Aeromagnetometria do Altiplano boliviano, 0530-004

[English](../en/noaa_bolivian_altiplano.md) · [Español](../es/noaa_bolivian_altiplano.md) · [Português](noaa_bolivian_altiplano.md)

**Citação.** NOAA National Centers for Environmental Information (NCEI), *Aeromagnetic and Bouger Gravity Data from Bolivia*, G01285, levantamento 0530-004, dados do voo BGM de 1991 fornecidos pela US Trade and Development Agency. Contexto regional em Cady, J. W. e Wise, R. A. (1992), *Gravity and magnetic studies*, USGS Bulletin 1975, pp. 56–62 e pranchas 4 e 5. As campanhas descritas para a compilação da prancha 5 e o voo BGM de 1991 são entregas distintas. O capítulo não estabelece o datum de 0530-004. Os 500 m que a NOAA informa para a **grade composta** também não documentam o espaçamento das linhas deste bloco. [Bulletin 1975](https://doi.org/10.3133/b1975) · [Documentação NOAA da compilação e da BGM](https://www.ngdc.noaa.gov/mgg/gravity/1999/document/html/bolg_doc.html)

O inventário do ZIP inclui DAT, TXT, MAG88T, cabeçalhos, descrições de formato, notas breves dos blocos, registros de conversão e mapas de localização. Não contém grades nem relatório de aquisição e processamento. Cady menciona grades ASCII do voo BGM de 1991 entregues à USTDA que não foram localizadas on-line. Para a fita 1 da compilação regional, declara coordenadas UTM em km, meridiano central −69°, latitude de base −23° e sem falsos leste e norte. Essa descrição não estabelece o SRC nem o datum do voo de 1991.

**Acesso e reutilização, verificados em 15 de dezembro de 2026.** O registro ISO da NOAA informa que o Ministério de Mineração e Metalurgia da Bolívia aprovou a liberação pública, com “Use Constraints: None” e “Access Constraints: None”. O Data.gov mostra CC0 e accessLevel “non-public”, em conflito com a liberação e o acesso aberto da NOAA. O tutorial se apoia no registro oficial da instituição responsável, cita a fonte e publica mapas derivados. O ZIP e o CSV são preparados localmente. [ISO NOAA G01285](https://data.noaa.gov/waf/NOAA/NESDIS/NGDC/MGG/Geophysics/iso/xml/G01285.xml) · [Ficha do Data.gov](https://catalog.data.gov/dataset/aeromagnetic-and-bouger-gravity-data-from-bolivia) · [Download da NOAA](https://www.ngdc.noaa.gov/mgg/trk/aeromag/bolivian_altiplano/bolivian_altiplano.zip)

| Item | Valor |
| --- | --- |
| Identificação | 0530-004. DAT e DOC dizem Area 3 ou BGM3. O cabeçalho H88T diz Area 4. Use o identificador do arquivo. |
| MAG88T | bolivian_altiplano/0530-004/data/mag88t/0530-004.m88t |
| Originais comparados | data/original/0530-004.DAT e 0530-004.txt, Bolivian_Altiplano .FMT e docs/0530-004.DOC. |
| Cobertura medida | 132 682 registros de 12 e 15 de julho de 1991. Latitude −17,4880° a −17,0562°, longitude −69,6483° a −69,0309°. |
| Geometria estimada | Mediana de 24,5 m entre amostras consecutivas. Em um transecto transversal, medianas de 504 e 998 m em dois grupos de espaçamento. |
| SRC e datum horizontal | PSAD56 (EPSG:4248) inferido pela comparação da altitude barométrica menos a altura de radar com GLO-30. Operação EPSG:1202 para a Bolívia até WGS 84 (EPSG:4326), seguida de UTM 19S (EPSG:32719). A NOAA não declara o datum. |
| Alturas | ALT_BAROM de 5163 a 5254 m, com referência vertical não declarada. ALT_RADAR recuperado de 0530-004.txt por linha e fiducial, 132 682 valores de 173 a 1459 m. Medianas de 1178 m na zona de 500 m e 1006 m na de 1000 m. ALT_GPS e ALT_RADAR estão vazios no MAG88T. |

| SHA-256 | |
| --- | --- |
| ZIP | 29f7c693a8244b5bc07ff48ce5ad8e64c7f2c9c8be0282cb453b48ea37b20dd4 |
| MAG88T | 7f456f9a43a48b9912e45080e6300210bf0974fbad64ed81fc1d18535c994890 |
| 0530-004.txt | 8a0bb3eaca18caec7d581026f9367d58f231635a4c0f9e57f7e011f799108291 |
| CSV | ebbf2d9d1d34211e8f332d6fdf5a36b9e06eb0fa341b745a1746b5757833e2b7 |

Abra o [tutorial](../../guides/pt/altiplano_low_latitude.md) e siga o [script de preparação](../../../scripts/prepare_altiplano.py).
