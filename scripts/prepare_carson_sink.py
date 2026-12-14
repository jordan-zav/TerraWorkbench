#!/usr/bin/env python3
"""Prepare the public Carson Sink CG-5 data and an optional USGS 3DEP DEM."""

import argparse
from collections import Counter, defaultdict
import csv
from datetime import date, datetime, timedelta, timezone
import hashlib
import io
import json
import math
from pathlib import Path
from tempfile import mkdtemp
from zipfile import BadZipFile, ZipFile

SOURCE_URL = "https://gdr.openei.org/submissions/361"
ARCHIVE_SHA256 = "1dc1c901434dcd1c4beebd41f45167a9c6093ae20daef631e41058f76e00bc55"
ROOT = "CarsonSink_Gravity_Study_2013/New_2013_Survey/Data"
PRINCIPAL = f"{ROOT}/Gravity_principal_facts/13023_UNR_CarsonSink_Gravity_2013.csv"
DAILY = f"{ROOT}/Daily_gravity_readings/CG5_"
CRS = "EPSG:26911"
EPOCH = datetime(2013, 5, 1, tzinfo=timezone.utc)
GX_FIELDS = (
    "Station", "Type", "Date", "Time", "X", "Y", "NAVD88", "WGS84_E_HT_M_",
    "Height", "SD", "Reading", "ETC", "TideCorr",
)
# Approximate EPSG:26911 position from the 1973 station sheet (assumed NAD27,
# transformed from EPSG:4267). The two heights are separate estimates.
BASE_9 = (349079.7694577844, 4373186.410320636, 1208.0, 1184.0)
ANCHORS = {"9": 979730.770, "9000": 979731.801, "9003": 979746.656, "9203": 979703.400}
PUBLISHED = {
    "Gravity": "published_gravity_mgal",
    "FreeAir": "published_faa_mgal",
    "SBG_267": "published_sba_b_mgal",
    "CBG_267": "published_cba_mgal",
    "TC_100": "published_tc_density1_mgal",
    "CurvCor_100": "published_curv_density1_mgal",
}
OCCUPATION_FIELDS = (
    "station_id", "circuit_id", "time_s", "utc", "x", "y", "grid_x", "grid_y",
    "ground_m", "ellipsoid_m", "instrument_height_m", "reading_mgal", "meter_at_mark_mgal",
    "weight_error_mgal", "published_tide_down_mgal", "instrument_tide_down_mgal",
    *PUBLISHED.values(),
)
REFERENCE_FIELDS = ("station_id", "x", "y", "ground_m", "occupation_count", *PUBLISHED.values())
OCCUPATIONS = "CarsonSink_CG5_occupations.csv"
REFERENCE = "CarsonSink_CG5_published.csv"


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def number(value):
    if value is None or value.strip() in ("", "*", "None"):
        return None
    result = float(value)
    return result if math.isfinite(result) else None


def reader(stream, fields, name):
    rows = csv.DictReader(stream)
    if not set(fields) <= set(rows.fieldnames or ()):
        raise ValueError(f"Missing columns in {name}: {sorted(set(fields) - set(rows.fieldnames or ()))}")
    return rows


def read_reference(payload):
    with io.StringIO(payload.decode("utf-8-sig"), newline="") as stream:
        for _ in range(5):
            stream.readline()
        rows = reader(stream, ("/Station", "Source", "Date", "Time", *PUBLISHED), PRINCIPAL)
        matched = {}
        for row in rows:
            if not row["Source"].startswith("CG5_"):
                continue
            stamp = datetime.fromisoformat(
                row["Date"].replace("/", "-") + "T" + row["Time"]
            ).replace(tzinfo=timezone.utc) + timedelta(hours=7)
            key = (row["Source"], row["/Station"].strip(), int((stamp - EPOCH).total_seconds()))
            if key in matched:
                raise ValueError(f"Duplicate principal-facts key: {key}")
            matched[key] = {name: number(row[field]) for field, name in PUBLISHED.items()}
        return matched


def acquisition_date(circuit):
    token = circuit.split("_")[-1]
    months = ("January", "February", "March", "April", "May", "June", "July",
              "August", "September", "October", "November", "December")
    return date(int(token[-4:]), months.index(token[2:-4]) + 1, int(token[:2]))


