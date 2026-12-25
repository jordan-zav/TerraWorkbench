"""QGIS/GDAL adapters for inversion sections and observation tables."""

from pathlib import Path
import csv
import json
import uuid

import numpy as np
from osgeo import gdal
from qgis.PyQt.QtCore import QVariant
from qgis.PyQt.QtGui import QColor
from qgis.core import (
    QgsCoordinateReferenceSystem, QgsProject, QgsRasterLayer, QgsRasterShader,
    QgsColorRampShader, QgsSingleBandPseudoColorRenderer,
    QgsVectorLayer, QgsFeature, QgsField, QgsGeometry, QgsPointXY,
    QgsGraduatedSymbolRenderer, QgsRendererRange, QgsMarkerSymbol,
    QgsBilinearRasterResampler,
    QgsRasterTransparency,
)
from ..terraworkbench_core.inversion_viewer import property_color_limits, ColorState, format_display
from ..ui.i18n import translate, inversion_property_label


def style_section(layer, limits=None, *, ramp=None, logarithmic=False, opacity=1., state=None):
    """Render the shared physical transfer function, independent of slice range."""
    key = layer.customProperty("TerraWorkbench/property", "")
    if state is not None:
        limits = state.limits
    if limits is None:
        stats = layer.dataProvider().bandStatistics(1)
        if np.isfinite([stats.minimumValue, stats.maximumValue]).all() and stats.minimumValue <= stats.maximumValue:
            limits = (stats.minimumValue, stats.maximumValue)
    low, high = property_color_limits(key, limits=limits)
    if logarithmic and (low <= 0 or key in ("x", "y", "z")):
        dataset = gdal.Open(layer.source())
        values = dataset.ReadAsArray()
        dataset = None
        positive = values[np.isfinite(values) & (values > 0)]
        if not positive.size or key in ("x", "y", "z"):
            raise ValueError("Log scale requires positive amplitudes")
        low = float(positive.min())
        high = max(high, low*(1+1e-6))
    state = state or ColorState(key, (low, high), ramp or ("diverging" if key in ("density", "x", "y", "z") else "sequential"), logarithmic, opacity)
    low, high = state.limits
    logarithmic, opacity = state.logarithmic, state.opacity
    positions = np.geomspace(low, high, 256) if logarithmic else state.positions
    colors = [QColor(*map(int, rgba[:3])) for rgba in state.rgba(positions)]
    if state.discrete:
        positions = list(state.positions[1:])
        colors = [QColor(c) for c in state.colors[:-1]]
        positions[-1] = float("inf")
    color_shader = QgsColorRampShader()
    color_shader.setColorRampType(QgsColorRampShader.Type.Discrete if state.discrete else QgsColorRampShader.Type.Interpolated)
    color_shader.setClip(False)
    color_shader.setMinimumValue(float(low))
    color_shader.setMaximumValue(float(high))
    color_shader.setColorRampItemList([
        QgsColorRampShader.ColorRampItem(float(value), QColor(color), format_display(value if np.isfinite(value) else high))
        for value, color in zip(positions, colors)
    ])
    shader = QgsRasterShader(float(low), float(high))
    shader.setRasterShaderFunction(color_shader)
    renderer = QgsSingleBandPseudoColorRenderer(layer.dataProvider(), 1, shader)
    renderer.setClassificationMin(float(low))
    renderer.setClassificationMax(float(high))
    renderer.setOpacity(float(np.clip(opacity, 0., 1.)))
    if logarithmic:
        transparency = QgsRasterTransparency()
        invalid = QgsRasterTransparency.TransparentSingleValuePixel()
        invalid.min = -float(np.finfo(float).max)
        invalid.max = 0.
        invalid.opacity = 0.
        invalid.includeMinimum = invalid.includeMaximum = True
        transparency.setTransparentSingleValuePixelList([invalid])
        renderer.setRasterTransparency(transparency)
    layer.setCustomProperty("TerraWorkbench/logScale", logarithmic)
    layer.setRenderer(renderer)
    # Smooth display magnification only; exported cells and physical values stay exact.
    resample_filter = layer.resampleFilter()
    resampler = QgsBilinearRasterResampler()
    resample_filter.setZoomedInResampler(resampler)
    layer.triggerRepaint()


