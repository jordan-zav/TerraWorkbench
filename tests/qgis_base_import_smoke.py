"""Import proposals and base-station warning in their forms, offscreen."""

import os
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from qgis_smoke_fixtures import qgis_smoke_application

from qgis.core import QgsApplication, QgsCoordinateReferenceSystem
from qgis.PyQt.QtGui import QFont, QFontDatabase
from qgis.PyQt.QtWidgets import QWidget

from TerraWorkbench.terraworkbench_core.survey_jobs import create_survey_job, read_channels, run_survey_job
from TerraWorkbench.terraworkbench_core.survey_store import SurveyStore
from TerraWorkbench.ui.evidence_api import capture_widget
from TerraWorkbench.ui.i18n import set_language
from TerraWorkbench.ui.survey_job_dialog import SurveyStepDialog
from TerraWorkbench.ui.text_import_dialog import TextImportDialog

NAMES = ("line", "date_iso", "time", "lat_wgs84", "long_wgs84", "x_nad83_9n", "y_nad83_9n", "diurnal", "mag")


def write_survey(path, zone="9n"):
    from pyproj import Transformer

    count = 800
    x, y = 632330. + 5 * np.arange(count), 6318997. + 3 * np.arange(count)
    longitude, latitude = Transformer.from_crs(26909, 4326, always_xy=True).transform(x, y)
    moved = np.arange(count) >= 400
    variation = 10 * np.sin(2 * np.pi * np.arange(count) / 400)
    base = np.where(moved, 56194., 56914.) + variation
    geology = 57000 + 30 * np.sin(np.arange(count) / 25)
    header = [name.replace("9n", zone) for name in NAMES]
    rows = [f"{1 + int(moved[i])},2017-07-{11 + int(moved[i])},{54983.6 + i / 5:.1f},{latitude[i]:.7f},"
            f"{longitude[i]:.7f},{x[i]:.1f},{y[i]:.1f},{base[i]:.3f},{geology[i] + variation[i]:.3f}"
            for i in range(count)]
    path.write_text("\n".join([",".join(header), *rows]), encoding="utf-8")
    return geology


def roles(dialog):
    return {dialog.channels.cellWidget(i, 2).currentData(): dialog.channels.item(i, 0).text()
            for i in range(dialog.channels.rowCount()) if dialog.channels.cellWidget(i, 2).currentData()}


def choose(combo, value):
    index = combo.findData(value)
    assert index >= 0, value
    combo.setCurrentIndex(index)


def exercise(app, folder, images):
    if os.name == "nt":
        assert QFontDatabase.addApplicationFont(str(Path(os.environ["WINDIR"]) / "Fonts/arial.ttf")) >= 0
    app.setFont(QFont("Arial", 10))
    source = folder / "survey.csv"
    geology = write_survey(source)
    for locale in ("en", "pt", "es"):
        set_language(locale)
        dialog = TextImportDialog(source)
        assert roles(dialog) == {"line": "line", "date": "date_iso", "time": "time",
                                 "x": "x_nad83_9n", "y": "y_nad83_9n"}, roles(dialog)
        assert dialog.crs.crs().authid() == "EPSG:26909"
        assert "EPSG:26909" in dialog.crs_note.text() and dialog.crs_note.isVisibleTo(dialog)
        dialog.tabs.setCurrentIndex(1)
        capture_widget(dialog, images / f"base-import-{locale}-roles.png", width=1000, height=860)
    plain = folder / "units.csv"
    plain.write_text("easting,northing,line_id,magnetic_nt,gravity_mgal,height_m\n" + "".join(
        f"{500000 + 10 * i}.0,8600000.0,L0{1 + i // 20},{25000 + i}.5,{978000 + i / 100:.2f},{120 + i / 10:.1f}\n"
        for i in range(40)), encoding="utf-8")
    for locale in ("en", "pt", "es"):
        set_language(locale)
        units = TextImportDialog(plain)
        assert not units.crs.crs().isValid() and not units.crs_note.isVisibleTo(units)
        units.tabs.setCurrentIndex(1)
        capture_widget(units, images / f"base-import-{locale}-units.png", width=1050, height=790)
    chosen = QgsCoordinateReferenceSystem("EPSG:32609")
    dialog.crs.setCrs(chosen)
    dialog.suggest()
    assert dialog.crs.crs() == chosen, "A chosen CRS must survive new suggestions"
    dialog.crs.setCrs(QgsCoordinateReferenceSystem("EPSG:26909"))
    dialog.refresh_preview()
    dialog.accept()
    assert dialog.survey_metadata["crs"] == "EPSG:26909"

    wrong = folder / "wrong.csv"
    write_survey(wrong, "10n")
    conflicting = TextImportDialog(wrong)
    assert not conflicting.crs.crs().isValid() and "EPSG:26910" in conflicting.crs_note.text()

    store = SurveyStore(folder / "workspace", create=True)
    database = store.import_file(source, text_options=dialog.options, metadata=dialog.survey_metadata)
    owner = QWidget()
    owner.store, owner.database = store, database
    owner.iface = SimpleNamespace(activeLayer=lambda: None)
    owner.refresh_channels = lambda: None
    for locale in ("en", "pt", "es"):
        set_language(locale)
        form = SurveyStepDialog(owner, "formula", [])
        choose(form.fields["value"], "mag")
        choose(form.fields["reference"], "mag")
        assert not form.base_warning.isVisibleTo(form)
        choose(form.fields["reference"], "diurnal")
        single = form.base_warning.text()
        assert form.base_warning.isVisibleTo(form) and "720" in single
        capture_widget(form, images / f"base-import-{locale}-warning.png", width=900, height=430)
        choose(form.parameters["template"], "base_station")
        assert form.base_warning.isVisibleTo(form) and form.base_warning.text() != single
        choose(form.parameters["template"], "add")
        assert not form.base_warning.isVisibleTo(form)
    choose(form.parameters["template"], "base_station")
    form.confirm.setChecked(True)
    record, _ = run_survey_job(store, create_survey_job(store, database, [form.step("base")]))
    step = record["steps"][0]
    corrected = read_channels(store, database, [step["channels"]["value"]])[step["channels"]["value"]]
    assert np.abs(corrected - geology).max() < 1
    assert len(step["details"]["base_levels"]["levels"]) == 2

    station = SurveyStepDialog(owner, "magnetic", [])
    station.base_stations = [{"database_id": database, "time": "time", "scale": "GPS", "label": "Base",
                              "value": "diurnal"}]
    station.review_base_stations()
    assert "720" in station.base_warning.text() and station.base_warning.isVisibleTo(station)
    before = station.base_warning.text()
    choose(station.parameters["base_reference_mode"], "per_station")
    assert station.base_warning.text() != before


def main():
    folder = Path(os.environ["TW_SESSION"]).resolve()
    images = Path(sys.argv[1]) if len(sys.argv) > 1 else folder / "images"
    images.mkdir(parents=True, exist_ok=True)
    app = QgsApplication([], True, os.environ["QGIS_CUSTOM_CONFIG_PATH"])
    with qgis_smoke_application(app):
        exercise(app, folder, images)
    print("PASS: base and import proposals", flush=True)


if __name__ == "__main__":
    main()
