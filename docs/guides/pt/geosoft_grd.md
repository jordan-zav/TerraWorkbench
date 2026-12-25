# Importar e preservar um GRD Geosoft

[English](../en/geosoft_grd.md) · [Español](../es/geosoft_grd.md) · [Português](../pt/geosoft_grd.md)

## Baixe os dados e comece

Abra o [visualizador de dados geofísicos da NRCan (Seequent DAP)](https://geophysical-data.canada.ca/Portal/Search) e procure **Hydraulic**, projeto **413**, parte **6**. Localize o **DEM de 125 m** e obtenha **BC_2004_G_Hydraulic_dem.GRD**. Arraste-o para o mapa do QGIS com TerraWorkbench ativo e confira banda, CRS e NoData. Para comparar com Toodoggone, procure **Toodoggone River**, projeto **273** (1997), e obtenha **rtf_273.GRD** e **vd1_273.GRD** para o mesmo procedimento. [Ficha Hydraulic](../../datasets/pt/nrcan_hydraulic.md) · [Ficha Toodoggone](https://open.canada.ca/data/en/dataset/64d48f52-6552-53c0-a471-796c28da87f9)

O leitor aceita GRD binário Geosoft compatível. Preservar o arquivo original e seus metadados de coordenadas.

Para testar o fluxo, usar **BC_2004_G_Hydraulic_dem.GRD**. O raster tem 298 colunas, 43 linhas e pixels de 125 m em EPSG:26910. As cotas válidas variam de cerca de 541,53 a 1192,90 m.

1. Com o TerraWorkbench ativo, arrastar um GRD Geosoft compatível para o mapa QGIS. Conferir a camada raster e usar Aproximar à(s) camada(s) para inspecionar sua cobertura.

   ![1. Importar e preservar um GRD Geosoft](../images/grd-drop-pt.png)

2. Abrir Propriedades… da camada e revisar banda e intervalo em Simbologia. Usar Informação para conferir dimensões, SRC e NoData com os metadados de origem.

   ![2. Importar e preservar um GRD Geosoft](../images/grd-band-pt.png)

3. Se o QGIS solicitar uma operação de coordenadas, revisar o SRC de origem e o de destino antes de aceitar. Escolher uma transformação válida para a área de origem; o SRC do projeto mostrado é apenas um exemplo.

   ![3. Importar e preservar um GRD Geosoft](../images/grd-datum-pt.png)

4. Salvar o projeto e, se aparecer o aviso de fonte temporária, clicar em Escolher pasta de trabalho e mover…. Escolher uma pasta durável e conferir a preservação do GRD original.

   ![4. Importar e preservar um GRD Geosoft](../images/grd-save-pt.png)

5. Usar Projeto > Abrir… para reabrir o projeto salvo. Conferir se o raster convertido é válido e se a cobertura e o caminho correspondem à cópia preservada.

   ![5. Importar e preservar um GRD Geosoft](../images/grd-reopened-pt.png)

Trabalho aberto anterior: GRD_Loader e SGTool de Mark Jessell. TerraWorkbench usa Harmonica; consultar os [créditos](../../../README.md).

[← Índice de fluxos](README.md) · [Manual](../../manuals/pt/README.md)

[Solução de problemas · O mapa aparece deslocado](troubleshooting.md#o-mapa-aparece-deslocado)
