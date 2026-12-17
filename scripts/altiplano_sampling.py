"""Measure sampling limits and derivative repeatability for Altiplano 0530-004."""

import argparse
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd
from scipy.interpolate import RegularGridInterpolator
from scipy.ndimage import distance_transform_edt

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from altiplano_geodesy import geographic, utm  # noqa: E402
from altiplano_validation import CELL, CONTROLS, EXTENT, flight_geometry  # noqa: E402
from terraworkbench_core.gridding_methods import BidirectionalGridder, MinimumCurvatureGridder  # noqa: E402
from terraworkbench_core.spectral import apply_spectrum, frequency_grid, prepare_fft_grid  # noqa: E402

HEIGHTS = (0, 500, 1000)
STEP = 25


def survey(csv):
    frame = pd.read_csv(csv)
    frame["x"], frame["y"] = utm(*geographic(frame.LON.to_numpy(), frame.LAT.to_numpy()))
    return flight_geometry(frame[~frame.LINEID.isin(CONTROLS)])


def wide_zone(x, y, centers):
    across = np.asarray(x) * np.cos(np.pi / 6) - np.asarray(y) / 2
    offsets = centers.to_numpy()
    right = np.clip(np.searchsorted(offsets, across), 1, len(offsets) - 1)
    return np.diff(offsets)[right - 1] >= 700


def grid(frame, x, y, method="cubic", factor=1):
    xy = frame[["x", "y"]].to_numpy()
    magnetic = frame.MAG_TOTCOR.to_numpy() - 24809.39
    if method == "minimum":
        return MinimumCurvatureGridder(xy, magnetic, CELL, tension=0, max_iterations=150,
                                       blanking_distance=2500).grid(x, y)
    return BidirectionalGridder(
        xy, magnetic, frame.LINEID.to_numpy(), line_azimuth=30, blanking_distance=2500,
        max_line_gap=4500, max_sample_gap=100, cross_method=method, working_factor=factor,
    ).grid(x, y)


def longitudinal(u, values):
    unique = np.r_[True, np.diff(u) > 0]
    return np.gradient(np.interp(np.arange(u[0], u[-1], STEP), u[unique], values[unique]), STEP)


def energy(profiles, cutoff):
    total = short = 0.
    for profile in profiles:
        u, v = profile.u.to_numpy(), profile.MAG_TOTCOR.to_numpy()
        unique = np.r_[True, np.diff(u) > 0]
        sampled = np.arange(u[0], u[-1], STEP)
        if sampled.size < 800:
            continue
        values = np.interp(sampled, u[unique], v[unique])
        centered = sampled - sampled.mean()
        values -= np.polyval(np.polyfit(centered, values, 1), centered)
        k = np.fft.rfftfreq(values.size, STEP)
        power = abs(np.fft.rfft(values * np.hanning(values.size)))**2 / values.size
        power *= (2 * np.pi * k)**2
        short += power[k > 1/cutoff].sum()
        total += power[k > 1/8000].sum()
    return float(100 * short / total)


def rms(values):
    return float(np.sqrt(np.mean(np.square(values))))


def measured_decimation(frame, ids):
    """Hold out both alternate sets and compare methods on shared observations."""
    x = np.arange(frame.x.min(), frame.x.max(), CELL)
    y = np.arange(frame.y.min(), frame.y.max(), CELL)
    methods = ("cubic", "pchip", "minimum")
    errors = {method: ([], []) for method in methods}
    field, slope = [], []
    for offset in (0, 1):
        kept = frame[frame.LINEID.isin(ids[offset::2])]
        interpolators = [RegularGridInterpolator((y, x), grid(kept, x, y, method),
                                                  bounds_error=False) for method in methods]
        removed = frame[frame.LINEID.isin(ids[1-offset::2])].sort_values("u")
        for _, profile in removed.groupby("LINEID"):
            predicted = np.array([fit((profile.y, profile.x)) for fit in interpolators])
            common = np.isfinite(predicted).all(axis=0)
            if common.sum() < 200:
                continue
            measured = profile.MAG_TOTCOR.to_numpy()[common] - 24809.39
            u = profile.u.to_numpy()[common]
            reference = longitudinal(u, measured)
            field.append(measured - measured.mean())
            slope.append(reference)
            for method, values in zip(methods, predicted[:, common], strict=True):
                errors[method][0].append(values - measured)
                errors[method][1].append(longitudinal(u, values) - reference)
    field, slope = np.concatenate(field), np.concatenate(slope)
    return {method: {"field_rms_nt": rms(np.concatenate(err)),
                     "field_percent": 100 * rms(np.concatenate(err)) / field.std(),
                     "along_gradient_percent": 100 * rms(np.concatenate(der)) / slope.std(),
                     "n": field.size}
            for method, (err, der) in errors.items()}


