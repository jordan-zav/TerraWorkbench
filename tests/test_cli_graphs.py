"""Headless JSON CLI coverage for graphs, survey lineage and rendering."""

import json
from pathlib import Path

import numpy as np
import pytest

from terraworkbench_core import api, cli, color_ramps, provenance, rendering


RECIPE = Path("sample_data/workflows/gravity_layer.json")
OPERATION = "potential.layer_response"


def _run_json(capsys, *args):
    assert cli.main([str(arg) for arg in args]) == 0
    return json.loads(capsys.readouterr().out)


def _write_json(path, payload, *, encoding="utf-8"):
    path.write_text(json.dumps(payload, allow_nan=False), encoding=encoding)
    return path


def test_public_lineage_api():
    assert api.build_workspace_lineage_graph is provenance.build_workspace_lineage_graph
    assert api.filter_workspace_lineage_graph is provenance.filter_workspace_lineage_graph
    assert {"build_workspace_lineage_graph", "filter_workspace_lineage_graph"} <= set(api.__all__)


def test_public_rendering_api():
    for implementation, names in (
        (color_ramps, ("list_color_ramps", "load_georamp_recipe", "apply_color_ramp")),
        (rendering, ("render_magnetogram", "render_stacked_profiles", "render_map")),
    ):
        for name in names:
            assert name in api.__all__
            assert getattr(api, name) is getattr(implementation, name)


def test_ramps(capsys):
    assert _run_json(capsys, "ramps") == {"ramps": api.list_color_ramps()}


def test_render_magnetogram_json(capsys, tmp_path):
    source = _write_json(tmp_path / "grid.json", {
        "values": [[-3, 0], [None, 7]],
        "x_axis": [10, 20],
        "y_axis": [30, 40],
        "metadata": {"survey": "Synthetic grid"},
    }, encoding="utf-8-sig")
    output = tmp_path / "magnetogram.png"
    args = ("render", "magnetogram", str(source), "--output", str(output),
            "--title", "Magnetic anomaly", "--units", "nT", "--contours", "--dpi", "90",
            "--no-frame")
    result = _run_json(capsys, *args)
    assert result == {
        "path": str(output), "format": "png", "width_px": 720, "height_px": 450,
        "vmin": pytest.approx(-2.88), "vmax": pytest.approx(6.72),
        "ramp": "classic_geophysics", "crs": None, "hillshade": False,
        "method": "equal_area", "preset": None, "units": "nT",
    }
    saved = output.read_bytes()
    assert saved.startswith(b"\x89PNG\r\n\x1a\n")
    assert cli.main(list(args)) == 4
    captured = capsys.readouterr()
    assert captured.out == ""
    assert json.loads(captured.err)["error"] == "FileExistsError"
    assert output.read_bytes() == saved


@pytest.mark.parametrize("action", ["magnetogram", "map"])
def test_render_hillshade_angles(capsys, tmp_path, monkeypatch, action):
    source = _write_json(tmp_path / "grid.json", {
        "values": [[0, 1], [2, 12]], "x_axis": [10, 20], "y_axis": [30, 40],
    })
    output = tmp_path / "shaded.svg"
    shade = rendering._shade
    calls = []

    def capture_shade(rgba, data, x, y, azimuth_deg, altitude_deg):
        calls.append((azimuth_deg, altitude_deg))
        shade(rgba, data, x, y, azimuth_deg, altitude_deg)

    monkeypatch.setattr(rendering, "_shade", capture_shade)
    assert cli.main([
        "render", action, str(source), "--output", str(output),
        "--hillshade", "--azimuth", "45", "--altitude", "35",
    ]) == 0
    assert json.loads(capsys.readouterr().out)["hillshade"] is True
    assert calls == [(45.0, 35.0)]
    assert "(sun-shaded)" in output.read_text(encoding="utf-8")


@pytest.mark.parametrize(
    "action,stretch,method",
    [("magnetogram", [], "equal_area"), ("magnetogram", ["--stretch", "linear"], "linear"),
     ("map", [], "linear"), ("map", ["--stretch", "equal_area"], "equal_area")],
)
def test_render_stretch(capsys, tmp_path, action, stretch, method):
    source = _write_json(tmp_path / "grid.json", {
        "values": [[0, 1], [2, 12]], "x_axis": [10, 20], "y_axis": [30, 40],
    })
    output = tmp_path / "grid.svg"
    _run_json(capsys, "render", action, source, "--output", output, *stretch)
    svg = output.read_text(encoding="utf-8")
    label = method.replace("_", " ")
    assert "GeoRamp:" in svg and f"({label})" in svg


