"""Generate 3D scene images from a script, without opening the scene window.

Run it from the QGIS Python console or from a script that has already created a
QgsApplication with graphics. The images use the QGIS 3D engine when OpenGL is
available and the 2D drawing otherwise. The model file and the drillhole layer
are only read.

    from TerraWorkbench.qgis_plugin.scene_script import comparison_image, scene_image

    scene_image("scene.png", "inversion_model.npz", representation="blocks",
                thresholds=[{"threshold": 0.05, "opacity": 0.25},
                            {"threshold": 0.12, "color": "#d7263d"}],
                drillholes=holes, hole_radius=8, hole_field="cu_pct", hole_label="hole_id",
                depth_threshold=0.12, size=(16, 10.5), dpi=300)

    comparison_image("thresholds.png", "inversion_model.npz", thresholds=[0.05, 0.08, 0.12])
"""

from pathlib import Path

import numpy as np

from ..terraworkbench_core.inversion_viewer import (
    ColorState, InversionModel, default_thresholds, load_inversion_result,
)
from ..terraworkbench_core.scene_levels import normalize_levels
from ..ui.i18n import text

REPRESENTATIONS = {"surfaces": "isosurfaces", "blocks": "blocks", "voxels": "voxels", "vectors": "vectors"}
FACE_LIMIT = 200_000


def read_model(model, manifest=None):
    return model if isinstance(model, InversionModel) else load_inversion_result(model, manifest)


def pixel_size(size, unit, dpi):
    factor = {"cm": dpi / 2.54, "in": dpi, "px": 1.}.get(unit)
    if factor is None:
        raise ValueError(f"Unknown unit: {unit}")
    return tuple(round(value * factor) for value in size)


class ScriptScene:
    """Scene elements kept outside the project while an image is drawn."""

    def __init__(self, folder, *, theme="light", exaggeration=1., clip_box=None):
        self.folder, self.theme, self.exaggeration = Path(folder), theme, float(exaggeration)
        self.clip_box = None if clip_box is None else np.asarray(clip_box, dtype=float)
        self.entries, self.sources, self.count = [], {}, 0

    def path(self):
        self.count += 1
        return self.folder / f"scene-{self.count}.gpkg"

    def clip(self, layer, record):
        from .scene_clip_box import display_copy

        if self.clip_box is None:
            return layer
        bounds = self.clip_box.copy()
        bounds[:, 2] = record["pivot"] + (bounds[:, 2] - record["pivot"]) * record["exaggeration"]
        return display_copy(layer, bounds)

    def add_model(self, model, *, property=None, representation="surfaces", thresholds=None, limits=None, ramp=None,
                  opacity=1., contexts=(), terrain=None, controls=None):
        from .inversion_cartography import CAGE_PARTS
        from .inversion_scene import build_display_record, load_scene
        from .scene_levels import level_layer, set_level_settings

        if representation not in REPRESENTATIONS:
            raise ValueError(f"Unknown representation: {representation}")
        property = "amplitude" if representation == "vectors" else property or next(iter(model.properties))
        if property not in model.properties:
            raise ValueError(f"Unknown model property: {property}")
        values = model.properties[property]
        if thresholds is None:
            thresholds = default_thresholds(values, property, surfaces=representation == "surfaces")
        levels = normalize_levels(thresholds)
        styled = len(levels) > 1 or any(hasattr(level, "keys") for level in thresholds)
        controls = {"voxel_size": float(model.widths.min() * .65), "limit": 20_000} | (controls or {})
        record = build_display_record(
            model, property, representation, [level["threshold"] for level in levels], self.path(), context=contexts,
            terrain=terrain or None, exaggeration=self.exaggeration, pivot=self.entries[0][0]["pivot"] if self.entries else None,
            controls=controls)
        state = ColorState.from_values(property, values, limits=limits, ramp=ramp, opacity=opacity)
        if limits is None:
            low, high = state.limits
            wanted = [level["threshold"] for level in levels if level["threshold"] > 0 or not state.logarithmic]
            state = state.with_limits((min(low, *wanted), max(high, *wanted))) if wanted else state
        record.update(color_state=state, theme=self.theme)
        part = REPRESENTATIONS[representation]
        if representation != "vectors":
            explicit = any(hasattr(level, "keys") for level in thresholds)
            if explicit:
                set_level_settings(record, part, levels)
        layers = load_scene(record, model, None, opacity=opacity, voxel_size=controls["voxel_size"])
        shown = []
        for layer in layers:
            name = layer.customProperty("TerraWorkbench/scenePart")
            if self.entries and name in CAGE_PARTS or terrain is False and name == "terrain":
                continue
            drawn = layer
            if styled and record.get("levels", {}).get(name):
                drawn = level_layer(layer, record["levels"][name], state)
            if name not in CAGE_PARTS:
                drawn = self.clip(drawn, record)
            self.sources[drawn.id()] = layer
            shown.append(drawn)
        self.entries.append((record, model, shown))
        return record

    def add_tubes(self, radius, field, label):
        from .scene_tubes import set_tube_settings, tube_layer

        record, _, layers = self.entries[0]
        for index, layer in enumerate(layers):
            part = layer.customProperty("TerraWorkbench/scenePart")
            if part.startswith("context_"):
                set_tube_settings(record, part, layer, {"radius": radius, "field": field, "label": label})
                drawn = tube_layer(layer, record["tubes"][part], record["context"][part][3], limit=FACE_LIMIT)
                if drawn is None:
                    raise ValueError(text("The drillholes exceed the 3D limits.", "Los sondajes superan los límites 3D.",
                                          "As sondagens excedem os limites 3D."))
                layers[index] = drawn

    def add_depths(self, threshold, name_field):
        from qgis.core import QgsPathResolver

        from .inversion_scene import load_scene
        from .integrated_scene_project import unpack_record
        from .scene_depth import canonical_layer, depth_asset, depth_contexts, model_cells, threshold_depths
        from .scene_element_style import set_element_style

        record, model, _ = self.entries[0]
        results = threshold_depths(canonical_layer(record, "context_0"), name_field, model_cells(record, model), threshold)
        contexts = depth_contexts(results, threshold, record["units"])
        size = float(np.linalg.norm(np.ptp(model.bounds, axis=0)) / 90)
        packed = depth_asset(contexts, self.folder, size,
                             dict(crs=model.crs, ve=self.exaggeration, pivot=record["pivot"], vertical="unknown"))
        marks = unpack_record(packed["record"], QgsPathResolver())
        marks["theme"] = self.theme
        layers = load_scene(marks, model, None, voxel_size=size)
        for layer in layers:
            set_element_style(layer, marks["element_styles"][layer.customProperty("TerraWorkbench/scenePart")],
                              marks, model)
        self.entries.append((marks, model, layers))
        return results

    def camera(self, *, heading=32., pitch=62., distance=None, center=None):
        from qgis._3d import QgsCameraPose
        from qgis.core import QgsVector3D

        record, model, _ = self.entries[0]
        bounds = np.array([model.bounds for record, model, _ in self.entries])
        low, high = bounds[:, 0].min(axis=0), bounds[:, 1].max(axis=0)
        middle = (low + high) / 2
        target = middle if center is None else np.asarray(center, dtype=float)
        height = record["pivot"] + (target[2] - record["pivot"]) * self.exaggeration
        span = (high - low) * [1., 1., self.exaggeration]
        pose = QgsCameraPose()
        pose.setDistanceFromCenterPoint(float(distance or 1.55 * np.linalg.norm(span)))
        pose.setPitchAngle(float(pitch))
        pose.setHeadingAngle(float(heading))
        return pose, QgsVector3D(*map(float, middle)), QgsVector3D(float(target[0]), float(target[1]), float(height))


