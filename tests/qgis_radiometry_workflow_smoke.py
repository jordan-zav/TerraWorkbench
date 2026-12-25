"""Exercise and capture the connected airborne radiometry job in isolated QGIS."""

import argparse
import importlib.util
import json
import os
from pathlib import Path
import sys
from tempfile import mkdtemp

from radiometry_example import import_example, steps

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--language", choices=("en", "es", "pt"), default="en")
    parser.add_argument("--images", type=Path)
    args = parser.parse_args()
    args.work.mkdir(parents=True, exist_ok=True)
    run = Path(mkdtemp(prefix=f"radiometry-{args.language}-", dir=args.work))
    profile = run / "profile"
    profile.mkdir()
    os.environ.update(QT_QPA_PLATFORM="offscreen", QGIS_CUSTOM_CONFIG_PATH=str(profile),
                      QGIS_AUTH_DB_DIR_PATH=str(profile), NUMBA_NUM_THREADS="2")
    sys.path[:0] = [str(ROOT), str(Path(os.environ["QGIS_PREFIX_PATH"]) / "python/plugins")]
    if extra := os.environ.get("TW_QGIS_DEPS"):
        sys.path.append(extra)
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
    from processing.core.Processing import Processing
    from TerraWorkbench.qgis_plugin.provider import TerraWorkbenchProvider

    QSettings.setDefaultFormat(QSettings.Format.IniFormat)
    QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope, str(profile / "settings"))
    QgsApplication.setPrefixPath(os.environ["QGIS_PREFIX_PATH"], True)
    app = QgsApplication([], True, str(profile))
    app.initQgis()
    assert app.platformName() == "offscreen" and Qgis.QGIS_VERSION.startswith("3.44.12")
    translations = []
    locale = "pt_BR" if args.language == "pt" else args.language
    for catalog, directory in (
        (f"qgis_{args.language}", str(Path(os.environ["QGIS_PREFIX_PATH"]) / "i18n")),
        (f"qtbase_{locale}", (QLibraryInfo.path if hasattr(QLibraryInfo, "path") else QLibraryInfo.location)(
            getattr(QLibraryInfo, "LibraryPath", QLibraryInfo).TranslationsPath)),
    ):
        translator = QTranslator()
        if translator.load(catalog, directory):
            app.installTranslator(translator)
            translations.append(translator)
    if os.name == "nt":
        arial = Path(os.environ["WINDIR"]) / "Fonts" / "arial.ttf"
        assert QFontDatabase.addApplicationFont(str(arial)) >= 0
        app.setFont(QFont("Arial", 10))
    Processing.initialize()
    registry = QgsApplication.processingRegistry()
    provider = TerraWorkbenchProvider()
    assert registry.addProvider(provider)
    owner = QWidget()
    try:
        exercise(app, owner, args, run)
    finally:
        sip.delete(owner)
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        QgsProject.instance().clear()
        registry.removeProvider(provider)
        Processing.deinitialize()
        app.exitQgis()
    print(f"PASS QGIS {Qgis.QGIS_VERSION} {args.language} 10 stages and Processing replay", flush=True)


