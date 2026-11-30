"""The CLI is a machine-readable process boundary, including failures."""
import json
import subprocess
import sys

import numpy as np
import pytest


def call(*args):
    return subprocess.run([sys.executable, "-m", "terraworkbench_core", *map(str, args)],
                          text=True, capture_output=True)


def test_info_and_missing_arguments():
    result = call("info")
    assert result.returncode == 0
    assert json.loads(result.stdout)["distribution"] == "terraworkbench"
    result = call("run")
    assert result.returncode == 2 and result.stdout == ""
    assert json.loads(result.stderr)["exit_code"] == 2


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
    from terraworkbench_core import api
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
