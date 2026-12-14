"""Public files must not carry internal project names or research material."""
from pathlib import Path
import re

import pytest

ROOT = Path(__file__).resolve().parents[1]
TEXT = {".md", ".py", ".json", ".txt", ".yml", ".yaml", ".toml", ".cff", ".cfg", ".html", ".ini"}
# Built from fragments so this file does not match itself.
INTERNAL = [
    re.compile(r"\b" + "ARC" + r"HIE\b"),
    re.compile(r"(?i)\b" + "arc" + r"hie(?:_|-(?!type\b))"),
    re.compile(r"(?i)\b" + "sandbox" + r"\s+archaeolog"),
    re.compile(r"(?i)\b" + "NG" + r"EA\b"),
    re.compile(r"(?i)\b" + "milli" + r"gan\b"),
]
INTERNAL_PREFIXES = ("docs/" + "research/", "docs/development/", "_para_borrar/", "reproducibility/")


def public_files():
    lines = (ROOT / "public_manifest.txt").read_text(encoding="utf-8").splitlines()
    return [line.strip() for line in lines if line.strip() and not line.startswith("#")]


def scan(text):
    return [pattern.pattern for pattern in INTERNAL if pattern.search(text)]


def test_manifest_excludes_internal_folders():
    leaked = [rel for rel in public_files() if rel.startswith(INTERNAL_PREFIXES) or "/_para_borrar/" in rel]
    assert not leaked, leaked


def test_public_text_has_no_internal_names():
    me = Path(__file__).resolve()
    hits = {}
    for rel in public_files():
        path = ROOT / rel
        if path.suffix.lower() not in TEXT or not path.is_file() or path.resolve() == me:
            continue
        found = scan(path.read_text(encoding="utf-8", errors="ignore"))
        if found:
            hits[rel] = found
    assert not hits, hits


@pytest.mark.parametrize("snippet", [
    "Calls from " + "ARC" + "HIE workflows",
    'adapter="' + "arc" + 'hie_magnetic"',
    "Sandbox " + "Archaeology survey",
])
def test_scanner_rejects_internal_names(snippet):
    assert scan(snippet)


def test_scanner_keeps_archie_law():
    assert not scan("Archie-type equations are not universal clay corrections.")
