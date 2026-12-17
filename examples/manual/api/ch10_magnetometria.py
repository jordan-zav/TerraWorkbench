import numpy as np
from terraworkbench_core import api

from _common import main, raster, stats


def run(output):
    """Compute a grid RTP and its positive-down Tilt angle and total gradient amplitude."""
    field, _, _ = raster("magnetic_anomaly")
    steps = {
        "rtp": [{"filter": "RTP"}],
        "tilt": [{"filter": "RTP"}, {"filter": "TDR"}],
        "tga": [{"filter": "RTP"}, {"filter": "AS"}],
    }
    grids, provenance = api.apply_proposals(field, 100, [
        {"name": name, "steps": chain} for name, chain in steps.items()
    ], inclination=-20., declination=0., vertical_positive="down")
    for grid in grids.values():
        np.testing.assert_array_equal(np.isfinite(grid), np.isfinite(field))
    assert np.nanmax(np.abs(grids["tilt"])) <= 90.
    assert np.nanmin(grids["tga"]) >= 0.
    np.savez(output / "magnetic_products.npz", **grids)
    return {"rtp_nt": stats(grids["rtp"]), "tilt_degrees": stats(grids["tilt"]),
            "tga_nt_per_m": stats(grids["tga"]), "recipe": provenance}


if __name__ == "__main__":
    main(run)
