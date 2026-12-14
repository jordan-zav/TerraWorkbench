"""Keep packaged code clear of the Bandit findings that block plugins.qgis.org uploads."""

import ast
from pathlib import Path
import zipfile

import pytest

ROOT = Path(__file__).resolve().parents[1]
PACKAGED = ("__init__.py", "qgis_plugin", "ui", "terraworkbench_core", "algorithms", "compat", "embedded_qpip")
BLOCKED_MODULES = {"subprocess", "pickle", "telnetlib", "ftplib"}


def _sources():
    for entry in PACKAGED:
        path = ROOT / entry
        yield from ([path] if path.is_file() else sorted(path.rglob("*.py")))


def _findings(path, text):
    findings = []
    for node in ast.walk(ast.parse(text, filename=str(path))):
        if isinstance(node, ast.Import):
            names = [alias.name.split(".")[0] for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            names = [node.module.split(".")[0]]
        else:
            names = []
        findings += [f"{path}:{node.lineno} imports {name}" for name in names if name in BLOCKED_MODULES]
        # Bandit B110/B112 flag untyped handlers: bare except, Exception or BaseException.
        broad = isinstance(node, ast.ExceptHandler) and (
            node.type is None or isinstance(node.type, ast.Name) and node.type.id in {"Exception", "BaseException"})
        if broad and len(node.body) == 1 and isinstance(node.body[0], (ast.Pass, ast.Continue)):
            findings.append(f"{path}:{node.lineno} swallows an exception with pass/continue")
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and isinstance(
            node.func.value, ast.Name
        ) and (node.func.value.id, node.func.attr) in {("os", "system"), ("os", "popen")}:
            findings.append(f"{path}:{node.lineno} calls os.{node.func.attr}")
    return findings


def test_packaged_sources_avoid_blocking_bandit_findings():
    findings = []
    for path in _sources():
        if "__pycache__" not in path.parts:
            findings += _findings(path.relative_to(ROOT), path.read_text(encoding="utf-8"))
    assert not findings, "\n".join(findings)


@pytest.mark.parametrize("snippet", [
    "import subprocess\n",
    "try:\n    x = 1\nexcept Exception:\n    pass\n",
    "try:\n    x = 1\nexcept:\n    pass\n",
    "for i in ():\n    try:\n        x = 1\n    except Exception:\n        continue\n",
    "import os\nos.system('x')\n",
])
def test_scanner_rejects_blocking_patterns(snippet):
    assert _findings(Path("sample.py"), snippet)


def test_built_archive_python_is_clean(tmp_path):
    archives = sorted((ROOT / "dist").glob("TerraWorkbench-*.zip")) if (ROOT / "dist").is_dir() else []
    if not archives:
        pytest.skip("no built archive in dist/")
    findings = []
    with zipfile.ZipFile(archives[-1]) as archive:
        for name in archive.namelist():
            if name.endswith(".py"):
                findings += _findings(Path(name), archive.read(name).decode("utf-8"))
    assert not findings, "\n".join(findings)
