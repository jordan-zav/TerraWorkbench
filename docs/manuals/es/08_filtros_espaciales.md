# 8. Filtros espaciales, máscaras y mosaicos

[English](../en/08_spatial_filters.md) · [Español](../es/08_filtros_espaciales.md) · [Português](../pt/08_filtros_espaciais.md)

## Búsqueda en la pila de filtros

Abre el selector y escribe un nombre, alias, abreviatura, grupo o dominio. Busca palabras en el idioma activo y en inglés, sin distinguir mayúsculas ni acentos. ASIG encuentra el filtro TGA / AS para grillas magnéticas y gravimétricas. La caja de herramientas de Processing de QGIS también indexa estos términos. [Alias de filtros en EN, ES y PT](../../guides/es/tool_reference.md#alias-de-búsqueda-de-filtros).

Los productos de la pila leen la unidad de la banda seleccionada. En grillas proyectadas en metros, los productos de campo conservan nT o mGal, las primeras derivadas usan nT/m o mGal/m y 2VD usa nT/m² o mGal/m². Tilt, TDX y theta se expresan en grados. Si falta la unidad del campo, el archivo indica unidad de entrada (input unit), con el denominador de longitud que corresponda en una derivada.

## Nombres de capas

Al elegir un archivo de salida, el nombre de la capa es el del archivo sin la extensión. Una grilla temporal usa el canal, el tamaño de celda y la unidad, por ejemplo **Grilla MAG 25 m**. Los selectores del proyecto reflejan las capas añadidas, quitadas y renombradas.

La pila usa el nombre vigente al aplicar el filtro, por ejemplo **MAG_final > TDR**. Al encadenar resultados con su nombre automático, conserva la base y muestra todos los operadores en orden, por ejemplo **MAG_final > RTP > 1VD > TDR**. Si se renombra un resultado, ese nombre pasa a ser la nueva base. La capa y la receta guardan todos los operadores y sus parámetros.

## Dominio espacial frente a frecuencia

Un filtro espacial opera sobre vecindarios del raster; un filtro FFT aplica una transferencia espectral. Algunos filtros lineales tienen representaciones relacionadas en ambos dominios, pero una mediana es no lineal y no se describe mediante una transferencia Fourier única. La mediana circular 2D y la mediana sobre un canal 1D son herramientas distintas.

smooth_nine_point ofrece el suavizado binomial de TerraWorkbench. La API opcional smooth_least_squares_9x9 se retiró en 1.1.0 y siempre lanza NotImplementedError; se debe migrar explícitamente a smooth_nine_point o circular_median. Son filtros diferentes y no se afirma equivalencia numérica. circular_median utiliza soporte circular y su tamaño debe expresarse conforme al contrato de la API o formulario. automatic_gain_control ajusta contraste local: su salida realzada no mantiene necesariamente la amplitud original de una anomalía para estimar propiedades físicas.

El selector agrupa la convolución binomial de nueve puntos y la mediana circular en Suavizado espacial. El AGC usa una ventana cuadrada de RMS local y está en Estadística local y ganancia. La interpolación sinc de Lanczos opera espacialmente. La eliminación de picos radiométricos permanece en espectrometría de rayos gamma y usa una ventana de mediana y MAD.

## Procedimiento recomendado

1. Revisar resolución, orientación y máscara del raster.
2. Elegir un radio o ventana coherente con el muestreo y el objetivo.
3. Guardar una salida nueva y la receta, sin reemplazar la entrada.
4. Calcular diferencia entrada–salida y comparar estadísticas dentro de soporte común.
5. Revisar bordes y anomalías estrechas, incluso cuando la imagen final parezca más limpia.

El tratamiento de vecinos faltantes debe ser el de la operación concreta. No rellenar NoData con cero antes de una mediana sin documentarlo. Para comparar productos, evitar que la máscara diferente de cada filtro cambie silenciosamente las observaciones que entran en el RMS.

## Filtrado direccional y wavelets

grid_tools contiene herramientas direccionales, mosaicos y filtrado direccional wavelet. Registrar azimut, escalas, familia wavelet, extensión de bordes y valores de ganancia. Un filtrado de textura de vuelo no identifica automáticamente ruido: la geología puede compartir su orientación.

El mosaico debe resolver explícitamente superposición, precedencia, retícula de muestreo, CRS y ausencias. No combinar productos con amplitudes incompatibles como si fueran observaciones equivalentes. Una costura suave puede ocultar una diferencia de datum.

## Qué revisar en una salida

Medir rango, media, dispersión, fracción finita y amplitud retirada. Comparar perfiles que crucen rasgos a varias orientaciones. Si el filtro cambia unidades o normaliza amplitudes, indicarlo en el canal y en la leyenda. Separar una imagen para exploración de la señal usada en modelado.

Para parámetros exactos consultar la [referencia de API](../../reference/api/es.md), el [catálogo del proveedor](../../reference/catalogues/es/qgis.md) y [las advertencias del manual práctico](../../handbook/es/handbook.md).

## Implementación relacionada

[basic_processing](../../../terraworkbench_core/basic_processing.py), [grid_tools](../../../terraworkbench_core/grid_tools.py)

![Formulario de suavizado binomial de nueve puntos con una pasada sobre la anomalía magnética sintética.](../assets/es/release120-spatial.png)

![Anomalía magnética sintética suavizada en el lienzo de QGIS.](../assets/shared/release120-spatial-map.png)

---

[Índice](README.md) · [Anterior](07_nivelacion_gridding.md) · [Siguiente](09_fft_espectros.md)
