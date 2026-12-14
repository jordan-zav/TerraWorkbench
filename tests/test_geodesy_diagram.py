"""Geodetic calculation and sheet geometry through the headless renderers."""

from datetime import datetime, timedelta

import numpy as np
import pytest

from terraworkbench_core import geodesy_diagram, geomagnetism, rendering


@pytest.mark.parametrize(
    ("epsg", "lon", "lat"), [(26910, -124, 51), (32718, -76, -12), (27572, 3, 45)],
)
def test_convergence_uses_geodetic_centre(epsg, lon, lat):
    pyproj = pytest.importorskip("pyproj")
    crs = geodesy_diagram.resolve_crs(f"EPSG:{epsg} · test sheet")
    projection = pyproj.Proj(crs)
    x, y = projection(lon, lat)
    norths = geodesy_diagram.north_directions(crs, x, y)
    meridian = crs.geodetic_crs.prime_meridian
    native_lon = lon - np.rad2deg(meridian.longitude * meridian.unit_conversion_factor)
    assert norths.convergence_deg == pytest.approx(
        projection.get_factors(native_lon, lat).meridian_convergence, abs=1e-8,
    )
    x_north, y_north = projection(lon, lat + 0.00001)
    projected_azimuth = np.rad2deg(np.arctan2(x_north - x, y_north - y))
    assert projected_azimuth == pytest.approx(-norths.convergence_deg, abs=1e-6)
    assert norths.declination_deg is None and norths.annual_change_deg is None


def test_survey_date_evaluates_igrf_at_sheet_centre():
    pyproj = pytest.importorskip("pyproj")
    pytest.importorskip("ppigrf")
    crs = pyproj.CRS("EPSG:26910")
    lon, lat = -124.0, 51.0
    x, y = pyproj.Transformer.from_crs(4326, crs, always_xy=True).transform(lon, lat)
    date = datetime(2005, 7, 20)
    norths = geodesy_diagram.north_directions(crs, x, y, survey_date=date.date())
    expected, following = [
        geomagnetism.igrf_field([lon], [lat], [0], epoch)["declination_degrees"][0]
        for epoch in (date, date + timedelta(days=365.2425))
    ]
    assert norths.model_date == "2005-07-20"
    assert norths.declination_deg == pytest.approx(expected)
    assert norths.annual_change_deg == pytest.approx(following - expected)
    assert norths.grid_to_magnetic_deg == pytest.approx(expected - norths.convergence_deg)


@pytest.mark.parametrize("date", [None, "1800-07-20", "invalid date", "2005-07-20"])
def test_unavailable_magnetic_directions_keep_both_geodetic_norths(date, monkeypatch):
    crs = pytest.importorskip("pyproj").CRS("EPSG:26910")
    if date == "2005-07-20":
        def unavailable(*args):
            raise ImportError("ppigrf unavailable")

        monkeypatch.setattr(geomagnetism, "igrf_field", unavailable)
    norths = geodesy_diagram.north_directions(
        crs, 425000, 5650000, survey_date=date, annual_change_deg=1,
    )
    assert np.isfinite(norths.convergence_deg)
    assert norths.declination_deg is None and norths.annual_change_deg is None


@pytest.mark.parametrize("crs", [None, "CRS sin identificar", "Local Cartesian", "EPSG:4326"])
def test_only_verified_projected_crs_can_show_geodetic_norths(crs):
    system = geodesy_diagram.resolve_crs(crs)
    assert geodesy_diagram.north_directions(
        system, -75, -12, survey_date="2005-07-20", declination_deg=10,
    ) is None


