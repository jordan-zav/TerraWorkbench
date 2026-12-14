"""Prepare a radiometry-only CSV from the Hydraulic Geosoft bridge export."""

import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
import re

CRS = "EPSG:26910"
GEOMETRY = ("EASTING", "NORTHING", "FIDUCIAL", "TIME", "FLIGHT", "DATE")
ALTIMETRY = ("RALT", "RALT_STP", "TEMP", "BALT")
WINDOWS = ("R_POT", "R_URA", "R_THO", "R_TOT")
INSTRUMENT = ("R_LIVE", "R_COS", "R_RDN", "R_UPU")
CORRECTED = ("C_POT", "C_URA", "C_THO")
FINAL = ("F_POT", "F_URA", "F_THO", "F_TOT", "F_NADR", "F_TADR", "F_RUT", "F_RUK", "F_RTK")
FIELDS = GEOMETRY + ALTIMETRY + WINDOWS + INSTRUMENT + CORRECTED + FINAL
NULLS = {"", "*", "dummy", "na", "n/a", "null", "none", "nan"}


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def numeric_cell(value):
    value = value.strip()
    if value.casefold() in NULLS:
        return ""
    number = float(value)
    # GX uses a large negative floating-point dummy; some exports retain it.
    return value if math.isfinite(number) and number > -1e30 else ""


def prepare(source, output, *, gamma_only=False):
    """Preserve native row order and blank cells, with an optional 1 Hz view."""
    counts = dict(source_rows=0, output_rows=0, gamma_rows=0, traverse_gamma_rows=0,
                  tie_gamma_rows=0, l70040_gamma_rows=0)
    source_hash = sha256(source)
    with source.open(encoding="utf-8-sig", newline="") as stream:
        rows = csv.DictReader(stream)
        missing = set(("LINE", *FIELDS)).difference(rows.fieldnames or [])
        if missing:
            raise ValueError("Missing bridge columns: " + ", ".join(sorted(missing)))
        with output.open("x", encoding="utf-8", newline="") as target:
            writer = csv.writer(target, lineterminator="\n")
            writer.writerow(("line", "line_type", "control", "source_row", *FIELDS))
            for row_index, row in enumerate(rows, 1):
                counts["source_rows"] += 1
                line = re.fullmatch(r"([LT])(\d+)", (row["LINE"] or "").strip(), re.IGNORECASE)
                if line is None:
                    raise ValueError(f"Invalid Hydraulic line identifier at source row {row_index}")
                control = int(line[1].upper() == "T")
                values = {name: numeric_cell(row[name]) for name in FIELDS}
                live = values["R_LIVE"]
                valid = bool(live and float(live) > 0 and all(values[name] for name in WINDOWS))
                if valid:
                    counts["gamma_rows"] += 1
                    counts["tie_gamma_rows" if control else "traverse_gamma_rows"] += 1
                    counts["l70040_gamma_rows"] += int(not control and int(line[2]) == 70040)
                if gamma_only and not valid:
                    continue
                writer.writerow((int(line[2]), "tie" if control else "traverse", control, row_index, *values.values()))
                counts["output_rows"] += 1
    return {"crs": CRS, "gamma_only": gamma_only, **counts, "source_sha256": source_hash,
            "output_sha256": sha256(output)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="All-channel CSV exported from the original Hydraulic GDB")
    parser.add_argument("output", type=Path, help="New CSV path")
    parser.add_argument("--gamma-only", action="store_true", help="Keep only valid 1 Hz gamma observations")
    parser.add_argument("--summary", type=Path, help="Optionally write the JSON summary to a new file")
    args = parser.parse_args()
    if args.summary and (args.summary.exists() or args.summary.resolve() == args.output.resolve()):
        parser.error("--summary must be a new path distinct from the CSV")
    try:
        summary = prepare(args.source, args.output, gamma_only=args.gamma_only)
        report = json.dumps(summary, indent=2) + "\n"
        if args.summary:
            with args.summary.open("x", encoding="utf-8", newline="\n") as stream:
                stream.write(report)
    except (OSError, ValueError, csv.Error) as error:
        parser.exit(1, f"{error}\n")
    print(report, end="")


if __name__ == "__main__":
    main()
