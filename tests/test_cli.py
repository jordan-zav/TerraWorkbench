"""The CLI is a machine-readable process boundary, including failures."""
import json
import re
import subprocess
import sys

import numpy as np
import pytest
from terraworkbench_core import __version__, api


COMMANDS = ("info", "graph", "report", "sweep", "lineage", "ramps", "render",
            "import", "run", "validate", "survey-advice", "grid", "invert")
TOPICS = "Magnetics | Gravity | Radiometrics | 3D Inversion"


def call(*args):
    return subprocess.run([sys.executable, "-m", "terraworkbench_core", *map(str, args)],
                          text=True, capture_output=True)


@pytest.mark.parametrize("encoding", ["utf-8", "cp1252", "cp850"])
def test_welcome_banner(monkeypatch, encoding):
    monkeypatch.setenv("PYTHONIOENCODING", encoding)
    result = call()
    assert result.returncode == 0 and result.stderr == ""
    assert result.stdout.splitlines()[0] == f"TerraWorkbench {__version__} -- {TOPICS}"
    assert result.stdout.isascii()
    assert "from terraworkbench_core import api" in result.stdout
    assert re.search(
        r"^Engines:  NumPy/SciPy \[ok\]  PyArrow \[(ok|-)\]  Harmonica \[(ok|-)\]"
        r"  SimPEG \[(ok|-)\]  MIRAGE \[(ok|-)\]$",
        result.stdout, re.MULTILINE,
    )
    assert tuple(re.findall(r"^  terraworkbench ([\w-]+) +\S", result.stdout, re.MULTILINE)) == COMMANDS


@pytest.mark.parametrize("flag", ["--version", "-V"])
def test_version(flag):
    result = call(flag)
    assert result.returncode == 0 and result.stderr == ""
    assert result.stdout == f"terraworkbench {__version__}\n"


def test_help():
    result = call("--help")
    assert result.returncode == 0 and result.stderr == ""
    assert TOPICS in result.stdout
    assert "--version" in result.stdout
    for command in COMMANDS:
        assert re.search(rf"^    {command} +\S", result.stdout, re.MULTILINE)


def test_info():
    result = call("info")
    assert result.returncode == 0 and result.stderr == ""
    assert json.loads(result.stdout) == {
        "distribution": "terraworkbench",
        "version": __version__,
        "api": api.__all__,
        "operations": api.list_operations(),
    }


@pytest.mark.parametrize(("command", "message"), [
    ("run", "the following arguments are required: recipe"),
    ("invert", "the following arguments are required: --kind, --input, --recipe, --output"),
    ("unknown", "argument command: invalid choice: 'unknown' "
     f"(choose from {', '.join(map(repr, COMMANDS))})"),
])
def test_invalid_command_arguments(command, message):
    result = call(command)
    assert result.returncode == 2 and result.stdout == ""
    error = json.loads(result.stderr)
    # Recent Python releases list the argparse choices without quotes.
    found, expected = error.pop("message"), message
    if command == "unknown":
        found, expected = found.replace("'", ""), expected.replace("'", "")
    assert found == expected
    assert error == {"error": "ValueError", "exit_code": 2}


@pytest.mark.parametrize("text", ['{"steps":[]}', '{"steps":[],"steps":[]}', '{"a":NaN}'])
def test_invalid_recipe(tmp_path, text):
    recipe = tmp_path / "bad.json"
    recipe.write_text(text)
    result = call("validate", recipe)
    assert result.returncode == 2 and result.stdout == ""


def test_workflow_validation_and_execution(tmp_path):
    recipe = tmp_path / "workflow.json"
    recipe.write_text(json.dumps({"steps": [{"id": "layer", "operation": "potential.layer_response",
        "parameters": {"values": [[1.] * 4] * 4, "spacing": [1., 1.],
                       "kind": "density", "top_depth_m": 0., "thickness_m": 2.}}]}))
    assert json.loads(call("validate", recipe).stdout)["valid"]
    result = call("run", recipe, "--output", tmp_path)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["folder"]


def test_grid_and_io_error(tmp_path):
    recipe = tmp_path / "grid.json"
    recipe.write_text(json.dumps({"coordinates": [[0, 0], [1, 0], [0, 1], [1, 1]],
                                 "values": [5, 5, 5, 5], "cell_size": 1,
                                 "x_axis": [0, 1], "y_axis": [0, 1]}))
    result = call("grid", recipe)
    assert result.returncode == 0, result.stderr
    np.testing.assert_allclose(json.loads(result.stdout)["values"], 5)
    result = call("validate", tmp_path / "missing")
    assert result.returncode == 4 and result.stdout == ""


def test_import_workspace(tmp_path):
    source = tmp_path / "source.csv"
    source.write_text("x,value\n1,2\n3,4\n")
    options = tmp_path / "options.json"
    options.write_text(json.dumps({"columns": [{"name": "x", "data_type": "float"},
                                               {"name": "value", "data_type": "float", "unit": "nT"}]}))
    result = call("import", source, "--workspace", tmp_path / "workspace", "--options", options)
    assert result.returncode == 0, result.stderr
    record = json.loads(result.stdout)
    store = api.SurveyStore(record["workspace"])
    np.testing.assert_array_equal(api.read_channels(store, record["database_id"], ["value"])["value"], [2, 4])


def test_error_codes(capsys, monkeypatch):
    from terraworkbench_core import cli
    for error, code in [(ImportError("engine"), 3), (RuntimeError("solver"), 5),
                        (InterruptedError("cancel"), 130)]:
        def fail(args):
            raise error
        monkeypatch.setattr(cli, "_execute", fail)
        assert cli.main(["info"]) == code
        captured = capsys.readouterr()
        assert captured.out == ""
        assert json.loads(captured.err)["exit_code"] == code


def test_grid_command_with_line_ids_defaults_to_cubic(tmp_path):
    x, y = np.meshgrid(np.arange(21.), [0., 5., 10., 15.])
    xy = np.column_stack((x.ravel(), y.ravel()))
    z = np.cos((x.ravel() + y.ravel()) / 7.)
    line = np.repeat(np.arange(len(y)), x.shape[1])
    axes = np.arange(1., 15.)
    recipe = tmp_path / "bidirectional.json"
    recipe.write_text(json.dumps(dict(coordinates=xy.tolist(), values=z.tolist(),
                                      line_ids=line.tolist(), x_axis=axes.tolist(),
                                      y_axis=axes.tolist())), encoding="utf-8")
    result = call("grid", recipe)
    assert result.returncode == 0, result.stderr
    expected = api.BidirectionalGridder(xy, z, line, cross_method="cubic").grid(axes, axes)
    np.testing.assert_allclose(np.asarray(json.loads(result.stdout)["values"], dtype=float), expected)


def test_lineage_cli_exports_filtered_svg(tmp_path):
    store = api.SurveyStore(tmp_path / "workspace", create=True)
    table = tmp_path / "survey.csv"
    table.write_text("X,Y,mag\n200,300,42\n", encoding="utf-8")
    database = store.import_file(table)
    svg = tmp_path / "lineage.svg"
    result = call("lineage", "--workspace", store.root, "--database", database,
                  "--channel", "mag", "--svg", svg, "--language", "pt")
    assert result.returncode == 0, result.stderr
    graph = json.loads(result.stdout)
    assert [node["channel"] for node in graph["nodes"] if node["kind"] == "channel"] == ["mag"]
    assert svg.read_text(encoding="utf-8") == api.lineage_graph_to_svg(graph, language="pt")
