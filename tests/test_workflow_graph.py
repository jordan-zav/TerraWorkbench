import hashlib
import json
from pathlib import Path
from time import perf_counter

import numpy as np
import pytest

from terraworkbench_core import api, operation_workflows, workflow_graph
from terraworkbench_core.api import (
    inspect_workflow_run,
    list_operations,
    load_core_job,
    operation_signature_ports,
    recipe_to_workflow_graph,
    run_core_workflow,
    workflow_graph_to_recipe,
)


_SAMPLES = Path(__file__).resolve().parents[1] / "sample_data" / "workflows"


def _sample(name):
    return json.loads((_SAMPLES / f"{name}.json").read_text(encoding="utf-8"))


def test_ports_cover_operation_registry():
    operations = list_operations()
    assert len(operations) >= 124
    print(f"{len(operations)} registered operation signatures")
    for operation in operations:
        ports = operation_signature_ports(operation["id"])
        for key in ("id", "domain", "module", "function", "optional_extra"):
            assert ports[key] == operation[key]
        assert ports["known_outputs"] == sorted(set(ports["known_outputs"]))
        assert isinstance(ports["accepts_kwargs"], bool)
        for entry in ports["inputs"]:
            assert entry["name"] not in {"cancel", "canceled", "cancelled"}
            assert entry["kind"] in {"positional_or_keyword", "keyword_only"}
            assert entry["required"] != entry["has_default"]
        json.dumps(ports, allow_nan=False)

    ports = operation_signature_ports("potential.ordinary_kriging")
    assert {"predicted", "variance", "recipe"} <= set(ports["known_outputs"])
    model = next(port for port in ports["inputs"] if port["name"] == "model")
    assert model == {
        "name": "model",
        "required": False,
        "default": "spherical",
        "has_default": True,
        "kind": "keyword_only",
    }
    assert {
        "inspect_workflow_run",
        "operation_signature_ports",
        "recipe_to_workflow_graph",
        "workflow_graph_to_recipe",
    } <= set(api.__all__)


def test_ports_ignore_nested_returns_and_never_call_operation(monkeypatch):
    def example(payload, /, value=(1, 2), *, flag=None, cancel=None, **kwargs):
        def nested():
            return {"nested": 1}

        if flag is None:
            return {"first": nested}
        if kwargs:
            return dict([("second", value)], **{"third": payload})
        raise AssertionError("Introspection called the operation")

    metadata = {
        "id": "test",
        "domain": "space",
        "module": __name__,
        "function": "example",
        "optional_extra": None,
    }
    monkeypatch.setattr(workflow_graph, "operation_info", lambda _: metadata)
    monkeypatch.setattr(workflow_graph, "_function", lambda _: example)
    ports = operation_signature_ports("test")
    assert ports["known_outputs"] == ["first", "second", "third"]
    assert ports["accepts_kwargs"] is True
    assert [port["name"] for port in ports["inputs"]] == ["value", "flag"]
    assert [port["default"] for port in ports["inputs"]] == [[1, 2], None]


@pytest.mark.parametrize(
    "name", ["gravity_layer", "magnetic_profile_chain", "variogram_kriging_chain"]
)
def test_sample_recipe_round_trip(name):
    plan = _sample(name)
    graph = recipe_to_workflow_graph(plan)
    upstream, downstream = graph["nodes"]
    assert graph["order"] == [upstream["id"], downstream["id"]]
    assert (upstream["level"], upstream["x"], upstream["y"]) == (0, 0.0, 0.0)
    assert (downstream["level"], downstream["x"], downstream["y"]) == (1, 280.0, 0.0)
    assert workflow_graph_to_recipe(graph["nodes"], graph["edges"]) == plan
    assert recipe_to_workflow_graph(plan) == graph
    assert upstream["parameters"] is not plan["steps"][0]["parameters"]


@pytest.mark.parametrize(
    "name, output, expected",
    [
        ("magnetic_profile_chain", "filtered", (3, 4)),
        ("variogram_kriging_chain", "predicted", (3,)),
    ],
)
def test_new_samples_execute(name, output, expected, tmp_path):
    started = perf_counter()
    run = run_core_workflow(json.dumps(_sample(name)), tmp_path)
    print(f"{name}: {perf_counter() - started:.3f} s")
    last_step = run["steps"][-1]["id"]
    result = load_core_job(Path(run["folder"]) / last_step)["result"][output]
    assert result.shape == expected
    assert np.isfinite(result).all()
    if name == "variogram_kriging_chain":
        np.testing.assert_allclose(result, [0, 1.5, 3])


