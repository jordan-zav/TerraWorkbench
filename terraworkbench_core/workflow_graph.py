"""Inspect registered operation ports, edit workflow DAGs and review saved runs."""

import ast
from copy import deepcopy
import hashlib
from heapq import heappop, heappush
import inspect
import json
import math
from pathlib import Path
import re
from textwrap import dedent

import numpy as np

from .operation_jobs import MAX_RESULT_BYTES, _read_arrays
from .operation_workflows import _function, validate_core_workflow
from .operations import operation_info


_STEP_ID = re.compile(r"[a-z][a-z0-9_]{0,47}")
_RUNTIME_PARAMETERS = {"cancel", "canceled", "cancelled"}
_WIRED = object()


def _dict_keys(expression):
    if isinstance(expression, ast.IfExp):
        yield from _dict_keys(expression.body)
        yield from _dict_keys(expression.orelse)
    elif isinstance(expression, ast.Dict):
        for key, value in zip(expression.keys, expression.values):
            if key is None:
                yield from _dict_keys(value)
            elif isinstance(key, ast.Constant) and isinstance(key.value, str):
                yield key.value
    elif (
        isinstance(expression, ast.Call)
        and isinstance(expression.func, ast.Name)
        and expression.func.id == "dict"
    ):
        for argument in expression.args:
            if isinstance(argument, (ast.List, ast.Tuple)):
                for pair in argument.elts:
                    if isinstance(pair, (ast.List, ast.Tuple)) and len(pair.elts) == 2:
                        key = pair.elts[0]
                        if isinstance(key, ast.Constant) and isinstance(key.value, str):
                            yield key.value
            else:
                yield from _dict_keys(argument)
        for keyword in expression.keywords:
            if keyword.arg is None:
                yield from _dict_keys(keyword.value)
            else:
                yield keyword.arg


class _ReturnKeys(ast.NodeVisitor):
    def __init__(self):
        self.keys = set()

    def visit_Return(self, node):
        self.keys.update(_dict_keys(node.value))

    def visit_FunctionDef(self, node):
        # A nested function's return belongs to a different contract.
        pass

    visit_AsyncFunctionDef = visit_ClassDef = visit_FunctionDef


def _json_default(value):
    try:
        return json.loads(json.dumps(value, allow_nan=False))
    except (TypeError, ValueError, OverflowError):
        return None


def operation_signature_ports(operation_id: str) -> dict:
    """Describe keyword inputs and literal return keys without calling the operation."""
    info = operation_info(operation_id)
    function = _function(info)
    inputs = []
    accepts_kwargs = False
    for parameter in inspect.signature(function).parameters.values():
        if parameter.name in _RUNTIME_PARAMETERS:
            continue
        if parameter.kind == inspect.Parameter.VAR_KEYWORD:
            accepts_kwargs = True
        if parameter.kind not in (
            inspect.Parameter.POSITIONAL_OR_KEYWORD,
            inspect.Parameter.KEYWORD_ONLY,
        ):
            continue
        has_default = parameter.default is not inspect.Parameter.empty
        inputs.append(
            {
                "name": parameter.name,
                "required": not has_default,
                "default": _json_default(parameter.default) if has_default else None,
                "has_default": has_default,
                "kind": parameter.kind.name.lower(),
            }
        )
    definition = ast.parse(dedent(inspect.getsource(inspect.unwrap(function)))).body[0]
    returns = _ReturnKeys()
    for statement in definition.body:
        returns.visit(statement)
    return {
        **{
            key: info[key]
            for key in ("id", "domain", "module", "function", "optional_extra")
        },
        "inputs": inputs,
        "accepts_kwargs": accepts_kwargs,
        "known_outputs": sorted(returns.keys),
    }


def _binding(value):
    if isinstance(value, dict):
        if set(value) == {"$result"}:
            return "result", value["$result"]
        if set(value) == {"$array"}:
            return "array", value["$array"]
    return None


