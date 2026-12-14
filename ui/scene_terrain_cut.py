"""Configure reversible terrain-only cuts."""

import numpy as np
from qgis.PyQt.QtWidgets import QInputDialog

from ..terraworkbench_core.scene_interpretation import plane_cut
from .i18n import text
from .scene_view_tools import number_form


def terrain_title():
    return text("Terrain cut", "Corte del terreno", "Corte do terreno")


def set_terrain_cut(scene, cut):
    if cut and cut.get("plane"):
        plane_cut(*cut["plane"])
    if cut and cut.get("box"):
        low, high = np.asarray(cut["box"])
        if not np.isfinite([low, high]).all() or np.any(low >= high):
            raise ValueError(text("Each minimum must be below its maximum.",
                                  "Cada mínimo debe ser menor que su máximo.",
                                  "Cada mínimo deve ser menor que seu máximo."))
    if scene.defer("terrain cut", lambda: set_terrain_cut(scene, cut)):
        return
    scene.view_tools.state["terrain_cut"] = cut
    scene.refresh_layers()


def edit_terrain_cut(scene):
    labels = (
        text("Terrain-only clip box", "Caja de recorte solo del terreno", "Caixa de recorte apenas do terreno"),
        text("North–south plane", "Plano norte–sur", "Plano norte–sul"),
        text("East–west plane", "Plano este–oeste", "Plano leste–oeste"),
        text("Plane by two points", "Plano por dos puntos", "Plano por dois pontos"),
    )
    choice, accepted = QInputDialog.getItem(scene, terrain_title(), terrain_title(), labels, editable=False)
    if not accepted:
        return
    low, high = scene.bounds()
    center = (low + high) / 2
    mode = labels.index(choice)
    current = scene.view_tools.state.get("terrain_cut") or {}
    if mode == 0:
        bounds = current.get("box") or scene.view_tools.state.get("clip_box") or [low, high]
        fields = [(f"{axis} {edge}", value, -1e12, 1e12)
                  for edge, row in zip(("min", "max"), bounds) for axis, value in zip("XYZ", row)]
    elif mode == 1:
        fields = [("X", center[0], -1e12, 1e12)]
    elif mode == 2:
        fields = [("Y", center[1], -1e12, 1e12)]
    else:
        endpoints = current.get("plane") or [[center[0], low[1]], [center[0], high[1]]]
        fields = [(f"{axis}{i}", value, -1e12, 1e12)
                  for i, point in enumerate(endpoints, 1) for axis, value in zip("XY", point)]
    values = number_form(scene, choice, fields)
    if values is None:
        return
    if mode == 0:
        cut = {"box": [values[:3], values[3:]]}
    elif mode == 1:
        cut = {"plane": [[values[0], float(low[1])], [values[0], float(high[1])]]}
    elif mode == 2:
        cut = {"plane": [[float(low[0]), values[0]], [float(high[0]), values[0]]]}
    else:
        cut = {"plane": [values[:2], values[2:]]}
    try:
        set_terrain_cut(scene, cut)
    except ValueError as error:
        scene.render_error(str(error))


def reverse_terrain_cut(scene):
    cut = scene.view_tools.state.get("terrain_cut") or {}
    if cut.get("plane"):
        set_terrain_cut(scene, {"plane": cut["plane"][::-1]})
