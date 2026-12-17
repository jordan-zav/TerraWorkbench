# 4. Importing text, GRD and geospatial data

[English](../en/04_importing.md) · [Español](../es/04_importacion.md) · [Português](../pt/04_importacao.md)

## Inspect before loading

Automatic detection suggests encoding, separator, header row, first data row and types. It uses a file sample; a plausible suggestion does not guarantee that later rows have the same structure. Review numbered physical lines, duplicate names, signs, missing values and decimal separator.

Survey import uses survey_text_import. The historical text_import module provides a different, pandas-based table API; do not interchange their options or assume their outputs are SurveyStore objects. The API reference retains both signatures.

On inspection and when you choose **Suggest channels**, the wizard proposes units for recognized numeric headers, such as mGal for g_obs, cps for R_POT, % for F_POT and ppm for F_URA. Review the suggestion count and edit the unit cells before importing. Re-running suggestions preserves nonempty unit cells.

Names can also declare coordinates and a date. With headers such as x_nad83_9n, y_nad83_9n and date_iso, the wizard assigns the X, Y and Date roles and proposes the CRS EPSG:26909. The proposal requires the same datum and UTM zone in both names, plus the hemisphere when the datum needs it. A date is recognized when the sampled values follow YYYY-MM-DD, YYYY/MM/DD or YYYYMMDD.

When the file has latitude and longitude, the wizard compares them with the projected position. Above 100 m of difference it leaves the CRS empty and shows the distance. This detects, for example, a WGS84 pair labelled as PSAD56. Confirm the CRS with the survey report.

![Roles and CRS proposed from the channel names](../assets/en/survey-import-roles.png)

![Suggested units for numeric headers](../assets/en/survey-import-units.png)

## Text workflow

1. Preserve the original and record size, date and hash.
2. Inspect the file; review comma, semicolon, tab or whitespace separation.
3. Identify comments and header rows, including line sections where present.
4. Declare types, units and XY, Z, time, line and sensor columns.
5. Preview converted rows and check nulls and names.
6. Import into a new database and compare row counts, ranges and samples.

An identifier such as 001 may be meaningful text. Integer conversion discards leading zeros. An exported FID is not necessarily time or distance, and Z may describe platform height, terrain or another quantity.

### Acquisition roles

