# Import and preserve a Geosoft GRD

[English](../en/geosoft_grd.md) · [Español](../es/geosoft_grd.md) · [Português](../pt/geosoft_grd.md)

## Download the data and start

Open the [NRCan Geophysical Data viewer (Seequent DAP)](https://geophysical-data.canada.ca/Portal/Search) and search **Hydraulic**, project **413**, part **6**. Find the **125 m DEM** and obtain **BC_2004_G_Hydraulic_dem.GRD**. Drag it onto the QGIS canvas with TerraWorkbench active, then inspect the band, CRS and NoData. For the Toodoggone comparison, search **Toodoggone River**, project **273** (1997), and obtain **rtf_273.GRD** and **vd1_273.GRD** for the same import procedure. [Hydraulic metadata](../../datasets/en/nrcan_hydraulic.md) · [Toodoggone metadata](https://open.canada.ca/data/en/dataset/64d48f52-6552-53c0-a471-796c28da87f9)

The reader accepts supported binary Geosoft GRD files. Keep the original file and its coordinate metadata.

To try this workflow, use **BC_2004_G_Hydraulic_dem.GRD**. The raster has 298 columns, 43 rows and 125 m pixels in EPSG:26910. Its valid elevations range from about 541.53 to 1192.90 m.

1. With TerraWorkbench active, drag a compatible Geosoft GRD onto the QGIS canvas. Check that a raster layer appears and use Zoom to Layer(s) to inspect its footprint.

   ![1. Import and preserve a Geosoft GRD](../images/grd-drop.png)

2. Open the layer Properties… and inspect the band and range in Symbology. Use Information to check dimensions, CRS and NoData against the source metadata.

   ![2. Import and preserve a Geosoft GRD](../images/en-grd-information.png)

3. If QGIS requests a coordinate operation, review Source CRS and Destination CRS before OK. Select a transformation valid for the source area; the pictured project CRS is only an example.

   ![3. Import and preserve a Geosoft GRD](../images/grd-datum.png)

4. Save the project; if the temporary-source prompt appears, click Choose work folder and move…. Select a durable folder and check that the original GRD remains available.

   ![4. Import and preserve a Geosoft GRD](../images/grd-save.png)

5. Use Project > Open… to reopen the saved project. Check that the converted raster is valid and that the footprint and source path match the saved copy.

   ![5. Import and preserve a Geosoft GRD](../images/en-grd-reopened.png)

Prior open work: GRD_Loader and SGTool by Mark Jessell. TerraWorkbench uses Harmonica; see the [credits](../../../README.md).

[← Workflow index](README.md) · [Manual](../../manuals/en/README.md)

[Troubleshooting · The map is offset](troubleshooting.md#the-map-is-offset)
