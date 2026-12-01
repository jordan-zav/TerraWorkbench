# 11. Gravimetría terrestre, redes y modelos 2D

> **En desarrollo** · Herramientas completas. Validación con un levantamiento real en curso.
>
> Las comprobaciones cubren fórmulas analíticas, datos sintéticos, Harmonica, una red gravimétrica publicada y una compilación ya reducida. Queda pendiente validar desde las lecturas de campo hasta la grilla final de anomalía.

[English](../en/11_gravimetria.md) · [Español](../es/11_gravimetria.md) · [Português](../pt/11_gravimetria.md)

## De la lectura instrumental a una anomalía

Una reducción empieza identificando qué contiene la entrada: lectura relativa, gravedad observada calibrada, perturbación, anomalía de aire libre o Bouguer. Las correcciones instrumentales y de movimiento deben resolverse antes de interpretar una anomalía como efecto del subsuelo. No inferir el estado del dato por el nombre de archivo.

normal_gravity_grs80 devuelve gravedad normal sobre el elipsoide GRS80, en mGal, mediante Somigliana. La variante normal_gravity_somigliana admite constantes explícitas; si se cambian, el resultado ya no debe etiquetarse automáticamente GRS80. La elevación del receptor y la del terreno participan en términos distintos.

## Esquema de reducción

Con una convención terrestre habitual, la anomalía simple de Bouguer combina gravedad observada, gravedad normal, término de aire libre y atracción de placa:

    g_B_simple = g_observada − γ + C_aire_libre − C_placa

El término de placa depende de densidad y altura de terreno; el de aire libre, de altura de observación. Mantener explícito el coeficiente de placa, sus unidades y la referencia de altura. land_gravity_reduction solicita estos elementos en su contrato y produce procedencia numérica.

La anomalía completa añade el término de terreno y, según la receta, curvatura u otras reducciones. Comprobar que la atracción o corrección recibida tiene el signo y la definición esperados. Una perturbación de gravedad evaluada con gravedad normal a la altura correspondiente no es idéntica a todas las definiciones de anomalía de aire libre.

## Redes y deriva

adjust_gravity_network estima una red con información de estaciones, instrumentos, tiempos y referencias. Las anclas fijan el datum; si tienen incertidumbre, no tratarlas después como exactas ni olvidar la covarianza común que inducen. Una deriva estimada no corrige automáticamente mareas o cargas no suministradas.

fit_bouguer_density explora densidad bajo una relación estadística declarada. La asociación entre anomalía y topografía puede reflejar estructura geológica además de densidad de reducción. Evaluar rango, residuos y sensibilidad antes de adoptar un valor único para toda el área.

## Marea terrestre y ajuste de red conectado

