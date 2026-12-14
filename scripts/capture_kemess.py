"""Capture the Kemess workflow in QGIS Python with a fresh offscreen profile."""

import argparse
import importlib.util
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace
from tempfile import mkdtemp
from unittest.mock import patch


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", required=True, type=Path)
    parser.add_argument("--grids", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--work", required=True, type=Path)
    parser.add_argument("--language", required=True, choices=("en", "es", "pt"))
    parser.add_argument("--across", type=float, default=750)
    parser.add_argument("--tilt-forms-only", action="store_true",
                        help="Refresh only the two filter stack views showing the Tilt label")
    parser.add_argument("--mvi", action="store_true", help="Also run the optional 4 km MVI exercise")
    args = parser.parse_args()
    args.work.mkdir(parents=True, exist_ok=True)
    profile = Path(mkdtemp(prefix="profile-" + args.language + "-", dir=args.work))
    os.environ.update(QT_QPA_PLATFORM="offscreen", QGIS_CUSTOM_CONFIG_PATH=str(profile),
                      QGIS_AUTH_DB_DIR_PATH=str(profile))
    root = Path(__file__).resolve().parents[1]
    sys.path[:0] = [str(root), str(Path(os.environ["QGIS_PREFIX_PATH"]) / "python/plugins")]
    if "TW_QGIS_EXTRA" in os.environ:
        sys.path.append(os.environ["TW_QGIS_EXTRA"])
    from scripts.kemess_images import optimize_png
    spec = importlib.util.spec_from_file_location(
        "TerraWorkbench", root / "__init__.py", submodule_search_locations=[str(root)])
    package = importlib.util.module_from_spec(spec)
    sys.modules["TerraWorkbench"] = package
    spec.loader.exec_module(package)

    from qgis.PyQt.QtCore import QLibraryInfo, QSettings, QTranslator
    from qgis.PyQt.QtGui import QColor, QFont, QFontDatabase
    from qgis.PyQt.QtWidgets import (
        QFileDialog, QHBoxLayout, QLabel, QMessageBox, QTableWidgetItem, QVBoxLayout, QWidget,
    )
    from qgis.core import (
        Qgis, QgsApplication, QgsCoordinateReferenceSystem, QgsProject, QgsRasterLayer,
        QgsRectangle,
    )
    from qgis.gui import QgsMapCanvas

    QSettings.setDefaultFormat(QSettings.IniFormat)
    QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, str(profile / "settings"))
    QgsApplication.setPrefixPath(os.environ["QGIS_PREFIX_PATH"], True)
    app = QgsApplication([], True, str(profile))
    app.initQgis()
    assert app.platformName() == "offscreen" and Qgis.QGIS_VERSION.startswith("3.44.12")
    translator = QTranslator()
    translator.load(str(Path(os.environ["QGIS_PREFIX_PATH"]) / f"i18n/qgis_{args.language}.qm"))
    app.installTranslator(translator)
    qt_translator = QTranslator()
    qt_locale = "pt_BR" if args.language == "pt" else args.language
    if qt_translator.load("qtbase_" + qt_locale, QLibraryInfo.location(QLibraryInfo.TranslationsPath)):
        app.installTranslator(qt_translator)
    if os.name == "nt":
        assert QFontDatabase.addApplicationFont(str(Path(os.environ["WINDIR"]) / "Fonts/arial.ttf")) >= 0
    app.setFont(QFont("Arial", 10))
    from processing.core.Processing import Processing
    Processing.initialize()

    from TerraWorkbench.qgis_plugin.provider import TerraWorkbenchProvider
    from TerraWorkbench.ui.evidence_api import capture_widget, capture_workspace
    from TerraWorkbench.ui.i18n import set_language, text
    from TerraWorkbench.ui.text_import_dialog import TextImportDialog
    from TerraWorkbench.ui.database_tools_dialog import DatabaseToolDialog
    from TerraWorkbench.ui.survey_workspace_dialog import SurveyWorkspaceDialog
    from TerraWorkbench.ui.survey_job_dialog import SurveyStepDialog
    from TerraWorkbench.ui.survey_calibration_dialog import SurveyCalibrationDialog
    from TerraWorkbench.ui.survey_level_dialog import SurveyLevelDialog
    from TerraWorkbench.ui.channel_gridding_dialog import ChannelGriddingDialog
    from TerraWorkbench.ui.workflow_dock import FilterStackDock, PipelineStep, run_filter_stack
    from TerraWorkbench.qgis_plugin.survey_map_layers import add_survey_map
    from TerraWorkbench.qgis_plugin.georamp import apply_default_ramp
    from TerraWorkbench.qgis_plugin.hillshade import ShadeStyle, apply_effect, visual_statistics
    from TerraWorkbench.qgis_plugin.processing_history import layer_history
    from TerraWorkbench.qgis_plugin.data_import import import_survey_grid
    from TerraWorkbench.terraworkbench_core.survey_jobs import create_survey_job, run_survey_job
    from TerraWorkbench.terraworkbench_core.survey_store import SurveyStore
    from TerraWorkbench.terraworkbench_core.database_operations import execute_database_operation
    from TerraWorkbench.algorithms.survey_gridding import SurveyPointGriddingAlgorithm

    import numpy as np
    from osgeo import gdal
    import processing

    set_language(args.language)
    provider = TerraWorkbenchProvider()
    QgsApplication.processingRegistry().addProvider(provider)
    project = QgsProject.instance()
    crs = QgsCoordinateReferenceSystem("EPSG:26909")
    project.setCrs(crs)
    prefix = f"kemess-visual-{args.language}-"
    controls = (19130, 19144, 19150, 19153, 19160, 19163, 19170, 19173, 19180, 19183,
                19190, 19200, 19210, 19220, 19231, 19242, 19252)
    map_stems = {"01-survey", "05-select-controls", "07-grid-result", "08-rtp-result",
                 "08-tilt-result", "08-rtp-zoom", "09-cgg-result"}

    def capture(widget, stem, width=920, height=620, *, close=True):
        if not args.tilt_forms_only or stem in {"08-stack", "08-stack-sw"}:
            print("Capture", stem, flush=True)
            path = args.output / (prefix + stem + ".png")
            capture_widget(widget, path, width=width, height=height)
            optimize_png(path, 740 if stem in map_stems else None)
        if close:
            widget.close()

    def combo(widget, value):
        index = widget.findData(value)
        if index < 0:
            raise ValueError(f"{value!r} unavailable: {[widget.itemData(i) for i in range(widget.count())]}")
        widget.setCurrentIndex(index)

    def map_widget(layers, labels, extent):
        widget = QWidget()
        layout = QHBoxLayout(widget)
        canvas = QgsMapCanvas(widget)
        canvas.setCanvasColor(QColor("#f3f5f7"))
        canvas.setDestinationCrs(crs)
        canvas.setLayers(layers)
        layout.addWidget(canvas, 3)
        legend = QVBoxLayout()
        for label in labels:
            item = QLabel(label)
            item.setWordWrap(True)
            legend.addWidget(item)
        legend.addStretch(1)
        layout.addLayout(legend, 1)
        widget.resize(940, 650)
        widget.show()
        app.processEvents()
        canvas.setExtent(extent)
        canvas.refresh()
        canvas.waitWhileRendering()
        return widget

    wizard = TextImportDialog(args.csv)
    wizard.crs.setCrs(crs)
    wizard.create_map.setChecked(True)
    roles = {"x_nad83_9n": "x", "y_nad83_9n": "y", "date_iso": "date",
             "fiducial": "time", "date": "", "time": ""}
    for index in range(wizard.channels.rowCount()):
        name = wizard.channels.item(index, 0).text()
        if name in roles:
            combo(wizard.channels.cellWidget(index, 2), roles[name])
        if name == "line":
            combo(wizard.channels.cellWidget(index, 1), "integer")
        if name == "fiducial":
            wizard.channels.setItem(index, 3, QTableWidgetItem("s"))
    wizard.refresh_preview()
    wizard.tabs.setCurrentIndex(1)
    capture(wizard, "01-import", 1160, 810, close=False)
    wizard.accept()
    assert wizard.options
    state_path = args.work / "workflow.json"

    def checkpoint():
        state_path.write_text(json.dumps(state, ensure_ascii=False, default=str), encoding="utf-8")

    if state_path.exists():
        state = json.loads(state_path.read_text(encoding="utf-8"))
        store = SurveyStore(args.work / "survey")
        database = state["database"]
        path, keys, summary = state["map"]
        package = (Path(path), keys, summary)
    else:
        state = {}
        store = SurveyStore(args.work / "survey", create=True)
        database = store.import_file(args.csv, "Kemess", text_options=wizard.options,
                                     metadata=wizard.survey_metadata)
        store.configure_geometry(database, "x_nad83_9n", "y_nad83_9n", crs.authid(), line="line")
        _, _, package, error = SurveyWorkspaceDialog._try_survey_map(
            store, database, None, print, automatic=True)
        if error or package is None:
            raise ValueError(error or "Survey map unavailable")
        state.update(database=database, map=package)
        checkpoint()
    layers = add_survey_map(project, store, database, "Kemess", package)
    flight, tie = layers["flight_lines"], layers["tie_lines"]
    assert tie.featureCount() == 17, tie.featureCount()
    boundary = layers["survey_boundary"]
    bounds = QgsRectangle(flight.extent())
    bounds.scale(1.08)
    capture(map_widget([tie, flight, boundary],
                       [flight.name() + " · 162", tie.name() + " · 17", boundary.name(), "562 355 · EPSG:26909"],
                       bounds), "01-survey", 940, 650)

    owner = QWidget()
    owner.store, owner.database = store, database
    owner.iface = SimpleNamespace(activeLayer=lambda: tie)
    owner.refresh_channels = lambda: None
    nav = {"x": "x_nad83_9n", "y": "y_nad83_9n", "line": "line"}

    def step(operation, label, previous, channels, parameters, stem, *, initial_stem=None):
        form = SurveyStepDialog(owner, operation, previous)
        for key, value in channels.items():
            if key in form.fields:
                combo(form.fields[key], value)
        if initial_stem:
            capture(form, initial_stem, 940, 810, close=False)
        for key, value in parameters.items():
            editor = form.parameters[key]
            if hasattr(editor, "setValue"):
                editor.setValue(value)
            else:
                combo(editor, value)
        form.confirm.setChecked(True)
        capture(form, stem, 940, 810)
        return form.step(label)

    qc = step("qc", "QC", [], {**nav, "time": "fiducial", "value": "mag_ave_diu",
                               "clearance": "altrad_heli"},
              {"minimum_speed": 10, "maximum_clearance": 250, "maximum_time_gap": 1}, "02-qc")
    if "qc" not in state:
        qc_record, _ = run_survey_job(store, create_survey_job(store, database, [qc]))
        state["qc"] = qc_record["steps"][0]
        checkpoint()
    qc_entry = state["qc"]
    qc_status = qc_entry["channels"]
    def captures(names, stem, **selection):
        if args.tilt_forms_only:
            return
        path = args.output / (prefix + stem + ".png")
        capture_workspace(store.root, database, names, path, workspace_label="Kemess",
                          columns_only=True, **selection)
        optimize_png(path)
    captures(["line", "altrad_heli", *list(qc_status.values())[:2]], "02-qc-result")

    for name, input_channel, expression in (
        ("port_diu", "magport_lag", "c('magport_lag') - c('diurnal_cor')"),
        ("star_diu", "magstar_lag", "c('magstar_lag') - c('diurnal_cor')"),
        ("ave_diu", "port_diu", "(c('port_diu') + c('star_diu')) / 2"),
    ):
        calculator = DatabaseToolDialog(store, database, "calculator", selected=input_channel)
        calculator.expression.setText(expression)
        calculator.unit.setText("nT")
        calculator.output.setText(name)
        capture(calculator, "03-" + name, 890, 260)
        if name not in {row["name"] for row in store.channels(database)}:
            calculator.accept()
            assert calculator.request
            store.derive(database, name, expression, "nT", new_channel_only=True)
    captures(["line", "port_diu", "star_diu", "ave_diu", "mag_ave_diu"], "03-diurnal-result")

    igrf = step("igrf", "IGRF", [], {**nav, "value": "ave_diu", "height": "gpsz", "date": "date_iso"},
                {}, "04-igrf")
    if "igrf" not in state:
        record, _ = run_survey_job(store, create_survey_job(store, database, [igrf]))
        state["igrf"] = record["steps"][0]
        checkpoint()
    raw = state["igrf"]["channels"]["value"]
    captures(["line", "date_iso", "gpsz", "ave_diu", raw], "04-igrf-result")

    tie.selectAll()
    ids = sorted(int(float(feature["line_id"])) for feature in tie.selectedFeatures())
    assert ids == list(controls), ids
    capture(map_widget([tie, flight, boundary], [tie.name() + " · 17", ", ".join(map(str, ids))],
                       bounds), "05-select-controls", 940, 650)
    calibration = SurveyCalibrationDialog(owner, database)
    combo(calibration.fields["line"], "line")
    calibration.review.setChecked(True)
    capture(calibration, "05-accept-controls", 1040, 800, close=False)
    if "mask" not in state:
        calibration.publish_controls()
        print(calibration.status.text(), flush=True)
        state["mask"] = calibration.status.text().split()[-1]
        assert state["mask"].startswith("reviewed_controls_")
        checkpoint()
    calibration.close()
    mask = state["mask"]
    leveling = step("level", "Level", [], {**nav, "value": raw, "control": mask},
                    {"outlier_sigma": 4.5, "neighbor_weight": 4}, "05-level")
    if "level" not in state:
        record, _ = run_survey_job(store, create_survey_job(store, database, [leveling]))
        state["level"] = record["steps"][0]
        checkpoint()
    level = state["level"]
    lev = level["channels"]["value"]
    capture(SurveyLevelDialog(level["details"]), "05-misties", 1080, 620)
    support = step("grid", "PCHIP", [], {**nav, "value": lev, "control": mask},
                   {"method": "traverse_pchip", "cell_size": 50, "blanking_distance": 500,
                    "max_line_gap": 500, "max_sample_gap": 100}, "06-support")
    micro = step("microlevel", "Microlevel", [support], {**nav, "value": lev},
                 {"grid_step": "PCHIP", "line_azimuth": 55, "across_wavelength": args.across, "along_wavelength": 2500},
                 "06-micro", initial_stem="06-micro-defaults")
    print("Microlevel recipe:", micro, flush=True)
    if "micro" not in state:
        record, _ = run_survey_job(store, create_survey_job(store, database, [support, micro]))
        state["micro"] = record["steps"][1]
        checkpoint()
    mlev = state["micro"]["channels"]["value"]
    removed = state["micro"]["channels"]["removed"]
    captures(["line", lev, mlev, removed], "06-micro-result",
             filter_channel="line", filter_values=("10403",))

    target = args.work / "Kemess RMI.tif"
    process = SurveyPointGriddingAlgorithm({
        "workspace": str(store.root), "database": database, **nav, "value": mlev,
        "crs": crs.authid(), "transverse_gradient": "transgrad", "filters": {},
        "date_field": "date_iso",
        "versions": {row["name"]: row["version_id"] for row in store.channels(database)
                     if row["name"] in {*nav.values(), mlev, "transgrad", "date_iso"}},
    })
    process.setProvider(provider)
    process.initAlgorithm()
    dialog = ChannelGriddingDialog(process)
    gridding = {"METHOD": 6, "CROSS_METHOD": 2, "GRADIENT_FIELD": "transgrad",
                "CELL_SIZE": 50, "LINE_BLANKING": 500, "LINE_GAP": 500, "SAMPLE_GAP": 100,
                "EXCLUDE_LINES": ",".join(map(str, controls)), "TARGET_CRS": crs,
                "OUTPUT": target.name}
    dialog.setParameters(gridding)
    capture(dialog, "07-grid", 1080, 900)
    if not target.exists():
        print("Run final QGIS geoprocessing grid", flush=True)
        processing.run(process, {**gridding, "OUTPUT": str(target)})

    rmi = QgsRasterLayer(str(target), target.stem)
    assert rmi.isValid()
    project.addMapLayer(rmi)
    apply_default_ramp(rmi)
    capture(map_widget([rmi], [rmi.name(), "50 m · nT · EPSG:26909"], rmi.extent()),
            "07-grid-result", 940, 650)
    rtp_id, tilt_id = "terraworkbench:reduction_to_pole_igrf", "terraworkbench:tilt"
    field = {"FIELD_MODE": 0, "INCLINATION": 75.15, "DECLINATION": 19.11}
    rtp = PipelineStep(rtp_id, {**field, "FFT_DETREND_ORDER": 0, "FFT_PADDING_PERCENT": 25,
                               "FFT_TAPER_PERCENT": 100, "FFT_RESTORE_TREND": 0})
    tilt = PipelineStep(tilt_id, {"VERTICAL_POSITIVE": 1, "HORIZONTAL_METHOD": 2, "LOWPASS": 0})
    dock = FilterStackDock()
    combo(dock.layer_combo, rmi.id())
    for item in (rtp, tilt):
        dock.choose_algorithm_id(item.algorithm_id)
        dock.add_step()
        dock.show_step_parameters(dock.step_list.count() - 1)
        for key, value in item.parameters.items():
            editor, _ = dock._parameter_editors[key]
            if hasattr(editor, "setCurrentIndex"):
                editor.setCurrentIndex(value)
            else:
                editor.setText(str(value))
        assert dock.update_current_parameters()
        capture(dock.inspector, "08-rtp" if item is rtp else "08-tilt",
                890, 765 if item is rtp else 300)
    dock.output_directory.setText("Kemess")
    dock.keep_intermediate.setChecked(True)
    capture(dock, "08-stack", 780, 760, close=False)
    dock.final_extent_edit.setText("633620,642620,6307977,6316977")
    capture(dock, "08-stack-sw", 780, 760, close=False)
    if args.tilt_forms_only:
        dock.close()
        return
    dock.final_extent_edit.clear()
    dock.output_directory.setText(str(profile / "stack-full"))
    with (patch.object(QMessageBox, "information", return_value=QMessageBox.Ok),
          patch.object(QMessageBox, "critical", side_effect=lambda *a: print(a[-1], flush=True))):
        dock.run_stack()
    tilt_layer = project.mapLayersByName("Kemess RMI > RTP > TDR")[0]
    stack_outputs = [stage["path"] for stage in dock.last_stages[1:]]
    report = {}
    for cutoff in (0, 250):
        for name, extent in (("full", None), ("SW", QgsRectangle(633620, 6307977, 642620, 6316977))):
            short = f"{cutoff}-{name}"
            destination = profile / ("stack-" + short)
            run_steps = [rtp, PipelineStep(tilt_id, {**tilt.parameters, "LOWPASS": cutoff})]
            destination.mkdir()
            if short == "0-full":
                outputs = stack_outputs
            else:
                _, outputs = run_filter_stack(rmi, 1, run_steps, output_directory=destination,
                                              keep_intermediate=True, final_extent=extent)
            joint = processing.run("terraworkbench:rtp_tilt", {
                "INPUT": rmi, **field, "TILT_HORIZONTAL_METHOD": 1, "TILT_LOWPASS": cutoff,
                **({"FINAL_EXTENT": "633620,642620,6307977,6316977 [EPSG:26909]"} if extent else {}),
                "OUTPUT": str(destination / "legacy-rtp.tif"), "TILT": str(destination / "legacy-tilt.tif"),
            })
            report[short] = {}
            for key, path in zip(("OUTPUT", "TILT"), outputs):
                separate, legacy = (gdal.Open(str(file)) for file in (path, joint[key]))
                assert separate.GetGeoTransform() == legacy.GetGeoTransform()
                a, b = separate.ReadAsArray(), legacy.ReadAsArray()
                np.testing.assert_allclose(a, b, rtol=0, atol=1e-6, equal_nan=True)
                report[short][key] = {"max_error": float(np.nanmax(np.abs(a - b))),
                                      "range": [float(np.nanmin(a)), float(np.nanmax(a))]}
    (args.work / ("spectral-" + args.language + ".json")).write_text(json.dumps(report, indent=2))
    rtp_layer = QgsRasterLayer(stack_outputs[0], "Kemess RMI > RTP")
    apply_default_ramp(rtp_layer, rtp_id)
    for stem, layer, unit in (("rtp", rtp_layer, "nT"), ("tilt", tilt_layer, "°")):
        shading = layer.renderer()
        if stem == "tilt":
            assert abs(shading.classificationMin()) <= 90 and abs(shading.classificationMax()) <= 90
        capture(map_widget([layer], [layer.name(), unit, "EPSG:26909"], layer.extent()),
                "08-" + stem + "-result", 940, 650)

    shade = QgsRasterLayer(stack_outputs[0], "Hillshade")
    apply_effect(rtp_layer, shade, ShadeStyle(), visual_statistics(rtp_layer))
    zoom = QgsRectangle(636100, 6322450, 637450, 6323400)
    shade_label = text("Visual hillshade", "Sombreado visual", "Sombreamento visual")
    capture(map_widget([shade, rtp_layer], [rtp_layer.name(), shade_label, "EPSG:26909"], zoom),
            "08-rtp-zoom", 940, 650)

    filename, = args.grids.glob("Search_III_50m_MAGge_RMI_2017_HeliMAG_UTM09n.*")
    # Open the regular Qt chooser offscreen with its local navigation hidden.
    chooser = QFileDialog()
    chooser.setOption(QFileDialog.DontUseNativeDialog)
    chooser.setWindowTitle(text("Import survey grid", "Importar grilla de levantamiento",
                                "Importar grade de levantamento"))
    chooser.setDirectory(str(args.grids))
    chooser.setFileMode(QFileDialog.ExistingFile)
    chooser.setNameFilter("Geosoft GRD (*.grd *.GRD)")
    chooser.selectFile(filename.name)
    for name in ("lookInCombo", "sidebar", "backButton", "forwardButton", "toParentButton"):
        child = chooser.findChild(QWidget, name)
        if child is not None:
            child.hide()
    capture(chooser, "09-cgg-import", 910, 335)
    converted = args.work / "CGG_MAGge_RMI.tif"
    if not converted.exists():
        import_survey_grid(filename, converted)
    cgg = QgsRasterLayer(str(converted), "CGG · MAGge_RMI")
    if not cgg.crs().isValid():
        cgg.setCrs(crs)
    assert cgg.isValid() and cgg.rasterUnitsPerPixelX() == 50
    apply_default_ramp(cgg)
    capture(map_widget([cgg], ["CGG · MAGge_RMI", "50 m · nT · EPSG:26909"], rmi.extent()),
            "09-cgg-result", 940, 650)

    if args.mvi:
        from shapely.geometry import box

        if "mvi_database" not in state:
            cx, cy = 636772.638, 6322926.723
            polygon = box(cx - 2000, cy - 2000, cx + 2000, cy + 2000)
            clipped = execute_database_operation(
                store, database, operation="clip", output="Kemess · 4 km", **nav, polygon_wkb=polygon.wkb)
            state["mvi_database"] = clipped["database"]
            checkpoint()
        database = owner.database = state["mvi_database"]
        if "rmi_flights" not in {row["name"] for row in store.channels(database)}:
            store.derive(database, "rmi_flights", f"where(c('{mask}') == 0, c('{mlev}'), null)",
                         "nT", new_channel_only=True)
        mvi = step("inversion", "MVI", [], {**nav, "value": "rmi_flights", "height": "gpsz"},
                   {"kind": "mvi", "cell_xy": 500, "cell_z": 400, "depth": 1600,
                    "padding": 2, "iterations": 2, "sigma": 10, "max_cells": 8000,
                    "field_amplitude": 56562, "field_inclination": 75.15,
                    "field_declination": 17.15}, "10-mvi")
        if "mvi" not in state:
            record, _ = run_survey_job(store, create_survey_job(store, database, [mvi]))
            state["mvi"] = record["steps"][0]
            checkpoint()
        captures(["line", "rmi_flights", *state["mvi"]["channels"].values()], "10-mvi-result")

    combo(dock.layer_combo, tilt_layer.id())
    history = layer_history(tilt_layer)
    steps = history["steps"]
    print("Tilt history:", [(entry["kind"], entry["tool"]) for entry in steps], flush=True)
    assert {"source", "database"} <= {entry["kind"] for entry in steps}
    assert [entry["tool"] for entry in steps[-3:]] == [
        "terraworkbench:grid_survey_points", rtp_id, tilt_id,
    ]
    capture(dock.show_processing_history(), "11-history", 1280, 650)
    dock.close()
    project.clear()
    print("Kemess capture complete:", args.language, flush=True)


if __name__ == "__main__":
    main()
