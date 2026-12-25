"""Grid geophysical survey points into a regular projected GeoTIFF."""

from __future__ import annotations

import math
import json
import os
from pathlib import Path
import struct
from tempfile import TemporaryDirectory

import numpy as np
from osgeo import gdal
from qgis.core import (
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsFeatureRequest,
    QgsGeometry,
    QgsPointXY,
    QgsProcessing,
    QgsProcessingParameterBoolean,
    QgsProcessingParameterString,
    QgsProcessingParameterDefinition,
    QgsVariantUtils,
    QgsUnitTypes,
    QgsWkbTypes,
    QgsProcessingException,
    QgsProcessingParameterCrs,
    QgsProcessingParameterEnum,
    QgsProcessingParameterExtent,
    QgsProcessingParameterFeatureSource,
    QgsProcessingParameterField,
    QgsProcessingParameterNumber,
    QgsProcessingParameterRasterDestination,
)

from .base import ProcessingAlgorithmBase

from ..qgis_plugin.qgis_compat import PROCESSING_NUMBER_DOUBLE, PROCESSING_NUMBER_INTEGER
from ..ui.i18n import text, translate
from ..qgis_plugin.metadata_utils import parse_survey_date, survey_date_channel
from ..qgis_plugin.crs_utils import require_metre_projected_crs
from ..qgis_plugin.processing_history import attach
from ..terraworkbench_core.provenance import sidecar, workspace_document
from ..terraworkbench_core.gridding_parameters import AUTOMATIC_BLANKING, BLANKING_PARAMETERS, METHOD_PARAMETERS
from ..terraworkbench_core.survey_store import SurveyStore
from ..terraworkbench_core.survey_metadata_date import survey_metadata_date
from ..compat.basic_processing import ThinPlateGridder
from ..terraworkbench_core.gridding_methods import (
    DistanceGridder,
    BidirectionalGridder, MinimumCurvatureGridder, MinimumCurvatureNodeLimitError, SincGridder,
    _MULTILEVEL_NODE_LIMIT, minimum_curvature_cell_size, suggest_survey_cell_size,
)



_POINT_WKB = np.dtype([("header", "V5"), ("xy", "<f8", (2,))])
_POINT_HEADER = b"\x01\x01\x00\x00\x00"


def _reproject_survey_batch(x, y, transform):
    """Run the QGIS geometry transform without allocating Python point wrappers."""
    points = np.empty(len(x), dtype=_POINT_WKB)
    points["header"] = np.void(_POINT_HEADER)
    points["xy"][:, 0] = x
    points["xy"][:, 1] = y
    geometry = QgsGeometry()
    geometry.fromWkb(struct.pack("<BII", 1, 4, len(x)) + points.tobytes())
    if geometry.isNull() or geometry.transform(transform) != 0:
        raise QgsProcessingException("Could not reproject the survey coordinates.")

    wkb = bytes(geometry.asWkb())
    if len(wkb) == 9 + points.nbytes and wkb[0] in (0, 1):
        marker = wkb[0]
        order = "<" if marker == 1 else ">"
        if wkb[:9] == struct.pack(order + "BII", marker, 4, len(x)):
            transformed = np.frombuffer(wkb, _POINT_WKB.newbyteorder(order), offset=9)
            header = np.void(struct.pack(order + "BI", marker, 1))
            if np.all(transformed["header"] == header):
                return transformed["xy"].T
    return np.array([(point.x(), point.y()) for point in geometry.asMultiPoint()]).T


class SurveyStoreGridSource:
    """Versioned, column-projected observations for the Processing grid runner."""

    def __init__(self, descriptor):
        self.store = SurveyStore(descriptor["workspace"])
        self.database = descriptor["database"]
        self.x, self.y = descriptor["x"], descriptor["y"]
        self.crs = QgsCoordinateReferenceSystem(descriptor["crs"])
        self.filters = descriptor["filters"]
        self.versions = descriptor["versions"]
        self.date_field = descriptor.get("date_field")
        database = next((row for row in self.store.databases() if row["id"] == self.database), {})
        self.rows = database.get("rows", 0)
        if not self.rows:
            raise ValueError("The survey database has no observations.")
        self.metadata = json.loads(database["metadata"])

    def sourceCrs(self):
        return self.crs

    def fields(self):
        # This adapter exposes only the channels pinned by the job.
        from qgis.core import QgsField, QgsFields

        fields = QgsFields()
        for name in self.versions:
            fields.append(QgsField(name))
        return fields

    def batches(self, names, feedback=None, scanned=None):
        return self.store.batches(
            self.database, list(dict.fromkeys(names)), filters=self.filters,
            expected_versions=self.versions, scanned=scanned,
            canceled=feedback.isCanceled if feedback is not None else None,
        )

    def center(self, feedback):
        minimum, maximum = np.full(2, np.inf), np.full(2, -np.inf)
        for batch in self.batches((self.x, self.y), feedback):
            xy = np.column_stack([self.numeric(batch, name) for name in (self.x, self.y)])
            xy = xy[np.isfinite(xy).all(axis=1)]
            if len(xy):
                minimum = np.minimum(minimum, xy.min(axis=0))
                maximum = np.maximum(maximum, xy.max(axis=0))
        if not np.isfinite(minimum).all():
            raise QgsProcessingException("No finite survey coordinates were found.")
        return QgsPointXY(*((minimum + maximum) / 2))

    @staticmethod
    def numeric(batch, name):
        import pyarrow as pa

        column = batch.column(batch.schema.get_field_index(name))
        try:
            return column.cast(pa.float64()).to_numpy(zero_copy_only=False)
        except (pa.ArrowInvalid, pa.ArrowNotImplementedError):
            from ..terraworkbench_core.survey_map import _number

            return _number(column.to_pylist())

    def collect(self, value_field, line_field, transform, dummy, excluded, feedback, extent,
                survey_dates=None, gradient_field=None):
        import pyarrow as pa
        import pyarrow.compute as pc

        names = [self.x, self.y, value_field]
        if line_field:
            names.append(line_field)
        if gradient_field:
            names.append(gradient_field)
        if self.date_field and survey_dates is not None:
            names.append(self.date_field)
        coordinates, values, lines, gradients = [], [], [], []
        line_codes = {}

        def scanned(rows):
            feedback.setProgress(20 * rows / self.rows)

        for batch in self.batches(names, feedback, scanned):
            x, y, z = (self.numeric(batch, name) for name in names[:3])
            valid = np.isfinite(x) & np.isfinite(y) & np.isfinite(z)
            if dummy is not None:
                valid &= z != dummy
            x, y, z = x[valid], y[valid], z[valid]
            if transform is not None and len(x):
                x, y = _reproject_survey_batch(x, y, transform)
            keep = np.isfinite(x) & np.isfinite(y)
            if extent is not None and not extent.isEmpty():
                keep &= ((x >= extent.xMinimum()) & (x <= extent.xMaximum())
                         & (y >= extent.yMinimum()) & (y <= extent.yMaximum()))
            if line_field:
                labels = pc.filter(batch.column(batch.schema.get_field_index(line_field)), pa.array(valid))
                keep &= labels.is_valid().to_numpy(zero_copy_only=False)
                if excluded:
                    keep &= ~pc.is_in(labels.cast(pa.string()), value_set=pa.array(sorted(excluded))).to_numpy(zero_copy_only=False)
                encoded = pc.dictionary_encode(pc.filter(labels, pa.array(keep)))
                codes = np.array([line_codes.setdefault(label, len(line_codes))
                                  for label in encoded.dictionary.to_pylist()], dtype=np.int32)
                lines.append(codes[encoded.indices.to_numpy()])
            if np.any(keep):
                coordinates.append(np.column_stack((x[keep], y[keep])))
                values.append(z[keep])
                if gradient_field:
                    gradients.append(self.numeric(batch, gradient_field)[valid][keep])
                if self.date_field and survey_dates is not None:
                    dates = batch.column(batch.schema.get_field_index(self.date_field))
                    dates = pc.filter(dates, pa.array(valid))
                    survey_dates.update(pc.unique(pc.filter(dates, pa.array(keep))).to_pylist())
        if feedback.isCanceled():
            raise InterruptedError("Processing canceled.")
        if sum(map(len, values)) < 3:
            raise QgsProcessingException("At least three finite survey points are required.")
        result = np.concatenate(coordinates), np.concatenate(values), np.concatenate(lines) if line_field else None
        return (*result, np.concatenate(gradients)) if gradient_field else result


