"""Offscreen shared-editor check, screenshots and repeatable model export.

Usage: python scripts/check_potential_forward_ui.py desktop|qgis OUTPUT
"""

import importlib.util
import copy
import json
import os
from pathlib import Path
import sys
from unittest.mock import patch

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from terraworkbench_core import potential_forward as core  # noqa: E402


def main():
    host, directory = sys.argv[1:]
    output = Path(directory)
    output.mkdir(parents=True, exist_ok=True)
    if host == "desktop":
        from PySide6 import QtWidgets, QtGui, QtCore
        app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    else:
        from qgis.PyQt import QtWidgets, QtGui, QtCore
        from qgis.core import QgsApplication
        app = QgsApplication([], False)
        app.initQgis()
    # Windows offscreen does not always discover the system font directory.
    font = Path(os.environ.get("WINDIR", "")) / "Fonts" / "segoeui.ttf"
    if font.is_file():
        assert QtGui.QFontDatabase.addApplicationFont(str(font)) >= 0
        app.setFont(QtGui.QFont("Segoe UI", 10))
    spec = importlib.util.spec_from_file_location("potential_editor_check", ROOT / "ui/potential_forward_editor.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    model = core.example_profile()
    model["receivers_xz_m"] = [[x, 10+5*(x/500)**2] for x, z in model["receivers_xz_m"]]
    model["topography_xz_m"] = [[-500, 0], [0, -10], [500, 0]]
    synthetic = core.forward_profile(model)
    model["observed_gravity_mgal"] = (synthetic["gravity_mgal"]+.05).tolist()
    model["observed_magnetic_nt"] = (synthetic["magnetic_nt"]-2).tolist()
    def select_channels():
        active = app.activeModalWidget()
        assert active is not None
        boxes = active.findChildren(QtWidgets.QComboBox)
        for box, channel in zip(boxes, ("elevation", "terrain", "gravity", "magnetic")):
            box.setCurrentIndex(box.findData(channel))
        active.accept()
    QtCore.QTimer.singleShot(0, select_channels)
    mapped = module.choose_profile(QtWidgets, core,
        [p[0] for p in model["receivers_xz_m"]],
        {"elevation": [p[1] for p in model["receivers_xz_m"]],
         "terrain": [-10.] * len(model["receivers_xz_m"]),
         "gravity": model["observed_gravity_mgal"], "magnetic": model["observed_magnetic_nt"]},
        {"elevation": "m", "terrain": "m", "gravity": "mGal", "magnetic": "nT"}, reference="Synthetic local metres")
    assert mapped["receivers_xz_m"] == model["receivers_xz_m"]
    assert mapped["observed_gravity_mgal"] == model["observed_gravity_mgal"]
    assert mapped["topography_xz_m"][0][1] == -10
    with (output / "walkthrough-profile.json").open("x", encoding="utf-8") as stream:
        json.dump(model, stream, indent=2)
    for locale in ("en", "es", "pt"):
        localized = copy.deepcopy(model)
        index = ("en", "es", "pt").index(locale)
        localized["bodies"][0]["name"] = ("Body 1", "Cuerpo 1", "Corpo 1")[index]
        localized["coordinate_reference"] = ("Synthetic local metres; z upward",
            "Metros locales sintéticos; z arriba", "Metros locais sintéticos; z acima")[index]
        editor = module.create_editor(QtWidgets, QtGui, QtCore, core, locale=locale, recipe=localized)
        editor.show()
        app.processEvents()
        assert editor.result is not None, editor.status.text()
        assert editor.grab().save(str(output / f"{host}-{locale}.png"))
        before = editor.result
        editor.bodies.item(0, 1).setText("1000")
        editor.bodies.item(0, 2).setText("0.04")
        editor.evaluate()
        app.processEvents()
        for key in ("gravity_mgal", "magnetic_nt"):
            np.testing.assert_allclose(editor.result[key], before[key] * 2)
        for key in ("observed_gravity_mgal", "observed_magnetic_nt", "receivers_xz_m"):
            assert editor.model[key] == model[key]
        assert editor.grab().save(str(output / f"{host}-edited-{locale}.png"))
        run = output / f"edited-{locale}"
        with patch.object(QtWidgets.QFileDialog, "getSaveFileName", return_value=(str(run), "")):
            editor.export_button.click()
        assert {file.name for file in run.iterdir()} == {
            "recipe.json", "bodies.json", "curves.csv", "provenance.json"}
        reopened = module.create_editor(QtWidgets, QtGui, QtCore, core, locale=locale)
        with patch.object(QtWidgets.QFileDialog, "getOpenFileName",
                          return_value=(str(run / "recipe.json"), "")):
            reopened.open_recipe()
        assert reopened.model == editor.model
        for key in ("gravity_mgal", "magnetic_nt"):
            np.testing.assert_array_equal(reopened.result[key], editor.result[key])
        reopened.close()
        editor.vertices.item(0, 0).setText("nan")
        editor.evaluate()
        assert editor.result is None and not editor.export_button.isEnabled()
        editor.vertices.item(0, 0).setText("-100")
        editor.evaluate()
        assert editor.result is not None
        editor.add_body()
        assert len(editor.model["bodies"]) == 2
        editor.remove_body()
        assert len(editor.model["bodies"]) == 1
        editor.close()
    core.export_forward_profile(model, output / "replay")
    (output / "result.json").write_text(json.dumps({"host": host, "locales": ["en", "es", "pt"],
        "checks": ["explicit profile channel mapping", "render", "same observations after edits",
                   "invalid geometry clears preview", "add/remove body", "export and reopen"]}, indent=2))
    print(f"PASS {host}: EN/ES/PT render, edits, validation, export and reopen")


if __name__ == "__main__":
    main()
