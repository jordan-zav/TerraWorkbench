"""QGIS inputs for the withheld-line grid check."""

import json

import numpy as np
from osgeo import gdal
from qgis.core import QgsApplication, QgsCoordinateReferenceSystem, QgsVariantUtils
from qgis.PyQt.QtWidgets import QDialogButtonBox, QPushButton

from ..qgis_plugin.processing_history import layer_history
from ..qgis_plugin.survey_dem_source import database_heights
from ..terraworkbench_core.gridding_methods import MinimumCurvatureGridder, suggest_survey_cell_size
from ..terraworkbench_core.survey_jobs import read_channels
from ..terraworkbench_core.survey_map import _line_kind
from .i18n import text


def channel_provenance(row):
    provenance = row.get("provenance") or {}
    return json.loads(provenance) if isinstance(provenance, str) else provenance


def survey_channels(store, database, crs, fields, line_type, canceled):
    observations = database_heights(store, database, crs, fields, canceled=canceled, limit=None, host_transform=True)
    xy = observations.xy
    line = np.full(len(xy), "", dtype=object)
    order = np.zeros(len(xy), dtype=int)
    for name, rows in observations.lines.items():
        line[rows] = name
        order[rows] = np.arange(len(rows))
    control = observations.altimeter == 1 if observations.altimeter is not None else np.zeros(len(xy), bool)
    held = set(line[control]) - {""}
    production = (line != "") & ~np.isin(line, list(held))
    if line_type:
        types = read_channels(store, database, [line_type])[line_type][observations.source_rows]
        nonproduction = {label for label, kind in zip(line, types) if _line_kind(kind) in {"tie", "other"}}
        production &= ~np.isin(line, list(nonproduction))
    keep = production | np.isin(line, list(held))
    return (
        dict(x=xy[keep, 0], y=xy[keep, 1], value=observations.height[keep], line=line[keep].astype(str),
             order=order[keep], control=control[keep].astype(int)),
        production, observations,
    )


def readable(value):
    """Round a proposed length to whole metres, or to three digits below ten metres."""
    return float(round(value)) if value >= 10 else float(f"{value:.3g}")


def shared_support(primary, spacing):
    """Support limits that both interpolators use, so the comparison covers the same area."""
    return dict(
        blanking_distance=float(primary.get("blanking_distance") or 2 * spacing),
        max_line_gap=float(primary.get("max_line_gap") or 2.5 * spacing),
        max_sample_gap=float(primary.get("max_sample_gap") or 100.),
    )


def line_suggestions(survey, divisor=4):
    channels, production, observations = survey
    finite = production & np.isfinite(observations.height)
    xy = observations.xy[finite]
    if len(xy) < 3:
        raise ValueError(text("The survey has too few production samples.",
                              "El levantamiento tiene muy pocas muestras de producción.",
                              "O levantamento tem poucas amostras de produção."))
    line = np.empty(len(observations.xy), dtype=object)
    for name, rows in observations.lines.items():
        line[rows] = name
    cell = readable(suggest_survey_cell_size(xy, line[finite], divisor=divisor))
    footprint = np.column_stack((channels['x'], channels['y']))
    low = np.floor(footprint.min(axis=0) / cell) * cell
    high = np.ceil(footprint.max(axis=0) / cell) * cell
    steps = [np.linalg.norm(np.diff(observations.xy[rows[production[rows]]], axis=0), axis=1)
             for rows in observations.tracks]
    distance = np.concatenate(steps) if steps else np.empty(0)
    step = distance[np.isfinite(distance) & (distance > 0)]
    if not len(step):
        raise ValueError(text("Could not measure along-line sampling.", "No se pudo medir el muestreo a lo largo de línea.",
                              "Não foi possível medir a amostragem ao longo da linha."))
    # Retain the full observed footprint, including withheld controls.
    return (*low, *high), cell, readable(np.median(step))


def settings_from_layer(layer):
    history = layer_history(layer) or {}
    steps = history.get("steps") or []
    if steps:
        step = steps[-1]
        settings = step.get("parameters") or {}
        if step.get("kind") == "grid" and settings.get("method") in {
            "traverse_cubic", "traverse_pchip", "minimum_curvature", "idw",
        }:
            return dict(settings)
        if step.get("tool", "").endswith(":grid_survey_points") and "METHOD" in settings:
            raw = settings
        else:
            raw = None
    else:
        raw = None
    dataset = gdal.OpenEx(layer.source(), gdal.OF_RASTER | gdal.OF_READONLY)
    metadata = dataset.GetMetadata()
    if metadata.get("CROSS_METHOD") in ("cubic", "pchip"):
        if (metadata.get("LINE_TREND") == "True" or metadata.get("TRANSVERSE_GRADIENT_FIELD")
                or metadata.get("COVERAGE_MASK") == "True"):
            raise ValueError(unavailable_settings())
        return dict(method="traverse_" + metadata["CROSS_METHOD"],
                    line_azimuth=float(metadata["GRID_LINE_AZIMUTH"]),
                    working_factor=int(metadata["WORKING_FACTOR"]),
                    blanking_distance=float(metadata["LINE_BLANKING"]),
                    max_line_gap=float(metadata["MAX_LINE_GAP"]),
                    max_sample_gap=float(metadata["MAX_SAMPLE_GAP"]))
    if metadata.get("RANGRID_ALGORITHM") and metadata.get("COVERAGE_MASK") != "True":
        check_minimum_curvature(metadata, from_form=False)
        if raw is not None:
            check_minimum_curvature(raw, from_form=True)
        return dict(method="minimum_curvature", tension=float(metadata["RANGRID_TENSION"]),
                    max_iterations=int(metadata["RANGRID_MAX_ITERATIONS"]),
                    blanking_distance=float(metadata["RANGRID_BLANKING"]))
    if raw is not None:
        return settings_from_form(raw)
    raise ValueError(unavailable_settings())


