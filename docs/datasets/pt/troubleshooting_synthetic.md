# Dados sintéticos para Solução de problemas

[English](../en/troubleshooting_synthetic.md) · [Español](../es/troubleshooting_synthetic.md) · [Português](../pt/troubleshooting_synthetic.md)

## Citação sugerida

TerraWorkbench, Dados sintéticos do guia Solução de problemas.

## Fonte e URL

Geração local reproduzível. O gerador versionado é a fonte dos dados e o link relativo abre o código a partir do guia.

Execute a partir da raiz do repositório com o Python do QGIS 3.44.12. Use um diretório novo para a saída e outro isolado para ppigrf, Harmonica e as dependências de inversão. O registro identifica as versões utilizadas.

<code>python-qgis-ltr.bat scripts/build_troubleshooting_evidence.py --output OUTPUT --packages PACKAGES</code>

[Gerador](../../../scripts/build_troubleshooting_evidence.py)

## Licença

Os dados criados para esses ensaios são dedicados a CC0 1.0 Universal. Os coeficientes do IGRF são lidos do ppigrf e não são redistribuídos com o conjunto.

[CC0 1.0 Universal](https://creativecommons.org/publicdomain/zero/1.0/)

## SRC e datum

O controle de coordenadas e a grade sintética usam WGS 84 / UTM 18S (EPSG:32718). Para reproduzir o deslocamento, o gerador produz coordenadas PSAD56 / UTM 18S (EPSG:24878) e testa rótulos errados WGS 84 / UTM 18S e 19S (EPSG:32719). O IGRF usa longitude e latitude geodésicas WGS 84, com altura elipsoidal em km. Os outros perfis usam metros locais. O ensaio vertical usa uma ondulação constante criada como dado sintético, sem aplicar um geoide real.

## SHA-256

O CSV de entrada é gerado em UTF-8 com finais LF. O registro inclui o SHA-256 das imagens e do gerador normalizado para LF.

- synthetic-troubleshooting.csv · 2bf7d02cef14a4eb9a0b0bf08ff4aed8290a2c316a1860937d0ba625369e1105
- build_troubleshooting_evidence.py · d15d4b31c8e9ea2032bbc362037e31db477ab948fd935fc8b370263d09593a59
- [Registro de execução e SHA-256](../../guides/images/troubleshooting/troubleshooting-provenance.json)
