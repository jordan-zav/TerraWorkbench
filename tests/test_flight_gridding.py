import numpy as np
import pytest

from terraworkbench_core.gridding_methods import (
    BidirectionalGridder,
    MinimumCurvatureGridder,
    suggest_flight_cell_size,
)


@pytest.mark.parametrize("angle", [0, 31])
@pytest.mark.parametrize("method", ["linear", "pchip"])
def test_flight_frame_serpentine_and_planar_trend(angle, method):
    u, v = np.meshgrid(np.arange(0., 101.), np.arange(0., 101., 10.))
    u[1::2] = u[1::2, ::-1]
    a = np.deg2rad(angle)
    xy = np.column_stack((u.ravel(), v.ravel())) @ [[np.cos(a), np.sin(a)], [-np.sin(a), np.cos(a)]]
    z = 2*xy[:, 0] - 3*xy[:, 1] + 10
    line_ids = np.repeat(np.arange(len(v)), u.shape[1])
    assert suggest_flight_cell_size(xy, line_ids, 5) == pytest.approx(2)
    gridder = BidirectionalGridder(xy, z, line_ids, cross_method=method, trend=True)
    x = y = np.arange(-50., 141., 2.)
    grid = gridder.grid(x, y)
    valid = np.isfinite(grid)
    assert valid.sum() > 2000
    np.testing.assert_allclose(grid[valid], (2*x[None, :]-3*y[:, None]+10)[valid], atol=1e-10)


def test_flight_gaps_polygon_hole_and_dummy():
    from shapely.geometry import Polygon

    u, v = np.meshgrid(np.arange(21.), [0., 4., 12., 16.])
    xy = np.column_stack((u.ravel(), v.ravel()))
    z = u.ravel()+v.ravel()
    z[(xy[:, 0] >= 8) & (xy[:, 0] <= 12)] = np.nan
    labels = np.repeat(np.arange(4), 21)
    boundary = Polygon([(0, 0), (20, 0), (20, 16), (0, 16)],
                       holes=[[(2, 1), (5, 1), (5, 4), (2, 4)]])
    grid = BidirectionalGridder(xy, z, labels, max_sample_gap=2, max_line_gap=5,
                                blanking_distance=2).grid(np.arange(21.), np.arange(17.), boundary=boundary)
    assert np.isnan(grid[6:11]).all()
    assert np.isnan(grid[:, 8:13]).all()
    assert np.isnan(grid[2, 3])
    assert grid[2, 1] == pytest.approx(3)
    assert grid[0, 0] == pytest.approx(0)


def test_curvature_direct_observations_and_exact_distance():
    xy = np.array([[0., 0.], [0., 4.], [4., 0.], [4., 4.]])
    z = 2*xy[:, 0]-xy[:, 1]
    gridder = MinimumCurvatureGridder(xy, z, 1, average_cells=False, blanking_distance=1., tension=0.3)
    axis = np.arange(5.)
    grid = gridder.grid(axis, axis)
    assert grid[0, 1] == pytest.approx(2)
    assert np.isnan(grid[1, 1])
    assert gridder.metadata["converged"]


def test_large_extent_reports_actionable_minimum_curvature_cell_size():
    from terraworkbench_core.gridding_methods import minimum_curvature_cell_size

    span = 50_000.
    x = np.arange(0., span+25., 25.)
    xy = np.array([[0., 0.], [span, 0.], [0., span], [span, span]])
    z = xy[:, 0]+xy[:, 1]
    solver = MinimumCurvatureGridder(xy, z, 25., average_cells=False)
    with pytest.raises(ValueError, match=r"4,020,025 working nodes.*at least 71[.]5"):
        solver.grid(x, x)
    step = minimum_curvature_cell_size(span, span)
    assert step == pytest.approx(71.5)
    assert (np.ceil(span/step)+7)**2 <= 500_000


def test_natural_cubic_fine_grid_joins_segments_and_limits_support():
    x, y = np.meshgrid(np.arange(41.), np.array([0., 10., 20., 30., 60., 70., 80.]))
    labels = np.repeat(np.arange(len(y))[:, None], x.shape[1], axis=1)
    labels[1, 20:] = 100
    values = np.sin(x / 8 + y / 20)
    values[:, 28:34] = np.nan
    xy = np.column_stack((x.ravel(), y.ravel()))
    solver = BidirectionalGridder(xy, values.ravel(), labels.ravel(), cross_method="cubic",
                                 max_sample_gap=2, max_line_gap=15)
    assert solver.working_factor == 4
    surface = solver.grid(np.arange(0., 42., 2.), np.arange(0., 82., 2.))
    assert np.isfinite(surface[5, 10])
    np.testing.assert_allclose(surface[5, 10], values[1, 20], atol=.005)
    assert np.isnan(surface[16:30]).all()
    assert np.isnan(surface[:, 14:17]).all()
    with pytest.raises(InterruptedError):
        solver.grid(np.arange(0., 42., 2.), np.arange(0., 82., 2.), canceled=lambda: True)


def test_cubic_accepts_measured_transverse_gradient():
    x, y = np.meshgrid(np.arange(101.), np.arange(0., 101., 10.))
    xy = np.column_stack((x.ravel(), y.ravel()))
    z = np.sin(y.ravel()/20 + x.ravel()/40)
    slope = np.cos(y.ravel()/20 + x.ravel()/40)/20
    solver = BidirectionalGridder(xy, z, np.repeat(np.arange(len(y)), x.shape[1]),
                                 cross_method="cubic", transverse_gradient=slope)
    surface = solver.grid(np.arange(0., 101., 2.), np.arange(0., 101., 2.))
    assert np.isfinite(surface[25, 25])
    assert solver.transverse_gradient_sign in (-1, 1)
