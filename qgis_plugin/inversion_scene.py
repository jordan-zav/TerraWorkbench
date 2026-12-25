"""Persist scene geometry off-thread; style/open native QGIS 3D on the GUI thread."""

from pathlib import Path
import json

import numpy as np

from .qgis_compat import FIELD_TYPE_DOUBLE
from ..terraworkbench_core.inversion_scene import checkpoint
from .inversion_cartography import CONTEXT_LINES, scene_palette
from ..terraworkbench_core.inversion_viewer import ColorState, default_color_limits, format_display


def build_display_record(model, key, kind, levels, path, *, context=(), terrain=None, drape=None,
                         vertical_axis="elevation", exaggeration=1., pivot=None, section_z=None,
                         controls, cancel=None):
    from ..terraworkbench_core.inversion_scene import build_scene
    from ..terraworkbench_core.scene_levels import default_levels
    from .inversion_cartography import cage_label_lines

    sampling = {name: value for name, value in controls.items() if name != "voxel_size"}
    scene = build_scene(model, key, kind, levels, vertical_axis=vertical_axis, drape=drape,
                        terrain_override=terrain, cancel=cancel, **sampling)
    scene["context"] = context
    record = write_scene(scene, model, path, exaggeration=exaggeration, pivot=pivot,
                         label_lines=cage_label_lines(model.bounds, vertical_axis), cancel=cancel)
    record.update(section_z=section_z, controls=controls, display_thresholds=list(levels),
                  export_surfaces=scene["surfaces"])
    if kind != "surfaces":
        record["selection_threshold"] = min(levels)
    if kind in ("blocks", "voxels") and len(set(levels)) > 1:
        record["levels"] = {kind: default_levels(levels)}
    return record


def write_scene(scene, model, path, *, exaggeration=1., pivot=None, section_z=None, section_limits=None, label_lines=(), cancel=None):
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
    pivot = float(model.bounds[:, 2].mean()) if pivot is None else float(pivot)
    lift = .0005 * min(np.ptp(model.bounds, axis=0)[:2])

    def layer(name, kind, records, attributes=None):
        records = list(records)
        if not records:
            return
        for display in (False, True):
            target = name + ("_display" if display else "_xyz")
            output = db.CreateLayer(target, srs, kind)
            output.CreateField(ogr.FieldDefn("value", ogr.OFTReal))
            output.CreateField(ogr.FieldDefn("cell_id", ogr.OFTInteger64))
            if attributes is not None:
                output.CreateField(ogr.FieldDefn("source_attributes", ogr.OFTString))
            output.StartTransaction()
            for index, (points, value, cell_id) in enumerate(records):
                if index % 256 == 0:
                    checkpoint(cancel)
                points = np.array(points, dtype=float, copy=True)
                if display:
                    if name in ("drape", "drape_contours"):
                        points[:, 2] += lift * (2 if name == "drape_contours" else 1)
                    else:
                        points[:, 2] += scene.get("context_lifts", {}).get(name, 0.)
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
                if np.isfinite(value):
                    feature.SetField("value", float(value))
                feature.SetField("cell_id", int(cell_id))
                if attributes is not None:
                    feature.SetField("source_attributes", json.dumps(attributes[cell_id], ensure_ascii=False))
                if output.CreateFeature(feature) != 0:
                    raise OSError("Cannot write scene geometry")
            output.CommitTransaction()
        names.append((name, kind))

    vector_contexts = {f"context_{i}": item for i, item in enumerate(scene.get("context", ()))}
    try:
        for name, item in vector_contexts.items():
            kind = {"point": ogr.wkbPoint25D, "line": ogr.wkbLineString25D,
                    "polygon": ogr.wkbPolygon25D}[item.geometry]
            layer(name, kind, item.records, item.attributes)
        layer("isosurfaces", ogr.wkbPolygon25D,
              ((s.vertices[f], s.level, -1) for s in scene["surfaces"] for f in s.faces))
        layer("blocks", ogr.wkbPolygon25D,
              ((face, value, cell_id) for faces, value, cell_id in scene.get("blocks", ()) for face in faces))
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
        layer("mesh_ticks", ogr.wkbLineString25D,
              ((mark, float(value), axis) for axis, graduation in enumerate(scene.get("graduations", ()))
               for mark, value in zip(graduation.marks, graduation.values)))
        layer("north_arrow", ogr.wkbLineString25D, ((p, 0., -1) for p in scene.get("north", ())))
        layer("cage_labels", ogr.wkbLineString25D, ((p, 0., -1) for p in label_lines))
        terrain = scene["terrain"]
        if terrain is not None:
            layer("terrain", ogr.wkbPolygon25D, ((terrain.vertices[f], 0., -1) for f in terrain.faces))
        drape = scene.get("drape")
        if drape is not None:
            layer("drape", ogr.wkbPolygon25D,
                  ((drape.vertices[f], drape.values[f].mean(), -1) for f in drape.faces))
            layer("drape_contours", ogr.wkbLineString25D,
                  ((segment, level, -1) for level, segments in drape.contours for segment in segments))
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
    drape_state = None
    if drape is not None:
        limits = default_color_limits("drape", drape.values)
        colors = ("#2c4c72", "#79a8bb", "#f0e4ca", "#bf8663", "#874838")
        drape_state = ColorState("drape", limits, "custom", opacity=.72,
                                 stops=tuple(zip(np.linspace(*limits, len(colors)), colors)))
    return {"path": str(path), "layers": names, "exaggeration": exaggeration, "pivot": pivot,
            "context": {name: (item.title, item.field, item.geometry, item.state)
                        for name, item in vector_contexts.items()},
            "context_categories": {name: item.category for name, item in vector_contexts.items()},
            "property": scene["property"], "units": scene["units"].replace("g/cm3", "g/cm³"),
            "vertical_axis": scene.get("vertical_axis", "elevation"),
            "drape_name": drape.name if drape is not None else None,
            "drape_units": drape.units if drape is not None else None,
            "drape_state": drape_state,
            "drape_lift": float(lift) if drape is not None else 0.,
            "section_limits": section_limits,
            "section_z": section_z,
            "sampling": next((scene[k]["sampling"] for k in ("voxels", "vectors") if scene[k] is not None), None)}


