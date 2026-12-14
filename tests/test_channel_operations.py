"""Numerical expectations, line isolation and immutable publication contracts."""

from dataclasses import replace
import hashlib
import json

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from terraworkbench_core.channel_operations import (
    ChannelOperation, operate_channel, publish_channel_operation, channel_histogram,
)
from terraworkbench_core.survey_store import SurveyStore


@pytest.mark.parametrize("method", ["linear", "cubic"])
def test_fill_gaps_preserves_ends_long_gaps_and_line_boundaries(method):
    y = [np.nan, 2, np.nan, 6, np.nan, np.nan, 12, np.nan, np.nan, 100, np.nan, 104, np.nan]
    options = ChannelOperation(line="line", method=method, max_gap=1)
    out, stats = operate_channel(y, ["A"] * 8 + ["B"] * 5, options)
    np.testing.assert_allclose(out, [np.nan, 2, 4, 6, np.nan, np.nan, 12, np.nan, np.nan, 100, 102, 104, np.nan], equal_nan=True)
    assert stats["filled_values"] == 2


@pytest.mark.parametrize("domain", ["distance", "time"])
def test_gap_physical_limit_uses_full_bracket_and_no_axis_extrapolation(domain):
    options = ChannelOperation(line="line", domain=domain, axis="axis", max_gap=3)
    out, stats = operate_channel([0, np.nan, 8, np.nan, 12], ["A"] * 5, options, axis=[0, 1, 4, 5, 6])
    np.testing.assert_allclose(out, [0, np.nan, 8, 10, 12], equal_nan=True)
    assert stats["filled_values"] == 1


def test_cubic_is_natural_spline_and_differs_from_linear():
    options = ChannelOperation(line="line", method="cubic", max_gap=1)
    out, _ = operate_channel([0, 1, np.nan, 9, 16], ["A"] * 5, options)
    assert out[2] == pytest.approx(31 / 8)  # Natural boundary solution.
    assert out[2] != 5  # Linear interpolation would give 5.


def test_decimation_resets_bins_per_line_and_preserves_alignment():
    options = ChannelOperation("decimate", line="line", interval=2)
    out, _ = operate_channel([1, 3, 5, 7, 10, 20, 30], ["A"] * 4 + ["B"] * 3, options)
    np.testing.assert_allclose(out, [1, np.nan, 5, np.nan, 10, np.nan, 30], equal_nan=True)
    out, _ = operate_channel([1, 3, 5, 7, 10, np.nan, 30], ["A"] * 4 + ["B"] * 3, replace(options, average=True))
    np.testing.assert_allclose(out, [2, np.nan, 6, np.nan, 10, np.nan, 30], equal_nan=True)


def test_distance_bins_average_nulls_and_do_not_move_coordinates():
    options = ChannelOperation("decimate", line="line", domain="distance", axis="d", interval=3, average=True)
    out, _ = operate_channel([np.nan, 4, 8, 12, np.nan, np.nan], ["A"] * 6, options, axis=[0, 1, 2, 3, 4, 6])
    np.testing.assert_allclose(out, [6, np.nan, np.nan, 12, np.nan, np.nan], equal_nan=True)


@pytest.mark.parametrize("domain", ["distance", "time"])
def test_derivative_irregular_axis_multiple_lines_and_null_ends(domain):
    options = ChannelOperation("derivative", line="line", domain=domain, axis="axis")
    out, _ = operate_channel([np.nan, 2, 6, 12, np.nan, 100, 112, 130, np.nan], ["A"] * 5 + ["B"] * 4, options, axis=[0, 1, 3, 6, 7, 0, 4, 10, 12])
    np.testing.assert_allclose(out, [np.nan, 2, 2, 2, np.nan, 3, 3, 3, np.nan], equal_nan=True)


@pytest.mark.parametrize("operation", ["fill_gaps", "decimate", "derivative"])
def test_null_line_axis_reset_and_repeated_line_do_not_bridge(operation):
    options = ChannelOperation(operation, line="line", domain="distance", axis="axis", max_gap=100)
    out, _ = operate_channel([1, np.nan, 3, 100, 200, np.nan, 400], ["A", "A", None, "B", "A", "A", "A"], options, axis=[0, 1, 2, 3, 2, np.nan, 4])
    if operation == "fill_gaps":
        assert np.isnan(out[1]) and np.isnan(out[5])
    elif operation == "derivative":
        assert np.isnan(out).all()
    else:
        assert np.isnan(out[2]) and np.isnan(out[5])


