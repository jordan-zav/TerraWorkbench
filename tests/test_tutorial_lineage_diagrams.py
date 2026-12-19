"""Verify the published tutorial diagrams without rerunning a survey."""

import json
import re
from xml.etree import ElementTree

import pytest

from scripts.build_tutorial_lineage_diagrams import IMAGES, LANGUAGES, REFERENCES, render

CHAINS = {
    "kemess": (
        ("formula port diu", "formula ave diu", "igrf", "level", "support grid",
         "microlevel", "grid survey points", "reduction to pole igrf", "tilt"),
        ("reduction to pole igrf", "butterworth lowpass", "total gradient amplitude"),
        ("reduction to pole igrf", "butterworth lowpass", "fft derivative upward"),
    ),
    "altiplano": (
        ("grid survey points", "remove planar trend", "prepare fft grid", "total gradient amplitude"),
        ("grid survey points", "reduction to equator", "prepare fft grid", "tilt"),
        ("grid survey points", "remove planar trend", "prepare fft grid", "tilt"),
        ("grid survey points", "fft derivative upward"),
    ),
    "carson": (
        ("Carson Sink · CG-5", "gravity record", "gravity free air", "gravity complete", "carson grid"),
        ("Carson Sink · CG-5", "gravity normal", "gravity free air"),
        ("carson grid", "first vertical derivative"),
        ("carson grid", "airy isostatic anomaly"),
    ),
    "hydraulic": (
        ("rad qc", "rad live", "rad background", "rad radon", "rad stripping", "rad height", "rad concentration"),
        ("rad concentration", "rad ratios point"),
        ("rad concentration", "rad ratios accumulated"),
        *(("rad concentration", f"level {element}", "radioelement ternary rgb") for element in ("k", "th", "u")),
    ),
}


@pytest.mark.parametrize("tutorial", CHAINS)
def test_tutorial_diagrams_match_recorded_graph(tutorial):
    path = REFERENCES / f"{tutorial}.json"
    manifest = path.read_text(encoding="utf-8")
    graph = json.loads(manifest)
    nodes = {node["id"]: node for node in graph["nodes"]}
    edges = {(edge["source"], edge["target"]) for edge in graph["edges"]}

    for chain in CHAINS[tutorial]:
        matching = {key for key, node in nodes.items() if node["title"] == chain[0]}
        for title in chain[1:]:
            matching = {target for source, target in edges
                        if source in matching and nodes[target]["title"] == title}
            assert matching, f"Missing recorded dependency leading to {title}"
    if tutorial == "kemess":
        settings = {node["title"]: node["parameters"] for node in nodes.values()}
        assert settings["microlevel"]["maximum_correction"] == 6
        assert settings["tilt"]["LOWPASS"] == settings["butterworth lowpass"]["WAVELENGTH"] == 500
        assert settings["butterworth lowpass"]["ORDER"] == 2
    if tutorial == "altiplano":
        assert [node["parameters"]["MAX_GAIN"] for node in nodes.values()
                if node["title"] == "reduction to pole igrf"] == [8]
        assert {node["subtitle"] for node in nodes.values() if node["title"] == "tilt"} == {
            "tilt residual", "tilt rte",
        }
    if tutorial == "hydraulic":
        settings = {node["title"]: node["parameters"] for node in nodes.values()}
        assert settings["rad height"]["reference_m"] == 110
        assert settings["rad ratios accumulated"]["radius"] == 20
        assert settings["radioelement ternary rgb"]["cell_size"] == 125
        assert settings["radioelement ternary rgb"]["pre_grid_smooth"] == "hann"
    if tutorial == "carson":
        settings = {node["title"]: node["parameters"] for node in nodes.values()}
        assert settings["gravity record"]["tide_factor"] == 1.16
        assert settings["gravity complete"]["terrain_mode"] == "station_relative"
        assert settings["gravity complete"]["density"] == 2670
        assert settings["carson grid"]["cell_size"] == 500
        assert settings["carson grid"]["blanking_distance"] == 3000
        assert settings["airy isostatic anomaly"]["reference_depth"] == 25000
        assert settings["airy isostatic anomaly"]["regional_cell_m"] == 1200
    for language in LANGUAGES:
        svg = render(tutorial, graph, language)
        assert svg == (IMAGES / f"{language}-lineage-{tutorial}.svg").read_text(encoding="utf-8")
        root = ElementTree.fromstring(svg)
        assert root.tag == "{http://www.w3.org/2000/svg}svg"
        assert int(root.attrib["width"]) <= 1400
        assert "<marker" not in svg and "marker-end" not in svg
        visible = " ".join(root.itertext())
        assert not re.search(r"(?i)([a-z]:[\\/]|file:/|\\\\|/(?:home|mnt|tmp|users)/)", visible + manifest)
        if tutorial == "carson":
            guide = IMAGES.parent / language / "carson_sink_gravity.md"
            assert f"](../images/{language}-lineage-carson.svg)" in guide.read_text(encoding="utf-8").splitlines()[2]
