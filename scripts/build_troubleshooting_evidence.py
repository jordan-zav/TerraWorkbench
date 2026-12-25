"""Reproduce the symptom guide with QGIS and original CC0 synthetic inputs.

Run with QGIS Python and --output NEW_DIRECTORY. Supply --packages DIRECTORY
for optional packages installed outside QGIS. The output includes an isolated
profile, the input CSV, evidence PNGs, and the numerical provenance JSON.
"""

import argparse
import hashlib
from importlib.metadata import version
import importlib.util
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rms(values):
    return float(np.sqrt(np.nanmean(np.asarray(values) ** 2)))


def raster_capture(out, name, position, grid, limits, cell):
    """Render an actual QGIS raster with fixed symbology and transparent NoData."""
    from osgeo import gdal, osr
    from qgis.PyQt.QtCore import QSize
    from qgis.PyQt.QtGui import QColor
    from qgis.core import (
        QgsColorRampShader, QgsMapRendererSequentialJob, QgsMapSettings,
        QgsRasterLayer, QgsRasterShader, QgsSingleBandPseudoColorRenderer,
    )

    work = out / "rasters"
    work.mkdir(exist_ok=True)
    path = work / f"{name}-{position}.tif"
    rows, columns = grid.shape
    dataset = gdal.GetDriverByName("GTiff").Create(
        str(path), columns, rows, 1, gdal.GDT_Float32
    )
    spatial = osr.SpatialReference()
    spatial.ImportFromEPSG(32718)
    dataset.SetProjection(spatial.ExportToWkt())
    dataset.SetGeoTransform((280000, cell, 0, 8660000, 0, -cell))
    band = dataset.GetRasterBand(1)
    band.SetNoDataValue(-9999)
    band.WriteArray(np.where(np.isfinite(grid), grid, -9999)[::-1])
    band = None
    dataset = None

    layer = QgsRasterLayer(str(path), name)
    assert layer.isValid()
    lo, hi = limits
    color = QgsColorRampShader(lo, hi)
    colors = ("#2166ac", "#f7f7f7", "#b2182b")
    color.setColorRampItemList([
        QgsColorRampShader.ColorRampItem(value, QColor(shade))
        for value, shade in zip((lo, (lo + hi) / 2, hi), colors, strict=True)
    ])
    shader = QgsRasterShader(lo, hi)
    shader.setRasterShaderFunction(color)
    layer.setRenderer(QgsSingleBandPseudoColorRenderer(layer.dataProvider(), 1, shader))
    settings = QgsMapSettings()
    settings.setLayers([layer])
    settings.setExtent(layer.extent())
    settings.setOutputSize(QSize(360, 360))
    settings.setBackgroundColor(QColor("white"))
    job = QgsMapRendererSequentialJob(settings)
    job.start()
    job.waitForFinished()
    assert not job.errors(), job.errors()
    image_path = work / f"{name}-{position}.png"
    assert job.renderedImage().save(str(image_path))
    return image_path



def panel_letter(ax, index):
    """Identify panels with letters cited by the captions."""
    ax.set_title("ABC"[index], loc="left", fontsize=10, fontweight="bold")


def canvas(out, name, panels, *, maps=False, limits=None, cell=25, axes_units=("", ""), unit=""):
    """Render tested outputs with a common scale, in failure-to-fix order.

    Labels are symbols and units only, so the three languages share each image.
    """
    import matplotlib
    matplotlib.use("Agg")
    from matplotlib import pyplot as plt

    fig, axes = plt.subplots(1, len(panels), figsize=(3.6 * len(panels) + 0.6 * maps, 3.2),
                             layout="constrained")
    axes = np.atleast_1d(axes)
    for i, (ax, values) in enumerate(zip(axes, panels, strict=True)):
        panel_letter(ax, i)
        if maps:
            rows, columns = values.shape
            ax.imshow(plt.imread(raster_capture(out, name, i, values, limits, cell)),
                      extent=(0, columns * cell, 0, rows * cell))
            ax.set(xlabel="E (m)", ylabel="N (m)" if i == 0 else "")
            ax.tick_params(labelsize=8)
        else:
            for j, curve in enumerate(values):
                ax.plot(*curve, color=("#00728a", "#bc5227", "#484791")[j],
                        linewidth=1.7, linestyle=("-", (0, (4, 2)), ":")[j])
            ax.set(xlabel=axes_units[0], ylabel=axes_units[1] if i == 0 else "")
            ax.ticklabel_format(useOffset=False, style="plain")
            ax.locator_params(axis="x", nbins=4)
            if limits:
                ax.set_ylim(*limits)
            ax.grid(alpha=0.23)
            ax.tick_params(labelsize=8)
    if maps:
        from matplotlib.cm import ScalarMappable
        from matplotlib.colors import LinearSegmentedColormap, Normalize
        ramp = LinearSegmentedColormap.from_list("map", ("#2166ac", "#f7f7f7", "#b2182b"))
        bar = fig.colorbar(ScalarMappable(Normalize(*limits), ramp), ax=list(axes), shrink=0.85)
        bar.ax.tick_params(labelsize=8)
        bar.ax.set_title(unit, fontsize=9)
    fig.savefig(out / f"{name}.png", dpi=135, metadata={"Software": "TerraWorkbench"})
    plt.close(fig)


