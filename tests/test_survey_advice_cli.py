import json

import numpy as np

from terraworkbench_core.cli import main
from terraworkbench_core.survey_job_products import _level


def test_cli_spacing_without_elevation_file(tmp_path, capsys):
    source = tmp_path / "survey.npz"
    recipe = tmp_path / "advice.json"
    np.savez(source, points=[[0, 0], [0, 30], [200, 0], [200, 30]], radar=[100.]*4)
    recipe.write_text(json.dumps(dict(
        crs="EPSG:32719", xy={"$array": "points"}, clearance={"$array": "radar"},
        tracks=[[0, 1], [3, 2]],
    )), encoding="utf-8")
    assert main(["survey-advice", "spacing", str(recipe), "--input", str(source)]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["ratio"] == [2.]*4
    assert not result["review"]


def test_constant_review_preserves_leveling():
    x, y, field, height, label, control = [], [], [], [], [], []
    for i, east in enumerate(range(0, 800, 100)):
        for north in (0, 50, 100):
            x.append(east)
            y.append(north)
            field.append(north * (4 if i == 7 else .1))
            height.append(100 if i != 7 else 210)
            label.append(f"flight_{i}")
            control.append(0)
    for east in range(0, 800, 100):
        x.append(east)
        y.append(50)
        field.append(5.)
        height.append(100.)
        label.append("tie")
        control.append(1)
    arrays = {key: np.asarray(values) for key, values in
              zip(("x", "y", "value", "height", "line", "control"), (x, y, field, height, label, control))}
    result, details = _level(arrays, {"crs": "EPSG:32719"})
    prior, comparison = _level({k: v for k, v in arrays.items() if k != "height"}, {})
    np.testing.assert_array_equal(result["value"], prior["value"])
    assert details["statistics"] == comparison["statistics"]
    outlier = next(row for row in details["misties"] if row["line_a"] == "flight_7")
    assert outlier["height_difference"] == 110
    assert outlier["gradient"] == 4
    assert {"gradient", "height_difference"} <= set(outlier["review_reasons"])