def scene_ramp(record, model, *, section=False):
    """All scene parts use the same transfer function as the model viewer."""
    state = scene_color_state(record, model)
    return (*state.limits, state.colors)


def scene_color_state(record, model):
    return record.get("color_state") or ColorState.from_values(record["property"], model.properties[record["property"]])


def copy_vector_renderer(layer):
    """Copy native symbols using the concrete SIP class after QGZ loading."""
    from qgis._3d import QgsRuleBased3DRenderer, QgsVectorLayer3DRenderer
    from qgis.PyQt import sip

    renderer = layer.renderer3D()
    if renderer is None:
        return None
    if renderer.type() == "rulebased":
        renderer = sip.cast(renderer, QgsRuleBased3DRenderer)
        result = QgsRuleBased3DRenderer(renderer.rootRule().clone())
    elif renderer.type() == "vector":
        renderer = sip.cast(renderer, QgsVectorLayer3DRenderer)
        result = QgsVectorLayer3DRenderer(renderer.symbol().clone())
    else:
        return None
    result.setTilingSettings(renderer.tilingSettings())
    return result


def restyle_scene_layer(layer, state):
    """Restyle existing native symbols; geometry, camera and selection stay put."""
    from qgis._3d import QgsPoint3DSymbol, QgsPolygon3DSymbol, QgsLine3DSymbol, QgsPhongMaterialSettings, QgsSimpleLineMaterialSettings, QgsRuleBased3DRenderer
    from qgis.PyQt import sip
    from qgis.PyQt.QtGui import QColor
    part = layer.customProperty("TerraWorkbench/scenePart")
    if part in CONTEXT_LINES or part in ("terrain", "drape") or part.startswith("context_"):
        return
    renderer = copy_vector_renderer(layer)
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
    renderer = copy_vector_renderer(layer)
    for rule in renderer.rootRule().children():
        symbol = sip.cast(rule.symbol(), QgsPolygon3DSymbol)
        material = sip.cast(symbol.materialSettings(), QgsPhongMaterialSettings)
        material.setOpacity(opacity)
    renderer.setLayer(layer)
    layer.setRenderer3D(renderer)
    layer.setOpacity(opacity)
    layer.setCustomProperty("TerraWorkbench/terrainOpacity", opacity)
    layer.trigger3DUpdate()


