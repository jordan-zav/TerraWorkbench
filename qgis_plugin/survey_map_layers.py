"""Write and display a portable QGIS survey map."""

import json
from pathlib import Path
import re
import struct
from uuid import uuid4

from .qgis_compat import qt_enum

SURVEY_PROPERTY = "TerraWorkbench/surveyDatabase"
WORKSPACE_PROPERTY = "TerraWorkbench/surveyWorkspace"


def survey_layer_database(project, layer):
    """Resolve a survey group or a layer opened from its workspace package."""
    if layer is None:
        return None
    database = layer.customProperty(SURVEY_PROPERTY, "")
    workspace = layer.customProperty(WORKSPACE_PROPERTY, "")
    if workspace and database:
        return workspace, database
    node = project.layerTreeRoot().findLayer(layer.id())
    while node is not None:
        identity = str(node.customProperty(SURVEY_PROPERTY, ""))
        root, separator, key = identity.rpartition(":")
        if separator and key == database:
            return root, key
        node = node.parent()
    path = Path(layer.source().split("|", 1)[0])
    match = re.fullmatch(r"survey_([0-9a-f]{32})_[0-9a-f]+\.gpkg", path.name)
    if match and path.parent.name == "results" and (path.parent.parent / "catalog.sqlite").is_file():
        return str(path.parent.parent), match[1]
    return None


def _line_wkb(xy):
    import numpy as np

    return struct.pack("<BII", 1, 2, len(xy)) + np.asarray(xy, dtype="<f8", order="C").tobytes()


def qgis_overview_boundary(_lines, samples, plan, factor, *, canceled=None):
    """Draw a fast envelope of the overview vertices in the map CRS."""
    from types import SimpleNamespace
    from qgis.core import QgsGeometry, QgsPointXY

    if canceled and canceled():
        raise InterruptedError("Survey map cancelled.")
    coverage = QgsGeometry.fromMultiPointXY(
        [QgsPointXY(float(x / factor), float(y / factor)) for x, y in samples]
    ).convexHull()
    if plan.stations:
        area = coverage.area() * factor**2 / 1e6
        if not area:
            coverage = QgsGeometry.fromWkt("MULTIPOLYGON EMPTY")
        return SimpleNamespace(wkb=bytes(coverage.asWkb()), area_km2=area)
    if coverage.area() <= 0:
        coverage = coverage.buffer(plan.degenerate_buffer_m / factor, 8)
    return SimpleNamespace(wkb=bytes(coverage.asWkb()), method="convex_hull_overview")


BOUNDARY_EXTERIOR_EXPRESSION = (
    "collect_geometries(array_foreach(generate_series(1, num_geometries($geometry)), "
    "exterior_ring(geometry_n($geometry, @element))))"
)


def qgis_boundary(lines, samples, plan, factor, *, canceled=None):
    """Consolidated coverage using the same plan and ring filters as Core."""
    from types import SimpleNamespace
    from qgis.core import QgsGeometry, QgsPointXY
    from qgis.PyQt.QtGui import QTransform
    from ..terraworkbench_core.survey_map import _coverage_rings

    if plan.stations:
        return qgis_overview_boundary(lines, samples, plan, factor, canceled=canceled)
    if lines and plan.spacing_m:
        buffers = []
        for xy, radius in zip(lines, plan.line_buffer_m):
            if canceled and canceled():
                raise InterruptedError("Survey map cancelled.")
            line = QgsGeometry()
            line.fromWkb(_line_wkb(xy))
            buffers.append(line.simplify(plan.simplify_m).buffer(radius, 8))
        boundary = QgsGeometry.unaryUnion(buffers)
        boundary = boundary.buffer(plan.closing_m, 8).buffer(-plan.closing_m, 8)
    else:
        boundary = QgsGeometry.fromMultiPointXY(
            [QgsPointXY(float(x), float(y)) for x, y in samples]
        ).concaveHull(plan.concavity, True)
        if boundary.area() == 0:
            boundary = boundary.buffer(plan.degenerate_buffer_m, 8)
    polygons = (
        boundary.asMultiPolygon() if boundary.isMultipart() else [boundary.asPolygon()]
    )
    rings = [
        [[(point.x(), point.y()) for point in ring] for ring in polygon]
        for polygon in polygons
    ]
    kept = _coverage_rings(rings, plan)
    if not kept:
        raise ValueError(
            "No survey coverage remains above the fragment area threshold."
        )
    boundary = QgsGeometry.fromMultiPolygonXY(
        [[[QgsPointXY(x, y) for x, y in ring] for ring in polygon] for polygon in kept]
    ).simplify(plan.simplify_m)
    if not boundary.isGeosValid():
        boundary = boundary.buffer(0, 8)
    if factor != 1:
        boundary.transform(QTransform.fromScale(1 / factor, 1 / factor))
    if boundary.isNull() or boundary.isEmpty() or not boundary.isGeosValid():
        raise ValueError("Could not construct a valid survey boundary.")
    return SimpleNamespace(wkb=bytes(boundary.asWkb()))


