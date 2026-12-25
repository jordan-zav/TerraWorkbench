"""Isolated Qt checks and captures for survey catalogue actions; no desktop input."""

import os
import sys
import json
import time
import hashlib
import importlib.util
from pathlib import Path
from unittest.mock import patch
import tempfile


def main():
    S = Path(tempfile.mkdtemp(prefix="survey-management-"))
    os.environ["QGIS_CUSTOM_CONFIG_PATH"] = str(S / "qgis-profile")
    R = Path(__file__).resolve().parents[1]
    spec = importlib.util.spec_from_file_location(
        "TerraWorkbench", R / "__init__.py", submodule_search_locations=[str(R)]
    )
    m = importlib.util.module_from_spec(spec)
    sys.modules["TerraWorkbench"] = m
    spec.loader.exec_module(m)
    from qgis.core import QgsApplication, QgsCoordinateReferenceSystem
    from qgis.PyQt.QtCore import QSettings, QCoreApplication, QThreadPool, QPoint, Qt
    from qgis.PyQt.QtWidgets import QInputDialog, QMessageBox, QMenu

    QSettings.setDefaultFormat(QSettings.Format.IniFormat)
    QSettings.setPath(
        QSettings.Format.IniFormat, QSettings.Scope.UserScope, str(S / "qgis-profile/settings")
    )
    QCoreApplication.setOrganizationName("TWGui9Tests")
    QCoreApplication.setApplicationName("Isolated")
    QgsApplication.setPrefixPath(os.environ["QGIS_PREFIX_PATH"], True)
    app = QgsApplication([], False, str(S / "qgis-profile"))
    app.initQgis()
    from qgis.PyQt.QtGui import QFont, QFontDatabase

    QFontDatabase.addApplicationFont(
        str(Path(os.environ["WINDIR"]) / "Fonts/arial.ttf")
    )
    app.setFont(QFont("Arial", 10))
    assert os.path.normcase(
        os.path.realpath(QgsApplication.qgisSettingsDirPath())
    ).startswith(os.path.normcase(os.path.realpath(S / "qgis-profile")))
    from TerraWorkbench.ui.survey_workspace_dialog import SurveyWorkspaceDialog
    from TerraWorkbench.ui.survey_coordinates_dialog import SurveyCoordinatesDialog
    from TerraWorkbench.ui.i18n import set_language
    from TerraWorkbench.terraworkbench_core.survey_store import SurveyStore
    import pyarrow as pa
    import pyarrow.parquet as pq

    source = S / "mount-polley-shaped.parquet"
    n = 31127
    pq.write_table(
        pa.table(
            {
                "FIDUCIAL": range(n),
                "LINE": ["L1"] * 15563 + ["T2"] * (n - 15563),
                "p_long": [-121.6 + i * 0.000001 for i in range(n)],
                "p_lat": [52.5] * n,
                "f_mtf": [50000.0 + i * 0.01 for i in range(n)],
            }
        ),
        source,
    )
    store = SurveyStore(S / "ui-workspace", create=True)
    database = store.import_file(source)
    before = {
        str(p): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in store.root.rglob("*.parquet")
    }
    checks = []

    def check(value, label):
        assert value, label
        checks.append(label)
        print("PASS", label, flush=True)

    def pump():
        deadline = time.monotonic() + 35
        while time.monotonic() < deadline:
            app.processEvents()
            if not QThreadPool.globalInstance().activeThreadCount():
                app.processEvents()
                return
            time.sleep(0.01)
        raise AssertionError("Qt worker timeout")

    def capture(widget, name):
        widget.show()
        app.processEvents()
        pump()
        app.processEvents()
        widget.grab().save(str(S / (name + ".png")))
        widget.hide()

    d = SurveyWorkspaceDialog()
    d.fail = lambda message: (_ for _ in ()).throw(AssertionError(message))
    d.set_project(store.root)
    pump()
    d.show()
    pump()
    check(
        bool(d.windowFlags() & Qt.WindowType.WindowMinMaxButtonsHint), "A2 minimize/maximize flags"
    )
    d.databases_list.clearSelection()
    check(d.selected_databases() == [database], "A1 sole database fallback")
    index = next(
        i for i, c in enumerate(d.sheet_model.channels) if c["name"] == "f_mtf"
    )
    d.table.selectColumn(index)
    check(
        d.selected_channels() == ["f_mtf"],
        "A1 selected column works without cell click",
    )
    d.table.horizontalHeader().sectionClicked.emit(index)
    check(d.selected_channels() == ["f_mtf"], "A1 header signal selection")

    # Exercise assignment through the visible entry point and the real dialog validation.
    def coordinate_exec(dialog):
        for widget, name in ((dialog.x, "p_long"), (dialog.y, "p_lat")):
            widget.setCurrentIndex(widget.findText(name))
        dialog.source.setCrs(QgsCoordinateReferenceSystem("EPSG:4326"))
        if dialog.mode.currentIndex() == 1:
            dialog.target.setCrs(QgsCoordinateReferenceSystem("EPSG:32610"))
        dialog.accept()
        return dialog.result()

    def sync(operation, success=None, title=None):
        result = operation(lambda: False, lambda *args: None)
        d.completed(result, success)

    d.start = sync
    store.configure_geometry(database, "p_long", "p_lat", "EPSG:4326", line="LINE")
    navigation_id = json.loads(store.databases()[0]["metadata"])["geometry"]["line_channel_id"]
    with patch.object(SurveyCoordinatesDialog, "exec", coordinate_exec):
        d.coordinates(mode=0)
    check("EPSG:4326" in d.crs_label.text(), "A3 assigned CRS visible in header")
    check(json.loads(store.databases()[0]["metadata"])["geometry"]["line_channel_id"] == navigation_id,
          "A3 CRS reassignment retains explicit navigation line")
    # Gridding reaches the process with the chosen channel.
    opened = []
    d._open_workspace_process = lambda *args, **kwargs: opened.append(
        args[3].get("DATA_FIELD") or kwargs.get("survey_source", {}).get("value"))
    with patch.object(
        d, "_try_survey_map", return_value=(database, "Survey", object(), None)
    ):
        d.grid_selected_channel()
    check(
        bool(opened) and opened[0] == "f_mtf",
        "A1 grid action uses table f_mtf selection",
    )
    with patch.object(SurveyCoordinatesDialog, "exec", coordinate_exec):
        d.coordinates(mode=1)
    check("EPSG:32610" in d.crs_label.text(), "A4 reprojected CRS refreshes header")
    check(json.loads(store.databases()[0]["metadata"])["geometry"]["line_channel_id"] == navigation_id,
          "A4 reprojection retains explicit navigation line")
    check(
        {"X_EPSG32610", "Y_EPSG32610"}
        <= {c["name"] for c in d.store.channels(database)},
        "A4 publishes new versioned coordinate channels",
    )
    check(
        all(
            hashlib.sha256(Path(p).read_bytes()).hexdigest() == h
            for p, h in before.items()
        ),
        "A4 original Parquet bytes unchanged",
    )
    pump()
    opened.clear()
    index = next(
        i for i, c in enumerate(d.sheet_model.channels) if c["name"] == "f_mtf"
    )
    d.table.selectColumn(index)
    d.grid_selected_channel()
    check(
        bool(opened) and opened[0] == "f_mtf",
        "A1 projected survey reaches gridding with real GeoPackage input",
    )
    # Context operations and cancellation.
    with patch.object(QInputDialog, "getText", return_value=("Renamed", True)):
        d.database_action("rename")
    check(d.store.databases()[0]["name"] == "Renamed", "B database rename")
    with patch.object(QInputDialog, "getText", return_value=("Copy", True)):
        d.database_action("duplicate")
    check(len(d.store.databases()) == 2, "B database duplicate")
    d.select_database(store.root, database)
    pump()
    with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.No):
        d.database_action("delete")
    check(len(d.store.databases()) == 2, "B destructive confirmation cancellation")
    with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes):
        d.database_action("delete")
    check(len(d.store.databases()) == 1, "B database delete")
    with patch.object(QInputDialog, "getItem", return_value=("Renamed", True)):
        d.database_action("restore")
    check(len(d.store.databases()) == 2, "B database restore")
    d.select_database(store.root, database)
    pump()
    index = next(
        i for i, c in enumerate(d.sheet_model.channels) if c["name"] == "f_mtf"
    )
    d._sheet_column_clicked(index)
    with patch.object(
        QInputDialog, "getText", side_effect=[("mag", True), ("nT", True)]
    ):
        d.rename()
    pump()
    check("mag" in d._channel_info, "B channel rename and units")
    d._sheet_channel = "mag"
    with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes):
        d.delete_channel()
    pump()
    check("mag" not in d._channel_info, "B channel delete")
    with patch.object(QInputDialog, "getItem", return_value=("mag", True)):
        d.restore_channel()
    pump()
    check("mag" in d._channel_info, "B channel restore")
    from TerraWorkbench.ui.database_tools_dialog import DatabaseToolDialog
    def accept_calculator(dialog):
        dialog.output.setText("calculated")
        dialog.expression.setText('c("mag") * 2')
        dialog.unit.setText("nT")
        dialog.accept()
        return dialog.result()
    with patch.object(DatabaseToolDialog, "exec", accept_calculator):
        d.calculate()
    pump()
    check("calculated" in d._channel_info, "B calculator published from UI")
    d.line_selector.setCurrentIndex(d.line_selector.findData("L1"))
    d.line_type("tie")
    pump()
    check(
        json.loads(
            next(
                row["metadata"] for row in d.store.databases() if row["id"] == database
            )
        )
        .get("line_metadata", {})
        .get("L1", {})
        .get("kind")
        == "tie",
        "B line type from context action",
    )
    routed = []

    def trigger_database_menu(menu, *args):
        for action in menu.actions():
            action.trigger()

    with (
        patch.object(d, "database_action", side_effect=routed.append),
        patch.object(QMenu, "exec", trigger_database_menu),
    ):
        d._database_menu(QPoint(10, 10))
    check(
        routed == ["rename", "duplicate", "delete", "restore", "purge"],
        "B database context actions route correctly",
    )
    d.select_database(store.root, database)
    pump()
    for language in ("en", "es", "pt"):
        set_language(language)
        d.retranslate()
        pump()
        capture(d, "workspace-" + language)
        for mode, name in ((0, "assign"), (1, "reproject")):
            dialog = SurveyCoordinatesDialog(d.store, database, d)
            dialog.mode.setCurrentIndex(mode)
            capture(dialog, name + "-" + language)
            dialog.deleteLater()

        def menu_exec(menu, *args):
            capture(menu, "menu-" + str(menu.property("capture_name")) + "-" + language)
            return None

        with patch.object(QMenu, "exec", menu_exec):
            d._database_menu(QPoint(10, 10))
        capture(d.actions_button.menu(), "channel-actions-" + language)
        # Capture line context menu separately.
        d.select_database(store.root, database)
        pump()
        d.line_selector.setCurrentIndex(d.line_selector.findData("L1"))
        with patch.object(
            QMenu, "exec", lambda menu, *args: capture(menu, "line-actions-" + language)
        ):
            d._line_menu(QPoint(10, 10))
        d.select_database(store.root, database)
        pump()
        d._sheet_channel = "mag"

        def information(parent, title, text, *args):
            box = QMessageBox(parent)
            box.setWindowTitle(title)
            box.setText(text)
            capture(box, "statistics-" + language)
            box.deleteLater()
            check("50000" in text or "500" in text, "B statistics dialog " + language)

        with patch.object(QMessageBox, "information", information):
            d.channel_statistics()
    # Geometry persistence after closing; no user settings.
    d.resize(1300, 850)
    d.close()
    app.processEvents()
    e = SurveyWorkspaceDialog()
    check(e.size() == d.size(), "A2 window size restored on reopen")
    e.dispose()
    d.dispose()
    pump()
    check(
        not any(w.isVisible() and w.isModal() for w in app.topLevelWidgets()),
        "No modal dialogs left open",
    )
    (S / "qt-checks.json").write_text(
        json.dumps(
            {
                "checks": checks,
                "count": len(checks),
                "profile": QgsApplication.qgisSettingsDirPath(),
                "dataset": "synthetic Mount Polley schema, 31127 rows; no real GDB validation",
            },
            indent=2,
        )
    )
    print("QT_CHECKS", len(checks), "EVIDENCE", str(S), flush=True)
    app.exitQgis()


if __name__ == "__main__":
    main()
