# Crear una grilla de un canal

[English](../en/gridding.md) · [Español](../es/gridding.md) · [Português](../pt/gridding.md)

Partir de observaciones revisadas en un CRS proyectado en metros. Los pasos 2–4 comparan métodos alternativos; debe ejecutarse el adecuado para el levantamiento.

1. Seleccionar un canal numérico y pulsar Crear grilla del canal seleccionado…. Comprobar la base activa y las unidades del canal antes de abrir el formulario.

   ![1. Crear una grilla de un canal](../images/es-workspace.png)

2. Elegir Ponderación por distancia inversa (IDW) en Método de interpolación. Comprobar CRS de salida proyectado, Tamaño de celda (0 = automático), vecinos, potencia y un radio de búsqueda finito.

   ![2. Crear una grilla de un canal](../images/es-grid-idw.png)

3. Para probar mínima curvatura, seleccionar Mínima curvatura (solver multinivel). Configurar Tolerancia (unidades del canal) y Máximo de iteraciones; comprobar la convergencia en Registro tras pulsar Ejecutar.

   ![3. Crear una grilla de un canal](../images/es-grid-curvature.png)

4. Con líneas aproximadamente paralelas, elegir Interpolación bidireccional de líneas de vuelo. Comprobar Campo identificador de línea de vuelo y excluir controles antes de fijar límites de huecos.

   ![4. Crear una grilla de un canal](../images/es-grid-bidirectional.png)

5. Elegir un GeoTIFF de salida duradero y pulsar Ejecutar para el método seleccionado. Comprobar la capa nueva en Capas y compararla con perfiles, límites y zonas sin soporte.

   ![5. Crear una grilla de un canal](../images/grid-result-es.png)

La imagen muestra magnetic_nt de synthetic_survey_points.csv en EPSG:32718. Se aplicó IDW con celda de 100 m y radio de búsqueda de 450 m.

[← Índice de flujos](README.md) · [Manual](../../manuals/es/README.md)
