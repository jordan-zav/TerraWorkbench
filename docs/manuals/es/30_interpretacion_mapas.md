# 30. Profundidad de fuentes y composiciones de campaña

[English](../en/30_map_interpretation.md) · [Español](../es/30_interpretacion_mapas.md) · [Português](../pt/30_interpretacao_mapas.md)

## Estimar profundidades

Abra Procesos → TerraWorkbench → Interpretación de profundidades. Elegir **Profundidad de fuentes por Euler**, **Profundidad de fuentes por Werner** o **Profundidad de fuentes por SPI de perfiles**. Seleccione una banda ráster local o un campo numérico de una malla puntual completa y equiespaciada. Para puntos dispersos, indique tamaño de celda y radio IDW positivos en metros. La receta registra las celdas sin soporte. Use **Interpolar puntos de levantamiento a GeoTIFF** si necesita revisar la cobertura antes de interpretar. Recorte al área con soporte antes de ejecutar Euler o SPI con FFT. Indique la cota del plano de observación en metros en el datum vertical del levantamiento.

Euler usa un índice estructural y una ventana móvil cuadrada. Werner usa una ventana de perfil y un modelo de lámina delgada. Elija la dirección transversal al rumbo para Werner y SPI. SPI usa el modelo de contacto, lámina delgada o cilindro que seleccione. Revise el catálogo vectorial y el registro de Procesos para consultar umbrales y conteos de rechazo. La profundidad es positiva hacia abajo desde el plano de observación. Z crece hacia arriba. Las hipótesis del modelo, la interpolación y los bordes de la FFT pueden sesgar las estimaciones.

![Formulario de Euler](../assets/es/release120-euler.png)

## Crear una composición editable

Abra Procesos → TerraWorkbench → Composiciones de campaña → Crear composición de campaña. Elija una plantilla, indique primero las capas superpuestas y al final la capa que fija la extensión. Escriba los créditos, la licencia y el historial de procesado. Para el control de calidad, use capas de indicadores o residuales con simbología. Para interpretación, superponga el catálogo de profundidades a la grilla de anomalía. Para un informe de inversión, seleccione inversion_summary.json y muestre un corte horizontal o mapa diagnóstico. Compare RMS normalizado, iteraciones completadas y desajuste. El ajuste por sí solo no establece recuperación geológica.

Revise la leyenda, el norte de grilla, las coordenadas y los textos en Proyecto → Composiciones. Edítelos allí y guarde el proyecto QGIS. Use Exportar paquete de composición cuando quiera un PNG o PDF y su manifiesto con suma de comprobación. Elija una carpeta nueva. El paquete contiene el documento renderizado y el manifiesto. Conserve el proyecto y las capas fuente para seguir editando.

![Mapa de grilla](../assets/es/campaign_grid.png)

![Mapa de control de calidad](../assets/es/campaign_qc.png)

La imagen QC muestra la capa real de banderas y su leyenda de la revisión de adquisición. La atribución BAS / UK Polar Data Centre se conserva en el capítulo 04. Sustituye la ilustración anterior de anomalía; una composición guardada puede incorporar esta capa con su estilo.

![Mapa de interpretación](../assets/es/campaign_interpretation.png)

![Informe de inversión](../assets/es/campaign_inversion.png)

[Índice](README.md) · [Anterior](29_visor_inversiones.md)
