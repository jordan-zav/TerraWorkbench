"""Check guide screenshots with an existing local Tesseract; install nothing.

This is an OCR tripwire, not a substitute for visual review. Missing OCR or
failed recognition commands fail closed. No Python packages are required.
"""

import argparse
import json
from pathlib import Path
import re
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
MARKERS = (
    "jordan", "wordan", "games", "biblioteca", "faststorage",
    "devresources", "devdeliverables", "twronda", "twdocsnotebooks",
)


def findings(text):
    normalized = re.sub(r"[^a-z0-9]", "", text.lower())
    hits = [marker for marker in MARKERS if marker in normalized]
    if re.search(r"\b[A-Z]\s*:\s*[\\/]", text, re.I):
        hits.append("local-drive-path")
    if re.search(r"(?i)(?:\b(?:round|ronda|rodada)\s*1[0-9][a-c]?\b|(?<![0-9])1[0-9][A-C](?![A-Za-z0-9-]))", text):
        hits.append("internal-round-code")
    return hits


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", type=Path, nargs="*")
    parser.add_argument("--tesseract", default="tesseract")
    parser.add_argument("--tessdata-dir", type=Path)
    parser.add_argument("--output-json", type=Path)
    args = parser.parse_args()
    executable = shutil.which(args.tesseract)
    if not executable:
        parser.exit(2, "Tesseract unavailable: complete the documented visual review.\n")
    paths = args.paths or sorted(
        p for p in (ROOT / "docs/guides").rglob("*")
        if p.suffix.lower() in (".png", ".jpg", ".jpeg")
    )
    records = []
    for path in paths:
        command = [executable, str(path), "stdout", "-l", "eng", "--psm", "11"]
        if args.tessdata_dir:
            command.extend(["--tessdata-dir", str(args.tessdata_dir)])
        result = subprocess.run(command, capture_output=True, encoding="utf-8")
        if result.returncode:
            parser.exit(2, f"OCR failed for {path}: {result.stderr}\n")
        hits = findings(result.stdout)
        records.append({"path": path.as_posix(), "findings": hits})
        if hits:
            print(f"FAIL {path}: {', '.join(hits)}")
    if args.output_json:
        args.output_json.write_text(json.dumps(records, indent=2) + "\n", encoding="utf-8")
    failed = sum(bool(record["findings"]) for record in records)
    print(f"Image privacy: {len(records)} reviewed, {failed} flagged")
    raise SystemExit(1 if failed else 0)


if __name__ == "__main__":
    main()
