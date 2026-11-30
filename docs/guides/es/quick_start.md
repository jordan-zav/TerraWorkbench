# Importar un levantamiento y ver líneas

[English](../en/quick_start.md) · [Español](../es/quick_start.md) · [Português](../pt/quick_start.md)

Partir de un CSV con coordenadas, unidades y CRS conocidos. Las capturas usan un levantamiento BAS; deben emplearse los metadatos de la fuente propia.

1. Abrir Raster > TerraWorkbench > TerraWorkbench — Bases de levantamientos… y elegir Nuevo proyecto… o Abrir proyecto…. Comprobar la ruta de la carpeta de trabajo.

   ![1. Importar un levantamiento y ver líneas](../images/es-workspace.png)

2. Pulsar Importar texto / Parquet… y seleccionar el CSV de origen. Comprobar Codificación, Separador, Fila de encabezado (0 = ninguna) y CRS del levantamiento (opcional) con sus metadatos.

   ![2. Importar un levantamiento y ver líneas](../images/es-import-format.png)

3. Abrir Canales y asignar Tipo, Rol y Unidad a las columnas. Comprobar X/Y, vuelo, fecha, tiempo y altura; conservar como texto los ceros iniciales significativos.

   ![3. Importar un levantamiento y ver líneas](../images/es-import-roles.png)

4. Pulsar Actualizar vista previa y abrir Vista interpretada. Comprobar valores y nulos antes de pulsar Importar con esta configuración.

   ![4. Importar un levantamiento y ver líneas](../images/es-import-preview.png)

5. Elegir Base > Coordenadas y CRS…. Comprobar X, Y y CRS de origen antes de Aceptar; asignar el CRS etiqueta las coordenadas sin transformarlas.

   ![5. Importar un levantamiento y ver líneas](../images/es-coordinates.png)

6. Abrir Línea > Elegir línea… y seleccionar una línea. Abrir Perfiles y pulsar Dibujar perfil. Comprobar huecos y muestras válidas; guardar el proyecto QGIS conservando la carpeta de trabajo.

   ![6. Importar un levantamiento y ver líneas](../images/es-profile.png)

[← Índice de flujos](README.md) · [Manual](../../manuals/es/README.md)
