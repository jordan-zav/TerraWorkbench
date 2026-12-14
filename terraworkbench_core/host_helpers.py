"""Host-facing numerical contracts, independent of Qt and QGIS.

No rounding or finite-value filtering: preserve historical IEEE subtraction,
including NaN, signed zero and scalar/array behaviour at export boundaries.
"""

import numpy as np


def observed_minus_predicted(observed, predicted):
    """Residual in the observation unit; positive means underprediction."""
    return np.subtract(observed, predicted)


def lag_corrected_time(time, lag):
    """Positive lag means delayed response: shift timestamps earlier (seconds)."""
    return np.subtract(time, lag)


def compensation_comparison(before, after, removed):
    """Preserve row identity and the core-produced removed channel (same unit).

    Never reconstruct removed by subtraction: missing correction outputs must
    remain missing, and a versioned core channel is the authoritative result.
    """
    arrays = tuple(np.asarray(v, dtype=float) for v in (before, after, removed))
    if any(a.shape != arrays[0].shape for a in arrays[1:]):
        raise ValueError("Compensation channels must have identical shapes.")
    return arrays
