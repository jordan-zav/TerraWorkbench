"""Derivatives and products of regular potential-field grids."""

import numpy as np
from qgis.core import (
    QgsProcessingParameterEnum, QgsProcessingParameterNumber, QgsProcessingParameterRasterDestination,
)

from ..terraworkbench_core.harmonica_filters import harmonica_product, harmonica_tilt
from ..terraworkbench_core.prepared_gradient import prepared_gradient
from ..terraworkbench_core.spectral import tilt_from_prepared_grid
from ..terraworkbench_core.tilt_noise_advice import tilt_noise_advice
from ..qgis_plugin.raster_io import nodata_mask, restore_raster_order, to_regular_data_array, write_geotiff
from .transforms import DerivativeUpwardAlgorithm, PotentialFieldTransformBase
from ..qgis_plugin.qgis_compat import PROCESSING_NUMBER_DOUBLE, PROCESSING_NUMBER_INTEGER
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


class PreparedGradientFilter(PotentialFieldFilterBase):
    """Opt-in FFT edge controls for products with historical defaults."""

    PREPARATION = "FFT_PREPARATION"
    DETREND = "FFT_DETREND_ORDER"
    PADDING = "FFT_PADDING_PERCENT"
    TAPER = "FFT_TAPER_PERCENT"
    TRANSITION = "FFT_TRANSITION_DISTANCE"
    EDGE = "FFT_EDGE_DISTANCE"

    def initAlgorithm(self, config=None):
        super().initAlgorithm(config)
        self.addParameter(QgsProcessingParameterEnum(
            self.PREPARATION, text("FFT preparation", "Preparación FFT", "Preparação FFT"),
            options=[
                text("Historical", "Histórica", "Histórica"),
                text("Reflected padding", "Extensión reflejada", "Extensão refletida"),
                text("Nearest extension with transition", "Extensión por vecino con transición",
                     "Extensão por vizinho com transição"),
            ], defaultValue=0,
        ))
        numbers = (
            (self.DETREND, text("FFT detrend (−1 none, 0 mean, 1 plane)",
                                 "Tendencia FFT (−1 ninguna, 0 media, 1 plano)",
                                 "Tendência FFT (−1 nenhuma, 0 média, 1 plano)"),
             1, -1, 1, PROCESSING_NUMBER_INTEGER),
            (self.PADDING, text("FFT padding per side (%)", "Extensión FFT por lado (%)",
                                 "Extensão FFT por lado (%)"), 25, 0, 100, PROCESSING_NUMBER_DOUBLE),
            (self.TAPER, text("Reflected margin taper (%)", "Transición del margen reflejado (%)",
                               "Transição da margem refletida (%)"), 100, 0, 100, PROCESSING_NUMBER_DOUBLE),
            (self.TRANSITION, text("Nearest-edge transition (CRS units)",
                                    "Transición por vecino (unidades del SRC)",
                                    "Transição por vizinho (unidades do SRC)"),
             6000, .001, 1e9, PROCESSING_NUMBER_DOUBLE),
            (self.EDGE, text("NoData edge exclusion (CRS units, 0 disables)",
                              "Exclusión de borde NoData (unidades del SRC, 0 desactiva)",
                              "Exclusão de borda NoData (unidades do SRC, 0 desativa)"),
             0, 0, 1e9, PROCESSING_NUMBER_DOUBLE),
        )
        for key, label, default, low, high, kind in numbers:
            self.addParameter(QgsProcessingParameterNumber(
                key, label, type=kind, defaultValue=default, minValue=low, maxValue=high,
            ))

    def orientation(self, grid, parameters, context):
        if self.parameterAsEnum(parameters, self.PREPARATION, context):
            return to_regular_data_array(grid, allow_missing=True)
        return super().orientation(grid, parameters, context)

    def gradient_product(self, data, harmonica, parameters, context, *, product, method=0, cutoff=0.,
                         positive_down=False):
        mode = self.parameterAsEnum(parameters, self.PREPARATION, context)
        if not mode:
            return harmonica_tilt(data, backend=harmonica, horizontal_method=method,
                                  cutoff=cutoff, positive_down=positive_down, product=product)
        transition = self.parameterAsDouble(parameters, self.TRANSITION, context) if mode == 2 else 0.
        values = prepared_gradient(
            data.values, data.easting.values, data.northing.values, product=product,
            detrend_order=self.parameterAsInt(parameters, self.DETREND, context),
            padding_percent=self.parameterAsDouble(parameters, self.PADDING, context),
            taper_percent=self.parameterAsDouble(parameters, self.TAPER, context),
            transition_distance=transition, edge_distance=self.parameterAsDouble(parameters, self.EDGE, context),
            horizontal_method=method, cutoff=cutoff, positive_down=positive_down, backend=harmonica,
        )
        return data.copy(data=values)

    def processAlgorithm(self, parameters, context, feedback):
        result = super().processAlgorithm(parameters, context, feedback)
        if self.parameterAsEnum(parameters, self.PREPARATION, context):
            from ..qgis_plugin.raster_io import read_raster_source

            output = read_raster_source(result[self.OUTPUT], 1)
            feedback.pushInfo(text("{used}/{available} cells after NoData and edge exclusion.",
                                   "{used}/{available} celdas tras excluir NoData y el borde.",
                                   "{used}/{available} células após excluir NoData e a borda.").format(
                                       used=int((~nodata_mask(output)).sum()), available=output.values.size,
                                   ))
        return result


