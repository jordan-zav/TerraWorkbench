"""Exercise raw samples through the same numerical path as the QGIS forms."""

import numpy as np
import pytest

from terraworkbench_core.depth_samples import sample_lattice
from terraworkbench_core.source_depth import interpret_grid


def test_shuffled_lattice_euler_recovers_a_buried_dipole_with_fft():
    axis = np.arange(-2400.0, 2401.0, 20.0)
    x, y = np.meshgrid(axis + 500000.0, axis + 6000000.0)
    truth = np.array([500040.0, 5999980.0, 220.0])
    rx, ry = x - truth[0], y - truth[1]
    r2 = rx**2 + ry**2 + truth[2] ** 2
    field = (2 * truth[2] ** 2 - rx**2 - ry**2) / r2**2.5
    order = np.random.default_rng(43).permutation(x.size)
    east, north, values = sample_lattice(
        x.ravel()[order], y.ravel()[order], field.ravel()[order]
    )
    result = interpret_grid(
        "euler",
        east,
        north,
        50.0,
        values,
        structural_index=3,
        window_size=21,
        stride=10,
        depth_bounds=(100.0, 500.0),
    )
    central = [
        [row["x"], row["y"], row["depth"]]
        for row in result["solutions"]
        if 100 <= row["window_column"] <= 120 and 100 <= row["window_row"] <= 120
    ]
    assert len(central) == 9
    np.testing.assert_allclose(np.median(central, axis=0), truth, rtol=0, atol=3.0)
    assert result["rejected"]


@pytest.mark.parametrize(
    "x,y",
    [
        ([0, 0, 1, 1], [0, 0, 0, 1]),
        ([0, 1, 3, 0, 1, 3], [0, 0, 0, 1, 1, 1]),
        ([0, 0, 1], [0, 1, 0]),
    ],
)
def test_invalid_point_lattice(x, y):
    with pytest.raises(ValueError):
        sample_lattice(x, y, np.ones(len(x)))


def test_scattered_idw_preserves_exact_samples_and_leaves_unsupported_cells():
    from terraworkbench_core.depth_samples import interpolate_depth_samples

    x, y, result = interpolate_depth_samples(
        [0, 4, 0, 0], [0, 0, 4, 0], [1, 2, 3, 5], 1, 1.5
    )
    np.testing.assert_array_equal(x, np.arange(5))
    np.testing.assert_array_equal(y, np.arange(5))
    assert result[0, 0] == 3 and result[0, -1] == 2 and result[-1, 0] == 3
    assert np.isnan(result[-1, -1])
    with pytest.raises(ValueError, match="one million"):
        interpolate_depth_samples(x, y[::-1], np.ones(x.size), 0.001, 2)
