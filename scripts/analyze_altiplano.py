#!/usr/bin/env python3
"""Reproduce the Altiplano tutorial QC, IGRF audit and magnetic grids."""

import argparse
from datetime import datetime
from importlib.metadata import version
import io
import json
from pathlib import Path
import sys
from zipfile import ZipFile

import numpy as np
import pandas as pd
from pyproj import Proj, Transformer
from shapely.geometry import LineString

from altiplano_geodesy import DATUM_OPERATION, GEOGRAPHIC_CRS, GRID_CRS, SOURCE_CRS, geographic, utm
from altiplano_synthetic import generate
from prepare_altiplano import AREA, prepare

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from terraworkbench_core.geomagnetism import igrf_field  # noqa: E402
from altiplano_validation import CONTROLS, validation  # noqa: E402

CENTER = (-69.34, -17.27)


def interval(values):
    return [float(np.min(values)), float(np.max(values))]


def rms(values):
    return float(np.sqrt(np.mean(np.square(values))))


def audit_original(archive, frame):
    base = f"{AREA}/data/original/0530-004"
    columns = ["LINEID", "FIDUCIAL", "YEAR", "DOY", "SECONDS", "LAT", "LON",
               "RADAR", "ALT_BAROM", "MAG_TOTOBS", "MAG_TOTCOR"]
    with ZipFile(archive) as bundle:
        with bundle.open(f"{base}.txt") as text:
            original = pd.read_csv(text, sep="\t", skiprows=1, names=columns)
        with io.TextIOWrapper(bundle.open(f"{base}.DAT"), encoding="ascii") as dat:
            header = next(dat).strip()
            # Compare the fixed-width magnetic fields independently of the
            # original line/fiducial encoding in the first thirteen positions.
            magnetic = np.array([(float(row[50:58]), float(row[58:66])) for row in dat])
        fmt = "Bolivian_Altiplano .FMT"
        matching_fmts = bundle.read(f"{AREA}/docs/{fmt}") == bundle.read(
            f"{AREA}/data/original/{fmt}"
        )
    matched = {}
    for name in set(columns).intersection(frame.columns):
        matched[name] = int(np.count_nonzero(original[name].to_numpy() == frame[name].to_numpy()))
    days = pd.to_datetime(1900 + original.YEAR, format="%Y") + pd.to_timedelta(
        original.DOY - 1, unit="D"
    )
    seconds = original.SECONDS.to_numpy()
    clock = seconds // 3600 * 10000 + seconds // 60 % 60 * 100 + seconds % 60
    matched["DATE"] = int(np.sum(days.dt.strftime("%Y%m%d").astype(int) == frame.DATE))
    matched["TIME"] = int(np.sum(clock == frame.TIME))
    return {"matching_rows_txt": matched, "matching_fields_dat": np.sum(
        magnetic == frame[["MAG_TOTOBS", "MAG_TOTCOR"]].to_numpy(), axis=0
    ).tolist(), "identical_fmt": matching_fmts, "original_header": header,
        "radar_original_m": interval(original.RADAR),
            "radar_csv_matches": bool(np.array_equal(original.RADAR, frame.ALT_RADAR))}


def geodesy(frame):
    bolivia = Transformer.from_pipeline(DATUM_OPERATION)
    frame["lon_wgs84"], frame["lat_wgs84"] = geographic(frame.LON.to_numpy(), frame.LAT.to_numpy())
    frame["x"], frame["y"] = utm(frame.lon_wgs84.to_numpy(), frame.lat_wgs84.to_numpy())
    x_direct, y_direct = utm(frame.LON.to_numpy(), frame.LAT.to_numpy())
    xc, yc = utm(*CENTER)
    corrected_center = geographic(*CENTER)
    xpc, ypc = utm(*corrected_center)
    convergence = Proj(GRID_CRS).get_factors(*corrected_center).meridian_convergence
    return dict(source_crs=SOURCE_CRS, intermediate_crs=GEOGRAPHIC_CRS, grid_crs=GRID_CRS,
                center_lonlat_psad56=CENTER, center_lonlat_wgs84=corrected_center,
                center_xy=[xpc, ypc], center_if_wgs84_xy=[xc, yc],
                center_shift_en_m=[xpc - xc, ypc - yc],
                center_shift_m=float(np.hypot(xpc - xc, ypc - yc)),
                all_shift_m=interval(np.hypot(frame.x - x_direct, frame.y - y_direct)),
                convergence_deg=convergence, datum_operation=bolivia.description,
                datum_operation_id=DATUM_OPERATION, datum_accuracy_m=bolivia.accuracy)