def check_minimum_curvature(parameters, *, from_form):
    from inspect import signature

    defaults = signature(MinimumCurvatureGridder).parameters
    for key, name in (
        ("RANGRID_TOLERANCE", "tolerance"), ("RANGRID_PASS_TOLERANCE", "pass_tolerance"),
        ("RANGRID_SEARCH_RADIUS", "search_radius"), ("RANGRID_DESAMPLE", "desample_factor"),
        ("RANGRID_WEIGHT_POWER", "weighting_power"), ("RANGRID_WEIGHT_SLOPE", "weighting_slope"),
        ("RANGRID_COARSE_GRID", "coarse_grid"), ("RANGRID_AVERAGE", "average_cells"),
    ):
        default = 0 if from_form and name == "coarse_grid" else defaults[name].default
        if key in parameters and not np.isclose(float(parameters[key]), default):
            raise ValueError(unavailable_settings())


def unavailable_settings():
    return text(
        "These gridding settings cannot be reused in the line check. Choose supported settings in the gridding form.",
        "Estos ajustes de grillado no se pueden reutilizar en la prueba de líneas. Elija ajustes compatibles en el formulario de grillado.",
        "Estas configurações de interpolação não podem ser reutilizadas na verificação de linhas. Escolha configurações compatíveis no formulário de interpolação.",
    )


def settings_from_form(raw):
    method = raw["METHOD"]
    if method == 6 and raw.get("CROSS_METHOD") in (1, 3) and not raw.get("LINE_TREND"):
        cross = "cubic" if raw["CROSS_METHOD"] == 3 else "pchip"
        settings = dict(method=f"traverse_{cross}", working_factor=int(raw["WORKING_FACTOR"]),
                        blanking_distance=float(raw["LINE_BLANKING"]), max_line_gap=float(raw["LINE_GAP"]),
                        max_sample_gap=float(raw["SAMPLE_GAP"]))
        if raw.get("GRID_LINE_AZIMUTH", -1) >= 0:
            settings["line_azimuth"] = float(raw["GRID_LINE_AZIMUTH"])
    elif method == 5:
        check_minimum_curvature(raw, from_form=True)
        settings = dict(method="minimum_curvature", tension=float(raw["RANGRID_TENSION"]),
                        max_iterations=int(raw["RANGRID_MAX_ITERATIONS"]),
                        blanking_distance=float(raw["RANGRID_BLANKING"]))
    else:
        raise ValueError(unavailable_settings())
    if raw.get("BOUNDARY") or not QgsVariantUtils.isNull(raw.get("DUMMY_VALUE")) or raw.get("EXCLUDE_LINES"):
        raise ValueError(unavailable_settings())
    settings["cell_size"] = float(raw["CELL_SIZE"])
    settings["divisor"] = 4 + int(raw.get("LINE_SPACING_DIVISOR") or 0)
    return settings


def choose_settings(parent, database, geometry, rows, value, line, method, cell, crs):
    from ..algorithms.survey_gridding import SurveyPointGriddingAlgorithm
    from .channel_gridding_dialog import ChannelGriddingDialog

    descriptor = dict(workspace=str(parent.store.root), database=database, x=geometry.x, y=geometry.y,
                      crs=geometry.crs, value=value, line=line, filters={},
                      versions={row["name"]: row["version_id"] for row in rows})
    algorithm = SurveyPointGriddingAlgorithm(descriptor)
    provider = QgsApplication.processingRegistry().providerById("terraworkbench")
    if provider is not None:
        algorithm.setProvider(provider)
    algorithm.initAlgorithm()
    form = ChannelGriddingDialog(algorithm, parent=parent)
    form.setWindowTitle(text("Gridding settings for the line check", "Ajustes de grillado para la prueba de líneas",
                             "Configurações de interpolação para a verificação de linhas"))
    form.setParameters(dict(METHOD=5 if method == "minimum_curvature" else 6, CELL_SIZE=cell, TARGET_CRS=crs,
                            CROSS_METHOD=1 if method == "traverse_pchip" else 3,
                            WORKING_FACTOR=1 if method == "traverse_pchip" else 4))
    form.runButton().hide()
    form.advanced_button.hide()
    result = {}

    def accept():
        try:
            raw = form.mainWidget().raw_parameters()
            if algorithm.parameterAsCrs(raw, "TARGET_CRS", form.mainWidget().processing_context) != crs:
                raise ValueError(text("Use the same CRS as the line check.", "Use el mismo SRC de la prueba de líneas.",
                                      "Use o mesmo SRC da verificação de linhas."))
            result.update(settings_from_form(raw))
        except (KeyError, ValueError, TypeError) as error:
            form.messageBar().pushWarning(form.windowTitle(), str(error))
            return
        form.accept()

    use = QPushButton(text("Use settings", "Usar ajustes", "Usar configurações"))
    form.buttonBox().addButton(use, QDialogButtonBox.ButtonRole.ActionRole)
    use.clicked.connect(accept)
    try:
        form.exec()
    finally:
        form.mainWidget().stop_preview()
        form.deleteLater()
    return result


def projected_survey_crs(dialog, geometry):
    from qgis.core import Qgis

    for crs in (dialog.target_crs(), QgsCoordinateReferenceSystem(geometry.crs or "")):
        if crs.isValid() and not crs.isGeographic() and crs.mapUnits() == Qgis.DistanceUnit.Meters:
            return crs
    raise ValueError(text("Set a projected CRS in metres for the survey.", "Defina un SRC proyectado en metros.",
                          "Defina um SRC projetado em metros para o levantamento."))
