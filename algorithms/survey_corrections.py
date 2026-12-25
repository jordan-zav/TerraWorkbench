"""QGIS wrappers for moving-platform MAG and GRAV line corrections."""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
from qgis.core import (
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsFeature,
    QgsFeatureSink,
    QgsField,
    QgsFields,
    QgsProcessing,
    QgsProcessingException,
    QgsProcessingParameterEnum,
    QgsProcessingParameterFeatureSink,
    QgsProcessingParameterFeatureSource,
    QgsProcessingParameterField,
    QgsProcessingParameterRasterLayer,
    QgsProcessingParameterNumber,
    QgsProcessingParameterString,
    QgsUnitTypes,
    QgsProcessingUtils,
)

from .base import ProcessingAlgorithmBase

from ..ui.i18n import translate
from ..ui.processing_labels import filter_result_name, layer_filter_lineage, store_filter_lineage
from ..qgis_plugin.dependencies import import_harmonica
from ..qgis_plugin.processing_history import VECTOR_HISTORY, vector_history
from ..qgis_plugin.crs_utils import grid_convergence_degrees
from ..qgis_plugin.qgis_compat import FIELD_TYPE_BOOL, FIELD_TYPE_DOUBLE, PROCESSING_NUMBER_DOUBLE, PROCESSING_NUMBER_INTEGER
from ..terraworkbench_core.gravity_corrections import MARINE_WATER_DENSITY
from ..terraworkbench_core.survey_job_gravity import dem_source, execute_gravity
from ..terraworkbench_core.gravity_tide import (
    DEFAULT_TIDE_FACTOR, TideClockError, longman_earth_tide, tide_epoch_utc,
)
from ..terraworkbench_core.survey_corrections import (
    magnetic_line_corrections, gravity_record_correction, gravity_line_terms,
    linear_drift, survey_drift_reference,
)


def _number(feature, field):
    try:
        value = float(feature[field])
    except (KeyError, TypeError, ValueError):
        return None
    return value if math.isfinite(value) else None


def _line_rows(source, line_field, time_field, value_field):
    groups = {}
    features = []
    for feature in source.getFeatures():
        copy = QgsFeature(feature)
        features.append(copy)
        value = _number(feature, value_field)
        time = _number(feature, time_field)
        if value is None or time is None or not feature.hasGeometry():
            continue
        point = feature.geometry().asPoint()
        line = str(feature[line_field]) if line_field else "__all__"
        groups.setdefault(line, []).append(
            (time, feature.id(), float(point.x()), float(point.y()), value)
        )
    return features, groups


class SurveyCorrectionBase(ProcessingAlgorithmBase):
    INPUT = "INPUT"
    VALUE_FIELD = "VALUE_FIELD"
    TIME_FIELD = "TIME_FIELD"
    LINE_FIELD = "LINE_FIELD"
    OUTPUT = "OUTPUT"

    def createInstance(self):
        return type(self)()

    def tr(self, text):
        return translate(text)

    def group(self):
        return self.tr("Survey data preparation")

    def groupId(self):
        return "survey_data_preparation"

    def add_survey_parameters(self, value_label):
        self.addParameter(QgsProcessingParameterFeatureSource(
            self.INPUT, self.tr("Ordered survey point layer"),
            [QgsProcessing.SourceType.TypeVectorPoint],
        ))
        self.addParameter(QgsProcessingParameterField(
            self.VALUE_FIELD, self.tr(value_label), parentLayerParameterName=self.INPUT,
            type=QgsProcessingParameterField.DataType.Numeric,
        ))
        self.addParameter(QgsProcessingParameterField(
            self.TIME_FIELD, self.tr("Numeric time field (seconds on one continuous scale)"),
            parentLayerParameterName=self.INPUT, type=QgsProcessingParameterField.DataType.Numeric,
        ))
        self.addParameter(QgsProcessingParameterField(
            self.LINE_FIELD, self.tr("Line identifier"), parentLayerParameterName=self.INPUT,
        ))

    @staticmethod
    def output_fields(source, names):
        fields = QgsFields(source.fields())
        collisions = [name for name, _field_type in names if fields.indexOf(name) >= 0]
        if collisions:
            raise QgsProcessingException("Output fields already exist: " + ", ".join(collisions))
        for name, field_type in names:
            fields.append(QgsField(name, field_type))
        return fields


