import numpy as np
import pytest

from terraworkbench_core import geomagnetism
from terraworkbench_core.survey_acquisition import (
    convert_survey_heights,
    normalize_survey_clock,
    segment_survey_track,
)


def test_utc_and_gps_keep_the_inserted_second():
    output = normalize_survey_clock(
        ["2016-12-31T23:59:59Z", "2016-12-31T23:59:60.5Z", "2017-01-01T00:00:00Z"],
        "UTC",
    )
    assert np.diff(output).tolist() == [1.5, 0.5]
    assert output[-1] == normalize_survey_clock([1483228800000], "POSIX", unit="ms")[0]
    assert (
        output[-1]
        == normalize_survey_clock(["00:00:18"], "GPS", dates=["2017/01/01"])[0]
    )
    np.testing.assert_array_equal(normalize_survey_clock(output, "GPS"), output)
    with pytest.raises(ValueError, match="known leap"):
        normalize_survey_clock(["2016-12-30T23:59:60Z"], "UTC")
    with pytest.raises(ValueError, match="outside"):
        normalize_survey_clock(["2027-01-01T00:00:00Z"], "UTC")


def test_segments_split_for_turn_gap_group_and_null():
    result = segment_survey_track(
        [0, 1, 1, 1, 2, 3, np.nan, 4],
        [0, 0, 2, 3, 3, 3, 3, 3],
        [0, 1, 2, 20, 21, 22, 23, 24],
        ["F"] * 5 + ["B"] * 3,
        max_gap_s=3,
        max_turn_deg=60,
    )
    np.testing.assert_equal(result, [1, 1, 2, 3, 3, 4, np.nan, 5])


def test_gps_elapsed_hours_advance_the_flight_day():
    actual = normalize_survey_clock(["24:00:00.7"], "GPS", dates=["2019/12/24"])
    expected = normalize_survey_clock(["2019-12-25T00:00:00.7"], "GPS")
    np.testing.assert_array_equal(actual, expected)
    with pytest.raises(ValueError, match="hour"):
        normalize_survey_clock(["24:00:00.7"], "UTC", dates=["2019/12/24"])


def test_agl_needs_matching_surface():
    with pytest.raises(ValueError, match="terrain surface"):
        convert_survey_heights(
            [120], "ellipsoidal", "agl", surface=[100], surface_datum="orthometric"
        )
    values, _ = convert_survey_heights(
        [120, 200],
        "ellipsoidal",
        "agl",
        surface=[100, np.nan],
        surface_datum="ellipsoidal",
    )
    np.testing.assert_equal(values, [20, np.nan])
    result, _ = convert_survey_heights(
        values, "agl", "ellipsoidal", surface=[100, np.nan], surface_datum="ellipsoidal"
    )
    np.testing.assert_equal(result, [120, np.nan])


def test_igrf_date_groups_preserve_observation_order(monkeypatch):
    calls = []

    def evaluate(x, y, z, date, **kwargs):
        calls.append(date)
        return [x + int(date[-2:]), y, z]

    monkeypatch.setattr(geomagnetism, "evaluate_igrf", evaluate)
    output = geomagnetism.evaluate_igrf_by_date(
        [1, 2, 3], [45, 46, 47], [1, 2, 3], ["2019/12/25", "2019-12-26", "2019-12-25"]
    )
    assert calls == ["2019-12-25", "2019-12-26"]
    assert output[0].tolist() == [26, 28, 28]
    with pytest.raises(ValueError, match="calendar date"):
        geomagnetism.evaluate_igrf_by_date([1], [45], [1], [None])


@pytest.mark.parametrize("value", ["20170718", 20170718, 20170718.0, "2017-07-18", "2017/07/18"])
def test_explicit_survey_date_formats(value):
    from terraworkbench_core.geomagnetism import survey_calendar_day

    assert survey_calendar_day(value).isoformat() == "2017-07-18"


@pytest.mark.parametrize("value", ["20170229", "2017-02-29", "20171301", "18/07/2017", "2017/07-18"])
def test_invalid_survey_dates_name_input_and_expected_format(value):
    from terraworkbench_core.geomagnetism import SurveyCalendarDateError, survey_calendar_day

    with pytest.raises(SurveyCalendarDateError, match="date_iso.*YYYY-MM-DD or YYYYMMDD"):
        survey_calendar_day(value, channel="date_iso")