class SurveyPointGriddingAlgorithm(ProcessingAlgorithmBase):
    processing_domain = "SPACE / POINTS"
    implementation_details = (
        ("Numerical backend", "NumPy / SciPy cKDTree, multilevel minimum-curvature and windowed sinc solvers"),
        ("Host and raster I/O", "QGIS Processing and GDAL"),
    )
    INPUT = "INPUT"
    VALUE_FIELD = "VALUE_FIELD"
    TARGET_CRS = "TARGET_CRS"
    METHOD = "METHOD"
    CELL_SIZE = "CELL_SIZE"
    POWER = "POWER"
    NEIGHBORS = "NEIGHBORS"
    SEARCH_RADIUS = "SEARCH_RADIUS"
    OUTPUT = "OUTPUT"
    SURVEY_SOURCE = "SURVEY_SOURCE"
    ALLOW_LARGE_GRID = "ALLOW_LARGE_MINIMUM_CURVATURE_GRID"
    NODE_LIMIT_MESSAGE = (
        "Minimum curvature needs {nodes:,} working nodes; the limit is {limit:,}. "
        "Try a cell size of at least {size:.3g} in CRS units, or reduce the extent."
    )

    def createCustomParametersWidget(self, parent=None):
        from ..ui.channel_gridding_dialog import ChannelGriddingDialog

        return ChannelGriddingDialog(self, parent=parent)

    def _node_limit_message(self, nodes, size):
        return self.tr(self.NODE_LIMIT_MESSAGE).format(
            nodes=nodes, limit=_MULTILEVEL_NODE_LIMIT, size=size
        ) + " " + self.tr("To proceed, enable Allow large minimum-curvature grids in Advanced parameters.")

    def name(self):
        return "grid_survey_points"

    def displayName(self):
        return self.tr("Grid survey points to GeoTIFF")

    def group(self):
        return self.tr("Survey data preparation")

    def groupId(self):
        return "survey_data_preparation"

    def __init__(self, survey_source=None):
        super().__init__()
        self.survey_source = survey_source

    def createInstance(self):
        return type(self)(self.survey_source)

    def tr(self, text):
        return translate(text)

    def initAlgorithm(self, config=None):
        source = QgsProcessingParameterString(
            self.SURVEY_SOURCE, text("SurveyStore source", "Origen de SurveyStore", "Origem do SurveyStore"),
            optional=True,
            defaultValue=json.dumps(self.survey_source) if self.survey_source else None,
        )
        self._add_hidden(source)
        points = QgsProcessingParameterFeatureSource(
            self.INPUT, self.tr("Survey point layer"), optional=True,
        )
        if self.survey_source:
            self._add_hidden(points)
        else:
            self.addParameter(points)
        self._add_source_field(self.VALUE_FIELD, "Numeric channel to grid", "value")
        self.addParameter(
            QgsProcessingParameterCrs(
                self.TARGET_CRS,
                self.tr(
                    "Projected output CRS (blank = source CRS or automatic local UTM)"
                ),
                optional=True,
            )
        )
        self.addParameter(QgsProcessingParameterExtent(
            "EXTENT", self.tr("Gridding extent (optional)"), optional=True,
        ))
        self.addParameter(
            QgsProcessingParameterEnum(
                self.METHOD,
                self.tr("Interpolation method"),
                options=[self.tr(label) for label in (
                    "Inverse distance weighting (IDW)", "Nearest neighbor",
                    "Minimum curvature (global thin-plate spline)",
                    "Local thin-plate spline (approximation)",
                    "Sinc(x)/x (windowed 2D interpolator)",
                    "Minimum curvature (multilevel solver)", "Bidirectional flight-line gridding",
                )],
                defaultValue=0,
            )
        )
        self.addParameter(
            QgsProcessingParameterNumber(
                self.CELL_SIZE,
                self.tr(
                    "Cell size in output CRS units (0 = automatic)"
                ),
                type=PROCESSING_NUMBER_DOUBLE,
                defaultValue=0.0,
                minValue=0.0,
            )
        )
        self.addParameter(
            QgsProcessingParameterNumber(
                self.POWER,
                self.tr("IDW power"),
                type=PROCESSING_NUMBER_DOUBLE,
                defaultValue=2.0,
                minValue=0.1,
                maxValue=20.0,
            )
        )
        self.addParameter(
            QgsProcessingParameterNumber(
                self.NEIGHBORS,
                self.tr("Maximum neighbors"),
                type=PROCESSING_NUMBER_INTEGER,
                defaultValue=12,
                minValue=1,
                maxValue=256,
            )
        )
        self.addParameter(
            QgsProcessingParameterNumber(
                self.SEARCH_RADIUS,
                self.tr("Search radius (0 = unlimited, complete FFT-ready rectangle)"),
                type=PROCESSING_NUMBER_DOUBLE,
                defaultValue=0.0,
                minValue=0.0,
            )
        )
        self.addParameter(QgsProcessingParameterNumber(
            "DUMMY_VALUE", self.tr("Numeric dummy value (optional)"),
            type=PROCESSING_NUMBER_DOUBLE, optional=True))
        self._add_source_field("LINE_FIELD", "Flight-line ID field", "line", optional=True)
        self.addParameter(QgsProcessingParameterString(
            "EXCLUDE_LINES", self.tr("Exclude control-line IDs (comma separated)"),
            optional=True))
        self.addParameter(QgsProcessingParameterEnum(
            "LINE_SPACING_DIVISOR", self.tr("Automatic cell size: fraction of flight-line spacing"),
            options=["1/4", "1/5"], defaultValue=0))
        self.addParameter(QgsProcessingParameterEnum(
            "CROSS_METHOD", self.tr("Cross-line interpolation"),
            options=[
                self.tr("Piecewise linear"), self.tr("Shape-preserving cubic (PCHIP)"),
                text("Measured transverse gradient (25% blend)",
                     "Gradiente transversal medido (mezcla del 25 %)",
                     "Gradiente transversal medido (mistura de 25%)"),
                text("Natural cubic spline", "Spline cúbico natural", "Spline cúbica natural"),
                text("Natural cubic with measured transverse gradient (25% blend)",
                     "Cúbico natural con gradiente transversal medido (mezcla del 25 %)",
                     "Cúbica natural com gradiente transversal medido (mistura de 25%)"),
            ], defaultValue=3))
        self.addParameter(QgsProcessingParameterNumber(
            "WORKING_FACTOR", text("Working subdivisions per output cell",
                                   "Subdivisiones de trabajo por celda de salida",
                                   "Subdivisões de trabalho por célula de saída"),
            defaultValue=4, minValue=1, maxValue=4))
        self.addParameter(QgsProcessingParameterNumber(
            "GRID_LINE_AZIMUTH", text("Traverse azimuth (degrees, −1 = estimated)",
                                      "Azimut de vuelo (grados, −1 = estimado)",
                                      "Azimute de voo (graus, −1 = estimado)"),
            type=PROCESSING_NUMBER_DOUBLE, defaultValue=-1., minValue=-1., maxValue=360.))
        gradient_label = text("Transverse gradient field (nT/m)", "Canal de gradiente transversal (nT/m)",
                              "Canal de gradiente transversal (nT/m)")
        if self.survey_source:
            self.addParameter(QgsProcessingParameterString(
                "GRADIENT_FIELD", gradient_label, optional=True,
                defaultValue=self.survey_source.get("transverse_gradient", ""),
            ))
        else:
            self.addParameter(QgsProcessingParameterField(
                "GRADIENT_FIELD", gradient_label, optional=True,
                parentLayerParameterName=self.INPUT, type=QgsProcessingParameterField.DataType.Numeric,
            ))
        self.addParameter(QgsProcessingParameterBoolean(
            "LINE_TREND", self.tr("Remove and restore a planar trend"), defaultValue=False))
        for key, label in (
            ("LINE_GAP", "Maximum gap between flight lines (0 = unlimited)"),
            ("SAMPLE_GAP", "Maximum gap along a flight line (0 = unlimited)"),
        ):
            self.addParameter(QgsProcessingParameterNumber(
                key, self.tr(label), type=PROCESSING_NUMBER_DOUBLE, defaultValue=0.0, minValue=0.0))
        self.addParameter(QgsProcessingParameterFeatureSource(
            "BOUNDARY", self.tr("Survey coverage polygon (survey_boundary)"),
            types=[QgsProcessing.SourceType.TypeVectorPolygon], optional=True))
        self.addParameter(QgsProcessingParameterBoolean(
            "RANGRID_AVERAGE", self.tr("Average observations within each cell before minimum curvature"),
            defaultValue=True))
        self.addParameter(QgsProcessingParameterNumber(
            "TPS_SMOOTHING", self.tr("TPS smoothing (normalized coordinates; not tension)"),
            type=PROCESSING_NUMBER_DOUBLE, defaultValue=0.0, minValue=0.0))
        self.addParameter(QgsProcessingParameterNumber(
            "TPS_NEIGHBORS", self.tr("Local TPS neighbors"),
            type=PROCESSING_NUMBER_INTEGER, defaultValue=64, minValue=3, maxValue=512))
        allow_large_grid = QgsProcessingParameterBoolean(
            self.ALLOW_LARGE_GRID, self.tr("Allow large minimum-curvature grids"),
            defaultValue=False,
        )
        allow_large_grid.setFlags(
            allow_large_grid.flags() | QgsProcessingParameterDefinition.Flag.FlagAdvanced
        )
        self.addParameter(allow_large_grid)
        self.addParameter(QgsProcessingParameterNumber(
            "RANGRID_TOLERANCE", self.tr("Minimum-curvature tolerance (channel units)"),
            type=PROCESSING_NUMBER_DOUBLE, defaultValue=0.01258, minValue=1e-12))
        self.addParameter(QgsProcessingParameterNumber(
            "RANGRID_PASS_TOLERANCE", self.tr("Minimum-curvature pass tolerance (%)"),
            type=PROCESSING_NUMBER_DOUBLE, defaultValue=99.0, minValue=0.1, maxValue=100.0))
        self.addParameter(QgsProcessingParameterNumber(
            "RANGRID_MAX_ITERATIONS", self.tr("Minimum-curvature maximum iterations"),
            type=PROCESSING_NUMBER_INTEGER, defaultValue=100, minValue=1, maxValue=10000))
        self.addParameter(QgsProcessingParameterNumber(
            "RANGRID_TENSION", self.tr("Minimum-curvature internal tension (0–1)"),
            type=PROCESSING_NUMBER_DOUBLE, defaultValue=0.0, minValue=0.0, maxValue=1.0))
        self.addParameter(QgsProcessingParameterEnum(
            "RANGRID_COARSE_GRID", self.tr("Minimum-curvature starting coarse grid"),
            options=["16", "8", "4", "2", "1"], defaultValue=0))
        self.addParameter(QgsProcessingParameterNumber(
            "RANGRID_SEARCH_RADIUS", self.tr("Minimum-curvature starting search radius"),
            type=PROCESSING_NUMBER_DOUBLE, defaultValue=0.0, minValue=0.0))

        self.addParameter(QgsProcessingParameterNumber(
            "RANGRID_DESAMPLE", self.tr("Minimum-curvature desample factor"),
            type=PROCESSING_NUMBER_INTEGER, defaultValue=1, minValue=1, maxValue=64))
        self.addParameter(QgsProcessingParameterNumber(
            "RANGRID_WEIGHT_POWER", self.tr("Minimum-curvature weighting power"),
            type=PROCESSING_NUMBER_DOUBLE, defaultValue=2.0, minValue=0.1, maxValue=20.0))
        self.addParameter(QgsProcessingParameterNumber(
            "RANGRID_WEIGHT_SLOPE", self.tr("Minimum-curvature weighting slope (reserved: use 0)"),
            type=PROCESSING_NUMBER_DOUBLE, defaultValue=0.0, minValue=0.0, maxValue=1000.0))
        self.addParameter(QgsProcessingParameterNumber(
            "SINC_RADIUS", self.tr("Sinc(x)/x support radius (sample spacings)"),
            type=PROCESSING_NUMBER_INTEGER, defaultValue=4, minValue=1, maxValue=32))
        self.addParameter(QgsProcessingParameterNumber(
            "SINC_SPACING", self.tr("Sinc original X sample spacing (required)"),
            type=PROCESSING_NUMBER_DOUBLE, defaultValue=0.0, minValue=0.0))
        self.addParameter(QgsProcessingParameterNumber(
            "SINC_SPACING_Y", self.tr("Sinc original Y spacing (0 = X spacing)"),
            type=PROCESSING_NUMBER_DOUBLE, defaultValue=0.0, minValue=0.0))
        for method, key in BLANKING_PARAMETERS.items():
            label = self.parameterDefinition("METHOD").options()[method]
            description = text(
                "{method}: blanking distance (-1 = twice the line spacing, 0 = off)",
                "{method}: distancia de enmascarado (-1 = dos veces el espaciado, 0 = desactivado)",
                "{method}: distância de mascaramento (-1 = duas vezes o espaçamento, 0 = desativado)",
            ).format(method=label)
            self.addParameter(QgsProcessingParameterNumber(
                key, description, type=PROCESSING_NUMBER_DOUBLE,
                defaultValue=0.0, minValue=AUTOMATIC_BLANKING))
        self.addParameter(
            QgsProcessingParameterRasterDestination(
                self.OUTPUT, self.tr("Gridded GeoTIFF")
            )
        )

        for key in set().union(*METHOD_PARAMETERS.values()) - set(METHOD_PARAMETERS[0]):
            parameter = self.parameterDefinition(key)
            parameter.setFlags(parameter.flags() | QgsProcessingParameterDefinition.Flag.FlagAdvanced)

    def _add_hidden(self, parameter):
        parameter.setFlags(parameter.flags() | QgsProcessingParameterDefinition.Flag.FlagHidden)
        self.addParameter(parameter)

    def _add_source_field(self, key, label, role, optional=False):
        if self.survey_source:
            self._add_hidden(QgsProcessingParameterString(
                key, self.tr(label), defaultValue=self.survey_source[role], optional=optional,
            ))
        else:
            self.addParameter(QgsProcessingParameterField(
                key, self.tr(label), parentLayerParameterName=self.INPUT, optional=optional,
            ))

    def observation_source(self, parameters, context):
        encoded = self.parameterAsString(parameters, self.SURVEY_SOURCE, context)
        if encoded:
            try:
                return SurveyStoreGridSource(json.loads(encoded))
            except (KeyError, ValueError, TypeError, OSError) as error:
                raise QgsProcessingException(str(error)) from error
        return self.parameterAsSource(parameters, self.INPUT, context)

    def processAlgorithm(self, parameters, context, feedback):
        output = self.parameterAsOutputLayer(parameters, self.OUTPUT, context)
        # Publish only a complete raster, including when Processing cancels during writing.
        with TemporaryDirectory(prefix=".tw-grid-", dir=Path(output).absolute().parent,
                                ignore_cleanup_errors=True) as folder:
            staged = str(Path(folder) / Path(output).name)
            result = self._grid(parameters, context, feedback, staged)
            if result and not feedback.isCanceled():
                os.replace(staged, output)
                os.replace(sidecar(staged), sidecar(output))
                if context.willLoadLayerOnCompletion(output):
                    details = context.layerToLoadOnCompletionDetails(output)
                    if self._uses_temporary_output(parameters, self.OUTPUT):
                        details.name = result[self.OUTPUT]
                feedback.setProgress(100)
                return {self.OUTPUT: output}
        return {}

    def _grid(self, parameters, context, feedback, output):
        source = self.observation_source(parameters, context)
        if source is None:
            raise QgsProcessingException("A valid survey point layer is required.")
        value_field = self.parameterAsString(parameters, self.VALUE_FIELD, context)
        if source.fields().indexOf(value_field) < 0:
            raise QgsProcessingException(f"Channel does not exist: {value_field}")
        source_crs = source.sourceCrs()
        target_crs = self.parameterAsCrs(parameters, self.TARGET_CRS, context)
        if not target_crs.isValid():
            if not source_crs.isValid():
                raise QgsProcessingException("Choose a projected output CRS.")
            try:
                target_crs = self._automatic_target_crs(source, source_crs, feedback)
            except InterruptedError:
                return {}
        if target_crs.isGeographic():
            raise QgsProcessingException(
                "Gridding requires a projected CRS with linear units. Choose a suitable UTM CRS."
            )
        transform = None
        if source_crs.isValid() and source_crs != target_crs:
            transform = QgsCoordinateTransform(
                source_crs, target_crs, context.transformContext()
            )

        method = self.parameterAsInt(parameters, self.METHOD, context)
        cross_method = (self.parameterAsInt(parameters, "CROSS_METHOD", context)
                        if "CROSS_METHOD" in parameters else 0)
        working_factor = (self.parameterAsInt(parameters, "WORKING_FACTOR", context)
                          if "WORKING_FACTOR" in parameters else (4 if cross_method >= 3 else 1))
        azimuth = self.parameterAsDouble(parameters, "GRID_LINE_AZIMUTH", context)
        gradient_field = None
        if method == 6 and cross_method in (2, 4):
            gradient_field = self.parameterAsString(parameters, "GRADIENT_FIELD", context).strip()
            if not gradient_field or source.fields().indexOf(gradient_field) < 0:
                raise QgsProcessingException(text(
                    "Choose a measured transverse gradient field in nT/m.",
                    "Selecciona un canal de gradiente transversal medido en nT/m.",
                    "Selecione um canal de gradiente transversal medido em nT/m.",
                ))
            require_metre_projected_crs(target_crs.toWkt(), text(
                "Measured transverse gradient", "Gradiente transversal medido", "Gradiente transversal medido"))
        line_field = self.parameterAsString(parameters, "LINE_FIELD", context)
        if method == 6 and not line_field:
            raise QgsProcessingException(self.tr("Choose a flight-line ID field for bidirectional gridding."))
        if line_field and source.fields().indexOf(line_field) < 0:
            raise QgsProcessingException(self.tr("The flight-line ID field does not exist."))
        dummy = (self.parameterAsDouble(parameters, "DUMMY_VALUE", context)
                 if parameters.get("DUMMY_VALUE") not in (None, "") else None)
        excluded = self.parameterAsString(parameters, "EXCLUDE_LINES", context)
        if excluded.strip() and not line_field:
            raise QgsProcessingException(self.tr("Select a line field before excluding control lines."))
        extent = self.parameterAsExtent(parameters, "EXTENT", context, target_crs)
        survey_dates = set()
        try:
            observations = self.collect_observations(
                source, value_field, line_field, transform, dummy, excluded, feedback, extent,
                survey_dates=survey_dates, gradient_field=gradient_field,
            )
        except InterruptedError:
            return {}
        except (ValueError, TypeError) as error:
            raise QgsProcessingException(str(error)) from error
        if feedback.isCanceled():
            return {}
        coordinates, values, line_ids = observations[:3]
        gradient = observations[3] if gradient_field else None
        divisor = 4 + self.parameterAsInt(parameters, "LINE_SPACING_DIVISOR", context)
        blanking_key = BLANKING_PARAMETERS.get(method)
        blanking = self.parameterAsDouble(parameters, blanking_key, context) if blanking_key else 0.0
        if AUTOMATIC_BLANKING < blanking < 0.0:
            raise QgsProcessingException(text(
                "Use -1 for automatic blanking, 0 to disable it, or a positive distance.",
                "Use -1 para enmascarado automático, 0 para desactivarlo o una distancia positiva.",
                "Use -1 para mascaramento automático, 0 para desativá-lo ou uma distância positiva.",
            ))
        line_spacing = None
        if blanking == AUTOMATIC_BLANKING:
            if line_ids is not None:
                try:
                    line_spacing = divisor * suggest_survey_cell_size(coordinates, line_ids, divisor)
                except ValueError:
                    pass
            blanking = 2.0 * line_spacing if line_spacing is not None else 0.0
            if line_spacing is None:
                feedback.pushWarning(text(
                    "Could not estimate flight-line spacing. Set a blanking distance to mask unsupported cells.",
                    "No se pudo estimar el espaciado entre líneas de vuelo. Indique una distancia de enmascarado para excluir celdas sin soporte.",
                    "Não foi possível estimar o espaçamento entre linhas de voo. Informe uma distância de mascaramento para excluir células sem suporte.",
                ))
            else:
                feedback.pushInfo(text(
                    "Automatic blanking: {distance:.3f} CRS units (twice the flight-line spacing).",
                    "Enmascarado automático: {distance:.3f} unidades del SRC (dos veces el espaciado entre líneas).",
                    "Mascaramento automático: {distance:.3f} unidades do SRC (duas vezes o espaçamento entre linhas).",
                ).format(distance=blanking))
        try:
            bidirectional = BidirectionalGridder(
                coordinates, values, line_ids,
                trend=self.parameterAsBool(parameters, "LINE_TREND", context),
                cross_method=("linear", "pchip", "pchip", "cubic", "cubic")[cross_method],
                working_factor=working_factor,
                line_azimuth=None if azimuth == -1 else azimuth,
                blanking_distance=blanking,
                max_line_gap=self.parameterAsDouble(parameters, "LINE_GAP", context),
                max_sample_gap=self.parameterAsDouble(parameters, "SAMPLE_GAP", context),
                transverse_gradient=gradient,
            ) if method == 6 else None
        except ValueError as error:
            raise QgsProcessingException(str(error)) from error
        minimum = coordinates.min(axis=0)
        maximum = coordinates.max(axis=0)
        width, height = maximum - minimum
        if width <= 0.0 or height <= 0.0:
            raise QgsProcessingException(
                "The survey points do not span a two-dimensional area."
            )
        if not extent.isEmpty():
            minimum = np.array([extent.xMinimum(), extent.yMinimum()])
            maximum = np.array([extent.xMaximum(), extent.yMaximum()])
            width, height = maximum - minimum

        cell_size = self.parameterAsDouble(parameters, self.CELL_SIZE, context)
        if cell_size <= 0.0:
            try:
                cell_size = suggest_survey_cell_size(
                    coordinates, line_ids, divisor,
                    line_spacing=bidirectional.line_spacing if bidirectional is not None else line_spacing,
                )
            except ValueError as error:
                raise QgsProcessingException(str(error)) from error
            feedback.pushInfo(self.tr("Automatic cell size: {size:.3f} CRS units.").format(size=cell_size))
        if extent.isEmpty():
            columns = int(math.ceil(width / cell_size)) + 1
            rows = int(math.ceil(height / cell_size)) + 1
        else:
            columns = int(math.ceil(width / cell_size))
            rows = int(math.ceil(height / cell_size))
            minimum[0] += 0.5 * cell_size
            maximum[1] -= 0.5 * cell_size
        cell_count = rows * columns
        allow_large_grid = self.parameterAsBool(parameters, self.ALLOW_LARGE_GRID, context)
        working_nodes = (rows+4)*(columns+4)
        if method == 5 and working_nodes > _MULTILEVEL_NODE_LIMIT and not allow_large_grid:
            raise QgsProcessingException(self._node_limit_message(
                working_nodes, minimum_curvature_cell_size(width, height)
            ))
        if cell_count > 100_000_000:
            raise QgsProcessingException(
                f"Requested grid has {cell_count:,} cells. Increase cell size to stay below 100 million."
            )
        radius = self.parameterAsDouble(parameters, self.SEARCH_RADIUS, context)
        query_radius = np.inf if radius <= 0.0 else radius
        if method not in range(7):
            raise QgsProcessingException("Unknown interpolation method.")
        neighbors = min(
            self.parameterAsInt(parameters, self.NEIGHBORS, context), len(values)
        )
        power = self.parameterAsDouble(parameters, self.POWER, context)

        try:
            distance_gridder = DistanceGridder(coordinates, values) if method in (0, 1, 2, 3) else None
        except ImportError as error:
            raise QgsProcessingException(
                "SciPy is required for survey gridding. Use TerraWorkbench's built-in dependency manager."
            ) from error
        tps = None
        minimum_curvature = None
        sinc = None
        smoothing = self.parameterAsDouble(parameters, "TPS_SMOOTHING", context)
        if method in (2, 3):
            tps_neighbors = self.parameterAsInt(parameters, "TPS_NEIGHBORS", context) if method == 3 else 0
            try:
                tps = ThinPlateGridder(coordinates, values, smoothing, tps_neighbors)
            except (ValueError, np.linalg.LinAlgError) as error:
                raise QgsProcessingException(str(error)) from error
            feedback.pushInfo(f"TPS: {tps.duplicate_count} coincident observations averaged; "
                              f"neighbors={tps.neighbors or 'global'}; normalized smoothing={smoothing}. "
                              "Search radius masks output by nearest-point distance; it does not restrict TPS fitting points.")
        if method == 5:
            coarse_options = (16, 8, 4, 2, 1)
            coarse_index = self.parameterAsInt(parameters, "RANGRID_COARSE_GRID", context)
            coarse_grid = coarse_options[max(0, min(coarse_index, len(coarse_options) - 1))]
            rangrid_radius = self.parameterAsDouble(parameters, "RANGRID_SEARCH_RADIUS", context)
            try:
                minimum_curvature = MinimumCurvatureGridder(
                    coordinates,
                    values,
                    cell_size,
                    average_cells=self.parameterAsBool(parameters, "RANGRID_AVERAGE", context),
                    blanking_distance=blanking,
                    desample_factor=self.parameterAsInt(parameters, "RANGRID_DESAMPLE", context),
                    search_radius=rangrid_radius,
                    weighting_power=self.parameterAsDouble(parameters, "RANGRID_WEIGHT_POWER", context),
                    weighting_slope=self.parameterAsDouble(parameters, "RANGRID_WEIGHT_SLOPE", context),
                    tolerance=self.parameterAsDouble(parameters, "RANGRID_TOLERANCE", context),
                    pass_tolerance=self.parameterAsDouble(parameters, "RANGRID_PASS_TOLERANCE", context),
                    max_iterations=self.parameterAsInt(parameters, "RANGRID_MAX_ITERATIONS", context),
                    tension=self.parameterAsDouble(parameters, "RANGRID_TENSION", context),
                    coarse_grid=coarse_grid,
                    allow_large_grid=allow_large_grid,
                )
            except ValueError as error:
                raise QgsProcessingException(str(error)) from error
        if method == 4:
            sinc_spacing = self.parameterAsDouble(parameters, "SINC_SPACING", context)
            if sinc_spacing <= 0.0:
                raise QgsProcessingException("Specify the original sample spacing for sinc, independently of output cell size.")
            try:
                sinc = SincGridder(
                    coordinates,
                    values,
                    (sinc_spacing, self.parameterAsDouble(parameters, "SINC_SPACING_Y", context) or sinc_spacing),
                    radius=self.parameterAsInt(parameters, "SINC_RADIUS", context),
                    blanking_distance=blanking,
                )
            except ValueError as error:
                raise QgsProcessingException(str(error)) from error
            feedback.pushInfo(
                "Sinc(x)/x: windowed two-dimensional interpolator; "
                f"spacing={sinc_spacing:g}, radius={sinc.radius} sample spacings."
            )
        x_centers = minimum[0] + np.arange(columns) * cell_size
        y_ascending = (maximum[1] - np.arange(rows) * cell_size)[::-1]
        boundary = self._coverage_mask(parameters, context, target_crs)
        solved = None
        try:
            if minimum_curvature is not None:
                solved = minimum_curvature.grid(
                    x_centers, y_ascending, canceled=feedback.isCanceled,
                    progress=lambda fraction: feedback.setProgress(20.0 + 60.0 * fraction),
                )[::-1]
            elif bidirectional is not None:
                solved = bidirectional.grid(x_centers, y_ascending, canceled=feedback.isCanceled)[::-1]
        except InterruptedError:
            return {}
        except MinimumCurvatureNodeLimitError as error:
            raise QgsProcessingException(self._node_limit_message(
                error.nodes, error.suggested_cell_size
            )) from error
        except ValueError as error:
            raise QgsProcessingException(str(error)) from error
        dataset = gdal.GetDriverByName("GTiff").Create(
            output,
            columns,
            rows,
            1,
            gdal.GDT_Float32,
            options=[
                "TILED=YES",
                "COMPRESS=DEFLATE",
                "PREDICTOR=3",
                "BIGTIFF=IF_SAFER",
            ],
        )
        if dataset is None:
            raise QgsProcessingException("Could not create the output GeoTIFF.")
        origin_x = minimum[0] - 0.5 * cell_size
        origin_y = maximum[1] + 0.5 * cell_size
        dataset.SetGeoTransform((origin_x, cell_size, 0.0, origin_y, 0.0, -cell_size))
        dataset.SetProjection(target_crs.toWkt())
        dataset.SetMetadata(
            {
                "SOURCE_FORMAT": "SurveyStore Parquet" if isinstance(source, SurveyStoreGridSource)
                else "QGIS survey point layer",
                "VALUE_FIELD": value_field,
                "INTERPOLATION": (
                    "IDW",
                    "Nearest neighbor",
                    "Global thin-plate spline",
                    "Local thin-plate spline approximation",
                    "Sinc(x)/x windowed 2D interpolator",
                    "Minimum curvature (multilevel)",
                    "Bidirectional flight-line gridding",
                )[method],
                "CELL_SIZE": str(cell_size),
                "DUMMY_VALUE": "" if dummy is None else str(dummy),
                "SEARCH_RADIUS": "unlimited" if radius <= 0.0 else str(radius),
                "NEIGHBORS": str(neighbors),
                "IDW_POWER": str(power),
            }
        )
        dated = [date for value in survey_dates if (date := parse_survey_date(value)) is not None]
        if dated:
            dataset.SetMetadataItem("SURVEY_START", min(dated).isoformat())
            dataset.SetMetadataItem("SURVEY_END", max(dated).isoformat())
        elif isinstance(source, SurveyStoreGridSource) and (day := survey_metadata_date(None, source.metadata)):
            dataset.SetMetadataItem("TW_SURVEY_DATE", day.isoformat())
        if line_spacing is not None:
            dataset.SetMetadataItem("FLIGHT_LINE_SPACING", str(line_spacing))
        if tps is not None:
            import scipy
            dataset.SetMetadataItem("TPS_BACKEND", "SciPy RBFInterpolator " + scipy.__version__)
            dataset.SetMetadataItem("TPS_SMOOTHING", str(smoothing))
            dataset.SetMetadataItem("TPS_NEIGHBORS", str(tps.neighbors or "global"))
            dataset.SetMetadataItem("TPS_COORDINATE_SCALE", str(tps.scale))
            dataset.SetMetadataItem("TPS_DUPLICATES_AVERAGED", str(tps.duplicate_count))
            dataset.SetMetadataItem("TPS_RADIUS_MEANING", "Output nearest-point distance mask only")
        dataset.SetMetadataItem("COVERAGE_MASK", str(boundary is not None))
        if minimum_curvature is not None:
            dataset.SetMetadataItem("RANGRID_ALGORITHM", "Independent multilevel minimum-curvature solver")
            dataset.SetMetadataItem("RANGRID_TOLERANCE", str(minimum_curvature.tolerance))
            dataset.SetMetadataItem("RANGRID_PASS_TOLERANCE", str(minimum_curvature.pass_tolerance))
            dataset.SetMetadataItem("RANGRID_MAX_ITERATIONS", str(minimum_curvature.max_iterations))
            dataset.SetMetadataItem("RANGRID_TENSION", str(minimum_curvature.tension))
            dataset.SetMetadataItem("RANGRID_COARSE_GRID", str(minimum_curvature.coarse_grid))
            dataset.SetMetadataItem("RANGRID_SEARCH_RADIUS", str(minimum_curvature.search_radius))
            dataset.SetMetadataItem("RANGRID_BLANKING", str(minimum_curvature.blanking_distance))
            dataset.SetMetadataItem("RANGRID_DESAMPLE", str(minimum_curvature.desample_factor))
            dataset.SetMetadataItem("RANGRID_WEIGHT_POWER", str(minimum_curvature.weighting_power))
            dataset.SetMetadataItem("RANGRID_WEIGHT_SLOPE", str(minimum_curvature.weighting_slope))
            dataset.SetMetadataItem("RANGRID_PROPRIETARY_EQUIVALENCE", "false")
        if sinc is not None:
            dataset.SetMetadataItem("SINC_ALGORITHM", "Windowed two-dimensional sinc(x)/x interpolator")
            dataset.SetMetadataItem("SINC_SPACING_X", str(sinc.spacing[0]))
            dataset.SetMetadataItem("SINC_SPACING_Y", str(sinc.spacing[1]))
            dataset.SetMetadataItem("SINC_RADIUS", str(sinc.radius))
            dataset.SetMetadataItem("SINC_BLANKING", str(sinc.blanking_distance))
        if bidirectional is not None:
            dataset.SetMetadataItem("FLIGHT_LINE_SPACING", str(bidirectional.line_spacing))
            dataset.SetMetadataItem("CROSS_METHOD", bidirectional.cross_method)
            dataset.SetMetadataItem("WORKING_FACTOR", str(bidirectional.working_factor))
            direction = np.degrees(np.arctan2(*bidirectional.frame[:, 0])) % 180
            dataset.SetMetadataItem("GRID_LINE_AZIMUTH", str(direction))
            dataset.SetMetadataItem("LINE_TREND", str(bidirectional.trend))
            dataset.SetMetadataItem("LINE_BLANKING", str(bidirectional.blanking_distance))
            dataset.SetMetadataItem("MAX_LINE_GAP", str(bidirectional.max_line_gap))
            dataset.SetMetadataItem("MAX_SAMPLE_GAP", str(bidirectional.max_sample_gap))
            if gradient_field:
                dataset.SetMetadataItem("TRANSVERSE_GRADIENT_FIELD", gradient_field)
                dataset.SetMetadataItem("TRANSVERSE_GRADIENT_BLEND", "0.25")
                dataset.SetMetadataItem("TRANSVERSE_GRADIENT_SIGN", str(bidirectional.transverse_gradient_sign))
        band = dataset.GetRasterBand(1)
        nodata = -3.4028234663852886e38
        band.SetNoDataValue(nodata)
        if minimum_curvature is not None:
            dataset.SetMetadataItem("TW_MINIMUM_CURVATURE", json.dumps(minimum_curvature.metadata))
            if not minimum_curvature.metadata["converged"]:
                feedback.reportError(translate("Minimum curvature reached the iteration limit without meeting convergence tolerance."), fatalError=False)
            feedback.pushInfo(f"Minimum-curvature levels: {minimum_curvature.metadata['levels']}")
        block_rows = max(1, min(128, 65536 // columns))
        for row_start in range(0, rows, block_rows):
            if feedback.isCanceled():
                dataset = None
                return {}
            row_end = min(rows, row_start + block_rows)
            y_centers = maximum[1] - np.arange(row_start, row_end) * cell_size
            grid_x, grid_y = np.meshgrid(x_centers, y_centers)
            query = np.column_stack((grid_x.ravel(), grid_y.ravel()))
            if solved is not None:
                result = solved[row_start:row_end].ravel()
                if boundary is not None:
                    result = np.where(boundary(query), result, np.nan)
                if np.any(np.abs(result[np.isfinite(result)]) > np.finfo(np.float32).max):
                    dataset = None
                    raise QgsProcessingException("Interpolation output exceeds Float32 range.")
                result = np.where(np.isfinite(result), result, nodata).astype(np.float32)
                band.WriteArray(result.reshape(row_end - row_start, columns), 0, row_start)
                feedback.setProgress(80.0 + 19.0 * row_end / rows)
                continue
            if tps is not None:
                distances = distance_gridder.nearest_distances(query)
                supported = distances <= query_radius
                result = np.full(len(query), nodata, dtype=np.float64)
                # Bound TPS evaluation memory independently of raster width.
                indices = np.flatnonzero(supported)
                try:
                    for start in range(0, len(indices), 2048):
                        if feedback.isCanceled():
                            dataset = None
                            return {}
                        selected = indices[start:start + 2048]
                        result[selected] = tps(query[selected])
                except ValueError as error:
                    dataset = None
                    raise QgsProcessingException(str(error)) from error
                if np.any(np.abs(result[supported]) > np.finfo(np.float32).max):
                    dataset = None
                    raise QgsProcessingException("TPS output exceeds Float32 range; rescale the input.")
                if boundary is not None:
                    result[~boundary(query)] = nodata
                band.WriteArray(result.reshape(row_end - row_start, columns).astype(np.float32), 0, row_start)
                feedback.setProgress(20.0 + 79.0 * row_end / rows)
                continue
            if sinc is not None:
                try:
                    result = sinc.evaluate(query, canceled=feedback.isCanceled)
                except InterruptedError:
                    dataset = None
                    return {}
                if np.any(np.abs(result[np.isfinite(result)]) > np.finfo(np.float32).max):
                    dataset = None
                    raise QgsProcessingException("Interpolation output exceeds Float32 range.")
                result = np.where(np.isfinite(result), result, nodata).astype(np.float32)
                if boundary is not None:
                    result[~boundary(query)] = nodata
                band.WriteArray(result.reshape(row_end - row_start, columns), 0, row_start)
                feedback.setProgress(20.0 + 79.0 * row_end / rows)
                continue
            k = 1 if method == 1 else neighbors
            result = distance_gridder.evaluate(query, k, query_radius, power, nodata)
            if boundary is not None:
                result[~boundary(query)] = nodata
            band.WriteArray(result.reshape(row_end - row_start, columns), 0, row_start)
            feedback.setProgress(20.0 + 79.0 * row_end / rows)
        band.SetDescription(f"Gridded {value_field}")
        band.FlushCache()
        parents = [workspace_document(source.store, source.database)] if isinstance(source, SurveyStoreGridSource) else []
        blocks = (band.ReadAsArray(0, start, columns, min(block_rows, rows - start))
                  for start in range(0, rows, block_rows))
        attach(dataset, output, blocks, parents=parents)
        dataset.FlushCache()
        dataset = None
        units = QgsUnitTypes.toAbbreviatedString(target_crs.mapUnits())
        label = text(
            "Grid {channel} {size:g} {units}",
            "Grilla {channel} {size:g} {units}",
            "Grade {channel} {size:g} {units}",
        ).format(channel=value_field, size=cell_size, units=units).rstrip()
        return {self.OUTPUT: label}

    @staticmethod
    def collect_observations(source, value_field, line_field, transform, dummy, excluded, feedback,
                             extent=None, *, survey_dates=None, gradient_field=None):
        """Shared finite-point ingestion for preview and execution; no UI state."""
        excluded = {value.strip() for value in excluded.split(",") if value.strip()}
        if isinstance(source, SurveyStoreGridSource):
            return source.collect(value_field, line_field, transform, dummy, excluded, feedback, extent,
                                  survey_dates, gradient_field)
        blocks = []
        block = np.empty((65536, 3 + bool(line_field) + bool(gradient_field)))
        used = 0
        line_codes = {}
        total = source.featureCount()
        clip = extent is not None and not extent.isEmpty()
        date_field = survey_date_channel(source.fields().names()) if survey_dates is not None else None
        attributes = list(dict.fromkeys(key for key in (value_field, line_field, date_field, gradient_field) if key))
        request = QgsFeatureRequest().setSubsetOfAttributes(attributes, source.fields())
        for index, feature in enumerate(source.getFeatures(request)):
            if feedback.isCanceled():
                raise InterruptedError("Processing canceled.")
            geometry = feature.geometry()
            if not geometry or geometry.isEmpty():
                continue
            point = geometry.asPoint() if geometry.type() == QgsWkbTypes.GeometryType.PointGeometry and not geometry.isMultipart() else geometry.centroid().asPoint()
            if transform is not None:
                point = transform.transform(point)
            if clip and not extent.contains(point):
                continue
            try:
                value = float(feature[value_field])
            except (TypeError, ValueError):
                continue
            if math.isfinite(point.x()) and math.isfinite(point.y()) and math.isfinite(value) and value != dummy:
                block[used, :3] = point.x(), point.y(), value
                if line_field:
                    label = feature[line_field]
                    if QgsVariantUtils.isNull(label) or str(label) in excluded:
                        continue
                    block[used, 3] = line_codes.setdefault(label, len(line_codes))
                if gradient_field:
                    try:
                        block[used, -1] = float(feature[gradient_field])
                    except (TypeError, ValueError):
                        block[used, -1] = np.nan
                if date_field:
                    date = feature[date_field]
                    if not QgsVariantUtils.isNull(date):
                        survey_dates.add(str(date.toPyDate() if callable(getattr(date, "toPyDate", None)) else date))
                used += 1
                if used == len(block):
                    blocks.append(block)
                    block = np.empty_like(block)
                    used = 0
            if total > 0 and index % 10000 == 0:
                feedback.setProgress(min(20.0, 20.0 * index / total))
        blocks.append(block[:used])
        observations = np.concatenate(blocks)
        del blocks, block
        if len(observations) < 3:
            raise QgsProcessingException("At least three finite survey points are required.")
        coordinates = np.ascontiguousarray(observations[:, :2])
        values = observations[:, 2].copy()
        line_ids = observations[:, 3].astype(np.int32) if line_field else None
        gradient = observations[:, -1].copy() if gradient_field else None
        del observations
        result = coordinates, values, line_ids
        return (*result, gradient) if gradient_field else result

    def _coverage_mask(self, parameters, context, target_crs):
        from qgis.core import QgsGeometry, QgsPoint

        source = self.parameterAsSource(parameters, "BOUNDARY", context)
        if source is None:
            return None
        if not source.sourceCrs().isValid():
            raise QgsProcessingException(self.tr("The coverage polygon needs a valid CRS."))
        transform = QgsCoordinateTransform(source.sourceCrs(), target_crs, context.transformContext())
        polygons = []
        for feature in source.getFeatures():
            polygon = feature.geometry()
            if not polygon.isEmpty():
                polygon.transform(transform)
                polygons.append(polygon)
        coverage = QgsGeometry.unaryUnion(polygons)
        if coverage.isEmpty():
            raise QgsProcessingException(self.tr("The coverage polygon is empty."))
        try:
            from shapely import from_wkb, intersects_xy, prepare
        except ImportError:
            engine = QgsGeometry.createGeometryEngine(coverage.constGet())
            engine.prepareGeometry()

            def intersects(query):
                # Keep coverage alive in the closure for engine's const geometry;
                # pass QgsPoint directly instead of a temporary QgsGeometry.constGet().
                return np.fromiter(
                    (engine.intersects(QgsPoint(float(x), float(y))) for x, y in query),
                    dtype=bool, count=len(query)) if not coverage.isEmpty() else np.zeros(len(query), dtype=bool)
        else:
            shape = from_wkb(bytes(coverage.asWkb()))
            prepare(shape)

            def intersects(query):
                return intersects_xy(shape, query[:, 0], query[:, 1])

        return intersects

    @staticmethod
    def _automatic_target_crs(source, source_crs, feedback=None):
        if not source_crs.isGeographic():
            return source_crs
        center = (source.center(feedback) if isinstance(source, SurveyStoreGridSource)
                  else source.sourceExtent().center())
        longitude, latitude = center.x(), center.y()
        zone = max(1, min(60, int(math.floor((longitude + 180.0) / 6.0)) + 1))
        epsg = (32600 if latitude >= 0.0 else 32700) + zone
        return QgsCoordinateReferenceSystem(f"EPSG:{epsg}")

    def shortHelpString(self):
        groups = "".join(
            "<p><b>" + self.parameterDefinition("METHOD").options()[method] + "</b>: "
            + "; ".join(self.parameterDefinition(key).description() for key in keys) + "</p>"
            for method, keys in METHOD_PARAMETERS.items()
        )
        return groups + self.tr(
            "Grid a numeric survey channel in a projected CRS. With a flight-line ID field, "
            "automatic cell size uses one quarter or one fifth of the median line spacing. "
            "Without line IDs, automatic cell size uses point density. Bidirectional gridding "
            "requires roughly parallel flight lines. Select production lines and exclude tie lines. "
            "Distance limits and the coverage polygon write unsupported cells as NoData."
        ) + "<p>" + text(
            "Natural cubic uses a flight-aligned mesh four times finer than the output cell by default. "
            "It joins nearby flight segments and resamples cubically within supported areas. "
            "Select PCHIP with one subdivision to replay historical PCHIP settings.",
            "El cúbico natural usa por defecto una malla de vuelo cuatro veces más fina que la celda de salida. "
            "Une tramos de vuelo próximos y remuestrea con un método cúbico dentro del soporte. "
            "Selecciona PCHIP con una subdivisión para reproducir los ajustes PCHIP históricos.",
            "A cúbica natural usa por padrão uma malha de voo quatro vezes mais fina que a célula de saída. "
            "Une trechos de voo próximos e reamostra com um método cúbico dentro do suporte. "
            "Selecione PCHIP com uma subdivisão para reproduzir os ajustes históricos de PCHIP.",
        ) + "</p>"
