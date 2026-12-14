import json
from pathlib import Path
import subprocess
import sys

import numpy as np
from terraworkbench_core import api

from _common import DATA, main


def run(output):
    """Run and reopen the bundled gravity-layer recipe through the facade and CLI."""
    recipe = DATA / "workflows" / "gravity_layer.json"
    definition = json.loads(recipe.read_text(encoding="utf-8"))
    api.validate_core_workflow(definition)
    result = api.run_core_workflow(recipe.read_text(encoding="utf-8"), output)
    saved = api.load_core_job(Path(result["folder"]) / "recover")
    expected = definition["steps"][0]["parameters"]["values"]
    np.testing.assert_allclose(saved["result"]["contrast"], expected, rtol=1e-8, atol=1e-8)
    validated = subprocess.run([sys.executable, "-m", "terraworkbench_core", "validate",
                                str(recipe)], check=True, capture_output=True, text=True)
    json.loads(validated.stdout)
    return {"operations": len(api.list_operations()), "output": Path(result["folder"]).name,
            "max_contrast_error": float(np.abs(saved["result"]["contrast"]-expected).max())}


if __name__ == "__main__":
    main(run)
