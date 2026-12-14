"""Configurable two-dimensional Fourier-domain filters."""

from __future__ import annotations

import numpy as np

from ..ui.i18n import text
from qgis.core import QgsProcessingException, QgsProcessingParameterNumber

from .base import RasterAlgorithmBase
from ..terraworkbench_core.magmap_filters import (
    susceptibility_transfer, decorrugation_transfer, matched_layer_model, matched_transfer,
)
from ..qgis_plugin.qgis_compat import PROCESSING_NUMBER_DOUBLE, PROCESSING_NUMBER_INTEGER
from ..qgis_plugin.raster_io import restore_raster_order, to_regular_data_array, write_geotiff
from ..compat.spectral import (
    complement_transfer,
    derivative_transfer,
    pseudogravity_transfer,
    apply_transfer,
    butterworth_bandpass,
    butterworth_highpass,
    butterworth_lowpass,
    cosine_rolloff_lowpass,
    directional_cosine,
    finish_fft_grid,
    frequency_grid,
    ideal_bandpass,
    integration_transfer,
    prepare_fft_grid,
    stabilized_downward_continuation,
    vertical_integration_transfer,
)


class SpectralFilterBase(RasterAlgorithmBase):
    """Base class for explicitly defined FFT transfer functions."""

    output_description = "TerraWorkbench spectral result"
    processing_domain = "FREQUENCY / FOURIER"
    implementation_details = (
        ("Numerical backend", "TerraWorkbench Fourier engine using NumPy FFT"),
        ("Host and raster I/O", "QGIS Processing and GDAL"),
    )
    restore_trend_default = False
    DETREND_ORDER = "FFT_DETREND_ORDER"
    PADDING_PERCENT = "FFT_PADDING_PERCENT"
    TAPER_PERCENT = "FFT_TAPER_PERCENT"
    RESTORE_TREND = "FFT_RESTORE_TREND"

    raster_group = ("fft_spectral_filters", "Frequency-domain spectral filters")

    def initAlgorithm(self, config=None):
        self.add_raster_parameters()
        self.add_preprocessing_parameters()
        self.add_filter_parameters()

    def add_preprocessing_parameters(self):
        self.addParameter(
            QgsProcessingParameterNumber(
                self.DETREND_ORDER,
                self.tr("FFT detrend: -1 = none, 0 = mean, 1 = plane"),
                type=PROCESSING_NUMBER_INTEGER,
                defaultValue=1,
                minValue=-1,
                maxValue=1,
            )
        )
        self.addParameter(
            QgsProcessingParameterNumber(
                self.PADDING_PERCENT,
                self.tr("FFT reflected padding per side (% of grid size)"),
                type=PROCESSING_NUMBER_DOUBLE,
                defaultValue=25.0,
                minValue=0.0,
                maxValue=100.0,
            )
        )
        self.addParameter(
            QgsProcessingParameterNumber(
                self.TAPER_PERCENT,
                self.tr("FFT taper across padded margin (%)"),
                type=PROCESSING_NUMBER_DOUBLE,
                defaultValue=100.0,
                minValue=0.0,
                maxValue=100.0,
            )
        )
        self.addParameter(
            QgsProcessingParameterNumber(
                self.RESTORE_TREND,
                self.tr("Restore removed trend: 0 = no, 1 = yes"),
                type=PROCESSING_NUMBER_INTEGER,
                defaultValue=1 if self.restore_trend_default else 0,
                minValue=0,
                maxValue=1,
            )
        )

    def preprocessing_values(self, parameters, context):
        return (
            self.parameterAsInt(parameters, self.DETREND_ORDER, context),
            self.parameterAsDouble(parameters, self.PADDING_PERCENT, context),
            self.parameterAsDouble(parameters, self.TAPER_PERCENT, context),
            self.parameterAsInt(parameters, self.RESTORE_TREND, context) == 1,
        )

    def add_filter_parameters(self):
        pass

    def transfer(self, k_east, k_north, radial, parameters, context):
        raise NotImplementedError

    def prepare(self, grid, parameters, context, feedback):
        del grid, parameters, context, feedback

    def finalize_values(self, values, source_values, parameters, context):
        return values

    def processAlgorithm(self, parameters, context, feedback):
        grid = self.input_grid(parameters, context, require_projected=True)
        orientation = to_regular_data_array(grid, fill_missing=True)
        self.prepare(grid, parameters, context, feedback)
        data = orientation.data
        northing = np.asarray(data.coords["northing"])
        easting = np.asarray(data.coords["easting"])
        spacing_northing = abs(float(northing[1] - northing[0]))
        spacing_easting = abs(float(easting[1] - easting[0]))
        detrend, padding, taper, restore_trend = self.preprocessing_values(
            parameters, context
        )
        prepared, fft_state = prepare_fft_grid(
            data.values, detrend, padding, taper
        )
        feedback.pushInfo(
            f"FFT preprocessing: detrend={detrend}, padding={padding:g}%, "
            f"taper={taper:g}%, restore_trend={int(restore_trend)}."
        )
        feedback.setProgress(15)
        k_east, k_north, radial = frequency_grid(
            prepared.shape, spacing_northing, spacing_easting
        )
        try:
            response = self.transfer(k_east, k_north, radial, parameters, context)
        except (OverflowError, ValueError) as error:
            raise QgsProcessingException(str(error)) from error
        if not np.isfinite(response).all():
            raise QgsProcessingException(
                "The spectral transfer function is not finite."
            )
        feedback.setProgress(45)
        filtered = finish_fft_grid(
            apply_transfer(prepared, response), fft_state, restore_trend
        )
        values = self.finalize_values(restore_raster_order(filtered, orientation), grid.values, parameters, context)
        feedback.setProgress(85)
        output = self.output_path(parameters, context)
        write_geotiff(output, values, grid, self.output_description, output_nodata=float("nan"))
        feedback.setProgress(100)
        return {self.OUTPUT: output}

    def technicalHelpString(self):
        return text(
            "Applies a 2D Fourier transfer function to an evenly spaced, unrotated projected raster. Missing cells are nearest-filled for calculation and masked again in the output. FFT controls set detrending, reflected padding, taper and optional trend restoration.",
            "Aplica una función de transferencia de Fourier 2D a un ráster regular proyectado sin rotación. Los huecos se rellenan por vecino más cercano durante el cálculo y se vuelven a enmascarar en la salida. Los controles FFT ajustan la eliminación de tendencia, el relleno por reflexión, la transición gradual y la restitución opcional de la tendencia.",
            "Aplica uma função de transferência de Fourier 2D a um raster regular projetado sem rotação. As lacunas são preenchidas pelo vizinho mais próximo durante o cálculo e voltam a ser mascaradas na saída. Os controles FFT definem a remoção de tendência, o preenchimento por reflexão, a transição gradual e a restauração opcional da tendência.",
        )


