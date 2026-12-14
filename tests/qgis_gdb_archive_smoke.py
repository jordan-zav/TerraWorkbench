"""Open verified synthetic GDB archives and survey layers with GX blocked."""

import importlib.abc
import os
from pathlib import Path
import sys
from time import monotonic, sleep
from unittest.mock import patch

import numpy as np
from qgis.core import QgsApplication, QgsProject
from qgis.PyQt.QtWidgets import QMessageBox

from TerraWorkbench.qgis_plugin.geosoft_runtime import GeosoftRuntime
from TerraWorkbench.qgis_plugin.survey_map_layers import add_survey_map
from TerraWorkbench.terraworkbench_core.gdb_archive import convert_database, open_archive
from TerraWorkbench.terraworkbench_core.survey_store import SurveyStore
from TerraWorkbench.ui.survey_workspace_dialog import SurveyWorkspaceDialog
from TerraWorkbench.ui import workflow_dock
from TerraWorkbench.ui.i18n import set_language
from TerraWorkbench.ui.workflow_dock import FilterStackDock


class NoGeosoft(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname.split(".")[0] in {"geosoft", "gxpy", "gxapi"}:
            raise AssertionError("Open archives must not load Geosoft: " + fullname)


class SyntheticReader:
    def catalogue(self):
        return {
            "channels": [
                {"name": name, "dtype": "<f8", "array_width": 1,
                 "dummy": -1e32, "unit": "m" if name in ("X", "Y") else "nT"}
                for name in ("X", "Y", "MAG")
            ],
            "lines": [
                {"name": "L100", "kind": "traverse", "selected": True},
                {"name": "L200", "kind": "traverse", "selected": True},
                {"name": "T300", "kind": "tie", "selected": True},
            ],
            "coordinate_system": {"esri_wkt": "EPSG:32610"},
            "x_field": "X", "y_field": "Y", "database_metadata": {},
        }

    def read(self, line, channel):
        i = np.arange(6, dtype="float64")
        if channel == "X":
            values = 500000 + (i * 100 if line != "T300" else i * 0 + 200)
        elif channel == "Y":
            values = 6000000 + (i * 100 if line == "T300" else i * 0 + (200 if line == "L200" else 0))
        else:
            values = 12 + i
        return values, (0.0, 1.0)


def main():
    QgsApplication.setPrefixPath(os.environ["QGIS_PREFIX_PATH"], True)
    app = QgsApplication([], False)
    app.initQgis()
    project = QgsProject.instance()
    blocker = NoGeosoft()
    sys.meta_path.insert(0, blocker)
    root = Path(os.environ["TEMP"])
    dock = None
    try:
        assert not any(name.startswith("geosoft") for name in sys.modules)
        archive = root / "synthetic.twarchive"
        result = convert_database(SyntheticReader(), archive, {"source_path": "synthetic.gdb"})
        assert result["verified"] and result["samples"] == 18, result
        store, database_id, _ = open_archive(archive)
        assert sum(batch.num_rows for batch in store.batches(database_id, ["MAG"])) == 18
        # Exercise the UI entry point; run its import job synchronously for this check.
        destination = SurveyStore(root / "workspace", create=True)
        imported = []

        def start(folder, jobs):
            for name, job in jobs:
                database_id = job(destination, lambda: False, lambda _message: None)
                database_id, name, package, error = SurveyWorkspaceDialog._try_survey_map(
                    destination, database_id, lambda: False, lambda _message: None
                )
                assert package and not error, error
                imported.append(add_survey_map(project, destination, database_id, name, package))

        dock = FilterStackDock()
        with patch.object(dock, "_start_gdb_survey_maps", side_effect=start):
            dock.import_open_archive(archive / "archive.json")
        assert len(imported) == 1
        layers = imported[0]
        assert layers["flight_lines"].featureCount() == 2
        assert layers["tie_lines"].featureCount() == 1
        assert layers["survey_boundary"].featureCount() >= 1
        assert layers["samples"].featureCount() == 18
        assert all(layer.isValid() and layer.crs().authid() == "EPSG:32610" for layer in layers.values())
        rows = store.databases()
        rows[0]["rows"] = 500_001
        with patch.object(store, "databases", return_value=rows):
            overview = SurveyWorkspaceDialog._try_survey_map(
                store, database_id, lambda: False, lambda _message: None, automatic=True,
            )
        assert overview[0] == database_id and overview[2] and not overview[3]
        assert "samples" not in overview[2][1] and overview[2][2]["overview"]
        assert not any(name.startswith("geosoft") for name in sys.modules)
        print("PASS: verified open GDB, UI import, native samples, flight/tie/boundary layers; Geosoft imports blocked")
        check_gx_access(app, dock, root)
    finally:
        if dock is not None:
            dock.disconnect_project()
            dock.close()
        project.clear()
        sys.meta_path.remove(blocker)
        app.exitQgis()


def check_gx_access(app, dock, root):
    set_language("en")
    fake_root = root / "fake_gx"
    bridge = fake_root / "qgis_plugin" / "geosoft_bridge.py"
    bridge.parent.mkdir(parents=True)
    source = fake_root / "synthetic.gdb"
    source.write_bytes(b"synthetic")
    runtime = GeosoftRuntime(fake_root, None, Path(sys.executable), standalone=True)

    def choose_archive(dialog):
        dialog.defaultButton().click()
        return 0

    for simulated, expected, deadline in (
        ("import sys; sys.exit('not signed in')", "Sign in to Seequent Connect", 15),
        ("import time; print('TW_GX_PHASE wait', flush=True); time.sleep(100)", "did not respond within 60 seconds", 75),
    ):
        bridge.write_text(simulated, encoding="utf-8")
        with (
            patch.object(workflow_dock, "PLUGIN_ROOT", fake_root),
            patch.object(dock, "_geosoft_runtime", return_value=runtime),
            patch.object(dock, "_import_destination", return_value=(fake_root, None)),
            patch.object(QMessageBox, "exec", choose_archive),
            patch.object(QMessageBox, "critical") as error,
        ):
            started = monotonic()
            observed_wait = False
            dock._import_geosoft_gdb(source)
            while dock._geosoft_process is not None and monotonic() - started < deadline:
                app.processEvents()
                dialog = dock._geosoft_progress
                observed_wait |= dialog is not None and "up to 60 seconds" in dialog.labelText()
                sleep(0.02)
            assert dock._geosoft_process is None
            assert error.call_count == 1 and expected in error.call_args.args[2]
            if deadline == 75:
                assert observed_wait and 58 < monotonic() - started < 75
            print(f"PASS: {expected} ({monotonic() - started:.1f}s)", flush=True)


if __name__ == "__main__":
    main()
