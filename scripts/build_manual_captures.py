"""Regenerate capture hashes, retaining the union of supplied Git records.

Run after capture_documentation.py and the relevant offscreen UI smokes.
Hashes describe the checked-out sources; they are not field validation.
"""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
RECORD = "docs/manuals/_meta/captures.json"


def build(records):
    result = dict(records[0])
    for key in ("files", "ui_sources_sha256_lf", "source_sha256"):
        names = sorted({name for record in records for name in record.get(key, {})})
        result[key] = {}
        for name in names:
            path = (ROOT / name).resolve()
            if not path.is_relative_to(ROOT):
                raise ValueError(f"Capture source outside checkout: {name}")
            data = path.read_bytes()
            if key == "ui_sources_sha256_lf":
                data = data.replace(b"\r\n", b"\n")
            result[key][name] = hashlib.sha256(data).hexdigest()
    result["scope"] = " ".join(dict.fromkeys(record["scope"] for record in records))
    return json.dumps(result, ensure_ascii=False, indent=2) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--merge-ref", action="append", default=[])
    parser.add_argument("--file", action="append", default=[])
    parser.add_argument("--ui-source", action="append", default=[])
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.merge_ref:
        records = [json.loads(subprocess.check_output(
            ["git", "show", f"{ref}:{RECORD}"], cwd=ROOT, encoding="utf-8"
        )) for ref in args.merge_ref]
    else:
        records = [json.loads((ROOT / RECORD).read_text(encoding="utf-8"))]
    if args.file or args.ui_source:
        records.append({"files": dict.fromkeys(args.file), "ui_sources_sha256_lf": dict.fromkeys(args.ui_source),
                        "scope": records[0]["scope"]})
    content = build(records)
    if args.check:
        if (ROOT / RECORD).read_text(encoding="utf-8") != content:
            raise SystemExit("Capture record is stale")
    else:
        (ROOT / RECORD).write_text(content, encoding="utf-8")
    print("Capture record OK")


if __name__ == "__main__":
    main()