def test_derivative_splits_at_internal_nulls_and_nonincreasing_axis():
    options = ChannelOperation("derivative", line="line", domain="time", axis="t")
    out, _ = operate_channel([0, 2, np.nan, 100, 106, 200, 204], ["A"] * 7, options, axis=[0, 1, 2, 3, 5, 1, 2])
    np.testing.assert_allclose(out, [2, 2, np.nan, 3, 3, 4, 4], equal_nan=True)


@pytest.mark.parametrize("operation", ["fill_gaps", "decimate", "derivative"])
def test_cancellation_in_numerical_loop(operation):
    options = ChannelOperation(operation, line="line", domain="distance", axis="d")
    with pytest.raises(InterruptedError):
        operate_channel([0, np.nan, 2], ["A"] * 3, options, axis=[0, 1, 2], cancel=lambda: True)


@pytest.fixture
def survey(tmp_path):
    source = tmp_path / "source.parquet"
    pq.write_table(pa.table({"line": ["A"] * 5 + ["B"] * 3, "signal": [None, 2., None, 6., None, 100., 102., 104.], "d": [0., 1., 2., 3., 4., 0., 1., 2.], "time": [0., 2., 4., 6., 8., 0., 2., 4.], "flag": [1, 1, 0, 1, 1, 0, 0, 0]}), source)
    store = SurveyStore(tmp_path / "store", create=True)
    db = store.import_file(source)
    store.rename_channel(db, "signal", "signal", "nT")
    return store, db, source


@pytest.mark.parametrize("operation,domain,axis,unit", [("fill_gaps", "samples", "", "nT"), ("decimate", "distance", "d", "nT"), ("derivative", "distance", "d", "nT/m"), ("derivative", "time", "time", "nT/s")])
def test_publication_units_exact_provenance_and_immutable_sources(survey, operation, domain, axis, unit):
    store, db, source = survey
    before = {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in [source, *store.root.rglob("*.parquet")]}
    result = publish_channel_operation(store, db, "signal", "output", ChannelOperation(operation, "line", domain, axis))
    assert result["rows"] == 8
    c = next(c for c in store.channels(db) if c["name"] == "output")
    assert c["unit"] == unit and c["number"] == 1
    recipe = json.loads(c["provenance"])
    assert recipe["operation"] == operation
    assert set(recipe["inputs"]) == {"signal", "line"} | ({axis} if axis else set())
    assert all(hashlib.sha256(p.read_bytes()).hexdigest() == h for p, h in before.items())
    with pytest.raises(ValueError, match="new output"):
        publish_channel_operation(store, db, "signal", "output", ChannelOperation(line="line"))


def test_cancelled_publication_and_stale_versions_leave_no_output(survey):
    store, db, _ = survey
    with pytest.raises(InterruptedError):
        publish_channel_operation(store, db, "signal", "cancelled", ChannelOperation(line="line"), cancel=lambda: True)
    inputs = {c["name"]: c["version_id"] for c in store.channels(db) if c["name"] in ("signal", "line")}
    inputs["signal"] = "stale"
    with pytest.raises(ValueError):
        publish_channel_operation(store, db, "signal", "stale", ChannelOperation(line="line"), expected_versions=inputs)
    assert not {"cancelled", "stale"}.intersection(c["name"] for c in store.channels(db))
    with pytest.raises(ValueError, match="budget"):
        publish_channel_operation(store, db, "signal", "large", ChannelOperation(line="line"), max_rows=1)


def test_cancellation_after_computation_before_publication(survey):
    store, db, _ = survey
    before = set(store.root.rglob("*.parquet"))
    stopped = False

    def progress(_):
        nonlocal stopped
        stopped = True

    with pytest.raises(InterruptedError):
        publish_channel_operation(store, db, "signal", "cancelled", ChannelOperation(line="line"), cancel=lambda: stopped, progress=progress)
    assert set(store.root.rglob("*.parquet")) == before
    assert "cancelled" not in [c["name"] for c in store.channels(db)]


def test_histogram_counts_all_active_line_and_filter_values(survey):
    store, db, _ = survey
    result = channel_histogram(store, db, "signal", filters={"line": ["A"], "flag": [1]}, bins=4)
    assert result["rows"] == 4 and result["valid_rows"] == 2 and result["excluded_rows"] == 2
    assert result["counts"].tolist() == [1, 0, 0, 1]
    assert result["edges"][[0, -1]].tolist() == [2, 6]
    assert set(result["inputs"]) == {"signal", "line", "flag"}
    empty = channel_histogram(store, db, "signal", filters={"line": ["missing"]})
    assert empty["valid_rows"] == 0 and empty["counts"].sum() == 0
