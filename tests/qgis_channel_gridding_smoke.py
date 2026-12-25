"""Isolated actual-checkout form, automatic cell, tasks, styles and ES captures."""

import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile
import time


def main():
    root = Path(__file__).resolve().parents[1]
    evidence = Path(tempfile.mkdtemp(prefix="channel-gridding-"))
    profile = evidence / "profile"
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    os.environ["QGIS_CUSTOM_CONFIG_PATH"] = str(profile)
    spec = importlib.util.spec_from_file_location(
        "TerraWorkbench", root / "__init__.py", submodule_search_locations=[str(root)],
    )
    package = importlib.util.module_from_spec(spec)
    sys.modules["TerraWorkbench"] = package
    spec.loader.exec_module(package)
    sys.path.insert(0, str(Path(os.environ["QGIS_PREFIX_PATH"]) / "python/plugins"))
    from qgis.core import (
        QgsApplication, QgsCoordinateReferenceSystem, QgsFeature, QgsGeometry,
        QgsPointXY, QgsProcessing, QgsProcessingProvider, QgsProcessingParameterDefinition,
        QgsProject, QgsVectorLayer,
    )
    from qgis.PyQt.QtCore import QCoreApplication, QPoint, QSettings, QTranslator
    from qgis.PyQt.QtWidgets import QDialogButtonBox, QScrollArea
    from qgis.PyQt.QtGui import QFont, QFontDatabase
    QSettings.setDefaultFormat(QSettings.Format.IniFormat)
    QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope, str(profile / "settings"))
    QCoreApplication.setOrganizationName("TWGrid11")
    QCoreApplication.setApplicationName("Isolated")
    QgsApplication.setPrefixPath(os.environ["QGIS_PREFIX_PATH"], True)
    app = QgsApplication([], False, str(profile))
    app.initQgis()
    QFontDatabase.addApplicationFont(str(Path(os.environ["WINDIR"]) / "Fonts/arial.ttf"))
    app.setFont(QFont("Arial", 10))
    from processing.core.Processing import Processing
    Processing.initialize()
    from TerraWorkbench.algorithms.survey_gridding import SurveyPointGriddingAlgorithm
    from TerraWorkbench.ui.channel_gridding_dialog import ChannelGriddingDialog, visible_parameters
    from TerraWorkbench.ui.survey_gridding_dialog import SurveyGriddingDialog
    from TerraWorkbench.ui.i18n import set_language
    from TerraWorkbench.terraworkbench_core.gridding_parameters import METHOD_PARAMETERS
    from osgeo import gdal
    import numpy as np

    assert os.path.normcase(os.path.realpath(sys.modules[ChannelGriddingDialog.__module__].__file__)).startswith(os.path.normcase(os.path.realpath(root)))
    assert os.path.normcase(os.path.realpath(QgsApplication.qgisSettingsDirPath())).startswith(os.path.normcase(os.path.realpath(profile)))

    class Provider(QgsProcessingProvider):
        def id(self):
            return "grid11"

        def name(self):
            return "Grid11"

        def loadAlgorithms(self):
            self.addAlgorithm(SurveyPointGriddingAlgorithm())

    provider = Provider()
    QgsApplication.processingRegistry().addProvider(provider)
    QgsProject.instance().setCrs(QgsCoordinateReferenceSystem("EPSG:32718"))
    points = QgsVectorLayer("Point?crs=EPSG:32718&field=z:double&field=line:string&field=date:string", "Synthetic", "memory")
    features = []
    for line, y in (("A", 0), ("B", 20), ("C", 40), ("CONTROL", 200)):
        for x in range(0, 61, 10):
            feature = QgsFeature(points.fields())
            feature.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(500000 + x, 8500000 + y)))
            feature.setAttributes([float(2*x - y + 10), line, "19990101" if line == "CONTROL" else "20170530"])
            features.append(feature)
    points.dataProvider().addFeatures(features)
    points.updateExtents()
    QgsProject.instance().addMapLayer(points)
    checks = []

    def check(value, description):
        assert value, description
        checks.append(description)
        print("PASS", description, flush=True)

    def pump(predicate, seconds=60):
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            app.processEvents()
            if predicate():
                app.processEvents()
                return
            time.sleep(.01)
        raise AssertionError("Timeout")

    from test_kemess_grid_provenance import CRS, FINAL_CHANNEL, build_kemess_survey

    store, database, _ = build_kemess_survey(evidence)
    versions = {row["name"]: row["version_id"] for row in store.channels(database)}
    descriptor = {
        "workspace": str(store.root), "database": database, "crs": CRS,
        "x": "east", "y": "north", "value": FINAL_CHANNEL, "line": "line", "filters": {},
        "versions": {name: versions[name] for name in ("east", "north", "line", FINAL_CHANNEL)},
    }
    set_language("en")
    configured = SurveyPointGriddingAlgorithm(descriptor)
    configured.setProvider(provider)
    configured.initAlgorithm()
    workspace_dialog = ChannelGriddingDialog(configured)
    workspace_dialog.setParameters({"METHOD": 0, "CELL_SIZE": 50., "TARGET_CRS": CRS})
    workspace_dialog.show()
    workspace_results = []
    workspace_dialog.algorithmFinished.connect(
        lambda ok, result: workspace_results.append((ok, result)),
    )
    workspace_dialog.runAlgorithm()
    pump(lambda: bool(workspace_results))
    ok, result = workspace_results[-1]
    check(ok, "Kemess synthetic workspace gridding succeeds")
    project = QgsProject.instance()
    layer, = [layer for layer in project.mapLayers().values() if layer.source() == result["OUTPUT"]]
    check(layer.name() == f"Grid {FINAL_CHANNEL} 50 m",
          "Kemess derived grid name: " + layer.name())
    check(project.layerTreeRoot().findLayer(layer.id()).name() == layer.name(),
          "Kemess Layers panel uses the derived grid name")
    workspace_dialog.close()

    for language in ("es", "en", "pt"):
        translator = QTranslator()
        translator.load(str(Path(os.environ["QGIS_PREFIX_PATH"]) / ("i18n/qgis_" + language + ".qm")))
        app.installTranslator(translator)
        set_language(language)
        algorithm = QgsApplication.processingRegistry().createAlgorithmById("grid11:grid_survey_points")
        check(algorithm.parameterDefinition("METHOD").defaultValue() == 0, "Processing API keeps IDW default " + language)
        check(all(algorithm.parameterDefinition(key).flags() & QgsProcessingParameterDefinition.Flag.FlagAdvanced
                  for key in set().union(*METHOD_PARAMETERS.values()) - set(METHOD_PARAMETERS[0])), "nondefault controls advanced " + language)
        d = algorithm.createCustomParametersWidget()
        check(isinstance(d, ChannelGriddingDialog), "own form " + language)
        panel = d.mainWidget()
        check(panel.raw_parameters()["METHOD"] == 5, "simple form starts with multilevel " + language)
        d.setParameters({"INPUT": points.id(), "VALUE_FIELD": "z", "LINE_FIELD": "line", "EXCLUDE_LINES": "CONTROL", "OUTPUT": str(evidence / (language + ".tif"))})
        d.show()
        app.processEvents()
        check(d.buttonBox().button(QDialogButtonBox.StandardButton.Close).text() == {
            "en": "Close", "es": "Cerrar", "pt": "Fechar",
        }[language], "plugin language controls Close " + language)
        for method in range(7):
            d.setParameters({"METHOD": method})
            app.processEvents()
            expected = visible_parameters(method) - {"GRADIENT_FIELD"}
            check(panel.visible_parameters == expected, f"method fields {language} {method}")
            check(all(widget.isVisible() == (key in panel.visible_parameters) and label.isVisible() == (key in panel.visible_parameters) for key, (label, widget) in panel.rows.items()), f"actual widget visibility {language} {method}")
            scroll = panel.findChild(QScrollArea)
            first_label = panel.rows["INPUT"][0]
            check(first_label.mapTo(scroll.widget(), QPoint(0, 0)).y() < 35,
                  f"form starts at top without expanding gap {language} {method}")
        d.setParameters({"METHOD": 6, "CROSS_METHOD": 2, "GRADIENT_FIELD": "z"})
        app.processEvents()
        check(panel.visible_parameters == visible_parameters(6), "gradient controls for measured mode " + language)
        check(all(widget.isVisible() for widget in panel.rows["GRADIENT_FIELD"]), "visible gradient selector " + language)
        check(panel.raw_parameters()["GRADIENT_FIELD"] == "z", "gradient field roundtrip " + language)
        d.setParameters({"CROSS_METHOD": 1})
        app.processEvents()
        check(not any(widget.isVisible() for widget in panel.rows["GRADIENT_FIELD"]), "hidden gradient selector for PCHIP " + language)
        d.setParameters({"METHOD": 5})
        pump(lambda: panel.preview_size is not None)
        check(abs(panel.preview_size - 5) < 1e-9, "line spacing/4 excluding control line " + language)
        check(panel.createProcessingParameters()["CELL_SIZE"] == panel.preview_size, "run uses visible cell size " + language)
        check(panel.createProcessingParameters()["RANGRID_BLANKING"] == -1., "new dialog proposes automatic blanking " + language)
        check("40.000" in panel.preview_label.text(), "shows twice the observed line spacing " + language)
        if language == "es":
            for method, name in ((5, "minimum-curvature-es"), (0, "idw-es")):
                d.setParameters({"METHOD": method})
                pump(lambda: panel.preview_size is not None)
                app.processEvents()
                check(d.grab().save(str(evidence / (name + ".png"))), "capture " + name)
            d.open_advanced()
            check(isinstance(d.advanced_dialog, SurveyGriddingDialog) and not isinstance(d.advanced_dialog, ChannelGriddingDialog), "advanced opens complete Processing")
            check(d.advanced_dialog.mainWidget().wrappers["EXCLUDE_LINES"].parameterValue() == "CONTROL", "advanced keeps exclusions")
            d.advanced_dialog.close()
            pump(lambda: d.advanced_dialog is None)
            check(d.runButton().isEnabled(), "advanced handoff restores simple runner")
            d.setParameters({"METHOD": 5, "LINE_SPACING_DIVISOR": 1})
            panel.wrappers["OUTPUT"].setParameterValue(None, panel.processing_context)
            pump(lambda: panel.preview_size is not None)
            output_definition = panel.createProcessingParameters()["OUTPUT"]
            check(output_definition.sink.staticValue() == QgsProcessing.TEMPORARY_OUTPUT,
                  "dialog requests a real temporary destination")
            check(abs(panel.preview_size - 4) < 1e-9, "line spacing/5 preview")
            results = []
            d.algorithmFinished.connect(lambda ok, result: results.append((ok, result)))
            d.runAlgorithm()
            try:
                pump(lambda: bool(results) or d.feedback is None, seconds=20)
                check(bool(results) and results[-1][0], "cancellable Processing task succeeded")
            except AssertionError:
                print(d.feedback.textLog() if d.feedback else d.messageBar().currentItem(), flush=True)
                raise
            ds = gdal.Open(results[-1][1]["OUTPUT"])
            grid = ds.ReadAsArray()
            check(float(ds.GetMetadataItem("RANGRID_BLANKING")) == 40.0, "runs with the suggested blanking")
            check(ds.GetMetadataItem("SURVEY_START") == "2017-05-30", "copies date from included observations")
            check(grid.shape == (11, 16), "control line excluded from output extent")
            xx, yy = np.meshgrid(np.arange(16)*4, np.arange(10, -1, -1)*4)
            np.testing.assert_allclose(grid, 2*xx - yy + 10, atol=.05)
            check(True, "multilevel recovers synthetic plane")
            ds = None
            rasters = [layer for layer in QgsProject.instance().mapLayers().values() if layer.source() == results[-1][1]["OUTPUT"]]
            check(len(rasters) == 1 and rasters[0].renderer().type() == "singlebandpseudocolor", "result loaded once with palette")
            check(rasters[0].name() == "Grilla z 4 m", "grid layer name includes channel and cell size")
            # A file the user names keeps that name in the layer list and filter sources.
            named = evidence / "MAG_final.tif"
            d.setParameters({"OUTPUT": str(named)})
            pump(lambda: panel.preview_size is not None)
            results.clear()
            d.runAlgorithm()
            pump(lambda: bool(results))
            named_layers = [layer for layer in QgsProject.instance().mapLayers().values() if Path(layer.source()) == named]
            check(results[-1][0] and len(named_layers) == 1 and named_layers[0].name() == "MAG_final", "user-named grid keeps its file name")
            # Manual override and a real cancellation use the inherited task runner.
            d.setParameters({"METHOD": 0, "CELL_SIZE": .02, "OUTPUT": str(evidence / "cancelled.tif")})
            results.clear()
            d.runAlgorithm()
            d.feedback.cancel()
            # QGIS may finish cancellation without emitting algorithmFinished.
            pump(lambda: d.feedback is None)
            check((not results or not results[-1][1].get("OUTPUT"))
                  and not (evidence / "cancelled.tif").exists(), "cancelled task publishes no raster")
            d.setParameters({"METHOD": 1, "CELL_SIZE": 10., "OUTPUT": str(evidence / "nearest.tif")})
            results.clear()
            d.runAlgorithm()
            pump(lambda: bool(results))
            check(results[-1][0], "manual cell override executes after cancellation")
            d.setParameters({"CELL_SIZE": 0., "LINE_FIELD": "", "EXCLUDE_LINES": ""})
            pump(lambda: panel.preview_size is not None)
            check("densidad" in panel.preview_label.text(), "density fallback explicitly labelled")
            d.setParameters({"TARGET_CRS": "EPSG:4326"})
            results.clear()
            d.runAlgorithm()
            check(not results, "geographic output CRS rejected before task")

            advanced = SurveyGriddingDialog(
                QgsApplication.processingRegistry().createAlgorithmById("grid11:grid_survey_points")
            )
            advanced.show()
            advanced_output = evidence / "MAG_advanced.tif"
            advanced.setParameters({
                "INPUT": points.id(), "VALUE_FIELD": "z", "TARGET_CRS": "EPSG:32718",
                "CELL_SIZE": 10., "OUTPUT": str(advanced_output),
            })
            advanced_results = []
            advanced.algorithmFinished.connect(lambda ok, result: advanced_results.append((ok, result)))
            advanced.runAlgorithm()
            pump(lambda: bool(advanced_results), seconds=20)
            matching = [layer for layer in QgsProject.instance().mapLayers().values()
                        if Path(layer.source()) == advanced_output]
            check(advanced_results[-1][0] and len(matching) == 1 and matching[0].name() == "MAG_advanced",
                  "advanced grid uses the explicit filename")
            advanced.close()
        panel.stop_preview()
        pump(lambda: panel.preview_task is None)
        d.close()
        app.removeTranslator(translator)
    check(not any(w.isVisible() and w.isModal() for w in app.topLevelWidgets()), "no modal dialogs left")
    (evidence / "checks.json").write_text(json.dumps({"checks": checks, "checkout": str(root), "profile": QgsApplication.qgisSettingsDirPath()}, ensure_ascii=False, indent=2), encoding="utf-8")
    print("EVIDENCE=" + str(evidence), flush=True)
    QgsProject.instance().clear()
    app.exitQgis()


if __name__ == "__main__":
    main()
