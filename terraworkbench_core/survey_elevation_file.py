"""Bilinear sampling of a local elevation raster for survey advice."""

import numpy as np


def elevation_sampler(path, crs, xy, *, margin=0., max_cells=16_000_000):
    """Load the survey window from a local raster; return an XY sampling function."""
    from pathlib import Path

    from pyproj import Transformer
    from scipy.ndimage import map_coordinates

    path = Path(path)
    if not path.is_file():
        raise ValueError("Select a local elevation raster.")
    try:
        from osgeo import gdal
    except ImportError:
        import rasterio
        from rasterio.windows import Window

        with rasterio.open(path) as dataset:
            if dataset.count != 1 or dataset.crs is None:
                raise ValueError("Select a georeferenced single-band elevation raster.")
            transform = Transformer.from_crs(crs, dataset.crs, always_xy=True)
            affine = ~dataset.transform

            def inverse(x, y):
                return affine * (x, y)
            c, r, width, height = _window(xy, margin, transform, inverse,
                                          dataset.width, dataset.height, max_cells)
            values = dataset.read(1, window=Window(c, r, width, height), masked=True).astype(float).filled(np.nan)
            values = values * dataset.scales[0] + dataset.offsets[0]
    else:
        dataset = gdal.Open(str(path))
        if dataset is None or dataset.RasterCount != 1 or not dataset.GetProjection():
            raise ValueError("Select a georeferenced single-band elevation raster.")
        transform = Transformer.from_crs(crs, dataset.GetProjection(), always_xy=True)
        gt = gdal.InvGeoTransform(dataset.GetGeoTransform())
        if gt is None:
            raise ValueError("The elevation raster transform is not invertible.")

        def inverse(x, y):
            a, b, c, d, e, f = gt
            return a+b*x+c*y, d+e*x+f*y
        c, r, width, height = _window(xy, margin, transform, inverse,
                                      dataset.RasterXSize, dataset.RasterYSize, max_cells)
        band = dataset.GetRasterBand(1)
        values = band.ReadAsArray(c, r, width, height).astype(float)
        values[band.GetMaskBand().ReadAsArray(c, r, width, height) == 0] = np.nan
        values = values * (band.GetScale() or 1.) + (band.GetOffset() or 0.)

    def sample(points):
        x, y = transform.transform(*np.asarray(points, float).T)
        col, row = inverse(x, y)
        return map_coordinates(values, [row-r-.5, col-c-.5], order=1, mode="constant", cval=np.nan)

    return sample


def _window(xy, margin, transform, inverse, nx, ny, budget):
    xy = np.asarray(xy, float)
    usable = xy[np.isfinite(xy).all(axis=1)]
    if not len(usable):
        raise ValueError("The survey has no finite coordinates.")
    low, high = usable.min(axis=0)-margin, usable.max(axis=0)+margin
    u, v = np.meshgrid(np.linspace(low[0], high[0], 9), np.linspace(low[1], high[1], 9))
    cols, rows = inverse(*transform.transform(u.ravel(), v.ravel(), errcheck=True))
    c, r = max(0, int(np.floor(min(cols)))-2), max(0, int(np.floor(min(rows)))-2)
    width, height = (min(nx, int(np.ceil(max(cols)))+2)-c,
                     min(ny, int(np.ceil(max(rows)))+2)-r)
    if min(width, height) <= 0 or width*height > budget:
        raise ValueError("Elevation raster does not overlap the survey or exceeds the sampling budget.")
    return c, r, width, height