def set_scene_layer_opacity(layer, opacity):
    """Change a scene element's native rule materials without changing its ramp."""
    from qgis._3d import (
        QgsLine3DSymbol, QgsPhongMaterialSettings, QgsPoint3DSymbol, QgsPolygon3DSymbol,
        QgsRuleBased3DRenderer, QgsSimpleLineMaterialSettings, QgsVectorLayer3DRenderer,
    )
    from qgis.core import QgsWkbTypes
    from qgis.PyQt import sip

    def rule_symbols(rule):
        symbol = rule.symbol()
        if symbol is not None:
            yield symbol
        for child in rule.children():
            yield from rule_symbols(child)

    renderer = copy_vector_renderer(layer)
    if renderer is None:
        layer.setOpacity(opacity)
        return
    if isinstance(renderer, QgsRuleBased3DRenderer):
        symbols = rule_symbols(renderer.rootRule())
    elif isinstance(renderer, QgsVectorLayer3DRenderer):
        symbols = (renderer.symbol(),)
    else:
        layer.setOpacity(opacity)
        return
    symbol_type = {
        QgsWkbTypes.GeometryType.LineGeometry: QgsLine3DSymbol,
        QgsWkbTypes.GeometryType.PointGeometry: QgsPoint3DSymbol,
        QgsWkbTypes.GeometryType.PolygonGeometry: QgsPolygon3DSymbol,
    }[layer.geometryType()]
    for symbol in symbols:
        if symbol is None:
            continue
        material = sip.cast(symbol, symbol_type).materialSettings()
        if material is None:
            continue
        if material.type() == "simpleline":
            material = sip.cast(material, QgsSimpleLineMaterialSettings)
            color = material.ambient()
            color.setAlphaF(opacity)
            material.setAmbient(color)
        elif material.type() == "phong":
            sip.cast(material, QgsPhongMaterialSettings).setOpacity(opacity)
    renderer.setLayer(layer)
    layer.setRenderer3D(renderer)
    layer.setOpacity(opacity)
    layer.trigger3DUpdate()


