# 27. Tutoriales reproducibles desde cero

[English](../en/27_tutorials.md) · [Español](../es/27_tutoriales.md) · [Português](../pt/27_tutoriais.md)

## Qué contienen estos ejemplos

Los [ejemplos de la API instalada](../../../examples/manual/api/README.es.md) usan los datos incluidos y aceptan --output. También cubren profundidad de fuentes, inversión, gridding y el flujo de Kemess por CSV. Sigue el tutorial D para las capturas de QGIS.

El [recorrido visual de Search III / Kemess](../../guides/es/search_iii_kemess.md) sigue las observaciones magnéticas reales en QGIS, con puntos de control, filtros RTP y Ángulo Tilt separados y cotejos con las grillas publicadas del conjunto de datos.

Los programas en examples/manual usan datos artificiales para controles numéricos conocidos. Crean salidas nuevas bajo una carpeta elegida, sin descargar surveys ni requerir credenciales. Sus valores enseñan contratos, no parámetros recomendados para un levantamiento real. Las capturas del manual público usan los ejemplos sintéticos CC0 incluidos y registran fuente, filas e idioma separados de los benchmarks científicos.

Desde el repositorio, con el Core y los extras necesarios instalados:

    python examples/manual/workspace.py --output CARPETA_NUEVA
    python examples/manual/fft.py --output OTRA_CARPETA_NUEVA
    python examples/manual/workflow.py --output TERCERA_CARPETA_NUEVA

Cada destino debe ser nuevo para conservar ejecuciones anteriores. Usar rutas de recursos apropiadas al equipo. No copiar literalmente un nombre de carpeta de otro usuario o reemplazar su workspace existente.

El [tutorial visual de gravimetría](../../guides/es/gravity_workflow.md) recorre el trabajo conectado desde las lecturas calibradas en CSV hasta la grilla filtrada, con comprobaciones numéricas.

El [recorrido Carson Sink CG-5](../../guides/es/carson_sink_gravity.md) usa ocupaciones de campo, una red multibase y estaciones de contraste publicadas, e invierte un residual Airy local para obtener un contraste de densidad 3D.

El [recorrido de Lightning Creek](../../guides/es/mvi_lightning_creek.md) ajusta una misma anomalía magnética pública con susceptibilidad escalar y con MVI, y compara residuos, cortes, dirección y dos regularizaciones.

El [recorrido de Hydraulic y Tellus A9](../../guides/es/hydraulic_radiometry.md) sigue datos reales de radiometría aérea desde la importación y el control de calidad hasta los mapas de radioelementos y la composición ternaria.

## Tutorial A. Una base y sus canales

El [ejemplo de workspace](../../../examples/manual/workspace.py) construye líneas artificiales con coordenadas proyectadas, señal y un offset conocido. Importa el CSV, asigna geometría, crea una resta de canales, publica una selección de evaluación y exporta un CSV con linaje.

Al terminar, revisar conteo de filas, valor corregido contra la fórmula conocida y que el archivo original conserva su hash. Abrir el workspace desde la GUI permite comprobar paginación y selección de canales. El CRS describe coordenadas artificiales de demostración; no identifica un sitio de campo.

## Tutorial B. Filtro FFT y respuesta conocida

El [ejemplo de FFT](../../../examples/manual/fft.py) crea una señal periódica con dos longitudes de onda. Calcula una continuación ascendente y compara su atenuación con exp(−kh). Exporta arrays y métricas. No necesita IGRF ni QGIS porque el ejemplo ya es una señal sintética sobre grilla nivelada.

La señal completa y periódica evita mezclar la demostración del operador con relleno de bordes. En datos reales se debe revisar preparación y máscara por separado. Probar alturas distintas no transforma este ejemplo en validación de terreno variable.

## Tutorial C. Operaciones registradas y workflow

El [ejemplo de workflow](../../../examples/manual/workflow.py) consulta el registro, calcula un caso de MT de semiespacio con valor esperado y ejecuta la receta pública de capa gravimétrica. Recarga los trabajos y verifica resultados guardados, separando la función científica de su publicación.

Una recuperación de propiedad en geometría exacta y sin ruido es un control pequeño. No equivale a inversión 3D libre ni a resolución geológica de un survey.

## Tutorial D. Capturas de GUI

Con Python de QGIS, el [generador de evidencia visual](../../../scripts/capture_manual_ui.py) admite --synthetic, aísla perfil y preferencias y llama a la API offscreen. Importa sample_data/synthetic sin descargar surveys ni ejecutar inversiones. No controla teclado, mouse ni ventanas del usuario; se conservan hashes de entrada, filas e idioma.

## Comprobación final

Los ejemplos emiten un resumen legible y archivos JSON con métricas. [El registro de ejecución del manual](../_meta/examples.json) identifica entorno, versión de fuente y criterios observados. Su fecha no sustituye volver a ejecutarlos si cambia un kernel o el entorno.

