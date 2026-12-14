import numpy as np

from _common import main, operation, raster, stats


def run(output):
    """Check linearity and positive-down sign for the chapter's polygon profile."""
    _, x, _ = raster("gravity_anomaly")
    positions = np.column_stack((x[:9] - x[4], np.zeros(9)))
    polygons = [[[-100., -100.], [100., -100.], [100., -300.], [-100., -300.]]]
    forward = operation("gravity.polygon_forward", observation_xz_m=positions,
                        polygons_xz_m=polygons, density_kg_m3=[500.])["gravity_mgal"]
    reverse = operation("gravity.polygon_forward", observation_xz_m=positions,
                        polygons_xz_m=polygons, density_kg_m3=[-500.])["gravity_mgal"]
    np.testing.assert_allclose(forward, -np.asarray(reverse), atol=1e-12)
    assert np.argmax(forward) == 4 and np.min(forward) > 0
    np.savetxt(output / "polygon_mgal.csv", forward)
    return {"stations": len(positions), "unit": "mGal", **stats(forward)}


if __name__ == "__main__":
    main(run)
