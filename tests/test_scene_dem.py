import importlib.util
from pathlib import Path
import sys

import numpy as np
import pytest

gdal = pytest.importorskip("osgeo.gdal")
osr = pytest.importorskip("osgeo.osr")


@pytest.fixture(scope="module")
def dem():
    if "TerraWorkbench" not in sys.modules:
        root = Path(__file__).resolve().parents[1]
        spec = importlib.util.spec_from_file_location("TerraWorkbench", root / "__init__.py",
                                                      submodule_search_locations=[str(root)])
        package = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = package
        spec.loader.exec_module(package)
    from TerraWorkbench.qgis_plugin import scene_dem

    return scene_dem


def test_two_local_tiles_are_mosaicked_cropped_and_cached(tmp_path, dem):
    geographic = (-.01, .58, .01, .60)
    crs = osr.SpatialReference()
    crs.ImportFromEPSG(3857)
    wgs = osr.SpatialReference()
    wgs.ImportFromEPSG(4326)
    wgs.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    transform = osr.CoordinateTransformation(wgs, crs)
    bounds = (*transform.TransformPoint(*geographic[:2])[:2], *transform.TransformPoint(*geographic[2:])[:2])
    names = dem.tile_names(geographic)
    assert tuple(name.removeprefix("Copernicus_DSM_COG_10_") for name in names) == (
        "N00_00_W001_00_DEM", "N00_00_E000_00_DEM",
    )
    for i, name in enumerate(names):
        tile = gdal.GetDriverByName("GTiff").Create(str(tmp_path / f"{name}.tif"), 200, 200, 1, gdal.GDT_Float32)
        tile.SetGeoTransform((i-1, .005, 0, 1, 0, -.005))
        tile.SetProjection(wgs.ExportToWkt())
        tile.GetRasterBand(1).Fill(100 + 100*i)
        tile = None

    updates = []
    kwargs = dict(locate=lambda name: tmp_path / f"{name}.tif", progress=updates.append)
    result = dem.fetch_dem(bounds, crs.ExportToWkt(), geographic, tmp_path, **kwargs)
    dataset = gdal.Open(str(result))
    assert dataset.GetSpatialRef().GetAuthorityCode(None) == "3857"
    assert dataset.GetMetadataItem("VERTICAL_REFERENCE") == "orthometric"
    assert dataset.GetMetadataItem("VERTICAL_DATUM") == "EGM2008"
    assert dataset.GetMetadataItem("ATTRIBUTION") == dem.ATTRIBUTION
    values = dataset.ReadAsArray()
    np.testing.assert_allclose(values[:, 0], 100)
    np.testing.assert_allclose(values[:, -1], 200)
    assert updates == sorted(updates) and updates[-1] == 100
    assert dem.fetch_dem(bounds, crs.ExportToWkt(), geographic, tmp_path, locate=lambda _: pytest.fail("cache miss")) == result


def test_unavailable_tiles_and_cancellation(tmp_path, dem):
    from TerraWorkbench.terraworkbench_core.inversion_scene import SceneCancelled

    with pytest.raises(dem.DemUnavailable):
        dem.fetch_dem((0, 0, 90, 90), "EPSG:3857", (-1, 0, 0, 1), tmp_path, locate=lambda _: tmp_path / "missing.tif")
    with pytest.raises(SceneCancelled):
        dem.fetch_dem((0, 0, 90, 90), "EPSG:3857", (-1, 0, 0, 1), tmp_path, cancel=lambda: True)
    assert not list(tmp_path.iterdir())


def test_survey_job_uses_datum_and_publishes_database_clearance(tmp_path, dem):
    pytest.importorskip("qgis.core")
    pytest.importorskip("pyarrow")
    pytest.importorskip("pyproj")
    from TerraWorkbench.qgis_plugin.survey_dem import survey_dem_job
    from TerraWorkbench.terraworkbench_core.survey_store import SurveyStore

    crs = osr.SpatialReference()
    crs.ImportFromEPSG(32718)
    wkt = crs.ExportToWkt()
    x, y = 329600, 8684800
    reference = tmp_path / "copernicus-reference.tif"
    dataset = gdal.GetDriverByName("GTiff").Create(str(reference), 20, 20, 1, gdal.GDT_Float32)
    dataset.SetProjection(wkt)
    dataset.SetGeoTransform((x, 10, 0, y + 200, 0, -10))
    dataset.SetMetadataItem("VERTICAL_DATUM", "EGM2008")
    dataset.SetMetadataItem("ATTRIBUTION", dem.ATTRIBUTION)
    dataset.GetRasterBand(1).Fill(100)
    dataset = None
    source = tmp_path / "survey.csv"
    source.write_text("Easting,Northing,GPS_HEIGHT,RADAR,LINE,FIDUCIAL\n" + "".join(
        f"{x+20+i*15},{y+30+j*45},{180 if i > 1 else 168},{52 if i > 1 else 40},L{j},{i}\n"
        for j in range(3) for i in range(9)
    ), encoding="utf-8")
    store = SurveyStore(tmp_path / "store", create=True)
    database = store.import_file(source)
    real_names = {row["name"].casefold(): row["name"] for row in store.channels(database)}
    store.configure_geometry(database, real_names["easting"], real_names["northing"], "EPSG:32718",
                             line=real_names["line"])
    fields = {key: real_names[name] for key, name in (
        ("height", "gps_height"), ("altimeter", "radar"), ("line", "line"), ("order", "fiducial"),
    )}
    scene = dict(crs=wkt, ve=1., pivot=0., vertical="orthometric")
    options = dict(mode="radar", reference="ellipsoidal", undulation=28., spike=10., cell=10., radius=25.,
                   fusion=True, fusion_tolerance=3., threshold=45., add_flight=False)
    terrain = survey_dem_job((store, database, fields), reference, tmp_path, scene, options)
    assert set(terrain["paths"]) == {"survey_terrain", "difference", "derived_fusion"}
    assert abs(terrain["statistics"]["mean"]) < 1e-5
    fields["altimeter"] = None
    clearance = survey_dem_job((store, database, fields), reference, tmp_path, scene, dict(options, mode="clearance"))
    assert [line["segments"] for line in clearance["lines"]] == [[(1, 2)]] * 3
    assert clearance["channel"] == "clearance_m"
    published, = store.batches(database, ["clearance_m"])
    np.testing.assert_allclose(published.column(0).to_numpy(), np.tile([40, 40, *([52] * 7)], 3))
