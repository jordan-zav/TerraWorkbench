import json
from pathlib import Path

import numpy as np
import pytest

from terraworkbench_core import cli, rendering
from terraworkbench_core.color_ramps import (
    apply_color_ramp,
    list_color_ramps,
    load_georamp_recipe,
)
from terraworkbench_core.operation_jobs import load_core_job
from terraworkbench_core.operations import run_operation
from terraworkbench_core.operation_workflows import run_core_workflow
from terraworkbench_core.rendering import (
    render_magnetogram,
    render_map,
    render_stacked_profiles,
)
from terraworkbench_core.workflow_graph import operation_signature_ports


def _recipe(**overrides):
    return {
        "format": "georamp-recipe",
        "version": 1,
        "ramp": "blue_white_red",
        "method": "linear",
        "render": "continuous",
        "invert": False,
        "band": 1,
        "bins": 39,
        "sigma": 2,
        "shift_log": False,
        "compact_legend": False,
        **overrides,
    }


def test_builtin_ramps():
    expected = """
        classic_geophysics intense_geophysics full_spectrum viridis terrain
        blue_white_red grayscale turbo plasma inferno magma cividis cubehelix
        spectral coolwarm seismic jet rainbow ocean bathymetry elevation hot
        copper blue_green green_magenta ice_fire earth
    """
    assert list_color_ramps() == sorted(expected.split())
    for name in list_color_ramps():
        colour = apply_color_ramp([[0, 1]], ramp=name, vmin=0, vmax=1)
        assert colour["ramp"] == name
        assert not np.array_equal(colour["rgba"][0, 0], colour["rgba"][0, 1])


def test_load_recipe_from_dict_and_file(tmp_path):
    raw = _recipe(ramp=[[0, "#102030"], [1, "#80AABBCC"]], percentiles=[1, 99])
    path = tmp_path / "ramp.json"
    path.write_text(json.dumps(raw), encoding="utf-8-sig")
    expected = dict(
        raw,
        ramp=[[0.0, "#102030"], [1.0, "#80aabbcc"]],
        manual_limits=None,
        curve=None,
    )
    assert load_georamp_recipe(raw) == expected
    assert load_georamp_recipe(path) == load_georamp_recipe(json.dumps(raw)) == expected
    path.write_text(
        '{"format":"georamp-recipe","format":"georamp-recipe"}', encoding="utf-8"
    )
    with pytest.raises(ValueError, match="duplicate"):
        load_georamp_recipe(path)


@pytest.mark.parametrize(
    "overrides",
    [
        {"format": "other"},
        {"version": True},
        {"ramp": "missing"},
        {"ramp": [[0, "#000000"], [0, "#FFFFFF"]]},
        {"ramp": [[0, "#XYZXYZ"], [1, "#FFFFFF"]]},
        {"render": "indexed"},
        {"method": "invalid"},
        {"invert": 1},
        {"band": 0},
        {"sigma": float("nan")},
        {"percentiles": [-1, 99]},
        {"manual_limits": [1, 0]},
        {"percentiles": [1, 99], "manual_limits": [-1, 1]},
        {"method": "custom"},
        {"method": "gamma", "gamma": 0},
        {"unexpected": "field"},
    ],
)
def test_reject_invalid_recipes(overrides):
    with pytest.raises(ValueError):
        load_georamp_recipe(_recipe(**overrides))


def test_invalid_cells_are_transparent():
    colour = apply_color_ramp(
        [[-1, 1, np.nan], [np.inf, -np.inf, -9999]],
        nodata=-9999,
        alpha=91,
        recipe=_recipe(ramp="classic_geophysics", manual_limits=[-1, 1]),
    )
    assert colour["rgba"].dtype == np.uint8
    assert colour["rgba"].shape == (2, 3, 4)
    assert colour["vmin"] == -1 and colour["vmax"] == 1
    np.testing.assert_array_equal(colour["rgba"][..., 3], [[91, 91, 0], [0, 0, 0]])
    np.testing.assert_array_equal(
        colour["rgba"][0, :2, :3], [[0, 0, 255], [255, 159, 255]]
    )


