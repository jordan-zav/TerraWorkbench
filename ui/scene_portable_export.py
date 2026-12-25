"""Snapshot the displayed QGIS scene and export it in a cancellable task."""

from collections import Counter
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np
from qgis.core import QgsApplication, QgsFeatureRequest, QgsTask, QgsVectorLayerFeatureSource, QgsWkbTypes
from qgis.PyQt import sip
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtGui import QColor
from qgis.PyQt.QtWidgets import QFileDialog, QTreeWidgetItemIterator

from ..qgis_plugin.inversion_cartography import CAGE_PARTS, scene_palette
from ..qgis_plugin.inversion_scene_image import colorbars, legend_ticks, point_size_legends
from ..qgis_plugin.scene_element_style import STYLE_KEY, element_transfer, styled_transfer
from ..qgis_plugin.scene_levels import LEVEL_KEY, level_parts
from ..terraworkbench_core.inversion_scene import checkpoint
from ..terraworkbench_core.scene_export import (
    PORTABLE_VERTEX_BUDGET, VERTICES_PER_PRIMITIVE, PortableLayer, export_portable_scene,
)
from ..terraworkbench_core.scene_raster_style import texture_uv
from ._paths import PLUGIN_ROOT
from .host_errors import host_error
from .i18n import language, text


@dataclass(frozen=True)
class DisplayLayer:
    name: str
    source: QgsVectorLayerFeatureSource
    count: int
    value_field: int
    mode: int
    pivot: float
    scale: float
    transfer: object
    color: tuple | None
    palette: dict
    opacity: float | None
    extras: dict
    texture: tuple | None = None

    @property
    def estimated_vertices(self):
        return max(1, self.count) * (6 if self.mode == 4 else VERTICES_PER_PRIMITIVE[self.mode])


def _legend(state, label):
    result = {"label": label}
    if isinstance(state, str):
        result["color"] = QColor(state).name()
    elif state is not None:
        ticks = legend_ticks(*state.limits, logarithmic=state.logarithmic)
        result.update(stops=list(zip(state.positions.tolist(), state.colors)), ticks=[float(v) for v, _ in ticks],
                      logarithmic=state.logarithmic, discrete=state.discrete)
    return result


def _tree_labels(tree):
    labels = {}
    items = QTreeWidgetItemIterator(tree)
    while (item := items.value()) is not None:
        key = item.data(0, Qt.ItemDataRole.UserRole)
        if key and key[1]:
            leaf = name = item.text(0)
            category = None
            parent = item.parent()
            if parent is not None and parent.data(0, Qt.ItemDataRole.UserRole):
                title = parent.text(0)
                if title != name:
                    name = f"{title} · {name}"
                parent = parent.parent()
            if parent is not None:
                category = parent.text(0)
            labels[key] = name, category, leaf
        items += 1
    return labels


