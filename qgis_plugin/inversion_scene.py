"""Persist scene geometry off-thread; style/open native QGIS 3D on the GUI thread."""

from pathlib import Path

import numpy as np

from ..terraworkbench_core.inversion_scene import checkpoint
from ..terraworkbench_core.inversion_viewer import ColorState, format_display


def write_scene(scene, model, path, *, exaggeration=1., section_z=None, section_limits=None, cancel=None):
    """Write canonical XYZ and explicitly labelled display-Z copies to GeoPackage.

    A display copy scales elevation about the mesh midpoint. Canonical layers
    retain survey XYZ, so no display exaggeration is mistaken for measured Z.
    OGR is used in the worker; no Qt or QGIS object crosses the thread boundary.
    """
    from osgeo import ogr, osr

    path = Path(path)
    if path.exists():
        raise FileExistsError(path)
    staging = path.with_name(path.stem+".incomplete.gpkg")
    if staging.exists():
        raise FileExistsError(staging)
    if not np.isfinite(exaggeration) or exaggeration <= 0:
        raise ValueError("Invalid vertical exaggeration")
    srs = osr.SpatialReference()
    if srs.SetFromUserInput(model.crs) != 0:
        raise ValueError("Invalid survey CRS")
    db = ogr.GetDriverByName("GPKG").CreateDataSource(str(staging))
    names = []
    pivot = float(model.bounds[:, 2].mean())

    def layer(name, kind, records):
        records = list(records)
        if not records:
            return
        for display in (False, True):
            target = name + ("_display" if display else "_xyz")
            output = db.CreateLayer(target, srs, kind)
            output.CreateField(ogr.FieldDefn("value", ogr.OFTReal))
            output.CreateField(ogr.FieldDefn("cell_id", ogr.OFTInteger64))
            output.StartTransaction()
            for index, (points, value, cell_id) in enumerate(records):
                if index % 256 == 0:
                    checkpoint(cancel)
                points = np.array(points, dtype=float, copy=True)
                if display:
                    points[:, 2] = pivot + (points[:, 2]-pivot)*exaggeration
                if kind == ogr.wkbPoint25D:
                    geometry = ogr.Geometry(ogr.wkbPoint25D)
                    geometry.AddPoint(*map(float, points[0]))
                elif kind == ogr.wkbLineString25D:
                    geometry = ogr.Geometry(ogr.wkbLineString25D)
                    for p in points:
                        geometry.AddPoint(*map(float, p))
                else:
                    ring = ogr.Geometry(ogr.wkbLinearRing)
                    for p in np.vstack([points, points[0]]):
                        ring.AddPoint(*map(float, p))
                    geometry = ogr.Geometry(ogr.wkbPolygon25D)
                    geometry.AddGeometry(ring)
                feature = ogr.Feature(output.GetLayerDefn())
                feature.SetGeometry(geometry)
                feature.SetField("value", float(value))
                feature.SetField("cell_id", int(cell_id))
                if output.CreateFeature(feature) != 0:
                    raise OSError("Cannot write scene geometry")
            output.CommitTransaction()
        names.append((name, kind))

    try:
        layer("isosurfaces", ogr.wkbPolygon25D,
              ((s.vertices[f], s.level, -1) for s in scene["surfaces"] for f in s.faces))
        cloud = scene["voxels"]
        if cloud is not None:
            layer("voxels", ogr.wkbPoint25D,
                  (([p], v, i) for p, v, i in zip(cloud["points"], cloud["values"], cloud["indices"])))
        vectors = scene["vectors"]
        if vectors is not None:
            # Arrowhead wings are real 3D segments, in the same amplitude class.
            def arrows():
                for segment, value, cell_id in zip(vectors["segments"], vectors["values"], vectors["indices"]):
                    yield segment, value, cell_id
                    direction = segment[1]-segment[0]
                    length = np.linalg.norm(direction)
                    if length == 0:
                        continue
                    unit = direction/length
                    side = np.cross(unit, [0., 0., 1.])
                    if np.linalg.norm(side) < 1e-8:
                        side = np.cross(unit, [0., 1., 0.])
                    side /= np.linalg.norm(side)
                    for sign in (-1, 1):
                        yield np.array([segment[1]-.22*direction+sign*.09*length*side, segment[1]]), value, cell_id
            layer("vectors", ogr.wkbLineString25D, arrows())
        layer("mesh_box", ogr.wkbLineString25D, ((p, 0., -1) for p in scene["box"]))
        terrain = scene["terrain"]
        if terrain is not None:
            layer("terrain", ogr.wkbPolygon25D, ((terrain.vertices[f], 0., -1) for f in terrain.faces))
        if section_z is not None:
            spacing = max(float(model.widths[:, :2].min()), float(np.max(model.bounds[1, :2]-model.bounds[0, :2]))/100)
            section = model.section(scene["property"], "xy", section_z, resolution=spacing, max_pixels=20000)
            if section_limits is None:
                from ..terraworkbench_core.inversion_viewer import property_color_limits
                section_limits = property_color_limits(scene["property"], section.values)
            t = section.transform
            def tiles():
                for row, col in zip(*np.where(np.isfinite(section.values))):
                    x, y = t[0]+col*t[1], t[3]+row*t[5]
                    yield ([[x, y, section_z], [x+t[1], y, section_z],
                            [x+t[1], y+t[5], section_z], [x, y+t[5], section_z]],
                           section.values[row, col], int(section.cell_indices[row, col]))
            layer("section", ogr.wkbPolygon25D, tiles())
        checkpoint(cancel)
    finally:
        db = None
    staging.rename(path)
    return {"path": str(path), "layers": names, "exaggeration": exaggeration, "pivot": pivot,
            "property": scene["property"], "units": scene["units"],
            "section_limits": section_limits,
            "section_z": section_z,
            "sampling": next((scene[k]["sampling"] for k in ("voxels", "vectors") if scene[k] is not None), None)}