@pytest.mark.parametrize("method", ["equal_area", "symlog"])
def test_recipe_stretch_and_inversion(method):
    data = [[-10, -0.5, 0, 0, 0.1, 0.2, 1, 10]]
    recipe = _recipe(method=method, invert=True, manual_limits=[-10, 10])
    colour = apply_color_ramp(data, recipe=recipe)
    assert colour["method"] == method
    assert colour["ramp"] == "blue_white_red"
    assert not np.array_equal(
        colour["rgba"],
        apply_color_ramp(data, recipe=dict(recipe, method="linear"))["rgba"],
    )
    np.testing.assert_array_equal(
        colour["rgba"][0, [0, -1], :3], [[103, 0, 31], [5, 48, 97]]
    )
    if method == "symlog":
        np.testing.assert_array_equal(colour["rgba"][0, 2, :3], [247, 247, 247])


def test_percentiles_and_explicit_limits():
    data = np.arange(101, dtype=float)[None, :]
    colour = apply_color_ramp(data, vmin=0, recipe=_recipe(percentiles=[10, 90]))
    assert (colour["vmin"], colour["vmax"]) == (0, 90)


@pytest.mark.parametrize(
    "recipe,value,expected",
    [
        (_recipe(method="gamma", gamma=2, manual_limits=[0, 1]), 0.25, 128),
        (_recipe(method="log_linear", manual_limits=[1, 100]), 10, 128),
        (_recipe(method="log_linear", shift_log=True, manual_limits=[-1, 98]), 8, 128),
        (
            _recipe(
                method="custom",
                curve=[[0, 0], [0.25, 0.5], [1, 1]],
                manual_limits=[0, 1],
            ),
            0.25,
            128,
        ),
        (_recipe(render="discrete", bins=2, manual_limits=[0, 1]), 0.51, 255),
    ],
)
def test_stretch_midpoints_and_discrete_rendering(recipe, value, expected):
    colour = apply_color_ramp([[value]], recipe=dict(recipe, ramp="grayscale"))
    assert colour["rgba"][0, 0, 0] == expected


def test_constant_and_missing_grids():
    constant = apply_color_ramp([[4, 4]], stretch="normal")
    assert (constant["vmin"], constant["vmax"]) == (4, 4)
    missing = apply_color_ramp([[np.nan]])
    assert (missing["vmin"], missing["vmax"]) == (0, 1)
    assert not missing["rgba"].any()


_GRID = np.array([[-2, -1, 2], [-1, 1, 5], [0, np.nan, 8]])
_X = [100, 115, 140]
_Y = [210, 205, 200]
_SIGNATURES = {"png": b"\x89PNG\r\n\x1a\n", "svg": b"<?xml", "pdf": b"%PDF-"}


def _assert_figure(result, path, fmt):
    assert result["path"] == str(path)
    assert result["format"] == fmt
    if fmt == "png":
        from PIL import Image

        with Image.open(path) as image:
            assert image.size == (result["width_px"], result["height_px"])
            assert image.getbbox()
    else:
        assert result["width_px"] is None and result["height_px"] is None
    payload = path.read_bytes()
    assert len(payload) > 1000 and payload.startswith(_SIGNATURES[fmt])
    json.dumps(result, allow_nan=False)


@pytest.mark.parametrize("fmt", ["png", "svg", "pdf"])
def test_render_magnetogram(tmp_path, fmt):
    path = tmp_path / f"magnetogram.{fmt}"
    result = render_magnetogram(_GRID, _X, _Y, path, contours=True, dpi=90)
    assert result["ramp"] == "classic_geophysics"
    assert result["hillshade"] is False
    _assert_figure(result, path, fmt)


