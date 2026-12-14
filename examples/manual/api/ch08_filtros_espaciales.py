import numpy as np
from terraworkbench_core import api

from _common import main, raster, stats


def run(output):
    """Apply a spatial median and check the difference on common support."""
    field, _, _ = raster("magnetic_anomaly")
    grids, provenance = api.apply_proposals(field, 100, [
        {"name": "median", "steps": [{"filter": "MEDIAN", "window_metres": 300}]}
    ])
    result = grids["median"]
    np.testing.assert_array_equal(np.isfinite(result), np.isfinite(field))
    assert not np.allclose(result, field, equal_nan=True)
    np.savez(output / "median.npz", filtered=result, removed=field-result)
    return {"output": "median.npz", "unit": "nT", "filtered": stats(result),
            "removed": stats(field-result), "recipe": provenance}


if __name__ == "__main__":
    main(run)