def scene_ramp(record, model, *, section=False):
    """All scene parts use the same transfer function as the model viewer."""
    state = scene_color_state(record, model)
    return (*state.limits, state.colors)


def scene_color_state(record, model):
    return record.get("color_state") or ColorState.from_values(record["property"], model.properties[record["property"]])


def restyle_scene_layer(layer, state):
    """Restyle existing native symbols; geometry, camera and selection stay put."""
    from qgis._3d import QgsPoint3DSymbol, QgsPolygon3DSymbol, QgsLine3DSymbol, QgsPhongMaterialSettings, QgsSimpleLineMaterialSettings, QgsRuleBased3DRenderer
    from qgis.PyQt import sip
    from qgis.PyQt.QtGui import QColor
    part = layer.customProperty("TerraWorkbench/scenePart")
    if part in ("terrain", "mesh_box"):
        return
    renderer = layer.renderer3D().clone()
    rules = renderer.rootRule().children()
    levels = sorted(layer.uniqueValues(layer.fields().indexFromName("value"))) if part == "isosurfaces" else []
    edges = state.positions if state.discrete and not levels else (np.geomspace if state.logarithmic else np.linspace)(*state.limits, len(rules)+1)
    if state.discrete and not levels:
        root = QgsRuleBased3DRenderer.Rule(None)
        template = rules[0].symbol().clone()
        for _ in range(len(edges)-1):
            root.appendChild(QgsRuleBased3DRenderer.Rule(template.clone()))
        renderer = QgsRuleBased3DRenderer(root)
        rules = renderer.rootRule().children()
    values = levels or ((edges[:-1]+edges[1:])/2)
    for i, (rule, value) in enumerate(zip(rules, values)):
        symbol = sip.cast(rule.symbol(), QgsPoint3DSymbol if part == "voxels" else QgsLine3DSymbol if part == "vectors" else QgsPolygon3DSymbol)
        color = QColor(*map(int, state.rgba(value)[:3]))
        material = sip.cast(symbol.materialSettings(), QgsSimpleLineMaterialSettings if part == "vectors" else QgsPhongMaterialSettings)
        material.setAmbient(color)
        if part != "vectors":
            material.setDiffuse(QColor("#000000"))
            material.setSpecular(QColor("#000000"))
            material.setOpacity(state.opacity)
        else:
            color.setAlphaF(state.opacity)
            material.setAmbient(color)
        if not levels:
            lower = "TRUE" if i == 0 else f'"value" {">" if state.discrete else ">="} {edges[i]:.17g}'
            upper = "TRUE" if i == len(rules)-1 else f'"value" {"<=" if state.discrete else "<"} {edges[i+1]:.17g}'
            if state.logarithmic and i == 0:
                lower = '"value" > 0'
            rule.setFilterExpression(f"{lower} AND {upper}")
        rule.setDescription(format_display(value))
    renderer.setLayer(layer)
    layer.setRenderer3D(renderer)
    layer.trigger3DUpdate()


