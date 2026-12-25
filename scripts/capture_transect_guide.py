"""Create the synthetic transect example and capture both installed viewers."""
import argparse
import json
import os
from pathlib import Path
from shutil import copy2
import sys
from unittest.mock import patch

import numpy as np


CRS = "EPSG:32718"
VERTICES = [[500000, 8650050], [500800, 8650050]]
STATION = "L10-04"


def make_example(output):
    output.mkdir(exist_ok=False, parents=True)
    centers = np.stack(np.meshgrid(
        500025 + 50 * np.arange(16), [8650025, 8650075],
        25 - 50 * np.arange(5), indexing="ij"), axis=-1).reshape(-1, 3)
    widths = np.full_like(centers, 50)
    x, _, z = centers.T
    body = np.exp(-((x - 500400) / 155)**2 - ((z + 70) / 78)**2)
    for label, active, density in (
        ("A", np.ones(len(x), dtype=bool), .04 + .30 * body),
        ("B", x < 500650, .04 + .46 * body),
    ):
        folder = output / label
        folder.mkdir()
        np.savez_compressed(folder / "model.npz", cell_centers=centers,
                            cell_widths=widths, active=active, density=density)
        manifest = dict(kind="gravity", crs=CRS, vertical_reference="synthetic teaching plane")
        (folder / "viewer_manifest.json").write_text(json.dumps(manifest) + "\n", encoding="utf-8")
    x = 500050 + 100 * np.arange(8)
    xyz = np.column_stack((np.tile(x, 2), np.repeat([8650058, 8650170], 8), np.full(16, 75.)))
    predicted = np.tile(.15 + .9 * np.exp(-((x - 500400) / 180)**2), 2)
    residual = np.array([.02, -.02, .01, .16, -.04, .01, -.02, .02] + [.02]*8)
    np.savez_compressed(output / "A" / "fit.npz", xyz=xyz, observed=predicted + residual,
                        predicted=predicted, sigma=np.full(16, .08), crs=CRS,
                        observation_id=[f"L{line}-{i:02d}" for line in (10, 20) for i in range(1, 9)],
                        line=np.repeat(["L10", "L20"], 8))


def record(viewer, app, save, output, locale, qt_widgets, b, verify_cursor):
    view = viewer.transect
    viewer.tabs.setCurrentWidget(view)
    view.vertices.setText(json.dumps(VERTICES))
    view.tolerance.setValue(25)
    view.resolution.setValue(25)
    view.action_buttons["Apply"].click()
    assert view.profile["observation_id"].tolist() == [f"L10-{i:02d}" for i in range(1, 9)]
    np.testing.assert_allclose(view.profile["normalized"][3], 2.)
    view.select_row(3)
    verify_cursor()
    view.canvas.draw()
    app.processEvents()
    assert save(output / f"linked-{locale}.png")
    with patch.object(qt_widgets.QFileDialog, "getOpenFileName", return_value=(str(b), "")):
        view.action_buttons["Compare"].click()
    assert len(view.section_axes) == 3
    for axis in view.section_axes:
        data = axis.images[0].get_array()
        assert np.ma.getmaskarray(data)[:, -1].all()
        assert not np.ma.getmaskarray(data)[:, 0].any()
    view.canvas.draw()
    app.processEvents()
    assert save(output / f"compare-{locale}.png")


def qgis(args):
    from qgis.PyQt import QtWidgets
    from qgis.PyQt.QtCore import Qt
    from qgis.PyQt.QtGui import QFont, QFontDatabase
    from qgis.core import QgsApplication, QgsCoordinateReferenceSystem, QgsProject
    from qgis.gui import QgsMapCanvas, QgsMessageBar

    sys.path.insert(0, str(args.package_root))
    from TerraWorkbench.ui.i18n import set_language
    from TerraWorkbench.ui.inversion_viewer import InversionViewerDock

    class Host:
        def __init__(self):
            self.window = QtWidgets.QMainWindow()
            self.canvas = QgsMapCanvas(self.window)
            self.window.setCentralWidget(self.canvas)
            self.bar = QgsMessageBar(self.window)

        def mapCanvas(self):
            return self.canvas

        def mainWindow(self):
            return self.window

        def messageBar(self):
            return self.bar

    app = QgsApplication([], False, str(args.output / "profile"))
    app.initQgis()
    QFontDatabase.addApplicationFont(str(Path(os.environ["WINDIR"]) / "Fonts" / "arial.ttf"))
    app.setFont(QFont("Arial", 10))
    set_language(args.locale)
    host = Host()
    crs = QgsCoordinateReferenceSystem(CRS)
    host.canvas.setDestinationCrs(crs)
    QgsProject.instance().setCrs(crs)
    viewer = InversionViewerDock(host)
    host.window.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, viewer)
    host.window.resize(1420, 950)
    host.window.show()
    # The QGIS viewer writes rendered sections beside A. Keep the fixture immutable.
    working = args.output / "A"
    working.mkdir()
    for name in ("model.npz", "viewer_manifest.json", "fit.npz"):
        copy2(args.example / "A" / name, working / name)
    assert viewer.open_result(working / "model.npz"), viewer.status.text()
    viewer.setFloating(True)
    viewer.resize(1180, 1460)
    # Give the captured tab the same readable plot area as the Desktop view.
    viewer.transect.setFixedSize(1160, 850)
    app.processEvents()

    def verify_cursor():
        assert STATION in viewer.readout.text()
        assert viewer.map_marker.isVisible()

    record(viewer, app, lambda p: viewer.transect.grab().save(str(p)), args.output,
           args.locale, QtWidgets, args.example / "B" / "model.npz", verify_cursor)
    viewer.dispose()
    host.window.close()
    QgsProject.instance().clear()
    app.processEvents()
    app.exitQgis()


def desktop(args):
    from PySide6 import QtWidgets
    from PySide6.QtGui import QFont, QFontDatabase
    from terraworkbench_desktop.main_window import TerraWorkbenchMainWindow

    app = QtWidgets.QApplication([])
    QFontDatabase.addApplicationFont(str(Path(os.environ["WINDIR"]) / "Fonts" / "arial.ttf"))
    app.setFont(QFont("Arial", 10))
    window = TerraWorkbenchMainWindow()
    window.set_language(args.locale)
    window.resize(1420, 950)
    window.show()
    window._load_model(args.example / "A" / "model.npz")
    window.viewer.resize(1160, 850)
    window.inversion_dock.setFloating(True)
    window.inversion_dock.resize(1180, 900)

    def verify_cursor():
        assert window.map._cursor.station_label == STATION

    record(window.viewer, app, lambda p: window.viewer.transect.grab().save(str(p)),
           args.output, args.locale, QtWidgets, args.example / "B" / "model.npz", verify_cursor)
    window.close()
    app.processEvents()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("example", "qgis", "desktop"))
    parser.add_argument("output", type=Path)
    parser.add_argument("--example", type=Path)
    parser.add_argument("--locale", choices=("en", "es", "pt"), default="en")
    parser.add_argument("--package-root", type=Path, help="Parent of an extracted TerraWorkbench QGIS plugin")
    args = parser.parse_args()
    if args.mode == "example":
        make_example(args.output)
    else:
        if args.example is None or (args.mode == "qgis" and args.package_root is None):
            parser.error("Captures require --example; QGIS also requires --package-root")
        args.output.mkdir(exist_ok=False, parents=True)
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        {"qgis": qgis, "desktop": desktop}[args.mode](args)
        print(f"PASS {args.mode} {args.locale}: {STATION}, 8 readings, 2 sigma, common mask")


if __name__ == "__main__":
    main()
