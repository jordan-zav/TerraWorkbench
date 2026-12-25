# Profundidad de fuentes e inversión

[English](../en/depth_inversion.md) · [Español](../es/depth_inversion.md) · [Português](../pt/depth_inversion.md)

El [ejercicio en Procesos](../../manuals/es/15_inversion_potencial.md) usa 64 estaciones y cubre la conversión de ráster a puntos, los valores de malla, el progreso en segundo plano, la cancelación y los archivos de salida. El [ejercicio MVI y conjunto](../../manuals/es/16_mvi_conjunta.md) usa la misma entrada. El [ejercicio del visor](../../manuals/es/29_visor_inversiones.md) recorre los cortes, el diagnóstico y el envío del resultado a la escena integrada.

## Estimar profundidades de fuentes desde una grilla

En QGIS con Python 3.11 o posterior, abre el gestor de dependencias de TerraWorkbench, instala los paquetes base faltantes y elige **Instalar inversión 3D opcional**. Reinicia QGIS y comprueba que SimPEG, discretize y choclo estén disponibles antes de ejecutar el trabajo conectado.

Partir de observaciones con soporte o de una grilla en un CRS proyectado en metros. Euler, SPI y Werner son estimadores alternativos; la inversión es otra ruta de modelado.

Para una comprobación con el ráster incluido synthetic_magnetic_anomaly.tif, indicar una cota de observación de 0 m. Mantener los límites de 0 y 5 000 m y los demás valores predeterminados. Cada método produce una capa de puntos con profundidades en metros.

1. Abrir Profundidad de fuentes por Euler en TerraWorkbench > Interpretación de profundidades en la caja de herramientas de Procesos. Elegir Ráster de entrada y definir Cota de observación (m), límites, ventana e índice estructural; comprobar el CRS proyectado en metros.

   ![1. Profundidad de fuentes e inversión](../../manuals/assets/es/release120-euler.png)

2. Para comparar un modelo local de fuente 2D, abrir Profundidad de fuentes por SPI de perfiles. Comprobar Dirección del perfil y Modelo de fuente SPI; comparar agrupaciones estables con Euler.

   ![2. Profundidad de fuentes e inversión](../images/es-depth-spi.png)

3. Con perfiles ordenados, abrir Profundidad de fuentes por Werner. Comprobar Tamaño de ventana (muestras), Paso de ventana (muestras) y Dirección del perfil. Revisar Residual relativo máximo y Número de condición máximo. Ejecutar cada método y consultar los rechazos en Registro.

   ![3. Profundidad de fuentes e inversión](../images/es-depth-werner.png)

## Preparar las observaciones puntuales

Parte de canales versionados para X, Y, cota de observación, anomalía e incertidumbre. Usa un CRS métrico proyectado y un datum vertical coherente, con cotas positivas hacia arriba para receptores y topografía. Guarda el canal original, la estimación regional y el residual con nombres distintos.

| Campo | Valor que se debe verificar |
| --- | --- |
| Magnitud observada | Anomalía TMI corregida en nT o anomalía de gravedad en mGal con componente y signo declarados. |
| Regional y residual | Para un contraste de densidad local, retira un regional justificado. Usa, por ejemplo, la mediana ante un desplazamiento sintético constante o un regional derivado de un modelo Airy. Comprueba en perfiles qué longitudes de onda se retiraron. Resta el regional una sola vez. |
| Incertidumbre | Usa una desviación estándar positiva por observación o un valor uniforme justificado en nT o mGal. Estímala con repeticiones, cierres de base u otros controles. |
| Malla y límites | Define tamaño horizontal y vertical de celda, profundidad, relleno y máximo de celdas activas según el muestreo y la escala del objetivo. Acota susceptibilidad, magnetización o densidad a valores físicamente defendibles. |

## Seleccionar un modelo de SimPEG

En **Trabajo conectado del levantamiento**, añade **Invertir y registrar modelo**. Revisa canales, topografía, modelo de referencia y regularización antes de ejecutar. Prueba primero la sensibilidad a la malla, incertidumbre y cotas en una corrida pequeña.

Para el modelo conjunto, usa **Inversión 3D conjunta de gravedad y magnetismo (gradientes cruzados)** en Processing con las dos capas de puntos.

![4. Profundidad de fuentes e inversión](../images/es-step-inversion.png)

| Modelo | Qué estima |
| --- | --- |
| **Susceptibilidad escalar** | Susceptibilidad en SI para magnetización inducida. Revisa inclinación, declinación e intensidad del campo. |
| **Vector de magnetización (MVI)** | Un vector cartesiano en el formulario de Procesos. La formulación esférica de la API del núcleo estima amplitud y ángulos. |
| **Contraste de densidad gravimétrica** | Contraste con signo en g/cm³ respecto al fondo de referencia. Declara la componente y el signo de gravedad. |
| **Conjunta gravedad–magnetismo** | Contraste de densidad y susceptibilidad escalar a partir de sus respectivas observaciones. Los gradientes cruzados favorecen límites estructurales comunes y cada conjunto conserva sus unidades e incertidumbre. |

## Revisar el resultado en 2D y 3D

1. En **Modelo**, revisa propiedad activa, unidades, malla y diagnóstico de convergencia. Compara el RMS ponderado (WRMS) con el objetivo normalizado por la incertidumbre y el chi cuadrado con el objetivo y el número de observaciones. Un WRMS cercano a 1 es coherente con el ruido declarado. Inspecciona residuos espaciales y compara modelos plausibles antes de interpretar profundidades.
2. En **Corte**, elige un nivel horizontal o una profundidad. En **Sección**, traza un plano vertical o una línea transversal a la anomalía. Lee la sección en SI o g/cm³ según la propiedad. En **Color**, usa límites comparables entre niveles o variantes, por ejemplo simétricos alrededor de cero para densidad con signo.
3. En **Datos**, activa **Mostrar observaciones y residuos (CSV)** y elige **Seleccionar residuo en el mapa**. Selecciona un punto y compara observado, predicho y residuo en nT o mGal. El residuo es el observado menos el predicho. Busca anomalías coherentes, franjas de línea o efectos de borde y contrástalos con el soporte de adquisición.

![Sección vertical de una inversión sintética de densidad en el visor QGIS](../images/inversion-130-es-section.png)

![Comparación de datos para la misma inversión de densidad](../images/inversion-130-es-data.png)

Abre **Ver en 3D**, elige una representación y confirma **Ver en 3D** para abrir la escena 3D nativa de QGIS. Ajusta el umbral e inspecciona el modelo junto a las estaciones o al trazado de sección. El umbral cambia las celdas visibles. Contrasta los rasgos importantes con las secciones sin umbral.

![Escena 3D nativa de QGIS con el modelo de densidad de Carson Sink](../images/carson-visual-es-06-scene.png)

Completa los recorridos de [inversión escalar y vectorial en Lightning Creek](mvi_lightning_creek.md), [inversión magnética vectorial en Kemess](search_iii_kemess.md) y [gravedad e inversión de densidad en Carson Sink](carson_sink_gravity.md). Para ejecuciones por lotes, consulta [Python y CLI](headless_python_cli.md).

[← Índice de flujos](README.md) · [Manual](../../manuals/es/README.md)

[Solución de problemas · La inversión no ajusta o ajusta demasiado](troubleshooting.md#la-inversión-no-ajusta-o-ajusta-demasiado)
