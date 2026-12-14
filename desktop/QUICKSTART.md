# Desktop quick start

[English](QUICKSTART.md) · [Español](QUICKSTART.es.md) · [Português](QUICKSTART.pt.md) · [Installation](INSTALL.md) · [Desktop](README.md)

Use the standalone Qt6 application without QGIS. This short walkthrough uses only the bundled CC0 synthetic data; it checks interface behavior, not geological accuracy. Allow a few seconds for background imports and map rendering.

## 1. Install the compatible local pair and start

Use Python 3.10 or newer and the Core and Desktop wheels built together from this checkout. Put the verified pair in local-dist under your working directory. Use the local pair built from this checkout for the validation run. These are local development builds, not a new public release.

~~~powershell
python -m venv desktop-env
.\desktop-env\Scripts\Activate.ps1
python -m pip install "./local-dist/terraworkbench-1.4.1-py3-none-any.whl" "./local-dist/terraworkbench_desktop-1.4.1-py3-none-any.whl[io]"
python -m pip check
terraworkbench-desktop --check
terraworkbench-desktop --lang en --theme dark
~~~

The io extra is needed for this walkthrough. pip may need access to dependencies; for an offline run reuse an existing Desktop environment or supply a complete local dependency wheelhouse with --no-index --find-links. The two application wheels alone do not contain Qt or all dependencies. On POSIX, activate with source desktop-env/bin/activate. See [installation](INSTALL.md) for building the pair and optional engines.

## 2. Load the CC0 examples

Choose **Help & CC0 Data → Load bundled examples** (also on the toolbar). This is not in File. It creates or reopens the writable CC0-synthetic workspace in the application's local data directory, imports five CSV surveys and opens six rasters. The workspace location appears below its tree; later use **File → Open workspace…** to reopen that folder. Source examples are never edited. A repeated load reuses existing named surveys; it does not reset your workspace.

![The real English examples menu](images/quickstart/en-examples-menu.png)

The selected synthetic_survey_points survey has 2304 rows. Its coordinates and rasters use EPSG:32718, WGS 84 / UTM zone 18S. Other CC0 surveys declare their own CRS, including EPSG:32631; do not combine them by assuming a common datum or zone. The map footer may say Datum undeclared: verify the complete CRS in the [CC0 manifest](../sample_data/synthetic/manifest.json).

For a separate import, first choose **File → New workspace…** in an empty writable folder, then **Survey → Import observations…**. Inspect delimiter, header, channel roles and full CRS before accepting. Import is not in the File menu. No additional import is needed for this walkthrough.

## 3. Read the map and layers

Use **View → Layers / Workspace / Profiles** if a panel is hidden; drag dock dividers to make names and rows readable. In Layers, leave synthetic_magnetic_anomaly and synthetic_survey_points checked and uncheck the other rasters. Select synthetic_magnetic_anomaly to inspect its viridis ramp, P2–P98 stretch and opacity. Layer checks control visibility; dragging list entries changes drawing order. Right-click the map and choose **Fit extent** to fit the visible data.

The bundled load already sends synthetic_survey_points to map and profiles. To restore it, select that survey in the **Surveys** tab, then use its context actions **Send to Map** and **View in Profiles**. Set profile **Channel A** to magnetic_nt and leave **Compare A/B** unchecked.

![Synthetic magnetic raster, layers and profile](images/quickstart/en-map-layers.png)

Menus, controls, headers and GUI messages follow --lang en/es/pt. Use Language to switch live: the selected survey, channels, axes and linked table row stay selected. Filenames, channel identifiers, units and scientific data are preserved. Standard Qt dialogs use the translations supplied by the installed Qt runtime when available; native system dialogs and engine diagnostics may follow their own language.

## 4. Link one sample across table, profile and map

Open the **Table** tab in Workspace and select the magnetic_nt cell on displayed row **25** of synthetic_survey_points. The map recenters and marks the sample; the profile switches to line **L002** and shows a yellow cursor. Its readout is **Row 25 | A -9.454802**. The table coordinates are **452450, 8649750**. This is source row 24 when counting from zero; use the displayed row number in the GUI. The channel identifier denotes nT, although the imported profile readout has no unit suffix.

Right-click the map and choose **Fit extent** again to show the full anomaly while keeping the selected marker. Selecting a point on the map or moving over the profile also updates the linked cursor; a map click or profile selection updates the table row.

![Row 25 linked in table, map and profile](images/quickstart/en-linked-selection.png)

## 5. Export the displayed map

Right-click inside the map and choose **Export view PNG**. In the save dialog choose a writable destination such as magnetic-map.png and confirm. This exports the visible map, legend and selected marker at twice the canvas dimensions. Open the saved PNG and check that the synthetic anomaly and legend are visible. It is a view image, without a GeoTIFF georeferencing contract, and excludes the table and profile panels. Hide unwanted layers and fit the extent before exporting.

![The actual map export action in English](images/quickstart/en-export-menu.png)

## 6. Inspect lineage or build a Core workflow

**Survey → Workflow graph…** opens the recorded lineage for the selected survey. Its channel filter narrows the view to the recorded paths associated with that channel.

**Survey → Core workflow graph…** opens the executable recipe editor. **Load sample** starts with a gravity layer, magnetic profile or variogram and kriging workflow. Output ports connect to compatible inputs. The editor validates the graph before execution. A saved Core JSON recipe can also be inspected from QGIS or the CLI. See the [workflow guide](../docs/manuals/en/25_api_workflows.md#visual-core-workflow-builder) for the cross-host procedures.

These figures were captured from real Qt widgets with QT_QPA_PLATFORM=offscreen, using this reviewed source checkout and the existing Desktop dependencies. The capture run confirmed the linked source row and wrote/reopened the PNG through the existing menu handler. It does not certify manual desktop interaction, GPU rendering or scientific interpretation.
