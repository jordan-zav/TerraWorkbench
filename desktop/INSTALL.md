# Desktop installation

[English](INSTALL.md) · [Español](INSTALL.es.md) · [Português](INSTALL.pt.md) · [Desktop index](README.md)

This local build requires Python >=3.10 and does not require QGIS.
Python >=3.11 is required for optional inversion and lineaments.
Install both 1.3.3 wheels built from the same source revision.
For now use the local wheel files from your build or test delivery.

From the repository root, build with the Python build frontend:

~~~sh
python -m pip install build
python -m build --wheel --outdir local-dist .
python -m build --outdir local-dist desktop
python -m venv desktop-env
~~~

Activate desktop-env (Windows PowerShell: .\desktop-env\Scripts\Activate.ps1;
POSIX: source desktop-env/bin/activate), then install the local wheels:

~~~sh
python -m pip install --find-links local-dist terraworkbench==1.3.3 "terraworkbench-desktop[io]==1.3.3"
python -m pip check
terraworkbench-desktop --check
tw-desktop --version
terraworkbench-desktop --lang en --theme dark
~~~

For this supervised build the verified wheels are delivered together. Pass the
Core wheel path explicitly to pip when another source of the same version exists.
Use --force-reinstall when replacing a different local build with the same version.
Only local wheels are provided here; these commands do not imply a PyPI release.

| Extra | Purpose |
| --- | --- |
| Base | Qt shell, NumPy, SciPy, scikit-image and Core; optional engines may report missing |
| io | Rasterio, PyArrow, PyProj and Shapely for rasters and survey workspaces |
| physics | Core storage, tables, coordinates, survey-map, Harmonica, geomagnetism, inversion, lineaments and export |
| 3d | PyVista and PyVistaQt |
| all | io, physics and 3d together; native GDAL extra is not requested |

To add capabilities, install the corresponding extra with the same local wheel
directory, for example terraworkbench-desktop[all]==1.3.3. --check reports module
discoverability; it is not a scientific engine execution test. Both console names
and python -m terraworkbench_desktop accept --help, --version, --check, --lang
en/es/pt, --theme dark/light, --workspace PATH and --raster PATH.

Help opens the bundled searchable practical handbook in EN/ES/PT. Help & CC0 Data →
Load bundled examples imports the bundled CC0 synthetic CSV files into a writable workspace
and displays synthetic rasters. Install io for this action; choose a new workspace
for an independent run. Source examples and manual are not needed after installation.
Find installed files through terraworkbench_desktop.resources.repository_file,
using docs/handbook/handbook_en.md or sample_data/synthetic/manifest.json.

For headless checks set QT_QPA_PLATFORM=offscreen before starting Python. A normal
launch enters the Qt event loop until the window closes. Offscreen checks do not
validate interactive desktop operation or GPU rendering on other systems. QGIS
uses its own plugin ZIP, which excludes Desktop and its Qt6 dependencies.

Survey → Import observations… opens the import wizard after opening or creating a workspace. Follow the [Desktop quick start](QUICKSTART.md) for the CC0 map, linked selection and PNG export.
