"""Quick Plot input decisions without starting QGIS."""

import importlib
from pathlib import Path

import numpy as np
import pytest


@pytest.fixture
def options(monkeypatch):
    root = Path(__file__).resolve().parents[1]
    monkeypatch.syspath_prepend(str(root.parent))
    return importlib.import_module(f"{root.name}.qgis_plugin.quick_plot_options")


@pytest.mark.parametrize(("kind", "bands", "fields", "expected"), [
    ("raster", 1, (), "raster"),
    ("raster", 3, (), None),
    ("point", 0, ("magnetic_nt",), "grid"),
    ("line", 0, ("magnetic_nt",), "grid"),
    ("polygon", 0, ("magnetic_nt",), None),
    ("point", 0, (), None),
    (None, 0, (), None),
])
def test_input_route(options, kind, bands, fields, expected):
    assert options.plot_route(kind, band_count=bands, fields=fields) == expected


def test_numeric_field_prefers_product_and_skips_navigation(options):
    fields = ("fid", "easting", "line_id", "magnetic_nt", "gravity_mgal")
    assert options.preferred_field(fields, "Survey gravity") == "gravity_mgal"
    assert options.preferred_field(tuple(reversed(fields)), "Survey MAG") == "magnetic_nt"
    assert options.preferred_field(fields, "Survey") == "magnetic_nt"
    assert options.preferred_field(("fid", "my_channel"), "Survey") == "my_channel"


def test_cell_size_uses_cross_line_spacing_then_point_density(options):
    xy = np.array([(x, y) for x in (0, 100, 200) for y in (0, 10, 20)])
    assert options.suggested_cell_size(xy, np.repeat([1, 2, 3], 3)) == pytest.approx(25)
    expected = np.sqrt(200 * 20 / 9)
    assert options.suggested_cell_size(xy, None) == pytest.approx(expected)
    assert options.suggested_cell_size(xy, np.zeros(9)) == pytest.approx(expected)
    with pytest.raises(ValueError, match="two-dimensional"):
        options.suggested_cell_size(xy[:3], None)
