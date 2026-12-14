"""Check full trilingual manuals, source references and scoped evidence."""

import hashlib
import json
from pathlib import Path, PurePosixPath
from posixpath import normpath
import re
import struct

ROOT = Path(__file__).resolve().parents[1]
MANUAL = ROOT / "docs/manuals"
LOCALES = ("es", "en", "pt")


def localized_link_errors(source, content, manifest, filenames=None):
    """Check links in a repository-relative manual or guide path."""
    from scripts.check_documentation import local_targets

    locale = source.parent.name
    names = filenames or {}
    switcher = " · ".join(
        f"[{label}](../{key}/{names.get(key, source.name)})"
        for key, label in (("en", "English"), ("es", "Español"), ("pt", "Português"))
    )
    errors = []
    seen_switcher = False
    for number, line in enumerate(content.splitlines(), 1):
        if not seen_switcher and line.strip() == switcher:
            seen_switcher = True
            continue
        # A Markdown reference definition also supplies a link destination.
        reference = re.match(r"^ {0,3}\[[^\]]+\]:\s*(<[^>]+>|\S+)", line)
        if reference:
            line = f"[reference]({reference[1]})"
        for target in local_targets(line):
            destination = PurePosixPath(normpath(f"{source.parent.as_posix()}/{target}"))
            parts = destination.parts
            location = f"{source.as_posix()}:{number}"
            if (
                parts[:2] in (("docs", "manuals"), ("docs", "guides"))
                and len(parts) > 2
                and parts[2] in LOCALES
                and parts[2] != locale
            ):
                errors.append(f"{location}: link crosses from {locale} to {parts[2]}: {target}")
            if locale != "en" and destination.name == "README.md":
                translated = destination.with_name(f"README.{locale}.md").as_posix()
                if translated in manifest:
                    errors.append(f"{location}: use {translated} instead of {target}")
    return errors


