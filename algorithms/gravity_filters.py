"""Processing compatibility aliases for the former MAG and GRAV filter IDs."""

from qgis.core import QgsProcessingAlgorithm

from .magnetic_filters import (
    AnalyticSignalAlgorithm,
    DirectionalHorizontalGradientAlgorithm,
    Dz2Algorithm,
    DzAlgorithm,
    ResidualEnhancementAlgorithm,
    TdxAlgorithm,
    ThetaMapAlgorithm,
    ThdrAlgorithm,
    TiltAlgorithm,
)
from .transforms import (
    DerivativeEastingAlgorithm,
    DerivativeNorthingAlgorithm,
    DerivativeUpwardAlgorithm,
    GaussianLowPassAlgorithm,
    UpwardContinuationAlgorithm,
)


class HistoricalGravityTilt(TiltAlgorithm):
    enable_noise_review = False
    """Keep the Processing contract and positive-up convention of grav_tilt."""

    def initAlgorithm(self, config=None):
        self.add_raster_parameters()

    def tilt_settings(self, parameters, context):
        return 0, 0.0, False


# Each adapter retains its original parameter definitions and omitted defaults.
LEGACY_FILTERS = {
    "mag_dx": (DerivativeEastingAlgorithm, {"fixed_order": 1}),
    "grav_dx": (DerivativeEastingAlgorithm, {"fixed_order": 1}),
    "mag_dy": (DerivativeNorthingAlgorithm, {"fixed_order": 1}),
    "grav_dy": (DerivativeNorthingAlgorithm, {"fixed_order": 1}),
    "mag_dz": (DzAlgorithm, {}),
    "grav_dz": (DzAlgorithm, {}),
    "mag_dz2": (Dz2Algorithm, {}),
    "grav_dz2": (Dz2Algorithm, {}),
    "mag_thdr": (ThdrAlgorithm, {}),
    "grav_thdr": (ThdrAlgorithm, {}),
    "mag_as": (AnalyticSignalAlgorithm, {}),
    "grav_tga": (AnalyticSignalAlgorithm, {}),
    "mag_rs": (ResidualEnhancementAlgorithm, {}),
    "grav_residual": (ResidualEnhancementAlgorithm, {}),
    "mag_upward_continuation": (UpwardContinuationAlgorithm, {"default_height": 500.0}),
    "grav_upward_continuation": (UpwardContinuationAlgorithm, {"default_height": 500.0}),
    "grav_regional": (GaussianLowPassAlgorithm, {"default_wavelength": 5000.0}),
    "mag_tilt": (TiltAlgorithm, {}),
    "grav_tilt": (HistoricalGravityTilt, {}),
    "mag_tdx": (TdxAlgorithm, {}),
    "mag_theta": (ThetaMapAlgorithm, {}),
    "mag_directional_horizontal_gradient": (DirectionalHorizontalGradientAlgorithm, {}),
    "derivative_upward": (DerivativeUpwardAlgorithm, {}),
}


class LegacyFilter:
    def name(self):
        return self.legacy_id

    def flags(self):
        return (super().flags() | QgsProcessingAlgorithm.Flag.FlagHideFromToolbox
                | QgsProcessingAlgorithm.Flag.FlagHideFromModeler | QgsProcessingAlgorithm.Flag.FlagDeprecated)

    def tags(self):
        return []


LEGACY_FILTER_CLASSES = tuple(
    type("Legacy_" + old_id, (LegacyFilter, target), {
        "__module__": __name__, "legacy_id": old_id, **overrides,
    })
    for old_id, (target, overrides) in LEGACY_FILTERS.items()
)
