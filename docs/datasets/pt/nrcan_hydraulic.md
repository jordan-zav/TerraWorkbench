# NRCan · BC 2004 – G – Hydraulic

[English](../en/nrcan_hydraulic.md) · [Español](../es/nrcan_hydraulic.md) · [Português](nrcan_hydraulic.md)

| Registro | Valor |
| --- | --- |
| Entidade publicadora | Natural Resources Canada, Geological Survey of Canada, Canadian Airborne Geophysical Data Base |
| Levantamento | Magnetometria e radiometria por helicóptero, 19–20 de julho de 2005, 419 km de linhas, espaçamento de 500 m entre linhas de produção e 4 000 m entre linhas de controle, direções nominais de 90°/0° (referência azimutal não especificada), altura média do sensor de 120 m (arquivo auxiliar da CAGDB). |
| Catálogo | [Conjunto de dados de Governo Aberto](https://open.canada.ca/data/en/dataset/adb83480-3044-51b4-9b88-dfe3113a644b) · [API do catálogo](https://open.canada.ca/data/api/3/action/package_show?id=adb83480-3044-51b4-9b88-dfe3113a644b) |
| Obter arquivos do levantamento | [NRCan / Seequent DAP](https://geophysical-data.canada.ca/Portal/Search) · Hydraulic, 413 / 6 |
| Licença | [Licença de Governo Aberto do Canadá](https://open.canada.ca/en/open-government-licence-canada), conforme o catálogo do conjunto de dados. Consulte os [termos e a atribuição do portal de dados geofísicos da NRCan](https://geophysical-data.canada.ca/Portal/Search). |
| Mapas oficiais | [GSC Open File 5290](https://doi.org/10.4095/222418) · [Baixar o arquivo](https://ostr-backend-prod.azure.cloud.nrcan-rncan.gc.ca/server/api/core/bitstreams/34d4a6f3-7b47-4606-a51a-691a448dda91/content), 53 661 302 bytes, SHA-256 cba37d30466764d364be801adbd301968fc8aff39a2b20e4e57ce80e83dd12e0 |
| RMI incluída | GRD Geosoft e arquivo auxiliar, NAD83 / UTM zona 10N, 125 m, 45 307 bytes, SHA-256 155659a5d76ecd030ae3c814cfcfc0369daf83e6b3c7e0db7059d20ad42ab625. |

A folha 9 do Open File 5290 descreve a aquisição pela Fugro Airborne Surveys com supervisão e controle de qualidade do GSC. Registra a compensação da aeronave, o monitoramento da variação diurna em uma estação-base e uma rede de nivelamento baseada em cruzamentos de linhas de produção e de controle revisados manualmente. A subtração do IGRF adotou 20 de julho de 2005 e a altura GPS corrigida diferencialmente em cada amostra. A folha especifica interpolação por mínima curvatura a 50 m para o mapa e uma primeira derivada vertical no domínio da frequência. A amostra independente da CAGDB fornece a grade numérica de RMI de 125 m para o preenchimento entre os levantamentos de Mount Polley de 1993 e 2003. A extensão entre centros é de 37,125 km por 5,250 km. O ZIP do Open File 5290 contém mapas em PDF, um arquivo leia-me e um contrato histórico de usuário final. O [registro atual da OSTR](https://ostrnrcan-dostrncan.canada.ca/handle/1845/180393) indica a licença aberta (OGL). Preserve o aviso original junto ao arquivo.

A validação usou arquivos da NRCan que o usuário já havia baixado, depois de o GDR retornar HTTP 503 em 1 de dezembro de 2026. Os SHA-256 abaixo identificam as cópias locais. A comparação com os arquivos servidos diretamente pelo GDR está pendente. O DOI e o arquivo da OSTR identificam a edição dos mapas. O GDR identifica os dados numéricos e o relatório técnico.

| Entrada | Bytes | SHA-256 |
| --- | ---: | --- |
| BC_2004_G_Hydraulic - GDB Point Data - Final.gdb | 62,284,800 | dc9db69f68dfdfc3a9c6a5f0ee569a2c66b3c22c608678cb64619dab26fe7a9d |
| DB413TR_BC_2004_v3.pdf | 4,003,017 | c91b3cdb2edc168f2e2da4b0868c82005adcea5b810a24b946df74381f930531 |
| ZIP do relatório técnico | 2,959,227 | 558326508ee1fdd49c14b659cf9d87ef405341a420f4852e1c28b73853752892 |
| ZIP do campo total residual de 125 m | 64,826 | 27d023d132f4279a8115b861817e1407739ce7a04e4a4efbad6b785bbee5d126 |
| BC_2004_G_Hydraulic_mag_vd1.GRD | 46,149 | 5d7e4b96f63889d6495bda3c90c72934f37a24bb7124a39dae9ccbeebf5b79a6 |
| ZIP da primeira derivada vertical de 125 m | 65,699 | 5f0d439cbfca513cb7e5b5764a2c7ab0b7c9ac0e955d7ac649d82e5406835353 |

O DB413TR, pp. 2-14 e 5-1 a 5-2, descreve a compensação magnética, a correção de deslocamentos causados pelo ventilador de refrigeração, o atraso medido em voo de teste, a correção diurna de longo comprimento de onda, a subtração do IGRF ponto a ponto e o ajuste manual de linhas e segmentos em cruzamentos revisados. O relatório especifica um mapa por mínima curvatura a 50 m e uma derivada vertical por FFT 2D. O processamento publicado não aplicou micronivelamento. Os dados do GDR usados aqui fornecem RMI e primeira derivada vertical a 125 m. As cópias não continham um produto oficial de redução ao polo (RTP).

<a id="download-and-prepare-hydraulic-radiometry"></a>

## Baixar e preparar a radiometria de Hydraulic

Abra o [visualizador da NRCan (Seequent DAP)](https://geophysical-data.canada.ca/Portal/Search), procure **Hydraulic** (projeto **413**, parte **6**) e obtenha ali **GDB Point Data – Final** e **DB413TR**. O guia usa o banco Geosoft original e as grades radiométricas oficiais de 125 m. As coordenadas projetadas usam **NAD83 / UTM zona 10N (EPSG:26910)**. O levantamento tem **125 467** linhas de dados a 10 Hz, das quais **12 548** contêm observações gama a 1 Hz. Os grupos de origem incluem **13 linhas de produção** e **10 linhas de controle**.

Exporte todos os canais do GDB com a ponte Geosoft em um ambiente Python com as interfaces do GX Developer. Execute então o [preparador de Hydraulic](../../../scripts/prepare_hydraulic_radiometry.py), que usa a biblioteca padrão, sobre o CSV da ponte. Use caminhos de saída novos.

    python qgis_plugin/geosoft_bridge.py --input "BC_2004_G_Hydraulic - GDB Point Data - Final.gdb" --output bridge --extract-all
    python scripts/prepare_hydraulic_radiometry.py "bridge/BC_2004_G_Hydraulic - GDB Point Data - Final_all_channels.csv" Hydraulic.csv --summary Hydraulic.json
    python scripts/prepare_hydraulic_radiometry.py "bridge/BC_2004_G_Hydraulic - GDB Point Data - Final_all_channels.csv" Hydraulic-1Hz.csv --gamma-only --summary Hydraulic-1Hz.json

O preparador preserva a ordem original e grava **source_row** com o número da linha de dados de origem, contando a partir de um. Converte os prefixos **L** e **T** em **traverse** e **tie**, grava o identificador numérico em **line** e atribui a **control** os valores 0 e 1, respectivamente. Deixa em branco as células vazias, os nulos textuais, os números não finitos e os valores fictícios GX negativos de grande magnitude em ponto flutuante. Preserva os zeros das razões arquivadas. No CSV completo, as linhas sem leitura gama mantêm os dados de navegação e as células radiométricas vazias. O extrato de 1 Hz seleciona linhas com as quatro janelas finitas e tempo vivo positivo. O JSON informa o total de linhas, as retidas e as de gama válidas, as classes de aquisição, a contagem de L70040 e os hashes dos dois arquivos.

| Família de canais | Entrada ou referência |
| --- | --- |
| Posição e aquisição | **EASTING**, **NORTHING**, **TIME**, **FIDUCIAL**, **FLIGHT**, **DATE** |
| Janelas instrumentais | **R_POT**, **R_URA**, **R_THO**, **R_TOT**, **R_COS**, **R_UPU** em cps e **R_LIVE** em ms |
| Radônio fornecido | **R_RDN**, contribuição do radônio na janela de U voltada para baixo, em cps, já corrigida pelo tempo vivo |
| Altimetria | **RALT**, altura sobre o terreno medida por radar, e **RALT_STP**, altura efetiva sobre o terreno, em m. **TEMP** em °C. **BALT** é a altitude em m. |
| Contagens corrigidas | **C_POT**, **C_URA**, **C_THO** em cps |
| Produtos entregues | **F_POT** (%), **F_URA** e **F_THO** (ppm), **F_TOT** (cps), **F_NADR** e **F_TADR** (nGy/h), **F_RUT**, **F_RUK**, **F_RTK** |

| Arquivo | SHA-256 |
| --- | --- |
| CSV de todos os canais exportado pela ponte e usado no tutorial | 90964fb596e8af6ab1a659f6374842ae0473f0843a8fa7612ddcb95b982dd2cd |
| Hydraulic.csv | d67947ea79ed38b3fd68facfedb24dc9be25825449691eb23c6e92e3b833bf3c |
| Hydraulic-1Hz.csv | 9e525575431b93d070ee464c5761d7be07ef0d9ee6065c413a61d73d9de1ad99 |
| GRD oficial de K | 2e4e61dab1590e000dfca1bd1bb7b5c3f826d11640eeb8795063e59b2eb3bb0e |
| GRD oficial de eU | 98aa661435752b6ae6bfc4cd233f114bb800d70ced9c059cefcf9810aa4dca5f |
| GRD oficial de eTh | c33601a3a3473da261ba70fca16de5e8b0318821a1d40cdab49c8d6ee9f394d3 |

O formato do CSV pode variar conforme a versão da ponte. O hash do GDB acima identifica o arquivo de origem. Cite Natural Resources Canada (2024), Canadian Airborne Geophysical Data Base, Airborne Geophysics Section, Geological Survey of Canada, Lands and Minerals Sector, Natural Resources Canada. O tutorial usa a calibração radiométrica de **110 m** descrita em DB413TR §5.2, incluindo os gradientes com a altura dos coeficientes de desmistura espectral. O controle C-FGSC do apêndice B usa **120 m** e gradientes nulos. [English](../../guides/en/hydraulic_radiometry.md) · [Español](../../guides/es/hydraulic_radiometry.md) · [Português](../../guides/pt/hydraulic_radiometry.md)
