# Mapa de cobertura y brechas

Investigación original del 22 de octubre de 2026; estado revisado el 2 de diciembre de 2026 para la integración 1.3.0. Ver la [expansión multidisciplinaria](../research/geophysics_expansion.md) y su [catálogo estructurado](../research/geophysics_backlog.json). Los identificadores de propuestas no certifican que todos sus requisitos estén implementados.

Este mapa ordena la expansión científica. No promete fechas y no convierte una
idea en algoritmo existente. La cobertura implementada detallada está en la
[referencia técnica](es/potential_fields_reference.md).

## Base actual consolidada

- Importación abierta de grillas y puntos, recuperación de metadatos y puente
  opcional para bases Geosoft.
- QC de vuelo por intervalo, espaciamiento, velocidad, rumbo verdadero, altura y
  tasa del canal; lag automático con curva de correlación; QC de estación base;
  espaciamiento entre líneas/líneas faltantes; drape contra DEM; comparación de
  líneas repetidas y remoción IGRF-14 por punto.
- Gridding, crossovers, nivelación traverse/tie y microleveling direccional.
- Realces MAG/GRAV espaciales, FFT y mixtos con dominio declarado.
- RTP, RTE, transformación direccional e IGRF-14.
- Filtros espectrales configurables y Filter Stack reproducible.
- Cadena gravimétrica desde GRS80 hasta Bouguer completa, terreno e isostasia Airy.
- Inversión de densidad, susceptibilidad, MVI y conjunta GRAV–MAG.
- Inversión escalar con regularización Lp, IRLS y modelo de referencia configurable.
- Conversión explícita entre norte verdadero y norte de grilla, CRS físicos en metros
  e historial de convergencia de inversión.
- Radiometría K–eU–eTh: razones, ternario, dosis, parámetro F, QC y correcciones
  crudas parametrizadas de tiempo muerto, fondos, altura, sensibilidad y stripping.

## Flujos consolidados y alcance de la evidencia

