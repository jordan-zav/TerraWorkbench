import numpy as np
from _common import SYNTHETIC, main, raster, stats


def run(output):
    """Review bundled K, eU and eTh concentration products and their common support."""
    import json

    manifest = json.loads((SYNTHETIC / "manifest.json").read_text())
    channels = {"potassium": "% K", "equivalent_uranium": "ppm eU",
                "equivalent_thorium": "ppm eTh"}
    result = {}
    for channel, unit in channels.items():
        assert manifest["files"][f"synthetic_{channel}.tif"]["units"] == unit
        field, _, _ = raster(channel)
        assert np.isfinite(field).all() and np.min(field) >= 0
        result[channel] = {"unit": unit, **stats(field)}
    return result


if __name__ == "__main__":
    main(run)
