# Profundidad de fuentes e inversión

[English](../en/depth_inversion.md) · [Español](../es/depth_inversion.md) · [Português](../pt/depth_inversion.md)

En QGIS con Python 3.11 o posterior, abre el gestor de dependencias de TerraWorkbench, instala los paquetes base faltantes y elige **Instalar inversión 3D opcional**. Reinicia QGIS y comprueba que SimPEG, discretize y choclo estén disponibles antes de ejecutar el trabajo conectado.

Partir de observaciones con soporte o de una grilla en un CRS proyectado en metros. Euler, SPI y Werner son estimadores alternativos; la inversión es otra ruta de modelado.

Para una comprobación con el ráster incluido synthetic_magnetic_anomaly.tif, indicar una cota de observación de 0 m. Mantener los límites de 0 y 5 000 m y los demás valores predeterminados. Cada método produce una capa de puntos con profundidades en metros.

1. Abrir Profundidad de fuentes por Euler en TerraWorkbench > Interpretación de profundidades en la caja de herramientas de Procesos. Elegir Ráster de entrada y definir Cota de observación (m), límites, ventana e índice estructural; comprobar el CRS proyectado en metros.

   ![1. Profundidad de fuentes e inversión](../../manuals/assets/es/release120-euler.png)

2. Para comparar un modelo local de fuente 2D, abrir Profundidad de fuentes por SPI de perfiles. Comprobar Dirección del perfil y Modelo de fuente SPI; comparar agrupaciones estables con Euler.

   ![2. Profundidad de fuentes e inversión](../images/es-depth-spi.png)

3. Con perfiles ordenados, abrir Profundidad de fuentes por Werner. Comprobar Tamaño de ventana (muestras), Paso de ventana (muestras) y Dirección del perfil. Revisar Residual relativo máximo y Número de condición máximo. Ejecutar cada método y consultar los rechazos en Registro.

   ![3. Profundidad de fuentes e inversión](../images/es-depth-werner.png)

4. Para obtener un modelo 3D regularizado, abrir Herramientas > Trabajo conectado del levantamiento…. Seleccionar Invertir y registrar modelo en la lista de operaciones y pulsar Añadir paso…. Comprobar Modelo, celdas, incertidumbre y máximo de celdas activas antes de ejecutar la cadena revisada.

   ![4. Profundidad de fuentes e inversión](../images/es-step-inversion.png)

5. Cargar el resultado revisado en Visor de inversiones y pulsar Ver en 3D. En Representación, elegir Centros de vóxeles. Pulsar Ver en 3D de nuevo para abrir la escena. Ajustar Percentil del umbral en los controles de la escena. Comprobar unidades, límites de color y posición de la sección.

   ![5. Profundidad de fuentes e inversión](../../manuals/assets/es/inversion_3d.png)

[← Índice de flujos](README.md) · [Manual](../../manuals/es/README.md)