def test_render_magnetogram_hillshade(tmp_path, monkeypatch):
    shade = rendering._shade
    calls = []

    def capture_shade(rgba, data, x, y, azimuth_deg, altitude_deg):
        unshaded = rgba.copy()
        shade(rgba, data, x, y, azimuth_deg, altitude_deg)
        assert not np.array_equal(rgba[..., :3], unshaded[..., :3])
        np.testing.assert_array_equal(rgba[..., 3], unshaded[..., 3])
        calls.append((azimuth_deg, altitude_deg))

    monkeypatch.setattr(rendering, "_shade", capture_shade)
    path = tmp_path / "shaded.svg"
    result = render_magnetogram(
        _GRID, _X, _Y, path, hillshade=True, azimuth_deg=45, altitude_deg=35, dpi=90,
    )
    assert result["hillshade"] is True
    assert calls == [(45, 35)]
    assert "(equal area) (sun-shaded)" in path.read_text(encoding="utf-8")
    _assert_figure(result, path, "svg")


@pytest.mark.parametrize("fmt", ["png", "svg", "pdf"])
def test_render_map(tmp_path, fmt):
    recipe = tmp_path / "shade.json"
    recipe.write_text(
        json.dumps(_recipe(method="symlog", manual_limits=[-5, 10])), encoding="utf-8"
    )
    path = tmp_path / f"map.{fmt}"
    result = render_map(
        _GRID, _X, _Y, path, hillshade=True, georamp_recipe=recipe, units="mGal", dpi=90
    )
    assert result["ramp"] == "blue_white_red"
    assert result["hillshade"] is True
    assert (result["vmin"], result["vmax"]) == (-5, 10)
    _assert_figure(result, path, fmt)


@pytest.mark.parametrize(
    "render, options, method",
    [
        (render_magnetogram, {}, "equal_area"),
        (render_magnetogram, {"stretch": "linear"}, "linear"),
        (render_magnetogram, {"stretch": "equal_area"}, "equal_area"),
        (render_map, {}, "linear"),
        (render_map, {"stretch": "equal_area"}, "equal_area"),
        (render_magnetogram, {"stretch": "linear", "georamp_recipe": _recipe(method="equal_area")},
         "equal_area"),
    ],
)
def test_render_colorbar_uses_grid_distribution(tmp_path, monkeypatch, render, options, method):
    data = np.array([[0, 1, 2], [2, 3, 4], [6, np.nan, 100]])
    recipe = options.get("georamp_recipe")
    kwargs = dict(ramp="grayscale", vmin=0, vmax=100)
    expected = apply_color_ramp(data, stretch=method, recipe=recipe, **kwargs)
    linear = apply_color_ramp(data, recipe=recipe, **kwargs)["rgba"]

    def inspect_figure(figure, path, fmt):
        np.testing.assert_array_equal(figure.axes[0].images[0].get_array(), expected["rgba"])
        bar = figure.axes[-1]._colorbar
        good = np.isfinite(data)
        np.testing.assert_allclose(
            bar.mappable.to_rgba(data[good], bytes=True), expected["rgba"][good], atol=3,
        )
        if method == "equal_area" and recipe is None:
            assert not np.array_equal(expected["rgba"], linear)
        return str(path), "png", None, None

    monkeypatch.setattr(rendering, "_save", inspect_figure)
    render(data, [1, 2, 3], [1, 2, 3], tmp_path / "test.png", **kwargs, **options)


@pytest.mark.parametrize(
    "fmt,series",
    [
        ("png", [1, -3, 4]),
        ("svg", [[1, -3, 4], [2, 3, 0]]),
        ("pdf", {"Traverse A": [1, -3, 4], "Traverse B": [2, 3, 0]}),
    ],
)
def test_render_profiles_with_explicit_format(tmp_path, fmt, series):
    path = tmp_path / "profiles.output"
    result = render_stacked_profiles([0, 5, 10], series, path, fmt=fmt, dpi=90)
    assert (result["vmin"], result["vmax"]) == (-3, 4)
    _assert_figure(result, path, fmt)


