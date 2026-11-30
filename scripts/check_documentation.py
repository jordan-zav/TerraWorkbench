"""Validate local Markdown/HTML targets across the public documentation tree."""

import json
from pathlib import Path
import re
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]


def local_targets(content):
    """Yield decoded local paths from Markdown links and HTML attributes."""
    targets = re.findall(r"!?\[[^\]\n]*\]\(([^)\n]+)\)", content)
    targets += re.findall(r'(?:src|href)="([^"]+)"', content)
    for target in targets:
        target = target.strip().strip("<>")
        url = urlsplit(target)
        if not url.scheme and not url.netloc and url.path:
            yield unquote(url.path)


def runtime_public_links(root=ROOT):
    """Find omitted destinations reachable from the ZIP's integrated Markdown."""
    from scripts.package_plugin import package_files
    from scripts.public_files import read_manifest
    from ui._paths import public_document_url

    packaged = {path.relative_to(ROOT).as_posix() for path in package_files()}
    manifest = set(read_manifest(root))
    links = {}
    for relative in sorted(packaged):
        if not relative.startswith("docs/") or not relative.endswith(".md"):
            continue
        for target in local_targets((root / relative).read_text(encoding="utf-8")):
            path = (root / relative).parent / target
            destination = path.resolve().relative_to(root).as_posix()
            if destination not in packaged:
                links[destination] = public_document_url(destination, manifest)
    return links


def check():
    from scripts.public_files import read_manifest

    errors = []
    count = 0
    manifest = set(read_manifest(ROOT))
    paths = {ROOT / relative for relative in manifest if relative.endswith(".md")}
    for path in sorted(paths):
        content = path.read_text(encoding="utf-8")
        if any(character in content for character in (chr(96), chr(180), chr(12), chr(65533))):
            errors.append(f"{path.relative_to(ROOT).as_posix()}: forbidden document character")
        for target in local_targets(content):
            local = (path.parent / target).resolve()
            count += 1
            permitted = ROOT in local.parents and (
                local.relative_to(ROOT).as_posix() in manifest
                or any(p.startswith(local.relative_to(ROOT).as_posix().rstrip("/") + "/") for p in manifest)
            )
            if not local.exists() or not permitted:
                errors.append(f"{path.relative_to(ROOT).as_posix()}: {target}")
    migrations = json.loads(
        (ROOT / "docs/path_migrations.json").read_text(encoding="utf-8")
    )
    for old, new in migrations.items():
        if new not in manifest or not (ROOT / new).exists():
            errors.append(f"Migration {old}: missing {new}")
    runtime_links = {} if errors else runtime_public_links()
    errors.extend(f"No public plugin URL for {path}" for path, url in runtime_links.items() if not url)
    return {"documents": len(paths), "links": count, "runtime_public_links": len(runtime_links), "errors": errors}


if __name__ == "__main__":
    import sys
    sys.path.insert(0, str(ROOT))
    report = check()
    print(json.dumps(report, ensure_ascii=False, indent=2))
    raise SystemExit(bool(report["errors"]))