<a id="bas-workflow"></a>

## Levantamiento magnético BAS continuo y rama UAV independiente

**Descarga y empieza.** En la [ficha de British Antarctic Survey](https://data.bas.ac.uk/full-record.php?id=GB%2FNERC%2FBAS%2FPDC%2F01320), entra en **Access Data → Get Data**, descarga **Thwaites_mag_final_2019.csv** y ábrelo desde **Bases de levantamientos → Importar texto / Parquet**. Asigna X/Y y el reloj GPS según los metadatos de origen.

El procedimiento sigue un workspace desde adquisición revisada hasta entrega mediante formularios existentes, sin código externo. La información BAS / UK Polar Data Centre Thwaites de Jordan y Robinson (2021), versión 1.0, se describe en [importación y atribución](04_importacion.md). Rigen la licencia y el DOI originales; no se relicencia como CC0. Los canales públicos calibrados no representan adquisición cruda conocida. La ausencia de controles, reloj de base o referencias de maniobra es una limitación; no justifica inventar offsets ni corregir para completar un diagrama.

1. **Fuente y workspace.** Se crea una carpeta vacía desde Survey databases y se conservan archivos BAS, cita, licencia y hashes. Review text import define separador, cabecera, primera fila, nulls y tipos desde la vista parseada. Se asignan roles separados X/Y o longitud/latitud, línea/tipo, vuelo, sensor y fecha. Se revisan unidades espaciales, temporales y magnéticas antes de aprobar. Una columna derivada no se acepta automáticamente como lectura cruda.
2. **Reloj y altura.** Analyze channel normaliza el reloj declarado GPS/UTC/POSIX a segundos GPS continuos desde 1980-01-06. Se conservan reloj fuente y normalización. La fecha de vuelo resuelve medianoche; no se supone offset GPS/UTC. La elevación del sensor se declara elipsoidal u ortométrica; AGL requiere terreno compatible. La ausencia de grillas verticales PROJ detiene conversión. No cambian tiempos ni alturas originales.
3. **Trayectoria y QC.** Connected survey job selecciona tiempo normalizado y segmenta trayectorias en orden de adquisición con vuelo/línea, hueco y giro explícitos. Flight QC recibe umbrales de velocidad, separación, altura y tasa del canal justificados por el informe de adquisición, con unidades. El mapa muestra combinaciones de bits, controles fallidos y filas sin ubicación. Se inspeccionan selección y resumen por línea/sensor antes de aceptar una máscara usable. La captura ilustra QC real; no certifica sus umbrales para todos los vuelos BAS.
4. **Puertas de base y calibración.** Una base disponible se importa como otra base de datos del workspace. Su reloj debe cubrir todos los tiempos finitos del vuelo, incluidos huecos internos, con hueco máximo y política de repetidos explícitos. Los canales BAS ya corregidos no se corrigen dos veces. Sin base física se omite el paso y se registra la causa. Controls, lag and heading usa controles seleccionados y filas originales. Un tránsito perpendicular no es línea de control aceptada. Lag exige referencia independiente en un pase continuo: lag positivo toma input(t + lag) y bordes sin soporte quedan null. Heading usa norte verdadero o conversión explícita por convergencia. Se revisan sensor/fecha, versiones, residuos y referencia antes de aceptar coeficientes; guardar escenario no acepta calibración. Sin evidencia se detiene esa rama; solo puede continuarse con una entrada ya calibrada y revisada explícitamente.
5. **Correcciones conectadas.** El trabajo magnético enlaza canal revisado, base compatible disponible y calibración lag/heading aceptada para sensor/fecha. Cada salida se selecciona como entrada del siguiente paso, sin intercambio CSV temporal. Se revisan resta física, signo, cobertura temporal y nulls. IGRF solo se retira cuando corresponde a la definición de entrada y fecha/posición/altura; no se resta otra vez a un canal de anomalía. La receta JSON fija versiones y hashes de calibración.
6. **Nivelación y grilla completa.** Controles aceptados definen intersecciones medidas. La nivelación constante tiene referencia de media cero y líneas sin restricciones quedan null. Se comparan residuos de cruces. La grilla usa el canal puntual corregido, CRS métrico, celda/radio registrados, extensión finita completa y máscara de soporte. Se revisa parada de curvatura mínima o alternativa; una celda menor no crea observaciones. Micronivelación conserva componente retirada y publica productos corregidos. DWT es opcional, comparado contra original con escala común.
7. **Inversión.** Susceptibilidad o MVI usa todos los puntos originales finitos del canal versionado, sin decimar una grilla implícita. Se declaran elevación, CRS, incertidumbre, campo inductor, malla, celdas activas, límites, profundidad y presupuestos. Si el levantamiento completo excede recursos se detiene o se prepara una entrada separada con justificación explícita; no hay ROI oculta ni promesa regional fuera de memoria. Gravedad/radiometría no heredan este trabajo. Se conservan artefactos e historia completa de parada.
8. **Revisión guiada.** El mensaje final abre visor y Revisar inversión. WRMS, χ mostrado como su cuadrado, incertidumbres, historia de desajuste/regularización, límite de iteraciones y objetivo se revisan separados de recuperación geológica. XY usa elevación absoluta o profundidad desde techo; XZ/YZ y trazas usan distancia/elevación local. Comparación mantiene propiedad, CRS, elevación y colores comunes. Residual es observado menos predicho. Modelo, malla/máscara, viewer_manifest.json, CSV y viewer-sections se conservan juntos y se comprueba reapertura. Ver en 3D abre la escena nativa de QGIS para modelos con CRS proyectado en metros.
9. **Interpretación y entrega.** Euler/Werner/SPI recibe datos soportados, plano de observación declarado y supuestos de modelo/dirección. MIRAGE es opcional e independiente y no prueba origen geológico. Las composiciones añaden banderas QC, vectores o sección con unidades, norte de grilla, atribución, escala e historia. Su exportación contiene documento y manifiesto, sin proyecto de fuentes portables. Se entrega workspace completo, receta fijada, calibraciones aceptadas, modelos, journals, hashes y límites. La suite no es puerta de aceptación geológica.

La ruta BAS es continua para entradas respaldadas por sus metadatos. Una base/calibración/terreno ausente detiene esa operación explícitamente, sin sustituto sintético presentado como campo. Una demostración completa de adquisición requiere esas entradas respaldadas independientemente.

<a id="uav-workflow"></a>

## Rama independiente de adquisición UAV

La rama UAV usa otro workspace y evidencia propia. Un vuelo público ya calibrado, como Kulüke CC0 descrito en el capítulo 05, demuestra procesamiento y no aporta coeficientes verdaderos de interferencia original.

1. Se revisa formato largo (sensor por fila) o Prepare wide sensors, asignando campo escalar, X/Y/Z del cuerpo, tiempo y posiciones reales por sensor. Se preservan IDs léxicos y source_row. Se declaran grupos vuelo/fecha y referencias métricas/verticales comunes; posiciones GNSS idénticas no son separación entre sensores.
2. En UAV sensor compensation se selecciona sensor/fecha/vuelo y maniobra independiente de bajo gradiente. Se aportan campo, vectores de cuerpo, tiempo único normalizado, hueco máximo y referencia/evidencia independiente. Vectores reorientados a Tierra no sustituyen cuerpo; la norma estática no recupera orientación absoluta. Se reserva otra maniobra o pase antes del ajuste.
3. Se revisan rango, condición, valores singulares, excitación, intervalos, coeficientes y residuos reservados. Save scenario conserva exploración; Save accepted model es aceptación revisada aparte. Menor RMS de calibración no basta. Cada sensor/fecha exige modelo propio; ausencia, desajuste o cambio de fuentes detiene ejecución.
4. Apply UAV sensor models en Connected survey job publica canales corregidos y removed desde Core por sensor/fecha/vuelo. Mapas antes/después conservan límites físicos; RMS de calibración y dispersión de levantamiento son métricas distintas. Only this sensor ID permite grillas separadas. Las salidas enlazan pasos magnéticos de base/IGRF/nivelación/grilla/inversión/revisión solo con requisitos propios cumplidos.
5. Synchronized sensor gradient exige pares exactos fecha/tiempo normalizados, separación real no nula y datum común. Guarda (field_B − field_A)/distancia de A a B en nT/m sobre filas A; sin pareja queda null. La diferencia finita con signo no es vector gradiente completo. La entrega conserva modelos, partición independiente, versiones, receta y artefactos de revisión magnéticos.

![Mapa QC UAV](../assets/es/qc_uav.png)

![Resumen QC UAV](../assets/es/qc_uav_summary.png)

---

[Índice](README.md) · [Anterior](26_recursos_desarrollo.md) · [Siguiente](28_evidencia_publicacion.md)


Las grillas nuevas de la cadena usan el nombre del canal o resultado y se agrupan bajo la etiqueta de la receta, o el nombre de la base si no hay etiqueta. Las repeticiones colocan el contador al final de cada nombre completo. Se conservan los nombres y archivos historicos. Las guias ilustradas estan en [el indice de flujos](../../guides/es/README.md), con [cuadernos Core](../../../notebooks/README.es.md) para ejecucion solo Python.


Los grupos de cada ejecución usan la etiqueta de la receta o el nombre de la base. Si el nombre ya existe, el grupo nuevo recibe un sufijo como (2); se conservan los grupos y nombres de capas existentes.
