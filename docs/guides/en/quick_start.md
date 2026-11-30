# Import a survey and display lines

[English](../en/quick_start.md) · [Español](../es/quick_start.md) · [Português](../pt/quick_start.md)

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

[← Workflow index](README.md) · [Manual](../../manuals/en/README.md)
