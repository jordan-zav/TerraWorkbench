"""Execute public Core notebooks; no QGIS, downloads or private data."""

import json
import os
from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]


def test_core_notebooks_end_to_end(tmp_path):
    # Jupyter imports can load Jedi and change the process recursion limit.
    # Keep that optional stack out of the numerical test interpreter.
    limit = sys.getrecursionlimit()
    output = tmp_path / "executed"
    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts/run_notebooks.py"), "--output", str(output)],
        cwd=ROOT, capture_output=True, text=True, timeout=300,
        env={k: v for k, v in os.environ.items() if k != "TW_KEMESS_CSV"},
    )
    assert result.returncode == 0, result.stdout + result.stderr
    records = json.loads((output / "execution.json").read_text())["records"]
    assert len(records) == 9
    assert all(r["status"] == "passed" for r in records)
    assert all(r["code_cells"] == 3 for r in records if r["notebook"][:2] <= "05")
    tour = next(r for r in records if r["notebook"] == "06_workflow_tour.ipynb")
    assert tour["code_cells"] == 8
    assert tour["seconds"] < 60, tour
    kemess = json.loads((output / "07_search_iii_kemess.ipynb").read_text(encoding="utf-8"))
    streams = [
        "".join(item["text"])
        for cell in kemess["cells"]
        for item in cell.get("outputs", [])
        if item["output_type"] == "stream"
    ]
    assert len(streams) == 1
    assert "Field steps skipped." in streams[0]
    assert sys.getrecursionlimit() == limit