class MagneticSurveyCorrectionAlgorithm(SurveyCorrectionBase):
    BASE = "BASE"
    BASE_TIME = "BASE_TIME_FIELD"
    BASE_VALUE = "BASE_VALUE_FIELD"
    LAG = "SIGNED_LAG_SECONDS"
    HEADING_COS = "HEADING_COSINE"
    HEADING_SIN = "HEADING_SINE"
    HAMPEL_RADIUS = "HAMPEL_RADIUS"
    HAMPEL_THRESHOLD = "HAMPEL_THRESHOLD"

    def name(self):
        return "correct_magnetic_survey_lines"

    def displayName(self):
        return self.tr("Magnetic line correction — base, lag, heading and despike")

    def initAlgorithm(self, config=None):
        del config
        self.add_survey_parameters("Observed magnetic field (nT)")
        self.addParameter(QgsProcessingParameterFeatureSource(
            self.BASE, self.tr("Base-station point/table layer (optional)"), optional=True,
        ))
        self.addParameter(QgsProcessingParameterField(
            self.BASE_TIME, self.tr("Base-station numeric time field"),
            parentLayerParameterName=self.BASE, type=QgsProcessingParameterField.DataType.Numeric,
            optional=True,
        ))
        self.addParameter(QgsProcessingParameterField(
            self.BASE_VALUE, self.tr("Base-station magnetic field (nT)"),
            parentLayerParameterName=self.BASE, type=QgsProcessingParameterField.DataType.Numeric,
            optional=True,
        ))
        self.addParameter(QgsProcessingParameterNumber(
            self.LAG, self.tr("Signed lag (seconds; samples input at time + lag)"),
            type=PROCESSING_NUMBER_DOUBLE, defaultValue=0.0,
        ))
        self.addParameter(QgsProcessingParameterNumber(
            self.HEADING_COS, self.tr("Heading cosine coefficient (nT)"),
            type=PROCESSING_NUMBER_DOUBLE, defaultValue=0.0,
        ))
        self.addParameter(QgsProcessingParameterNumber(
            self.HEADING_SIN, self.tr("Heading sine coefficient (nT)"),
            type=PROCESSING_NUMBER_DOUBLE, defaultValue=0.0,
        ))
        self.addParameter(QgsProcessingParameterNumber(
            self.HAMPEL_RADIUS, self.tr("Along-line Hampel radius (samples; 0 disables)"),
            type=PROCESSING_NUMBER_INTEGER, defaultValue=3, minValue=0, maxValue=100,
        ))
        self.addParameter(QgsProcessingParameterNumber(
            self.HAMPEL_THRESHOLD, self.tr("Along-line Hampel threshold (MAD sigma)"),
            type=PROCESSING_NUMBER_DOUBLE, defaultValue=4.5, minValue=0.1,
        ))
        self.addParameter(QgsProcessingParameterFeatureSink(
            self.OUTPUT, self.tr("Corrected magnetic survey points")
        ))

    def processAlgorithm(self, parameters, context, feedback):
        source = self.parameterAsSource(parameters, self.INPUT, context)
        if source is None:
            raise QgsProcessingException("A valid magnetic survey layer is required.")
        value_field = self.parameterAsString(parameters, self.VALUE_FIELD, context)
        time_field = self.parameterAsString(parameters, self.TIME_FIELD, context)
        line_field = self.parameterAsString(parameters, self.LINE_FIELD, context)
        features, groups = _line_rows(source, line_field, time_field, value_field)
        if not groups:
            raise QgsProcessingException(
                "No finite ordered magnetic observations were found."
            )

        base_source = self.parameterAsSource(parameters, self.BASE, context)
        base_time = base_values = None
        if base_source is not None:
            base_time_field = self.parameterAsString(
                parameters, self.BASE_TIME, context
            )
            base_value_field = self.parameterAsString(
                parameters, self.BASE_VALUE, context
            )
            base_rows = [
                (_number(feature, base_time_field), _number(feature, base_value_field))
                for feature in base_source.getFeatures()
            ]
            base_rows = [row for row in base_rows if None not in row]
            if len(base_rows) < 2:
                raise QgsProcessingException(
                    "The base-station layer needs at least two finite observations."
                )
            base_time, base_values = np.asarray(base_rows, dtype=float).T
            from ..terraworkbench_core.survey_calibration import validate_base_clock

            # Preserve the legacy numeric-clock API; refuse noncovering clocks,
            # rather than publishing an entirely/partly extrapolated base result.
            order = np.argsort(base_time)
            ordered_base = np.unique(base_time[order])
            survey_times = np.array(
                [row[0] for rows in groups.values() for row in rows]
            )
            try:
                validate_base_clock(
                    survey_times,
                    ordered_base,
                    survey_clock="GPS_SECONDS_1980",
                    base_clock="GPS_SECONDS_1980",
                )
            except ValueError as error:
                raise QgsProcessingException(str(error)) from error

        lag = self.parameterAsDouble(parameters, self.LAG, context)
        cosine = self.parameterAsDouble(parameters, self.HEADING_COS, context)
        sine = self.parameterAsDouble(parameters, self.HEADING_SIN, context)
        radius = self.parameterAsInt(parameters, self.HAMPEL_RADIUS, context)
        threshold = self.parameterAsDouble(parameters, self.HAMPEL_THRESHOLD, context)
        if (cosine != 0.0 or sine != 0.0) and source.sourceCrs().isGeographic():
            raise QgsProcessingException(
                "Heading correction requires a projected survey CRS."
            )
        convergence = 0.0
        if cosine != 0.0 or sine != 0.0:
            center = source.sourceExtent().center()
            try:
                convergence = grid_convergence_degrees(
                    source.sourceCrs().toWkt(), center.x(), center.y()
                )
            except ValueError as error:
                raise QgsProcessingException(str(error)) from error

        corrections = {}
        spike_count = 0
        for rows in groups.values():
            rows.sort(key=lambda row: row[0])
            time, ids, east, north, observed = map(np.asarray, zip(*rows))
            records, count = magnetic_line_corrections(
                time,
                east,
                north,
                observed,
                lag=lag,
                cosine=cosine,
                sine=sine,
                radius=radius,
                threshold=threshold,
                convergence=convergence,
                base_time=base_time,
                base_values=base_values,
            )
            corrections.update(zip(ids.astype(int), records))
            spike_count += count

        names = (
            ("tw_base", FIELD_TYPE_DOUBLE),
            ("tw_lagged", FIELD_TYPE_DOUBLE),
            ("tw_azimuth", FIELD_TYPE_DOUBLE),
            ("tw_heading", FIELD_TYPE_DOUBLE),
            ("tw_mag", FIELD_TYPE_DOUBLE),
            ("tw_spike", FIELD_TYPE_BOOL),
            ("tw_mag_ok", FIELD_TYPE_BOOL),
        )
        output_fields = self.output_fields(source, names)
        sink, sink_id = self.parameterAsSink(
            parameters,
            self.OUTPUT,
            context,
            output_fields,
            source.wkbType(),
            source.sourceCrs(),
        )
        if sink is None:
            raise QgsProcessingException("Could not create corrected magnetic output.")
        for feature in features:
            values = corrections.get(
                feature.id(), (None, None, None, None, None, False, False)
            )
            output = QgsFeature(output_fields)
            if feature.hasGeometry():
                output.setGeometry(feature.geometry())
            output.setAttributes(feature.attributes() + list(values))
            if not sink.addFeature(output, QgsFeatureSink.Flag.FastInsert):
                detail = sink.lastError() if hasattr(sink, "lastError") else ""
                raise QgsProcessingException(
                    "Could not write a corrected magnetic feature. " + detail
                )
        feedback.pushInfo(
            f"Corrected {len(corrections)} observations; replaced {spike_count} spikes."
        )
        if cosine != 0.0 or sine != 0.0:
            feedback.pushInfo(
                f"Heading directions converted from grid axes to true north using "
                f"{convergence:.6f} degrees convergence at the survey centre."
            )
        return {self.OUTPUT: sink_id}

    def shortHelpString(self):
        return self.tr("Corrects ordered magnetic lines before crossover leveling and gridding. A signed lag samples the input at time + lag; base-station variation is interpolated only inside its time coverage; heading uses explicit cosine/sine coefficients; Hampel despiking preserves the raw field. Inspect the appended correction terms and validity flag.")


