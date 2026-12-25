"""Exercise connected gravity in isolated QGIS 3.44.12, with optional visual evidence."""

import argparse
import csv
import hashlib
import importlib.util
import json
import lzma
import math
import os
from pathlib import Path
import shutil
import sys
from tempfile import mkdtemp

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "sample_data" / "synthetic"
PUBLIC_HASH = "f5f8e5eb6cd97f104fbb739cf389113cbf28ca8ee003043fab720a0fa7262cac"
SYNTHETIC_CRS = "EPSG:32631"


def synthetic_inputs(folder):
    """Write a deterministic meter example with 54 moving samples and two base repeats."""
    from osgeo import gdal, osr

    folder.mkdir(parents=True, exist_ok=True)
    source, raster = folder / "gravity_workflow.csv", folder / "gravity_dem.tif"
    keys = ("x", "y", "time", "line", "control_mask", "base_repeat", "gravity_mgal",
            "tide_mgal", "observation_height", "ground_height")
    line_points = [("base", 0, 0, 0, 0, 1)]
    for i, fixed in enumerate((100, 200, 300), 1):
        for j, position in enumerate(range(0, 401, 50)):
            line_points.append((f"flight_{i}", i * 60 + 2 * j, position, fixed, 0, 0))
            line_points.append((f"tie_{i}", (i + 3) * 60 + 2 * j, fixed, position, 1, 0))
    line_points.extend([("base", 600, 0, 0, 0, 1)])
    with source.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(keys)
        for line, time, x, y, control, base in sorted(line_points, key=lambda row: row[1]):
            east, north = 500000 + x, 100000 + y
            tide = 0.1 + 0.0001 * time
            ground = 120 + 0.08 * x + 0.04 * y
            height = ground + (1 if base else 15)
            normal = 978032.67715 * (1 + 0.0053024 * math.sin(north / 6335000)**2)
            slab = 2 * math.pi * 6.67430e-11 * 1e5 * 2450 * ground
            signal = 8 + 0.002 * x - 0.004 * y + 0.35 * math.sin(x * math.pi / 200) * math.sin(y * math.pi / 200)
            # Approximate true velocity near the central meridian; production
            # computes the exact convergence and latitude for every record.
            motion = 0 if base else (25**2 / 6371008.8 + (
                0 if control else 2 * 7.292115e-5 * 25 * math.cos(north / 6335000)
            )) * 1e5
            gravity = (978020 if base else normal - 0.3086 * height + slab + signal + 2 * (1 - control))
            raw = gravity + tide + 0.002 * time - motion
            writer.writerow([east, north, time, line, control, base, f"{raw:.9f}", f"{tide:.6f}",
                             f"{height:.2f}", f"{ground:.2f}"])
    import numpy as np

    x = np.arange(-100, 501, 20)
    y = x[::-1]
    dem = gdal.GetDriverByName("GTiff").Create(str(raster), len(x), len(y), 1, gdal.GDT_Float64)
    srs = osr.SpatialReference()
    srs.ImportFromEPSG(32631)
    dem.SetProjection(srs.ExportToWkt())
    dem.SetGeoTransform((499890, 20, 0, 100510, 0, -20))
    dem.GetRasterBand(1).WriteArray(120 + 0.08 * x[None, :] + 0.04 * y[:, None])
    dem = None
    return source, raster


