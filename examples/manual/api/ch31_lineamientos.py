import numpy as np
from terraworkbench_core import api

from _common import main, raster


def run(output):
    """Extract worming lineaments from the bundled magnetic test grid."""
    field, _, _ = raster("magnetic_anomaly")
    field = field[16:-16, 16:-16]
    assert np.isfinite(field).all()
    result, provenance = api.extract_lineaments(field, pixel_size=100., method="worming",
                                                heights=(0, 200))
    assert result.lines
    assert provenance["geological_origin_inference"] is False
    return {"method": "worming", "features": len(result.lines), "engine": provenance["version"]}


if __name__ == "__main__":
    main(run)