class NumericMagmapBase(SpectralFilterBase):
    """Small numeric-only definitions shared by panel, preview and Processing."""

    parameters_spec = ()
    filter_id = ""
    title = ""
    help_text = ""

    def name(self):
        return self.filter_id

    def displayName(self):
        return self.tr(self.title)

    def technicalHelpString(self):
        return self.tr(self.help_text) + "\n\n" + super().technicalHelpString()

    def add_filter_parameters(self):
        for key, label, default, minimum, maximum, integer in self.parameters_spec:
            self.addParameter(QgsProcessingParameterNumber(
                key, self.tr(label), type=PROCESSING_NUMBER_INTEGER if integer else PROCESSING_NUMBER_DOUBLE,
                defaultValue=default, minValue=minimum, maxValue=maximum))

    def numbers(self, parameters, context):
        return [self.parameterAsInt(parameters, key, context) if integer
                else self.parameterAsDouble(parameters, key, context)
                for key, _, _, _, _, integer in self.parameters_spec]


class ApparentSusceptibilityAlgorithm(NumericMagmapBase):
    raster_group = ("magnetic_field_direction", "Magnetic field transformations")
    filter_id = "apparent_susceptibility"
    title = "Apparent magnetic susceptibility (SI)"
    output_description = "Apparent susceptibility contrast (SI)"
    help_text = (
        "Induced finite-layer model: chi(k)=2 exp(k h) T_RTP(k)/[F (1-exp(-k t))], "
        "k in rad/m, F in nT, t=1 m by default. Input RTP: inclination 90, declination 0; "
        "TMI: supply grid-north field angles for internal RTP. Output is SI contrast with zero mean. "
        "Use for a known flat source layer; remanence, unknown thickness and low inclinations bias results. "
        "Downward and RTP gains are capped separately. Blakely (1995), Potential Theory in Gravity and Magnetic Applications."
    )
    parameters_spec = (
        ("FIELD_NT", "Total field intensity (nT)", 50000., 0.001, 1e7, False),
        ("SOURCE_DEPTH", "Source layer depth below observation plane (m)", 0., 0., 1e6, False),
        ("THICKNESS", "Source layer thickness (m)", 1., 0.001, 1e6, False),
        ("INCLINATION", "Input field inclination (degrees, RTP = 90)", 90., -90., 90., False),
        ("DECLINATION", "Input field declination from grid north (degrees)", 0., -360., 360., False),
        ("MAX_GAIN", "Maximum spectral gain (stabilization)", 100., 1.000001, 1e6, False),
    )

    def transfer(self, k_east, k_north, radial, parameters, context):
        return susceptibility_transfer(k_east, k_north, radial, *self.numbers(parameters, context))


