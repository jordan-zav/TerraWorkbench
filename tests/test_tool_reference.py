"""Tool coverage, real catalog membership, stale prose and guide navigation."""

import json
from pathlib import Path
from xml.etree import ElementTree as ET

import pytest

from scripts import build_tool_reference as reference
from scripts import build_workflow_diagrams as diagrams

ROOT = Path(__file__).resolve().parents[1]


def test_reference_covers_registry_and_current_generated_markdown():
    data = reference.content()
    assert set(data["tools"]) == reference.registered_tools()
    assert sum(t.get("filter_stack", False) for t in data["tools"].values()) == 55
    for relative, expected in reference.products().items():
        assert (ROOT / relative).read_text(encoding="utf-8") == expected, relative


@pytest.mark.parametrize("locale,term", [
    ("en", "Total gradient amplitude"),
    ("es", "Amplitud del gradiente total"),
    ("pt", "Amplitude do gradiente total"),
])
def test_unified_tga_reference_uses_neutral_identity_and_explains_three_derivatives(locale, term):
    tool = reference.content()["tools"]["processing:AnalyticSignalAlgorithm"]
    assert tool["algorithm_id"] == "terraworkbench:total_gradient_amplitude"
    assert tool[locale]["name"].endswith("TGA — " + term)
    assert "sqrt(dx² + dy² + dz²)" in tool[locale]["description"]
    assert all(unit in tool[locale]["outputs"] for unit in ("nT/m", "mGal/m"))


@pytest.mark.parametrize("mutation", ["missing", "retired"])
def test_reference_rejects_uncovered_and_retired_tools(tmp_path, monkeypatch, mutation):
    data = json.loads(reference.DATA.read_text(encoding="utf-8"))
    if mutation == "missing":
        del data["tools"][next(iter(data["tools"]))]
    else:
        data["tools"]["processing:RetiredAlgorithm"] = next(iter(data["tools"].values()))
    path = tmp_path / "data.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    monkeypatch.setattr(reference, "DATA", path)
    with pytest.raises(ValueError, match="Missing entries:.*retired entries:"):
        reference.products()


def test_guides_and_manual_resolve_local_links():
    from scripts.check_documentation import local_targets
    from scripts.package_plugin import package_files
    from scripts.public_files import read_manifest

    packaged = set(package_files())
    manifest = set(read_manifest(ROOT))
    guides = ROOT / "docs/guides"
    assert set(guides.rglob("*.md")) <= packaged
    guide_metadata = set(guides.rglob("*.json"))
    offline_examples = {
        guides / "assets/potential_structure" / f"walkthrough-{name}"
        for name in ("lines.json", "profile.json", "werner.tif")
    }
    for model in ("A", "B"):
        offline_examples.update((guides / f"assets/transect/example/{model}").glob("*"))
    assert offline_examples <= packaged
    assert (guide_metadata - offline_examples).isdisjoint(packaged)
    assert {path.relative_to(ROOT).as_posix() for path in guide_metadata} <= manifest
    offline_diagrams = {
        guides / "images" / f"{locale}-workflow-{method}.svg"
        for locale in reference.LOCALES
        for method in ("overview", "magnetic", "gravity", "radiometry")
    }
    assert {path for path in packaged if guides in path.parents and path.suffix not in {".md", ".txt"}} == (
        offline_examples | offline_diagrams | {
            guides / "images" / f"{locale}-lineage-{tutorial}.svg"
            for locale in reference.LOCALES
            for tutorial in ("kemess", "altiplano", "hydraulic", "carson")
        }
    )
    for folder in (ROOT / "docs/guides", ROOT / "docs/manuals"):
        for path in folder.rglob("*.md"):
            text = path.read_text(encoding="utf-8")
            for target in local_targets(text):
                resolved = (path.parent / target).resolve()
                assert ROOT in resolved.parents and resolved.exists(), (path, target)
                if resolved.suffix.lower() in (".png", ".jpg", ".svg"):
                    assert resolved.relative_to(ROOT).as_posix() in manifest, (path, target)


