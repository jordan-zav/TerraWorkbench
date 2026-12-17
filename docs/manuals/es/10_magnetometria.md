# 10. Magnetometría, campo principal y fuentes compactas

[English](../en/10_magnetometry.md) · [Español](../es/10_magnetometria.md) · [Português](../pt/10_magnetometria.md)

## Identificar la magnitud de entrada

Campo total, anomalía residual al IGRF y diferencia entre sensores no son intercambiables. Si la entrada ya es una anomalía, restar de nuevo el campo principal introduce un error de magnitud. Registrar también estación base, fecha y correcciones previas. Un nombre comercial o histórico del canal no describe necesariamente su contenido actual.

igrf_field calcula componentes Este, Norte y Arriba, campo total y elementos angulares mediante ppigrf. Las entradas son longitud, latitud geodética, altura en kilómetros y fecha válida para los coeficientes instalados. El Core registra archivo, hash y rango de épocas. No reproyecta coordenadas ni convierte datum vertical automáticamente. [IGRF es un modelo del campo principal](https://www.ncei.noaa.gov/products/international-geomagnetic-reference-field), no una descripción de anomalías locales.

## RTP, RTE y componentes

Por defecto, RTP conserva la media de entrada sobre las celdas válidas. Se puede elegir una salida de media cero. En la cadena magnética, la elección afecta a la grilla RTP publicada; las derivadas y los demás productos siguen usando la misma superficie de cálculo.

La reducción al polo o ecuador transforma una anomalía bajo hipótesis sobre dirección de campo y magnetización. En presencia de remanencia, una dirección inducida puede ser insuficiente. Cerca de condiciones que producen denominadores pequeños se necesita estabilización; un mapa simétrico no certifica que la transformación sea físicamente correcta.

magnetic_components ofrece transformación entre componentes y reconstrucción de TMI desde gradientes, con direcciones explícitas. La recuperación de modos débiles y del nivel medio necesita las restricciones del método; no asumir que integrar gradientes proporciona un datum absoluto medido. Documentar unidades de gradiente y cualquier componente no observable.

## Productos de realce

| Producto | Qué destaca | Limitación |
| --- | --- | --- |
| Derivadas horizontales y THDR | Variación lateral | Sensibilidad a ruido y orientación |
| Derivada vertical | Contenido de onda corta | Amplifica errores de alta frecuencia |
| Amplitud del gradiente total | Combinación de gradientes | No es susceptibilidad |
| Ángulo Tilt, theta y TDX | Contrastes y relaciones de gradientes | Inestabilidad donde denominadores son pequeños |
| Pseudogravedad | Transformación bajo modelo de fuente | Requiere hipótesis físicas; no medición gravimétrica |

Las unidades y el restablecimiento de tendencia dependen del producto. Conservar grilla corregida sin realces como referencia para modelado cuantitativo.

## RTP + Ángulo Tilt con contexto del levantamiento

En la pila de filtros se selecciona una grilla magnética residual proyectada y se abre **RTP + Ángulo Tilt**. Se fija la extensión final dentro de la grilla. Se usan hasta 10 km de datos disponibles alrededor de la extensión antes de recortar ambos GeoTIFF. Una extensión vacía procesa toda la entrada. En modo IGRF automático se usa una fecha válida del levantamiento en metadatos o se introduce explícitamente.

El Ángulo Tilt se expresa en grados, positivo hacia abajo. Se usa FFT por defecto. **Diferencias centrales** cambia solo las derivadas X/Y. La derivada vertical sigue usando FFT. El filtro Butterworth opcional de segundo orden solo afecta al Ángulo Tilt. Un corte de cero lo desactiva.

Si el Ángulo Tilt muestra textura fina, empiece con un corte de dos veces el espaciado entre líneas. A esa longitud de onda el filtro conserva el 71 % de la amplitud, y el 97 % al doble del corte. Un corte más largo limpia más el mapa y borra detalle que los vuelos sí resuelven. Para usar el mismo corte en la TGA y la primera derivada vertical, añada antes de cada una **Butterworth de paso bajo** de orden 2, y conserve la grilla y el RTP sin filtrar.

![Formulario RTP + Ángulo Tilt con extensión final dentro del RMI de Kemess, diferencias centrales y Butterworth desactivado.](../assets/es/release120-rtp-tilt.png)

En el filtro **Ángulo Tilt** independiente se selecciona la convención de signo vertical de la grilla de referencia. La convención histórica es positiva hacia arriba. La opción positiva hacia abajo sigue la convención de la grilla Ángulo Tilt publicada en Search Phase III.

![Formulario de Ángulo Tilt independiente con el signo positivo hacia abajo seleccionado.](../assets/es/release120-tilt.png)

## Dipolos y objetos compactos

magnetic_dipole_field y fit_magnetic_dipoles permiten forward y ajuste local de fuentes con posiciones y momentos. Requieren geometría, rango inicial, límites y suficientes observaciones. Un dipolo ajustado no clasifica UXO ni establece por sí solo peligrosidad, material o edad. La aproximación dipolar debe comprobarse frente al tamaño del objeto y distancia del sensor.

Ver [componentes magnéticas](../../reference/methods/magnetic_component_api.md), [fuentes compactas](../../reference/methods/compact_magnetics.md) y [contratos de adquisición](../../guides/technical/standalone_acquisition.md).

RTP y RTE son transformaciones del campo magnético. La pseudogravedad magnética aplica integración vertical escalada a una anomalía reducida a la vertical, por ejemplo después de RTP. La RTE deja direcciones horizontales. Informe la pseudogravedad en unidades interpretativas de escala salvo que exista calibración independiente en unidades de gravedad.

DX, DY, 1VD, 2VD, THDR y TGA se aplican a cualquier campo potencial. Ángulo Tilt usa por defecto las derivadas X/Y históricas de Harmonica, FFT para Z, signo positivo hacia arriba y Butterworth desactivado. Para X/Y también admite FFT o diferencias centrales. Los pasos guardados con grav_tilt se ejecutan con sus parámetros originales positivos hacia arriba. Genere TGA, THDR y Ángulo Tilt en paralelo con el mismo campo o resultado de RTP. Aplicar un segundo TGA deriva la amplitud y amplifica el ruido.

## Implementación relacionada

[geomagnetism](../../../terraworkbench_core/geomagnetism.py), [magnetic_components](../../../terraworkbench_core/magnetic_components.py), [magnetic_pipeline](../../../terraworkbench_core/magnetic_pipeline.py), [magnetic_products](../../../terraworkbench_core/magnetic_products.py), [compact_magnetics](../../../terraworkbench_core/compact_magnetics.py)

![Ángulo Tilt de Kemess positivo hacia abajo, con diferencias centrales en X/Y y corte Butterworth de 500 m, en QGIS.](../../guides/images/kemess-visual-es-08-tilt-result.png)

---

[Índice](README.md) · [Anterior](09_fft_espectros.md) · [Siguiente](11_gravimetria.md)

## Susceptibilidad magnética aparente (SI)

Modelo de capa inducida finita: chi(k)=2 exp(k h) T_RTP(k)/[F (1-exp(-k t))], k en rad/m, F en nT, t=1 m por defecto. Para RTP usa inclinación 90 y declinación 0; para TMI indica ángulos desde norte de cuadrícula para RTP interna. Salida SI de contraste con media cero. Úsalo para una capa plana conocida; remanencia, espesor incierto e inclinaciones bajas sesgan el resultado. Las ganancias RTP y descendente se limitan por separado. Blakely (1995), Potential Theory in Gravity and Magnetic Applications.

## Decorrugación (bandas de líneas de vuelo)

H=1-B_HP(k) C(delta), con C=cos(pi delta/(2 w))^2 dentro del semiancho angular w alrededor de la normal al vuelo y cero fuera. Azimut horario desde norte de cuadrícula. Suprime bandas de adquisición de longitud de onda corta paralelas al vuelo. Revisa la componente retirada: también puede eliminar rasgos geológicos paralelos.

## Filtro adaptado (capa somera / profunda)

P_j=A_j exp(-2 k h_j); H_j=P_j/(P_somera+P_profunda). Ajusta potencias positivas al espectro radial. Profundidades cero solicitan ajustes lineales del logaritmo de potencia en los tercios alto y bajo; revisa estas profundidades estadísticas antes de interpretar. Separa regional y residual de conjuntos independientes. El solapamiento espectral y la geología correlacionada impiden separación exacta. Spector y Grant (1970), doi:10.1190/1.1440092; Syberg (1972), doi:10.1111/j.1365-2478.1972.tb00619.x.

La amplitud del gradiente total (TGA) es sqrt(DX² + DY² + DZ²), la norma del vector gradiente. El ángulo Tilt es atan2(DZ, THDR), un ángulo expresado en grados. Otros programas nombran estos productos señal analítica (AS, ASIG) y derivada tilt (TDR). Esos nombres funcionan como términos de búsqueda en el catálogo. El nombre TGA sigue a Li (2006); la formulación parte de Nabighian (1972) y Roest et al. (1992). Persisten el ruido de derivadas y los efectos de magnetización 3D. Las recetas guardadas siguen funcionando con sus identificadores anteriores.

### Preparación FFT del Ángulo Tilt y TGA

En la Pila de filtros, elija **Histórica** para repetir las recetas anteriores. **Extensión reflejada** permite fijar la tendencia (−1 ninguna, 0 media, 1 plano), el porcentaje de extensión por lado y la transición del margen. **Extensión por vecino con transición** aplica un coseno al cuadrado en función de la distancia a los datos válidos. La salida recupera la malla y el NoData originales. La exclusión de borde opcional aplica NoData a las celdas dentro de la distancia indicada y se informa la cobertura. La tendencia retirada no se suma a productos de derivadas. En Desktop, use preparation con historical, reflect o nearest. En CLI use terraworkbench run RECIPE.json --operation potential.prepared_gradient --output RESULTADO, con los parámetros de la [referencia API](../../reference/api/en.md).