def ramp_color(value, low, high, colors):
    from qgis.PyQt.QtGui import QColor

    position = float(np.clip((value-low)/(high-low), 0., 1.))*(len(colors)-1)
    index = min(int(position), len(colors)-2)
    fraction = position-index
    a, b = QColor(colors[index]), QColor(colors[index+1])
    return QColor(*(round(x+(y-x)*fraction) for x, y in zip(a.getRgb()[:3], b.getRgb()[:3])))


def set_terrain_opacity(layer, opacity):
    """Set native terrain transparency independently of the property transfer."""
    from qgis._3d import QgsPolygon3DSymbol, QgsPhongMaterialSettings
    from qgis.PyQt import sip
    if not 0 <= opacity <= 1:
        raise ValueError("Invalid opacity")
    renderer = layer.renderer3D().clone()
    for rule in renderer.rootRule().children():
        symbol = sip.cast(rule.symbol(), QgsPolygon3DSymbol)
        material = sip.cast(symbol.materialSettings(), QgsPhongMaterialSettings)
        material.setOpacity(opacity)
    renderer.setLayer(layer)
    layer.setRenderer3D(renderer)
    layer.setOpacity(opacity)
    layer.setCustomProperty("TerraWorkbench/terrainOpacity", opacity)
    layer.trigger3DUpdate()


