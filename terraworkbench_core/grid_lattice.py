"""Validate explicit regular raster cell-centre axes."""

import numpy as np


def explicit_axes(x_axis, y_axis):
    """Return increasing, uniformly spaced finite axes."""
    axes = tuple(np.asarray(axis, float) for axis in (x_axis, y_axis))
    for axis in axes:
        if axis.ndim != 1 or len(axis) < 2 or not np.isfinite(axis).all():
            raise ValueError("Each grid axis needs at least two finite cell centres.")
        delta = np.diff(axis)
        if np.any(delta <= 0) or not np.allclose(delta, delta[0]):
            raise ValueError("Grid cell centres must increase at a uniform spacing.")
    return axes


def sample_grid(gx, gy, values, xy):
    """Bilinear sampling using only finite contributing cells, strictly in bounds."""
    from scipy.ndimage import map_coordinates

    values = np.asarray(values, float)
    if values.shape != (len(gy), len(gx)):
        raise ValueError("The raster shape must match its cell-centre axes.")
    x, y = np.asarray(xy, float).T
    col, row = (x - gx[0]) / (gx[1] - gx[0]), (y - gy[0]) / (gy[1] - gy[0])
    support = ((col >= -1e-8) & (col <= len(gx)-1+1e-8)
               & (row >= -1e-8) & (row <= len(gy)-1+1e-8))
    coordinates = (np.clip(row, 0, len(gy)-1), np.clip(col, 0, len(gx)-1))
    finite = np.isfinite(values)
    weights = map_coordinates(finite.astype(float), coordinates, order=1)
    sampled = map_coordinates(np.where(finite, values, 0.), coordinates, order=1)
    return np.where(support & (weights >= 1-1e-10), sampled, np.nan)



class _GdalCRS:
    def __init__(self, definition):
        from osgeo import osr

        self.reference = osr.SpatialReference()
        if self.reference.SetFromUserInput(str(definition)):
            raise ValueError("The grid needs a valid declared CRS.")
        self.reference.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
        self.is_projected = bool(self.reference.IsProjected())
        self.metres = self.reference.GetLinearUnits() == 1

    def equals(self, other):
        return bool(self.reference.IsSame(other.reference))

    def to_string(self):
        authority = self.reference.GetAuthorityName(None)
        code = self.reference.GetAuthorityCode(None)
        return f"{authority}:{code}" if authority and code else self.reference.ExportToWkt()


class _PyprojCRS:
    def __init__(self, definition):
        from pyproj import CRS

        self.reference = CRS.from_user_input(definition)
        self.is_projected = self.reference.is_projected
        self.metres = all(axis.unit_conversion_factor == 1 for axis in self.reference.axis_info[:2])

    def equals(self, other):
        return self.reference.equals(other.reference, ignore_axis_order=True)

    def to_string(self):
        return self.reference.to_string()


def grid_crs(definition, backend=None):
    """Resolve raster CRS using the host GDAL runtime or standalone pyproj."""
    return _GdalCRS(definition) if backend == "gdal" else _PyprojCRS(definition)
