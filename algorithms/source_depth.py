"""QGIS layer inputs and vector catalogues for the source-depth core."""

import json

import numpy as np
from qgis.core import (
    QgsFeature,
    QgsFeatureSink,
    QgsField,
    QgsFields,
    QgsGeometry,
    QgsPointXY,
    QgsProcessing,
    QgsProcessingException,
    QgsProcessingOutputString,
    QgsProcessingParameterBand,
    QgsProcessingParameterEnum,
    QgsProcessingParameterFeatureSink,
    QgsProcessingParameterFeatureSource,
    QgsProcessingParameterField,
    QgsProcessingParameterNumber,
    QgsProcessingParameterRasterLayer,
    QgsProcessingParameterString,
    QgsWkbTypes,
    QgsVariantUtils,
)

from .base import ProcessingAlgorithmBase
from ..qgis_plugin.crs_utils import require_metre_projected_crs
from ..qgis_plugin.qgis_compat import (
    FIELD_TYPE_DOUBLE,
    FIELD_TYPE_STRING,
    PROCESSING_NUMBER_DOUBLE,
    PROCESSING_NUMBER_INTEGER,
)
from ..qgis_plugin.raster_io import nodata_mask, read_raster
from ..terraworkbench_core.depth_samples import (
    interpolate_depth_samples,
    sample_lattice,
)
from ..terraworkbench_core.source_depth import interpret_grid
from ..ui.i18n import translate
from ..ui.survey_workspace_dialog import tr


_METRICS = (
    "depth",
    "z",
    "depth_std",
    "relative_depth_error",
    "relative_residual",
    "condition",
    "rmse",
    "wavenumber",
    "background",
    "contact_offset",
    "structural_index",
    "profile",
    "sample",
    "window_start",
    "window_row",
    "window_column",
    "samples",
)


