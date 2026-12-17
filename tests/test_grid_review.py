import numpy as np
import pytest

from terraworkbench_core.grid_review import review_grid


def test_longitudinal_and_transverse_lighting_separate_axial_stripes():
    xx, yy = np.meshgrid(np.arange(32.) * 10, np.arange(24.) * 10)
    wave = 10 * np.cos(2 * np.pi * xx / 80)
    xy = np.column_stack((xx[:, 10], yy[:, 10]))
    result = review_grid(
        wave, xx[0], yy[:, 0], crs="EPSG:32609", unit="nT", xy=xy,
        tracks=[np.arange(len(xy))], traces=True, detrend_order=-1, padding_percent=0.,
    )
    assert result["azimuth"] == pytest.approx(0.)
    assert result["across_azimuth"] == 90
    assert np.ptp(result["across"]) > 2 * np.ptp(result["along"])
    np.testing.assert_allclose(result["vertical"], wave * 2 * np.pi / 80, atol=1e-12)
    np.testing.assert_equal(result["traces"][0], xy)
    assert result["cells_used"] == wave.size


def test_relief_exaggeration_follows_the_field_gradient():
    xx, yy = np.meshgrid(np.arange(32.) * 10, np.arange(24.) * 10)
    wave = np.cos(2 * np.pi * xx / 80)
    xy = np.column_stack((xx[:, 10], yy[:, 10]))
    options = dict(crs="EPSG:32609", unit="nT", xy=xy, tracks=[np.arange(len(xy))])
    weak = review_grid(.01 * wave, xx[0], yy[:, 0], **options)
    strong = review_grid(100 * wave, xx[0], yy[:, 0], **options)
    np.testing.assert_allclose(weak["across"], strong["across"])
    assert np.ptp(weak["across"]) > .9
    assert weak["height_scale"] == pytest.approx(1e4 * strong["height_scale"])