def write_section(section, output, name=None, limits=None, *, model_path=None):
    """Write lossless Float64 GeoTIFF, preserving NaN NoData and section CRS."""
    from .processing_history import full_paths

    write_section_data(section, output, model_path=model_path, use_full_paths=full_paths())
    return load_section(section, output, name, limits)


def write_section_data(section, output, *, model_path=None, use_full_paths):
    """Worker-safe GDAL I/O: no Qt object is constructed or accessed."""
    output = Path(output)
    if output.exists():
        raise ValueError("Section output already exists")
    output.parent.mkdir(parents=True, exist_ok=True)
    dataset = gdal.GetDriverByName("GTiff").Create(
        str(output), section.values.shape[1], section.values.shape[0], 1,
        gdal.GDT_Float64, options=["COMPRESS=DEFLATE", "PREDICTOR=3"])
    if dataset is None:
        raise OSError("Cannot create section GeoTIFF")
    dataset.SetGeoTransform(tuple(float(v) for v in section.transform))
    if section.crs:
        from osgeo import osr
        reference = osr.SpatialReference()
        if reference.SetFromUserInput(section.crs) != 0:
            raise ValueError("Invalid survey CRS")
        dataset.SetProjection(reference.ExportToWkt())
    dataset.SetMetadataItem("SECTION_PLANE", section.plane)
    dataset.SetMetadataItem("SAMPLING", "containing_cell; no interpolation")
    band = dataset.GetRasterBand(1)
    band.SetNoDataValue(float("nan"))
    band.SetUnitType(section.units)
    band.SetDescription(section.property)
    band.WriteArray(section.values)
    from .processing_history import attach, recording

    sources = [str(model_path)] if model_path else []
    parameters = {"plane": section.plane, "property": section.property, "transform": section.transform}
    with recording("inversion", "Inversion section", "terraworkbench:inversion_section",
                   parameters, sources, use_full_paths=use_full_paths) as (operation, _):
        attach(dataset, output, [section.values], operation=operation)
    dataset.FlushCache()
    dataset = None
    return str(output)


def load_section(section, output, name=None, limits=None, *, state=None):
    """Create and style QGIS objects only on the main thread."""
    output = Path(output)
    # Suppress QGIS's fallback project CRS for deliberately non-geographic sections.
    options = QgsRasterLayer.LayerOptions()
    options.skipCrsValidation = True
    layer = QgsRasterLayer(str(output), name or f"{section.plane.upper()} — {inversion_property_label(section.property)} ({section.units})", "gdal", options)
    if not layer.isValid():
        raise ValueError(translate("Cannot load section GeoTIFF"))
    if not section.crs:
        layer.setCrs(QgsCoordinateReferenceSystem())
    layer.setCustomProperty("TerraWorkbench/sectionPlane", section.plane)
    layer.setCustomProperty("TerraWorkbench/units", section.units)
    layer.setCustomProperty("TerraWorkbench/property", section.property)
    style_section(layer, limits, state=state)
    from .processing_history import apply_layer_history

    apply_layer_history(layer)
    layer.saveNamedStyle(str(output.with_suffix(".qml")))
    return layer


def add_section(layer, group, project=None):
    """Register a section under its result group; hide vertical layers on the map."""
    project = project or QgsProject.instance()
    project.addMapLayer(layer, False)
    node = group.insertLayer(1 if any(n.layer().customProperty("TerraWorkbench/profilePlane") for n in group.findLayers()) else 0, layer)
    if layer.customProperty("TerraWorkbench/sectionPlane") != "xy":
        node.setItemVisibilityChecked(False)
    return layer


