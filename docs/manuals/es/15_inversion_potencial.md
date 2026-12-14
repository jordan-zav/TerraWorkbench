# 15. Modelado e inversión de gravedad y susceptibilidad

[English](../en/15_potential_field_inversion.md) · [Español](../es/15_inversion_potencial.md) · [Português](../pt/15_inversao_potenciais.md)

## Ejecutar una inversión pequeña en QGIS

1. En el gestor de dependencias de TerraWorkbench se instala **Inversión 3D opcional** si faltan SimPEG, discretize o choclo. Se reinicia QGIS. En la Caja de herramientas de Procesos se abre **TerraWorkbench → Inversión 3D de campos potenciales**.

2. Se carga una capa de puntos con anomalía numérica, desviación estándar positiva y cotas de los receptores. Si la entrada es una grilla, se reproyecta a un SRC proyectado en metros cuando corresponda y se ejecuta **Píxeles ráster a puntos** sobre la banda de anomalía. Cada punto recibe la coordenada y el valor del centro del píxel. Se excluye NoData y se añaden las cotas y las incertidumbres del levantamiento. En la figura, una ventana de 8 × 8 del ráster gravimétrico sintético a partir de la columna y fila 32, contando desde cero da 64 puntos en EPSG:32718.

   ![Conversión de la ventana gravimétrica de 8 × 8 a puntos en QGIS.](../assets/es/inv-grid-es.png)

   *Conversión de la ventana gravimétrica de 8 × 8 a puntos en QGIS.*

3. Para reproducir las inversiones con canales en puntos, se carga [synthetic_survey_points.csv](../../../sample_data/synthetic/synthetic_survey_points.csv) por easting y northing en EPSG:32718. Se conservan 453250 ≤ X ≤ 453950 y 8644950 ≤ Y ≤ 8647750 (64 puntos). Se usa height_m como cota del receptor y se deja vacía la topografía. Se añaden las desviaciones estándar constantes del ejercicio sigma_g = 0,05 mGal y sigma_m = 2 nT. Las herramientas 3D requieren cinco observaciones válidas como mínimo por conjunto. Si se omite sigma, se estima automáticamente. Si se omite la cota del receptor, se usa Z de la geometría o 0 para puntos 2D.

4. Se selecciona **Inversión 3D de densidad gravimétrica (SimPEG)** con gravity_mgal y sigma_g o **Inversión 3D de susceptibilidad magnética (SimPEG)** con magnetic_nt y sigma_m. Se indican celdas horizontales de 200 m, verticales de 150 m, profundidad de 600 m, una celda de relleno, límite de 1 000 celdas activas y cuatro iteraciones. Se usa TensorMesh, se desactiva el guardado de sensibilidad en disco para esta prueba y se elige una carpeta nueva por ejecución. Para magnetometría se comprueba el campo inductor. El ejercicio mantiene los valores por defecto. Procesos espera la componente vertical de gravedad positiva hacia arriba en mGal en ambos formularios gravimétricos. Los datos positivos hacia abajo se convierten antes de cargar el campo.

   ![Inversión gravimétrica con el campo observado y la malla pequeña.](../assets/es/inv-gravity-es.png)

   *Inversión gravimétrica con el campo observado y la malla pequeña.*

   ![Inversión magnética escalar con la misma geometría.](../assets/es/inv-magnetic-es.png)

   *Inversión magnética escalar con la misma geometría.*

5. Se pulsa **Ejecutar** y se sigue el **Registro** de Procesos y la barra de progreso. El avance se actualiza en puntos de control del solver. Para detener el cálculo se pulsa **Cancelar** y se espera la salida de la tarea. La cancelación es cooperativa y puede dejar la carpeta o archivos intermedios. Para reintentar se elige una carpeta nueva. Si QGIS indica que la ejecución no tuvo éxito tras pedir la cancelación, se comprueba el mensaje de cancelación en el registro antes de volver a ejecutar.

   ![Registro y progreso de Procesos durante la tarea gravimétrica.](../assets/es/inv-progress-es.png)

   *Registro y progreso de Procesos durante la tarea gravimétrica.*

   ![Registro de Procesos tras cancelar la tarea gravimétrica.](../assets/es/inv-cancelled-es.png)

   *Registro de Procesos tras cancelar la tarea gravimétrica.*

6. Al finalizar se abre el resultado en el [visor de inversiones](29_visor_inversiones.md). La carpeta contiene un volumen VTK, inversion_model.npz, viewer_manifest.json, el CSV de observaciones, predicciones y residuos e inversion_summary.json con el historial de convergencia. Se mantienen juntos el NPZ y el manifiesto. El visor crea capas de cortes en QGIS y puede cargar las de observaciones y residuos.

   ![Registro de Procesos tras guardar el modelo y los productos de convergencia.](../assets/es/inv-completed-es.png)

   *Registro de Procesos tras guardar el modelo y los productos de convergencia.*

### Valores por defecto de Procesos

