"""QGIS Desktop --code entry: isolated BAS menu checks and whole-window PNGs.

Uses only Qt widgets owned by this process. No desktop input or user settings.
"""

import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import time
import traceback
from unittest.mock import patch

from qgis.core import QgsApplication, QgsProject
from qgis.PyQt.QtCore import QTimer, Qt, QThreadPool
from qgis.utils import iface
from qgis_smoke_fixtures import bas_workspace

SESSION = Path(os.environ["TW_DB_SESSION"])
EVIDENCE = Path(os.environ.get("TW_DB_EVIDENCE", str(SESSION / "qgis")))
EVIDENCE.mkdir(exist_ok=True)


def main():
    import site

    for extra in os.environ.get("TERRAWORKBENCH_TEST_DEPENDENCY_PATH", "").split(
        os.pathsep
    ):
        if extra:
            site.addsitedir(extra)
    root = Path(os.environ["TW_CHECKOUT"])
    sys.path.insert(0, str(root))
    spec = importlib.util.spec_from_file_location(
        "TerraWorkbench", root / "__init__.py", submodule_search_locations=[str(root)]
    )
    package = importlib.util.module_from_spec(spec)
    sys.modules["TerraWorkbench"] = package
    spec.loader.exec_module(package)
    assert Path(package.__file__).resolve() == root / "__init__.py"
    from qgis.core import (
        Qgis,
        QgsCoordinateReferenceSystem,
        QgsFeature,
        QgsGeometry,
        QgsPointXY,
        QgsVectorLayer,
        QgsRasterLayer,
    )
    from qgis.PyQt.QtWidgets import (
        QDialog,
        QDockWidget,
        QFileDialog,
        QMessageBox,
        QGroupBox,
        QVBoxLayout,
    )
    from TerraWorkbench.ui.survey_workspace_dialog import SurveyWorkspaceDialog
    from TerraWorkbench.ui.database_structure_dialog import DatabaseStructureDialog
    from TerraWorkbench.ui.database_tools_dialog import (
        DatabaseToolDialog,
        LineStatisticsDialog,
    )
    from TerraWorkbench.ui.text_import_dialog import TextImportDialog
    from TerraWorkbench.ui.i18n import set_language
    from TerraWorkbench.terraworkbench_core.survey_store import SurveyStore
    from TerraWorkbench.terraworkbench_core.database_operations import number_text
    from TerraWorkbench.qgis_plugin.provider import TerraWorkbenchProvider
    from TerraWorkbench.qgis_plugin.raster_io import read_raster_source
    import numpy as np
    import pyarrow as pa
    import pyarrow.parquet as pq
    from osgeo import gdal, osr

    assert Qgis.QGIS_VERSION.startswith("3.44.12")
    assert Path(QgsApplication.qgisSettingsDirPath()).resolve().is_relative_to(SESSION)
    workspace = SESSION / ("BAS-workspace-" + time.strftime("%H%M%S"))
    store, database, source_line, seconds, expected_rows = bas_workspace(
        workspace, os.environ.get("TW_BAS_WORKSPACE"),
    )
    names = [c["name"] for c in store.channels(database)]

    def read(db=database):
        return pa.Table.from_batches(
            list(store.batches(db, [c["name"] for c in store.channels(db)]))
        )

    original = read()
    assert len(original) == expected_rows
    versions = {c["name"]: c["version_id"] for c in store.channels(database)}
    xy = np.column_stack((original["x"].to_numpy(), original["y"].to_numpy()))
    lines = original[source_line].to_pylist()
    first = next(v for v in lines if v is not None and np.isfinite(v))
    checks, errors, captured, outputs = [], [], [], {}

    def check(value, label):
        assert value, label
        checks.append(label)
        print("PASS " + label, flush=True)

    window = iface.mainWindow()
    for existing_dock in window.findChildren(QDockWidget):
        existing_dock.hide()
    window.resize(1680, 1120)
    window.setWindowTitle("QGIS — TerraWorkbench 1.2.0 — BAS")
    d = SurveyWorkspaceDialog(iface=iface)
    d.setWindowFlags(Qt.WindowType.Widget)
    dock = QDockWidget("TerraWorkbench — BAS", window)
    dock.setWidget(d)
    window.addDockWidget(Qt.DockWidgetArea.BottomDockWidgetArea, dock)
    d.fail = errors.append
    d.set_project(workspace)
    window.show()
    qgis_messages = []
    QgsApplication.messageLog().messageReceived.connect(
        lambda message, tag, level: qgis_messages.append(
            dict(message=message, tag=tag, level=int(level))
        )
    )

    def pump():
        deadline = time.monotonic() + 120
        while time.monotonic() < deadline:
            QgsApplication.processEvents()
            if (
                d.worker is None
                and not QThreadPool.globalInstance().activeThreadCount()
            ):
                QgsApplication.processEvents()
                return
            time.sleep(0.01)
        raise AssertionError("Worker timeout")

    def select_source():
        d.select_database(store.root, database)
        pump()
        d._sheet_channel = "MagR"
        d._line_channel = source_line
        # A fixture-level public project label, before any pixels are generated.
        d._set_result(d.path_label, "BAS — block-selected")

    polygon = QgsVectorLayer("Polygon?crs=EPSG:3031", "BAS review boundary", "memory")
    xmin, ymin = xy.min(axis=0)
    xmax, ymax = xy.max(axis=0)
    midpoint = (xmin + xmax) / 2
    feature = QgsFeature()
    feature.setGeometry(
        QgsGeometry.fromPolygonXY(
            [
                [
                    QgsPointXY(xmin - 1, ymin - 1),
                    QgsPointXY(midpoint, ymin - 1),
                    QgsPointXY(midpoint, ymax + 1),
                    QgsPointXY(xmin - 1, ymax + 1),
                    QgsPointXY(xmin - 1, ymin - 1),
                ]
            ]
        )
    )
    polygon.dataProvider().addFeatures([feature])
    # Render the actual BAS flight tracks in the survey CRS, north up.
    from qgis.core import QgsLineSymbol, QgsFillSymbol

    tracks = QgsVectorLayer("LineString?crs=EPSG:3031", "BAS flight lines", "memory")
    features = []
    start = 0
    for stop in range(1, len(lines) + 1):
        if stop == len(lines) or lines[stop] != lines[start]:
            points = [
                QgsPointXY(float(x), float(y))
                for x, y in xy[start:stop]
                if np.isfinite(x + y)
            ]
            if len(points) >= 2:
                f = QgsFeature()
                f.setGeometry(QgsGeometry.fromPolylineXY(points))
                features.append(f)
            start = stop
    tracks.dataProvider().addFeatures(features)
    tracks.updateExtents()
    tracks.renderer().setSymbol(
        QgsLineSymbol.createSimple({"line_color": "28,101,159", "line_width": "0.5"})
    )
    polygon.renderer().setSymbol(
        QgsFillSymbol.createSimple(
            {
                "color": "226,102,92,45",
                "outline_color": "180,60,50",
                "outline_width": "0.6",
            }
        )
    )
    QgsProject.instance().addMapLayer(tracks)
    QgsProject.instance().addMapLayer(polygon)
    canvas = iface.mapCanvas()
    canvas.setDestinationCrs(QgsCoordinateReferenceSystem("EPSG:3031"))
    extent = tracks.extent()
    extent.scale(1.08)
    canvas.setExtent(extent)
    check(len(features) > 0, "BAS flight tracks constructed from original coordinates")

    def capture(dialog, label):
        # Embed the actual form in the owned QGIS window so grab captures every
        # pixel directly, including the QGIS menus/canvas/docks. No composites.
        for i in range(d.databases_list.count()):
            item = d.databases_list.item(i)
            item.setText(
                item.text().replace("BAS-management13-reviewed", "BAS_processed")
            )
        QgsProject.instance().layerTreeRoot().findLayer(
            polygon.id()
        ).setItemVisibilityChecked(label.startswith("clip-"))
        canvas.setLayers(([polygon] if label.startswith("clip-") else []) + [tracks])
        canvas.setExtent(extent)
        canvas.refresh()
        deadline = time.monotonic() + 1
        while time.monotonic() < deadline or canvas.isDrawing():
            QgsApplication.processEvents()
            time.sleep(0.01)
        check(canvas.layers()[-1].id() == tracks.id(), "flight lines visible " + label)
        panel = QGroupBox(dialog.windowTitle(), window)
        panel.setAutoFillBackground(True)
        panel_layout = QVBoxLayout(panel)
        dialog.setParent(panel, Qt.WindowType.Widget)
        panel_layout.addWidget(dialog)
        dialog.show()
        panel.adjustSize()
        panel.resize(min(1120, max(800, panel.width())), min(1000, panel.height()))
        panel.move(window.width() - panel.width() - 20, 60)
        iface.messageBar().clearWidgets()
        panel.show()
        panel.raise_()
        for _ in range(4):
            QgsApplication.processEvents()
        image = window.grab()
        check(
            image.width() >= 1600 and image.height() >= 1000,
            "full QGIS window " + label,
        )
        path = EVIDENCE / (label + ".png")
        assert image.save(str(path))
        captured.append(
            dict(
                name=path.name,
                sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                width=image.width(),
                height=image.height(),
                form_height=dialog.height(),
            )
        )
        dialog.hide()
        dialog.setParent(d, Qt.WindowType.Dialog)
        panel.hide()
        panel.deleteLater()

    def warning(*args, **kwargs):
        raise AssertionError("Unexpected warning: " + str(args[2:]))

    with patch.object(QMessageBox, "warning", warning):
        for language in ("en", "es", "pt"):
            set_language(language)
            d.retranslate()
            for operation in (
                "format",
                "renumber",
                "reverse",
                "clip",
                "resample",
                "kinematics",
            ):
                select_source()
                menu = d.workspace_menus[
                    "channel"
                    if operation == "format"
                    else "database"
                    if operation in ("clip", "resample")
                    else "line"
                ]
                action = next(
                    a
                    for a in menu.actions()
                    if a.objectName() == "surveyAction_db_" + operation
                )
                before = {r["id"] for r in store.databases()}

                def accept(dialog):
                    if operation == "format":
                        dialog.channel.setCurrentIndex(dialog.channel.findData("MagR"))
                        dialog.unit.setText("nT")
                        dialog.decimals.setValue(3)
                    else:
                        dialog.line.setCurrentIndex(dialog.line.findData(source_line))
                        dialog.output.setText(
                            "BAS_"
                            + {
                                "renumber": "renumbered",
                                "reverse": "reversed",
                                "clip": "clipped",
                                "resample": "resampled",
                            }[operation]
                            if operation != "kinematics"
                            else "BAS_track"
                        )
                    if operation == "renumber":
                        dialog.prefix.setText("L")
                        dialog.first.setValue(100)
                        dialog.increment.setValue(10)
                    elif operation == "reverse":
                        pump()
                        check(
                            dialog.selected.isEnabled(),
                            "reverse bounded line discovery " + language,
                        )
                        for i in range(dialog.selected.count()):
                            item = dialog.selected.item(i)
                            if number_text(
                                float(item.data(Qt.ItemDataRole.UserRole))
                            ) == number_text(first):
                                item.setSelected(True)
                    elif operation in ("resample", "kinematics"):
                        dialog.time.setCurrentIndex(dialog.time.findData(seconds))
                        if operation == "resample":
                            dialog.step.setValue(100.0)
                    capture(dialog, operation + "-" + language)
                    if language == "es":
                        dialog.accept()
                        assert dialog.request is not None
                        return QDialog.DialogCode.Accepted
                    dialog.reject()
                    return QDialog.DialogCode.Rejected

                with patch.object(DatabaseStructureDialog, "exec", accept):
                    action.trigger()
                pump()
                check(
                    not errors,
                    operation + " menu completed " + language + " " + str(errors),
                )
                if language == "es":
                    if operation == "format":
                        channel = next(
                            c
                            for c in SurveyStore(workspace).channels(database)
                            if c["name"] == "MagR"
                        )
                        check(
                            channel["display_format"] == dict(mode="fixed", decimals=3)
                            and channel["unit"] == "nT",
                            "format reopened in a new store",
                        )
                    elif operation == "kinematics":
                        result = read()
                        dist, speed = (
                            result["BAS_track_distance"].to_numpy(),
                            result["BAS_track_speed"].to_numpy(),
                        )
                        clock = original[seconds].to_numpy()
                        same = np.array(
                            [lines[i] == lines[i - 1] for i in range(1, len(lines))]
                        )
                        edges = np.hypot(*np.diff(xy, axis=0).T)
                        np.testing.assert_allclose(
                            np.diff(dist)[same], edges[same], atol=1e-8
                        )
                        np.testing.assert_allclose(
                            speed[1:][same],
                            edges[same] / np.diff(clock)[same],
                            atol=1e-8,
                        )
                        check(
                            True,
                            "BAS distance and incoming-edge speed independently match coordinates/time",
                        )
                    else:
                        new = next(
                            r["id"] for r in store.databases() if r["id"] not in before
                        )
                        outputs[operation] = new
                        result = read(new)
                        check(
                            set(result.column_names) == set(names),
                            operation + " every original channel retained",
                        )
                        if operation == "renumber":
                            check(
                                result[source_line][0].as_py() == "L100",
                                "renumber prefix/start applied",
                            )
                        elif operation == "reverse":
                            index = np.flatnonzero(np.array(lines) == first)
                            for name in names:
                                assert (
                                    result[name]
                                    .take(pa.array(index))
                                    .equals(original[name].take(pa.array(index[::-1])))
                                ), name
                            check(True, "reverse all BAS channels travel together")
                        elif operation == "clip":
                            expected = original.filter(pa.array(xy[:, 0] <= midpoint))
                            for name in names:
                                assert result[name].equals(expected[name]), name
                            check(
                                0 < len(result) < len(original),
                                "clip independently matches polygon half-plane for every channel",
                            )
                        else:
                            check(
                                0 < len(result) < len(original),
                                "resample new station rows",
                            )
                            check(
                                result["fid"].type == original["fid"].type,
                                "resample integer fiducials remain discrete",
                            )
                        pq.write_table(
                            result,
                            EVIDENCE / (operation + "-BAS.parquet"),
                            compression="zstd",
                        )

            # Re-capture compact forms from 17B, again reached from real menus.
            for operation in ("calculator", "split", "join", "statistics"):
                select_source()
                menu = d.workspace_menus[
                    "channel" if operation == "calculator" else "line"
                ]
                action = (
                    d._channel_actions["calculate"]
                    if operation == "calculator"
                    else next(
                        a
                        for a in menu.actions()
                        if a.objectName() == "surveyAction_db_" + operation
                    )
                )

                def compact(dialog):
                    if operation == "join":
                        pump()
                    capture(dialog, operation + "-" + language)
                    if language == "es" and operation == "statistics":
                        dialog.channel.setCurrentIndex(dialog.channel.findData("MagR"))
                        dialog.line.setCurrentIndex(dialog.line.findData(source_line))
                        dialog.accept()
                        return QDialog.DialogCode.Accepted
                    dialog.reject()
                    return QDialog.DialogCode.Rejected

                with patch.object(DatabaseToolDialog, "exec", compact):
                    action.trigger()
                pump()
                if language == "es" and operation == "statistics":
                    report = next(
                        w
                        for w in QgsApplication.topLevelWidgets()
                        if isinstance(w, LineStatisticsDialog) and w.isVisible()
                    )
                    check(
                        "MagR" in report.windowTitle() and "nT" in report.windowTitle(),
                        "statistics title names channel and units",
                    )
                    check(
                        all(
                            len(report.table.item(i, 6).text().split(".")[-1]) == 3
                            for i in range(report.table.rowCount())
                        ),
                        "statistics consistent three decimals",
                    )
                    with patch.object(
                        QFileDialog,
                        "getSaveFileName",
                        return_value=(str(EVIDENCE / "line-statistics.csv"), "CSV"),
                    ):
                        report.export_csv()
                    check(
                        (EVIDENCE / "line-statistics.csv")
                        .read_text(encoding="utf-8-sig")
                        .startswith("channel,unit,line"),
                        "statistics CSV action exported channel and units",
                    )
                    check(
                        report.table.verticalScrollBar().maximum() == 0
                        if report.table.rowCount() <= 15
                        else True,
                        "short statistics report shows every row",
                    )
                    capture(report, "statistics-result-es")
                    report.close()

            # Import a sectioned XYZ exported from a small BAS subset.
            xyz_name = "BAS-sections" if language == "es" else f"BAS-sections-{language}"
            xyz = SESSION / f"{xyz_name}.xyz"
            subset = original.slice(0, 6)
            xyz.write_text(
                "/ X Y Mag\nLine 001\n"
                + "".join(
                    f"{subset['x'][i].as_py()} {subset['y'][i].as_py()} "
                    + ("*" if i == 2 else str(subset["MagR"][i].as_py()))
                    + "\n"
                    + ("Tie 090\n" if i == 2 else "")
                    for i in range(6)
                ),
                encoding="utf8",
            )

            def xyz_accept(dialog):
                dialog.crs.setCrs(QgsCoordinateReferenceSystem("EPSG:3031"))
                dialog.create_map.setChecked(False)
                assert dialog.refresh_preview()
                capture(dialog, "xyz-" + language)
                if language == "es":
                    dialog.accept()
                    assert dialog.options.mode == "geosoft"
                    return QDialog.DialogCode.Accepted
                dialog.reject()
                return QDialog.DialogCode.Rejected

            action = next(
                a
                for a in d.findChildren(type(d._channel_actions["calculate"]))
                if a.objectName() == "surveyAction_import_text"
            )
            with (
                patch.object(
                    QFileDialog, "getOpenFileNames", return_value=([str(xyz)], "")
                ),
                patch.object(TextImportDialog, "exec", xyz_accept),
            ):
                action.trigger()
            pump()
            check(not errors, "XYZ import menu " + language + " " + str(errors))
        xyz_record, = [
            row for row in store.databases() if row["name"].startswith("BAS-sections")
        ]
        assert xyz_record["name"] == "BAS-sections"
        imported = read(xyz_record["id"])
        check(
            imported["XYZ line"].to_pylist() == ["001"] * 3 + ["090"] * 3,
            "XYZ section IDs retained through menu import",
        )
        check(
            imported["Mag"].to_pylist()[2] is None,
            "XYZ star null retained through import",
        )
        check(
            imported["XYZ line type"].to_pylist() == ["traverse"] * 3 + ["tie"] * 3,
            "XYZ traverse and tie retained",
        )

    # North-up GeoTIFF at exactly 30° from grid north, through actual Processing.
    sys.path.insert(0, str(Path(os.environ["QGIS_PREFIX_PATH"]) / "python/plugins"))
    from processing.core.Processing import Processing

    Processing.initialize()
    import processing

    provider = TerraWorkbenchProvider()
    QgsApplication.processingRegistry().addProvider(provider)
    size, ds = 256, 20.0
    xx, yy = np.meshgrid((np.arange(size) + 0.5) * ds, -(np.arange(size) + 0.5) * ds)
    angle = np.deg2rad(30.0)
    parallel = np.cos(2 * np.pi * (xx * np.cos(angle) - yy * np.sin(angle)) / 160.0)
    perpendicular = np.cos(
        2 * np.pi * (xx * np.sin(angle) + yy * np.cos(angle)) / 160.0
    )
    geo = (500000.0, ds, 0.0, 9000000.0, 0.0, -ds)
    srs = osr.SpatialReference()
    srs.ImportFromEPSG(32718)
    amplitudes = {}
    for name, values in [("parallel", parallel), ("perpendicular", perpendicular)]:
        source = str(EVIDENCE / ("north-up-30-" + name + ".tif"))
        dsout = gdal.GetDriverByName("GTiff").Create(
            source, size, size, 1, gdal.GDT_Float64
        )
        dsout.SetGeoTransform(geo)
        dsout.SetProjection(srs.ExportToWkt())
        dsout.GetRasterBand(1).WriteArray(values)
        dsout = None
        layer = QgsRasterLayer(source, name)
        alg = QgsApplication.processingRegistry().algorithmById(
            "terraworkbench:decorrugation"
        )
        from TerraWorkbench.ui.workflow_dock import algorithm_defaults

        params = algorithm_defaults(alg)
        params.update(
            INPUT=layer,
            BAND=1,
            OUTPUT=str(EVIDENCE / ("decorrugated-" + name + ".tif")),
            LINE_AZIMUTH=30.0,
            CUTOFF_WAVELENGTH=500.0,
            ORDER=4,
            ANGULAR_WIDTH=15.0,
            FFT_DETREND_ORDER=0,
            FFT_PADDING_PERCENT=0,
            FFT_TAPER_PERCENT=0,
            FFT_RESTORE_TREND=0,
        )
        result = processing.run("terraworkbench:decorrugation", params)
        grid = read_raster_source(result["OUTPUT"], 1)
        check(grid.geotransform == geo, "north-up raster geotransform retained " + name)
        a, b = values[32:-32, 32:-32], grid.values[32:-32, 32:-32]
        amplitude = float(np.sum(a * b) / np.sum(a * a))
        amplitudes[name] = amplitude
    check(
        abs(amplitudes["parallel"]) < 0.1,
        "30 degree parallel acquisition stripes suppressed",
    )
    check(
        amplitudes["perpendicular"] > 0.95, "30 degree perpendicular stripes retained"
    )

    from TerraWorkbench.qgis_plugin.plugin import TerraWorkbenchPlugin
    from TerraWorkbench.scripts.capture_workflow_stages import capture as capture_stages

    QgsApplication.processingRegistry().removeProvider(provider)
    plugin = TerraWorkbenchPlugin(iface)

    def close_dependency():
        from qgis.PyQt.QtWidgets import QApplication

        w = QApplication.activeModalWidget()
        if w is not None and hasattr(w, "close_button"):
            w.close_button.click()

    QTimer.singleShot(500, close_dependency)
    plugin.initGui()
    plugin.filter_stack_dock.hide()
    QgsProject.instance().layerTreeRoot().findLayer(
        polygon.id()
    ).setItemVisibilityChecked(False)
    canvas.setLayers([tracks])
    canvas.setExtent(extent)
    canvas.refresh()
    os.environ["TW_SESSION"] = str(SESSION)
    stages = (
        capture_stages(iface, plugin, d, EVIDENCE / "stages")
        if not os.environ.get("TW_SKIP_STAGES")
        else []
    )
    (EVIDENCE / "stages.json").write_text(
        json.dumps(stages, ensure_ascii=False, indent=2), encoding="utf8"
    )
    plugin.unload()

    check(
        {
            c["name"]: c["version_id"]
            for c in store.channels(database)
            if c["name"] in versions
        }
        == versions,
        "all original BAS versions unchanged",
    )
    final = read()
    check(
        all(original[n].equals(final[n]) for n in names),
        "all original BAS observations unchanged",
    )
    check(
        not any("Traceback" in m["message"] for m in qgis_messages),
        "no Python errors in QGIS message log",
    )
    d.dispose()
    pump()
    (EVIDENCE / "qgis-messages.json").write_text(
        json.dumps(qgis_messages, ensure_ascii=False, indent=2), encoding="utf8"
    )
    report = dict(
        count=len(checks),
        checks=checks,
        checkout=str(root),
        qgis=Qgis.QGIS_VERSION,
        original_rows=len(original),
        captured=captured,
        outputs=outputs,
        decorrugation=amplitudes,
    )
    (EVIDENCE / "checks.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
    )


def guarded():
    try:
        main()
        (EVIDENCE / "outcome.json").write_text('{"success": true}\n')
    except BaseException:
        (EVIDENCE / "error.log").write_text(traceback.format_exc(), encoding="utf8")
    finally:
        QgsProject.instance().clear()
        QgsProject.instance().setDirty(False)
        QTimer.singleShot(200, iface.mainWindow().close)


QTimer.singleShot(2500, guarded)
