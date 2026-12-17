
"""Check directional artefacts and support of the QGIS Altiplano derivatives."""

import argparse
import hashlib
import json
from pathlib import Path
import sys

import matplotlib
import matplotlib.pyplot as plt
from matplotlib.colors import LightSource, ListedColormap  # noqa: E402
import numpy as np  # noqa: E402
import rasterio  # noqa: E402
from scipy.ndimage import distance_transform_edt  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from terraworkbench_core.spectral import (  # noqa: E402
    apply_spectrum, apply_transfer, finish_fft_grid, frequency_grid, magnetic_field_transform,
    prepare_fft_grid, tilt_from_prepared_grid,
)

from altiplano_sampling import survey, wide_zone  # noqa: E402
from altiplano_validation import CELL  # noqa: E402

matplotlib.use("Agg")

LANGUAGES = {
    "es": ("Antes", "Después", "Este (km)", "Norte (km)", "Campo residual",
           "Relieve sombreado", "Primera derivada vertical", "Amplitud del gradiente total, TGA",
           "RTP sin límite efectivo · inestabilidad", "Comparación de filtros · Altiplano 0530-004",
           "Diagnóstico antes y después · Altiplano 0530-004",
           "1000 y 500 m entre líneas · rumbo de vuelo 30°", "Brillo"),
    "en": ("Before", "After", "Easting (km)", "Northing (km)", "Residual field",
           "Shaded relief", "First vertical derivative", "Total gradient amplitude, TGA",
           "Effectively uncapped RTP · instability", "Filter comparison · Altiplano 0530-004",
           "Before and after · Altiplano 0530-004",
           "1000 and 500 m flight-line spacing · flight heading 30°", "Brightness"),
    "pt": ("Antes", "Depois", "Leste (km)", "Norte (km)", "Campo residual",
           "Relevo sombreado", "Primeira derivada vertical", "Amplitude do gradiente total, TGA",
           "RTP sem limite efetivo · instabilidade", "Comparação de filtros · Altiplano 0530-004",
           "Diagnóstico antes e depois · Altiplano 0530-004",
           "1000 e 500 m entre linhas · rumo de voo de 30°", "Brilho"),
}


def require(condition):
    """Stop when a capture or product check does not hold."""
    if not condition:
        raise RuntimeError("Altiplano check failed; see the calling line.")


def raster(path):
    with rasterio.open(path) as grid:
        return grid.read(1, masked=True).astype(float).filled(np.nan), grid.profile.copy()


def p95(values):
    return float(np.nanpercentile(abs(values), 95))


def rms(values):
    return float(np.sqrt(np.nanmean(values**2)))


def vertical(values):
    prepared, state = prepare_fft_grid(values, 1, 75, 100)
    _, _, radial = frequency_grid(prepared.shape, CELL, CELL)
    return finish_fft_grid(apply_spectrum(np.fft.fft2(prepared), -radial), state, False)


def nearest(values):
    indices = distance_transform_edt(~np.isfinite(values), return_distances=False, return_indices=True)
    return values[tuple(indices)]


def map_extent(profile, values):
    west, south, east, north = rasterio.transform.array_bounds(*values.shape, profile["transform"])
    return np.array([west, east, south, north]) / 1000


def data_window(mask, extent, margin=1.0):
    """Axis limits around the mapped cells, in kilometres."""
    rows, columns = np.where(mask)
    west, east, south, north = extent
    dx, dy = (east - west) / mask.shape[1], (north - south) / mask.shape[0]
    return (west + columns.min() * dx - margin, west + (columns.max() + 1) * dx + margin,
            north - (rows.max() + 1) * dy - margin, north - rows.min() * dy + margin)


def draw_map(ax, values, extent, title, labels, limits, cmap, window=None):
    image = ax.imshow(values, extent=extent, interpolation="nearest", cmap=cmap,
                      vmin=limits[0], vmax=limits[1])
    ax.set(xlabel=labels[2], ylabel=labels[3])
    if window is not None:
        ax.set(xlim=window[:2], ylim=window[2:])
    ax.set_title(title, fontsize=10.5)
    ax.set_facecolor("#e9edef")
    ax.tick_params(labelsize=8)
    return image


