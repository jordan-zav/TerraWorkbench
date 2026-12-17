"""FFT grid transformations backed by Harmonica."""

from dataclasses import replace

from qgis.core import (
    QgsCoordinateReferenceSystem, QgsProcessingException, QgsProcessingParameterNumber, QgsUnitTypes,
)

from .base import RasterAlgorithmBase
from ..ui.i18n import text
from ..compat.spectral import set_rtp_mean
from ..terraworkbench_core.field_units import potential_field_unit
from ..terraworkbench_core.harmonica_filters import apply_harmonica_filter
from ..qgis_plugin.dependencies import import_harmonica
from ..qgis_plugin.qgis_compat import PROCESSING_NUMBER_DOUBLE, PROCESSING_NUMBER_INTEGER
from ..qgis_plugin.raster_io import (
    restore_raster_order,
    to_regular_data_array,
    write_geotiff,
)


class HarmonicaTransformBase(RasterAlgorithmBase):
    """Base class for complete regular-grid transformations."""

    output_description = "TerraWorkbench result"
    writes_field_unit = False
    processing_domain = "SPATIAL / CELLWISE GRID"
    implementation_details = (
        ("Numerical backend", "Harmonica >=0.7,<0.8 with NumPy/xarray grids"),
        ("Host and raster I/O", "QGIS Processing and GDAL"),
    )

    def calculate(self, harmonica, data, parameters, context):
        raise NotImplementedError

    def orientation(self, grid, parameters, context):
        return to_regular_data_array(grid, fill_missing=True)

    def finalize_values(self, values, source_values, parameters, context):
        return values

    def result_grid(self, grid, parameters, context):
        return grid

    def diagnostic_outputs(self, grid, orientation, harmonica, parameters, context, feedback):
        return {}

    def processAlgorithm(self, parameters, context, feedback):
        grid = self.input_grid(parameters, context, require_projected=True)
        feedback.setProgress(10)
        orientation = self.orientation(grid, parameters, context)
        harmonica = import_harmonica()
        feedback.setProgress(25)
        result = self.calculate(harmonica, orientation.data, parameters, context)
        values = self.finalize_values(restore_raster_order(result.values, orientation), grid.values, parameters, context)
        feedback.setProgress(85)
        output = self.output_path(parameters, context)
        grid = self.result_grid(grid, parameters, context)
        write_geotiff(output, values, grid, self.output_description, output_nodata=float("nan"),
                      unit=grid.unit if self.writes_field_unit else None)
        diagnostics = self.diagnostic_outputs(grid, orientation, harmonica, parameters, context, feedback)
        feedback.setProgress(100)
        return {self.OUTPUT: output, **diagnostics}

    def technicalHelpString(self):
        return text(
            "Use an evenly spaced, unrotated raster in a projected CRS. Missing cells are filled by nearest neighbor during calculation, then masked again in the output.",
            "Use un ráster regular sin rotación en un SRC proyectado. Durante el cálculo los huecos se rellenan por vecino más cercano y se vuelven a enmascarar en la salida.",
            "Use um raster regular sem rotação em um SRC projetado. Durante o cálculo as lacunas são preenchidas pelo vizinho mais próximo e voltam a ser mascaradas na saída.",
        )


class PotentialFieldTransformBase(HarmonicaTransformBase):
    """Write the result unit derived from the selected raster band and CRS."""
    writes_field_unit = True
    unit_order = 0

    def result_grid(self, grid, parameters, context):
        length_unit = ""
        if grid.projection:
            crs = QgsCoordinateReferenceSystem()
            crs.createFromWkt(grid.projection)
            if crs.isValid():
                length_unit = QgsUnitTypes.toAbbreviatedString(crs.mapUnits())
        unit = self.result_unit(grid.unit, length_unit, parameters, context)
        return replace(grid, unit=unit, metadata=dict(grid.metadata, TW_UNIT=unit))

    def result_unit(self, unit, length_unit, parameters, context):
        return potential_field_unit(unit, self.unit_order, length_unit)