def import_columns(app, out, source):
    from TerraWorkbench.ui.i18n import set_language
    from TerraWorkbench.ui.text_import_dialog import TextImportDialog
    from qgis.core import QgsCoordinateReferenceSystem
    from terraworkbench_core.survey_text_import import parsed_rows

    result = {}
    for language in ("es", "en", "pt"):
        set_language(language)
        dialog = TextImportDialog(source)
        dialog.crs.setCrs(QgsCoordinateReferenceSystem("EPSG:32718"))
        dialog.show()
        counts = []
        for state, delimiter in (("bad", "\t"), ("fixed", ";")):
            dialog.delimiter.setCurrentIndex(dialog.delimiter.findData(delimiter))
            dialog.decimal.setCurrentIndex(dialog.decimal.findText(","))
            dialog.suggest()
            assert dialog.refresh_preview(), dialog.status.text()
            app.processEvents()
            counts.append(dialog.sample.columnCount())
            assert dialog.grab().save(str(out / f"columns-{language}-{state}.png"))
        assert counts == [1, 3], counts
        dialog.accept()
        assert dialog.options is not None
        rows = list(parsed_rows(source, dialog.options))
        assert [row[-1][2] for row in rows] == [4.25, 4.5], rows
        dialog.close()
        result[language] = counts
    return result


def crs_case(out):
    from qgis.core import (
        QgsCoordinateReferenceSystem, QgsCoordinateTransform, QgsPointXY, QgsProject,
    )

    source, target, wrong_zone = "EPSG:24878", "EPSG:32718", "EPSG:32719"
    context = QgsProject.instance()
    reference_e = 280000.0 + np.arange(9) * 90
    reference_n = 8660000.0 + np.sin(np.arange(9) / 2) * 110

    def transform_xy(x, y, label, destination):
        transform = QgsCoordinateTransform(
            QgsCoordinateReferenceSystem(label), QgsCoordinateReferenceSystem(destination), context
        )
        points = [transform.transform(QgsPointXY(a, b)) for a, b in zip(x, y, strict=True)]
        return np.array([(pt.x(), pt.y()) for pt in points]).T

    e, n = transform_xy(reference_e, reference_n, target, source)
    reference = np.array((reference_e, reference_n))
    datum = np.array((e, n))
    zone = transform_xy(e, n, wrong_zone, target)
    fixed = transform_xy(e, n, source, target)
    datum_error = rms(np.linalg.norm(datum - reference, axis=0))
    zone_error = rms(np.linalg.norm(zone - reference, axis=0))
    fixed_error = rms(np.linalg.norm(fixed - reference, axis=0))
    assert 50 < datum_error < 1000 and zone_error > 100000 and fixed_error < 0.1, (
        datum_error, zone_error, fixed_error
    )
    canvas(out, "datum", [(reference, datum), (reference, fixed)], axes_units=("E (m)", "N (m)"))
    canvas(out, "zone", [(reference, zone), (reference, fixed)], axes_units=("E (m)", "N (m)"))
    return dict(source=source, target=target, wrong_zone=wrong_zone,
                datum_rms_m=datum_error, zone_rms_m=zone_error, fixed_rms_m=fixed_error)