def drillhole_context(drillholes, model, field):
    from qgis.core import QgsCoordinateReferenceSystem, QgsVectorLayer

    from .scene_context import vector_context

    layer = drillholes
    if not isinstance(layer, QgsVectorLayer):
        layer = QgsVectorLayer(str(drillholes), Path(str(drillholes)).stem, "ogr")
        if not layer.isValid():
            raise ValueError(f"Input does not exist: {drillholes}")
    return vector_context(layer, QgsCoordinateReferenceSystem(model.crs), field=field, category="drillholes")


def terrain_surface(terrain, model):
    from qgis.core import QgsCoordinateReferenceSystem, QgsRasterLayer

    from .scene_context import dem_surface, terrain_grid

    if terrain is None or terrain is False:
        return None
    layer = terrain if isinstance(terrain, QgsRasterLayer) else QgsRasterLayer(str(terrain), "DEM")
    return dem_surface(terrain_grid(layer, QgsCoordinateReferenceSystem(model.crs), model.bounds))


def save_image(image, output, overwrite):
    output = Path(output)
    if output.exists() and not overwrite:
        raise FileExistsError(output)
    if not image.save(str(output), "PNG"):
        raise OSError(output)
    return output


def build(folder, models, options, *, thresholds):
    """Load the models, drillholes and markers of an image."""
    take = options.pop
    scene = ScriptScene(folder, theme=take("theme", "light"), exaggeration=take("exaggeration", 1.),
                        clip_box=take("clip_box", None))
    drillholes, radius = take("drillholes", None), take("hole_radius", 0.)
    field, label = take("hole_field", ""), take("hole_label", "")
    depth, terrain = take("depth_threshold", None), take("terrain", None)
    contexts = () if drillholes is None else (drillhole_context(drillholes, models[0], field),)
    shared = {name: take(name) for name in ("property", "representation", "limits", "ramp", "opacity", "controls")
              if name in options}
    for index, model in enumerate(models):
        if model.crs != models[0].crs:
            raise ValueError(text("The models need the same CRS.", "Los modelos requieren el mismo CRS.",
                                  "Os modelos exigem o mesmo SRC."))
        surface = terrain if terrain is False else terrain_surface(terrain, model) if not index else False
        scene.add_model(model, thresholds=thresholds, contexts=contexts if not index else (), terrain=surface, **shared)
    if contexts and radius:
        scene.add_tubes(radius, field, label)
    if depth is not None:
        if not contexts:
            raise ValueError("depth_threshold needs drillholes")
        scene.add_depths(depth, label)
    return scene