def load_scene(record, model, group, *, opacity=.92, voxel_size=10., layer_names=None):
    """Load the display layers; group None keeps them out of the project."""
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
    palette = scene_palette(record.get("theme", "dark"))
    for name, _kind in record["layers"]:
        context = record.get("context", {}).get(name)
        state = context[3] if context else record["drape_state"] if name == "drape" else scene_color_state(record, model)
        low, high = state.limits
        edges = np.linspace(low, high, 33)
        title = inversion_scene_part_label(name)
        if context:
            title = " · ".join(filter(None, context[:2]))
        elif name in ("drape", "drape_contours"):
            title += f' · {record["drape_name"]} ({record["drape_units"]})'
        elif name not in CONTEXT_LINES and name != "terrain":
            title += f' · {inversion_property_label(record["property"])} ({record["units"]})'
        layer = QgsVectorLayer(
            record["path"] + f"|layername={name}_display",
            (layer_names or {}).get(name, title),
            "ogr",
        )
        if not layer.isValid():
            raise ValueError("Cannot load scene layer")
        root = QgsRuleBased3DRenderer.Rule(None)
        ranges = []
        contextual = name in CONTEXT_LINES or name == "terrain"
        exact_colors = record.get("map_palette", {}) if context else {}
        levels = (sorted(layer.uniqueValues(layer.fields().indexFromName("value")))
                  if name == "isosurfaces" or exact_colors else [])
        is_point = name == "voxels" or bool(context and context[2] == "point")
        is_line = name in CONTEXT_LINES or name == "vectors" or bool(context and context[2] == "line")
        colors = ([palette[name]] if contextual else
                  [QColor(*map(int, state.rgba(v)[:3])).name()
                   for v in (levels if levels else (edges[:-1] + edges[1:]) / 2)])
        for i, color in enumerate(colors):
            if exact_colors:
                color = exact_colors[str(int(levels[i]))]
            if is_point:
                symbol = QgsPoint3DSymbol()
                symbol.setShape(Qgis.Point3DShape.Cube)
                symbol.setShapeProperties({"size": voxel_size})
                flat = QgsMarkerSymbol.createSimple({"color": color, "size": "2"})
            elif is_line:
                symbol = QgsLine3DSymbol()
                symbol.setRenderAsSimpleLines(True)
                symbol.setWidth(3. if context else 2. if name in ("vectors", "north_arrow") else 1.)
                flat = QgsLineSymbol.createSimple({"line_color": color})
            else:
                symbol = QgsPolygon3DSymbol()
                symbol.setAddBackFaces(True)
                symbol.setAltitudeBinding(Qgis.AltitudeBinding.Vertex)
                flat = QgsFillSymbol.createSimple({"color": color, "outline_style": "no"})
            symbol.setAltitudeClamping(Qgis.AltitudeClamping.Absolute)
            if is_line:
                material = QgsSimpleLineMaterialSettings()
                material.setAmbient(QColor(color))
            else:
                material = QgsPhongMaterialSettings()
                material.setDiffuse(QColor(color))
                unlit = name in ("section", "drape") or record.get("import_kind") == "planar_map"
                material.setAmbient(QColor(color) if unlit else QColor(color).darker(160))
                material.setDiffuse(QColor("#000000") if unlit else QColor(color))
                material.setSpecular(QColor("#000000") if unlit else QColor("#555555"))
                material.setShininess(35.)
                material.setOpacity(.48 if name == "terrain" else state.opacity if name == "drape" or context else opacity)
            symbol.setMaterialSettings(material)
            lower = "TRUE" if levels or i == 0 else f'"value" >= {edges[i]:.17g}'
            upper = "TRUE" if levels or i == len(colors)-1 else f'"value" < {edges[i+1]:.17g}'
            expression = "" if contextual else f'"value" = {levels[i]:.17g}' if levels else f'{lower} AND {upper}'
            if context and i == 0:
                expression = f'({expression}) OR "value" IS NULL'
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
        layer.setCustomProperty("TerraWorkbench/units", "" if context else record["drape_units"] if name == "drape" else record["units"])
        layer.setCustomProperty("TerraWorkbench/property", context[1] if context else record["drape_name"] if name == "drape" else record["property"])
        restyle_scene_layer(layer, scene_color_state(record, model))
        if name == "terrain":
            set_terrain_opacity(layer, record.get("terrain_opacity", .45))
        if group is not None:
            QgsProject.instance().addMapLayer(layer, False)
            group.addLayer(layer)
        layer.saveNamedStyle(record["path"]+f".{name}.qml")
        layers.append(layer)
    return layers