def spectral_cases(out):
    from terraworkbench_core import spectral as sp
    from terraworkbench_core.microlevel import microlevel_grid

    row, col = np.indices((72, 72))
    shape = np.exp(-((col - 37) ** 2 + (row - 35) ** 2) / 140)
    cell = 25
    stripe = 0.35 * np.sin(2 * np.pi * col / 8)
    before = shape + stripe
    after, correction = microlevel_grid(before, cell, cell, 0, 400, 1200)
    assert rms(after - shape) < 0.1 * rms(stripe)
    canvas(out, "stripes", [before, after], maps=True, limits=(-0.4, 1.3))

    ramp = (col / 28) + shape
    fft_outputs = []
    for detrend, padding in ((-1, 0), (1, 25)):
        values, state = sp.prepare_fft_grid(ramp, detrend, padding, 100)
        *_, radial = sp.frequency_grid(values.shape, cell, cell)
        fft_outputs.append(sp.finish_fft_grid(sp.apply_transfer(values, radial), state, False))
    edge = (col < 5) | (col > 66)
    fft_error = [rms(grid[edge]) for grid in fft_outputs]
    assert fft_error[1] < 0.15 * fft_error[0]
    canvas(out, "fft", fft_outputs, maps=True, limits=(-0.016, 0.016))

    east, north, radial = sp.frequency_grid(shape.shape, cell, cell)
    distance = np.hypot(row - 35, col - 37)
    compact = np.exp(-distance**2 / 3)
    ring_cutoff = 175
    ring_grids = [
        sp.apply_transfer(compact, sp.ideal_bandpass(radial, 50000, ring_cutoff)),
        sp.apply_transfer(compact, sp.butterworth_lowpass(radial, ring_cutoff, 2)),
    ]
    ring_rms = [rms(grid[(distance > 9) & (distance < 27)]) for grid in ring_grids]
    assert ring_rms[1] < 0.1 * ring_rms[0]
    canvas(out, "fft-ringing", ring_grids, maps=True, limits=(-0.045, 0.045))
    source = sp.magnetic_direction_factor(east, north, radial, 4, 0) ** 2
    observed = sp.apply_transfer(shape, source)
    noise = 0.002 * np.sin(2 * np.pi * col / 9) + 0.001 * np.cos(2 * np.pi * (col + row) / 18)
    outputs = []
    errors = []
    for target in (90, 0):
        transfer = sp.magnetic_field_transform(east, north, radial, 4, 0, target, 0)
        outputs.append(sp.apply_transfer(observed + noise, transfer))
        expected = sp.apply_transfer(
            shape, sp.magnetic_direction_factor(east, north, radial, target, 0) ** 2
        )
        errors.append(rms(outputs[-1] - expected))
    assert errors[1] < 0.2 * errors[0]
    canvas(out, "rtp", outputs, maps=True, limits=(-0.6, 0.6))

    field = shape + 0.055 * np.cos(np.pi * col)
    tilts = [
        sp.tilt_from_prepared_grid(field, east, north, radial, cell, cell,
                                   central_xy=True, cutoff=cutoff)
        for cutoff in (0, 250)
    ]
    feature_mask = shape > 0.06
    extreme = [float(np.mean(np.abs(grid[feature_mask]) > 70)) for grid in tilts]
    assert extreme[1] < 0.4 * extreme[0]
    canvas(out, "tilt", [np.where(feature_mask, grid, np.nan) for grid in tilts],
           maps=True, limits=(-90, 90), unit="°")
    return dict(
        stripes=dict(cell_m=cell, azimuth=0, across_m=400, along_m=1200,
                     input_rms=rms(stripe), output_rms=rms(after - shape),
                     correction_rms=rms(correction)),
        fft=dict(padding_percent=[0, 25], taper_percent=100, detrend=[-1, 1], edge_rms=fft_error,
                 ringing_cutoff_m=ring_cutoff, ringing_rms=ring_rms),
        rtp=dict(source_inclination=4, declination=0, max_gain=100, targets=[90, 0], rms=errors),
        tilt=dict(cutoff_m=[0, 250], angle_limit=70, feature_mask_minimum=0.06, extreme_fraction=extreme),
    )


