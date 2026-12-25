"""Magnetic field-direction transforms with optional automatic IGRF-14."""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime, time
from pathlib import Path

import numpy as np

from osgeo import osr
from qgis.core import (
    QgsProcessingAlgorithm, QgsProcessingException, QgsProcessingParameterEnum, QgsProcessingParameterExtent, QgsProcessingParameterNumber,
    QgsProcessingParameterRasterDestination,
)

from .spectral_filters import SpectralFilterBase
from ..terraworkbench_core.geomagnetism import igrf_direction_elements
from ..qgis_plugin.dependencies import import_ppigrf
from ..qgis_plugin.qgis_compat import PROCESSING_NUMBER_DOUBLE, PROCESSING_NUMBER_INTEGER
from ..compat.spectral import (
    apply_transfer, finish_fft_grid, frequency_grid,
    magnetic_field_transform, prepare_fft_grid, set_rtp_mean,
)
from ..terraworkbench_core.spectral import tilt_from_prepared_grid
from ..qgis_plugin.crs_utils import grid_convergence_degrees, raster_center
from ..qgis_plugin.metadata_utils import parse_survey_date
from ..qgis_plugin.output_transaction import publish_outputs
from ..qgis_plugin.raster_io import (
    nodata_mask, raster_window, restore_raster_order, spectral_context, to_regular_data_array, write_geotiff,
)
from ..ui.i18n import text