def load_observations(folder, crs, group, project=None):
    """Load observed and residual CSV columns as independently styled point layers."""
    project = project or QgsProject.instance()
    output = []
    sources = []
    for path in sorted(Path(folder).glob("*.csv")):
        with path.open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream)
            if not {"x", "y", "observed", "residual"} <= set(reader.fieldnames or []):
                continue
            fields = reader.fieldnames
            prediction = "predicted_total" if "predicted_total" in fields else "predicted"
            records = list(reader)
        sources.append((path, records, prediction))
    if not sources:
        from ..terraworkbench_core.inversion_viewer import load_fit_diagnostics
        fit = load_fit_diagnostics(folder, model_crs=crs)
        if fit is not None and fit["frame_declared"]:
            crs = fit["crs"]
            records = [dict(x=p[0],y=p[1],z=p[2],observed=o,predicted=d,residual=r)
                       for p,o,d,r in zip(fit["xyz"],fit["observed"],fit["predicted"],fit["residual"])]
            sources.append((Path(folder)/"fit.npz",records,"predicted"))
    for path, records, prediction in sources:
        columns_path = path.with_suffix(".columns.json")
        unit = ""
        if columns_path.is_file():
            unit = json.loads(columns_path.read_text(encoding="utf-8")).get("units", {}).get("residual", "")
        if not unit:
            manifest_path = Path(folder) / "viewer_manifest.json"
            kind = json.loads(manifest_path.read_text(encoding="utf-8")).get("kind") if manifest_path.is_file() else None
            unit = "mGal" if kind == "gravity" else "nT" if kind in ("mvi", "susceptibility") else ""

        for field in ("observed", "residual"):
            options = QgsVectorLayer.LayerOptions()
            options.skipCrsValidation = True
            label = translate("Observed data") if field == "observed" else translate("Residuals")
            layer = QgsVectorLayer("Point", f"{path.stem} — {label}", "memory", options)
            layer.setCrs(QgsCoordinateReferenceSystem(crs))
            provider = layer.dataProvider()
            columns = ("observed", "predicted", "residual")
            provider.addAttributes([QgsField(column, QVariant.Double) for column in columns])
            layer.updateFields()
            from ..ui.quantities import quantity
            for index, column in enumerate(columns):
                label = translate("Residual") if column == "residual" else translate("Observed data") if column == "observed" else translate("Predicted data")
                layer.setFieldAlias(index, f"{label} [{unit or quantity('residual')[1]}]")
            layer.setCustomProperty("TerraWorkbench/observationUnit", unit)
            layer.setAbstract(quantity("residual")[2])
            features, values = [], []
            for row in records:
                x, y, value = (float(row[key]) for key in ("x", "y", field))
                if not np.isfinite([x, y, value]).all():
                    continue
                feature = QgsFeature(layer.fields())
                feature.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(x, y)))
                predicted = row.get(prediction)
                feature.setAttributes([
                    float(row["observed"]), float(predicted) if predicted else None,
                    float(row["residual"]),
                ])
                features.append(feature)
                values.append(value)
            provider.addFeatures(features)
            layer.updateExtents()
            if values:
                if field == "residual":
                    bound = max(abs(min(values)), abs(max(values))) or 1e-12
                    breaks = np.linspace(-bound, bound, 6)
                else:
                    breaks = np.linspace(*property_color_limits("", np.array(values)), 6)
                ranges = []
                for low, high, color in zip(breaks[:-1], breaks[1:],
                                            ("#313695", "#74add1", "#ffffbf", "#f46d43", "#a50026")):
                    symbol = QgsMarkerSymbol.createSimple({"color": color, "size": "2"})
                    ranges.append(QgsRendererRange(float(low), float(high), symbol, f"{format_display(low)} – {format_display(high)} {unit}"))
                layer.setRenderer(QgsGraduatedSymbolRenderer(field, ranges))
            layer.setCustomProperty("TerraWorkbench/observationField", field)
            project.addMapLayer(layer, False)
            group.insertLayer(0, layer).setItemVisibilityChecked(field == "observed")
            output.append(layer)
    return output