def scene_image(output, model, *, manifest=None, thresholds=None, camera=None, size=(16., 10.5), unit="cm", dpi=300,
                overwrite=False, title=None, orthographic=False, fov=45., image=None, **options):
    """Write a PNG of one model and return its path.

    model: path of a TerraWorkbench inversion result, or an InversionModel.
    thresholds: up to eight numbers or mappings with threshold, color and opacity.
    camera: mapping with heading and pitch in degrees (pitch 0 looks down),
        distance in metres and center as X, Y, Z in the CRS of the model.
    size, unit, dpi: printed size in "cm" or "in", or pixels with unit "px".
    image: options of render_scene_image, such as background, show_title,
        show_legends, show_box, shading, shadows, occlusion, text_scale or engine.

    Scene options:
    property, representation ("surfaces", "blocks", "voxels" or "vectors"),
    limits and ramp of the colour scale, opacity, controls (resolution, stride,
    limit, voxel_size), exaggeration, clip_box as [[xmin, ymin, zmin], [xmax,
    ymax, zmax]], theme, terrain (DEM layer or path, or False to hide it),
    drillholes (line layer or path with Z), hole_radius in metres, hole_field
    for the colour, hole_label, and depth_threshold to mark where each drillhole
    first reaches the model at that value.
    """
    return write_image(output, [read_model(model, manifest)], None, thresholds, camera, size, unit, dpi, overwrite,
                       title, orthographic, fov, image, options)


def comparison_image(output, models, *, thresholds=None, captions=None, camera=None, size=(24., 14.), unit="cm",
                     dpi=300, overwrite=False, title=None, orthographic=False, fov=45., image=None, **options):
    """Write a PNG with two to four views that share camera and colour scale.

    With one model each threshold has its view. With several models each one has
    its view, all with the same thresholds, and captions names them. The other
    options are those of scene_image.
    """
    single = isinstance(models, (str, Path, InversionModel))
    names = [models] if single else list(models)
    loaded = [read_model(model) for model in names]
    if single or len(loaded) == 1:
        if thresholds is None:
            raise ValueError("Provide two to four thresholds or models")
        captions = None
    elif captions is None:
        captions = [text("Model", "Modelo", "Modelo") + f" {index + 1}" if isinstance(model, InversionModel)
                    else Path(model).parent.name or Path(model).stem for index, model in enumerate(names)]
    return write_image(output, loaded, captions or [], thresholds, camera, size, unit, dpi, overwrite, title,
                       orthographic, fov, image, options)


def write_image(output, models, captions, thresholds, camera, size, unit, dpi, overwrite, title, orthographic, fov,
                image, options):
    from qgis.PyQt.QtCore import QTemporaryDir

    from .inversion_scene_image import render_scene_image
    from .scene_compare import model_panels, render_comparison, threshold_panels

    if Path(output).exists() and not overwrite:
        raise FileExistsError(output)
    folder = QTemporaryDir()
    if not folder.isValid():
        raise OSError(folder.errorString())
    options = dict(options)
    scene = build(folder.path(), models, options, thresholds=thresholds)
    if options:
        raise TypeError("Unknown options: " + ", ".join(sorted(options)))
    pose, origin, target = scene.camera(**(camera or {}))
    record, model, layers = scene.entries[0]
    arguments = dict({"background": "white"} | (image or {}), size=pixel_size(size, unit, dpi), title=title,
                     dpi=None if unit == "px" else dpi, orthographic=orthographic, map_target=target)
    if captions is None:
        drawn = [layer for _, _, items in scene.entries for layer in items]
        result, _ = render_scene_image(record, model, drawn, pose, origin, fov, entries=scene.entries, **arguments)
    else:
        if len(models) > 1:
            panels = model_panels(scene.entries, [entry[0] for entry in scene.entries[:len(models)]], captions)
        else:
            part = REPRESENTATIONS[scene_representation(record)]
            layer = next((item for item in layers if item.customProperty("TerraWorkbench/scenePart") == part), None)
            if layer is None:
                raise ValueError(text("The model has no visible elements.", "El modelo no tiene elementos visibles.",
                                      "O modelo não tem elementos visíveis."))
            panels = threshold_panels(scene.entries, record, layer, thresholds, source=scene.sources[layer.id()],
                                      clip=lambda item: scene.clip(item, record))
        result = render_comparison(panels, record, model, pose, origin, fov, **arguments)
    return save_image(result, output, overwrite)


def scene_representation(record):
    parts = {name for name, _ in record["layers"]}
    return next((key for key, part in REPRESENTATIONS.items() if part in parts and key != "vectors"), "surfaces")
