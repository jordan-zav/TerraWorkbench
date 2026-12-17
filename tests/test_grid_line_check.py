import numpy as np
import pytest

from terraworkbench_core.grid_line_check import grid_line_check


def survey():
    x, y = np.meshgrid(np.arange(7.), np.arange(8.))
    return dict(x=x.ravel(), y=y.ravel(), value=(3*y + 4).ravel(),
                line=x.astype(int).ravel())


def test_independent_line_has_known_error_and_sector():
    channels = survey()
    channels["value"][channels["line"] == 3] += 4
    result = grid_line_check(
        channels, {"cubic": dict(method="traverse_cubic", cell_size=1, blanking_distance=3,
                                 max_sample_gap=2, max_line_gap=3)},
        np.arange(7.), np.arange(8.), control_lines=[3], crs="EPSG:32609", unit="nT",
        gradient_step=1., sectors={"south": [(0, 0), (6, 0), (6, 3), (0, 3)]},
    )
    stats = result["results"]["cubic"]
    assert stats["field"]["rms"] == pytest.approx(4.)
    assert stats["field"]["bias"] == pytest.approx(-4.)
    assert stats["field"]["median_absolute"] == pytest.approx(4.)
    assert stats["field"]["worst_squared_percent"] == pytest.approx(12.5)
    assert stats["gradient"]["rms"] == pytest.approx(0.)
    assert stats["sectors"]["south"]["field"]["used"] == 4
    assert np.all(result["line"] == "3")


def test_partitions_tie_on_common_support_and_reserve_outer_lines():
    settings = dict(method="idw", cell_size=1., search_radius=2., neighbours=2)
    result = grid_line_check(
        survey(), dict(a=settings, b=settings), np.arange(7.), np.arange(8.),
        every=2, outer_lines=[0], crs="EPSG:32609", unit="nT", gradient_step=1.,
    )
    assert result["comparisons"][0]["status"] == "tie"
    assert result["outer_rows"] == 8
    assert "0" not in result["line"]
    assert result["results"]["a"]["field"]["available"] == 48
    np.testing.assert_equal(result["results"]["a"]["residual"], result["results"]["b"]["residual"])


def test_withheld_production_lines_keep_gridding_support():
    """Limits that just span the survey spacing must still cover a withheld line."""
    settings = dict(cell_size=1., blanking_distance=1., max_line_gap=1., max_sample_gap=2.)
    options = dict(crs="EPSG:32609", unit="nT", gradient_step=1.)
    result = grid_line_check(
        survey(), {name: dict(settings, method=name) for name in ("traverse_cubic", "traverse_pchip")},
        np.arange(7.), np.arange(8.), every=3, **options,
    )
    assert result["support_factor"] == 2
    for method in result["results"].values():
        # Only the two outermost lines need extrapolation.
        assert method["field"]["used"] == 40
        assert method["field"]["rms"] == pytest.approx(0., abs=1e-9)
