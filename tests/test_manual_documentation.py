"""The full manual tracks source and separates offline text from online figures."""

from pathlib import Path

import pytest

from scripts.check_manual import check, localized_link_errors
from scripts.package_plugin import RUNTIME_DOC_FILES, package_files
from scripts.public_files import read_manifest
from ui._paths import potential_fields_reference_path

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("locale", ("en", "es", "pt"))
def test_potential_fields_reference_exists_by_locale(locale):
    path = potential_fields_reference_path(locale)

    assert path == ROOT / "docs" / "handbook" / locale / "potential_fields_reference.md"
    assert path.is_file(), path


@pytest.mark.parametrize("locale", ("en", "es", "pt"))
def test_potential_fields_reference_is_listed_for_packaging(locale):
    path = potential_fields_reference_path(locale)
    relative = path.relative_to(ROOT).as_posix()

    assert relative in RUNTIME_DOC_FILES
    assert relative in read_manifest(ROOT)


def test_svg_integrity_is_portable_and_binary_integrity_remains_exact(tmp_path):
    from scripts.build_manual_figures import asset_sha256

    unix, windows = tmp_path / "unix.svg", tmp_path / "windows.svg"
    unix.write_bytes(b"<svg>\n<text>Diagram</text>\n</svg>\n")
    windows.write_bytes(unix.read_bytes().replace(b"\n", b"\r\n"))
    assert asset_sha256(unix) == asset_sha256(windows)
    a, b = tmp_path / "a.png", tmp_path / "b.png"
    a.write_bytes(b"binary\n")
    b.write_bytes(b"binary\r\n")
    assert asset_sha256(a) != asset_sha256(b)


def test_manual_covers_current_source_and_has_no_broken_links():
    result = check()
    assert result["chapters"] == 31
    assert result["locales"] == ["es", "en", "pt"]
    assert result["numbered_figures"] == 21
    assert result["local_links_checked"] > 300
    assert not result["errors"], result["errors"]


@pytest.mark.parametrize("locale", ("es", "pt"))
def test_localized_api_keeps_editorial_notes_and_links_to_canonical_signatures(locale):
    import json

    from scripts.build_manual_reference import clean
    from scripts.check_documentation import local_references, markdown_anchors
    from scripts.documentation_layout import API, API_SOURCE_LOCALE

    canonical_name = f"{API_SOURCE_LOCALE}.md"
    canonical = (API / canonical_name).read_text(encoding="utf-8")
    localized = (API / f"{locale}.md").read_text(encoding="utf-8")
    notes = json.loads((API / "notes" / f"{locale}.json").read_text(encoding="utf-8"))

    assert all(clean(note) in localized for note in notes.values())
    assert not any(line.startswith("    ") for line in localized.splitlines())
    links = set(local_references(localized))
    anchors = markdown_anchors(canonical)
    assert (canonical_name, "") in links
    for name in notes:
        module = name.split(".", 1)[0]
        assert (canonical_name, module) in links
        assert module in anchors
    inventory = json.loads((API / "core_inventory.json").read_text(encoding="utf-8"))
    signatures = {
        "    " + clean(item["signature"])
        for module in inventory["modules"]
        for item in module["definitions"]
    }
    assert signatures
    assert signatures <= set(canonical.splitlines())


def test_only_the_language_switcher_can_link_to_other_manual_locales():
    source = Path("docs/manuals/en/sources.md")
    filenames = {"en": "sources.md", "es": "fuentes.md", "pt": "fontes.md"}
    switcher = (
        "[English](../en/sources.md) · [Español](../es/fuentes.md) · "
        "[Português](../pt/fontes.md)"
    )
    assert not localized_link_errors(source, switcher + "\n[Index](README.md)", set(), filenames)

    content = switcher + "\n[Español](../es/fuentes.md#sources)\n[ref]: ../%70t/README.md"
    assert localized_link_errors(source, content, set(), filenames) == [
        "docs/manuals/en/sources.md:2: link crosses from en to es: ../es/fuentes.md",
        "docs/manuals/en/sources.md:3: link crosses from en to pt: ../pt/README.md",
    ]