def public_csv(compressed, destination):
    """Project a bounded example from the published absolute-gravity compilation."""
    from pyproj import Transformer

    actual = hashlib.sha256(compressed.read_bytes()).hexdigest()
    assert actual == PUBLIC_HASH, f"Unexpected Southern Africa v1 SHA-256: {actual}"
    project = Transformer.from_crs(4326, 32735, always_xy=True)
    with lzma.open(compressed, "rt", encoding="utf-8") as stream, destination.open(
        "w", newline="", encoding="utf-8"
    ) as out:
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(("x", "y", "height_sea_level_m", "gravity_mgal"))
        for row in csv.DictReader(stream):
            lon, lat = float(row["longitude"]), float(row["latitude"])
            if 26 <= lon <= 28 and -27 <= lat <= -25:
                east, north = project.transform(lon, lat)
                writer.writerow((f"{east:.3f}", f"{north:.3f}", row["height_sea_level_m"], row["gravity_mgal"]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", required=True, type=Path)
    parser.add_argument("--profile", type=Path, help="Use this isolated QGIS settings directory")
    parser.add_argument("--public", type=Path, help="Optional Southern Africa v1 CSV.xz")
    parser.add_argument("--images", type=Path)
    parser.add_argument("--filter-forms-only", action="store_true",
                        help="Capture only the four potential-field filter parameter forms")
    parser.add_argument("--correction-forms-only", action="store_true",
                        help="Capture the updated gravity form and the two new correction cases")
    parser.add_argument("--bouguer-forms-only", action="store_true",
                        help="Capture only simple, complete and coastal Bouguer forms")
    parser.add_argument("--language", choices=("en", "es", "pt"), default="en")
    parser.add_argument("--generate-examples", type=Path, help="Write synthetic CSV and DEM and exit")
    args = parser.parse_args()
    args.work.mkdir(parents=True, exist_ok=True)
    run = Path(mkdtemp(prefix=f"gravity-{args.language}-", dir=args.work))
    profile = args.profile or run / "profile"
    profile.mkdir(parents=True, exist_ok=True)
    os.environ.update(QT_QPA_PLATFORM="offscreen", QGIS_CUSTOM_CONFIG_PATH=str(profile),
                      QGIS_AUTH_DB_DIR_PATH=str(profile), NUMBA_NUM_THREADS="2")
    sys.path[:0] = [str(ROOT), str(Path(os.environ["QGIS_PREFIX_PATH"]) / "python/plugins")]
    if extra := os.environ.get("TW_QGIS_DEPS"):
        sys.path.append(extra)
    if args.generate_examples:
        synthetic_inputs(args.generate_examples)
        return

    spec = importlib.util.spec_from_file_location(
        "TerraWorkbench", ROOT / "__init__.py", submodule_search_locations=[str(ROOT)])
    package = importlib.util.module_from_spec(spec)
    sys.modules["TerraWorkbench"] = package
    spec.loader.exec_module(package)

    from qgis.PyQt import sip
    from qgis.PyQt.QtCore import QCoreApplication, QEvent, QLibraryInfo, QSettings, QTranslator
    from qgis.PyQt.QtGui import QFont, QFontDatabase
    from qgis.PyQt.QtWidgets import QWidget
    from qgis.core import Qgis, QgsApplication, QgsProject

    QSettings.setDefaultFormat(QSettings.Format.IniFormat)
    QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope, str(profile / "settings"))
    QgsApplication.setPrefixPath(os.environ["QGIS_PREFIX_PATH"], True)
    app = QgsApplication([], True, str(profile))
    app.initQgis()
    assert app.platformName() == "offscreen" and Qgis.QGIS_VERSION.split("-", 1)[0] == os.environ.get("TW_QGIS_EXPECTED", "3.44.12")
    locale = "pt_BR" if args.language == "pt" else args.language
    qgis_translator = QTranslator()
    if qgis_translator.load(str(Path(os.environ["QGIS_PREFIX_PATH"]) / f"i18n/qgis_{locale}.qm")):
        app.installTranslator(qgis_translator)
    qt_translator = QTranslator()
    if qt_translator.load("qtbase_" + locale, (QLibraryInfo.path if hasattr(QLibraryInfo, "path") else QLibraryInfo.location)(
            getattr(QLibraryInfo, "LibraryPath", QLibraryInfo).TranslationsPath)):
        app.installTranslator(qt_translator)
    if os.name == "nt":
        arial = Path(os.environ["WINDIR"]) / "Fonts" / "arial.ttf"
        assert QFontDatabase.addApplicationFont(str(arial)) >= 0
    app.setFont(QFont("Arial", 10))
    from processing.core.Processing import Processing
    from TerraWorkbench.qgis_plugin.provider import TerraWorkbenchProvider

    Processing.initialize()
    registry = QgsApplication.processingRegistry()
    provider = TerraWorkbenchProvider()
    assert registry.addProvider(provider)
    owner = QWidget()
    try:
        result = exercise(app, owner, args, run)
    finally:
        # Closed forms may still be alive through Qt ownership or signal callbacks.
        # Destroy the widget tree while QApplication and the QGIS services are live.
        sip.delete(owner)
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        QgsProject.instance().clear()
        registry.removeProvider(provider)
        Processing.deinitialize()
        app.exitQgis()

    print(f"PASS QGIS {Qgis.QGIS_VERSION} {result}", flush=True)


def exercise(app, owner, args, run):
    import numpy as np
    from osgeo import gdal
    import processing
    from qgis.PyQt.QtCore import Qt
    from qgis.PyQt.QtWidgets import QComboBox, QLineEdit, QVBoxLayout, QWidget
    from qgis.core import QgsCoordinateReferenceSystem, QgsProject, QgsRasterLayer
    from qgis.gui import QgsMapCanvas

    if args.images:
        from scripts.kemess_images import optimize_png
    from TerraWorkbench.terraworkbench_core.survey_jobs import read_channels
    from TerraWorkbench.terraworkbench_core.survey_store import SurveyStore
    from TerraWorkbench.terraworkbench_core.survey_text_import import ColumnSpec, TextImportOptions
    from TerraWorkbench.ui.evidence_api import capture_widget, capture_workspace
    from TerraWorkbench.ui.i18n import set_language
    from TerraWorkbench.ui.survey_job_dialog import SurveyJobDialog, SurveyStepDialog
    from TerraWorkbench.ui.text_import_dialog import TextImportDialog

    set_language(args.language)
    synthetic = not args.public or not args.public.is_file()
    if synthetic:
        source, dem = DATA / "gravity_workflow.csv", DATA / "gravity_dem.tif"
        if not source.is_file() or not dem.is_file():
            source, dem = synthetic_inputs(run)
    else:
        source = run / "southern_africa_subset.csv"
        public_csv(args.public, source)
    crs = SYNTHETIC_CRS if synthetic else "EPSG:32735"
    store = SurveyStore(run / "workspace", create=True)
    with source.open(encoding="utf-8") as stream:
        names = next(csv.reader(stream))
    columns = [
        ColumnSpec(name, "text" if name == "line" else "float",
                   name if name in ("x", "y", "time", "line") else
                   "height_orthometric" if name in ("observation_height", "height_sea_level_m") else "",
                   "mGal" if name.endswith("_mgal") else "m" if name in (
                       "x", "y", "ground_height", "observation_height", "height_sea_level_m"
                   ) else "s" if name == "time" else "1" if name in ("control_mask", "base_repeat") else "")
        for name in names
    ]

    def image(stem):
        return args.images / f"gravity-{args.language}-{stem}.png"

    def capture(widget, stem, width=940, height=590):
        if args.bouguer_forms_only and stem not in {"simple", "complete", "coastal-complete", "coastal-processing"}:
            return
        if args.correction_forms_only and stem not in {"record", "tide-form", "network-form", "network-result"}:
            return
        if args.images and (not args.filter_forms_only or stem in {
            "filter", "residual", "continuation", "derivative",
        }):
            args.images.mkdir(parents=True, exist_ok=True)
            path = image(stem)
            capture_widget(widget, path, width=width, height=height)
            optimize_png(path)

    options = TextImportOptions(columns=columns)
    if args.images:
        # A basename keeps the capture independent of the local drive and user.
        original = Path.cwd()
        os.chdir(source.parent)
        try:
            wizard = TextImportDialog(source.name, owner)
            for index, column in enumerate(columns):
                wizard.channels.item(index, 0).setText(column.name)
                wizard.channels.item(index, 3).setText(column.unit)
                for position, value in ((1, column.data_type), (2, column.role)):
                    editor = wizard.channels.cellWidget(index, position)
                    editor.setCurrentIndex(editor.findData(value))
            wizard.crs.setCrs(QgsCoordinateReferenceSystem(crs))
            assert wizard.refresh_preview()
            wizard.tabs.setCurrentIndex(1)
            capture(wizard, "import", 1160, 810)
            wizard.accept()
            assert wizard.options and wizard.options.columns == columns
            options = wizard.options
        finally:
            os.chdir(original)

    database = store.import_file(source, text_options=options)
    store.configure_geometry(database, "x", "y", crs, line="line" if synthetic else None)
    if args.images and not (args.filter_forms_only or args.correction_forms_only or args.bouguer_forms_only):
        capture_workspace(store.root, database, names[:4], image("import-result"),
                          workspace_label="Gravity", columns_only=True)
        optimize_png(image("import-result"))
    owner.store, owner.database = store, database
    owner.refresh_channels = lambda: None
    owner.start = lambda compute, done: done(compute(lambda: False, None))
    job = SurveyJobDialog(owner, database)
    job.recipe_name.setText("Gravity")

    def select(widget, value):
        index = widget.findData(value)
        assert index >= 0, (value, [widget.itemData(i) for i in range(widget.count())])
        widget.setCurrentIndex(index)

    def add(key, operation, channels=None, parameters=None, catalog=None):
        form = SurveyStepDialog(job, operation, job.steps)
        for role, name in (channels or {}).items():
            select(form.fields[role], name)
        for name, value in (parameters or {}).items():
            editor = form.parameters[name]
            if isinstance(editor, QComboBox):
                select(editor, value)
            elif isinstance(editor, QLineEdit):
                editor.setText(str(value))
            else:
                editor.setValue(value)
        for name, value in (catalog or {}).items():
            editor, _ = form.filter_editors[name]
            if isinstance(editor, QComboBox):
                editor.setCurrentIndex(value)
            else:
                editor.setText(str(value))
        form.confirm.setChecked(True)
        recipe_step = form.step(key)
        if args.images and operation == "gravity_complete":
            form.parameters["dem"].setText(dem.name)
        capture(form, key, height=800 if key in ("record", "filter") else 630)
        form.close()
        job.steps.append(recipe_step)
        return recipe_step

    if synthetic:
        correction = add("record", "gravity_record", parameters={
            "drift_mode": "repeat", "base_gravity": 978020, "eotvos_sign": 1,
        })
        assert correction["channels"]["value"] == "gravity_mgal"
        assert correction["channels"]["tide"] == "tide_mgal"
    add("normal", "gravity_normal")
    faa = add("faa", "gravity_free_air")
    assert faa["channels"]["normal"] == "@normal.value"
    assert faa["channels"]["value"] == ("@record.value" if synthetic else "gravity_mgal")
    add("density", "gravity_density")
    add("simple", "gravity_bouguer", parameters={"density": 2450 if synthetic else 2670})
    grid_value = "@simple.value"
    if synthetic:
        add("complete", "gravity_complete", parameters={"density": 2450, "dem": dem})
        add("level", "level", channels={"control": "control_mask"})
        grid_value = "@level.value"
    add("grid", "grid", channels={"value": grid_value}, parameters={
        "method": "idw", "cell_size": 25 if synthetic else 5000, "search_radius": 60 if synthetic else 25000,
    })
    source_grid = "grid"
    if synthetic:
        add("micro", "microlevel", parameters={
            "line_azimuth": 90, "across_wavelength": 75, "along_wavelength": 250,
        })
        source_grid = "micro"
    for key, filter_name, input_grid in (
        ("filter", "gaussian_lowpass", source_grid),
        ("residual", "continuation_residual", source_grid),
        ("continuation", "upward_continuation", source_grid),
        ("derivative", "first_vertical_derivative", source_grid),
    ):
        catalog = {}
        if key == "filter":
            catalog["WAVELENGTH"] = 200 if synthetic else 30000
        elif key in ("residual", "continuation"):
            catalog["HEIGHT"] = 50 if synthetic else 10000
        add(key, "filter", parameters={"product": "terraworkbench:" + filter_name, "grid_step": input_grid},
            catalog=catalog)

    job.update_steps()
    job.run()
    assert job.last_record, job.status.text()
    record = job.last_record
    assert record["state"] == "complete"
    capture(job, "chain-result", 1050, 670)
    results = {entry["id"]: entry for entry in record["steps"]}
    if synthetic:
        assert results["level"]["details"]["crossovers"] == 9
        assert max(abs(row["after"]) for row in results["level"]["details"]["misties"]) < 0.01
        assert results["record"]["details"]["missing_rows"] == 0
        motion = read_channels(store, database, [results["record"]["channels"]["eotvos"]])
        assert 374 < max(next(iter(motion.values()))) < 375
        assert results["complete"]["details"]["finite_rows"] == 56
        assert results["grid"]["details"]["observations"] == 54
    assert results["derivative"]["details"]["unit"] == "mGal/m"
    grids = {}
    for key in (source_grid, "continuation", "residual"):
        with np.load(store.root / results[key]["details"]["grid"]) as grid:
            grids[key] = grid["values"]
    np.testing.assert_allclose(grids["residual"] + grids["continuation"], grids[source_grid],
                               rtol=0, atol=1e-9)
    assert QgsProject.instance().layerTreeRoot().findGroup("Gravity").findLayers()
    summary = {}
    for key, entry in results.items():
        values = read_channels(store, database, entry["channels"].values())
        metrics = {}
        for name, value in values.items():
            finite = np.asarray(value)[np.isfinite(value)]
            if finite.size:
                metrics[name] = [int(finite.size), float(finite.min()), float(finite.max())]
        details = entry["details"]
        summary[key] = {"channels": metrics, "details": details}
        if path := details.get("raster"):
            output = store.root / path
            dataset = gdal.Open(str(output))
            assert dataset.GetRasterBand(1).GetUnitType() == details["unit"]
            if args.images and not (args.filter_forms_only or args.correction_forms_only or args.bouguer_forms_only):
                layer = QgsRasterLayer(str(output), key, "gdal")
                from TerraWorkbench.qgis_plugin.georamp import apply_default_ramp

                apply_default_ramp(layer)
                widget = QWidget(owner, Qt.WindowType.Window)
                layout = QVBoxLayout(widget)
                canvas = QgsMapCanvas(widget)
                layout.addWidget(canvas)
                widget.resize(740, 440)
                widget.show()
                app.processEvents()
                canvas.setDestinationCrs(layer.crs())
                canvas.setLayers([layer])
                canvas.setExtent(layer.extent())
                canvas.refresh()
                canvas.waitWhileRendering()
                capture(widget, key + "-result", width=740, height=440)
                canvas.setLayers([])
                widget.close()
            dataset = None
        elif args.images and not (args.filter_forms_only or args.correction_forms_only or args.bouguer_forms_only):
            capture_workspace(store.root, database, list(entry["channels"].values()),
                              image(key + "-result"), workspace_label="Gravity", columns_only=True)
            optimize_png(image(key + "-result"))

    recipe_file = store.root / "reviewed-gravity.json"
    recipe_file.write_text(json.dumps(record["recipe"]), encoding="utf-8")
    replay = processing.run("terraworkbench:survey_job", {"WORKSPACE": str(store.root), "RECIPE": str(recipe_file)})
    replayed = json.loads(Path(replay["JOB"]).read_text(encoding="utf-8"))
    assert replayed["state"] == "complete"
    last = replayed["steps"][-1]["channels"]["value"]
    first = results["derivative"]["channels"]["value"]
    values = read_channels(store, database, [first, last])
    np.testing.assert_allclose(values[first], values[last], rtol=0, atol=1e-12)
    summary["tide_and_network"] = exercise_tide_and_network(owner, store, capture)
    summary["coastal"] = exercise_coastal(owner, store, capture, args.images is not None and args.bouguer_forms_only)
    (run / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return (
        f"{'synthetic' if synthetic else 'Southern Africa'} · {len(results)} connected steps "
        f"· Longman, multibase and coastal Bouguer · Processing replay · {run / 'summary.json'}"
    )



def exercise_coastal(owner, store, capture, capture_processing):
    import numpy as np
    import processing
    from qgis.core import (
        QgsFeature, QgsGeometry, QgsPointXY, QgsProcessing, QgsProcessingContext,
        QgsProcessingException, QgsProcessingFeedback, QgsProcessingOutputLayerDefinition, QgsProject,
        QgsRasterLayer, QgsVectorLayer,
    )
    from TerraWorkbench.terraworkbench_core.survey_jobs import read_channels
    from TerraWorkbench.terraworkbench_core.survey_text_import import ColumnSpec, TextImportOptions
    from TerraWorkbench.ui.survey_job_dialog import SurveyJobDialog, SurveyStepDialog
    from TerraWorkbench.qgis_plugin.processing_history import VECTOR_HISTORY, layer_history
    from TerraWorkbench.terraworkbench_core import provenance
    from TerraWorkbench.ui.i18n import language

    source = DATA / "gravity_coastal.csv"
    dem = store.root / "gravity_coastal_dem.tif"
    shutil.copyfile(DATA / dem.name, dem)
    with source.open(encoding="utf-8") as stream:
        names = next(csv.reader(stream))
    units = dict(gravity_mgal="mGal", free_air_anomaly="mGal", expected_eotvos="mGal", time="s",
                 observation_height="m", ground_height="m", water_depth="m")
    columns = [
        ColumnSpec(name, "text" if name == "line" else "float",
                   name if name in ("x", "y", "line", "time") else "", units.get(name, ""))
        for name in names
    ]
    database = store.import_file(source, text_options=TextImportOptions(columns=columns))
    store.configure_geometry(database, "x", "y", SYNTHETIC_CRS, line="line")
    owner.database = database
    job = SurveyJobDialog(owner, database)
    job.recipe_name.setText("Coastal basin")

    for key, operation in (
        ("record", "gravity_record"), ("normal", "gravity_normal"), ("faa", "gravity_free_air"),
        ("simple", "gravity_bouguer"), ("complete", "gravity_complete"),
    ):
        form = SurveyStepDialog(job, operation, job.steps)
        form.confirm.setChecked(True)
        if key == "record":
            sign = form.parameters["eotvos_sign"]
            sign.setCurrentIndex(sign.findData(1))
        if key in ("simple", "complete"):
            mode = form.parameters["bouguer_mode"]
            mode.setCurrentIndex(mode.findData("coastal"))
            assert form.fields["water_depth"].currentData() == "water_depth"
            assert form.parameters["water_density"].value() == 1030
        if key == "complete":
            form.parameters["dem"].setText(dem.name)
            capture(form, "coastal-complete", height=790)
            form.parameters["dem"].setText(str(dem))
        job.steps.append(form.step(key))
        form.close()
    job.update_steps()
    job.run()
    assert job.last_record["state"] == "complete", job.status.text()
    steps = {result["id"]: result for result in job.last_record["steps"]}
    channels = {key: steps[key]["channels"]["value"] for key in steps}
    data = read_channels(store, database, [*channels.values(), steps["record"]["channels"]["eotvos"], *names])
    np.testing.assert_allclose(data[steps["record"]["channels"]["eotvos"]], data["expected_eotvos"], atol=2e-8, rtol=0)
    np.testing.assert_allclose(data[channels["complete"]], 7.25, atol=2e-8, rtol=0)

    recipe = store.root / "replay-coastal.json"
    recipe.write_text(json.dumps(job.last_record["recipe"]), encoding="utf-8")
    replay = processing.run("terraworkbench:survey_job", {"WORKSPACE": str(store.root), "RECIPE": str(recipe)})
    repeated = json.loads(Path(replay["JOB"]).read_text(encoding="utf-8"))["steps"]
    replay_name = repeated[-1]["channels"]["value"]
    actual = read_channels(store, database, [replay_name])[replay_name]
    np.testing.assert_allclose(actual, data[channels["complete"]], rtol=0, atol=1e-12)
    assert repeated[-1]["details"]["terrain_model"]["dem_sha256"] == hashlib.sha256(dem.read_bytes()).hexdigest()

    layer = QgsVectorLayer(
        "Point?crs=EPSG:32631&field=free_air_anomaly:double&field=water_depth:double"
        "&field=ground_height:double&field=observation_height:double",
        "Coastal basin", "memory",
    )
    features = []
    for i in range(len(data["x"])):
        feature = QgsFeature(layer.fields())
        feature.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(data["x"][i], data["y"][i])))
        ground = data["ground_height"][i]
        feature.setAttributes([float(data["free_air_anomaly"][i]), float(data["water_depth"][i]),
                               float(ground) if np.isfinite(ground) else None, float(data["observation_height"][i])])
        features.append(feature)
    assert layer.dataProvider().addFeatures(features)[0]
    parent_step = provenance.step("external", "Coastal FAA input")
    parent = provenance.document({"name": layer.name(), "kind": "vector"}, [parent_step])
    layer.setCustomProperty(VECTOR_HISTORY, provenance.dumps(parent))
    processing_parameters = {"INPUT": layer, "VALUE_FIELD": "free_air_anomaly", "WATER_DEPTH": "water_depth",
                             "GROUND_HEIGHT": "ground_height", "SENSOR_HEIGHT": "observation_height"}
    identifier = "terraworkbench:coastal_bouguer"
    if capture_processing:
        from processing.gui.AlgorithmDialog import AlgorithmDialog
        from qgis.core import QgsApplication

        project = QgsProject.instance()
        raster = QgsRasterLayer(str(dem), dem.stem)
        assert raster.isValid()
        project.addMapLayer(layer, False)
        project.addMapLayer(raster, False)
        form = AlgorithmDialog(QgsApplication.processingRegistry().createAlgorithmById(identifier))
        form.setParameters(dict(processing_parameters, INPUT=layer.id(), METHOD=1, DEM=raster.id()))
        capture(form, "coastal-processing", width=1100, height=880)
        form.close()
    for method, key, field in ((0, "simple", "tw_sba"), (1, "complete", "tw_cba")):
        parameters = dict(processing_parameters, METHOD=method)
        if method:
            parameters["DEM"] = str(dem)
        context = QgsProcessingContext()
        project = QgsProject.instance()
        context.setProject(project)
        destination = QgsProcessingOutputLayerDefinition(QgsProcessing.TEMPORARY_OUTPUT, project)
        result = processing.run(identifier, dict(parameters, OUTPUT=destination),
                                context=context, feedback=QgsProcessingFeedback())
        output = result["OUTPUT"]
        assert context.layerToLoadOnCompletionDetails(output.id()).name == f"Coastal basin > {field[3:].upper()}"
        np.testing.assert_allclose([feature[field] for feature in output.getFeatures()],
                                   data[channels[key]], atol=2e-8, rtol=0)
        history = layer_history(output)
        assert parent_step["title"] in [step["title"] for step in history["steps"]]
        assert history["steps"][-1]["tool"] == identifier
    output_path = store.root / "coastal-output.gpkg"
    processing.run(identifier, dict(processing_parameters, METHOD=1, DEM=str(dem), OUTPUT=str(output_path)))
    history = layer_history(QgsVectorLayer(str(output_path), "Final", "ogr"))
    assert history["steps"][-1]["diagnostics"]["terrain_model"]["dem_sha256"]
    feature = next(layer.getFeatures())
    assert layer.dataProvider().changeAttributeValues({feature.id(): {1: -30}})
    try:
        processing.run(identifier, dict(processing_parameters, OUTPUT=QgsProcessing.TEMPORARY_OUTPUT))
    except QgsProcessingException as error:
        expected = {"en": "inverted bathymetry", "es": "signo de la batimetría",
                    "pt": "sinal da batimetria"}
        assert expected[language()] in str(error), str(error)
    else:
        raise AssertionError("Processing accepted negative water depth")
    return {"observations": 10, "expected_mgal": 7.25,
            "max_error_mgal": float(np.max(np.abs(actual - 7.25))),
            "east_eotvos_mgal": float(data["expected_eotvos"][0]),
            "west_eotvos_mgal": float(data["expected_eotvos"][4])}