class DecorrugationAlgorithm(NumericMagmapBase):
    raster_group = ("directional_filters", "Directional filters")
    filter_id = "decorrugation"
    title = "Decorrugation (flight-line stripes)"
    restore_trend_default = True
    help_text = (
        "H=1-B_HP(k) C(delta), where C=cos(pi delta/(2 w))^2 inside angular half-width w "
        "about the flight-line normal and zero outside. Azimuth is clockwise from grid north. "
        "Use to suppress short-wavelength acquisition stripes parallel to flight lines. "
        "Inspect the removed component: parallel geological features may also be lost."
    )
    parameters_spec = (
        ("LINE_AZIMUTH", "Flight-line azimuth from grid north (degrees)", 0., -360., 360., False),
        ("CUTOFF_WAVELENGTH", "High-pass cutoff wavelength (m)", 1000., 0.001, 1e9, False),
        ("ORDER", "Butterworth order", 4, 1, 20, True),
        ("ANGULAR_WIDTH", "Directional cosine angular half-width (degrees)", 15., 0.001, 90., False),
    )

    def transfer(self, k_east, k_north, radial, parameters, context):
        return decorrugation_transfer(k_east, k_north, radial, *self.numbers(parameters, context))


class MatchedFilterAlgorithm(NumericMagmapBase):
    supports_combined_fft = False
    raster_group = ("field_separation", "Regional–residual separation")
    filter_id = "matched_filter"
    title = "Matched filter (shallow / deep layer)"
    help_text = (
        "P_j=A_j exp(-2 k h_j); H_j=P_j/(P_shallow+P_deep). "
        "Positive layer powers are fitted to the radial spectrum. Zero depths request linear "
        "log-power fits to its high/low thirds; inspect those statistical depths before interpretation. "
        "Use for regional/residual separation of independent source ensembles. "
        "Overlapping spectra and correlated geology prevent exact separation. "
        "Spector and Grant (1970), doi:10.1190/1.1440092; Syberg (1972), doi:10.1111/j.1365-2478.1972.tb00619.x."
    )
    parameters_spec = (
        ("SHALLOW_DEPTH", "Shallow layer depth (m; 0 = estimate)", 0., 0., 1e6, False),
        ("DEEP_DEPTH", "Deep layer depth (m; 0 = estimate)", 0., 0., 1e6, False),
        ("COMPONENT", "Output layer: 0 = shallow, 1 = deep", 0, 0, 1, True),
    )

    def prepare(self, grid, parameters, context, feedback):
        data = to_regular_data_array(grid, fill_missing=True).data
        spacing = (abs(float(data.northing[1]-data.northing[0])),
                   abs(float(data.easting[1]-data.easting[0])))
        shallow, deep, _ = self.numbers(parameters, context)
        self._layer_model = matched_layer_model(data.values, spacing, shallow, deep)
        feedback.pushInfo(f"Matched layer model: {self._layer_model}")

    def transfer(self, k_east, k_north, radial, parameters, context):
        return matched_transfer(radial, self._layer_model, self.parameterAsInt(parameters, "COMPONENT", context))