def test_render_profiles_npz(capsys, tmp_path):
    source = tmp_path / "profiles.npz"
    np.savez(source, distance=[0, 10, 20], series=[[1, -3, 4], [2, 3, 0]])
    output = tmp_path / "profiles.svg"
    result = _run_json(capsys, "render", "profiles", source, "--output", output,
                       "--xlabel", "Station (m)", "--ylabel", "Amplitude (nT)")
    assert result["format"] == "svg"
    assert result["width_px"] is None
    assert (result["vmin"], result["vmax"]) == (-3, 4)
    svg = output.read_text(encoding="utf-8")
    assert "<svg" in svg
    assert "Station (m)" in svg and "Amplitude (nT)" in svg


def test_render_map_with_georamp_recipe(capsys, tmp_path):
    source = tmp_path / "grid.npz"
    np.savez(source, values=[[-2, 0], [1, 5]], x_axis=[10, 20], y_axis=[30, 40])
    recipe = _write_json(tmp_path / "ramp.json", {
        "format": "georamp-recipe",
        "version": 1,
        "ramp": "blue_white_red",
        "method": "linear",
        "render": "continuous",
        "invert": False,
        "band": 1,
        "bins": 39,
        "sigma": 2,
        "shift_log": False,
        "compact_legend": False,
        "manual_limits": [-10, 10],
    })
    output = tmp_path / "map.pdf"
    result = _run_json(capsys, "render", "map", source, "--output", output,
                       "--ramp", "terrain", "--georamp-recipe", recipe, "--hillshade")
    assert result["format"] == "pdf"
    assert result["ramp"] == "blue_white_red"
    assert (result["vmin"], result["vmax"]) == (-10, 10)
    assert output.read_bytes().startswith(b"%PDF-")


def test_render_rejects_invalid_npz(capsys, tmp_path):
    source = tmp_path / "invalid.npz"
    source.write_bytes(b"not an NPZ archive")
    output = tmp_path / "map.png"
    assert cli.main(["render", "map", str(source), "--output", str(output)]) == 2
    captured = capsys.readouterr()
    assert captured.out == "" and not output.exists()
    assert "Invalid NPZ" in json.loads(captured.err)["message"]


def test_info(capsys):
    summary = _run_json(capsys, "info")
    assert set(summary) == {"distribution", "version", "api", "operations"}
    assert summary["distribution"] == "terraworkbench"

    info = _run_json(capsys, "info", "--operation", OPERATION)
    assert info == {
        "operation": api.operation_signature_ports(OPERATION),
        "info": api.operation_info(OPERATION),
    }


def test_graph_ports(capsys):
    ports = _run_json(capsys, "graph", "ports", OPERATION)
    assert ports["id"] == OPERATION
    assert "predicted" in ports["known_outputs"]
    assert any(port["name"] == "values" and port["required"] for port in ports["inputs"])


def test_graph_inspect_recipe(capsys):
    graph = _run_json(capsys, "graph", "inspect-recipe", RECIPE)
    assert graph["order"] == ["response", "recover"]
    edge, = graph["edges"]
    assert (edge["source"], edge["target"], edge["output_path"]) == (
        "response", "recover", ["predicted"],
    )


def test_graph_compile(capsys, tmp_path):
    plan = json.loads(RECIPE.read_text(encoding="utf-8"))
    plan["steps"][0]["parameters"]["values"] = {"$array": "values"}
    recipe_path = _write_json(tmp_path / "input.json", plan)
    graph = _run_json(capsys, "graph", "inspect-recipe", recipe_path)
    graph["nodes"].reverse()
    graph_path = _write_json(tmp_path / "graph.json", graph)
    output = tmp_path / "recipe.json"
    assert _run_json(capsys, "graph", "compile", graph_path) == plan
    assert _run_json(capsys, "graph", "compile", graph_path, "--output", output) == plan
    saved = output.read_bytes()
    assert json.loads(saved) == plan
    assert b'\n  "steps": [' in saved

    assert cli.main(["graph", "compile", str(graph_path), "--output", str(output)]) == 4
    assert capsys.readouterr().out == ""
    assert output.read_bytes() == saved
    missing_parent = tmp_path / "missing" / "recipe.json"
    assert cli.main(["graph", "compile", str(graph_path), "--output", str(missing_parent)]) == 4
    assert not missing_parent.parent.exists()