@pytest.mark.parametrize("render", [render_magnetogram, render_map])
@pytest.mark.parametrize("aspect,mode,size", [
    (7, "auto", (10.5, 7.2)), (0.625, "auto", (7.2, 10.5)),
    (0.125, "auto", (7.2, 10.5)), (1, "auto", (10.5, 7.2)),
    (7, "portrait", (7.2, 10.5)), (0.125, "landscape", (10.5, 7.2)),
])
def test_sheet_orientation_and_map_area(render, aspect, mode, size, monkeypatch, tmp_path):
    def inspect(figure, *_):
        figure.canvas.draw()
        assert tuple(figure.get_size_inches()) == size
        frame = figure.axes[0].bbox
        assert frame.width / frame.height == pytest.approx(aspect)
        if mode == "auto" and aspect != 1:
            # 2c96554 letterboxes the map into 0.659 × 0.555 of its fixed sheet.
            old_width = min(10.5 * 0.659, 7.2 * 0.555 * aspect)
            old_fraction = old_width ** 2 / (aspect * 10.5 * 7.2)
            assert frame.width * frame.height / (figure.bbox.width * figure.bbox.height) > old_fraction
        return "audit", "png", *figure.canvas.get_width_height()

    monkeypatch.setattr(rendering, "_save", inspect)
    # Equal array dimensions, unequal coordinate spacing.
    render(_GRID, np.arange(3) * aspect, np.arange(3), tmp_path / "sheet.png",
           page_orientation=mode, dpi=120)


@pytest.mark.parametrize("render", [render_magnetogram, render_map])
def test_invalid_page_orientation(render, tmp_path):
    with pytest.raises(ValueError, match="page_orientation"):
        render(_GRID, _X, _Y, tmp_path / "sheet.png", page_orientation="square")


