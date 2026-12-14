"""Offscreen QC, DWT, diagnostics and preview window checks.

Set TW_PUBLIC_AUDIT to exercise the preserved BAS and UAV sources.
Never updates manual captures or the source datasets.
"""
# ruff: noqa: E402
import hashlib
import json
import os
from pathlib import Path
import time

import numpy as np
import pandas as pd
from osgeo import gdal, osr
from qgis.core import QgsApplication, Qgis, QgsProject, QgsRasterLayer, QgsProcessingContext, QgsProcessingFeedback, QgsLayerTreeModel
from qgis.gui import QgsMapCanvas, QgsLayerTreeView
from qgis.PyQt.QtWidgets import QWidget, QHBoxLayout
from qgis.PyQt.QtGui import QFont, QFontDatabase
from qgis.PyQt.QtCore import QTimer
from processing.gui.AlgorithmDialog import AlgorithmDialog as QgsProcessingAlgorithmDialog
from processing.core.Processing import Processing
from qgis_smoke_fixtures import qc_input, qgis_smoke_application

from TerraWorkbench.terraworkbench_core.survey_store import SurveyStore
from TerraWorkbench.terraworkbench_core.survey_text_import import ColumnSpec, TextImportOptions
from TerraWorkbench.terraworkbench_core.survey_jobs import create_survey_job, run_survey_job, read_channels
from TerraWorkbench.qgis_plugin.survey_qc import qc_map, show_qc, prepare_qc_map, publish_qc_map
from TerraWorkbench.ui.survey_workspace_dialog import StoreWorker
from TerraWorkbench.qgis_plugin.provider import TerraWorkbenchProvider
from TerraWorkbench.qgis_plugin.lineaments import read_source
from TerraWorkbench.ui.i18n import set_language
from TerraWorkbench.ui.host_errors import host_error
from TerraWorkbench.ui.evidence_api import capture_widget
from TerraWorkbench.ui.dependency_dialog import DependencyDialog
from TerraWorkbench.algorithms.directional_dwt import DirectionalDwtAlgorithm

S = Path(os.environ["TW_SESSION"]) / ("b-smoke-" + time.strftime("%H%M%S"))
S.mkdir(exist_ok=True)
def main():
    app = QgsApplication([], False, str(S / "profile"))
    with qgis_smoke_application(app):
        status = exercise(app)
    print(status, flush=True)