class UpwardContinuationAlgorithm(PotentialFieldTransformBase):
    default_height = 100.0
    HEIGHT = "HEIGHT"
    output_description = "Upward continued field"
    processing_domain = "FREQUENCY / FOURIER"

    raster_group = ("field_continuation", "Field continuation")

    def name(self):
        return "upward_continuation"

    def displayName(self):
        return self.tr("UC — Upward continuation")

    def initAlgorithm(self, config=None):
        self.add_raster_parameters()
        self.addParameter(
            QgsProcessingParameterNumber(
                self.HEIGHT,
                self.tr("Height displacement (CRS units)"),
                type=PROCESSING_NUMBER_DOUBLE,
                defaultValue=self.default_height,
                minValue=0.000001,
            )
        )

    def calculate(self, harmonica, data, parameters, context):
        height = self.parameterAsDouble(parameters, self.HEIGHT, context)
        return apply_harmonica_filter(
            data, "upward_continuation", backend=harmonica, height_displacement=height)


class GaussianFilterBase(PotentialFieldTransformBase):
    default_wavelength = 1000.0
    WAVELENGTH = "WAVELENGTH"

    def initAlgorithm(self, config=None):
        self.add_raster_parameters()
        self.addParameter(
            QgsProcessingParameterNumber(
                self.WAVELENGTH,
                self.tr("Cutoff wavelength (CRS units)"),
                type=PROCESSING_NUMBER_DOUBLE,
                defaultValue=self.default_wavelength,
                minValue=0.000001,
            )
        )

    def wavelength(self, parameters, context):
        return self.parameterAsDouble(parameters, self.WAVELENGTH, context)


class GaussianLowPassAlgorithm(GaussianFilterBase):
    output_description = "Gaussian low-pass field"
    processing_domain = "FREQUENCY / FOURIER"

    raster_group = ("field_separation", "Regional–residual separation")

    def name(self):
        return "gaussian_lowpass"

    def displayName(self):
        return text("Regional — Gaussian low-pass", "Regional — Pasa bajos gaussiano", "Regional — Passa-baixas gaussiano")

    def calculate(self, harmonica, data, parameters, context):
        return apply_harmonica_filter(
            data, "gaussian_lowpass", backend=harmonica, wavelength=self.wavelength(parameters, context)
        )


class GaussianHighPassAlgorithm(GaussianFilterBase):
    output_description = "Gaussian high-pass field"
    processing_domain = "FREQUENCY / FOURIER"

    raster_group = ("wavelength_filters", "Wavelength filters")

    def name(self):
        return "gaussian_highpass"

    def displayName(self):
        return self.tr("Gaussian high-pass filter")

    def calculate(self, harmonica, data, parameters, context):
        return apply_harmonica_filter(
            data, "gaussian_highpass", backend=harmonica, wavelength=self.wavelength(parameters, context)
        )


