import numpy as np
from terraworkbench_core import api

from _common import main, stats
from _inversion import invert


def run(output):
    """Reopen a model, inspect its fit and save a horizontal section as a table."""
    folder, summary = invert(output, "gravity")
    model = api.load_inversion_result(folder / "model.npz")
    review = api.inversion_review(model, folder)
    assert review["active_cells"] > 0
    prop = next(iter(model.properties))
    section = model.section(prop, "xy", float(np.mean(model.centers[:, 2])))
    np.save(output / "section.npy", section.values)
    return {**summary, "property": prop, "unit": model.units[prop], "section": stats(section.values),
            "active_cells": int(review["active_cells"])}


if __name__ == "__main__":
    main(run)
