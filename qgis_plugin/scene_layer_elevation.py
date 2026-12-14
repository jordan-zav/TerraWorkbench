"""Apply native project and layer elevation properties."""

from qgis.core import (
    Qgis, QgsAbstract3DSymbol, QgsDoubleRange, QgsExpression, QgsMapLayerElevationProperties, QgsProject, QgsProperty,
    QgsRasterDemTerrainProvider, QgsRasterLayer, QgsVectorLayer,
)


CLAMPING = {"absolute": Qgis.AltitudeClamping.Absolute, "relative": Qgis.AltitudeClamping.Relative,
            "terrain": Qgis.AltitudeClamping.Terrain}
Z_OFFSET = QgsMapLayerElevationProperties.Property.ZOffset


def elevation_expression(expression, offset):
    return f"coalesce(to_real(({expression})), 0) + ({offset:.17g})" if expression else ""


def apply_layer_elevation(layer, mode, offset, *, elevation=0., expression="", dem=None, project=None):
    project = project or QgsProject.instance()
    props = layer.elevationProperties()
    if isinstance(layer, QgsVectorLayer):
        if expression and QgsExpression(expression).hasParserError():
            raise ValueError(QgsExpression(expression).parserErrorString())
        props.setClamping(CLAMPING[mode])
        props.setBinding(Qgis.AltitudeBinding.Vertex)
        props.setZOffset(offset)
        values = props.dataDefinedProperties()
        formula = elevation_expression(expression, offset)
        values.setProperty(Z_OFFSET, QgsProperty.fromExpression(formula) if formula else QgsProperty())
        props.setDataDefinedProperties(values)
        layer.setCustomProperty("TerraWorkbench/elevationExpression", expression)
    elif isinstance(layer, QgsRasterLayer):
        props.setEnabled(mode != "drape")
        props.setZOffset(offset)
        if mode == "fixed":
            z = elevation + offset
            props.setMode(Qgis.RasterElevationMode.FixedElevationRange)
            props.setFixedRange(QgsDoubleRange(z, z))
        elif mode == "offset":
            props.setMode(Qgis.RasterElevationMode.RepresentsElevationSurface)
        layer.setCustomProperty("TerraWorkbench/rasterElevationMode", mode)
    if dem is not None:
        provider = QgsRasterDemTerrainProvider()
        provider.setLayer(dem)
        if dem is layer and mode == "offset":
            provider.setOffset(offset)
        project.elevationProperties().setTerrainProvider(provider)
        if mode == "drape":
            terrain_props = dem.elevationProperties()
            terrain_props.setMode(Qgis.RasterElevationMode.RepresentsElevationSurface)
            terrain_props.setEnabled(True)
            terrain_props.changed.emit()
    props.changed.emit()
    layer.triggerRepaint()
    project.setDirty(True)


def update_native_3d(layer, canvases, *, dem=None, terrain_offset=0., expression="", replace=()):
    """Synchronize 3D symbols and the terrain in existing native views."""
    from qgis._3d import (
        QgsDemTerrainSettings, QgsLine3DSymbol, QgsPoint3DSymbol, QgsPolygon3DSymbol,
        QgsRuleBased3DRenderer, QgsVectorLayer3DRenderer,
    )
    from qgis.PyQt import sip

    if isinstance(layer, QgsVectorLayer):
        props = layer.elevationProperties()
        renderer = layer.renderer3D()
        symbol_type = {Qgis.GeometryType.Point: QgsPoint3DSymbol, Qgis.GeometryType.Line: QgsLine3DSymbol,
                       Qgis.GeometryType.Polygon: QgsPolygon3DSymbol}[layer.geometryType()]
        if isinstance(renderer, QgsRuleBased3DRenderer):
            renderer = renderer.clone()
            rules = list(renderer.rootRule().descendants())
            symbols = [rule.symbol() for rule in rules if rule.symbol() is not None]
        elif isinstance(renderer, QgsVectorLayer3DRenderer):
            renderer = renderer.clone()
            symbols = [renderer.symbol()]
        else:
            symbol = symbol_type()
            if isinstance(symbol, QgsPoint3DSymbol):
                symbol.setShape(Qgis.Point3DShape.Billboard)
                if layer.renderer() and layer.renderer().type() == "singleSymbol":
                    symbol.setBillboardSymbol(layer.renderer().symbol().clone())
            renderer = QgsVectorLayer3DRenderer(symbol)
            symbols = [renderer.symbol()]
        for symbol in symbols:
            symbol = sip.cast(symbol, symbol_type)
            symbol.setAltitudeClamping(props.clamping())
            if isinstance(symbol, QgsPoint3DSymbol):
                transform = symbol.transform()
                column = transform.column(3)
                column.setZ(props.zOffset())
                transform.setColumn(3, column)
                symbol.setTransform(transform)
            else:
                symbol.setAltitudeBinding(props.binding())
                symbol.setOffset(props.zOffset())
                properties = symbol.dataDefinedProperties()
                formula = elevation_expression(expression, props.zOffset())
                properties.setProperty(QgsAbstract3DSymbol.Property.Height,
                                       QgsProperty.fromExpression(formula) if formula else QgsProperty())
                symbol.setDataDefinedProperties(properties)
        renderer.setLayer(layer)
        layer.setRenderer3D(renderer)
        layer.trigger3DUpdate()
    for canvas in canvases:
        settings = canvas.mapSettings()
        if dem is not None:
            terrain = QgsDemTerrainSettings()
            terrain.setLayer(dem)
            terrain.setElevationOffset(terrain_offset)
            settings.setTerrainSettings(terrain)
            settings.setTerrainRenderingEnabled(True)
        layers = [item for item in settings.layers() if item not in replace]
        if layer not in layers:
            layers = [layer, *layers]
        if layers != settings.layers():
            settings.setLayers(layers)