def padded_grid(values, pad):
    valid = np.pad(np.isfinite(values), pad)
    distance, indices = distance_transform_edt(~valid, sampling=CELL, return_indices=True)
    taper = np.cos(np.minimum(distance / 6000, 1) * np.pi / 2)**2
    return np.pad(values, pad)[tuple(indices)] * taper


def derivatives(values, heights=HEIGHTS, pad=100):
    """Use the tutorial's edge extension and compute gradients before cropping."""
    valid = np.isfinite(values)
    values = np.where(valid, prepare_fft_grid(values, 1, 0, 0)[0], np.nan)
    padded = padded_grid(values, pad)
    _, _, radial = frequency_grid(padded.shape, CELL, CELL)
    spectrum = np.fft.fft2(padded)
    region = np.s_[pad:pad+values.shape[0], pad:pad+values.shape[1]]
    for height in heights:
        continued = spectrum * np.exp(-height * radial)
        dz = apply_spectrum(continued, radial)
        dy, dx = np.gradient(apply_spectrum(continued, 1.), CELL, CELL)
        horizontal = np.hypot(dx, dy)
        products = (-dz, np.hypot(horizontal, dz), np.rad2deg(np.arctan2(dz, horizontal)))
        yield tuple(np.where(valid, data[region], np.nan) for data in products)


def continuation_check(frame, centers, wide_ids, threshold):
    west, south, east, north = EXTENT
    x, y = np.arange(west + CELL/2, east, CELL), np.arange(south + CELL/2, north, CELL)
    wide = wide_zone(x[None, :], y[:, None], centers)
    all_lines = grid(frame, x, y, factor=4)
    decimated = [grid(frame[~frame.LINEID.isin(wide_ids[offset::2])], x, y, factor=4)
                 for offset in (0, 1)]
    common = np.logical_and.reduce([np.isfinite(z) for z in (all_lines, *decimated)])
    common = wide & (distance_transform_edt(np.pad(common, 1))[1:-1, 1:-1] * CELL > 4500)
    baseline = list(derivatives(all_lines))
    checks = []
    for height, full in zip(HEIGHTS, baseline, strict=True):
        checks.append({"height_m": height, "n": int(common.sum()),
                       "retained_1vd_percent": 100 * rms(full[0][common]) / rms(baseline[0][0][common]),
                       "folds": []})
    for z in decimated:
        for result, full, trial in zip(checks, baseline, derivatives(z), strict=True):
            angle = common & (full[1] > threshold) & (trial[1] > threshold)
            result["folds"].append({
                "1vd_error_percent": 100 * rms((trial[0] - full[0])[common]) / rms(full[0][common]),
                "tga_error_percent": 100 * rms((trial[1] - full[1])[common]) / rms(full[1][common]),
                "tilt_rms_deg": rms((trial[2] - full[2])[angle]),
                "tilt_n": int(angle.sum()),
            })
    return checks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", type=Path, required=True)
    parser.add_argument("--crossover-rms", type=float, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    frame, centers = survey(args.csv)
    gaps = np.diff(centers)
    local = np.maximum(np.r_[gaps[0], gaps], np.r_[gaps, gaps[-1]])
    dense, wide = centers.index[local < 700].to_numpy(), centers.index[local >= 700].to_numpy()
    profiles = dict(tuple(frame.sort_values("u").groupby("LINEID")))
    threshold = args.crossover_rms / CELL
    results = {
        "along_derivative_power_percent": {
            "500": energy([profiles[i] for i in dense], 1000),
            "1000": energy([profiles[i] for i in wide], 2000),
        },
        "decimation_common_support": measured_decimation(frame[frame.LINEID.isin(dense)], dense),
        "tilt_threshold_nt_per_m": threshold,
        "coarse_zone_acceptance": {"max_both_folds_gradient_rms_error_percent": 20,
                                   "max_both_folds_tilt_rms_error_deg": 10,
                                   "min_retained_1vd_rms_percent": 50},
        "coarse_zone_repeatability": continuation_check(frame, centers, wide, threshold),
    }
    args.output.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
