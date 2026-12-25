# Crear una grilla de un canal

[English](../en/gridding.md) · [Español](../es/gridding.md) · [Português](../pt/gridding.md)

## Primera grilla

Partir de observaciones revisadas en un CRS proyectado en metros. Los pasos 2–4 comparan métodos alternativos; debe ejecutarse el adecuado para el levantamiento.

1. Seleccionar un canal numérico y pulsar Crear grilla del canal seleccionado…. Comprobar la base activa y las unidades del canal antes de abrir el formulario.

   ![1. Crear una grilla de un canal](../images/es-workspace.png)

2. Elegir Ponderación por distancia inversa (IDW) en Método de interpolación. Comprobar CRS de salida proyectado, Tamaño de celda (0 = automático), vecinos, potencia y un radio de búsqueda finito.

   ![2. Crear una grilla de un canal](../images/es-grid-idw.png)

3. Para probar mínima curvatura, seleccionar Mínima curvatura (solver multinivel). Configurar Tolerancia (unidades del canal) y Máximo de iteraciones; comprobar la convergencia en Registro tras pulsar Ejecutar.

   ![3. Crear una grilla de un canal](../images/es-grid-curvature.png)

4. Con líneas aproximadamente paralelas, elige **Interpolación bidireccional de líneas de vuelo** en **Método de interpolación**. El ejemplo usa **Samples [EPSG:3031]**, **Canal** MagRTC y **Campo identificador de línea de vuelo** line_2. En **Interpolación entre líneas** elige **Spline cúbico natural** y fija **Subdivisiones de trabajo por celda de salida** en **4**. Deja **Retirar y reponer una tendencia plana** desmarcado y fija la **distancia de enmascarado** en **−1** (dos veces el espaciado). Usa **Excluir líneas de control** si el levantamiento las incluye.

   ![4. Crear una grilla de un canal](../images/es-grid-bidirectional.png)

5. Elegir un GeoTIFF de salida duradero y pulsar Ejecutar para el método seleccionado. Comprobar la capa nueva en Capas y compararla con perfiles, límites y zonas sin soporte.

   ![5. Crear una grilla de un canal](../images/grid-result-es.png)

La imagen muestra magnetic_nt de synthetic_survey_points.csv en EPSG:32718. Se aplicó IDW con celda de 100 m y radio de búsqueda de 450 m.

## Elegir el interpolador según el soporte de los datos

Abre **Crear grilla del canal** para un canal versionado o **Crear grilla de puntos del levantamiento** en Processing para una capa de puntos. Define explícitamente el CRS proyectado de salida. Compara el intervalo de muestreo a lo largo de la línea con la separación entre líneas o estaciones antes de elegir el tamaño de celda. Una celda menor afina la imagen sin añadir detalle resuelto.

| Método | Cuándo usarlo | Parámetros y comprobaciones |
| --- | --- | --- |
| **IDW** | Puntos densos y bien distribuidos o estaciones con soporte local definido. | Fija un radio de búsqueda finito en metros y un límite de vecinos. Revisa los halos circulares en muestras aisladas y los NoData fuera del radio. |
| **PCHIP bidireccional** | Líneas de vuelo casi paralelas y regulares, con muestreo más denso a lo largo de la línea. | Asigna el campo de línea, excluye líneas de control y limita los saltos longitudinales y transversales. PCHIP preserva la forma en cada dirección. Revisa franjas y bordes. |
| **Mínima curvatura** | Superficies suaves de campos potenciales, como anomalías de Bouguer completa o magnéticas. | Ajusta la tensión para limitar oscilaciones, la tolerancia en unidades del canal y el límite de iteraciones. Revisa la convergencia en el registro. Fija una distancia de máscara finita, en metros, para dejar como NoData los vacíos sin soporte. |

![Formulario de mínima curvatura en Crear grilla del canal](../images/gridding-130-es-curvature.png)

## Filtrar ruido a lo largo de la línea antes de interpolar

En **Trabajo conectado del levantamiento**, añade un paso de **Grilla** y vincula los canales de línea y tiempo numérico. Elige **Hann** para un paso bajo de pesos decrecientes hacia los extremos, **Media móvil** para un promedio local simple o **Savitzky–Golay** para conservar la forma gradual de los picos con un ajuste cuadrático. Define la ventana en muestras a la frecuencia del canal que se va a interpolar. TerraWorkbench corta en cambios de línea y en saltos de tiempo o distancia según los límites configurados. Compara los perfiles originales y filtrados cerca de virajes, vacíos y anomalías estrechas. El paso bajo en línea reduce el aliasing cuando el intervalo de la grilla supera el de medición. [IAEA-TECDOC-1363 §§ 7.3–7.5](https://www-pub.iaea.org/mtcd/publications/pdf/te_1363_web.pdf#page=90)

## Construir un mapa ternario K–eTh–eU

1. Activa **Ternario radioelemental RGB** y vincula **Potasio** a K (%), **Torio** a eTh (ppm) y **Uranio** a eU (ppm) en el mismo paso de **Grilla**. Usa concentraciones calibradas. El trabajo interpola los tres canales sobre una grilla común a partir de observaciones válidas en conjunto.
2. Elige IDW, PCHIP bidireccional o mínima curvatura y revisa los saltos o la máscara. El rojo representa K, el verde eTh y el azul eU. La banda alfa deja transparentes las celdas sin soporte.
3. Usa **P2–P98** para un realce robusto, **ecualización** para redistribuir el contraste de un producto o **cotas físicas fijas** para comparar campañas en escalas comunes. RGB codifica intensidades de visualización. Conserva las concentraciones numéricas para análisis cuantitativo.
4. Abre **Ver historial de procesamiento** en el GeoTIFF. Revisa las versiones, unidades, CRS, interpolador, suavizado y realce. El ráster escalar lleva su unidad de banda. El historial RGBA conserva las unidades de concentración de origen y la procedencia del proceso.

![Paso de grillado conectado con los tres canales de concentración y filtro Hann](../images/gridding-130-es-ternary.png)

![Resultado ternario K–eTh–eU del levantamiento Hydraulic](../images/hydraulic-visual-es-ternary-result.png)

Sigue el [flujo de radiometría](radiometry_workflow.md) o [repite las recetas en terminal](headless_python_cli.md).

[← Índice de flujos](README.md) · [Manual](../../manuals/es/README.md)

[Solución de problemas · La grilla queda llena de vacíos o demasiado suave](troubleshooting.md#la-grilla-queda-llena-de-vacíos-o-demasiado-suave)