def check():
    from scripts.build_manual_reference import products
    from scripts.build_manual_figures import asset_sha256
    from scripts.build_manual_localization import product
    from scripts.check_documentation import check as check_links
    from scripts.check_documentation import local_references, markdown_anchors
    from scripts.documentation_layout import API, API_SOURCE_LOCALE
    from scripts.public_files import read_manifest

    errors = []
    manifest = set(read_manifest(ROOT))
    reference = products()
    canonical_name = f"{API_SOURCE_LOCALE}.md"
    canonical_path = (API / canonical_name).relative_to(ROOT).as_posix()
    canonical_anchors = markdown_anchors(reference[canonical_path])
    for name, expected in reference.items():
        path = ROOT / name
        if not path.is_file() or path.read_text(encoding="utf-8") != expected:
            errors.append("Outdated generated reference: " + name)
        if path.suffix == ".md" and path.name != canonical_name:
            for target, fragment in local_references(expected):
                if target == canonical_name and fragment and fragment not in canonical_anchors:
                    errors.append(f"{name}: missing API anchor {canonical_name}#{fragment}")
    record = product()
    recorded = MANUAL / "_meta/localization.json"
    if (
        not recorded.exists()
        or json.loads(recorded.read_text(encoding="utf-8")) != record
    ):
        errors.append(
            "Outdated translation/source hashes: review and regenerate localization record"
        )
    chapters = record["chapters"]
    migrations = json.loads((ROOT / "docs/path_migrations.json").read_text(encoding="utf-8"))
    navigation = {}
    for chapter in (*[item["file"] for item in chapters], "fuentes.md"):
        names = {locale: Path(migrations.get(f"docs/manuals/{locale}/{chapter}", chapter)).name
                 for locale in LOCALES}
        navigation.update({(locale, name): names for locale, name in names.items()})
    figures = 0
    for locale in LOCALES:
        localized_figures = 0
        guide = Path(f"docs/guides/{locale}/README.md")
        errors.extend(localized_link_errors(
            guide, (ROOT / guide).read_text(encoding="utf-8"), manifest
        ))
        for path in (MANUAL / locale).glob("*.md"):
            content = path.read_text(encoding="utf-8")
            names = navigation.get((locale, path.name), {})
            errors.extend(localized_link_errors(path.relative_to(ROOT), content, manifest, names))
            if any(character in content for character in (chr(96), chr(180), chr(12))):
                errors.append(
                    "Forbidden document character: " + str(path.relative_to(ROOT))
                )
            if re.search(
                r"(?<![A-Za-z])[A-Za-z]:[\\/]|C:[/]+Users/|Woodlawn|Mitchinson", content
            ):
                errors.append(
                    "Private/local case marker: " + str(path.relative_to(ROOT))
                )
            if path.name[:2].isdigit():
                if "README.md)" not in content or any(
                    f"../{key}/{names.get(key, path.name)}" not in content for key in LOCALES
                ):
                    errors.append(
                        "Missing chapter/language navigation: "
                        + str(path.relative_to(ROOT))
                    )
                localized_figures += len(
                    re.findall(r"^(?:Figura|Figure) \d+\.", content, re.M)
                )
        if localized_figures != 7:
            errors.append(
                f"Expected seven numbered figures in {locale}, got {localized_figures}"
            )
        figures += localized_figures
        assets = MANUAL / "assets" / locale
        manifest = json.loads((assets / "figuras.json").read_text(encoding="utf-8"))
        for name, expected in manifest["files"].items():
            if asset_sha256(assets / name) != expected:
                errors.append(f"Figure hash differs: {locale}/{name}")
        for path in assets.glob("*.png"):
            header = path.read_bytes()[:24]
            if (
                not header.startswith(b"\x89PNG\r\n\x1a\n")
                or min(struct.unpack(">II", header[16:24])) < 200
            ):
                errors.append("Invalid/small PNG: " + str(path.relative_to(ROOT)))
    if len(chapters) != 31:
        errors.append("Expected 31 chapters per locale")
    for chapter in chapters:
        source = chapter["versions"]["es"]
        for locale in ("en", "pt"):
            translated = chapter["versions"][locale]
            for field in (
                "source_modules",
                "external_urls",
                "images",
                "sections",
                "table_rows",
            ):
                if translated[field] != source[field]:
                    errors.append(
                        f"Translation {field} differs: {locale}/{chapter['file']}"
                    )
            if (
                translated["words"] < source["words"] * 0.5
                or translated["sections"] < source["sections"] - 1
            ):
                errors.append(
                    f"Translation appears incomplete: {locale}/{chapter['file']}"
                )
    if list(MANUAL.rglob("*.pdf")):
        errors.append("PDFs do not belong to this Markdown manual")
    examples = json.loads((MANUAL / "_meta/examples.json").read_text(encoding="utf-8"))
    for case in examples["cases"]:
        source = ROOT / case["source"]
        if (
            hashlib.sha256(source.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
            != case["source_sha256_lf"]
        ):
            errors.append("Teaching example changed since execution: " + case["id"])
    captures = json.loads((MANUAL / "_meta/captures.json").read_text(encoding="utf-8"))
    for filename, expected in captures["files"].items():
        if hashlib.sha256((ROOT / filename).read_bytes()).hexdigest() != expected:
            errors.append("Capture hash differs: " + filename)
    for filename, expected in captures["ui_sources_sha256_lf"].items():
        if (
            hashlib.sha256(
                (ROOT / filename).read_bytes().replace(b"\r\n", b"\n")
            ).hexdigest()
            != expected
        ):
            errors.append("Capture UI source changed: " + filename)
    identifiers = None
    for locale in LOCALES:
        catalog = json.loads(
            (ROOT / "docs/reference/catalogues" / locale / "qgis.json").read_text(
                encoding="utf-8"
            )
        )
        current = [entry["id"] for entry in catalog["algorithms"]]
        if len(current) != len(set(current)) or (
            identifiers is not None and current != identifiers
        ):
            errors.append("QGIS catalogue IDs differ or duplicate: " + locale)
        identifiers = current
    links = check_links()
    errors.extend(links["errors"])
    return {
        "chapters": len(chapters),
        "locales": list(LOCALES),
        "numbered_figures": figures,
        "local_links_checked": links["links"],
        "errors": errors,
    }


if __name__ == "__main__":
    import sys

    sys.path.insert(0, str(ROOT))
    report = check()
    print(json.dumps(report, ensure_ascii=False, indent=2))
    raise SystemExit(bool(report["errors"]))
