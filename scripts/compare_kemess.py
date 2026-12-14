"""Regenerate the Kemess tutorial maps and measurements from the CSV and CGG GRDs."""

import argparse
import json
from pathlib import Path
import sys

import harmonica
import matplotlib
import numpy as np
import pandas as pd
from pyproj import Proj, Transformer
from scipy.interpolate import RegularGridInterpolator
from scipy.ndimage import gaussian_filter

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.kemess_images import optimize_png
from terraworkbench_core.microlevel import stripe_rms
from terraworkbench_core.spectral import (
    apply_transfer, finish_fft_grid, frequency_grid, magnetic_field_transform,
    prepare_fft_grid, set_rtp_mean, tilt_from_prepared_grid,
)
from terraworkbench_core.survey_job_products import execute_product
from terraworkbench_core.survey_jobs import _execute

matplotlib.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.patches import Rectangle

CRS = "EPSG:26909"
SW = (633620, 6307977, 642620, 6316977)
CONTROLS = (19130, 19144, 19150, 19153, 19160, 19163, 19170, 19173, 19180,
            19183, 19190, 19200, 19210, 19220, 19231, 19242, 19252)
PRODUCTS = {"RMI": "MAG_RMI", "MAGge_RMI": "MAGge_RMI", "RTP": "MAGge_RMI_RTP",
            "Tilt": "MAGge_RMI_RTP_TILT"}


def rms(values):
    return float(np.sqrt(np.nanmean(np.square(values))))


def interpolate(x, y, z, xx, yy):
    return RegularGridInterpolator((y, x), z, bounds_error=False)((yy, xx))


def spectral(x, y, z):
    lon, lat = Transformer.from_crs(CRS, 4326, always_xy=True).transform(x.mean(), y.mean())
    decl = 19.11 - Proj(CRS).get_factors(lon, lat).meridian_convergence
    working, state = prepare_fft_grid(z, 0, 25, 100)
    east, north, radial = frequency_grid(working.shape, 50, 50)
    pole = apply_transfer(working, magnetic_field_transform(east, north, radial, 75.15, decl, 90, 0))
    rtp = set_rtp_mean(finish_fft_grid(pole, state, False), z)
    tilt = tilt_from_prepared_grid(pole, east, north, radial, 50, 50, central_xy=True)
    return rtp, finish_fft_grid(tilt, state, False)


def maps(path, x, y, panels, scale, units, *, divergent=False, sw=True, markers=()):
    rows = 2 if sw else 1
    fig, axes = plt.subplots(rows, len(panels), figsize=(3.5 * len(panels), 3.5 * rows),
                             squeeze=False, layout="constrained")
    cmap = plt.colormaps["RdBu_r" if divergent else "viridis"].with_extremes(bad="#e9edf0")
    for col, (label, values) in enumerate(panels):
        for row, ax in enumerate(axes[:, col]):
            image = ax.imshow(values, origin="lower", cmap=cmap, vmin=scale[0], vmax=scale[1],
                              extent=(x[0]-25, x[-1]+25, y[0]-25, y[-1]+25))
            ax.set_xticks([])
            ax.set_yticks([])
            if row == 0:
                ax.set_title(label, fontsize=10)
                if sw:
                    ax.add_patch(Rectangle(SW[:2], 9000, 9000, fill=False,
                                           edgecolor="black", linestyle="--", linewidth=1))
            else:
                ax.set(xlim=(SW[0], SW[2]), ylim=(SW[1], SW[3]))
            for name, east, north in markers:
                if row == 0 or SW[0] <= east < SW[2] and SW[1] <= north < SW[3]:
                    ax.annotate(name, (east, north), xytext=(5, 5), textcoords="offset points",
                                color="black", bbox={"facecolor": "white", "alpha": .85, "pad": 1})
                    ax.plot(east, north, "k+", markersize=6)
    fig.colorbar(image, ax=axes, orientation="horizontal", shrink=.62, pad=.03, label=units)
    fig.savefig(path, dpi=155, metadata={"Software": "TerraWorkbench"})
    plt.close(fig)
    optimize_png(path, 1200)


