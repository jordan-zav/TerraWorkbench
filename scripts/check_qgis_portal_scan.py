"""Require clean QGIS portal scans on an installable TerraWorkbench ZIP."""

import argparse
from importlib.metadata import version
import json
from pathlib import Path, PurePosixPath
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import BadZipFile, ZipFile


def scan(package):
    with TemporaryDirectory(prefix="tw-portal-scan-") as folder:
        with ZipFile(package) as archive:
            for name in archive.namelist():
                path = PurePosixPath(name)
                if (not path.parts or path.parts[0] != "TerraWorkbench"
                        or ".." in path.parts or "\\" in name or ":" in name):
                    raise ValueError(f"Unexpected plugin ZIP path: {name!r}")
            archive.extractall(folder)
        plugin = Path(folder) / "TerraWorkbench"
        python_files = sum(1 for path in plugin.rglob("*.py") if path.is_file())
        if not python_files or not (plugin / "metadata.txt").is_file():
            raise ValueError("Expected a TerraWorkbench plugin with Python files and metadata.txt.")
        report = {
            "zip": str(package.resolve()),
            "files": sum(1 for path in plugin.rglob("*") if path.is_file()),
            "python_files": python_files,
        }
        tools = {
            "bandit": ("bandit", "-r", "TerraWorkbench", "-l", "--ignore-nosec", "-f", "json", "-q"),
            "detect-secrets": ("detect_secrets", "scan", "--all-files", "--no-verify", "."),
            "flake8": ("flake8", "--isolated", "--disable-noqa", "--select=F,E9", "TerraWorkbench"),
        }
        for name, args in tools.items():
            result = subprocess.run(
                [sys.executable, "-m", *args], cwd=folder, capture_output=True,
                encoding="utf-8", errors="replace", timeout=300,
            )
            check = {"exit_code": result.returncode, "issues": None}
            report[name] = check
            if result.stderr.strip():
                check["stderr"] = result.stderr.strip()
            if result.returncode not in ((0, 1) if name != "detect-secrets" else (0,)):
                check["error"] = result.stdout.strip() or "Scanner failed."
                continue
            check["version"] = version(name)
            try:
                if name == "flake8":
                    details = result.stdout.splitlines()
                    issues = len(details)
                else:
                    output = json.loads(result.stdout)
                    details = output["results"]
                    issues = len(details) if name == "bandit" else sum(map(len, details.values()))
                    if name == "bandit" and output["errors"]:
                        check["error"] = output["errors"]
                check.update(issues=issues, results=details)
            except (ValueError, KeyError, TypeError, AttributeError) as error:
                check["error"] = f"Invalid scanner output: {error}"
        report["passed"] = all(
            report[name]["issues"] == 0 and report[name]["exit_code"] == 0 and "error" not in report[name]
            for name in tools
        )
        return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--zip", type=Path, required=True)
    args = parser.parse_args()
    try:
        report = scan(args.zip)
    except (BadZipFile, OSError, ValueError, subprocess.TimeoutExpired) as error:
        report = {"zip": str(args.zip), "passed": False, "error": str(error)}
    print(json.dumps(report, indent=2))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
