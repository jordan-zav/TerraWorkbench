# Search Phase III / Kemess

[English](../en/search_phase_iii.md) · [Español](search_phase_iii.md) · [Português](../pt/search_phase_iii.md)

| Resumen |
| --- |
| Caso candidato para entrenamiento y tutoriales con un levantamiento magnetométrico aéreo. |
| Descarga los archivos originales de Geoscience BC. Se requiere permiso para redistribuirlos en este repositorio. |

<a id="source-citation-and-use"></a>

## Fuente, cita y condiciones de uso

CGG Canada Services Ltd. (2018). *Search Project Phase III: MIDAS High Resolution Magnetic and Radiometric Survey, project 701503*. Preparado para Geoscience BC Society. Informe de Geoscience BC 2018-02, 72 pp. El levantamiento se realizó en 2017 en la región de Omineca, en el centro-norte de Columbia Británica, Canadá. Cita a Geoscience BC como entidad editora de los datos e identifica los recortes, la decimación y el procesamiento posterior. [Proyecto oficial](https://www.geosciencebc.com/projects/2017-sea02/) · [Enlace corto al proyecto](https://geosciencebc.com/?p=2227) · [Informe técnico](https://cdn.geosciencebc.com/project_data/GBCReport2018-02/GBCR2018-02-Report.pdf).

La página del proyecto ofrece descargas públicas. Geoscience BC confirmó en diciembre de 2026 que se pueden publicar los mapas y figuras derivados de estos tutoriales, con cita completa del informe y reconocimiento de Geoscience BC como fuente de los datos. La confirmación no incluye la redistribución de los datos originales ni del recorte de Kemess, ni el entrenamiento de modelos. Consulta a [Geoscience BC](https://www.geosciencebc.com/contactus/) antes de esos usos.

<a id="download-and-prepare-kemess"></a>

## Descarga y preparación de Kemess

Abre la página del proyecto y ve a **Deliverables → Final Deliverables**. En **Survey Data → Magnetic Database**, elige el ZIP ASCII para preparar el CSV del tutorial. Reserva unos 13 GB para el ZIP y los tres archivos XYZ extraídos. [Proyecto 2017-SEA02 de Geoscience BC](https://www.geosciencebc.com/projects/2017-sea02/)

![Entregables de Geoscience BC con las opciones ASCII Magnetics, GDB Magnetics y Geosoft Grids.](../images/search-phase-iii-deliverables.png)

Fuente de la captura · [Geoscience BC](https://www.geosciencebc.com/projects/2017-sea02/)

| Paquete en la página del proveedor | Uso |
| --- | --- |
| **GBCR2018-02-ASCII-Magnetics** | Úsalo para generar el CSV del tutorial. |
| **GBCR2018-02-GDB-Magnetics** | Úsalo para practicar la importación de una GDB de Geosoft. |
| **GBCR2018-02-Geosoft Grids** | Disponible en **Processed Files**. Contiene los GRD de referencia. |

Sigue los términos que Geoscience BC indique al descargar y confirma los permisos antes de redistribuir los datos o el recorte de Kemess. CGG excluye garantías en el informe técnico. [Aviso del informe](https://cdn.geosciencebc.com/project_data/GBCReport2018-02/GBCR2018-02-Report.pdf#page=2) · [Contacto de Geoscience BC](https://www.geosciencebc.com/contactus/)

<a id="build-the-tutorial-csv--crear-el-csv--gerar-o-csv"></a>

### Crear el CSV del tutorial

Extrae el ZIP ASCII y ejecuta el [script de recorte](../../../scripts/prepare_kemess.py) con Python 3 desde la carpeta de TerraWorkbench. Pasa como argumento la carpeta que contiene los tres XYZ. Si el descompresor no abre el ZIP, usa uno compatible con Deflate64, como [7-Zip](https://www.7-zip.org/).

    python scripts/prepare_kemess.py "GBCR2018-02-ASCII-Magnetics"

Puedes pasar la ruta completa de la carpeta extraída entre comillas. El script genera **Kemess_SearchIII_30km_5Hz.csv** en la carpeta actual o en la ruta indicada con **--output**. Conserva los canales originales y añade date_iso y line_type. El recorte esperado tiene **562 355 muestras, 162 líneas de vuelo y 17 líneas de control**. Junto al CSV escribe **Kemess_SearchIII_30km_5Hz.metadata.txt** con la cita, el SHA-256 de cada entrada, la ventana de recorte, la regla de decimación y los recuentos, intervalos y SHA-256 del CSV. Conserva ambos archivos juntos.

El recorte abarca 30 × 30 km en NAD83 / UTM 9N (EPSG:26909), de 621772.638 a 651772.638 en el Este y de 6307926.723 a 6337926.723 en el Norte. Conserva el orden de archivos y filas, y retiene las décimas pares del tiempo fiducial para pasar de 10 Hz a 5 Hz. Guarda los datos originales y el CSV fuera de Git. Coloca el CSV en la carpeta de trabajo del cuaderno o asigna su ruta a TW_KEMESS_CSV.

[Open the tutorial](../../guides/en/search_iii_kemess.md) · [Abrir el tutorial](../../guides/es/search_iii_kemess.md) · [Abrir o tutorial](../../guides/pt/search_iii_kemess.md)

<a id="acquisition"></a>

## Adquisición

La plataforma MIDAS instalada en un helicóptero llevaba sensores magnéticos a babor y estribor que registraban a 10 Hz. Las líneas de levantamiento tenían 250 m de separación y orientaciones de 55°/235°. Las líneas de control tenían 2 500 m de separación y orientaciones de 145°/325°. La altura nominal era de 80 m sobre la superficie. CGG informó una altura media real de 95 m y una velocidad media respecto al suelo de 93 km/h. Consulta el resumen de adquisición, el trazado nominal y la secuencia de procesamiento en el [informe técnico](https://cdn.geosciencebc.com/project_data/GBCReport2018-02/GBCR2018-02-Report.pdf).

<a id="magnetic-line-archive"></a>

## Archivo de datos magnéticos de línea

| Canales | Significado |
| --- | --- |
| magport_raw, magstar_raw | Campo total sin compensar de los sensores de babor y estribor, en nT. |
| magport_comp, magstar_comp | Lecturas magnéticas con compensación del movimiento de la aeronave, en nT. |
| magport_lag, magstar_lag | Lecturas de sensor corregidas por retardo, en nT. CGG informa una corrección de 1,3 s. |
| magport_diu, magstar_diu | Lecturas de sensor tras restar diurnal_cor de las lecturas corregidas por retardo, en nT. |
| magport_diu_4th, magstar_diu_4th | Cuarta diferencia normalizada de cada sensor tras la corrección diurna, en nT, para evaluar ruido y picos espurios. |
| diurnal, diurnal_cor | Campo medido en la estación base y variación sincronizada tras retirar el nivel base regional, respectivamente, en nT. Resta diurnal_cor. |
| mag_ave_diu | Campo medio de ambos sensores tras la corrección diurna, en nT. |
| mag_tie, mag_rmi | Campo residual tras sustraer el IGRF y nivelar con las líneas de control, y residual final tras la micronivelación, respectivamente, en nT. |
| mag_tmi, igrf | Campo total nivelado final e IGRF de referencia, respectivamente, en nT. CGG indica que volvió a sumar el campo modelado al residual nivelado para obtener TMI. |
| gpsz, dem | Cota de vuelo GPS y cota del terreno referidas al nivel medio del mar, en m. |
| altrad_heli, altlas_heli | Altura del helicóptero sobre la superficie estimada con radar y láser, en m. |
| transgrad | Gradiente horizontal transversal medido con el par de sensores y nivelado, en nT/m. |
| lat_wgs84, long_wgs84 | Latitud y longitud WGS 84, en grados. |
| x_wgs84_9n, y_wgs84_9n | Coordenadas Este y Norte en WGS 84 / UTM 9N, en m (EPSG:32609). |
| x_nad83_9n, y_nad83_9n y x_nad83_10n, y_nad83_10n | Coordenadas Este y Norte en NAD83 / UTM 9N y 10N, en m (EPSG:26909 y EPSG:26910). |
| line, flight, date, fiducial, time | Identificadores de línea y vuelo, fecha del levantamiento en formato YYYYMMDD, fiducial HELIDAS en segundos y segundos UTC desde medianoche. |
| fx, fy, fz | Componentes del magnetómetro fluxgate en nT, usadas para la compensación. |

La estructura de los datos magnéticos de línea se describe en la página 33 del [informe técnico](https://cdn.geosciencebc.com/project_data/GBCReport2018-02/GBCR2018-02-Report.pdf). Los campos publicados se conservan como referencia de procesamiento. Contienen observaciones procesadas y carecen de una referencia comprobada del subsuelo.

**Datos locales verificados para las capturas de interfaz.** Kemess_SearchIII_30km_5Hz.csv, NAD83 / UTM zona 9N (EPSG:26909). SHA-256: b5aad42bbb152b8a1f763dbcbb8749ebe51f1e55732c384d68478417c0050609.
