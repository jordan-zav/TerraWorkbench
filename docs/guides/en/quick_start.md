# Import a survey and display lines

[English](../en/quick_start.md) · [Español](../es/quick_start.md) · [Português](../pt/quick_start.md)

## Download the data and start

To follow the field example, open [Thwaites 2019/20 at the British Antarctic Survey](https://data.bas.ac.uk/full-record.php?id=GB%2FNERC%2FBAS%2FPDC%2F01320), go to **Access Data → Get Data** and download **Thwaites_mag_final_2019.csv**. In QGIS, create a TerraWorkbench survey project and open the CSV with **Import text / Parquet**. The [import chapter](../../manuals/en/04_importing.md) explains GPS time and missing-value markers.

## Flight-line example

Start with a CSV with known coordinates, units and CRS. The screenshots use a BAS survey; use your own source metadata.

1. Open Raster > TerraWorkbench > TerraWorkbench — Survey databases…, then choose New project… or Open project…. Check that the workspace path is correct.

   ![1. Import a survey and display lines](../images/en-workspace.png)

2. Choose Import text / Parquet… and select the source CSV. Check Encoding, Separator, Header line (0 = none) and Survey CRS (optional) against the file metadata.

   ![2. Import a survey and display lines](../images/en-import-format.png)

3. Open Channels and assign Type, Role and Unit for each column. Check X/Y, flight, date, time and height; keep significant leading zeros as text.

   ![3. Import a survey and display lines](../images/en-import-roles.png)

4. Click Refresh preview and open Parsed preview. Check the parsed values and null count, then click Import with these settings.

   ![4. Import a survey and display lines](../images/en-import-preview.png)

5. Choose Database > Coordinates and CRS…. Check X, Y and Source CRS before OK; Assign CRS - keep values labels coordinates without transforming them.

   ![5. Import a survey and display lines](../images/en-coordinates.png)

6. Open Line > Choose line… and select a line. Open Profiles and click Draw profile. Check gaps and the valid sample count; save the QGIS project with the workspace available.

   ![6. Import a survey and display lines](../images/en-profile.png)

## Confirm units and the project CRS

Open **Channels**, then use **Suggest channels** if the CSV has no unit metadata. The importer suggests units for recognizable names and preserves units you have already set. Confirm them with the acquisition log. A generic name such as **value** can remain blank.

| Field | Value to verify |
| --- | --- |
| Easting, northing and heights | m for a metric survey. Distinguish height above ground, ellipsoidal height and orthometric height. |
| Numeric elapsed time | s if the recorder exports seconds. Check the time origin and any resets between days. |
| Magnetic field and gravity | nT and mGal, respectively, when confirmed by the source. |
| Gamma counts and concentrations | cps for count rates, % for K and ppm for eTh and eU after calibration. |
| Survey CRS and QGIS project CRS | Assign the actual source CRS, including datum, zone and hemisphere. Set the QGIS project explicitly to an appropriate projected metric CRS. The synthetic example uses EPSG:32631. |

![Text importer with unit suggestions and a projected source CRS](../images/quickstart-130-en-units.png)

Check null counts and plot a few known locations. Changing the project CRS changes the map display. Assigning a source CRS preserves the coordinate values. Use coordinate transformation to reproject the values themselves.

## Map flights and ground stations

For an airborne survey, set the real **Line** channel and retain time or fiducial order. Check flight and tie lines against the acquisition plan. If a line channel is absent or station/circuit headers identify ground acquisition, the map shows points and, when the footprint has area, their convex hull. Ground circuits group readings for QC without drawing zigzags between stations.

Open **Survey properties** and check the number of station observations. Compare distinct station and circuit IDs in the table with the field log. Repeats can increase the row count while the station count stays the same. The convex hull spans gaps between stations. Inspect the points before deciding where a grid has support.

![Survey properties alongside the station points and convex hull](../images/quickstart-130-en-stations.png)

## Append a day or block

Select the destination and choose **Database > Append to current database…**. Check incoming names, types and units against the current schema, including X/Y and line or circuit fields. Convert times, coordinates or units upstream if they differ. The append validates the schema and publishes the new row count and channel versions together. Missing channels receive typed nulls only when explicitly allowed. Check the row count and preview the join between days before deriving products from the new versions.

![Append to current database in the Database menu](../images/quickstart-130-en-append.png)

## Compare interleaved channels in the profile dock

Open the **Profiles** dock, choose a line and select two channels. In this example K is recorded at 1 Hz and height at 10 Hz. Valid K samples appear as points at their original positions, and the dense height channel forms a continuous trace. Move the cursor over a K sample to locate its source row and inspect the corresponding readings. Leave unsampled rows null at import.

| A/B scale | When to use it |
| --- | --- |
| **Shared axis** | Compare absolute magnitudes for channels with compatible units and ranges. |
| **Dual axis A left / B right** | Compare timing and shape on independent axes, for example K (%) and height (m). Read each trace against its own scale. |
| **Centered** | Compare deviations around each channel's center. Read magnitudes in the original channel before reporting values. |

![Interleaved K and height with dual-axis comparison enabled](../images/quickstart-130-en-profiles.png)

Continue with [databases, lines and channels](database_channels.md), [gridding](gridding.md) or [headless workflows](headless_python_cli.md).

[← Workflow index](README.md) · [Manual](../../manuals/en/README.md)

[Troubleshooting · The import shows a single column](troubleshooting.md#the-import-shows-a-single-column)
