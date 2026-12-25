"""Run gridding, filtering and sheet export in real QGIS widgets."""

from contextlib import ExitStack
import json
from pathlib import Path
import shutil
import time
from unittest.mock import patch

import numpy as np
from scipy.ndimage import distance_transform_edt
from osgeo import gdal
from qgis.core import QgsApplication, QgsCoordinateReferenceSystem, QgsProject, QgsRasterLayer
from qgis.PyQt.QtWidgets import QMessageBox

from TerraWorkbench.algorithms.survey_gridding import SurveyPointGriddingAlgorithm
from TerraWorkbench.terraworkbench_core import provenance
from TerraWorkbench.terraworkbench_core.spectral import finish_fft_grid, prepare_fft_grid
from TerraWorkbench.ui.channel_gridding_dialog import ChannelGriddingDialog
from TerraWorkbench.ui.evidence_api import capture_widget
from TerraWorkbench.ui.i18n import set_language, text
from TerraWorkbench.ui.workflow_dock import FilterStackDock, PipelineStep

from altiplano_geodesy import SOURCE_CRS
from altiplano_sampling import survey, wide_zone
from altiplano_validation import AZIMUTH, CELL, CONTROLS, EXTENT, OPTIONS

RTE = "reduction_to_equator"
RTP = "reduction_to_pole_igrf"
VD = "fft_derivative_upward"
TGA = "total_gradient_amplitude"
TILT = "tilt"
TILT_NOISE_NT_PER_M = 0.1962698705074818 / CELL


def read(path):
    dataset = gdal.Open(str(path))
    band = dataset.GetRasterBand(1)
    values = band.ReadAsArray().astype(float)
    values[values == band.GetNoDataValue()] = np.nan
    return values, dataset.GetGeoTransform(), dataset.GetProjection(), band.GetUnitType()


def write(path, values, reference, unit):
    _, transform, crs, _ = reference
    dataset = gdal.GetDriverByName("GTiff").Create(
        str(path), values.shape[1], values.shape[0], 1, gdal.GDT_Float32,
        ["COMPRESS=DEFLATE"],
    )
    dataset.SetGeoTransform(transform)
    dataset.SetProjection(crs)
    band = dataset.GetRasterBand(1)
    band.SetUnitType(unit)
    band.SetNoDataValue(float("nan"))
    band.WriteArray(values)
    dataset.FlushCache()
    return path


def ready_grid(path, reference, pad):
    """Extend only inputs for the two derivatives without FFT edge controls."""
    values, transform, crs, unit = reference
    _, state = prepare_fft_grid(values, -1, pad, 0)
    rows, columns = state["padding_cells"]
    px, py = transform[1], transform[5]
    valid = np.pad(np.isfinite(values), ((rows, rows), (columns, columns)))
    distance, indices = distance_transform_edt(~valid, sampling=(abs(py), px),
                                               return_indices=True)
    padded = np.pad(values, ((rows, rows), (columns, columns)))
    extension = padded[tuple(indices)]
    taper = np.cos(np.minimum(distance / 6000.0, 1) * np.pi / 2) ** 2
    origin = (transform[0] - columns * px, px, 0, transform[3] - rows * py, 0, py)
    return write(path, extension * taper, (values, origin, crs, unit), "nT"), state


def residual_grid(reference):
    residual, state = prepare_fft_grid(reference[0], 1, 0, 0)
    residual[state["missing"]] = np.nan
    return residual


def interior_grid(values):
    valid = np.isfinite(values)
    edge = distance_transform_edt(np.pad(valid, 1))[1:-1, 1:-1] * CELL
    return np.where(edge > 4500, values, np.nan)


def dense_interior(reference, csv):
    values, transform, _, _ = reference
    west, dx, _, north, _, dy = transform
    _, centers = survey(csv)
    x = west + (np.arange(values.shape[1]) + .5) * dx
    y = north + (np.arange(values.shape[0]) + .5) * dy
    return np.isfinite(interior_grid(values)) & ~wide_zone(x[None], y[:, None], centers)


