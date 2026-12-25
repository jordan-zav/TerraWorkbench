"""Processing form for the core directional DWT, distinct from MIRAGE wavelets."""

import json

import numpy as np
from qgis.core import QgsProcessingParameterEnum, QgsProcessingParameterNumber, QgsProcessingParameterRasterDestination

from .base import RasterAlgorithmBase
from ..terraworkbench_core.grid_tools import wavelet_directional_filter
from ..terraworkbench_core.host_helpers import observed_minus_predicted
from ..qgis_plugin.raster_io import nodata_mask, write_geotiff
from ..ui.i18n import text


class DirectionalDwtAlgorithm(RasterAlgorithmBase):
    families = ("haar", "db2", "db4", "sym4")

    def name(self):
        return "directional_dwt"

    def displayName(self):
        return text("Directional DWT filter", "Filtro DWT direccional", "Filtro DWT direcional")

    def initAlgorithm(self, config=None):
        self.add_raster_parameters()
        self.addParameter(QgsProcessingParameterEnum("FAMILY", text("Wavelet family", "Familia wavelet", "Família wavelet"), options=list(self.families), defaultValue=2))
        self.addParameter(QgsProcessingParameterEnum("DIRECTION", text("Stripe direction in grid axes", "Dirección de franjas en ejes de grilla", "Direção das faixas nos eixos da grade"), options=["NS", "EW"], defaultValue=0))
        for key, label, default in (
            ("LEVELS", text("Decomposition levels", "Niveles de descomposición", "Níveis de decomposição"), 3),
            ("FIRST", text("First attenuated level", "Primer nivel atenuado", "Primeiro nível atenuado"), 1),
            ("LAST", text("Last attenuated level", "Último nivel atenuado", "Último nível atenuado"), 3),
        ):
            self.addParameter(QgsProcessingParameterNumber(key, label, type=QgsProcessingParameterNumber.Type.Integer, defaultValue=default, minValue=1, maxValue=8))
        self.addParameter(QgsProcessingParameterNumber("STRENGTH", text("Attenuation strength (0–1)", "Fuerza de atenuación (0–1)", "Força de atenuação (0–1)"), type=QgsProcessingParameterNumber.Type.Double, defaultValue=.25, minValue=0, maxValue=1))
        self.addParameter(QgsProcessingParameterRasterDestination("REMOVED", text("Removed signal GeoTIFF", "GeoTIFF de señal retirada", "GeoTIFF do sinal removido")))
        self.addParameter(QgsProcessingParameterRasterDestination("MASK", text("Valid support mask GeoTIFF", "GeoTIFF de máscara de soporte válido", "GeoTIFF da máscara de suporte válido")))

    def shortHelpString(self):
        return text(
            "Directional DWT detail attenuation in grid axes. Original NoData is restored. Outputs preserve source units; removed = input minus filtered. Real anomalies can also be attenuated: compare all three maps. This is distinct from MIRAGE Gaussian wavelets.",
            "Atenuación de detalles DWT en ejes de grilla. Se restaura NoData original. Las salidas conservan unidades; retirada = entrada menos filtrada. También atenúa anomalías reales: compare los tres mapas. Es distinta de las wavelets gaussianas de MIRAGE.",
            "Atenuação de detalhes DWT nos eixos da grade. NoData original é restaurado. As saídas preservam unidades; removido = entrada menos filtrada. Anomalias reais também são atenuadas: compare os três mapas. Difere das wavelets gaussianas do MIRAGE.")

    def processAlgorithm(self, parameters, context, feedback):
        grid = self.input_grid(parameters, context, require_metric=True)
        if not np.allclose([grid.geotransform[2], grid.geotransform[4]], 0) or not np.isclose(grid.geotransform[1], -grid.geotransform[5]) or grid.geotransform[1] <= 0:
            raise ValueError(text("Use a north-up square-pixel grid.", "Use una grilla orientada al norte con píxeles cuadrados.", "Use uma grade orientada ao norte com pixels quadrados."))
        values = np.where(nodata_mask(grid), np.nan, grid.values)
        if feedback.isCanceled():
            return {}
        # Core rows increase south to north; GDAL rows increase north to south.
        filtered, report = wavelet_directional_filter(values[::-1], grid.geotransform[1],
            wavelet=self.families[self.parameterAsEnum(parameters, "FAMILY", context)],
            stripe_direction=("NS", "EW")[self.parameterAsEnum(parameters, "DIRECTION", context)],
            decomposition_level=self.parameterAsInt(parameters, "LEVELS", context),
            first_level=self.parameterAsInt(parameters, "FIRST", context),
            last_level=self.parameterAsInt(parameters, "LAST", context),
            strength=self.parameterAsDouble(parameters, "STRENGTH", context))
        filtered = filtered[::-1]
        if feedback.isCanceled():
            return {}
        grid.metadata = dict(grid.metadata, TW_DWT=json.dumps(report), TW_REMOVED="input minus filtered; source unit")
        products = {"OUTPUT": filtered, "REMOVED": observed_minus_predicted(values, filtered), "MASK": np.isfinite(values).astype(float)}
        outputs = {}
        for key, product in products.items():
            destination = self.parameterAsOutputLayer(parameters, key, context)
            write_geotiff(destination, product, grid, key, output_nodata=np.nan if key != "MASK" else None)
            outputs[key] = destination
        return outputs