def occupation_rows(gx_files, reference):
    retained, omitted = [], Counter()
    seen = set()
    for path in sorted(gx_files):
        circuit = path.stem.split("_BASE")[0]
        day = acquisition_date(circuit)
        with path.open(encoding="utf-8-sig", newline="") as stream:
            for row in reader(stream, GX_FIELDS, path.name):
                station = row["Station"].strip()
                if not station.isdecimal():
                    raise ValueError(f"Invalid station ID in {path.name}: {station!r}")
                time, year = (number(row[field]) for field in ("Time", "Date"))
                if year is None or time is None or not 0 <= time < 24:
                    raise ValueError(f"Invalid clock in {path.name}, station {station}")
                measured_day = date(2013, 1, 1) + timedelta(days=round((year - 2013) * 365))
                if measured_day != day:
                    raise ValueError(f"Date disagrees with circuit {circuit}: {measured_day}")
                stamp = datetime.combine(day, datetime.min.time(), timezone.utc)
                stamp += timedelta(hours=7, seconds=round(time * 3600))
                seconds = int((stamp - EPOCH).total_seconds())
                key = circuit, station, seconds
                if key in seen:
                    raise ValueError(f"Duplicate occupation: {key}")
                seen.add(key)
                coords = BASE_9 if station == "9" else tuple(
                    number(row[field]) for field in ("X", "Y", "NAVD88", "WGS84_E_HT_M_")
                )
                if None in coords:
                    omitted[station] += 1
                    continue
                x, y, ground, ellipsoid = coords
                reading, height, sd = (number(row[field]) for field in ("Reading", "Height", "SD"))
                if None in (reading, height, sd) or sd < 0:
                    raise ValueError(f"Invalid reading, sensor height or uncertainty: {key}")
                field_station = station not in ANCHORS and int(station) < 9000
                published_tide = number(row["TideCorr"])
                instrument_tide = number(row["ETC"])
                retained.append({
                    "station_id": station, "circuit_id": circuit, "time_s": seconds,
                    "utc": stamp.isoformat(), "x": x, "y": y,
                    "grid_x": x if field_station else None, "grid_y": y if field_station else None,
                    "ground_m": ground, "ellipsoid_m": ellipsoid,
                    "instrument_height_m": height, "reading_mgal": reading,
                    "meter_at_mark_mgal": reading + 0.3086 * height,
                    "weight_error_mgal": max(sd, 0.02),
                    "published_tide_down_mgal": -published_tide if published_tide is not None else None,
                    "instrument_tide_down_mgal": -instrument_tide if instrument_tide is not None else None,
                    **reference.get(key, {}),
                })
    return retained, omitted


def station_reference(occupations):
    """Average matched published rows by field station, in numeric ID order."""
    groups = defaultdict(list)
    for row in occupations:
        if row["grid_x"] is not None and row.get("published_cba_mgal") is not None:
            groups[row["station_id"]].append(row)
    for station, rows in sorted(groups.items(), key=lambda item: int(item[0])):
        result = {"station_id": station, "occupation_count": len(rows)}
        for name in ("x", "y", "ground_m", *PUBLISHED.values()):
            values = [row[name] for row in rows if row.get(name) is not None]
            result[name] = math.fsum(values) / len(values) if values else None
        yield result


def export_gx(archive, members, folder, gx_root):
    """Read the exact survey members with the optional Geosoft GX runtime."""
    from geosoft import gxapi
    from geosoft.gxpy import gdb, gx

    folder.mkdir()
    user = folder / "gx-user"
    user.mkdir()
    with gx.GXpy(redist_override=True, redist_dir=str(gx_root), suppress_progress=True,
                 user_dir=str(user), temp_dir=str(folder)):
        for member in members:
            raw = folder / Path(member).name
            raw.write_bytes(archive.read(member))
            with gdb.Geosoft_gdb(db=gxapi.GXDB.open_read_only(str(raw), "SUPER", "")) as db:
                available = set(db.list_channels())
                with raw.with_suffix(".csv").open("x", encoding="utf-8", newline="") as stream:
                    writer = csv.writer(stream, lineterminator="\n")
                    writer.writerow(GX_FIELDS)
                    for line in db.list_lines(False):
                        columns = {name: db.read_channel(line, name)[0].tolist()
                                   for name in GX_FIELDS if name in available}
                        size = len(columns["Station"])
                        writer.writerows(zip(*(columns.get(name, [None] * size) for name in GX_FIELDS),
                                             strict=True))


def prepare_dem(source, target, bounds):
    """Copy or window the first band on its native metre grid. Never reproject heights."""
    import numpy as np
    import rasterio
    from rasterio.windows import Window, from_bounds

    with rasterio.open(source) as dem:
        if dem.crs is None or dem.crs.to_epsg() != 26911:
            raise ValueError(f"Expected NAD83 / UTM 11N, got {dem.crs}.")
        datum = dem.tags().get("VERTICAL_REFERENCE")
        if datum and datum.strip().upper() != "NAVD88":
            raise ValueError(f"Expected NAVD88 elevations, got {datum}.")
        if dem.units[0] and dem.units[0].strip().lower() not in ("m", "metre", "meter", "metres", "meters"):
            raise ValueError(f"Expected DEM heights in metres, got {dem.units[0]}.")
        t = dem.transform
        if not (t.a > 0 and t.e < 0 and t.b == t.d == 0 and math.isclose(t.a, -t.e)):
            raise ValueError("DEM must be north-up with square metre cells.")
        if bounds is None:
            window = Window(0, 0, dem.width, dem.height)
        else:
            left, bottom, right, top = bounds
            if not (dem.bounds.left <= left < right <= dem.bounds.right
                    and dem.bounds.bottom <= bottom < top <= dem.bounds.top):
                raise ValueError("Crop bounds must be inside the DEM.")
            cut = from_bounds(*bounds, transform=t)
            x0, y0 = math.floor(cut.col_off), math.floor(cut.row_off)
            x1, y1 = math.ceil(cut.col_off + cut.width), math.ceil(cut.row_off + cut.height)
            window = Window(x0, y0, x1 - x0, y1 - y0)
        if window.width * window.height > 250_000:
            raise ValueError("Choose a crop of at most 250,000 DEM cells.")
        heights = dem.read(1, window=window, masked=True)
        if np.ma.getmaskarray(heights).any() or not np.isfinite(heights).all():
            raise ValueError("The DEM window contains missing or nonfinite cells.")
        profile = dict(driver="GTiff", width=int(window.width), height=int(window.height),
                       transform=dem.window_transform(window), dtype=heights.dtype, count=1, crs=CRS)
        with rasterio.open(target, "w", **profile) as output:
            output.write(heights, 1)
            output.set_band_unit(1, "m")
            output.update_tags(VERTICAL_REFERENCE="NAVD88")
        return {"name": target.name, "sha256": sha256(target), "width": profile["width"],
                "height": profile["height"], "cell_m": t.a, "bounds": list(dem.window_bounds(window)),
                "vertical_reference": "NAVD88"}


