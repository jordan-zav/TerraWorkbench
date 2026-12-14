"""Derivatives and products of regular potential-field grids."""

from qgis.core import QgsProcessingParameterEnum, QgsProcessingParameterNumber

from ..terraworkbench_core.harmonica_filters import harmonica_product, harmonica_tilt
from ..terraworkbench_core.spectral import tilt_from_prepared_grid
from .transforms import DerivativeUpwardAlgorithm, PotentialFieldTransformBase
from ..qgis_plugin.qgis_compat import PROCESSING_NUMBER_DOUBLE
from ..ui.i18n import text


class PotentialFieldFilterBase(PotentialFieldTransformBase):
    """Common metadata for potential-field derivative products."""
    processing_domain = "MIXED / SPATIAL + FREQUENCY"

    raster_group = ("field_derivatives", "Derivatives and edge enhancement")

    def initAlgorithm(self, config=None):
        self.add_raster_parameters()


class DzAlgorithm(DerivativeUpwardAlgorithm):
    fixed_order = 1

    def name(self):
        return "first_vertical_derivative"

    def displayName(self):
        return text("1VD — First vertical derivative", "1VD — Primera derivada vertical",
                    "1VD — Primeira derivada vertical")


class Dz2Algorithm(DerivativeUpwardAlgorithm):
    fixed_order = 2

    def name(self):
        return "second_vertical_derivative"

    def displayName(self):
        return text("2VD — Second vertical derivative", "2VD — Segunda derivada vertical",
                    "2VD — Segunda derivada vertical")


class ResidualEnhancementAlgorithm(PotentialFieldFilterBase):
    HEIGHT = "HEIGHT"
    output_description = "RS residual enhancement"
    processing_domain = "FREQUENCY / FOURIER"

    raster_group = ("field_separation", "Regional–residual separation")

    def name(self):
        return "continuation_residual"

    def displayName(self):
        return text("Residual — Field minus upward continuation",
                    "Residual — Campo menos continuación ascendente",
                    "Residual — Campo menos continuação ascendente")

    def initAlgorithm(self, config=None):
        super().initAlgorithm(config)
        self.addParameter(
            QgsProcessingParameterNumber(
                self.HEIGHT,
                self.tr("Upward-continuation distance (CRS units)"),
                type=PROCESSING_NUMBER_DOUBLE,
                defaultValue=500.0,
                minValue=0.000001,
            )
        )

    def calculate(self, harmonica, data, parameters, context):
        height = self.parameterAsDouble(parameters, self.HEIGHT, context)
        return harmonica_product(data, "residual", backend=harmonica, height=height)


class ThdrAlgorithm(PotentialFieldFilterBase):
    unit_order = 1
    output_description = "THDR total horizontal derivative"
    processing_domain = "SPATIAL / FINITE DIFFERENCE"

    def name(self):
        return "total_horizontal_derivative"

    def displayName(self):
        return text("THDR — Total horizontal derivative",
                    "THDR — Derivada horizontal total",
                    "THDR — Derivada horizontal total")

    def calculate(self, harmonica, data, parameters, context):
        return harmonica_product(data, "thdr", backend=harmonica)