def _ogr_field(ogr, arrow_type):
    import pyarrow.types as types

    if types.is_integer(arrow_type) or types.is_boolean(arrow_type):
        return ogr.OFTInteger64
    if types.is_floating(arrow_type):
        return ogr.OFTReal
    return ogr.OFTString


def _write_point_batch(layer, xy, names, columns):
    """Write Arrow points without round-tripping every value through Python."""
    import numpy as np
    import pyarrow as pa
    from osgeo import ogr
    from ..ui.i18n import text

    if hasattr(layer, "WritePyArrow"):
        types = {ogr.OFTInteger64: pa.int64(), ogr.OFTReal: pa.float64()}
        arrays = [
            array.cast(types.get(_ogr_field(ogr, array.type), pa.string()))
            for array in columns
        ]
        points = np.empty(len(xy), dtype=[("order", "u1"), ("type", "<u4"), ("xy", "<f8", 2)])
        points["order"], points["type"], points["xy"] = 1, 1, xy
        offsets = np.arange(len(xy) + 1, dtype="<i4") * points.dtype.itemsize
        geometry = pa.Array.from_buffers(
            pa.binary(), len(xy), [None, pa.py_buffer(offsets), pa.py_buffer(points)]
        )
        fields = [pa.field(name, array.type) for name, array in zip(names, arrays)]
        fields.append(pa.field(
            layer.GetGeometryColumn(), pa.binary(), metadata={b"ARROW:extension:name": b"ogc.wkb"}
        ))
        if layer.WritePyArrow(pa.RecordBatch.from_arrays([*arrays, geometry], schema=pa.schema(fields))):
            raise OSError(text(
                "Could not write a batch of survey points.",
                "No se pudo escribir un lote de puntos del levantamiento.",
                "Não foi possível gravar um lote de pontos do levantamento.",
            ))
        return

    definition = layer.GetLayerDefn()
    string_columns = [
        index for index in range(len(names))
        if definition.GetFieldDefn(index).GetType() == ogr.OFTString
    ]
    for (x, y), values in zip(xy, zip(*(array.to_pylist() for array in columns))):
        point = ogr.Geometry(ogr.wkbPoint)
        point.AddPoint_2D(float(x), float(y))
        feature = ogr.Feature(definition)
        feature.SetGeometry(point)
        for index, value in enumerate(values):
            if value is not None:
                feature.SetField(index, str(value) if index in string_columns else value)
        if layer.CreateFeature(feature):
            raise OSError(text(
                "Could not write a survey point.",
                "No se pudo escribir un punto del levantamiento.",
                "Não foi possível gravar um ponto do levantamento.",
            ))