def grid_case(out):
    from terraworkbench_core.gridding_methods import DistanceGridder

    x, y = np.meshgrid(np.arange(0, 101, 2), np.arange(0, 101, 2))
    query = np.column_stack((x.ravel(), y.ravel()))
    observed = (x % 20 == 0) & (y % 4 == 0)
    feature = np.exp(-((x - 52) ** 2 + (y - 52) ** 2) / 330)
    gridder = DistanceGridder(np.column_stack((x[observed], y[observed])), feature[observed])
    parameters = [(4, 4, 2), (32, 50, 0.5), (4, 12, 2)]
    grids = [gridder.evaluate(query, *args, np.nan).reshape(x.shape) for args in parameters]
    missing = [float(np.mean(~np.isfinite(grid))) for grid in grids]
    peaks = [float(np.nanmax(grid[~observed])) for grid in grids]
    assert missing[0] > 0.4 and missing[2] == 0 and peaks[2] > peaks[1] * 1.2
    canvas(out, "grid", grids, maps=True, limits=(0, 1), cell=2)
    return dict(parameters=parameters, missing_fraction=missing, unobserved_peak=peaks)


def field_cases(out):
    from terraworkbench_core.geomagnetism import igrf_field
    from terraworkbench_core.gravity_corrections import bouguer_plate_correction
    from terraworkbench_core.survey_dem import orthometric_height

    t = np.arange(24)
    lat = -12 + t * 0.009
    lon = np.full(t.size, -77.0)
    correct_date, wrong_date = "2024-06-01", "2020-01-01"
    correct_h, wrong_h = 1.3, 0.0
    field = igrf_field(lon, lat, np.full(t.size, correct_h), correct_date)
    main = field["total_nt"]
    residual = 18 * np.exp(-((t - 11) / 5) ** 2)
    observed = main + residual
    twice = observed - main - main
    wrong_epoch = observed - igrf_field(
        lon, lat, np.full(t.size, correct_h), wrong_date
    )["total_nt"]
    wrong_height = observed - igrf_field(
        lon, lat, np.full(t.size, wrong_h), correct_date
    )["total_nt"]
    fixed = observed - main
    errors = [rms(values - residual) for values in (twice, wrong_epoch, wrong_height, fixed)]
    assert min(errors[:3]) > 1 and errors[3] < 1e-8
    canvas(out, "igrf-double", [[(t, twice)], [(t, fixed)]],
           axes_units=("#", "nT"), limits=(float(twice.min()) - 3000, 3000))
    canvas(out, "igrf-reference", [[(t, wrong_epoch)], [(t, wrong_height)], [(t, fixed)]],
           axes_units=("#", "nT"),
           limits=(min(wrong_epoch.min(), wrong_height.min(), 0) - 8,
                   max(wrong_epoch.max(), wrong_height.max(), fixed.max()) + 8))

    height = 100 + t * 20
    plate = [bouguer_plate_correction(height, density) for density in (2.67, 2670)]
    verify = np.max(np.abs(plate[1] / plate[0] - 1000))
    assert verify < 1e-8
    canvas(out, "bouguer", [[(height, p)] for p in plate], axes_units=("h (m)", "mGal"),
           limits=(0, float(plate[1].max()) * 1.07))

    terrain = 100 + 11 * np.sin(t / 5)
    geoid = -23
    ellipsoid = terrain + geoid
    height_fixed = orthometric_height(ellipsoid, geoid)
    assert np.allclose(terrain, height_fixed)
    canvas(out, "height", [[(t, terrain), (t, ellipsoid)], [(t, terrain), (t, height_fixed)]],
           axes_units=("#", "h (m)"), limits=(60, 118))
    return dict(
        igrf=dict(dates=[correct_date, wrong_date], height_km=[correct_h, wrong_h], rms_nt=errors,
                  version=field["engine_version"], model=field["recipe"]),
        bouguer=dict(density_kg_m3=[2.67, 2670], max_height_m=int(height.max()),
                     correction_mgal=[float(p[-1]) for p in plate]),
        height=dict(undulation_m=geoid, rms_m=[rms(ellipsoid - terrain), rms(height_fixed - terrain)]),
    )


