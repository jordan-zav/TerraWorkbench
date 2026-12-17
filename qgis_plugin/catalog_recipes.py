"""Execute catalog recipe steps through the same registered Processing algorithms."""

import numpy as np
from qgis.core import QgsApplication, QgsProcessingContext, QgsProcessingFeedback, QgsRasterLayer


def run_catalog_grid(grid, x, y, crs, algorithm_id, parameters, folder, canceled=None):
    import processing
    from ..ui.workflow_dock import available_algorithms, algorithm_defaults, saved_filter_parameters
    from ..terraworkbench_core.survey_job_products import _save_grid
    from .raster_io import read_raster_source

    algorithm = next((a for a in available_algorithms() if a.id() == algorithm_id), None)
    if algorithm is None:
        legacy = QgsApplication.processingRegistry().algorithmById(algorithm_id)
        if getattr(legacy, "legacy_id", None) is not None:
            algorithm = legacy
    if algorithm is None:
        raise ValueError("Recipe filter is not in the Filter Stack catalog: " + algorithm_id)
    defaults = algorithm_defaults(algorithm, diagnostics=True)
    if set(parameters) - set(defaults):
        raise ValueError("Unknown or fixed catalog parameters cannot be overridden")
    values = {**defaults, **saved_filter_parameters(algorithm_id, parameters)}
    # Preserve the legacy explicit-date fallback: adding today's source default
    # here would make an old recipe indistinguishable from an explicit choice.
    if "USE_METADATA_DATE" not in parameters:
        values.pop("USE_METADATA_DATE", None)
    for key, value in values.items():
        if value is not None and (isinstance(value, bool) or not isinstance(value, (int, float)) or not np.isfinite(value)):
            raise ValueError("Catalog parameters must be finite numbers or optional nulls: " + key)
    if canceled and canceled():
        raise InterruptedError("Catalog filter canceled")
    source = folder / "catalog-input"
    source.mkdir()
    _save_grid(source, x, y, grid, crs, np.ones(1, dtype=bool), folder, include_step=False)
    layer = QgsRasterLayer(str(source / "grid.tif"), "Recipe grid", "gdal")
    context = QgsProcessingContext()

    class Feedback(QgsProcessingFeedback):
        def isCanceled(self):
            return bool(canceled and canceled()) or super().isCanceled()

    outputs = {"OUTPUT": str(folder / "catalog-output.tif")}
    if algorithm.name() == "tilt" and any(
        values.get(key) is not None and values[key] >= 0 for key in ("NOISE_SCALE", "CROSSOVER_RMS")
    ):
        outputs["NOISE_REVIEW"] = str(folder / "tilt-noise-review.tif")
    result = processing.run(algorithm_id, {**values, "INPUT": layer, "BAND": 1, **outputs},
                           context=context, feedback=Feedback())
    if canceled and canceled():
        raise InterruptedError("Catalog filter canceled")
    raster = read_raster_source(result['OUTPUT'], 1)
    if raster.values.shape != grid.shape or not np.allclose(
        raster.geotransform, (x[0]-(x[1]-x[0])/2, x[1]-x[0], 0,
                              y[-1]+(y[1]-y[0])/2, 0, -(y[1]-y[0]))
    ):
        raise ValueError("Catalog filter changed grid geometry")
    recipe = {"algorithm_id": algorithm_id, "parameters": values}
    if result.get("NOISE_REVIEW"):
        recipe["tilt_noise_review"] = "tilt-noise-review.tif"
    return raster.values[::-1], recipe


def run_survey_job(store, plan, *, canceled=None, progress=None):
    """Host adapter; the numerical job engine remains independent of QGIS."""
    from ..terraworkbench_core.survey_jobs import run_survey_job as run
    from .processing_history import full_paths

    return run(store, plan, canceled=canceled, progress=progress, grid_filter_runner=run_catalog_grid,
               full_paths=full_paths())
