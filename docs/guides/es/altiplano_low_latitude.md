# Magnetometría aérea andina a baja latitud

[English](../en/altiplano_low_latitude.md) · [Español](altiplano_low_latitude.md) · [Português](../pt/altiplano_low_latitude.md)

Del bloque NOAA NCEI G01285, 0530-004, a una lámina en QGIS. El canal corregido MAG_TOTCOR contiene 132 682 observaciones del 12 y 15 de julio de 1991.

El linaje de este recorrido se exporta desde QGIS con **Exportar diagrama…**. Se muestran los pasos de procesamiento.

![Linaje de Altiplano desde MAG_TOTCOR hasta la grilla, RTE y derivadas](../images/es-lineage-altiplano.svg)

## 1. Preparar e importar

Obtenga el ZIP de la [ficha del levantamiento](../../datasets/es/noaa_bolivian_altiplano.md). Ejecute **python scripts/prepare_altiplano.py --archive bolivian_altiplano.zip --output 0530-004.csv**. En **Bases de levantamientos → Importar texto / Parquet…**, asigne LON a Longitud, LAT a Latitud, LINEID a Línea y DATE a Fecha. Mantenga TIME en HHMMSS con zona sin declarar, ALT_BAROM / ALT_RADAR en m y ambos campos magnéticos en nT.

![Configuración de importación en QGIS](../images/altiplano-es-import.png)