class FftDerivativeBase(SpectralFilterBase):
    raster_group = ("field_derivatives", "Derivatives and edge enhancement")
    ORDER = "ORDER"
    component = None

    def add_filter_parameters(self):
        self.addParameter(
            QgsProcessingParameterNumber(
                self.ORDER,
                self.tr("Derivative order"),
                type=PROCESSING_NUMBER_INTEGER,
                defaultValue=1,
                minValue=1,
                maxValue=5,
            )
        )

    def transfer(self, k_east, k_north, radial, parameters, context):
        component = k_east if self.component == "easting" else k_north
        return derivative_transfer(
            component, self.parameterAsInt(parameters, self.ORDER, context)
        )


class FftDerivativeEastingAlgorithm(FftDerivativeBase):
    component = "easting"
    output_description = "FFT easting derivative"

    def name(self):
        return "fft_derivative_easting"

    def displayName(self):
        return self.tr("Derivative — easting (FFT)")


class FftDerivativeNorthingAlgorithm(FftDerivativeBase):
    component = "northing"
    output_description = "FFT northing derivative"

    def name(self):
        return "fft_derivative_northing"

    def displayName(self):
        return self.tr("Derivative — northing (FFT)")


class FftDerivativeUpwardAlgorithm(FftDerivativeBase):
    component = "upward"
    output_description = "FFT upward derivative"

    def name(self):
        return "fft_derivative_upward"

    def displayName(self):
        return self.tr("Vertical derivative, upward positive (configurable FFT)")

    def transfer(self, k_east, k_north, radial, parameters, context):
        return derivative_transfer(radial, self.parameterAsInt(parameters, self.ORDER, context), upward=True)


class WavelengthOrderBase(SpectralFilterBase):
    raster_group = ("wavelength_filters", "Wavelength filters")
    WAVELENGTH = "WAVELENGTH"
    ORDER = "ORDER"

    def add_filter_parameters(self):
        self.addParameter(
            QgsProcessingParameterNumber(
                self.WAVELENGTH,
                self.tr("Cutoff wavelength (CRS units)"),
                type=PROCESSING_NUMBER_DOUBLE,
                defaultValue=1000.0,
                minValue=0.000001,
            )
        )
        self.addParameter(
            QgsProcessingParameterNumber(
                self.ORDER,
                self.tr("Filter order"),
                type=PROCESSING_NUMBER_INTEGER,
                defaultValue=8,
                minValue=1,
                maxValue=64,
            )
        )

    def values(self, parameters, context):
        return (
            self.parameterAsDouble(parameters, self.WAVELENGTH, context),
            self.parameterAsInt(parameters, self.ORDER, context),
        )


class ButterworthLowPassAlgorithm(WavelengthOrderBase):
    output_description = "Butterworth low-pass field"
    restore_trend_default = True

    def name(self):
        return "butterworth_lowpass"

    def displayName(self):
        return self.tr("Butterworth low-pass")

    def transfer(self, k_east, k_north, radial, parameters, context):
        return butterworth_lowpass(radial, *self.values(parameters, context))


