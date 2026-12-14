"""Execution group labels preserve historical names and avoid collisions."""

import ast
from pathlib import Path
from types import SimpleNamespace


def test_repeated_chain_groups_preserve_existing_labels():
    # Extract the pure naming helper without importing the QGIS UI runtime.
    source = Path(__file__).resolve().parents[1] / "ui/survey_job_dialog.py"
    tree = ast.parse(source.read_text(encoding="utf8"))
    node = next(n for n in tree.body if isinstance(n, ast.FunctionDef)
                and n.name == "unique_chain_group_name")
    namespace = {}
    exec(compile(ast.Module(body=[node], type_ignores=[]), str(source), "exec"), namespace)
    unique = namespace[node.name]
    names = ["Historical chain", "BAS magnetic chain", "BAS magnetic chain (2)"]
    root = SimpleNamespace(children=lambda: [SimpleNamespace(name=lambda n=n: n) for n in names])
    assert unique(root, "New chain") == "New chain"
    assert unique(root, "BAS magnetic chain") == "BAS magnetic chain (3)"
    assert names == ["Historical chain", "BAS magnetic chain", "BAS magnetic chain (2)"]
