# Flujos de trabajo del núcleo

En QGIS, se abre **Ráster → TerraWorkbench → TerraWorkbench — Procesos geofísicos… → Ejecutar flujo guardado… → Editor de grafos**. En TerraWorkbench Desktop, la ruta es **Levantamiento → Grafo de procesos Core…**. La interfaz está disponible en español, inglés y portugués.

1. Se añaden operaciones del catálogo o se carga una receta JSON existente. Para reutilizar un resultado, se configuran los parámetros y se conecta un puerto de salida con uno de entrada. También se puede conectar una matriz de entrada NPZ.
2. Se valida el grafo acíclico dirigido (DAG) y se guarda la receta JSON. Se selecciona una carpeta de salida existente y se inicia la ejecución en segundo plano con cancelación cooperativa.
3. Los pulsos indican las conexiones que alimentan el paso activo. El lienzo adapta la cadencia de los pulsos, la disposición de los nodos y la ampliación a la frecuencia de pantalla. Al seleccionar un paso completado se pueden consultar sus salidas, incluidas las dimensiones, el tipo y el rango de las matrices disponibles.

Los dos editores incluyen tres recetas sintéticas que funcionan sin un archivo
de entrada adicional. Los parámetros sirven para reproducir los ejemplos.

- [Capa gravimétrica](../../../sample_data/workflows/gravity_layer.json) calcula la
  respuesta de una capa y recupera su densidad.
- [Perfil magnético](../../../sample_data/workflows/magnetic_profile_chain.json)
  encadena operaciones de perfil.
- [Variograma y kriging](../../../sample_data/workflows/variogram_kriging_chain.json)
  usa un ajuste de variograma para interpolar observaciones sintéticas.

## Entrada por Python

    from terraworkbench_core.operation_workflows import run_core_workflow
    from terraworkbench_core.operation_jobs import load_core_job
    result = run_core_workflow(recipe_json, output_folder, input_npz=input_file)
    recovered = load_core_job(result["folder"] + "/recover")

La entrada JSON tiene solamente steps. Cada paso tiene id, operation y parameters.
Los nombres de operación son los identificadores estables del catálogo y no se
traducen al guardar. Los identificadores de paso son únicos y no son rutas.

Una referencia a una matriz externa es un objeto con la clave $array y el nombre
de una matriz NPZ. Una referencia a un resultado anterior usa $result y una
lista: primero el identificador del paso, después las claves o índices explícitos.
Por ejemplo, values puede tomar {"$result": ["response", "predicted"]}.
La referencia empieza en el resultado científico, sin el envoltorio de procedencia.
No se aceptan referencias hacia pasos futuros, atributos, código ni importaciones.
Se copian las matrices al entregarlas al siguiente paso para evitar que un
kernel modifique resultados previos en memoria.

## Resultados y fallos

Cada paso conserva arrays.npz y manifest.json, compatibles con load_core_job:
parámetros, hashes de datos y código, versiones, estado, unidades cuando el
kernel las declara y descriptores tipados. workflow.json conserva la receta,
el orden de pasos, hashes de sus manifiestos y el hash del archivo de entrada.
Los resultados intermedios se mantienen; no se eliminan ni se sobrescriben datos.

Solo al completar todos los pasos se publica la carpeta final. Un fallo,
cancelación o cálculo sin convergencia detiene la cadena y deja una carpeta
con terminación .partial que conserva los resultados parciales para su revisión.
Los hashes verifican contenido; carecen de valor como firma digital o certificación física.

## Límites de ejecución

Hasta 16 pasos, receta de 1 MiB y NPZ con los límites del ejecutor de tareas:
256 MiB de matrices de entrada y 128 MiB acumulados de matrices de resultados.
Las matrices retenidas, copias de parámetros y memoria interna del solver
pueden consumir más RAM. No es un ejecutor regional distribuido ni un límite
de memoria del proceso. Para bases grandes, se usa el motor de canales por bloques.

Los parámetros científicos, conversiones de unidades, ejes, CRS, tratamiento
de huecos y regularización siguen siendo explícitos. Encadenar procesos no
valida esos supuestos. El ejecutor no instala bibliotecas ni requiere REST.

Las pruebas cubren cadena numérica y recarga tipada, referencias inválidas,
preservación del archivo de entrada, límites, cancelación y detención
por falta de convergencia. La GUI ejecuta una cadena real en los tres idiomas.
