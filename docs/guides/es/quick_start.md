# Importar un levantamiento y ver líneas

[English](../en/quick_start.md) · [Español](../es/quick_start.md) · [Português](../pt/quick_start.md)

## Descarga los datos y empieza

Para seguir el ejemplo real, abre [Thwaites 2019/20 en British Antarctic Survey](https://data.bas.ac.uk/full-record.php?id=GB%2FNERC%2FBAS%2FPDC%2F01320), entra en **Access Data → Get Data** y descarga **Thwaites_mag_final_2019.csv**. En QGIS, crea un proyecto de levantamiento en TerraWorkbench y abre el CSV con **Importar texto / Parquet**. El [capítulo de importación](../../manuals/es/04_importacion.md) explica el reloj GPS y los valores nulos.

## Ejemplo con líneas de vuelo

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

## Confirmar unidades y el CRS del proyecto

Abre **Canales** y usa **Sugerir canales** si el CSV carece de metadatos de unidad. El importador propone unidades solo para nombres reconocibles y conserva las que ya asignaste. Confírmalas con el registro de adquisición. Un nombre genérico como **value** puede quedar sin unidad.

| Campo | Valor que se debe verificar |
| --- | --- |
| Este, norte y alturas | m en un levantamiento métrico. Distingue altura sobre el terreno, elipsoidal y ortométrica. |
| Tiempo transcurrido numérico | s si el equipo exporta segundos. Revisa el origen y si se reinicia cada día. |
| Campo magnético y gravedad | nT y mGal, respectivamente, si la fuente los confirma. |
| Conteos y concentraciones gamma | cps para tasas de conteo, % para K y ppm para eTh y eU después de calibrar. |
| CRS del levantamiento y del proyecto QGIS | Asigna el CRS real de origen, con datum, zona y hemisferio. Configura explícitamente en QGIS un CRS proyectado métrico adecuado. El ejemplo sintético usa EPSG:32631. |

![Importador de texto con sugerencias de unidad y CRS proyectado de origen](../images/quickstart-130-es-units.png)

Comprueba los nulos y la posición de algunas observaciones conocidas. Cambiar el CRS del proyecto cambia la visualización del mapa. Asignar el CRS de origen conserva los valores de las coordenadas. Transforma las coordenadas si necesitas reproyectar los valores.

## Cartografiar vuelos y estaciones terrestres

En un vuelo, asigna el canal real de **Línea** y conserva el orden por tiempo o fiducial. Contrasta las líneas de vuelo y de control con el plan de adquisición. Cuando falta el canal de línea o los encabezados de estación o circuito indican adquisición terrestre, el mapa muestra puntos y, si cubren un área, su envolvente convexa. Los circuitos terrestres agrupan lecturas para control de calidad sin dibujar zigzags entre estaciones.

Abre **Propiedades del levantamiento** y comprueba el número de observaciones de estación. Contrasta los identificadores distintos de estación y circuito de la tabla con el registro de campo. Las repeticiones pueden aumentar el conteo de filas sin aumentar el de estaciones. La envolvente cubre huecos entre puntos. Inspecciona las observaciones antes de delimitar el soporte de una grilla.

![Propiedades del levantamiento junto a los puntos de estación y la envolvente convexa](../images/quickstart-130-es-stations.png)

## Anexar otro día o bloque

Selecciona la base de destino y abre **Base > Anexar a la base actual…**. Verifica nombres, tipos y unidades contra el esquema vigente, incluidos X/Y y línea o circuito. Convierte tiempos, coordenadas o unidades en origen si difieren. La anexión valida el esquema y publica juntos el nuevo conteo de filas y las versiones de los canales. Los canales ausentes reciben nulos tipados solo si lo autorizas de forma explícita. Comprueba el conteo y revisa el empalme entre días antes de derivar productos de las nuevas versiones.

![Anexar a la base actual en el menú Base](../images/quickstart-130-es-append.png)

## Comparar canales intercalados en el visor acoplable

Abre **Perfiles**, elige una línea y selecciona dos canales. En el ejemplo, K se registra a 1 Hz y la altura a 10 Hz. Las muestras válidas de K aparecen como puntos en sus posiciones originales y la serie densa de altura forma un trazo continuo. Al mover el cursor sobre una muestra de K puedes localizar su fila de origen y consultar las lecturas correspondientes. Conserva como nulas las filas sin lectura al importar.

| Escala A/B | Cuándo usarla |
| --- | --- |
| **Eje compartido** | Compara magnitudes absolutas de canales con unidades y rangos compatibles. |
| **Doble eje A izq. / B der.** | Compara sincronía y forma con escalas propias, por ejemplo K (%) y altura (m). Lee cada curva con su eje. |
| **Centrado** | Compara desviaciones respecto al centro de cada serie. Consulta el canal original antes de informar magnitudes. |

![K y altura intercalados en la comparación con doble eje](../images/quickstart-130-es-profiles.png)

Continúa con [bases, líneas y canales](database_channels.md), [grillado](gridding.md) o [flujos sin QGIS](headless_python_cli.md).

[← Índice de flujos](README.md) · [Manual](../../manuals/es/README.md)

[Solución de problemas · La importación muestra una sola columna](troubleshooting.md#la-importación-muestra-una-sola-columna)
