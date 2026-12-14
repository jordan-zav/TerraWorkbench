# 24. Interfaz QGIS, formularios, idiomas y capturas

[English](../en/24_qgis_gui.md) · [Español](../es/24_gui_qgis.md) · [Português](../pt/24_interface_qgis.md)

## Entradas de la interfaz

En QGIS, se abre Ráster → TerraWorkbench → **TerraWorkbench — Procesos geofísicos…**. Desde el mismo menú se accede al explorador de bases, al **Flujo de trabajo TerraWorkbench**, a las dependencias y a la base de conocimiento. También se puede abrir el panel desde Ver → Paneles → **Flujo de trabajo TerraWorkbench**.

El centro de procesos reúne el proveedor QGIS y el catálogo avanzado del Core. El explorador de levantamientos permite abrir espacios de trabajo, seleccionar bases y canales, previsualizar páginas, aplicar filtros de vista y consultar perfiles. El panel de flujo de trabajo procesa rásteres. Cada interfaz presenta los parámetros del tipo de dato que maneja.

La disponibilidad se verifica por proceso. Algunas APIs tienen formulario especializado; otras utilizan el editor avanzado de argumentos. Un método que existe en un módulo pero no en el registro sigue requiriendo Python u orquestación explícita.

## Lámina rápida

Con la capa activa en QGIS, se pulsa **Lámina rápida** en la cabecera del panel. Un ráster local regular de una banda se exporta directamente. Para puntos o líneas de levantamiento, se revisan el campo numérico y el tamaño de celda sugerido. Cada vértice de una línea toma el valor del campo de su entidad. La herramienta interpola las muestras por mínima curvatura multinivel y añade al proyecto el GeoTIFF con estilo.

La lámina usa el estilo según el nombre de la capa, el idioma de TerraWorkbench, la orientación automática y la fecha de adquisición cuando consta en los metadatos. La convergencia y el norte magnético requieren un CRS proyectado verificable. El PNG se abre en el visor del sistema. Cada ejecución crea una carpeta nueva dentro de la carpeta de salida configurada o junto al proyecto guardado. Si ambas rutas están pendientes, se solicita una carpeta de salida.

## Flujo con una grilla

1. Importar GRD u otro raster y revisar la conversión de trabajo.
2. Confirmar capa, unidades, SRC y máscara.
3. Elegir una operación y revisar sus parámetros.
4. Ejecutar a una salida nueva; inspeccionar diferencias y bordes.
5. Guardar receta y productos necesarios para repetir la secuencia.

La carpeta vacía puede usar temporales del procesamiento. Una carpeta elegida crea un contexto de ejecución y permite conservar receta e intermedios según la herramienta. La receta no certifica que la siguiente ejecución recibió los mismos bytes de entrada.

## Sombreado rápido

Selecciona un ráster de una banda y pulsa **Sombreado**, junto a **Carpeta de trabajo** en el Flujo de trabajo TerraWorkbench. El menú contextual del ráster ofrece las mismas opciones. El botón aplica la paleta geofísica clásica de GeoRamp entre los percentiles 2 y 98 de las muestras válidas y añade el sombreado al vuelo de QGIS encima del ráster, sin crear archivos. Vuelve a pulsar para ocultarlo o mostrarlo. El menú permite cambiar el azimut, la altura, la intensidad (×0,5, ×1, ×2 o ×4) y la paleta (clásica o grises). Por defecto usa azimut 315°, altura 45° y mezcla Multiplicar al 34 % de opacidad.

**Calcular sombreado…** escribe un GeoTIFF Float32 con la geometría y NoData de la entrada. El azimut se mide desde el norte en sentido horario. Usa los atajos de brújula, elige varios azimutes para generar salidas individuales o selecciona **Combinado (multidireccional)** para obtener la media aritmética con peso 1/N para cada una de las N direcciones. El cálculo se ejecuta en segundo plano. Los resultados quedan en el grupo de la capa y van a la carpeta de trabajo del proyecto o a la temporal de QGIS. Cada GeoTIFF registra su origen, ángulos, pesos y factor z efectivo.

El factor z automático es tan(30°) dividido por el percentil 90 de las magnitudes finitas del gradiente por unidad de coordenada horizontal, calculadas con el tamaño de celda. Si ese percentil es cero, usa el percentil 90 de los gradientes positivos. Una grilla plana usa un factor de uno. El efecto visual estima los gradientes en bloques de celdas nativas contiguas. Al multiplicar toda la grilla por una constante positiva, el factor automático se divide por la misma constante. El cálculo también acepta un factor explícito.

## Formularios avanzados

Los formularios se construyen a partir de firmas reales, etiquetas escritas en tres idiomas y validadores. Un argumento obligatorio sin valor físico no se inventa. Las matrices pueden venir de un NPZ mediante @nombre o un objeto $array en JSON. Revisar forma, dtype, unidades y longitud antes de ejecutar; el inspector de cabeceras no carga ni valida toda la física de los arrays.

El NPZ no admite objetos con pickle. Los parámetros tienen presupuestos de JSON y arrays, y los trabajos guardan manifest.json y arrays.npz. Los errores originales de motores pueden estar en inglés. Los identificadores de API, claves de receta y nombres de canales permanecen estables al cambiar idioma.

## Capturar sin controlar el escritorio

ui.evidence_api necesita un QApplication real con plataforma offscreen. Aislar perfil y QSettings antes de construir widgets para no cambiar preferencias del usuario. capture_widget guarda el widget real a un PNG nuevo; capture_workspace abre la base existente y espera el preview. Se rechazan plataformas de escritorio y sobrescrituras.

![Synthetic CC0 survey / datos sintéticos / dados sintéticos](../assets/es/workspace_canada.png)

Figura 5. Captura offscreen real de los datos sintéticos CC0 incluidos. Documenta la integración de base e interfaz con valores artificiales, sin inversión de un levantamiento de campo ni validación geológica. El nombre histórico de la imagen se conserva por compatibilidad de enlaces.

Un render offscreen no sustituye pruebas de accesibilidad, interacción y comportamiento visual en cada escritorio soportado. Tampoco necesita abrir una ventana visible para ejecutar el motor.

Ver [guía del workbench](../../guides/technical/geophysical_workbench_gui.md), [localización](../../guides/technical/localization.md), [API de capturas](../../guides/technical/api_evidence.md) y [catálogo QGIS](../../reference/catalogues/es/qgis.md).

![Lector real de los 28 capítulos, capturado mediante API offscreen. El idioma del lector no cambia las preferencias globales del usuario.](../assets/es/manual_completo.png)

Figura 6. Lector real de los 28 capítulos, capturado mediante API offscreen. El idioma del lector no cambia las preferencias globales del usuario.

---

[Índice](README.md) · [Anterior](23_integracion_experimentos.md) · [Siguiente](25_api_workflows.md)

## Referencias de integración con QGIS

- [Estructura de la interfaz](../../../ui/README.md)
- [Integración con QGIS](../../../qgis_plugin/README.md)
- [Recursos de identidad visual del plugin](../../../assets/branding/README.md)
