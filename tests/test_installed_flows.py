"""Synthetic acceptance flows, also copied outside the checkout by the runner.

Python 3.10 exercises the portable core; supported optional engine flows run on
3.11+. No private data, QGIS, source path injection or editable install is used.
"""
import json
from importlib.metadata import version
from pathlib import Path
import sys

import numpy as np
import pytest
from packaging.version import Version

from terraworkbench_core import api


def test_g01_workspace_correction_and_replay(tmp_path):
    source = tmp_path / "survey.csv"
    source.write_text("time,raw,reference,x,y,height,line\n" + "".join(
        f"{i},{100+i},2,{i%5},{i//5},100,L\n" for i in range(30)))
    original = source.read_bytes()
    store = api.SurveyStore(tmp_path / "workspace", create=True)
    database = store.import_file(source, text_options=api.TextImportOptions(
        columns=[api.ColumnSpec(n, "text" if n == "line" else "float")
                 for n in ("time", "raw", "reference", "x", "y", "height", "line")]))
    plan = api.create_survey_job(store, database, [{"id": "base", "operation": "formula",
        "channels": {"value": "raw", "reference": "reference"},
        "parameters": {"expression": "c('value')-c('reference')", "unit": "nT"}},
        {"id": "qc", "operation": "qc",
         "channels": {"value": "@base.value", "x": "x", "y": "y", "time": "time", "line": "line"},
         "parameters": {"maximum_time_gap": 2}},
        {"id": "grid", "operation": "grid",
         "channels": {"value": "@base.value", "x": "x", "y": "y"},
         "parameters": {"crs": "EPSG:32632", "cell_size": 1, "search_radius": 2, "neighbours": 4}}])
    if sys.version_info >= (3, 11):
        # Create a new version-pinned plan with the same connected steps.
        plan = api.create_survey_job(store, database, [*plan["steps"],
            {"id": "inverse", "operation": "inversion",
             "channels": {"value": "@base.value", "x": "x", "y": "y", "height": "height"},
             "parameters": {"crs": "EPSG:32632", "sigma": 10, "remove_median": True,
                 "options": {"cell_xy": 5, "cell_z": 5, "depth": 10, "padding": 0,
                             "max_cells": 64, "iterations": 1}}}])
    first, path = api.run_survey_job(store, plan)
    reopened = api.SurveyStore(store.root)
    replay, _ = api.run_survey_job(reopened, json.loads(json.dumps(plan)))
    assert first["state"] == replay["state"] == "complete"
    outputs = [r["steps"][0]["channels"]["value"] for r in (first, replay)]
    values = api.read_channels(reopened, database, ["raw", *outputs])
    for name in outputs:
        np.testing.assert_array_equal(values[name], np.arange(30) + 98)
    assert source.read_bytes() == original and path.is_file()
    assert first["steps"][2]["details"]["observations"] == 30
    if sys.version_info >= (3, 11):
        inversion = first["steps"][-1]
        model_path = store.root / inversion["details"]["model"]
        model = api.load_inversion_result(model_path)
        assert api.inversion_review(model, model_path.parent)["active_cells"] > 0


def test_g03_multisensor_compensation_independent_holdout():
    import pandas as pd
    rng = np.random.default_rng(120)
    unit = rng.normal(size=(600, 3))
    unit /= np.linalg.norm(unit, axis=1)[:, None]
    truth = unit * 50000.
    offset = np.array([120., -80., 45.])
    matrix = np.array([[1.03, 0, 0], [.02, .97, 0], [-.01, .015, 1.02]])
    measured = np.linalg.solve(matrix, truth.T).T + offset
    frame = pd.DataFrame(measured, columns=["bx", "by", "bz"])
    frame["time"] = np.arange(len(frame)) * .1
    frame["value"] = np.linalg.norm(measured, axis=1)
    result, corrected = api.fit_compensation(frame.iloc[:450], method="vector_norm",
        magnetic_column="value", vector_columns=["bx", "by", "bz"], time_column="time",
        reference_field_nt=50000., low_gradient_confirmed=True, max_gap_seconds=.3)
    from terraworkbench_core.magnetic_compensation import apply_vector_calibration
    heldout, _ = apply_vector_calibration(frame.iloc[450:], result["model"],
        magnetic_column="value", vector_columns=["bx", "by", "bz"])
    np.testing.assert_allclose(corrected, 50000, atol=1e-4)
    np.testing.assert_allclose(heldout["value"], 50000, atol=1e-4)
    assert result["diagnostics"]["validated"] is False


def test_g05_accepted_heading_and_sensor_guard(tmp_path):
    angle = np.arange(30) * 12.
    fit = api.fit_heading(np.zeros(30), 2 * np.cos(np.deg2rad(angle)), angle)
    path = api.save_calibration(tmp_path, fit, sensor="A", date="2020-07-30",
        row_ids=np.arange(30), inputs={"raw": "synthetic-independent-reference"},
        reference="Synthetic independent reference", accepted=True)
    assert api.load_calibration(path, sensor="A", date="2020-07-30")
    with pytest.raises(ValueError):
        api.load_calibration(path, sensor="B", date="2020-07-30")


def test_g08_inversion_review_and_section(tmp_path):
    if sys.version_info < (3, 11):
        # The distribution declares these engines only for Python >=3.11.
        assert "3.10" == f"{sys.version_info.major}.{sys.version_info.minor}"
        model = api.InversionModel([[.5, .5, .5]], [[1., 1., 1.]], [True],
                                  {"density": [2.]}, {"density": "g/cm3"})
        np.testing.assert_allclose(model.sample([[.5, .5, .5]], "density"), 2.)
        return
    x, y = np.meshgrid(np.arange(3.) * 100, np.arange(3.) * 100)
    xyz = np.column_stack([x.ravel(), y.ravel(), np.full(9, 100.)])
    output = tmp_path / "inversion"
    source = tmp_path / "inversion-input.npz"
    np.savez(source, xyz=xyz, observed=np.array([0, 1, 0, 1, 2, 1, 0, 1, 0.]),
             standard_deviation=np.ones(9))
    recipe = tmp_path / "inversion.json"
    recipe.write_text(json.dumps(dict(cell_xy=100, cell_z=100, depth=200, iterations=2)))
    import subprocess
    result = subprocess.run([sys.executable, "-m", "terraworkbench_core", "invert",
        "--kind", "susceptibility", "--input", str(source), "--recipe", str(recipe),
        "--output", str(output)], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["manifest"]["state"] == "complete"
    model = api.load_inversion_result(output / "model.npz")
    review = api.inversion_review(model, output)
    assert review
    prop = next(iter(model.properties))
    section = model.section(prop, "xy", float(model.centers[:, 2].mean()))
    assert np.isfinite(section.values).any()
    assert all((output / n).is_file() for n in ("model.npz", "model.vtk", "data.csv", "run.json"))


def test_mirage_installed_contract():
    if sys.version_info < (3, 11):
        return
    image = np.tile(np.tanh((np.arange(64) - 32) / 3), (64, 1))
    result, provenance = api.extract_lineaments(image, pixel_size=25., method="worming", heights=(0, 50))
    assert result.lines
    assert provenance["version"] == version("mirage-geo")
    assert Version("1.3") <= Version(provenance["version"]) < Version("2")
    assert provenance["geological_origin_inference"] is False


def test_artifact_location_when_requested():
    import os
    import terraworkbench_core
    checkout = os.environ.get("TERRAWORKBENCH_CHECKOUT")
    if checkout:
        assert not Path(terraworkbench_core.__file__).resolve().is_relative_to(Path(checkout).resolve())