def load_scene(record, model, group, *, opacity=.92, voxel_size=10., layer_names=None):
    from qgis.core import (
        Qgis, QgsProject, QgsVectorLayer, QgsSingleSymbolRenderer, QgsMarkerSymbol,
        QgsLineSymbol, QgsFillSymbol, QgsGraduatedSymbolRenderer, QgsRendererRange,
    )
    from qgis._3d import (
        Qgs3D, QgsPoint3DSymbol, QgsLine3DSymbol, QgsPolygon3DSymbol,
        QgsPhongMaterialSettings, QgsSimpleLineMaterialSettings, QgsRuleBased3DRenderer,
    )
    from qgis.PyQt.QtGui import QColor
    from ..ui.i18n import inversion_property_label, inversion_scene_part_label

    Qgs3D.initialize()
    layers = []
    for name, _kind in record["layers"]:
        low, high, stops = scene_ramp(record, model, section=name == "section")
        edges = np.linspace(low, high, 33)
        title = f'{inversion_scene_part_label(name)} · {inversion_property_label(record["property"])} ({record["units"]})'
        layer = QgsVectorLayer(
            record["path"] + f"|layername={name}_display",
            (layer_names or {}).get(name, title),
            "ogr",
        )
        if not layer.isValid():
            raise ValueError("Cannot load scene layer")
        root = QgsRuleBased3DRenderer.Rule(None)
        ranges = []
        contextual = name in ("mesh_box", "terrain")
        levels = sorted(layer.uniqueValues(layer.fields().indexFromName("value"))) if name == "isosurfaces" else []
        colors = (["#b6c5a0" if name == "terrain" else "#a7b6c8"] if contextual else
                  [ramp_color(v, low, high, stops).name() for v in levels] if levels else
                  [ramp_color(v, low, high, stops).name() for v in (edges[:-1]+edges[1:])/2])
        for i, color in enumerate(colors):
            if name == "voxels":
                symbol = QgsPoint3DSymbol()
                symbol.setShape(Qgis.Point3DShape.Cube)
                symbol.setShapeProperties({"size": voxel_size})
                flat = QgsMarkerSymbol.createSimple({"color": color, "size": "2"})
            elif name in ("vectors", "mesh_box"):
                symbol = QgsLine3DSymbol()
                symbol.setRenderAsSimpleLines(True)
                symbol.setWidth(1. if name == "mesh_box" else 2.)
                flat = QgsLineSymbol.createSimple({"line_color": color})
            else:
                symbol = QgsPolygon3DSymbol()
                symbol.setAddBackFaces(True)
                symbol.setAltitudeBinding(Qgis.AltitudeBinding.Vertex)
                flat = QgsFillSymbol.createSimple({"color": color, "outline_style": "no"})
            symbol.setAltitudeClamping(Qgis.AltitudeClamping.Absolute)
            if name in ("vectors", "mesh_box"):
                material = QgsSimpleLineMaterialSettings()
                material.setAmbient(QColor(color))
            else:
                material = QgsPhongMaterialSettings()
                material.setDiffuse(QColor(color))
                material.setAmbient(QColor(color) if name == "section" else QColor(color).darker(160))
                material.setDiffuse(QColor("#000000") if name == "section" else QColor(color))
                material.setSpecular(QColor("#000000") if name == "section" else QColor("#555555"))
                material.setShininess(35.)
                material.setOpacity(.48 if name == "terrain" else opacity)
            symbol.setMaterialSettings(material)
            lower = "TRUE" if i == 0 else f'"value" >= {edges[i]:.17g}'
            upper = "TRUE" if i == len(colors)-1 else f'"value" < {edges[i+1]:.17g}'
            expression = "" if contextual else f'"value" = {levels[i]:.17g}' if levels else f'{lower} AND {upper}'
            rule = QgsRuleBased3DRenderer.Rule(symbol)
            rule.setFilterExpression(expression)
            rule.setDescription(f"{levels[i]:.3g}" if levels else f"{edges[i]:.3g} – {edges[i+1]:.3g}")
            root.appendChild(rule)
            ranges.append(QgsRendererRange(float(levels[i] if levels else edges[i]),
                                           float(levels[i] if levels else edges[i+1]), flat, rule.description()))
        renderer = QgsRuleBased3DRenderer(root)
        renderer.setLayer(layer)
        layer.setRenderer3D(renderer)
        layer.setRenderer(QgsSingleSymbolRenderer(flat.clone()) if contextual else QgsGraduatedSymbolRenderer("value", ranges))
        layer.setCustomProperty("TerraWorkbench/scene3D", True)
        layer.setCustomProperty("TerraWorkbench/scenePart", name)
        layer.setCustomProperty("TerraWorkbench/verticalExaggeration", record["exaggeration"])
        layer.setCustomProperty("TerraWorkbench/zPivot", record["pivot"])
        layer.setCustomProperty("TerraWorkbench/canonicalXYZ", record["path"]+f"|layername={name}_xyz")
        layer.setCustomProperty("TerraWorkbench/units", record["units"])
        layer.setCustomProperty("TerraWorkbench/property", record["property"])
        restyle_scene_layer(layer, scene_color_state(record, model))
        if name == "terrain":
            set_terrain_opacity(layer, record.get("terrain_opacity", .45))
        QgsProject.instance().addMapLayer(layer, False)
        group.addLayer(layer)
        layer.saveNamedStyle(record["path"]+f".{name}.qml")
        layers.append(layer)
    return layers


