# 2. Installation, dependencies and environment

[English](../en/02_installation.md) · [Español](../es/02_instalacion.md) · [Português](../pt/02_instalacao.md)

The first dependency installation can take about 10 minutes, depending on connection speed and available caches.

## Choose an entry point

The QGIS plugin and standalone Core distribution are separate distributions. The plugin version is in metadata.txt; the Python package version is in pyproject.toml. Their numbers need not match. QGIS compatibility declarations do not replace checking the Python interpreter used by an optional engine.

The Core declares Python 3.10 or later and requires NumPy and SciPy. The inversion, electrical and EM extras are declared for Python 3.11 or later, with SimPEG 0.25, discretize 0.12 and choclo 0.3 within the project's specified ranges. Always inspect the [installation contract](../../../pyproject.toml) before pinning an environment.

## Standalone installation

Install from PyPI in a dedicated Python environment. From a source checkout, use python -m pip install .

    python -m pip install terraworkbench
    python -m pip install "terraworkbench[storage,coordinates,geomagnetism]"

For inversion, use the inversion extra with a compatible Python. These commands explain installation; they should not be run indiscriminately against QGIS Python in an attempt to repair native libraries.

| Requirement | Dependency or extra |
| --- | --- |
| Catalogue and Parquet channels | storage: PyArrow |
| Horizontal transformation | coordinates: PyProj |
| IGRF main field | geomagnetism: ppigrf |
| Prisms and equivalent sources | prisms: Harmonica and a compatible environment |
| Potential-field inversion | inversion: SimPEG, discretize, choclo |
| Historical table API | tables: pandas |
| LAS well logs | borehole: lasio |
| Image features and wavelets | structure, archaeology as required by the operation |
| Raster and geospatial export | GDAL or rasterio, depending on the adapter |

Declaring an extra does not mean all its engines are imported at startup. Optional engines load when used. Record the versions actually installed, not just requirement ranges.

## Plugin installation

Obtain a ZIP validated by scripts/package_plugin.py and install it using QGIS's install-from-ZIP mechanism. Check that the TerraWorkbench provider appears in Processing and its version matches metadata.txt. A manually copied code folder can conceal missing dependencies or an older installation still in use.

GRD, GeoTIFF, FileGDB and layer adapters require a compatible native runtime. Optional Geosoft GeoDatabase access uses its read/export bridge; that bridge is not the Core numerical engine. A Geosoft GeoDatabase and an Esri FileGDB are different formats.

### First start and dependencies

1. When required packages are missing, the dependency manager opens as QGIS loads the plugin. Review the list, accept the installation and wait for the result.
2. If SciPy is missing, only the dependency manager is available, also from **Raster → TerraWorkbench → Dependencies…**. The complete plugin starts in the same session once SciPy is installed. Restart QGIS after installing the remaining packages.
3. Installation needs pip in the Python environment used by QGIS. The manager reports its absence before writing to the profile. In that case, use a QGIS distribution that includes pip.

### QGIS 3.44 and QGIS 4

The plugin accepts QGIS 3.44 to 4.99 and has been checked on Windows with 3.44.12 and 4.4.1. Each major version keeps its own profiles, so the plugin and its dependencies are installed separately in each one. In the tested OSGeo4W build of QGIS 4.4.1, the PyArrow 25.0.1 package from PyPI failed alongside the Arrow 26.0.1 libraries included in QGIS. Survey databases worked with PyArrow 26.0.1 from PyPI and from OSGeo4W. The dependency manager requests PyArrow 26 only when QGIS provides NumPy 2 or later.

### Installation from a Windows checkout

Run <code>scripts/install_update_open_qgis.bat --check</code> to verify QGIS discovery, then run <code>scripts/install_update_open_qgis.bat</code> to install or update the active profile of the detected QGIS version (3 or 4). Add <code>--no-launch</code> to skip opening QGIS. Set <code>QGIS_ROOT</code> when discovery selects a different installation.

To build a ZIP from source, run <code>python scripts/package_plugin.py</code> or the interactive Windows <code>scripts/build_dist.bat</code>. The packager validates the checkout and writes the ZIP under dist using the version from metadata.txt. The complete plugin has been tested on Windows. The [inversion validation](../../validation/reports/inversion3d_extensions.md) records Linux CI for the inversion component.

## Update notices