class ButterworthHighPassAlgorithm(WavelengthOrderBase):
    output_description = "Butterworth high-pass field"

    def name(self):
        return "butterworth_highpass"

    def displayName(self):
        return self.tr("Butterworth high-pass")

    def transfer(self, k_east, k_north, radial, parameters, context):
        return butterworth_highpass(radial, *self.values(parameters, context))


class WavelengthBandBase(SpectralFilterBase):
    raster_group = ("wavelength_filters", "Wavelength filters")
    LONG_WAVELENGTH = "LONG_WAVELENGTH"
    SHORT_WAVELENGTH = "SHORT_WAVELENGTH"

    def add_band_parameters(self):
        self.addParameter(
            QgsProcessingParameterNumber(
                self.LONG_WAVELENGTH,
                self.tr("Long wavelength cutoff (CRS units)"),
                type=PROCESSING_NUMBER_DOUBLE,
                defaultValue=5000.0,
                minValue=0.000001,
            )
        )
        self.addParameter(
            QgsProcessingParameterNumber(
                self.SHORT_WAVELENGTH,
                self.tr("Short wavelength cutoff (CRS units)"),
                type=PROCESSING_NUMBER_DOUBLE,
                defaultValue=1000.0,
                minValue=0.000001,
            )
        )

    def band_values(self, parameters, context):
        return (
            self.parameterAsDouble(parameters, self.LONG_WAVELENGTH, context),
            self.parameterAsDouble(parameters, self.SHORT_WAVELENGTH, context),
        )


class ButterworthBandBase(WavelengthBandBase):
    ORDER = "ORDER"

    def add_filter_parameters(self):
        self.add_band_parameters()
        self.addParameter(
            QgsProcessingParameterNumber(
                self.ORDER,
                self.tr("Filter order"),
                type=PROCESSING_NUMBER_INTEGER,
                defaultValue=8,
                minValue=1,
                maxValue=64,
            )
        )

    def response(self, radial, parameters, context):
        return butterworth_bandpass(
            radial,
            *self.band_values(parameters, context),
            self.parameterAsInt(parameters, self.ORDER, context),
        )


class ButterworthBandPassAlgorithm(ButterworthBandBase):
    output_description = "Butterworth band-pass field"

    def name(self):
        return "butterworth_bandpass"

    def displayName(self):
        return self.tr("Butterworth band-pass")

    def transfer(self, k_east, k_north, radial, parameters, context):
        return self.response(radial, parameters, context)


class ButterworthNotchAlgorithm(ButterworthBandBase):
    output_description = "Butterworth notch field"
    restore_trend_default = True

    def name(self):
        return "butterworth_notch"

    def displayName(self):
        return self.tr("Butterworth notch (band reject)")

    def transfer(self, k_east, k_north, radial, parameters, context):
        return complement_transfer(self.response(radial, parameters, context))


class IdealBandBase(WavelengthBandBase):
    def add_filter_parameters(self):
        self.add_band_parameters()

    def response(self, radial, parameters, context):
        return ideal_bandpass(radial, *self.band_values(parameters, context))

    def technicalHelpString(self):
        return super().technicalHelpString() + self.tr(
            " The abrupt cutoff may produce Gibbs ringing; prefer Butterworth when possible."
        )


class IdealBandPassAlgorithm(IdealBandBase):
    output_description = "Ideal band-pass field"

    def name(self):
        return "ideal_bandpass"

    def displayName(self):
        return self.tr("Ideal band-pass")

    def transfer(self, k_east, k_north, radial, parameters, context):
        return self.response(radial, parameters, context)