def exercise(app, owner, args, run):
    import numpy as np
    from osgeo import gdal
    import processing
    from qgis.PyQt.QtWidgets import QComboBox
    from qgis.core import QgsProject

    from TerraWorkbench.qgis_plugin.survey_map_import import import_geosoft_observations
    from TerraWorkbench.terraworkbench_core import survey_text_import
    from TerraWorkbench.terraworkbench_core.survey_jobs import read_channels
    from TerraWorkbench.terraworkbench_core.survey_store import SurveyStore
    from TerraWorkbench.ui.evidence_api import capture_widget
    from TerraWorkbench.ui.i18n import set_language
    from TerraWorkbench.ui.survey_job_dialog import SurveyJobDialog, SurveyStepDialog

    set_language(args.language)
    store = SurveyStore(run / "workspace", create=True)
    # Regression: bridge metadata and its native-name collision mapping travel
    # through the actual import adapter into the channel catalogue.
    tiny = run / "gx.csv"
    tiny.write_text("LINE,FIDUCIAL,EASTING,NORTHING,GX_LINE,Live\nL1,1,500000,100000,7,990\n")
    db = import_geosoft_observations(store, tiny, "Geosoft check", {
        "x_field": "EASTING", "y_field": "NORTHING",
        "coordinate_system": {"wkt": "EPSG:32631"},
        "csv_channel_names": {"LINE": "GX_LINE"},
        "channels": [{"name": "EASTING", "unit": "m"}, {"name": "LINE", "unit": "1"},
                     {"name": "Live", "unit": "ms"}],
    })
    units = {row["name"]: row["unit"] for row in store.channels(db)}
    assert units["LINE"] == "" and units["GX_LINE"] == "1" and units["Live"] == "ms"
    source = ROOT / "sample_data/synthetic/radiometry_workflow.csv"
    database = import_example(store, source, survey_text_import)
    owner.store, owner.database = store, database
    owner.refresh_channels = lambda: None
    owner.start = lambda compute, done: done(compute(lambda: False, None))
    job = SurveyJobDialog(owner, database)
    language = args.language
    job.recipe_name.setText({"en": "Radiometry", "es": "Radiometría", "pt": "Radiometria"}[language])
    from TerraWorkbench.ui.survey_job_dialog import SCOPE
    assert "gamma" in SCOPE[0] and "gamma aérea" in SCOPE[1] and "gama aérea" in SCOPE[2]

    def capture(widget, key, height):
        if args.images:
            from scripts.kemess_images import optimize_png

            path = args.images / f"radiometry-{args.language}-{key}.png"
            capture_widget(widget, path, width=920, height=height)
            optimize_png(path)

    for wanted in steps():
        key = wanted["id"]
        form = SurveyStepDialog(job, wanted["operation"], job.steps)
        if key == "qc":
            assert form.fields["k"].currentData() == "raw_k"
            expected = {"en": "Cosmic window (cps)", "es": "Ventana cósmica (cps)", "pt": "Janela cósmica (cps)"}
            assert form.form.labelForField(form.fields["cosmic"]).text() == expected[language]
        elif key in ("live", "background", "radon", "stripping", "height", "concentration", "ratios"):
            assert form.fields["k"].currentData() == wanted["channels"]["k"]
        elif key in ("level", "grid"):
            assert form.fields["value"].currentData() == wanted["channels"]["value"]
        for role, name in wanted["channels"].items():
            editor = form.fields[role]
            index = editor.findData(name)
            assert index >= 0, (role, name)
            editor.setCurrentIndex(index)
        for name, value in wanted["parameters"].items():
            if name == "crs":
                continue
            editor = form.parameters[name]
            if isinstance(editor, QComboBox):
                index = editor.findData(value)
                assert index >= 0, (name, value)
                editor.setCurrentIndex(index)
            else:
                editor.setValue(value)
        form.confirm.setChecked(True)
        actual = form.step(key)
        assert actual["channels"].items() >= wanted["channels"].items(), actual
        capture(form, key, 900 if key in ("background", "stripping", "concentration") else 660)
        form.close()
        job.steps.append(actual)
    job.update_steps()
    job.run()
    assert job.last_record, job.status.text()
    record = job.last_record
    assert record["state"] == "complete", record
    capture(job, "result", 685)
    assert QgsProject.instance().layerTreeRoot().findGroup(job.recipe_name.text()).findLayers()
    results = {entry["id"]: entry for entry in record["steps"]}
    concentration = results["concentration"]["channels"]
    ratios = results["ratios"]["channels"]
    truth_names = ["true_k", "true_u", "true_th", "true_total"]
    data = read_channels(store, database, [*concentration.values(), *ratios.values(), *truth_names])
    k, u, th, total = (data[key] for key in truth_names)
    expected_products = dict(k=k, u=u, th=th, total=total,
                             dose=13.078*k + 5.675*u + 2.494*th, total_dose=total/20,
                             u_th=u/th, u_k=u/k, th_k=th/k)
    maximum_error = {}
    for key, name in {**concentration, **ratios}.items():
        tolerance = 2e-10 if key == "dose" else 2e-11
        np.testing.assert_allclose(data[name], expected_products[key], rtol=0, atol=tolerance)
        maximum_error[key] = float(np.max(np.abs(data[name] - expected_products[key])))
    assert results["level"]["details"]["crossovers"] == 12
    raster_path = store.root / results["grid"]["details"]["raster"]
    history = json.loads(raster_path.with_suffix(".tif.provenance.json").read_text(encoding="utf-8"))
    titles = {item["title"] for item in history["steps"]}
    assert {"import", "rad qc", "rad stripping", "rad concentration", "level", "grid"} <= titles
    raster = gdal.Open(str(raster_path))
    assert raster.GetRasterBand(1).GetUnitType() == "%"
    raster = None
    recipe = store.root / "reviewed-radiometry.json"
    recipe.write_text(json.dumps(record["recipe"]), encoding="utf-8")
    replay = processing.run("terraworkbench:survey_job", {"WORKSPACE": str(store.root), "RECIPE": str(recipe)})
    rerun = json.loads(Path(replay["JOB"]).read_text(encoding="utf-8"))
    assert rerun["state"] == "complete"
    final, repeated = results["grid"]["details"]["grid"], rerun["steps"][-1]["details"]["grid"]
    with np.load(store.root / final) as a, np.load(store.root / repeated) as b:
        np.testing.assert_allclose(a["values"], b["values"], rtol=0, atol=1e-12)
    (run / "summary.json").write_text(json.dumps({
        "language": args.language, "count": len(results), "crossovers": 12,
        "maximum_absolute_residual": maximum_error,
    }, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