def _retire_result_group(project, root, group, ids, canvases):
    """Keep vector sources alive until their closing native canvases die."""
    from qgis.PyQt.QtCore import QTimer
    from qgis.PyQt import sip

    if sip.isdeleted(group):
        return
    if any(not sip.isdeleted(canvas) for canvas in canvases):
        QTimer.singleShot(25, lambda: _retire_result_group(project, root, group, ids, canvases))
        return
    project.removeMapLayers(list(ids))
    if not sip.isdeleted(group) and group.parent() == root:
        root.removeChildNode(group)


def result_group(name, project=None, *, source=None, iface=None):
    """Replace this result's presentation, preserving unrelated project layers."""
    project = project or QgsProject.instance()
    root = project.layerTreeRoot()
    if source is not None:
        identity = Path(source).resolve().as_posix()
        folder = Path(source).resolve().parent
        for previous in [item for item in root.findGroups() if item.parent() == root]:
            marked = previous.customProperty("TerraWorkbench/sourceModel", "") == identity
            # Migrate legacy unmarked groups only with matching persisted sources.
            owned = []
            for node in previous.findLayers():
                layer = node.layer()
                model = layer.customProperty("TerraWorkbench/sourceModel", "")
                path = Path(layer.source().split("|", 1)[0])
                if (marked and layer.customProperty("TerraWorkbench/scene3D", False)) or (
                    model and Path(model).resolve().as_posix() == identity
                ) or (
                    path.is_absolute() and path.is_relative_to(folder / "viewer-sections")
                ):
                    owned.append(node.layerId())
            if previous.parent() == root and (marked or (previous.name() == name and owned)):
                for node in previous.findLayers():
                    if node.layerId() not in owned:
                        root.addChildNode(node.clone())
                # Saved native 3D views can still reference layers being retired.
                # Close only this result's TerraWorkbench views before removing them.
                closing_canvases = []
                if iface is not None and hasattr(iface, "mapCanvases3D"):
                    closing_canvases = [canvas for canvas in iface.mapCanvases3D()
                                       if {layer.id() for layer in canvas.mapSettings().layers()}.intersection(owned)]
                if hasattr(project, "viewsManager"):
                    from qgis.PyQt.QtXml import QDomDocument
                    manager = project.viewsManager()
                    document = QDomDocument()
                    document.appendChild(manager.writeXml(document))
                    views = document.elementsByTagName("view")
                    for idx in range(views.count()):
                        view = views.at(idx).toElement()
                        title = view.attribute("name", "")
                        layers_nodes = view.elementsByTagName("layer")
                        references = {layers_nodes.at(j).toElement().attribute("id", "")
                                      for j in range(layers_nodes.count())} - {""}
                        if title.startswith("TerraWorkbench-") and references.intersection(owned):
                            if iface is not None:
                                iface.closeMapCanvas3D(title)
                            manager.remove3DView(title)
                if closing_canvases:
                    # Closing a restored native dock schedules its destruction.
                    # Its Qt3D source loaders may still read these vector layers
                    # until the canvas is actually destroyed. Never pump a nested
                    # event loop or delete their sources immediately after close.
                    from qgis.PyQt.QtCore import QTimer
                    previous.setItemVisibilityChecked(False)
                    QTimer.singleShot(0, lambda group=previous, ids=tuple(owned), canvases=tuple(closing_canvases):
                                      _retire_result_group(project, root, group, ids, canvases))
                else:
                    project.removeMapLayers(owned)
                    root.removeChildNode(previous)
    group = root.insertGroup(0, name)
    if source is not None:
        group.setCustomProperty("TerraWorkbench/sourceModel", identity)
    return group


def unique_section_path(folder, plane):
    """Return a fresh path so open GDAL providers never reference overwritten data."""
    return Path(folder) / f"{plane}-{uuid.uuid4().hex}.tif"


