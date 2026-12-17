"""Raw survey forms offscreen: spikes, production-line models and a known lag."""

import os
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from qgis_smoke_fixtures import qgis_smoke_application

from qgis.core import QgsApplication
from qgis.PyQt.QtGui import QFont, QFontDatabase
from qgis.PyQt.QtWidgets import QWidget

from test_raw_survey_steps import VECTOR, survey
from TerraWorkbench.terraworkbench_core.survey_jobs import create_survey_job, read_channels, run_survey_job
from TerraWorkbench.terraworkbench_core.survey_store import SurveyStore
from TerraWorkbench.terraworkbench_core.survey_text_import import ColumnSpec, TextImportOptions
from TerraWorkbench.ui.evidence_api import capture_widget
from TerraWorkbench.ui.i18n import set_language
from TerraWorkbench.ui.survey_compensation_dialog import SurveyCompensationDialog
from TerraWorkbench.ui.survey_job_dialog import SurveyStepDialog


def choose(combo, value):
    index = combo.findData(value)
    assert index >= 0, value
    combo.setCurrentIndex(index)


def workspace(folder):
    frame = survey(lines=8)
    frame["companion"] = frame["value"] + 5
    frame.loc[1000, "value"] += 90
    frame["sensor"] = "A"
    frame["date"] = np.where(frame["line"] <= 4, "2020-07-30", "2020-07-31")
    source = folder / "raw.csv"
    frame.to_csv(source, index=False)
    roles = {name: name for name in ("sensor", "date", "line", "time")}
    units = {"time": "s", **{name: "nT" for name in (*VECTOR, "value", "companion", "geology", "interference")}}
    options = TextImportOptions(columns=[
        ColumnSpec(name, "text" if name in ("sensor", "date") else "integer" if name == "line" else "float",
                   roles.get(name, ""), units.get(name, "")) for name in frame])
    store = SurveyStore(folder / "workspace", create=True)
    return store, store.import_file(source, text_options=options)


def exercise(app, folder, images):
    if os.name == "nt":
        assert QFontDatabase.addApplicationFont(str(Path(os.environ["WINDIR"]) / "Fonts/arial.ttf")) >= 0
    app.setFont(QFont("Arial", 10))
    store, database = workspace(folder)
    owner = QWidget()
    owner.store, owner.database = store, database
    owner.iface = SimpleNamespace(activeLayer=lambda: None)
    owner.refresh_channels = lambda: None
    owner.start = lambda run, done: done(run(lambda: False, lambda *_: None))

    def run_step(form):
        form.confirm.setChecked(True)
        record, _ = run_survey_job(store, create_survey_job(store, database, [form.step("step")]))
        return record["steps"][0]

    for locale in ("en", "pt", "es"):
        set_language(locale)
        spikes = SurveyStepDialog(owner, "despike", [])
        choose(spikes.fields["value"], "value")
        choose(spikes.fields["companion"], "companion")
        capture_widget(spikes, images / f"raw-survey-{locale}-despike.png", width=900, height=470)
        if locale != "es":
            spikes.close()
    cleaned = run_step(spikes)
    assert cleaned["details"]["repaired_events"] == 1
    cleaned = cleaned["channels"]["value"]

    for locale in ("en", "pt", "es"):
        set_language(locale)
        dialog = SurveyCompensationDialog(owner, database)
        assert dialog.low_gradient.isVisibleTo(dialog) and not dialog.band_low.isVisibleTo(dialog)
        choose(dialog.method, "production_lines")
        assert dialog.band_low.isVisibleTo(dialog) and not dialog.low_gradient.isVisibleTo(dialog)
        choose(dialog.fields["value"], cleaned)
        dialog.sensor.setText("A")
        dialog.fit()
        assert dialog.fit_result is not None, dialog.status.text()
        capture_widget(dialog, images / f"raw-survey-{locale}-compensation.png", width=940, height=820)
    dialog.save(True)
    assert not list((store.root / "calibrations").glob("*.json")), "Review must come first"
    dialog.review.setChecked(True)
    dialog.save(True)
    assert len(list((store.root / "calibrations").glob("*.json"))) == 2, dialog.status.text()

    form = SurveyStepDialog(owner, "compensation", [])
    choose(form.fields["value"], "companion")
    assert not form.calibrations.selectedItems()
    choose(form.fields["value"], cleaned)
    assert len(form.calibrations.selectedItems()) == 2
    for name in VECTOR:
        choose(form.fields[name], name)
    compensated = run_step(form)["channels"]["value"]
    data = read_channels(store, database, [compensated, "geology", "interference"])
    error = data[compensated] - data["geology"]
    assert np.std(error) < .5 * np.std(data["interference"])

    for locale in ("en", "pt", "es"):
        set_language(locale)
        form = SurveyStepDialog(owner, "magnetic", [])
        choose(form.fields["value"], compensated)
        form.parameters["known_lag"].setValue(1.3)
        form.confirm.setChecked(True)
        try:
            form.step("lag")
        except ValueError:
            pass
        else:
            raise AssertionError("A known lag needs its test")
        form.parameters["known_lag_evidence"].setText("Lag test")
        capture_widget(form, images / f"raw-survey-{locale}-lag.png", width=900, height=760)
    details = run_step(form)["details"]
    assert details["known_lag"] == {"seconds": 1.3, "evidence": "Lag test"}


def main():
    folder = Path(os.environ["TW_SESSION"]).resolve()
    images = Path(sys.argv[1]) if len(sys.argv) > 1 else folder / "images"
    images.mkdir(parents=True, exist_ok=True)
    app = QgsApplication([], True, os.environ["QGIS_CUSTOM_CONFIG_PATH"])
    with qgis_smoke_application(app):
        exercise(app, folder, images)
    print("PASS: raw survey forms", flush=True)


if __name__ == "__main__":
    main()