def _snapshot(scene):
    active = set(scene.canvas.tw_visible_layers)
    labels = _tree_labels(scene.tree)
    layers, omitted = [], []
    displayed = []
    for key, (entry, _, display) in scene.elements().items():
        layer = scene.box_layers.get(key, display)
        if layer in active and layer.customProperty(LEVEL_KEY):
            displayed.extend((key, entry, single, (color, opacity, title))
                             for single, color, opacity, title in level_parts(layer))
        elif layer in active:
            displayed.append((key, entry, layer, None))
    for key, entry, layer, level in displayed:
        part = layer.customProperty("TerraWorkbench/scenePart")
        if part in CAGE_PARTS:
            continue
        if not hasattr(layer, "geometryType"):
            omitted.append(layer.name())
            continue
        mode = {QgsWkbTypes.GeometryType.PointGeometry: 0, QgsWkbTypes.GeometryType.LineGeometry: 1,
                QgsWkbTypes.GeometryType.PolygonGeometry: 4}.get(layer.geometryType())
        count = layer.featureCount()
        if mode is None or count == 0:
            continue
        record, model = entry.record, entry.model
        style = layer.customProperty(STYLE_KEY, {})
        fixed = scene_palette(record.get("theme", "dark")).get(part)
        transfer = None if fixed else element_transfer(record, model, part)
        ramp = style.get("ramp")
        if ramp:
            transfer = styled_transfer(element_transfer(record, model, part), ramp)
            fixed = None
        palette = ({int(value): QColor(color).getRgb() for value, color in record.get("map_palette", {}).items()}
                   if part in record.get("context", {}) and not ramp else {})
        custom_color = level[0] if level else style.get("color")
        color = QColor(custom_color or fixed).getRgb() if custom_color or fixed else None
        opacity = layer.customProperty("TerraWorkbench/integratedOpacity")
        if opacity is None and part == "terrain":
            opacity = record.get("terrain_opacity", .45)
        name, category, leaf = labels.get(key, (layer.name(), None, layer.name()))
        if level:
            opacity = level[1]
            name = f"{name} {level[2]}"
        legends = [_legend(state, leaf if record.get("legend_categorical") else label)
                   for state, label in colorbars(record, model, {part}, layers=[layer])]
        if level:
            legends = ([] if level[0] else
                       [_legend(state, label) for state, label in colorbars(record, model, {part}, layers=[layer])
                        if state is not None and not isinstance(state, str)])
        if color and not legends:
            legends.append({"label": name, "color": QColor(*color).name()})
        metadata = getattr(model, "metadata", {})
        extras = {
            "category": category,
            "legends": legends,
            "point_size_legend": [label for _, label in point_size_legends([layer])],
            "vertical_reference": getattr(entry, "asset", {}).get("vertical", metadata.get("vertical_reference")),
            "vertical_crs": metadata.get("vertical_crs"),
            "vertical_datum": record.get("terrain_vertical_datum") or metadata.get("vertical_datum"),
            "shade_surface": (mode == 4 and part not in {"drape", "section"}
                              and not custom_color and record.get("import_kind") != "planar_map"),
        }
        if record.get("terrain_attribution"):
            extras["attribution"] = record["terrain_attribution"]
        if placement := record.get("map_placement"):
            extras["map_style"] = {key: placement[key] for key in ("mode", "raster_style", "relief_scale", "units")
                                   if key in placement}
            texture_cells = record.get("map_texture_cells", False)
            extras["map_style"]["sampled_on_terrain_faces"] = record.get("map_sampled", False) and not texture_cells
            extras["map_style"]["colour_per_raster_cell"] = texture_cells
        texture = None
        if part in record.get("context", {}) and (info := record.get("map_texture")) and color is None and not ramp:
            png = Path(record["path"]).with_suffix(".png")
            if png.is_file():
                texture = png, info["extent"]
                extras["map_style"]["texture_size"] = info["size"]
        layers.append(DisplayLayer(
            name, QgsVectorLayerFeatureSource(layer), count, layer.fields().indexFromName("value"),
            mode, float(layer.customProperty("TerraWorkbench/zPivot", record["pivot"])),
            float(layer.customProperty("TerraWorkbench/verticalExaggeration", record["exaggeration"])),
            transfer, color, palette, opacity, extras, texture,
        ))
    if not layers:
        raise ValueError(text("The scene has no visible vector geometry to export.",
                              "La escena no tiene geometría vectorial visible para exportar.",
                              "A cena não tem geometria vetorial visível para exportar."))
    duplicates = Counter(layer.name for layer in layers)
    sequence = Counter()
    for index, layer in enumerate(layers):
        if duplicates[layer.name] > 1:
            sequence[layer.name] += 1
            layers[index] = replace(layer, name=f"{layer.name} ({sequence[layer.name]})")
    bounds = scene.bounds()
    pivot, scale, _ = scene.frame_transform
    crs = scene.canvas.mapSettings().crs()
    frame = {"crs": crs.authid(), "crs_wkt": crs.toWkt(),
             "coordinate_units": "m", "origin_xyz": bounds.mean(axis=0).tolist(),
             "local_axes": ["east", "up", "south"], "bounds_xyz": bounds.tolist(),
             "vertical_exaggeration": float(scale), "vertical_pivot_z": float(pivot),
             "omitted_layers": omitted}
    return layers, frame


def _primitives(geometry, mode):
    """Scene polygons are convex faces or their intersections with clip planes."""
    for part in geometry.constParts():
        points = np.array([(p.x(), p.y(), p.z()) for p in part.vertices()])
        if not len(points) or not np.isfinite(points).all():
            continue
        if mode == 0:
            yield points.reshape(-1, 1, 3)
        elif mode == 1:
            yield np.stack((points[:-1], points[1:]), axis=1)
        else:
            ring = points[:-1]
            if len(ring) >= 3:
                start = np.broadcast_to(ring[0], ring[1:-1].shape)
                yield np.stack((start, ring[1:-1], ring[2:]), axis=1)


def _sample(layer, vertex_limit, cancel, progress):
    width = VERTICES_PER_PRIMITIVE[layer.mode]
    capacity = vertex_limit // width
    positions = np.empty((capacity, width, 3))
    values = np.empty(capacity)
    total, kept, stride = 0, 0, 1
    request = QgsFeatureRequest().setSubsetOfAttributes([layer.value_field] if layer.value_field >= 0 else [])
    for i, feature in enumerate(layer.source.getFeatures(request)):
        if i % 128 == 0:
            checkpoint(cancel)
            progress(min(i / max(1, layer.count), 1.))
        value = feature[layer.value_field] if layer.value_field >= 0 else 0.
        if not isinstance(value, (float, int)) or not np.isfinite(value):
            value = layer.transfer.limits[0] if layer.transfer else 0.
        for part in _primitives(feature.geometry(), layer.mode):
            selected = range((-total) % stride, len(part), stride)
            while kept + len(selected) > capacity:
                reduced = (kept + 1) // 2
                positions[:reduced] = positions[:kept:2].copy()
                values[:reduced] = values[:kept:2].copy()
                kept = reduced
                stride *= 2
                selected = range((-total) % stride, len(part), stride)
            end = kept + len(selected)
            positions[kept:end] = part[selected.start::stride]
            values[kept:end] = value
            kept = end
            total += len(part)
    if not kept:
        return None
    xyz = positions[:kept].reshape(-1, 3).copy()
    xyz[:, 2] = layer.pivot + (xyz[:, 2] - layer.pivot) / layer.scale
    values = values[:kept]
    png, uv = None, None
    if layer.texture:
        path, extent = layer.texture
        png, uv = path.read_bytes(), texture_uv(xyz[:, :2], extent)
        colors = np.full((kept, 4), 255, dtype=np.uint8)
    elif layer.palette and layer.color is None:
        colors = np.array([layer.palette.get(int(value), (105, 129, 146, 255)) for value in values], dtype=np.uint8)
    elif layer.transfer:
        colors = layer.transfer.rgba(values)
    else:
        colors = np.full((kept, 4), 255, dtype=np.uint8)
    if layer.color:
        colors[:, :3] = layer.color[:3]
    if layer.opacity is not None:
        colors[:, 3] = round(255 * layer.opacity)
    return PortableLayer(layer.name, layer.mode, xyz, np.repeat(colors, width, axis=0), layer.scale, layer.pivot,
                         {**layer.extras, "source_primitives": total, "exported_primitives": kept}, png, uv)