def open_canvas(iface, model, layers, record, name):
    from qgis.core import QgsCoordinateReferenceSystem, QgsCoordinateTransform, QgsProject, QgsRectangle, QgsVector3D
    from qgis._3d import QgsCameraController, QgsDirectionalLightSettings
    from qgis.PyQt import sip
    from qgis.PyQt.QtCore import QObject, QTimer
    from qgis.PyQt.QtGui import QColor

    low, high = model.bounds
    extent = QgsRectangle(float(low[0]), float(low[1]), float(high[0]), float(high[1]))
    map_canvas = iface.mapCanvas()
    transform = QgsCoordinateTransform(QgsCoordinateReferenceSystem(model.crs),
                                       map_canvas.mapSettings().destinationCrs(), QgsProject.instance())
    map_canvas.setExtent(transform.transformBoundingBox(extent))
    map_canvas.refresh()
    canvas = iface.createNewMapCanvas3D(name)
    if canvas is None:
        raise RuntimeError("QGIS 3D canvas unavailable")
    settings = canvas.mapSettings()
    settings.setCrs(QgsCoordinateReferenceSystem(model.crs))
    settings.setTransformContext(QgsProject.instance().transformContext())
    center = model.bounds.mean(axis=0)
    settings.setOrigin(QgsVector3D(*map(float, center)))
    settings.setExtent(extent)
    settings.setTerrainRenderingEnabled(False)
    settings.setBackgroundColor(QColor("#182431"))
    key_light = QgsDirectionalLightSettings()
    key_light.setDirection(QgsVector3D(-.5, -.4, 1.))
    key_light.setIntensity(1.)
    fill_light = QgsDirectionalLightSettings()
    fill_light.setDirection(QgsVector3D(.7, .2, -.4))
    fill_light.setIntensity(.4)
    settings.setLightSources([key_light, fill_light])
    settings.setLayers(layers)
    # Native views follow the main map. Restore this scene after that host update
    # completes, using the long-lived 2D canvas signal rather than recursively
    # changing the native 3D settings inside their own layersChanged emission.
    released = False
    pin_timer = QTimer(canvas)
    pin_timer.setSingleShot(True)

    def pin_layers():
        if released or sip.isdeleted(canvas):
            return
        alive = [layer for layer in getattr(canvas, "tw_visible_layers", layers) if not sip.isdeleted(layer)
                 and QgsProject.instance().mapLayer(layer.id()) is not None]
        current = canvas.mapSettings()
        if [layer.id() for layer in current.layers()] != [layer.id() for layer in alive]:
            current.setLayers(alive)
    def schedule_pin():
        if not released:
            pin_timer.start(0)
    def disconnect_pin():
        nonlocal released
        if released:
            return
        released = True
        pin_timer.stop()
        pin_timer.deleteLater()
        try:
            map_canvas.layersChanged.disconnect(schedule_pin)
        except (TypeError, RuntimeError):
            pass
    pin_timer.timeout.connect(pin_layers)
    map_canvas.layersChanged.connect(schedule_pin)
    canvas.destroyed.connect(disconnect_pin)
    display_span = (high-low)*np.array([1., 1., record["exaggeration"]])
    distance = float(np.linalg.norm(display_span)*1.55)
    controller = canvas.cameraController()
    if not isinstance(controller, QgsCameraController):
        controller = sip.cast(sip.cast(controller, QObject), QgsCameraController)
    controller.setLookingAtPoint(QgsVector3D(0., 0., 0.), distance, 62., 32.)
    from ..ui.inversion_3d import scene_legend
    canvas.tw_layers = layers
    canvas.tw_name = name
    canvas.tw_legend = scene_legend(iface.mainWindow(), record, model, layers, canvas)
    canvas.destroyed.connect(canvas.tw_legend.deleteLater)

    def release():
        """Stop host callbacks before closing the GUI-owned native view."""
        disconnect_pin()
        if hasattr(canvas, "tw_retire_timer"):
            canvas.tw_retire_timer.stop()
        canvas.tw_legend.controls.stop()
        capture = getattr(canvas,"tw_capture",None)
        if capture is not None and not sip.isdeleted(capture[2]):
            try:
                capture[2].completed.disconnect()
            except (TypeError,RuntimeError):
                pass
        try:
            canvas.destroyed.disconnect(disconnect_pin)
        except (TypeError, RuntimeError):
            pass
        if not sip.isdeleted(canvas):
            canvas.mapSettings().setLayers([])
        if not sip.isdeleted(canvas.tw_legend):
            canvas.tw_legend.close()

    canvas.tw_release = release
    return canvas


def camera_controller(canvas):
    """Cast the host's QObject binding to its concrete public camera API."""
    from qgis._3d import QgsCameraController
    from qgis.PyQt.QtCore import QObject
    from qgis.PyQt import sip
    controller = canvas.cameraController()
    if not isinstance(controller, QgsCameraController):
        controller = sip.cast(sip.cast(controller, QObject), QgsCameraController)
    return controller


