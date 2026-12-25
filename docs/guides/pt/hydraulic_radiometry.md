# Radiometria aérea em Hydraulic · roteiro visual

![Linhagem de Hydraulic das janelas gama às razões e ao mapa ternário](../images/pt-lineage-hydraulic.svg)

[English](../en/hydraulic_radiometry.md) · [Español](../es/hydraulic_radiometry.md) · [Índice dos fluxos](README.md)

## Baixe os dados e comece

1. **Hydraulic.** Abra o [visualizador de dados geofísicos da NRCan (Seequent DAP)](https://geophysical-data.canada.ca/Portal/Search) e procure **Hydraulic**, projeto **413**, parte **6**. No visualizador, selecione **GDB Point Data – Final** para obter **BC_2004_G_Hydraulic - GDB Point Data - Final.gdb**. A ficha identifica o levantamento. Os arquivos numéricos são obtidos no visualizador.
2. Siga a [exportação GX e preparação dos CSVs](../../datasets/pt/nrcan_hydraulic.md) para gerar **Hydraulic.csv** e **Hydraulic-1Hz.csv**. Crie um projeto no TerraWorkbench e importe **Hydraulic.csv** no passo 1.
3. **Comparação Tellus A9.** [Baixe o ZIP XYZ](https://gsi.geodata.gov.ie/downloads/Geophysics/Data/GSI_Tellus_A9_RAD_DATA_2022.zip) e as [grades oficiais](https://gsi.geodata.gov.ie/downloads/Geophysics/Data/GSI_Tellus_A9_RAD_GRIDS_2022.zip). Abra **RAD_A9_2022_WEB.XYZ** como **seções Geosoft XYZ** em EPSG:2157, conforme as [instruções de importação Tellus](../../datasets/pt/gsi_tellus_a9.md); use as grades oficiais na comparação.

Acompanhe o levantamento Hydraulic da NRCan das janelas instrumentais ao mapa conectado K–eTh–eU. As capturas no QGIS 3.44.12 usam o levantamento real. Baixe o banco original e prepare os dois CSVs antes de começar. [Dados Hydraulic e preparação](../../datasets/pt/nrcan_hydraulic.md#download-and-prepare-hydraulic-radiometry) · [Referência Tellus A9](../../datasets/pt/gsi_tellus_a9.md)

## 1. Importar a navegação e as observações gama

Em **Bancos de levantamentos > Banco > Novo projeto**, crie um projeto. Em **Banco > Importar > Texto, CSV, XYZ ou TSV**, abra **Hydraulic.csv**. Selecione **Delimitado**, vírgula e ponto decimal. Use a linha **1** para o cabeçalho e a linha **2** para os primeiros dados. Revise a aba **Canais**.

| Campo | Valor |
| --- | --- |
| X / Y | **EASTING / NORTHING**, m |
| Linha / tipo | **line**, inteiro / **line_type**, texto com a função de tipo de linha |
| Relógio / voo | **TIME**, s / **FLIGHT**, função voo |
| Altura / atmosfera | **RALT**, **RALT_STP** e **BALT**, m. **TEMP**, °C. |
| Janelas / aquisição | **R_POT**, **R_URA**, **R_THO**, **R_TOT**, **R_COS**, **R_RDN**, **R_UPU** em cps. **R_LIVE** em ms. |
| Concentrações publicadas | **F_POT**, %. **F_URA** e **F_THO**, ppm. |
| SRC e mapa | **EPSG:26910**, NAD83 / UTM zona 10N. Marque **Criar mapa do levantamento ao importar**. |

![Importação de Hydraulic com linha inteira e unidades](../images/hydraulic-visual-pt-01-import.png)

![Linhas de voo, controles em laranja e contorno](../images/hydraulic-visual-pt-01-survey.png)

**Você está no caminho certo se…** O banco tem **125 467 linhas** e o mapa distingue **13 feições de voo e 10 de controle**. **Sugerir canais** propõe unidades comuns. Confirme as unidades de altura STP e tempo vivo.

**Se vir isto, verifique…** Se aparecerem nomes genéricos, verifique o separador e o cabeçalho antes de sugerir canais novamente. Se o mapa estiver deslocado, confira EPSG:26910 e X/Y. Se as feições tiverem o mesmo tipo, atribua a função correta a **line_type**.

## 2. Ler o perfil intercalado e comparar A/B

Abra o painel acoplável **Perfis do levantamento** para a linha **70040**, identificada na GDB como **L70040**. Selecione **R_POT** e use o eixo de amostras para inspecionar o espaçamento original.

![Perfil intercalado de R_POT com cursor](../images/hydraulic-visual-pt-02-profile.png)

| Campo | Valor |
| --- | --- |
| Perfil individual | **R_POT**, cps, eixo **Amostra** |
| Comparar A/B | **F_POT** como A e **F_URA** como B |
| Escala | **Eixo duplo**, K (%) à esquerda e eU (ppm) à direita |

![Comparação A/B em dois eixos com os valores originais](../images/hydraulic-visual-pt-02-dual.png)

**Você está no caminho certo se…** **L70040** tem **1 149** leituras gama, espaçadas a cada dez linhas de origem. O painel mantém o traçado e o cursor se fixa em uma leitura real. Cada unidade tem sua escala e o cursor apresenta os valores originais.

**Se vir isto, verifique…** Se todas as linhas tiverem um valor gama, verifique o CSV importado e a interpretação dos nulos. Se houver uma única escala em A/B, selecione **Eixo duplo**. A diferença pareada requer unidades compatíveis.

## 3. Conectar a cadeia IAEA-TECDOC-1363

Importe **Hydraulic-1Hz.csv** em outro banco com o mesmo SRC, funções e unidades. O recorte conserva o relógio e **source_row**. Em **Ferramentas > Trabalho conectado do levantamento**, adicione as etapas em ordem. Revise cada formulário, marque a confirmação e clique em **OK**. Use as saídas da etapa anterior, exceto quando a tabela indicar um canal original. As sequências de coeficientes seguem a ordem **K / eU / eTh / TC**.

| Campo | Valor |
| --- | --- |
| QC de janelas e tempo vivo | **R_POT**, **R_URA**, **R_THO**, **R_TOT**, **R_COS**, **R_UPU**, **R_RDN**, **R_LIVE**. Intervalo **1 000 ms**. |
| Correção de tempo morto | **Tempo vivo medido**, intervalo **1 000 ms**. O radônio fornecido já foi corrigido para cps. |
| Fundo da aeronave, cps | **12,3913 / 3,25725 / 6,55249 / 148,29**. U ascendente **0,498797**. |
| Coeficientes cósmicos, cps/cps | **0,052280 / 0,045686 / 0,051165 / 0,950089**. U ascendente **0,005280**. **Hann 9**, **line**, **TIME**, lacuna máxima **2 s**. |
| Radônio descendente fornecido | **R_RDN** pela etapa de tempo vivo. Respostas K / eTh / TC **0,93 / 0,08 / 14,18**. Resposta U **1**. |
| Separação Compton | Altura **RALT_STP**. α / β / γ **0,224 / 0,375 / 0,714**, a / b / g **0,053 / −0,001 / 0,000010**. Gradientes α / β / γ **0,00049 / 0,00065 / 0,00069 m⁻¹**. |
| Atenuação STP | **STP pré-calculada**, **RALT_STP**, referência **110 m STP**. μ positivos **0,009297 / 0,008396 / 0,007610 / 0,007454 m⁻¹**. |
| Sensibilidade | **56,9544 cps/%**, **8,37329 cps/ppm**, **3,67909 cps/ppm** e **20,6605 cps/(nGy/h)** para dose por TC. |
| Pesos da dose natural | **13,08 / 5,43 / 2,69** em (nGy/h) por unidade de concentração de K / eU / eTh. |

![QC de janelas e tempo vivo](../images/hydraulic-visual-pt-03-qc.png)

![Fundo da aeronave e filtro Hann cósmico](../images/hydraulic-visual-pt-03-background.png)

![Radônio fornecido](../images/hydraulic-visual-pt-03-radon.png)

![Separação Compton com gradientes de altura](../images/hydraulic-visual-pt-03-stripping.png)

| Modo STP | Canais |
| --- | --- |
| **STP pré-calculada** | **RALT_STP** em Hydraulic ou **E_HGT** em Tellus A9, diretamente em m STP |
| **Pressão medida** | Altura radar (m), temperatura (°C) e pressão observada no campo **kPa** ou **hPa** |
| **Altitude de pressão ISA** | Em Tellus A9, **GCLEAR**, **TEMP** e **BARO** (m). O modelo ISA converte altitude de pressão em pressão antes da correção STP. |

![Altura STP arquivada de Hydraulic](../images/hydraulic-visual-pt-03-stp.png)

![Tellus A9 com GCLEAR, TEMP e BARO no modo ISA](../images/radiometry-pt-stp-baro.png)

![Sensibilidades de concentração e taxa de dose](../images/hydraulic-visual-pt-03-concentration.png)

**Você está no caminho certo se…** K/eU/eTh calibrados atingem **r = 0,9959 / 0,9965 / 0,9954** em relação a **F_POT / F_URA / F_THO** em **12 548** pares. A dose é dada em nGy/h. O resultado usa radônio fornecido e a receita narrativa de **110 m**. [DB413TR e dados Hydraulic](../../datasets/pt/nrcan_hydraulic.md#download-and-prepare-hydraulic-radiometry) · [IAEA-TECDOC-1363, capítulo 5](https://www-pub.iaea.org/MTCD/Publications/PDF/te_1363_web.pdf)

**Se vir isto, verifique…** Para correções muito grandes, confira m, ms e cps e a referência de **110 m**. **BALT** e **BARO** são altitudes. O modo de pressão medida requer uma observação de pressão. O detector ascendente requer calibração da aeronave.

## 4. Comparar razões por amostra e acumuladas

Adicione **Razões de radioelementos** depois das concentrações e vincule K, eU e eTh. No modo por amostra, cada divisão fornece eU/eTh, eU/K ou eTh/K na própria linha da tabela. No modo acumulado, divida as somas de uma janela contínua na linha de voo. Vincule **line** e **TIME** para respeitar a ordem e as lacunas.

| Campo | Valor |
| --- | --- |
| Limiares pontuais do exercício | K ≥ **0,15 %**, eU > **0 ppm**, eTh > **1 ppm** |
| Janela acumulada | Raio de **20** amostras de cada lado, lacuna máxima **2 s** |
| Somas mínimas | **1 % K**, **5 ppm eU**, **5 ppm eTh** |
| Saídas | **eU/eTh** adimensional, **eU/K** e **eTh/K** em ppm/%, canal com a contagem de amostras |

![Razões acumuladas com limiares por elemento](../images/hydraulic-visual-pt-04-ratios.png)

**Você está no caminho certo se…** O limite do denominador corta picos e o resultado acumulado registra quantas observações contribuíram. Nas **3 712** linhas de voo com os dois resultados do exercício, o percentil 99 de eU/eTh cai de **1,330** por amostra para **0,653** com acumulação. Em outra comparação com **F_RUT**, o RMSE pontual foi **21,68** antes do corte de eTh e **0,086** nas **8 695** linhas de voo mantidas por **eTh > 1 ppm**.

**Se vir isto, verifique…** Confira denominadores próximos de zero e a mudança no suporte. O arquivo codifica razões rejeitadas como zero e o TerraWorkbench usa valores vazios por padrão. Compare máscaras equivalentes e registre as duas receitas.

## 5. Suavizar ao longo da linha e interpolar cada elemento

Adicione **Interpolar todo o levantamento** e escolha uma concentração. Aplique **Hann** ao longo da linha antes de interpolar para controlar o aliasing conforme [IAEA §7.3](https://www-pub.iaea.org/MTCD/Publications/PDF/te_1363_web.pdf). Compare com o filtro em **Nenhum**. Repita para K, eU e eTh. Use **IDW** com raio finito para uma inspeção rápida do suporte. Defina uma distância de máscara positiva para **Mínima curvatura**.

| Campo | Valor |
| --- | --- |
| Filtro e agrupamento | **Hann**, **5** amostras, **line**, **TIME**, **FLIGHT** |
| Limites por trecho | **2 s** e **150 m**. Mudanças de linha e leituras ausentes também separam trechos. |
| Comparação de eU | **F_URA**, somente voos. Mínima curvatura a **50 m**, distância de máscara **1 000 m**, até **100** iterações. Amostragem bilinear nos centros oficiais de **125 m**. |

![Filtro Hann e controles de suavização prévia](../images/hydraulic-visual-pt-smoothing.png)

![Grade oficial de eU e duas interpolações com o mesmo suporte](../images/hydraulic-comparison-eu.png)

**Você está no caminho certo se…** Em **12 088** células em comum, o RMSE de eU passa de **0,278 para 0,202 ppm**, redução de **47,13%** do MSE. A comparação parte de **F_URA** publicado. A etapa seguinte usa os canais calibrados e nivelados.

**Se vir isto, verifique…** Se o filtro tiver pouco efeito, confira o recorte de 1 Hz, a unidade do relógio e os limites das lacunas. Use os mesmos centros de célula e a mesma máscara.

## 6. Criar e recarregar o GeoTIFF ternário conectado

No mesmo trabalho, adicione **Nivelar com controles aceitos** para cada elemento calibrado. Use **line** e **control** (1 indica controle). Revise os cruzamentos. Adicione **Interpolar todo o levantamento**, ative **Ternário radioelementar RGB** e selecione as três saídas niveladas. Uma etapa conectada interpola os elementos nos mesmos eixos e publica o GeoTIFF.

| Campo | Valor |
| --- | --- |
| K / eTh / eU | Saídas niveladas de **K (%) / eTh (ppm) / eU (ppm)** |
| Grade | **EPSG:26910**, **125 m**, **Mínima curvatura**, máscara a **375 m**. Mantenha Hann e os limites da etapa 5. |
| Realce | **P2–P98** por banda. **Equalização** redistribui cores pela CDF recortada. **Limites físicos** reutilizam pares mínimo/máximo na ordem K, eTh, eU. |
| Quatro bandas | **K vermelho**, **eTh verde**, **eU azul**, **alfa** no suporte finito comum |

![Ternário conectado com saídas niveladas, mínima curvatura e Hann](../images/hydraulic-visual-pt-ternary-form.png)

![RGBA no QGIS e histórico com as três entradas niveladas](../images/hydraulic-visual-pt-ternary-result.png)

**Você está no caminho certo se…** O mapa tem **12 466** células opacas e transparência fora do suporte comum. No menu da camada, abra **TerraWorkbench > Ver histórico de processamento**. Selecione o ternário e abra **Entradas e saídas** para ver os três ramos nivelados. Eles compartilham a cadeia de correções em uma única cronologia. No trabalho conectado do banco original de 1 Hz, use **Carregar receita de GeoTIFF ternário**, revise e execute novamente. As quatro bandas coincidem pixel a pixel.

**Se vir isto, verifique…** Se o mapa ficar cinza, confira o renderizador multibanda e o alfa **4**. Se a receita indicar outro banco, abra o original com as versões de entrada. Se as cores variarem entre mapas, use os mesmos limites físicos.

### Comparar com Tellus A9

O arquivo A9 tem **251 233** amostras em **EPSG:2157**. Use as concentrações publicadas **C_POT_DLU**, **C_THO_DLU** e **C_URA_DLU** para avaliar a interpolação independentemente das correções instrumentais. IDW nos centros oficiais de **50 m** fornece **r = 0,9903 / 0,9924 / 0,9979** para K / eTh / eU. A figura mostra os ternários no suporte comum com limites físicos do P2–P98 das grades oficiais. Em **Imagem ternária — K/eTh/eU**, informe **0,585–2,018 %**, **2,558–10,733 ppm** e **0,328–1,472 ppm** na ordem K, eTh, eU para aproximar o realce. [Download, cortes de altura e licença de Tellus A9](../../datasets/pt/gsi_tellus_a9.md)

![Ternários Tellus das grades oficiais e do IDW das concentrações finais](../images/tellus-ternary-comparison.png)

[Solução de problemas · A grade fica cheia de vazios ou suave demais](troubleshooting.md#a-grade-fica-cheia-de-vazios-ou-suave-demais)
