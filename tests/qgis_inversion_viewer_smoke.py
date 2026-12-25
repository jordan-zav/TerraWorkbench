"""Real QGIS offscreen checks: frozen G/M/V, lossless rasters and dock lifecycle.

Requires TW_VIEWER_SESSION and TW_VIEWER_ROOT. Frozen sources are opened only
for reading; conversions and rasters are written to the isolated session.
"""

# ruff: noqa: E402
import hashlib
import gc
import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile
import time
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
from qgis_smoke_fixtures import inversion_inputs, qgis_smoke_application

ROOT = Path(os.environ["TW_VIEWER_ROOT"])
SESSION = Path(os.environ["TW_VIEWER_SESSION"])
frozen_source = os.environ.get("TW_VIEWER_FROZEN")
FROZEN = Path(frozen_source) if frozen_source else inversion_inputs(SESSION / "generated-inputs")
sys.path.insert(0, str(ROOT))
spec = importlib.util.spec_from_file_location("TerraWorkbench", ROOT / "__init__.py", submodule_search_locations=[str(ROOT)])
package = importlib.util.module_from_spec(spec)
sys.modules["TerraWorkbench"] = package
spec.loader.exec_module(package)

from qgis.PyQt.QtCore import Qt, QEventLoop, QTimer  # noqa: E402
from qgis.PyQt.QtGui import QFont, QFontDatabase  # noqa: E402
from qgis.PyQt.QtWidgets import QMainWindow, QPushButton  # noqa: E402
from qgis.core import (  # noqa: E402
    QgsApplication, Qgis, QgsProject, QgsCoordinateReferenceSystem,
    QgsProcessingContext, QgsProcessingFeedback,
    QgsPointXY, QgsMapRendererSequentialJob, QgsFeature, QgsGeometry, QgsVectorLayer,
)
from qgis.gui import QgsMapCanvas, QgsMessageBar  # noqa: E402
from osgeo import gdal  # noqa: E402

from TerraWorkbench.terraworkbench_core.inversion_viewer import inversion_review, load_inversion_result
from TerraWorkbench.qgis_plugin.inversion_layers import write_section
from TerraWorkbench.algorithms.inversion_viewer import LoadInversionResultAlgorithm
from TerraWorkbench.ui.inversion_viewer import InversionViewerDock
from TerraWorkbench.ui.i18n import set_language
from TerraWorkbench.ui.inversion_review import coordinate_frame_label
from TerraWorkbench.qgis_plugin.plugin import TerraWorkbenchPlugin
from TerraWorkbench.qgis_plugin.qgis_compat import PROCESSING_NUMBER_DOUBLE

assert coordinate_frame_label(QgsCoordinateReferenceSystem("EPSG:3031").toWkt()) == "EPSG:3031"
assert "Synthetic datum" in coordinate_frame_label('LOCAL_CS["Synthetic datum",LOCAL_DATUM["Synthetic datum",0],UNIT["metre",1]]')
assert len(coordinate_frame_label('LOCAL_CS["Synthetic datum",LOCAL_DATUM["Synthetic datum",0],UNIT["metre",1]]')) < 40


def wait_sections(dock):
    deadline = time.monotonic() + 60
    while dock.section_tasks or dock.timer.isActive() or dock.load_task or dock.comparison_task:
        app.processEvents()
        time.sleep(.01)
        assert time.monotonic() < deadline, dock.status.text()
    app.processEvents()


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def settle(canvas):
    """Let the canvas schedule, finish and paint its asynchronous render job."""
    canvas.setRenderFlag(True)
    canvas.refresh()
    loop = QEventLoop()
    QTimer.singleShot(300, loop.quit)
    loop.exec()
    canvas.waitWhileRendering()
    app.processEvents()


