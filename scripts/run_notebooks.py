"""Execute Core tutorials with this interpreter and record lightweight evidence."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import time


ROOT = Path(__file__).resolve().parents[1]


def execute_notebooks(output, *, names=None):
    """Run each notebook in a fresh kernel and working directory, failing on errors."""
    import nbformat
    from jupyter_client import KernelManager
    from nbclient import NotebookClient

    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    sources = sorted((ROOT / "notebooks").glob("[0-9][0-9]_*.ipynb"))
    if names is not None:
        sources = [p for p in sources if p.name in names]
    if not sources:
        raise ValueError("No tutorial notebooks selected")
    records = []
    for source in sources:
        notebook = nbformat.read(source, as_version=4)
        nbformat.validate(notebook)
        manager = KernelManager(kernel_name="python3")
        # Do not rely on a user kernelspec pointing to a different environment.
        manager.kernel_spec.argv = [sys.executable, "-m", "ipykernel_launcher", "-f", "{connection_file}"]
        start = time.perf_counter()
        with tempfile.TemporaryDirectory(prefix="tw-nb-run-") as working:
            env = dict(os.environ, TW_NOTEBOOK_ROOT=str(ROOT), PYTHONDONTWRITEBYTECODE="1")
            client = NotebookClient(notebook, km=manager, timeout=300,
                                    resources={"metadata": {"path": working}},
                                    record_timing=False)
            client.execute(env=env, cleanup_kc=True)
        for cell in notebook.cells:
            for item in cell.get("outputs", []):
                if item.output_type == "error":
                    raise RuntimeError(f"{source.name}: notebook error")
                if item.output_type in ("display_data", "execute_result"):
                    if any(k.startswith("image/") for k in item.data):
                        raise ValueError("Tutorial outputs must remain lightweight")
        nbformat.write(notebook, output / source.name)
        if (output / source.name).stat().st_size > 100_000:
            raise ValueError(f"Notebook output too large: {source.name}")
        records.append({"notebook": source.name, "seconds": round(time.perf_counter()-start, 3),
                        "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
                        "executed_sha256": hashlib.sha256((output/source.name).read_bytes()).hexdigest(),
                        "code_cells": sum(c.cell_type == "code" for c in notebook.cells),
                        "status": "passed"})
        print(f"{source.name}: PASS ({records[-1]['seconds']} s)", flush=True)
    (output / "execution.json").write_text(json.dumps(
        {"python": sys.executable, "version": sys.version, "records": records}, indent=2)+"\n",
        encoding="utf-8")
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    execute_notebooks(args.output)


if __name__ == "__main__":
    main()