def _literal_tree(value, visit_binding, path=()):
    """Drop wired dict entries and leave list slots in place for stable paths."""
    binding = _binding(value) if path else None
    if binding:
        visit_binding(*binding, path)
        return _WIRED
    if isinstance(value, dict):
        result = {}
        for key, item in value.items():
            literal = _literal_tree(item, visit_binding, (*path, key))
            if literal is not _WIRED:
                result[key] = literal
        return result
    if isinstance(value, list):
        literals = [
            _literal_tree(item, visit_binding, (*path, index))
            for index, item in enumerate(value)
        ]
        return [None if literal is _WIRED else literal for literal in literals]
    return deepcopy(value)


def recipe_to_workflow_graph(plan: dict) -> dict:
    """Extract editable nodes, bindings and deterministic coordinates from a recipe."""
    validate_core_workflow(plan)
    steps, arrays, edges = {}, {}, []

    def add_edge(kind, reference, path):
        if kind == "array":
            if not isinstance(reference, str):
                raise ValueError("Array reference must name an external array")
            source_id, output_path = f"$array:{reference}", []
            source = arrays.setdefault(
                source_id,
                {
                    "id": source_id,
                    "kind": "input_array",
                    "array_name": reference,
                    "known_outputs": ["array"],
                    "level": 0,
                },
            )
        else:
            source_id, *output_path = reference
            source = steps[source_id]
            source["known_outputs"].add(output_path[0])
        node["level"] = max(node["level"], source["level"] + 1)
        edges.append(
            {
                "id": f"edge_{len(edges)}",
                "kind": kind,
                "source": source_id,
                "output_path": output_path,
                "target": node["id"],
                "target_param": path[0],
                "param_path": list(path),
            }
        )

    for step in plan["steps"]:
        ports = operation_signature_ports(step["operation"])
        node = {
            "id": step["id"],
            "kind": "step",
            "operation": step["operation"],
            "domain": ports["domain"],
            "parameters": deepcopy(step["parameters"]),
            "known_outputs": set(ports["known_outputs"]),
            "level": 0,
        }
        node["literal_parameters"] = _literal_tree(step["parameters"], add_edge)
        steps[node["id"]] = node

    ranks = {}
    nodes = [*arrays.values(), *steps.values()]
    for node in nodes:
        if node["kind"] == "step":
            node["known_outputs"] = sorted(
                node["known_outputs"], key=lambda key: (isinstance(key, int), key)
            )
        level = node["level"]
        rank = ranks.get(level, 0)
        node.update(x=float(level * 280), y=float(rank * 140))
        ranks[level] = rank + 1
    return {"nodes": nodes, "edges": edges, "order": list(steps)}


def _set_binding(parameters, path, value):
    current = parameters
    for index, key in enumerate(path):
        last = index == len(path) - 1
        if isinstance(current, dict) and isinstance(key, str):
            existing = current.get(key)
        elif isinstance(current, list) and isinstance(key, int):
            # Padding beyond this cannot fit the runner's 1 MiB JSON budget.
            if key - len(current) > 1024**2 // len("null,"):
                raise ValueError(f"List index exceeds recipe budget at {path!r}")
            current.extend([None] * max(0, key + 1 - len(current)))
            existing = current[key]
        else:
            raise ValueError(
                f"Binding path conflicts with a literal at {path[:index]!r}"
            )
        if last:
            current[key] = value
            return
        if existing is None:
            existing = [] if isinstance(path[index + 1], int) else {}
            current[key] = existing
        current = existing


def _valid_path(path):
    return (
        isinstance(path, list)
        and bool(path)
        and all(isinstance(key, str) or type(key) is int for key in path)
    )


def _path_sort_key(path):
    return tuple((isinstance(key, int), key) for key in path)


