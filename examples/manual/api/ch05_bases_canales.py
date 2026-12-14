import json

import numpy as np
from terraworkbench_core import api

from _common import POINTS, main, sha256, stats, workspace


def run(output):
    """Import, derive, verify lineage, reopen and export a new channel."""
    digest = sha256(POINTS)
    store, db = workspace(output, units={"magnetic_nt": "nT"})
    channel = "centered_nt"
    store.derive(db, channel, "c('magnetic_nt')-10", "nT", new_channel_only=True)
    store = api.SurveyStore(store.root)
    values = api.read_channels(store, db, ["magnetic_nt", channel])
    np.testing.assert_allclose(values[channel], values["magnetic_nt"] - 10, atol=1e-12)
    metadata = {item["name"]: item for item in store.channels(db)}
    assert metadata[channel]["unit"] == "nT"
    lineage = store.channel_pipeline(db, channel)
    assert lineage
    (output / "lineage.json").write_text(json.dumps(lineage, indent=2), encoding="utf-8")
    store.export_csv(db, ["line_id", channel], output / "centered.csv")
    assert sha256(POINTS) == digest
    return {"channels": list(metadata), "output": "centered.csv", "unit": "nT", **stats(values[channel])}


if __name__ == "__main__":
    main(run)
