"""Check the portable workspace SVG export and CLI entry point."""

from pathlib import PureWindowsPath
import re
from xml.etree import ElementTree

from terraworkbench_core import api


def test_render_collapses_repeated_steps_without_merging_branches():
    survey = str(PureWindowsPath("C:/", "private", "Survey.csv"))
    nodes = [
        {"id": "secret-id", "kind": "database", "title": survey},
        {"id": "first", "kind": "job", "title": "publish channels"},
        {"id": "channel", "kind": "channel", "title": "temporary"},
        {"id": "second", "kind": "job", "title": "publish channels"},
        {"id": "tilt", "kind": "filter", "title": "TDR"},
        {"id": "tga", "kind": "filter", "title": "analytic signal"},
    ]
    edges = [
        {"source": first, "target": second}
        for first, second in [("secret-id", "first"), ("first", "channel"), ("channel", "second"),
                              ("second", "tilt"), ("second", "tga")]
    ]
    graph = {"root": "secret-id", "nodes": nodes, "edges": edges}
    svg = api.lineage_graph_to_svg(graph, language="en", labels={"publish_channels": "Publish"})
    assert svg == api.lineage_graph_to_svg(graph, language="en", labels={"publish_channels": "Publish"})
    assert ElementTree.fromstring(svg).tag.endswith("}svg")
    assert "Publish" in svg and "2 steps" in svg
    assert "Tilt angle" in svg
    assert "Total gradient" in svg and "amplitude (TGA)" in svg
    assert not re.search(r"marker|foreignObject|secret-id|private|[A-Z]:\\", svg)
    assert svg.count("<polygon") == 3
    assert "2 pasos" not in api.lineage_graph_to_svg(graph, collapse=False)


def test_long_graph_wraps_at_document_width():
    nodes = [{"id": str(i), "kind": "job", "title": f"Operation {i}"} for i in range(12)]
    edges = [{"source": str(i), "target": str(i + 1)} for i in range(11)]
    graph = {"root": "0", "nodes": list(reversed(nodes)), "edges": edges}
    svg = api.lineage_graph_to_svg(graph, language="pt", collapse=False)
    root = ElementTree.fromstring(svg)
    assert int(root.attrib["width"]) <= 1400
    assert svg.index("Operation 0") < svg.index("Operation 6") < svg.index("Operation 11")
    assert svg.count("<polygon") == len(edges)