def test_manual_and_guides_require_the_matching_public_readme():
    for locale, section in (("es", "manuals"), ("pt", "guides")):
        source = Path(f"docs/{section}/{locale}/README.md")
        target = "../../../notebooks/README.md"
        localized = f"notebooks/README.{locale}.md"
        content = f"[Notebooks](<{target}#setup>)\n[Index](README.md)"
        assert not localized_link_errors(source, content, {"notebooks/README.md"})
        assert localized_link_errors(source, content, {localized}) == [
            f"{source.as_posix()}:1: use {localized} instead of {target}"
        ]
        assert not localized_link_errors(
            source, content.replace("README.md#setup", f"README.{locale}.md#setup"), {localized}
        )


def test_manual_ships_text_and_small_offline_diagrams():
    included = {path.relative_to(ROOT).as_posix() for path in package_files()}
    for locale in ("en", "es", "pt"):
        chapters = ROOT / "docs/manuals" / locale
        assert {path.relative_to(ROOT).as_posix() for path in chapters.glob("*.md")} <= included
        for name in ("arquitectura.svg", "arquitectura_compacta.svg", "linaje.svg"):
            assert f"docs/manuals/assets/{locale}/{name}" in included
    assert not any(name.startswith("docs/manuals/assets/") and not name.endswith(".svg") for name in included)


def test_packaged_markdown_images_have_public_urls_or_bundled_svg():
    from urllib.parse import quote

    from scripts.check_documentation import local_targets
    from scripts.public_files import read_manifest
    from ui._paths import INLINE_IMAGE_SUFFIXES, PUBLIC_DOCS_BASE_URL, public_inline_image_url

    manifest = set(read_manifest(ROOT))
    packaged = set(package_files())
    raw_base = PUBLIC_DOCS_BASE_URL.replace("github.com", "raw.githubusercontent.com").replace("/blob/", "/")
    count = 0
    for source in sorted(packaged):
        if source.suffix != ".md" or not source.is_relative_to(ROOT / "docs"):
            continue
        for target in local_targets(source.read_text(encoding="utf-8")):
            image = (source.parent / target).resolve()
            suffix = image.suffix.lower()
            if suffix not in INLINE_IMAGE_SUFFIXES | {".svg"}:
                continue
            relative = image.relative_to(ROOT).as_posix()
            assert image.is_file() and relative in manifest, (source, target)
            if suffix == ".svg":
                assert image in packaged, (source, target)
            else:
                assert public_inline_image_url(relative, manifest) == raw_base + quote(relative, safe="/")
                count += 1
    assert count > 700


def test_all_docs_have_valid_relative_links_and_markdown_anchors():
    from scripts.check_documentation import documentation_links
    from scripts.public_files import read_manifest

    result = documentation_links()
    public_docs = [path for path in read_manifest(ROOT)
                   if path.startswith("docs/") and path.endswith(".md")]
    assert result["documents"] >= len(public_docs)
    assert result["links"] > 4000
    assert not result["errors"], result["errors"]


def test_translation_manifest_detects_source_drift(tmp_path, monkeypatch):
    import json
    from scripts import build_manual_localization as localization

    folder = tmp_path / "manuals"
    (folder / "_meta").mkdir(parents=True)
    (folder / "_meta/coverage.json").write_text(json.dumps([{"file": "01_start.md"}]))
    for locale in localization.LOCALES:
        (folder / locale).mkdir()
        for name in ("01_start.md", "README.md", localization.SOURCE_FILES[locale]):
            (folder / locale / name).write_text("# Original\n")
    monkeypatch.setattr(localization, "MANUAL", folder)
    before = localization.product()
    (folder / "es/01_start.md").write_text("# Changed scientific convention\n")
    after = localization.product()
    assert (
        before["chapters"][0]["versions"]["es"]["sha256_lf"]
        != after["chapters"][0]["versions"]["es"]["sha256_lf"]
    )
    assert (
        before["chapters"][0]["versions"]["en"]
        == after["chapters"][0]["versions"]["en"]
    )


def test_teaching_examples_run_real_apis(tmp_path):
    from examples.manual.workspace import run as workspace
    from examples.manual.fft import run as fft
    from examples.manual.workflow import run as workflow

    database = workspace(tmp_path / "workspace")
    assert database["original_unchanged"] and database["rows"] == 400
    assert database["max_formula_error_nt"] < 1e-10
    spectrum = fft(tmp_path / "fft")
    assert spectrum["max_error"] < 1e-12
    chain = workflow(tmp_path / "workflow")
    assert chain["mt_max_resistivity_error"] < 1e-10
    assert chain["layer_max_contrast_error"] < 1e-8