Use **PSAD56 geográficas (EPSG:4248)** con LON y LAT. En **Propiedades del proyecto → SRC**, fije WGS 84 / UTM 19S (EPSG:32719) y seleccione **PSAD56 to WGS 84 (2) + UTM zone 19S**, sin sustitución automática. La operación EPSG:1202 transforma primero a WGS 84 (EPSG:4326). El formulario de grilla hereda la operación del proyecto. El punto de comprobación (−69,34°, −17,27°) da E 463675,82 m, N 8090144,47 m. [Configuración de QGIS](https://docs.qgis.org/3.44/en/docs/user_manual/working_with_projections/working_with_projections.html)

NOAA no declara el datum. Al restar el radar a la altura barométrica y comparar con GLO-30, la dispersión robusta centrada cae de 44,4 m con WGS 84 directo a 30,2 m con PSAD56. El ajuste libre da E −200 m y N −420 m. Por sentido de vuelo, N −480 y −300 m sugieren un posible retardo del radar. La prueba respalda PSAD56 y deja indistinguibles sus operaciones. Se usa EPSG:1202 por su área de uso en Bolivia y exactitud nominal de 19 m.

![Dispersión robusta y desplazamientos del ajuste con radar y GLO-30](../images/altiplano-es-datum.png)

Produced using Copernicus WorldDEM-30 © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved. [Copernicus DEM GLO-30](https://doi.org/10.5270/ESA-c5d3d65)

## 2. Revisar nivel, rumbo y desfase

El FMT describe un residual con IGRF retirado. La diferencia MAG_TOTCOR − MAG_TOTOBS coincide con −F de IGRF-14 más 24 828,25 nT, con RMS de 0,48 nT. En 298 cruces el RMS pasa de 0,32 nT en el observado a 0,20 nT en el corregido. Se conserva el canal entregado sin aplicar nuevas correcciones. [Perfil de comprobación](../images/altiplano-channel.png)

| Comprobación en producción | Resultado |
| --- | --- |
| Salto entre líneas | Desviación estándar de 0,49 nT de las medianas por línea, frente a la interpolación entre sus vecinas |
| Sesgo por sentido | Medianas de +0,02 nT tanto hacia 30° como hacia 210° |
| Desfase longitudinal por sentido | −12,5 ± 14,3 m hacia 30° y +12,5 ± 19,7 m hacia 210°, 31 ternas alternas por sentido |

El paso longitudinal mediano de 24,5 m limita la resolución del diagnóstico.

## 3. Grillar en QGIS y validar

En **Crear grilla del canal** de MAG_TOTCOR, seleccione **Interpolación bidireccional de líneas de vuelo** con **Spline cúbico natural**. Las 86 líneas de producción tienen azimut de grilla 30° y dos separaciones centrales, 504 y 998 m.

| Parámetro | Valor |
| --- | --- |
| SRC y extensión E mín., E máx., N mín., N máx. | EPSG:32719 · 431000, 495250, 8066250, 8114250 m |
| Celda y subdivisiones de trabajo | 125 m y 4, equivalentes a 31,25 m en la interpolación interna |
| Azimut y tendencia durante el grillado | 30°, retirar y reponer tendencia desactivado |
| Enmascarado y huecos máximos | 1100 m hasta el dato, 100 m a lo largo y 2300 m entre líneas |
| Excluir líneas de control | 7010,7020,7030,7040,7050,7060,7070,7080 |

![Formulario con los parámetros de la grilla cúbica](../images/altiplano-es-grid.png)

NoData conserva los huecos sin soporte. Una celda de 125 m no fija la resolución transversal. La tabla compara RMS en nT sobre soporte común, con el límite entre zonas en 700 m. PCHIP usa azimut estimado y una subdivisión.

| Interpolador | Control 500 m | Control 1000 m | Sintético 500 m | Sintético 1000 m |
| --- | ---: | ---: | ---: | ---: |
| Mínima curvatura, tensión 0 | 1,33 | 5,68 | 0,30 | 6,53 |
| PCHIP | 1,22 | 6,02 | 0,55 | 8,20 |
| Cúbico natural | 1,06 | 4,94 | 0,19 | 5,42 |

## 4. Qué permite la separación de líneas

| Zona | Mediana radar | Separación/altura mediana | ≤ 1 | > 2 | Energía de derivada bajo 2 × separación |
| --- | ---: | ---: | ---: | ---: | ---: |
| 500 m · este | 1178 m | 0,43 | 99 % | 0,04 % | 9,8 % |
| 1000 m · oeste | 1006 m | 1,00 | 50 % | 3,6 % | 29,9 % |

Las 132 682 alturas válidas proceden del TXT original. ALT_RADAR está vacío en MAG88T. Se usa el mayor hueco vecino por línea. En el corredor magnético la mediana es 760 m y el 87 % de los puntos occidentales supera 1. La energía longitudinal se compara con la de longitudes menores de 8 km. Su extrapolación transversal supone espectros similares.

[Reid (1980, tabla 2)](https://doi.org/10.1190/1.1441102) propone separaciones de hasta 2 veces la altura sobre las fuentes para campo total y 1 para gradientes. La altura radar mide distancia al terreno y sirve de aproximación para fuentes someras. Prevalece la prueba más restrictiva.

![Razón separación/altura a lo largo de las líneas y corredor magnético recuadrado](../images/altiplano-es-spacing.png)

En la zona de 500 m, un sector del corredor sobre terreno alto (aprox. E 459–464 km, N 8078–8084 km) también supera 1 y coincide con las cuentas restantes. Allí las derivadas, la TGA y el Ángulo Tilt se leen con la misma reserva que al oeste.

Al retirar líneas alternas de la zona de 500 m, cúbico y PCHIP empatan prácticamente. En 85 706 muestras comunes, los RMS de campo para cúbico, PCHIP y mínima curvatura son 4,66, 4,67 y 4,70 nT (≈12 % de la señal). Los errores del gradiente longitudinal son 46,9 %, 45,9 % y 47,5 %.

Al repetir la prueba en la zona de 1000 m, el RMS de la primera derivada frente a la grilla completa cae de 50–51 % sin continuación a 23–24 % con 500 m y 12–13 % con 1000 m. Las continuaciones retienen el 43 % y 25 % del RMS original de la derivada. Se exigió un error de hasta 20 % en ambas particiones y conservar al menos la mitad del RMS original. Ninguna altura cumple ambos criterios. Se omiten las derivadas al oeste y se muestran campo y RTE sin continuación. En el este se muestran también primera derivada vertical, Amplitud del gradiente total (TGA) y Ángulo Tilt enmascarado.

## 5. De dónde salen las cuentas

Cuando la separación es grande respecto del ancho de un rasgo oblicuo, las líneas lo cruzan en puntos aislados. Al grillarlos aparecen cuentas. La mínima curvatura las acentúa y el cúbico las reduce. El empate en la decimación acota la mejora atribuible al interpolador. El sintético sin errores de nivel reproduce las cuentas. La micronivelación y los filtros direccionales no recuperan el detalle entre líneas.

![Primera derivada del sintético arriba y dato real iluminado a 120° abajo, con discrepancias en naranja](../images/altiplano-es-origin.png)

A 30° se distinguen los corredores de anomalías. A 120° destacan los máximos encadenados del centro-sur (E 455–464 km, N 8079–8087 km). En naranja, 3045 celdas superan el RMS de control del cúbico para su zona (1,06 o 4,94 nT) al comparar con mínima curvatura. Se excluyen de la interpretación de detalle.

![Mínima curvatura y cúbico con iluminación a 30° y 120°](../images/altiplano-es-qc.png)

## 6. Calcular y revisar los mapas

En **Flujo de trabajo TerraWorkbench**, bifurque desde MAG_TOTCOR. Use plano (1), relleno reflejado de 75 %, transición de 100 % y restauración desactivada para **RTE** y **primera derivada vertical**. En RTE use campo manual, I −7,96°, D geográfica −2,10° y magnetización inducida. Para la derivada use orden 1 y signo positivo hacia arriba. Al cambiar el margen de 50 % a 75 %, el P95 del cambio interior es 8,94 nT en RTE. La RTP con ganancia 8 cambia 54,72 nT y se descarta para interpretación.

En MAG_TOTCOR, abra **Amplitud del gradiente total, TGA** y **Ángulo Tilt** como ramas independientes. Para ambos, seleccione **Extensión por vecino con transición**, tendencia plana (1), extensión de 75% por lado y transición de 6000 m. Seleccione 4500 m de exclusión de borde para reproducir el interior de los mapas. QGIS conserva las celdas NoData y registra la cobertura. Para Ángulo Tilt use diferencias centrales en X/Y, vertical positiva hacia abajo y Butterworth 0. En este bloque, las derivadas FFT duplican la textura de columnas al oeste (2,9° frente a 1,4°).

![Ángulo Tilt con extensión por vecino, diferencias centrales y exclusión de borde](../images/altiplano-es-tilt-rte-settings.png)

Para reproducir la lámina, conserve solo la zona de líneas a 500 m en TGA, Ángulo Tilt y primera derivada vertical. Puede rasterizar el polígono de esa zona en la malla MAG_TOTCOR y aplicar la máscara en la calculadora ráster. Para la primera derivada, use también la cobertura válida de TGA para reproducir la exclusión de borde. En la revisión de otro levantamiento declare la zona y la cobertura utilizada.

Se enmascara Ángulo Tilt si TGA ≤ 0,00157 nT/m (RMS de cruces de 0,196 nT dividido por 125 m). La escala de ruido carece de significado probabilístico. Persiste textura fina donde el gradiente es débil.

![Campo y RTE en ambas zonas. Primera derivada vertical, TGA y Ángulo Tilt en la zona de 500 m](../images/altiplano-es-filters.png)

En el dipolo inducido a 1 km, el ángulo sobre la fuente es −74,4° en residual y −90,0° en RTE. En el dato real, el signo y el cruce por cero requieren corroboración. [Perfil del dipolo](../images/altiplano-es-dipole.png)

## 7. Exportar la lámina

En **Exportar lámina geofísica**, use residual-interior.tif, banda 1 y el título **Altiplano 0530-004 · Campo residual**. El archivo contiene MAG_TOTCOR sin plano y sin el borde de 4500 m. Se obtiene con **python scripts/capture_altiplano.py --prepare-grid MAG_TOTCOR.tif --rte-grid rte.tif --survey-csv 0530-004.csv --work trabajo --output fft** en Python de QGIS. La lámina usa UTM 19S, norte de grilla y nT.

![Formulario de exportación en QGIS](../images/altiplano-es-export.png)

![Lámina final del campo residual con norte de grilla y escala](../images/altiplano-es-sheet.png)

[Métricas](../images/altiplano-metrics.json) · [Procedencia](../images/altiplano-provenance.json)