def write_qc_source_geopackage(store, database_id, channels, names, filters, versions,
                              canceled=None, progress=None):
    """Stage all selected QC sample attributes in bounded, ordered batches."""
    from contextlib import closing

    import numpy as np
    import pyarrow as pa
    from osgeo import ogr, osr

    from ..terraworkbench_core.survey_map import _number
    from ..ui.i18n import text

    database = next(row for row in store.databases() if row["id"] == database_id)
    total = database["rows"]
    labels = {row["name"]: row.get("display_name", row["name"])
              for row in store.channels(database_id)}
    names = list(dict.fromkeys([channels.x, channels.y, *names]))
    sample_fields, used = {}, {"fid", "geom"}
    for name in names:
        label = labels.get(name, name)
        while label.casefold() in used:
            label = "source_" + label
        sample_fields[name] = label
        used.add(label.casefold())
    root = store.root / "results"
    root.mkdir(exist_ok=True)
    target = root / f"survey_{database_id}_{uuid4().hex[:10]}.gpkg"
    staging = target.with_suffix(".partial.gpkg")
    dataset = ogr.GetDriverByName("GPKG").CreateDataSource(str(staging))
    if dataset is None:
        raise OSError(text(
            "Could not create the QC points GeoPackage.",
            "No se pudo crear el GeoPackage de puntos para QC.",
            "Não foi possível criar o GeoPackage de pontos de QC.",
        ))
    source_crs = osr.SpatialReference()
    source_crs.SetFromUserInput(channels.crs)
    scanned_rows = seen = 0
    layer = None

    def scanned(rows):
        nonlocal scanned_rows
        scanned_rows = rows

    def numeric(array):
        if pa.types.is_integer(array.type) or pa.types.is_floating(array.type):
            return array.to_numpy(zero_copy_only=False).astype(float, copy=False)
        return _number(array.to_pylist())

    try:
        if progress:
            progress("0%")
        if dataset.StartTransaction():
            raise OSError(text(
                "Could not begin writing QC points.",
                "No se pudo iniciar la escritura de los puntos para QC.",
                "Não foi possível iniciar a gravação dos pontos de QC.",
            ))
        with closing(store.batches(
            database_id, names, batch_size=8192, filters=filters, canceled=canceled,
            expected_versions=versions, scanned=scanned,
        )) as batches:
            for batch in batches:
                if layer is None:
                    layer = dataset.CreateLayer("samples", source_crs, ogr.wkbPoint)
                    if layer is None:
                        raise OSError(text(
                            "Could not create the QC point layer.",
                            "No se pudo crear la capa de puntos para QC.",
                            "Não foi possível criar a camada de pontos de QC.",
                        ))
                    for field in batch.schema:
                        if layer.CreateField(ogr.FieldDefn(sample_fields[field.name], _ogr_field(ogr, field.type))):
                            raise OSError(text(
                                "Could not create QC field {name}.",
                                "No se pudo crear el campo de QC {name}.",
                                "Não foi possível criar o campo de QC {name}.",
                            ).format(name=field.name))
                xy = np.column_stack([numeric(batch.column(name)) for name in (channels.x, channels.y)])
                valid = np.isfinite(xy).all(axis=1)
                if valid.any():
                    _write_point_batch(layer, xy[valid], tuple(sample_fields.values()),
                                       batch.filter(pa.array(valid)).columns)
                    seen += int(valid.sum())
                if progress and total:
                    progress(f"{min(99, scanned_rows * 100 // total)}%")
        if not seen:
            raise ValueError(text(
                "No located QC points match the selection.",
                "La selección no contiene puntos de QC con ubicación.",
                "A seleção não contém pontos de QC com localização.",
            ))
        if canceled and canceled():
            raise InterruptedError()
        if dataset.CommitTransaction():
            raise OSError(text(
                "Could not save the QC point layer.",
                "No se pudo guardar la capa de puntos para QC.",
                "Não foi possível salvar a camada de pontos de QC.",
            ))
    except BaseException:
        dataset.RollbackTransaction()
        layer = dataset = None
        staging.unlink(missing_ok=True)
        raise
    layer = dataset = None
    staging.replace(target)
    _write_survey_source_history(store, database_id, target)
    if progress:
        progress("100%")
    return target, ("samples",), {
        "sample_fields": sample_fields, "input_versions": versions,
        "line_channel": channels.line, "samples": seen,
    }


