# Procesamiento magnético con una receta

[English](../en/magnetic_processing.md) · [Español](../es/magnetic_processing.md) · [Português](../pt/magnetic_processing.md)

Partir de geometría, reloj, calibración y líneas de control revisados. Los valores mostrados ilustran el formulario; no son parámetros recomendados para otro levantamiento.

El CSV de puntos sintéticos incluido carece de reloj de adquisición, fecha y controles aceptados. Para ejecutar la cadena completa se requiere un levantamiento con esos datos.

Las capturas muestran la interfaz usada en el ejemplo. Sigue los nombres de controles y capas de este texto.

1. Elegir Herramientas > Trabajo conectado del levantamiento… y escribir un nombre de receta. Usar Añadir paso… y comprobar canales de entrada y referencias a pasos anteriores.

   ![1. Procesamiento magnético con una receta](../images/es-recipe.png)

2. Elegir QC de vuelo en la lista de operaciones y pulsar Añadir paso…. Comprobar Canal de reloj, Canal de línea de navegación e Intervalo máximo (s) antes de aceptar los parámetros revisados.

   ![2. Procesamiento magnético con una receta](../images/es-step-qc.png)

3. Añadir Retirar IGRF por fecha. Comprobar Canal de fecha (opcional) y Altura absoluta (m); usar altura elipsoidal y evitar retirar dos veces la misma referencia.

   ![3. Procesamiento magnético con una receta](../images/es-step-igrf.png)

4. Añadir Nivelar con controles aceptados después de aceptar las líneas de control en el mapa. Comprobar Máscara de controles revisados y revisar residuos de cruces al ejecutar.

   ![4. Procesamiento magnético con una receta](../images/es-step-level.png)

5. Añadir **Interpolar todo el levantamiento** y después **Micronivelación direccional**. Seleccionar la **Grilla de apoyo** y revisar el azimut de las líneas. Los [criterios de micronivelación](../../manuals/es/07_nivelacion_gridding.md#micronivelación) indican cómo elegir el tamaño inicial de celda según el espaciado entre líneas.

   ![5. Procesamiento magnético con una receta](../images/es-step-microlevel.png)

6. Añade **Filtro de grilla (magnetometría o gravimetría)** y elige **RTP — Reducción al polo (IGRF-14 / manual, estabilizada)** en **Producto de grilla**. Para RTP manual, fija el modo de campo en 0 e introduce la inclinación (positiva hacia abajo) y la declinación (en sentido horario desde el norte geográfico). Evalúa la señal y los efectos de borde.

   ![6. Procesamiento magnético con una receta](../images/es-step-filter.png)

7. Pulsar Guardar receta y Ejecutar cadena revisada. En Capas, comprobar los nombres de canales y el sufijo que distingue los grupos al repetir la receta.

   ![7. Procesamiento magnético con una receta](../images/en-chain-groups.png)

   *Captura histórica de dos ejecuciones de la misma receta magnética BAS. El segundo grupo muestra el sufijo (2). Los nombres de capa corresponden a la receta anterior.*

El Flujo de trabajo TerraWorkbench nombra los productos **base > filtro > filtro** con los nombres cortos de los operadores en orden de ejecución. Por ejemplo, una grilla llamada RMI produce **RMI > RTP > TDR**. Si renombras una grilla intermedia, ese nombre pasa a ser la base de los filtros siguientes. Abre **TerraWorkbench → Ver historial de procesamiento** en el menú de la capa ráster para revisar entradas, parámetros y advertencias.

[← Índice de flujos](README.md) · [Manual](../../manuals/es/README.md)

## Susceptibilidad magnética aparente (SI)

Usar una grilla reducida al polo o indicar los ángulos del campo para reducir internamente la intensidad magnética total. Fijar el espesor de la capa y la altura del sensor antes de estimar la [susceptibilidad aparente](../../manuals/es/10_magnetometria.md#susceptibilidad-magnética-aparente-si).

## Decorrugación (bandas de líneas de vuelo)

Indicar el azimut de las líneas de vuelo, aplicar la [decorrugación](../../manuals/es/10_magnetometria.md#decorrugación-bandas-de-líneas-de-vuelo) y comprobar si la componente retirada contiene rasgos geológicos alineados con ellas.

## Filtro adaptado (capa somera / profunda)

Aplicar el [filtro adaptado](../../manuals/es/10_magnetometria.md#filtro-adaptado-capa-somera--profunda) a la grilla magnética, revisar las profundidades ajustadas y comparar las salidas somera y profunda.
