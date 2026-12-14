"""Preferred magnetic TGA terminology preserves persisted AS recipe contracts."""

import json

import numpy as np

from terraworkbench_core.filter_recipes import apply_proposals
from terraworkbench_core.magnetic_pipeline import MagneticPipelineOptions, magnetic_grid_products
from terraworkbench_core.survey_jobs import _readable_output_name


def test_load_legacy_analytic_signal_recipe_and_keep_explicit_output(tmp_path):
    path = tmp_path / "legacy-recipe.json"
    path.write_text(json.dumps([{
        "name": "AS analytic signal amplitude", "base": "raw",
        "steps": [{"filter": "AS"}],
    }]), encoding="utf-8")
    recipe = json.loads(path.read_text(encoding="utf-8"))
    yy, xx = np.indices((32, 32))
    field = np.sin(2 * np.pi * xx / 32) + np.cos(2 * np.pi * yy / 32)
    products, provenance = apply_proposals(
        field, 1, recipe, padding=0, composite_derivative_method="fft"
    )
    assert list(products) == ["AS analytic signal amplitude"]
    expected = (2 * np.pi / 32) * np.sqrt(
        np.cos(2 * np.pi * xx / 32) ** 2
        + np.sin(2 * np.pi * yy / 32) ** 2 + field ** 2
    )
    np.testing.assert_allclose(products[recipe[0]["name"]], expected, atol=1e-12)
    assert '"filter": "AS"' in json.dumps(provenance)
    assert recipe[0]["steps"] == [{"filter": "AS"}]


def test_magnetic_pipeline_keeps_as_key_with_total_gradient_values():
    yy, xx = np.indices((16, 16))
    products, _ = magnetic_grid_products(
        np.sin(xx) + np.cos(yy), (1, 1), MagneticPipelineOptions(90, 0)
    )
    np.testing.assert_allclose(products["AS"], np.sqrt(
        products["DX"] ** 2 + products["DY"] ** 2 + products["DZ_1VD"] ** 2
    ), atol=1e-12)


def test_new_channel_names_prefer_tga_for_both_legacy_and_catalog_filters():
    for parameters in ({"product": "AS"}, {"algorithm_id": "terraworkbench:mag_as"}):
        assert _readable_output_name("filter", "value", {"value": "MagRTC"}, parameters) == "MagRTC_tga"
