"""Method controls reflect actual consumed Processing arguments."""

import ast
from pathlib import Path

import pytest

from terraworkbench_core.gridding_parameters import (
    BLANKING_PARAMETERS, COMMON_PARAMETERS, METHOD_PARAMETERS, parameters_for_method,
)


@pytest.mark.parametrize("method, expected", [
    (0, {"POWER", "NEIGHBORS", "SEARCH_RADIUS"}),
    (1, {"SEARCH_RADIUS"}),
    (2, {"TPS_SMOOTHING", "SEARCH_RADIUS"}),
    (3, {"TPS_SMOOTHING", "TPS_NEIGHBORS", "SEARCH_RADIUS"}),
    (4, {"SINC_RADIUS", "SINC_SPACING", "SINC_SPACING_Y", "SINC_BLANKING"}),
    (5, {"RANGRID_AVERAGE", "RANGRID_TOLERANCE", "RANGRID_PASS_TOLERANCE",
         "RANGRID_MAX_ITERATIONS", "RANGRID_TENSION", "RANGRID_COARSE_GRID",
         "RANGRID_SEARCH_RADIUS", "RANGRID_BLANKING", "RANGRID_DESAMPLE",
         "RANGRID_WEIGHT_POWER", "RANGRID_WEIGHT_SLOPE",
         "ALLOW_LARGE_MINIMUM_CURVATURE_GRID"}),
    (6, {"CROSS_METHOD", "WORKING_FACTOR", "GRID_LINE_AZIMUTH", "GRADIENT_FIELD", "LINE_TREND", "LINE_GAP", "SAMPLE_GAP", "LINE_BLANKING"}),
])
def test_only_consumed_controls_belong_to_each_method(method, expected):
    assert set(parameters_for_method(method)) == set(COMMON_PARAMETERS) | expected
    assert set(METHOD_PARAMETERS[method]) == expected


def test_contract_covers_every_declared_algorithm_parameter():
    root = Path(__file__).resolve().parents[1]
    tree = ast.parse((root / "algorithms/survey_gridding.py").read_text(encoding="utf-8"))
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef)
               and n.name == "SurveyPointGriddingAlgorithm")
    aliases = {n.targets[0].id: n.value.value for n in cls.body
               if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name)
               and isinstance(n.value, ast.Constant) and isinstance(n.value.value, str)}
    declared = set()
    for node in ast.walk(cls):
        if not isinstance(node, ast.Call):
            continue
        constructor = isinstance(node.func, ast.Name) and node.func.id.startswith("QgsProcessingParameter")
        source_field = isinstance(node.func, ast.Attribute) and node.func.attr == "_add_source_field"
        if (constructor or source_field) and node.args:
            value = node.args[0]
            if isinstance(value, ast.Constant):
                declared.add(value.value)
            elif isinstance(value, ast.Attribute):
                declared.add(aliases[value.attr])
    # Gap and method-specific blanking controls are declared in loops.
    declared.update(("LINE_GAP", "SAMPLE_GAP", *BLANKING_PARAMETERS.values()))
    assert declared == set(COMMON_PARAMETERS).union(*METHOD_PARAMETERS.values(), {"SURVEY_SOURCE"})
    assert "POWER" not in parameters_for_method(5)
    assert "NEIGHBORS" not in parameters_for_method(1)
    with pytest.raises(KeyError):
        parameters_for_method(7)