class MagneticDirectionTransformBase(SpectralFilterBase):
    processing_domain = "FREQUENCY / FOURIER"
    implementation_details = (
        ("Numerical backend", "TerraWorkbench Fourier engine using NumPy FFT"),
        ("Automatic field model", "ppigrf >=2.1,<3 when IGRF-14 mode is enabled"),
        ("Host and raster I/O", "QGIS Processing and GDAL"),
    )
    restore_trend_default = True
    FIELD_MODE = "FIELD_MODE"
    INCLINATION = "INCLINATION"
    DECLINATION = "DECLINATION"
    YEAR = "YEAR"
    MONTH = "MONTH"
    DAY = "DAY"
    USE_METADATA_DATE = "USE_METADATA_DATE"
    ALTITUDE_KM = "ALTITUDE_KM"
    MAGNETIZATION_INCLINATION = "MAGNETIZATION_INCLINATION"
    MAGNETIZATION_DECLINATION = "MAGNETIZATION_DECLINATION"
    MAX_GAIN = "MAX_GAIN"

    raster_group = ("magnetic_field_direction", "Magnetic field transformations")

    def add_filter_parameters(self):
        self.addParameter(
            QgsProcessingParameterNumber(
                self.FIELD_MODE,
                self.tr("Field mode: 0 = manual, 1 = automatic IGRF-14"),
                type=PROCESSING_NUMBER_INTEGER,
                defaultValue=1,
                minValue=0,
                maxValue=1,
            )
        )
        self.addParameter(
            QgsProcessingParameterNumber(
                self.INCLINATION,
                self.tr("Manual field inclination (degrees, positive down)"),
                type=PROCESSING_NUMBER_DOUBLE,
                optional=True,
                minValue=-90.0,
                maxValue=90.0,
            )
        )
        self.addParameter(
            QgsProcessingParameterNumber(
                self.DECLINATION,
                self.tr("Manual field declination (degrees clockwise from North)"),
                type=PROCESSING_NUMBER_DOUBLE,
                defaultValue=0.0,
                minValue=-360.0,
                maxValue=360.0,
            )
        )
        self.addParameter(
            QgsProcessingParameterNumber(
                self.USE_METADATA_DATE,
                text(
                    "Survey date source: 1 = raster metadata, 0 = explicit date below",
                    "Origen de fecha: 1 = metadatos del ráster, 0 = fecha explícita abajo",
                    "Origem da data: 1 = metadados do raster, 0 = data explícita abaixo",
                ),
                type=PROCESSING_NUMBER_INTEGER,
                defaultValue=1,
                minValue=0,
                maxValue=1,
            )
        )
        self.addParameter(
            QgsProcessingParameterNumber(
                self.YEAR,
                self.tr("Survey year (IGRF mode)"),
                type=PROCESSING_NUMBER_INTEGER,
                defaultValue=0,
                minValue=0,
                maxValue=2035,
            )
        )
        self.addParameter(
            QgsProcessingParameterNumber(
                self.MONTH,
                self.tr("Survey month (IGRF mode)"),
                type=PROCESSING_NUMBER_INTEGER,
                defaultValue=0,
                minValue=0,
                maxValue=12,
            )
        )
        self.addParameter(
            QgsProcessingParameterNumber(
                self.DAY,
                self.tr("Survey day (IGRF mode)"),
                type=PROCESSING_NUMBER_INTEGER,
                defaultValue=0,
                minValue=0,
                maxValue=31,
            )
        )
        self.addParameter(
            QgsProcessingParameterNumber(
                self.ALTITUDE_KM,
                self.tr("Observation altitude above ellipsoid (km)"),
                type=PROCESSING_NUMBER_DOUBLE,
                defaultValue=0.0,
                minValue=-1.0,
                maxValue=1000.0,
            )
        )
        self.addParameter(
            QgsProcessingParameterNumber(
                self.MAGNETIZATION_INCLINATION,
                self.tr(
                    "Remanent magnetization inclination (optional; blank = induced)"
                ),
                type=PROCESSING_NUMBER_DOUBLE,
                optional=True,
                minValue=-90.0,
                maxValue=90.0,
            )
        )
        self.addParameter(
            QgsProcessingParameterNumber(
                self.MAGNETIZATION_DECLINATION,
                self.tr(
                    "Remanent magnetization declination (optional; blank = induced)"
                ),
                type=PROCESSING_NUMBER_DOUBLE,
                optional=True,
                minValue=-360.0,
                maxValue=360.0,
            )
        )
        self.addParameter(
            QgsProcessingParameterNumber(
                self.MAX_GAIN,
                self.tr("Maximum spectral gain (stabilization)"),
                type=PROCESSING_NUMBER_DOUBLE,
                defaultValue=100.0,
                minValue=1.000001,
            )
        )
        self.add_target_parameters()

    def add_target_parameters(self):
        pass

    def prepare(self, grid, parameters, context, feedback):
        center_x, center_y = raster_center(grid)
        try:
            self._grid_convergence = grid_convergence_degrees(
                grid.projection, center_x, center_y
            )
        except ValueError as error:
            raise QgsProcessingException(str(error)) from error
        mode = self.parameterAsInt(parameters, self.FIELD_MODE, context)
        if mode == 0:
            if parameters.get(self.INCLINATION) in (None, ""):
                raise QgsProcessingException(text(
                    "Enter the field inclination for the survey location before using manual mode.",
                    "Introduzca la inclinación del campo en el lugar del levantamiento antes de usar el modo manual.",
                    "Informe a inclinação do campo no local do levantamento antes de usar o modo manual.",
                ))
            self._field_inclination = self.parameterAsDouble(
                parameters, self.INCLINATION, context
            )
            self._field_declination = self.parameterAsDouble(
                parameters, self.DECLINATION, context
            )
            feedback.pushInfo(
                f"Manual field: inclination={self._field_inclination:.3f} degrees, "
                f"geographic declination={self._field_declination:.3f} degrees, "
                f"grid convergence={self._grid_convergence:.3f} degrees."
            )
            return
        metadata_date = parse_survey_date(grid.metadata.get("SURVEY_START"))
        use_metadata = self.parameterAsInt(parameters, self.USE_METADATA_DATE, context) == 1
        # Older Processing calls supplied a complete date before selecting a source.
        legacy_explicit_date = (
            self.USE_METADATA_DATE not in parameters
            and all(parameters.get(key) not in (None, "") for key in (self.YEAR, self.MONTH, self.DAY))
            and self.parameterAsInt(parameters, self.YEAR, context) >= 1900
        )
        if use_metadata and metadata_date:
            date = datetime.combine(metadata_date, time())
            feedback.pushInfo(text(
                "Survey date from raster metadata: {date}",
                "Fecha del levantamiento de los metadatos del ráster: {date}",
                "Data do levantamento dos metadados do raster: {date}",
            ).format(date=metadata_date.isoformat()))
        elif not use_metadata or legacy_explicit_date:
            year = self.parameterAsInt(parameters, self.YEAR, context)
            try:
                if year < 1900:
                    raise ValueError("invalid year")
                date = datetime(
                    year, self.parameterAsInt(parameters, self.MONTH, context),
                    self.parameterAsInt(parameters, self.DAY, context),
                )
            except ValueError as error:
                raise QgsProcessingException(text(
                    "Enter a valid survey date (year, month and day).",
                    "Introduzca una fecha de levantamiento válida (año, mes y día).",
                    "Informe uma data válida do levantamento (ano, mês e dia).",
                )) from error
        else:
            raise QgsProcessingException(text(
                "The raster has no valid survey date. Set the date source to 0 and enter the acquisition date.",
                "El ráster no tiene una fecha de levantamiento válida. Cambie el origen de fecha a 0 e introduzca la fecha de adquisición.",
                "O raster não tem uma data de levantamento válida. Altere a origem da data para 0 e informe a data de aquisição.",
            ))
        longitude, latitude = self._grid_center_wgs84(grid)
        altitude = self.parameterAsDouble(parameters, self.ALTITUDE_KM, context)
        import_ppigrf()  # preserve the host's managed dependency search path
        total, _horizontal, self._field_declination, self._field_inclination = (
            igrf_direction_elements(longitude, latitude, altitude, date)
        )
        feedback.pushInfo(
            "IGRF-14 (ppigrf/IAGA-VMOD) at raster center: "
            f"lon={longitude:.6f}, lat={latitude:.6f}, date={date.date()}, "
            f"altitude={altitude:.3f} km, inclination={self._field_inclination:.3f} degrees, "
            f"declination={self._field_declination:.3f} degrees, total={total:.1f} nT."
        )

    @staticmethod
    def _grid_center_wgs84(grid):
        rows, columns = grid.values.shape
        transform = grid.geotransform
        x = transform[0] + columns * 0.5 * transform[1] + rows * 0.5 * transform[2]
        y = transform[3] + columns * 0.5 * transform[4] + rows * 0.5 * transform[5]
        source = osr.SpatialReference()
        if not grid.projection or source.ImportFromWkt(grid.projection) != 0:
            raise QgsProcessingException(
                "The input raster has no usable CRS for automatic IGRF."
            )
        target = osr.SpatialReference()
        target.ImportFromEPSG(4326)
        if hasattr(source, "SetAxisMappingStrategy"):
            source.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
            target.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
        longitude, latitude, _height = osr.CoordinateTransformation(
            source, target
        ).TransformPoint(x, y)
        return longitude, latitude

    def source_angles(self):
        return (
            self._field_inclination,
            self._field_declination + self._grid_convergence,
        )

    def magnetization_angles(self, parameters, context):
        inc = self.parameterAsDouble(
            parameters, self.MAGNETIZATION_INCLINATION, context
        )
        dec = self.parameterAsDouble(
            parameters, self.MAGNETIZATION_DECLINATION, context
        )
        raw_inc = parameters.get(self.MAGNETIZATION_INCLINATION)
        raw_dec = parameters.get(self.MAGNETIZATION_DECLINATION)
        if raw_inc in (None, "") and raw_dec in (None, ""):
            return None, None
        if raw_inc in (None, "") or raw_dec in (None, ""):
            raise QgsProcessingException(
                "Provide both remanent magnetization angles or neither."
            )
        return inc, dec + self._grid_convergence

    def target_angles(self, parameters, context):
        raise NotImplementedError

    def transfer(self, k_east, k_north, radial, parameters, context):
        source_inc, source_dec = self.source_angles()
        target_inc, target_dec = self.target_angles(parameters, context)
        target_dec += self._grid_convergence
        mag_inc, mag_dec = self.magnetization_angles(parameters, context)
        return magnetic_field_transform(
            k_east,
            k_north,
            radial,
            source_inc,
            source_dec,
            target_inc,
            target_dec,
            mag_inc,
            mag_dec,
            self.parameterAsDouble(parameters, self.MAX_GAIN, context),
        )

    def technicalHelpString(self):
        return super().technicalHelpString() + self.tr(
            " Automatic mode evaluates IGRF-14 at the raster center and survey date. "
            "The gain cap stabilizes low-latitude singularities. Blank remanence angles "
            "assume induced magnetization parallel to the field."
        )


