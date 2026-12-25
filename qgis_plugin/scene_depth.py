"""Mark the depth where the drillholes of a scene enter the model above a threshold."""

from dataclasses import asdict
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import numpy as np

from ..terraworkbench_core.inversion_viewer import ColorState, InversionModel, format_display
from ..terraworkbench_core.scene_depth import build_holes, threshold_entries
from ..ui.i18n import text

FROM_FIELDS = ("from", "from_m", "depth_from", "from_depth", "desde", "desde_m", "de", "de_m")
REACHED_COLOR, MISSED_COLOR = "#e0218a", "#7d8790"


def canonical_layer(record, part):
    from qgis.core import QgsVectorLayer

    layer = QgsVectorLayer(f'{record["path"]}|layername={part}_xyz', part, "ogr")
    if not layer.isValid():
        raise ValueError(part)
    return layer


def hole_segments(layer, name_field):
    """Read (hole, points, recorded start depth) from the stored survey coordinates."""
    from .scene_point_scale import finite_number
    from .scene_tubes import attributes

    for feature in layer.getFeatures():
        values = attributes(feature)
        folded = {name.casefold(): name for name in values}
        start = next((folded[key] for key in FROM_FIELDS if key in folded), None)
        name = values.get(name_field)
        if name in (None, ""):
            name = str(feature["cell_id"])
        for part in feature.geometry().constParts():
            yield name, [(p.x(), p.y(), p.z()) for p in part.vertices()], (
                None if start is None else finite_number(values[start]))


def model_cells(record, model):
    """Return lower and upper corners and values of the active cells, in survey coordinates."""
    if isinstance(model, InversionModel):
        values = model.properties[record["property"]]
        keep = model.active & np.isfinite(values)
        return model.lower[keep], model.upper[keep], values[keep]
    boxes = {}
    for feature in canonical_layer(record, "blocks").getFeatures():
        points = np.array([(p.x(), p.y(), p.z()) for p in feature.geometry().vertices()])
        low, high = points.min(axis=0), points.max(axis=0)
        cell = feature["cell_id"]
        if cell in boxes:
            low, high = np.minimum(low, boxes[cell][0]), np.maximum(high, boxes[cell][1])
        boxes[cell] = low, high, float(feature["value"])
    lower, upper, values = zip(*boxes.values())
    return np.array(lower), np.array(upper), np.array(values)


def has_cells(record, model):
    return isinstance(model, InversionModel) or any(name == "blocks" for name, _ in record["layers"])


def threshold_depths(layer, name_field, cells, threshold):
    """Return (hole, Entry or None) for the drillholes of a line layer."""
    holes = build_holes(hole_segments(layer, name_field))
    if not holes:
        raise ValueError(text("The element has no drillhole lines.", "El elemento no contiene líneas de sondajes.",
                              "O elemento não contém linhas de sondagens."))
    return threshold_entries(holes, *cells, threshold)


def metres(value, cell_height=None):
    """Write no more decimals than the cell size supports."""
    digits = 0 if (cell_height or 0) >= 50 else 1
    return f"{value:.{digits}f} m"


def depth_label(hole, entry, threshold):
    if entry is None:
        return f"{hole.name}: " + text("does not reach {t}", "no alcanza {t}", "não atinge {t}").format(t=threshold)
    return (f"{hole.name}: {metres(entry.depth, entry.cell_height)} ("
            + text("cell", "celda", "célula") + f" {entry.cell_height:g} m)")


def depth_contexts(results, threshold, units):
    """Points at the contacts and, apart, at the bottom of the holes without contact."""
    from .scene_context import VectorContext

    shown = f"{format_display(threshold, trailing=False)}{'' if units in ('', '1') else ' ' + units}"
    reached, missed, attributes = [], [], {}
    for index, (hole, entry) in enumerate(results):
        attributes[index] = {"hole": hole.name, "label": depth_label(hole, entry, shown), "threshold": float(threshold),
                             "reached": entry is not None}
        if entry is None:
            missed.append(([tuple(map(float, hole.points[-1]))], 0., index))
            continue
        attributes[index].update(depth_m=entry.depth, vertical_depth_m=entry.vertical_depth,
                                 cell_height_m=entry.cell_height, cell_value=entry.value,
                                 elevation_m=float(entry.point[2]))
        reached.append(([tuple(map(float, entry.point))], entry.depth, index))
    contexts = []
    for records, color, title in (
        (reached, REACHED_COLOR, text("Depth to {t}", "Profundidad a {t}", "Profundidade a {t}")),
        (missed, MISSED_COLOR, text("Does not reach {t}", "No alcanza {t}", "Não atinge {t}")),
    ):
        if records:
            state = ColorState.from_values("context", [0.])
            state = ColorState("context", state.limits, "custom", stops=tuple((v, color) for v in state.limits))
            contexts.append((VectorContext(title.format(t=shown), "", "point", records, attributes, state,
                                           "depth"), color))
    return contexts


def depth_asset(contexts, destination, size, scene, *, cancel=None):
    """Write the markers as a scene element that is saved with the project."""
    from .inversion_scene import write_scene

    items = [item for item, _ in contexts]
    xyz = np.concatenate([np.asarray(points) for item in items for points, _, _ in item.records])
    low, high = xyz.min(axis=0), xyz.max(axis=0)
    pad = np.maximum(1. - (high - low), 0.) / 2
    bounds = np.stack((low - pad, high + pad))
    model = SimpleNamespace(bounds=bounds, crs=scene["crs"])
    data = dict(box=(), context=items, surfaces=(), voxels=None, vectors=None, terrain=None, property="value",
                units="")
    path = Path(destination) / f"scene-depth-{uuid4().hex}.gpkg"
    record = write_scene(data, model, path, exaggeration=scene["ve"], pivot=scene["pivot"], cancel=cancel)
    record.update(imported=True, import_kind="depth", title=text("Depth to threshold", "Profundidad al umbral",
                                                                 "Profundidade ao limiar"),
                  color_state=asdict(items[0].state), label_attribute="label", controls={"voxel_size": size},
                  element_styles={f"context_{index}": {"color": color, "size": size, "labels": True}
                                  for index, (_, color) in enumerate(contexts)})
    record["context"] = {name: [*value[:3], asdict(value[3])] for name, value in record["context"].items()}
    return dict(source=str(path), record=record, bounds=bounds.tolist(), crs=model.crs, category="context",
                vertical=scene["vertical"])