class IdealBandRejectAlgorithm(IdealBandBase):
    output_description = "Ideal band-reject field"
    restore_trend_default = True

    def name(self):
        return "ideal_band_reject"

    def displayName(self):
        return self.tr("Ideal band reject")

    def transfer(self, k_east, k_north, radial, parameters, context):
        return complement_transfer(self.response(radial, parameters, context))


class CosineRolloffBase(WavelengthBandBase):
    DEGREE = "DEGREE"

    def add_filter_parameters(self):
        self.add_band_parameters()
        self.addParameter(
            QgsProcessingParameterNumber(
                self.DEGREE,
                self.tr("Cosine degree"),
                type=PROCESSING_NUMBER_INTEGER,
                defaultValue=2,
                minValue=1,
                maxValue=64,
            )
        )

    def response(self, radial, parameters, context):
        return cosine_rolloff_lowpass(
            radial,
            *self.band_values(parameters, context),
            self.parameterAsInt(parameters, self.DEGREE, context),
        )


class CosineRolloffLowPassAlgorithm(CosineRolloffBase):
    output_description = "Cosine roll-off low-pass field"
    restore_trend_default = True

    def name(self):
        return "cosine_rolloff_lowpass"

    def displayName(self):
        return self.tr("Cosine roll-off low-pass")

    def transfer(self, k_east, k_north, radial, parameters, context):
        return self.response(radial, parameters, context)


class CosineRolloffHighPassAlgorithm(CosineRolloffBase):
    output_description = "Cosine roll-off high-pass field"

    def name(self):
        return "cosine_rolloff_highpass"

    def displayName(self):
        return self.tr("Cosine roll-off high-pass")

    def transfer(self, k_east, k_north, radial, parameters, context):
        return complement_transfer(self.response(radial, parameters, context))


class DirectionalCosineBase(SpectralFilterBase):
    raster_group = ("directional_filters", "Directional filters")
    AZIMUTH = "AZIMUTH"
    DEGREE = "DEGREE"

    def add_filter_parameters(self):
        self.addParameter(
            QgsProcessingParameterNumber(
                self.AZIMUTH,
                self.tr("Geological strike azimuth, clockwise from grid north (degrees)"),
                type=PROCESSING_NUMBER_DOUBLE,
                defaultValue=45.0,
                minValue=0.0,
                maxValue=180.0,
            )
        )
        self.addParameter(
            QgsProcessingParameterNumber(
                self.DEGREE,
                self.tr("Cosine degree"),
                type=PROCESSING_NUMBER_INTEGER,
                defaultValue=2,
                minValue=1,
                maxValue=64,
            )
        )

    def response(self, k_east, k_north, parameters, context):
        return directional_cosine(
            k_east,
            k_north,
            self.parameterAsDouble(parameters, self.AZIMUTH, context),
            self.parameterAsInt(parameters, self.DEGREE, context),
        )


class DirectionalCosinePassAlgorithm(DirectionalCosineBase):
    output_description = "Directional cosine pass field"


    def name(self):
        return "directional_cosine_pass"

    def displayName(self):
        return self.tr("Directional cosine — pass")

    def transfer(self, k_east, k_north, radial, parameters, context):
        return self.response(k_east, k_north, parameters, context)


class DirectionalCosineRejectAlgorithm(DirectionalCosineBase):
    output_description = "Directional cosine reject field"
    restore_trend_default = True


    def name(self):
        return "directional_cosine_reject"

    def displayName(self):
        return self.tr("Directional cosine — reject")

    def transfer(self, k_east, k_north, radial, parameters, context):
        return complement_transfer(self.response(k_east, k_north, parameters, context))


