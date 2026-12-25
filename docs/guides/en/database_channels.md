# Databases, lines and channels

[English](../en/database_channels.md) · [Español](../es/database_channels.md) · [Português](../pt/database_channels.md)

Keep the original observations and publish derived channels with meaningful names.

After importing, click **View properties**, or select one database and choose **Database > Survey properties…**. The database context menu and the visible **Survey properties…** button beside the channel sheet open the same read-only window. Check General, Content, Extent and Channels before processing. Source shows only the filename. Coordinates remain in the survey CRS; lengths and coverage are metric, with a local projection for geographic CRS. Spacing, boundary and axial heading follow the map estimates. Missing geometry, unrecognized time units or a missing time channel show Unavailable. Null counts include NaN. Copy transfers JSON; Export JSON and Export channel CSV save the current snapshot. This inventory uses the full survey, without view filters, and is cached until channels or metadata change.

The window opens with counts, null counts and the X/Y extent. **Calculate flight metrics** adds length, sample spacing and axial heading without calculating area. Under **Coverage area**, **Estimate area** sums strips along sampled flight lines. Gaps between strips remain open, and overlaps can be counted twice. Without a reliable strip width it uses a convex envelope, which fills holes and spans gaps between blocks. **Calculate detailed area** runs the original contour method in the background after displaying a time warning. Cancelling leaves any estimate visible.

![Survey properties](../images/survey-properties-en.png)

1. Select a database and open Database. Use Rename database… or Duplicate database… as needed, checking the active database before each action.

   ![1. Databases, lines and channels](../images/en-menu-database.png)

2. Choose Line > Line channel… and select the line identifier. Use Choose line… to check ordering and coverage of individual lines.

   ![2. Databases, lines and channels](../images/en-menu-line.png)

3. Select a numeric channel and open Channel. Check the units before using Statistics…, Histogram… or Filter channel….

   ![3. Databases, lines and channels](../images/en-menu-channel.png)

4. Choose Channel > Filter channel…. Set Process, Axis domain and Line / profile; check the new channel name and window before OK.

   ![4. Databases, lines and channels](../images/en-filter.png)

5. Open Profiles and select the output in Channel, with the original in Compare B. Click Draw profile and check that gaps and signal amplitudes remain defensible.

   ![5. Databases, lines and channels](../images/en-profile.png)

6. Choose Channel > Calculate… to open the channel calculator. Set a new output name, units and an expression such as where(c('MagR') > 50000, c('MagR') - 50000, null). Channel names are exact; use Insert channel to insert a reference. Basic functions include abs, sqrt, log, log10, exp, sin, cos, minimum and maximum; trigonometric angles are radians. Comparisons support <, <=, >, >=, == and !=. Use isnull to test missing values and where to choose a branch; missing comparison operands return false and invalid arithmetic becomes null. All database rows are processed. The formula and exact input versions remain available under Channel > Channel pipeline… for editing as a new channel.

   ![Database tool](../images/db-calculator-en.png)

7. Choose Line > Statistics by line…, select the numeric and line channels, then Run. The report lists rows, finite values, nulls, minimum, maximum, mean and population standard deviation for every line. Repeated runs of an ID are combined; missing line IDs are excluded. View filters do not apply. This report does not create a channel.

   ![Database tool](../images/db-statistics-en.png)

8. Choose Line > Split lines…. Select the original line channel and distinct X/Y channels with metre units, set the maximum accumulated segment distance and turn angle, and name the new line channel. A distance threshold or a turn strictly above the angle starts a new sequential ID; 180 degrees disables turn splitting. Existing line boundaries and null coordinates break continuity. The distance test includes the incoming edge; its endpoint starts the next segment at zero distance. Review the IDs, then choose Line > Line channel… to activate the result. No rows are reordered or coordinates changed.

   ![Database tool](../images/db-split-en.png)

9. Choose Line > Join adjacent lines…. Select the line channel, select at least two IDs with Ctrl/Shift and set a joined identifier and a new output channel. Only lines that occur once each in adjacent source runs can join; disjoint or repeated runs and target collisions are rejected. Other IDs and nulls are preserved. Review the output and select it through Line > Line channel…. Split and join record exact input versions and parameters; their history is inspectable, but they have no connected recipe editor. Both tools have a three-million-row budget; the join selector lists at most 10,000 IDs.

   ![Database tool](../images/db-join-en.png)

