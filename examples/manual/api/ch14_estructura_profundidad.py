import numpy as np
from _common import main, operation, raster, stats


def run(output):
    """Compare the three source-depth estimators on the bundled magnetic raster."""
    field, x, y = raster("magnetic_anomaly")
    # Match the explicitly documented exercise and its Processing form defaults.
    windows = {"window_size": 15, "stride": 3, "max_relative_residual": .2,
               "max_condition": 1e6}
    controls = {
        "euler": {**windows, "structural_index": 1., "max_relative_depth_error": .2},
        "spi": {"source_model": "contact", "min_amplitude": 0., "prominence": 0.},
        "werner": windows,
    }
    summary = {}
    for method, options in controls.items():
        result = operation("depth.interpret_grid", method=method, x=x, y=y, elevation=0.,
                           field=field, depth_bounds=(0., 5000.), **options)
        solutions = result["solutions"]
        depths = [row["depth"] for row in solutions]
        assert solutions and min(depths) >= 0. and max(depths) <= 5000.
        np.savetxt(output / f"{method}_depth_m.csv",
                   [[row["x"], row["y"], row["depth"]] for row in solutions],
                   delimiter=",", header="easting,northing,depth_m", comments="")
        summary[method] = {"solutions": len(depths), "depth_m": stats(depths),
                           "rejected": result["rejected"]}
    return summary


if __name__ == "__main__":
    main(run)