def channel_figure(run, output, metrics):
    """Draw the IGRF comparison on the corrected geographic coordinates."""
    frame = np.genfromtxt(run / "profile.csv", delimiter=",", names=True)
    bias = metrics["model"]["bias_mean_nt"]
    fig, ax = plt.subplots(figsize=(8.8, 3.7), layout="constrained")
    ax.plot(frame["FIDUCIAL"], frame["delta"], color="#136883", label="MAG_TOTCOR − MAG_TOTOBS")
    ax.plot(frame["FIDUCIAL"], bias - frame["F"], linestyle="--", color="#994821",
            label=f"{bias:.2f} nT − IGRF-14 F")
    ax.set(xlabel="FIDUCIAL (1)", ylabel="Δ (nT)", title="0530-004 · LINEID 610")
    ax.legend()
    ax.grid(alpha=0.2)
    fig.savefig(output / "altiplano-channel.png", dpi=140)
    plt.close(fig)





FIGURE_TEXT = {
    "es": ("Mínima curvatura", "Cúbico natural", "Sintético conocido",
           "Mismas líneas, campo sintético y dato real", "Diferencia > RMS de control",
           "Ángulo Tilt", "Dipolo inducido, inclinación −7,96°", "Distancia norte a la fuente (km)",
           "Dato real", "Fuente"),
    "en": ("Minimum curvature", "Natural cubic", "Known synthetic field",
           "Same flight lines, synthetic field and real data", "Difference > control RMS",
           "Tilt angle", "Induced dipole, inclination −7.96°", "Distance north of source (km)",
           "Real data", "Source"),
    "pt": ("Mínima curvatura", "Cúbica natural", "Campo sintético conhecido",
           "Mesmas linhas, campo sintético e dado real", "Diferença > RMS de controle",
           "Ângulo Tilt", "Dipolo induzido, inclinação −7,96°", "Distância norte da fonte (km)",
           "Dado real", "Fonte"),
}


def shade(values, direction):
    light = LightSource(azdeg=direction, altdeg=45)
    return np.where(np.isfinite(values),
                    light.hillshade(nearest(values), vert_exag=12, dx=CELL, dy=CELL), np.nan)


def zone_line(ax, mask, extent):
    west, east, south, north = extent
    x = np.linspace(west, east, mask.shape[1], endpoint=False) + (east-west)/mask.shape[1]/2
    y = np.linspace(north, south, mask.shape[0], endpoint=False) - (north-south)/mask.shape[0]/2
    ax.contour(x, y, mask, levels=[.5], colors="white", linewidths=1.8)
    ax.contour(x, y, mask, levels=[.5], colors="black", linewidths=.9, linestyles="dashed")


def comparison_figures(grids, new, profile, interior, wide, thresholds, output):
    extent = map_extent(profile, new["residual"])
    old = grids["minimum"][::-1]
    old = np.where(np.isfinite(old), prepare_fft_grid(old, 1, 0, 0)[0], np.nan)
    shared = np.isfinite(old) & np.isfinite(new["residual"])
    window = data_window(shared, extent)
    angle = new["tilt-residual"]
    masked_angle = np.where(interior & ~wide & (new["tga"] > thresholds), angle, np.nan)
    masked_count = int(np.count_nonzero(interior & ~wide & (new["tga"] <= thresholds)))
    for lang, labels in LANGUAGES.items():
        names = FIGURE_TEXT[lang]
        fig, axes = plt.subplots(2, 2, figsize=(10.2, 8), layout="constrained")
        for axes_row, direction in zip(axes, (30, 120)):
            for axis, field, name in zip(axes_row, (old, new["residual"]), names[:2]):
                draw_map(axis, np.where(shared, shade(field, direction), np.nan), extent,
                         f"{name} · {direction}°", labels, (0, 1), "gray", window)
                zone_line(axis, wide, extent)
        fig.savefig(output / f"altiplano-{lang}-qc.png", dpi=130)
        plt.close(fig)

        fig = plt.figure(figsize=(12.3, 8.4), layout="constrained")
        layout = fig.add_gridspec(2, 6)
        axes = [fig.add_subplot(layout[0, :3]), fig.add_subplot(layout[0, 3:])]
        axes.extend(fig.add_subplot(layout[1, i:i+2]) for i in (0, 2, 4))
        specs = [
            (new["residual"], labels[4], "nT", "RdBu_r", interior),
            (new["rte"], "RTE", "nT", "RdBu_r", interior),
            (new["1vd"], labels[6], "nT/m", "RdBu_r", interior & ~wide),
            (new["tga"], labels[7], "nT/m", "viridis", interior & ~wide),
            (masked_angle, names[5], "°", "RdBu_r", interior & ~wide),
        ]
        field_limit = max(p95(new[key][interior]) for key in ("residual", "rte"))
        for axis, (values, title, unit, cmap, allowed) in zip(axes, specs, strict=True):
            data = np.where(allowed, values, np.nan)
            lim = 90 if unit == "°" else field_limit if unit == "nT" else p95(data)
            image = draw_map(axis, data, extent, title, labels,
                             (0 if cmap == "viridis" else -lim, lim), cmap, window)
            zone_line(axis, wide, extent)
            fig.colorbar(image, ax=axis, orientation="horizontal", shrink=.72, pad=.05,
                         aspect=27, label=unit)
        fig.savefig(output / f"altiplano-{lang}-filters.png", dpi=140)
        plt.close(fig)
    return masked_angle, masked_count