def prepare_derivatives(grid, rte, output, csv=None):
    reference = read(grid)
    transformed = read(rte)
    if (reference[0].shape != transformed[0].shape or reference[1:3] != transformed[1:3]
            or not np.array_equal(np.isfinite(reference[0]), np.isfinite(transformed[0]))):
        raise ValueError("RTE and MAG_TOTCOR must have identical extent, CRS and NoData.")
    residual = residual_grid(reference)
    write(output / "residual-interior.tif", interior_grid(residual), reference, "nT")
    if csv:
        write(output / "support-500m.tif", np.where(dense_interior(reference, csv), 1., np.nan),
              reference, "1")
    ready_grid(output / "fft-residual-75.tif", (residual, *reference[1:]), 75)
    ready_grid(output / "fft-rte-75.tif", transformed, 75)


def crop_derivative(grid, filtered, output, csv=None, tga_grid=None):
    reference = read(grid)
    derivative = read(filtered)
    _, state = prepare_fft_grid(reference[0], -1, 75, 0)
    rows, columns = state["padding_cells"]
    height, width = reference[0].shape
    west, dx, _, north, _, dy = reference[1]
    expected = (west - columns * dx, dx, 0., north - rows * dy, 0., dy)
    if (derivative[0].shape != (height + 2*rows, width + 2*columns)
            or derivative[1] != expected or derivative[2] != reference[2]):
        raise ValueError("The derivative is not aligned with the expected padded grid.")
    unit = "°" if "tilt" in filtered.stem.lower() else derivative[3]
    values = finish_fft_grid(derivative[0], state, False)
    if csv:
        allowed = dense_interior(reference, csv)
        if tga_grid:
            tga, transform, crs, _ = read(tga_grid)
            if tga.shape != values.shape or transform != reference[1] or crs != reference[2]:
                raise ValueError("TGA must align with the cropped Tilt angle grid.")
            allowed &= tga > TILT_NOISE_NT_PER_M
            unit = "°"
        values = np.where(allowed, values, np.nan)
    write(output / filtered.name, values, reference, unit)


def wait_for(signal_results):
    deadline = time.monotonic() + 180
    while not signal_results and time.monotonic() < deadline:
        QgsApplication.processEvents()
        time.sleep(0.03)
    if not signal_results or not signal_results[0][0]:
        raise RuntimeError(f"QGIS widget run failed: {signal_results}")


