"""Survey-relative review of crossover uncertainty measurements."""

import numpy as np


def add_crossover_advice(details, measurements):
    """Annotate existing rows using the upper Tukey fence, an orientative rule."""
    if measurements:
        metrics = np.asarray(measurements, float)[:, -3:]
    else:
        metrics = np.full((len(details["misties"]), 3), np.nan)
    limits = {}
    for name, values in zip(("sigma", "gradient", "height_difference"), metrics.T):
        finite = values[np.isfinite(values)]
        limit = None
        if len(finite) >= 8:
            q1, q3 = np.quantile(finite, [.25, .75])
            limit = float(q3 + 1.5 * (q3-q1))
        limits[name] = limit
        for row, value in zip(details["misties"], values):
            row[name] = float(value) if np.isfinite(value) else None
            row.setdefault("review_reasons", [])
            if row[name] is not None and limit is not None and value > limit:
                row["review_reasons"].append(name)
    details["crossover_advice"] = dict(
        upper_fences=limits, minimum_crossovers=8,
        source="Orientative: Q3 + 1.5 IQR of this survey; crossover_uncertainty model",
        missing=[name for name, limit in limits.items() if limit is None],
    )