| Capacidad | Estado y contraste |
| --- | --- |
| Red multibase terrestre y marea | Consolidadas con **Carson Sink CG-5**. Longman (1959) y ajuste disperso ponderado sobre 883 lecturas, 19 circuitos y cuatro bases fijas. La solución tuvo 182 grados de libertad y RMS ponderado de 0,00478 mGal. Los diagnósticos de apalancamiento identifican lecturas sin redundancia, incluida la estación 2490. La comparación de gravedad observada conserva esa estación. [Recorrido Carson Sink](../guides/es/carson_sink_gravity.md) · [Datos y procedencia](../datasets/en/usgs_carson_sink.md) |
| Terreno TC_Omega y mínima curvatura conectada | Consolidados. Con plano a la cota de cada estación y MDE de 400 m, Carson Sink obtuvo 0,436 mGal de RMSE en 655 estaciones y 0,516 mGal en 8 479 nodos comunes de la grilla de mínima curvatura a 500 m. La huella del MDE deja fuera parte del terreno de detalle y de campo lejano del productor. **Bushveld** ejercitó el flujo regional con 3 877 estaciones. Allí el producto publicado es una perturbación geométrica con otro modelo de terreno y sirve para contrastar la perturbación a igual definición. [Guía de gravedad](../guides/es/gravity_workflow.md) · [Benchmark público](../validation/reports/public_processing_benchmark.md) |
| Bouguer costera y marina | Consolidada desde aire libre publicado en **Monterey**. Se probó el reemplazo batimétrico de la lámina de agua y la salida hasta mínima curvatura en 254 muestras, 80 marinas, con IGPP v33 y SRTM15+. Se comprobó el signo de la losa contra la expresión analítica. La prueba de movimiento embarcado usa un caso controlado aparte. [Guía de gravedad](../guides/es/gravity_workflow.md) |
| Eötvös aéreo | Término de Harlan (1968) contrastado en **QUEST** sobre más de un millón de muestras interiores: 0,205 mGal de RMSE ante la corrección entregada frente a 0,283 mGal con la aproximación esférica. [Guía de gravedad](../guides/es/gravity_workflow.md) · [Proyecto QUEST](https://www.geosciencebc.com/major-projects/quest/) |
| Cadena IAEA-TECDOC-1363 y altura STP | Conectada desde ventanas con QC, tiempo vivo o muerto, fondos, radón suministrado o ascendente calibrado, stripping dependiente de despeje, atenuación y sensibilidad. **NRCan Hydraulic** cubre el recorrido instrumentado. **Tellus A9** contrasta E_HGT y el cálculo ISA con BARO, GCLEAR y TEMP. El modo de presión medida se verificó con entradas kPa y hPa equivalentes. Los tres modos están disponibles. [Guía Hydraulic y Tellus](../guides/es/hydraulic_radiometry.md) · [Ficha Tellus A9](../datasets/en/gsi_tellus_a9.md) |
| Suavizado, razones y ternario RGBA | Consolidados. El filtrado previo a grilla admite Hann, media móvil y Savitzky–Golay por tramos de línea. Hydraulic demuestra Hann y razones puntuales y acumuladas con umbrales por elemento. Los ternarios de Hydraulic y Tellus A9 usan soporte común y receta embebida de tres ramas. La repetición de Hydraulic recuperó las cuatro bandas píxel por píxel. En Tellus, el contraste de interpolación y visualización parte de las concentraciones publicadas. [Guía Hydraulic y Tellus](../guides/es/hydraulic_radiometry.md) |
| Estaciones discretas, anexado y perfiles | Consolidados en el almacén y el explorador. Carson Sink muestra estaciones por circuito y envolvente convexa sin unir ocupaciones. SurveyStore.append_file conserva filas, crea versiones inmutables y publica el anexado en una transacción verificada por pruebas. Hydraulic muestra navegación a 10 Hz y espectrometría a 1 Hz con nulos preservados, así como la comparación A/B con ejes independientes. También se ofrecen escala compartida y centrado. [Carson Sink](../guides/es/carson_sink_gravity.md) · [Hydraulic](../guides/es/hydraulic_radiometry.md) · [Bases y canales](../guides/es/database_channels.md) |

## Límites actuales

- **AIRGrav desde aceleraciones crudas.** QUEST permite contrastar Eötvös y otras etapas por separado a partir de canales archivados. Falta la reducción inercial integral desde acelerómetros a plena tasa, sincronización, compensación de plataforma y procesamiento previo al recorte.
- **Radón ascendente.** La reconstrucción requiere ventana ascendente y calibración específica de la aeronave. Si el levantamiento carece de esa calibración, solo procede usar un canal suministrado con procedencia y respuesta documentadas si está disponible. El archivo público de Tellus A9 tampoco incluye tiempo vivo ni ventana cósmica.
- **Espectros completos.** Core expone ajuste de energía desde picos identificados, remuestreo, NASVD/MNF, integración de ventanas y propagación de covarianzas mediante operadores fijos. La descomposición de espectros de 256/1024 canales queda fuera de la cadena conectada de ventanas. La respuesta y la concentración con calibración suministrada tienen incertidumbre de primer orden. La identificación automática de picos, la estabilización de adquisición y la covarianza entre registros que comparten calibración siguen fuera de esa cobertura.

## Prioridad A — cerrar el flujo 2D de producción

La [guía de procesamiento básico](../guides/technical/basic_processing_migration.md)
recoge las rutas de interpolación, suavizado, filtros y exportación. El contraste
numérico con referencias históricas sigue pendiente para TPS global/local, el
suavizado binomial de nueve puntos y AGC RMS. El alcance inmediato excluye
pseudogradientes, crosshatch y experimentos arqueológicos.

| Familia | Brecha candidata | Referencias iniciales | Validación mínima |
| --- | --- | --- | --- |
| Nivelación MAG | implementada: corrección base, lag firmado y estimación automática, heading armónico, despike Hampel, IGRF por punto, QC de estación base/vuelo/repetición/espaciamiento/drape y nivelación robusta constante, lineal o cuadrática; falta ajuste conjunto de líneas sin red tie defendible | PyGMI, literatura de levantamientos | líneas sintéticas + survey con base conocida |
| Reducción GRAV | Longman, ajuste multibase, Harlan y reducciones terrestre y costera consolidados en el alcance anterior. Quedan el terreno terrestre de extremo a extremo a escalas equivalentes al productor y la reducción inercial AIRGrav cruda | manual práctico y comparaciones de campo | terreno cercano y lejano de referencia, insumos AIRGrav a plena tasa y objetivos de error explícitos |
| Gridding físico | fuentes equivalentes con guardia de Jacobiano y holdout; faltan superficies topográficas variables | Harmonica, Verde | holdout espacial y campo sintético armónico |
| MAG transform | pseudogravedad, propiedades aparentes de capa finita y componentes magnéticas implementadas; persisten restricciones del modelo y contraste independiente pendiente | ver manual práctico y contratos Core | prisma/dipolo con solución directa; no confundir propiedad aparente con inversión 3D |
| Profundidad | Euler 2D/3D por ventanas, Werner y SPI por perfiles tienen implementacion en Core; falta contraste de campo y ampliaciones avanzadas | ver [metodos y limites](../reference/methods/source_depth.md) | familias de SI, ruido, fuentes interferentes y alturas de referencia |
| Espectro | PSD, bins direccionales, ajuste espectral de profundidad y capas espectrales implementados; el error de ajuste no incluye toda la incertidumbre geológica | manual práctico y bibliografía por ficha | capas sintéticas y sensibilidad a ventanas, bandas y fuentes |
| FFT avanzado | Wiener inverso implementado con transferencia y regularización explícitas; no equivale a recuperar señal perdida ni cierra toda la propuesta FFT | contratos Core y manual práctico | respuesta impulsional y comparación espectral independiente |

## Prioridad B — inversión científicamente robusta

| Familia | Brecha candidata | Referencias iniciales | Validación mínima |
| --- | --- | --- | --- |
| Regularización | Lp, IRLS, referencia acotada e historial implementados para inversión escalar; falta diagnóstico sistemático de sensibilidad | SimPEG | cubo sintético, curva de convergencia y sensibilidad a beta |
| Petrofísica | bounds espaciales, modelos de referencia y unidades explícitas | SimPEG, PyGIMLi | recuperación bajo varios priors |
| Incertidumbre | resolución lineal, DOI por referencia y ensemble gaussiano lineal implementados; no describen toda inversión no lineal ni incertidumbre geológica | contratos Core, SimPEG y literatura | no presentar una sola inversión como verdad |
| Joint inversion | alternativas a cross-gradient y pesos normalizados | SimPEG, PyGIMLi | casos compatible e incompatible |
| Forward/QC | predicción independiente, residual espacial y espectral | Choclo, geoana, Harmonica | cierre forward-inverse con tolerancias |
| Geología 3D | restricciones desde GemPy/LoopStructural | GemPy, LoopStructural | geometría sintética versionada y trazabilidad de priors |

## Prioridad C — producto y reproducibilidad

- biblioteca de datasets sintéticos pequeños con resultados esperados;
- recetas versionadas de flujos completos y migración de esquemas JSON;
- reporte HTML/PDF de parámetros, dependencias, CRS, unidades y advertencias;
- comparación automatizada TerraWorkbench/Harmonica/GMT/SimPEG (CI QGIS ya ejecuta el catálogo compatible con Filter Stack);
- caché y ejecución en background con cancelación segura en QGIS;
- perfiles “rápido”, “conservador” y “publicación”, sin ocultar parámetros;
- mantener la paridad EN/ES/PT de algoritmos, ayuda contextual y recetas nuevas.

## Criterio de completitud por familia

Una familia no se considera completa por tener muchos nombres en el menú. Debe
cubrir adquisición/QC, transformación, interpretación, validación y exportación.
Para filtros FFT se exige además documentar detrend, relleno, padding, taper,
normalización, ganancia, longitud de onda, unidades del CRS y borde útil. Para
inversiones se exige malla, topografía, incertidumbre, regularización, bounds,
modelo inicial/referencia, convergencia y no unicidad.