def write_survey_geopackage(store, database_id, survey, canceled=None, progress=None):
    """Write via a private OGR connection. No QGIS project objects enter the worker."""
    from osgeo import ogr, osr

    root = store.root / "results"
    root.mkdir(exist_ok=True)
    target = root / f"survey_{database_id}_{uuid4().hex[:10]}.gpkg"
    staging = target.with_suffix(".partial.gpkg")
    dataset = ogr.GetDriverByName("GPKG").CreateDataSource(str(staging))
    if dataset is None:
        raise OSError("Could not create the survey GeoPackage.")
    srs = osr.SpatialReference()
    srs.ImportFromWkt(survey.crs_wkt)

    def create(name, geometry, fields):
        layer = dataset.CreateLayer(name, srs, geometry)
        if layer is None:
            raise OSError(f"Could not create layer {name}.")
        for field, field_type in fields:
            if layer.CreateField(ogr.FieldDefn(field, field_type)):
                raise OSError(f"Could not create field {field}.")
        return layer

    def write(layer, rows):
        definition = layer.GetLayerDefn()
        for index, (geometry, values) in enumerate(rows):
            if index % 1024 == 0:
                if canceled and canceled():
                    raise InterruptedError("Survey map cancelled.")
                if progress:
                    progress(index)
            feature = ogr.Feature(definition)
            feature.SetGeometry(geometry)
            for field_index, value in enumerate(values):
                if value is not None:
                    field = definition.GetFieldDefn(field_index)
                    if field.GetType() == ogr.OFTString:
                        value = str(value)
                    feature.SetField(field_index, value)
            if layer.CreateFeature(feature):
                raise OSError(
                    f"Could not write feature {index + 1} to {layer.GetName()}."
                )

    def line_rows(segments):
        for segment in segments:
            line = ogr.CreateGeometryFromWkb(_line_wkb(segment.xy))
            yield (
                line,
                (
                    segment.line,
                    segment.number,
                    segment.segment,
                    segment.kind,
                    segment.type_source,
                    int(segment.type_source in {"prefix", "direction"}),
                    segment.azimuth,
                    segment.length_m,
                    len(segment.xy),
                    segment.date_start,
                    segment.date_end,
                    segment.spacing_m,
                ),
            )

    def sample_rows():
        offset = 0
        for batch in survey.samples.to_batches(max_chunksize=8192):
            columns = [column.to_pylist() for column in batch.columns]
            for (x, y), values in zip(
                survey.sample_xy[offset : offset + batch.num_rows], zip(*columns)
            ):
                point = ogr.Geometry(ogr.wkbPoint)
                point.AddPoint_2D(float(x), float(y))
                yield point, values
            offset += batch.num_rows

    keys = []
    try:
        if dataset.StartTransaction():
            raise OSError("Could not begin the survey GeoPackage transaction.")
        line_fields = [
            ("line_id", ogr.OFTString),
            ("line_number", ogr.OFTString),
            ("segment", ogr.OFTInteger),
            ("line_type", ogr.OFTString),
            ("type_source", ogr.OFTString),
            ("inferred", ogr.OFTInteger),
            ("azimuth", ogr.OFTReal),
            ("length_m", ogr.OFTReal),
            ("samples", ogr.OFTInteger),
            ("date_start", ogr.OFTString),
            ("date_end", ogr.OFTString),
            ("spacing_m", ogr.OFTReal),
        ]
        for name, kind in (
            ("flight_lines", "traverse"),
            ("tie_lines", "tie"),
            ("other_lines", "other"),
        ):
            segments = [segment for segment in survey.segments if segment.kind == kind]
            if segments:
                write(create(name, ogr.wkbLineString, line_fields), line_rows(segments))
                keys.append(name)
        if survey.summary.get("station_area_km2") != 0:
            boundary = ogr.ForceToMultiPolygon(
                ogr.CreateGeometryFromWkb(survey.boundary.wkb)
            )
            write(
                create(
                    "survey_boundary", ogr.wkbMultiPolygon, [("summary", ogr.OFTString)]
                ),
                [(boundary, (json.dumps(survey.summary),))],
            )
            keys.append("survey_boundary")
        fields = []
        labels = {row["name"]: row.get("display_name", row["name"])
                  for row in store.channels(database_id)}
        sample_fields = {}
        used = {"fid", "geom"}
        for field in survey.samples.schema:
            name = labels.get(field.name, field.name)
            while name.casefold() in used:
                name = "source_" + name
            used.add(name.casefold())
            sample_fields[field.name] = name
            fields.append((name, _ogr_field(ogr, field.type)))
        if not survey.summary.get("overview") or not survey.segments:
            write(create("samples", ogr.wkbPoint, fields), sample_rows())
            keys.append("samples")
        else:
            sample_fields = {}
        if dataset.CommitTransaction():
            raise OSError("Could not commit the survey GeoPackage.")
    except BaseException:
        dataset.RollbackTransaction()
        dataset = None
        staging.unlink(missing_ok=True)
        raise
    dataset = None
    staging.replace(target)
    _write_survey_source_history(store, database_id, target)
    return target, tuple(keys), {**survey.summary, "sample_fields": sample_fields}


