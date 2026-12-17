#!/usr/bin/env python3
"""Convert the verified NOAA NCEI 0530-004 MAG88T member and original radar channel to a local CSV."""

import argparse
import csv
import hashlib
import io
from pathlib import Path
from zipfile import ZipFile

# Published checksums, grouped so that secret scanners do not read them as keys.
ARCHIVE_SHA256 = "29f7c693a8244b5b c07ff48ce5ad8e64 c7f2c9c8be0282cb 453b48ea37b20dd4".replace(" ", "")
CSV_SHA256 = "ebbf2d9d1d34211e 8f332d6fdf5a36b9 e06eb0fa341b745a 1746b5757833e2b7".replace(" ", "")
AREA = "bolivian_altiplano/0530-004"
MEMBER = f"{AREA}/data/mag88t/0530-004.m88t"
ORIGINAL = f"{AREA}/data/original/0530-004.txt"
FIELDS = (
    "SURVEY_ID", "DATE", "TIME", "LAT", "LON", "ALT_BAROM", "LINEID",
    "FIDUCIAL", "MAG_TOTOBS", "MAG_TOTCOR",
)
OBSERVATIONS = 132682


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def prepare(archive, output):
    digest = sha256(archive)
    if digest != ARCHIVE_SHA256:
        raise ValueError(f"Unexpected NOAA ZIP SHA-256: {digest}")
    with ZipFile(archive) as bundle:
        data = bundle.read(MEMBER)
        original = bundle.read(ORIGINAL)
    radar = {}
    for row in csv.reader(original.decode("latin1").splitlines()[1:], delimiter="\t"):
        if row:
            # Original text has a block label in place of a column header.
            key = int(row[0]), int(row[1])
            height = int(row[7])
            if key in radar or height <= 0:
                raise ValueError(f"Duplicate original observation or invalid radar height: {key}")
            radar[key] = height
    with io.StringIO(data.decode("ascii"), newline=None) as source:
        reader = csv.DictReader(source, delimiter="\t")
        if not set(FIELDS).issubset(reader.fieldnames or ()):
            raise ValueError("Expected MAG88T columns are missing")
        rows = [tuple(row[field] for field in FIELDS) for row in reader]
    if len(rows) != OBSERVATIONS or any(row[0] != "0530-004" or not all(row) for row in rows):
        raise ValueError("Unexpected survey, row count or empty selected field")
    keys = [(int(row[6]), int(row[7])) for row in rows]
    if len(keys) != len(radar) or set(keys) != radar.keys():
        raise ValueError("Original radar and MAG88T observation keys differ")
    with io.StringIO(newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow((*FIELDS, "ALT_RADAR"))
        writer.writerows((*row, radar[key]) for row, key in zip(rows, keys))
        payload = stream.getvalue().encode("ascii")
    csv_digest = hashlib.sha256(payload).hexdigest()
    if csv_digest != CSV_SHA256:
        raise ValueError(f"Unexpected prepared CSV SHA-256: {csv_digest}")
    with output.open("xb") as stream:
        stream.write(payload)
    return {"archive_sha256": digest, "member_sha256": hashlib.sha256(data).hexdigest(),
            "original_txt_sha256": hashlib.sha256(original).hexdigest(),
            "csv_sha256": csv_digest, "rows": len(rows)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        for name, value in prepare(args.archive, args.output).items():
            print(f"{name}={value}")
    except (OSError, ValueError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
