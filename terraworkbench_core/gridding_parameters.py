"""Stable Processing parameter IDs consumed by each survey interpolator.

This presentation contract has no host dependencies. Method indices and defaults
remain compatible with existing recipes; it does not implement interpolation.
"""

COMMON_PARAMETERS = (
    "INPUT", "VALUE_FIELD", "TARGET_CRS", "METHOD", "CELL_SIZE", "LINE_FIELD",
    "EXCLUDE_LINES", "LINE_SPACING_DIVISOR", "DUMMY_VALUE", "BOUNDARY", "EXTENT", "OUTPUT",
)

METHOD_PARAMETERS = {
    0: ("POWER", "NEIGHBORS", "SEARCH_RADIUS"),
    1: ("SEARCH_RADIUS",),
    2: ("TPS_SMOOTHING", "SEARCH_RADIUS"),
    3: ("TPS_SMOOTHING", "TPS_NEIGHBORS", "SEARCH_RADIUS"),
    4: ("SINC_RADIUS", "SINC_SPACING", "SINC_SPACING_Y", "SINC_BLANKING"),
    5: (
        "RANGRID_AVERAGE", "RANGRID_TOLERANCE", "RANGRID_PASS_TOLERANCE",
        "RANGRID_MAX_ITERATIONS", "RANGRID_TENSION", "RANGRID_COARSE_GRID",
        "RANGRID_SEARCH_RADIUS", "RANGRID_BLANKING", "RANGRID_DESAMPLE",
        "RANGRID_WEIGHT_POWER", "RANGRID_WEIGHT_SLOPE",
        "ALLOW_LARGE_MINIMUM_CURVATURE_GRID",
    ),
    6: ("CROSS_METHOD", "WORKING_FACTOR", "GRID_LINE_AZIMUTH", "GRADIENT_FIELD", "LINE_TREND", "LINE_GAP", "SAMPLE_GAP", "LINE_BLANKING"),
}

# These interpolators have a distinct output mask independent of the fitting radius.
BLANKING_PARAMETERS = {4: "SINC_BLANKING", 5: "RANGRID_BLANKING", 6: "LINE_BLANKING"}
AUTOMATIC_BLANKING = -1.0


def parameters_for_method(method):
    """Return common and active controls; reject invalid method indices."""
    return COMMON_PARAMETERS + METHOD_PARAMETERS[method]