@pytest.mark.parametrize("render", [render_magnetogram, render_map])
def test_cartographic_sheet_ticks_and_artists(tmp_path, monkeypatch, render):
    from matplotlib import rcParams
    from matplotlib.colors import to_rgba
    from matplotlib.font_manager import findfont, fontManager, get_font
    from matplotlib.ticker import ScalarFormatter
    from matplotlib.text import Text
    from matplotlib.transforms import Bbox

    save = rendering._save
    font_keys = ("font.family", "font.sans-serif", "axes.unicode_minus")
    original_fonts = {key: rcParams[key] for key in font_keys}
    has_arial = any(font.name == "Arial" for font in fontManager.ttflist)

    def inspect_figure(figure, path, fmt):
        assert rcParams["font.family"] == ["sans-serif"]
        assert rcParams["font.sans-serif"] == ["Arial", "Liberation Sans", "Segoe UI", "DejaVu Sans"]
        assert rcParams["axes.unicode_minus"] is False
        figure.canvas.draw()
        for label in figure.findobj(Text):
            if label.get_visible() and label.get_text():
                assert label.get_fontfamily() == ["sans-serif"]
                if has_arial:
                    assert get_font(findfont(label.get_fontproperties())).family_name == "Arial"
        axes = figure.axes[0]
        for axis, example in ((axes.xaxis, "560000"), (axes.yaxis, "2930000")):
            assert isinstance(axis.get_major_formatter(), ScalarFormatter)
            assert axis.get_offset_text().get_text() == ""
            ticks = axis.get_major_ticks()
            assert all(t.tick1line.get_visible() and t.tick2line.get_visible() for t in ticks)
            assert all(t.label1.get_visible() and t.label2.get_visible() for t in ticks)
            assert example in {t.label1.get_text() for t in ticks}
        assert all(label.get_rotation() == 90 for label in axes.get_yticklabels(which="both"))
        for axis in (axes.xaxis, axes.yaxis):
            lo, hi = axis.get_view_interval()
            margin = 0.035 * (hi - lo)
            assert all(lo + margin < tick < hi - margin for tick in axis.get_majorticklocs())
            assert not any(line.get_visible() for line in axis.get_gridlines())
        renderer = figure.canvas.get_renderer()
        east = [label.get_window_extent(renderer) for label in axes.get_xticklabels(which="both")]
        north = [label.get_window_extent(renderer) for label in axes.get_yticklabels(which="both")]
        assert not any(x.overlaps(y) for x in east for y in north)
        for spine in axes.spines.values():
            assert not spine.get_path_effects()
            assert spine.get_linewidth() == 0.8
            assert spine.get_edgecolor() == to_rgba("#0f172a")
        sheet = next(artist for artist in figure.artists if artist.get_gid() == "sheet-frame")
        assert not sheet.get_fill()
        frame = sheet.get_window_extent(renderer)
        assert sheet.get_linewidth() == 1.2
        assert sheet.get_edgecolor() == to_rgba("#0f172a")
        outer = next(artist for artist in figure.artists if artist.get_gid() == "map-outer-frame")
        assert not outer.get_fill() and outer.get_linewidth() == 1.1
        outer_bounds = outer.get_window_extent(renderer)
        tick_bounds = Bbox.union([axes.bbox, *east, *north])
        padding = renderer.points_to_pixels(4)
        np.testing.assert_allclose(outer_bounds.extents, tick_bounds.padded(padding).extents)
        assert frame.contains(*outer_bounds.min) and frame.contains(*outer_bounds.max)
        assert all(text.get_window_extent(renderer).ymin > outer_bounds.ymax
                   for text in figure.texts[:2])
        assert axes.xaxis.label.get_window_extent(renderer).ymax < outer_bounds.ymin
        assert axes.yaxis.label.get_window_extent(renderer).xmax < outer_bounds.xmin
        panel, colorbar = figure.axes[1:]
        legend = colorbar.get_tightbbox(renderer)
        assert legend.xmin > outer_bounds.xmax
        assert colorbar.bbox.height / colorbar.bbox.width == pytest.approx(22)
        assert colorbar._colorbar.outline.get_linewidth() == 0.8
        assert colorbar._colorbar.outline.get_edgecolor() == to_rgba("black")
        unit = colorbar.xaxis.label
        assert unit.get_text() == "nT" and unit.get_fontweight() == "bold"
        assert unit.get_window_extent(renderer).ymax < colorbar.bbox.ymin

        arrow = next(patch for patch in panel.patches if patch.get_gid() == "north-arrow")
        scale = next(patch for patch in panel.patches if patch.get_gid() == "scale-bar")
        north_label = next(text for text in panel.texts if text.get_text() == "- N -")
        assert len(arrow.get_xy()) == 4  # Three vertices and the closing point.
        assert len(panel.lines) == 3  # Shaft above and below the text, and the base tick.
        arrow_bounds = arrow.get_window_extent(renderer)
        north_bounds = north_label.get_window_extent(renderer)
        assert (arrow_bounds.x0 + arrow_bounds.x1) / 2 == pytest.approx(
            (north_bounds.x0 + north_bounds.x1) / 2
        )
        assert arrow_bounds.ymin > north_bounds.ymax

        for artist in (axes, arrow, scale, *panel.texts, *figure.texts):
            bounds = artist.get_window_extent(renderer)
            assert frame.contains(*bounds.min) and frame.contains(*bounds.max)
        assert frame.contains(*legend.min) and frame.contains(*legend.max)
        assert panel.bbox.ymax < axes.xaxis.label.get_window_extent(renderer).ymin
        assert (scale.get_window_extent(renderer).xmax
                < north_label.get_window_extent(renderer).xmin)

        cells = [patch for patch in panel.patches if patch is not scale and patch is not arrow]
        count = len(cells) // 2 - 5
        assert 2 <= count <= 4
        interval = cells[10].get_width()
        assert scale.get_width() == pytest.approx((count + 1) * interval)
        for row in range(2):
            assert [cell.get_facecolor() for cell in cells[row:10:2]] == [
                to_rgba("black" if (i + row) % 2 == 0 else "white") for i in range(5)
            ]
            assert [cell.get_facecolor() for cell in cells[10 + row::2]] == [
                to_rgba("black" if (i + row) % 2 == 0 else "white") for i in range(count)
            ]
        np.testing.assert_allclose([cell.get_width() for cell in cells[:10]], interval / 5)
        labels = [label.get_text() for label in panel.texts]
        assert "(meters)" in labels
        interval_metres = float(labels[1][1:])
        assert labels[2:3 + count] == [f"{i * interval_metres:g}" for i in range(count + 1)]
        span = np.ptp(axes.get_xlim())
        assert scale.get_window_extent(renderer).width == pytest.approx(
            axes.bbox.width * (count + 1) * interval_metres / span
        )
        axes_width_m = axes.bbox.width / figure.dpi * 0.0254
        assert f"Scale 1:{round(span / axes_width_m)}" in labels
        return save(figure, path, fmt)

    monkeypatch.setattr(rendering, "_save", inspect_figure)
    crs = "Local Cartesian (metres)"
    path = tmp_path / "utm.svg"
    result = render(
        _GRID, [559900, 560000, 560100], [2929900, 2930000, 2930100], path,
        crs=crs, subtitle="Residual field", source="Synthetic survey", units="nT",
    )
    assert result["crs"] == crs
    assert {key: rcParams[key] for key in font_keys} == original_fonts
    svg = path.read_text(encoding="utf-8")
    for gid in ("north-arrow", "scale-bar", "map-outer-frame", "sheet-frame"):
        assert f'id="{gid}"' in svg
    assert crs in svg and "Residual field" in svg and "Synthetic survey" in svg
    assert all(label in svg for label in ("Grid  100 × 100 m · Min", " / Max ", "GeoRamp:"))


