# Importar y conservar un GRD de Geosoft

[English](../en/geosoft_grd.md) · [Español](../es/geosoft_grd.md) · [Português](../pt/geosoft_grd.md)

## Descarga los datos y empieza

Abre el [visor de datos geofísicos de NRCan (Seequent DAP)](https://geophysical-data.canada.ca/Portal/Search) y busca **Hydraulic**, proyecto **413**, parte **6**. Localiza el **DEM de 125 m** y obtén **BC_2004_G_Hydraulic_dem.GRD**. Arrástralo al lienzo de QGIS con TerraWorkbench activo y revisa la banda, el CRS y NoData. Para comparar con Toodoggone, busca **Toodoggone River**, proyecto **273** (1997), y obtén **rtf_273.GRD** y **vd1_273.GRD** para aplicar la misma importación. [Ficha Hydraulic](../../datasets/es/nrcan_hydraulic.md) · [Ficha Toodoggone](https://open.canada.ca/data/en/dataset/64d48f52-6552-53c0-a471-796c28da87f9)

El lector acepta GRD binario Geosoft compatible. Conservar el archivo original y sus metadatos de coordenadas.

Para probar el flujo, usar **BC_2004_G_Hydraulic_dem.GRD**. El ráster tiene 298 columnas, 43 filas y píxeles de 125 m en EPSG:26910. Las cotas válidas van de 541,53 a 1192,90 m aproximadamente.

1. Con TerraWorkbench activo, arrastrar un GRD Geosoft compatible al lienzo QGIS. Comprobar la capa ráster y usar Acercar a la(s) capa(s) para inspeccionar su cobertura.

   ![1. Importar y conservar un GRD de Geosoft](../images/grd-drop-es.png)

2. Abrir Propiedades… de la capa y revisar banda y rango en Simbología. Usar Información para comprobar dimensiones, CRS y NoData con los metadatos de origen.

   ![2. Importar y conservar un GRD de Geosoft](../images/grd-band-es.png)

3. Si QGIS solicita una operación de coordenadas, revisar el CRS de origen y el de destino antes de aceptar. Elegir una transformación válida para el área de origen; el CRS del proyecto mostrado es solo un ejemplo.

   ![3. Importar y conservar un GRD de Geosoft](../images/grd-datum-es.png)

4. Guardar el proyecto y, si aparece el aviso de fuente temporal, pulsar Elegir carpeta de trabajo y mover…. Elegir una carpeta duradera y comprobar que se conserva el GRD original.

   ![4. Importar y conservar un GRD de Geosoft](../images/grd-save-es.png)

5. Usar Proyecto > Abrir… para reabrir el proyecto guardado. Comprobar que el ráster convertido es válido y que cobertura y ruta corresponden a la copia conservada.

   ![5. Importar y conservar un GRD de Geosoft](../images/grd-reopened-es.png)

Trabajo abierto previo: GRD_Loader y SGTool de Mark Jessell. TerraWorkbench usa Harmonica; consultar los [créditos](../../../README.md).

[← Índice de flujos](README.md) · [Manual](../../manuals/es/README.md)

[Solución de problemas · El mapa aparece desplazado](troubleshooting.md#el-mapa-aparece-desplazado)