def analyze(args):
    df = pd.read_csv(args.csv).sort_values(["line", "flight", "fiducial"], kind="stable")
    assert len(df) == 562355
    x, y, line = (df[k].to_numpy() for k in ("x_nad83_9n", "y_nad83_9n", "line"))
    controls = np.isin(line, CONTROLS)
    assert (len(np.unique(line[~controls])), len(np.unique(line[controls]))) == (162, 17)
    channels = {"x": x, "y": y, "line": line, "control": controls.astype(float)}
    port, star = (df[f"mag{sensor}_lag"].to_numpy() - df.diurnal_cor for sensor in ("port", "star"))
    average = (port + star).to_numpy() / 2
    igrf, _, _ = _execute(
        "igrf", {**channels, "value": average, "height": df.gpsz.to_numpy(),
                 "date": df.date_iso.to_numpy()}, {"crs": CRS}, store=None, database=None,
        folder=None, completed={}, canceled=None, date_channel="date_iso",
    )
    raw = igrf["value"]
    report = {"ranges": {}, "level": {}, "windows": {}, "anomalies": {}}
    for key, values in (("star_diu", star), ("ave_diu", average), ("ave_diu_igrf", raw)):
        report["ranges"][key] = [float(np.nanmin(values)), float(np.nanmax(values))]

    def execute(kind, label, values, parameters, completed=None, extras=None):
        folder = args.work / label
        folder.mkdir(exist_ok=True)
        return execute_product(
            kind, {**channels, "value": values, **(extras or {})}, {"crs": CRS, **parameters},
            folder=folder, completed=completed or {}, canceled=None, workspace=args.work,
        )

    def level(weight):
        values, _, details = execute("level", f"level-{weight}", raw,
                                     {"outlier_sigma": 4.5, "neighbor_weight": weight})
        report["level"][str(weight)] = {key: value for key, value in details.items() if key != "misties"}
        return values["value"]

    def grid(label, values, method="traverse_pchip", step=50):
        params = {"cell_size": step, "method": method, "search_radius": 500., "neighbours": 8}
        _, _, details = execute("grid", label, values, params)
        return details

    def micro(label, values, support, across, along):
        result, _, details = execute("microlevel", label, values,
            {"grid_step": "support", "line_azimuth": 55., "across_wavelength": across,
             "along_wavelength": along}, completed={"support": {"details": support}})
        return result, details

    from terraworkbench_core.gridding_methods import BidirectionalGridder

    def final(values, measured=False, axes=None):
        valid = ~controls & np.isfinite(values)
        if axes is None:
            gx = x[valid].min() + np.arange(int(np.ceil(np.ptp(x[valid]) / 50)) + 1) * 50
            gy = (y[valid].max() - np.arange(int(np.ceil(np.ptp(y[valid]) / 50)) + 1) * 50)[::-1]
        else:
            gx, gy = axes
        g = BidirectionalGridder(np.column_stack([x[valid], y[valid]]), values[valid], line[valid],
            cross_method="pchip", blanking_distance=500, max_line_gap=500, max_sample_gap=100,
            transverse_gradient=df.transgrad.to_numpy()[valid] if measured else None)
        return gx, gy, g.grid(gx, gy)

    print("Leveling and support", flush=True)
    historical, weighted = level(0), level(4)
    old, _ = micro("historic", historical, grid("idw", historical, "idw", 75), 500, 2500)
    support = grid("pchip", weighted)
    variants = {}
    for across, along in ((750, 2500), (850, 2000), (900, 2500)):
        label = f"{across}x{along}"
        result, details = micro(label, weighted, support, across, along)
        variants[label] = result, details

    print("Gridding and spectral products", flush=True)
    old_x, old_y, old_rmi = final(old["value"], True)
    _, old_tilt = spectral(old_x, old_y, old_rmi)
    native = {}
    for name, (result, details) in variants.items():
        gx, gy, z = final(result["value"], True)
        native[name] = (gx, gy, z, *spectral(gx, gy, z))
        print(name, sorted(details), flush=True)
    gx, gy = native[args.selected][:2]
    xx, yy = np.meshgrid(gx, gy)
    ref = {}
    for key, product in PRODUCTS.items():
        path, = args.grids.glob(f"Search_III_50m_{product}_2017_HeliMAG_UTM09n.*")
        data = harmonica.load_oasis_montaj_grid(path).transpose("northing", "easting").sortby(["northing", "easting"])
        ref[key] = interpolate(data.easting.values, data.northing.values, data.values, xx, yy)
    if np.nanmax(np.abs(ref["Tilt"])) < 1.58:
        ref["Tilt"] = np.rad2deg(ref["Tilt"])

    uncorrected = final(raw, axes=(gx, gy))[2]
    before = final(weighted, axes=(gx, gy))[2]
    aligned = {
        name: [interpolate(px, py, panel, xx, yy) for panel in panels]
        for name, (px, py, *panels) in native.items()
    }
    old_aligned = interpolate(old_x, old_y, old_tilt, xx, yy)
    common = np.isfinite(ref["Tilt"]) & np.isfinite(old_aligned)
    for _, _, tilt in aligned.values():
        common &= np.isfinite(tilt)
    west, south, east, north = SW
    in_sw = (xx >= west) & (xx < east) & (yy >= south) & (yy < north)
    viewport = np.ix_((gy >= south) & (gy < north), (gx >= west) & (gx < east))
    regions = {"full": np.s_[:, :], "SW": viewport}
    for northward in (False, True):
        for eastward in (False, True):
            regions[("N" if northward else "S") + ("E" if eastward else "W") + " quadrant"] = np.ix_(
                (gy >= np.median(gy)) == northward, (gx >= np.median(gx)) == eastward)
    for name, arr in {"historical": old_aligned, **{key: row[2] for key, row in aligned.items()}}.items():
        report["windows"][name] = {}
        for region, sl in regions.items():
            valid = common[sl]
            tilt, cgg = (np.where(valid, z[sl], np.nan) for z in (arr, ref["Tilt"]))
            report["windows"][name][region] = {
                "n": int(valid.sum()), "rms_deg": rms(tilt - cgg),
                "stripe_deg": stripe_rms(tilt, 50, 50, 55),
                "cgg_stripe_deg": stripe_rms(cgg, 50, 50, 55),
            }

    # Select common, broad CGG highs and lows before inspecting the candidates.
    cgg = ref["MAGge_RMI"]
    coverage = gaussian_filter(np.isfinite(cgg).astype(float), 10)
    smooth = gaussian_filter(np.nan_to_num(cgg), 10) / np.maximum(coverage, 1e-12)
    markers = []
    for zone, inside in (("SW", in_sw), ("N", yy >= np.median(gy))):
        valid = inside & (coverage > .99) & common
        for suffix, factor in (("+", 1), ("−", -1)):
            i, j = np.unravel_index(np.argmax(np.where(valid, factor * smooth, -np.inf)), smooth.shape)
            markers.append((zone + suffix, gx[j], gy[i]))
    markers.append(("K", 636772.638, 6322926.723))

    def amplitude(z, east, north):
        radius = np.hypot(xx - east, yy - north)
        core = (radius <= 500) & common & np.isfinite(before)
        ring = (radius >= 750) & (radius <= 1250) & common & np.isfinite(before)
        return float(np.nanmedian(z[core]) - np.nanmedian(z[ring]))

    left = final(weighted, True, (gx, gy))[2]
    for name, east, north in markers:
        report["anomalies"][name] = {
            "easting": east, "northing": north,
            "contrast_nt": {key: amplitude(z, east, north) for key, z in
                            {"before": left, "CGG": cgg, **{key: row[0] for key, row in aligned.items()}}.items()},
        }
    report["removed"] = {}
    removed_grids = {}
    for name, (result, _) in variants.items():
        px, py, z = final(result["removed"], axes=(gx, gy))
        removed_grids[name] = z
        valid = np.isfinite(z)
        weights = gaussian_filter(valid.astype(float), 10)
        broad = gaussian_filter(np.where(valid, z, 0), 10)
        smooth_removed = np.where(valid & (weights > .9), broad / np.maximum(weights, 1e-12), np.nan)
        report["removed"][name] = {
            "range_nt": [float(np.nanmin(z)), float(np.nanmax(z))],
            "p02_p98_nt": np.nanpercentile(z, [2, 98]).tolist(),
            "rms_nt": rms(z), "sw_rms_nt": rms(z[in_sw]),
            "smooth_rms_nt": rms(smooth_removed), "sw_smooth_rms_nt": rms(smooth_removed[in_sw]),
        }
    result = variants[args.selected][0]
    no_gradient = final(result["value"], axes=(gx, gy))[2]
    rmi, rtp, tilt = aligned[args.selected]
    for key, values in (("RMI", rmi), ("RTP", rtp), ("Tilt", tilt)):
        report["ranges"][key] = [float(np.nanmin(values)), float(np.nanmax(values))]
    (args.work / "metrics.json").write_text(json.dumps(report, ensure_ascii=False, indent=2),
                                            encoding="utf-8")
    if args.metrics_only:
        return
    np.savez_compressed(args.work / "kemess-grid.npz", x=gx, y=gy, rmi=rmi)
    output = args.output
    maps(output / "kemess-comparison-level.png", gx, gy,
         [("ave_diu_igrf", uncorrected), ("ave_diu_igrf_lev", before), ("CGG · RMI", ref["RMI"])],
         (-200, 1400), "nT")
    maps(output / "kemess-comparison-micro.png", gx, gy,
         [("ave_diu_igrf_lev", before), ("750 × 2 500 m" if args.selected == "750x2500" else args.selected, no_gradient),
          ("CGG · RMI", ref["RMI"])], (-200, 1400), "nT")
    maps(output / "kemess-comparison-grid.png", gx, gy,
         [("PCHIP", no_gradient), ("PCHIP + 25% transgrad", rmi), ("CGG · MAGge_RMI", cgg)],
         (-200, 1400), "nT")
    maps(output / "kemess-comparison-rtp.png", gx, gy,
         [("RMI", rmi), ("RTP", rtp), ("CGG · RTP", ref["RTP"])], (-500, 2100), "nT")
    maps(output / "kemess-comparison-tilt.png", gx, gy,
         [("Tilt · IDW", old_aligned), (f"Tilt · {args.selected.replace('x', ' × ')} m", tilt),
          ("CGG · Tilt", ref["Tilt"])], (-70, 70), "°", divergent=True)
    maps(output / "kemess-comparison-removed.png", gx, gy,
         [(name.replace("x", " × ") + " m", values) for name, values in removed_grids.items()],
         (-30, 30), "nT", divergent=True, markers=markers)
    maps(output / "kemess-comparison-difference.png", gx, gy,
         [(name.replace("x", " × ") + " m", np.where(common, row[2] - ref["Tilt"], np.nan))
          for name, row in aligned.items()], (-35, 35), "°", divergent=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", type=Path, required=True)
    parser.add_argument("--grids", type=Path, required=True)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--selected", choices=["750x2500", "850x2000", "900x2500"], default="750x2500")
    parser.add_argument("--metrics-only", action="store_true", help="Compare numbers without rendering figures")
    args = parser.parse_args()
    for directory in args.work, args.output:
        directory.mkdir(parents=True, exist_ok=True)
    analyze(args)


if __name__ == "__main__":
    main()
