"""Editable campaign layouts and explicit export through the QGIS layout engine."""

from hashlib import sha256
import json
from math import floor, isfinite, log10
from pathlib import Path

from qgis.PyQt.QtGui import QFont
from qgis.core import (
    QgsLayoutExporter,
    QgsLayoutItemLabel,
    QgsLayoutItemLegend,
    QgsLayoutItemMap,
    QgsLayoutItemPage,
    QgsLayoutItemScaleBar,
    QgsLayoutPoint,
    QgsLayoutSize,
    QgsLegendStyle,
    QgsPrintLayout,
    QgsUnitTypes,
)

from .crs_utils import require_metre_projected_crs
from ..ui.i18n import translate


PROPERTY = "terraworkbench/campaign_layout"
KINDS = ("grid", "qc", "interpretation", "inversion")


def template_names():
    return [
        translate("Grid map"),
        translate("Quality control map"),
        translate("Interpretation map"),
        translate("Inversion report"),
    ]


def inversion_metrics(path):
    """Extract only reportable values from an existing inversion summary."""
    source = Path(path)
    payload = source.read_bytes()
    data = json.loads(payload)
    if not isinstance(data, dict):
        raise ValueError(translate("Select a valid inversion summary JSON."))
    history = data.get("convergence_history") or []
    metrics = {
        key: data.get(key)
        for key in (
            "inversion",
            "observations",
            "normalized_rms",
            "iterations_requested",
            "iterations_completed",
            "stop_reason",
        )
    }
    diagnostics = data.get("solver_diagnostics") or {}
    metrics["target_reached"] = diagnostics.get("target_reached")
    metrics["iteration_limit_reached"] = diagnostics.get("iteration_limit_reached")
    metrics["gravity_normalized_rms"] = data.get("gravity_normalized_rms")
    metrics["magnetic_normalized_rms"] = data.get("magnetic_normalized_rms")
    metrics["phi_d_initial"] = history[0].get("phi_d") if history else None
    metrics["phi_d_final"] = history[-1].get("phi_d") if history else None
    if not any(
        metrics[key] is not None
        for key in (
            "normalized_rms",
            "gravity_normalized_rms",
            "magnetic_normalized_rms",
            "phi_d_final",
        )
    ):
        raise ValueError(translate("Select a valid inversion summary JSON."))
    metrics["summary_sha256"] = sha256(payload).hexdigest()
    return metrics


def _place(layout, item, x, y, width=None, height=None):
    layout.addLayoutItem(item)
    item.attemptMove(QgsLayoutPoint(x, y))
    if width is not None:
        item.attemptResize(QgsLayoutSize(width, height))


def _label(layout, item_id, text, x, y, width, height, points=10):
    label = QgsLayoutItemLabel(layout)
    label.setId(item_id)
    label.setText(text)
    label.setFont(QFont("Arial", points))
    _place(layout, label, x, y, width, height)


def _interval(span):
    scale = 10 ** floor(log10(span))
    return max(value * scale for value in (1, 2, 5) if value * scale <= span)