def explore_controls(dock, folder):
    """Exercise public controls and check their persisted products, not just signals."""
    folder.mkdir(exist_ok=True)
    assert dock.tabs.count() == 6 and not dock.cancel_button.isVisible()
    assert not dock.canvas.flags() & Qgis.MapCanvasFlag.ShowMainAnnotationLayer
    assert dock.vertical_preview.dataProvider().crs() == dock.canvas.mapSettings().destinationCrs()
    assert dock.vertical_preview.customProperty("TerraWorkbench/displayOnlySectionFrame")
    assert not dock.layers[dock.vertical_plane].crs().isValid()
    for _ in range(12):
        dock.open_result_async(dock.path)
        dock.cancel_button.click()
        gc.collect()
        wait_sections(dock)
        loop = QEventLoop()
        QTimer.singleShot(60,loop.quit)
        loop.exec()
        assert dock.load_task is None and not dock.cancel_button.isVisible()
    for index in range(6):
        dock.tabs.setCurrentIndex(index)
        app.processEvents()
    section_index = next(i for i in range(dock.tabs.count())
                         if dock.tabs.widget(i).isAncestorOf(dock.export_image))
    dock.tabs.setCurrentIndex(section_index)
    app.processEvents()
    dock.layers["xy"].setName("Interpreted depth slice")
    dock.next_depth.click()
    dock.previous_depth.click()
    wait_sections(dock)
    assert dock.layers["xy"].name() == "Interpreted depth slice"
    dock.play.click()
    loop = QEventLoop()
    QTimer.singleShot(850,loop.quit)
    loop.exec()
    dock.play.click()
    wait_sections(dock)
    assert not dock.animation.isActive()
    dock.log_scale.setChecked(True)
    for index in range(3):
        dock.ramp.setCurrentIndex(index)
    dock.opacity.setValue(70)
    dock.percentiles.click()
    assert abs(dock.layers["xy"].renderer().opacity()-.7) < 1e-12
    renderer=dock.layers["xy"].renderer()
    assert not renderer.shader().rasterShaderFunction().clip()
    assert renderer.rasterTransparency().alphaValue(0.,255)==0
    assert renderer.rasterTransparency().alphaValue(dock.maximum.value()*10,255)==255
    assert dock.histogram.statistics["count"] == int(dock.model.active.sum())
    from TerraWorkbench.terraworkbench_core.inversion_viewer import display_statistics
    limits=display_statistics(dock.model.properties["amplitude"],logarithmic=True)["limits"]
    np.testing.assert_allclose([dock.minimum.value(),dock.maximum.value()],limits)
    dock.probe_map(QgsPointXY(150,250))
    dock.probe_section(dock.canvas.extent().center())
    assert "X " in dock.readout.text() and dock.map_marker.isVisible()
    for button,name in ((dock.export_raster,"slice.tif"),(dock.export_image,"section.png"),
                        (dock.export_image,"section.svg"),(dock.export_csv,"section.csv")):
        with patch('TerraWorkbench.ui.inversion_viewer.QFileDialog.getSaveFileName',return_value=(str(folder/name),"")):
            button.click()
        assert (folder/name).stat().st_size > 100
    raster=gdal.Open(str(folder/"slice.tif"))
    np.testing.assert_equal(raster.ReadAsArray(),dock.sections["xy"][0].values)
    raster=None
    exported=np.loadtxt(folder/"section.csv",delimiter=",",skiprows=2)
    np.testing.assert_equal(exported[:,-1],dock.sections[dock.vertical_plane][0].values.ravel())
    review=dock.show_review()
    with patch('TerraWorkbench.ui.inversion_review.QFileDialog.getSaveFileName',return_value=(str(folder/"review.html"),"")):
        review.export.click()
    assert "<table>" in (folder/"review.html").read_text(encoding="utf-8")
    review.close()
    dock.log_scale.setChecked(False)
    dock.ramp.setCurrentIndex(0)
    dock.opacity.setValue(100)
    dock.automatic.setChecked(True)
    dock.apply_colors()
    dock.tabs.setCurrentIndex(0)


class Host:
    def __init__(self):
        self.window = QMainWindow()
        self.window.resize(1160, 1150)
        self.canvas = QgsMapCanvas(self.window)
        self.window.setCentralWidget(self.canvas)
        self.bar = QgsMessageBar(self.window)

    def mainWindow(self):
        return self.window

    def mapCanvas(self):
        return self.canvas

    def messageBar(self):
        return self.bar

    def addDockWidget(self, area, dock):
        self.window.addDockWidget(area, dock)

    def removeDockWidget(self, dock):
        self.window.removeDockWidget(dock)

    def removePluginRasterMenu(self, *args):
        pass

    def setActiveLayer(self, layer):
        self.active_layer = layer

    def layerTreeView(self):
        return SimpleNamespace(refreshLayerSymbology=lambda layer_id: None)