def write_csv(path, fields, rows):
    with path.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    return {"name": path.name, "rows": len(rows), "sha256": sha256(path)}


def prepare(archive, destination, *, gx_csv=None, gx_root=None, dem=None, bounds=None):
    archive_hash = sha256(archive)
    if archive_hash != ARCHIVE_SHA256:
        raise ValueError(f"Unexpected survey ZIP SHA-256: {archive_hash}")
    with ZipFile(archive) as source:
        members = sorted(name for name in source.namelist()
                         if name.startswith(DAILY) and name.endswith(".gdb"))
        expected = {Path(name).stem + ".csv" for name in members}
        if len(members) != 19 or len(expected) != len(members):
            raise ValueError("Expected 19 unique daily CG-5 databases.")
        principal = source.read(PRINCIPAL)
        if gx_csv is None:
            if gx_root is None:
                raise ValueError("Supply --gx-root or --gx-csv.")
            folder = Path(mkdtemp(prefix="carson-gx-"))
            gx_csv = folder / "export"
            export_gx(source, members, gx_csv, gx_root)
    gx_files = sorted(gx_csv.glob("CG5_*.csv"))
    if {path.name for path in gx_files} != expected:
        raise ValueError("The daily CSV names must match the 19 CG-5 GDB names in the archive.")
    published = read_reference(principal)
    occupations, omitted = occupation_rows(gx_files, published)
    references = list(station_reference(occupations))
    if not occupations or not references:
        raise ValueError("No matched Carson field stations.")
    destination.mkdir(parents=True, exist_ok=False)
    summary = {
        "source": SOURCE_URL, "archive_sha256": archive_hash, "crs": CRS,
        "orthometric_height": "NAVD88", "utc_epoch": EPOCH.isoformat(),
        "principal_facts_sha256": hashlib.sha256(principal).hexdigest(),
        "daily_gx_csv": {path.name: sha256(path) for path in gx_files},
        "raw_occupations": len(occupations) + sum(omitted.values()),
        "occupations": len(occupations),
        "stations": len({row["station_id"] for row in occupations}),
        "circuits": len({row["circuit_id"] for row in occupations}),
        "omitted_by_station": dict(omitted),
        "matched_published_occupations": sum(row.get("published_gravity_mgal") is not None
                                             for row in occupations),
        "fixed_bases_mgal": ANCHORS,
        "outputs": [
            write_csv(destination / OCCUPATIONS, OCCUPATION_FIELDS, occupations),
            write_csv(destination / REFERENCE, REFERENCE_FIELDS, references),
        ],
    }
    if dem is not None:
        summary["dem_input_sha256"] = sha256(dem)
        summary["outputs"].append(prepare_dem(dem, destination / "CarsonSink_3DEP_NAVD88.tif", bounds))
    (destination / "CarsonSink_CG5.summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n"
    )
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, help="Official CarsonSink_Gravity_Study_2013.zip")
    parser.add_argument("-o", "--output", type=Path, required=True, help="New output directory")
    gx = parser.add_mutually_exclusive_group(required=True)
    gx.add_argument("--gx-root", type=Path, help="Geosoft GX redistributable directory")
    gx.add_argument("--gx-csv", type=Path, help="Optional existing CSV exports of the 19 daily GDBs")
    parser.add_argument("--dem", type=Path, help="3DEP GeoTIFF in EPSG:26911 with NAVD88 elevations")
    parser.add_argument("--dem-bounds", type=float, nargs=4, metavar=("W", "S", "E", "N"))
    args = parser.parse_args()
    if args.dem_bounds and args.dem is None:
        parser.error("--dem-bounds requires --dem")
    try:
        summary = prepare(args.archive, args.output, gx_csv=args.gx_csv, gx_root=args.gx_root,
                          dem=args.dem, bounds=args.dem_bounds)
    except (BadZipFile, ImportError, KeyError, OSError, ValueError) as error:
        parser.exit(2, f"{error}\n")
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
