"""Base-station relocation and frames declared by channel names."""

import numpy as np
import pytest

from terraworkbench_core.base_station_levels import base_station_levels
from terraworkbench_core.survey_header_advice import (
    coordinate_declaration, declared_coordinates, declared_date, suggest_declared_crs,
)
from terraworkbench_core.survey_jobs import create_survey_job, read_channels, run_survey_job
from terraworkbench_core.survey_store import SurveyStore
from terraworkbench_core.survey_text_import import ColumnSpec, TextImportOptions, inspect_text


def base_record(level=56914., size=400, seed=0):
    phase = np.linspace(0, 2 * np.pi, size)
    return level + 12 * np.sin(phase) + np.random.default_rng(seed).normal(0, .02, size)


def test_relocated_base_returns_to_its_first_level():
    values = np.r_[base_record(), base_record(56194.), base_record(seed=2)]
    variation, level, report = base_station_levels(values)
    assert len(report["levels"]) == 2
    assert report["largest_shift_nt"] == pytest.approx(720, abs=1)
    assert (level[:400] == 0).all() and (level[400:800] == 1).all() and (level[800:] == 0).all()
    assert np.abs(variation).max() < 13
    assert report["levels"][1]["first_row"] == 400


def test_storm_spikes_and_gaps_keep_one_station():
    storm = 56900 + np.linspace(0, 400, 800)
    assert len(base_station_levels(storm)[2]["levels"]) == 1
    spiked = base_record()
    spiked[100:103] += 5000
    spiked[200:210] = np.nan
    variation, level, report = base_station_levels(spiked)
    assert len(report["levels"]) == 1
    assert np.isnan(variation[200:210]).all() and (level[200:210] == -1).all()
    assert variation[101] > 4000


def test_interleaved_groups_and_invalid_limits():
    values = np.r_[base_record(size=100), base_record(size=100) + 60]
    groups = np.repeat([0, 1], 100)
    assert len(base_station_levels(values, groups=groups, minimum_nt=40)[2]["levels"]) == 2
    assert len(base_station_levels(values, groups=groups)[2]["levels"]) == 1
    assert base_station_levels(np.full(5, np.nan))[2]["levels"] == []
    for options in ({"minimum_nt": 0}, {"minimum_samples": 0}, {"groups": [1]}):
        with pytest.raises(ValueError):
            base_station_levels(values, **options)


def import_frame(folder, name, columns):
    source = folder / f"{name}.csv"
    rows = zip(*columns.values())
    source.write_text("\n".join([",".join(columns), *(",".join(map(repr, map(float, r))) for r in rows)]),
                      encoding="utf-8")
    options = TextImportOptions(columns=[
        ColumnSpec(c, "float", {"time": "time", "line": "line"}.get(c, ""), "s" if c == "time" else "nT")
        for c in columns])
    return source, options


@pytest.fixture
def moved_base(tmp_path):
    geology = 57000 + 30 * np.sin(np.arange(800) / 25)
    base = np.r_[base_record(), base_record(56194., seed=1)]
    time = 1.2e9 + np.arange(800.)
    frame = {"time": time, "line": np.repeat([1., 2.], 400), "diurnal": base,
             "mag": geology + np.r_[base[:400] - 56914, base[400:] - 56194], "geology": geology}
    store = SurveyStore(tmp_path / "workspace", create=True)
    source, options = import_frame(tmp_path, "survey", frame)
    return store, store.import_file(source, text_options=options)


def run(store, database, operation, channels, parameters):
    record, _ = run_survey_job(store, create_survey_job(store, database, [
        {"id": "base", "operation": operation, "channels": channels, "parameters": parameters}]))
    return record["steps"][0]


def test_formula_uses_one_reference_per_station(moved_base):
    store, database = moved_base
    step = run(store, database, "formula", {"value": "mag", "reference": "diurnal"}, {
        "expression": "c('value')-c('reference')", "unit": "nT", "base_levels": {"minimum_nt": 100.}})
    data = read_channels(store, database, [step["channels"]["value"], "geology"])
    assert np.abs(data[step["channels"]["value"]] - data["geology"]).max() < 1
    assert len(step["details"]["base_levels"]["levels"]) == 2


@pytest.mark.parametrize("mode, error", [("per_station", 1), ("median", 720)])
def test_external_base_mode(moved_base, mode, error):
    store, database = moved_base
    versions = {c["name"]: c["version_id"] for c in store.channels(database)}
    station = {"database_id": database, "time": "time", "value": "diurnal", "scale": "GPS", "label": "base",
               "inputs": {name: versions[name] for name in ("time", "diurnal")}}
    step = run(store, database, "magnetic", {"value": "mag", "time": "time", "line": "line"}, {
        "clock": "GPS_SECONDS_1980", "corrections": {"max_gap_seconds": 2}, "calibrations": [],
        "base_reference_mode": mode,
        "base": {"stations": [station], "duplicate_policy": "reject", "maximum_gap_seconds": 2}})
    data = read_channels(store, database, [step["channels"]["corrected"], "geology"])
    offset = data[step["channels"]["corrected"]] - data["geology"]
    assert np.ptp([np.median(offset[:400]), np.median(offset[400:])]) == pytest.approx(
        0 if error == 1 else error, abs=1)
    assert len(step["details"]["base"]["base_levels"]["levels"]) == 2


