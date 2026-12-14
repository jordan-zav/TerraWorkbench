"""Exercise standalone reports and repeatable workflows through the API and CLI."""
from base64 import b64decode
from hashlib import sha256
import json
from pathlib import Path
import re

import numpy as np
import pytest

from terraworkbench_core import cli, operation_workflows
from terraworkbench_core.api import (
    export_workflow_report,
    inspect_workflow_run,
    run_core_workflow,
    run_workflow_sweep,
)


RECIPE = Path(__file__).resolve().parents[1] / "sample_data/workflows/gravity_layer.json"


@pytest.fixture
def plotted_workflow(tmp_path):
    recipe = json.loads(RECIPE.read_text(encoding="utf-8"))
    response = recipe["steps"][0]
    inputs = tmp_path / "input.npz"
    np.savez(inputs, grid=np.array(response["parameters"]["values"]))
    response["parameters"]["values"] = {"$array": "grid"}
    png = tmp_path / "magnetogram.png"
    recipe["steps"].append({
        "id": "plot",
        "operation": "plot.magnetogram",
        "parameters": {
            "values": {"$result": ["response", "predicted"]},
            "x_axis": [0, 25, 50],
            "y_axis": [0, 25, 50],
            "output_path": str(png),
            "title": '<Magnetogram & "scale">',
            "dpi": 60,
        },
    })
    run = run_core_workflow(json.dumps(recipe), tmp_path, input_npz=inputs)
    return run, png, inputs


def test_export_completed_report(tmp_path, plotted_workflow):
    run, png, inputs = plotted_workflow
    out = tmp_path / "report.html"
    title = '<script>alert("title")</script>'
    result = export_workflow_report(run["folder"], out, title=title)
    html = out.read_text(encoding="utf-8")
    assert result == {
        "path": str(out),
        "status": "completed",
        "steps": 3,
        "embedded_figures": 1,
        "sha256": sha256(out.read_bytes()).hexdigest(),
    }
    assert html.startswith("<!doctype html>")
    assert "<svg " in html
    assert 'marker-end="url(#arrow)"' in html
    assert "predicted → values" in html
    assert sha256(inputs.read_bytes()).hexdigest() in html
    assert all(step["manifest_sha256"] in html for step in run["steps"])
    assert "&quot;dtype&quot;: &quot;float64&quot;" in html
    assert "&quot;shape&quot;" in html
    assert "&quot;min&quot;" in html and "&quot;max&quot;" in html
    assert title not in html
    assert "&lt;script&gt;alert(&quot;title&quot;)&lt;/script&gt;" in html
    assert "&lt;Magnetogram &amp;" in html
    assert html.count("<script>") == html.count("</script>") == 1
    assert "@media print" in html
    assert "transition: all 180ms ease" in html
    assert "scrollIntoView({behavior: 'smooth'})" in html
    assert "navigator.clipboard.writeText" in html and "'Copied'" in html
    assert html.count(">Copy SHA-256</button>") == 4
    for index in range(1, 4):
        assert f'href="#step-{index}" data-step="step-{index}"' in html
        assert f'<tr id="step-{index}"' in html
    assert "<details><summary>Parameters</summary>" in html
    assert "<details><summary>Array summaries</summary>" in html
    assert 'class="preview" type="button" aria-expanded="false"' in html
    data_uri = re.search(r'src="data:image/png;base64,([^"]+)"', html)
    assert data_uri is not None
    assert b64decode(data_uri[1]) == png.read_bytes()

    with pytest.raises(ValueError, match="already exists"):
        export_workflow_report(run["folder"], out)
    assert out.read_text(encoding="utf-8") == html


def test_partial_failure_report(tmp_path, monkeypatch):
    run_operation = operation_workflows.run_operation

    def fail_recovery(operation_id, **kwargs):
        result = run_operation(operation_id, **kwargs)
        if operation_id == "potential.apparent_property":
            result["provenance"]["status"] = "not_converged"
            result["result"]["warnings"] = ["<forced & failed>"]
        return result

    monkeypatch.setattr(operation_workflows, "run_operation", fail_recovery)
    with pytest.raises(RuntimeError, match="nonconverged step recover"):
        run_core_workflow(RECIPE.read_text(encoding="utf-8"), tmp_path)

    (partial,) = tmp_path.glob("*.partial")
    out = tmp_path / "partial.html"
    result = export_workflow_report(partial, out)
    assert result["status"] == "partial"
    assert result["steps"] == 2
    html = out.read_text(encoding="utf-8")
    assert "<svg " not in html
    assert "Recipe unavailable." in html
    assert ">failed</span>" in html
    assert "&lt;forced &amp; failed&gt;" in html
    assert "top_depth_m" in html
    assert sha256((partial / "recover" / "manifest.json").read_bytes()).hexdigest() in html


def test_report_missing_workflow_and_parent(tmp_path):
    with pytest.raises(ValueError, match="No saved workflow"):
        export_workflow_report(tmp_path / "missing", tmp_path / "out.html")
    with pytest.raises(OSError, match="output directory"):
        export_workflow_report(tmp_path, tmp_path / "absent" / "out.html")