class DownwardContinuationAlgorithm(SpectralFilterBase):
    HEIGHT = "HEIGHT"
    LOWPASS_WAVELENGTH = "LOWPASS_WAVELENGTH"
    ORDER = "ORDER"
    MAX_GAIN = "MAX_GAIN"
    output_description = "Stabilized downward-continued field"
    restore_trend_default = True

    raster_group = ("field_continuation", "Field continuation")

    def name(self):
        return "downward_continuation"

    def displayName(self):
        return self.tr("Downward continuation — stabilized")

    def add_filter_parameters(self):
        for name, description, default, minimum in (
            (
                self.HEIGHT,
                "Downward-continuation distance (CRS units)",
                500.0,
                0.000001,
            ),
            (
                self.LOWPASS_WAVELENGTH,
                "Butterworth low-pass wavelength (CRS units)",
                750.0,
                0.000001,
            ),
            (self.MAX_GAIN, "Maximum spectral gain", 100.0, 1.000001),
        ):
            self.addParameter(
                QgsProcessingParameterNumber(
                    name,
                    self.tr(description),
                    type=PROCESSING_NUMBER_DOUBLE,
                    defaultValue=default,
                    minValue=minimum,
                )
            )
        self.addParameter(
            QgsProcessingParameterNumber(
                self.ORDER,
                self.tr("Butterworth order"),
                type=PROCESSING_NUMBER_INTEGER,
                defaultValue=8,
                minValue=1,
                maxValue=64,
            )
        )

    def transfer(self, k_east, k_north, radial, parameters, context):
        return stabilized_downward_continuation(
            radial,
            self.parameterAsDouble(parameters, self.HEIGHT, context),
            self.parameterAsDouble(parameters, self.LOWPASS_WAVELENGTH, context),
            self.parameterAsInt(parameters, self.ORDER, context),
            self.parameterAsDouble(parameters, self.MAX_GAIN, context),
        )

    def technicalHelpString(self):
        return super().technicalHelpString() + self.tr(
            " Downward continuation is inherently unstable and must not cross a "
            "potential-field source. This implementation applies a Butterworth "
            "low-pass taper and an explicit maximum-gain cap."
        )


class HorizontalIntegrationEastingAlgorithm(SpectralFilterBase):
    output_description = "Horizontal integration in easting"

    raster_group = ("field_integration", "Field integration")

    def name(self):
        return "horizontal_integration_easting"

    def displayName(self):
        return self.tr("Horizontal integration — easting")

    def transfer(self, k_east, k_north, radial, parameters, context):
        return integration_transfer(k_east, radial)


class HorizontalIntegrationNorthingAlgorithm(SpectralFilterBase):
    output_description = "Horizontal integration in northing"

    raster_group = ("field_integration", "Field integration")

    def name(self):
        return "horizontal_integration_northing"

    def displayName(self):
        return self.tr("Horizontal integration — northing")

    def transfer(self, k_east, k_north, radial, parameters, context):
        return integration_transfer(k_north, radial)


class VerticalIntegrationAlgorithm(SpectralFilterBase):
    output_description = "Vertical integration"

    raster_group = ("field_integration", "Field integration")

    def name(self):
        return "vertical_integration"

    def displayName(self):
        return self.tr("Vertical integration (downward-positive convention)")

    def transfer(self, k_east, k_north, radial, parameters, context):
        return vertical_integration_transfer(radial)


class MagneticPseudogravityAlgorithm(SpectralFilterBase):
    """Expose vertical integration as an explicitly constrained MAG product."""

    SCALE = "SCALE"
    output_description = "Scaled magnetic pseudogravity"
    processing_domain = "FREQUENCY / FOURIER"

    def name(self):
        return "magnetic_pseudogravity"

    def displayName(self):
        return self.tr("Magnetic pseudogravity — Vertical integration after phase correction")

    raster_group = ("magnetic_field_direction", "Magnetic field transformations")

    def add_filter_parameters(self):
        self.addParameter(QgsProcessingParameterNumber(
            self.SCALE, self.tr("Output scale factor (interpretive units)"),
            type=PROCESSING_NUMBER_DOUBLE, defaultValue=1.0,
        ))

    def transfer(self, k_east, k_north, radial, parameters, context):
        return pseudogravity_transfer(radial, self.parameterAsDouble(parameters, self.SCALE, context))