def open_canvas(iface, model, layers, record, name, *, legend_factory=None, zoom_map=True,
                scene_session=None, safe=False):
    from qgis.core import QgsCoordinateReferenceSystem, QgsCoordinateTransform, QgsProject, QgsRectangle, QgsVector3D
    from qgis._3d import Qgs3D, QgsCameraController
    from qgis.PyQt import sip
    from qgis.PyQt.QtCore import QObject, QTimer
    from qgis.PyQt.QtGui import QColor

    low, high = model.bounds
    extent = QgsRectangle(float(low[0]), float(low[1]), float(high[0]), float(high[1]))
    map_canvas = iface.mapCanvas()
    if zoom_map:
        transform = QgsCoordinateTransform(QgsCoordinateReferenceSystem(model.crs),
                                           map_canvas.mapSettings().destinationCrs(), QgsProject.instance())
        map_canvas.setExtent(transform.transformBoundingBox(extent))
        map_canvas.refresh()
    Qgs3D.initialize()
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
    settings.setMapTileResolution(128 if safe else 256)
    for getter, setter, switch in (("shadowSettings", "setShadowSettings", "setRenderShadows"),
                                   ("ambientOcclusionSettings", "setAmbientOcclusionSettings", "setEnabled")):
        if hasattr(settings, getter):
            effect = getattr(settings, getter)()
            if hasattr(effect, switch):
                getattr(effect, switch)(False)
                getattr(settings, setter)(effect)
    if hasattr(settings, "setEyeDomeLightingEnabled"):
        settings.setEyeDomeLightingEnabled(False)
    settings.setBackgroundColor(QColor(scene_palette(record.get("theme", "dark"))["background"]))
    set_scene_light(settings, DEFAULT_SCENE_LIGHT)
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
                 and (layer.customProperty("TerraWorkbench/transientFrame")
                      or layer.customProperty("TerraWorkbench/transientDisplay")
                      or QgsProject.instance().mapLayer(layer.id()) is not None)]
        current = canvas.mapSettings()
        if [layer.id() for layer in current.layers()] != [layer.id() for layer in alive]:
            current.setLayers(alive)
    def schedule_pin():
        if not released:
            queue = getattr(canvas.tw_legend, "render_queue", None) if hasattr(canvas, "tw_legend") else None
            if queue is None:
                pin_timer.start(0)
            elif not canvas.tw_legend.closing:
                queue.submit("project layer synchronization", pin_layers)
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
    canvas.tw_scene_session = scene_session
    canvas.tw_safe_mode = safe
    if legend_factory is None:
        legend_factory = scene_legend
    canvas.tw_legend = legend_factory(iface.mainWindow(), record, model, layers, canvas)
    canvas.destroyed.connect(canvas.tw_legend.deleteLater)

    def release():
        """Stop host callbacks before closing the GUI-owned native view."""
        disconnect_pin()
        if hasattr(canvas, "tw_retire_timer"):
            canvas.tw_retire_timer.stop()
        if legend_factory is scene_legend:
            canvas.tw_legend.controls.stop()
        else:
            canvas.tw_legend.stop()
        try:
            canvas.destroyed.disconnect(disconnect_pin)
        except (TypeError, RuntimeError):
            pass
        if not sip.isdeleted(canvas) and canvas.mapSettings().layers():
            canvas.mapSettings().setLayers([])
        if not sip.isdeleted(canvas.tw_legend):
            canvas.tw_legend.close()

    canvas.tw_release = release
    return canvas


DEFAULT_SCENE_LIGHT = (315., 45., 1.)


def set_scene_light(settings, light):
    """Convert the incoming light from map azimuth/elevation to scene axes (Z up)."""
    from qgis._3d import QgsDirectionalLightSettings
    from qgis.core import QgsVector3D

    azimuth, elevation = np.deg2rad(light[:2])
    horizontal = np.cos(elevation)
    key = QgsDirectionalLightSettings()
    key.setDirection(QgsVector3D(-float(np.sin(azimuth) * horizontal), -float(np.cos(azimuth) * horizontal),
                                 -float(np.sin(elevation))))
    key.setIntensity(light[2])
    fill = QgsDirectionalLightSettings()
    fill.setDirection(QgsVector3D(.7, .2, -.4))
    fill.setIntensity(.4)
    settings.setLightSources([key, fill])


def camera_controller(canvas):
    """Cast the host's QObject binding to its concrete public camera API."""
    from qgis._3d import QgsCameraController
    from qgis.PyQt.QtCore import QObject
    from qgis.PyQt import sip
    controller = canvas.cameraController()
    if not isinstance(controller, QgsCameraController):
        controller = sip.cast(sip.cast(controller, QObject), QgsCameraController)
    return controller


