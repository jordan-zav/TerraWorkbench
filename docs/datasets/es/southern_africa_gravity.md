# Gravimetría terrestre de África austral v1

[English](../en/southern_africa_gravity.md) · [Español](southern_africa_gravity.md) · [Português](../pt/southern_africa_gravity.md)

La compilación de África austral proporciona gravedad absoluta en mGal, longitud y latitud en grados y altura sobre el nivel del mar en metros. El datum horizontal original no está especificado. Para fines didácticos, el ejemplo interpreta las coordenadas como WGS 84 y proyecta explícitamente el recorte de 26–28° E y 27–25° S a EPSG:32735. El recorte contiene 620 puntos. El supuesto de proyección limita la interpretación posicional.

| Registro | Valor |
| --- | --- |
| Cita | Leonardo Uieda (2022). Fatiando a Terra Data: Southern Africa - Ground-based gravity, v1. Compilación a partir de NOAA NCEI. |
| Identificador persistente | [DOI 10.5281/zenodo.5882430](https://doi.org/10.5281/zenodo.5882430) |
| Fuente y licencia | [Publicación y procedencia](https://github.com/fatiando-data/southern-africa-gravity), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) para la compilación redistribuida. Las mediciones originales son de dominio público. |
| Descarga original | [southern-africa-gravity.csv.xz](https://github.com/fatiando-data/southern-africa-gravity/releases/download/v1/southern-africa-gravity.csv.xz) |
| SHA-256 de la descarga | f5f8e5eb6cd97f104fbb739cf389113cbf28ca8ee003043fab720a0fa7262cac |

El flujo de trabajo conectado usa directamente la gravedad absoluta publicada. El archivo carece de hora de adquisición, ocupaciones repetidas de bases y series de marea. El [ejercicio sintético](../../guides/es/gravity_workflow.md) incluye esos campos y un MDE correspondiente. La prueba básica con datos públicos lee el original comprimido, verifica su hash y registra por separado el ejemplo proyectado. El archivo fuente se descarga por separado del complemento.

[English guide](../../guides/en/gravity_workflow.md) · [Guía en español](../../guides/es/gravity_workflow.md) · [Guia em português](../../guides/pt/gravity_workflow.md)
