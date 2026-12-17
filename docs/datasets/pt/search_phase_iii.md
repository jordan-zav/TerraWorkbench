# Search Phase III / Kemess

[English](../en/search_phase_iii.md) · [Español](../es/search_phase_iii.md) · [Português](search_phase_iii.md)

| Resumo |
| --- |
| Caso candidato a treinamento e tutoriais com levantamento magnetométrico aéreo. |
| Baixe os arquivos originais pela Geoscience BC. A redistribuição neste repositório exige permissão. |

<a id="source-citation-and-use"></a>

## Fonte, citação e condições de uso

CGG Canada Services Ltd. (2018). *Search Project Phase III: MIDAS High Resolution Magnetic and Radiometric Survey, project 701503*. Preparado para a Geoscience BC Society. Relatório da Geoscience BC 2018-02, 72 pp. O levantamento foi realizado em 2017 na região de Omineca, no centro-norte da Colúmbia Britânica, Canadá. Cite a Geoscience BC como entidade publicadora dos dados e identifique os recortes, a decimação e o processamento posterior. [Projeto oficial](https://www.geosciencebc.com/projects/2017-sea02/) · [Link curto do projeto](https://geosciencebc.com/?p=2227) · [Relatório técnico](https://cdn.geosciencebc.com/project_data/GBCReport2018-02/GBCR2018-02-Report.pdf).

A página do projeto oferece downloads públicos. A Geoscience BC confirmou em dezembro de 2026 que os mapas e figuras derivados destes tutoriais podem ser publicados, com citação completa do relatório e reconhecimento da Geoscience BC como fonte dos dados. A confirmação não inclui a redistribuição dos dados originais nem do recorte de Kemess, nem o treinamento de modelos. Consulte a [Geoscience BC](https://www.geosciencebc.com/contactus/) antes desses usos.

<a id="download-and-prepare-kemess"></a>

## Baixar e preparar os dados de Kemess

Abra a página do projeto e vá até **Deliverables → Final Deliverables**. Em **Survey Data → Magnetic Database**, escolha o ZIP ASCII para preparar o CSV do tutorial. Reserve cerca de 13 GB para o ZIP e os três arquivos XYZ extraídos. [Projeto 2017-SEA02 da Geoscience BC](https://www.geosciencebc.com/projects/2017-sea02/)

![Entregáveis da Geoscience BC com as opções ASCII Magnetics, GDB Magnetics e Geosoft Grids.](../images/search-phase-iii-deliverables.png)

Fonte da captura · [Geoscience BC](https://www.geosciencebc.com/projects/2017-sea02/)

| Pacote na página do provedor | Uso |
| --- | --- |
| **GBCR2018-02-ASCII-Magnetics** | Use para gerar o CSV do tutorial. |
| **GBCR2018-02-GDB-Magnetics** | Use para praticar a importação de um GDB do Geosoft. |
| **GBCR2018-02-Geosoft Grids** | Procure em **Processed Files** para comparar com os GRD da contratada. |

Siga os termos que a Geoscience BC fornecer no download e confirme as permissões antes de redistribuir os dados ou o recorte de Kemess. A CGG exclui garantias no relatório técnico. [Ressalva do relatório](https://cdn.geosciencebc.com/project_data/GBCReport2018-02/GBCR2018-02-Report.pdf#page=2) · [Contato da Geoscience BC](https://www.geosciencebc.com/contactus/)

<a id="build-the-tutorial-csv--crear-el-csv--gerar-o-csv"></a>

### Gerar o CSV do tutorial

Extraia o ZIP ASCII e execute o [script de recorte](../../../scripts/prepare_kemess.py) com Python 3 a partir da pasta do TerraWorkbench. Passe como argumento a pasta que contém os três XYZ. Se o descompactador não abrir o ZIP, use um compatível com Deflate64, como o [7-Zip](https://www.7-zip.org/).

    python scripts/prepare_kemess.py "GBCR2018-02-ASCII-Magnetics"

Você pode informar o caminho completo da pasta extraída entre aspas. O script gera **Kemess_SearchIII_30km_5Hz.csv** na pasta atual ou no caminho indicado com **--output**. Ele preserva os canais originais e acrescenta date_iso e line_type. O recorte esperado contém **562 355 amostras, 162 linhas de voo e 17 linhas de controle**. Ao lado do CSV, o script grava **Kemess_SearchIII_30km_5Hz.metadata.txt** com a citação, o SHA-256 de cada entrada, a janela de recorte, a regra de decimação e as contagens, faixas e SHA-256 do CSV. Mantenha os dois arquivos juntos.

O recorte abrange 30 × 30 km em NAD83 / UTM 9N (EPSG:26909), de 621772.638 a 651772.638 na coordenada leste e de 6307926.723 a 6337926.723 na coordenada norte. Preserva a ordem dos arquivos e registros e retém os décimos pares do tempo fiducial para passar de 10 Hz a 5 Hz. Guarde os dados originais e o CSV fora do Git. Coloque o CSV na pasta de trabalho do caderno ou informe seu caminho em TW_KEMESS_CSV.

[Open the tutorial](../../guides/en/search_iii_kemess.md) · [Abrir el tutorial](../../guides/es/search_iii_kemess.md) · [Abrir o tutorial](../../guides/pt/search_iii_kemess.md)

<a id="acquisition"></a>

## Aquisição

A plataforma MIDAS instalada em helicóptero levava sensores magnéticos a bombordo e a boreste que registravam a 10 Hz. As linhas de produção tinham espaçamento de 250 m e direções de 55°/235°. As linhas de controle tinham espaçamento de 2 500 m e direções de 145°/325°. A altura nominal era de 80 m sobre a superfície. A CGG informou altura média efetiva de 95 m e velocidade média em relação ao solo de 93 km/h. Consulte o resumo da aquisição, o traçado nominal e a sequência de processamento no [relatório técnico](https://cdn.geosciencebc.com/project_data/GBCReport2018-02/GBCR2018-02-Report.pdf).

<a id="magnetic-line-archive"></a>

## Arquivo de dados magnéticos em linhas

| Canais | Significado |
| --- | --- |
| magport_raw, magstar_raw | Campo total sem compensação dos sensores de bombordo e boreste, em nT. |
| magport_comp, magstar_comp | Leituras magnéticas após compensação do movimento da aeronave, em nT. |
| magport_lag, magstar_lag | Leituras dos sensores corrigidas pelo atraso, em nT. A CGG informa correção de 1,3 s. |
| magport_diu, magstar_diu | Leituras dos sensores após subtrair diurnal_cor das leituras corrigidas pelo atraso, em nT. |
| magport_diu_4th, magstar_diu_4th | Quarta diferença normalizada de cada sensor após a correção diurna, em nT, para avaliar ruído e picos espúrios. |
| diurnal, diurnal_cor | Campo medido na estação-base e variação sincronizada após remover o nível de base regional, respectivamente, em nT. Subtraia diurnal_cor. |
| mag_ave_diu | Campo médio dos dois sensores após a correção diurna, em nT. |
| mag_tie, mag_rmi | Campo residual após subtração do IGRF e nivelamento pelas linhas de controle, e residual final após micronivelamento, respectivamente, em nT. |
| mag_tmi, igrf | Campo total nivelado final e IGRF modelado pela contratada, respectivamente, em nT. A CGG informa que somou novamente o campo modelado ao residual nivelado para obter o TMI. |
| gpsz, dem | Cota GPS de voo e cota do terreno referidas ao nível médio do mar, em m. |
| altrad_heli, altlas_heli | Altura do helicóptero sobre a superfície estimada por radar e laser, em m. |
| transgrad | Gradiente horizontal transversal medido pelo par de sensores e nivelado, em nT/m. |
| lat_wgs84, long_wgs84 | Latitude e longitude WGS 84, em graus. |
| x_wgs84_9n, y_wgs84_9n | Coordenadas leste e norte em WGS 84 / UTM 9N, em m (EPSG:32609). |
| x_nad83_9n, y_nad83_9n e x_nad83_10n, y_nad83_10n | Coordenadas leste e norte em NAD83 / UTM 9N e 10N, em m (EPSG:26909 e EPSG:26910). |
| line, flight, date, fiducial, time | Identificadores de linha e voo, data do levantamento em formato YYYYMMDD, fiducial HELIDAS em segundos e segundos UTC desde a meia-noite. |
| fx, fy, fz | Componentes do magnetômetro fluxgate em nT, usadas na compensação. |

A estrutura dos dados magnéticos em linhas é descrita na página 33 do [relatório técnico](https://cdn.geosciencebc.com/project_data/GBCReport2018-02/GBCR2018-02-Report.pdf). Preserve os campos da contratada para usá-los como referência de processamento. Esses campos contêm observações processadas e carecem de uma referência comprovada da subsuperfície.

**Dados locais verificados para as capturas de interface.** Kemess_SearchIII_30km_5Hz.csv, NAD83 / UTM zona 9N (EPSG:26909). SHA-256: b5aad42bbb152b8a1f763dbcbb8749ebe51f1e55732c384d68478417c0050609.