def crossover_case(out):
    from qgis.core import QgsGeometry, QgsPointXY
    from terraworkbench_core.line_processing import crossover_sample, robust_line_corrections

    def line(xy):
        return QgsGeometry.fromPolylineXY([QgsPointXY(*p) for p in xy])

    travel = [[(e, 0), (e, 100)] for e in (20, 40, 60, 80)]
    controls = [[(110, 50), (190, 50)], [(10, 50), (90, 50)]]
    counts = []
    panels = []
    error = []
    for tie in controls:
        ties = line(tie)
        rows = []
        curves = [np.array(tie).T]
        for index, coords in enumerate(travel):
            traverse = line(coords)
            curves.append(np.array(coords).T)
            point = traverse.intersection(ties)
            if not point.isEmpty():
                first, second = traverse.lineLocatePoint(point), ties.lineLocatePoint(point)
                profiles = [
                    dict(distance=[0, geom.length()], values=[value] * 2, length=geom.length())
                    for geom, value in ((traverse, 2 + index), (ties, 0))
                ]
                diff, *_ = crossover_sample(first, second, *profiles)
                rows.append((str(index), "T", diff))
        corrections, mask = robust_line_corrections(rows)
        counts.append(int(mask.sum()))
        error.append(rms([d + corrections[a] - corrections[b] for a, b, d in rows])
                     if rows else None)
        panels.append(curves)

    assert counts == [0, 4] and error[1] < 1e-10
    from matplotlib import pyplot as plt
    fig, axes = plt.subplots(1, 2, figsize=(8, 2.7), layout="constrained")
    for k, (ax, curves) in enumerate(zip(axes, panels, strict=True)):
        panel_letter(ax, k)
        for i, (x, y) in enumerate(curves):
            ax.plot(x, y, color="#bc5227" if i == 0 else "#00728a", linewidth=2)
        ax.set(xlim=(0, 200), ylim=(0, 100), aspect="equal", xlabel="E (m)", ylabel="N (m)")
        ax.grid(alpha=0.23)
    fig.savefig(out / "crossovers.png", dpi=135)
    plt.close(fig)
    return dict(accepted=counts, residual_rms=error)

def inversion_cases(out):
    from choclo.prism import gravity_u
    from terraworkbench_core.inversion import normalized_rms, run_potential_field_inversion
    from terraworkbench_core.inversion_viewer import InversionModel

    rng = np.random.default_rng(14251)
    xx, yy = np.meshgrid(np.arange(-150, 151, 50), np.arange(-150, 151, 50))
    xyz = np.column_stack((xx.ravel(), yy.ravel(), np.full(xx.size, 8.0)))

    def synthetic(center):
        prism = (center - 40, center + 40, -45, 45, -95, -25)
        return np.array([gravity_u(*p, *prism, 600) for p in xyz]) * 1e5

    clean = synthetic(0)
    sigma = 0.015
    observed = clean + rng.normal(0, sigma, len(xyz))

    def solve(samples, uncertainty=sigma, **settings):
        options = dict(cell_xy=45, cell_z=35, depth=175, padding=2, iterations=15,
                       lower=0.0, upper=1.5, max_cells=6000, target_chi=1.05,
                       sensitivity_mode="ram")
        options.update(settings)
        return run_potential_field_inversion(
            "gravity", xyz, samples, np.full(len(samples), uncertainty), **options
        )

    fit = [
        solve(observed, iterations=1, beta0_ratio=30),
        solve(observed, uncertainty=sigma / 50, iterations=24, beta0_ratio=0.001),
        solve(observed),
    ]
    wrms = [normalized_rms(observed, run.predicted, np.full(len(observed), sigma)) for run in fit]
    clean_error = [rms(run.predicted - clean) for run in fit]
    assert wrms[0] > 2 and wrms[1] < wrms[2] and clean_error[1] > clean_error[2]
    center_row = yy.ravel() == 0
    canvas(out, "inversion", [
        [(xx.ravel()[center_row], values[center_row]) for values in
         (observed, run.predicted, clean)]
        for run in fit
    ], axes_units=("E (m)", "mGal"), limits=(float(observed.min()) - 0.06, 0.04))

    edge_field = synthetic(175)
    edge_models = []
    for padding in (0, 3):
        run = solve(edge_field, uncertainty=0.004, padding=padding, iterations=18)
        edge_models.append(run)

    def edge_metrics(run):
        centers = run.mesh.cell_centers[run.active]
        boundary = np.isclose(centers[:, 0], centers[:, 0].max())
        peak = int(np.argmax(run.model))
        return centers, bool(boundary[peak]), float(np.sum(run.model[boundary]) / sum(run.model))

    edge_info = [edge_metrics(run) for run in edge_models]
    assert edge_info[0][1] and not edge_info[1][1]
    from matplotlib import pyplot as plt
    fig, axes = plt.subplots(1, 2, figsize=(8.4, 3.2), layout="constrained")
    top = max(float(run.model.max()) for run in edge_models)
    for k, (ax, run, (coords, _, _)) in enumerate(zip(axes, edge_models, edge_info, strict=True)):
        panel_letter(ax, k)
        profile = np.isclose(coords[:, 1], coords[np.argmin(np.abs(coords[:, 1])), 1])
        positions = coords[profile]
        cells = ax.scatter(positions[:, 0], positions[:, 2], c=run.model[profile], marker="s",
                           cmap="viridis", vmin=0, vmax=top, s=38)
        ax.axvline(run.mesh.nodes_x[-1], color="#44576f", linewidth=1.4)
        ax.axvspan(-150, 150, alpha=0.11, color="#00728a")
        ax.set(xlim=(-400, 410), ylim=(-200, 20), xlabel="E (m)", ylabel="Z (m)" if k == 0 else "")
        ax.grid(alpha=0.18)
    bar = fig.colorbar(cells, ax=list(axes), shrink=0.85)
    bar.ax.set_title("g/cm³", fontsize=9)
    fig.savefig(out / "mesh.png", dpi=135)
    plt.close(fig)

    recovered = fit[2]
    mesh = recovered.mesh
    density = np.full(mesh.n_cells, np.nan)
    density[recovered.active] = recovered.model
    display = InversionModel(
        mesh.cell_centers + [280000, 8660000, 0], mesh.h_gridded, recovered.active,
        {"density": density}, {"density": "g/cm³"}, crs="EPSG:32718",
    )
    thresholds = [float(recovered.model.max()) * factor for factor in (1.05, 0.6)]
    shown = scene_case(out, display, thresholds)
    return dict(
        inversion=dict(sigma_mgal=sigma, wrms=wrms, clean_rms_mgal=clean_error,
                       target_chi=1.05, iterations=[1, 24, 15]),
        mesh=dict(padding=[0, 3], peak_on_eastern_column=[entry[1] for entry in edge_info],
                  eastern_model_fraction=[entry[2] for entry in edge_info],
                  weighted_rms=[run.diagnostics["weighted_rms"] for run in edge_models]),
        scene=dict(thresholds=thresholds, shown=shown),
    )



