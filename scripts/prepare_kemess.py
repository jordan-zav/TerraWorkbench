#!/usr/bin/env python3
"""Build the Kemess tutorial CSV from Geoscience BC's Search Phase III ASCII data.

Next to the CSV the script writes a plain-text metadata file with the source,
the input checksums, the crop and decimation rules and a summary of the result.
"""

import argparse
from datetime import datetime, timezone
import hashlib
import math
import os
from pathlib import Path
from tempfile import TemporaryDirectory


SOURCE_NAMES = (
    "701503_1_MagFinal_10010_13493.xyz",
    "701503_1_MagFinal_13500_15494.xyz",
    "701503_1_MagFinal_15500_19300.xyz",
)
OUTPUT_NAME = "Kemess_SearchIII_30km_5Hz.csv"
METADATA_SUFFIX = ".metadata.txt"
X_MIN, X_MAX = 621772.638, 651772.638
Y_MIN, Y_MAX = 6307926.723, 6337926.723
CRS = "NAD83 / UTM zone 9N (EPSG:26909)"
TIE_LINES = (19005, 19300)
CITATION = (
    "CGG Canada Services Ltd. (2018). Search Project Phase III: MIDAS High Resolution "
    "Magnetic and Radiometric Survey, project 701503. Prepared for Geoscience BC Society. "
    "Geoscience BC Report 2018-02."
)
SOURCE_URL = "https://www.geosciencebc.com/projects/2017-sea02/"


def source_files(source):
    """Find each original magnetic XYZ once, including in subdirectories."""
    if not source.is_dir():
        raise ValueError("Select the folder containing the extracted magnetic XYZ files. Unzip the download first.")
    selected = {}
    for path in source.rglob("*.xyz"):
        if path.name not in SOURCE_NAMES:
            continue
        if path.name in selected:
            raise ValueError(f"Multiple copies of {path.name} found in the input.")
        selected[path.name] = path
    missing = [name for name in SOURCE_NAMES if name not in selected]
    if missing:
        raise ValueError("Missing magnetic XYZ files: " + ", ".join(missing))
    return [selected[name] for name in SOURCE_NAMES]


class HashingWriter:
    """Write bytes while computing the SHA-256 and size of the output."""

    def __init__(self, stream):
        self.stream, self.digest, self.size = stream, hashlib.sha256(), 0

    def write(self, data):
        self.digest.update(data)
        self.size += len(data)
        return self.stream.write(data)


def write_cut(source, output):
    """Stream source rows in archive order and preserve their original channel values.

    Returns a summary of the inputs and of the retained samples for the metadata file.
    """
    expected = None
    summary = {"sources": [], "lines": {"flight": set(), "tie": set()}, "dates": set(),
               "x": [math.inf, -math.inf], "y": [math.inf, -math.inf], "columns": [],
               "samples": 0}
    for entry in source_files(source):
        name = entry.name
        selected = 0
        digest = hashlib.sha256()
        print(f"Reading {name}", flush=True)
        with entry.open('rb') as stream:
            header = stream.readline()
            digest.update(header)
            fields = header.split()
            if expected is None:
                expected = fields
                if len(set(fields)) != len(fields):
                    raise ValueError(f"Duplicate columns in {name}.")
                line_i, date_i, fid_i, x_i, y_i = (
                    fields.index(field) for field in
                    (b"line", b"date", b"fiducial", b"x_nad83_9n", b"y_nad83_9n")
                )
                columns = fields + [b"date_iso", b"line_type"]
                summary["columns"] = [column.decode("ascii") for column in columns]
                output.write(b",".join(columns) + b"\n")
            elif fields != expected:
                raise ValueError(f"Column names or order differ in {name}.")
            for number, raw in enumerate(stream, start=2):
                digest.update(raw)
                row = raw.split()
                if not row:
                    continue
                if len(row) != len(fields):
                    raise ValueError(f"{name}, row {number}: unexpected number of columns.")
                try:
                    x, y = float(row[x_i]), float(row[y_i])
                    if not (X_MIN <= x <= X_MAX and Y_MIN <= y <= Y_MAX):
                        continue
                    fiducial = float(row[fid_i])
                    if not math.isfinite(fiducial) or round(fiducial * 10) % 2:
                        continue
                    line = int(row[line_i])
                    date = row[date_i]
                    if len(date) != 8 or not date.isdigit():
                        raise ValueError("invalid acquisition date")
                except ValueError as error:
                    raise ValueError(f"{name}, row {number}: {error}") from error
                iso = b"-".join((date[:4], date[4:6], date[6:]))
                kind = "tie" if TIE_LINES[0] <= line <= TIE_LINES[1] else "flight"
                output.write(b",".join(row + [iso, kind.encode("ascii")]) + b"\n")
                summary["lines"][kind].add(line)
                summary["dates"].add(iso.decode("ascii"))
                summary["x"] = [min(summary["x"][0], x), max(summary["x"][1], x)]
                summary["y"] = [min(summary["y"][0], y), max(summary["y"][1], y)]
                selected += 1
        print(f"  Retained {selected:,} rows", flush=True)
        summary["sources"].append({"name": name, "bytes": entry.stat().st_size,
                                   "sha256": digest.hexdigest(), "retained": selected})
        summary["samples"] += selected
    if not summary["samples"]:
        raise ValueError("No samples were found inside the Kemess area.")
    return summary


