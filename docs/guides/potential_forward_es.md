# Perfiles GRAV–MAG 2D con cuerpos editables

[English](potential_forward_en.md) · [Português](potential_forward_pt.md)

## Alcance e hipótesis

Construye una sección de cuerpos poligonales y compara sus respuestas de gravedad y magnetismo con observaciones del perfil. Es modelado directo, sin interpretación automática ni inversión. Cada cuerpo tiene contrastes uniformes de densidad y susceptibilidad y extensión infinita perpendicular a la sección. Los contrastes de cuerpos superpuestos se suman. No incluye remanencia, desmagnetización, extensión lateral finita ni corrección topográfica.

## Acceso y edición

En QGIS: Ráster → TerraWorkbench → Modelo de perfil GRAV–MAG 2D. En Desktop: Levantamiento → Modelo de perfil GRAV–MAG 2D. Ambos reutilizan el mismo editor público y el Core independiente. El panel de Perfiles también tiene un botón GRAV–MAG 2D: seleccione una línea y asigne explícitamente los canales y sus unidades y datum vertical. El perfil debe aproximar una sección recta. La distancia es acumulada; ajuste el azimut para que coincida con su sentido positivo.

La asignación admite unidades declaradas m, mGal y nT. Seleccione por separado elevación de receptores, topografía opcional, anomalía de gravedad y anomalía magnética. Plano z=0 es una opción explícita. Las observaciones magnéticas deben ser anomalías respecto a un fondo apropiado: importar campo total crudo no elimina el campo principal.

Seleccione un cuerpo en la tabla superior. Edite su densidad en kg/m³ y susceptibilidad SI. Modifique los vértices x/z en la tabla inferior y añada o quite filas y cuerpos. La vista se actualiza tras 250 ms. Se rechazan cruces, contactos de aristas no adyacentes, vértices repetidos, área cero, solapes de aristas adyacentes y receptores dentro o sobre los cuerpos. Una edición inválida retira la vista y desactiva la exportación; corrija las celdas para continuar. Se admiten cuerpos cóncavos y ambos sentidos de recorrido.

## Ejes, campo y unidades

- x sigue el azimut del perfil, horario desde el norte verdadero; z apunta arriba. Las coordenadas son metros cartesianos locales con una referencia vertical común explícita. No se infiere transformación de CRS ni de datum.
- El contraste de densidad se expresa en kg/m³. La gravedad es positiva hacia abajo en mGal.
- D es declinación positiva al este, en grados; I es inclinación positiva hacia abajo entre −90° y +90°. B₀ es la magnitud positiva del campo en nT.
- La magnetización inducida sigue al campo: M = Δχ B₀ / μ₀. Con azimut A, la dirección proyectada en la sección es f = [cos(I) cos(D−A), −sin(I)]. La componente de rumbo no produce anomalía externa en una extrusión uniforme infinita.
- La anomalía magnética es la aproximación lineal f·B en nT, positiva en el sentido del campo principal. No es la diferencia exacta entre módulos vectoriales. Use contrastes y anomalías suficientemente pequeños; se omite la desmagnetización.

El operador integra en el área el núcleo dipolar de línea infinita Δχ B₀/(2π) × [2 rrᵀ/r⁴ − identidad/r²] y proyecta con f a ambos lados. El código productivo evalúa integrales exactas de logaritmo y ángulo por arista. Gravedad reutiliza polygon_gravity_2d. Una cuadratura adaptativa independiente sobre el área y un cilindro infinito analítico verifican escala, signos y orientación. Esto valida respuestas de cuerpos ideales, sin demostrar unicidad geológica.

## Importación y ejecución repetible

El CSV requiere columnas x_m y z_up_m. Puede incluir observed_gravity_mgal y observed_magnetic_nt, finitas y alineadas. No se interpolan ausentes ni se infieren coordenadas. La receta admite topography_xz_m como contexto visual. Las elevaciones de receptores intervienen en ambos operadores; la topografía no añade una corrección automática. Represente el relieve mediante cuerpos cuando corresponda.

Cada método tiene eje vertical y unidad propios: predicho azul, observado ámbar y residuo observado menos predicho rosa. La sección tiene escala métrica igual; los puntos ámbar son receptores y la traza verde es topografía.

Exportar ejecución exige un directorio nuevo. Produce recipe.json, bodies.json, curves.csv y provenance.json con hashes de parámetros y fuentes Core. Rechaza destinos existentes. Abra recipe.json para repetir. Equivalente sin interfaz:

~~~python
import json
from terraworkbench_core.api import forward_profile, export_forward_profile
recipe = json.load(open("recipe.json", encoding="utf-8"))
result = forward_profile(recipe)
export_forward_profile(recipe, "nueva-ejecucion")
~~~

Para CLI, guarde un archivo de parámetros con una clave recipe cuyo valor sea la receta completa y ejecute:

~~~text
mkdir results
terraworkbench run parameters.json --operation potential.profile_forward --output results
~~~

## Recorrido: editar un cuerpo y repetir la ejecución

1. En el editor, pulsa **Abrir receta** y selecciona [walkthrough-profile.json](assets/potential_structure/walkthrough-profile.json). El perfil sintético tiene 101 receptores con alturas variables. Las observaciones se generaron con desplazamientos fijos de +0,05 mGal y −2 nT respecto de las predicciones iniciales. Observa los residuos rosados pequeños y la superposición de las curvas azul y ámbar.

   ![Desktop antes de editar el cuerpo sintético](images/potential-forward-desktop-es.png)

2. En la tabla de cuerpos, cambia Δρ de 500 a 1000 kg/m³ y Δχ de 0.02 a 0.04 SI. Conserva los vértices, el campo magnético, las alturas de receptor y las observaciones de la receta. Cuando se actualice la vista previa, cada predicción azul será el doble de su valor inicial en cada receptor. Los residuos rosados cambian. Los ejes verticales se reescalan entre vistas. Compara valores en la misma x con las curvas exportadas.

   ![Desktop después de editar densidad y susceptibilidad en el mismo perfil](assets/potential_structure/walkthrough-forward-edited-es.png)

3. Pulsa **Exportar ejecución**, escribe el nombre de un directorio nuevo y confirma. Abre su recipe.json con **Abrir receta** en un editor nuevo. Comprueba que se recuperen los dos contrastes editados y las dos predicciones con las mismas observaciones. En curves.csv, compara las columnas observadas con las de otra exportación de la receta inicial. Compara las columnas predichas antes y después, y verifica que la diferencia de observado menos predicho dé el residuo.

## Validación y límites

La captura es sintética, con alturas variables de receptores, topografía y desfases observados conocidos. Se reproduce con scripts/check_potential_forward_ui.py, argumento desktop o qgis y directorio nuevo, con QT_QPA_PLATFORM=offscreen. Pruebas: tests/test_potential_forward.py y tests/test_2d_expansion.py. Límites: 128 cuerpos, 1024 vértices por cuerpo y dos millones de interacciones receptor-arista para magnetismo. La evaluación de vista es síncrona dentro de ese presupuesto. No se afirma revisión manual de escritorio.

Esta feature no habilita gradiometría medida. El [inventario de evidencia](../validation/measured_gradiometry_inventory.md) identifica catálogos públicos, pero los metadatos y muestras accesibles no permitieron establecer durante esta tarea un contrato completo y reproducible de componentes medidas. Las derivadas de grillas no se anuncian como tensores medidos.