def _write_survey_source_history(store, database, target):
    from ..terraworkbench_core.provenance import workspace_document, write_sidecar
    from .processing_history import full_paths

    write_sidecar(target, workspace_document(store, database, full_paths=full_paths()))


def _survey_line_symbol(key):
    from qgis.core import (
        Qgis, QgsEllipseSymbolLayer, QgsLineSymbol, QgsMarkerLineSymbolLayer, QgsMarkerSymbol, QgsProperty,
        QgsSimpleLineSymbolLayer, QgsSymbolLayer,
    )

    tie = key == "tie_lines"
    other = key == "other_lines"
    color = "#d4500f" if tie else "#272e34" if other else "#15191d"
    style = "dot" if other else "solid"
    symbol = QgsLineSymbol.createSimple({
        "line_color": "#ffffff" if other else "255,255,255,140",
        "line_width": "1.05" if tie else "0.50" if other else "0.95",
        "line_style": style,
        "capstyle": "round",
    })
    symbol.appendSymbolLayer(QgsSimpleLineSymbolLayer.create({
        "line_color": color,
        "line_width": "0.55" if tie else "0.24" if other else "0.45",
        "line_style": style,
        "capstyle": "round",
    }))
    if other:
        return symbol

    # Use printed millimetres: metres on the ground / scale denominator × 1000.
    # Keep the centre arrow and symmetric repetitions, leaving at least
    # 7 mm between repeated arrows and the endpoint labels.
    length_mm = '1000 * "length_m" / max(@map_scale, 1)'
    interval = 40
    repetitions = f"floor(max(0, ({length_mm} / 2 - 7) / {interval}))"
    markers = QgsMarkerLineSymbolLayer(True, interval)
    unit = qt_enum(Qgis, "RenderUnit", "Millimeters")
    markers.setIntervalUnit(unit)
    markers.setOffsetAlongLineUnit(unit)
    markers.setAverageAngleLength(1.5)
    # The triangle points up at zero rotation. Turn it to the line's forward axis.
    arrow = QgsEllipseSymbolLayer.create({
        "symbol_name": "triangle",
        "symbol_width": "2.1" if tie else "1.9",
        "symbol_height": "3.4" if tie else "3.2",
        "angle": "90",
        "color": "#ffffff",
        "outline_color": color,
        "outline_width": "0.30" if tie else "0.25",
        "joinstyle": "round",
    })
    markers.setSubSymbol(QgsMarkerSymbol([arrow]))
    for name, expression in (
        ("LayerEnabled", "@map_scale <= 150000"),
        ("Placement", f"if({repetitions} > 0, 'interval', 'centerpoint')"),
        ("OffsetAlongLine", f"{length_mm} / 2 - {interval} * {repetitions}"),
    ):
        markers.setDataDefinedProperty(
            getattr(QgsSymbolLayer.Property, name, None)
            or getattr(QgsSymbolLayer, f"Property{name}"),
            QgsProperty.fromExpression(expression),
        )
    symbol.appendSymbolLayer(markers)
    symbol.setClipFeaturesToExtent(False)
    return symbol