def run_products(args, store, database, record, translate, metrics):
    from processing.core.Processing import Processing
    from TerraWorkbench.qgis_plugin.provider import TerraWorkbenchProvider

    Processing.initialize()
    project = QgsProject.instance()
    versions = {row["name"]: row["version_id"] for row in store.channels(database)}
    descriptor = dict(workspace=str(store.root), database=database, crs=SOURCE_CRS,
                      x="LON", y="LAT", line="LINEID", date_field="DATE",
                      value="MAG_TOTCOR", filters={}, versions=versions)
    west, south, east, north = EXTENT
    output = args.work / "host"
    output.mkdir()
    crs = project.crs()
    _, inc, dec = metrics["model"]["dates"]["19910712"]["site_F_I_D"]
    angular = dict(FIELD_MODE=0, INCLINATION=round(inc, 2), DECLINATION=round(dec, 2))
    tilt = dict(VERTICAL_POSITIVE=1, HORIZONTAL_METHOD=2, LOWPASS=0)

    def fft(margin):
        return dict(FFT_DETREND_ORDER=1, FFT_PADDING_PERCENT=margin,
                    FFT_TAPER_PERCENT=100, FFT_RESTORE_TREND=0)

    def shot(widget, language, stem, width, height):
        path = args.output / f"altiplano-{language}-{stem}.png"
        capture_widget(widget, path, width=width, height=height)
        record(path, language)

    def layer(path, name):
        result = QgsRasterLayer(str(path), name)
        if not result.isValid():
            raise RuntimeError(f"Cannot load {name}")
        project.addMapLayer(result)
        return result

    def run_stack(source, name, parameters, key, folder, language, capture=False):
        dock = FilterStackDock()
        dock.layer_combo.setCurrentIndex(dock.layer_combo.findData(source.id()))
        dock._load_recipe_steps([PipelineStep(f"terraworkbench:{name}", parameters)])
        dock.output_directory.setText("0530-004")
        dock.show_step_parameters(0)
        if capture:
            # The installed manual uses this historical filename for the Tilt form.
            stem = "tilt-rte" if name == TILT else key
            shot(dock.inspector, language, f"{stem}-settings", 900, 520)
        dock.output_directory.setText(str(folder))

        def fail(*params):
            raise RuntimeError(params[-1])

        with ExitStack() as stack:
            stack.enter_context(patch.object(QMessageBox, "information", return_value=QMessageBox.StandardButton.Ok))
            for message in ("critical", "warning"):
                stack.enter_context(patch.object(QMessageBox, message, side_effect=fail))
            dock.run_stack()
        paths = [Path(stage["path"]) for stage in dock.last_stages[1:]]
        if len(paths) != 1:
            raise RuntimeError(f"Incorrect number of workflow outputs for {key}")
        shutil.copyfile(dock.last_recipe, folder / "recipes" / f"{key}.json")
        dock.close()
        return read(paths[0])[0], provenance.read_raster_history(paths[0])

    comparison = {}
    languages = (args.language,)
    with np.load(args.run / "validation-grids.npz") as baseline:
        core = baseline["cubic"][::-1]
    for language in languages:
        set_language(language)
        translate(language)
        provider = TerraWorkbenchProvider()
        QgsApplication.processingRegistry().addProvider(provider)
        folder = output / language
        folder.mkdir()
        configured = SurveyPointGriddingAlgorithm(descriptor)
        configured.setProvider(provider)
        configured.initAlgorithm()
        dialog = ChannelGriddingDialog(configured)
        settings = dict(
            METHOD=6, CELL_SIZE=CELL, TARGET_CRS=crs,
            EXTENT=f"{west},{east},{south},{north} [EPSG:32719]",
            EXCLUDE_LINES=",".join(map(str, CONTROLS)), CROSS_METHOD=3, WORKING_FACTOR=4,
            GRID_LINE_AZIMUTH=AZIMUTH, LINE_BLANKING=OPTIONS["blanking_distance"],
            LINE_TREND=False, SAMPLE_GAP=OPTIONS["max_sample_gap"], LINE_GAP=OPTIONS["max_line_gap"],
        )
        dialog.setParameters(dict(settings, OUTPUT="MAG_TOTCOR.tif"))
        dialog.mainWidget().stop_preview()
        shot(dialog, language, "grid", 1090, 1000)
        grid_path = store.root / "mag_totcor.tif"
        dialog.setParameters(dict(settings, OUTPUT=str(grid_path)))
        signals = []
        dialog.algorithmFinished.connect(lambda ok, result: signals.append((ok, result)))
        original_grid = SurveyPointGriddingAlgorithm._grid

        def checked_grid(algorithm, parameters, context, feedback, destination):
            expected = project.transformContext().calculateCoordinateOperation(
                QgsCoordinateReferenceSystem(SOURCE_CRS), crs)
            actual = context.transformContext().calculateCoordinateOperation(
                QgsCoordinateReferenceSystem(SOURCE_CRS), crs)
            print("Grid Processing context:", repr(actual), flush=True)
            if not expected or actual != expected:
                raise RuntimeError("The grid did not receive the configured datum operation.")
            return original_grid(algorithm, parameters, context, feedback, destination)

        with patch.object(SurveyPointGriddingAlgorithm, "_grid", checked_grid):
            dialog.runAlgorithm()
            wait_for(signals)
        dialog.close()
        reference = read(grid_path)
        if reference[1] != (west, CELL, 0., north, 0., -CELL):
            raise ValueError(f"Unexpected output geotransform: {reference[1]}")
        if not np.array_equal(np.isfinite(core), np.isfinite(reference[0])):
            raise ValueError("QGIS gridding and Core support differ")
        diff = float(np.nanmax(abs(core - reference[0])))
        if diff > .005:
            raise ValueError(f"QGIS gridding and Core differ by {diff} nT")
        history = provenance.read_raster_history(grid_path)
        if not history:
            raise ValueError("The Altiplano grid has no processing history.")
        store.record_processing_result(database, {
            "algorithm": configured.id(),
            "input": {"value": descriptor["value"]},
            "input_versions": {key: versions[key] for key in
                               (descriptor["value"], descriptor["x"], descriptor["y"], descriptor["line"])},
            "parameters": {**settings, "TARGET_CRS": crs.authid()},
        }, {"OUTPUT": grid_path.relative_to(store.root).as_posix()})
        comparison[language] = dict(mask_matches=True, max_abs_nt=diff)
        if args.grid_only:
            break

        (folder / "recipes").mkdir()
        raw = layer(grid_path, "0530-004 · MAG_TOTCOR")
        residual = residual_grid(reference)
        residual_history = provenance.document({"name": "Residual"}, [
            provenance.step("filter", "Remove planar trend", "terraworkbench:remove_planar_trend",
                            parameters={"degree": 1}),
        ], parents=[history])
        products = {"residual": residual}
        histories = {"residual": residual_history}
        margins = (75, 50) if language == "es" else (75,)
        for margin in margins:
            suffix = "" if margin == 75 else "-50"
            for key, name, params in (
                ("rte", RTE, dict(angular, MAX_GAIN=100)),
                ("rtp8", RTP, dict(angular, MAX_GAIN=8, PRESERVE_MEAN=0)),
                ("rtp", RTP, dict(angular, MAX_GAIN=1e6, PRESERVE_MEAN=0)),
                ("1vd", VD, {"ORDER": 1}),
            ):
                products[key + suffix], histories[key + suffix] = run_stack(
                    raw, name, dict(params, **fft(margin)), key + suffix, folder, language)

            for stem, values, names in (
                ("residual", residual, (("tilt-residual", TILT, tilt), ("tga", TGA, {}))),
                ("rte", products["rte" + suffix], (("tilt-rte", TILT, tilt),)),
            ):
                path, state = ready_grid(folder / f"fft-{stem}-{margin}.tif",
                                         (values, *reference[1:]), margin)
                parent_history = histories["residual" if stem == "residual" else "rte" + suffix]
                provenance.write_sidecar(path, provenance.document({"name": stem}, [
                    provenance.step("filter", "FFT edge extension", "terraworkbench:prepare_fft_grid",
                                    parameters={"padding_percent": margin, "taper_m": 6000}),
                ], parents=[parent_history]))
                padded = layer(path, f"0530-004 · {stem.upper()} · {margin}%")
                for key, name, params in names:
                    result, histories[key + suffix] = run_stack(padded, name, params, key + suffix, folder, language,
                                       capture=key == "tilt-residual" and not suffix)
                    products[key + suffix] = finish_fft_grid(result, state, False)

        for key, values in products.items():
            unit = "°" if key.startswith("tilt") else "nT/m" if key.startswith(("1vd", "tga")) else "nT"
            write(folder / f"{key}.tif", values, reference, unit)
        # Publish only the common inspected interior. Keep the full masked products for review.
        sheet_source = write(folder / "residual-interior.tif",
                             interior_grid(residual), reference, "nT")
        export_sheet(sheet_source, folder, language, args.output, record)
        project.removeAllMapLayers()
        QgsApplication.processingRegistry().removeProvider(provider)
    (output / "core-interface.json").write_text(json.dumps(comparison, indent=2), encoding="utf-8")