class GravitySurveyCorrectionAlgorithm(SurveyCorrectionBase):
    TIDE_FIELD = "TIDE_FIELD"
    TIDE_MODE = "TIDE_MODE"
    TIDE_EPOCH = "TIDE_EPOCH"
    TIDE_HEIGHT = "TIDE_HEIGHT"
    TIDE_FACTOR = "TIDE_FACTOR"
    DRIFT_RATE = "DRIFT_RATE"
    EOTVOS_MODE = "EOTVOS_MODE"

    def name(self):
        return "correct_moving_gravity_survey"

    def displayName(self):
        return self.tr("Moving gravity correction — drift, tide field and Eötvös")

    def initAlgorithm(self, config=None):
        del config
        self.add_survey_parameters("Observed moving-platform gravity (mGal)")
        self.addParameter(QgsProcessingParameterField(
            self.TIDE_FIELD, self.tr("Supplied tide contribution (mGal, subtracted)"),
            parentLayerParameterName=self.INPUT, type=QgsProcessingParameterField.DataType.Numeric,
            optional=True,
        ))
        self.addParameter(QgsProcessingParameterEnum(
            self.TIDE_MODE, self.tr("Tide source"),
            options=[self.tr("Supplied channel"), self.tr("Solid Earth · Longman 1959"), self.tr("Off")],
            defaultValue=0,
        ))
        self.addParameter(QgsProcessingParameterString(
            self.TIDE_EPOCH, self.tr("Time at 0 s (ISO 8601 with UTC offset, for Longman)"), optional=True,
        ))
        self.addParameter(QgsProcessingParameterField(
            self.TIDE_HEIGHT, self.tr("Observation height above sea level (m, for Longman)"),
            parentLayerParameterName=self.INPUT, type=QgsProcessingParameterField.DataType.Numeric, optional=True,
        ))
        self.addParameter(QgsProcessingParameterNumber(
            self.TIDE_FACTOR, self.tr("Gravimetric amplitude factor (for Longman)"),
            type=PROCESSING_NUMBER_DOUBLE, minValue=0.000001, defaultValue=DEFAULT_TIDE_FACTOR,
        ))
        self.addParameter(QgsProcessingParameterNumber(
            self.DRIFT_RATE, self.tr("Instrument drift rate (mGal/hour; subtracted)"),
            type=PROCESSING_NUMBER_DOUBLE, defaultValue=0.0,
        ))
        self.addParameter(QgsProcessingParameterEnum(
            self.EOTVOS_MODE, self.tr("Eötvös term convention"),
            options=[self.tr("Subtract term"), self.tr("Add term"), self.tr("Do not apply")], defaultValue=0,
        ))
        self.addParameter(QgsProcessingParameterFeatureSink(
            self.OUTPUT, self.tr("Corrected moving-gravity survey points")
        ))

    def processAlgorithm(self, parameters, context, feedback):
        source = self.parameterAsSource(parameters, self.INPUT, context)
        if source is None or not source.sourceCrs().isValid() or source.sourceCrs().isGeographic():
            raise QgsProcessingException("Moving-gravity correction requires a projected survey CRS.")
        try:
            unit_factor = QgsUnitTypes.fromUnitToUnitFactor(
                source.sourceCrs().mapUnits(), QgsUnitTypes.DistanceUnit.DistanceMeters
            )
        except AttributeError:
            unit_factor = 1.0
        if not math.isfinite(unit_factor) or unit_factor <= 0.0:
            raise QgsProcessingException("The survey CRS must use convertible linear units.")
        value_field = self.parameterAsString(parameters, self.VALUE_FIELD, context)
        time_field = self.parameterAsString(parameters, self.TIME_FIELD, context)
        line_field = self.parameterAsString(parameters, self.LINE_FIELD, context)
        tide_field = self.parameterAsString(parameters, self.TIDE_FIELD, context)
        tide_mode = self.parameterAsEnum(parameters, self.TIDE_MODE, context)
        if tide_mode == 1:
            try:
                epoch = tide_epoch_utc(self.parameterAsString(parameters, self.TIDE_EPOCH, context))
            except TideClockError as error:
                message = self.tr("Enter the tide clock origin in ISO 8601 with Z or an explicit UTC offset.")
                feedback.pushWarning(message)
                raise QgsProcessingException(message) from error
            height_field = self.parameterAsString(parameters, self.TIDE_HEIGHT, context)
            if not height_field:
                raise QgsProcessingException(self.tr("Select observation height in metres for Longman tide."))
            factor = self.parameterAsDouble(parameters, self.TIDE_FACTOR, context)
            feedback.pushInfo(f"Longman 1959 · UTC {epoch.isoformat()} · factor {factor:g}")
        features, groups = _line_rows(source, line_field, time_field, value_field)
        drift_rate = self.parameterAsDouble(parameters, self.DRIFT_RATE, context)
        mode = self.parameterAsInt(parameters, self.EOTVOS_MODE, context)
        eotvos_sign = -1.0 if mode == 0 else 1.0 if mode == 1 else 0.0
        to_geographic = QgsCoordinateTransform(
            source.sourceCrs(), QgsCoordinateReferenceSystem("EPSG:4326"),
            context.transformContext(),
        )
        corrections = {}
        feature_by_id = {feature.id(): feature for feature in features}
        all_times = [row[0] for rows in groups.values() for row in rows]
        if not all_times:
            raise QgsProcessingException(self.tr("No gravity observations have valid readings, time and coordinates."))
        drift_reference = survey_drift_reference(all_times)
        convergence = 0.0
        if eotvos_sign:
            center = source.sourceExtent().center()
            try:
                convergence = grid_convergence_degrees(
                    source.sourceCrs().toWkt(), center.x(), center.y()
                )
            except ValueError as error:
                raise QgsProcessingException(str(error)) from error
        for rows in groups.values():
            rows.sort(key=lambda row: row[0])
            time, ids, east, north, observed = map(np.asarray, zip(*rows))
            east = east.astype(float) * unit_factor
            north = north.astype(float) * unit_factor
            points = [to_geographic.transform(float(row[2]), float(row[3])) for row in rows]
            latitude = [point.y() for point in points]
            if tide_mode == 1:
                heights = [_number(feature_by_id[int(fid)], height_field) for fid in ids]
                tides = longman_earth_tide(
                    latitude, [point.x() for point in points], heights, epoch,
                    elapsed_seconds=time, amplitude_factor=factor,
                )
            elif tide_mode == 0 and tide_field:
                tides = [_number(feature_by_id[int(fid)], tide_field) for fid in ids]
            else:
                tides = np.zeros_like(time)
            if eotvos_sign:
                eotvos, drift = gravity_line_terms(
                    time, east, north, latitude, drift_rate, drift_reference, convergence
                )
            else:
                eotvos = np.zeros_like(time)
                drift = linear_drift(time, drift_rate, drift_reference)
            terms = gravity_record_correction(observed, drift, tides, eotvos, eotvos_sign)
            for feature_id, (*values, valid) in zip(ids.astype(int), zip(*terms)):
                corrections[feature_id] = tuple(
                    float(value) if np.isfinite(value) else None for value in values
                ) + (bool(valid),)
        feedback.pushInfo(
            f"Drift uses one survey-wide reference time ({drift_reference:g}); "
            f"velocities use true east/north ({convergence:.6f} degrees grid convergence)."
        )
        names = (
            ("tw_drift", FIELD_TYPE_DOUBLE), ("tw_tide", FIELD_TYPE_DOUBLE),
            ("tw_eotvos", FIELD_TYPE_DOUBLE), ("tw_gravity", FIELD_TYPE_DOUBLE),
            ("tw_grav_ok", FIELD_TYPE_BOOL),
        )
        output_fields = self.output_fields(source, names)
        sink, sink_id = self.parameterAsSink(
            parameters, self.OUTPUT, context, output_fields,
            source.wkbType(), source.sourceCrs(),
        )
        if sink is None:
            raise QgsProcessingException("Could not create corrected gravity output.")
        for feature in features:
            values = corrections.get(feature.id(), (None, None, None, None, False))
            output = QgsFeature(output_fields)
            if feature.hasGeometry():
                output.setGeometry(feature.geometry())
            output.setAttributes(feature.attributes() + list(values))
            if not sink.addFeature(output, QgsFeatureSink.Flag.FastInsert):
                detail = sink.lastError() if hasattr(sink, "lastError") else ""
                raise QgsProcessingException(
                    "Could not write a corrected gravity feature. " + detail
                )
        return {self.OUTPUT: sink_id}

    def shortHelpString(self):
        return self.tr("Corrects ordered gravity observations before gridding. The algorithm subtracts linear drift and the supplied or Longman 1959 solid-Earth tide contribution in mGal. For Longman, use numeric seconds from an explicitly zoned ISO 8601 origin and observation height above sea level. Choose the Eötvös sign used by the equipment, or turn it off for stationary readings.")


