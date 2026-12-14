import numpy as np

from _common import POINTS, main, operation


def run(output):
    """Round-trip the first and last bundled positions without changing height."""
    points = np.loadtxt(POINTS, delimiter=",", skiprows=1, usecols=(0, 1, 5))[[0, -1]]
    x, y, height = points.T
    geographic = operation("potential.reproject_xy", x=x, y=y, source_crs="EPSG:32718",
                           target_crs="EPSG:4326")
    lon, lat = geographic["x"], geographic["y"]
    back = operation("potential.reproject_xy", x=lon, y=lat, source_crs="EPSG:4326",
                     target_crs="EPSG:32718")
    np.testing.assert_allclose(np.column_stack((back["x"], back["y"])), points[:, :2],
                               atol=1e-6, rtol=0)
    return {"longitude_deg": lon.tolist(), "latitude_deg": lat.tolist(), "height_m": height.tolist()}


if __name__ == "__main__":
    main(run)
