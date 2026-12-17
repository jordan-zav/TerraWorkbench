"""Reproduce the altimeter datum test and map measured clearance ratios."""

import argparse
import json
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd
import rasterio
from pyproj.transformer import TransformerGroup
from scipy.ndimage import map_coordinates

from altiplano_geodesy import geographic
from altiplano_sampling import survey
from prepare_altiplano import sha256

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.colors import BoundaryNorm, ListedColormap  # noqa: E402

DEM_CREDIT = (
    "Produced using Copernicus WorldDEM-30 © DLR e.V. 2010-2014 and © Airbus Defence "
    "and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; "
    "all rights reserved."
)


def datum_test(frame, tile):
    lon, lat = frame.LON.to_numpy(), frame.LAT.to_numpy()
    terrain = (frame.ALT_BAROM - frame.ALT_RADAR).to_numpy()
    with rasterio.open(tile) as dataset:
        elevation = dataset.read(1, masked=True).astype(float).filled(np.nan)
        inverse = ~dataset.transform

    def score(lam, phi, ground=terrain):
        col, row = inverse * (lam, phi)
        height = map_coordinates(elevation, [row - .5, col - .5], order=1, mode="constant")
        if not np.all(np.isfinite(height)) or np.any(col < .5) or np.any(row < .5) or (
                np.any(col > elevation.shape[1] - .5) or np.any(row > elevation.shape[0] - .5)):
            raise ValueError("The DEM does not cover the tested positions")
        difference = ground - height
        bias = np.median(difference)
        return dict(sigma_m=float(1.4826 * np.median(abs(difference - bias))),
                    bias_m=float(bias), correlation=float(np.corrcoef(ground, height)[0, 1]))

    scale_e = 111320 * np.cos(np.radians(17.26))
    scale_n = 110650

    def scan(indices, e0, n0, radius, step):
        x, y, z = lon[indices], lat[indices], terrain[indices]
        return min((score(x + e/scale_e, y + n/scale_n, z)["sigma_m"], e, n)
                   for e in range(e0-radius, e0+radius+1, step)
                   for n in range(n0-radius, n0+radius+1, step))

    sampled = np.arange(0, len(frame), 7)
    direction = frame.groupby("LINEID").LAT.transform(lambda a: np.sign(a.iloc[-1] - a.iloc[0]))
    groups = {"all": sampled, "northbound": sampled[direction.iloc[sampled] > 0],
              "southbound": sampled[direction.iloc[sampled] < 0],
              "controls": sampled[frame.LINEID.iloc[sampled].between(7000, 7999)]}
    shifts = {}
    for name, subset in groups.items():
        _, e, n = scan(subset, 0, 0, 900, 100)
        sigma, e, n = scan(subset, e, n, 120, 20)
        shifts[name] = dict(east_m=e, north_m=n, sigma_m=sigma, n=len(subset))
    candidates = {}
    for operation in TransformerGroup("EPSG:4248", "EPSG:4326", always_xy=True).transformers:
        if "Ballpark" in operation.description:
            continue
        lam, phi = operation.transform(lon, lat, errcheck=True)
        candidates[operation.description.split(" + ")[1]] = dict(
            east_m=float(np.median(lam - lon) * 111320 * np.cos(np.radians(17.3))),
            north_m=float(np.median(phi - lat) * 110600), **score(lam, phi))
    return dict(dem=tile.name, dem_sha256=sha256(tile), dem_credit=DEM_CREDIT,
                as_wgs84=score(lon, lat), epsg1202=score(*geographic(lon, lat)),
                candidates=candidates, free_shift=shifts)


def clearance(csv):
    data, centers = survey(csv)
    gaps = np.diff(centers)
    maximum = np.maximum(np.r_[gaps[0], gaps], np.r_[gaps, gaps[-1]])
    data["spacing"] = data.LINEID.map(pd.Series(maximum, index=centers.index))
    data["zone"] = np.where(data.spacing < 700, "500", "1000")
    data["ratio"] = data.spacing / data.ALT_RADAR
    bands = {}
    for zone, points in data.groupby("zone"):
        ratio = points.ratio
        bands[zone] = dict(lines=points.LINEID.nunique(), samples=len(points),
                           height_p05_p50_p95_m=points.ALT_RADAR.quantile([.05, .5, .95]).tolist(),
                           ratio_p50_p95=ratio.quantile([.5, .95]).tolist(),
                           percent_at_most_1=100 * float((ratio <= 1).mean()),
                           percent_above_2=100 * float((ratio > 2).mean()))
    corridor = data[data.x.between(454800, 464800) & data.y.between(8078600, 8103600)]
    return data, dict(zones=bands, corridor=dict(bounds_m=[454800, 464800, 8078600, 8103600],
                      median_height_m=float(corridor.ALT_RADAR.median()),
                      percent_above_1={zone: 100 * float((points.ratio > 1).mean())
                                       for zone, points in corridor.groupby("zone")}))


