"""Validate local Markdown/HTML paths, anchors and public distribution links."""

import json
from pathlib import Path
import re
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]


_DESTINATION = r'<([^>\n]+)>|([^\s)]+)'
_INLINE = re.compile(r'!?\[[^\]\n]*\]\(\s*(?:' + _DESTINATION + ')')
_DEFINITION = re.compile(r'^ {0,3}\[[^\]\n]+\]:[ \t]*(?:' + _DESTINATION + ')', re.M)
_HTML_LINK = re.compile(r"""\b(?:src|href)\s*=\s*(?:"([^"]+)"|'([^']+)')""")
_FENCED = re.compile(rf"^ {{0,3}}(~{{3,}}|{chr(96)}{{3,}})" +
                     r"[^\n]*\n.*?^ {0,3}\1[ \t]*$", re.M | re.S)


def _markdown_prose(content):
    return _FENCED.sub("", content)


def local_references(content):
    """Yield (path, fragment) pairs from relative inline, reference and HTML links."""
    prose = _markdown_prose(content)
    for pattern in (_INLINE, _DEFINITION, _HTML_LINK):
        for angled, bare in pattern.findall(prose):
            target = urlsplit(angled or bare)
            if not target.scheme and not target.netloc and (target.path or target.fragment):
                yield unquote(target.path), unquote(target.fragment)


def local_targets(content):
    """Yield decoded local paths for callers that do not check anchors."""
    return (path for path, _ in local_references(content) if path)


def markdown_anchors(content):
    prose = _markdown_prose(content)
    anchors = set(re.findall(r"""\b(?:id|name)=["']([^"']+)["']""", prose))
    headings = re.findall(r"^ {0,3}#{1,6}[ \t]+(.+?)\s*#*\s*$", prose, flags=re.M)
    headings += re.findall(r"^ {0,3}(\S[^\n]*)\n {0,3}(?:=+|-+)[ \t]*$", prose, flags=re.M)
    counts = {}
    for heading in headings:
        heading = re.sub(r"\[([^\]]+)\]\([^)]+\)|<[^>]+>",
                         lambda m: m[1] or "", heading)
        slug = re.sub(r"[^\w\s-]", "", heading.lower()).replace(" ", "-")
        number = counts.get(slug, 0)
        candidate = f"{slug}-{number}" if number else slug
        while candidate in anchors:
            number += 1
            candidate = f"{slug}-{number}"
        counts[slug] = number + 1
        anchors.add(candidate)
    return anchors


def documentation_links(root=ROOT):
    """Check every Markdown file under docs, including locally retained records."""
    root = root.resolve()
    errors, anchors = [], {}
    docs = sorted((root / "docs").rglob("*.md"))
    link_count = 0
    for path in docs:
        source = path.relative_to(root).as_posix()
        for target, fragment in local_references(path.read_text(encoding="utf-8")):
            link_count += 1
            dest = (path.parent / target).resolve() if target else path
            display = target + ("#" + fragment if fragment else "")
            if not dest.is_relative_to(root) or not dest.exists():
                errors.append(f"{source}: {display}")
            elif fragment and dest.suffix.lower() == ".md":
                if dest not in anchors:
                    anchors[dest] = markdown_anchors(dest.read_text(encoding="utf-8"))
                if fragment not in anchors[dest]:
                    errors.append(f"{source}: {display}")
    return {"documents": len(docs), "links": link_count, "errors": errors}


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
