# Revisión de inversión por transecto en QGIS y Desktop

[English](../en/inversion_transect.md) · [Español](inversion_transect.md) · [Português](../pt/inversion_transect.md)

## Ejercicio guiado con dos modelos

Copia las carpetas A y B del [ejemplo sintético](../assets/transect/example/README.md) a una ubicación donde puedas escribir. Mantén cada NPZ junto a su manifiesto y conserva fit.npz en A. El ejercicio usa modelos y curvas guardados y no requiere ejecutar SimPEG.

1. En **QGIS**, abre **Ráster → TerraWorkbench → Visor de inversiones** y carga A/model.npz. En **Desktop**, usa **Profundidad e Inversión 3D → Cargar modelo NPZ** y elige el mismo archivo. Abre la pestaña **Transecto**. Si la ventana es baja, pulsa **Ampliar gráficos** y desplázate dentro del gráfico. **Mostrar controles** recupera el formulario.
2. En **Vértices XY (JSON)** pega [[500000, 8650050], [500800, 8650050]]. Fija **Tolerancia transversal** y **Paso de muestreo** en 25 m, deja seleccionadas todas las líneas y pulsa **Aplicar**. Deben quedar ocho observaciones. L10 pasa a 8 m del trazo y L20 queda a 120 m, fuera de la tolerancia.
3. Pasa el cursor por el residuo positivo a 350 m o enfoca el gráfico y usa las flechas izquierda y derecha. Debe aparecer **L10-04**. Su residuo es +0,16 mGal y sigma es 0,08 mGal, por eso el gráfico marca +2. La línea naranja enlaza el perfil y la sección. El punto naranja sitúa la estación original, a 8 m del eje del transecto.

![QGIS con el residuo de L10-04 enlazado al mapa y la sección](../assets/transect/qgis-linked-es.png)

4. Pulsa **Elegir B** y abre B/model.npz. A y B comparten escala de densidad. El panel B−A tiene una escala propia centrada en cero. Entre 650 y 800 m los tres paneles quedan blancos porque B no tiene celdas activas allí. Ese blanco es NoData. El perfil superior sigue mostrando el ajuste registrado de A.
5. Comprueba el mensaje sobre soporte. Este ejemplo no tiene diagnóstico de resolución guardado. La posición del cursor y el cambio de densidad entre A y B describen otros aspectos de la revisión.

![Desktop con A, B y B−A y el extremo sin cobertura común](../assets/transect/desktop-compare-es.png)

También puedes ver la [comparación en QGIS](../assets/transect/qgis-compare-es.png) o el [cursor enlazado en Desktop](../assets/transect/desktop-linked-es.png). Las capturas provienen de QGIS 3.44.12 y Desktop 1.3.0 ejecutados fuera de pantalla.

## Controles y límites del transecto

Abre un resultado guardado de inversión gravimétrica o magnética escalar y entra en Transecto. La comparación XY existente sigue disponible mediante Comparar variantes en QGIS. La pestaña usa el modelo y el ajuste registrados; no recalcula la inversión. Captura vértices en el mapa QGIS y termina con clic derecho, o captura vértices en el mapa Desktop y pulsa Aplicar. También puedes introducir una lista JSON de vértices XY proyectados, por ejemplo [[0, 0], [100, 0]]. Si el ajuste registra identificadores de línea, selecciona una línea para seguir el orden de adquisición original.

Declara la tolerancia transversal en metros. Solo aparecen observaciones originales dentro de esa distancia de algún segmento finito. La distancia sigue la polilínea y conserva sus quiebres. El visor conserva los ID de observación, muestra observado y predicho como puntos, barras sigma solo cuando sigma está registrada y residual normalizado solo cuando existe sigma. No une puntos separados ni interpola una línea alejada. Al pasar por un punto o la sección, el cursor enlaza mapa, perfil y observación original. La sección inferior toma valores de la celda activa contenedora; fuera de la malla y en celdas inactivas muestra NoData.

Elige B para ver A, B y B−A sobre la misma distancia y elevación. Propiedad y unidades deben coincidir. Ambos modelos requieren CRS proyectados en metros equivalentes, con el mismo datum, y metadatos de datum o referencia vertical declarados compatibles. Si ambos omiten la referencia vertical, el visor lo indica. El paso de muestreo se declara en metros; una grilla visual más fina no aumenta la resolución de la malla. B se muestrea en los centros de la visualización de A, y los tres paneles muestran únicamente la huella común activa y finita. No se rellenan NoData ni se desplazan mallas para forzar coincidencias.