def _compile_edges(edges, by_id, incoming, children, indegree):
    for edge in edges:
        source, target = edge.get("source"), edge.get("target")
        if any(
            not isinstance(endpoint, str) or endpoint not in by_id
            for endpoint in (source, target)
        ):
            raise ValueError(f"Unknown edge endpoint: {source!r} -> {target!r}")
        if source == target:
            raise ValueError(f"Workflow cycle: self-loop on {source!r}")
        if target not in incoming:
            raise ValueError(f"Edge target must be a step: {target!r}")
        kind = edge.get("kind")
        upstream = by_id[source]
        if kind == "result" and upstream["kind"] == "step":
            output_path = edge.get("output_path")
            if not _valid_path(output_path) or len(output_path) > 8:
                raise ValueError(f"Invalid result output path on edge from {source!r}")
            binding = {"$result": [source, *output_path]}
        elif kind == "array" and upstream["kind"] == "input_array":
            binding = {"$array": upstream["array_name"]}
        else:
            raise ValueError(f"Invalid edge kind or source: {kind!r} from {source!r}")
        path = edge.get("param_path")
        if (
            not _valid_path(path)
            or not isinstance(path[0], str)
            or any(isinstance(key, int) and key < 0 for key in path)
        ):
            raise ValueError(f"Invalid parameter path for {target!r}: {path!r}")
        incoming[target].append((path, binding))
        if kind == "result":
            children[source].append(target)
            indegree[target] += 1

    for target, bindings in incoming.items():
        paths = sorted((path for path, _ in bindings), key=_path_sort_key)
        for previous, current in zip(paths, paths[1:]):
            if previous == current[: len(previous)]:
                raise ValueError(
                    f"Conflicting bindings for {target!r}: {previous!r} and {current!r}"
                )


def _step_order(indegree, children):
    ranks = {step: rank for rank, step in enumerate(indegree)}
    ready = [(ranks[step], step) for step, degree in indegree.items() if degree == 0]
    order = []
    while ready:
        _, step = heappop(ready)
        order.append(step)
        for child in children[step]:
            indegree[child] -= 1
            if indegree[child] == 0:
                heappush(ready, (ranks[child], child))
    if len(order) != len(indegree):
        remaining = ", ".join(step for step, degree in indegree.items() if degree)
        raise ValueError(f"Workflow cycle blocks steps: {remaining}")
    return order


def workflow_graph_to_recipe(
    nodes: list[dict], edges: list[dict], *, strip_unwired_refs: bool = True
) -> dict:
    """Compile an edited graph, using node order to break topological ties."""
    by_id, steps = {}, {}
    for node in nodes:
        node_id, kind = node.get("id"), node.get("kind")
        if not isinstance(node_id, str) or not node_id or node_id in by_id:
            raise ValueError(f"Invalid or duplicate workflow node ID: {node_id!r}")
        if kind == "step":
            if not _STEP_ID.fullmatch(node_id):
                raise ValueError(f"Invalid workflow step ID: {node_id!r}")
            steps[node_id] = node
        elif kind != "input_array" or not isinstance(node.get("array_name"), str):
            raise ValueError(f"Invalid input array or node kind for {node_id!r}")
        by_id[node_id] = node
    if not 1 <= len(steps) <= 16:
        raise ValueError("Workflow requires one to sixteen explicit steps")

    incoming = {step: [] for step in steps}
    children = {step: [] for step in steps}
    indegree = dict.fromkeys(steps, 0)
    _compile_edges(edges, by_id, incoming, children, indegree)

    plan = {"steps": []}
    for step in _step_order(indegree, children):
        node = steps[step]
        original = node.get("literal_parameters", node.get("parameters", {}))
        if not isinstance(original, dict):
            raise ValueError(f"Step {step!r} parameters must be a mapping")
        if strip_unwired_refs and "literal_parameters" not in node:
            parameters = _literal_tree(original, lambda *_: None)
        else:
            parameters = deepcopy(original)
        for path, binding in incoming[step]:
            _set_binding(parameters, path, binding)
        plan["steps"].append(
            {"id": step, "operation": node.get("operation"), "parameters": parameters}
        )
    validate_core_workflow(plan)
    return plan


def _finite_float(value):
    number = float(value)
    return number if math.isfinite(number) else None


def _describe_array(name, array):
    minimum = maximum = None
    if array.size and array.dtype.kind in "biuf":
        if array.dtype.kind != "f" or not np.isnan(array).all():
            minimum = _finite_float(np.nanmin(array))
            maximum = _finite_float(np.nanmax(array))
    return {
        "name": name,
        "shape": list(array.shape),
        "dtype": str(array.dtype),
        "nbytes": array.nbytes,
        "min": minimum,
        "max": maximum,
    }