def export_sheet(source, folder, language, output, record):
    from processing.gui.AlgorithmDialog import AlgorithmDialog

    path = folder / "NOAA NCEI G01285 - residual.tif"
    shutil.copyfile(source, path)
    result = QgsRasterLayer(str(path), text("Residual field", "Campo residual", "Campo residual"))
    QgsProject.instance().addMapLayer(result)
    algorithm = QgsApplication.processingRegistry().createAlgorithmById("terraworkbench:export_map_sheet")
    title = text("Altiplano 0530-004 · Residual field",
                 "Altiplano 0530-004 · Campo residual",
                 "Altiplano 0530-004 · Campo residual")
    dialog = AlgorithmDialog(algorithm)
    dialog.setParameters({"INPUT": result, "TITLE": title, "OUTPUT": "0530-004.png"})
    form = output / f"altiplano-{language}-export.png"
    capture_widget(dialog, form, width=950, height=700)
    record(form, language)
    sheet = output / f"altiplano-{language}-sheet.png"
    dialog.setParameters({"INPUT": result, "TITLE": title, "OUTPUT": str(sheet)})
    signals = []
    dialog.algorithmFinished.connect(lambda ok, data: signals.append((ok, data)))
    dialog.runAlgorithm()
    wait_for(signals)
    record(sheet, language)
    dialog.close()

