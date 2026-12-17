"""Offline figure labels, public URL scope and persistent cache behavior."""

import pytest
from pathlib import Path

try:
    from tests.manual_network_fixture import raw_docs_base
except ModuleNotFoundError:
    from manual_network_fixture import raw_docs_base
from ui import _paths
from ui.manual_images import ImageCache, figure_placeholder


@pytest.mark.parametrize("ref", ["main", "v1.2.0", "v1.3.0"])
def test_simulated_network_matches_the_packaged_documentation_ref(monkeypatch, ref):
    docs_url = f"https://github.com/jordan-zav/TerraWorkbench/blob/{ref}/"
    monkeypatch.setattr(_paths, "PUBLIC_DOCS_BASE_URL", docs_url)
    image = "docs/guides/images/figure.png"

    fixture_url = raw_docs_base(docs_url) + "guides/images/figure.png"

    assert fixture_url == _paths.public_inline_image_url(image, {image})
    assert fixture_url == f"https://raw.githubusercontent.com/jordan-zav/TerraWorkbench/{ref}/{image}"


def test_inline_image_url_uses_manifest_and_public_ref(monkeypatch):
    monkeypatch.setattr(
        _paths, "PUBLIC_DOCS_BASE_URL",
        "https://github.com/jordan-zav/TerraWorkbench/blob/v1.2.0/",
    )
    allowed = "docs/guides/images/Gravity #1.JPG"
    traversal = "docs/guides/../private.png"
    svg = "docs/manuals/assets/en/arquitectura.svg"
    outside = "assets/example.png"
    external = "https://example.com/docs/guides/image.png"
    manifest = {allowed, traversal, svg, outside, external}
    assert _paths.public_inline_image_url(allowed, manifest) == (
        "https://raw.githubusercontent.com/jordan-zav/TerraWorkbench/v1.2.0/"
        "docs/guides/images/Gravity%20%231.JPG"
    )
    for rejected in (traversal, svg, outside, external, "docs/manuals/absent.png"):
        assert _paths.public_inline_image_url(rejected, manifest) is None


def test_image_cache_hit_miss_version_and_clear(tmp_path):
    path = tmp_path / "cache" / "figures.sqlite3"
    cache = ImageCache(path, "public main", limit=10)
    assert cache.get("raw/first.png") is None
    assert not path.exists()
    cache.put("raw/first.png", b"first")
    assert ImageCache(path, "public main", limit=10).get("raw/first.png") == b"first"
    newer = ImageCache(path, "public tag", limit=10)
    assert newer.get("raw/first.png") is None
    newer.put("raw/first.png", b"other")
    newer.clear()
    assert cache.get("raw/first.png") is None
    assert newer.get("raw/first.png") is None


def test_image_cache_evicts_least_recently_read_and_rejects_oversize(tmp_path, monkeypatch):
    clock = iter(range(30))
    monkeypatch.setattr("ui.manual_images.time_ns", lambda: next(clock))
    cache = ImageCache(tmp_path / "figures.sqlite3", "public main", limit=10)
    cache.put("old", b"1234")
    cache.put("recent", b"5678")
    assert cache.get("old") == b"1234"
    cache.put("third", b"abcd")
    cache.put("oversize", b"x" * 11)
    assert cache.get("recent") is None
    assert cache.get("oversize") is None
    assert cache.get("old") == b"1234"
    assert cache.get("third") == b"abcd"


@pytest.mark.parametrize("locale,action", [
    ("en", "View online"), ("es", "Ver en línea"), ("pt", "Ver on-line"),
])
def test_offline_figure_keeps_alt_text_and_public_link(locale, action):
    url = "https://raw.githubusercontent.com/jordan-zav/TerraWorkbench/main/docs/guides/map.png"
    assert figure_placeholder(" Map & terrain ", "map.png", url, locale) == (
        f"Map & terrain · {action}", url
    )
    assert figure_placeholder("", "map.png", None, locale) == ("map.png", None)


def test_reader_svgs_avoid_markers_ignored_by_qt5():
    root = Path(__file__).resolve().parents[1]
    for folder in ("docs/manuals/assets", "docs/guides/images"):
        for path in (root / folder).rglob("*.svg"):
            assert "<marker" not in path.read_text(encoding="utf-8"), path
