"""Actual checkout, offscreen Qt actions, workers and trilingual dialog renders."""

import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile
import time
from unittest.mock import patch


def main():
    root = Path(__file__).resolve().parents[1]
    evidence = Path(tempfile.mkdtemp(prefix="channel-operations-"))
    profile = evidence / "profile"
    os.environ["QGIS_CUSTOM_CONFIG_PATH"] = str(profile)
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    spec = importlib.util.spec_from_file_location("TerraWorkbench", root / "__init__.py", submodule_search_locations=[str(root)])
    package = importlib.util.module_from_spec(spec)
    sys.modules["TerraWorkbench"] = package
    spec.loader.exec_module(package)
    from qgis.core import QgsApplication
    from qgis.PyQt.QtCore import QCoreApplication, QSettings, QThreadPool
    from qgis.PyQt.QtGui import QFont, QFontDatabase

    QSettings.setDefaultFormat(QSettings.Format.IniFormat)
    QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope, str(profile / "settings"))
    QCoreApplication.setOrganizationName("TWMenus10")
    QCoreApplication.setApplicationName("Isolated")
    QgsApplication.setPrefixPath(os.environ["QGIS_PREFIX_PATH"], True)
    app = QgsApplication([], False, str(profile))
    app.initQgis()
    QFontDatabase.addApplicationFont(str(Path(os.environ["WINDIR"]) / "Fonts/arial.ttf"))
    app.setFont(QFont("Arial", 10))
    from TerraWorkbench.ui.survey_workspace_dialog import SurveyWorkspaceDialog, describe_result
    from TerraWorkbench.ui import survey_workspace_dialog as workspace_module
    from TerraWorkbench.ui.channel_operation_dialog import FillGapsDialog, DecimateChannelDialog, AlongLineDerivativeDialog
    from TerraWorkbench.ui.channel_histogram_dialog import ChannelHistogramDialog
    from TerraWorkbench.ui.i18n import set_language
    from TerraWorkbench.terraworkbench_core.survey_store import SurveyStore
    from TerraWorkbench.terraworkbench_core.channel_operations import channel_histogram
    import pyarrow as pa
    import pyarrow.parquet as pq

    assert os.path.normcase(os.path.realpath(workspace_module.__file__)).startswith(os.path.normcase(os.path.realpath(root)))
    assert os.path.normcase(os.path.realpath(QgsApplication.qgisSettingsDirPath())).startswith(os.path.normcase(os.path.realpath(profile)))
    source = evidence / "source.parquet"
    pq.write_table(pa.table({"line": ["A"] * 5 + ["B"] * 5, "signal": [None, 2., None, 6., None, 100., 102., 104., 106., 108.], "distance": [0., 1., 2., 3., 4.] * 2, "time": [0., 2., 4., 6., 8.] * 2, "flag": [1, 1, 0, 1, 1] * 2}), source)
    store = SurveyStore(evidence / "workspace", create=True)
    database = store.import_file(source)
    store.rename_channel(database, "signal", "signal", "nT")
    store.configure_geometry(database, "distance", "time", "EPSG:32718", line="line")
    checks = []

    def check(value, text):
        assert value, text
        checks.append(text)
        print("PASS", text, flush=True)

    def pump():
        deadline = time.monotonic() + 40
        while time.monotonic() < deadline:
            app.processEvents()
            if d.worker is None and not QThreadPool.globalInstance().activeThreadCount():
                app.processEvents()
                return
            time.sleep(0.01)
        raise AssertionError("Worker timeout")

    def capture(widget, name):
        widget.show()
        app.processEvents()
        assert widget.grab().save(str(evidence / (name + ".png")))
        widget.hide()

    errors = []
    d = SurveyWorkspaceDialog()
    d.fail = errors.append
    d.set_project(store.root)
    pump()
    d.show()
    pump()

    def select_signal():
        d._sheet_channel = "signal"
        for i in range(d.channels_list.count()):
            item = d.channels_list.item(i)
            item.setSelected(item.data(256) == "signal")

    for language, labels in (("en", ["Database", "Line", "Channel", "Tools"]), ("es", ["Base", "Línea", "Canal", "Herramientas"]), ("pt", ["Banco", "Linha", "Canal", "Ferramentas"])):
        set_language(language)
        d.retranslate()
        check([a.text() for a in d.menu_bar.actions()] == labels, "four translated menus " + language)
        check(d._channel_actions["filter_signal"] in d.workspace_menus["channel"].actions(), "shared filter action " + language)
        check(d._channel_actions["channel_statistics"] in d.workspace_menus["channel"].actions(), "shared statistics action " + language)
        check(d._analysis_menu.menuAction() in d.workspace_menus["tools"].actions(), "all analysis actions " + language)
        select_signal()
        capture(d, "workspace-" + language)
        for cls, name in ((FillGapsDialog, "fill_gaps"), (DecimateChannelDialog, "decimate"), (AlongLineDerivativeDialog, "derivative")):
            dialog = cls(store, database, "signal", d, line="line")
            dialog.axis.setCurrentIndex(dialog.axis.findData("distance"))
            capture(dialog, name + "-" + language)
            check(bool(dialog.windowTitle()) and dialog.output.text() not in dialog.existing, name + " translated dialog " + language)
            dialog.reject()
            dialog.deleteLater()
        histogram = ChannelHistogramDialog(channel_histogram(store, database, "signal", filters={"line": ["A"], "flag": [1]}), d)
        capture(histogram, "histogram-" + language)
        histogram.close()
        histogram.deleteLater()

    set_language("es")
    d.retranslate()
    # Menu action dispatch must execute the same public slot, not another path.
    with patch.object(d, "database_action") as action:
        next(a for a in d.workspace_menus["database"].actions() if a.objectName() == "surveyAction_database_rename").trigger()
        check(action.call_args.args == ("rename",), "database menu dispatch")
    with patch.object(d, "line_type") as action:
        next(a for a in d.workspace_menus["line"].actions() if a.objectName() == "surveyAction_line_type_tie").trigger()
        check(action.call_args.args == ("tie",), "line menu dispatch")

    for operation, cls in (("fill_gaps", FillGapsDialog), ("decimate", DecimateChannelDialog), ("derivative", AlongLineDerivativeDialog)):
        select_signal()

        def accept(dialog):
            dialog.channel.setCurrentIndex(dialog.channel.findData("signal"))
            dialog.output.setText("signal__" + operation)
            dialog.line.setCurrentIndex(dialog.line.findData("line"))
            if operation == "derivative":
                dialog.axis.setCurrentIndex(dialog.axis.findData("distance"))
            dialog.accept()
            return dialog.result()

        with patch.object(cls, "exec", accept):
            next(a for a in d.workspace_menus["channel"].actions() if a.objectName() == "surveyAction_" + operation).trigger()
        check(d.worker is not None, operation + " uses existing worker")
        check(not d.menu_bar.isEnabled(), operation + " menu disabled while running")
        pump()
        check(not errors, operation + " worker completed: " + "; ".join(errors))
        check("signal__" + operation in [c["name"] for c in store.channels(database)], operation + " published new version")
        check("{" not in d.status.text(), operation + " human-readable result")
    select_signal()
    d.line_selector.setCurrentIndex(d.line_selector.findData("A"))
    d.filter_channel.setCurrentIndex(d.filter_channel.findData("flag"))
    d.filter_values.setText("1")
    next(a for a in d.workspace_menus["channel"].actions() if a.objectName() == "surveyAction_histogram").trigger()
    pump()
    histograms = [w for w in app.topLevelWidgets() if isinstance(w, ChannelHistogramDialog) and w.isVisible()]
    check(len(histograms) == 1, "histogram menu opens one nonmodal dialog")
    check(histograms[0].canvas.figure.axes[0].patches[0].get_height() == 1, "histogram includes active line and flag filter")
    for widget in histograms:
        widget.close()
    check("rellenados" in describe_result({"name": "out", "version": 1, "rows": 10, "filled_values": 2}), "translated filled count")
    d.close()
    d.dispose()
    pump()
    check(not any(w.isVisible() and w.isModal() for w in app.topLevelWidgets()), "no modal dialogs left")
    (evidence / "checks.json").write_text(json.dumps({"checks": checks, "count": len(checks), "checkout": str(root), "profile": QgsApplication.qgisSettingsDirPath()}, indent=2), encoding="utf-8")
    print("EVIDENCE=" + str(evidence), flush=True)
    app.exitQgis()


if __name__ == "__main__":
    main()
