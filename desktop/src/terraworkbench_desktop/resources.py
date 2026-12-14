"""Resolve installed public resources and source-checkout equivalents."""

from pathlib import Path, PurePosixPath


def repository_file(relative):
    """Find a bundled resource without searching arbitrary ancestor directories."""
    path = PurePosixPath(relative)
    if path.is_absolute() or ".." in path.parts or "\\" in relative or ":" in relative:
        return None
    package = Path(__file__).resolve().parent
    bundled = package / "_resources" / path
    if bundled.exists():
        return bundled
    # Only the known src-layout checkout may supply development resources.
    root = package.parents[2]
    if (root / "desktop/pyproject.toml").is_file() and (root / "public_manifest.txt").is_file():
        source = root / path
        if source.exists():
            return source
    return None