class TiltAlgorithm(PreparedGradientFilter):
    unit_order = None
    output_description = "Tilt angle in degrees"
    NOISE_REVIEW = "NOISE_REVIEW"
    NOISE_SCALE = "NOISE_SCALE"
    CROSSOVER_RMS = "CROSSOVER_RMS"
    enable_noise_review = True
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
                text("Positive downward (Search Phase III)", "Positivo hacia abajo (Search Phase III)",
                     "Positivo para baixo (Search Phase III)"),
            ],
            defaultValue=0,
        ))
        self.addParameter(QgsProcessingParameterEnum(
            self.HORIZONTAL_METHOD,
            text("Tilt angle X/Y derivatives", "Derivadas X/Y del ángulo Tilt", "Derivadas X/Y do ângulo Tilt"),
            options=[text("Harmonica (historical)", "Harmonica (histórico)", "Harmonica (histórico)"),
                     "FFT",
                     text("Central differences", "Diferencias centrales", "Diferenças centrais")],
            defaultValue=0,
        ))
        self.addParameter(QgsProcessingParameterNumber(
            self.LOWPASS,
            text("Tilt angle Butterworth cutoff (m, 0 = off)",
                 "Corte Butterworth para ángulo Tilt (m, 0 = desactivado)",
                 "Corte Butterworth para ângulo Tilt (m, 0 = desativado)"),
            type=PROCESSING_NUMBER_DOUBLE, defaultValue=0., minValue=0.,
        ))
        if self.enable_noise_review:
            for key, label in (
                (self.NOISE_SCALE, text("Noise scale (field units per CRS unit, −1 = unset)",
                                        "Escala de ruido (unidades de campo por unidad del SRC, −1 = sin dato)",
                                        "Escala de ruído (unidades de campo por unidade do SRC, −1 = sem dado)")),
                (self.CROSSOVER_RMS, text("Crossover RMS (field units, −1 = unset)",
                                          "RMS de cruces (unidades de campo, −1 = sin dato)",
                                          "RMS de cruzamentos (unidades de campo, −1 = sem dado)")),
            ):
                self.addParameter(QgsProcessingParameterNumber(
                    key, label, type=PROCESSING_NUMBER_DOUBLE, defaultValue=-1., minValue=-1.,
                ))
            self.addParameter(QgsProcessingParameterRasterDestination(
                self.NOISE_REVIEW, text("Tilt angle noise review", "Revisión de ruido del Ángulo Tilt",
                                        "Revisão de ruído do Ângulo Tilt"),
                optional=True, createByDefault=False,
            ))

    def diagnostic_outputs(self, grid, orientation, harmonica, parameters, context, feedback):
        if not self.enable_noise_review or not parameters.get(self.NOISE_REVIEW):
            return {}
        scale = self.parameterAsDouble(parameters, self.NOISE_SCALE, context)
        rms = self.parameterAsDouble(parameters, self.CROSSOVER_RMS, context)
        if scale < 0 and rms < 0:
            feedback.pushInfo(text(
                "Noise review needs a noise scale or crossover RMS.",
                "La revisión de ruido requiere una escala de ruido o el RMS de cruces.",
                "A revisão de ruído requer uma escala de ruído ou o RMS de cruzamentos.",
            ))
            return {}
        method, cutoff, positive_down = self.tilt_settings(parameters, context)
        tga = self.gradient_product(orientation.data, harmonica, parameters, context, product="amplitude",
                                    method=method, cutoff=cutoff, positive_down=positive_down)
        values = np.where(nodata_mask(grid), np.nan, restore_raster_order(tga.values, orientation))
        cell = min(abs(grid.geotransform[1]), abs(grid.geotransform[5]))
        review, details = tilt_noise_advice(values, cell, noise_scale=scale if scale >= 0 else None,
                                            crossover_rms=rms if rms >= 0 else None)
        output = self.parameterAsOutputLayer(parameters, self.NOISE_REVIEW, context)
        write_geotiff(output, review, grid, "Tilt angle noise review", output_nodata=float("nan"), unit="1")
        feedback.pushInfo(text(
            "{flagged}/{cells} cells · noise scale {scale:.4g} (field units per CRS unit).",
            "{flagged}/{cells} celdas · escala de ruido {scale:.4g} (unidades de campo por unidad del SRC).",
            "{flagged}/{cells} células · escala de ruído {scale:.4g} (unidades de campo por unidade do SRC).",
        ).format(**details))
        if scale < 0:
            feedback.pushInfo(text("Orientative scale: crossover RMS divided by the smaller cell dimension.",
                                   "Escala orientativa: RMS de cruces dividido por la dimensión menor de la celda.",
                                   "Escala orientativa: RMS de cruzamentos dividido pela menor dimensão da célula."))
        return {self.NOISE_REVIEW: output}

    processing_domain = "MIXED OR FREQUENCY / CONFIGURABLE"

    def name(self):
        return "tilt"

    def displayName(self):
        return text("Tilt angle",
                    "Ángulo Tilt",
                    "Ângulo Tilt")

    def technicalHelpString(self):
        return text(
            "Computes signed tilt in degrees from a regular projected potential-field grid. Choose the vertical sign convention used by the reference you are comparing.",
            "Calcula el ángulo Tilt con signo en grados a partir de una grilla regular proyectada de campo potencial. Elige la convención de signo vertical de la referencia que vas a comparar.",
            "Calcula o ângulo Tilt com sinal em graus a partir de uma grade regular projetada de campo potencial. Escolha a convenção de sinal vertical da referência que você vai comparar.",
        )

    def calculate(self, harmonica, data, parameters, context):
        method, cutoff, positive_down = self.tilt_settings(parameters, context)
        return self.gradient_product(data, harmonica, parameters, context, product="tilt",
                                     method=method, cutoff=cutoff, positive_down=positive_down)

    def tilt_settings(self, parameters, context):
        return (self.parameterAsEnum(parameters, self.HORIZONTAL_METHOD, context),
                self.parameterAsDouble(parameters, self.LOWPASS, context),
                self.parameterAsEnum(parameters, self.VERTICAL_POSITIVE, context) == 1)

    def uses_prepared_grid(self, parameters, context):
        """Join the combined FFT stack only with the historical preparation."""
        method, cutoff, _ = self.tilt_settings(parameters, context)
        historical = self.parameterAsEnum(parameters, self.PREPARATION, context) == 0
        return historical and (method != 0 or cutoff > 0.0)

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


class AnalyticSignalAlgorithm(PreparedGradientFilter):
    unit_order = 1
    output_description = "TGA total gradient amplitude"

    def initAlgorithm(self, config=None):
        super().initAlgorithm(config)
        label = self.tr("TGA — Total gradient amplitude")
        self.parameterDefinition(self.OUTPUT).setDescription(label)
        self.outputDefinition(self.OUTPUT).setDescription(label)

    def name(self):
        return "total_gradient_amplitude"

    def displayName(self):
        return text("TGA — Total gradient amplitude",
                    "TGA — Amplitud del gradiente total",
                    "TGA — Amplitude do gradiente total")

    def calculate(self, harmonica, data, parameters, context):
        return self.gradient_product(data, harmonica, parameters, context, product="amplitude")


class TdxAlgorithm(PotentialFieldFilterBase):
    unit_order = None
    output_description = "TDX horizontal tilt angle in degrees"

    def name(self):
        return "horizontal_tilt"

    def displayName(self):
        return text("TDX — Horizontal tilt angle",
                    "TDX — Ángulo Tilt horizontal",
                    "TDX — Ângulo Tilt horizontal")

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
