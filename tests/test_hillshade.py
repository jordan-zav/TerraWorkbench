"""Numerical checks for quick hillshade and the legacy terrain product."""

import numpy as np

from terraworkbench_core.terrain_analysis import (
    automatic_hillshade_z, hillshade_arrays, relief_arrays,
)


def test_automatic_factor_normalizes_amplitude():
    y, x = np.indices((28, 32))
    values = np.sin(x / 4) + np.cos(y / 9) + x / 8
    values[5:8, 9:11] = np.nan
    transform = (25, 0, 0, -30)
    first, first_factor = next(hillshade_arrays(values, transform, (315,)))
    scaled, scaled_factor = next(hillshade_arrays(values * 1000, transform, (315,)))
    np.testing.assert_allclose(first_factor, scaled_factor * 1000, rtol=1e-12)
    np.testing.assert_allclose(first_factor, automatic_hillshade_z(values, transform))
    np.testing.assert_allclose(first, scaled, atol=1e-12, equal_nan=True)
    np.testing.assert_array_equal(np.isnan(values), np.isnan(first))
    assert automatic_hillshade_z(np.zeros_like(values), transform) == 1.0


def test_existing_relief_uses_fixed_lighting_and_masks_edges():
    y, x = np.indices((25, 28))
    values = 0.2 * 10 * x + 0.3 * 10 * y
    values[12, 14] = np.nan
    arrays, _ = relief_arrays(values, 10, (20,), 10, 40)
    shade = arrays["terrain_hillshade"]
    expected = (0.2 / 2 + 0.3 / 2 + np.sqrt(0.5)) / np.sqrt(1 + 0.2**2 + 0.3**2)
    np.testing.assert_allclose(shade[np.isfinite(shade)], expected)
    assert np.isnan(shade[[0, -1], :]).all()
    assert np.isnan(shade[:, [0, -1]]).all()
    assert np.isnan(shade[11:14, 13:16]).all()


def test_affine_transform_preserves_lighting_on_a_rotated_plane():
    transform = (20, 10, 5, -30)
    row, col = np.indices((9, 11))
    east = transform[0] * col + transform[1] * row
    north = transform[2] * col + transform[3] * row
    values = east * 0.2 - north * 0.3
    shading, _ = next(hillshade_arrays(values, transform, (315,), z_factor=1))
    expected = (0.2 / 2 + 0.3 / 2 + np.sqrt(0.5)) / np.sqrt(1 + 0.2**2 + 0.3**2)
    np.testing.assert_allclose(shading, expected)