def origin_figure(grids, synthetic, new, profile, wide, centers, output):
    sx, sy = grids["sx"], grids["sy"]
    extent = map_extent(profile, new["residual"])
    syn_extent = np.array([sx[0]-CELL/2, sx[-1]+CELL/2, sy[0]-CELL/2, sy[-1]+CELL/2]) / 1000
    syn_zone = wide_zone(sx[None], sy[::-1, None], centers)
    synthetic_window = (441, 462, 8084, 8109)
    real_window = (445, 475, 8076, 8107)
    with np.load(synthetic) as source:
        true_vd = -source["d1"][::-1]
    known = [grids[f"synthetic_{key}"][::-1] for key in ("minimum", "cubic")]
    common = np.isfinite(known[0]) & np.isfinite(known[1])
    synthetic_panels = [np.where(common, values, np.nan)
                        for values in (true_vd, *(vertical(z) for z in known))]
    real_panels = [shade(grids[key][::-1], 120) for key in ("minimum", "cubic")]
    for lang, labels in LANGUAGES.items():
        names = FIGURE_TEXT[lang]
        fig = plt.figure(figsize=(10, 7.9), layout="constrained")
        layout = fig.add_gridspec(4, 3, height_ratios=(1, .042, 1, .042))
        for col, (values, title) in enumerate(zip(synthetic_panels, (names[2], names[0], names[1]))):
            ax = fig.add_subplot(layout[0, col])
            top = draw_map(ax, values, syn_extent, title, labels, (-.16, .16), "RdBu_r", synthetic_window)
            zone_line(ax, syn_zone, syn_extent)
        fig.colorbar(top, cax=fig.add_subplot(layout[1, 1]), orientation="horizontal").set_label("nT/m")
        for col, (values, title) in enumerate(zip((*real_panels, real_panels[1]), (*names[:2], names[4]))):
            ax = fig.add_subplot(layout[2, col])
            bottom = draw_map(ax, values, extent, title, labels, (0, 1), "gray", real_window)
            if col == 2:
                ax.imshow(np.where(grids["disagreement"][::-1], 1., np.nan), extent=extent,
                          interpolation="nearest", cmap=ListedColormap(["#f57c00"]), vmin=0, vmax=1)
            zone_line(ax, wide, extent)
        fig.colorbar(bottom, cax=fig.add_subplot(layout[3, 1]),
                     orientation="horizontal").set_label(f"{labels[5]} · 120°")
        fig.suptitle(names[3])
        fig.savefig(output / f"altiplano-{lang}-origin.png", dpi=145)
        plt.close(fig)


