import numpy as np

from _common import main, operation, raster, stats


def run(output):
    """Check alignment and common support before interpreting colocated products."""
    magnetic, x, y = raster("magnetic_anomaly")
    gravity, gx, gy = raster("gravity_anomaly")
    np.testing.assert_array_equal(x, gx)
    np.testing.assert_array_equal(y, gy)
    common = np.isfinite(magnetic) & np.isfinite(gravity)
    attributes = operation("structural.phase", values=magnetic, spacing=(100., 100.),
                           wavelengths_m=[400., 800.], sigma_on_f=.55, noise_threshold=0.)
    np.save(output / "common_support.npy", common)
    return {"common_cells": int(common.sum()), "magnetic_nt": stats(magnetic[common]),
            "gravity_mgal": stats(gravity[common]), "registered_attribute_keys": sorted(attributes)}


if __name__ == "__main__":
    main(run)