def _scalars(result):
    if result.get("kind") == "scalar":
        return {"value": result["value"]}
    return {
        key["value"]: value["value"]
        for key, value in result.get("entries", [])
        if key["kind"] == value["kind"] == "scalar" and isinstance(key["value"], str)
    }


def _child(root, name):
    if not isinstance(name, str) or name in ("", ".", "..") or Path(name).name != name:
        raise ValueError(f"Invalid workflow bundle entry: {name!r}")
    child = root / name
    if child.resolve().parent != root:
        raise ValueError(f"Workflow bundle entry escapes its folder: {name!r}")
    return child


def _inspect_step(folder, step_id, record, remaining_bytes, *, partial):
    step = {
        "id": step_id,
        "operation": record.get("operation"),
        "status": "missing",
        "manifest_sha256": None,
        "arrays": [],
        "scalars": {},
        "provenance": {},
    }
    path = _child(folder, "manifest.json")
    if not path.is_file():
        return step, None
    if path.stat().st_size > 6 * 1024**2:
        raise ValueError(f"Step {step_id!r} manifest exceeds size budget")
    raw = path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if record.get("manifest_sha256", digest) != digest:
        raise ValueError(f"Step {step_id!r} manifest checksum mismatch")
    try:
        manifest = json.loads(raw)
    except (UnicodeDecodeError, json.JSONDecodeError):
        if not partial:
            raise
        step.update(status="failed", manifest_sha256=digest)
        return step, None
    provenance = manifest.get("provenance", {})
    arrays_path = _child(folder, manifest["array_file"])
    arrays, archive_digest = _read_arrays(arrays_path, None)
    if archive_digest != manifest["arrays_sha256"]:
        raise ValueError(f"Step {step_id!r} result array checksum mismatch")
    if sum(array.nbytes for array in arrays.values()) > remaining_bytes:
        raise ValueError("Saved workflow exceeds cumulative result array budget")
    step.update(
        operation=record.get("operation") or provenance.get("operation_id"),
        status="completed" if provenance.get("status") == "completed" else "failed",
        manifest_sha256=digest,
        arrays=[_describe_array(name, arrays[name]) for name in sorted(arrays)],
        scalars=_scalars(manifest["result"]),
        provenance=provenance,
    )
    return step, manifest.get("input_archive_sha256")


def inspect_workflow_run(workflow_folder: str | Path) -> dict:
    """Summarize a saved workflow from its manifests and verified array archives."""
    root = Path(workflow_folder).resolve()
    result = {
        "status": "missing",
        "cumulative_result_array_bytes": 0,
        "input_archive_sha256": None,
        "steps": {},
    }
    summary_path = _child(root, "workflow.json")
    partial = root.is_dir() and root.name.endswith(".partial")
    if not partial and not summary_path.is_file():
        return result

    summary = {}
    if summary_path.is_file():
        try:
            summary = json.loads(summary_path.read_bytes())
        except (UnicodeDecodeError, json.JSONDecodeError):
            if not partial:
                raise
    result["status"] = "partial" if partial else "completed"
    result["input_archive_sha256"] = summary.get("input_archive_sha256")
    records = {record["id"]: record for record in summary.get("steps", [])}
    if partial:
        # The runner writes workflow.json only after all steps have finished.
        for folder in sorted(root.iterdir()):
            if _STEP_ID.fullmatch(folder.name) and folder.is_dir():
                records.setdefault(folder.name, {})

    for step_id, record in records.items():
        folder = _child(root, record.get("folder", step_id)).resolve()
        remaining_bytes = MAX_RESULT_BYTES - result["cumulative_result_array_bytes"]
        step, input_hash = _inspect_step(
            folder, step_id, record, remaining_bytes, partial=partial
        )
        result["steps"][step_id] = step
        result["cumulative_result_array_bytes"] += sum(
            array["nbytes"] for array in step["arrays"]
        )
        if result["input_archive_sha256"] is None:
            result["input_archive_sha256"] = input_hash
    if not partial:
        result["cumulative_result_array_bytes"] = summary.get(
            "cumulative_result_array_bytes", result["cumulative_result_array_bytes"]
        )
    return result