def publish_processing_channel(store, database, relative, row_key, field, versions, recipe, canceled=None):
    """Use explicit original row indices to publish a numerical correction."""
    import math

    import numpy as np
    from qgis.core import QgsVectorLayer

    path = store.root / relative
    result = QgsVectorLayer(str(path), path.stem, "ogr")
    if not result.isValid() or any(result.fields().indexOf(name) < 0 for name in (row_key, field)):
        raise ValueError("Processing output is missing the source row key or corrected field.")
    rows = next(row["rows"] for row in store.databases() if row["id"] == database)
    values = np.full(rows, np.nan)
    seen = np.zeros(rows, dtype=bool)
    for feature in result.getFeatures():
        if canceled and canceled():
            raise InterruptedError("Processing channel publication cancelled.")
        row = feature[row_key]
        if not isinstance(row, int) or not 0 <= row < rows or seen[row]:
            raise ValueError("Processing output has invalid or duplicate source row keys.")
        seen[row] = True
        try:
            value = float(feature[field])
        except (TypeError, ValueError):
            continue
        if math.isfinite(value):
            values[row] = value
    if not np.isfinite(values).any():
        raise ValueError("Processing output has no finite correction to publish.")
    name = f"{field}_{path.parent.name.rsplit('_', 1)[-1][:12]}"
    from ..terraworkbench_core.provenance import Run

    run = Run("Publish processing channel", store.root)
    run.write("INFO", str(path))
    try:
        store.publish_channels(
            database, {name: values}, units={name: "nT"}, inputs=versions, canceled=canceled,
            provenance={"operation": recipe["algorithm"], "processing": recipe, "artifact": relative,
                        "run_id": run.id, "log": run.relative},
        )
    except BaseException as error:
        run.write("FAILED", str(error))
        raise
    run.write("END", name)