@pytest.mark.parametrize("name, expected", [
    ("x_nad83_9n", ("x", "NAD83", 9, "N")), ("y_nad83_9n", ("y", "NAD83", 9, "N")),
    ("Easting WGS 84 UTM zone 19S", ("x", "WGS84", 19, "S")), ("norte_psad56_18s", ("y", "PSAD56", 18, "S")),
    ("x_nad83_z9", ("x", "NAD83", 9, "N")), ("y_wgs84_19", ("y", "WGS84", 19, None)),
    ("long_wgs84", ("longitude", "WGS84", None, None)), ("x", None), ("x_2", None), ("x_gradient", None),
    ("lat_wgs84_9n", None), ("x_nad83csrs_9n", None)])
def test_coordinate_names(name, expected):
    assert coordinate_declaration(name) == expected


def test_only_one_declared_pair_is_used():
    names = ["lat_wgs84", "long_wgs84", "x_nad83_9n", "y_nad83_9n"]
    assert declared_coordinates(names)[:2] == ("x_nad83_9n", "y_nad83_9n")
    assert declared_coordinates(names[:2])[:2] == ("long_wgs84", "lat_wgs84")
    assert declared_coordinates([*names, "x_nad27_9n", "y_nad27_9n"]) is None
    assert declared_coordinates(["x_nad83_9n", "y_nad83_10n"]) is None


def test_date_names_need_calendar_values():
    assert declared_date(["date_iso", "mag"], [["2017-07-11"], ["5"]]) == "date_iso"
    assert declared_date(["fecha_vuelo"], [["20170711", "20170712"]]) == "fecha_vuelo"
    assert declared_date(["date_iso"], [["2017-13-11"]]) is None
    assert declared_date(["date_iso"], [["11/07/2017"]]) is None
    assert declared_date(["date_processed"], [["2017-07-11"]]) is None
    assert declared_date(["date_a", "date_b"], [["2017-07-11"], ["2017-07-11"]]) is None


HEADER = ["line", "flight", "date_iso", "time", "lat_wgs84", "long_wgs84", "x_nad83_9n", "y_nad83_9n", "magport_raw"]
ROW = ["10660", "51007", "2017-07-11", "54983.6", "56.995522", "-126.821713", "632330.4", "6318996.9", "57021.5"]


def test_raw_survey_header_gets_roles(tmp_path):
    source = tmp_path / "raw.csv"
    rows = [[*ROW[:3], f"{54983.6 + i / 5:.1f}", *ROW[4:]] for i in range(20)]
    source.write_text("\n".join(",".join(r) for r in [HEADER, *rows]), encoding="utf-8")
    options, _, _ = inspect_text(source)
    roles = {c.role: c.name for c in options.columns if c.role}
    assert roles == {"line": "line", "flight": "flight", "date": "date_iso", "time": "time",
                     "x": "x_nad83_9n", "y": "y_nad83_9n"}
    assert next(c for c in options.columns if c.name == "date_iso").data_type == "text"


def test_plain_cartesian_pair_stays_assigned(tmp_path):
    source = tmp_path / "plain.csv"
    source.write_text("x,y,x_nad83_9n,y_nad83_9n,mag\n" + "1.5,2.5,632330.4,6318996.9,5.5\n" * 5, encoding="utf-8")
    roles = {c.role: c.name for c in inspect_text(source)[0].columns if c.role}
    assert roles == {"x": "x", "y": "y"}


def test_declared_crs_is_checked_with_geographic_channels():
    row = [None if i in (2,) else float(v) for i, v in enumerate(ROW)]
    found = suggest_declared_crs("x_nad83_9n", "y_nad83_9n", HEADER, [row])
    assert found["crs"] == "EPSG:26909" and found["status"] == "checked" and found["offset_m"] < 5
    wrong = [name.replace("9n", "10n") for name in HEADER]
    assert suggest_declared_crs("x_nad83_10n", "y_nad83_10n", wrong, [row])["status"] == "inconsistent"
    alone = HEADER[6:8]
    assert suggest_declared_crs(*alone, alone, [row[6:8]])["status"] == "unchecked"
    for x, y in (("x", "y"), ("x_wgs84_19", "y_wgs84_19"), ("x_psad56_40s", "y_psad56_40s"), (None, None)):
        assert suggest_declared_crs(x, y, [x, y], [[1., 2.]]) is None


def test_mislabelled_legacy_datum_is_inconsistent():
    from pyproj import Transformer

    lon, lat = -77., -12.
    x, y = Transformer.from_crs(4326, 32718, always_xy=True).transform(lon, lat)
    names = ["x_psad56_18s", "y_psad56_18s", "lat", "lon"]
    found = suggest_declared_crs(*names[:2], names, [[x, y, lat, lon]])
    assert found["crs"] == "EPSG:24878" and found["status"] == "inconsistent"