def test_graph_compile_rejects_cycles(capsys, tmp_path):
    graph = _run_json(capsys, "graph", "inspect-recipe", RECIPE)
    graph["edges"].append({
        "kind": "result",
        "source": "recover",
        "target": "response",
        "output_path": ["recovered"],
        "param_path": ["values"],
    })
    graph_path = _write_json(tmp_path / "cycle.json", graph)
    output = tmp_path / "recipe.json"
    assert cli.main(["graph", "compile", str(graph_path), "--output", str(output)]) == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "cycle" in json.loads(captured.err)["message"].lower()
    assert not output.exists()


def test_graph_inspect_run(capsys, tmp_path):
    run = _run_json(capsys, "run", RECIPE, "--output", tmp_path)
    inspection = _run_json(capsys, "graph", "inspect-run", run["folder"])
    assert inspection["status"] == "completed"
    response = inspection["steps"]["response"]
    assert response["manifest_sha256"] == run["steps"][0]["manifest_sha256"]
    assert response["arrays"][0]["shape"] == [3, 3]


def test_lineage(capsys, tmp_path):
    source = tmp_path / "survey.csv"
    source.write_text("x,y,mag,gravity\n0,0,50,9\n1,1,51,10\n", encoding="utf-8")
    store = api.SurveyStore(tmp_path / "workspace", create=True)
    database = store.import_file(source)
    plan = api.create_survey_job(store, database, [{
        "id": "scale",
        "operation": "formula",
        "channels": {"value": "mag"},
        "parameters": {"expression": "c('value') * 2", "unit": "nT"},
    }])
    record, _ = api.run_survey_job(store, plan)
    output_name = record["steps"][0]["channels"]["value"]
    versions = {row["name"]: row["version_id"] for row in store.channels(database)}
    before = store.catalogue.read_bytes()

    args = ("lineage", "--workspace", store.root, "--database", database)
    graph = _run_json(capsys, *args)
    step = next(node for node in graph["nodes"] if node["title"] == "formula")
    edges = {(edge["source"], edge["target"]) for edge in graph["edges"]}
    assert {
        (graph["root"], versions["mag"]),
        (graph["root"], versions["gravity"]),
        (versions["mag"], step["id"]),
        (step["id"], versions[output_name]),
    } <= edges

    filtered = _run_json(capsys, *args, "--channel", output_name)
    assert {node["id"] for node in filtered["nodes"]} == {
        graph["root"], versions["mag"], step["id"], versions[output_name],
    }
    assert store.catalogue.read_bytes() == before


def test_lineage_rejects_unknown_database_and_pending_recovery(capsys, tmp_path):
    store = api.SurveyStore(tmp_path / "workspace", create=True)
    args = ["lineage", "--workspace", str(store.root), "--database", "unknown"]
    assert cli.main(args) == 2
    assert "Unknown workspace database" in json.loads(capsys.readouterr().err)["message"]

    pending = store.root / ".survey-delete"
    pending.mkdir()
    assert cli.main(args) == 2
    assert "pending deletion recovery" in json.loads(capsys.readouterr().err)["message"]
    assert pending.is_dir()


def test_recipe_diagram_cli(tmp_path, capsys):
    recipe = Path("sample_data/workflows/magnetic_raster_phase.json")
    plan = json.loads(recipe.read_text(encoding="utf-8"))
    output = tmp_path / "recipe.svg"
    args = ("graph", "inspect-recipe", str(recipe), "--svg", str(output), "--language", "pt")
    assert _run_json(capsys, *args) == api.recipe_to_workflow_graph(plan)
    svg = output.read_text(encoding="utf-8")
    assert svg == api.recipe_to_workflow_svg(plan, language="pt")
    assert "Diagrama da receita" in svg and "Portas conectadas" in svg
    assert "lowpass.filtered → phase.values" in svg
    assert "magnetic · spacing.array → phase.spacing" in svg
    assert "wavenumbers rad per m" in svg
    assert not any(element in svg for element in ("<marker", "<foreignObject", "<style"))
    assert cli.main(list(args)) == 4
    assert output.read_text(encoding="utf-8") == svg
