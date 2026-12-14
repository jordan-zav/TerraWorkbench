"""Exact export-boundary regression contracts, including NaN and signed zero."""

import csv
import io

import numpy as np
import pytest

from terraworkbench_core.host_helpers import observed_minus_predicted, lag_corrected_time, compensation_comparison


def test_subtractions_and_csv_are_bit_exact():
    rng = np.random.default_rng(120)
    a = np.r_[rng.normal(size=500), np.nan, -0., 0., np.inf]
    b = np.r_[rng.normal(size=500), 2., 0., -0., 1.]
    for helper in (observed_minus_predicted, lag_corrected_time):
        old, new = a - b, helper(a, b)
        assert old.tobytes() == new.tobytes()
        for left, right in zip(a, b):
            assert np.float64(left-right).tobytes() == np.float64(helper(left, right)).tobytes()
        def serialized(values):
            stream = io.StringIO()
            csv.writer(stream).writerows(zip(a, b, values))
            return stream.getvalue()
        assert serialized(old) == serialized(new)


def test_positive_lag_earlier_across_midnight_and_nonfinite():
    values = np.array([0., 86400., np.nan])
    np.testing.assert_equal(lag_corrected_time(values, 2.), [-2., 86398., np.nan])


def test_removed_is_authoritative_and_rows_preserved():
    before, after, removed = compensation_comparison([9., 8., np.nan], [7., np.nan, 1.], [2.0000000001, np.nan, -4.])
    assert removed[0] == 2.0000000001
    assert np.isnan(after[1]) and np.isnan(removed[1])
    assert removed[2] == -4.
    with pytest.raises(ValueError, match="identical shapes"):
        compensation_comparison(before, after[:1], removed)
