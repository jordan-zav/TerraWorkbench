# 9. FFT, continuación, derivadas y análisis espectral

[English](../en/09_fft_spectra.md) · [Español](../es/09_fft_espectros.md) · [Português](../pt/09_fft_espectros.md)

## Muestreo y preparación

La FFT 2D requiere un raster regular y unidades horizontales coherentes. frequency_grid devuelve números de onda angulares kx, ky y su módulo, en radianes por unidad de longitud. No introducir ciclos por metro donde se esperan radianes por metro. La frecuencia de Nyquist es 1/(2Δx) en ciclos por longitud; el tamaño de celda limita la representación de ondas cortas.

prepare_fft_grid puede quitar media o plano, reflejar bordes, aplicar taper fuera del área original y tratar huecos según una política explícita. Su estado se entrega a finish_fft_grid para recortar, recuperar máscara y, si corresponde, restaurar tendencia. Un relleno nearest facilita el cálculo espectral, pero no convierte huecos en mediciones.

## Operadores elementales

### Vista previa en vivo y colores

La ventana de entrada se reutiliza al editar parámetros. Cambiar la extensión, la banda, la fuente o la fecha de modificación del archivo invalida esa caché de una sola ventana.

Activa Vista previa en vivo en el Flujo de trabajo TerraWorkbench. Los cambios y la navegación esperan 300 ms; un único hilo cancela solicitudes obsoletas y publica solo el resultado vigente. Una capa temporal Vista previa representa la pila hasta el filtro seleccionado. F6 alterna antes/después. Desactivar la casilla o cerrar el panel retira la capa. Aplicar ejecuta toda la pila a resolución nativa con procedencia.

La lectura cubre la extensión visible con un margen de observaciones del 50% por lado, recortado a la fuente, a resolución de pantalla (máximo 512 muestras por lado visible). Los filtros FFT conservan su reflexión y taper; otras pilas reciben un margen adicional reflejado con taper. Las longitudes regionales, los cortes bruscos y una RTP inestable pueden depender de observaciones externas a la ventana. Compara el resultado nativo antes de interpretar.

Ajustar colores (GeoRamp) abre paletas científicas e histogramas interactivos para la vista previa o la entrada. Los productos magnéticos usan classic_geophysics; derivadas con signo y Ángulo Tilt usan blue_white_red con límites simétricos respecto de cero. Instalar GeoRamp abre su ficha en el gestor cuando falta. GeoRamp es opcional y se instala por separado; las rampas geofísicas integradas funcionan sin él.

    Continuación ascendente: H(k,h) = exp(−k h), h > 0
    Derivada en X: Hx = i kx
    Derivada en Y: Hy = i ky

La derivada vertical necesita la convención vertical de la API. No trasladar el signo de z positivo hacia abajo a una malla positiva hacia arriba por simple semejanza de nombres. Las derivadas amplifican altas frecuencias y deben evaluarse junto al ruido.

![Ejemplo sintético de continuación](../assets/es/continuacion.png)

Figura 3. Demostración con una señal artificial periódica de dos longitudes de onda. Los puntos son la transferencia calculada con las funciones del Core; las curvas no representan un survey ni una comparación entre motores.

## Selección de transferencia

El grupo de la pila indica el propósito. El dominio de la ayuda indica cómo se calcula. Los filtros de longitud de onda incluyen pasa altos gaussiano, Butterworth, transiciones de coseno y filtros ideales de banda. Los cosenos direccionales y la supresión de estrías también operan por Fourier. La continuación FFT transfiere de un plano a otro y la de fuentes equivalentes ajusta un modelo físico. La separación regional–residual incluye el regional gaussiano, el campo menos su continuación ascendente y el filtro adaptado.

UC — Continuación ascendente empieza con altura 100. Regional — Pasa bajos gaussiano empieza con longitud de onda 1000. Residual — Campo menos continuación ascendente empieza con altura 500. Los tres parámetros son editables y usan unidades del SRC. Los IDs MAG/GRAV guardados en Processing conservan sus valores históricos si se omite el parámetro: 500 para la continuación y 5000 para el regional GRAV. Prevalece cualquier valor guardado explícitamente.

Los accesos MAG y GRAV para DX/DY usan diferencias finitas. Las opciones FFT usan i kx o i ky para la primera derivada. La 1VD positiva hacia arriba usa −k y la integración vertical usa +1/k para una derivada positiva hacia abajo. Respete la convención de signo y exprese las unidades de derivada como U/Lⁿ, con U la unidad del campo, L la unidad horizontal del SRC y n el orden de derivación.

Butterworth permite transiciones graduales; filtros ideales producen transiciones abruptas y pueden introducir oscilaciones. Los filtros direccionales requieren azimut y ancho angular. El notch puede retirar interferencia y señal a la vez. Una transferencia radial tabulada necesita números de onda crecientes desde cero y un presupuesto explícito de ganancia; retiene la última ganancia por encima del último nudo tabulado.

La continuación descendente utiliza una ganancia creciente de ondas cortas y es inestable sin regularización. El estabilizador y el máximo de ganancia son parte del método. La integración tiene singularidad en frecuencia nula o sobre ejes; registrar qué modos se anulan o estabilizan. No restaurar una tendencia después de una derivada o un pasa-altas solo porque el helper lo permita.

## Espectros e interpretación

radial_power_spectrum y spectral_analysis ofrecen PSD, agrupación y ajustes de profundidad. Revisar detrend, normalización, anillos o sectores, rango de k y número de muestras en cada bin. Una pendiente espectral depende del modelo de fuentes y del intervalo ajustado: el error de regresión no equivale a incertidumbre geológica de profundidad.

matched_layer_filters, Wiener y coherencia/admitancia utilizan modelos, ruido o capas prescritas. No deducen por sí solos la geometría correcta. Las herramientas de preparación histórica identificadas en la referencia mantienen compatibilidad de recetas; sus nombres no prueban equivalencia con otros programas.

Ver [análisis espectral y alcance](../../reference/methods/core_implementation_scope.md), [filtros radiales](../../reference/methods/magnetic_component_api.md) y el [manual práctico](../../handbook/es/handbook.md).

## Implementación relacionada

[spectral](../../../terraworkbench_core/spectral.py), [spectral_analysis](../../../terraworkbench_core/spectral_analysis.py), [radial_filters](../../../terraworkbench_core/radial_filters.py), [filter_recipes](../../../terraworkbench_core/filter_recipes.py), [classic_style](../../../terraworkbench_core/classic_style.py)

## Contrato operativo 1.2.0

La operación directional_dwt usa el extra wavelets (PyWavelets). Se registran familia, niveles, dirección en ejes de grilla, fuerza y máscara. Se inspeccionan resultado y señal retirada con el mismo rango físico de colores. Este filtro discreto difiere de las wavelets gaussianas derivativas de MIRAGE. La atenuación direccional puede retirar anomalías geológicas reales; se comparan parámetros y originales.

![Formulario DWT direccional](../assets/es/dwt.png)

---

[Índice](README.md) · [Anterior](08_filtros_espaciales.md) · [Siguiente](10_magnetometria.md)
