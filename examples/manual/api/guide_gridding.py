import numpy as np
from terraworkbench_core import api
from _common import POINTS, main, stats


def run(output):
    """Compare IDW, minimum curvature and bidirectional interpolation on a common lattice."""
    points = np.genfromtxt(POINTS, delimiter=",", names=True, dtype=None, encoding="utf-8")
    xy = np.column_stack((points["easting"], points["northing"]))
    field = points["magnetic_nt"]
    cell = 100.
    x, y = (np.arange(axis.min(), axis.max() + cell, cell) for axis in xy.T)
    xx, yy = np.meshgrid(x, y)
    idw = api.DistanceGridder(xy, field).evaluate(np.column_stack((xx.ravel(), yy.ravel())),
                                                8, 450., 2., np.nan).reshape(xx.shape)
    curvature = api.MinimumCurvatureGridder(xy, field, cell, blanking_distance=450.)
    minimum = curvature.grid(x, y)
    bidirectional = api.BidirectionalGridder(xy, field, points["line_id"],
                                             blanking_distance=450., max_line_gap=500.,
                                             max_sample_gap=200.).grid(x, y)
    for grid in (idw, minimum, bidirectional):
        assert grid.shape == xx.shape and np.isfinite(grid).any()
    ix = np.rint((xy[:, 0]-x[0])/cell).astype(int)
    iy = np.rint((xy[:, 1]-y[0])/cell).astype(int)
    np.testing.assert_allclose(idw[iy, ix], field, atol=1e-5)
    import rasterio
    from rasterio.transform import from_origin

    destination = output / "magnetic_nt_idw.tif"
    with rasterio.open(destination, "w", driver="GTiff", width=len(x), height=len(y), count=1,
                       dtype="float32", crs="EPSG:32718", nodata=np.nan,
                       transform=from_origin(x[0]-cell/2, y[-1]+cell/2, cell, cell)) as dst:
        dst.write(idw[::-1], 1)
        dst.set_band_unit(1, "nT")
    np.savez(output / "alternatives.npz", x=x, y=y, minimum_curvature=minimum,
             bidirectional=bidirectional)
    return {"input": "magnetic_nt", "unit": "nT", "crs": "EPSG:32718", "cell_m": cell,
            "idw_radius_m": 450, "output": destination.name, "idw": stats(idw),
            "minimum_curvature": stats(minimum), "bidirectional": stats(bidirectional)}


if __name__ == "__main__":
    main(run)
