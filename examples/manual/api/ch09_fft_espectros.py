import numpy as np
from terraworkbench_core import api

from _common import main, operation, raster


def run(output):
    """Check upward continuation and Fourier power on the same complete level grid."""
    field, _, _ = raster("magnetic_anomaly")
    assert np.isfinite(field).all()
    psd = operation("spectra.grid_psd", values=field, spacing=(100, 100),
                    detrend="mean", window="none")
    # Use the example raster's lattice for a periodic control with two known modes.
    phase = 2*np.pi*np.arange(field.shape[1])/field.shape[1]
    modes = np.stack((np.sin(3*phase), 2*np.cos(9*phase)))
    periodic = np.tile(modes.sum(axis=0), (field.shape[0], 1))
    filtered, _ = api.apply_proposals(periodic, 100, [
        {"name": "continued", "steps": [{"filter": "UC", "height_metres": 200}]}
    ], padding=0)
    continued = filtered["continued"]
    attenuation = np.exp(-2*np.pi*np.array([3, 9])*200/(100*field.shape[1]))
    expected = np.tile(attenuation @ modes, (field.shape[0], 1))
    np.testing.assert_allclose(continued, expected, atol=1e-12)
    np.savez(output / "continued.npz", input=periodic, continued=continued)
    return {"attenuation": attenuation.tolist(),
            "max_error_nt": float(np.max(np.abs(continued-expected))),
            "spectrum_keys": sorted(psd), "height_m": 200}


if __name__ == "__main__":
    main(run)