def _export(task, path, layers, frame, template, locale):
    # Split the budget proportionally, reserving space for every layer and allowing
    # later layers to reuse unused capacity from preceding layers.
    available = PORTABLE_VERTEX_BUDGET - 3 * len(layers)
    outstanding = sum(layer.estimated_vertices for layer in layers)
    output = []
    for index, layer in enumerate(layers):
        estimate = layer.estimated_vertices
        limit = 3 + available * estimate // outstanding
        sampled = _sample(layer, limit, task.isCanceled,
                          lambda fraction: task.setProgress(78 * (index + fraction) / len(layers)))
        if sampled is not None:
            output.append(sampled)
            available += 3 - len(sampled.xyz)
        else:
            available += 3
        outstanding -= estimate
    simplified = any(layer.extras["source_primitives"] != layer.extras["exported_primitives"] for layer in output)
    if not output:
        raise ValueError("No portable scene geometry")
    export_portable_scene(path, output, {**frame, "simplified": simplified}, template=template, language=locale,
                          cancel=task.isCanceled, progress=lambda fraction: task.setProgress(78 + 22 * fraction))
    return path, simplified


def start_portable_export(scene, extension, caption):
    if getattr(scene, "_portable_export_task", None) is not None:
        scene.render_error(text("A scene export is already running.", "Ya hay una exportación de escena en curso.",
                                "Já existe uma exportação de cena em andamento."))
        return
    filename, _ = QFileDialog.getSaveFileName(scene, caption, "", f"{extension.upper()} (*.{extension})")
    if not filename:
        return
    path = Path(filename)
    if path.suffix.lower() != f".{extension}":
        path = path.with_name(path.name + f".{extension}")
        if path.exists():
            scene.render_error(text("The destination already exists. Select the full file name to replace it.",
                                    "El destino ya existe. Seleccione el nombre completo para sustituirlo.",
                                    "O destino já existe. Selecione o nome completo para substituí-lo."))
            return
    try:
        layers, frame = _snapshot(scene)
        template = ((PLUGIN_ROOT / "assets" / "runtime" / "scene_viewer.html").read_text(encoding="utf-8")
                    if extension == "html" else None)
    except (OSError, ValueError, RuntimeError) as error:
        scene.render_error(host_error(error))
        return
    reduced = text("Large scene: geometry was sampled to fit the file limit.",
                   "Escena grande: se muestreó la geometría para respetar el límite del archivo.",
                   "Cena grande: foi feita uma amostragem da geometria para respeitar o limite do arquivo.")
    omitted = text("Omitted layers: ", "Capas omitidas: ", "Camadas omitidas: ") + ", ".join(frame["omitted_layers"])

    def finished(error, result=None):
        if sip.isdeleted(scene):
            return
        scene._portable_export_task = None
        if not scene.alive:
            return
        if error is None and result is not None:
            saved, simplified = result
            status = [text("Scene exported", "Escena exportada", "Cena exportada") + f" · {saved.name}"]
            if simplified:
                status.append(reduced)
            if frame["omitted_layers"]:
                status.append(omitted)
            scene.render_error("\n".join(status))
        elif task.isCanceled():
            scene.render_error(text("Scene export cancelled.", "Exportación de escena cancelada.",
                                    "Exportação da cena cancelada."))
        elif error:
            scene.render_error(host_error(error))

    message = []
    if sum(layer.estimated_vertices for layer in layers) > PORTABLE_VERTEX_BUDGET:
        message.append(text("Large scene: geometry may be sampled during export.",
                            "Escena grande: la geometría puede muestrearse durante la exportación.",
                            "Cena grande: a geometria pode ser amostrada durante a exportação."))
    if frame["omitted_layers"]:
        message.append(omitted)
    scene.render_error("\n".join(message) if message else caption)
    task = QgsTask.fromFunction(caption, _export, path, layers, frame, template, language(), on_finished=finished)
    scene._portable_export_task = task
    QgsApplication.taskManager().addTask(task)