def omit_saved_inversion_views(_document):
    """Keep native inversion views session-local; reopen from the viewer.

    QgisApp's writeProject slot first registers the open canvases. The manager
    is serialized later, so removing only our entries here also covers closed
    views, without closing a live canvas or altering other QGIS views.
    """
    from qgis.core import QgsProject
    from qgis.PyQt.QtXml import QDomDocument
    manager = QgsProject.instance().viewsManager()
    document = QDomDocument()
    document.appendChild(manager.writeXml(document))
    views = document.elementsByTagName("view")
    for idx in range(views.count()):
        name = views.at(idx).toElement().attribute("name", "")
        if name.startswith("TerraWorkbench-"):
            manager.remove3DView(name)


def retire_scene_layers(canvas, layers):
    """Keep providers alive until native asynchronous loaders have settled.

    setLayers queues entity replacement. Immediate deletion can leave a queued
    Qt3D feature-source constructor with a stale vector-layer pointer.
    """
    from qgis.PyQt.QtCore import QTimer
    from qgis.PyQt import sip
    from qgis.core import QgsProject
    if not hasattr(canvas, "tw_retired_layers"):
        retired = {}
        canvas.tw_retired_layers = retired
        def destroyed():
            ids = list(retired)
            retired.clear()
            # Native scene destruction cancels/joins its loaders first.
            QTimer.singleShot(0, lambda: QgsProject.instance().removeMapLayers(ids))

        canvas.destroyed.connect(destroyed)
    for layer in layers:
        if not sip.isdeleted(layer):
            canvas.tw_retired_layers[layer.id()] = layer
            node = QgsProject.instance().layerTreeRoot().findLayer(layer.id())
            if node:
                node.setItemVisibilityChecked(False)


def moving_section_layer(model, record, axis, coordinate):
    """Create a transient display plane; canonical cell geometry is read only."""
    from qgis.core import QgsVectorLayer, QgsFeature, QgsGeometry, QgsPoint, QgsLineString, QgsPolygon, QgsField, QgsCoordinateReferenceSystem
    from qgis.PyQt.QtCore import QVariant
    from qgis._3d import QgsPolygon3DSymbol, QgsPhongMaterialSettings, QgsRuleBased3DRenderer
    from qgis.core import Qgis
    from qgis.PyQt.QtGui import QColor
    from ..terraworkbench_core.inversion_viewer import section_quads
    from ..ui.i18n import translate
    points,values,ids = section_quads(model,record["property"],axis,coordinate)
    points[:,:,2] = record["pivot"]+(points[:,:,2]-record["pivot"])*record["exaggeration"]
    layer = QgsVectorLayer("PolygonZ", translate("Moving section plane"),"memory")
    layer.setCrs(QgsCoordinateReferenceSystem(model.crs))
    provider = layer.dataProvider()
    provider.addAttributes([QgsField("value",QVariant.Double),QgsField("cell_id",QVariant.LongLong)])
    layer.updateFields()
    features = []
    for corners,value,cell in zip(points,values,ids):
        ring = QgsLineString([QgsPoint(*map(float,p)) for p in np.vstack([corners,corners[0]])])
        polygon = QgsPolygon()
        polygon.setExteriorRing(ring)
        feature = QgsFeature(layer.fields())
        feature.setGeometry(QgsGeometry(polygon))
        feature.setAttributes([float(value),int(cell)])
        features.append(feature)
    provider.addFeatures(features)
    layer.updateExtents()
    low,high,colors = scene_ramp(record,model,section=True)
    root = QgsRuleBased3DRenderer.Rule(None)
    edges = np.linspace(low,high,33)
    for i,(lo,hi) in enumerate(zip(edges[:-1],edges[1:])):
        symbol = QgsPolygon3DSymbol()
        symbol.setAddBackFaces(True)
        symbol.setAltitudeClamping(Qgis.AltitudeClamping.Absolute)
        symbol.setAltitudeBinding(Qgis.AltitudeBinding.Vertex)
        material = QgsPhongMaterialSettings()
        material.setAmbient(ramp_color((lo+hi)/2,low,high,colors))
        material.setDiffuse(QColor("#000000"))
        material.setSpecular(QColor("#000000"))
        symbol.setMaterialSettings(material)
        rule = QgsRuleBased3DRenderer.Rule(symbol)
        lower = "" if i == 0 else f'"value" >= {lo:.17g} AND '
        upper = "TRUE" if i == 31 else f'"value" < {hi:.17g}'
        rule.setFilterExpression(lower+upper)
        root.appendChild(rule)
    renderer = QgsRuleBased3DRenderer(root)
    renderer.setLayer(layer)
    layer.setRenderer3D(renderer)
    layer.setCustomProperty("TerraWorkbench/scenePart","section")
    layer.setCustomProperty("TerraWorkbench/verticalExaggeration",record["exaggeration"])
    layer.setCustomProperty("skipMemoryLayersCheck",1)
    restyle_scene_layer(layer, scene_color_state(record, model))
    return layer