def omit_saved_inversion_views(document):
    """Keep native inversion views session-local; reopen from the viewer.

    QgisApp's writeProject slot first registers the open canvases. The manager
    is serialized later, so removing only our entries here also covers closed
    views, without closing a live canvas or altering other QGIS views.
    """
    from qgis.core import QgsProject
    from .integrated_scene_project import detach_native_views

    project = QgsProject.instance()
    manager = project.viewsManager()
    for view in detach_native_views(project, document):
        name = view.attribute("name")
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
    queue = getattr(canvas.tw_legend, "render_queue", None)
    if queue is not None and canvas.tw_retired_layers:
        def reclaim():
            live = {layer.id() for layer in canvas.mapSettings().layers()}
            retired = canvas.tw_retired_layers
            ids = [layer_id for layer_id in retired if layer_id not in live]
            for layer_id in ids:
                retired.pop(layer_id)
            if ids:
                QgsProject.instance().removeMapLayers(ids)

        queue.submit("release replaced layers", reclaim)


def section_layer(model, record, name):
    """Create a reusable PolygonZ layer for a plane or curtain."""
    from qgis.core import QgsVectorLayer, QgsField, QgsCoordinateReferenceSystem
    from qgis._3d import QgsPolygon3DSymbol, QgsPhongMaterialSettings, QgsRuleBased3DRenderer
    from qgis.core import Qgis
    from qgis.PyQt.QtGui import QColor
    layer = QgsVectorLayer("PolygonZ", name, "memory")
    layer.setCrs(QgsCoordinateReferenceSystem(model.crs))
    provider = layer.dataProvider()
    provider.addAttributes([QgsField("value", FIELD_TYPE_DOUBLE)])
    layer.updateFields()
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
    layer.setCustomProperty("TerraWorkbench/zPivot", record["pivot"])
    layer.setCustomProperty("skipMemoryLayersCheck",1)
    restyle_scene_layer(layer, scene_color_state(record, model))
    return layer


def set_section_tiles(layer, section, record):
    from qgis.core import QgsFeature
    from ..terraworkbench_core.inversion_sections import display_elevation

    points, values = section.tiles()
    points[:, :, 2] = display_elevation(points[:, :, 2], record["pivot"], record["exaggeration"])
    features = []
    for corners, value in zip(points, values):
        feature = QgsFeature(layer.fields())
        feature.setGeometry(_cut_geometry(corners, "section"))
        feature.setAttributes([float(value)])
        features.append(feature)
    _replace_display_features(layer, features)
    layer.setCustomProperty("TerraWorkbench/verticalExaggeration", record["exaggeration"])
    layer.setCustomProperty("TerraWorkbench/zPivot", record["pivot"])


def _cut_geometry(points, part):
    from qgis.core import QgsGeometry, QgsLineString, QgsPoint, QgsPolygon

    vertices = [QgsPoint(*map(float, point)) for point in points]
    if part == "voxels":
        return QgsGeometry(vertices[0])
    if part == "vectors":
        return QgsGeometry(QgsLineString(vertices))
    polygon = QgsPolygon()
    polygon.setExteriorRing(QgsLineString(vertices + [vertices[0]]))
    return QgsGeometry(polygon)


def _replace_display_features(layer, features):
    provider = layer.dataProvider()
    from ..ui.i18n import translate

    if not provider.truncate() or (features and not provider.addFeatures(features)[0]):
        raise RuntimeError(translate("Cannot update display geometry"))
    layer.updateExtents(True)
    layer.trigger3DUpdate()


