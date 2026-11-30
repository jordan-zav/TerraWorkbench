# Importar y conservar un GRD de Geosoft

[English](../en/geosoft_grd.md) · [Español](../es/geosoft_grd.md) · [Português](../pt/geosoft_grd.md)

El lector acepta GRD binario Geosoft compatible. Conservar el archivo original y sus metadatos de coordenadas.

Para probar el flujo, usar sample_data/nrcan/Hydraulic/BC_2004_G_Hydraulic_dem.GRD. El ráster tiene 298 columnas, 43 filas y píxeles de 125 m en EPSG:26910. Las cotas válidas van de 541,53 a 1192,90 m aproximadamente.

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
