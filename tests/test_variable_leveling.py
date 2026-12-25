"""Focused checks for optional, control-validated variable leveling."""

import numpy as np
import pytest

from terraworkbench_core.survey_job_products import _level
from terraworkbench_core.variable_leveling import crossover_uncertainty, fit_variable_level


def test_variable_level_recovers_supported_error_without_extrapolation():
    positions = np.arange(0., 22001., 1500.)
    traverses = np.repeat(np.arange(12), len(positions))
    controls = 12 + np.tile(np.arange(len(positions)), 12)
    along = np.tile(positions, 12)
    sign = (-1.) ** traverses
    error = 10. * np.exp(-((along - 10500.) / 4300.) ** 2) * sign
    sigma = np.full(len(along), 2.)
    solution, record = fit_variable_level(
        traverses, controls, along, error, sigma, np.ones(len(along), dtype=bool),
        12 + len(positions),
    )
    assert record["applied"] == "variable"
    assert record["evaluated_controls"] == len(positions)
    assert record["improved_controls"] == sum(
        fold["variable"] < fold["constant"] for fold in record["folds"]
    )
    assert record["median_gain"] > record["fold_variation"]
    points = np.array([-1000., -500., 0., 10500., 21000., 21500., 22000.])
    result = solution.predict(0, points, interpolate=True) - solution.constants[0]
    np.testing.assert_allclose(result[[0, 6]], 0., atol=1.e-12)
    assert 0. < abs(result[1]) < abs(result[2])
    assert 0. < abs(result[5]) < abs(result[4])
    assert abs(10. + solution.constants[0] + result[3]) < 3.


@pytest.mark.parametrize("drift", [0., 5.])
def test_constant_data_keeps_weighted_constant(drift):
    t = np.repeat(np.arange(6), 6)
    c = 6 + np.tile(np.arange(6), 6)
    s = 1500. * (c - 6)
    before = drift * (-1.) ** t
    solution, report = fit_variable_level(
        t, c, s, before, np.full(len(s), 2.), np.ones(len(s), dtype=bool), 12,
    )
    assert report["applied"] == "weighted_constant"
    assert not solution.profiles
    np.testing.assert_allclose(solution.constants[t]-solution.constants[c], -before, atol=0.004)


def test_position_and_vertical_gap_enter_crossover_uncertainty():
    distance = [np.array([0., 100.])] * 2
    fields = [np.array([0., 300.]), np.array([0., 400.])]
    coords = [np.array([[0., 0.], [100., 0.]]), np.array([[0., 0.], [0., 100.]])]
    height = [np.array([100., 100.]), np.array([120., 120.])]
    sigma, slope, gap = crossover_uncertainty(distance, [50., 50.], coords, fields, height)
    assert slope == pytest.approx(5.)
    assert gap == 20.
    assert sigma == pytest.approx(np.sqrt(2.**2 + 15.**2 + 10.**2))


def test_connected_level_requires_common_height_binding():
    with pytest.raises(ValueError, match="height channel"):
        _level({}, {"method": "variable", "crs": "EPSG:26909"})
