"""Package resource root, independent of the UI module location."""

from functools import lru_cache
import json
from pathlib import Path
from urllib.parse import quote, urlsplit

PLUGIN_ROOT = Path(__file__).resolve().parents[1]
PUBLIC_DOCS_BASE_URL = "https://github.com/jordan-zav/TerraWorkbench/blob/v1.4.4/"
IMAGE_SUFFIXES = frozenset({".png", ".jpg", ".jpeg", ".svg", ".gif", ".webp"})
INLINE_IMAGE_SUFFIXES = frozenset({".png", ".jpg", ".jpeg"})


def potential_fields_reference_path(locale: str) -> Path:
    """Return the bundled scientific reference for a supported locale."""
    return PLUGIN_ROOT / "docs" / "handbook" / locale / "potential_fields_reference.md"


@lru_cache(maxsize=1)
def _published_paths(ref):
    path = PLUGIN_ROOT / "docs" / f"published_paths_{ref}.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}


def public_document_url(relative, manifest):
    """Return the public URL for a manifest file, or a directory of public files."""
    if relative in manifest:
        owner, repo, _, ref = urlsplit(PUBLIC_DOCS_BASE_URL).path.strip("/").split("/")
        published = _published_paths(ref).get(relative, relative)
        encoded_path = quote(published, safe="/")
        if Path(relative).suffix.lower() in IMAGE_SUFFIXES:
            return f"https://raw.githubusercontent.com/{owner}/{repo}/{ref}/{encoded_path}"
        return PUBLIC_DOCS_BASE_URL + encoded_path
    if any(entry.startswith(relative + "/") for entry in manifest):
        return PUBLIC_DOCS_BASE_URL.replace("/blob/", "/tree/") + quote(relative, safe="/")
    return None


def public_inline_image_url(relative, manifest):
    """Resolve only manifest-listed PNG and JPEG documentation images."""
    path = Path(relative)
    if (
        path.parts[:2] in (("docs", "manuals"), ("docs", "guides"))
        and ".." not in path.parts
        and path.suffix.lower() in INLINE_IMAGE_SUFFIXES
        and relative in manifest
    ):
        return public_document_url(relative, manifest)
    return None
