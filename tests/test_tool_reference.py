"""Tool coverage, real catalog membership, stale prose and guide navigation."""

import json
from pathlib import Path

import pytest

from scripts import build_tool_reference as reference

ROOT = Path(__file__).resolve().parents[1]


def test_reference_covers_registry_and_current_generated_markdown():
    data = reference.content()
    assert set(data["tools"]) == reference.registered_tools()
    assert sum(t.get("filter_stack", False) for t in data["tools"].values()) == 55
    for relative, expected in reference.products().items():
        assert (ROOT / relative).read_text(encoding="utf-8") == expected, relative


@pytest.mark.parametrize("locale,term", [
    ("en", "Total gradient amplitude (analytic signal)"),
    ("es", "Amplitud del gradiente total (señal analítica)"),
    ("pt", "Amplitude do gradiente total (sinal analítico)"),
])
def test_unified_tga_reference_uses_neutral_identity_and_explains_three_derivatives(locale, term):
    tool = reference.content()["tools"]["processing:AnalyticSignalAlgorithm"]
    assert tool["algorithm_id"] == "terraworkbench:total_gradient_amplitude"
    assert tool[locale]["name"].endswith("TGA / AS — " + term)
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
    from scripts.package_plugin import PLUGIN_FILES, package_files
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
    allowed_images = {
        path for folder in ("potential_structure", "transect")
        for path in (guides / "assets" / folder).glob("*.png")
    } | {ROOT / name for name in PLUGIN_FILES if name.startswith("docs/guides/images/")
         and name.endswith(".png")}
    assert {path for path in packaged if guides in path.parents and path.suffix not in {".md", ".txt"}} == (
        offline_examples | allowed_images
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
    assert (ROOT / "docs/guides/images/workflow.svg").read_text(encoding="utf-8") == (ROOT / "docs/guides/images/workflow_stages.svg").read_text(encoding="utf-8")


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