def dipole_figure(output):
    axis = np.arange(-16000, 16001, CELL)
    x, y = np.meshgrid(axis, axis)
    depth = 1000.
    inc = -7.96
    inclination = np.deg2rad(inc)
    radius2 = x*x + y*y + depth**2
    projection = y*np.cos(inclination) - depth*np.sin(inclination)
    field = 100 * depth**3 * (3 * projection**2 / radius2 - 1) / radius2**1.5
    prepared, state = prepare_fft_grid(field, 1, 75, 100)
    frequencies = frequency_grid(prepared.shape, CELL, CELL)
    response = magnetic_field_transform(*frequencies, inc, 0, 0, 0, inc, 0, 100)
    rte = apply_transfer(prepared, response)
    angles = [finish_fft_grid(tilt_from_prepared_grid(z, *frequencies, CELL, CELL,
                                                      central_xy=True, positive_down=True), state, False)
              for z in (prepared, rte)]
    mid = axis.size // 2
    line = np.abs(axis) <= 3500
    for lang, names in FIGURE_TEXT.items():
        fig, plot = plt.subplots(figsize=(7.8, 3.6), layout="constrained")
        plot.axvline(0, color="0.3", linestyle=":", label=names[9])
        plot.axhline(0, color="0.65", linewidth=.8)
        for angle, label in zip(angles, (LANGUAGES[lang][4], "RTE")):
            plot.plot(axis[line]/1000, angle[mid, line], label=label, linewidth=1.8)
        plot.set(xlabel=names[7], ylabel=f"{names[5]} (°)", ylim=(-95, 95), title=names[6])
        plot.legend(loc="upper right", ncol=3)
        fig.savefig(output / f"altiplano-{lang}-dipole.png", dpi=140)
        plt.close(fig)
    return dict(source_depth_m=depth, inclination_deg=inc, positive_vertical="down",
                residual_at_source_deg=float(angles[0][mid, mid]),
                rte_at_source_deg=float(angles[1][mid, mid]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--host", type=Path, required=True)
    parser.add_argument("--synthetic", type=Path, required=True)
    parser.add_argument("--sampling", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--revision", type=Path, required=True)
    args = parser.parse_args()
    folder = args.host / "es"
    metrics = json.loads((args.run / "metrics.json").read_text(encoding="utf-8"))
    keys = ("residual", "rte", "rtp8", "rtp", "1vd", "tga", "tilt-residual", "tilt-rte")
    products = {key: raster(folder / f"{key}.tif")[0] for key in keys}
    grid, profile = raster(folder / "mag_totcor.tif")
    support = np.isfinite(grid)
    require(all(np.array_equal(np.isfinite(values), support) for values in products.values()))
    interior = distance_transform_edt(np.pad(support, 1))[1:-1, 1:-1] * CELL > 4500
    spread = {key: p95((products[key] - raster(folder / f"{key}-50.tif")[0])[interior])
              for key in keys if key != "residual"}
    metrics["filters"] = dict(padding_percent=[75, 50], interior_distance_m=4500,
                              interior_cells=int(interior.sum()), p95_change=spread)
    sampling = json.loads(args.sampling.read_text(encoding="utf-8"))
    _, centers = survey(args.run / "0530-004.csv")
    t = profile["transform"]
    x = t.c + CELL * (np.arange(grid.shape[1]) + .5)
    y = t.f - CELL * (np.arange(grid.shape[0]) + .5)
    wide = wide_zone(x[None], y[:, None], centers)
    with np.load(args.run / "validation-grids.npz") as grids:
        metrics["dipole"] = dipole_figure(args.output)
        masked_angle, masked_count = comparison_figures(
            grids, products, profile, interior, wide, sampling["tilt_threshold_nt_per_m"], args.output)
        origin_figure(grids, args.synthetic, products, profile, wide, centers, args.output)
    channel_figure(args.run, args.output, metrics)
    metrics["sampling"] = sampling
    metrics["filters"]["tilt_horizontal_method"] = "central finite differences"
    metrics["filters"]["tilt_masked_low_tga_cells"] = masked_count
    metrics["filters"]["tilt_mapped_cells"] = int(np.isfinite(masked_angle).sum())

    # Native cell size, both light azimuths, and the unmasked diagnostic.
    reviews = {"residual": np.where(interior, products["residual"], np.nan),
               "rte": np.where(interior, products["rte"], np.nan),
               "tilt-masked": masked_angle, "tilt-unmasked": products["tilt-residual"]}
    reviews.update({key: np.where(interior & ~wide, products[key], np.nan) for key in ("1vd", "tga")})
    with np.load(args.run / "validation-grids.npz") as grids, np.load(args.synthetic) as synthetic:
        reviews.update({
            "origin-known-1vd": -synthetic["d1"][::-1],
            "origin-minimum-1vd": vertical(grids["synthetic_minimum"][::-1]),
            "origin-cubic-1vd": vertical(grids["synthetic_cubic"][::-1]),
            "origin-real-minimum": grids["minimum"][::-1] - np.nanmedian(grids["minimum"]),
            "origin-real-cubic": products["residual"],
        })
    for key, values in reviews.items():
        lim = 90 if key.startswith("tilt") else p95(values)
        low, cmap = (0, "viridis") if key == "tga" else (-lim, "RdBu_r")
        plt.imsave(args.revision / f"altiplano-{key}-native.png", values, cmap=cmap, vmin=low, vmax=lim)
        for direction in (30, 120):
            source = nearest(values) / lim
            light = LightSource(azdeg=direction, altdeg=45)
            shaded = light.hillshade(source, vert_exag=1250, dx=CELL, dy=CELL)
            plt.imsave(args.revision / f"altiplano-{key}-light-{direction}.png",
                       np.where(np.isfinite(values), shaded, np.nan), cmap="gray", vmin=0, vmax=1)

    metrics["interface"] = json.loads((args.host / "core-interface.json").read_text(encoding="utf-8"))
    metrics["synthetic_reference_sha256"] = hashlib.sha256(args.synthetic.read_bytes()).hexdigest()
    path = args.output / "altiplano-metrics.json"
    path.write_text(json.dumps(metrics, indent=2, ensure_ascii=False, allow_nan=False) + "\n",
                    encoding="utf-8")


if __name__ == "__main__":
    main()

