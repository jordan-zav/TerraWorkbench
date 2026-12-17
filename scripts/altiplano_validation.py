"""Compare three Altiplano gridders on held-out lines and a known field."""

import numpy as np
from scipy.interpolate import RegularGridInterpolator
from scipy.ndimage import binary_closing, binary_fill_holes, distance_transform_edt, gaussian_filter1d

from terraworkbench_core.gridding_methods import BidirectionalGridder, MinimumCurvatureGridder
from terraworkbench_core.microlevel import (
    directional_stripe_ratio, microlevel_grid, stripe_rms, suggest_microlevel_controls,
)
from terraworkbench_core.spectral import finish_fft_grid, prepare_fft_grid

CELL = 125
EXTENT = (431000, 8066250, 495250, 8114250)
AZIMUTH = 30
CONTROLS = tuple(range(7010, 7090, 10))
OPTIONS = dict(blanking_distance=1100, max_line_gap=2300, max_sample_gap=100)
METHODS = ("minimum", "pchip", "cubic")


def sample(x, y, grid, points):
    return RegularGridInterpolator((y, x), grid, bounds_error=False)(points[:, ::-1])


def scores(error):
    return dict(rms=float(np.sqrt(np.mean(error**2))), n=int(error.size),
                p95_abs=float(np.percentile(abs(error), 95)))


def flight_geometry(production):
    angle = np.deg2rad(AZIMUTH)
    data = production.assign(u=production.x * np.sin(angle) + production.y * np.cos(angle),
                             w=production.x * np.cos(angle) - production.y * np.sin(angle))
    centers = data.groupby("LINEID").w.median().sort_values()
    return data, centers


def flight_checks(production):
    data, centers = flight_geometry(production)
    u = np.arange(data.u.min(), data.u.max(), 25.)
    profiles, forward = {}, {}
    for line, group in data.groupby("LINEID"):
        forward[line] = bool(group.u.iloc[-1] > group.u.iloc[0])
        sorted_group = group.sort_values("u")
        profiles[line] = np.interp(u, sorted_group.u, sorted_group.MAG_TOTCOR,
                                   left=np.nan, right=np.nan)

    def shift(a, b):
        overlap = np.flatnonzero(np.isfinite(a) & np.isfinite(b))
        if len(overlap) < 400:
            return None
        a, b = (np.gradient(gaussian_filter1d(
            np.nan_to_num(p - np.nanmean(p)), 4))
            for p in (a[overlap[0]:overlap[-1]+1], b[overlap[0]:overlap[-1]+1]))
        lags = np.arange(-80, 81)
        corr = [np.corrcoef(a[80:-80], np.roll(b, -k)[80:-80])[0, 1] for k in lags]
        best = int(np.argmax(corr))
        return lags[best] * 25., corr[best]

    levels, offsets = {True: [], False: []}, {True: [], False: []}
    for a, b, c in zip(centers.index, centers.index[1:], centers.index[2:]):
        pa, pb, pc = (profiles[i] for i in (a, b, c))
        first, second = centers[b] - centers[a], centers[c] - centers[b]
        residual = pb - (pa + (pc - pa) * first / (first + second))
        if np.count_nonzero(np.isfinite(residual)) > 300:
            levels[forward[b]].append(np.nanmedian(residual))
        if max(first, second) > 1300 or forward[a] == forward[b] or forward[c] == forward[b]:
            continue
        left, right = shift(pa, pb), shift(pb, pc)
        if left and right and min(left[1], right[1]) > .6:
            offsets[forward[b]].append((left[0] - right[0]) / 2)
    return {
        "level_sd_nt": float(np.std(levels[True] + levels[False], ddof=1)),
        "by_direction": {heading: {
            "lines": list(forward.values()).count(direction), "triplets": len(offsets[direction]),
            "level_median_nt": float(np.median(levels[direction])),
            "lag_median_m": float(np.median(offsets[direction])),
            "lag_diagnostic_uncertainty_m": float(
                1.25 * np.std(offsets[direction], ddof=1) / np.sqrt(len(offsets[direction]))),
        } for direction, heading in ((True, "30"), (False, "210"))},
    }


def interpolate(points, ids, values, x, y):
    return {
        "minimum": MinimumCurvatureGridder(
            points, values, CELL, tension=0, max_iterations=150,
            blanking_distance=OPTIONS["blanking_distance"]).grid(x, y),
        "pchip": BidirectionalGridder(points, values, ids, cross_method="pchip",
                                     **OPTIONS).grid(x, y),
        "cubic": BidirectionalGridder(points, values, ids, cross_method="cubic",
                                     line_azimuth=AZIMUTH, **OPTIONS).grid(x, y),
    }


