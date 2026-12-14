import numpy as np
from _common import DATA, main, sha256, stats

HYDRAULIC = DATA / "nrcan/Hydraulic/BC_2004_G_Hydraulic_dem.GRD"


def run(output):
    """Read the Hydraulic GRD with Harmonica and verify a durable GeoTIFF round trip."""
    import harmonica
    import rasterio
    from rasterio.transform import from_origin

    source = HYDRAULIC
    digest = sha256(source)
    grid = harmonica.load_oasis_montaj_grid(source)
    assert grid.shape == (43, 298)
    np.testing.assert_allclose(np.diff(grid.easting), 125.)
    np.testing.assert_allclose(np.diff(grid.northing), 125.)
    np.testing.assert_allclose([np.nanmin(grid), np.nanmax(grid)], [541.53, 1192.90], atol=.01)
    target = output / "hydraulic_dem.tif"
    # CRS from the bundled dataset documentation; Harmonica supplies the grid axes.
    transform = from_origin(float(grid.easting[0])-62.5, float(grid.northing[-1])+62.5, 125, 125)
    with rasterio.open(target, "w", driver="GTiff", width=298, height=43, count=1,
                       dtype="float32", crs="EPSG:26910", transform=transform, nodata=-99999.) as dst:
        dst.write(np.where(np.isfinite(grid.values), grid.values, -99999.)[::-1].astype("float32"), 1)
    with rasterio.open(target) as saved:
        assert saved.crs.to_epsg() == 26910 and saved.res == (125, 125)
        np.testing.assert_allclose(saved.read(1, masked=True).filled(np.nan)[::-1], grid.values,
                                   atol=1e-4, equal_nan=True)
    assert sha256(source) == digest
    return {"output": target.name, "crs": "EPSG:26910", "shape": list(grid.shape),
            "cell_m": 125, **stats(grid.values)}


if __name__ == "__main__":
    main(run)