def scene_case(out, model, thresholds):
    """Export the same QGIS 3D layers used by the viewer without an OpenGL window."""
    from qgis._3d import QgsCameraPose
    from qgis.core import QgsProject, QgsVector3D
    from TerraWorkbench.qgis_plugin.inversion_scene import build_display_record, load_scene
    from TerraWorkbench.qgis_plugin.inversion_scene_image import render_scene_image
    from TerraWorkbench.ui.i18n import set_language

    project = QgsProject.instance()
    origin = QgsVector3D(*model.bounds.mean(axis=0))
    camera = QgsCameraPose()
    camera.setDistanceFromCenterPoint(float(np.ptp(model.bounds, axis=0).max()) * 1.8)
    camera.setPitchAngle(52)
    camera.setHeadingAngle(26)
    work = out / "scene-layers"
    work.mkdir()
    shown = []
    for state, level in zip(("bad", "fixed"), thresholds, strict=True):
        record = build_display_record(
            model, "density", "voxels", [level], work / f"{state}.gpkg",
            controls={"voxel_size": 32},
        )
        record["theme"] = "light"
        group = project.layerTreeRoot().addGroup(state)
        layers = load_scene(record, model, group, voxel_size=32)
        parts = {layer.customProperty("TerraWorkbench/scenePart"): layer for layer in layers}
        shown.append(parts["voxels"].featureCount() if "voxels" in parts else 0)
        for locale in ("es", "en", "pt"):
            set_language(locale)
            image, _ = render_scene_image(record, model, layers, camera, origin, 45, size=(800, 520))
            assert image.save(str(out / f"scene-{locale}-{state}.png"))
    project.clear()
    assert shown[0] == 0 < shown[1]
    return shown