def create_campaign_layout(
    project, layers, kind, title, credits, licence, chain, metrics=None
):
    """Add an editable one-page layout after validating its required inputs."""
    if (
        project is None
        or not layers
        or any(layer.id() not in project.mapLayers() for layer in layers)
    ):
        raise ValueError(
            translate("Choose layers already loaded in the current project.")
        )
    if not all(value.strip() for value in (title, credits, licence, chain)):
        raise ValueError(
            translate("Enter a title, credits, data licence and processing history.")
        )
    if project.layoutManager().layoutByName(title) is not None:
        raise ValueError(translate("A layout with that name already exists."))
    background = layers[-1]
    crs = background.crs()
    require_metre_projected_crs(crs.toWkt(), "Campaign layout")
    extent = background.extent()
    if extent.isEmpty() or not all(
        isfinite(value) for value in (extent.width(), extent.height())
    ):
        raise ValueError(translate("The last layer must have a finite map extent."))
    if kind == "inversion" and metrics is None:
        raise ValueError(translate("Select a valid inversion summary JSON."))

    layout = QgsPrintLayout(project)
    layout.initializeDefaults()
    layout.setName(title)
    layout.pageCollection().pages()[0].setPageSize("A4", QgsLayoutItemPage.Orientation.Landscape)
    heading = template_names()[KINDS.index(kind)]
    _label(layout, "title", title, 12, 7, 270, 12, 17)
    _label(layout, "template", heading, 12, 19, 270, 8, 10)
    map_item = QgsLayoutItemMap(layout)
    map_item.setId("map")
    _place(layout, map_item, 18, 36, 186, 125)
    map_item.setCrs(crs)
    map_item.setLayers(layers)
    map_item.setKeepLayerSet(True)
    map_item.setFrameEnabled(True)
    map_item.zoomToExtent(extent)
    interval = _interval(map_item.extent().width() / 5)
    grid = map_item.grid()
    grid.setEnabled(True)
    grid.setIntervalX(interval)
    grid.setIntervalY(interval)
    grid.setAnnotationEnabled(True)
    grid.setAnnotationPrecision(max(0, -floor(log10(interval))))
    grid.setAnnotationFont(QFont("Arial", 7))

    legend = QgsLayoutItemLegend(layout)
    legend.setId("legend")
    legend.setTitle(translate("Legend"))
    legend.setLinkedMap(map_item)
    legend.setAutoUpdateModel(False)
    root = legend.model().rootGroup()
    root.removeAllChildren()
    for layer in layers:
        root.addLayer(layer)
    legend.rstyle(QgsLegendStyle.Style.Title).setFont(QFont("Arial", 11))
    for style in (
        QgsLegendStyle.Style.Group,
        QgsLegendStyle.Style.Subgroup,
        QgsLegendStyle.Style.SymbolLabel,
    ):
        legend.rstyle(style).setFont(QFont("Arial", 8))
    _place(layout, legend, 219, 45, 66, 53)
    _label(layout, "north", translate("↑ Grid north"), 219, 32, 65, 10)
    _label(layout, "crs", crs.authid() or crs.description(), 140, 169, 64, 10)

    bar = QgsLayoutItemScaleBar(layout)
    bar.setId("scale")
    bar.setStyle("Single Box")
    bar.setLinkedMap(map_item)
    bar.applyDefaultSize()
    bar.setUnits(QgsUnitTypes.DistanceUnit.DistanceMeters)
    bar.setUnitsPerSegment(interval)
    bar.setNumberOfSegments(2)
    bar.setNumberOfSegmentsLeft(0)
    bar.setUnitLabel("m")
    _place(layout, bar, 18, 170)

    if metrics is not None:

        def value(key):
            datum = metrics[key]
            if isinstance(datum, float):
                return f"{datum:.4g}"
            return datum if datum is not None else translate("Unavailable")

        fit = translate("Normalized RMS: {rms}").format(rms=value("normalized_rms"))
        iterations = translate("Iterations: {done} / {total}").format(
            done=value("iterations_completed"), total=value("iterations_requested")
        )
        misfit = translate("Misfit φd: {start} → {end}").format(
            start=value("phi_d_initial"), end=value("phi_d_final")
        )
        if (
            metrics["gravity_normalized_rms"] is not None
            or metrics["magnetic_normalized_rms"] is not None
        ):
            fit = translate(
                "nRMS (gravity / magnetics): {gravity} / {magnetics}"
            ).format(
                gravity=value("gravity_normalized_rms"),
                magnetics=value("magnetic_normalized_rms"),
            )
        reason = value("stop_reason")
        if not metrics["stop_reason"]:
            if metrics["target_reached"] is True:
                reason = translate("Fit target reached")
            elif metrics["iteration_limit_reached"] is True:
                reason = translate("Iteration limit reached")
        stop = translate("Stop reason: {reason}").format(reason=reason)
        _label(
            layout,
            "fit",
            "\n".join((fit, iterations, misfit, stop)),
            219,
            116,
            69,
            50,
            8,
        )
    footer = "\n".join(
        (
            translate("Credits: {text}").format(text=credits),
            translate("Data licence: {text}").format(text=licence),
            translate("Processing: {text}").format(text=chain),
        )
    )
    _label(layout, "provenance", footer, 12, 182, 274, 23, 8)

    record = {
        "template": kind,
        "crs": crs.authid() or crs.toWkt(),
        "layers": [layer.name() for layer in layers],
        "inversion": metrics,
    }
    layout.setCustomProperty(
        PROPERTY, json.dumps(record, ensure_ascii=False, allow_nan=False)
    )
    if not project.layoutManager().addLayout(layout):
        raise ValueError(translate("Could not add the layout to the project."))
    return layout


def export_campaign_layout(layout, folder, extension):
    """Reserve a new directory and write a portable single-page document."""
    raw = layout.customProperty(PROPERTY, "")
    if not raw or layout.pageCollection().pageCount() != 1:
        raise ValueError(
            translate("Select a single-page TerraWorkbench campaign layout.")
        )
    manifest = json.loads(raw)
    destination = Path(folder)
    destination.mkdir(parents=True, exist_ok=False)
    output = destination / f"layout.{extension}"
    exporter = QgsLayoutExporter(layout)
    if extension == "png":
        settings = QgsLayoutExporter.ImageExportSettings()
        settings.dpi = 180
        settings.exportMetadata = False
        result = exporter.exportToImage(str(output), settings)
    else:
        result = exporter.exportToPdf(
            str(output), QgsLayoutExporter.PdfExportSettings()
        )
    if result != QgsLayoutExporter.ExportResult.Success:
        raise OSError(translate("QGIS could not export the layout."))
    map_item = layout.itemById("map")
    if isinstance(map_item, QgsLayoutItemMap):
        crs = map_item.crs()
        manifest.update(
            crs=crs.authid() or crs.toWkt(),
            layers=[layer.name() for layer in map_item.layers()],
        )
    manifest.update(
        scope="layout_document_and_manifest_only; no_project_or_source_data",
        layout=layout.name(),
        file=output.name,
        sha256=sha256(output.read_bytes()).hexdigest(),
        labels={
            name: layout.itemById(name).text()
            for name in ("title", "provenance", "fit")
            if isinstance(layout.itemById(name), QgsLayoutItemLabel)
        },
    )
    path = destination / "manifest.json"
    with path.open("x", encoding="utf-8") as stream:
        json.dump(manifest, stream, ensure_ascii=False, allow_nan=False, indent=2)
    return str(output), str(path)