def validation(frame, synthetic, output):
    frame = frame.sort_values(["LINEID", "FIDUCIAL"], kind="stable")
    hold = frame.LINEID.isin(CONTROLS)
    production, tie = frame[~hold], frame[hold]
    xy, tie_xy = production[["x", "y"]].to_numpy(), tie[["x", "y"]].to_numpy()
    ids = production.LINEID.to_numpy()
    west, south, east, north = EXTENT
    x = np.arange(west + CELL / 2, east, CELL)
    y = np.arange(south + CELL / 2, north, CELL)
    # Keep the absolute channel so the interface comparison includes its baseline.
    # Processing clips source observations to its requested output extent.
    inside = ((xy[:, 0] >= west) & (xy[:, 0] <= east) &
              (xy[:, 1] >= south) & (xy[:, 1] <= north))
    grids = interpolate(xy[inside], ids[inside], production.MAG_TOTCOR.to_numpy()[inside], x, y)
    _, offsets = flight_geometry(production)
    offsets = offsets.to_numpy()

    def wide(points):
        angle = np.deg2rad(AZIMUTH)
        across = points @ [np.cos(angle), -np.sin(angle)]
        index = np.clip(np.searchsorted(offsets, across), 1, len(offsets) - 1)
        return offsets[index] - offsets[index - 1] >= 700

    errors = {k: sample(x, y, z, tie_xy) - tie.MAG_TOTCOR.to_numpy() for k, z in grids.items()}
    common = np.logical_and.reduce([np.isfinite(err) for err in errors.values()])
    spans = wide(tie_xy)
    control = {k: [scores(err[common & zone]) for zone in (~spans, spans)]
               for k, err in errors.items()}
    difference = abs(grids["minimum"] - grids["cubic"])
    grid_wide = wide(np.stack(np.meshgrid(x, y), axis=-1))
    thresholds = [band["rms"] for band in control["cubic"]]
    disagreement = difference > np.where(grid_wide, thresholds[1], thresholds[0])

    with np.load(synthetic) as source:
        sx, sy, truth, obs = (source[k] for k in ("gx", "gy", "tr", "obs"))
    known = interpolate(xy, ids, obs, sx, sy)
    hull = binary_fill_holes(binary_closing(np.isfinite(known["minimum"]), iterations=3))
    interior = distance_transform_edt(np.pad(hull, 1))[1:-1, 1:-1] > 14
    common = interior & np.logical_and.reduce([np.isfinite(a) for a in known.values()])
    spans = wide(np.stack(np.meshgrid(sx, sy), axis=-1))
    modeled = {k: [scores((a - truth)[common & zone]) for zone in (~spans, spans)]
               for k, a in known.items()}
    np.savez_compressed(output / "validation-grids.npz", x=x, y=y, sx=sx, sy=sy, truth=truth,
                        disagreement=disagreement, xy=xy, ids=ids, **grids,
                        **{f"synthetic_{key}": a for key, a in known.items()})
    return dict(control=control, synthetic=modeled, flight=flight_checks(production),
                disagreement_cells=int(disagreement.sum()),
                comparable_cells=int(np.isfinite(difference).sum()),
                support_cells=int(np.isfinite(grids["cubic"]).sum()),
                extent_m=EXTENT, excluded_control_lines=CONTROLS)


def microlevel_preview(grid, x, y, xy, ids, line_spacing, crossover_rms):
    # The engine expects rows increasing northward.
    prepared, state = prepare_fft_grid(grid, -1, 0, 0, padding_cells=(16, 16))
    across, along = 2000, 5000
    _, corrugation = microlevel_grid(prepared, CELL, CELL, AZIMUTH, across, along)
    extracted = finish_fft_grid(corrugation, state, restore_trend=False)
    points = sample(x, y, extracted, xy)
    raw_cap, _ = suggest_microlevel_controls(points, line_ids=ids)
    cap, smoothing = suggest_microlevel_controls(
        points, line_spacing, crossover_rms, line_ids=ids)
    band = (1000., 2500.)
    return dict(across_cutoff_m=across, along_cutoff_m=along,
                band_m=band, taper_m=2000, minimum_along_m=along,
                stripe_rms_nt=stripe_rms(grid, CELL, CELL, AZIMUTH,
                                         across_wavelengths=band, minimum_along_wavelength=along,
                                         taper_distance=2000.,
                ),
                cross_to_along=directional_stripe_ratio(
                    grid, CELL, CELL, AZIMUTH, wavelengths=band, taper_distance=2000),
                raw_cap_nt=raw_cap, cap_nt=cap, smoothing_fwhm_m=smoothing,
                crossover_rms_nt=crossover_rms, applied=False)

