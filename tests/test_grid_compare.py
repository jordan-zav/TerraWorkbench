import numpy as np
import pytest

from terraworkbench_core.grid_compare import compare_grids


def grid(axis, values, **metadata):
    return dict(x_axis=axis, y_axis=axis, values=values,
                **{"unit": "nT", "crs": "EPSG:32609", **metadata})


def test_compare_shifted_lattices_with_constant_bias_and_gap():
    x = np.arange(5.)
    ax = np.arange(.5, 5.)
    a = 2 * x[None, :] + x[:, None] + 4
    a[0, 0] = np.nan
    b = 2 * ax[None, :] + ax[:, None]
    result = compare_grids(
        grid(x, a), grid(ax, b), ax, ax, crs="EPSG:32609", threshold=3,
        sectors={"sw": [(0, 0), (2, 0), (2, 2), (0, 2)]},
    )
    assert result["total"]["available"] == 25
    assert result["total"]["used"] == 15
    assert result["total"]["bias"] == pytest.approx(4.)
    assert result["total"]["deviation"] == pytest.approx(0.)
    assert result["total"]["above_threshold"] == 15
    assert result["sectors"]["sw"]["used"] == 3
    assert np.isnan(result["disagreement"][0, 0])
    assert result["disagreement"][1, 1] == 1


def test_native_grid_retains_adjacent_valid_cells_and_uses_line_threshold():
    x = np.arange(3.)
    a = np.ones((3, 3))
    a[0, 0] = np.nan
    b = np.zeros((3, 3))
    report = dict(unit="nT", crs="EPSG:32609", results=dict(idw=dict(field=dict(rms=1.5))))
    result = compare_grids(grid(x, a), grid(x, b), x, x,
                           crs="EPSG:32609", line_check=report, method="idw")
    assert result["total"]["used"] == 8
    assert result["total"]["above_threshold"] == 0


@pytest.mark.parametrize("metadata", [{"unit": "mGal"}, {"crs": "EPSG:32610"}])
def test_incompatible_metadata(metadata):
    x = np.arange(3.)
    a = np.ones((3, 3))
    with pytest.raises(ValueError):
        compare_grids(grid(x, a), grid(x, a, **metadata), x, x, crs="EPSG:32609", threshold=0)
