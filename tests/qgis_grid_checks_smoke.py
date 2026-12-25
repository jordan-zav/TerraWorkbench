"""Exercise the three interactive grid checks in an isolated QGIS session."""

import json
import os
from pathlib import Path
import tempfile
from time import monotonic, sleep
from unittest.mock import patch

import numpy as np

from qgis_tilt_stack_smoke import load_package


def pump(app, done, seconds=45):
    deadline = monotonic() + seconds
    while monotonic() < deadline:
        app.processEvents()
        if done():
            return
        sleep(.01)
    raise AssertionError("Timed out waiting for the grid check")


def select(combo, value):
    index = combo.findData(value)
    assert index >= 0, value
    combo.setCurrentIndex(index)


def report(app, dialog):
    panel = dialog.advice.grid_checks
    dialog.run_button.click()
    assert panel.task is not None, dialog.message.text()
    pump(app, lambda: panel.task is None)
    assert panel.last_output is not None, dialog.message.text()
    output = panel.last_output / "report.json"
    assert output.is_file(), dialog.message.text()
    return json.loads(output.read_text(encoding="utf-8")), output.parent


def main(app, directory):
    from osgeo import gdal
    from processing.core.Processing import Processing
    from qgis.core import QgsCoordinateReferenceSystem, QgsFeature, QgsGeometry, QgsProject, QgsRasterLayer, QgsVectorLayer
    from qgis.PyQt.QtCore import QTimer
    from qgis.PyQt.QtGui import QFont, QFontDatabase
    from qgis.PyQt.QtWidgets import QApplication, QMainWindow

    from TerraWorkbench.qgis_plugin.provider import TerraWorkbenchProvider
    from TerraWorkbench.terraworkbench_core.grid_check_files import read_grid, write_check_raster
    from TerraWorkbench.terraworkbench_core.grid_compare import compare_grids
    from TerraWorkbench.terraworkbench_core.grid_line_check import grid_line_check
    from TerraWorkbench.terraworkbench_core.grid_review import review_grid
    from TerraWorkbench.terraworkbench_core.survey_store import SurveyStore
    from TerraWorkbench.ui.evidence_api import capture_widget
    from TerraWorkbench.ui.i18n import set_language
    from TerraWorkbench.ui.survey_dem_dialog import SurveyDemDialog

    class Host:
        def __init__(self):
            self.window = QMainWindow()

        def mainWindow(self):
            return self.window

        def activeLayer(self):
            return None

    def raster(name, grid_x, grid_y, values, unit):
        path = directory / f"{name}.tif"
        write_check_raster(path, values, grid_x, grid_y, crs, unit, backend="gdal")
        layer = QgsRasterLayer(str(path), name, "gdal")
        assert layer.isValid()
        project.addMapLayer(layer)
        return layer

    Processing.initialize()
    QgsApplication.processingRegistry().addProvider(TerraWorkbenchProvider())
    host = Host()
    project = QgsProject.instance()
    crs = "EPSG:32609"
    project.setCrs(QgsCoordinateReferenceSystem(crs))
    x, y = 500000. + np.arange(9.) * 20, 5500000. + np.arange(11.) * 20
    xx, yy = np.meshgrid(x, y, indexing="ij")
    line = np.repeat(np.arange(len(x)), len(y))
    order = np.tile(np.arange(len(y)), len(x))
    controls = line == 4
    values = 2 * np.cos((yy - y[0]) / 60.) + .03 * (xx - x[0])
    field = values.ravel() + controls * 2
    data = np.column_stack((xx.ravel(), yy.ravel(), field, line, order))
    path = directory / "survey.csv"
    np.savetxt(path, data, delimiter=",", header="x,y,field,line,fiducial", comments="",
               fmt=["%.1f", "%.1f", "%.12g", "%d", "%d"])
    store = SurveyStore(directory / "store", create=True)
    db = store.import_file(path, metadata={"crs": crs})
    inputs = {row["name"]: row["version_id"] for row in store.channels(db)}
    store.publish_channels(db, {"sample_nT": field}, units={"sample_nT": "nT"}, inputs=inputs,
                           provenance={"operation": "fixture"})
    store.publish_channels(db, {"reviewed_mask": controls.astype(float)}, units={"reviewed_mask": "1"},
                           inputs=inputs, provenance={"operation": "reviewed_map_controls"})
    first = raster("Grid A", x, y, values.T, "nT")
    dataset = gdal.Open(first.source(), gdal.GA_Update)
    dataset.SetMetadata(dict(CROSS_METHOD="cubic", GRID_LINE_AZIMUTH="0", WORKING_FACTOR="4",
                             LINE_BLANKING="100", MAX_LINE_GAP="100", MAX_SAMPLE_GAP="50"))
    dataset = None
    x2, y2 = x[1::2], y[::2]
    second = raster("Grid B", x2, y2, values[1::2, ::2].T + 1, "")
    a, b = (read_grid(layer.source(), unit="nT", backend="gdal") for layer in (first, second))
    shape = [(x[0]-10, y[0]-10), (x[-1]+10, y[0]-10), (x[-1]+10, y[5]), (x[0]-10, y[5])]
    polygon = QgsVectorLayer(f"Polygon?crs={crs}&field=name:string", "Sectors", "memory")
    feature = QgsFeature(polygon.fields())
    ring = ", ".join(f"{east} {north}" for east, north in [*shape, shape[0]])
    feature.setGeometry(QgsGeometry.fromWkt(f"POLYGON (({ring}))"))
    feature.setAttributes(["South"])
    assert polygon.dataProvider().addFeatures([feature])[0]
    polygon.updateExtents()
    project.addMapLayer(polygon)

    capture = os.environ.get("TW_GRID_CHECK_CAPTURE")
    if capture and os.name == "nt":
        for font in ("arial.ttf", "arialbd.ttf"):
            assert QFontDatabase.addApplicationFont(str(Path(os.environ["WINDIR"]) / "Fonts" / font)) >= 0
        app.setFont(QFont("Arial", 10))
    for locale in ("en", "es", "pt") if capture else ("en",):
        set_language(locale)
        dialog = SurveyDemDialog(host, survey=(store, db))
        dialog.destination = directory
        panel = dialog.advice.grid_checks
        panel.preview = lambda path: None
        dialog.show()

        print(f"START review ({locale})", flush=True)
        select(dialog.mode, "grid-review")
        panel.raster.setLayer(first)
        panel.traces.setChecked(True)
        pump(app, lambda: bool(panel.azimuth.text() or dialog.message.text()))
        assert panel.azimuth.text(), (dialog.message.text(), dialog.line.currentData(), db)
        expected = review_grid(**a, xy=data[:, :2], tracks=np.split(np.arange(len(data)), len(x)),
                               traces=True, crs_backend="gdal")
        actual, folder = report(app, dialog)
        for key in ("along", "across", "vertical", "traces", "azimuth"):
            np.testing.assert_allclose(actual[key], expected[key], atol=1e-12)
        assert (folder / "review.png").is_file()
        if locale == "en":
            from TerraWorkbench.terraworkbench_core.cli import _read
            from TerraWorkbench.terraworkbench_core.survey_advice_cli import run_advice

            recipe = directory / "review.json"
            with patch("TerraWorkbench.ui.grid_check_panel.QFileDialog.getSaveFileName",
                       return_value=(str(recipe), "")):
                panel.export_recipe()
            pump(app, lambda: panel.task is None)
            payload = _read(recipe, recipe.with_suffix(".npz"))
            replay = run_advice("grid-review", payload, raster_backend="gdal")
            np.testing.assert_array_equal(replay["traces"], expected["traces"])
        assert dialog.height.isHidden() and not panel.first.isVisible() and not panel.second.isVisible()
        if capture:
            capture_widget(dialog, Path(capture) / f"grid-review-{locale}.png",
                           width=640, height=dialog.minimumSizeHint().height())

        print(f"START withheld lines ({locale})", flush=True)
        select(dialog.mode, "grid-lines")
        lines = panel.line_check
        select(lines.value, "sample_nT")
        assert lines.mask.currentData() == "reviewed_mask"
        panel.sector_layer.setLayer(polygon)
        panel.sector_name.setField("name")
        lines.provenance.setLayer(first)
        select(lines.alternative, "traverse_pchip")
        pump(app, lambda: not lines.timer.isActive() and lines.proposal_task is None)
        assert lines.step.value() == 20.
        assert lines.lattice.cell.value() == 20.
        actual, folder = report(app, dialog)
        names = list(actual["results"])
        expected = grid_line_check(dict(x=data[:, 0], y=data[:, 1], value=field, line=line, order=order),
                                   {names[0]: dict(method="traverse_cubic", cell_size=20., line_azimuth=0.,
                                                   blanking_distance=100., max_line_gap=100., max_sample_gap=50.),
                                    names[1]: dict(method="traverse_pchip", cell_size=20., line_azimuth=0.,
                                                   blanking_distance=100., max_line_gap=100., max_sample_gap=50.)},
                                   x, y, crs=crs, unit="nT", control_lines=[4], gradient_step=20.,
                                   sectors={"South": shape}, crs_backend="gdal")
        for name in names:
            observed, direct = actual["results"][name], expected["results"][name]
            np.testing.assert_allclose(np.asarray(observed["residual"], float), direct["residual"], atol=1e-12)
            for kind in ("field", "gradient"):
                assert observed[kind] == direct[kind]
                assert observed["sectors"]["South"][kind] == direct["sectors"]["South"][kind]
        assert (folder / "residual-1.csv").is_file()
        if capture:
            capture_widget(dialog, Path(capture) / f"grid-lines-{locale}.png",
                           width=640, height=dialog.minimumSizeHint().height())

        print(f"START comparison ({locale})", flush=True)
        select(dialog.mode, "grid-compare")
        panel.first.setLayer(first)
        panel.second.setLayer(second)
        select(panel.threshold_source, [names[0], "rms"])
        with patch("TerraWorkbench.ui.grid_check_inputs.ask_field_unit", return_value="nT") as prompt:
            actual, folder = report(app, dialog)
            assert prompt.call_count == (1 if locale == "en" else 0)
        expected = compare_grids(a, b, x2, y2, crs=crs, line_check=expected, method=names[0],
                                 sectors={"South": shape}, crs_backend="gdal")
        for key in ("difference", "disagreement"):
            np.testing.assert_allclose(np.asarray(actual[key], float), expected[key], atol=1e-12)
            assert (folder / f"{key}.tif").is_file()
        assert actual["total"] == expected["total"] and actual["sectors"] == expected["sectors"]
        if capture:
            capture_widget(dialog, Path(capture) / f"grid-compare-{locale}.png",
                           width=640, height=dialog.minimumSizeHint().height())
        if locale == "en":
            recipe = directory / "comparison.json"
            with patch("TerraWorkbench.ui.grid_check_panel.QFileDialog.getSaveFileName",
                       return_value=(str(recipe), "")):
                panel.export_recipe()
            assert panel.task is not None
            pump(app, lambda: panel.task is None)
            recipe_data = _read(recipe, recipe.with_suffix(".npz"))
            replay = run_advice("grid-compare", recipe_data, raster_backend="gdal")
            assert replay["total"] == expected["total"]
            with patch("TerraWorkbench.ui.grid_check_panel.QFileDialog.getOpenFileName",
                       return_value=(str(recipe), "")):
                panel.import_recipe()
            imported, _ = report(app, dialog)
            assert imported["total"] == expected["total"]
            panel.clear_recipe()
            second.setCustomProperty("TerraWorkbench/units", "mGal")
            panel.propose_comparison()
            assert "nT / mGal" in panel.comparison_note.text()
            second.setCustomProperty("TerraWorkbench/units", "nT")
            second.setCrs(QgsCoordinateReferenceSystem("EPSG:26909"))
            panel.propose_comparison()
            assert "CRS differ" in panel.comparison_note.text()
            second.setCrs(first.crs())
            panel.propose_comparison()
            before = set(project.mapLayers())
            dialog.run_button.click()
            assert panel.task is not None
            dialog.reject()
            pump(app, lambda: panel.task is None)
            assert panel.last_output is None and set(project.mapLayers()) == before
            select(dialog.mode, "grid-lines")
            lines.provenance.setLayer(None)
            pump(app, lambda: not lines.timer.isActive() and lines.proposal_task is None)

            def read_gridding_form():
                form = QApplication.activeModalWidget()
                try:
                    form.setParameters({"METHOD": 6, "CROSS_METHOD": 3, "CELL_SIZE": 20.,
                                        "LINE_BLANKING": 100., "LINE_GAP": 100., "SAMPLE_GAP": 50.})
                    use = next(button for button in form.buttonBox().buttons() if button.text() == "Use settings")
                    use.click()
                finally:
                    form.reject()

            QTimer.singleShot(50, read_gridding_form)
            lines.settings_button.click()
            assert lines.settings.get("blanking_distance") == 100., lines.note.text()
            select(lines.partition, "production")
            lines.every.setValue(2)
            select(lines.alternative, "minimum_curvature")
            pump(app, lambda: not lines.timer.isActive() and lines.proposal_task is None)
            withheld, _ = report(app, dialog)
            assert withheld["holdout"] == "production"
            assert withheld["results"][names[0]]["field"]["used"] > 0
            assert withheld["results"]["Minimum curvature"]["field"]["used"] > 0
        dialog.close()
        app.processEvents()
        print(f"PASS review, withheld lines and comparison ({locale})", flush=True)


if __name__ == "__main__":
    load_package()
    from qgis.core import QgsApplication
    from qgis.PyQt.QtCore import QSettings
    from qgis_smoke_fixtures import qgis_smoke_application

    output = Path(tempfile.mkdtemp(prefix="tw-grid-checks-"))
    application = QgsApplication([], True, str(output / "profile"))
    QSettings.setDefaultFormat(QSettings.Format.IniFormat)
    QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope, str(output / "settings"))
    with qgis_smoke_application(application):
        main(application, output)