## Whole-database operations and persistent formatting

These tools process the whole database without view filters. Renumber, reverse, clip and resample publish another database with all current channels aligned, including archived channels, preserving the original. Roles, line types, units and formats follow the new channel identifiers. Limit: three million rows and 256 MiB of data per operation. Cancellation before publication and provenance with exact versions and parameters are provided; structural operations have no connected recipe editor.

1. Database > Import > Text, CSV, XYZ or TSV recognizes Geosoft XYZ sections. Review Geosoft XYZ sections mode and header columns. Line and Tie sections create XYZ line and XYZ line type channels (traverse/tie); / introduces comments and * means null. IDs retain leading zeroes. Ambiguous sections, rows without a section and mismatched column counts are rejected. This is a text dialect, not a universal GDB reader. If the file already includes a LINE column, detection preserves its existing column schema. To add section IDs and types as well, explicitly choose Geosoft XYZ sections, press Suggest channels and review the preview.

   ![XYZ import in QGIS](../images/db-xyz-en.png)

2. Channel > Channel format and units… offers fixed decimals, scientific notation or significant digits. Units label values without conversion. The sheet, profile statistics and line reports recover settings when the project reopens, without rounding stored data or exports.

   ![Persistent format in QGIS](../images/db-format-en.png)

3. Line > Renumber lines… takes a prefix, first number, positive increment and new database name. Numbering follows first appearance; repeated IDs keep their number and nulls stay null. Traverse/tie classification is retained in both channels and metadata.

   ![Renumbering in QGIS](../images/db-renumber-en.png)

4. Line > Reverse line direction… reverses runs of selected IDs or orients them toward a grid azimuth measured in degrees from north. Heading mode requires a projected CRS and rejects invalid coordinates or undefined headings. All channels move together, including clocks and fiducials: these are not recalculated and may become decreasing.

   ![Line direction in QGIS](../images/db-reverse-en.png)

5. Database > Clip database by polygon… uses all features of a QGIS polygon layer. Configure survey geometry and CRS first. The layer is transformed into the database CRS; boundaries are included and holes/null XY excluded. Empty output or invalid polygons do not publish a database.

   ![Polygon clipping in QGIS](../images/db-clip-en.png)

6. Database > Resample whole database… creates regular stations by distance in metres or numeric time in seconds, anchored at each line run start. Distance requires a projected CRS and converts its units to metres. Continuous channels use linear interpolation without bridging nulls; integer, text, boolean, ID and categorical channels use nearest neighbour, with ties choosing the earlier point. Declare additional categories when encoded as floats. Null XY/axis split runs; repeated/decreasing stations are rejected. No extrapolation or anti-alias filter is applied. Decimate original rows keeps the first observation at or after each station without duplicating it.

   ![Joint resampling in QGIS](../images/db-resample-en.png)

7. Line > Line distance and speed… uses the survey geometry and publishes the chosen prefix with the suffix _distance (m). Select a numeric clock in seconds to also publish _speed (m/s). Distance resets per run or XY gap; speed uses the incoming edge and is null at the first point or with null/nonpositive time differences. Geographic/invalid CRS is rejected with a warning: reproject first.

   ![Distance and speed in QGIS](../images/db-kinematics-en.png)

Calculate, Split lines, Join lines and Line statistics forms group fields and help without a large blank separator. The line report title identifies channel and units; numeric columns align right with consistent decimals. Export CSV includes channel, units and full precision values; choose a new file.

![Line report identifying channel and units](../images/db-statistics-result-en.png)


[← Workflow index](README.md) · [Manual](../../manuals/en/README.md)

Roles show the declarations made in the import wizard, with active geometry and the line channel selected in the sheet taking precedence. Magnetic, IGRF and diurnal roles can also be declared in the wizard. Without declarations, only the navigation roles actually resolved by the map are shown; other cells remain blank. Latitude and Longitude can be declared for geographic source coordinates, even when active X/Y geometry is projected. The import date is displayed in the computer’s local time; JSON retains UTC.

[Troubleshooting · The import shows a single column](troubleshooting.md#the-import-shows-a-single-column)