def clipped_scene_layer(source, layer, cuts):
    """Update a transient copy of a model layer. Clip faces and arrow segments."""
    from qgis.core import QgsFeature, QgsVectorLayer
    from ..terraworkbench_core.inversion_sections import clip_face

    part = source.customProperty("TerraWorkbench/scenePart")
    polygon = part in ("isosurfaces", "blocks")
    if layer is None:
        geometry_type = {"isosurfaces": "PolygonZ", "blocks": "PolygonZ", "voxels": "PointZ", "vectors": "LineStringZ"}[part]
        layer = QgsVectorLayer(geometry_type, source.name(), "memory")
        layer.setCrs(source.crs())
        layer.setCustomProperty("TerraWorkbench/scenePart", part)
        layer.setCustomProperty("skipMemoryLayersCheck", 1)
        for key in ("TerraWorkbench/zPivot", "TerraWorkbench/verticalExaggeration"):
            layer.setCustomProperty(key, source.customProperty(key))
        layer.dataProvider().addAttributes(list(source.fields()))
        layer.updateFields()
    features = []
    for original in source.getFeatures():
        points = np.array([(p.x(), p.y(), p.z()) for p in original.geometry().vertices()])
        if polygon:
            points = points[:-1]
        for axis, coordinate, side in cuts:
            if not len(points):
                break
            points = clip_face(points, axis, coordinate, side, closed=polygon)
        if len(points):
            feature = QgsFeature(layer.fields())
            feature.setAttributes(original.attributes())
            feature.setGeometry(_cut_geometry(points, part))
            features.append(feature)
    sync_clip_style(source, layer)
    _replace_display_features(layer, features)
    return layer


def sync_clip_style(source, layer):
    renderer = copy_vector_renderer(source)
    if renderer is None:
        raise ValueError("Missing vector 3D renderer")
    renderer.setLayer(layer)
    layer.setRenderer3D(renderer)
    opacity = source.customProperty("TerraWorkbench/integratedOpacity")
    if opacity is not None:
        layer.setCustomProperty("TerraWorkbench/integratedOpacity", opacity)
    style = source.customProperty("TerraWorkbench/elementStyle")
    if style is not None:
        layer.setCustomProperty("TerraWorkbench/elementStyle", style)
        if style.get("labels") and source.labeling() is not None:
            layer.setLabeling(source.labeling().clone())
            layer.setLabelsEnabled(source.labelsEnabled())
    layer.trigger3DUpdate()


def moving_section_layer(model, record, axis, coordinate):
    """Create an interpolated transient plane for callers outside the controls."""
    from ..terraworkbench_core.inversion_sections import PLANES, volume_section
    from ..ui.i18n import translate

    section = volume_section(model, record["property"], PLANES[axis], coordinate)
    layer = section_layer(model, record, translate("Moving section plane"))
    set_section_tiles(layer, section, record)
    return layer


def capture_scene_image(canvas, path, *, title=None, size=None, view=None, **image_options):
    """Export the visible scene with the active QGIS camera, lights and materials."""
    from .inversion_scene_image import export_scene_image

    args, options = scene_image_parameters(canvas, view)
    return export_scene_image(path, *args, size=size, title=title, settings=canvas.mapSettings(),
                              **options, **image_options)


def scene_image_parameters(canvas, view=None):
    """Share the camera and displayed layers between preview, PNG and picking."""
    from qgis.core import QgsReadWriteContext, QgsVector3D
    from qgis.PyQt.QtXml import QDomDocument

    controls = canvas.tw_legend.controls
    settings = canvas.mapSettings()
    # QGIS 3.44 exposes the camera lens type through settings XML.
    document = QDomDocument()
    camera = settings.writeXml(document, QgsReadWriteContext()).firstChildElement("camera")
    orthographic = camera.attribute("projection-type") == "0"
    scene = getattr(controls, "scene", None)
    entries = scene.image_entries() if scene is not None else None
    controller = camera_controller(canvas)
    pose = controller.cameraPose()
    target = controller.lookingAtMapPoint() if scene is not None else None
    if view is not None:
        from qgis._3d import QgsCameraPose

        center, distance, pitch, heading = view
        pose = QgsCameraPose()
        pose.setDistanceFromCenterPoint(distance)
        pose.setPitchAngle(pitch)
        pose.setHeadingAngle(heading)
        target = QgsVector3D(*center)
    return (controls.record, controls.model, settings.layers(), pose, settings.origin(), settings.fieldOfView()), {
        "orthographic": orthographic, "entries": entries, "map_target": target,
    }
