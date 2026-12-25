# Datos sintéticos para Solución de problemas

[English](../en/troubleshooting_synthetic.md) · [Español](../es/troubleshooting_synthetic.md) · [Português](../pt/troubleshooting_synthetic.md)

## Cita sugerida

TerraWorkbench, Datos sintéticos de la guía Solución de problemas.

## Fuente y URL

Generación local reproducible. El generador versionado es la fuente de los datos y su enlace relativo permite acceder al código desde la guía.

Ejecuta desde la raíz del repositorio con el Python de QGIS 3.44.12. Usa un directorio nuevo para la salida y un directorio aislado para ppigrf, Harmonica y las dependencias de inversión. El registro identifica las versiones utilizadas.

<code>python-qgis-ltr.bat scripts/build_troubleshooting_evidence.py --output OUTPUT --packages PACKAGES</code>

[Generador](../../../scripts/build_troubleshooting_evidence.py)

## Licencia

Los datos creados para estos ensayos se dedican a CC0 1.0 Universal. Los coeficientes IGRF se leen de ppigrf y no se redistribuyen como parte del conjunto.

[CC0 1.0 Universal](https://creativecommons.org/publicdomain/zero/1.0/)

## SRC y datum

El control de coordenadas y la grilla sintética usan WGS 84 / UTM 18S (EPSG:32718). Para provocar el desplazamiento se generan coordenadas PSAD56 / UTM 18S (EPSG:24878) y se ensayan etiquetas erradas WGS 84 / UTM 18S y 19S (EPSG:32719). El IGRF usa longitud y latitud geodésicas WGS 84, con altura elipsoidal en km. Los demás perfiles usan metros locales. El ensayo vertical usa una ondulación constante inventada como dato sintético, sin aplicar un geoide real.

## SHA-256

El CSV de entrada se genera en UTF-8 con finales LF. El registro incluye el SHA-256 de las imágenes y del generador normalizado a LF.

- synthetic-troubleshooting.csv · 2bf7d02cef14a4eb9a0b0bf08ff4aed8290a2c316a1860937d0ba625369e1105
- build_troubleshooting_evidence.py · d15d4b31c8e9ea2032bbc362037e31db477ab948fd935fc8b370263d09593a59
- [Registro de ejecución y SHA-256](../../guides/images/troubleshooting/troubleshooting-provenance.json)