def model_audit(frame):
    dates = {}
    lon, lat = geographic(*CENTER)
    for day, group in frame.groupby("DATE"):
        stamp = datetime.strptime(str(day), "%Y%m%d")
        result = igrf_field(group.lon_wgs84, group.lat_wgs84, group.ALT_BAROM / 1000, stamp)
        frame.loc[group.index, "F"] = result["total_nt"]
        site = igrf_field([lon] * 3, [lat] * 3, [5.2, 5.1, 5.3], stamp)
        dates[str(day)] = {
            "rows": len(group),
            "site_F_I_D": [float(site[key][0]) for key in
                           ("total_nt", "inclination_degrees", "declination_degrees")],
            "site_F_at_5_1_and_5_3km": site["total_nt"][1:].tolist(),
        }
    frame["delta"] = frame.MAG_TOTCOR - frame.MAG_TOTOBS
    frame["bias"] = frame.delta + frame.F
    offsets = frame.groupby("LINEID").delta.transform("mean")
    clocks = frame.groupby(["DATE", "TIME"]).delta.transform("mean")
    clock_counts = frame.groupby(["DATE", "TIME"]).delta.transform("size")
    shared_clock = clock_counts > 1
    return {
        "dates": dates, "model": result["recipe"], "field_nt": interval(frame.F),
        "delta_nt": interval(frame.delta), "bias_nt": interval(frame.bias),
        "bias_mean_nt": float(frame.bias.mean()), "bias_rms_nt": rms(frame.bias - frame.bias.mean()),
        "delta_corr_neg_F": float(frame.delta.corr(-frame.F)),
        "delta_line_constant_rms_nt": rms(frame.delta - offsets),
        "delta_time_correlation_by_day": {str(day): float(group.delta.corr(group.TIME.map(
            lambda t: t // 10000 * 3600 + t // 100 % 100 * 60 + t % 100
        ))) for day, group in frame.groupby("DATE")},
        "unique_clock_day_pairs": int(frame.groupby(["DATE", "TIME"]).ngroups),
        "same_clock_residual_rms_nt": rms((frame.delta - clocks)[shared_clock]),
        "median_inline_delta_range_nt": float(frame.groupby("LINEID").delta.agg(
            lambda d: d.max() - d.min()
        ).median()),
        "line_610_delta_nt": interval(frame.loc[frame.LINEID == 610, "delta"]),
    }


