"""Directional microleveling of already leveled magnetic grids."""

from qgis.core import (
    QgsProcessingException,
    QgsProcessingParameterNumber,
    QgsProcessingParameterRasterDestination,
)

from .base import RasterAlgorithmBase
from ..terraworkbench_core.microlevel import correction_rms, limit_grid_correction, microlevel_grid
from ..ui.i18n import text
from ..qgis_plugin.qgis_compat import PROCESSING_NUMBER_DOUBLE
from ..qgis_plugin.raster_io import nodata_mask, write_geotiff


class MicrolevelingAlgorithm(RasterAlgorithmBase):
    processing_domain = "FREQUENCY / FOURIER"
    implementation_details = (
        ("Numerical backend", "TerraWorkbench directional filter using NumPy FFT"),
        ("Host and raster I/O", "QGIS Processing and GDAL"),
    )
    AZIMUTH = "AZIMUTH"
    ACROSS_WAVELENGTH = "ACROSS_WAVELENGTH"
    ALONG_WAVELENGTH = "ALONG_WAVELENGTH"
    CORRECTION = "CORRECTION"

    def name(self):
        return "microlevel_grid"

    def displayName(self):
        return self.tr("Directional microleveling")

    def group(self):
        return self.tr("Survey data preparation")

    def groupId(self):
        return "survey_data_preparation"

    def initAlgorithm(self, config=None):
        del config
        self.add_raster_parameters()
        self.addParameter(
            QgsProcessingParameterNumber(
                self.AZIMUTH,
                self.tr("Traverse-line azimuth (degrees clockwise from grid north)"),
                type=PROCESSING_NUMBER_DOUBLE,
                defaultValue=0.0,
                minValue=0.0,
                maxValue=360.0,
            )
        )
        self.addParameter(
            QgsProcessingParameterNumber(
                self.ACROSS_WAVELENGTH,
                self.tr("Maximum across-line wavelength to remove"),
                type=PROCESSING_NUMBER_DOUBLE,
                defaultValue=1000.0,
                minValue=0.001,
            )
        )
        self.addParameter(
            QgsProcessingParameterNumber(
                self.ALONG_WAVELENGTH,
                self.tr("Minimum along-line wavelength retained in correction"),
                type=PROCESSING_NUMBER_DOUBLE,
                defaultValue=5000.0,
                minValue=0.001,
            )
        )
        for key, label, default in (
            ("MAXIMUM_CORRECTION", text("Maximum correction (field units, −1 = data proposal)",
                                      "Corrección máxima (unidades del campo, −1 = propuesta de los datos)",
                                      "Correção máxima (unidades do campo, −1 = proposta dos dados)"), -1.),
            ("ALONG_SMOOTHING", text("Along-line smoothing FWHM (m, −1 = automatic)",
                                    "Suavizado longitudinal FWHM (m, −1 = automático)",
                                    "Suavização longitudinal FWHM (m, −1 = automática)"), -1.),
            ("CROSSOVER_RMS", text("Post-leveling crossover RMS (field units, −1 = unavailable)",
                                  "RMS de cruces tras nivelar (unidades del campo, −1 = sin dato)",
                                  "RMS de cruzamentos após o nivelamento (unidades do campo, −1 = indisponível)"), -1.),
        ):
            self.addParameter(QgsProcessingParameterNumber(
                key, label, type=PROCESSING_NUMBER_DOUBLE, defaultValue=default, minValue=-1.,
            ))
        self.addParameter(
            QgsProcessingParameterRasterDestination(
                self.CORRECTION, self.tr("Estimated corrugation grid")
            )
        )

    def processAlgorithm(self, parameters, context, feedback):
        grid = self.input_grid(parameters, context, require_projected=True)
        if nodata_mask(grid).any():
            raise QgsProcessingException(
                "Microleveling requires a complete grid. Fill gaps or use a survey footprint crop first."
            )
        try:
            dx, dy = grid.geotransform[1], grid.geotransform[5]
            azimuth = self.parameterAsDouble(parameters, self.AZIMUTH, context)
            # Processing rasters are stored north-to-south.
            modern = "MAXIMUM_CORRECTION" in parameters or "ALONG_SMOOTHING" in parameters
            values = grid.values[::-1] if modern else grid.values
            corrected, correction = microlevel_grid(
                values, dx, dy, azimuth,
                self.parameterAsDouble(parameters, self.ACROSS_WAVELENGTH, context),
                self.parameterAsDouble(parameters, self.ALONG_WAVELENGTH, context),
            )
            if modern:
                cap = self.parameterAsDouble(parameters, "MAXIMUM_CORRECTION", context)
                width = self.parameterAsDouble(parameters, "ALONG_SMOOTHING", context)
                rms = self.parameterAsDouble(parameters, "CROSSOVER_RMS", context)
                correction, metrics = limit_grid_correction(
                    correction, dx, abs(dy), azimuth, maximum_correction=None if cap == -1 else cap,
                    along_smoothing=None if width == -1 else width,
                    crossover_rms=None if rms == -1 else rms, canceled=feedback.isCanceled,
                )
                corrected = (values - correction)[::-1]
                correction = correction[::-1]
                feedback.pushInfo(text(
                    "Cap {maximum_correction:.4g}, clipped {capped_percent:.2f}%, correction energy {correction_mean_square:.4g} (field units²).",
                    "Tope {maximum_correction:.4g}, {capped_percent:.2f}% de celdas topadas, energía retirada {correction_mean_square:.4g} (unidades del campo²).",
                    "Limite {maximum_correction:.4g}, {capped_percent:.2f}% de células limitadas, energia removida {correction_mean_square:.4g} (unidades do campo²).",
                ).format(**metrics))
                if metrics["exceeds_crossover_rms"]:
                    feedback.pushWarning(text(
                        "Microlevel correction exceeds the post-leveling crossover RMS.",
                        "La corrección de micronivelación supera el RMS de cruces tras nivelar.",
                        "A correção de micronivelamento excede o RMS dos cruzamentos após o nivelamento.",
                    ))
        except InterruptedError:
            return {}
        except ValueError as error:
            raise QgsProcessingException(str(error)) from error
        from ..terraworkbench_core.microlevel_advice import microlevel_advice
        from ..ui.survey_advice_text import microlevel_note

        feedback.pushInfo(microlevel_note(microlevel_advice(correction, grid.values, rms if modern else None)))
        output = self.output_path(parameters, context)
        correction_path = self.parameterAsOutputLayer(
            parameters, self.CORRECTION, context
        )
        write_geotiff(output, corrected, grid, "Microleveled field")
        write_geotiff(
            correction_path, correction, grid, "Estimated microlevel correction"
        )
        feedback.pushInfo(
            f"Correction RMS: {correction_rms(correction):.4g} field units."
        )
        return {self.OUTPUT: output, self.CORRECTION: correction_path}

    def shortHelpString(self):
        return text(
            "After crossover leveling, estimate short across-line and long along-line corrugation. Review the proposed amplitude cap and the along-line smoothing width. Compare the correction grid and its mean-square energy with the crossover residuals.",
            "Tras nivelar los cruces, estima ondulaciones cortas transversalmente y largas a lo largo del vuelo. Revisa el tope propuesto y el ancho del suavizado longitudinal. Compara la grilla de corrección y su energía cuadrática media con los residuos de cruce.",
            "Após nivelar os cruzamentos, estime ondulações curtas transversalmente e longas ao longo do voo. Revise o limite proposto e a largura da suavização longitudinal. Compare a grade da correção e sua energia quadrática média com os resíduos dos cruzamentos.",
        )