def _nested_plan():
    return {
        "steps": [
            *_sample("gravity_layer")["steps"],
            {
                "id": "profile",
                "operation": "potential.profile_forward",
                "parameters": {
                    "recipe": {
                        "parts": [
                            {"$array": "samples"},
                            {
                                "keep": "literal",
                                "wire": {"$result": ["recover", "dynamic", 0]},
                            },
                            42,
                        ],
                        "same_input": {"$array": "samples"},
                    }
                },
            },
        ]
    }


def test_nested_bindings_and_layout():
    plan = _nested_plan()
    graph = recipe_to_workflow_graph(plan)
    source, response, recover, profile = graph["nodes"]
    assert source == {
        "id": "$array:samples",
        "kind": "input_array",
        "array_name": "samples",
        "known_outputs": ["array"],
        "level": 0,
        "x": 0.0,
        "y": 0.0,
    }
    assert (response["level"], response["y"]) == (0, 140.0)
    assert recover["level"] == 1
    assert profile["level"] == 2
    assert "dynamic" in recover["known_outputs"]
    assert profile["literal_parameters"] == {
        "recipe": {"parts": [None, {"keep": "literal"}, 42]}
    }
    assert graph["edges"][1:] == [
        {
            "id": "edge_1",
            "kind": "array",
            "source": "$array:samples",
            "output_path": [],
            "target": "profile",
            "target_param": "recipe",
            "param_path": ["recipe", "parts", 0],
        },
        {
            "id": "edge_2",
            "kind": "result",
            "source": "recover",
            "output_path": ["dynamic", 0],
            "target": "profile",
            "target_param": "recipe",
            "param_path": ["recipe", "parts", 1, "wire"],
        },
        {
            "id": "edge_3",
            "kind": "array",
            "source": "$array:samples",
            "output_path": [],
            "target": "profile",
            "target_param": "recipe",
            "param_path": ["recipe", "same_input"],
        },
    ]
    assert workflow_graph_to_recipe(graph["nodes"], graph["edges"]) == plan


def test_topological_compilation_uses_original_node_order_for_ties():
    plan = _nested_plan()
    graph = recipe_to_workflow_graph(plan)
    source, response, recover, profile = graph["nodes"]
    unrelated = dict(response, id="unrelated")
    compiled = workflow_graph_to_recipe(
        [profile, recover, unrelated, response, source], graph["edges"]
    )
    assert [step["id"] for step in compiled["steps"]] == [
        "unrelated",
        "response",
        "recover",
        "profile",
    ]
    assert compiled["steps"][1:] == plan["steps"]
    compiled = workflow_graph_to_recipe(
        [profile, recover, response, unrelated, source], graph["edges"]
    )
    assert [step["id"] for step in compiled["steps"]] == [
        "response",
        "recover",
        "profile",
        "unrelated",
    ]


def test_compiler_drops_stale_references_without_renumbering_lists():
    graph = recipe_to_workflow_graph(_nested_plan())
    for node in graph["nodes"]:
        node.pop("literal_parameters", None)
    edges = [edge for edge in graph["edges"] if edge["kind"] != "array"]
    plan = workflow_graph_to_recipe(graph["nodes"], edges)
    assert plan["steps"][-1]["parameters"] == {
        "recipe": {
            "parts": [
                None,
                {"keep": "literal", "wire": {"$result": ["recover", "dynamic", 0]}},
                42,
            ]
        }
    }
    retained = workflow_graph_to_recipe(graph["nodes"], edges, strip_unwired_refs=False)
    assert retained == _nested_plan()


def test_compiler_builds_nested_containers_from_paths():
    graph = recipe_to_workflow_graph(_nested_plan())
    graph["nodes"][-1]["literal_parameters"] = {}
    plan = workflow_graph_to_recipe(graph["nodes"], graph["edges"])
    assert plan["steps"][-1]["parameters"] == {
        "recipe": {
            "parts": [
                {"$array": "samples"},
                {"wire": {"$result": ["recover", "dynamic", 0]}},
            ],
            "same_input": {"$array": "samples"},
        }
    }


@pytest.mark.parametrize("self_loop", [False, True])
def test_compiler_rejects_cycles(self_loop):
    graph = recipe_to_workflow_graph(_sample("gravity_layer"))
    back_edge = {
        "kind": "result",
        "source": "response" if self_loop else "recover",
        "target": "response",
        "output_path": ["predicted"],
        "param_path": ["values"],
    }
    with pytest.raises(ValueError, match="cycle.*response"):
        workflow_graph_to_recipe(graph["nodes"], [*graph["edges"], back_edge])


@pytest.mark.parametrize("path", [["values"], ["values", 0]])
def test_compiler_rejects_conflicting_paths(path):
    graph = recipe_to_workflow_graph(_sample("gravity_layer"))
    conflict = dict(graph["edges"][0], param_path=path)
    with pytest.raises(ValueError, match="Conflicting bindings.*recover.*values"):
        workflow_graph_to_recipe(graph["nodes"], [*graph["edges"], conflict])