class SourceDepthAlgorithm(ProcessingAlgorithmBase):
    """Shared form and sink for Euler, Werner and profile SPI."""

    def name(self):
        return "source_depth_" + self.method

    def group(self):
        return translate("Source depth interpretation")

    def groupId(self):
        return "source_depth"

    def createInstance(self):
        return type(self)()

    def shortHelpString(self):
        return translate(
            "Choose one input in a projected metric CRS. Use level observations and enter their elevation. For point layers, choose a numeric field. Set cell size and search radius for IDW, or use zero cell size for a complete regular lattice. Werner and SPI assume local two-dimensional sources across the selected profile direction. The log records rejection counts and thresholds."
        )

    def initAlgorithm(self, config=None):
        self.addParameter(QgsProcessingParameterString(
            'ROBUSTNESS_RUNS', tr('Robustness runs (JSON overrides; optional)',
                'Corridas de robustez (JSON; opcional)', 'Execuções de robustez (JSON; opcional)'),
            defaultValue='', optional=True))
        for key, title, value in (
                ('GROUP_XY', tr('Grouping XY tolerance (m)', 'Tolerancia XY de agrupación (m)', 'Tolerância XY de agrupamento (m)'), 100.),
                ('GROUP_Z', tr('Grouping Z tolerance (m)', 'Tolerancia Z de agrupación (m)', 'Tolerância Z de agrupamento (m)'), 100.),
                ('MIN_RUNS', tr('Minimum supporting runs', 'Mínimo de corridas de soporte', 'Mínimo de execuções de suporte'), 2)):
            self.addParameter(QgsProcessingParameterNumber(key, title,
                PROCESSING_NUMBER_INTEGER if key == 'MIN_RUNS' else PROCESSING_NUMBER_DOUBLE,
                defaultValue=value, minValue=1))
        self.addParameter(
            QgsProcessingParameterRasterLayer(
                "RASTER", translate("Input raster"), optional=True
            )
        )
        self.addParameter(
            QgsProcessingParameterBand(
                "BAND",
                translate("Input band"),
                parentLayerParameterName="RASTER",
                defaultValue=1,
                optional=True,
            )
        )
        self.addParameter(
            QgsProcessingParameterFeatureSource(
                "POINTS",
                translate("Input points"),
                [QgsProcessing.SourceType.TypeVectorPoint],
                optional=True,
            )
        )
        self.addParameter(
            QgsProcessingParameterField(
                "FIELD",
                translate("Observation field"),
                parentLayerParameterName="POINTS",
                type=QgsProcessingParameterField.DataType.Numeric,
                optional=True,
            )
        )
        self.addParameter(
            QgsProcessingParameterNumber(
                "CELL_SIZE",
                translate("IDW cell size (m; 0 = point lattice)"),
                type=PROCESSING_NUMBER_DOUBLE,
                defaultValue=0.0,
                minValue=0.0,
            )
        )
        self.addParameter(
            QgsProcessingParameterNumber(
                "RADIUS",
                translate("IDW search radius (m)"),
                type=PROCESSING_NUMBER_DOUBLE,
                defaultValue=0.0,
                minValue=0.0,
            )
        )
        self.addParameter(
            QgsProcessingParameterNumber(
                "ELEVATION",
                translate("Observation elevation (m)"),
                PROCESSING_NUMBER_DOUBLE,
            )
        )
        self.addParameter(
            QgsProcessingParameterNumber(
                "MIN_DEPTH",
                translate("Minimum depth (m)"),
                type=PROCESSING_NUMBER_DOUBLE,
                defaultValue=0.0,
                minValue=0.0,
            )
        )
        self.addParameter(
            QgsProcessingParameterNumber(
                "MAX_DEPTH",
                translate("Maximum depth (m)"),
                type=PROCESSING_NUMBER_DOUBLE,
                defaultValue=5000.0,
                minValue=0.0,
            )
        )
        if self.method != "euler":
            self.addParameter(
                QgsProcessingParameterEnum(
                    "DIRECTION",
                    translate("Profile direction"),
                    [
                        translate("Easting"),
                        translate("Northing"),
                    ],
                    defaultValue=0,
                )
            )
        if self.method != "spi":
            for name, label, value, minimum in (
                (
                    "WINDOW",
                    translate("Window size (samples)"),
                    15,
                    6 if self.method == "werner" else 3,
                ),
                ("STRIDE", translate("Window stride (samples)"), 3, 1),
            ):
                self.addParameter(
                    QgsProcessingParameterNumber(
                        name,
                        label,
                        PROCESSING_NUMBER_INTEGER,
                        defaultValue=value,
                        minValue=minimum,
                    )
                )
            self.addParameter(
                QgsProcessingParameterNumber(
                    "RESIDUAL",
                    translate("Maximum relative residual"),
                    type=PROCESSING_NUMBER_DOUBLE,
                    defaultValue=0.2,
                    minValue=0.0,
                )
            )
            self.addParameter(
                QgsProcessingParameterNumber(
                    "CONDITION",
                    translate("Maximum condition number"),
                    type=PROCESSING_NUMBER_DOUBLE,
                    defaultValue=1e6,
                    minValue=1.0,
                )
            )
        if self.method == "euler":
            self.addParameter(
                QgsProcessingParameterNumber(
                    "INDEX",
                    translate("Structural index"),
                    type=PROCESSING_NUMBER_DOUBLE,
                    defaultValue=1.0,
                    minValue=0.0,
                )
            )
            self.addParameter(
                QgsProcessingParameterNumber(
                    "ERROR",
                    translate("Maximum relative depth error"),
                    type=PROCESSING_NUMBER_DOUBLE,
                    defaultValue=0.2,
                    minValue=0.0,
                )
            )
        if self.method == "spi":
            self.addParameter(
                QgsProcessingParameterEnum(
                    "MODEL",
                    translate("SPI source model"),
                    [
                        translate("Contact"),
                        translate("Thin sheet"),
                        translate("Horizontal cylinder"),
                    ],
                    defaultValue=0,
                )
            )
            self.addParameter(
                QgsProcessingParameterNumber(
                    "MIN_AMPLITUDE",
                    translate("Minimum gradient amplitude"),
                    type=PROCESSING_NUMBER_DOUBLE,
                    defaultValue=0.0,
                    minValue=0.0,
                )
            )
            self.addParameter(
                QgsProcessingParameterNumber(
                    "PROMINENCE",
                    translate("Peak prominence (1/m)"),
                    type=PROCESSING_NUMBER_DOUBLE,
                    defaultValue=0.0,
                    minValue=0.0,
                )
            )
        self.addParameter(
            QgsProcessingParameterFeatureSink(
                "OUTPUT",
                translate("Source depth catalogue"),
                QgsProcessing.SourceType.TypeVectorPoint,
            )
        )
        self.addOutput(
            QgsProcessingOutputString("SUMMARY", translate("Source depth run summary"))
        )

    def _grid(self, parameters, context, feedback):
        raster = self.parameterAsRasterLayer(parameters, "RASTER", context)
        points = self.parameterAsSource(parameters, "POINTS", context)
        if (raster is None) == (points is None):
            raise ValueError(
                translate("Select exactly one input raster or point layer.")
            )
        if raster is not None:
            crs = raster.crs()
            require_metre_projected_crs(crs.toWkt(), "Source depth")
            band = self.parameterAsInt(parameters, "BAND", context) or 1
            grid = read_raster(raster, band)
            x0, dx, rx, y0, ry, dy = grid.geotransform
            if rx or ry or not dx or not dy:
                raise ValueError(
                    translate("Use an unrotated raster with nonzero pixel spacing.")
                )
            height, width = grid.values.shape
            x = x0 + (np.arange(width) + 0.5) * dx
            y = y0 + (np.arange(height) + 0.5) * dy
            values = np.where(nodata_mask(grid), np.nan, grid.values)
            ys = slice(None, None, 1 if dy > 0 else -1)
            xs = slice(None, None, 1 if dx > 0 else -1)
            return (
                x[xs],
                y[ys],
                values[ys, xs],
                crs,
                {"layer": raster.name(), "band": band},
            )

        crs = points.sourceCrs()
        require_metre_projected_crs(crs.toWkt(), "Source depth")
        field = self.parameterAsString(parameters, "FIELD", context)
        if points.fields().indexFromName(field) < 0:
            raise ValueError(translate("Select a numeric observation field."))
        x, y, values = [], [], []
        for feature in points.getFeatures():
            if feedback.isCanceled():
                raise RuntimeError(translate("Source depth estimation cancelled."))
            geometry = feature.geometry()
            if geometry.isEmpty() or geometry.isMultipart():
                raise ValueError(
                    translate("Point input requires one nonempty point per feature.")
                )
            point = geometry.asPoint()
            value = feature[field]
            x.append(point.x())
            y.append(point.y())
            values.append(np.nan if QgsVariantUtils.isNull(value) else float(value))
        cell_size = self.parameterAsDouble(parameters, "CELL_SIZE", context)
        if cell_size:
            radius = self.parameterAsDouble(parameters, "RADIUS", context)
            east, north, grid = interpolate_depth_samples(
                x, y, values, cell_size, radius, feedback.isCanceled
            )
            return (
                east,
                north,
                grid,
                crs,
                {
                    "layer": points.sourceName(),
                    "field": field,
                    "interpolation": {
                        "method": "IDW",
                        "cell_m": cell_size,
                        "radius_m": radius,
                        "max_neighbors": 8,
                        "power": 2,
                        "duplicate_policy": "mean",
                        "unsupported_cells": int(np.isnan(grid).sum()),
                    },
                },
            )
        try:
            east, north, grid = sample_lattice(x, y, values)
        except ValueError as error:
            raise ValueError(
                translate(
                    "Use regularly spaced points with one observation per cell, or run survey gridding first."
                )
            ) from error
        return east, north, grid, crs, {"layer": points.sourceName(), "field": field}

    def processAlgorithm(self, parameters, context, feedback):
        def number(key):
            return self.parameterAsDouble(parameters, key, context)

        try:
            x, y, field, crs, origin = self._grid(parameters, context, feedback)
            options = {"depth_bounds": (number("MIN_DEPTH"), number("MAX_DEPTH"))}
            direction = "x"
            if self.method != "euler":
                direction = ("x", "y")[
                    self.parameterAsEnum(parameters, "DIRECTION", context)
                ]
            if self.method != "spi":
                options.update(
                    window_size=self.parameterAsInt(parameters, "WINDOW", context),
                    stride=self.parameterAsInt(parameters, "STRIDE", context),
                    max_relative_residual=number("RESIDUAL"),
                    max_condition=number("CONDITION"),
                )
            if self.method == "euler":
                options.update(
                    structural_index=number("INDEX"),
                    max_relative_depth_error=number("ERROR"),
                )
            if self.method == "spi":
                model = ("contact", "thin_sheet", "horizontal_cylinder")
                options["source_model"] = model[
                    self.parameterAsEnum(parameters, "MODEL", context)
                ]
                options.update(
                    min_amplitude=number("MIN_AMPLITUDE"),
                    prominence=number("PROMINENCE"),
                )
            if self.method != "werner" and not np.isfinite(field).all():
                raise ValueError(
                    translate(
                        "Euler and SPI require complete support. Adjust IDW spacing and radius or crop the raster."
                    )
                )
            elevation = number("ELEVATION")
            run_text = self.parameterAsString(parameters, 'ROBUSTNESS_RUNS', context).strip()
            if run_text:
                options.update(robustness_runs=json.loads(run_text),
                    horizontal_tolerance=number('GROUP_XY'), vertical_tolerance=number('GROUP_Z'),
                    minimum_runs=self.parameterAsInt(parameters, 'MIN_RUNS', context))
            result = interpret_grid(
                self.method,
                x,
                y,
                elevation,
                field,
                direction=direction,
                canceled=feedback.isCanceled,
                **options,
            )
            summary = {
                **origin,
                "crs": crs.authid() or crs.toWkt(),
                "method": result["recipe"]["method"],
                "observation_elevation_m": elevation,
                "recipe": result["recipe"],
                "rejected": result["rejected"],
                "accepted": len(result["solutions"]),
            }
            if 'runs' in result:
                summary.update(runs=result['runs'], groups=result['groups'])
            encoded = json.dumps(summary, allow_nan=False, ensure_ascii=False)
        except (TypeError, ValueError, RuntimeError, InterruptedError) as error:
            raise QgsProcessingException(translate(str(error))) from error

        fields = QgsFields()
        for name in _METRICS:
            fields.append(QgsField(name, FIELD_TYPE_DOUBLE))
        fields.append(QgsField("method", FIELD_TYPE_STRING))
        fields.append(QgsField("provenance", FIELD_TYPE_STRING))
        fields.append(QgsField("solution_id", FIELD_TYPE_STRING))
        for name in ('run_id', 'group_id', 'supported_runs', 'run_fraction', 'stable'):
            fields.append(QgsField(name, FIELD_TYPE_DOUBLE))
        sink, destination = self.parameterAsSink(
            parameters, "OUTPUT", context, fields, QgsWkbTypes.Type.Point, crs
        )
        if sink is None:
            raise QgsProcessingException(self.invalidSinkError(parameters, "OUTPUT"))
        for index, row in enumerate(result["solutions"]):
            if feedback.isCanceled():
                raise QgsProcessingException(
                    translate("Source depth estimation cancelled.")
                )
            feature = QgsFeature(fields)
            feature.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(row["x"], row["y"])))
            robustness = [None]*5
            solution_id = None
            row_provenance = encoded
            if 'individuals' in result:
                individual = result['individuals'][index]
                solution_id = individual['solution_id']
                group = result['groups'][individual['group_id']]
                robustness = [individual['run_id'], individual['group_id'],
                              group['supported_runs'], group['run_fraction'], int(group['stable'])]
                row_provenance = json.dumps({key: value for key, value in summary.items()
                                             if key != 'groups'}, allow_nan=False, ensure_ascii=False)
            feature.setAttributes(
                [row.get(name) for name in _METRICS]
                + [result["recipe"]["method"], row_provenance, solution_id] + robustness
            )
            if not sink.addFeature(feature, QgsFeatureSink.Flag.FastInsert):
                raise QgsProcessingException(
                    self.writeFeatureError(sink, parameters, "OUTPUT")
                )
        if hasattr(sink, "finalize"):
            sink.finalize()
        elif not sink.flushBuffer():
            raise QgsProcessingException(
                self.writeFeatureError(sink, parameters, "OUTPUT")
            )
        feedback.pushInfo(encoded)
        return {"OUTPUT": destination, "SUMMARY": encoded}


class EulerLayerAlgorithm(SourceDepthAlgorithm):
    method = "euler"

    def displayName(self):
        return translate("Euler source depth")


class WernerLayerAlgorithm(SourceDepthAlgorithm):
    method = "werner"

    def displayName(self):
        return translate("Werner source depth")


class SpiLayerAlgorithm(SourceDepthAlgorithm):
    method = "spi"

    def displayName(self):
        return translate("SPI profile source depth")
