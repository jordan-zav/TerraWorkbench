"""Compare the proposed microleveling correction with measured scales."""

import numpy as np


def microlevel_advice(correction, field, crossover_rms=None):
    """Compare correction RMS with crossover RMS and the field's P95−P05 span."""
    correction, field = (np.asarray(a, float) for a in (correction, field))
    correction, field = (a[np.isfinite(a)] for a in (correction, field))
    rms = float(np.sqrt(np.mean(correction**2))) if correction.size else None
    amplitude = float(np.diff(np.percentile(field, [5, 95]))[0]) if field.size else None
    cross = float(crossover_rms) if crossover_rms is not None and np.isfinite(crossover_rms) else None
    scales = dict(correction_rms=rms, crossover_rms=cross if cross is not None and cross >= 0 else None,
                  field_amplitude=amplitude)
    missing = [name for name, number in scales.items() if number is None]
    return dict(**scales, missing=missing,
                negligible=not missing and rms <= .10 * cross and rms <= .01 * amplitude,
                source="Orientative: correction RMS ≤ 10% of crossover RMS and ≤ 1% of field P95–P05",
                automatic_cap_surveys=2)