def check_georamp(dock, host):
    """Exercise the viewer's two targets with the optional real GeoRamp plugin."""
    if not os.environ.get("TW_GEORAMP_PARENT"):
        return
    sys.path.insert(0, os.environ["TW_GEORAMP_PARENT"])
    import qgis.utils
    from qgis.PyQt import sip
    from georamp.plugin import GeoRampPlugin

    colours = GeoRampPlugin(host)
    previous = qgis.utils.plugins.get("georamp")
    qgis.utils.plugins["georamp"] = colours
    def wait_colours(dialog):
        app.processEvents()
        deadline = time.monotonic() + 30
        while dialog.active_task or dialog.live_timer.isActive() or dock.palette_timer.isActive():
            app.processEvents()
            time.sleep(.01)
            assert time.monotonic() < deadline
    try:
        for index in (0, 1):
            plane = "xy"
            dock.georamp_target.setCurrentIndex(index)
            dock.adjust_georamp()
            dialog = colours.dialog
            assert host.active_layer is dock.layers[plane]
            assert dialog.layer_combo.currentData() == dock.layers[plane].id()
            assert dialog.palette_combo.currentData() == ("classic_geophysics" if index == 0 else "viridis")
            wait_colours(dialog)
            # Apply a different palette and check that the vertical display follows.
            dialog.palette_combo.setCurrentIndex(dialog.palette_combo.findData("viridis"))
            wait_colours(dialog)
            dialog.apply()
            wait_colours(dialog)
            shader = dock.layers[plane].renderer().shader().rasterShaderFunction()
            assert shader.colorRampItemList()[0].color.name() == "#440154", [item.color.name() for item in shader.colorRampItemList()]
            if index == 1:
                displayed = dock.vertical_preview.renderer().shader().rasterShaderFunction()
                assert [item.color.name() for item in displayed.colorRampItemList()] == [item.color.name() for item in shader.colorRampItemList()]
        dialog.close()
        deadline = time.monotonic() + 30
        while dialog.active_task:
            app.processEvents()
            time.sleep(.01)
            assert time.monotonic() < deadline
        dialog.viewer_canvas.waitWhileRendering()
        dialog.follow_manager.shutdown()
        sip.delete(dialog.follow_manager)
        sip.delete(dialog)
        colours.dialog = None
    finally:
        if previous is None:
            qgis.utils.plugins.pop("georamp", None)
        else:
            qgis.utils.plugins["georamp"] = previous


def compare_section(model, section, nodes, active, property_values, coordinate, plane):
    """Independent TensorMesh node binning, not the viewer's spatial locator."""
    height, width = section.values.shape
    t = section.transform
    u, v = np.meshgrid(t[0] + (np.arange(width)+.5)*t[1], t[3] + (np.arange(height)+.5)*t[5])
    points = np.zeros((u.size, 3))
    a, b, fixed = {"xy": (0, 1, 2), "xz": (0, 2, 1), "yz": (1, 2, 0)}[plane]
    points[:, a], points[:, b], points[:, fixed] = u.ravel(), v.ravel(), coordinate
    ijk = [np.searchsorted(nodes[i], points[:, i], side="right")-1 for i in range(3)]
    shape = tuple(len(n)-1 for n in nodes)
    flat = np.ravel_multi_index(tuple(ijk), shape, order="F")
    expected = np.full(len(flat), np.nan)
    expected[active[flat]] = property_values[flat[active[flat]]]
    np.testing.assert_array_equal(section.values.ravel(), expected)
    return int(np.isfinite(expected).sum())



def processing_review(output):
    """Run actual Processing inversions with one iteration and inspect the saved review."""
    from TerraWorkbench.embedded_qpip import activate_dependency_path

    activate_dependency_path()
    sys.path.extend(filter(None, os.environ.get("TW_G08_QGIS_DEPS", "").split(os.pathsep)))
    from TerraWorkbench.algorithms.inversion import (
        GravityDensityInversionAlgorithm, JointGravityMagneticInversionAlgorithm,
    )

    layer = QgsVectorLayer("Point?crs=EPSG:32718&field=g:double&field=m:double&field=s:double&field=z:double",
                           "Synthetic processing inputs", "memory")
    coords = [(x, y) for x in range(3) for y in range(3)]
    data = [0., 1., 0., 1., 2., 1., 0., 1., 0.]
    features = []
    for (x, y), value in zip(coords, data):
        point = QgsPointXY(500000 + 100 * x, 8500000 + 100 * y)
        feature = QgsFeature(layer.fields())
        feature.setGeometry(QgsGeometry.fromPointXY(point))
        feature.setAttributes([value / 10, value, 0.01, 100.])
        features.append(feature)
    assert layer.dataProvider().addFeatures(features)[0]
    layer.updateExtents()
    context = QgsProcessingContext()
    context.setProject(QgsProject.instance())
    params = {"CELL_XY": 100., "CELL_Z": 100., "DEPTH": 200., "PADDING": 1, "ITERATIONS": 1}
    records = {}
    for alg, filename, inputs in (
        (GravityDensityInversionAlgorithm(), "inversion_model.npz",
         {"INPUT": layer, "DATA_FIELD": "g", "UNCERTAINTY_FIELD": "s", "ELEVATION_FIELD": "z"}),
        (JointGravityMagneticInversionAlgorithm(), "joint_inversion_model.npz",
         {"GRAVITY_INPUT": layer, "GRAVITY_DATA": "g", "GRAVITY_SIGMA": "s", "GRAVITY_ELEVATION": "z",
          "MAGNETIC_INPUT": layer, "MAGNETIC_DATA": "m", "MAGNETIC_SIGMA": "s", "MAGNETIC_ELEVATION": "z"}),
    ):
        folder = output / alg.name()
        alg.initAlgorithm()
        feedback = QgsProcessingFeedback()
        result, ok = alg.run({**params, **inputs, "OUTPUT": str(folder)}, context, feedback)
        assert ok, (result, feedback.textLog())
        model = load_inversion_result(folder / filename)
        review = inversion_review(model, folder)
        assert review["iteration_limit"] is True
        assert review["target_met"] is False
        assert review["iterations"] == review["iterations_requested"] == 1
        assert review["terrain"] == "flat" and review["regional_treatment"] == "input"
        assert review["requested_depth"] == 200 and review["bounds"]
        assert all(uncertainty == [0.01, 0.01, 0.01] for uncertainty in review["uncertainties"].values())
        expected_fits = {"gravity", "magnetics"} if alg.name().startswith("invert_joint") else {""}
        assert {row[0] for row in review["fits"]} == review["uncertainties"].keys() == expected_fits
        records[alg.name()] = {key: review[key] for key in ("fits", "history", "target_met", "iteration_limit")}
    return records

