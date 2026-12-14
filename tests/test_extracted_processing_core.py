"""Standalone contracts for kernels used by the Processing adapters."""
import numpy as np
import pytest

from terraworkbench_core.equivalent_sources import continue_regular_grid
from terraworkbench_core.gridding_methods import DistanceGridder
from terraworkbench_core.harmonica_filters import gradient_product, harmonica_grid_filter
from terraworkbench_core.isostasy import interpolate_airy_residual
from terraworkbench_core.line_processing import crossover_sample, cumulative_line_distance
from terraworkbench_core.preprocessing import (
    drape_quality, line_spacing_from_points, repeat_line_quality,
)
from terraworkbench_core.radiometry import correct_survey_record
from terraworkbench_core.spectral import (
    complement_transfer, derivative_transfer, pseudogravity_transfer,
)


def test_repeat_line_offsets():
    points, lines = repeat_line_quality({
        "group": {"a": [(1, 0., 0., 10.), (2, 10., 0., 20.)],
                  "b": [(3, 0., 1., 12.), (4, 10., 1., 22.)]}
    }, maximum_distance=2., apply_correction=True)
    assert points[3] == ("a", 1., 2., -2., 10., True)
    assert lines[-1] == ("group", "b", "a", 2, 2., 0., 0.)


def test_line_direction_and_spacing():
    names, centers, angles, counts, quality, ratios = line_spacing_from_points({
        "a": [[0., 0., 0., 0.], [0., 10., 0., 10.]],
        "b": [[10., 0., 10., 0.], [10., 10., 10., 10.]],
    }, 10., 0.25)
    assert names == ["a", "b"] and counts == [2, 2]
    np.testing.assert_array_equal(centers, [[0., 5.], [10., 5.]])
    np.testing.assert_array_equal(angles, [0., 0.])
    np.testing.assert_array_equal(ratios, quality["spacing"] / 10.)


def test_drape_threshold_bits_and_summary():
    points, summary = drape_quality({
        1: (123., 100.), 2: (90., 100.), 3: (None, None),
    }, target=20., tolerance=4., minimum=1., maximum=50.)
    assert points[1] == (100., 23., 3., 0, True)
    assert points[2][3] == 6 and points[3][3] == 1
    assert summary[:6] == [3, 2, 2, 6.5, -10., 23.]


def test_airy_interpolation_and_mask():
    result = interpolate_airy_residual(
        np.array([[10., 10.]]), np.array([[False, True]]),
        np.array([[0.5, 5.]]), np.array([[0.5, 5.]]), [0., 1.], [0., 1.],
        np.array([[0., 2.], [2., 4.]]),
    )
    np.testing.assert_array_equal(result, [[8., np.nan]])


def test_distance_gridding_support_and_exact_hit():
    gridder = DistanceGridder([[0., 0.], [2., 0.]], [2., 4.])
    queries = [[0., 0.], [1., 0.], [20., 0.]]
    np.testing.assert_array_equal(gridder.evaluate(queries, 2, 3., 2., -99.), [2., 3., -99.])
    np.testing.assert_array_equal(gridder.evaluate(queries[::2], 1, 3., 2., -99.), [2., -99.])


def test_spectral_sign_and_dc():
    k = np.array([0., 1., 2.])
    np.testing.assert_array_equal(derivative_transfer(k, 1), [0j, 1j, 2j])
    np.testing.assert_array_equal(derivative_transfer(k, 1, upward=True), -k)
    np.testing.assert_array_equal(complement_transfer(k / 2), [1., 0.5, 0.])
    np.testing.assert_array_equal(pseudogravity_transfer(k, 2.), [0., 2., 1.])


def test_magnetic_and_gravity_gradient_products():
    dx = np.array([0., 3.])
    dy = np.array([0., 4.])
    dz = np.array([0., 12.])
    np.testing.assert_array_equal(gradient_product(dx, dy, "amplitude", dz=dz), [0., 13.])
    np.testing.assert_array_equal(gradient_product(dx, dy, "directional", azimuth=0.), dy)
    assert gradient_product(dx, dy, "theta", dz=dz)[0] == 0.


def test_harmonica_filter_from_arrays():
    pytest.importorskip("harmonica")
    axis = np.arange(4.)
    values = np.broadcast_to(axis, (4, 4))
    derivative = harmonica_grid_filter(values, axis, axis, "derivative_easting", order=1)
    np.testing.assert_array_equal(derivative, np.ones((4, 4)))


def test_equivalent_sources_holdout():
    pytest.importorskip("harmonica")
    axis = np.arange(4.)
    result, stats = continue_regular_grid(
        np.arange(16.).reshape(4, 4), axis, axis, target_height=1., depth=2.,
        damping=0.1, block_size=0., holdout_percent=25., limit=16, matrix_limit=256,
    )
    assert result.shape == (4, 4) and np.isfinite(result).all()
    assert stats[0] == 4 and np.isfinite(stats[1:]).all()


def test_crossover_interpolation_and_positions():
    line = {"distance": cumulative_line_distance([2., 2.]), "values": [0., 2., 4.], "length": 4.}
    assert crossover_sample(1., 3., line, line) == (-2., 1., 3., -0.5, 0.5)


def test_radiometry_uses_total_for_dead_time():
    values, valid = correct_survey_record(
        [2., 4., 6.], 10., 0.05, [0., 0., 0.], np.eye(3),
        None, 100., [0., 0., 0.], [1., 2., 3.],
    )
    assert valid
    np.testing.assert_array_equal(values[:6], [4., 8., 12., 4., 4., 4.])