def metadata_text(summary, output_name, output_bytes, output_sha256, created=None):
    """Describe the source, the crop and the result in a plain-text sidecar."""
    created = created or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    dates = sorted(summary["dates"])
    lines = [
        "Kemess tutorial extract - metadata",
        "",
        f"Created (UTC): {created}",
        "Created by: scripts/prepare_kemess.py (TerraWorkbench)",
        "",
        "Source",
        f"  Citation: {CITATION}",
        "  Publisher: Geoscience BC",
        f"  Project page: {SOURCE_URL}",
        "  Package: GBCR2018-02-ASCII-Magnetics (magnetic XYZ database)",
        "  Use: follow the terms supplied by Geoscience BC with the download. Confirm",
        "  permission before redistributing the original data or this extract.",
        "",
        "Input files",
    ]
    for source in summary["sources"]:
        lines += [
            f"  {source['name']}",
            f"    bytes: {source['bytes']}",
            f"    sha256: {source['sha256']}",
            f"    retained samples: {source['retained']}",
        ]
    lines += [
        "",
        "Processing",
        f"  CRS of the crop: {CRS}, columns x_nad83_9n and y_nad83_9n",
        f"  Crop window (inclusive): easting {X_MIN:.3f} to {X_MAX:.3f} m,"
        f" northing {Y_MIN:.3f} to {Y_MAX:.3f} m (30 x 30 km)",
        "  Decimation: rows whose fiducial has an even tenth are kept (10 Hz to 5 Hz)",
        "  Order: file order and row order of the source are preserved",
        "  Values: every source channel is copied unchanged",
        "  Added column date_iso: acquisition date as YYYY-MM-DD",
        f"  Added column line_type: tie for lines {TIE_LINES[0]}-{TIE_LINES[1]}, flight otherwise",
        "",
        "Result",
        f"  File: {output_name}",
        f"  bytes: {output_bytes}",
        f"  sha256: {output_sha256}",
        f"  Samples: {summary['samples']}",
        f"  Flight lines: {len(summary['lines']['flight'])}",
        f"  Tie lines: {len(summary['lines']['tie'])}",
        f"  Acquisition dates: {dates[0]} to {dates[-1]} ({len(dates)} days)",
        f"  Easting range: {summary['x'][0]:.3f} to {summary['x'][1]:.3f} m",
        f"  Northing range: {summary['y'][0]:.3f} to {summary['y'][1]:.3f} m",
        f"  Columns ({len(summary['columns'])}): " + ", ".join(summary["columns"]),
        "",
        "Channel units and acquisition details are documented in Geoscience BC Report 2018-02.",
    ]
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path,
                        help="folder containing the three extracted magnetic XYZ files")
    parser.add_argument("-o", "--output", type=Path, default=Path(OUTPUT_NAME),
                        help=f"new CSV path (default: {OUTPUT_NAME} in the working directory); "
                             f"the metadata file is written next to it with the suffix {METADATA_SUFFIX}")
    args = parser.parse_args()
    output = args.output.resolve()
    metadata = output.with_name(output.stem + METADATA_SUFFIX)
    try:
        for path in (output, metadata):
            if path.exists():
                raise FileExistsError(f"Output already exists: {path}")
        with TemporaryDirectory(prefix=".kemess-", dir=output.parent) as directory:
            temporary = Path(directory) / OUTPUT_NAME
            with temporary.open("wb") as stream:
                writer = HashingWriter(stream)
                summary = write_cut(args.source, writer)
            temporary_metadata = Path(directory) / ("metadata" + METADATA_SUFFIX)
            temporary_metadata.write_text(
                metadata_text(summary, output.name, writer.size, writer.digest.hexdigest()),
                encoding="utf-8", newline="\n")
            for source, target in ((temporary, output), (temporary_metadata, metadata)):
                if os.name == "nt":
                    source.rename(target)
                else:
                    os.link(source, target)
    except (OSError, ValueError) as error:
        parser.exit(1, f"Error: {error}\n")
    print(f"Wrote {summary['samples']:,} samples to {output}")
    print(f"Wrote metadata to {metadata}")


if __name__ == "__main__":
    main()
