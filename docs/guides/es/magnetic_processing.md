# Procesamiento magnético con una receta

[English](../en/magnetic_processing.md) · [Español](../es/magnetic_processing.md) · [Português](../pt/magnetic_processing.md)

Partir de geometría, reloj, calibración y líneas de control revisados. Los valores mostrados ilustran el formulario; no son parámetros recomendados para otro levantamiento.

El CSV de puntos sintéticos incluido carece de reloj de adquisición, fecha y controles aceptados. Para ejecutar la cadena completa se requiere un levantamiento con esos datos.

1. Elegir Herramientas > Trabajo conectado del levantamiento… y escribir un nombre de receta. Usar Añadir paso… y comprobar canales de entrada y referencias a pasos anteriores.

   ![1. Procesamiento magnético con una receta](../images/es-recipe.png)

2. Elegir QC de vuelo en la lista de operaciones y pulsar Añadir paso…. Comprobar Canal de reloj, Canal de línea de navegación e Intervalo máximo (s) antes de aceptar los parámetros revisados.

   ![2. Procesamiento magnético con una receta](../images/es-step-qc.png)

3. Añadir Retirar IGRF por fecha. Comprobar Canal de fecha (opcional) y Altura absoluta (m); usar altura elipsoidal y evitar retirar dos veces la misma referencia.

   ![3. Procesamiento magnético con una receta](../images/es-step-igrf.png)

4. Añadir Nivelar con controles aceptados después de aceptar las líneas de control en el mapa. Comprobar Máscara de controles revisados y revisar residuos de cruces al ejecutar.

   ![4. Procesamiento magnético con una receta](../images/es-step-level.png)

5. Añadir una grilla del levantamiento completo y después Micronivelación direccional. Seleccionar Paso de grilla de entrada y comprobar azimut y longitudes de onda con el espaciado del levantamiento.

   ![5. Procesamiento magnético con una receta](../images/es-step-microlevel.png)

6. Añadir Filtro magnético de grilla y elegir Producto de grilla. Para RTP, comprobar inclinación y declinación desde el norte de cuadrícula; comparar señal retirada y bordes.

   ![6. Procesamiento magnético con una receta](../images/es-step-filter.png)

7. Pulsar Guardar receta y Ejecutar cadena revisada. En Capas, comprobar los nombres de canales y el sufijo que distingue los grupos al repetir la receta.

   ![7. Procesamiento magnético con una receta](../images/en-chain-groups.png)

[← Índice de flujos](README.md) · [Manual](../../manuals/es/README.md)

## Susceptibilidad magnética aparente (SI)

Modelo de capa inducida finita: chi(k)=2 exp(k h) T_RTP(k)/[F (1-exp(-k t))], k en rad/m, F en nT, t=1 m por defecto. Para RTP usa inclinación 90 y declinación 0; para TMI indica ángulos desde norte de cuadrícula para RTP interna. Salida SI de contraste con media cero. Úsalo para una capa plana conocida; remanencia, espesor incierto e inclinaciones bajas sesgan el resultado. Las ganancias RTP y descendente se limitan por separado. Blakely (1995), Potential Theory in Gravity and Magnetic Applications.

## Decorrugación (bandas de líneas de vuelo)

H=1-B_HP(k) C(delta), con C=cos(pi delta/(2 w))^2 dentro del semiancho angular w alrededor de la normal al vuelo y cero fuera. Azimut horario desde norte de cuadrícula. Suprime bandas de adquisición de longitud de onda corta paralelas al vuelo. Revisa la componente retirada: también puede eliminar rasgos geológicos paralelos.

## Filtro adaptado (capa somera / profunda)

P_j=A_j exp(-2 k h_j); H_j=P_j/(P_somera+P_profunda). Ajusta potencias positivas al espectro radial. Profundidades cero solicitan ajustes lineales del logaritmo de potencia en los tercios alto y bajo; revisa estas profundidades estadísticas antes de interpretar. Separa regional y residual de conjuntos independientes. El solapamiento espectral y la geología correlacionada impiden separación exacta. Spector y Grant (1970), doi:10.1190/1.1440092; Syberg (1972), doi:10.1111/j.1365-2478.1972.tb00619.x.
