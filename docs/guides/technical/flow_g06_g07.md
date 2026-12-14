# Capas y composiciones para la interpretación geofísica

G06 incorpora tres entradas de Processing que usan el núcleo source_depth.
La banda ráster o un campo puntual sobre grilla regular se normalizan a Este
y Norte ascendentes, en CRS proyectado métrico. Los puntos dispersos admiten IDW explícita con celda y radio en metros. Se conserva el enmascaramiento fuera del soporte y los métodos FFT lo rechazan. Para inspeccionar el soporte antes de interpretar, se mantiene el gridding del plugin.
La cota de observación es constante y explícita. El catálogo de puntos lleva
profundidad, cota estimada, métricas y receta. El resumen registra los rechazos
por motivo, incluso con cero soluciones. Werner y SPI operan por perfiles
paralelos a un eje elegido y preservan esa hipótesis en la procedencia.

G07 crea composiciones editables en el proyecto mediante QGIS Layout. Cada
plantilla usa las capas elegidas y datos de atribución y procesado declarados.
El informe de inversión usa el manifiesto de resultados existente. Crear una
composición y exportar son acciones independientes. La exportación explícita
incluye imagen o PDF y un manifiesto verificable, sin incluir los datos fuente.
