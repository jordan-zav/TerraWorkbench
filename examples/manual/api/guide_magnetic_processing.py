import json

import numpy as np
from terraworkbench_core import api

from _common import main, stats, workspace


def run(output):
    """Save and replay the grid and microlevel steps supported by the bundled CSV."""
    store, database = workspace(output, units={"magnetic_nt": "nT"})
    crs = "EPSG:32718"
    xy = {"x": "easting", "y": "northing"}
    plan = api.create_survey_job(store, database, [
        {"id": "grid", "operation": "grid", "channels": {**xy, "value": "magnetic_nt"},
         "parameters": {"crs": crs, "cell_size": 100., "search_radius": 450., "neighbours": 8}},
        {"id": "microlevel", "operation": "microlevel", "channels": {**xy, "value": "magnetic_nt"},
         "parameters": {"crs": crs, "grid_step": "grid", "line_azimuth": 90.,
                        "across_wavelength": 500., "along_wavelength": 2500.}},
    ])
    recipe = output / "recipe.json"
    recipe.write_text(json.dumps(plan, indent=2), encoding="utf-8")
    first, _ = api.run_survey_job(store, plan)
    second, _ = api.run_survey_job(store, json.loads(recipe.read_text(encoding="utf-8")))
    assert first["state"] == second["state"] == "complete"
    names = [result["steps"][-1]["channels"]["value"] for result in (first, second)]
    assert names[0] != names[1]
    values = api.read_channels(store, database, names)
    np.testing.assert_array_equal(values[names[0]], values[names[1]])
    details = first["steps"][-1]["details"]
    with np.load(store.root / details["grid"]) as data:
        grids, _ = api.apply_proposals(data["values"], 100., [
            {"name": "rtp", "steps": [{"filter": "RTP"}]}
        ], inclination=-20., declination=0.)
    np.save(output / "rtp.npy", grids["rtp"])
    return {"recipe": recipe.name, "microlevel_channels": names, "rtp_nt": stats(grids["rtp"]),
            "missing_sample_inputs": ["acquisition clock", "survey date", "reviewed controls"]}


if __name__ == "__main__":
    main(run)