class CoastalBouguerAlgorithm(SurveyCorrectionBase):
    """Reduce row-aligned coastal stations using the connected gravity core."""

    METHOD = "METHOD"
    DEPTH = "WATER_DEPTH"
    GROUND = "GROUND_HEIGHT"
    HEIGHT = "SENSOR_HEIGHT"
    DEM = "DEM"
    ROCK = "DENSITY_CRUST"
    WATER = "DENSITY_WATER"
    TOLERANCE = "DEM_TOLERANCE"
    CLEARANCE = "MINIMUM_CLEARANCE"

    def name(self):
        return "coastal_bouguer"

    def displayName(self):
        return self.tr("Marine and coastal Bouguer anomaly")

    def initAlgorithm(self, config=None):
        self.addParameter(QgsProcessingParameterFeatureSource(
            self.INPUT, self.tr("Coastal station point layer"), [QgsProcessing.SourceType.TypeVectorPoint],
        ))
        self.addParameter(QgsProcessingParameterEnum(
            self.METHOD, self.tr("Bouguer reduction"),
            options=[self.tr("Simple Bouguer"), self.tr("Complete Bouguer from DEM")],
            defaultValue=0,
        ))
        for key, label, optional in (
            (self.VALUE_FIELD, "Free-air anomaly (mGal)", False),
            (self.DEPTH, "Water depth (m, positive down)", False),
            (self.GROUND, "Dry ground height above mean sea level (m)", True),
            (self.HEIGHT, "Sensor height above mean sea level (m; complete)", True),
        ):
            self.addParameter(QgsProcessingParameterField(
                key, self.tr(label), parentLayerParameterName=self.INPUT,
                type=QgsProcessingParameterField.DataType.Numeric, optional=optional,
            ))
        self.addParameter(QgsProcessingParameterRasterLayer(
            self.DEM, self.tr("Combined land and seabed DEM (m; band 1; complete)"), optional=True,
        ))
        for key, label, default, minimum in (
            (self.ROCK, "Rock density (kg/m³)", 2670.0, 1.0),
            (self.WATER, "Water density (kg/m³)", MARINE_WATER_DENSITY, 0.0),
            (self.TOLERANCE, "DEM/station height tolerance (m)", 10.0, 0.0),
            (self.CLEARANCE, "Minimum prism clearance (m)", 0.1, 0.001),
        ):
            self.addParameter(QgsProcessingParameterNumber(
                key, self.tr(label), type=PROCESSING_NUMBER_DOUBLE,
                defaultValue=default, minValue=minimum,
            ))
        self.addParameter(QgsProcessingParameterFeatureSink(self.OUTPUT, self.tr("Bouguer stations")))

    def processAlgorithm(self, parameters, context, feedback):
        source = self.parameterAsSource(parameters, self.INPUT, context)
        if source is None:
            raise QgsProcessingException(self.invalidSourceError(parameters, self.INPUT))
        complete = self.parameterAsEnum(parameters, self.METHOD, context) == 1
        field_keys = {"value": self.VALUE_FIELD, "water_depth": self.DEPTH}
        if self.parameterAsString(parameters, self.GROUND, context):
            field_keys["terrain_height"] = self.GROUND
        model = {
            "bouguer_mode": "coastal",
            "density": self.parameterAsDouble(parameters, self.ROCK, context),
            "water_density": self.parameterAsDouble(parameters, self.WATER, context),
        }
        if complete:
            dem = self.parameterAsRasterLayer(parameters, self.DEM, context)
            height = self.parameterAsString(parameters, self.HEIGHT, context)
            if not height or dem is None or not Path(dem.source()).is_file():
                raise ValueError(self.tr("Complete coastal Bouguer requires a sensor height field and a local combined DEM."))
            field_keys["height"] = self.HEIGHT
            model.update(
                dem=dem.source(), crs=source.sourceCrs().toWkt(),
                dem_height_tolerance=self.parameterAsDouble(parameters, self.TOLERANCE, context),
                minimum_clearance=self.parameterAsDouble(parameters, self.CLEARANCE, context),
            )
            dem_source(model, pin=True)
        fields = {role: self.parameterAsString(parameters, key, context) for role, key in field_keys.items()}
        data = {role: [] for role in fields}
        if complete:
            data.update(x=[], y=[])
        features = []
        for feature in source.getFeatures():
            if feedback.isCanceled():
                raise InterruptedError("Gravity correction canceled")
            features.append(QgsFeature(feature))
            for role, field in fields.items():
                data[role].append(_number(feature, field))
            if complete:
                geometry = feature.geometry()
                point = geometry.asPoint() if not geometry.isEmpty() and not geometry.isMultipart() else None
                data["x"].append(point.x() if point is not None else None)
                data["y"].append(point.y() if point is not None else None)
        import_harmonica()
        values, _, details = execute_gravity(
            "gravity_complete" if complete else "gravity_bouguer", data, model, feedback.isCanceled,
        )
        output_names = {"value": "tw_cba" if complete else "tw_sba", "slab": "tw_slab",
                        "terrain": "tw_terrain", "curvature": "tw_curv"}
        output_fields = self.output_fields(source, [(output_names[key], FIELD_TYPE_DOUBLE) for key in values])
        sink, destination = self.parameterAsSink(
            parameters, self.OUTPUT, context, output_fields, source.wkbType(), source.sourceCrs(),
        )
        if sink is None:
            raise QgsProcessingException(self.invalidSinkError(parameters, self.OUTPUT))
        for feature, row in zip(features, zip(*values.values())):
            if feedback.isCanceled():
                raise InterruptedError("Gravity correction canceled")
            output = QgsFeature(output_fields)
            output.setGeometry(feature.geometry())
            output.setAttributes(feature.attributes() + [float(v) if np.isfinite(v) else None for v in row])
            if not sink.addFeature(output, QgsFeatureSink.Flag.FastInsert):
                raise QgsProcessingException(self.tr("Could not write a Bouguer station."))
        sink.finalize()

        layer = self.parameterAsVectorLayer(parameters, self.INPUT, context)
        label = "CBA" if complete else "SBA"
        generated, self._lineage = filter_result_name(
            layer.name() if layer is not None else source.sourceName(), [{"algorithm": self.id(), "label": label, "parameters": {self.METHOD: int(complete)}}],
            layer_filter_lineage(layer) if layer is not None else None,
        )
        self._destination = destination
        self._history = vector_history(destination, generated, layer, details)
        if context.willLoadLayerOnCompletion(destination):
            self.configure_raster_destination(parameters, self.OUTPUT, context, destination)
            if self._uses_temporary_output(parameters, self.OUTPUT):
                context.layerToLoadOnCompletionDetails(destination).name = generated
        if details["missing_rows"]:
            feedback.pushWarning(self.tr("Some stations have missing inputs. Their Bouguer anomaly is blank."))
        return {self.OUTPUT: destination}

    def postProcessAlgorithm(self, context, feedback):
        if not feedback.isCanceled() and getattr(self, "_destination", None):
            layer = QgsProcessingUtils.mapLayerFromString(self._destination, context, False)
            if layer is not None and context.temporaryLayerStore().mapLayer(layer.id()) is not None:
                store_filter_lineage(layer, self._lineage)
                if self._history:
                    layer.setCustomProperty(VECTOR_HISTORY, json.dumps(self._history, ensure_ascii=False))
        self._destination = None
        return {}

    def shortHelpString(self):
        return self.tr(
            "Reduces free-air anomaly at water and dry stations. Use positive-down depth in metres, zero on land, "
            "and heights above mean sea level. Complete mode requires sensor height and a local combined DEM in "
            "the same projected metre CRS. Bed elevations are negative. Rock and water default to 2670 and "
            "1030 kg/m³. Inspect the finite DEM extent and adjust density for fresh water."
        )
