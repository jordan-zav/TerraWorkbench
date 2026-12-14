"""Processing provider for TerraWorkbench."""

import os

from qgis.PyQt.QtGui import QIcon
from qgis.core import QgsProcessingProvider

from .metadata_utils import plugin_version
from ..algorithms.survey_job import SurveyJobAlgorithm
from ..algorithms.directional_dwt import DirectionalDwtAlgorithm
from ..algorithms.campaign_layout import CreateCampaignLayoutAlgorithm, ExportCampaignLayoutAlgorithm
from ..algorithms.map_sheet import ExportMagnetogramAlgorithm, ExportMapSheetAlgorithm
from ..algorithms.source_depth import EulerLayerAlgorithm, SpiLayerAlgorithm, WernerLayerAlgorithm
from ..algorithms.potential_structure import ConnectWormsAlgorithm
from ..algorithms.inversion_viewer import LoadInversionResultAlgorithm
from ..algorithms.lineaments import (LineamentsAlgorithm, WormingAlgorithm,
                                     WaveletsAlgorithm, AnisotropyAlgorithm)
from ..algorithms.bouguer import BouguerCorrectionAlgorithm
from ..algorithms.gravity_corrections import (
    AiryFFTAnomalyAlgorithm,
    AiryIsostaticAnomalyAlgorithm,
    AiryMohoAlgorithm,
    CompleteBouguerAnomalyAlgorithm,
    CurvatureCorrectionAlgorithm,
    FreeAirAnomalyAlgorithm,
    FreeAirCorrectionAlgorithm,
    LatitudeCorrectionAlgorithm,
    NormalGravityAlgorithm,
    SimpleBouguerAnomalyAlgorithm,
    TerrainCorrectionAlgorithm,
)
from ..algorithms.gravity_filters import LEGACY_FILTER_CLASSES
from ..algorithms.magnetic_filters import (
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
from ..algorithms.transforms import (
    DerivativeEastingAlgorithm,
    DerivativeNorthingAlgorithm,
    GaussianHighPassAlgorithm,
    GaussianLowPassAlgorithm,
    ReductionToPoleAlgorithm,
    UpwardContinuationAlgorithm,
)
from ..algorithms.spectral_filters import (
    ApparentSusceptibilityAlgorithm,
    DecorrugationAlgorithm,
    MatchedFilterAlgorithm,
    ButterworthBandPassAlgorithm,
    ButterworthHighPassAlgorithm,
    ButterworthLowPassAlgorithm,
    ButterworthNotchAlgorithm,
    CosineRolloffHighPassAlgorithm,
    CosineRolloffLowPassAlgorithm,
    DirectionalCosinePassAlgorithm,
    DirectionalCosineRejectAlgorithm,
    DownwardContinuationAlgorithm,
    FftDerivativeEastingAlgorithm,
    FftDerivativeNorthingAlgorithm,
    FftDerivativeUpwardAlgorithm,
    HorizontalIntegrationEastingAlgorithm,
    HorizontalIntegrationNorthingAlgorithm,
    IdealBandPassAlgorithm,
    IdealBandRejectAlgorithm,
    VerticalIntegrationAlgorithm,
    MagneticPseudogravityAlgorithm,
)
from ..algorithms.magnetic_transforms import (
    FieldDirectionTransformAlgorithm,
    ReductionToEquatorAlgorithm,
    ReductionToPoleIgrfAlgorithm,
    RtpTiltAlgorithm,
)
from ..algorithms.sinc_interpolation import SincInterpolationAlgorithm
from ..algorithms.survey_gridding import SurveyPointGriddingAlgorithm
from ..algorithms.spatial_filters import NinePointSmoothingAlgorithm, AutomaticGainControlAlgorithm, CircularMedianAlgorithm
from ..algorithms.line_leveling import CrossoverLevelingAlgorithm
from ..algorithms.microleveling import MicrolevelingAlgorithm
from ..algorithms.inversion import (
    GravityDensityInversionAlgorithm,
    JointGravityMagneticInversionAlgorithm,
    MagneticSusceptibilityInversionAlgorithm,
    MagneticVectorInversionAlgorithm,
)
from ..algorithms.radiometry import (
    RadiometryBackgroundAlgorithm,
    RadiometryCalibrationAlgorithm,
    RadiometryDeadTimeAlgorithm,
    RadiometryDespikeAlgorithm,
    RadiometryDoseRateAlgorithm,
    RadiometryFParameterAlgorithm,
    RadiometryHeightAlgorithm,
    RadiometryQcAlgorithm,
    RadiometryRatioAlgorithm,
    RadiometrySpectralUnmixAlgorithm,
    RadiometryTernaryAlgorithm,
)
from ..algorithms.radiometric_survey import RadiometricSurveyCorrectionAlgorithm
from ..algorithms.survey_corrections import (
    CoastalBouguerAlgorithm,
    GravitySurveyCorrectionAlgorithm,
    MagneticSurveyCorrectionAlgorithm,
)
from ..algorithms.equivalent_sources import EquivalentSourceContinuationAlgorithm
from ..algorithms.preprocessing import (
    AutomaticLagAlgorithm,
    BaseStationQcAlgorithm,
    DrapeDemQcAlgorithm,
    FlightLineQcAlgorithm,
    InterlineSpacingQcAlgorithm,
    MagneticIgrfRemovalAlgorithm,
    RepeatLineQcAlgorithm,
)


class TerraWorkbenchProvider(QgsProcessingProvider):
    """Expose gravity and magnetic algorithms through QGIS Processing."""

    def addAlgorithm(self, algorithm):
        # Also cover historical algorithms predating ProcessingAlgorithmBase.
        from functools import wraps
        from qgis.core import QgsProcessingException
        from ..ui.host_errors import host_error
        cls = type(algorithm)
        operation = cls.processAlgorithm
        if not getattr(operation, "_tw_localized", False):
            @wraps(operation)
            def localized(self, *args, **kwargs):
                try:
                    return operation(self, *args, **kwargs)
                except InterruptedError:
                    raise
                except Exception as error:
                    raise QgsProcessingException(host_error(error)) from error
            localized._tw_localized = True
            cls.processAlgorithm = localized
        return super().addAlgorithm(algorithm)

    def loadAlgorithms(self):
        self.addAlgorithm(DirectionalDwtAlgorithm())
        for algorithm in (LineamentsAlgorithm, WormingAlgorithm, WaveletsAlgorithm, AnisotropyAlgorithm, ConnectWormsAlgorithm):
            self.addAlgorithm(algorithm())
        self.addAlgorithm(NinePointSmoothingAlgorithm())
        self.addAlgorithm(CircularMedianAlgorithm())
        self.addAlgorithm(AutomaticGainControlAlgorithm())
        self.addAlgorithm(DzAlgorithm())
        self.addAlgorithm(Dz2Algorithm())
        self.addAlgorithm(ResidualEnhancementAlgorithm())
        self.addAlgorithm(ThdrAlgorithm())
        self.addAlgorithm(TiltAlgorithm())
        self.addAlgorithm(DirectionalHorizontalGradientAlgorithm())
        self.addAlgorithm(AnalyticSignalAlgorithm())
        self.addAlgorithm(TdxAlgorithm())
        self.addAlgorithm(ThetaMapAlgorithm())
        self.addAlgorithm(BouguerCorrectionAlgorithm())
        self.addAlgorithm(NormalGravityAlgorithm())
        self.addAlgorithm(LatitudeCorrectionAlgorithm())
        self.addAlgorithm(FreeAirCorrectionAlgorithm())
        self.addAlgorithm(FreeAirAnomalyAlgorithm())
        self.addAlgorithm(CurvatureCorrectionAlgorithm())
        self.addAlgorithm(SimpleBouguerAnomalyAlgorithm())
        self.addAlgorithm(TerrainCorrectionAlgorithm())
        self.addAlgorithm(CompleteBouguerAnomalyAlgorithm())
        self.addAlgorithm(AiryMohoAlgorithm())
        self.addAlgorithm(AiryIsostaticAnomalyAlgorithm())
        self.addAlgorithm(AiryFFTAnomalyAlgorithm())
        self.addAlgorithm(UpwardContinuationAlgorithm())
        self.addAlgorithm(GaussianLowPassAlgorithm())
        self.addAlgorithm(GaussianHighPassAlgorithm())
        self.addAlgorithm(ReductionToPoleAlgorithm())
        self.addAlgorithm(DerivativeEastingAlgorithm())
        self.addAlgorithm(DerivativeNorthingAlgorithm())
        self.addAlgorithm(ButterworthLowPassAlgorithm())
        self.addAlgorithm(ButterworthHighPassAlgorithm())
        self.addAlgorithm(ButterworthBandPassAlgorithm())
        self.addAlgorithm(ButterworthNotchAlgorithm())
        self.addAlgorithm(IdealBandPassAlgorithm())
        self.addAlgorithm(IdealBandRejectAlgorithm())
        self.addAlgorithm(CosineRolloffLowPassAlgorithm())
        self.addAlgorithm(CosineRolloffHighPassAlgorithm())
        self.addAlgorithm(DirectionalCosinePassAlgorithm())
        self.addAlgorithm(DirectionalCosineRejectAlgorithm())
        self.addAlgorithm(DownwardContinuationAlgorithm())
        self.addAlgorithm(ApparentSusceptibilityAlgorithm())
        self.addAlgorithm(DecorrugationAlgorithm())
        self.addAlgorithm(MatchedFilterAlgorithm())
        self.addAlgorithm(FftDerivativeEastingAlgorithm())
        self.addAlgorithm(FftDerivativeNorthingAlgorithm())
        self.addAlgorithm(FftDerivativeUpwardAlgorithm())
        self.addAlgorithm(HorizontalIntegrationEastingAlgorithm())
        self.addAlgorithm(HorizontalIntegrationNorthingAlgorithm())
        self.addAlgorithm(VerticalIntegrationAlgorithm())
        self.addAlgorithm(MagneticPseudogravityAlgorithm())
        self.addAlgorithm(ReductionToPoleIgrfAlgorithm())
        self.addAlgorithm(RtpTiltAlgorithm())
        self.addAlgorithm(ReductionToEquatorAlgorithm())
        self.addAlgorithm(FieldDirectionTransformAlgorithm())
        self.addAlgorithm(SurveyPointGriddingAlgorithm())
        self.addAlgorithm(SincInterpolationAlgorithm())
        self.addAlgorithm(CrossoverLevelingAlgorithm())
        self.addAlgorithm(MicrolevelingAlgorithm())
        self.addAlgorithm(GravityDensityInversionAlgorithm())
        self.addAlgorithm(LoadInversionResultAlgorithm())
        self.addAlgorithm(EulerLayerAlgorithm())
        self.addAlgorithm(WernerLayerAlgorithm())
        self.addAlgorithm(SpiLayerAlgorithm())
        self.addAlgorithm(CreateCampaignLayoutAlgorithm())
        self.addAlgorithm(ExportCampaignLayoutAlgorithm())
        self.addAlgorithm(ExportMapSheetAlgorithm())
        self.addAlgorithm(ExportMagnetogramAlgorithm())
        self.addAlgorithm(MagneticSusceptibilityInversionAlgorithm())
        self.addAlgorithm(MagneticVectorInversionAlgorithm())
        self.addAlgorithm(JointGravityMagneticInversionAlgorithm())
        self.addAlgorithm(RadiometryRatioAlgorithm())
        self.addAlgorithm(RadiometryTernaryAlgorithm())
        self.addAlgorithm(RadiometryDoseRateAlgorithm())
        self.addAlgorithm(RadiometryFParameterAlgorithm())
        self.addAlgorithm(RadiometryQcAlgorithm())
        self.addAlgorithm(RadiometryDespikeAlgorithm())
        self.addAlgorithm(RadiometryDeadTimeAlgorithm())
        self.addAlgorithm(RadiometryBackgroundAlgorithm())
        self.addAlgorithm(RadiometryHeightAlgorithm())
        self.addAlgorithm(RadiometryCalibrationAlgorithm())
        self.addAlgorithm(RadiometrySpectralUnmixAlgorithm())
        self.addAlgorithm(RadiometricSurveyCorrectionAlgorithm())
        self.addAlgorithm(MagneticSurveyCorrectionAlgorithm())
        self.addAlgorithm(GravitySurveyCorrectionAlgorithm())
        self.addAlgorithm(CoastalBouguerAlgorithm())
        self.addAlgorithm(MagneticIgrfRemovalAlgorithm())
        self.addAlgorithm(FlightLineQcAlgorithm())
        self.addAlgorithm(RepeatLineQcAlgorithm())
        self.addAlgorithm(AutomaticLagAlgorithm())
        self.addAlgorithm(BaseStationQcAlgorithm())
        self.addAlgorithm(InterlineSpacingQcAlgorithm())
        self.addAlgorithm(DrapeDemQcAlgorithm())
        self.addAlgorithm(EquivalentSourceContinuationAlgorithm())
        self.addAlgorithm(SurveyJobAlgorithm())
        for algorithm in LEGACY_FILTER_CLASSES:
            self.addAlgorithm(algorithm())

    def id(self):
        return "terraworkbench"

    def name(self):
        return "TerraWorkbench"

    def longName(self):
        return "TerraWorkbench — Geophysical Processing"

    def icon(self):
        return QIcon(os.path.join(os.path.dirname(os.path.dirname(__file__)), "assets/branding/terraworkbench-icon.png"))

    def versionInfo(self):
        return plugin_version()
