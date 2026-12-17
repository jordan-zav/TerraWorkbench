# Search Phase III / Fase III / Fase III

[English](search_phase_iii.md) · [Español](../es/search_phase_iii.md) · [Português](../pt/search_phase_iii.md)

| English | Español | Português |
| --- | --- | --- |
| Candidate for training and tutorials using an airborne magnetic survey. | Candidato para entrenamiento y tutoriales con un levantamiento magnético aerotransportado. | Candidato a treinamento e tutoriais com levantamento magnético aerotransportado. |
| Access the original files through Geoscience BC. Redistribution in this repository requires permission. | Descargue los archivos originales de Geoscience BC. Se requiere permiso para redistribuirlos en este repositorio. | Baixe os arquivos originais pelo portal Geoscience BC. A redistribuição neste repositório exige permissão. |

## Source, citation and use

CGG Canada Services Ltd. (2018). *Search Project Phase III: MIDAS High Resolution Magnetic and Radiometric Survey, project 701503*. Prepared for Geoscience BC Society. Geoscience BC Report 2018-02, 72 pp. Survey flown in 2017 in the Omineca region of north-central British Columbia, Canada. Cite Geoscience BC as the data publisher and identify any clipping, decimation and further processing. [Official project](https://www.geosciencebc.com/projects/2017-sea02/) · [Project short link](https://geosciencebc.com/?p=2227) · [Technical report](https://cdn.geosciencebc.com/project_data/GBCReport2018-02/GBCR2018-02-Report.pdf).

The project page provides public downloads. Geoscience BC confirmed in December 2026 that the derived maps and figures in these tutorials may be published, with full citation of the report and acknowledgement of Geoscience BC as the data source. The confirmation does not cover redistribution of the original data or the Kemess extract, or model training. Ask [Geoscience BC](https://www.geosciencebc.com/contactus/) before any of those uses.

## Download and prepare Kemess

Open the project page and scroll to **Deliverables → Final Deliverables**. Open **Survey Data → Magnetic Database** and choose the ASCII ZIP to build the tutorial CSV. Allow about 13 GB for the ZIP and the three extracted XYZ files. [Geoscience BC project 2017-SEA02](https://www.geosciencebc.com/projects/2017-sea02/)

Abre la ficha del proyecto y baja a **Deliverables → Final Deliverables**. En **Survey Data → Magnetic Database**, elige el ZIP ASCII para preparar el CSV del tutorial. Reserva unos 13 GB para el ZIP y los tres XYZ extraídos.

Abra a página do projeto e role até **Deliverables → Final Deliverables**. Em **Survey Data → Magnetic Database**, escolha o ZIP ASCII para preparar o CSV do tutorial. Reserve cerca de 13 GB para o ZIP e os três arquivos XYZ extraídos.

![Geoscience BC Deliverables showing ASCII Magnetics, GDB Magnetics and Geosoft Grids.](../images/search-phase-iii-deliverables.png)

Screenshot source / Fuente de la captura / Fonte da captura · [Geoscience BC](https://www.geosciencebc.com/projects/2017-sea02/)

| Archive on the provider’s page | English | Español | Português |
| --- | --- | --- | --- |
| **GBCR2018-02-ASCII-Magnetics** | Start here to create the tutorial CSV. | Empieza aquí para generar el CSV. | Comece aqui para gerar o CSV. |
| **GBCR2018-02-GDB-Magnetics** | Use for the Geosoft GDB import exercise. | Úsalo para practicar la importación GDB. | Use para praticar a importação do GDB. |
| **GBCR2018-02-Geosoft Grids** | Find it under **Processed Files** to compare with the contractor’s GRD products. | Disponible en **Processed Files**. Contiene los GRD de referencia. | Procure em **Processed Files** para comparar com os GRD da contratada. |

Follow any terms Geoscience BC supplies with the download and confirm permissions before redistributing the data or the Kemess extract. CGG disclaims warranties in the technical report. [Report disclaimer](https://cdn.geosciencebc.com/project_data/GBCReport2018-02/GBCR2018-02-Report.pdf#page=2) · [Geoscience BC contact](https://www.geosciencebc.com/contactus/)

Sigue los términos que Geoscience BC indique al descargar y confirma los permisos antes de redistribuir los datos o el recorte de Kemess. El informe técnico incluye el aviso de CGG sobre garantías.

Siga os termos que a Geoscience BC indicar no download e confirme as permissões antes de redistribuir os dados ou o recorte de Kemess. O relatório técnico inclui a ressalva da CGG sobre garantias.

### Build the tutorial CSV / Crear el CSV / Gerar o CSV

**Local data verified for the interface captures.** Kemess_SearchIII_30km_5Hz.csv, NAD83 / UTM zone 9N (EPSG:26909). SHA-256: b5aad42bbb152b8a1f763dbcbb8749ebe51f1e55732c384d68478417c0050609.

Extract the ASCII ZIP and run the [crop script](../../../scripts/prepare_kemess.py) with Python 3 from the TerraWorkbench folder. Pass the folder containing the three XYZ files. If your extraction tool rejects the ZIP, use a Deflate64-compatible extractor such as [7-Zip](https://www.7-zip.org/).

Extrae el ZIP ASCII y ejecuta el script con Python 3 desde la carpeta de TerraWorkbench. Pásale la carpeta que contiene los tres XYZ. Si el descompresor no abre el ZIP, usa uno compatible con Deflate64.

Extraia o ZIP ASCII e execute o script com Python 3 a partir da pasta do TerraWorkbench. Passe a pasta que contém os três XYZ. Se o descompactador não abrir o ZIP, use um compatível com Deflate64.

    python scripts/prepare_kemess.py "GBCR2018-02-ASCII-Magnetics"

You can pass the full path of the extracted folder in quotes. The script creates **Kemess_SearchIII_30km_5Hz.csv** in the current folder, or at the path chosen with **--output**. It keeps the original channels and adds date_iso and line_type. Expect **562,355 samples, 162 flight lines and 17 tie lines**. Next to the CSV it writes **Kemess_SearchIII_30km_5Hz.metadata.txt** with the citation, the SHA-256 of each input file, the crop window, the decimation rule and the counts, ranges and SHA-256 of the CSV. Keep both files together.

Puedes pasar la ruta completa de la carpeta extraída entre comillas. El resultado es **Kemess_SearchIII_30km_5Hz.csv** en la carpeta actual. Usa **--output** para elegir otra ruta. El recorte esperado tiene **562 355 muestras, 162 líneas de vuelo y 17 de control**. Junto al CSV se escribe **Kemess_SearchIII_30km_5Hz.metadata.txt** con la cita, el SHA-256 de cada archivo de entrada, la ventana de recorte, la regla de decimación y los recuentos, rangos y SHA-256 del CSV. Conserve ambos archivos juntos.

Você pode informar o caminho completo da pasta extraída entre aspas. A saída é **Kemess_SearchIII_30km_5Hz.csv** na pasta atual. Use **--output** para escolher outro local. O recorte esperado contém **562 355 amostras, 162 linhas de voo e 17 de controle**. Ao lado do CSV é gravado **Kemess_SearchIII_30km_5Hz.metadata.txt** com a citação, o SHA-256 de cada arquivo de entrada, a janela de recorte, a regra de decimação e as contagens, intervalos e SHA-256 do CSV. Mantenha os dois arquivos juntos.

The crop spans 30 × 30 km in NAD83 / UTM 9N (EPSG:26909), with easting 621772.638–651772.638 and northing 6307926.723–6337926.723. It preserves file and row order and keeps even tenths of fiducial time to go from 10 Hz to 5 Hz. Keep the original data and CSV outside Git. Place the CSV in the notebook working directory or set TW_KEMESS_CSV to its path.

[Open the tutorial](../../guides/en/search_iii_kemess.md) · [Abrir el tutorial](../../guides/es/search_iii_kemess.md) · [Abrir o tutorial](../../guides/pt/search_iii_kemess.md)

## Acquisition

The MIDAS platform on a helicopter carried port and starboard magnetic sensors recording at 10 Hz. Traverses were spaced 250 m at 55°/235° and tie lines 2,500 m at 145°/325°. The nominal height was 80 m above the surface. CGG reported an achieved average height of 95 m and mean ground speed of 93 km/h. See the acquisition summary, nominal line layout and processing sequence in the [technical report](https://cdn.geosciencebc.com/project_data/GBCReport2018-02/GBCR2018-02-Report.pdf).

## Magnetic line archive

| Channels | Meaning |
| --- | --- |
| magport_raw, magstar_raw | Uncompensated total field from the port and starboard sensors, in nT. |
| magport_comp, magstar_comp | Magnetics after aircraft-motion compensation, in nT. |
| magport_lag, magstar_lag | Lag-corrected sensor readings, in nT. CGG reports a 1.3 s lag correction. |
| magport_diu, magstar_diu | Sensor readings after subtracting diurnal_cor from the lagged readings, in nT. |
| magport_diu_4th, magstar_diu_4th | Normalized fourth difference of each diurnally corrected sensor, in nT, used to assess noise and spikes. |
| diurnal, diurnal_cor | Ground base-station field and synchronized variation with the regional base level removed, respectively, in nT. Subtract diurnal_cor. |
| mag_ave_diu | Mean diurnally corrected field of both sensors, in nT. |
| mag_tie, mag_rmi | Residual field after IGRF subtraction and tie leveling, and final residual after microleveling, respectively, in nT. |
| mag_tmi, igrf | Final leveled total field and the contractor's modeled IGRF, respectively, in nT. CGG reports adding the modeled field back to the leveled residual to obtain TMI. |
| gpsz, dem | GPS flight elevation and terrain elevation referenced to mean sea level, in m. |
| altrad_heli, altlas_heli | Radar and laser estimates of helicopter clearance above the surface, in m. |
| transgrad | Leveled measured transverse horizontal gradient from the sensor pair, in nT/m. |
| lat_wgs84, long_wgs84 | WGS 84 latitude and longitude, in degrees. |
| x_wgs84_9n, y_wgs84_9n | WGS 84 / UTM 9N easting and northing, in m (EPSG:32609). |
| x_nad83_9n, y_nad83_9n and x_nad83_10n, y_nad83_10n | NAD83 / UTM 9N and 10N easting and northing, in m (EPSG:26909 and EPSG:26910). |
| line, flight, date, fiducial, time | Line ID, flight ID, YYYYMMDD survey date, HELIDAS fiducial in seconds and UTC seconds since midnight. |
| fx, fy, fz | Fluxgate components in nT, used for compensation. |

The reference for the layout is the magnetic line-data archive on page 33 of the [technical report](https://cdn.geosciencebc.com/project_data/GBCReport2018-02/GBCR2018-02-Report.pdf). Keep contractor fields intact so they can serve as processing references. They are processed observations and do not supply subsurface ground truth.