@pytest.mark.parametrize(
    "edit, message",
    [
        ({"source": "unknown"}, "Unknown edge endpoint"),
        ({"kind": "array"}, "Invalid edge kind or source"),
        ({"output_path": []}, "Invalid result output path"),
        ({"output_path": ["a"] * 9}, "Invalid result output path"),
        ({"param_path": ["values", True]}, "Invalid parameter path"),
        ({"param_path": ["values", -1]}, "Invalid parameter path"),
    ],
)
def test_compiler_rejects_invalid_edges(edit, message):
    graph = recipe_to_workflow_graph(_sample("gravity_layer"))
    with pytest.raises(ValueError, match=message):
        workflow_graph_to_recipe(graph["nodes"], [dict(graph["edges"][0], **edit)])


def test_inspect_completed_run(tmp_path):
    plan = _sample("gravity_layer")
    inputs = tmp_path / "inputs.npz"
    np.savez_compressed(
        inputs, values=np.array(plan["steps"][0]["parameters"]["values"])
    )
    plan["steps"][0]["parameters"]["values"] = {"$array": "values"}
    run = run_core_workflow(json.dumps(plan), tmp_path, input_npz=inputs)
    inspection = inspect_workflow_run(run["folder"])
    summary = json.loads(Path(run["manifest"]).read_text(encoding="utf-8"))
    assert inspection["status"] == "completed"
    assert (
        inspection["input_archive_sha256"]
        == hashlib.sha256(inputs.read_bytes()).hexdigest()
    )
    assert (
        inspection["cumulative_result_array_bytes"]
        == summary["cumulative_result_array_bytes"]
    )
    response = inspection["steps"]["response"]
    assert response["manifest_sha256"] == run["steps"][0]["manifest_sha256"]
    assert response["provenance"]["operation_id"] == response["operation"]
    predicted = load_core_job(Path(run["folder"]) / "response")["result"]["predicted"]
    assert response["arrays"] == [
        {
            "name": "array_0000",
            "shape": [3, 3],
            "dtype": "float64",
            "nbytes": 72,
            "min": float(predicted.min()),
            "max": float(predicted.max()),
        }
    ]
    json.dumps(inspection, allow_nan=False)


def test_inspect_partial_failure(tmp_path, monkeypatch):
    real_run_operation = operation_workflows.run_operation

    def fail_with_manifest(operation_id, **parameters):
        result = real_run_operation(operation_id, **parameters)
        if operation_id == "potential.apparent_property":
            result["provenance"]["status"] = "not_converged"
            result["result"] = {
                "mixed": np.array([1, np.nan, 3]),
                "nan": np.array([np.nan]),
                "empty": np.array([]),
                "complex": np.array([1j]),
                "infinite": np.array([-np.inf, 2]),
                "success": False,
                "iterations": 3,
                "message": "forced failure",
                "nested": {"value": 1},
            }
        return result

    monkeypatch.setattr(operation_workflows, "run_operation", fail_with_manifest)
    with pytest.raises(RuntimeError, match="nonconverged step recover"):
        run_core_workflow(json.dumps(_sample("gravity_layer")), tmp_path)
    (partial,) = tmp_path.glob("*.partial")
    (partial / "interrupted").mkdir()
    truncated = partial / "truncated"
    truncated.mkdir()
    (truncated / "manifest.json").write_text('{"provenance":', encoding="utf-8")
    (partial / "workflow.json").write_text('{"steps":', encoding="utf-8")
    inspection = inspect_workflow_run(partial)
    assert inspection["status"] == "partial"
    assert inspection["input_archive_sha256"] is None
    assert inspection["steps"]["response"]["status"] == "completed"
    assert inspection["steps"]["interrupted"]["status"] == "missing"
    assert inspection["steps"]["truncated"]["status"] == "failed"
    failed = inspection["steps"]["recover"]
    assert failed["status"] == "failed"
    assert failed["scalars"] == {
        "success": False,
        "iterations": 3,
        "message": "forced failure",
    }
    assert [(a["min"], a["max"]) for a in failed["arrays"]] == [
        (1.0, 3.0),
        (None, None),
        (None, None),
        (None, None),
        (None, 2.0),
    ]
    assert inspection["cumulative_result_array_bytes"] == 136
    json.dumps(inspection, allow_nan=False)


def test_inspect_missing_run(tmp_path):
    assert inspect_workflow_run(tmp_path / "absent") == {
        "status": "missing",
        "cumulative_result_array_bytes": 0,
        "input_archive_sha256": None,
        "steps": {},
    }
