"""Remove short instrument spikes with the fourth difference of a field channel.

A second sensor on the same platform records nearly the same geology. The
fourth difference of the sensor difference therefore isolates a spike that
affects only one of them, and the healthy sensor guides the repair.
"""

import numpy as np

FOURTH_DIFFERENCE = np.array([1., -4., 6., -4., 1.])
# Two marks closer than this belong to one event. The interior of a step has a
# small fourth difference, so both edges must be joined.
JOIN_SAMPLES = 15
CONTEXT_SAMPLES = 8
CLEAN, REPAIRED, REVIEW = 0, 1, 2


def _runs(line, time, valid, max_gap):
    joined = valid[1:] & valid[:-1] & (line[1:] == line[:-1])
    step = np.diff(time)
    joined &= (step > 0) & (step <= max_gap)
    edges = np.r_[0, np.flatnonzero(~joined) + 1, len(valid)]
    for start, stop in zip(edges[:-1], edges[1:]):
        if valid[start]:
            yield start, stop


def _events(signal, minimum_nt, ratio):
    from scipy.ndimage import median_filter

    size = np.abs(np.convolve(signal, FOURTH_DIFFERENCE, "same"))
    size[:2] = size[-2:] = 0
    noise = np.maximum(1.4826 * median_filter(size, min(101, len(size))), .005 * minimum_nt)
    marks = np.flatnonzero((size > minimum_nt) & (size > ratio * noise))
    if len(marks):
        yield from np.split(marks, np.flatnonzero(np.diff(marks) > JOIN_SAMPLES) + 1)


def despike_sensor(values, time, line, *, companion=None, minimum_nt=10., ratio=15.,
                   maximum_samples=30, max_gap_seconds=2., canceled=None):
    """Return cleaned values, the removed component, row flags and diagnostics.

    minimum_nt is the smallest fourth difference to consider and ratio its
    multiple of the local robust level. Events longer than maximum_samples, level
    shifts and events at the end of a run keep their values and receive flag 2 for manual
    review. Flag 1 marks repaired rows. With a companion sensor, an event is
    assigned to the sensor that departs more from its surroundings.
    """
    values, time = np.asarray(values, float), np.asarray(time, float)
    line = np.asarray(line)
    other = None if companion is None else np.asarray(companion, float)
    if values.ndim != 1 or any(a.shape != values.shape for a in (time, line)) or (
            other is not None and other.shape != values.shape):
        raise ValueError("Despike channels must be row aligned.")
    if not np.isfinite([minimum_nt, ratio, max_gap_seconds]).all() or min(
            minimum_nt, ratio, max_gap_seconds, maximum_samples) <= 0:
        raise ValueError("Despike limits must be positive and finite.")
    cleaned, flags = values.copy(), np.zeros(len(values))
    counts = {"repaired_events": 0, "review_events": 0, "companion_events": 0}
    finite = np.isfinite(values) & np.isfinite(time)
    if other is not None:
        paired = finite & np.isfinite(other)
        counts["rows_without_companion"] = int((finite & ~paired).sum())
        finite = paired
    for start, stop in _runs(line, time, finite, max_gap_seconds):
        if canceled and canceled():
            raise InterruptedError("Despike canceled.")
        if stop - start < 2 * CONTEXT_SAMPLES + len(FOURTH_DIFFERENCE):
            continue
        own = values[start:stop]
        pair = None if other is None else other[start:stop]
        signal = own if pair is None else own - pair
        for marks in _events(signal, minimum_nt, ratio):
            first, last = marks[0] - 1, marks[-1] + 2
            inside = slice(start + max(first, 0), start + last)
            if first < 3 or last > len(own) - 3 or last - first > maximum_samples:
                flags[inside] = REVIEW
                counts["review_events"] += 1
                continue
            context = np.r_[max(0, first - CONTEXT_SAMPLES):first,
                            last:min(len(own), last + CONTEXT_SAMPLES)]
            rows = np.arange(first, last)
            bridge = np.interp(rows, context, signal[context])
            jump = abs(np.median(signal[last:last + 3]) - np.median(signal[first - 3:first]))
            # A level shift does not return to its trend. Interpolation would hide it.
            if jump > max(minimum_nt, .5 * np.max(np.abs(signal[rows] - bridge))):
                flags[inside] = REVIEW
                counts["review_events"] += 1
                continue

            def departure(sensor):
                trend = np.polyfit(context - first, sensor[context], 2)
                return np.max(np.abs(sensor[rows] - np.polyval(trend, rows - first)))

            if pair is None:
                repaired = bridge
            elif departure(pair) > departure(own):
                counts["companion_events"] += 1
                continue
            else:
                repaired = pair[rows] + bridge
            cleaned[start + rows] = repaired
            flags[start + rows] = REPAIRED
            counts["repaired_events"] += 1
    removed = values - cleaned
    counts.update(
        repaired_rows=int((flags == REPAIRED).sum()), review_rows=int((flags == REVIEW).sum()),
        maximum_removed_nt=float(np.nanmax(np.abs(removed))) if np.isfinite(removed).any() else 0.,
        companion_used=other is not None, minimum_nt=float(minimum_nt), ratio=float(ratio),
        maximum_samples=int(maximum_samples), max_gap_seconds=float(max_gap_seconds))
    return cleaned, removed, flags, counts
