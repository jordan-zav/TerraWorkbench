"""Exercise Search III-style channel names with synthetic survey data."""

import csv

import numpy as np

from terraworkbench_core.survey_jobs import create_survey_job, read_channels, run_survey_job
from terraworkbench_core.survey_properties import survey_properties
from terraworkbench_core.survey_store import SurveyStore
from terraworkbench_core.survey_text_import import ColumnSpec, TextImportOptions


CRS = "EPSG:26909"
FINAL_CHANNEL = "ave_diu_igrf_lev_mlev"
ORIGINAL_CHANNELS = ("mag_tmi", "igrf", "mag_rmi")


def build_kemess_survey(folder):
    names = ("east", "north", "line", "control", "height", "diurnal", *ORIGINAL_CHANNELS)
    source = folder / "Search III (Contractor).xyz"
    offsets = range(0, 801, 50)
    stations = [
        (east, north, line, 0, (-1)**line * 8)
        for line, east in enumerate(range(0, 801, 200))
        for north in offsets
    ]
    stations.extend((east, 400, 100, 1, 0) for east in offsets)
    with source.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(names)
        for east, north, line, control, offset in stations:
            anomaly = 25.0 * np.cos(north / 400.0) + east / 100.0
            diurnal = north / 100.0
            writer.writerow((
                500000 + east, 6340000 + north, line, control, 1400, diurnal,
                56000 + anomaly + diurnal + offset, 56000, anomaly,
            ))
    magnetic_fields = ("diurnal", *ORIGINAL_CHANNELS)
    options = TextImportOptions(columns=[
        ColumnSpec(name, "float", unit="nT" if name in magnetic_fields else "")
        for name in names
    ])
    store = SurveyStore(folder / "survey", create=True)
    database = store.import_file(
        source, metadata={"origin": "Contractor"}, text_options=options,
    )
    store.configure_geometry(database, "east", "north", CRS, line="line")
    store.derive(database, "ave_diu", "c('mag_tmi') - c('diurnal')", "nT")
    xy = {"x": "east", "y": "north"}
    grid = {"crs": CRS, "cell_size": 50, "search_radius": 240}
    steps = [
        {"id": "igrf", "operation": "igrf",
         "channels": {**xy, "value": "ave_diu", "height": "height"},
         "parameters": {"crs": CRS, "date": "2017-05-30"}},
        {"id": "level", "operation": "level",
         "channels": {**xy, "value": "@igrf.value", "line": "line", "control": "control"}},
        {"id": "support", "operation": "grid",
         "channels": {**xy, "value": "@level.value"}, "parameters": grid},
        {"id": "micro", "operation": "microlevel",
         "channels": {**xy, "value": "@level.value"},
         "parameters": {"crs": CRS, "grid_step": "support", "line_azimuth": 0,
                        "across_wavelength": 400, "along_wavelength": 600}},
        {"id": "final", "operation": "grid",
         "channels": {**xy, "value": "@micro.value"}, "parameters": grid},
    ]
    record, _ = run_survey_job(store, create_survey_job(store, database, steps))
    return store, database, record


def test_kemess_grid_keeps_imported_and_derived_channel_origins_distinct(tmp_path):
    store, database, record = build_kemess_survey(tmp_path)
    assert record["state"] == "complete"
    assert record["steps"][3]["channels"]["value"] == FINAL_CHANNEL
    final = record["steps"][-1]
    assert final["channels"]["value"] == FINAL_CHANNEL + "_grid"
    assert (store.root / final["details"]["raster"]).is_file()
    assert np.isfinite(read_channels(store, database, [FINAL_CHANNEL])[FINAL_CHANNEL]).all()

    rows = {row["name"]: row for row in survey_properties(
        store, database, stage="inventory",
    )["channels"]}
    assert all(rows[name]["origin"] == "imported" for name in ORIGINAL_CHANNELS)
    for name in ("ave_diu", "ave_diu_igrf", "ave_diu_igrf_lev", FINAL_CHANNEL,
                 final["channels"]["value"]):
        assert rows[name]["origin"] == "derived"
