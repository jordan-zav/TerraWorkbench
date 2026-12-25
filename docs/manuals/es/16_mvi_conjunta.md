# 16. MVI, inversión conjunta y supuestos estructurales

[English](../en/16_mvi_joint_inversion.md) · [Español](../es/16_mvi_conjunta.md) · [Português](../pt/16_mvi_conjunta.md)

## Ejecutar MVI e inversión conjunta en QGIS

1. Se abre **Inversión vectorial magnética 3D — MVI (SimPEG)** en **Inversión 3D de campos potenciales**. Se enlazan magnetic_nt, sigma_m y height_m a la capa de puntos y se usa la TensorMesh pequeña del [capítulo 15](15_inversion_potencial.md). El formulario de Procesos resuelve componentes cartesianas y regulariza **Por componente vectorial** por defecto o **Por amplitud**. Los límites por componente son −1 y +1 en susceptibilidad efectiva SI. El formulario carece de selector del solver esférico. Se ejecuta la tarea y se abre el NPZ para revisar amplitud, componentes y direcciones.

   ![Formulario MVI con regularización por componente cartesiana.](../assets/es/inv-mvi-es.png)

   *Formulario MVI con regularización por componente cartesiana.*

   ![Regularización por componente y límites de MVI.](../assets/es/inv-mvi-controls-es.png)

   *Regularización por componente y límites de MVI.*

2. Se abre **Inversión conjunta 3D gravedad–magnetometría (gradiente cruzado)**. Se seleccionan los puntos de gravedad y magnetometría en el mismo SRC proyectado. En el ejercicio se usa dos veces la misma capa, cada vez con sus campos de anomalía, sigma y cota. El campo opcional de terreno proviene de la capa de gravedad. Se usan las dimensiones pequeñas del [capítulo 15](15_inversion_potencial.md), se selecciona TreeMesh y se ejecuta en una carpeta nueva. La inversión conjunta estima el contraste de densidad y la susceptibilidad escalar.

   ![Inversión conjunta con campos separados para los dos conjuntos de observaciones.](../assets/es/inv-joint-es.png)

   *Inversión conjunta con campos separados para los dos conjuntos de observaciones.*

   ![Ajustes de malla y peso de gradiente cruzado por defecto.](../assets/es/inv-joint-controls-es.png)

   *Ajustes de malla y peso de gradiente cruzado por defecto.*

3. Se comprueban las dos propiedades en el visor. Se abren joint_inversion_summary.json y los dos CSV de residuos para revisar el ajuste de cada conjunto. Los archivos .columns.json correspondientes registran el SRC del levantamiento y las unidades. Por defecto se usa TreeMesh con dos niveles de refinamiento, celdas de 250 m horizontales y 125 m verticales, profundidad de 3 000 m, dos celdas de relleno, 250 000 celdas activas y diez iteraciones. El peso del gradiente cruzado es 2 × 10¹². Los límites de densidad y susceptibilidad, el campo inductor y la escritura de sensibilidades en disco coinciden con las herramientas escalares.

4. En **Transecto**, se captura la traza en el mapa de QGIS o se introducen los vértices XY en el SRC del modelo. El ejemplo usa los vértices [453225, 8646150] y [453975, 8646150], una tolerancia transversal de 50 m y un paso de muestreo de 100 m. Una vez aplicada la traza, **Conjunto observado** alterna entre gravedad y magnetometría sobre la misma línea. La propiedad del modelo se selecciona por separado. Cada ajuste muestra los valores observados y predichos y el residual dividido por el sigma registrado. Para resultados conjuntos antiguos se usa el SRC de la corrida si las predicciones del CSV coinciden con las guardadas en el modelo y las estaciones quedan dentro de su extensión en planta. En caso de duda, se declara el SRC del levantamiento en la columna crs del CSV o en su archivo .columns.json.

   ![Ajuste de gravedad y corte de densidad en el transecto de la inversión conjunta.](../assets/es/joint-transect-gravity-es.png)

   *Ajuste de gravedad y corte de contraste de densidad en el transecto de la inversión conjunta.*

   ![Ajuste de magnetometría y corte de susceptibilidad en el mismo transecto.](../assets/es/joint-transect-magnetics-es.png)

   *Ajuste de magnetometría y corte de susceptibilidad en el mismo transecto.*

## Qué cambia respecto a susceptibilidad escalar

MVI permite componentes vectoriales de magnetización efectiva en lugar de fijar su dirección al campo inductor. Incrementa el número de parámetros y la ambigüedad. Una mejora del ajuste puede deberse a mayor flexibilidad; no demuestra que la dirección recuperada sea geológicamente correcta.

La representación cartesiana usa componentes por eje. La esférica separa amplitud y ángulos y añade dificultades en amplitud nula y polos. Al comparar o exportar, revisar si el campo representa susceptibilidad efectiva SI o magnetización A/m; los nombres históricos sin sufijo conservan convenciones de compatibilidad documentadas.