class ReductionToPoleAlgorithm(HarmonicaTransformBase):
    INCLINATION = "INCLINATION"
    DECLINATION = "DECLINATION"
    MAGNETIZATION_INCLINATION = "MAGNETIZATION_INCLINATION"
    MAGNETIZATION_DECLINATION = "MAGNETIZATION_DECLINATION"
    output_description = "Magnetic anomaly reduced to the pole"
    processing_domain = "FREQUENCY / FOURIER"

    raster_group = ("magnetic_field_direction", "Magnetic field transformations")

    def name(self):
        return "reduction_to_pole"

    def displayName(self):
        return self.tr("RTP — Reduction to the pole (manual Harmonica)")

    def initAlgorithm(self, config=None):
        self.add_raster_parameters()
        self.addParameter(
            QgsProcessingParameterNumber(
                self.INCLINATION,
                self.tr("Geomagnetic inclination (degrees)"),
                type=PROCESSING_NUMBER_DOUBLE,
                optional=True,
                minValue=-90.0,
                maxValue=90.0,
            )
        )
        self.addParameter(
            QgsProcessingParameterNumber(
                self.DECLINATION,
                self.tr("Geomagnetic declination (degrees)"),
                type=PROCESSING_NUMBER_DOUBLE,
                defaultValue=0.0,
                minValue=-360.0,
                maxValue=360.0,
            )
        )
        self.addParameter(
            QgsProcessingParameterNumber(
                self.MAGNETIZATION_INCLINATION,
                self.tr("Magnetization inclination (optional)"),
                type=PROCESSING_NUMBER_DOUBLE,
                optional=True,
                minValue=-90.0,
                maxValue=90.0,
            )
        )
        self.addParameter(
            QgsProcessingParameterNumber(
                self.MAGNETIZATION_DECLINATION,
                self.tr("Magnetization declination (optional)"),
                type=PROCESSING_NUMBER_DOUBLE,
                optional=True,
                minValue=-360.0,
                maxValue=360.0,
            )
        )

        self.addParameter(QgsProcessingParameterNumber(
            "PRESERVE_MEAN", self.tr("Preserve input mean in RTP"),
            type=PROCESSING_NUMBER_INTEGER, defaultValue=1, minValue=0, maxValue=1))

    def finalize_values(self, values, source_values, parameters, context):
        return set_rtp_mean(values, source_values,
                            self.parameterAsInt(parameters, "PRESERVE_MEAN", context) == 1)

    def _optional_double(self, parameters, key, context):
        value = parameters.get(key)
        if value is None or value == "":
            return None
        return self.parameterAsDouble(parameters, key, context)

    def calculate(self, harmonica, data, parameters, context):
        if parameters.get(self.INCLINATION) in (None, ""):
            raise QgsProcessingException(text(
                "Enter the geomagnetic inclination for the survey location. Use RTP IGRF-14 to estimate it from the survey date.",
                "Introduzca la inclinación geomagnética del lugar del levantamiento. Use RTP IGRF-14 para estimarla desde la fecha del levantamiento.",
                "Informe a inclinação geomagnética do local do levantamento. Use RTP IGRF-14 para estimá-la pela data do levantamento.",
            ))
        return apply_harmonica_filter(
            data, "reduction_to_pole", backend=harmonica,
            inclination=self.parameterAsDouble(parameters, self.INCLINATION, context),
            declination=self.parameterAsDouble(parameters, self.DECLINATION, context),
            magnetization_inclination=self._optional_double(
                parameters, self.MAGNETIZATION_INCLINATION, context
            ),
            magnetization_declination=self._optional_double(
                parameters, self.MAGNETIZATION_DECLINATION, context
            ),
        )


class DerivativeBase(PotentialFieldTransformBase):
    fixed_order = None
    ORDER = "ORDER"
    derivative_function = None
    raster_group = ("field_derivatives", "Derivatives and edge enhancement")

    def initAlgorithm(self, config=None):
        self.add_raster_parameters()
        if self.fixed_order is not None:
            return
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

    def derivative_order(self, parameters, context):
        if self.fixed_order is not None:
            return self.fixed_order
        return self.parameterAsInt(parameters, self.ORDER, context)

    def result_unit(self, unit, length_unit, parameters, context):
        return potential_field_unit(unit, self.derivative_order(parameters, context), length_unit)

    def calculate(self, harmonica, data, parameters, context):
        order = self.derivative_order(parameters, context)
        return apply_harmonica_filter(data, self.derivative_function, backend=harmonica, order=order)


class DerivativeEastingAlgorithm(DerivativeBase):
    derivative_function = "derivative_easting"
    output_description = "Easting derivative"
    processing_domain = "SPATIAL / FINITE DIFFERENCE"

    def name(self):
        return "derivative_easting"

    def displayName(self):
        return text("DX — Easting derivative (finite differences)", "DX — Derivada al este (diferencias finitas)", "DX — Derivada para leste (diferenças finitas)")


class DerivativeNorthingAlgorithm(DerivativeBase):
    derivative_function = "derivative_northing"
    output_description = "Northing derivative"
    processing_domain = "SPATIAL / FINITE DIFFERENCE"

    def name(self):
        return "derivative_northing"

    def displayName(self):
        return text("DY — Northing derivative (finite differences)", "DY — Derivada al norte (diferencias finitas)", "DY — Derivada para norte (diferenças finitas)")


class DerivativeUpwardAlgorithm(DerivativeBase):
    derivative_function = "derivative_upward"
    output_description = "Upward derivative"
    processing_domain = "FREQUENCY / FOURIER"

    def name(self):
        return "derivative_upward"

    def displayName(self):
        return self.tr("Vertical derivative, upward positive (Harmonica FFT)")
