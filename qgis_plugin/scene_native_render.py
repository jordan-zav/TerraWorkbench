"""Render a scene offscreen with the QGIS 3D engine through the print layout item.

Qgs3DUtils.captureSceneImage has no Python binding in QGIS 3.44 or 4.4. The
public QgsLayoutItem3DMap drives the same offscreen engine at any pixel size.
"""

import numpy as np

from ..ui.i18n import text
from .inversion_cartography import CONTEXT_LINES
from .inversion_scene import copy_vector_renderer


MAX_SIDE = 16384
SUPERSAMPLED_SIDE = 8192
LIT_PARTS = frozenset(("isosurfaces", "blocks", "voxels"))
_available = None


def native_available():
    """Check for a usable OpenGL context; without one the 3D engine never returns."""
    global _available
    if _available is None:
        from qgis.PyQt.QtGui import QGuiApplication, QOffscreenSurface, QOpenGLContext

        _available = False
        if QGuiApplication.platformName() not in ("offscreen", "minimal"):
            surface, context = QOffscreenSurface(), QOpenGLContext()
            surface.create()
            if surface.isValid() and context.create() and context.makeCurrent(surface):
                _available = context.format().version() >= (3, 3)
                context.doneCurrent()
            surface.destroy()
    return _available


def display_clone(layer, *, line_scale, lit, line_colors):
    """Copy a layer for the image: wider lines and materials that react to light."""
    from qgis._3d import (
        QgsLine3DSymbol, QgsPhongMaterialSettings, QgsPoint3DSymbol, QgsPolygon3DSymbol, QgsRuleBased3DRenderer,
        QgsSimpleLineMaterialSettings,
    )
    from qgis.core import Qgis
    from qgis.PyQt import sip
    from qgis.PyQt.QtGui import QColor

    if not hasattr(layer, "geometryType"):
        return layer
    renderer = copy_vector_renderer(layer)
    if renderer is None:
        return layer
    # Tiles repeat the faces that cross their edges, which darkens translucent
    # layers in bands. The image loads each layer as a single tile.
    tiling = renderer.tilingSettings()
    if hasattr(tiling, "setMaximumChunkFeatures"):
        tiling.setMaximumChunkFeatures(2_000_000_000)
    else:
        tiling.setZoomLevelsCount(1)
    renderer.setTilingSettings(tiling)
    part = layer.customProperty("TerraWorkbench/scenePart", "")
    line = layer.geometryType() == Qgis.GeometryType.Line
    light = lit and part in LIT_PARTS
    clone = layer.clone()
    symbol_type = (QgsLine3DSymbol if line else QgsPoint3DSymbol
                   if layer.geometryType() == Qgis.GeometryType.Point else QgsPolygon3DSymbol)
    symbols = ([rule.symbol() for rule in renderer.rootRule().descendants()]
               if isinstance(renderer, QgsRuleBased3DRenderer) else [renderer.symbol()])
    for symbol in symbols:
        if symbol is None:
            continue
        symbol = sip.cast(symbol, symbol_type)
        material = symbol.materialSettings()
        if line:
            symbol.setWidth(symbol.width() * line_scale)
            if part in line_colors and part in CONTEXT_LINES and material.type() == "simpleline":
                sip.cast(material, QgsSimpleLineMaterialSettings).setAmbient(QColor(line_colors[part]))
        elif light and material.type() == "phong":
            material = sip.cast(material, QgsPhongMaterialSettings)
            color = QColor(material.ambient())
            material.setAmbient(QColor.fromRgbF(*(.68 * channel for channel in color.getRgbF()[:3])))
            material.setDiffuse(QColor.fromRgbF(*(.45 * channel for channel in color.getRgbF()[:3])))
            # Highlights would turn dark colours white and hide the scale.
            material.setSpecular(QColor("#000000"))
    renderer.setLayer(clone)
    clone.setRenderer3D(renderer)
    return clone


def native_settings(source, layers, *, extent_size, distance, shadows=False, occlusion=False,
                    orthographic=False):
    """Copy the map settings; effects without Python bindings go through their XML."""
    from qgis._3d import Qgs3DMapSettings
    from qgis.core import QgsProject, QgsReadWriteContext, QgsRectangle
    from qgis.PyQt.QtXml import QDomDocument

    settings = Qgs3DMapSettings(source)
    document, context = QDomDocument(), QgsReadWriteContext()
    root = settings.writeXml(document, context)
    root.firstChildElement("camera").setAttribute("projection-type", 0 if orthographic else 1)
    shadow = root.firstChildElement("shadow-rendering")
    shadow.setAttribute("shadow-rendering-enabled", int(shadows))
    if shadows:
        shadow.setAttribute("max-shadow-rendering-distance", f"{distance + 2 * extent_size:.3f}")
        shadow.setAttribute("shadow-map-resolution", 4096)
        light = root.firstChildElement("lights").firstChildElement()
        shadow.setAttribute("light-source", light.attribute("id"))
    ambient = root.firstChildElement("screen-space-ambient-occlusion")
    ambient.setAttribute("enabled", int(occlusion))
    ambient.setAttribute("radius", f"{.04 * extent_size:.3f}")
    ambient.setAttribute("intensity", "0.8")
    settings.readXml(root, context)
    settings.setTransformContext(QgsProject.instance().transformContext())
    settings.setLayers(layers)
    # Geometry outside the extent is not loaded, and the north arrow lies outside
    # the model. setExtent moves the origin and the XML rounds it, so the origin
    # of the view is restored last.
    extent = QgsRectangle(source.extent())
    for layer in layers:
        if layer.crs() == source.crs() and not layer.extent().isEmpty():
            extent.combineExtentWith(layer.extent())
    extent.grow(.02 * max(extent.width(), extent.height()))
    settings.setExtent(extent)
    settings.setOrigin(source.origin())
    return settings


