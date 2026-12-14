import csv

import numpy as np
from terraworkbench_core import api

from _common import POINTS, main, stats, workspace


def run(output):
    """Exercise flight QC with explicit artificial 5-second timing on the bundled points."""
    source = output / "simulated_clock.csv"
    with POINTS.open(newline="") as original, source.open("w", newline="") as target:
        reader = csv.reader(original)
        writer = csv.writer(target)
        writer.writerow([*next(reader), "clock_s"])
        for index, row in enumerate(reader):
            writer.writerow([*row, 5 * index])
    store, database = workspace(source=source, output=output, units={"clock_s": "s"})
    plan = api.create_survey_job(store, database, [{
        "id": "qc", "operation": "qc",
        "channels": {"value": "magnetic_nt", "x": "easting", "y": "northing",
                     "time": "clock_s", "line": "line_id"},
        "parameters": {"maximum_time_gap": 6},
    }])
    result, manifest = api.run_survey_job(store, plan)
    channels = result["steps"][0]["channels"]
    speed_name = channels["speed"]
    speed = api.read_channels(store, database, [speed_name])[speed_name]
    assert manifest.is_file() and result["state"] == "complete"
    np.testing.assert_allclose(speed[np.isfinite(speed)], 20.)
    return {"clock": "simulated", "channels": channels, "speed_m_s": stats(speed)}


if __name__ == "__main__":
    main(run)
