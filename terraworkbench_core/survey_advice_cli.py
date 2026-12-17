"""Read-only command dispatch for survey advice."""

import numpy as np


def run_advice(kind, data, *, canceled=None, raster_backend=None):
    """Evaluate a JSON/NPZ recipe using local files only."""
    from .flight_direction_advice import flight_direction_advice
    from .microlevel_advice import microlevel_advice
    from .survey_datum_advice import datum_advice
    from .survey_elevation_file import elevation_sampler
    from .survey_spacing_advice import spacing_advice
    from .tilt_noise_advice import tilt_noise_advice

    p = dict(data)
    if kind == "grid-review":
        from .grid_check_files import read_grid
        from .grid_review import review_grid

        if "raster" in p:
            p.update(read_grid(**p.pop("raster"), backend=raster_backend))
        return review_grid(**p, crs_backend=raster_backend)
    if kind == "grid-compare":
        import json
        from pathlib import Path

        from .grid_check_files import read_grid
        from .grid_compare import compare_grids

        for key in ("first", "second"):
            if "path" in p[key]:
                p[key] = read_grid(**p[key], backend=raster_backend)
        if isinstance(p.get("line_check"), str):
            p["line_check"] = json.loads(Path(p["line_check"]).read_text(encoding="utf-8-sig"))
        return compare_grids(**p, crs_backend=raster_backend)
    if kind == "grid-lines":
        from .grid_line_check import grid_line_check

        return grid_line_check(**p, canceled=canceled, crs_backend=raster_backend)
    if kind == "microlevel":
        return microlevel_advice(**p)
    if kind == "tilt":
        review, details = tilt_noise_advice(**p)
        return dict(details, review_grid=review)
    from pyproj import CRS

    crs = CRS.from_user_input(p.pop("crs"))
    if not crs.is_projected or any(axis.unit_conversion_factor != 1 for axis in crs.axis_info[:2]):
        raise ValueError("Survey advice needs metre coordinates in a projected CRS.")
    if kind == "directions":
        return flight_direction_advice(**p)
    path = p.pop("elevation_file", None)
    if kind == "spacing" and (not path or p.get("clearance") is not None):
        return spacing_advice(**p)
    if not path:
        return dict(status="inconclusive", missing=["local_elevation_file"])
    if p.get("model_type") not in ("DTM", "DSM") or not p.get("vertical_reference"):
        return dict(status="inconclusive", missing=["model_type_and_vertical_reference"])
    model_type = p.pop("model_type")
    reference = p.pop("vertical_reference")
    provenance = dict(model_type=model_type, vertical_reference=reference)
    sample = elevation_sampler(path, crs, p["xy"], margin=p.get("radius", 900.) if kind == "datum" else 0.)
    if kind == "datum":
        return dict(datum_advice(**p, sample_elevation=sample, crs=crs), elevation_model=provenance)
    return dict(spacing_advice(**p, elevation=sample(np.asarray(p["xy"])), model_type=model_type),
                elevation_model=provenance)
