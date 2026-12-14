"""Equivalent-source interpolation and continuation for regular grids."""

from __future__ import annotations

from qgis.core import QgsProcessingException, QgsProcessingParameterNumber

from ..terraworkbench_core.equivalent_sources import continue_regular_grid
from .base import RasterAlgorithmBase
from ..qgis_plugin.dependencies import import_harmonica
from ..qgis_plugin.qgis_compat import PROCESSING_NUMBER_DOUBLE, PROCESSING_NUMBER_INTEGER
from ..qgis_plugin.raster_io import restore_raster_order, to_regular_data_array, write_geotiff


class EquivalentSourceContinuationAlgorithm(RasterAlgorithmBase):
    SOURCE_DEPTH = "SOURCE_DEPTH"
    DAMPING = "DAMPING"
    TARGET_HEIGHT = "TARGET_HEIGHT"
    BLOCK_SIZE = "BLOCK_SIZE"
    MAX_CELLS = "MAX_CELLS"
    MAX_MATRIX_ELEMENTS = "MAX_MATRIX_ELEMENTS"
    HOLDOUT_PERCENT = "HOLDOUT_PERCENT"
    processing_domain = "PHYSICAL MODEL / EQUIVALENT SOURCES"
    implementation_details = (
        ("Numerical backend", "Harmonica >=0.7,<0.8 EquivalentSources with NumPy"),
        ("Host and raster I/O", "QGIS Processing and GDAL"),
    )

    def name(self):
        return "equivalent_source_continuation"

    def displayName(self):
        return self.tr("Equivalent sources — fit and continue regular grid")

    raster_group = ("field_continuation", "Field continuation")

    def initAlgorithm(self, config=None):
        del config
        self.add_raster_parameters()
        self.addParameter(QgsProcessingParameterNumber(
            self.SOURCE_DEPTH, self.tr("Equivalent-source depth below observations (CRS units)"),
            type=PROCESSING_NUMBER_DOUBLE, defaultValue=500.0, minValue=0.000001,
        ))
        self.addParameter(QgsProcessingParameterNumber(
            self.DAMPING, self.tr("Damping regularization (0 = none)"),
            type=PROCESSING_NUMBER_DOUBLE, defaultValue=0.0, minValue=0.0,
        ))
        self.addParameter(QgsProcessingParameterNumber(
            self.TARGET_HEIGHT, self.tr("Prediction height above input grid (CRS units)"),
            type=PROCESSING_NUMBER_DOUBLE, defaultValue=0.0,
        ))
        self.addParameter(QgsProcessingParameterNumber(
            self.BLOCK_SIZE, self.tr("Source block size (0 = one source per cell)"),
            type=PROCESSING_NUMBER_DOUBLE, defaultValue=0.0, minValue=0.0,
        ))
        self.addParameter(QgsProcessingParameterNumber(
            self.MAX_CELLS, self.tr("Safety limit: fitted grid cells"),
            type=PROCESSING_NUMBER_INTEGER, defaultValue=10000, minValue=4,
        ))
        self.addParameter(QgsProcessingParameterNumber(
            self.MAX_MATRIX_ELEMENTS,
            self.tr("Safety limit: Jacobian elements (observations × sources)"),
            type=PROCESSING_NUMBER_INTEGER, defaultValue=25000000, minValue=16,
        ))
        self.addParameter(QgsProcessingParameterNumber(
            self.HOLDOUT_PERCENT,
            self.tr("Spatial holdout validation (%; 0 = disabled)"),
            type=PROCESSING_NUMBER_DOUBLE, defaultValue=10.0, minValue=0.0,
            maxValue=50.0,
        ))

    def processAlgorithm(self, parameters, context, feedback):
        grid = self.input_grid(parameters, context, require_projected=True)
        orientation = to_regular_data_array(grid)
        data = orientation.data
        holdout_percent = self.parameterAsDouble(parameters, self.HOLDOUT_PERCENT, context)
        try:
            prediction, holdout_stats = continue_regular_grid(
                data.values, data.coords["easting"], data.coords["northing"],
                depth=self.parameterAsDouble(parameters, self.SOURCE_DEPTH, context),
                damping=self.parameterAsDouble(parameters, self.DAMPING, context),
                block_size=self.parameterAsDouble(parameters, self.BLOCK_SIZE, context),
                target_height=self.parameterAsDouble(parameters, self.TARGET_HEIGHT, context),
                holdout_percent=holdout_percent,
                limit=self.parameterAsInt(parameters, self.MAX_CELLS, context),
                matrix_limit=self.parameterAsInt(parameters, self.MAX_MATRIX_ELEMENTS, context),
                harmonica=import_harmonica(), notify=feedback.pushInfo, progress=feedback.setProgress,
            )
        except ValueError as error:
            raise QgsProcessingException(str(error)) from error
        if holdout_stats is not None:
            holdout_count, holdout_rmse, holdout_nrmse = holdout_stats
            feedback.pushInfo(
                f"Deterministic holdout ({holdout_count:,} cells): RMSE="
                f"{holdout_rmse:.6g}; normalized RMSE="
                f"{holdout_nrmse:.6g}." if holdout_nrmse is not None else
                f"Deterministic holdout ({holdout_count:,} cells): RMSE="
                f"{holdout_rmse:.6g}; normalized RMSE unavailable (zero variance)."
            )
            grid.metadata = dict(grid.metadata)
            grid.metadata.update(
                {
                    "TW_EQS_HOLDOUT_PERCENT": str(holdout_percent),
                    "TW_EQS_HOLDOUT_RMSE": str(holdout_rmse),
                    "TW_EQS_HOLDOUT_NRMSE": ""
                    if holdout_nrmse is None
                    else str(holdout_nrmse),
                }
            )
        values = restore_raster_order(prediction, orientation)
        output = self.output_path(parameters, context)
        write_geotiff(output, values, grid, "Equivalent-source prediction")
        feedback.setProgress(100)
        return {self.OUTPUT: output}

    def technicalHelpString(self):
        return self.tr("Fits Harmonica equivalent point sources below a complete projected grid and predicts the field on the same horizontal mesh at a configurable relative height. Damping and source blocking control stability and cost. This is a physical interpolation/continuation model, not a unique source-depth estimate; use spatial holdout validation and sensitivity tests.")
