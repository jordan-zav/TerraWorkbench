"""Run filter stacks ending in Tilt and TGA, combined and step by step."""

import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile

import numpy as np

ROOT = Path(os.environ.get("TW_STACK_ROOT") or Path(__file__).resolve().parents[1])


def load_package():
    sys.path.append(str(Path(os.environ["QGIS_PREFIX_PATH"]) / "python" / "plugins"))
    if extra := os.environ.get("TW_QGIS_DEPS"):
        sys.path.append(extra)
    spec = importlib.util.spec_from_file_location(
        "TerraWorkbench", ROOT / "__init__.py", submodule_search_locations=[str(ROOT)])
    sys.modules["TerraWorkbench"] = package = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(package)


def main():
    from TerraWorkbench.qgis_plugin.raster_io import read_raster_source
    from TerraWorkbench.ui.workflow_dock import PipelineStep, run_filter_stack
    from test_unified_filters import make_grid

    folder = Path(tempfile.mkdtemp(prefix="tw-tilt-stack-"))
    source = os.environ.get("TW_STACK_GRID") or make_grid(folder / "input.tif", "nT")
    rtp = dict(FIELD_MODE=0, INCLINATION=60., DECLINATION=5.)
    tilt = "terraworkbench:tilt"
    recipes = {
        "tilt_harmonica": [(tilt, dict(HORIZONTAL_METHOD=0))],
        "tilt_fft": [(tilt, dict(HORIZONTAL_METHOD=1))],
        "tilt_central": [(tilt, dict(HORIZONTAL_METHOD=2, VERTICAL_POSITIVE=1))],
        "tilt_lowpass": [(tilt, dict(HORIZONTAL_METHOD=2, LOWPASS=1000.))],
        "rtp_tilt_central": [("terraworkbench:reduction_to_pole", rtp),
                             (tilt, dict(HORIZONTAL_METHOD=2, VERTICAL_POSITIVE=1))],
        "rtp_tilt_harmonica": [("terraworkbench:reduction_to_pole", rtp), (tilt, dict(HORIZONTAL_METHOD=0))],
        "tga": [("terraworkbench:total_gradient_amplitude", {})],
    }
    if os.environ.get("TW_STACK_PREPARED", "1") == "1":
        prepared = dict(FFT_PREPARATION=1, FFT_DETREND_ORDER=1)
        recipes["tilt_prepared"] = [(tilt, dict(HORIZONTAL_METHOD=2, **prepared))]
        recipes["rtp_tilt_prepared"] = [("terraworkbench:reduction_to_pole", rtp),
                                        (tilt, dict(HORIZONTAL_METHOD=2, **prepared))]
        recipes["tga_prepared"] = [("terraworkbench:total_gradient_amplitude", prepared)]
    saved = {}
    for name, steps in recipes.items():
        path, _ = run_filter_stack(str(source), 1, [PipelineStep(*step) for step in steps],
                                   output_directory=folder / name)
        values = read_raster_source(str(path), 1).values
        assert np.isfinite(values).any(), name
        saved[name] = values
    if target := os.environ.get("TW_STACK_OUTPUT"):
        np.savez_compressed(target, **saved)
    print("PASS:", json.dumps({name: int(np.isfinite(v).sum()) for name, v in saved.items()}))


if __name__ == "__main__":
    load_package()
    from qgis.core import QgsApplication
    from qgis_smoke_fixtures import qgis_smoke_application

    application = QgsApplication([], True, tempfile.mkdtemp(prefix="tw-tilt-profile-"))
    with qgis_smoke_application(application):
        from processing.core.Processing import Processing
        from TerraWorkbench.qgis_plugin.provider import TerraWorkbenchProvider

        Processing.initialize()
        provider = TerraWorkbenchProvider()
        QgsApplication.processingRegistry().addProvider(provider)
        main()
