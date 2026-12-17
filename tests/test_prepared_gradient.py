import numpy as np
import pytest

from terraworkbench_core.prepared_gradient import prepared_gradient
from terraworkbench_core.spectral import finish_fft_grid, prepare_fft_grid


def test_reflect_fft_preserves_lattice_and_masks_input():
    x = np.arange(16.)
    y = np.arange(12.)
    z = np.broadcast_to(np.cos(2 * np.pi * x / 8), (len(y), len(x))).copy()
    tilt = prepared_gradient(z, x, y, product="tilt", horizontal_method=1,
                             detrend_order=-1, padding_percent=0, positive_down=True)
    np.testing.assert_allclose(tilt[:, 1], 45., atol=1e-10)
    z[4, 6] = np.nan
    masked = prepared_gradient(z, x, y, product="tilt", horizontal_method=1, edge_distance=1.)
    assert masked.shape == z.shape
    assert np.isnan(masked[4, 6]) and np.isnan(masked[4, 7]) and np.isnan(masked[0]).all()
    assert np.isfinite(masked[5, 7])


@pytest.mark.parametrize("product,method", [("tilt", 2), ("amplitude", 0)])
def test_nearest_extension_matches_independent_raster_preparation(product, method):
    pytest.importorskip("harmonica")
    from scipy.ndimage import distance_transform_edt
    from xarray import DataArray

    from terraworkbench_core.harmonica_filters import harmonica_tilt

    x, y = np.arange(19.) * 125, np.arange(15.) * 125
    z = 30 * np.cos(x[None, :] / 150) + y[:, None] * .001
    z[:4, :4] = np.nan
    got = prepared_gradient(z, x, y, product=product, horizontal_method=method,
                            padding_percent=75, transition_distance=6000, positive_down=True)
    raster = z[::-1]
    residual, residual_state = prepare_fft_grid(raster, 1, 0, 0)
    residual[residual_state["missing"]] = np.nan
    _, crop = prepare_fft_grid(raster, -1, 75, 0)
    r, c = crop["padding_cells"]
    padded = np.pad(residual, ((r, r), (c, c)))
    valid = np.pad(np.isfinite(residual), ((r, r), (c, c)))
    d, indices = distance_transform_edt(~valid, sampling=(125, 125), return_indices=True)
    prepared = padded[tuple(indices)] * np.cos(np.minimum(d / 6000, 1) * np.pi / 2)**2
    data = DataArray(prepared.astype("float32")[::-1].astype(float),
                     coords=dict(northing=np.arange(-r, len(y)+r) * 125,
                                 easting=np.arange(-c, len(x)+c) * 125),
                     dims=("northing", "easting"))
    old = harmonica_tilt(data, product=product, horizontal_method=method, positive_down=True)
    expected = finish_fft_grid(old.values[::-1], crop, False)[::-1]
    np.testing.assert_array_equal(got, expected)