def capture_scene_image(canvas,path):
    """Capture native Qt3D pixels asynchronously; no desktop or OS input."""
    from pathlib import Path
    if Path(path).exists():
        raise FileExistsError(path)
    from PyQt5.Qt3DRender import QRenderCapture,QRenderSettings,QNoDraw
    root = canvas.scene()
    while root.parent():
        root = root.parent()
    settings = root.findChildren(QRenderSettings)
    if not settings:
        from ..ui.i18n import translate
        raise RuntimeError(translate("No native render settings"))
    branch = QNoDraw(settings[0].activeFrameGraph())
    node = QRenderCapture(branch)
    reply = node.requestCapture()
    canvas.tw_capture = (branch,node,reply)
    def complete():
        image = reply.image()
        if not image.isNull():
            from qgis.PyQt.QtGui import QPainter,QColor,QPen
            painter = QPainter(image)
            painter.setPen(QColor("white"))
            controls = canvas.tw_legend.controls
            from ..ui.i18n import translate,inversion_property_label
            visible_parts = {layer.customProperty("TerraWorkbench/scenePart") for layer in canvas.mapSettings().layers()}
            section_visible = "section" in visible_parts
            model_visible = bool(visible_parts & {"voxels", "vectors", "isosurfaces"})
            painter.fillRect(8,8,300,130 if section_visible and model_visible else 72,QColor(24,36,49,220))
            painter.drawText(16,26,inversion_property_label(controls.record["property"])+" ("+controls.record["units"]+")")
            state = scene_color_state(controls.record, controls.model)
            low, high = state.limits
            from qgis.PyQt.QtGui import QLinearGradient
            gradient=QLinearGradient(16,0,270,0)
            positions = np.linspace(low, high, 256)
            for value, rgba in zip(positions, state.rgba(positions)):
                gradient.setColorAt(float((value-low)/(high-low)), QColor(*map(int, rgba[:3])))
            if model_visible or section_visible:
                painter.fillRect(16,34,254,10,gradient)
                painter.drawText(16,63,f"{format_display(low)} — {format_display(high)}")
            if section_visible:
                if model_visible:
                    painter.drawText(16,86,translate("section"))
                    painter.fillRect(16,94,254,10,gradient)
                    painter.drawText(16,124,f"{format_display(low)} — {format_display(high)}")
                else:
                    painter.drawText(190,26,translate("section"))
            distance=camera_controller(canvas).cameraPose().distanceFromCenterPoint()
            per_pixel=2*distance*np.tan(np.deg2rad(canvas.mapSettings().fieldOfView()/2))/max(image.height(),1)
            painter.setPen(QPen(QColor("white"),2))
            painter.drawLine(20,image.height()-25,120,image.height()-25)
            painter.drawText(20,image.height()-35,f"≈ {format_display(100*per_pixel)} m")
            painter.end()
            if not image.save(str(path)):
                controls.scale_label.setText(translate("Cannot save image"))
        branch.deleteLater()
    reply.completed.connect(complete)
    return reply


def native_image_action(canvas):
    """Locate this host-owned view's image export when Qt3D Python bindings are absent."""
    from qgis.PyQt.QtWidgets import QApplication,QAction
    from qgis.PyQt.QtCore import QCoreApplication
    labels = {QCoreApplication.translate(context,"Save as Image…").replace("&","").casefold()
              for context in ("Qgs3DMapCanvasWidget","Qgs3DMapCanvasDockWidget")}
    for window in QApplication.topLevelWidgets():
        if window.windowTitle() != getattr(canvas,"tw_name",None):
            continue
        for action in window.findChildren(QAction):
            text=action.text().replace("&","").casefold()
            if text in labels or text.startswith(("save as image","guardar como imagen","salvar como imagem")):
                return action
    return None