| Control | Valor por defecto |
| --- | --- |
| Malla y geometría | TensorMesh, celdas de 250 m horizontales y 125 m verticales, profundidad de 3 000 m y dos celdas de relleno horizontal. TreeMesh usa dos niveles de refinamiento. |
| Límite de celdas activas e iteraciones | 250 000 celdas activas y 20 iteraciones. |
| Regularización escalar | p = 2, cero iteraciones IRLS y propiedad de referencia 0. La norma dispersa p < 2 requiere IRLS. |
| Límites | Contraste de densidad de −1,5 a +1,5 g/cm³ y susceptibilidad de 0 a 1 SI. |
| Campo magnético | 50 000 nT, inclinación 60°, declinación 0°. El complemento convierte la declinación referida al norte verdadero a la referencia de grilla en el centro del levantamiento. |
| Matrices de sensibilidad | Se guardan en disco por defecto. |

## Preparar el problema

Una inversión exige observaciones, incertidumbres, coordenadas de receptores, malla, máscara activa y una relación física entre propiedades y respuesta. Las coordenadas se expresan en metros y elevación positiva hacia arriba en el motor potencial. La componente de gravedad debe declararse: up o down. Susceptibilidad usa TMI en nT y propiedad SI; densidad del motor integral se expresa en g/cm³.

No invertir directamente gravedad observada o campo total sin definir qué regional y correcciones corresponden al modelo. regional_prediction se retira en espacio de datos; reference_model regulariza propiedades. Son términos distintos y no se sustituyen uno por otro.

## Objetivo y restricciones

Una formulación de referencia combina desajuste y regularización:

    φ(m) = ‖Wd (F(m) − d)‖² + β φm(m, mref)

Wd depende de desviaciones estándar en unidades de los datos. Usar una sigma arbitraria y luego anunciar que RMS ponderado ≈ 1 certifica ruido instrumental es incorrecto. La regularización, beta, norma y referencia aportan información o preferencias sobre el modelo.

run_potential_field_inversion admite malla construida o suministrada, celdas activas, límites escalares o por celda, modelo inicial y referencia. spatial_property_constraints y build_cell_difference_prior agregan hipótesis explícitas. No derivar restricciones geológicas de la misma anomalía y tratarlas después como evidencia independiente.

## Discretización y memoria

Definir tamaño de celda, profundidad, padding y topografía antes del ajuste. Un receptor dentro de un prisma activo puede producir dificultades físicas o numéricas. La malla debe separar aire y terreno de forma coherente con la representación utilizada.

Para N datos y M parámetros, una sensibilidad densa escalar requiere aproximadamente N × M × bytes_por_elemento. MVI añade tres componentes. Los modos RAM, disco y matrix_free intercambian almacenamiento, cálculo e I/O; matrix_free no elimina el coste de cada evaluación ni garantiza menor tiempo.

## Ejecución y exportación

run_inversion_workflow publica NPZ, VTK, datos CSV y run.json en una carpeta nueva. Guarda observaciones, sigma, regional, predicción, modelo e historia. require_data_target permite exigir el objetivo de datos, pero un estado de ejecución completada no demuestra recuperación geológica.

La salida escalar de gravedad es contraste de densidad. La susceptibilidad negativa, si se permite, es un contraste efectivo bajo la referencia y regional adoptados; no se presenta automáticamente como una medida absoluta de propiedad.

## Geometría conocida y problema libre

fit_prism_density y fit_prism_magnetization estiman propiedades de prismas de geometría fijada. Esa condición reduce la ambigüedad y no es equivalente a recuperar un cuerpo libre voxel a voxel. apparent_layer_property también condiciona la geometría de una capa; su estabilización y background deben declararse.

Ver [controles standalone](../../guides/technical/standalone_inversion.md), [regularización](../../reference/methods/regularization_conventions.md), [propiedades aparentes](../../reference/methods/apparent_properties.md), [recuperación](../../validation/reports/voxel_recovery_validation.md) y [SimPEG](https://simpeg.xyz/).

## Implementación relacionada

[inversion](../../../terraworkbench_core/inversion.py), [inversion_workflows](../../../terraworkbench_core/inversion_workflows.py), [spatial_constraints](../../../terraworkbench_core/spatial_constraints.py), [regularization_profiles](../../../terraworkbench_core/regularization_profiles.py), [prism_inversion](../../../terraworkbench_core/prism_inversion.py), [apparent_properties](../../../terraworkbench_core/apparent_properties.py)

![Formulario de inversión de susceptibilidad magnética con el campo observado y la elevación del receptor seleccionados.](../assets/es/release120-inversion.png)

![Corte horizontal del modelo sintético de susceptibilidad a 625 m bajo el techo de la malla, en QGIS.](../assets/shared/release120-inversion-map.png)

---

[Índice](README.md) · [Anterior](14_estructura_profundidad.md) · [Siguiente](16_mvi_conjunta.md)