@pytest.mark.parametrize(
    ("render", "aspect", "options", "rays"),
    [
        (rendering.render_map, (5, 80), {"crs": "CRS sin identificar"}, {"- N -"}),
        (rendering.render_map, (80, 5), {"crs": "EPSG:26910"}, {"GN", "★"}),
        (
            rendering.render_magnetogram, (5, 80),
            {"crs": "EPSG:26910", "declination_deg": 12, "annual_change_deg": -0.2,
             "survey_date": "invalid date"},
            {"GN", "★", "MN"},
        ),
        (
            rendering.render_magnetogram, (80, 5),
            {"crs": "EPSG:26910", "declination_deg": 0, "annual_change_deg": 0},
            {"GN", "★", "MN"},
        ),
        (rendering.render_map, (30, 30), {"crs": "EPSG:26910"}, {"GN", "★"}),
        (rendering.render_map, (50, 80), {"crs": "CRS sin identificar"}, {"- N -"}),
        (rendering.render_map, (8, 1), {"page_orientation": "portrait"}, {"- N -"}),
        (rendering.render_map, (1, 8), {"page_orientation": "landscape"}, {"- N -"}),
    ],
)
def test_sheet_elements_fit_without_collisions(render, aspect, options, rays, monkeypatch, tmp_path):
    pytest.importorskip("pyproj")
    pytest.importorskip("matplotlib")
    from matplotlib.transforms import Bbox

    def inspect(figure, *_):
        figure.canvas.draw()
        renderer = figure.canvas.get_renderer()
        map_ax, panel, colorbar, *diagram = figure.axes

        def bbox(artist):
            return artist.get_window_extent(renderer)

        sheet, outer = [
            bbox(next(artist for artist in figure.artists if artist.get_gid() == gid))
            for gid in ("sheet-frame", "map-outer-frame")
        ]
        bar, note = colorbar.get_tightbbox(renderer), bbox(figure.texts[-1])
        assert not bar.overlaps(note)
        legend = Bbox.union([bar, note])
        if colorbar._colorbar.orientation == "horizontal":
            assert legend.ymax < outer.ymin
            top_gap = min(bbox(text).ymin for text in figure.texts[:-1]) - outer.ymax
            bottom_gap = legend.ymin - max(panel.bbox.ymax, *(ax.bbox.ymax for ax in diagram), 0)
            assert top_gap == pytest.approx(bottom_gap, abs=1)
            assert bottom_gap > 0
        else:
            gap = legend.xmin - outer.xmax
            assert gap / figure.bbox.width == pytest.approx(0.027)
        labels = [bbox(label) for label in (map_ax.xaxis.label, map_ax.yaxis.label)]
        ticks = [bbox(label) for label in (
            *map_ax.get_xticklabels(which="both"), *map_ax.get_yticklabels(which="both"),
        ) if label.get_text()]
        assert not any(a.overlaps(b) for i, a in enumerate(ticks) for b in ticks[i + 1:])
        labels.extend(ticks)
        assert all(not legend.overlaps(label) for label in labels)
        assert legend.ymin > panel.bbox.ymax
        assert panel.bbox.ymax < labels[0].ymin
        footer = [bbox(text) for text in panel.texts]
        assert not [(a.get_text(), b.get_text()) for i, a in enumerate(panel.texts)
                    for b in panel.texts[i + 1:] if bbox(a).overlaps(bbox(b))]
        scale = next(patch for patch in panel.patches if patch.get_gid() == "scale-bar")
        assert not any(bbox(scale).overlaps(box) for box in footer)
        assert all(not box.overlaps(outer) and not box.overlaps(legend) for box in footer)
        headings = [bbox(text) for text in figure.texts[:-1]]
        assert all(box.ymin > outer.ymax for box in headings)
        bounds = [legend, outer, *labels, *footer, *headings, bbox(scale)]
        if diagram:
            inset, = diagram
            assert inset.get_gid() == "geodetic-norths"
            assert len(inset.patches) == len(rays)
            diagram_labels = [bbox(text) for text in inset.texts]
            assert all(inset.bbox.contains(*box.min) and inset.bbox.contains(*box.max)
                       for box in diagram_labels)
            assert not any(a.overlaps(b) for i, a in enumerate(diagram_labels)
                           for b in diagram_labels[i + 1:])
            assert all(not inset.bbox.overlaps(box) for box in bounds)
            bounds.append(inset.bbox)
            texts = [text.get_text() for text in inset.texts]
            assert any("Grid convergence" in text for text in texts)
            if "MN" in rays:
                assert any("GN–MN" in text for text in texts)
                assert any("Annual change" in text for text in texts)
        else:
            texts = [text.get_text() for text in panel.texts]
            assert any(text.startswith("Scale 1:") for text in texts)
        assert rays == set(texts) & {"GN", "★", "MN", "- N -"}
        assert all(sheet.contains(*box.min) and sheet.contains(*box.max) for box in bounds)
        return "audit", "png", *figure.canvas.get_width_height()

    monkeypatch.setattr(rendering, "_save", inspect)
    nx, ny = aspect
    x, y = 425000 + 50 * np.arange(nx), 5650000 + 50 * np.arange(ny)
    values = np.linspace(-750, 2000, nx * ny).reshape(ny, nx)
    render(values, x, y, tmp_path / "audit.png", dpi=120,
           title="Grid with cartographic elements", units="nT", subtitle="Test subtitle",
           source="Long technical source name to check footer separation", **options)


@pytest.mark.parametrize("language,expected", [
    ("en", ("Residual magnetic intensity", "Easting", "Northing", "Grid  ", "Source",
            "Scale", "sun-shaded", "Grid convergence", "Magnetic declination",
            "GN–MN", " W", "/yr", "Angles not to scale")),
    ("es", ("Intensidad magnética residual", "Este", "Norte", "Cuadrícula", "Fuente",
            "Escala", "sombreado solar", "Convergencia de cuadrícula", "Declinación magnética",
            "NC–NM", " O", "/año", "Ángulos fuera de escala")),
    ("pt", ("Intensidade magnética residual", "Leste", "Norte", "Grade", "Fonte",
            "Escala", "relevo sombreado", "Convergência meridiana", "Declinação magnética",
            "NQ–NM", " O", "/ano", "Diagrama esquemático")),
])
def test_sheet_uses_one_language(language, expected, tmp_path, monkeypatch):
    pytest.importorskip("pyproj")
    pytest.importorskip("matplotlib")
    save = rendering._save

    def inspect(figure, *args):
        title, x_label, y_label, *labels = expected
        map_ax, panel, _, diagram = figure.axes
        assert figure.texts[0].get_text() == title
        assert map_ax.get_xlabel() == f"{x_label} (m)"
        assert map_ax.get_ylabel() == f"{y_label} (m)"
        strings = "\n".join(text.get_text() for ax in (panel, diagram) for text in ax.texts)
        strings += "\n" + figure.texts[-1].get_text()
        assert all(label in strings for label in [title, *labels])
        renderer = figure.canvas.get_renderer()
        boxes = [label.get_window_extent(renderer) for label in diagram.texts]
        assert all(diagram.bbox.contains(*box.min) and diagram.bbox.contains(*box.max)
                   for box in boxes)
        assert not any(a.overlaps(b) for i, a in enumerate(boxes) for b in boxes[i + 1:])
        return save(figure, *args)

    monkeypatch.setattr(rendering, "_save", inspect)
    rendering.render_magnetogram(
        np.arange(16).reshape(2, 8), 584000 + 50 * np.arange(8), [5833750, 5833800],
        tmp_path / f"sheet-{language}.png", language=language, preset="auto",
        source="Hydraulic_mag_res.grd", crs="EPSG:26910", subtitle="Hydraulic",
        declination_deg=-19.5, annual_change_deg=-0.24, hillshade=True, dpi=120,
    )
