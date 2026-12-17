"""Optional low-amplitude diagnostic for the Tilt angle."""

import numpy as np


def tilt_noise_advice(tga, cell_size, *, noise_scale=None, crossover_rms=None):
    """Return a separate 0/1 grid with NaN outside TGA support, and its provenance.

    A declared gradient scale takes precedence. For rectangular cells pass the
    smaller dimension in metres when using the orientative RMS proposal.
    """
    tga = np.asarray(tga, float)
    scale, source = noise_scale, "user"
    if scale is None and crossover_rms is not None:
        if not np.isfinite(cell_size) or cell_size <= 0:
            raise ValueError("The crossover-based noise scale requires a positive cell size.")
        scale, source = float(crossover_rms) / cell_size, "orientative_crossover_rms_divided_by_cell"
    if scale is None:
        return None, dict(missing=["noise_scale_or_crossover_rms"])
    if not np.isfinite(scale) or scale < 0:
        raise ValueError("Noise scale must be finite and non-negative.")
    valid = np.isfinite(tga)
    flagged = valid & (tga <= scale)
    return np.where(valid, flagged.astype(float), np.nan), dict(
        scale=float(scale), source=source, cells=int(valid.sum()), flagged=int(flagged.sum()),
        missing=[] if valid.any() else ["finite_tga"],
    )