LABELS = {
    "es": ("Dispersión robusta (m)", "Ajuste horizontal libre", "Norte", "Sur", "Este", "Norte",
           "Separación / altura de radar", "Corredor magnético", "Entrada como WGS 84"),
    "en": ("Robust spread (m)", "Free horizontal fit", "Northbound", "Southbound", "Easting",
           "Northing", "Line spacing / radar clearance", "Magnetic corridor", "Input as WGS 84"),
    "pt": ("Dispersão robusta (m)", "Ajuste horizontal livre", "Norte", "Sul", "Leste", "Norte",
           "Espaçamento / altura de radar", "Corredor magnético", "Entrada como WGS 84"),
}


def figures(datum, points, output):
    for lang, labels in LABELS.items():
        fig, (bars, shifts) = plt.subplots(1, 2, figsize=(8, 3.15), layout="constrained")
        sigma = [datum[key]["sigma_m"] for key in ("as_wgs84", "epsg1202")]
        colors = ["#875249", "#206479"]
        bars.bar([labels[8], "EPSG:1202"], sigma, color=colors, width=.65)
        bars.bar_label(bars.containers[0], fmt="%.1f", padding=3)
        bars.set(ylabel=labels[0], ylim=(0, 53))
        bars.grid(axis="y", alpha=.25)
        candidates = datum["candidates"].values()
        shifts.scatter([r["east_m"] for r in candidates], [r["north_m"] for r in candidates],
                       color="#aab9bc", s=14, label="PSAD56 → WGS 84")
        for key, color, marker, label in zip(("all", "northbound", "southbound"),
                                             ("#206479", "#795123", "#584587"),
                                             ("*", "^", "v"), labels[1:4]):
            result = datum["free_shift"][key]
            shifts.scatter(result["east_m"], result["north_m"], marker=marker,
                           color=color, s=62, label=label)
        shifts.set(xlabel=f"{labels[4]} (m)", ylabel=f"{labels[5]} (m)", xlim=(-310, -125),
                   ylim=(-520, -270))
        shifts.grid(alpha=.25)
        shifts.legend(loc="upper left", fontsize=7)
        fig.savefig(output / f"altiplano-{lang}-datum.png", dpi=140)
        plt.close(fig)

        fig, ax = plt.subplots(figsize=(6.2, 4.7), layout="constrained")
        bounds = [0, 1, 2, np.inf]
        palette = ListedColormap(["#206b85", "#c58222", "#9b335e"])
        classes = np.searchsorted(bounds[1:], points.ratio, side="left")
        cloud = ax.scatter(points.x / 1000, points.y / 1000, c=classes, s=2,
                           cmap=palette, norm=BoundaryNorm([-.5, .5, 1.5, 2.5], 3),
                           linewidths=0, rasterized=True)
        ax.plot([454.8, 464.8, 464.8, 454.8, 454.8], [8078.6, 8078.6, 8103.6, 8103.6, 8078.6],
                color=".22", linewidth=.9, linestyle="--", label=labels[7])
        ax.set(xlabel=f"{labels[4]} (km)", ylabel=f"{labels[5]} (km)", aspect="equal")
        ax.ticklabel_format(style="plain", useOffset=False)
        ax.legend(loc="upper right", fontsize=8)
        bar = fig.colorbar(cloud, ax=ax, ticks=[0, 1, 2], shrink=.85, pad=.02)
        bar.ax.set_yticklabels(["≤ 1", "1–2", "> 2"])
        bar.set_label(labels[6])
        fig.savefig(output / f"altiplano-{lang}-spacing.png", dpi=160)
        plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", required=True, type=Path)
    parser.add_argument("--dem", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    args.output.mkdir(exist_ok=True)
    frame = pd.read_csv(args.csv)
    datum = datum_test(frame, args.dem)
    points, ratios = clearance(args.csv)
    figures(datum, points, args.output)
    ratios["radar_valid"] = int(frame.ALT_RADAR.notna().sum())
    ratios["radar_min_m"] = int(frame.ALT_RADAR.min())
    ratios["radar_max_m"] = int(frame.ALT_RADAR.max())
    (args.output / "altiplano-radar.json").write_text(
        json.dumps(dict(datum_test=datum, radar_clearance=ratios), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8")


if __name__ == "__main__":
    main()

