import numpy as np
from terraworkbench_core import api
from _common import POINTS, main, stats, workspace


def run(output):
    """Inspect and import bundled survey points, then read a reproducible line profile."""
    metadata = api.inspect_text(POINTS)
    store, db = workspace(output, units={"magnetic_nt": "nT", "gravity_mgal": "mGal",
                                         "height_m": "m", "easting": "m", "northing": "m"})
    columns = ["easting", "northing", "line_id", "magnetic_nt", "gravity_mgal", "height_m"]
    assert metadata["columns"] == columns and metadata["sep"] == ","
    survey = api.read_channels(store, db, columns)
    source = np.loadtxt(POINTS, delimiter=",", skiprows=1, usecols=(0, 1))
    assert len(survey["easting"]) == len(source) == 2304
    np.testing.assert_array_equal(survey["easting"], source[:, 0])
    np.testing.assert_array_equal(survey["northing"], source[:, 1])
    lines = np.unique(survey["line_id"])
    mask = survey["line_id"] == lines[0]
    assert mask.sum() == 96
    store.export_csv(db, ["line_id", "easting", "northing", "magnetic_nt"], output / "lines.csv")
    return {"rows": len(source), "lines": len(lines), "columns": columns, "line": str(lines[0]),
            "first_line_nt": stats(survey["magnetic_nt"][mask])}


if __name__ == "__main__":
    main(run)
