"""Build and verify core distributions outside the checkout.

--installed tests the active environment (never injects source paths).
Otherwise build wheel and sdist from a minimal source copy, install each in a
fresh venv and run the public API/CLI/flow acceptance tests plus pip check.
TEMP controls all temporary work; --work-dir preserves evidence for review.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
TESTS = ("test_public_api.py", "test_cli.py", "test_installed_flows.py", "test_operation_snapshots.py")


def run(command, *, cwd, log=None):
    result = subprocess.run(command, cwd=cwd, text=True, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT,
                            env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1",
                                     TERRAWORKBENCH_CHECKOUT=str(ROOT)))
    if log:
        Path(log).write_text(result.stdout, encoding="utf-8")
    print(result.stdout, end="")
    result.check_returncode()


def inspect_artifact(path):
    """Reject leaked source/data trees; require license and typing marker."""
    if path.suffix == ".whl":
        with zipfile.ZipFile(path) as archive:
            names = archive.namelist()
        assert all(n.startswith("terraworkbench_core/") or ".dist-info/" in n for n in names)
    else:
        with tarfile.open(path) as archive:
            names = [n.name.split("/", 1)[-1] for n in archive.getmembers() if n.isfile()]
        assert all(n.startswith(("terraworkbench_core/", "terraworkbench.egg-info/")) or
                   n in {"LICENSE", "pyproject.toml", "MANIFEST.in", "PKG-INFO", "setup.cfg"}
                   for n in names), names
    assert any(n.endswith("/py.typed") for n in names)
    assert any(n.endswith("LICENSE") for n in names)
    assert not any("__pycache__" in n or n.endswith(".pyc") for n in names)
    return names


def installed(python, work):
    probe = work / "probe"
    probe.mkdir(parents=True, exist_ok=True)
    for name in TESTS:
        shutil.copyfile(ROOT / "tests" / name, probe / name)
    run([str(python), "-m", "pip", "check"], cwd=probe, log=work / "pip-check.log")
    run([str(python), "-I", "-m", "pytest", "-q", "-ra", str(probe),
         "-o", "cache_dir=" + str(work / "pytest-cache"),
         "--junitxml=" + str(work / "installed.xml")], cwd=probe, log=work / "installed.log")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--installed", action="store_true")
    parser.add_argument("--work-dir", type=Path)
    parser.add_argument("--artifact", type=Path)
    parser.add_argument("--python", default=sys.executable)
    parser.add_argument("--extras", default="all")
    args = parser.parse_args(argv)
    work = args.work_dir or Path(tempfile.mkdtemp(prefix="tw_core_install_"))
    work.mkdir(parents=True, exist_ok=True)
    if args.installed:
        installed(args.python, work)
        return 0
    if args.artifact:
        artifacts = [args.artifact.resolve()]
    else:
        source = work / "source"
        source.mkdir()
        for name in ("pyproject.toml", "LICENSE", "MANIFEST.in"):
            shutil.copyfile(ROOT / name, source / name)
        shutil.copytree(ROOT / "terraworkbench_core", source / "terraworkbench_core",
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        run([args.python, "-m", "build", str(source), "--outdir", str(work / "dist")],
            cwd=work, log=work / "build.log")
        artifacts = sorted((work / "dist").glob("*"))
    for artifact in artifacts:
        names = inspect_artifact(artifact)
        case = work / artifact.name.replace(".", "_")
        case.mkdir()
        (case / "inventory.json").write_text(json.dumps(names, indent=2), encoding="utf-8")
        venv = case / "venv"
        run([args.python, "-m", "venv", str(venv)], cwd=work)
        python = venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        run([str(python), "-m", "pip", "install", str(artifact) + "[" + args.extras + "]", "pytest"],
            cwd=case, log=case / "install.log")
        installed(python, case)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
