import numpy as np

from _common import main, operation, raster, stats


def run(output):
    """Compute the finite-terrain correction on a window of the bundled DEM."""
    dem, x, y = raster("dem")
    window = slice(44, 52)
    result = operation("gravity.terrain_prisms", easting=x[window], northing=y[window],
                       elevation_m=dem[window, window], density_crust=2670.,
                       density_water=1030., clearance_m=50.)["terrain_mgal"]
    assert result.shape == (8, 8) and np.isfinite(result).all()
    np.save(output / "terrain_mgal.npy", result)
    return {"unit": "mGal", "clearance_m": 50, **stats(result)}


if __name__ == "__main__":
    main(run)