def test_stage_captures_are_complete_and_provenance_matches():
    import hashlib
    records = json.loads((ROOT / "docs/guides/images/provenance.json").read_text(encoding="utf-8"))
    by_name = {r["asset"]: r for r in records}
    for locale in reference.LOCALES:
        for stage in range(1, 10):
            name = f"{locale}-stage-{stage:02}.png"
            path = ROOT / "docs/guides/images" / name
            assert hashlib.sha256(path.read_bytes()).hexdigest() == by_name[name]["sha256"]
            assert by_name[name]["stage"] == stage


def test_workflow_diagrams_are_current_localized_and_fit():
    assert diagrams.main(["--check"]) == 0
    ns = {"svg": "http://www.w3.org/2000/svg"}
    legends = {
        "en": ["Data", "Process", "Decision", "Result"],
        "es": ["Datos", "Proceso", "Decisión", "Resultado"],
        "pt": ["Dados", "Processo", "Decisão", "Resultado"],
    }
    native_titles = {
        "overview": "recipe:microlevel",
        "magnetic": "recipe:igrf",
        "gravity": "recipe:gravity_free_air",
        "radiometry": "recipe:rad_radon",
    }
    tools = json.loads(diagrams.CATALOG.read_text(encoding="utf-8"))["tools"]
    for locale, legend in legends.items():
        for method in ("overview", "magnetic", "gravity", "radiometry"):
            path = ROOT / "docs/guides/images" / f"{locale}-workflow-{method}.svg"
            svg = ET.parse(path).getroot()
            assert svg.get("{http://www.w3.org/XML/1998/namespace}lang") == locale
            assert "marker" not in path.read_text(encoding="utf-8")
            assert svg.find("svg:title", ns).text and svg.find("svg:desc", ns).text
            labels = [t.text for t in svg.findall("svg:g/svg:text", ns)]
            assert labels[1:5] == legend
            assert set(labels[5:]) <= {"en": {"Yes", "No"}, "es": {"Sí", "No"}, "pt": {"Sim", "Não"}}[locale]
            headings = set()
            for box in svg.findall("svg:g/svg:g[@data-kind]", ns):
                shape, *lines = box
                headings.add(" ".join(line.text for line in lines if line.get("font-weight") == "bold"))
                if box.get("data-kind") == "decision":
                    points = [tuple(map(int, point.split(","))) for point in shape.get("points").split()]
                    left, right = min(x for x, _ in points) + 43, max(x for x, _ in points) - 43
                    top, bottom = min(y for _, y in points), max(y for _, y in points)
                else:
                    left, top, width, height = (int(shape.get(key)) for key in ("x", "y", "width", "height"))
                    right, bottom = left + width, top + height
                for line in lines:
                    x, y, size = (int(line.get(key)) for key in ("x", "y", "font-size"))
                    half = diagrams.estimate_width(line.text, size, bold=line.get("font-weight") == "bold") / 2
                    assert size >= 15 and left + 5 <= x - half <= x + half <= right - 5, (path, line.text)
                    assert top + 4 <= y - size and y + 5 <= bottom, (path, line.text)
            names = tools[native_titles[method]]
            assert names[locale]["name"] in headings
            assert all(names[other]["name"] not in headings for other in legends if other != locale)


def test_external_guides_have_no_internal_round_labels():
    from scripts.check_image_privacy import findings
    for text in ('Round 17A', 'ronda 18B', 'Rodada 18C', 'BAS 18A', 'BAS_resample18A', 'BAS_track18A_distance'):
        assert 'internal-round-code' in findings(text)
    assert 'internal-round-code' not in findings('Flight FL-18A-1')
    for path in (ROOT / 'docs/guides').rglob('*.md'):
        assert 'internal-round-code' not in findings(path.read_text(encoding='utf-8')), path

@pytest.mark.parametrize("locale", reference.LOCALES)
@pytest.mark.parametrize("field,minimum", [("description", 1.0), ("when", 0.9), ("risk", 0.9)])
def test_tool_reference_has_specific_explanations(locale, field, minimum):
    """Count normalized prose, so case and whitespace cannot disguise repeats."""
    import math
    import unicodedata

    tools = reference.content()["tools"]
    normalized = [" ".join(unicodedata.normalize("NFC", item[locale][field]).casefold().split())
                  for item in tools.values()]
    assert len(set(normalized)) >= math.ceil(minimum * len(tools)), (locale, field)