El paso del gravímetro resta la contribución suministrada o sintetizada en mGal, positiva hacia abajo como la gravedad observada. Longman (1959) calcula la aceleración lunisolar a partir del tiempo de adquisición, latitud y longitud geodésicas y altura de observación sobre el nivel del mar. La implementación aproxima UT1 con UTC y usa un factor gravimétrico constante de 1,16. El modelo cubre la marea de la Tierra sólida. La carga oceánica, el movimiento polar y los efectos atmosféricos requieren términos aparte cuando sean relevantes. [Longman (1959)](https://doi.org/10.1029/JZ064i012p02351).

La comparación horaria a 0°, 30°, 50° y 70° N durante 30 días de enero de 2024 dio una diferencia absoluta máxima de 4,59 µGal y un RMS por sitio de 1,03–1,38 µGal frente a ETERNA PREDICT 3.4 con HW95. Ambas predicciones usaron el mismo factor de 1,16 para la marea lunisolar de la Tierra sólida. Longman es adecuado como opción inicial para la precisión típica de exploración de 10–50 µGal. Si el presupuesto de error de la corrección es de pocos µGal, suministra un canal de marea de un modelo adecuado al sitio e incluye la carga oceánica cuando corresponda. [Wenzel (1996), ETERNA](https://publikationen.bibliothek.kit.edu/188396).

La opción multibase estima la gravedad de estación junto con un intercepto y una deriva lineal por circuito. Selecciona al menos una base absoluta exacta y repite suficientes estaciones en tiempos distintos para determinar la red. Los errores estándar de lectura fijan los pesos de varianza inversa. El residuo es la observación menos la predicción una vez retirada la marea. La marca usa el residuo dividido por su error estándar ajustado por apalancamiento y el error formal por estación supone errores de lectura independientes. Una base exacta tiene error formal cero. La base de levantamiento publica los valores ajustados y todos los diagnósticos por lectura. La receta registra las entradas y los parámetros de corrección. [Ejemplos de gravimetría conectada (en desarrollo)](../../guides/es/gravity_workflow.md).

## Bouguer marina y costera

El modelo costero usa el nivel medio del mar como plano cero y una profundidad de agua d positiva hacia abajo. Para observaciones en la superficie o por encima, el efecto firmado de lámina en el agua es A = −2πG(ρroca − ρagua)d × 10⁵ mGal. La anomalía simple es FAA − A y el reemplazo de agua aporta una corrección positiva. En tierra, A = 2πGρroca h × 10⁵ para la altura de terreno h. Aire libre usa la altura separada del sensor.

El modelo completo usa un MDE orientado al norte, con alturas positivas hacia arriba para terreno y fondo. La roca sobre cero contribuye con densidad ρroca. El fondo sumergido contribuye con un déficit de densidad ρagua − ρroca entre el fondo y cero. Ambos componentes afectan a todas las estaciones, incluidas las de tierra cerca de la costa. Con P como efecto firmado de prismas y T = A − P, la anomalía completa es FAA − A + T − B = FAA − P − B. Bullard B aplica el polinomio terrestre al espesor local y lo escala por la densidad con signo de cada medio. Es una aproximación de curvatura local. Evalúa la sensibilidad a la extensión finita y resolución del MDE.

Usa las densidades iniciales de 2670 kg/m³ para roca y 1030 kg/m³ para agua en modo costero. El plano de referencia representa la superficie del agua. Los lagos elevados requieren un modelo que represente su superficie de agua por separado. Revisa el signo de batimetría, las unidades en metros y la cobertura del fondo sumergido. [Ejemplo conectado de cuenca costera (en desarrollo)](../../guides/es/gravity_workflow.md#bouguer-marina-y-costera).

## Perfiles poligonales

polygon_gravity_2d utiliza cuerpos de sección X/Z positiva hacia arriba, densidad en kg/m³ y extensión infinita normal al perfil. Devuelve componente vertical positiva hacia abajo en mGal. fit_polygon_densities estima propiedades con geometría fijada; no recupera automáticamente vértices o extensión lateral finita.

## Controles de aceptación

Verificar latitud, datum horizontal, altura, escala instrumental, bases repetidas, deriva, término de aire libre, densidad y topografía. Examinar cada corrección por separado. Al entrar a inversión, confirmar si el vector observado está definido hacia arriba o hacia abajo y si expresa contraste respecto a un regional.

Ver [reducciones y convenciones](../../guides/standalone_acquisition.md), [redes y perfiles](../../validation/reports/2d_extensions.md) y [gravedad normal de Boule](https://www.fatiando.org/boule/latest/user_guide/normal_gravity.html). Los valores por defecto de una función no sustituyen los metadatos del levantamiento.

## Implementación relacionada

[gravity_corrections](../../../terraworkbench_core/gravity_corrections.py), [gravity_network](../../../terraworkbench_core/gravity_network.py), [gravity_profiles](../../../terraworkbench_core/gravity_profiles.py)

![Formulario de anomalía de aire libre con los campos de entrada y corrección.](../assets/es/release120-gravity.png)

---

[Índice](README.md) · [Anterior](10_magnetometria.md) · [Siguiente](12_terreno_isostasia.md)