def dependency_case(app, out, packages):
    from TerraWorkbench.embedded_qpip import activate_dependency_path
    from TerraWorkbench.embedded_qpip.manager import dependency_directory
    from TerraWorkbench.qgis_plugin.dependencies import import_simpeg_stack
    from TerraWorkbench.ui.dependency_dialog import DependencyDialog
    from TerraWorkbench.ui.i18n import set_language
    from qgis.core import QgsProcessingException

    # The first run uses the unmodified QGIS import environment.
    try:
        import_simpeg_stack()
    except QgsProcessingException as error:
        failure = str(error)
    else:
        raise RuntimeError("Use QGIS Python without the optional stack on PYTHONPATH.")
    for state in ("bad", "fixed"):
        if state == "fixed":
            target = dependency_directory()
            assert target.is_relative_to(out)
            target.mkdir(parents=True, exist_ok=False)
            (target / "evidence.pth").write_text(str(packages.resolve()) + "\n", encoding="utf-8")
            activate_dependency_path()
            import_simpeg_stack()
        for language in ("es", "en", "pt"):
            set_language(language)
            dialog = DependencyDialog()
            dialog.show()
            assert dialog.browser.find("simpeg")
            cursor = dialog.browser.textCursor()
            cursor.clearSelection()
            dialog.browser.setTextCursor(cursor)
            bar = dialog.browser.verticalScrollBar()
            bar.setValue(bar.value() + dialog.browser.cursorRect(cursor).top() - 12)
            app.processEvents()
            # Keep only the real status pane, which excludes the dependency directory.
            assert dialog.browser.grab().save(str(out / f"dependencies-{language}-{state}.png"))
            dialog.close()
    return dict(failure=failure, validated_modules=["simpeg", "discretize"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--packages", type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    profile = output / "profile"
    profile.mkdir(parents=True, exist_ok=False)
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    os.environ["QGIS_CUSTOM_CONFIG_PATH"] = str(profile)
    from qgis.PyQt.QtCore import QCoreApplication, QSettings
    from qgis.PyQt.QtGui import QFont, QFontDatabase
    from qgis.core import Qgis, QgsApplication

    QSettings.setDefaultFormat(QSettings.Format.IniFormat)
    QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope, str(profile / "settings"))
    QCoreApplication.setOrganizationName("TerraWorkbenchDocumentation")
    QCoreApplication.setApplicationName("TroubleshootingEvidence")
    QgsApplication.setPrefixPath(os.environ["QGIS_PREFIX_PATH"], True)
    app = QgsApplication([], False, str(profile))
    app.initQgis()
    if os.name == "nt":
        QFontDatabase.addApplicationFont(str(Path(os.environ["WINDIR"]) / "Fonts/arial.ttf"))
    app.setFont(QFont("Arial", 10))
    app.setStyle("Fusion")
    assert Qgis.QGIS_VERSION.startswith("3.44.12"), Qgis.QGIS_VERSION

    spec = importlib.util.spec_from_file_location(
        "TerraWorkbench", ROOT / "__init__.py", submodule_search_locations=[str(ROOT)]
    )
    package = importlib.util.module_from_spec(spec)
    sys.modules["TerraWorkbench"] = package
    spec.loader.exec_module(package)

    source = output / "synthetic-troubleshooting.csv"
    source.write_text("E;N;MAG\n280000;8660000;4,25\n280025;8660025;4,50\n",
                      encoding="utf-8", newline="\n")
    run = dict(qgis=Qgis.QGIS_VERSION, seed=14251, license="CC0-1.0",
               generator_sha256=hashlib.sha256(
                   Path(__file__).read_bytes().replace(b"\r\n", b"\n")
               ).hexdigest(), source_sha256=sha256(source))
    for handler in (
        lambda: {"columns": import_columns(app, output, source)},
        lambda: {"dependencies": dependency_case(app, output, args.packages)},
        lambda: {"crs": crs_case(output)},
        lambda: spectral_cases(output),
        lambda: {"grid": grid_case(output)},
        lambda: field_cases(output),
        lambda: {"crossovers": crossover_case(output)},
        lambda: inversion_cases(output),
    ):
        metrics = handler()
        run.update(metrics)
        print(json.dumps(metrics, ensure_ascii=True), flush=True)
    run["versions"] = {
        name: version(name) for name in
        ("numpy", "scipy", "matplotlib", "pandas", "ppigrf", "harmonica", "simpeg", "discretize")
    }
    run["images"] = {image.name: sha256(image) for image in sorted(output.glob("*.png"))}
    (output / "troubleshooting-provenance.json").write_text(
        json.dumps(run, indent=2, ensure_ascii=True) + "\n", encoding="utf-8"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
