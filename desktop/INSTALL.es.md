# Instalación de Desktop

[English](INSTALL.md) · [Español](INSTALL.es.md) · [Português](INSTALL.pt.md) · [Índice Desktop](README.md)

Esta compilación local de desarrollo requiere Python >=3.10 y funciona sin QGIS.
Usa Python >=3.11 para inversión y lineamientos opcionales.
Instala ambos wheels 1.4.0 construidos desde la misma revisión.
Por ahora usa los archivos locales de tu compilación o entrega de pruebas.

Desde la raíz del repositorio:

~~~sh
python -m pip install build
python -m build --wheel --outdir local-dist .
python -m build --outdir local-dist desktop
python -m venv desktop-env
~~~

Activa desktop-env (PowerShell: .\desktop-env\Scripts\Activate.ps1; POSIX:
source desktop-env/bin/activate) e instala los wheels locales:

~~~sh
python -m pip install --find-links local-dist terraworkbench==1.4.0 "terraworkbench-desktop[io]==1.4.0"
python -m pip check
terraworkbench-desktop --check
tw-desktop --version
terraworkbench-desktop --lang es --theme dark
~~~

La entrega supervisada incluye ambos wheels verificados. Pasa la ruta del wheel
Core explícitamente a pip si existe otra fuente del mismo número. Para reemplazar
otra compilación local de igual versión usa --force-reinstall. Estos comandos no
anuncian una publicación en PyPI.

| Extra | Función |
| --- | --- |
| Base | Interfaz Qt, NumPy, SciPy, scikit-image y Core; pueden faltar motores opcionales |
| io | Rasterio, PyArrow, PyProj y Shapely para rásteres y espacios de levantamientos |
| physics | Extras Core de almacenamiento, tablas, coordenadas, mapas, Harmonica, geomagnetismo, inversión, lineamientos y exportación |
| 3d | PyVista y PyVistaQt |
| all | io, physics y 3d; no solicita el extra GDAL nativo |

Añade capacidades con el extra correspondiente y el mismo directorio de wheels,
por ejemplo terraworkbench-desktop[all]==1.4.0. --check comprueba si se encuentran
los módulos; no ejecuta los motores científicos. Ambos comandos y python -m
terraworkbench_desktop admiten --help, --version, --check, --lang en/es/pt,
--theme dark/light, --workspace RUTA y --raster RUTA.

Ayuda abre el manual práctico incluido, con búsqueda y selección EN/ES/PT.
Ayuda y Datos CC0 → Cargar datos de ejemplo incluidos importa los CSV sintéticos CC0 incluidos en un espacio
escribible y muestra sus rásteres. Instala io para esta acción y elige un espacio
nuevo para una ejecución independiente. No hace falta conservar el checkout.
La función terraworkbench_desktop.resources.repository_file localiza los recursos
instalados, por ejemplo docs/handbook/es/handbook.md y
sample_data/synthetic/manifest.json.

Para comprobaciones sin pantalla define QT_QPA_PLATFORM=offscreen antes de abrir
Python. El arranque normal permanece en el bucle Qt hasta cerrar la ventana.
Las comprobaciones offscreen no validan interacción manual ni renderizado GPU en
otros sistemas. El ZIP QGIS es independiente y excluye Desktop y sus dependencias Qt6.

Levantamiento → Importar observaciones… abre el asistente después de abrir o crear un espacio. Sigue el [inicio rápido de Desktop](QUICKSTART.es.md) para el mapa CC0, la selección enlazada y la exportación PNG.