**Download and start.** From the [British Antarctic Survey record](https://data.bas.ac.uk/full-record.php?id=GB%2FNERC%2FBAS%2FPDC%2F01320), choose **Access Data → Get Data**, download **Thwaites_mag_final_2019.csv**, then open it with **Survey databases → Import text / Parquet**. Assign X/Y and the GPS clock using the source metadata.

**Create survey map after import** is enabled by default. Import progress shows the rows written to the survey store. Above 500,000 rows or 10 million attribute cells, TerraWorkbench creates a simplified map using the coordinate channels. **Build survey map** can generate the detailed layers from the workspace. For files without navigation lines, normalize the clock and use **Segment flight tracks** under **Analyze channel**.

When converting a Geosoft GDB to an open archive, the progress dialog shows the completion percentage and estimated time remaining for each step it can measure. The archive retains all native observations for the sheet, profiles and gridding.

Assign flight, line, line type (survey or control), sensor and date to separate channels in the Channels tab. Identify height above ground (AGL), ellipsoidal height and orthometric height independently and enter their units. For the source clock, choose GPS, UTC or POSIX and enter its unit in the channel table. This declaration is stored with the import settings. Clock values and heights retain their source values.

Enter NaN or another missing-value token in Null markers. Separate multiple tokens with semicolons and refresh the parsed preview. The preview shows its null count and marks null cells with NULL. Hover over a column header for its count in the preview.

In the workspace, the declared date is proposed as the view filter. Enter the date as written in the source. Select one numeric channel and choose **Grid selected channel…** to open the existing gridding form with the filtered sample layer, selected channel and configured line field. Choose the method, cell size and raster destination before running.

![Parsed preview of Thwaites observations with GPS time and declared null markers.](../assets/en/acquisition_preview.png)

Contains BAS / UK Polar Data Centre information by Jordan and Robinson (2021), version 1.0. [DOI](https://doi.org/10.5285/eb6bf8df-ea87-4c3c-8f27-33fa8d5ac663) · [OGL v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/).

Use **Analyze channel** to open flight QC or scalar or vector magnetic inversion with the same filtered workspace selection. For QC, a numeric clock with unit s is proposed. For inversion, the form proposes a receiver elevation only if a single metric ellipsoidal or orthometric height is declared. Review the additional fields, technical settings and destinations in each form.
Keep the proposed destinations to store each run in a separate results folder. After a successful run, the database history contains the algorithm, input layer, filters, parameters and workspace-relative result paths. Processing opens the configured layers in QGIS.

### Navigation and corrections from the workspace

Under **Analyze channel**, normalize the imported GPS, UTC or POSIX clock to continuous seconds since 1980-01-06. Use seconds or milliseconds for numeric clocks. Calendar clocks accept a full timestamp or a time of day with a date channel. UTC leap labels are retained. The IERS table is validated up to 2027-01-01, exclusive. [IERS table](https://hpiers.obspm.fr/iers/bul/bulc/ntp/leap-seconds.list) With a separate GPS flight date, elapsed hours such as 24:00:00.7 carry into the next day.

Segment projected tracks in acquisition order using the clock, flight and line channels, the time-gap limit and the angle between consecutive legs. The new line channel is published and displayed in the survey map. Review turns, gaps and acquisition order before corrections.

Select a declared metre height and choose its target reference. AGL requires a terrain channel in the matching absolute datum. For ellipsoidal and orthometric conversion, enter the vertical EPSG datum and install its required PROJ geoid grid. Missing grids stop publication.

Choose the date field in IGRF for a single multi-day run. Use calendar dates in YYYY-MM-DD or YYYY/MM/DD. The constant-date controls remain available. The workspace also opens the QC, lag, base-station, magnetic correction and crossover leveling forms. Supply any required DEM, base station and tie-line information. With the proposed destinations, IGRF, magnetic corrections and leveling publish corrected channels by source row. Open a published inversion from History, save the QGIS project and use **Inversion viewer** to reopen that result.


## GRD and other raster formats

The GRD extension covers multiple encodings. The adapter must recognise the format; do not treat every GRD file as a Geosoft binary raster. Check dimensions, georeferencing, recovered CRS, title, units and NoData before processing.

The plugin workflow can create a working GeoTIFF from GRD or other compatible formats. The original remains intact. Export temporary results to a chosen folder when they must be retained. Record conversion, scale/offset and any resampling.

Dragging a Geosoft binary GRD onto the QGIS window adds it as a temporary working GeoTIFF through the same conversion. Surfer and Esri ASCII GRD files keep the native QGIS reader. Save the temporary layer with **Save as…** or to the work folder to retain it.

An irregular XYZ table needs gridding. A regular-grid reader must not silently fill missing positions or invent resolution. Diagnose missing rows or columns explicitly.

## Drag and drop in QGIS and opening files in Desktop

| Item | How to open it |
| --- | --- |
| Geosoft binary .grd | Drop one or more files onto QGIS with TerraWorkbench enabled to import temporary rasters in sequence. Surfer and Esri ASCII grids stay with the QGIS reader. Save the temporary layer to a permanent destination if you need it later. |
| Geosoft .gdb | Drop the single file onto QGIS to start the Geosoft import (queued in order if you drop several files). A FileGDB directory stays with the QGIS/Esri workflow. If a verified .twarchive already exists beside the GDB or in the workspace folder, QGIS offers to open it immediately without launching GX or reconverting the original. |
| .twarchive / archive.json | Drop the .twarchive folder or its archive.json onto QGIS (or use **Open converted survey archive…**) to attach the verified copy directly without GX. |
| .gxf grid | Drop a valid GXF grid onto QGIS with TerraWorkbench enabled (or use the grid import dialog) to convert it into a temporary working GeoTIFF. |
| Geosoft line .xyz | Drop a Geosoft line-oriented XYZ file onto QGIS to launch the survey import dialog, or choose **Database → Import → Text, CSV, XYZ or TSV…** and review **Geosoft XYZ sections** (Line/Tie IDs, types, and nulls). |
| viewer_manifest.json | Drop it onto QGIS (keeping it beside the inversion NPZ) to open the **Inversion viewer** with the saved geometry and metadata. |
| TerraWorkbench Desktop | Drop Geosoft .grd, single-file .gdb (with automatic .twarchive detection), or .twarchive / archive.json directly onto the main window, or use **File → Open raster…**, workspace import, and **Load model NPZ…**. |

## External databases

An Esri FileGDB contains layers or tables accessible through a compatible geospatial stack. A single-file Geosoft GeoDatabase uses the optional inventory/export bridge. Exporting channels to an open format does not mean the Core performs numerical processing with proprietary software.

## Import acceptance

An import is reviewed when expected counts, critical columns, units, coordinates and sampled values agree. Distinguish syntax errors from physically implausible values: both need treatment, but not the same correction.

Further reading: [workspaces](../../guides/technical/survey_workspaces.md), [importers and architecture](../../guides/technical/scientific_core.md) and [GDAL model](https://gdal.org/en/stable/user/raster_data_model.html).

## Related implementation

[survey_text_import](../../../terraworkbench_core/survey_text_import.py), [text_import](../../../terraworkbench_core/text_import.py)

Text import recognizes numeric time and suggests units for common magnetic and height channels. Check the inferred clock, type and units before accepting. Batch GDB import reports progress and supports cancellation. The optional GX reader stops waiting after a timeout and reports when Seequent Connect sign-in is required.

---

[Contents](README.md) · [Previous](03_coordinates.md) · [Next](05_workspaces_channels.md)

## Open archive of a Geosoft GDB

Convert to open archive (recommended) creates a SurveyStore folder with a SQLite catalogue, native typed Parquet, archive.json and verification.json. It preserves integers, float32/64, text, fixed-size spectra, dummies as nulls and each line/channel's own fiducials. No silent resampling takes place. A second GX read compares every channel; only zero differences and no unreadable channels produce an accepted archive.

On Windows, GDB conversion requires Seequent Connect and a free Seequent ID account. The dependency manager asks for consent before downloading the full GX 2024.2 runtime (about 345 MiB). If .NET 6 is missing, install [Microsoft .NET 6 Desktop Runtime x64](https://dotnet.microsoft.com/en-us/download/dotnet/6.0), which includes the desktop and core frameworks. If an organization account prompts for checkout, select While app is running. The checkout ends when GX closes. To work without a Seequent account, import XYZ or CSV.

During startup and opening, GX has up to 60 seconds for each timed stage. If access fails or GX does not respond, the dialog explains how to check the Seequent Connect session and license.

Open converted survey archive accepts archive.json, catalog.sqlite or Parquet and loads the observations. The same automatic map limits apply. The API also accepts the folder. Open archives work without Geosoft or a Seequent ID. Legacy CSV remains available and omits some metadata.

[Schema, verification, CLI and terms](../../guides/technical/gdb_open_archive.md).

## Database and channel management

The header shows the current CRS and X/Y channels; Assign coordinates / CRS reviews them without changing values. Reproject coordinates opens the creation of two new versioned channels directly, preserving the originals. The window can be maximized and remembers its size when closed. Selecting a table header or column enables Grid selected channel and the other channel actions; a project containing one database uses it automatically.

Use **Archive database** or **Archive channel** to hide an entry and keep its versions. Use **Restore** to bring it back. **Delete permanently** lists archived entries and asks for a second confirmation. It removes files held exclusively by the selected entry. Columns in a shared Parquet file stay on disk, and derived channels keep their recorded lineage. Assign a replacement before archiving a channel with a role. Imports with a name already in use offer an editable suffix, including when the name is archived. The menus also support renaming, duplicating and editing channel units. Calculate creates a derived channel from an expression and retains earlier versions. Statistics shows counts, minimum, maximum, mean and population standard deviation for every valid sample in the current line and active filters. The line selector context menu can choose a line or all rows and assign traverse, tie or other; each type change retains its previous value in history. The sheet line selection does not replace explicit export or processing filters.