def test_report_skips_oversized_png(tmp_path, plotted_workflow):
    run, png, _ = plotted_workflow
    with png.open("r+b") as handle:
        handle.truncate(8 * 1024**2 + 1)
    out = tmp_path / "oversized.html"
    assert export_workflow_report(run["folder"], out)["embedded_figures"] == 0
    assert "data:image/png;base64," not in out.read_text(encoding="utf-8")


def test_sweep_three_depths(tmp_path):
    recipe = json.loads(RECIPE.read_text(encoding="utf-8"))
    values = [5, 10, 20]
    result = run_workflow_sweep(
        recipe, tmp_path, step_id="response", parameter="top_depth_m", values=values,
    )
    assert result["count"] == 3
    assert recipe["steps"][0]["parameters"]["top_depth_m"] == 10
    folder = Path(result["folder"])
    assert folder.parent == tmp_path
    assert folder.name.startswith("sweep_")
    manifest = folder / "sweep.json"
    assert str(manifest) == result["manifest"]
    assert json.loads(manifest.read_text(encoding="utf-8")) == result
    assert len(set(folder.glob("workflow_*"))) == 3
    assert [run["index"] for run in result["runs"]] == [0, 1, 2]
    assert [run["value"] for run in result["runs"]] == values
    minima = []
    for run in result["runs"]:
        saved = Path(run["folder"])
        assert saved.parent == folder
        assert run["status"] == "completed"
        assert run["steps"] == inspect_workflow_run(saved)["steps"]
        assert set(run["steps"]) == {"response", "recover"}
        minima.append(run["steps"]["response"]["arrays"][0]["min"])
    assert len(set(minima)) == 3


def test_sweep_records_partial_and_continues(tmp_path, monkeypatch):
    run_operation = operation_workflows.run_operation

    def fail_first_depth(operation_id, **kwargs):
        result = run_operation(operation_id, **kwargs)
        if operation_id == "potential.layer_response" and kwargs["top_depth_m"] == 5:
            result["provenance"]["status"] = "not_converged"
        return result

    monkeypatch.setattr(operation_workflows, "run_operation", fail_first_depth)
    progress = []
    result = run_workflow_sweep(
        RECIPE.read_text(encoding="utf-8"), tmp_path,
        step_id="response", parameter="top_depth_m", values=(5, 10),
        progress=progress.append,
    )
    partial, completed = result["runs"]
    assert partial["status"] == "partial"
    assert partial["steps"]["response"]["status"] == "failed"
    assert completed["status"] == "completed"
    assert progress == [
        "Executing response (potential.layer_response)",
        "Executing response (potential.layer_response)",
        "Executing recover (potential.apparent_property)",
    ]
    assert json.loads(Path(result["manifest"]).read_text(encoding="utf-8")) == result


@pytest.mark.parametrize("values", [[], [0] * 33, "5", [float("nan")]])
def test_sweep_validates_values_before_creating_runs(tmp_path, values):
    with pytest.raises(ValueError):
        run_workflow_sweep(
            RECIPE.read_text(encoding="utf-8"), tmp_path,
            step_id="response", parameter="top_depth_m", values=values,
        )
    assert list(tmp_path.iterdir()) == []


def test_sweep_rejects_unknown_step(tmp_path):
    with pytest.raises(ValueError, match="Unknown sweep step"):
        run_workflow_sweep(
            RECIPE.read_text(encoding="utf-8"), tmp_path,
            step_id="missing", parameter="top_depth_m", values=[5],
        )
    assert list(tmp_path.iterdir()) == []


def test_cli_report_and_overwrite(tmp_path, plotted_workflow, capsys):
    run, _, _ = plotted_workflow
    capsys.readouterr()
    out = tmp_path / "cli.html"
    args = [
        "report", run["folder"], "--output", str(out), "--title", "CLI report",
        "--no-figures",
    ]
    assert cli.main(args) == 0
    assert json.loads(capsys.readouterr().out)["embedded_figures"] == 0
    html = out.read_text(encoding="utf-8")
    assert "<title>CLI report</title>" in html
    assert "data:image/png;base64," not in html
    assert cli.main(args) in {2, 4}
    diagnostic = capsys.readouterr()
    assert diagnostic.out == ""
    assert "already exists" in json.loads(diagnostic.err)["message"]
    assert out.read_text(encoding="utf-8") == html


@pytest.mark.parametrize("from_file", [False, True])
def test_cli_sweep(tmp_path, capsys, from_file):
    recipe = json.loads(RECIPE.read_text(encoding="utf-8"))
    parameters = recipe["steps"][0]["parameters"]
    inputs = tmp_path / "input.npz"
    np.savez(inputs, grid=np.array(parameters["values"]))
    parameters["values"] = {"$array": "grid"}
    recipe_file = tmp_path / "recipe.json"
    recipe_file.write_text(json.dumps(recipe), encoding="utf-8")
    values = "[5, 15]"
    if from_file:
        values_file = tmp_path / "values.json"
        values_file.write_text(values, encoding="utf-8-sig")
        values = str(values_file)
    assert cli.main([
        "sweep", str(recipe_file), "--step", "response", "--parameter", "top_depth_m",
        "--values", values, "--output", str(tmp_path), "--input", str(inputs),
    ]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["count"] == 2
    assert Path(result["manifest"]).is_file()
    for run in result["runs"]:
        summary = inspect_workflow_run(run["folder"])
        assert summary["input_archive_sha256"] == sha256(inputs.read_bytes()).hexdigest()