class ReductionToPoleIgrfAlgorithm(MagneticDirectionTransformBase):
    output_description = "Reduction to the pole (IGRF/manual)"
    PRESERVE_MEAN = "PRESERVE_MEAN"

    def add_target_parameters(self):
        self.addParameter(QgsProcessingParameterNumber(
            self.PRESERVE_MEAN, self.tr("Preserve input mean in RTP"),
            type=PROCESSING_NUMBER_INTEGER, defaultValue=1, minValue=0, maxValue=1))

    def finalize_values(self, values, source_values, parameters, context):
        return set_rtp_mean(values, source_values,
                            self.parameterAsInt(parameters, self.PRESERVE_MEAN, context) == 1)

    def name(self):
        return "reduction_to_pole_igrf"

    def displayName(self):
        return self.tr("RTP — Reduction to the pole (IGRF-14 / manual, stabilized)")

    def target_angles(self, parameters, context):
        return 90.0, 0.0


class RtpTiltAlgorithm(ReductionToPoleIgrfAlgorithm):
    """Legacy Processing entry point retained for saved models and recipes."""

    FINAL_EXTENT = "FINAL_EXTENT"
    TILT = "TILT"
    TILT_LOWPASS = "TILT_LOWPASS"
    TILT_HORIZONTAL_METHOD = "TILT_HORIZONTAL_METHOD"
    def flags(self):
        return super().flags() | QgsProcessingAlgorithm.Flag.FlagHideFromToolbox | QgsProcessingAlgorithm.Flag.FlagDeprecated

    def name(self):
        return "rtp_tilt"

    def displayName(self):
        return text("RTP + Tilt angle", "RTP + Ángulo Tilt", "RTP + Ângulo Tilt")

    def initAlgorithm(self, config=None):
        self.add_raster_parameters()
        self.parameterDefinition(self.OUTPUT).setDescription(text(
            "RTP GeoTIFF", "GeoTIFF de RTP", "GeoTIFF de RTP"))
        self.addParameter(QgsProcessingParameterExtent(
            self.FINAL_EXTENT, text("Final extent", "Extensión final", "Extensão final"),
            optional=True,
        ))
        self.addParameter(QgsProcessingParameterRasterDestination(
            self.TILT, text("Tilt angle GeoTIFF", "GeoTIFF del ángulo Tilt", "GeoTIFF do ângulo Tilt"),
        ))
        self.addParameter(QgsProcessingParameterNumber(
            self.TILT_LOWPASS,
            text("Tilt angle Butterworth cutoff (m, 0 = off)",
                 "Corte Butterworth para ángulo Tilt (m, 0 = desactivado)",
                 "Corte Butterworth para ângulo Tilt (m, 0 = desativado)"),
            type=PROCESSING_NUMBER_DOUBLE, defaultValue=0.0, minValue=0.0,
        ))
        self.addParameter(QgsProcessingParameterEnum(
            self.TILT_HORIZONTAL_METHOD,
            text("Tilt angle X/Y derivatives", "Derivadas X/Y del ángulo Tilt", "Derivadas X/Y do ângulo Tilt"),
            options=[
                text("FFT (default)", "FFT (predeterminado)", "FFT (padrão)"),
                text("Central differences", "Diferencias centrales", "Diferenças centrais"),
            ],
            defaultValue=0,
        ))
        self.add_filter_parameters()

    def shortHelpString(self):
        return text(
            "Select the final extent within a projected magnetic RMI raster. RTP and the positive-down Tilt angle in degrees are calculated together using up to 10 km of available data around the extent. If the extent is blank, the whole raster is used. Central differences change only the X/Y derivatives. The optional order-2 Butterworth affects the Tilt angle only.",
            "Selecciona la extensión final dentro de una grilla RMI magnética proyectada. El RTP y el ángulo Tilt positivo hacia abajo en grados se calculan juntos con hasta 10 km de datos disponibles alrededor. Si dejas la extensión vacía, se usa el ráster completo. Las diferencias centrales solo cambian las derivadas X/Y. El Butterworth opcional de orden 2 solo afecta al ángulo Tilt.",
            "Selecione a extensão final dentro de uma grade RMI magnética projetada. O RTP e o ângulo Tilt positivo para baixo em graus são calculados juntos com até 10 km de dados disponíveis ao redor. Com a extensão vazia, usa-se todo o raster. As diferenças centrais mudam apenas as derivadas X/Y. O Butterworth opcional de ordem 2 afeta apenas o ângulo Tilt.",
        )

    def processAlgorithm(self, parameters, context, feedback):
        source = self.input_grid(parameters, context, require_metric=True)
        self.prepare(source, parameters, context, feedback)
        layer = self.parameterAsRasterLayer(parameters, self.INPUT, context)
        rect = self.parameterAsExtent(parameters, self.FINAL_EXTENT, context, layer.crs())
        if parameters.get(self.FINAL_EXTENT) not in (None, "") and rect.isEmpty():
            raise QgsProcessingException(text(
                "Select a final extent with positive area.",
                "Selecciona una extensión final con área positiva.",
                "Selecione uma extensão final com área positiva.",
            ))
        working, out_slice = spectral_context(source, None if rect.isEmpty() else rect, feedback)
        gt = working.geotransform
        missing = nodata_mask(working)
        orientation = to_regular_data_array(working, allow_missing=True)
        prepared, state = prepare_fft_grid(orientation.data.values, 0, 25, 100)
        e, n, k = frequency_grid(prepared.shape, abs(gt[5]), abs(gt[1]))
        feedback.setProgress(25)
        if feedback.isCanceled():
            return {}
        pole = apply_transfer(prepared, self.transfer(e, n, k, parameters, context))
        rtp = restore_raster_order(finish_fft_grid(pole, state, False), orientation)
        rtp = self.finalize_values(rtp, np.where(missing, np.nan, working.values), parameters, context)
        cutoff = self.parameterAsDouble(parameters, self.TILT_LOWPASS, context)
        feedback.setProgress(55)
        if feedback.isCanceled():
            return {}
        central_xy = self.parameterAsEnum(parameters, self.TILT_HORIZONTAL_METHOD, context) == 1
        tilt = tilt_from_prepared_grid(pole, e, n, k, abs(gt[5]), abs(gt[1]),
                                      central_xy=central_xy, cutoff=cutoff)
        tilt = restore_raster_order(finish_fft_grid(tilt, state, False), orientation)
        metadata = dict(working.metadata,
                        TW_NODATA="Nearest-filled FFT workspace only; original mask restored",
                        TW_TILT_HORIZONTAL_METHOD="central_difference" if central_xy else "fft",
                        TW_RTP_TILT_LOWPASS_METRES=str(cutoff))
        final = replace(raster_window(working, *out_slice), metadata=metadata)
        rtp_path = self.output_path(parameters, context)
        tilt_path = self.parameterAsOutputLayer(parameters, self.TILT, context)
        paths = {Path(name).resolve() for name in (rtp_path, tilt_path, source.source_path)}
        if len(paths) != 3:
            raise QgsProcessingException(text(
                "Choose two distinct output files, different from the input.",
                "Elige dos archivos de salida distintos entre sí y del archivo de entrada.",
                "Escolha dois arquivos de saída distintos entre si e do arquivo de entrada.",
            ))
        def write_pair(paths):
            from ..qgis_plugin.processing_history import recording

            rtp_tool = "terraworkbench:reduction_to_pole_igrf"
            with recording("filter", self.output_description, rtp_tool, parameters,
                           [source.source_path]) as (pole_history, _):
                write_geotiff(str(paths[0]), rtp[out_slice], final, self.output_description,
                              output_nodata=np.nan, history_operation=pole_history)
            tilt_parameters = {"LOWPASS": cutoff, "HORIZONTAL_METHOD": int(central_xy)}
            with recording("filter", "Tilt angle", "terraworkbench:tilt", tilt_parameters) as (tilt_history, _):
                write_geotiff(str(paths[1]), tilt[out_slice],
                              replace(final, metadata=dict(metadata, TW_TILT_UNITS="degrees")),
                              "Tilt angle in degrees (positive down)", output_nodata=np.nan, unit="degrees",
                              history_operation=tilt_history, history_parents=[pole_history.result])

        try:
            publish_outputs((rtp_path, tilt_path), write_pair, cancelled=feedback.isCanceled)
        except InterruptedError:
            return {}
        feedback.setProgress(100)
        return {self.OUTPUT: rtp_path, self.TILT: tilt_path}


