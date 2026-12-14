import numpy as np
from terraworkbench_core import api

from _common import main, stats, workspace


def run(output):
    """Review the bundled survey and preserve the original while deriving a new channel."""
    store, db = workspace(output, units={"magnetic_nt": "nT"})
    store.rename_database(db, "Reviewed synthetic survey")
    copy = store.duplicate_database(db, "Working copy")
    store.derive(copy, "positive_nt", "where(c('magnetic_nt') > 0, c('magnetic_nt'), null)",
                 "nT", new_channel_only=True)
    survey = api.read_channels(store, copy, ["line_id", "magnetic_nt", "positive_nt"])
    source = api.read_channels(store, db, ["magnetic_nt"])["magnetic_nt"]
    np.testing.assert_array_equal(source, survey["magnetic_nt"])
    np.testing.assert_array_equal(np.isfinite(survey["positive_nt"]), source > 0)
    assert store.channel_pipeline(copy, "positive_nt")
    rows_by_line = {str(line): stats(source[survey["line_id"] == line])
                    for line in np.unique(survey["line_id"])}
    assert all(row["finite"] == 96 for row in rows_by_line.values())
    store.export_csv(copy, ["line_id", "magnetic_nt", "positive_nt"], output / "positive.csv")
    return {"rows": len(source), "unit": "nT", "new_channel": "positive_nt",
            "line_statistics_nt": rows_by_line}


if __name__ == "__main__":
    main(run)
