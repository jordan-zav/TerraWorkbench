"""Estimate scalar Tolles-Lawson terms from production lines.

Use it when no calibration flight is available. Manoeuvre noise is fitted in a
frequency band above most of the geology, over the quietest part of the lines.
The band-passed design keeps the same 18 terms as the calibration-flight model,
so the result is applied by the same compensation step.
"""

import numpy as np

from .magnetic_compensation import MAX_ROWS, SOURCE, _runs, apply_tolles_lawson, tolles_lawson_design

FIELD_SCALE_NT = 50000.
ROBUST_PASSES = 20


def _windows(frame, design, columns, band, max_gap_seconds, window_seconds, canceled):
    """Band-pass contiguous runs and cut them into equal windows."""
    from scipy.signal import butter, sosfiltfilt

    time = frame[columns["time"]].to_numpy(float)
    value = frame[columns["value"]].to_numpy(float)
    line = frame[columns["line"]].to_numpy()
    valid = np.isfinite(design).all(axis=1) & np.isfinite(value)
    step = np.diff(time)
    step = step[(step > 0) & (step <= max_gap_seconds)]
    if not len(step):
        raise ValueError("Production lines need an ordered clock in seconds.")
    rate = 1 / float(np.median(step))
    high = min(band[1], .4 * rate)
    if not 0 < band[0] < high:
        raise ValueError("The manoeuvre band must start below 0.4 times the sampling rate.")
    sections = butter(3, [band[0], high], "band", fs=rate, output="sos")
    size = max(20, int(round(window_seconds * rate)))
    noise, terms, groups, rows = [], [], [], []
    run = 0
    for whole in _runs(time, valid, max_gap_seconds):
        for ids in np.split(whole, np.flatnonzero(line[whole][1:] != line[whole][:-1]) + 1):
            if canceled and canceled():
                raise InterruptedError("Magnetic compensation canceled.")
            count = len(ids) // size
            # The first and last windows carry the filter transient.
            if count < 3:
                continue
            field = sosfiltfilt(sections, value[ids])
            shape = sosfiltfilt(sections, design[ids], axis=0)
            for k in range(1, count - 1):
                part = slice(k * size, (k + 1) * size)
                noise.append(field[part])
                terms.append(shape[part])
                groups.append(run)
                rows.append(ids[part])
            run += 1
    if len(noise) < 4:
        raise ValueError("Production lines are too short for this manoeuvre band.")
    return np.array(noise), np.array(terms), np.array(groups), np.array(rows), rate, high


def _solve(noise, terms, ridge):
    """Huber-weighted ridge fit, because residual geology has heavy tails."""
    field, design = noise.ravel(), terms.reshape(-1, terms.shape[-1])
    scale = design.std(axis=0)
    scale[scale < 1e-15] = 1
    scaled = design / scale
    weight = np.ones(len(field))
    for _ in range(ROBUST_PASSES):
        weighted = scaled * weight[:, None]
        solution = np.linalg.solve(weighted.T @ scaled + ridge * len(field) * np.eye(len(scale)),
                                   weighted.T @ field)
        residual = field - scaled @ solution
        spread = 1.4826 * np.median(np.abs(residual - np.median(residual)))
        weight = 1 / np.maximum(1, np.abs(residual) / max(1.5 * spread, 1e-12))
    return solution / scale, scaled