El panel de soporte permanece indisponible salvo que el run incluya transect_support.json ligado por SHA-256 al NPZ exacto. El productor debe ser matrix_free_resolution.stochastic_linear_resolution para un sistema lineal fijo, no restringido, de densidad o susceptibilidad escalar, con soluciones convergentes y orden de celdas activas coincidente. La diagonal de resolución y el error de sondeo describen soporte bajo ese sistema. No representan profundidad de investigación ni incertidumbre geológica. No se extrapolan a MVI, IRLS, ajustes no lineales ni runs sin registro.

Para un run lineal fijo que cumpla el contrato, entrega el resultado sin modificar de stochastic_linear_resolution a save_transect_support, junto con la tolerancia CG real y la declaración explícita fixed_unconstrained_linear. El auxiliar crea el registro ligado una sola vez y no sobrescribe otro existente. Conserva en la procedencia el operador de sensibilidad, regularización, desviaciones estándar de datos, beta y orden de parámetros para reproducir el cálculo.

Las capturas y pruebas sintéticas comprueban el software. No demuestran recuperación geológica, QC de campo ni corrección del datum vertical de entradas externas.

## Transecto y lámina de la inversión gravimétrica pequeña

1. En el visor de QGIS se carga la [inversión gravimétrica](../../manuals/es/15_inversion_potencial.md). En **Transecto** se indica [[453250, 8646150], [453950, 8646150]] en **Vértices XY (JSON)**. Se fijan la tolerancia en 50 m y el espaciado en 100 m y se pulsa **Aplicar**. Aparecen las ocho observaciones de esa línea y el corte vertical.

   ![Ajuste gravimétrico y corte del modelo a lo largo del transecto de 700 m.](../images/inv-transect-es.png)

   *Ajuste gravimétrico y corte del modelo a lo largo del transecto de 700 m.*

2. En **Modelo → Ver en 3D → Secciones del volumen** se pulsa **Dibujar cortina en mapa QGIS**. Se añaden los dos vértices de la traza y se termina con clic derecho. Se abre **Lámina de sección**. Los controles de exportación PNG y CSV en el panel de secciones conservan la lámina anotada y los valores muestreados en coordenadas físicas.

   ![Lámina de la cortina con distancia acumulada, cota y ubicación de la traza.](../images/inv-sheet-es.png)

   *Lámina de la cortina con distancia acumulada, cota y ubicación de la traza.*

## Planos y cortinas del visor 3D

En **Ver en 3D → Secciones del volumen** se activan por separado los planos Este, Norte y Elevación. En el eje vertical también se puede mostrar la profundidad bajo el techo de la malla. Cada deslizador indica la coordenada física de su plano. Con uno o varios recortes activos se conserva la intersección de los lados elegidos. El recorte actúa sobre las caras de las isosuperficies, los segmentos de las flechas MVI y los centros de los vóxeles, según la representación. El marco, el terreno y las secciones tienen controles de visibilidad propios.

![Tres planos ortogonales de susceptibilidad en Cottonwood](../images/cottonwood-3d-planes-es.png)

Con **Dibujar cortina en el mapa de QGIS** se marcan los vértices de la traza. El botón derecho finaliza el dibujo y Esc lo cancela. QGIS transforma los vértices al CRS proyectado en metros del modelo. La cortina sigue los quiebres de la traza y comparte la rampa, los límites de color y la opacidad del visor.

![Cortina vertical de Cottonwood junto a las isosuperficies](../images/cottonwood-3d-curtain-es.png)

**Lámina de sección** muestra la distancia proyectada acumulada, la elevación física, la exageración vertical, la barra de color, los vértices y los azimuts medidos en sentido horario desde el norte de cuadrícula. El minimapa ubica la traza respecto de la malla. El PNG usa el idioma de TerraWorkbench. El CSV contiene las columnas **distance**, **x**, **y**, **z** y **value**. Su JSON adjunto registra el CRS, las unidades, la exageración vertical, los vértices, las distancias y los azimuts.

![Lámina de Cottonwood con elevación física y ubicación de la traza](../images/cottonwood-3d-section-sheet-es.png)

El muestreo es trilineal donde los centros vecinos activos forman una cuadrícula local regular. En los bordes y en las transiciones entre tamaños de celda se usa el valor de la celda que contiene la muestra. Las direcciones de magnetización conservan los valores de celda. Fuera del volumen activo, el PNG muestra un fondo tramado y el campo **value** queda vacío en el CSV. La exageración vertical se aplica a la presentación. El CSV conserva las elevaciones físicas.

[Solución de problemas · El modelo queda pegado al borde de la malla](troubleshooting.md#el-modelo-queda-pegado-al-borde-de-la-malla)
