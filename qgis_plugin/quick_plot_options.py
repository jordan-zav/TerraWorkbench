"""Default input choices for Quick Plot."""

import re

from ..terraworkbench_core.geophysical_presets import infer_geophysical_preset
from ..terraworkbench_core.gridding_methods import suggest_survey_cell_size


def plot_route(kind, *, band_count=0, fields=()):
    if kind == "raster" and band_count == 1:
        return "raster"
    if kind in {"point", "line"} and fields:
        return "grid"
    return None


def preferred_field(fields, layer_name):
    """Prefer a product matching the layer, then measured over navigation fields."""
    product = infer_geophysical_preset(layer_name)

    def rank(name):
        tokens = set(re.findall(r"[^\W_]+", name.casefold()))
        field_product = infer_geophysical_preset(name)
        if product and product == field_product:
            return 0
        if product in {"tmi", "rmi", "rtp"} and tokens & {"magnetic", "magnetics", "nt"}:
            return 1
        if field_product or tokens & {"magnetic", "magnetics", "nt", "mgal", "anomaly", "anomalia"}:
            return 2
        if tokens & {"id", "fid", "oid", "objectid", "pk", "x", "y", "z", "easting", "northing",
                     "longitude", "latitude", "lon", "lat", "line", "linha", "linea", "time",
                     "date", "height", "altitude", "elevation", "station", "fiducial", "gps"}:
            return 4
        return 3

    return min(fields, key=rank)


def suggested_cell_size(coordinates, line_ids):
    """Use point spacing when the survey has no estimable cross-line spacing."""
    if line_ids is not None:
        try:
            return suggest_survey_cell_size(coordinates, line_ids)
        except ValueError:
            pass
    return suggest_survey_cell_size(coordinates)