@pytest.mark.parametrize("action", ["magnetogram", "map"])
def test_cli_cartographic_options(tmp_path, capsys, action):
    source = tmp_path / "grid.json"
    source.write_text(json.dumps({
        "values": np.nan_to_num(_GRID).tolist(), "x_axis": _X, "y_axis": _Y,
    }), encoding="utf-8")
    crs = "Local test grid"
    for flags, framed in (([], True), (["--no-frame"], False)):
        output = tmp_path / f"figure-{framed}.svg"
        assert cli.main([
            "render", action, str(source), "--output", str(output), "--crs", crs,
            "--subtitle", "Test subtitle", "--source", "Test source", "--dpi", "85", *flags,
        ]) == 0
        assert json.loads(capsys.readouterr().out)["crs"] == crs
        svg = output.read_text(encoding="utf-8")
        for label in (
            crs, "Test subtitle", "Test source", 'id="north-arrow"', 'id="scale-bar"',
            'id="map-outer-frame"', 'id="sheet-frame"',
        ):
            assert (label in svg) is framed


def test_local_grid_and_independent_badge_toggles(tmp_path):
    path = tmp_path / "local.svg"
    result = render_map(_GRID, _X, _Y, path, north_arrow=False, scale_bar=False)
    assert result["crs"] is None
    svg = path.read_text(encoding="utf-8")
    assert "Local Cartesian (metres)" in svg
    assert "Variable spacing" in svg
    assert 'id="north-arrow"' not in svg and 'id="scale-bar"' not in svg


@pytest.mark.parametrize("crs", ["EPSG:4326 · WGS 84", "Longitude/latitude (CF; datum unspecified)"])
def test_geographic_sheet_has_angular_axes_and_no_metric_scale(tmp_path, crs):
    path = tmp_path / "global.svg"
    render_map(_GRID, [-120, 0, 120], [60, 0, -60], path, crs=crs, units="m", dpi=90)
    svg = path.read_text(encoding="utf-8")
    assert "Longitude (°)" in svg and "Latitude (°)" in svg
    assert "Grid  120 × 60 °" in svg
    assert "Scale varies with latitude" in svg
    assert "Scale 1:" not in svg and 'id="scale-bar"' not in svg
    assert 'id="north-arrow"' not in svg and 'id="geodetic-norths"' not in svg


def test_projected_sheet_converts_survey_feet_to_metres_for_scale(tmp_path, monkeypatch):
    pytest.importorskip("pyproj")
    scale_bar = rendering._scale_bar
    widths = []

    def capture(panel, axes, width, label_text):
        widths.append(width)
        scale_bar(panel, axes, width, label_text)

    monkeypatch.setattr(rendering, "_scale_bar", capture)
    path = tmp_path / "survey_feet.svg"
    render_map(_GRID, [0, 100, 200], [0, 100, 200], path, crs="EPSG:2277", dpi=90)
    assert widths == pytest.approx([300 * 1200 / 3937])
    svg = path.read_text(encoding="utf-8")
    assert "Easting (US ft)" in svg and "Grid  100 × 100 US ft" in svg