def fit_compensation_from_lines(frame, *, magnetic_column, vector_columns, time_column, line_column,
                                band=(.2, 1.5), quiet_fraction=.25, window_seconds=20.,
                                max_gap_seconds=2., ridge=1e-4, canceled=None):
    """Fit one sensor on one aircraft, over one or more dates.

    Return the reviewed-calibration result and the compensated channel. Held-out
    figures come from alternate pairs of line runs and describe the band only. They do
    not validate a heading correction.
    """
    if len(frame) > MAX_ROWS:
        raise ValueError("Compensation requires a DataFrame within the row limit.")
    if not 0 < quiet_fraction <= 1 or window_seconds <= 0 or ridge <= 0 or max_gap_seconds <= 0:
        raise ValueError("Production compensation limits must be positive.")
    columns = {"value": magnetic_column, "time": time_column, "line": line_column}
    design = tolles_lawson_design(frame, vector_columns=vector_columns, time_column=time_column,
                                  max_gap_seconds=max_gap_seconds, field_scale_nt=FIELD_SCALE_NT,
                                  canceled=canceled)
    noise, terms, groups, rows, rate, high = _windows(
        frame, design, columns, band, max_gap_seconds, window_seconds, canceled)
    level = noise.std(axis=1)
    selected = np.argsort(level, kind="stable")[:max(4, int(np.ceil(quiet_fraction * len(level))))]
    noise, terms, groups, rows = (a[selected] for a in (noise, terms, groups, rows))
    coefficients, scaled = _solve(noise, terms, ridge)
    singular = np.linalg.svd(scaled, compute_uv=False)
    strong = singular[singular > singular[0] * 1e-6]
    if len(strong) < 8:
        raise ValueError("Insufficient calibration attitude excitation for TL.")
    residual = noise - terms @ coefficients
    before = after = 0.
    # Pairs keep both headings of neighbouring lines in each fold.
    folds = [groups // 2 % 2 == k for k in (0, 1)]
    heldout = all(fold.sum() >= 2 for fold in folds)
    if heldout:
        for fold in folds:
            trial, _ = _solve(noise[~fold], terms[~fold], ridge)
            before += float(np.sum(noise[fold] ** 2))
            after += float(np.sum((noise[fold] - terms[fold] @ trial) ** 2))
    finite = np.isfinite(design).all(axis=1) & np.isfinite(frame[magnetic_column].to_numpy(float))
    model = {
        "method": "tolles_lawson", "version": 1, "coefficients": coefficients.tolist(),
        "design_center": design[finite].mean(axis=0).tolist(), "field_scale_nt": FIELD_SCALE_NT,
        "ridge": float(ridge), "calibration_rows": int(noise.size), "design_rank": len(strong),
        "time_unit": "s", "max_gap_seconds": float(max_gap_seconds),
        "mean_policy": "retain calibration mean", "estimation": "production_lines",
        "band_hz": [float(band[0]), float(high)], "source": SOURCE,
    }
    corrected, _ = apply_tolles_lawson(frame, model, magnetic_column=magnetic_column,
                                       vector_columns=vector_columns, time_column=time_column,
                                       max_gap_seconds=max_gap_seconds, canceled=canceled)
    corrected = corrected[magnetic_column].to_numpy(float)
    removed = frame[magnetic_column].to_numpy(float) - corrected
    diagnostics = {
        "estimation": "production_lines", "band_hz": model["band_hz"], "sampling_hz": rate,
        "rank": len(strong), "terms": 18, "identifiable_condition": float(strong[0] / strong[-1]),
        "rms_before": float(np.sqrt(np.mean(noise ** 2))), "rms_after": float(np.sqrt(np.mean(residual ** 2))),
        "heldout_rms_before": float(np.sqrt(before / noise.size)) if heldout else None,
        "heldout_rms_after": float(np.sqrt(after / noise.size)) if heldout else None,
        "windows": len(noise), "quiet_fraction": float(quiet_fraction),
        "removed_std_nt": float(np.nanstd(removed)),
        "vector_range_nt": [[float(frame[c].min()), float(frame[c].max())] for c in vector_columns],
        "review_required": True, "validated": False,
        "warning": "No calibration flight. Compare both headings and the removed channel before accepting.",
    }
    used = np.flatnonzero(finite)
    return {"kind": "compensation", "model": model, "samples": len(used), "diagnostics": diagnostics,
            "used_positions": used.tolist()}, corrected