def lines_and_crossings(frame):
    lines = {}
    widths = []
    same_positions = 0
    nonadvancing_fiducials = 0
    for key, data in frame.groupby("LINEID"):
        xy = data[["x", "y"]].to_numpy()
        step = np.linalg.norm(np.diff(xy, axis=0), axis=1)
        widths.extend(step)
        same_positions += int(np.sum(step == 0))
        nonadvancing_fiducials += int(np.sum(np.diff(data.FIDUCIAL) <= 0))
        distance = np.r_[0.0, np.cumsum(step)]
        azimuth = float(np.degrees(np.arctan2(*(xy[-1] - xy[0]))) % 180)
        lines[int(key)] = LineString(xy), distance, data, azimuth
    production = {key: line for key, line in lines.items() if key < 7000}
    ties = {key: line for key, line in lines.items() if key >= 7000}
    center = np.median(frame[["x", "y"]], axis=0)
    azimuth = np.median([line[3] for line in production.values()])
    a = np.radians(azimuth)
    cross_direction = np.array([np.cos(a), -np.sin(a)])
    baseline = LineString([center - 40000 * cross_direction, center + 40000 * cross_direction])
    spans = []
    for line, *_ in production.values():
        point = line.intersection(baseline)
        if point.geom_type == "Point" and not point.is_empty:
            spans.append(baseline.project(point))
    spacing = np.diff(np.sort(spans))
    crossings = []
    for prod, (line, dist, data, _) in production.items():
        for tie, (control, cdist, cdata, _) in ties.items():
            hit = line.intersection(control)
            if hit.geom_type != "Point" or hit.is_empty:
                continue
            along, across = line.project(hit), control.project(hit)
            if min(along, dist[-1] - along, across, cdist[-1] - across) < 50:
                continue
            diffs = [np.interp(along, dist, data[channel]) -
                     np.interp(across, cdist, cdata[channel])
                     for channel in ("MAG_TOTOBS", "MAG_TOTCOR")]
            crossings.append((prod, tie, hit.x, hit.y, *diffs))
    cross = pd.DataFrame(crossings, columns=["line", "tie", "x", "y", "obs", "cor"])
    return lines, cross, {
        "production": len(production), "tie_candidates": len(ties),
        "production_azimuth_deg": float(azimuth),
        "tie_azimuth_deg": float(np.median([line[3] for line in ties.values()])),
        "sample_median_m": float(np.median(widths)),
        "sample_p01_p99_m": np.percentile(widths, [1, 99]).tolist(),
        "sample_max_m": float(max(widths)), "zero_steps": same_positions,
        "nonadvancing_fiducials": nonadvancing_fiducials,
        "spacing_median_m": float(np.median(spacing)), "central_spacing_count": len(spacing),
        "spacing_small_median_m": float(np.median(spacing[spacing < 700])),
        "spacing_large_median_m": float(np.median(spacing[spacing >= 700])),
        "spacing_small_count": int(np.sum(spacing < 700)),
        "spacing_large_count": int(np.sum(spacing >= 700)),
        "crossings_count": len(cross), "cross_obs_rms_nt": rms(cross.obs),
        "cross_cor_rms_nt": rms(cross.cor), "cross_delta_rms_nt": rms(cross.cor - cross.obs),
        "cross_cor_abs_p95_nt": float(np.quantile(abs(cross.cor), .95)),
        "cross_cor_abs_median_nt": float(np.median(abs(cross.cor))),
        "cross_cor_max_abs_nt": float(max(abs(cross.cor))),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path,
                        help="New directory for derived tutorial products")
    args = parser.parse_args()
    args.output.mkdir()
    source = args.output / "0530-004.csv"
    hashes = prepare(args.archive, source)
    frame = pd.read_csv(source)
    original = audit_original(args.archive, frame)
    geodetic = geodesy(frame)
    model = model_audit(frame)
    _, crossings, qc = lines_and_crossings(frame)
    synthetic = args.output / "syn.npz"
    generate(frame[~frame.LINEID.isin(CONTROLS)], synthetic)
    crossings.to_csv(args.output / "crossings.csv", index=False)
    survey = dict(bounds_lon=interval(frame.LON), bounds_lat=interval(frame.LAT),
                  height_barom_m=interval(frame.ALT_BAROM),
                  duplicate_line_fid=int(frame.duplicated(["LINEID", "FIDUCIAL"]).sum()))
    frame.loc[frame.LINEID == 610, ["FIDUCIAL", "delta", "F", "bias"]].to_csv(
        args.output / "profile.csv", index=False
    )
    report = dict(hashes=hashes, original=original, geodesy=geodetic, model=model,
                  survey=survey, qc=qc,
                  validation=validation(frame, synthetic, args.output),
                  software={name: version(name) for name in
                            ("numpy", "pandas", "pyproj", "ppigrf", "scipy", "shapely")})
    text = json.dumps(report, indent=2, allow_nan=False) + "\n"
    (args.output / "metrics.json").write_text(text, encoding="utf-8")
    print(text, end="")


if __name__ == "__main__":
    main()