class TiltAlgorithm(PotentialFieldFilterBase):
    unit_order = None
    output_description = "Tilt angle in degrees"
    VERTICAL_POSITIVE = "VERTICAL_POSITIVE"
    HORIZONTAL_METHOD = "HORIZONTAL_METHOD"
    LOWPASS = "LOWPASS"

    def initAlgorithm(self, config=None):
        super().initAlgorithm(config)
        self.addParameter(QgsProcessingParameterEnum(
            self.VERTICAL_POSITIVE,
            text("Vertical sign convention", "Convención de signo vertical",
                 "Convenção de sinal vertical"),
            options=[
                text("Positive upward (historical)", "Positivo hacia arriba (histórico)",
                     "Positivo para cima (histórico)"),
                text("Positive downward (matches CGG Tilt)", "Positivo hacia abajo (como el Tilt de CGG)",
                     "Positivo para baixo (como o Tilt da CGG)"),
            ],
            defaultValue=0,
        ))
        self.addParameter(QgsProcessingParameterEnum(
            self.HORIZONTAL_METHOD,
            text("Tilt X/Y derivatives", "Derivadas X/Y del Tilt", "Derivadas X/Y do Tilt"),
            options=[text("Harmonica (historical)", "Harmonica (histórico)", "Harmonica (histórico)"),
                     "FFT",
                     text("Central differences", "Diferencias centrales", "Diferenças centrais")],
            defaultValue=0,
        ))
        self.addParameter(QgsProcessingParameterNumber(
            self.LOWPASS,
            text("Tilt Butterworth cutoff (m, 0 = off)",
                 "Corte Butterworth para Tilt (m, 0 = desactivado)",
                 "Corte Butterworth para Tilt (m, 0 = desativado)"),
            type=PROCESSING_NUMBER_DOUBLE, defaultValue=0., minValue=0.,
        ))

    processing_domain = "MIXED OR FREQUENCY / CONFIGURABLE"

    def name(self):
        return "tilt"

    def displayName(self):
        return text("TDR — Tilt",
                    "TDR — Tilt",
                    "TDR — Tilt")

    def technicalHelpString(self):
        return text(
            "Computes signed tilt in degrees from a regular projected potential-field grid. Choose the vertical sign convention used by the reference you are comparing.",
            "Calcula el Tilt con signo en grados a partir de una grilla regular proyectada de campo potencial. Elige la convención de signo vertical de la referencia que vas a comparar.",
            "Calcula o Tilt com sinal em graus a partir de uma grade regular projetada de campo potencial. Escolha a convenção de sinal vertical da referência que você vai comparar.",
        )

    def calculate(self, harmonica, data, parameters, context):
        method, cutoff, positive_down = self.tilt_settings(parameters, context)
        return harmonica_tilt(data, backend=harmonica, horizontal_method=method,
                              cutoff=cutoff, positive_down=positive_down)

    def tilt_settings(self, parameters, context):
        return (self.parameterAsEnum(parameters, self.HORIZONTAL_METHOD, context),
                self.parameterAsDouble(parameters, self.LOWPASS, context),
                self.parameterAsEnum(parameters, self.VERTICAL_POSITIVE, context) == 1)

    def uses_prepared_grid(self, parameters, context):
        method, cutoff, _ = self.tilt_settings(parameters, context)
        return method != 0 or cutoff > 0.0

    def calculate_prepared(self, values, frequencies, dy, dx, parameters, context):
        method, cutoff, positive_down = self.tilt_settings(parameters, context)
        return tilt_from_prepared_grid(values, *frequencies, dy, dx,
                                       central_xy=method != 1, cutoff=cutoff,
                                       positive_down=positive_down)


class DirectionalHorizontalGradientAlgorithm(PotentialFieldFilterBase):
    unit_order = 1
    AZIMUTH = "AZIMUTH"
    output_description = "Directional horizontal gradient"
    processing_domain = "SPATIAL / FINITE DIFFERENCE"

    def name(self):
        return "directional_horizontal_gradient"

    def displayName(self):
        return text("Directional horizontal derivative",
                    "Derivada horizontal direccional",
                    "Derivada horizontal direcional")

    def initAlgorithm(self, config=None):
        super().initAlgorithm(config)
        self.addParameter(
            QgsProcessingParameterNumber(
                self.AZIMUTH,
                self.tr("Azimuth clockwise from grid north (degrees)"),
                type=PROCESSING_NUMBER_DOUBLE,
                defaultValue=45.0,
                minValue=0.0,
                maxValue=360.0,
            )
        )

    def calculate(self, harmonica, data, parameters, context):
        azimuth = self.parameterAsDouble(parameters, self.AZIMUTH, context)
        return harmonica_product(data, "directional", backend=harmonica, azimuth=azimuth)


class AnalyticSignalAlgorithm(PotentialFieldFilterBase):
    unit_order = 1
    output_description = "TGA total gradient amplitude (analytic signal)"

    def initAlgorithm(self, config=None):
        super().initAlgorithm(config)
        label = self.tr("TGA — Total gradient amplitude (analytic signal)")
        self.parameterDefinition(self.OUTPUT).setDescription(label)
        self.outputDefinition(self.OUTPUT).setDescription(label)

    def name(self):
        return "total_gradient_amplitude"

    def displayName(self):
        return text("TGA / AS — Total gradient amplitude (analytic signal)",
                    "TGA / AS — Amplitud del gradiente total (señal analítica)",
                    "TGA / AS — Amplitude do gradiente total (sinal analítico)")

    def calculate(self, harmonica, data, parameters, context):
        return harmonica_product(data, "amplitude", backend=harmonica)


class TdxAlgorithm(PotentialFieldFilterBase):
    unit_order = None
    output_description = "TDX horizontal tilt angle in degrees"

    def name(self):
        return "horizontal_tilt"

    def displayName(self):
        return text("TDX — Horizontal tilt angle",
                    "TDX — Ángulo de inclinación horizontal",
                    "TDX — Ângulo de inclinação horizontal")

    def calculate(self, harmonica, data, parameters, context):
        return harmonica_product(data, "tdx", backend=harmonica)


class ThetaMapAlgorithm(PotentialFieldFilterBase):
    unit_order = None
    output_description = "Theta map angle in degrees"

    def name(self):
        return "theta_angle"

    def displayName(self):
        return text("Theta map — Theta angle",
                    "Mapa theta — Ángulo theta",
                    "Mapa theta — Ângulo theta")

    def calculate(self, harmonica, data, parameters, context):
        return harmonica_product(data, "theta", backend=harmonica)