def exercise_tide_and_network(owner, store, capture):
    import numpy as np
    import processing
    from qgis.core import (
        QgsFeature, QgsGeometry, QgsPointXY, QgsProcessingException, QgsProcessingFeedback, QgsVectorLayer,
    )
    from TerraWorkbench.terraworkbench_core.gravity_tide import TideClockError
    from TerraWorkbench.terraworkbench_core.survey_jobs import read_channels
    from TerraWorkbench.terraworkbench_core.survey_text_import import ColumnSpec, TextImportOptions
    from TerraWorkbench.ui.survey_job_dialog import SurveyJobDialog, SurveyStepDialog

    def setup(sample):
        source = DATA / ("gravity_" + sample + ".csv")
        with source.open(encoding="utf-8", newline="") as stream:
            names = next(csv.reader(stream))
        columns = [
            ColumnSpec(name, "text" if name in ("line", "station_id", "circuit_id") else "float",
                       name if name in ("x", "y", "line", "time") else "",
                       "mGal" if name.endswith("_mgal") else "s" if name == "time" else
                       "m" if name == "observation_height" else "")
            for name in names
        ]
        database = store.import_file(source, text_options=TextImportOptions(columns=columns))
        line = "line" if sample == "tide" else None
        store.configure_geometry(database, "x", "y", SYNTHETIC_CRS, line=line)
        owner.database = database
        job = SurveyJobDialog(owner, database)
        job.recipe_name.setText("Longman 1959" if sample == "tide" else "Multibase")
        form = SurveyStepDialog(job, "gravity_record", [])
        form.confirm.setChecked(True)
        return database, job, form

    def choose(form, name, value):
        widget = form.parameters[name]
        index = widget.findData(value)
        assert index >= 0
        widget.setCurrentIndex(index)

    def run_case(database, job, form, key):
        job.steps.append(form.step(key))
        job.update_steps()
        capture(form, key + "-form", height=725)
        form.close()
        job.run()
        assert job.last_record["state"] == "complete", job.status.text()
        step = job.last_record["steps"][0]
        recipe = store.root / ("replay-" + key + ".json")
        recipe.write_text(json.dumps(job.last_record["recipe"]), encoding="utf-8")
        replay = processing.run("terraworkbench:survey_job", {
            "WORKSPACE": str(store.root), "RECIPE": str(recipe),
        })
        repeat = json.loads(Path(replay["JOB"]).read_text(encoding="utf-8"))["steps"][0]
        names = list(dict.fromkeys([*step["channels"].values(), *repeat["channels"].values()]))
        data = read_channels(store, database, names)
        for role, channel in step["channels"].items():
            np.testing.assert_allclose(data[channel], data[repeat["channels"][role]], atol=1e-12, rtol=0)
        return step["details"], {key: data[name] for key, name in step["channels"].items()}

    tide_db, job, form = setup("tide")
    choose(form, "tide_mode", "longman")
    choose(form, "drift_mode", "repeat")
    form.parameters["base_gravity"].setValue(978020)
    form.parameters["tide_epoch"].setText("2026-01-01T12:00:00")
    try:
        form.step("tide")
    except TideClockError:
        pass
    else:
        raise AssertionError("Connected Longman accepted an unzoned time")
    form.parameters["tide_epoch"].setText("2026-01-01T12:00:00Z")
    tide_details, tide = run_case(tide_db, job, form, "tide")
    assert tide_details["tide_model"] == "Longman 1959"
    truth = 978020 + np.r_[0, 0.05 * np.arange(1, 9), 0]
    np.testing.assert_allclose(tide["value"], truth, atol=2e-9, rtol=0)

    layer = QgsVectorLayer(
        "Point?crs=EPSG:32631&field=time:double&field=gravity:double&field=height:double&field=line:string",
        "Synthetic gravity", "memory",
    )
    with (DATA / "gravity_tide.csv").open(encoding="utf-8", newline="") as stream:
        features = []
        for row in csv.DictReader(stream):
            feature = QgsFeature(layer.fields())
            feature.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(float(row["x"]), float(row["y"]))))
            feature.setAttributes([float(row[key]) for key in ("time", "gravity_mgal", "observation_height")] + ["L1"])
            features.append(feature)
    assert layer.dataProvider().addFeatures(features)[0]
    layer.updateExtents()
    options = {
        "INPUT": layer, "VALUE_FIELD": "gravity", "TIME_FIELD": "time", "LINE_FIELD": "line",
        "TIDE_MODE": 1, "TIDE_HEIGHT": "height", "TIDE_EPOCH": "2026-01-01T07:00:00-05:00",
        "DRIFT_RATE": 0.12, "EOTVOS_MODE": 2, "OUTPUT": "memory:",
    }
    processed = processing.run("terraworkbench:correct_moving_gravity_survey", options)["OUTPUT"]
    rows = sorted(processed.getFeatures(), key=lambda feature: feature["time"])
    assert all(feature["tw_grav_ok"] for feature in rows)
    np.testing.assert_allclose([row["tw_tide"] for row in rows], tide["tide"], atol=1e-10, rtol=0)
    np.testing.assert_allclose([row["tw_gravity"] for row in rows], truth, atol=2e-9, rtol=0)
    feedback = QgsProcessingFeedback()
    try:
        processing.run("terraworkbench:correct_moving_gravity_survey",
                       dict(options, TIDE_EPOCH="2026-01-01T12:00:00"), feedback=feedback)
    except QgsProcessingException:
        assert feedback.textLog()
    else:
        raise AssertionError("Processing Longman accepted an unzoned time")

    network_db, job, form = setup("multibase")
    choose(form, "tide_mode", "none")
    choose(form, "drift_mode", "network")
    form.parameters["anchors_mgal"].setText('{"A": 978020, "B": 978022}')
    network_details, network = run_case(network_db, job, form, "network")
    assert network_details["network"]["flagged_rows"] == 1
    assert job.network_table.rowCount() == 17 and job.network_table.item(0, 0).text() == "11"
    assert job.network_table.columnCount() == 7
    assert {"leverage", "station_readings"} <= network.keys()
    np.testing.assert_array_equal(np.flatnonzero(network["outlier"] == 1), [10])
    stations = read_channels(store, network_db, ["station_id"])["station_id"]
    truth = {"A": 978020, "B": 978022, "R1": 978021.25, "R2": 978019.75}
    np.testing.assert_allclose(network["value"], [truth[station] for station in stations], atol=2e-9, rtol=0)
    capture(job, "network-result", width=1060, height=650)
    return {"tide": tide_details, "network": network_details}


if __name__ == "__main__":
    main()
