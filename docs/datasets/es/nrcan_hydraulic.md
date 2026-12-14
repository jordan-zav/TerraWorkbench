# NRCan · BC 2004 – G – Hydraulic

[English](../en/nrcan_hydraulic.md) · [Español](nrcan_hydraulic.md) · [Português](../pt/nrcan_hydraulic.md)

| Registro | Valor |
| --- | --- |
| Entidad editora | Natural Resources Canada, Geological Survey of Canada, Canadian Airborne Geophysical Data Base |
| Levantamiento | Magnetometría y radiometría en helicóptero, 19–20 de julio de 2005, 419 km de líneas, separación de 500 m entre líneas de levantamiento y 4 000 m entre líneas de control, direcciones nominales de 90°/0° (referencia de azimut sin especificar), altura media del sensor de 120 m (archivo auxiliar de CAGDB). |
| Catálogo | [Conjunto de datos de Gobierno Abierto](https://open.canada.ca/data/en/dataset/adb83480-3044-51b4-9b88-dfe3113a644b) · [API del catálogo](https://open.canada.ca/data/api/3/action/package_show?id=adb83480-3044-51b4-9b88-dfe3113a644b) |
| Obtener archivos del levantamiento | [NRCan / Seequent DAP](https://geophysical-data.canada.ca/Portal/Search) · Hydraulic, 413 / 6 |
| Licencia | [Licencia de Gobierno Abierto de Canadá](https://open.canada.ca/en/open-government-licence-canada), según el catálogo del conjunto de datos. Consulta las [condiciones y la atribución del portal de datos geofísicos de NRCan](https://geophysical-data.canada.ca/Portal/Search). |
| Mapas oficiales | [GSC Open File 5290](https://doi.org/10.4095/222418) · [Descargar el archivo](https://ostr-backend-prod.azure.cloud.nrcan-rncan.gc.ca/server/api/core/bitstreams/34d4a6f3-7b47-4606-a51a-691a448dda91/content), 53 661 302 bytes, SHA-256 cba37d30466764d364be801adbd301968fc8aff39a2b20e4e57ce80e83dd12e0 |
| RMI incluida | GRD Geosoft y archivo auxiliar, NAD83 / UTM zona 10N, 125 m, 45 307 bytes, SHA-256 155659a5d76ecd030ae3c814cfcfc0369daf83e6b3c7e0db7059d20ad42ab625. |

La hoja 9 de Open File 5290 describe la adquisición por Fugro Airborne Surveys con supervisión y control de calidad del GSC. Documenta la compensación de la aeronave, el seguimiento de la variación diurna en una estación base y una red de nivelación basada en cruces de líneas de levantamiento y de control revisados manualmente. La sustracción del IGRF usó el 20 de julio de 2005 y la altura GPS corregida diferencialmente en cada muestra. La hoja especifica interpolación por mínima curvatura a 50 m para el mapa y una primera derivada vertical en el dominio de la frecuencia. La muestra independiente de CAGDB aporta la grilla numérica de RMI de 125 m para el relleno entre los levantamientos de Mount Polley de 1993 y 2003. Su extensión entre centros es de 37,125 km por 5,250 km. El ZIP de Open File 5290 incluye mapas PDF, un archivo léeme y un acuerdo histórico de usuario final. El [registro vigente de OSTR](https://ostrnrcan-dostrncan.canada.ca/handle/1845/180393) indica la licencia abierta (OGL). Conserva el aviso original con el archivo.

La validación usó archivos de NRCan que el usuario había descargado previamente, después de que GDR devolviera HTTP 503 el 1 de diciembre de 2026. Los SHA-256 de abajo identifican las copias locales. Queda pendiente la comparación con los archivos servidos directamente por GDR. El DOI y el archivo OSTR identifican la edición de mapas. GDR identifica los datos numéricos y el informe técnico.

| Entrada | Bytes | SHA-256 |
| --- | ---: | --- |
| BC_2004_G_Hydraulic - GDB Point Data - Final.gdb | 62,284,800 | dc9db69f68dfdfc3a9c6a5f0ee569a2c66b3c22c608678cb64619dab26fe7a9d |
| DB413TR_BC_2004_v3.pdf | 4,003,017 | c91b3cdb2edc168f2e2da4b0868c82005adcea5b810a24b946df74381f930531 |
| ZIP del informe técnico | 2,959,227 | 558326508ee1fdd49c14b659cf9d87ef405341a420f4852e1c28b73853752892 |
| ZIP del campo total residual de 125 m | 64,826 | 27d023d132f4279a8115b861817e1407739ce7a04e4a4efbad6b785bbee5d126 |
| BC_2004_G_Hydraulic_mag_vd1.GRD | 46,149 | 5d7e4b96f63889d6495bda3c90c72934f37a24bb7124a39dae9ccbeebf5b79a6 |
| ZIP de la primera derivada vertical de 125 m | 65,699 | 5f0d439cbfca513cb7e5b5764a2c7ab0b7c9ac0e955d7ac649d82e5406835353 |

DB413TR, pp. 2-14 y 5-1 a 5-2, describe la compensación magnética, la corrección de desplazamientos causados por el ventilador de refrigeración, el retardo medido en un vuelo de prueba, la corrección diurna de longitud de onda larga, la sustracción del IGRF punto a punto y el ajuste manual de líneas y segmentos en cruces revisados. El informe indica un mapa por mínima curvatura a 50 m y una derivada vertical por FFT 2D. El procesamiento publicado no aplicó micronivelación. Los datos de GDR usados aquí aportan RMI y primera derivada vertical a 125 m. Las copias no incluían un producto oficial de reducción al polo (RTP).

<a id="download-and-prepare-hydraulic-radiometry"></a>

## Descarga y preparación de la radiometría de Hydraulic

Abre el [visor de NRCan (Seequent DAP)](https://geophysical-data.canada.ca/Portal/Search), busca **Hydraulic** (proyecto **413**, parte **6**) y obtén allí **GDB Point Data – Final** y **DB413TR**. La guía utiliza la base Geosoft original y las grillas radiométricas oficiales de 125 m. Las coordenadas proyectadas usan **NAD83 / UTM zona 10N (EPSG:26910)**. El levantamiento tiene **125 467** filas a 10 Hz, de las cuales **12 548** contienen observaciones gamma a 1 Hz. Los grupos de origen incluyen **13 líneas de levantamiento** y **10 líneas de control**.

Exporta todos los canales de la GDB con el puente Geosoft en un entorno Python con las vinculaciones de GX Developer. Ejecuta luego el [preparador de Hydraulic](../../../scripts/prepare_hydraulic_radiometry.py), que usa la biblioteca estándar, sobre el CSV del puente. Usa rutas de salida nuevas.

    python qgis_plugin/geosoft_bridge.py --input "BC_2004_G_Hydraulic - GDB Point Data - Final.gdb" --output bridge --extract-all
    python scripts/prepare_hydraulic_radiometry.py "bridge/BC_2004_G_Hydraulic - GDB Point Data - Final_all_channels.csv" Hydraulic.csv --summary Hydraulic.json
    python scripts/prepare_hydraulic_radiometry.py "bridge/BC_2004_G_Hydraulic - GDB Point Data - Final_all_channels.csv" Hydraulic-1Hz.csv --gamma-only --summary Hydraulic-1Hz.json

El preparador conserva el orden original y escribe **source_row** con el número de fila de datos de origen, a partir de uno. Convierte los prefijos **L** y **T** en **traverse** y **tie**, escribe el identificador numérico como **line** y asigna a **control** los valores 0 y 1, respectivamente. Deja en blanco las celdas vacías, los nulos textuales, los números no finitos y los valores ficticios GX negativos de gran magnitud en coma flotante. Conserva los ceros de las razones archivadas. En el CSV completo, las filas sin lectura gamma conservan la navegación y tienen celdas radiométricas vacías. El extracto de 1 Hz selecciona filas con las cuatro ventanas finitas y tiempo vivo positivo. El JSON informa los totales de filas, las retenidas y las de gamma válidas, las clases de adquisición, el recuento de L70040 y ambos hashes de archivo.

| Familia de canales | Entrada o referencia |
| --- | --- |
| Posición y adquisición | **EASTING**, **NORTHING**, **TIME**, **FIDUCIAL**, **FLIGHT**, **DATE** |
| Ventanas instrumentales | **R_POT**, **R_URA**, **R_THO**, **R_TOT**, **R_COS**, **R_UPU** en cps y **R_LIVE** en ms |
| Radón suministrado | **R_RDN**, contribución del radón en la ventana de U orientada hacia abajo, en cps, ya corregida por tiempo vivo |
| Altimetría | **RALT**, altura sobre el terreno medida por radar, y **RALT_STP**, altura efectiva sobre el terreno, en m. **TEMP** en °C. **BALT** es la altitud en m. |
| Conteos corregidos | **C_POT**, **C_URA**, **C_THO** en cps |
| Productos entregados | **F_POT** (%), **F_URA** y **F_THO** (ppm), **F_TOT** (cps), **F_NADR** y **F_TADR** (nGy/h), **F_RUT**, **F_RUK**, **F_RTK** |

| Archivo | SHA-256 |
| --- | --- |
| CSV de todos los canales exportado por el puente y usado en el tutorial | 90964fb596e8af6ab1a659f6374842ae0473f0843a8fa7612ddcb95b982dd2cd |
| Hydraulic.csv | d67947ea79ed38b3fd68facfedb24dc9be25825449691eb23c6e92e3b833bf3c |
| Hydraulic-1Hz.csv | 9e525575431b93d070ee464c5761d7be07ef0d9ee6065c413a61d73d9de1ad99 |
| GRD oficial de K | 2e4e61dab1590e000dfca1bd1bb7b5c3f826d11640eeb8795063e59b2eb3bb0e |
| GRD oficial de eU | 98aa661435752b6ae6bfc4cd233f114bb800d70ced9c059cefcf9810aa4dca5f |
| GRD oficial de eTh | c33601a3a3473da261ba70fca16de5e8b0318821a1d40cdab49c8d6ee9f394d3 |

El formato del CSV puede variar entre versiones del puente. El hash de la GDB de arriba identifica el archivo fuente. Cita Natural Resources Canada (2024), Canadian Airborne Geophysical Data Base, Airborne Geophysics Section, Geological Survey of Canada, Lands and Minerals Sector, Natural Resources Canada. El tutorial aplica la calibración radiométrica de **110 m** descrita en DB413TR §5.2, incluidos los gradientes con la altura de los coeficientes de desmezcla espectral. El control C-FGSC del apéndice B usa **120 m** y gradientes nulos. [English](../../guides/en/hydraulic_radiometry.md) · [Español](../../guides/es/hydraulic_radiometry.md) · [Português](../../guides/pt/hydraulic_radiometry.md)
