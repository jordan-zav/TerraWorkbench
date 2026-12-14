import numpy as np
from terraworkbench_core import api
from _common import main, stats


def run(output):
    """Grid the bundled traverse lines and inspect directional microleveling."""
    import guide_gridding

    summary = guide_gridding.run(output)
    import rasterio

    with rasterio.open(output / summary["output"]) as source:
        grid = source.read(1)[::-1]
    assert np.isfinite(grid).all()
    corrected, removed = api.microlevel_grid(grid, 100., 100., 90., 500., 2500.)
    np.testing.assert_allclose(corrected+removed, grid, atol=1e-9)
    np.savez(output / "microlevel.npz", corrected=corrected, removed=removed)
    return {**summary, "removed_nt": stats(removed)}


if __name__ == "__main__":
    main(run)