def exercise():
    assert Qgis.QGIS_VERSION.split("-", 1)[0] == os.environ.get("TW_QGIS_EXPECTED", "3.44.12"), Qgis.QGIS_VERSION
    assert str(SESSION).casefold() in QgsApplication.qgisSettingsDirPath().casefold()
    # Explicit fictitious engineering CRS: synthetic coordinates are not a real site.
    crs = QgsCoordinateReferenceSystem()
    assert crs.createFromWkt('LOCAL_CS["Synthetic inversion metres",LOCAL_DATUM["Synthetic datum",0],UNIT["metre",1],AXIS["Easting",EAST],AXIS["Northing",NORTH]]')
    QgsProject.instance().setCrs(crs)
    results = []
    output = Path(tempfile.mkdtemp(prefix="smoke-", dir=SESSION))
    host = Host()
    host.canvas.setDestinationCrs(crs)
    for case, kind in (("G", "gravity"), ("M", "susceptibility"), ("V", "mvi")):
        source = FROZEN / "prepared-02" / f"{case}.npz"
        result = FROZEN / "runs" / case / "result.npz"
        report_path = result.with_name("report.json")
        before = {str(p): digest(p) for p in (source, result, report_path)}
        report = json.loads(report_path.read_text(encoding="utf-8"))
        with np.load(source, allow_pickle=False) as data:
            active = data["active"]
            widths = [data[k] for k in ("hx", "hy", "hz")]
            origin = data["origin"]
            nodes = [origin[i] + np.r_[0., np.cumsum(w)] for i, w in enumerate(widths)]
            centers_axis = [(n[:-1]+n[1:])/2 for n in nodes]
            centers = np.column_stack([x.ravel(order="F") for x in np.meshgrid(*centers_axis, indexing="ij")])
            cell_widths = np.column_stack([x.ravel(order="F") for x in np.meshgrid(*widths, indexing="ij")])
            np.testing.assert_array_equal(centers[active], data["centers"])
        with np.load(result, allow_pickle=False) as data:
            stored = data["model"]
        folder = output / case
        folder.mkdir(exist_ok=True)
        # Explicit conversion records the frozen geometry and source hashes.
        np.savez_compressed(folder / "model.npz", cell_centers=centers, cell_widths=cell_widths, active=active, model=stored.ravel(order="F") if kind == "mvi" else stored)
        (folder / "viewer_manifest.json").write_text(json.dumps({"kind": kind, "crs": crs.toWkt(), "source_sha256": before}), encoding="utf-8")
        (folder / "inversion_summary.json").write_text(json.dumps({
            "solver_diagnostics": report["diagnostics"], "convergence_history": report["history"],
        }), encoding="utf-8")
        model = load_inversion_result(folder)
        review = inversion_review(model, folder)
        assert review["fits"][0][1] == report["metrics"]["wrms"]
        assert review["target_met"] is report["diagnostics"]["target_reached"]
        assert review["iteration_limit"] is report["diagnostics"]["iteration_limit_reached"]
        assert review["history"] == report["history"]
        property = {"G": "density", "M": "susceptibility", "V": "amplitude"}[case]
        values = np.full(len(active), np.nan)
        values[active] = np.linalg.norm(stored, axis=1) if case == "V" else stored
        count = 0
        properties = [property, "x", "y", "z"] if case == "V" else [property]
        for field in properties:
            expected_values = values.copy()
            if field in ("x", "y", "z"):
                expected_values[active] = stored[:, ("x", "y", "z").index(field)]
            for plane, axis in (("xy", 2), ("xz", 1), ("yz", 0)):
                coordinate = float(centers_axis[axis][len(centers_axis[axis])//2])
                section = model.section(field, plane, coordinate)
                count += compare_section(model, section, nodes, active, expected_values, coordinate, plane)
                layer = write_section(section, folder / f"exact-{field}-{plane}.tif")
                raster = gdal.Open(layer.source())
                np.testing.assert_array_equal(raster.ReadAsArray(), section.values)
                assert raster.GetRasterBand(1).GetUnitType() == model.units[field]
                assert bool(raster.GetProjection()) == (plane == "xy")
                assert layer.crs().isValid() == (plane == "xy")
                raster = None
        algorithm = LoadInversionResultAlgorithm()
        algorithm.initAlgorithm()
        assert algorithm.parameterDefinition("DEPTH").dataType() == PROCESSING_NUMBER_DOUBLE
        assert algorithm.parameterDefinition("RESOLUTION").dataType() == PROCESSING_NUMBER_DOUBLE
        context = QgsProcessingContext()
        context.setProject(QgsProject.instance())
        loaded, ok = algorithm.run({"INPUT": str(folder / "model.npz"), "DEPTH": 15., "PROPERTY": property, "OUTPUT": str(folder / "processing")}, context, QgsProcessingFeedback())
        assert ok, loaded
        group = QgsProject.instance().layerTreeRoot().findGroup(case)
        assert group is not None and len(group.children()) == 3
        dock = InversionViewerDock(host, host.window)
        host.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, dock)
        assert dock.open_result(folder / "model.npz"), dock.status.text()
        wait_sections(dock)
        dock.timer.stop()
        host.canvas.setLayers([dock.layers["xy"]])
        host.window.show()
        app.processEvents()
        settle(dock.canvas)
        settle(host.canvas)
        host.window.grab().save(str(folder / "viewer.png"))
        dock.dispose()
        host.removeDockWidget(dock)
        dock.deleteLater()
        app.processEvents()
        assert before == {str(p): digest(p) for p in (source, result, report_path)}
        results.append({"case": case, "source_sha256": before, "properties": properties, "exact_finite_pixels": count, "raster_float64_exact": True})
    # Small self-authored model for trilingual manual captures and interaction tests.
    folder = output / "synthetic"
    folder.mkdir(exist_ok=True)
    centers = np.array([[x*100+50, y*100+50, z*100-350] for z in range(4) for y in range(5) for x in range(6)])
    active = np.ones(len(centers), bool)
    active[0] = False
    vector = np.column_stack([np.exp(-np.sum((centers-[300, 250, -180])**2, axis=1)/30000)*.05, np.full(len(centers), .01), np.full(len(centers), -.02)])
    np.savez(folder / "model.npz", cell_centers=centers, cell_widths=np.full_like(centers, 100), active=active, model=vector[active].ravel(order="F"))
    (folder / "viewer_manifest.json").write_text(json.dumps({"kind": "mvi", "crs": crs.toWkt()}))
    (folder / "observed_predicted_residual.csv").write_text("x,y,z,observed,predicted,residual\n50,50,20,10,9,1\n150,150,20,12,13,-1\n")
    summary = {
        "mesh_type": "TensorMesh", "model_depth": 300, "iterations_requested": 6,
        "iterations_completed": 4, "bounds": [-0.1, 0.1],
        "terrain": "flat", "regional_treatment": "input", "uncertainties": {"": [1, 1, 1]},
        "solver_diagnostics": {"weighted_rms": .8, "target_chi": 1.,
                               "target_reached": True, "iteration_limit_reached": False},
        "convergence_history": [{"iteration": i, "phi_d": d, "phi_m": m}
                                for i, d, m in ((1, 9, .01), (2, 4, .03), (3, 2.5, .05), (4, 1.28, .09))],
    }
    (folder / "inversion_summary.json").write_text(json.dumps(summary), encoding="utf-8")
    variant = output / "variant"
    variant.mkdir()
    np.savez(variant / "model.npz", cell_centers=centers, cell_widths=np.full_like(centers, 100),
             active=active, model=2 * vector[active].ravel(order="F"))
    (variant / "viewer_manifest.json").write_text((folder / "viewer_manifest.json").read_text(), encoding="utf-8")
    variant_summary = dict(summary, uncertainties={"": [.5, .5, .5]}, iterations_requested=4)
    variant_summary["solver_diagnostics"] = {"weighted_rms": 1.6, "target_chi": 1.,
                                              "target_reached": False, "iteration_limit_reached": True}
    (variant / "inversion_summary.json").write_text(json.dumps(variant_summary), encoding="utf-8")
    for locale in ("en", "es", "pt"):
        set_language(locale)
        dock = InversionViewerDock(host, host.window)
        host.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, dock)
        assert dock.open_result(folder / "model.npz"), dock.status.text()
        wait_sections(dock)
        dock.timer.stop()
        dock.property.setCurrentIndex(dock.property.findData("amplitude"))
        dock.slider.setValue(500)
        dock.render_section("xy")
        wait_sections(dock)
        dock.render_section("xz")
        wait_sections(dock)
        if locale == "en":
            explore_controls(dock,output/"pro-controls")
        trace = dock.profile_trace
        assert trace and trace.providerType() == "ogr"
        before = next(trace.getFeatures()).geometry().asWkt()
        dock.x.setValue(150)
        dock.render_section("yz")
        wait_sections(dock)
        assert dock.profile_trace is trace
        assert next(trace.getFeatures()).geometry().asWkt() != before
        assert trace.renderer().symbol().symbolLayerCount() == 2
        assert trace.labelsEnabled()
        points = next(trace.getFeatures()).geometry().asPolyline()
        assert all(point.x() == dock.x.value() for point in points)

        dock.render_section("line", polyline=[[0, 0], [300, 200], [600, 500]])
        wait_sections(dock)
        assert "line" in dock.layers, dock.status.text()
        points = next(trace.getFeatures()).geometry().asPolyline()
        assert [(p.x(), p.y()) for p in points] == [(0, 0), (300, 200), (600, 500)]
        assert trace.labeling().rootRule().children()[0].settings().geometryGenerator == "start_point($geometry)"
        assert trace.labeling().rootRule().children()[1].settings().geometryGenerator == "end_point($geometry)"
        project_file = output / f"trace-{locale}.qgz"
        QgsProject.instance().setFileName(str(project_file))
        assert QgsProject.instance().write()
        saved = QgsProject()
        assert saved.read(str(project_file))
        restored = next(layer for layer in saved.mapLayers().values() if layer.customProperty("TerraWorkbench/profilePlane") == "line")
        assert restored.isValid() and restored.labelsEnabled()
        assert next(restored.getFeatures()).geometry().asWkt() == next(trace.getFeatures()).geometry().asWkt()
        saved.clear()
        from TerraWorkbench.qgis_plugin.lineaments import style_lineaments
        lines = QgsVectorLayer(trace.source(), "MIRAGE style", "ogr")
        style_lineaments(lines)
        symbol = lines.renderer().symbol()
        assert symbol.symbolLayerCount() == 2
        assert symbol.symbolLayer(0).color().name() == "#ffffff"
        assert symbol.symbolLayer(1).color().name() == "#202532"
        assert symbol.symbolLayer(0).width() > symbol.symbolLayer(1).width()
        # Processing saves a sidecar that QGIS loads automatically on publication.
        from TerraWorkbench.algorithms.lineaments import LineamentsAlgorithm
        algorithm = LineamentsAlgorithm()
        algorithm._style_output = str(output / f"mirage-{locale}.gpkg")
        from qgis.core import QgsVectorFileWriter
        options = QgsVectorFileWriter.SaveVectorOptions()
        options.driverName, options.layerName = "GPKG", "lineaments"
        error = QgsVectorFileWriter.writeAsVectorFormatV3(lines, algorithm._style_output,
                                                        QgsProject.instance().transformContext(), options)
        assert error[0] == QgsVectorFileWriter.WriterError.NoError
        algorithm.postProcessAlgorithm(QgsProcessingContext(), QgsProcessingFeedback())
        styled = QgsVectorLayer(algorithm._style_output + "|layername=lineaments", "Styled MIRAGE", "ogr")
        assert styled.renderer().symbol().symbolLayerCount() == 2
        from TerraWorkbench.qgis_plugin.georamp import apply_default_ramp, installed_georamp
        assert installed_georamp({}) is None
        apply_default_ramp(dock.layers["xy"])
        app.processEvents()
        items = dock.layers["xy"].renderer().shader().rasterShaderFunction().colorRampItemList()
        assert [item.color.name() for item in items] == ["#440154", "#3b528b", "#21918c", "#5ec962", "#fde725"]
        assert dock.layers["xy"].customProperty("TerraWorkbench/property") == dock.property.currentData()
        assert all(layer.renderer().classificationMin() == items[0].value and
                   layer.renderer().classificationMax() == items[-1].value for layer in dock.layers.values())
        assert dock.layers["xy"].resampleFilter().zoomedInResampler().type() == "bilinear"
        if locale == "en":
            check_georamp(dock, host)

        dock.automatic.setChecked(False)
        dock.minimum.setValue(0.)
        dock.maximum.setValue(.06)
        dock.apply_colors()
        assert all(layer.renderer().classificationMax() == .06 for layer in dock.layers.values())
        dock.observations.setChecked(True)
        assert len(dock.observation_layers) == 2
        assert dock.review["target_met"] and len(dock.review["history"]) == 4
        assert dock.map_colors.items and dock.section_colors.items
        assert dock.distance_axis.ready and dock.elevation_axis.ready
        dock.property.setCurrentIndex(dock.property.findData("x"))
        dock.automatic.setChecked(True)
        dock.render_section("xy")
        wait_sections(dock)
        for layer in (dock.layers["xy"], dock.layers[dock.vertical_plane]):
            renderer = layer.renderer()
            assert renderer.classificationMin() == -renderer.classificationMax()
            assert renderer.shader().rasterShaderFunction().colorRampItemList()[2].value == 0.0
        compared = dock.compare_variant(variant / "model.npz")
        app.processEvents()
        table = compared.diagnostics.table
        assert table.verticalScrollBar().maximum() == 0
        assert table.verticalHeader().length() <= table.viewport().height()
        from TerraWorkbench.ui.inversion_review import ColorBar
        legend = compared.findChildren(ColorBar)[0]
        assert compared.diagnostics.geometry().bottom() < legend.geometry().top(), (
            locale, compared.size(), compared.diagnostics.geometry(), legend.geometry())
        for row in range(table.rowCount()):
            for col in (1, 2):
                item = table.item(row, col)
                if "—" in item.text():
                    assert item.toolTip() != item.text()
        compared.diagnostics.setCurrentIndex(1)
        app.processEvents()
        from TerraWorkbench.ui.inversion_review import ConvergencePlot
        plots = compared.diagnostics.findChildren(ConvergencePlot)
        assert len(plots) == 2 and all(plot.height() >= 250 for plot in plots)
        compared.diagnostics.setCurrentIndex(0)
        left, right = (layer.renderer() for layer in compared.layers)
        assert left.classificationMin() == right.classificationMin() == -left.classificationMax()
        assert left.classificationMax() == right.classificationMax()
        for canvas in compared.canvases:
            settle(canvas)
        compared.grab().save(str(output / f"comparison-{locale}.png"))
        compared.close()
        app.processEvents()
        dock.automatic.setChecked(True)
        dock.render_section("xy")
        wait_sections(dock)
        dock.start_pick(True)
        tool = dock.tool
        assert host.canvas.mapTool() is tool
        tool.add_vertex(QgsPointXY(0, 0))
        tool.add_vertex(QgsPointXY(300, 200))
        tool.add_vertex(QgsPointXY(600, 500))
        tool.finish()
        wait_sections(dock)
        assert dock.tool is None
        assert "line" in dock.layers
        dock.start_pick(False)
        dock.tool.add_vertex(QgsPointXY(150, 250))
        wait_sections(dock)
        assert dock.x.value() == 150 and dock.y.value() == 250 and dock.tool is None
        assert dock.canvas.mapSettings().hasValidSettings()
        job = QgsMapRendererSequentialJob(dock.canvas.mapSettings())
        job.start()
        job.waitForFinished()
        rendered = job.renderedImage()
        colors = {rendered.pixelColor(x, y).name() for x in range(0, rendered.width(), 8) for y in range(0, rendered.height(), 8)}
        assert len(colors) > 3, colors
        residual = next(layer for layer in dock.observation_layers
                        if layer.customProperty("TerraWorkbench/observationField") == "residual")
        host.canvas.setLayers([residual, dock.layers["xy"]])
        host.canvas.setExtent(dock.layers["xy"].extent())
        dock.timer.stop()
        app.processEvents()
        asset = output / f"manual-{locale}/inversion_viewer.png"
        asset.parent.mkdir()
        settle(dock.canvas)
        settle(host.canvas)
        dock.start_residual_pick()
        point = dock.tool.toCanvasCoordinates(QgsPointXY(50, 50))
        dock.tool.canvasReleaseEvent(SimpleNamespace(pos=lambda: point))
        assert residual.selectedFeatureCount() == 1
        assert all(value in dock.observation_label.text() for value in ("  10", "  9", "  1"))
        dock.stop_pick()
        settle(host.canvas)
        dock.canvas.saveAsImage(str(output / f"vertical-{locale}.png"))
        assert host.window.grab().save(str(asset))
        dock.show_review()
        from qgis.PyQt.QtWidgets import QDialog
        dialog = next(item for item in dock.findChildren(QDialog) if item.isVisible())
        app.processEvents()
        assert dialog.grab().save(str(asset.with_name("inversion_review.png")))
        dialog.close()
        dock.dispose()
        host.removeDockWidget(dock)
        dock.deleteLater()
        app.processEvents()
    plugin = TerraWorkbenchPlugin(host)
    # Undefined directions of a zero vector remain inspectable as NoData.
    zero=output/"zero-vector"
    zero.mkdir()
    np.savez(zero/"model.npz",cell_centers=centers,cell_widths=np.full_like(centers,100),
             active=active,model=np.zeros(3*int(active.sum())))
    (zero/"viewer_manifest.json").write_text((folder/"viewer_manifest.json").read_text())
    empty=InversionViewerDock(host,host.window)
    host.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea,empty)
    assert empty.open_result(zero/"model.npz")
    wait_sections(empty)
    for key in ("inclination","declination"):
        empty.property.setCurrentIndex(empty.property.findData(key))
        wait_sections(empty)
        assert empty.histogram.statistics is None
        assert np.isnan(empty.sections["xy"][0].values).all()
        empty.percentiles.click()
    empty.dispose()
    host.removeDockWidget(empty)
    empty.deleteLater()
    plugin.show_inversion_viewer(str(folder / "model.npz"))
    wait_sections(plugin.inversion_viewer)
    assert plugin.inversion_viewer.model is not None
    # The dock's own chooser/open path must persist too, without the plugin opener.
    QgsProject.instance().removeEntry("TerraWorkbench", "inversionResult")
    assert plugin.inversion_viewer.open_result(folder / "model.npz")
    wait_sections(plugin.inversion_viewer)
    saved_result, exists = QgsProject.instance().readEntry("TerraWorkbench", "inversionResult")
    assert exists and Path(QgsProject.instance().pathResolver().readPath(saved_result)).resolve() == (folder / "model.npz").resolve()
    reopen_project = output / "plugin-reopen-same-result.qgz"
    QgsProject.instance().setFileName(str(reopen_project))
    assert QgsProject.instance().write()
    same_path = plugin.inversion_viewer.path
    assert QgsProject.instance().read(str(reopen_project))
    assert plugin.inversion_viewer.model is None and plugin.inversion_viewer.path == same_path
    plugin.show_inversion_viewer()
    wait_sections(plugin.inversion_viewer)
    assert plugin.inversion_viewer.model is not None
    plugin.unload()
    assert plugin.inversion_viewer is None
    joint = output / "joint"
    joint.mkdir()
    joint_path = joint / "joint_inversion_model.npz"
    np.savez(joint_path, cell_centers=centers, cell_widths=np.full_like(centers, 100),
             active=active, density=np.full(active.sum(), .3), susceptibility=np.full(active.sum(), .02))
    (joint / "viewer_manifest.json").write_text(json.dumps({"kind": "joint", "crs": crs.toWkt()}))
    dock = InversionViewerDock(host, host.window)
    assert dock.open_result(joint_path), dock.status.text()
    wait_sections(dock)
    assert dock.property.count() == 2
    assert dock.model.units == {"density": "g/cm3", "susceptibility": "SI"}
    dock.property.setCurrentIndex(1)
    dock.render_section("xy")
    wait_sections(dock)
    np.testing.assert_array_equal(dock.model.properties["susceptibility"][active], .02)
    persistent = [layer.source() for layer in dock.layers.values()]
    assert all("viewer-sections" in source and Path(source).is_file() for source in persistent)
    saved_project = SESSION / "persistent-cuts.qgz"
    assert QgsProject.instance().write(str(saved_project))
    reopened = QgsProject()
    assert reopened.read(str(saved_project))
    assert all(layer.isValid() for layer in reopened.mapLayers().values()
               if layer.customProperty("TerraWorkbench/sectionPlane"))
    assert {Path(source).resolve() for source in persistent} <= {Path(layer.source()).resolve() for layer in reopened.mapLayers().values()}
    reopened.clear()

    dock.dispose()
    dock.deleteLater()
    import qgis.utils
    from TerraWorkbench.qgis_plugin.inversion_viewer_service import register_viewer, offer_result
    previous_iface = qgis.utils.iface
    opened = []
    try:
        qgis.utils.iface = host
        register_viewer(opened.append)
        offer_result(joint)
        buttons = host.bar.findChildren(QPushButton)
        assert buttons
        buttons[-1].click()
        assert opened == [str(joint_path)]
    finally:
        register_viewer(None)
        qgis.utils.iface = previous_iface
    processed = processing_review(output)
    QgsProject.instance().clear()
    host.canvas.setLayers([])
    host.window.close()
    (SESSION / "qgis-result.json").write_text(json.dumps({"qgis": Qgis.QGIS_VERSION, "profile": QgsApplication.qgisSettingsDirPath(), "offscreen": os.environ["QT_QPA_PLATFORM"], "frozen": results, "processing_reviews": processed, "dock_interactions": True, "guided_review": True, "residual_picking": True, "shared_variant_scale": True, "joint": True, "completion_offer": True, "unload": True}, indent=2))


def main():
    global app
    app = QgsApplication([], False, str(SESSION / "qgis-profile"))
    with qgis_smoke_application(app):
        QFontDatabase.addApplicationFont(str(Path(os.environ["WINDIR"]) / "Fonts/arial.ttf"))
        app.setFont(QFont("Arial", 10))
        exercise()
    print("PASS: qgis_inversion_viewer_smoke", flush=True)


if __name__ == "__main__":
    main()