def layout_image(settings, pose, width, height):
    from qgis._3d import QgsLayoutItem3DMap
    from qgis.core import Qgis, QgsLayout, QgsLayoutExporter, QgsLayoutPoint, QgsLayoutSize, QgsProject
    from qgis.PyQt.QtCore import QSize

    dpi = 254.
    unit = Qgis.LayoutUnit.Millimeters
    layout = QgsLayout(QgsProject.instance())
    layout.initializeDefaults()
    size = QgsLayoutSize(width / 10, height / 10, unit)
    layout.pageCollection().page(0).setPageSize(size)
    item = QgsLayoutItem3DMap.create(layout)
    item.setMapSettings(settings)
    item.setCameraPose(pose)
    # The item paints its own background and replaces the one in the settings.
    item.setBackgroundEnabled(True)
    item.setBackgroundColor(settings.backgroundColor())
    layout.addLayoutItem(item)
    item.attemptMove(QgsLayoutPoint(0, 0, unit))
    item.attemptResize(size)
    image = QgsLayoutExporter(layout).renderPageToImage(0, QSize(width, height), dpi)
    if image.isNull() or image.width() != width or image.height() != height:
        raise RuntimeError("QGIS did not return the 3D image")
    return image


def pixels(image):
    """Return RGB as floats, whichever format QGIS chose."""
    from qgis.PyQt.QtGui import QImage

    image = image.convertToFormat(QImage.Format.Format_RGBA8888)
    data = image.constBits()
    data.setsize(image.sizeInBytes())
    return np.frombuffer(data, np.uint8).reshape(image.height(), image.bytesPerLine() // 4, 4)[:, :image.width(), :3].copy()


def coverage(black, white):
    """Recover alpha from the same scene over black and over white."""
    difference = white.astype(np.int16) - black
    return np.clip(255 - difference.min(axis=2), 0, 255).astype(np.uint8)


def scene_settings(model, origin, fov):
    """Build engine settings for a script that has no open 3D view."""
    from qgis._3d import Qgs3DMapSettings
    from qgis.core import QgsCoordinateReferenceSystem, QgsProject, QgsRectangle

    from .inversion_scene import DEFAULT_SCENE_LIGHT, set_scene_light

    low, high = model.bounds
    settings = Qgs3DMapSettings()
    settings.setCrs(QgsCoordinateReferenceSystem(model.crs))
    settings.setTransformContext(QgsProject.instance().transformContext())
    settings.setExtent(QgsRectangle(*map(float, (*low[:2], *high[:2]))))
    settings.setOrigin(origin)
    settings.setTerrainRenderingEnabled(False)
    settings.setFieldOfView(fov)
    set_scene_light(settings, DEFAULT_SCENE_LIGHT)
    return settings


def centered_pose(pose, origin, map_target):
    """Express an absolute camera target in the engine's local coordinates."""
    from qgis._3d import QgsCameraPose
    from qgis.core import QgsVector3D

    if map_target is None:
        return pose
    result = QgsCameraPose(pose)
    result.setCenterPoint(QgsVector3D(map_target.x() - origin.x(), map_target.y() - origin.y(),
                                      map_target.z() - origin.z()))
    return result


def render_native(source, layers, pose, width, height, *, extent_size, line_scale=1.,
                  shading=True, shadows=False, occlusion=False, line_colors=None,
                  orthographic=False):
    """Return the scene with a transparent background, ready to draw over any colour."""
    from qgis._3d import Qgs3D
    from qgis.PyQt.QtCore import Qt
    from qgis.PyQt.QtGui import QColor, QImage

    if max(width, height) > MAX_SIDE:
        raise ValueError(text("The 3D engine supports up to {n} pixels per side.",
                              "El motor 3D admite hasta {n} píxeles por lado.",
                              "O motor 3D aceita até {n} pixels por lado.").format(n=MAX_SIDE))
    Qgs3D.initialize()
    factor = 2 if 2 * max(width, height) <= SUPERSAMPLED_SIDE else 1
    copies = [display_clone(layer, line_scale=line_scale * factor, lit=shading, line_colors=line_colors or {})
              for layer in layers]

    def draw(color, *, effect=False):
        settings = native_settings(source, copies, extent_size=extent_size, shadows=shadows and shading,
                                   distance=pose.distanceFromCenterPoint(), occlusion=effect,
                                   orthographic=orthographic)
        settings.setBackgroundColor(QColor(color))
        return pixels(layout_image(settings, pose, width * factor, height * factor))

    # The engine writes opaque pixels, QGIS 4 changes the tone of the background
    # and ambient occlusion tints it. Black and white stay exact, and both
    # together give the coverage of each pixel.
    black = draw("#000000")
    alpha = coverage(black, draw("#ffffff"))
    color = draw("#000000", effect=True) if occlusion else black
    rgba = np.dstack((np.minimum(color, alpha[..., None]), alpha))
    image = QImage(rgba.tobytes(), rgba.shape[1], rgba.shape[0], 4 * rgba.shape[1],
                   QImage.Format.Format_RGBA8888_Premultiplied).copy()
    if factor > 1:
        image = image.scaled(width, height, Qt.AspectRatioMode.IgnoreAspectRatio,
                             Qt.TransformationMode.SmoothTransformation)
    return image