def test_geographic_hillshade_uses_local_metric_gradients(tmp_path, monkeypatch):
    arrays = []

    def inspect(figure, path, fmt):
        arrays.append(np.asarray(figure.axes[0].images[0].get_array()))
        return str(path), fmt, None, None

    monkeypatch.setattr(rendering, "_save", inspect)
    data = np.broadcast_to([0.0, 10_000.0, 20_000.0], (3, 3))
    path = tmp_path / "hillshade.png"
    for crs, x, y in [
        ("EPSG:4326", [-1, 0, 1], [59, 60, 61]),
        (None, [-55_597.54, 0, 55_597.54], [-111_195.08, 0, 111_195.08]),
    ]:
        render_map(data, x, y, path, crs=crs, hillshade=True, azimuth_deg=90)
    np.testing.assert_array_equal(arrays[0][1], arrays[1][1])


def test_render_existing_destination_is_preserved(tmp_path):
    path = tmp_path / "existing.png"
    path.write_bytes(b"existing content")
    with pytest.raises(FileExistsError):
        render_map([[1]], [0], [0], path, dpi=80)
    assert path.read_bytes() == b"existing content"


def test_magnetogram_operation_and_workflow(tmp_path):
    path = tmp_path / "operation.png"
    direct = run_operation(
        "plot.magnetogram", values=_GRID, x_axis=_X, y_axis=_Y, output_path=path, dpi=90
    )
    _assert_figure(direct["result"], path, "png")
    assert set(operation_signature_ports("plot.magnetogram")["known_outputs"]) == set(
        direct["result"]
    )

    chained = tmp_path / "workflow.png"
    recipe = {
        "steps": [
            {
                "id": "response",
                "operation": "potential.layer_response",
                "parameters": {
                    "values": [[-50, 100, -50]] * 3,
                    "spacing": [25, 25],
                    "kind": "density",
                    "top_depth_m": 10,
                    "thickness_m": 50,
                },
            },
            {
                "id": "figure",
                "operation": "plot.magnetogram",
                "parameters": {
                    "values": {"$result": ["response", "predicted"]},
                    "x_axis": [0, 25, 50],
                    "y_axis": [0, 25, 50],
                    "output_path": str(chained),
                    "dpi": 90,
                },
            },
        ]
    }
    run = run_core_workflow(json.dumps(recipe), tmp_path)
    assert run["steps"][-1]["status"] == "completed"
    result = load_core_job(Path(run["folder"]) / "figure")["result"]
    _assert_figure(result, chained, "png")


def test_desktop_luts_and_recipe_rendering(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(
        str(Path(__file__).resolve().parents[1] / "desktop" / "src")
    )
    from terraworkbench_desktop.contracts import ColormapSpec
    from terraworkbench_desktop.engine import colormaps

    classic = colormaps.get_lut("classic_geophysics")
    np.testing.assert_array_equal(classic, colormaps.georamp_lut("classic_geophysics"))
    assert classic.shape == (256, 4) and not classic.flags.writeable
    # GeoRamp and the historical Desktop viridis have different sampled anchors.
    assert not np.array_equal(
        colormaps.get_lut("viridis"), colormaps.georamp_lut("viridis")
    )
    np.testing.assert_array_equal(colormaps.get_lut("viridis")[32], [71, 45, 123, 255])
    for name in list_color_ramps():
        assert colormaps.get_lut(name).shape == (256, 4)

    recipe = _recipe(method="symlog", invert=True, manual_limits=[-5, 10])
    path = tmp_path / "desktop.json"
    path.write_text(json.dumps(recipe), encoding="utf-8")
    np.testing.assert_array_equal(
        colormaps.get_lut(path), colormaps.georamp_lut(recipe)
    )
    desktop, lo, hi = colormaps.render_rgba_buffer(_GRID, ColormapSpec(name=str(path)))
    np.testing.assert_array_equal(
        desktop, apply_color_ramp(_GRID, recipe=recipe)["rgba"]
    )
    assert (lo, hi) == (-5, 10)