def update_profile_trace(layer, model, plane, coordinate, polyline, output, group):
    """Persist the displayed section's survey trace, including endpoint labels."""
    from qgis.core import (
        QgsVectorFileWriter, QgsLineSymbol, QgsSimpleLineSymbolLayer,
        QgsPalLayerSettings, QgsRuleBasedLabeling, QgsTextFormat,
        QgsTextBufferSettings, QgsWkbTypes,
    )

    if plane == "line":
        vertices = polyline
    elif plane == "xz":
        vertices = [[model.bounds[0, 0], coordinate], [model.bounds[1, 0], coordinate]]
    else:
        vertices = [[coordinate, model.bounds[0, 1]], [coordinate, model.bounds[1, 1]]]
    geometry = QgsGeometry.fromPolylineXY([QgsPointXY(float(x), float(y)) for x, y in vertices])
    project = QgsProject.instance()
    if layer is None or project.mapLayer(layer.id()) is None:
        memory = QgsVectorLayer("LineString", translate("Profile trace A–A'"), "memory")
        memory.setCrs(QgsCoordinateReferenceSystem(model.crs))
        feature = QgsFeature()
        feature.setGeometry(geometry)
        memory.dataProvider().addFeatures([feature])
        options = QgsVectorFileWriter.SaveVectorOptions()
        options.driverName, options.layerName = "GPKG", "profile_trace"
        path = Path(output) / "profile-trace.gpkg"
        # A removed layer can still have its original file: never overwrite it.
        if path.exists():
            path = path.with_name("profile-trace-" + uuid.uuid4().hex + ".gpkg")
        error = QgsVectorFileWriter.writeAsVectorFormatV3(memory, str(path), project.transformContext(), options)
        if error[0] != QgsVectorFileWriter.WriterError.NoError:
            raise OSError(str(error))
        layer = QgsVectorLayer(str(path), memory.name(), "ogr")
        if not layer.isValid():
            raise OSError(str(path))
        symbol = QgsLineSymbol.createSimple({"line_color": "#ffffff", "line_width": "1.5", "capstyle": "round"})
        symbol.appendSymbolLayer(QgsSimpleLineSymbolLayer.create({"line_color": "#202532", "line_width": ".75", "capstyle": "round"}))
        layer.renderer().setSymbol(symbol)
        root = QgsRuleBasedLabeling.Rule(QgsPalLayerSettings())
        for caption, expression in (("A", "start_point($geometry)"), ("A'", "end_point($geometry)")):
            settings = QgsPalLayerSettings()
            settings.fieldName, settings.isExpression = "'" + caption.replace("'", "''") + "'", True
            settings.geometryGeneratorEnabled = True
            settings.geometryGenerator = expression
            settings.geometryGeneratorType = QgsWkbTypes.GeometryType.PointGeometry
            settings.placement = QgsPalLayerSettings.Placement.OrderedPositionsAroundPoint
            settings.dist = 2
            settings.displayAll = True
            fmt = QgsTextFormat()
            fmt.setSize(12)
            fmt.setColor(QColor("#202532"))
            buffer = QgsTextBufferSettings()
            buffer.setEnabled(True)
            buffer.setSize(1)
            buffer.setColor(QColor("white"))
            fmt.setBuffer(buffer)
            settings.setFormat(fmt)
            root.appendChild(QgsRuleBasedLabeling.Rule(settings))
        layer.setLabeling(QgsRuleBasedLabeling(root))
        layer.setLabelsEnabled(True)
        project.addMapLayer(layer, False)
        group.insertLayer(0, layer)
    else:
        feature = next(layer.getFeatures())
        if not layer.dataProvider().changeGeometryValues({feature.id(): geometry}):
            raise OSError("Cannot update profile geometry")
    node = project.layerTreeRoot().findLayer(layer.id())
    if node is not None and group.children()[0] != node:
        group.insertChildNode(0, node.clone())
        node.parent().removeChildNode(node)
    root = project.layerTreeRoot()
    order = root.customLayerOrder() if root.hasCustomLayerOrder() else root.layerOrder()
    root.setCustomLayerOrder([layer] + [item for item in order if item != layer])
    root.setHasCustomLayerOrder(True)
    layer.setCustomProperty("TerraWorkbench/profilePlane", plane)
    node = project.layerTreeRoot().findLayer(layer.id())
    if node is not None:
        node.setItemVisibilityChecked(True)
    layer.updateExtents()
    layer.triggerRepaint()
    layer.saveNamedStyle(str(Path(layer.source()).with_suffix(".qml")))
    return layer
