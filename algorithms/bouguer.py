"""Bouguer plate correction algorithm."""

import numpy as np
from qgis.core import QgsProcessingParameterNumber

from .gravity_corrections import GravityCorrectionBase
from ..terraworkbench_core.gravity_corrections import bouguer_plate_correction
from ..qgis_plugin.dependencies import import_harmonica
from ..qgis_plugin.qgis_compat import PROCESSING_NUMBER_DOUBLE
from ..qgis_plugin.raster_io import nodata_mask


class BouguerCorrectionAlgorithm(GravityCorrectionBase):
    """Calculate the gravitational effect of topography in mGal."""
    processing_domain = "PHYSICAL MODEL / SPATIAL GRID"
    implementation_details = (
        ("Numerical backend", "Harmonica >=0.7,<0.8 with NumPy arrays"),
        ("Host and raster I/O", "QGIS Processing and GDAL"),
    )

    DENSITY_CRUST = "DENSITY_CRUST"
    DENSITY_WATER = "DENSITY_WATER"

    raster_group = ("gravity_corrections", "Gravity corrections and anomalies")

    def name(self):
        return "bouguer_correction"

    def displayName(self):
        return self.tr("Bouguer slab correction (Bullard A)")

    def initAlgorithm(self, config=None):
        self.add_raster_parameters()
        self.addParameter(
            QgsProcessingParameterNumber(
                self.DENSITY_CRUST,
                self.tr("Crust density (kg/m³)"),
                type=PROCESSING_NUMBER_DOUBLE,
                defaultValue=2670.0,
                minValue=1.0,
            )
        )
        self.addParameter(
            QgsProcessingParameterNumber(
                self.DENSITY_WATER,
                self.tr("Water density (kg/m³)"),
                type=PROCESSING_NUMBER_DOUBLE,
                defaultValue=1040.0,
                minValue=0.0,
            )
        )

    def processAlgorithm(self, parameters, context, feedback):
        grid = self.input_grid(parameters, context)
        density_crust = self.parameterAsDouble(parameters, self.DENSITY_CRUST, context)
        density_water = self.parameterAsDouble(parameters, self.DENSITY_WATER, context)
        output = self.output_path(parameters, context)
        mask = nodata_mask(grid)

        feedback.setProgress(15)
        import_harmonica()  # preserve the host's managed dependency search path
        values = np.asarray(
            bouguer_plate_correction(
                grid.values,
                density_crust=density_crust,
                density_water=density_water,
            ),
            dtype=np.float64,
        )
        feedback.setProgress(80)
        self.output_values(
            output, values, grid, f"Bouguer slab correction ({density_crust / 1000:g} g/cm³, mGal)", mask
        )
        feedback.setProgress(100)
        return {self.OUTPUT: output}

    def technicalHelpString(self):
        return self.tr(
            "Calculates the gravitational effect of topography using the infinite "
            "Bouguer plate approximation implemented by Harmonica. Input heights "
            "must be elevations in metres relative to the declared reduction datum; output units are mGal."
        )
