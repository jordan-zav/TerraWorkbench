"""Package resource root, independent of the UI module location."""

from pathlib import Path
from urllib.parse import quote, urlsplit

PLUGIN_ROOT = Path(__file__).resolve().parents[1]
PUBLIC_DOCS_BASE_URL = "https://github.com/jordan-zav/TerraWorkbench/blob/v1.3.0/"
IMAGE_SUFFIXES = frozenset({".png", ".jpg", ".jpeg", ".svg", ".gif", ".webp"})
INLINE_IMAGE_SUFFIXES = frozenset({".png", ".jpg", ".jpeg"})


def public_document_url(relative, manifest):
    """Return the public URL for a manifest file, or a directory of public files."""
    encoded_path = quote(relative, safe="/")
    if relative in manifest:
        if Path(relative).suffix.lower() in IMAGE_SUFFIXES:
            owner, repo, _, ref = urlsplit(PUBLIC_DOCS_BASE_URL).path.strip("/").split("/")
            return f"https://raw.githubusercontent.com/{owner}/{repo}/{ref}/{encoded_path}"
        return PUBLIC_DOCS_BASE_URL + encoded_path
    if any(entry.startswith(relative + "/") for entry in manifest):
        return PUBLIC_DOCS_BASE_URL.replace("/blob/", "/tree/") + encoded_path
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
