"""Identify GDAL colour rasters before choosing a Z source."""

from osgeo import gdal


RGB = (gdal.GCI_RedBand, gdal.GCI_GreenBand, gdal.GCI_BlueBand)


def is_image(dataset):
    if dataset is None or not dataset.RasterCount:
        return False
    first = dataset.GetRasterBand(1)
    if dataset.GetDriver().ShortName in {"PNG", "JPEG", "JP2OpenJPEG"}:
        return True
    if first.GetColorTable() is not None or first.GetColorInterpretation() == gdal.GCI_PaletteIndex:
        return True
    bands = [dataset.GetRasterBand(i) for i in range(1, dataset.RasterCount + 1)]
    byte_colors = {band.GetColorInterpretation() for band in bands if band.DataType == gdal.GDT_Byte}
    return set(RGB).issubset(byte_colors) or (len(bands) >= 3 and all(
        band.DataType == gdal.GDT_Byte for band in bands[:3]
    ))