def exercise(app):
    QFontDatabase.addApplicationFont(str(Path(os.environ["WINDIR"]) / "Fonts/arial.ttf"))
    app.setFont(QFont("Arial", 10))
    assert Qgis.QGIS_VERSION.startswith("3.44.12") and app.platformName() == "offscreen"
    Processing.initialize()
    project = QgsProject.instance()
    provider = TerraWorkbenchProvider()
    app.processingRegistry().addProvider(provider)
    ids = sorted(algorithm.id() for algorithm in provider.algorithms()
                 if not hasattr(algorithm, "legacy_id"))
    (S / "processing-ids.json").write_text(json.dumps(ids, indent=2))
    catalogue = json.loads((Path(__file__).resolve().parents[1] / "docs/reference/catalogues/en/qgis.json")
                           .read_text(encoding="utf-8"))
    assert {item["id"] for item in catalogue["algorithms"]} <= set(ids)
    assert "terraworkbench:directional_dwt" in ids
    assert provider.algorithm("source_depth_werner").parameterDefinition("WINDOW").minimum() == 6

    source_root = os.environ.get("TW_PUBLIC_AUDIT")
    sources = Path(source_root) if source_root else None
    report = {"qgis": Qgis.QGIS_VERSION, "ids": len(ids), "public_qc": {}}
    for dataset in ("BAS", "UAV"):
        path = (
            sources / ("data/Thwaites_mag_final_2019.csv" if dataset == "BAS" else "sources/uav-survey1.dat")
            if sources else qc_input(S / f"{dataset}-input.csv", dataset)
        )
        frame = pd.read_csv(path, sep="," if dataset == "BAS" else "\t", nrows=1024)
        if dataset == "BAS":
            canonical = pd.DataFrame(dict(x=frame.x, y=frame.y, value=frame.MagR,
                                         time=pd.to_timedelta(frame.Time).dt.total_seconds(), line=frame.FlightID, sensor="aircraft"))
            crs = "EPSG:3031"
        else:
            parts = []
            for sensor in (1, 2):
                parts.append(pd.DataFrame(dict(x=frame[f"E{sensor}"], y=frame[f"N{sensor}"], value=frame[f"BT{sensor}"],
                                               time=frame.MAG_POSIXtime, line=f"flight1-sensor{sensor}", sensor=str(sensor))))
            canonical = pd.concat(parts, ignore_index=True)
            crs = "EPSG:32632"
        folder = S / dataset
        folder.mkdir(exist_ok=True)
        csv = folder / "public-sample.csv"
        canonical.to_csv(csv, index=False)
        store = SurveyStore(folder / "workspace", create=True)
        columns = [ColumnSpec(name, "text" if name in ("line", "sensor") else "float", name if name in ("x", "y", "line", "sensor", "time") else "", "m" if name in ("x", "y") else "nT" if name == "value" else "s" if name == "time" else "") for name in canonical]
        db = store.import_file(csv, text_options=TextImportOptions(columns=columns, delimiter=","))
        store.configure_geometry(db, "x", "y", crs, line="line")
        step = dict(id="qc", operation="qc", channels={key: key for key in ("x", "y", "value", "time", "line")},
                    parameters=dict(maximum_time_gap=.5 if dataset == "BAS" else .02, maximum_speed=10., maximum_turn=35., maximum_spacing=50., maximum_value_rate=5.))
        plan = create_survey_job(store, db, [step])
        record, _ = run_survey_job(store, plan)
        assert record["state"] == "complete"
        prepared, errors, pulses = [], [], []
        timer = QTimer()
        timer.timeout.connect(lambda: pulses.append(True))
        timer.start(1)
        worker = StoreWorker(lambda cancel, progress: prepare_qc_map(
            store, db, plan, record["steps"][0], record, canceled=cancel, progress=progress))
        worker.completed.connect(prepared.append)
        worker.failed.connect(errors.append)
        before_layers = set(project.mapLayers())
        worker.start()
        deadline = time.monotonic()+60
        while worker.isRunning():
            app.processEvents()
            time.sleep(.001)
            assert time.monotonic() < deadline
        app.processEvents()
        timer.stop()
        assert prepared and not errors and pulses, errors
        assert set(project.mapLayers()) == before_layers
        async_layer, async_summary = publish_qc_map(prepared[0])
        assert async_layer.featureCount() == len(canonical)
        assert async_layer.renderer().type() == "categorizedSymbol"
        assert async_layer.customProperty("TerraWorkbench/qcReport")
        assert sum(g["samples"] for g in async_summary["groups"]) == len(canonical)
        for locale in ("en", "es", "pt"):
            set_language(locale)
            project.removeAllMapLayers()
            layer, summary = qc_map(store, db, plan, record["steps"][0], record)
            flags = read_channels(store, db, [record["steps"][0]["channels"]["flags"]])
            expected = np.asarray(next(iter(flags.values())))
            if sources is None:
                assert 0 < np.count_nonzero(expected) < len(expected)
            assert sum(group["samples"] for group in summary["groups"]) == len(canonical)
            assert sum(group["failed"] for group in summary["groups"]) == np.count_nonzero(expected)
            assert summary["thresholds"] == plan["steps"][0]["parameters"]
            layer.selectByExpression('"flags" <> 0')
            assert layer.selectedFeatureCount() <= np.count_nonzero(expected)
            layer.removeSelection()
            dialog = show_qc(layer, summary)
            capture_widget(dialog, S / f"qc-summary-{dataset}-{locale}.png")
            panel = QWidget()
            layout = QHBoxLayout(panel)
            canvas = QgsMapCanvas()
            tree = QgsLayerTreeView()
            root = project.layerTreeRoot()
            model = QgsLayerTreeModel(root)
            tree.setModel(model)
            tree.collapseAll()
            tree.setExpanded(model.node2index(root.findLayer(layer.id())), True)
            tree.setMinimumWidth(510)
            layout.addWidget(tree)
            layout.addWidget(canvas, 1)
            canvas.setDestinationCrs(layer.crs())
            canvas.setLayers([layer])
            canvas.setExtent(layer.extent())
            panel.resize(1100, 620)
            panel.show()
            for _ in range(30):
                app.processEvents()
                time.sleep(.01)
            canvas.waitWhileRendering()
            tree.expandAll()
            app.processEvents()
            capture_widget(panel, S / f"qc-map-{dataset}-{locale}.png")
            dialog.close()
            panel.close()
        report["public_qc"][dataset] = {"source": str(path), "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                                        "rows": len(canonical), "summary": summary}

    # A multi-day, multi-flight host fixture checks grouping and authoritative removed.
    from TerraWorkbench.qgis_plugin.survey_compensation_layers import comparison_layers
    fixture = pd.DataFrame([dict(x=i, y=i, before=100+i, corrected=99+i if i<7 else np.nan,
                                 removed=.123456789+i, sensor=str(sensor), day=day, flight=flight)
                            for i, (sensor, day, flight) in enumerate((s,d,f) for s in (1,2) for d in ("2020-07-30","2020-07-31") for f in ("A","B"))])
    fixture_path = S / "comparison.csv"
    fixture.to_csv(fixture_path, index=False)
    store = SurveyStore(S / "comparison-workspace", create=True)
    cols = [ColumnSpec(name, "text" if name in ("sensor","day","flight") else "float", "date" if name=="day" else name if name in ("x","y","sensor","flight") else "", "") for name in fixture]
    db = store.import_file(fixture_path, text_options=TextImportOptions(columns=cols, delimiter=","))
    store.configure_geometry(db, "x", "y", "EPSG:32632")
    step = dict(id="comp", operation="compensation", channels={"value":"corrected", "removed":"removed"}, details={"groups":[]})
    record = dict(id="fixture", steps=[step])
    plan = {"steps":[dict(id="comp", channels={"value":"before","sensor":"sensor","date":"day"}, parameters={"sensor":"1"})]}
    (store.root / "results/survey_job_fixture/comp").mkdir(parents=True)
    layers = comparison_layers(store, db, plan, step, record)
    assert len(layers) == 14
    for layer in layers:
        assert layer.featureCount() == 1
        feature = next(layer.getFeatures())
        assert feature["removed_nt"] == fixture.removed[int(feature["source_row"])]
        assert layer.customProperty("terraworkbench/comparison_date") in ("2020-07-30","2020-07-31")
        assert layer.customProperty("terraworkbench/comparison_flight") in ("A","B")
    report["sensor_date_flight_groups"] = 7

    grid = S / "dwt-input.tif"
    reference = osr.SpatialReference()
    reference.ImportFromEPSG(32632)
    values = np.sin(np.arange(128)[None, :] / 2) + np.zeros((128, 128))
    values[15:18, 11:13] = np.nan
    ds = gdal.GetDriverByName("GTiff").Create(str(grid), 128, 128, 1, gdal.GDT_Float64)
    ds.SetGeoTransform((0, 1, 0, 128, 0, -1))
    ds.SetProjection(reference.ExportToWkt())
    ds.GetRasterBand(1).WriteArray(values)
    ds.GetRasterBand(1).SetNoDataValue(float("nan"))
    ds = None
    layer = QgsRasterLayer(str(grid), "DWT input")
    project.addMapLayer(layer)
    algorithm = DirectionalDwtAlgorithm()
    algorithm.initAlgorithm()
    context = QgsProcessingContext()
    context.setProject(project)
    outputs, ok = algorithm.run(dict(INPUT=layer, BAND=1, FAMILY=2, DIRECTION=0, LEVELS=3, FIRST=1, LAST=3, STRENGTH=.5,
                                   OUTPUT=str(S / "filtered.tif"), REMOVED=str(S / "removed.tif"), MASK=str(S / "mask.tif")), context, QgsProcessingFeedback())
    assert ok, outputs
    filtered = gdal.Open(outputs["OUTPUT"]).ReadAsArray()
    removed = gdal.Open(outputs["REMOVED"]).ReadAsArray()
    np.testing.assert_array_equal(np.isnan(filtered), np.isnan(values))
    np.testing.assert_array_equal(removed, values - filtered)
    window = read_source(str(grid), window=32)
    assert window.values.shape == (32, 32) and window.geotransform == (48, 1, 0, 80, 0, -1)
    for locale in ("en", "es", "pt"):
        set_language(locale)
        assert locale == "en" or "Wavelet levels must" not in host_error(ValueError("Wavelet levels must satisfy 1 <= first <= last <= decomposition <= 4."))
        algorithm = DirectionalDwtAlgorithm()
        algorithm.initAlgorithm()
        form = QgsProcessingAlgorithmDialog(algorithm)
        capture_widget(form, S / f"dwt-form-{locale}.png")
        form.close()
        dependency = DependencyDialog()
        dependency.resize(1280, 850)
        dependency.show()
        app.processEvents()
        dependency.browser.verticalScrollBar().setValue(dependency.browser.verticalScrollBar().maximum())
        dependency.resize(1280, 850)
        dependency.show()
        app.processEvents()
        dependency.browser.verticalScrollBar().setValue(dependency.browser.verticalScrollBar().maximum())
        capture_widget(dependency, S / f"dependencies-{locale}.png")
        dependency.close()
    report["dwt_mask_and_removed"] = True
    report["native_preview_window"] = True
    (S / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return "TW120B_QGIS_OK"



if __name__ == "__main__":
    main()