## Controles del solver

Para una fuente magnética aislada y con buena cobertura, MVI puede localizar el cuerpo de alta amplitud mientras las direcciones de sus vóxeles siguen siendo inciertas. MVI estima la magnetización total, que suma la inducida y la remanente. En la esfera sintética, la dirección ponderada por amplitud del cuerpo recuperado se apartó del vector verdadero unos 20° con regularización por componentes y 33° con regularización por amplitud. Empieza con la opción por componentes de QGIS, usa incertidumbres de medición y compara tamaños de celda y orígenes de malla antes de interpretar las direcciones. Con restricciones geológicas independientes, prueba la formulación esférica o un modelo restringido al volumen de la fuente.

La regularización vectorial, por amplitud o por componentes no produce el mismo prior. El esquema esférico dispone de etapa cartesiana y reglas de carta para amplitud cero y polos. No interpretar una azimutal indefinida en un polo como una dirección determinada.

El escalado de amplitud SI y ángulos en radianes afecta el solve interno. Los diagnósticos distinguen residuos CG crudos y escalados. Cumplir uno no implica cumplir el otro. La actualización IRLS adaptativa es la referencia del Core; las estrategias de pesos congelados se conservan como diagnósticos experimentales y pueden agotar presupuestos.

## Inversión conjunta

run_joint_cross_gradient_inversion combina gravedad y magnetismo con una penalización de gradiente cruzado. Favorece relaciones estructurales bajo el peso elegido, pero no exige por sí sola una relación petrofísica única. La ausencia de gradiente en una región también afecta la interpretación del acoplamiento.

Cada dataset necesita sigma, regional, componente y unidades propios. Examinar sus desajustes por separado: una suma baja puede ocultar un conjunto mal explicado. Distinguir criterio de datos, tolerancia CG y criterio externo de cambio de modelo. El hessiano Gauss–Newton del término conjunto y el modo histórico estabilizado conservan diferencias de receta.

## Cómo comunicar el estado actual

Los informes públicos del repositorio incluyen pruebas sintéticas, comparaciones y casos que no cumplen recuperación. No resumirlos como MVI resuelta o inversión 3D cerrada. Los ensayos de cuerpos con geometría conocida y los de voxeles libres responden preguntas diferentes.

Antes de interpretar una solución, comparar modelos iniciales, referencias, pesos estructurales, límites y resolución con un diseño previamente fijado. Mantener reservadas observaciones o geometrías para evaluación final. Los mapas de residuo, dirección y amplitud deben acompañarse de estados de convergencia y límites físicos.

Ver [MVI esférica](../../reference/methods/spherical_mvi.md), [estabilidad](../../validation/reports/mvi_stability.md), [IRLS](../../validation/reports/lagged_irls.md), [sensibilidad externa](../../validation/reports/mvi_outer_sensitivity.md), [aceptación](../../validation/reports/mvi_acceptance.md) y [diagnóstico causal](../../validation/reports/mvi_causal_diagnosis.md).

## Implementación relacionada

[spherical_mvi](../../../terraworkbench_core/spherical_mvi.py)

## Unidades y marcos comunes

| Magnitud | Unidad y marco |
| --- | --- |
| X/Y, celda, separación | m; CRS proyectado declarado explícitamente |
| Z y altura | m; elevación absoluta positiva hacia arriba, datum vertical declarado; AGL requiere terreno compatible |
| Tiempo | s; referencia GPS/UTC/POSIX declarada y normalización explícita; sin offset supuesto |
| Campo / gradiente magnético | nT / nT/m |
| Gravedad / contraste de densidad de inversión | mGal / g/cm3; campos nombrados kg/m3 conservan kg/m3 |
| Susceptibilidad / MVI | susceptibilidad efectiva SI; campos explícitos _a_m en A/m no son intercambiables |
| Dirección | grados salvo radianes explícitos; azimut en sentido horario desde el norte de cuadrícula; campo y rumbo geográficos referidos al norte verdadero, con conversión por convergencia |
| Residual / lag | observado menos predicho; lag positivo toma input(t + lag); falta de soporte queda null |

Se conservan cabeceras históricas; los alias y los archivos auxiliares de columnas indican las unidades. El CRS, el desfase temporal y el datum vertical se declaran a partir de los metadatos de adquisición. La profundidad del modelo se refiere al techo de malla, no al terreno variable.

![Formulario de inversión vectorial magnética con el campo observado, la elevación del receptor y los límites del modelo.](../assets/es/release120-mvi.png)

![Corte horizontal de la amplitud sintética MVI a 625 m bajo el techo de la malla, en QGIS.](../assets/shared/release120-mvi-map.png)

Ejemplo con datos públicos: [inversión escalar y vectorial en Lightning Creek](../../guides/es/mvi_lightning_creek.md).

---

[Índice](README.md) · [Anterior](15_inversion_potencial.md) · [Siguiente](17_resolucion_incertidumbre.md)