class ReductionToEquatorAlgorithm(MagneticDirectionTransformBase):
    output_description = "Reduction to the equator"

    def name(self):
        return "reduction_to_equator"

    def displayName(self):
        return self.tr("RTE — Reduction to the equator (IGRF-14 / manual, stabilized)")

    def target_angles(self, parameters, context):
        return 0.0, self._field_declination


class FieldDirectionTransformAlgorithm(MagneticDirectionTransformBase):
    TARGET_INCLINATION = "TARGET_INCLINATION"
    TARGET_DECLINATION = "TARGET_DECLINATION"
    output_description = "Magnetic field-direction transform"

    def add_target_parameters(self):
        self.addParameter(
            QgsProcessingParameterNumber(
                self.TARGET_INCLINATION,
                self.tr("Target inclination (degrees, positive down)"),
                type=PROCESSING_NUMBER_DOUBLE,
                defaultValue=90.0,
                minValue=-90.0,
                maxValue=90.0,
            )
        )
        self.addParameter(
            QgsProcessingParameterNumber(
                self.TARGET_DECLINATION,
                self.tr("Target declination (degrees clockwise from North)"),
                type=PROCESSING_NUMBER_DOUBLE,
                defaultValue=0.0,
                minValue=-360.0,
                maxValue=360.0,
            )
        )

    def name(self):
        return "field_direction_transform"

    def displayName(self):
        return self.tr("Transform magnetic field direction")

    def target_angles(self, parameters, context):
        return (
            self.parameterAsDouble(parameters, self.TARGET_INCLINATION, context),
            self.parameterAsDouble(parameters, self.TARGET_DECLINATION, context),
        )