1. When QGIS starts, TerraWorkbench checks GitHub for the latest stable release in the background. It makes one request per session. Connection failures are recorded in the QGIS Message Log.
2. When a new release is available, the notice displays both versions and the release notes. **Update** opens the Plugin Manager filtered to TerraWorkbench if the QGIS catalogue associates the installation with a repository. **View release on GitHub** opens the release page in other cases. Installation is confirmed separately. **Remind me later** allows the notice to return in another session, while **Do not notify for this version** hides the notice until another version is published.

   ![TerraWorkbench notice with simulated release notes](../assets/en/update-notice-en.png)

   *TerraWorkbench notice with a simulated release and a link to GitHub.*

3. To turn off startup checks, open **Settings… → General** in the workflow panel, clear **Check for TerraWorkbench updates at startup**, and save. **Help → TerraWorkbench → Check for updates** remains available and uses the result of any check already made in the session.

   ![TerraWorkbench workflow panel with a selected filter](../assets/en/workflow-highlight-en.png)

   *Settings button in the workflow panel.*

   ![Update check preference on the General tab](../assets/en/update-settings-en.png)

   *Automatic update check preference on the General tab.*

4. When a drillhole tool opens, TerraWorkbench reads the catalogue QGIS has already loaded. If it offers an OpenLog or Geoscience update, the installed and available versions are displayed. **Release notes** shows the changelog when the catalogue provides one, and **Update** opens the Plugin Manager filtered to the relevant plugin.

   ![Simulated OpenLog release notes in the drillhole import workflow](../assets/en/update-openlog-en.png)

   *Simulated OpenLog release notes opened from drillhole import.*

## Complete uninstallation

First open the TerraWorkbench dependency manager and select **Remove dependencies and preferences**. Review the exact active-profile folder, file count, total bytes and settings keys, then confirm. Restart QGIS as instructed; if the plugin remains installed it will ask to reinstall dependencies. To uninstall completely, remove TerraWorkbench through QGIS's **Manage and Install Plugins** after the cleanup.

Manual alternative: close QGIS and remove only <code>ACTIVE_PROFILE/python/dependencies/TerraWorkbench/PYTHON_MAJOR.MINOR</code>, using the active profile shown by QGIS (including a custom profiles root). Remove only keys under <code>TerraWorkbench/</code> from that profile's QSettings configuration: defaultOutputDirectory, keepIntermediate, defaultBand, openInspectorAfterAdd, confirmClearStack, addFinalResultToProject, showScientificTooltips, geosoftLocation, localTestDataDirectory, language, dependencyDialogVersion and surveyWorkspace. Review any additional keys in the same namespace. Preserve other profiles, Python versions and plugins. The automatic action refuses linked directories or junctions; it never deletes files during unload or simple deactivation. Loaded DLLs may prevent deletion on Windows; stop using the plugin, restart QGIS and use the manual alternative if needed.

## Minimum diagnostics

Check the actual Python executable, import only the required module, inspect its signature and run a small controlled example. For a native-library failure, preserve the original message and version inventory. Avoid repeated package installation without determining which interpreter received it.

On shared-resource machines, separate reusable caches from per-run temporaries and avoid concurrent writers to one workspace. Matrix memory is not total process memory.

Details: [scientific Core](../../guides/technical/scientific_core.md), [dependencies](../../../requirements/base.txt) and [third-party licences](../../legal/THIRD_PARTY_LICENSES.md).

## Operating contract

The dependency manager performs functional diagnostics, not just package-name discovery. It installs missing dependencies only and refuses replacement of host binaries. Restart QGIS and repeat the diagnostic after installation; a successful pip exit alone does not establish readiness. NumPy, SciPy, Qt and GDAL provided by QGIS must remain compatible. Optional-engine failure leaves unrelated tools available.


## Installed package, stable API and command line

The terraworkbench distribution installs the import terraworkbench_core and two equivalent command entries: terraworkbench and python -m terraworkbench_core. It does not install QGIS, Qt or the plugin. The commands below install from PyPI; from a checkout, use python -m pip install . in an isolated environment. Base requirements are Python >=3.10, NumPy >=1.23,<3 and SciPy >=1.12,<2. SciPy 1.8 is unsupported. SimPEG and MIRAGE require Python >=3.11; on 3.10 the extra markers exclude those engines rather than making inversion available.

[Extras by capability](25_api_workflows.md)

---

[Contents](README.md) · [Previous](01_getting_started.md) · [Next](03_coordinates.md)

## Dependency references

- [Plugin requirements](../../../requirements/README.md)
- [Embedded QPIP notice](../../../embedded_qpip/NOTICE.md)