def add_survey_map(
    project, store, database_id, name, package, *, replace_existing=True
):
    """Load a completed package and publish one styled group on the GUI thread."""
    from qgis.core import (
        Qgis,
        QgsFillSymbol,
        QgsGeometryGeneratorSymbolLayer,
        QgsLineSymbol,
        QgsMarkerSymbol,
        QgsPalLayerSettings,
        QgsTextBufferSettings,
        QgsTextFormat,
        QgsSimpleLineSymbolLayer,
        QgsShapeburstFillSymbolLayer,
        QgsVectorLayer,
        QgsVectorLayerSimpleLabeling,
    )
    from qgis.PyQt.QtGui import QColor, QFont

    from ..ui.i18n import language

    path, keys, summary = package
    stations = summary.get("survey_geometry") == "stations"
    names = {
        "flight_lines": ("Flight lines", "Líneas de vuelo", "Linhas de voo"),
        "tie_lines": ("Tie lines", "Líneas de control", "Linhas de controle"),
        "other_lines": ("Other lines", "Otras líneas", "Outras linhas"),
        "survey_boundary": (
            "Survey boundary",
            "Contorno del levantamiento",
            "Limite do levantamento",
        ),
        "samples": ("Stations", "Estaciones", "Estações") if stations
        else ("Samples", "Muestras", "Amostras"),
    }
    locale = {"en": 0, "es": 1, "pt": 2}.get(language(), 0)
    root = project.layerTreeRoot()
    identity = f"{Path(store.root).resolve().as_posix()}:{database_id}"
    previous_groups = [group for group in root.findGroups()
                       if replace_existing and group.customProperty(SURVEY_PROPERTY) == identity]
    previous_names = {}
    for previous in previous_groups:
        for node in previous.findLayers():
            layer = node.layer()
            if (layer is not None and layer.customProperty(SURVEY_PROPERTY) == database_id
                    and layer.customProperty(WORKSPACE_PROPERTY) == str(store.root)):
                key = layer.source().partition("|layername=")[2].split("|", 1)[0]
                generated = layer.customProperty("TerraWorkbench/surveyGeneratedName")
                if key in names and layer.name() not in ((generated,) if generated is not None else names[key]):
                    previous_names.setdefault(key, layer.name())

    layers = {}
    for key in keys:
        layer = QgsVectorLayer(f"{path}|layername={key}", previous_names.get(key, names[key][locale]), "ogr")
        if not layer.isValid():
            raise ValueError(f"QGIS could not open survey layer {key}.")
        layer.setCustomProperty(SURVEY_PROPERTY, database_id)
        layer.setCustomProperty(WORKSPACE_PROPERTY, str(store.root))
        layer.setCustomProperty("TerraWorkbench/surveyGeneratedName", names[key][locale])
        layer.setCustomProperty(
            "TerraWorkbench/sourceRowField",
            summary.get("sample_fields", {}).get(summary.get("source_row_field"), ""),
        )
        layer.setCustomProperty(
            "TerraWorkbench/sourceVersions",
            json.dumps(summary.get("input_versions", {})),
        )
        layer.setCustomProperty(
            "TerraWorkbench/lineChannel", summary.get("line_channel") or ""
        )
        metadata = layer.metadata()
        metadata.setTitle(layer.name())
        metadata.setAbstract(json.dumps(summary, ensure_ascii=False, indent=2))
        layer.setMetadata(metadata)
        if key in {"flight_lines", "tie_lines", "other_lines"}:
            layer.renderer().setSymbol(_survey_line_symbol(key))
            labels = QgsPalLayerSettings()
            labels.fieldName = "line_number"
            labels.geometryGeneratorEnabled = True
            labels.geometryGenerator = (
                "collect_geometries(start_point($geometry), end_point($geometry))"
            )
            labels.geometryGeneratorType = qt_enum(Qgis, "GeometryType", "Point")
            labels.labelPerPart = True
            labels.scaleVisibility = True
            labels.minimumScale = 125000
            labels.maximumScale = 0
            labels.dist = 1.6
            label_format = QgsTextFormat()
            font = QFont("Arial")
            font.setBold(True)
            label_format.setFont(font)
            label_format.setSize(9)
            label_format.setColor(
                QColor("#b5440c" if key == "tie_lines" else "#15191d")
            )
            buffer = QgsTextBufferSettings()
            buffer.setEnabled(True)
            buffer.setSize(0.8)
            buffer.setColor(QColor("white"))
            label_format.setBuffer(buffer)
            labels.setFormat(label_format)
            layer.setLabeling(QgsVectorLayerSimpleLabeling(labels))
            layer.setLabelsEnabled(True)
        elif key == "survey_boundary":
            edge = QColor("#00838f")
            glow = QgsShapeburstFillSymbolLayer()
            edge.setAlphaF(0.25)
            glow.setColor(edge)
            edge.setAlpha(0)
            glow.setColor2(edge)
            glow.setUseWholeShape(False)
            glow.setMaxDistance(3)
            glow.setDistanceUnit(qt_enum(Qgis, "RenderUnit", "Millimeters"))
            glow.setIgnoreRings(True)
            boundary = QgsFillSymbol([glow])
            # Outline only the exterior ring of each coverage part: coverage gaps stay
            # visible as unshaded map, without a heavy contour around every hole.
            outline = QgsGeometryGeneratorSymbolLayer.create({
                "geometryModifier": BOUNDARY_EXTERIOR_EXPRESSION,
                "SymbolType": "Line",
            })
            outline.setSubSymbol(QgsLineSymbol([
                QgsSimpleLineSymbolLayer.create({
                    "line_color": "#ffffff", "line_width": "1.8", "joinstyle": "round",
                }),
                QgsSimpleLineSymbolLayer.create({
                    "line_color": "#00838f", "line_width": "0.95", "joinstyle": "round",
                }),
            ]))
            boundary.appendSymbolLayer(outline)
            layer.renderer().setSymbol(boundary)
        else:
            layer.renderer().setSymbol(
                QgsMarkerSymbol.createSimple(
                    {
                        "name": "circle",
                        "color": "46,108,148,215" if stations else "54,91,107,135",
                        "outline_style": "no",
                        "size": "2.0" if stations else "0.85",
                    }
                )
            )
            if not stations:
                layer.setScaleBasedVisibility(True)
                layer.setMinimumScale(50000)
        layers[key] = layer

    group = root.insertGroup(0, name)
    if replace_existing:
        group.setCustomProperty(SURVEY_PROPERTY, identity)
    for key, layer in layers.items():
        project.addMapLayer(layer, False)
        node = group.addLayer(layer)
        node.setExpanded(False)
        node.setItemVisibilityChecked(stations or key != "samples")
    for previous in previous_groups:
        owned = []
        for node in previous.findLayers():
            layer = node.layer()
            if (layer is not None and layer.customProperty(SURVEY_PROPERTY) == database_id
                    and layer.customProperty(WORKSPACE_PROPERTY) == str(store.root)):
                owned.append(node.layerId())
            else:
                # QGIS can insert other processing results into the active group.
                root.addChildNode(node.clone())
        project.removeMapLayers(owned)
        if previous.parent() is not None:
            previous.parent().removeChildNode(previous)
    return layers
