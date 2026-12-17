"""Detect base-station relocations from sustained changes of the base level.

Moving a base magnetometer shifts its record by the local field difference. One
shared reference would carry that shift into every survey line flown afterwards.
"""

import numpy as np

MINIMUM_SHIFT_NT = 100.
MINIMUM_SAMPLES = 30


def base_station_levels(values, *, groups=None, minimum_nt=MINIMUM_SHIFT_NT,
                        minimum_samples=MINIMUM_SAMPLES):
    """Return the base variation, a level index per row and the level report.

    Rows must follow acquisition order within each group. Levels closer than
    minimum_nt form one station, so a return to the first site keeps its
    reference. Each level uses the median of its own rows as reference. Records
    shorter than minimum_samples join the nearest level and never create one.
    """
    values = np.asarray(values, float)
    if values.ndim != 1:
        raise ValueError("Base observations must be one column.")
    if not np.isfinite(minimum_nt) or minimum_nt <= 0 or minimum_samples < 1:
        raise ValueError("Base level limits must be positive and finite.")
    level, variation = np.full(len(values), -1), np.full(len(values), np.nan)
    rows = np.flatnonzero(np.isfinite(values))
    report = {"minimum_shift_nt": float(minimum_nt), "minimum_samples": int(minimum_samples),
              "levels": []}
    if not len(rows):
        return variation, level, report
    observed = values[rows]
    split = np.abs(np.diff(observed)) > minimum_nt
    if groups is not None:
        groups = np.asarray(groups)
        if groups.shape != values.shape:
            raise ValueError("Base groups must be row aligned.")
        split |= groups[rows][1:] != groups[rows][:-1]
    edges = np.r_[0, np.flatnonzero(split) + 1, len(rows)]
    size = np.diff(edges)
    long = np.flatnonzero(size >= minimum_samples)
    if not len(long):
        blocks, centres = np.zeros(len(size), int), np.array([np.median(observed)])
    else:
        medians = np.array([np.median(observed[edges[i]:edges[i + 1]]) for i in long])
        ordered = np.sort(medians)
        parts = np.split(ordered, np.flatnonzero(np.diff(ordered) > minimum_nt) + 1)
        centres = np.array([np.median(part) for part in parts])
        first = np.searchsorted([part[0] for part in parts], medians, side="right") - 1
        # Short blocks are mostly spikes; their first value is enough to place them.
        blocks = np.argmin(np.abs(observed[edges[:-1]][:, None] - centres[None, :]), axis=1)
        blocks[long] = first
    found = np.repeat(blocks, size)
    # Number the stations in order of appearance.
    _, start = np.unique(found, return_index=True)
    order = np.unique(found)[np.argsort(start)]
    for number, key in enumerate(order):
        mask = found == key
        reference = float(np.median(observed[mask]))
        level[rows[mask]] = number
        variation[rows[mask]] = observed[mask] - reference
        report["levels"].append({
            "reference_nt": reference, "rows": int(mask.sum()),
            "first_row": int(rows[mask][0]), "last_row": int(rows[mask][-1])})
    references = [entry["reference_nt"] for entry in report["levels"]]
    report["largest_shift_nt"] = max(references) - min(references)
    return variation, level, report
